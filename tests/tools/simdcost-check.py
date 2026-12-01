#!/usr/bin/env python3
"""simdcost-check.py --nc "PA68NC ..." [--table]: what the runtime's vector kernels must save (X170c), against a plain loop
of the same program: a program compiled natively with the optimiser times, at one worker and at sixteen, the least of
seven turns of
  sum      sum_real of a million reals (PARALLEL: the leaves of its tree by the kernel)
  plus     x + y of two rows of a million reals (ROWS)
  count    count_char of a million characters (TEXTS)
and the loop that sums the million reals from left to right, written in the program, at one worker.  Each routine's
time is bounded by a fraction of that loop's (measured 2026-11-29, X170c against the build before, the loop 2.6 ms):
               one worker               sixteen workers
     sum       0.088 (before 0.761)     0.024 (before 0.073)
     plus      0.271 (before 1.374)     0.186 (the parallel loop: a million elements at sixteen workers; one kernel 0.283)
     count     0.014 (before 0.746)     0.014 (before 0.077)
The bounds lie between the two, so the build before fails five of them.  Plus at sixteen workers is the parallel loop
(the rule for long rows, which tests/tools/simd-check.py's program "policy" holds exactly), measured at 0.19 to 0.23:
its bound only keeps a declined call from costing much more than the loop it was.  A failing bound names the routine,
the workers and both times.  --table prints the ratios and passes."""
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

BOUNDS = {(1, "sum"): 0.25, (1, "plus"): 0.6, (1, "count"): 0.1, (16, "sum"): 0.05, (16, "plus"): 0.40, (16, "count"): 0.04,
          (1, "plus1"): 25.0, (1, "count1"): 13.5}   # (the short ones: a call in elements of the loop)
LENT = {"1": 2.5, "17": 1.3, "1024": 1.3}   # a sum of a row variable against a row value of its length: lent, the same (the build
# before, and lent here: 1.05 to 1.06 at one element alone); copied, 4.46 at one element and 2.73 at 1024 (the build the review
# of X170 read).  At one element a call is ten nanoseconds and load moves the ratio: 1.73 and 1.86 in two validations
# whose lanes ran beside it (load 43 to 50), so the bound there is 2.5, between that and the copy (X170d)
PROGRAM = r'''ACCESS PARALLEL, ROWS, TEXTS
BEGIN
  PROC (SHORT INT, REF [] INT) SHORT INT clock_gettime = NEST C "clock_gettime";
  PROC now = INT: BEGIN [1 : 2] INT t; VOID (clock_gettime (SHORT 1, t)); t[1] * 1000000000 + t[2] END;
  INT n = 1000000;
  REF [] REAL x = HEAP [1 : n] REAL, y = HEAP [1 : n] REAL; REF [] CHAR t = HEAP [1 : n] CHAR;
  FOR i TO n DO x[i] := (i MOD 1000) / 7.0; y[i] := i / 3.0; t[i] := (i MOD 7 = 0 | "a" | "b") OD;
  [] REAL xv = x, yv = y; [] CHAR tv = t;
  REAL sink := 0.0; INT count := 0;
  PROC best = (PROC VOID f) INT: BEGIN INT b := 0; TO 7 DO INT t0 = now; f; INT d = now - t0; (b = 0 OR d < b | b := d) OD; b END;
  INT loop = best (VOID: BEGIN REAL s := 0.0; FOR i TO n DO s +:= xv[i] OD; sink +:= s END);
  INT sum = best (VOID: sink +:= sum_real (xv));
  INT plus = best (VOID: sink +:= (xv + yv)[n]);
  INT cnt = best (VOID: count +:= count_char (tv, "a"));
  [] REAL x1 = xv[1 : 1], y1 = yv[1 : 1]; [] CHAR t1 = tv[7 : 7];
  COMMENT the sum of a row variable is lent its row (X83): it costs what the sum of a row value of the same length costs
    (the review of X170, F2: the leaves handed a trim to the kernel, and every call copied the variable) COMMENT
  [1 : 1] REAL v1; [1 : 17] REAL v17; [1 : 1024] REAL v1024;
  FOR i TO 1 DO v1[i] := xv[i] OD; FOR i TO 17 DO v17[i] := xv[i] OD; FOR i TO 1024 DO v1024[i] := xv[i] OD;
  [] REAL w1 = xv[1 : 1], w17 = xv[1 : 17], w1024 = xv[1 : 1024];
  INT var1 = best (VOID: TO 100000 DO sink +:= sum_real (v1) OD), val1 = best (VOID: TO 100000 DO sink +:= sum_real (w1) OD);
  INT var17 = best (VOID: TO 100000 DO sink +:= sum_real (v17) OD), val17 = best (VOID: TO 100000 DO sink +:= sum_real (w17) OD);
  INT var1024 = best (VOID: TO 10000 DO sink +:= sum_real (v1024) OD), val1024 = best (VOID: TO 10000 DO sink +:= sum_real (w1024) OD);
  INT plus1 = best (VOID: TO 100000 DO sink +:= (x1 + y1)[1] OD);
  INT cnt1 = best (VOID: TO 100000 DO count +:= count_char (t1, "a") OD);
  print (("loop ", whole (loop, 0), " sum ", whole (sum, 0), " plus ", whole (plus, 0), " count ", whole (cnt, 0),
          " plus1 ", whole (plus1, 0), " count1 ", whole (cnt1, 0), " var1 ", whole (var1, 0), " val1 ", whole (val1, 0),
          " var17 ", whole (var17, 0), " val17 ", whole (val17, 0), " var1024 ", whole (var1024, 0), " val1024 ", whole (val1024, 0),
          " ", (sink > 0.0 | "+" | "-"), whole (count, 0), newline))
END
'''

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="simdcost-")
    try:
        src = os.path.join(d, "cost.a68"); open(src, "w").write(PROGRAM); exe = os.path.join(d, "cost")
        r = run_limited(a.nc.split() + ["--opt", src, "-o", exe], 600, cwd=d)
        if r.returncode != 0: print("SIMDCOST FAIL the program does not compile: " + r.stderr[-400:]); return 1
        loop1 = None; bad = 0
        for workers in (1, 16):
            times = {}
            for _ in range(5):   # the least of five runs of the program
                r = run_limited(["taskset", "-c", "40-71", exe] if workers > 1 else ["taskset", "-c", "45", exe], 300, cwd=d, env=dict(os.environ, PA68_WORKERS=str(workers)))
                m = re.match(r"loop (\d+) sum (\d+) plus (\d+) count (\d+) plus1 (\d+) count1 (\d+) var1 (\d+) val1 (\d+) var17 (\d+) val17 (\d+) var1024 (\d+) val1024 (\d+)", r.stdout)
                if r.returncode != 0 or not m: print("SIMDCOST FAIL the program at %d workers: %s %s" % (workers, r.returncode, (r.stdout + r.stderr)[-300:])); return 1
                for k, v in zip(("loop", "sum", "plus", "count", "plus1", "count1", "var1", "val1", "var17", "val17", "var1024", "val1024"), map(int, m.groups())): times[k] = min(times.get(k, v), v)
            if workers == 1: loop1 = times["loop"]
            for k in ("sum", "plus", "count") + (("plus1", "count1") if workers == 1 else ()):
                ratio = times[k] / (loop1 if k[-1] != "1" else loop1 / 1000000 * 100000); bound = BOUNDS[(workers, k)]
                print("simdcost: %-5s at %2d workers: %8.3f ms, %.3f of the loop's %.3f ms (bound %.2f)" % (k, workers, times[k] / 1e6, ratio, loop1 / 1e6, bound))
                if ratio > bound and not a.table: bad += 1; print("SIMDCOST FAIL %s at %d workers takes %.3f of the loop, more than %.2f" % (k, workers, ratio, bound))
            if workers == 1:
                for n in ("1", "17", "1024"):
                    ratio = times["var" + n] / times["val" + n]
                    print("simdcost: sum_real of a row variable of %4s elements: %.3f of the sum of a row value (bound %.2f)" % (n, ratio, LENT[n]))
                    if ratio > LENT[n] and not a.table: bad += 1; print("SIMDCOST FAIL sum_real of a row variable of %s elements takes %.3f of a row value's: the variable is copied" % (n, ratio))
        print("simdcost: %d failures" % bad)
        return 1 if bad else 0
    finally:
        shutil.rmtree(d, ignore_errors=True)

if __name__ == "__main__":
    sys.exit(main())
