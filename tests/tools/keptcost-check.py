#!/usr/bin/env python3
"""What a jump out of a call of a kept routine costs (X242, the review's F3).  The idiom of an event routine that jumps out
to a label of the program's clause, taken N times (the routine for value errors of stand out, called by a printf that
writes a value too wide, jumps back to the head of the program's loop), compiled natively and through C at N = 20 000
and N = 100 000.  Each program runs RUNS (3) times a round, the two sizes one after the other (the order turned every
round), and the ratio of the least times of a round is formed (100 000 over 20 000); its median over ROUNDS (5) rounds
is bounded (X185).  A cost in proportion to N gives five; the bound is ten.  Before the repair every such jump kept the
call it left and scanned every call the jumps before had left: 3.17 s at 100 000 natively where 0.10 s were the build
before's, a ratio of about twenty.

    keptcost-check.py --nc "PA68NC FLAGS" --cc "PA68CC FLAGS" [--bound B] [--rounds R] [--runs N]"""
import argparse, os, statistics, sys, tempfile, time
import limited
from limited import run_limited

SIZES = (20000, 100000)
TEXT = """BEGIN
  INT n := 0;
  on_value_error (stand_out, (REF FILE g) BOOL: GOTO again);
  again: n +:= 1;
  IF n < %d THEN printf (($ 1d $, 12)) FI;
  print ((whole (n, 0), newline))
END
"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--cc", required=True)
    ap.add_argument("--bound", type=float, default=10.0); ap.add_argument("--rounds", type=int, default=5); ap.add_argument("--runs", type=int, default=3)
    a = ap.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory(prefix="keptcost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        for what, compiler in (("native", a.nc), ("C", a.cc)):
            exes = {}
            for n in SIZES:
                src = os.path.join(tmp, "loop%d.a68" % n); exe = os.path.join(tmp, "loop%d_%s" % (n, what))
                with open(src, "w") as f: f.write(TEXT % n)
                r = run_limited(compiler.split() + [src, "-o", exe], 600, env=env)   # (from the tree: the prelude is named relatively)
                if r.returncode != 0:
                    print("KEPTCOST FAIL %s: the compilation of the loop of %d ended with %s: %s" % (what, n, r.returncode, r.stderr.strip()[-300:])); bad += 1; break
                exes[n] = exe
            if len(exes) != len(SIZES): continue
            rounds = []; least = {}; wrong = None
            for k in range(a.rounds):
                spent = {}
                for n in (SIZES if k % 2 == 0 else SIZES[::-1]):
                    for _ in range(a.runs):
                        t = time.perf_counter()
                        r = run_limited([exes[n]], 600, cwd=tmp, env=env)
                        dt = time.perf_counter() - t
                        if r.returncode != 0 or r.stdout.strip() != str(n):
                            wrong = "the loop of %d: status %s, %r %s" % (n, r.returncode, r.stdout.strip()[:40], r.stderr.strip()[-200:])
                        spent[n] = min(spent.get(n, dt), dt); least[n] = min(least.get(n, dt), dt)
                rounds.append(spent[SIZES[1]] / spent[SIZES[0]])
            if wrong:
                print("KEPTCOST FAIL %s: %s" % (what, wrong)); bad += 1; continue
            ratio = statistics.median(rounds)
            print("keptcost: %s: %.2f times from %d to %d turns, the median of %d rounds (%s; the least times %.3f s, %.3f s), at most %.2f"
                  % (what, ratio, SIZES[0], SIZES[1], len(rounds), " ".join("%.2f" % x for x in rounds), least[SIZES[0]], least[SIZES[1]], a.bound))
            if ratio > a.bound:
                print("KEPTCOST FAIL %s: the loop of %d turns takes %.2f times the loop of %d (at most %.2f): the calls a jump leaves are kept"
                      % (what, SIZES[1], ratio, SIZES[0], a.bound)); bad += 1
    limited.report_flakes()
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
