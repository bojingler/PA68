#!/usr/bin/env python3
"""vecloops-check.py: the loops of a device's verification (rt/c/vecloops.a68) are the whole list, and pa68devices alone holds them.

  python3 tests/tools/vecloops-check.py --build BUILD --fakes DIR [--update]        (from the root of the tree, after `make')

The build puts the compiler's texts of these loops into pa68devices, and nothing of them is in the repository.  So this looks at what the build made:
  - every operation of `device_holes' (src/ir/devsubset.a68) stands in the body of a loop, in every size a device has it in, and every constant of the environment is
    applied: an operation that is added there without a loop is told here;
  - every form of an instruction that a loop's PTX text may have (the table of tests/native/ptxrun.h, and the loads and stores of every kind of element) stands in a
    text that is launched, and every function that an OpenCL C text may bring with it is called in one;
  - what the texts of the same loops have without the optimiser is among that;
  - the number of the loops, and the operations of each, are those of tests/vec/vecloops.txt (--update writes it anew): a loop that loses an operation, or goes, is told;
  - the hash of the texts and of the verification is the one that the build put into the two backends' versions, and pa68devices holds the texts, while the runtime's
    library and a program hold none;
  - the loops are right: run as an ordinary program they print tests/vec/vecloops.out, natively with and without the optimiser, through C, on the reference engine, by their OpenCL C texts on the
    simulated device and by their PTX on the stand-in for CUDA's library, every loop of them on the device.
  - a program does not wait for the first use's verification: one that is over sooner has the right output, and leaves no facts; with attach=wait it waits, and leaves them.
  --self-test: each of the tests above on texts from which something has been taken."""
import argparse, collections, concurrent.futures, hashlib, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited

INT, BITS, REAL = (16, 8, 4, 2, 1), (16, 8, 4, 2, 1), (8, 4)
WIDTHS = {"int div": (8, 4), "int leng": (8, 4, 2, 1), "int shorten": (16, 8, 4, 2), "bits leng": (8, 4, 2, 1), "bits shorten": (16, 8, 4, 2), "real leng": (4,), "real shorten": (8,),
          "char repr": (8,), "sqrt": REAL}   # (the operand's bytes; what is not here: by the first word)
FAMILY = {"int": INT, "bits": BITS, "real": REAL, "bool": (1,), "char": (4,)}
OPERANDS = {"int real": (8, 4)}
ELEMENTS = ["%s.global.%s" % (op, k) for op in ("ld", "st") for k in ("s8", "s16", "s32", "s64", "u8", "u16", "u32", "u64", "f32", "f64")]
UNWRITTEN = {"setp.le.u64": "of words without a sign the emitter compares truth values, for = and /= alone, and its own helpers have no <="}   # (forms of the table that no text can have)
OTHERS = ["atom.global.add.u32", "red.global.min.u32"]   # (the marks)
SHORT = {0: 8, 1: 4, 2: 2, 3: 1}


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f: return f.read()


def holes(tree):
    m = re.search(r"\[\] STRING device_holes = \((.*?)\);", read(tree + "/src/ir/devsubset.a68"), re.S)
    return re.findall(r'"([^"]+)"', m.group(1))


def widths_of(hole):
    if hole in WIDTHS: return WIDTHS[hole]
    if hole.startswith("int real "): return OPERANDS["int real"]
    return FAMILY[hole.split(" ")[0]]


def mode_bytes(mode):
    m = re.match(r"((?:REF )?)((?:LONG |SHORT )*)(INT|REAL|BITS|BOOL|CHAR)$", mode)
    if not m: return 0
    s, l, k = m.group(2).count("SHORT"), m.group(2).count("LONG"), m.group(3)
    return {"BOOL": 1, "CHAR": 4}.get(k) or (16 if l else SHORT[s] if k != "REAL" else {0: 8, 1: 4}.get(s, 0))


def operations(ir):
    """the operations of each loop's body: [{(name, bytes of the first operand)}], in the loops' order"""
    loops, mode, on = [], {}, False
    for line in ir.split("\n"):
        m = re.match(r"routine \d+ (\S+)", line)
        if m:
            on = m.group(1) == "dpar-for-body"
            if on: loops.append(set())
            continue
        m = re.match(r"\s+(\d+): (\S+) (.*)$", line)
        if not m: continue
        n, op, rest = m.groups(); t = re.match(r"((?:REF |LONG |SHORT )*(?:INT|REAL|BITS|BOOL|CHAR))\b ?(.*)$", rest)
        if t: mode[n], rest = t.groups()
        if op == "hole" and on:
            m = re.match(r"([a-z0-9 ]+?) \(%(\d+)(?: %(\d+))?", rest)
            if m: name = re.sub(r"\b(?:short|long)+(?=int|real|bits|sqrt)", "", m.group(1)); loops[-1].add((name, mode_bytes(mode.get(m.group(3 if name == "bits elem" else 2), ""))))
        elif op in ("lwb", "upb", "elems") and on: loops[-1].add((op, 0))
    return loops


def forms(texts):
    """the instruction forms of the PTX texts, and the functions called and the built-ins applied in the OpenCL C ones"""
    ptx, calls, inside = set(), set(), None
    for line in texts.split("\n"):
        if line.startswith("  openclc: "): inside = "c"
        elif line.startswith("  ptx: "): inside = "p"
        elif not line.startswith("  |"): inside = None
        elif inside == "p":
            for s in line[4:].split(";"):
                s = re.sub(r"^\s*(?:\w+:\s*)?(?:@!?%\w+\s+)?", "", s); w = s.split(" ")[0]
                if "." in w and re.match(r"[a-z][a-z0-9_.]*$", w): ptx.add(w)
        elif inside == "c":
            for name in re.findall(r"\b(pa_[a-z0-9_]+|[a-z][a-z0-9_]*) ?\(", re.sub(r"^\s*static \w+ \w+\(", "", line[4:])): calls.add(name)
    return ptx, calls


def helpers(tree):
    """the functions that the emitter of OpenCL C may write into a text"""
    return sorted(set(re.findall(r"static \w+ (pa_[a-z0-9_]+) ?\(", read(tree + "/src/backend/openclc.a68"))))


def table(tree): return re.findall(r'X\(\w+, "([^"]+)", "[^"]*"\)', read(tree + "/tests/native/ptxrun.h")) + ELEMENTS + OTHERS


def names(source): return re.findall(r"# LOOP ([a-z0-9 ]+?)( \((?:under checks|by hand)\))?:", source)


def listing(source, loops):
    out = []
    for (name, mark), ops in zip(names(source), loops):
        by = collections.defaultdict(list)
        for op, b in sorted(ops, key=lambda x: (x[0], -x[1])): by[op].append(str(b))
        out.append("%s%s\n" % (name, mark) + "".join("  %s: %s\n" % (op, " ".join(b)) for op, b in sorted(by.items())))
    return "".join(out)


def judge(tree, source, plain, opt, texts, texts_plain, golden, say):
    """what is missing, told by say; ir: the dump without and with the optimiser; texts: those that are launched"""
    loops, marks = operations(opt), [m for _, m in names(source)]; by_hand, there = set(), set()
    for ops in (operations(plain), loops):
        for m, o in zip(marks, ops): by_hand |= o; there |= o if m != " (by hand)" else set()
    if len(loops) != len(names(source)): say("the source names %d loops, the compiler has %d" % (len(names(source)), len(loops)))
    for h in holes(tree):
        if h.split(" ")[0] in FAMILY and h not in ("int width", "int lengths", "int shorths", "real width", "real lengths", "real shorths", "bits width", "bits lengths", "bits shorths") or h == "sqrt":
            lack = [str(b) for b in widths_of(h) if (h, b) not in (by_hand if h.endswith("ab") else there)]   # (an assigning operator is the plain one once the optimiser has seen it)
            if lack: say("`%s' stands in no loop for operands of %s bytes" % (h, ", ".join(lack)))
        elif not re.search(r"\b%s\b" % h.replace(" ", "_"), source): say("the constant `%s' is applied in no loop" % h)
    for b in ("lwb", "upb", "elems"):
        if (b, 0) not in there: say("`%s' stands in no loop" % b)
    ptx, calls = forms(texts); p0, c0 = forms(texts_plain)
    for f in table(tree):
        if f in UNWRITTEN and f in ptx | p0: say("the PTX form %s is written after all" % f)
        if f not in ptx and f not in UNWRITTEN: say("the PTX form %s stands in no text that is launched" % f)
    for f in sorted(p0 - ptx): say("without the optimiser a text has the PTX form %s, and no text that is launched has it" % f)
    for f in helpers(tree):
        if f not in calls: say("the function %s of the OpenCL C texts is called in no text that is launched" % f)
    for f in sorted(c0 - calls): say("without the optimiser an OpenCL C text calls %s, and no text that is launched does" % f)
    if golden is not None and listing(source, loops) != golden:
        a, b = golden.split("\n"), listing(source, loops).split("\n"); k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        say("the loops are not those of tests/vec/vecloops.txt: line %d is `%s', and was `%s'" % (k + 1, b[k] if k < len(b) else "", a[k] if k < len(a) else ""))


def engines(build, fakes, update, say):
    """the program itself on every engine, and its loops by both texts"""
    s0 = os.path.abspath(build + "/stage0"); fakes = os.path.abspath(fakes); src = os.path.abspath("rt/c/vecloops.a68"); file = "tests/vec/vecloops.out"
    for lib in ("cuda/libcuda.so.1", "opencl/libOpenCL.so.1"):
        if not os.path.exists(fakes + "/" + lib): say("%s/%s is missing: nothing is run" % (fakes, lib)); return
    clean = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
    clean.update(CUDA_VISIBLE_DEVICES="-1", LD_LIBRARY_PATH=fakes + "/cuda:" + fakes + "/opencl")
    device = dict(PA68_VEC_CACHE="off", PA68_VEC_VERBOSE="1", PA68_VEC_MEMORY="64M", PA68_VEC_TUNE="attach=wait,offload=always,min_shared=0", PA68_MEASURE_NS="1", PA68_CHUNK_NS="1", PA68_DEVICES=s0 + "/pa68devices")
    with tempfile.TemporaryDirectory() as d:
        def run(cmd, **more): return limited.run_limited(cmd, 600, env=dict(clean, TMPDIR=d, **more))
        pool = concurrent.futures.ThreadPoolExecutor(6); made = [("opt", ["pa68nc", "--opt", "--vec=sim:/dev/null"]), ("plain", ["pa68nc"]), ("c", ["pa68cc"])]
        for (exe, _), r in zip(made, list(pool.map(lambda m: run([s0 + "/" + m[1][0]] + m[1][1:] + ["--gnu", "-o", d + "/" + m[0], src]), made))):
            if r.returncode != 0: say("rt/c/vecloops.a68 does not compile (%s): %s" % (exe, (r.stderr or "")[:200])); return
        ways = [("the reference engine", [s0 + "/pa68run", "--gnu", src], {}), ("natively", [d + "/plain"], {}), ("natively, optimised", [d + "/opt"], {}), ("through C", [d + "/c"], {}),
                ("by the OpenCL C texts", [d + "/opt"], dict(device, PA68_VEC="sim:" + os.path.abspath("tests/vec/records/body_oclc.rec"))), ("by the PTX texts", [d + "/opt"], dict(device, PA68_VEC="cuda"))]
        want = read(file) if os.path.exists(file) else ""
        for k, ((way, cmd, more), r) in enumerate(zip(ways, list(pool.map(lambda w: run(w[1], **w[2]), ways)))):
            if k == 0 and update:
                want = r.stdout
                with open(file, "w") as f: f.write(want)
            if r.returncode != 0 or r.stdout != want: say("rt/c/vecloops.a68 %s: status %s, the output is%s that of %s" % (way, r.returncode, "" if r.stdout == want else " not", file))
            if more:
                m = re.search(r"bodies (\d+): (?:(\d+) done on a device;)?(?: (\d+) done but for marked iterations;)?", r.stderr or ""); n = len(names(read(src)))
                if not m or int(m.group(1)) != n or int(m.group(2) or 0) + int(m.group(3) or 0) != n: say("rt/c/vecloops.a68 %s: not every one of its %d loops was done there: %s" % (way, n, m and m.group(0)))


def first_use(build, fakes, say):
    """a driver that takes two seconds for every text: a verification takes six seconds at least, the program a moment"""
    s0, fakes = os.path.abspath(build + "/stage0"), os.path.abspath(fakes); clean = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
    if not all(os.path.exists(fakes + "/" + f) for f in ("cuda/libcuda.so.1", "opencl/libOpenCL.so.1")): return   # (engines has said so)
    clean.update(CUDA_VISIBLE_DEVICES="-1", LD_LIBRARY_PATH=fakes + "/cuda:" + fakes + "/opencl", PA68_FAKE_DRIVER="slow_build:2000", PA68_DEVICES=s0 + "/pa68devices", PA68_VEC="opencl")
    with tempfile.TemporaryDirectory() as d:
        r = limited.run_limited([s0 + "/pa68nc", "--gnu", "--vec=sim:/dev/null", "-o", d + "/p", os.path.abspath("tests/vec/bodies/body_int.a68")], 300, env=dict(clean, TMPDIR=d, PA68_VEC="none"))
        if r.returncode != 0: say("a first use: body_int does not compile: %s" % (r.stderr or "")[:200]); return
        want = read("tests/vec/bodies/body_int.out")
        for tune, kept in (("", 0), ("attach=wait", 1)):
            cache = d + "/cache" + str(kept); os.makedirs(cache); r = limited.run_limited([d + "/p"], 120, env=dict(clean, TMPDIR=d, XDG_CACHE_HOME=cache, **({"PA68_VEC_TUNE": tune} if tune else {})))
            there = [f for _, _, fs in os.walk(cache) for f in fs if f.endswith("-opencl.record")]
            if r.returncode != 0 or r.stdout != want or r.stderr: say("a first use, %s: status %s, output %s, %r" % (tune or "as it is", r.returncode, "right" if r.stdout == want else "wrong", (r.stderr or "")[:200]))
            if len(there) != kept: say("a first use, %s: %s" % (tune or "as it is", "no facts are left" if kept else "the program waited for the verification"))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--fakes", required=True); ap.add_argument("--update", action="store_true"); ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(); s0, rt = a.build + "/stage0", a.build + "/rt"; source = read("rt/c/vecloops.a68"); failures = []
    std = ["--standard", "rt/prelude/standard.a68", "--gnu", "--standard", "rt/prelude/ga68compat.a68"]
    def ir(*more): return subprocess.run([s0 + "/pa68ir"] + std + list(more) + ["rt/c/vecloops.a68"], stdin=subprocess.DEVNULL, capture_output=True, timeout=300, check=True).stdout.decode("utf-8", "replace")
    plain, opt, texts_plain = ir(), ir("--opt"), ir("--vec-texts"); one, two = read(rt + "/vecloops.txt"), read(rt + "/vecloops_checked.txt")
    split = lambda t: re.split(r"(?m)^(?=body routine )", t)[1:]
    launched = "".join(c if m == " (under checks)" else p for p, c, (_, m) in zip(split(one), split(two), names(source)) if m != " (by hand)")   # (at a first use)
    file = "tests/vec/vecloops.txt"
    if a.update:
        with open(file, "w") as f: f.write(listing(source, operations(opt)))
    golden = read(file) if os.path.exists(file) else ""
    judge(".", source, plain, opt, launched, texts_plain, golden, failures.append)
    # what the build made of them
    if ir("--opt", "--vec-texts") != one: failures.append("%s/vecloops.txt is not what this build's compiler writes" % rt)
    h = hashlib.sha256()
    for p in (rt + "/vecloops.txt", rt + "/vecloops_checked.txt", "rt/c/pa68vecverify.c"):
        with open(p, "rb") as f: h.update(f.read())
    mark = h.hexdigest()[:16].encode()
    for o in ("pa68vec_cuda.o", "pa68vec_opencl.o"):
        with open(rt + "/" + o, "rb") as f:
            if mark not in f.read(): failures.append("%s: its version lacks the hash of the loops and of the verification (%s)" % (o, mark.decode()))
    text = next(l for l in one.split("\n") if "at node" in l)[4:].strip().encode()
    for p, want in ((s0 + "/pa68devices", True), (rt + "/libpa68rt.a", False), (s0 + "/pa68i", False)):
        with open(p, "rb") as f: has = text in f.read()
        if has != want: failures.append("%s %s" % (p, "lacks the loops' texts" if want else "holds the loops' texts"))
    engines(a.build, a.fakes, a.update, failures.append); first_use(a.build, a.fakes, failures.append)
    if a.self_test:
        def told(what, **kw):
            args = dict(source=source, plain=plain, opt=opt, texts=launched, texts_plain=texts_plain, golden=golden); args.update(kw); got = []
            judge(".", args["source"], args["plain"], args["opt"], args["texts"], args["texts_plain"], args["golden"], got.append)
            if not got: failures.append("self-test: %s is not told" % what)
        cut = lambda t: re.sub(r"(?m)^( +\d+: hole \S+ )int over (?=\()", r"\1int minus ", t)
        told("an operation that stands in no loop", plain=cut(plain), opt=cut(opt), golden=None); told("an operation gone from the list", opt=cut(opt))
        told("a loop that has gone", opt=opt[:opt.rindex("\nroutine ", 0, opt.rindex("dpar-for-body"))], golden=None)
        told("a constant that is not applied", source=source.replace("max_abs_char", "max_char"), golden=None)
        told("a PTX form not launched", texts=launched.replace("mul.hi.u64", "mul.lo.s64"), texts_plain="", golden=None); told("a load not launched", texts=launched.replace("ld.global.s16", "ld.global.s32"), texts_plain="", golden=None)
        told("a form of the texts without the optimiser", texts_plain=texts_plain.replace("mul.lo.s64", "mad.lo.s64"), golden=None)
        # the build stops where the source and the texts do not agree (rt/c/vecloops.awk)
        with tempfile.TemporaryDirectory() as d:
            def made(what, src=source, off=one, on=two):
                for n, t in (("s", src), ("off", off), ("on", on)):
                    with open(d + "/" + n, "w") as f: f.write(t)
                r = subprocess.run(["awk", "-f", "rt/c/vecloops.awk", "rt/c/pa68vec_oclc.h", d + "/s", d + "/off", d + "/on"], stdin=subprocess.DEVNULL, capture_output=True, timeout=100)
                if (r.returncode == 0) != (what == "") or (what and b"vecloops.awk: " not in r.stderr): failures.append("self-test: vecloops.awk with %s: status %d" % (what or "what the build has", r.returncode))
            last = lambda t: t[:t.rindex("\nbody routine ") + 1]
            made(""); made("a loop that no device would run", off=re.sub(r": eligible(?=\n  needs binary32;)", ": not eligible: a call", one, count=1)); made("a loop that is lacking", off=last(one)); made("a checked loop that is lacking", on=last(two))
            made("a loop that has no name", src=source.replace("  # LOOP characters: a=T1a d=C4b #\n", "")); made("a row of another kind", src=source.replace("d=I8d", "d=B8d", 1)); made("a row of another width", src=source.replace("m=I4a", "m=I8a"))
            made("a row that is not named", src=source.replace(" z=C4v", "")); made("an alternative that is lacking", src=re.sub(r"(?m)^        ABS c\[i\],\n", "", source))
        told("a function not called", texts=launched.replace("pa_wmod(", "pa_wover("), texts_plain="", golden=None)
    for f in failures: print("vecloops-check: FAIL %s" % f)
    print("vecloops-check: %d loops, %d operations of a device, %d forms of PTX, %d functions of OpenCL C; %d failures" % (len(names(source)), len(holes(".")), len(table(".")), len(helpers(".")), len(failures)))
    return 1 if failures else 0


if __name__ == "__main__": sys.exit(main())
