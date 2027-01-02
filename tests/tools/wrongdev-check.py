#!/usr/bin/env python3
"""wrongdev-check.py: a device that does one thing wrongly in the texts of loops is told by the verification (rt/c/pa68vecverify.c, rt/c/vecloops.a68).

  python3 tests/tools/wrongdev-check.py --build BUILD --fakes DIR [--jobs N] [--only WORD,...] [--table]

The stand-ins for the drivers' libraries (DIR/cuda, DIR/opencl) do one form of an instruction wrongly once in eight times, or one thing that a driver's compiler may do of itself (a product
and a sum rounded once, values below the normal range taken for zeros, a quotient of integers by way of a real, ...), and only in the texts of loops: the library's own operations stay right, and
say nothing.  `pa68devices --measure' has to take from the device what is then not exact:
  - a form of integers, of truth values or of storage: the verification has failed, no program has the device;
  - a form of binary64: `binary64 = none', or for the square root `binary64.sqrt = approximate', and what is left of the device stays;
  - a form of binary32: one of the keys binary32.* says so, and binary64 stays native;
  - a text that the driver does not take: `code.ptx = none' or `code.opencl_c = none', with the text and what the driver said beside it, no loop is given to it, and the rest stays; but a text that needs
    a format the device has not is not asked of it.
Every form that a text may have is tried (the table of tests/native/ptxrun.h, as vecloops-check.py has it).  And `--verify' names the loop, the operation, the operands and both values."""
import argparse, concurrent.futures as cf, importlib.util, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited

spec = importlib.util.spec_from_file_location("vecloops_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "vecloops-check.py")); loops = importlib.util.module_from_spec(spec); spec.loader.exec_module(loops)
MORE = ["fused.f64", "fused.f32", "div.s64/real", "rem.s64/real", "shl.b64/modulo", "shr.u64/modulo"] + \
       [f + "/tiny" for f in ("add.rn.f32", "sub.rn.f32", "mul.rn.f32", "div.rn.f32", "sqrt.rn.f32", "cvt.f64.f32", "setp.eq.f32", "setp.neu.f32", "setp.lt.f32", "setp.le.f32", "setp.gt.f32", "setp.ge.f32", "neg.f32", "abs.f32",
                              "add.rn.f64", "sub.rn.f64", "mul.rn.f64", "div.rn.f64", "sqrt.rn.f64", "setp.eq.f64", "setp.neu.f64", "setp.lt.f64", "setp.le.f64", "setp.gt.f64", "setp.ge.f64", "neg.f64", "abs.f64")]
C_WORDS = {"fused64": 64, "fused32": 32, "tiny64": 64, "tiny32": 32, "over": 0, "mod": 0, "round64": 64, "round32": 32, "shift": 0, "high": 0, "less": 0, "quotient64": 64, "quotient32": 32, "narrow": 32, "narrow_integer": 32, "character": 0}
FINE = {"binary32.denormals": "yes", "binary32.round": "nearest", "binary32.div": "correct", "binary32.sqrt": "correct", "binary32.contract": "no"}
# what --verify says of a wrong device: the loop, an operation that must be among those told, and how many of its results at least (a compiler may contract one form of a sum alone: each of them has operands
# that show it, and not only the sums that other loops have)
NAMED = [("form:div.s64/real", "cuda", "integers", "(a8[i] OVER b8[i])", 1), ("form:fused.f64", "cuda", "reals", "x[i] * y[i] + z[i]", 1), ("form:mul.hi.u64", "cuda", "wide integers", "a[i] * b[i]", 1),
         ("form:fused.f64", "cuda", "reals", "x[i] * y[i] - z[i]", 600), ("form:fused.f32", "cuda", "short reals", "x[i] * y[i] - z[i]", 600)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--fakes", required=True); ap.add_argument("--jobs", type=int, default=16)
    ap.add_argument("--only", default=""); ap.add_argument("--table", action="store_true"); a = ap.parse_args()
    tool, fakes = os.path.abspath(a.build + "/stage0/pa68devices"), os.path.abspath(a.fakes)
    for lib in ("cuda/libcuda.so.1", "opencl/libOpenCL.so.1"):
        if not os.path.exists(fakes + "/" + lib): sys.exit("wrongdev-check: %s/%s is missing, nothing is run" % (fakes, lib))
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        def device(lib, *args, word="", cc="", n=0):
            d = "%s/%d" % (tmp, n); os.makedirs(d, exist_ok=True); log = d + "/changes"
            env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
            env.update(LD_LIBRARY_PATH=fakes + "/cuda:" + fakes + "/opencl", CUDA_VISIBLE_DEVICES="-1", PA68_VEC_CACHE="off", PA68_FAKE_DRIVER=word, TMPDIR=d)
            if cc: env.update(PA68_SIM_CC=os.path.abspath("tests/tools/wrongcc.py"), PA68_WRONG_CC=cc, PA68_WRONG_LOG=log)
            r = limited.run_limited([tool] + list(args), 300, env=env)
            changes = sum(int(x) for x in open(log)) if cc and os.path.exists(log) else -1
            return r.returncode, r.stdout or "", r.stderr or "", changes
        uuid = {}
        for lib in ("cuda", "opencl"):
            m = re.search(r"^uuid = (\w+)", device(lib, lib)[1], re.M)
            if not m: sys.exit("wrongdev-check: the stand-in of %s shows no device" % lib)
            uuid[lib] = m.group(1)

        def judge(job):
            n, (lib, word, size) = job; cc = word if lib == "opencl" and size >= 0 else ""
            st, out, err, changes = device(lib, "--measure", lib, "--uuid", uuid[lib], word=word if size < 0 else "form:" + word if word and lib == "cuda" else "", cc=cc, n=n)
            key = dict(re.findall(r"^(\S+) = (.*?) \[\w+\]$", out, re.M)); state = key.get("state.verification", "failed: " + (err.strip().split("\n") or [""])[-1][:80] if "STRICT" in err or st not in (0, 1) else "passed, and nothing is said")   # (the stand-in ends where a text reads elsewhere: no facts, no device)
            b64, b32 = [], ["%s = %s" % (k, key.get(k)) for k, v in FINE.items() if key.get(k) != v]
            if key.get("binary64") != "native": b64.append("binary64 = %s" % key.get("binary64"))
            if key.get("binary64.sqrt") != "correct": b64.append("binary64.sqrt = %s" % key.get("binary64.sqrt"))
            failed = not state.startswith("passed"); told = state if failed else ", ".join(b64 + b32) or "nothing"; bad = ""
            code = key.get("code.ptx" if lib == "cuda" else "code.opencl_c")
            none = code == "none"; m = re.search(r"^refused = (.*)$", out, re.M); said = m.group(1) if m else ""
            if word == "arith,body_build_fail64": told += "; code: %s" % code; bad = "" if not none and not failed and key.get("binary64") == "none" and st == 0 else "no binary64, and all other loops"
            elif size < 0: told = "code: %s, %s" % (code, said); bad = "" if none and re.match(r"the loop `[a-z ]+'.*: .*the fake driver refuses a body's text", said) and not failed and not b64 and not b32 and st == 0 else "no loop, which text and what the driver said, and all the rest"
            elif none: bad = "its texts are not taken"
            elif not word: bad = "" if not failed and not b64 and not b32 and st == 0 else "a device that does everything right"
            elif cc and changes == 0: bad = "no text was changed"
            elif "STRICT" in err: bad = ""
            elif size == 0 and not (state.startswith("failed: ") and st == 1): bad = "the verification should have failed"
            elif size == 64 and (failed or not b64): bad = "binary64 should not be exact, and the device stay"
            elif size == 32 and (failed or not b32 or "binary64 = none" in b64): bad = "binary32 should not be exact, and binary64 stay"
            return lib, word, told, bad
        ptx = [f for f in loops.table(".") if f not in loops.UNWRITTEN] + MORE
        jobs = [("cuda", "", 0), ("opencl", "", 0)] + [("cuda", f, 32 if "f32" in f else 64 if "f64" in f else 0) for f in ptx] + [("opencl", w, s) for w, s in C_WORDS.items()] + [(l, w, -1) for l in ("cuda", "opencl") for w in ("body_build_fail", "body_build_fail64", "arith,body_build_fail64")]
        only = [w for w in a.only.split(",") if w]
        if only: jobs = [j for j in jobs if j[1] in only]
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            for lib, word, told, bad in ex.map(judge, enumerate(jobs)):
                if a.table: print("%-7s %-28s %s" % (lib, word or "(right)", told))
                if bad: failures.append("%s, %s: %s; told: %s" % (lib, word or "nothing wrong", bad, told))
            if not only:
                for (word, lib, loop, what, least), (st, out, err, _) in zip(NAMED, ex.map(lambda x: device(x[1][1], "--verify", x[1][1], word=x[1][0], n=10000 + x[0]), enumerate(NAMED))):
                    m = re.search(r"^loop %s: %s: (\d+) of \d+ differ; the first at i = \d+(?:, \w+ = [0-9a-f]+)+: the device gives (\w+), right is (\w+)$" % (loop, re.escape(what)), out, re.M)
                    if st != 1 or not m or int(m.group(1)) < least or m.group(2) == m.group(3): failures.append("%s: --verify does not name `%s' of the loop `%s' with its operands and both values, %d times at least: %s" % (word, what, loop, least, m.group(1) if m else "not at all"))
                st, out, err, _ = device("cuda", "--verify", "cuda", word="marks:12", n=30000)   # (the marks that come back contradict themselves: the device is refused for that, and no result is called wrong)
                if st != 1 or "marked more iterations than there are" not in out + err: failures.append("marks:12, --verify does not say that the marks contradict themselves: status %s: %s" % (st, [l for l in out.split("\n") if "failed" in l][:1]))
                for lib in ("cuda", "opencl"):
                    st, out, err, _ = device(lib, "--verify", lib, word="body_build_fail", n=20000 + len(lib))
                    if st != 1 or "its driver does not take the text; no loop is given to it: the driver" not in out or "the fake driver refuses a body's text" not in out: failures.append("%s, --verify where no text is taken: status %s" % (lib, st))
    for f in failures: print("wrongdev-check: FAIL %s" % f)
    print("wrongdev-check: %d devices that do one thing wrongly, %d failures" % (sum(1 for j in jobs if j[1]), len(failures)))
    return 1 if failures else 0


if __name__ == "__main__": sys.exit(main())
