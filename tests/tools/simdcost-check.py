#!/usr/bin/env python3
"""simdcost-check.py --nc "PA68NC ..." [--table] [--runs N] [--raw FILE]: what the runtime's vector kernels must save
(X170c), against a plain loop of the same program: a program compiled natively with the optimiser times, at one worker
and at sixteen,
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
the workers and both times.
(X178) A long row's case is timed seven times in a row and the least taken, as before (its rows then lie in the caches
of the workers that read them); the cases of a call, which a validation's lanes moved by half and more, are timed in
rounds, each once a round next to the loop and to each other, and of a run the least of each over its rounds is taken.
The ratios are formed within a run (the loop of the run, at sixteen workers too) and the check takes the median of each
over five runs: what a ratio compares saw the same machine and the same processor, and a run out of the common either
way does not decide.  The program runs where the tool may run: pinned to a fixed processor
it met the lanes of a validation there, and the sum of a row variable of one element read 1.73 and 1.86 of a row
value's (1.05 alone).  The lent rows, measured 2026-12-04 on 00a20c0 with this tool (the median of five runs;
the range over the tool's own runs), alone, beside a validation of the tree (plan/scratch/x178/proof.sh:
build/validation/x178/proof2, 61 runs, the machine's load 15 to 38), and with the variable copied at every call (the
kernels lend nothing: plan/scratch/x178/b/srcdefect.sh lend_nothing; alone and beside):
                     alone            beside a validation   copied              bound   (before)
     1 element       1.053 to 1.073   0.402 to 1.093        2.393 to 3.742      1.6     2.5
     17 elements     0.996 to 1.013   0.984 to 1.027        1.108 to 1.181      1.3     1.3
     1024 elements   0.995 to 1.010   0.987 to 1.012        2.796 to 3.481      1.3     1.3
The copy at one element now costs less than when the bound was set (4.46 then): the bound of 2.5 had come to let it
pass.  At 17 elements the copy is a tenth, which no bound tells from the noise: the two others catch it.  One run of
the tool beside the validation read 0.40 at one element (the sum of a row value two and a half times slower in at
least three of its five runs; not found why): the bound at 1024 elements, which read 0.99 to 1.01 throughout, catches
the copy whatever the one-element figure does.  The long rows beside the validation: sum 0.088 to 0.095 at one worker
and 0.026 to 0.042 at sixteen (without the kernel 0.74 and 0.073 and more), plus up to 0.48 and 0.32, count up to 0.021.
--table prints the ratios and passes; --raw FILE keeps every round's times."""
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

BOUNDS = {(1, "sum"): 0.25, (1, "plus"): 0.6, (1, "count"): 0.1, (16, "sum"): 0.05, (16, "plus"): 0.40, (16, "count"): 0.04,
          (1, "plus1"): 25.0, (1, "count1"): 13.5}   # (the short ones: a call in elements of the loop)
LENT = {"1": 1.6, "17": 1.3, "1024": 1.3}   # a sum of a row variable against a row value of its length
ROUNDS = 15
LONG = ("loop", "sum", "plus", "count")   # (the line "long": each the least of seven turns in a row)
CASES = ("rloop", "plus1", "count1", "var1", "val1", "var17", "val17", "var1024", "val1024")   # (a line "round" each round)
PROGRAM = r'''ACCESS PARALLEL, ROWS, TEXTS
BEGIN
  PROC (SHORT INT, REF [] INT) SHORT INT clock_gettime = NEST C "clock_gettime";
  PROC now = INT: BEGIN [1 : 2] INT t; VOID (clock_gettime (SHORT 1, t)); t[1] * 1000000000 + t[2] END;
  INT n = 1000000;
  REF [] REAL x = HEAP [1 : n] REAL, y = HEAP [1 : n] REAL; REF [] CHAR t = HEAP [1 : n] CHAR;
  FOR i TO n DO x[i] := (i MOD 1000) / 7.0; y[i] := i / 3.0; t[i] := (i MOD 7 = 0 | "a" | "b") OD;
  [] REAL xv = x, yv = y; [] CHAR tv = t;
  REAL sink := 0.0; INT count := 0;
  PROC time = (PROC VOID f) INT: BEGIN INT t0 = now; f; now - t0 END;
  [] REAL x1 = xv[1 : 1], y1 = yv[1 : 1]; [] CHAR t1 = tv[7 : 7];
  COMMENT the sum of a row variable is lent its row (X83): it costs what the sum of a row value of the same length costs
    (the review of X170, F2: the leaves handed a trim to the kernel, and every call copied the variable) COMMENT
  [1 : 1] REAL v1; [1 : 17] REAL v17; [1 : 1024] REAL v1024;
  FOR i TO 1 DO v1[i] := xv[i] OD; FOR i TO 17 DO v17[i] := xv[i] OD; FOR i TO 1024 DO v1024[i] := xv[i] OD;
  [] REAL w1 = xv[1 : 1], w17 = xv[1 : 17], w1024 = xv[1 : 1024];
  COMMENT the long rows: each case timed seven times in a row, the least taken (its rows lie in the caches of the
    workers that read them, which are awake); the cases of a call, which a validation's lanes beside them moved by
    half and more, in rounds: each once a round, next to the loop and to each other COMMENT
  PROC best = (PROC VOID f) INT: BEGIN INT b := 0; TO 7 DO INT d = time (f); (b = 0 OR d < b | b := d) OD; b END;
  INT loop = best (VOID: BEGIN REAL s := 0.0; FOR i TO n DO s +:= xv[i] OD; sink +:= s END);
  INT sum = best (VOID: sink +:= sum_real (xv));
  INT plus = best (VOID: sink +:= (xv + yv)[n]);
  INT cnt = best (VOID: count +:= count_char (tv, "a"));
  print (("long ", whole (loop, 0), " ", whole (sum, 0), " ", whole (plus, 0), " ", whole (cnt, 0), newline));
  TO ROUNDS DO
    INT loop = time (VOID: BEGIN REAL s := 0.0; FOR i TO n DO s +:= xv[i] OD; sink +:= s END);
    INT plus1 = time (VOID: TO 100000 DO sink +:= (x1 + y1)[1] OD);
    INT cnt1 = time (VOID: TO 100000 DO count +:= count_char (t1, "a") OD);
    INT var1 = time (VOID: TO 100000 DO sink +:= sum_real (v1) OD), val1 = time (VOID: TO 100000 DO sink +:= sum_real (w1) OD);
    INT var17 = time (VOID: TO 100000 DO sink +:= sum_real (v17) OD), val17 = time (VOID: TO 100000 DO sink +:= sum_real (w17) OD);
    INT var1024 = time (VOID: TO 10000 DO sink +:= sum_real (v1024) OD), val1024 = time (VOID: TO 10000 DO sink +:= sum_real (w1024) OD);
    print (("round ", whole (loop, 0), " ", whole (plus1, 0), " ", whole (cnt1, 0), " ", whole (var1, 0), " ", whole (val1, 0), " ",
            whole (var17, 0), " ", whole (val17, 0), " ", whole (var1024, 0), " ", whole (val1024, 0), newline))
  OD;
  print (((sink > 0.0 | "+" | "-"), whole (count, 0), newline))
END
'''.replace("ROUNDS", str(ROUNDS))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--table", action="store_true")
    ap.add_argument("--runs", type=int, default=5, help="runs of the program at each number of workers (the median of their ratios is taken)")
    ap.add_argument("--raw", help="a file to which every round's times are added")
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="simdcost-")
    try:
        src = os.path.join(d, "cost.a68"); open(src, "w").write(PROGRAM); exe = os.path.join(d, "cost")
        r = run_limited(a.nc.split() + ["--opt", src, "-o", exe], 600, cwd=d)
        if r.returncode != 0: print("SIMDCOST FAIL the program does not compile: " + r.stderr[-400:]); return 1
        bad = 0
        for workers in (1, 16):
            ratios = {}   # (each ratio of every run, with the run's times)
            for run in range(a.runs):
                r = run_limited([exe], 300, cwd=d, env=dict(os.environ, PA68_WORKERS=str(workers)))
                long = re.search(r"^long " + " ".join([r"(\d+)"] * len(LONG)) + "$", r.stdout, re.M)
                rounds = re.findall(r"^round " + " ".join([r"(\d+)"] * len(CASES)) + "$", r.stdout, re.M)
                if r.returncode != 0 or not long or len(rounds) != ROUNDS or not re.search(r"^\+\d+$", r.stdout, re.M):
                    print("SIMDCOST FAIL the program at %d workers: %s %s" % (workers, r.returncode, (r.stdout + r.stderr)[-300:])); return 1
                if a.raw: open(a.raw, "a").write("%d %d long %s\n" % (workers, run, " ".join(long.groups())) + "".join("%d %d round %s\n" % (workers, run, " ".join(t)) for t in rounds))
                times = {}
                for names, t in [(LONG, long.groups())] + [(CASES, t) for t in rounds]:
                    for k, v in zip(names, map(int, t)): times[k] = min(times.get(k, v), v)
                # (ratios of one run: what one process did; a call's cases against the loop of their rounds)
                for k in ("sum", "plus", "count") + (("plus1", "count1") if workers == 1 else ()):
                    loop = times["loop"] if k[-1] != "1" else times["rloop"] / 1000000 * 100000
                    ratios.setdefault(k, []).append((times[k] / loop, times[k], loop))
                for n in (("1", "17", "1024") if workers == 1 else ()):
                    ratio = times["var" + n] / times["val" + n]
                    ratios.setdefault(n, []).append((ratio, 0, 0))
            for k in ("sum", "plus", "count") + (("plus1", "count1") if workers == 1 else ()):
                ratio, t, loop = sorted(ratios[k])[len(ratios[k]) // 2]; bound = BOUNDS[(workers, k)]   # (the median run)
                print("simdcost: %-5s at %2d workers: %8.3f ms, %.3f of the loop's %.3f ms (bound %.2f)" % (k, workers, t / 1e6, ratio, (loop if k[-1] != "1" else loop * 10) / 1e6, bound))
                if ratio > bound and not a.table: bad += 1; print("SIMDCOST FAIL %s at %d workers takes %.3f of the loop, more than %.2f" % (k, workers, ratio, bound))
            for n in (("1", "17", "1024") if workers == 1 else ()):
                ratio = sorted(ratios[n])[len(ratios[n]) // 2][0]
                print("simdcost: sum_real of a row variable of %4s elements: %.3f of the sum of a row value (bound %.2f)" % (n, ratio, LENT[n]))
                if ratio > LENT[n] and not a.table: bad += 1; print("SIMDCOST FAIL sum_real of a row variable of %s elements takes %.3f of a row value's: the variable is copied" % (n, ratio))
        print("simdcost: %d failures" % bad)
        return 1 if bad else 0
    finally:
        shutil.rmtree(d, ignore_errors=True)

if __name__ == "__main__":
    sys.exit(main())
