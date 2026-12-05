#!/usr/bin/env python3
"""vecsitescost-check.py --build S0 [--n N] [--ratio R]: what the pass VECSITES costs a compilation (the review of X177a,
F6: it was quadratic in the records of a site).  For each shape the program is written twice, with a vector generator
(VEC: the pass runs for its site) and with a heap generator in its place (HEAP: no site, the pass does not run), and both
are compiled natively by the stage-0 compiler in three rounds, one after the other in a round (the order turned every
round); the ratio of a round is formed, and its median over the rounds may be at most R (3) (X185: the least of either
compilation over the rounds may come from another moment).  The shapes, N statements each (800):

  straight    one row; each statement offers it to the library's sum and reads an element of it
  many_uses   the same, each statement in a loop of one turn that also writes an element
  many_sites  N rows, each written in a loop of its own and offered

The build before the repair (fe429b12) took 47.9 s for straight and 52.0 s for many_uses at 800 statements and 28 s for
many_sites, where the HEAP programs take half a second to a second and a half: it fails the bound by a factor of ten and
more; the repaired pass takes 0.9 to 1.8 times (2026-12-04).  The figures are measured beside
whatever else runs, so both programs of a shape are timed in one round and only their ratio is bounded."""
import argparse, os, shutil, statistics, sys, tempfile, time, threading
threading.stack_size(16 << 20)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

def program(shape, n, generator):
    lines = ["COMMENT vecsitescost-check.py: %s, %d statements, %s generators COMMENT" % (shape, n, generator), "ACCESS PARALLEL", "BEGIN",
             "  INT n = 8;", "  REAL s := 0.0;"]
    if shape == "straight":
        lines += ["  %s [1 : n] REAL a;" % generator, "  FOR i TO n DO a[i] := i OD;"]
        lines += ["  s +:= sum_real (a) + a[%d];" % (k % 8 + 1) for k in range(n)]
    elif shape == "many_uses":
        lines += ["  %s [1 : n] REAL a;" % generator, "  FOR i TO n DO a[i] := i OD;"]
        lines += ["  TO 1 DO s +:= sum_real (a); s +:= a[%d]; a[%d] := s / 1000.0 OD;" % (k % 8 + 1, (k + 3) % 8 + 1) for k in range(n)]
    else:
        for k in range(n):
            lines += ["  %s [1 : n] REAL v%d;" % (generator, k), "  FOR i TO n DO v%d[i] := i OD;" % k, "  s +:= sum_real (v%d);" % k]
    lines += ["  print ((fixed (s, 0, 2), newline))", "END"]
    return "\n".join(lines) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--n", type=int, default=800); ap.add_argument("--ratio", type=float, default=3.0)
    ap.add_argument("--shapes", default="straight,many_uses,many_sites")
    a = ap.parse_args()
    s0 = os.path.abspath(a.build)
    scratch = tempfile.mkdtemp(prefix="vecsitescost.", dir=os.environ.get("TMPDIR"))
    failures = []
    for shape in a.shapes.split(","):
        times = {"VEC": [], "HEAP": []}
        for g in times:
            open(os.path.join(scratch, "%s.%s.a68" % (shape, g)), "w").write(program(shape, a.n, g))
        rounds = []
        for turn in range(3):
            for g in (("VEC", "HEAP") if turn % 2 == 0 else ("HEAP", "VEC")):
                src = os.path.join(scratch, "%s.%s.a68" % (shape, g))
                t0 = time.monotonic()
                p = run_limited([os.path.join(s0, "pa68c"), "--native", "-o", os.path.join(scratch, "out.s"), src], 600, cwd=scratch)
                t = time.monotonic() - t0
                if p.returncode != 0:
                    failures.append("%s (%s): the compilation ended with %d: %s" % (shape, g, p.returncode, (p.stderr or "")[-300:]))
                    break
                times[g].append(t)
            if len(times["VEC"]) == len(times["HEAP"]) == turn + 1: rounds.append(times["VEC"][-1] / max(times["HEAP"][-1], 1e-6))
        if len(times["VEC"]) < 3 or len(times["HEAP"]) < 3: continue
        v, h = min(times["VEC"]), min(times["HEAP"]); ratio = statistics.median(rounds)
        verdict = "within" if ratio <= a.ratio else "BEYOND"
        print("vecsitescost: %-10s %d statements: %.2f times, the median of %d rounds (%s; the least times VEC %.2f s, HEAP %.2f s) (%s %.1f)"
              % (shape, a.n, ratio, len(rounds), " ".join("%.2f" % x for x in rounds), v, h, verdict, a.ratio))
        if ratio > a.ratio: failures.append("%s: the VEC program took %.1f times the HEAP program's time, the median of %d rounds (at most %.1f)" % (shape, ratio, len(rounds), a.ratio))
    shutil.rmtree(scratch, ignore_errors=True)
    if failures:
        print("\n".join(failures)); print("vecsitescost: %d failures" % len(failures)); return 1
    print("vecsitescost: the pass costs each shape at most %.1f times the compilation without sites" % a.ratio)
    return 0

if __name__ == "__main__":
    sys.exit(main())
