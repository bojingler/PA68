#!/usr/bin/env python3
"""septime-check.py: a program of separately compiled modules runs as fast as compiled whole (D99, plan/m3_design.md 10).

Every workload (a directory: the module packets and main.a68) is compiled twice with the same switches, natively or
through C: whole (the program with the modules' sources: no interface lies beside them) and separately (each module
compiled for linking, then the program against their interfaces).  A tight loop moves by a quarter with where its code
lies (a loop of tests/septime took 0.65 s or 0.83 s by the alignment of the program's text, whole and separately
alike), and a module's routine called from the program moves with its own text, so each program is linked at a grid of
placements, the same for both: the program's routine moved by 0, 8, ..., 8 (PLACES - 1) bytes and the modules'
routines by 0, 8, ..., 8 (GRID - 1) bytes, by skips in front of those routines (build() says how).  The native text is
assembled from what pa68c writes; through C, the C compiler's assembly is moved the same way (a skip in the C text, or
at the head of the assembly, is taken up by the alignment of the loops behind it: the first form of this judge moved
nothing of a separate program through C, and its whole program four ways).  Each executable runs ROUNDS times, in turns, pinned
to one processor; the least over the grid and the rounds is a program's time, and the median over the grid is shown
beside it.  Both programs must print the same; the separate one may be at most 2 % (or 5 ms) slower.  Run it on a quiet
machine (under the heavy lock); it says what it measured in one table.
Usage: septime-check.py BUILD WORKLOADDIR [--engine native|c] [--switches "--opt"] [--cpu N] [--rounds 2] [--places 8]
       [--grid 4] [--only NAME,...] [--cells]"""
import argparse, os, re, shutil, sys, tempfile, threading, time, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
threading.stack_size(16 * 1024 * 1024)

def sh(cmd, cwd, limit=900):
    r = limited.run_limited(["bash", "-c", "ulimit -c 0; ulimit -s 8388608; " + cmd], limit, cwd=cwd)
    return r.returncode, r.stdout, r.stderr

def c_flags(s0):
    """the C compiler's switches of the build's wrapper pa68cc (its program's line)"""
    m = re.search(r'^\s*cc (.*?) -c "\$out\.c" -o "\$out\.o"', open(os.path.join(s0, "pa68cc")).read(), re.M)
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

def routine_label(text, asm, native, pattern):
    """of the routines whose comment in pa68c's text matches pattern, the label that stands first in the assembly (through
    C a routine may have been put in place in its caller and have none)"""
    labels = [f"\n# routine {n}: " if native else f"\nr{n}:\n" for n in re.findall((r"^# routine (\d+): " if native else r"/\* routine (\d+): ") + pattern, text, re.M)]
    found = sorted((asm.find(l), l) for l in labels if l in asm)
    return found[0][1] if found else None

def build(s0, rt, work, switches, separate, places, grid, native, cflags):
    """the program linked at every placement: the executables' names (program placement, module placement), or an error.
    The program's routine is moved by 8k bytes (k < places) and the modules' routines by 8j (j < grid): separately, a skip
    in front of the program's routine in its text and one in front of the first routine of every module's text; whole,
    a skip in front of the first routine of the modules (which stand before the program's) and one in front of the
    program's routine that makes its own move 8k again (mod 8 places).  A skip at the head of a text moves nothing
    through C: the C compiler aligns loops behind it"""
    mods = sorted(f for f in os.listdir(work) if f.endswith(".a68") and f != "main.a68")
    module_texts = []
    if separate:
        for m in mods:
            st, o, e = sh(f'"{s0}/pa68c" {"--native" if native else ""} --module {switches} -o {m[:-4]}.{"s" if native else "c"} {m}', work)
            if st != 0: return f"module {m}: {e.strip()[:300]}"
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
        st, o, e = sh(f'cc {cflags} -S prog.c -o prog.s', work)
        if st != 0: return f"program: cc -S: {e.strip()[:300]}"
        asm = open(os.path.join(work, "prog.s")).read()
        runtime = f'"{rt}/libpa68rt.a" "{rt}/libpa68sys.a"'; link_flags = cflags
    program = routine_label(text, asm, native, r"program at ")
    modules = routine_label(text, asm, native, r"\S+ \S* ?at (?:" + "|".join(re.escape(m) for m in mods) + r"):") if mods else None
    # (separately the objects the program's text names are the modules' own, assembled at their placements below)
    for j in range(grid):
        for name, mtext, mlabel in module_texts:
            open(os.path.join(work, f"{name}.{j}.s"), "w").write(skip_before(mtext, mlabel, j, False))
            st, o, e = sh(f"cc -c {name}.{j}.s -o {name}.{j}.o", work)
            if st != 0: return f"module {name} at placement {j}: {e.strip()[:300]}"
    exes = {}
    for k in range(places):
        for j in range(grid):
            if separate: moved = skip_before(asm, program, k, True)
            else: moved = skip_before(skip_before(asm, modules, j, False) if modules else asm, program, (k - j) % places, True)
            open(os.path.join(work, f"p{k}_{j}.s"), "w").write(moved)
            objs = " ".join(f'"{n}.{j}.o"' for n, _, _ in module_texts) if separate else ""
            others = " ".join(f'"{p}"' for p in objects if not separate)
            st, o, e = sh(f'cc -c p{k}_{j}.s -o p{k}_{j}.o && cc {link_flags} p{k}_{j}.o {objs} {others} {runtime} {" ".join("-l" + l for l in libs)} -lm -lpthread -ldl -o p{k}_{j}', work)
            if st != 0: return f"link at placement {k}, {j}: {e.strip()[:300]}"
            exes[(k, j)] = f"p{k}_{j}"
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
    a = ap.parse_args()
    s0 = os.path.join(os.path.abspath(a.build), "stage0"); rt = os.path.join(os.path.abspath(a.build), "rt")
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
            es = build(s0, rt, sep, a.switches, True, a.places, a.grid, native, cflags)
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
              f"({a.engine}, {a.switches or 'no switches'}, cpu {a.cpu}, least of {a.rounds} rounds at {a.places} x {a.grid} placements)")
        for name, bw, bs, mw, ms, sw, ss, ok in rows:
            print(f"{name:12} {bw:8.3f} {bs:9.3f} {bs / bw:6.3f}   ({mw:.3f}, {ms:.3f}; {sw:.3f}, {ss:.3f})   {'' if ok else 'SLOWER'}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print(f"septime-check: {sum(1 for r in rows if r[7])} of {len(dirs)} as fast ({a.engine}, {a.switches or 'no switches'})")
    sys.exit(1 if bad else 0)

main()
