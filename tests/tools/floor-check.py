#!/usr/bin/env python3
"""floor-check.py --build BUILD --floor N --programs "NAME..." [--stage1 NAME...] [--keep DIR] [--remake MAKE]

The start check of a build (X170b, D105; rt/c/pa68start.c): every program of the bootstrap stage (--programs, the
Makefile's PROGRAMS), the stage-1 tools named by --stage1 (none in make check, where a lane beside it may be linking
them: a program compiled natively is linked as they are), and a program compiled natively and one compiled through
C by the build's wrappers, are run with the processor's level as found and as lowered by PA68_ISA. In a build made for
x86-64-v4 (--floor 3) or x86-64-v3 (2) a program run with PA68_ISA below that level ends with status 70, writes nothing
on the standard output and one line on the standard error, which names the build's level, the level this processor is
at (read apart, from the kernel's flags in /proc/cpuinfo) and the level PA68_ISA takes it for; at the build's level and
above it runs as ever.
In a baseline build (--floor 0) every program runs whatever PA68_ISA says. The tools are run with --version (status 0);
the two programs print a line, which must come out where they run; the run wrappers (pa68nrun, pa68crun, pa68jrun)
run the program from its text, and below the build's level end with the compiler's status 70 and its line. On this machine the check can fire only through
PA68_ISA: what an older processor does is told by the scan of the objects (tests/tools/baseline-check.py), to which
--keep DIR leaves the two programs (hello.n, hello.c: they link the runtime as every program does).

With --remake MAKE the build directory's objects are asked whether they would be made again for the other level: `make
-n` with the other PA68_MARCH must name a compilation of every object of stage0 and of the runtime, the Rust layer
and the start check (the stamps $(S0)/flags and $(RT)/flags: a build directory made again with another level must
not keep an object of the first).

With --lower "LEVEL..." --floor N alone it says whether LEVEL... are the levels a build can be made for (PA68_MARCH)
below level N, each once: the builds check-baseline makes beside a build (the Makefile's LOWER_LEVELS)."""
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

NAMES = {0: "the x86-64 baseline", 1: "x86-64-v2", 2: "x86-64-v3", 3: "x86-64-v4"}
ASKED = {"sse2": 0, "sse4": 1, "avx2": 2, "avx512": 3}
MARCHES = {"x86-64": 0, "x86-64-v3": 2, "x86-64-v4": 3}   # the values of PA68_MARCH and their levels (D105)
BUILT = {3: "x86-64-v4 (AVX-512 F, BW, CD, DQ and VL, and the system's state of their registers)",
         2: "x86-64-v3 (AVX2, BMI2, FMA and the system's AVX state)"}

def cpuinfo_level():
    """the level by the kernel's flags, which it lists only where it has enabled their state"""
    for line in open("/proc/cpuinfo"):
        if not line.startswith("flags"): continue
        f = set(line.split(":", 1)[1].split())
        v2 = {"pni", "ssse3", "sse4_1", "sse4_2", "popcnt", "cx16", "lahf_lm"} <= f
        v3 = v2 and {"avx", "avx2", "bmi1", "bmi2", "fma", "f16c", "abm", "movbe", "xsave"} <= f
        v4 = v3 and {"avx512f", "avx512bw", "avx512cd", "avx512dq", "avx512vl"} <= f
        return 3 if v4 else 2 if v3 else 1 if v2 else 0
    raise SystemExit("floor-check: /proc/cpuinfo has no flags")

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    ap.add_argument("--build"); ap.add_argument("--floor", type=int, required=True)
    ap.add_argument("--keep", default=None); ap.add_argument("--programs"); ap.add_argument("--stage1", nargs="*", default=[])
    ap.add_argument("--remake", default=None); ap.add_argument("--lower", default=None)
    a = ap.parse_args()
    if a.lower is not None:
        want = sorted(m for m, n in MARCHES.items() if n < a.floor)
        got = a.lower.split()
        if sorted(got) != want or len(set(got)) != len(got):
            print(f"FLOOR FAIL a build for level {a.floor} makes the builds {got or 'none'} beside it; the levels below it are {want or 'none'}")
            return 1
        print(f"floor: a build for level {a.floor} makes the builds below it beside it: {', '.join(got) or 'none'}")
        return 0
    if a.build is None or a.programs is None: ap.error("--build and --programs are needed")
    s0 = os.path.join(a.build, "stage0")
    found = cpuinfo_level()
    if found < a.floor: raise SystemExit(f"floor-check: this processor is at {NAMES[found]}, below the build's level: nothing can be run")
    scratch = tempfile.mkdtemp(prefix="floor-check-")
    bad, runs = [], 0
    try:
        src = os.path.join(scratch, "hello.a68")
        open(src, "w").write('BEGIN print (("start passed", newline)) END\n')
        cases = [(os.path.join(s0, p), ["--version"], None) for p in a.programs.split()]
        cases += [(os.path.join(a.build, "stage1", p), ["--version"], None) for p in a.stage1]
        for wrapper, suffix in (("pa68nc", "n"), ("pa68cc", "c")):
            exe = os.path.join(scratch, "hello." + suffix)
            r = run_limited([os.path.join(s0, wrapper), src, "-o", exe], 600, cwd=scratch)
            if r.returncode != 0: bad.append(f"{wrapper} hello.a68: status {r.returncode}: {r.stderr[-300:]}"); continue
            cases.append((exe, [], "start passed\n"))
            if a.keep: os.makedirs(a.keep, exist_ok=True); shutil.copy(exe, os.path.join(a.keep, os.path.basename(exe)))
        # the run wrappers: a program compiled and run, whose compiler ends at the start check below the build's level
        # (they made of its 70 the 3 of a refused program until the review of X170, F6)
        cases += [(os.path.join(s0, w), [src], "start passed\n") for w in ("pa68nrun", "pa68crun", "pa68jrun")]
        for prog, args, output in cases:
            for value in (None, "avx512", "avx2", "sse4", "sse2"):
                env = {k: v for k, v in os.environ.items() if k != "PA68_ISA"}
                if value is not None: env["PA68_ISA"] = value
                level = min(found, ASKED[value]) if value else found
                r = run_limited([prog] + args, 120, env=env, cwd=scratch)
                runs += 1
                what = f"{os.path.relpath(prog, a.build) if prog.startswith(a.build) else os.path.basename(prog)} under PA68_ISA={value or ''}"
                if level >= a.floor:
                    if r.returncode != 0: bad.append(f"{what}: status {r.returncode}, not 0: {r.stderr[-300:]}")
                    elif output is not None and r.stdout != output: bad.append(f"{what}: wrote {r.stdout[:80]!r}")
                    continue
                want = (f"pa68: error F-implementation: this PA/68 was built for {BUILT[a.floor]}; "
                        f"this processor is at {NAMES[found]}" + (f", taken for {NAMES[level]} by PA68_ISA={value}" if level < found else "") + "\n")
                if r.returncode != 70: bad.append(f"{what}: status {r.returncode}, not 70")
                if r.stdout != "": bad.append(f"{what}: wrote {r.stdout[:80]!r} on the standard output")
                if r.stderr != want: bad.append(f"{what}: said {r.stderr[:300]!r}, not {want!r}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    if a.remake:
        other = "x86-64" if a.floor >= 2 else "x86-64-v4"
        r = run_limited([a.remake, "-n", "O=" + a.build, "PA68_MARCH=" + other, "all"], 600)
        if r.returncode != 0: bad.append(f"make -n PA68_MARCH={other}: status {r.returncode}: {r.stderr[-300:]}")
        made = set(re.findall(r"-o (\S+\.(?:o|a))(?:\s|$)", r.stdout)) | ({os.path.join(a.build, "rt", "libpa68sys.a")} if "cargo build" in r.stdout else set())
        wanted = [os.path.join(d, f) for d in (s0, os.path.join(a.build, "rt")) for f in sorted(os.listdir(d)) if f.endswith(".o") and not f.endswith("_test.o")]
        wanted += [os.path.join(a.build, "rt", "libpa68sys.a")]
        kept = [w for w in wanted if w not in made]
        for w in kept: bad.append(f"made for {other} in the same build directory, {os.path.relpath(w, a.build)} would be kept")
        print(f"floor: for {other} in this build directory {len(wanted) - len(kept)} of {len(wanted)} objects would be made again")
    for b in bad: print("FLOOR FAIL " + b)
    print(f"floor: level {a.floor}, this processor {NAMES[found]}, {runs} runs, {len(bad)} failures")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
