#!/usr/bin/env python3
"""What a map costs against its scalar loop (X171): bounds on the ratio of the times.

A map (a FOR loop whose turns are independent, OPT.map_classes) is written by the native emitter with a packed fast
path in front of the scalar loop (AMDMAPS): SSE2, AVX2 or AVX-512 by the level.  No output shows that the path is
taken or what it gains: this check times the map `y[i] := a * x[i] + b` over two local rows of REAL against its
scalar twin, the same loop with a WHILE TRUE part (which makes it no map: the body branches), at a long length and
at the shortest.  Each program does 5e7 turns in all; it and a program that only sets up are started in rounds, one
after the other in a round (the order turned every round), the setup's time of the round taken off the other two, and
the ratio scalar / packed of the round formed (X185: the least time of each over the rounds, the setup's subtracted, may
come from other moments).  Bounded is the median of that ratio over the rounds:
- at 1024 elements at least LONG_RATIO (measured on Zen 5: about 19 at AVX2, 10 at SSE2, 28 at AVX-512; the build
  before X171 has 1.0: the check fails there);
- at one element at least SHORT_RATIO: a map with fewer turns than lanes takes the narrow form, one turn a step in
  registers, and must not be slower than the scalar loop (measured: about 1.5).
The text of the map program must announce the packed form and the twin's must not: otherwise the comparison says
nothing.  Usage: mapcost-check.py --nc "PA68NC ..." --pa68c "PA68C --native ..." [--runs N] [--show]"""
import argparse, os, statistics, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
from limited import run_limited

LONG_RATIO = 4.0
SHORT_RATIO = 1.1
TURNS = 50000000

TEXT = """BEGIN
  INT n = {n}, reps = {reps};
  [1 : n] REAL x, y;
  FOR i TO n DO x[i] := 0.5; y[i] := 0.0 OD;
  REAL a = 1.5, b = 0.25;
  {loop}
  print ((fixed (y[n], 0, 2), new_line))
END
"""
LOOPS = {"map": "TO reps DO FOR i TO n DO y[i] := a * x[i] + b OD OD;",
         "scalar": "TO reps DO FOR i TO n WHILE TRUE DO y[i] := a * x[i] + b OD OD;",
         "setup": "y[n] := 1.0;"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--pa68c", required=True)
    ap.add_argument("--runs", type=int, default=7); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        for n in (1024, 1):
            exes = {}
            for kind, loop in LOOPS.items():
                src = os.path.join(d, f"{kind}{n}.a68"); exe = os.path.join(d, f"{kind}{n}")
                open(src, "w").write(TEXT.format(n=n, reps=TURNS // n, loop=loop))
                p = run_limited(a.nc.split() + [src, "-o", exe], 600)
                if p.returncode != 0: print(f"MAPCOST FAIL: {kind} at {n}: the compilation failed\n{p.stderr[:400]}"); sys.exit(1)
                if kind != "setup":
                    s = os.path.join(d, f"{kind}{n}.s")
                    p = run_limited(a.pa68c.split() + ["-o", s, src], 600)
                    # the program's own map: the prelude has maps of its own, so the map must stand at the program's loop
                    lines = open(s).read().split("\n") if os.path.exists(s) else []
                    own = False
                    for i, l in enumerate(lines):
                        if l.startswith("# X171 a map, packed") and any((f"{kind}{n}.a68:6:" in lines[j]) for j in range(max(0, i - 6), i)): own = True
                    if own != (kind == "map"):
                        print(f"MAPCOST FAIL: the {kind} program at {n} is " + ("packed" if own else "not packed") + ": the comparison says nothing"); bad += 1
                exes[kind] = exe
            best = {k: None for k in exes}; rounds = []
            for j in range(a.runs):
                took = {}
                for kind in (list(exes) if j % 2 == 0 else list(exes)[::-1]):
                    t0 = time.perf_counter(); p = run_limited([exes[kind]], 120); t = time.perf_counter() - t0
                    if p.returncode != 0 or p.stdout.strip() != "1.00": print(f"MAPCOST FAIL: {kind} at {n}: status {p.returncode}, {p.stdout.strip()!r}"); sys.exit(1)
                    best[kind] = t if best[kind] is None else min(best[kind], t); took[kind] = t
                rounds.append(max(took["scalar"] - took["setup"], 1e-6) / max(took["map"] - took["setup"], 1e-6))
            setup = best["setup"]
            tm, ts = max(best["map"] - setup, 1e-6), max(best["scalar"] - setup, 1e-6)
            ratio = statistics.median(rounds); bound = LONG_RATIO if n > 1 else SHORT_RATIO
            line = (f"mapcost: {n} elements: ratio {ratio:.2f}, the median of {len(rounds)} rounds ({' '.join(f'{x:.2f}' for x in rounds)}; at the least "
                    f"packed {tm / TURNS * 1e9:.3f} ns a turn, scalar {ts / TURNS * 1e9:.3f}) (at least {bound})")
            if ratio < bound: print("MAPCOST FAIL: " + line); bad += 1
            else: print(line)
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
