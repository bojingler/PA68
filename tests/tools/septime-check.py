#!/usr/bin/env python3
"""septime-check.py: a program of separately compiled modules runs as fast as compiled whole (D99, plan/m3_design.md 10).

Every workload (a directory: the module packets and main.a68) is compiled twice with the same switches, natively or
through C: whole (the program with the modules' sources: no interface lies beside them) and separately (each module
compiled for linking, then the program against their interfaces).  A tight loop moves by a quarter with where its code
lies (a loop of tests/septime took 0.65 s or 0.83 s by the alignment of the program's text, whole and separately
alike), and a module's routine called from the program moves with its own text, so each program is linked at a grid of
placements, the same for both.  Natively the program's routine is moved by 0, 8, ..., 8 (PLACES - 1) bytes and the
modules' routines by 0, 8, ..., 8 (GRID - 1) bytes, by skips in front of those routines (build() says how), in the text
pa68c writes.  Through C (X178) all the code of the program's text is moved by 0, 16, ..., 16 (PLACES - 1) bytes and all
the code of the modules by 0, 16, ..., 16 (GRID - 1) bytes more (shift_c says how), and the judge checks that every
routine and thunk of the program's text has moved: the C compiler aligns functions to 16 bytes and some loops to 32 or
64, which take up a skip in front of a routine or at the head of the text, and it puts code of its own choosing in front
of the program's routine.  The form before moved the program's routine alone, and the hottest code of tests/septime's
mapper, the thunk of its parallel loop, lay at 32 modulo 64 compiled whole and at 0 separately in every placement: the
whole program 3.8 % faster (D107), with the same code.  Each executable runs ROUNDS times, in turns, pinned
to one processor; the least over the grid and the rounds is a program's time, and the median over the grid is shown
beside it.  Both programs must print the same; the separate one may be at most 2 % (or 5 ms) slower.  Run it on a quiet
machine (under the heavy lock); it says what it measured in one table.
--lto (X178, a measurement, not the check): through C the separate program's objects are compiled for a link-time
optimisation and its code is made at the link (one partition, its assembly moved as the whole program's): it gained
nothing on tests/septime and cost half the compile time again, so the wrappers do not use it.
Usage: septime-check.py BUILD WORKLOADDIR [--engine native|c] [--switches "--opt"] [--cpu N] [--rounds 2] [--places 8]
       [--grid 4] [--only NAME,...] [--cells] [--lto]"""
import argparse, os, re, shutil, sys, tempfile, threading, time, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
threading.stack_size(16 * 1024 * 1024)

def sh(cmd, cwd, limit=900):
    r = limited.run_limited(["bash", "-c", "ulimit -c 0; ulimit -s 8388608; " + cmd], limit, cwd=cwd)
    return r.returncode, r.stdout, r.stderr

def c_flags(s0):
    """the C compiler's switches of the build's wrapper pa68cc (the line of its routine `compiled` that names the text)"""
    m = re.search(r'^\s*\*\) cc (.*?) -c "\$1" -o "\$2";;', open(os.path.join(s0, "pa68cc")).read(), re.M)
    if not m: raise SystemExit("septime-check: the C compiler's switches are not found in pa68cc")
    return m.group(1)

def skip_before(asm, label, k, fallback_last):
    """a skip of 8k bytes in front of a routine (its label in the assembly); where the label is not there (the C compiler
    put the routine in place in its one caller), in front of the last function of the text or the first"""
    if k == 0: return asm
    if label and label in asm: return asm.replace(label, f"\n        .skip {8 * k}, 0x90{label}", 1)
    fs = [m.start() for m in re.finditer(r"\n\t\.type\t[\w.]+, @function\n|\n# routine \d+: ", asm)]
    if not fs: raise SystemExit("septime-check: no routine in a text")
    at = fs[-1] if fallback_last else fs[0]
    return asm[:at] + f"\n        .skip {8 * k}, 0x90" + asm[at:]

def shift_c(asm, s, inner=(), r=0):
    """(X178) the C compiler's assembly with all its code moved by s bytes modulo 64 (s a multiple of 16), and the functions
    named in inner by r bytes more (r a multiple of 16).  The C compiler aligns functions to 16 bytes and some loops to 32
    or 64: a skip at the head of the text moves the code only as far as the first such loop, behind which everything lies
    where it lay (the first form of this judge moved the program's routine alone, and mapper's hottest code, the thunk of
    its parallel loop, which the C compiler put in front of that routine, lay at one place in each program: the 3.8 % of
    D107 was where it lay).  So every alignment of 32 bytes is made one of 64, and behind every alignment of 64 bytes and
    the head of the section .text stand s bytes of no-operations (r more inside a function of inner, and r less behind
    its end, so that what follows it is moved by s alone).  (X191) A function's own alignment (`.p2align 4`) is made
    one of 64 as well: no-operations behind a loop's alignment change the distances of the jumps across them, the
    assembler encodes some of them longer, and the functions behind moved by 4 to 16 bytes more than s.  Only the
    code moves: the data's alignments are .align"""
    out, here, head = [], False, True
    for line in asm.split("\n"):
        m = re.match(r"\t\.p2align (\d+)(?:,,\d+)?$", line)
        if m and (int(m.group(1)) >= 5 or line == "\t.p2align 4"):   # (X191: a function's own alignment too)
            out.append("\t.p2align 6")
            if (s + (r if here else 0)) % 64: out.append(f"\t.nops {(s + (r if here else 0)) % 64}")
            continue
        n = re.match(r"([\w.]+):$", line)
        if n and n.group(1) in inner and r: out.append(f"\t.nops {r}"); here = True
        out.append(line)
        if head and line == "\t.text":
            head = False
            if s % 64: out.append(f"\t.nops {s % 64}")
        z = re.match(r"\t\.size\t([\w.]+), \.-", line)
        if z and here and z.group(1) in inner:
            here = False; out.append(f"\t.nops {(64 - r) % 64}")
    if head: raise SystemExit("septime-check: no section .text in a text")
    return "\n".join(out)

def own_functions(asm):
    """(X178) the functions of a C compiler's text that are routines and thunks of PA/68's (r1943, th34871 and the clones the
    C compiler made of them; not their cold parts, which lie in another section), and (X216) the program's entry
    `pa_program` (X210: the runtime's `main` calls it), into which the C compiler may put every routine of the program"""
    return sorted(set(n for n in re.findall(r"^\t\.type\t((?:r|th)\d+(?:\.\w+)*|pa_program(?:\.\w+)*), @function$", asm, re.M)
                      if not n.endswith(".cold")))

def addresses(work, exe, names):
    """(X178) the addresses of the named local functions in an executable (nm), those named once"""
    st, o, e = sh(f"nm {exe}", work)
    seen = {}
    for line in o.splitlines():
        f = line.split()
        if len(f) == 3 and f[1] in "tT" and f[2] in names: seen.setdefault(f[2], []).append(int(f[0], 16))
    return {n: a[0] for n, a in seen.items() if len(a) == 1}

def routine_label(text, asm, native, pattern):
    """of the routines whose comment in pa68c's text matches pattern, the label that stands first in the assembly (through
    C a routine may have been put in place in its caller and have none)"""
    labels = [f"\n# routine {n}: " if native else f"\nr{n}:\n" for n in re.findall((r"^# routine (\d+): " if native else r"/\* routine (\d+): ") + pattern, text, re.M)]
    found = sorted((asm.find(l), l) for l in labels if l in asm)
    return found[0][1] if found else None

def build(s0, rt, work, switches, separate, places, grid, native, cflags, lto=False):
    """the program linked at every placement: the executables' names (program placement, module placement), or an error.
    Natively the program's routine is moved by 8k bytes (k < places) and the modules' routines by 8j (j < grid):
    separately, a skip in front of the program's routine in its text and one in front of the first routine of every
    module's text; whole, a skip in front of the first routine of the modules (which stand before the program's) and one
    in front of the program's routine that makes its own move 8k again (mod 8 places).  Through C (X178) shift_c moves
    the program's whole text by 16k bytes and the modules' code by 16j: separately their own texts, whole their routines
    (and the C compiler's clones of them) inside the one text"""
    mods = sorted(f for f in os.listdir(work) if f.endswith(".a68") and f != "main.a68")
    module_texts = []; module_numbers = []; lto_objects = []
    if separate:
        for m in mods:
            st, o, e = sh(f'"{s0}/pa68c" {"--native" if native else ""} --module {switches} -o {m[:-4]}.{"s" if native else "c"} {m}', work)
            if st != 0: return f"module {m}: {e.strip()[:300]}"
            if lto:   # (X178: the modules' objects for a link-time optimisation, their code made at the link)
                module_numbers += re.findall(r"^/\* routine (\d+): ", open(os.path.join(work, m[:-4] + ".c")).read(), re.M)
                st, o, e = sh(f'cc {cflags} -g0 -flto -c {m[:-4]}.c -o {m[:-4]}.lto.o', work)
                if st != 0: return f"module {m}: cc -flto: {e.strip()[:300]}"
                lto_objects.append(f"{m[:-4]}.lto.o"); continue
            if not native:
                st, o, e = sh(f'cc {cflags} -S {m[:-4]}.c -o {m[:-4]}.s', work)
                if st != 0: return f"module {m}: cc -S: {e.strip()[:300]}"
            module_texts.append((m[:-4], open(os.path.join(work, m[:-4] + ".s")).read(), None))   # (a module's text: moved before its first function) #
        for m in mods: os.remove(os.path.join(work, m))   # (the interfaces alone are found)
    st, o, e = sh(f'"{s0}/pa68c" {"--native" if native else ""} {switches} -o prog.{"s" if native else "c"} main.a68', work)
    if st != 0: return f"program: {e.strip()[:300]}"
    text = open(os.path.join(work, "prog." + ("s" if native else "c"))).read()
    if native:
        objects = re.findall(r"^# pa68 object: (.*)$", text, re.M); libs = re.findall(r"^# pa68 link: (.*)$", text, re.M)
        asm = text; runtime = f'"{rt}/pa68main.o" "{rt}/libpa68rt.a" "{rt}/libpa68sys.a"'; link_flags = ""
    else:
        objects = re.findall(r"^/\* pa68 object: (.*) \*/$", text, re.M); libs = re.findall(r"^/\* pa68 link: (.*) \*/$", text, re.M)
        if lto_objects:   # (X178) the program's object and the modules' linked with a link-time optimisation into one text
            st, o, e = sh(f'cc {cflags} -g0 -flto -c prog.c -o prog.lto.o && cc {cflags} -g0 -flto -flto-partition=one -save-temps prog.lto.o '
                          f'{" ".join(lto_objects)} "{rt}/libpa68rt.a" "{rt}/libpa68sys.a" -lm -lpthread -ldl -o ltolink', work)
            if st != 0: return f"program: the link-time optimisation: {e.strip()[:300]}"   # (without -g: the text of an
            # optimisation at the link names the early debugging information of its objects; -g changes no instruction)
            asm = open(os.path.join(work, "ltolink.ltrans0.ltrans.s")).read()
        else:
            st, o, e = sh(f'cc {cflags} -S prog.c -o prog.s', work)
            if st != 0: return f"program: cc -S: {e.strip()[:300]}"
            asm = open(os.path.join(work, "prog.s")).read()
        runtime = f'"{rt}/libpa68rt.a" "{rt}/libpa68sys.a"'; link_flags = cflags
    program = routine_label(text, asm, native, r"program at ")
    modules = routine_label(text, asm, native, r"\S+ \S* ?at (?:" + "|".join(re.escape(m) for m in mods) + r"):") if mods else None
    # (separately the objects the program's text names are the modules' own, assembled at their placements below)
    for j in range(grid):
        for name, mtext, mlabel in module_texts:
            open(os.path.join(work, f"{name}.{j}.s"), "w").write(skip_before(mtext, mlabel, j, False) if native else shift_c(mtext, 16 * j))
            st, o, e = sh(f"cc -c {name}.{j}.s -o {name}.{j}.o", work)
            if st != 0: return f"module {name} at placement {j}: {e.strip()[:300]}"
    # (X178) compiled whole, the modules' routines in the one text (and the C compiler's clones of them)
    inner = set(n for n in own_functions(asm) if n.split(".")[0][1:] in module_numbers) if lto_objects else \
        set() if native or separate or not mods else set(n for n in own_functions(asm) if n.split(".")[0][1:] in
        re.findall(r"^/\* routine (\d+): .* at (?:" + "|".join(re.escape(m) for m in mods) + r"):", text, re.M))
    exes = {}
    for k in range(places):
        for j in range(grid):
            if not native: moved = shift_c(asm, 16 * k, inner, 16 * j)   # (X178: all the code of the text moves)
            elif separate: moved = skip_before(asm, program, k, True)
            else: moved = skip_before(skip_before(asm, modules, j, False) if modules else asm, program, (k - j) % places, True)
            open(os.path.join(work, f"p{k}_{j}.s"), "w").write(moved)
            objs = " ".join(f'"{n}.{j}.o"' for n, _, _ in module_texts) if separate else ""
            others = " ".join(f'"{p}"' for p in objects if not separate)
            st, o, e = sh(f'cc -c p{k}_{j}.s -o p{k}_{j}.o && cc {link_flags} p{k}_{j}.o {objs} {others} {runtime} {" ".join("-l" + l for l in libs)} -lm -lpthread -ldl -o p{k}_{j}', work)
            if st != 0: return f"link at placement {k}, {j}: {e.strip()[:300]}"
            exes[(k, j)] = f"p{k}_{j}"
    if not native and places > 1:   # (X178) every routine and thunk of the program's text has moved with the grid, and
        # compiled whole the modules' routines with the modules' placements too
        names = own_functions(asm)
        a0, a1 = addresses(work, exes[(0, 0)], names), addresses(work, exes[(1, 0)], names)
        still = [n for n in names if n in a0 and n in a1 and (a1[n] - a0[n]) % 64 != 16]
        if not a0 or still: return f"the grid does not move {', '.join(still[:5]) or 'any routine of the program'}"
        if inner and grid > 1:
            b1 = addresses(work, exes[(0, 1)], inner)
            still = [n for n in inner if n in a0 and n in b1 and (b1[n] - a0[n]) % 64 != 16]
            if still: return f"the grid does not move the modules' {', '.join(still[:5])}"
    return exes

def time_of(work, exe, cpu):
    """the wall-clock time of one run, pinned, to the microsecond (/usr/bin/time counts in hundredths: two of them were
    a 4 % difference at half a second)"""
    t0 = time.perf_counter()
    p = limited.run_limited(["taskset", "-c", str(cpu), "./" + exe], 900, cwd=work)
    t1 = time.perf_counter()
    return None if p.returncode != 0 else t1 - t0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build"); ap.add_argument("workloads")
    ap.add_argument("--engine", default="native", choices=("native", "c"))
    ap.add_argument("--cpu", type=int, default=9); ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--places", type=int, default=8); ap.add_argument("--grid", type=int, default=4)
    ap.add_argument("--switches", default="--opt"); ap.add_argument("--only", default="")
    ap.add_argument("--cells", action="store_true", help="print every placement's least time, both programs")
    ap.add_argument("--lto", action="store_true", help="(X178, a measurement) through C, the separate program's objects linked with a link-time optimisation")
    ap.add_argument("--show-flags", action="store_true", help="only read the C compiler's switches from the wrapper and print them (in check-sep: this tool runs on demand)")
    a = ap.parse_args()
    s0 = os.path.join(os.path.abspath(a.build), "stage0"); rt = os.path.join(os.path.abspath(a.build), "rt")
    if a.show_flags: print("septime-check: the C compiler's switches:", c_flags(s0)); return
    native = a.engine == "native"; cflags = "" if native else c_flags(s0)
    dirs = sorted(d for d in glob.glob(os.path.join(a.workloads, "*")) if os.path.isfile(os.path.join(d, "main.a68")))
    if a.only: dirs = [d for d in dirs if os.path.basename(d) in a.only.split(",")]
    scratch = tempfile.mkdtemp(prefix="septime.", dir=os.environ.get("SEP_SCRATCH"))
    bad = 0; rows = []
    try:
        for d in dirs:
            name = os.path.basename(d)
            whole = os.path.join(scratch, name + ".whole"); sep = os.path.join(scratch, name + ".sep")
            for w in (whole, sep): shutil.copytree(d, w)
            ew = build(s0, rt, whole, a.switches, False, a.places, a.grid, native, cflags)
            es = build(s0, rt, sep, a.switches, True, a.places, a.grid, native, cflags, a.lto and not native)
            err = ew if isinstance(ew, str) else es if isinstance(es, str) else ""
            if err: print(f"FAIL {name}: cannot build: {err}", flush=True); bad += 1; continue
            outs = [sh(f"./{exes[(0, 0)]} < /dev/null", w)[:2] for w, exes in ((whole, ew), (sep, es))]
            if outs[0] != outs[1]: print(f"FAIL {name}: the two programs differ: {outs[0]!r} {outs[1]!r}", flush=True); bad += 1; continue
            tw = {c: [] for c in ew}; ts = {c: [] for c in es}
            for r in range(a.rounds):
                for c in sorted(ew):
                    for w, exes, row in ((whole, ew, tw), (sep, es, ts)):
                        t = time_of(w, exes[c], a.cpu)
                        if t is not None: row[c].append(t)
            if any(len(v) < a.rounds for v in list(tw.values()) + list(ts.values())): print(f"FAIL {name}: a run failed", flush=True); bad += 1; continue
            if a.cells:
                for label, row in (("whole", tw), ("separate", ts)):
                    for k in range(a.places):
                        print(f"{name} {label:8} {k}: " + " ".join(f"{min(row[(k, j)]):.3f}" for j in range(a.grid)), flush=True)
            least_w = sorted(min(v) for v in tw.values()); least_s = sorted(min(v) for v in ts.values())
            bw, bs = least_w[0], least_s[0]; mw, ms = least_w[len(least_w) // 2], least_s[len(least_s) // 2]
            ok = bs <= bw * 1.02 + 0.005
            rows.append((name, bw, bs, mw, ms, least_w[-1], least_s[-1], ok))
            if not ok: bad += 1
        print(f"{'workload':12} {'whole':>8} {'separate':>9} {'ratio':>6}   (medians: whole, separate; slowest: whole, separate)   "
              f"({a.engine}{', separately with -flto' if a.lto else ''}, {a.switches or 'no switches'}, cpu {a.cpu}, least of {a.rounds} rounds at {a.places} x {a.grid} placements)")
        for name, bw, bs, mw, ms, sw, ss, ok in rows:
            print(f"{name:12} {bw:8.3f} {bs:9.3f} {bs / bw:6.3f}   ({mw:.3f}, {ms:.3f}; {sw:.3f}, {ss:.3f})   {'' if ok else 'SLOWER'}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print(f"septime-check: {sum(1 for r in rows if r[7])} of {len(dirs)} as fast ({a.engine}, {a.switches or 'no switches'})")
    sys.exit(1 if bad else 0)

main()
