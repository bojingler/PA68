#!/usr/bin/env python3
"""readycost-check.py --nc "PA68NC ..." [--table]: what an operation of ROWS and a sum of PARALLEL cost with nothing
attached (X172d: before its kernel an operation asks whether a device is ready, and offers it the work where one is;
plan/x172_design.md 7.2: a load and a branch an operation).  A program compiled natively, once plainly and once with the
optimiser, times at one worker the least of seven turns of
  plus1   100 000 sums x + y of rows of one element (ROWS), row values
  sum1    100 000 sum_real of a row of one element (PARALLEL), a row value
and the loop that sums a million reals from left to right, written in the program; each is bounded by a multiple of the
loop's time for an element (a call in elements of the loop).  Measured 2026-12-01 on X171c's commit (two rounds of the
three compilers interleaved, at a load of 25; the loop's element 2.48 ns):
                 before X172d        X172d's first form     as built        bound
     plain plus1   14.2  (35.3 ns)     17.1 to 17.3 (42.5)    15.2 to 15.3    16.5
     plain sum1     4.72 (11.7 ns)      6.19 to 6.22 (15.4)    5.22 to 5.41    5.8
     opt   plus1   13.2 to 13.3 (32.8)  15.2 to 15.4 (37.6)    15.8 to 16.1    17.5
     opt   sum1     2.70 (6.7 ns)       5.06 to 5.14 (12.5)    2.99 to 3.09    4.0
The first form declared the offer's row in the operator, whose zero pattern the native prologue writes by a call at
every entry, offered or not; as built the offer and the kernel behind a declined one stand in routines of their own.
With the optimiser the offer's routine is put in place in ROWS's operators and its slots with it (the roadmap: an inline
zero pattern); that bound holds the figure as it is (the first form fails the other three).  A failing bound names
the case and both times.  --table prints the ratios and passes."""
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

BOUNDS = {("plain", "plus1"): 16.5, ("plain", "sum1"): 5.8, ("opt", "plus1"): 17.5, ("opt", "sum1"): 4.0}
PROGRAM = r'''ACCESS PARALLEL, ROWS
BEGIN
  PROC (SHORT INT, REF [] INT) SHORT INT clock_gettime = NEST C "clock_gettime";
  PROC now = INT: BEGIN [1 : 2] INT t; VOID (clock_gettime (SHORT 1, t)); t[1] * 1000000000 + t[2] END;
  INT n = 1000000;
  REF [] REAL x = HEAP [1 : n] REAL;
  FOR i TO n DO x[i] := (i MOD 1000) / 7.0 OD;
  [] REAL xv = x;
  REAL sink := 0.0;
  PROC best = (PROC VOID f) INT: BEGIN INT b := 0; TO 7 DO INT t0 = now; f; INT d = now - t0; (b = 0 OR d < b | b := d) OD; b END;
  INT loop = best (VOID: BEGIN REAL s := 0.0; FOR i TO n DO s +:= xv[i] OD; sink +:= s END);
  [] REAL x1 = xv[1 : 1], y1 = xv[2 : 2];
  INT plus1 = best (VOID: TO 100000 DO sink +:= (x1 + y1)[1] OD);
  INT sum1 = best (VOID: TO 100000 DO sink +:= sum_real (x1) OD);
  print (("loop ", whole (loop, 0), " plus1 ", whole (plus1, 0), " sum1 ", whole (sum1, 0), " ", (sink > 0.0 | "+" | "-"), newline))
END
'''

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="readycost-", dir=os.environ.get("TMPDIR"))
    try:
        src = os.path.join(d, "cost.a68"); open(src, "w").write(PROGRAM)
        bad = 0
        for mode, flags in (("plain", []), ("opt", ["--opt"])):
            exe = os.path.join(d, "cost." + mode)
            r = run_limited(a.nc.split() + flags + [src, "-o", exe], 600, cwd=d)
            if r.returncode != 0: print("READYCOST FAIL the program does not compile (%s): %s" % (mode, r.stderr[-400:])); return 1
            times = {}
            for _ in range(5):   # the least of five runs of the program
                env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
                env["PA68_WORKERS"] = "1"
                r = run_limited(["taskset", "-c", "45", exe], 300, cwd=d, env=env)
                m = re.match(r"loop (\d+) plus1 (\d+) sum1 (\d+) \+", r.stdout)
                if r.returncode != 0 or not m: print("READYCOST FAIL the program (%s): %s %s" % (mode, r.returncode, (r.stdout + r.stderr)[-300:])); return 1
                for k, v in zip(("loop", "plus1", "sum1"), map(int, m.groups())): times[k] = min(times.get(k, v), v)
            element = times["loop"] / 1000000
            for k in ("plus1", "sum1"):
                ratio = times[k] / 100000 / element; bound = BOUNDS[(mode, k)]
                print("readycost: %-5s %-5s %7.2f ns a call, %6.2f elements of the loop's %.3f ns (bound %.1f)" % (mode, k, times[k] / 100000, ratio, element, bound))
                if ratio > bound and not a.table: bad += 1; print("READYCOST FAIL %s %s takes %.2f elements of the loop, more than %.1f" % (mode, k, ratio, bound))
        print("readycost: %d failures" % bad)
        return 1 if bad else 0
    finally:
        shutil.rmtree(d, ignore_errors=True)

if __name__ == "__main__":
    sys.exit(main())
