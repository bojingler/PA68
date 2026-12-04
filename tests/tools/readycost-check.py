#!/usr/bin/env python3
"""readycost-check.py --nc "PA68NC ..." [--table] [--runs N] [--raw FILE]: what an operation of ROWS and a sum of PARALLEL
cost with nothing attached (X172d: before its kernel an operation asks whether a device is ready, and offers it the work
where one is; plan/x172_design.md 7.2: a load and a branch an operation).  A program compiled natively, once plainly and
once with the optimiser, times at one worker
  plus1   100 000 sums x + y of rows of one element (ROWS), row values
  sum1    100 000 sum_real of a row of one element (PARALLEL), a row value
and the loop that sums a million reals from left to right, written in the program; each is bounded by a multiple of the
loop's time for an element (a call in elements of the loop).
(X178) The program times the three in rounds, one after the other in every round; of a run the least time of each over
its rounds is taken and the ratios are formed, and the check takes the median of each ratio over five runs: the three
see the same machine, the first rounds, in which plus1 still takes fresh pages for the rows it makes (two elements of
the loop more), drop out, a ratio never mixes two processes, and a run that is out of the common either way does not
decide.  Runs differ: a loop's element read 2.36 ns in some and 2.65 in most (the processor a run gets, the place of
its storage), and divided into another run's call it made plus1 15.69 beside a validation; the ratios of single runs
beside one ran from 12.8 to 15.0 for plus1 clean and from 13.3 to 16.9 for X172d's first form, their medians 13.9 and
16.1.  It runs where the tool may run: pinned to a
fixed processor it met the lanes of a validation there and read 20.66 for plus1 where it reads 15 alone, and in rounds
but pinned still up to 18.61 (plain plus1) and 21.96 (opt plus1) with the machine's other work beside it.  Measured
2026-12-04 on 00a20c0 with this tool (the median of five runs; the range over the tool's own runs), alone, beside a
validation of the tree (plan/scratch/x178/proof.sh: build/validation/x178/proof2, 61 runs, the machine's load 15 to 39),
and with X172d's first form (the offer's row declared in the operator and in sum_real, whose zero pattern the native
prologue writes by a call at every entry, offered or not; plan/scratch/x178/b/plant_lib.py first_form; alone and beside):
                 alone            beside a validation   the first form      bound      (X172d's bounds)
     plain plus1   14.05 to 14.59   13.73 to 14.51        15.83 to 16.79      15.2       16.5
     plain sum1     5.35 to 5.38     5.28 to 5.45          6.23 to 6.54        5.8        5.8
     opt   plus1   13.98 to 14.67   13.99 to 14.80        14.09 to 14.92      17.5       17.5
     opt   sum1     2.96 to 3.03     2.97 to 3.08          5.08 to 5.24        4.0        4.0
X172d's own table had the first rounds in it (plain plus1 15.2 alone, the first form 17.1), hence the lower bounds.
With the optimiser the offer's routine is put in place in ROWS's operators and its slots with it (the roadmap: an inline
zero pattern), so the first form changes nothing there: that bound holds the figure as it is.  A failing bound names the
case and both times.  --table prints the ratios and passes; --raw FILE keeps every round's times."""
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

BOUNDS = {("plain", "plus1"): 15.2, ("plain", "sum1"): 5.8, ("opt", "plus1"): 17.5, ("opt", "sum1"): 4.0}
ROUNDS = 21
PROGRAM = r'''ACCESS PARALLEL, ROWS
BEGIN
  PROC (SHORT INT, REF [] INT) SHORT INT clock_gettime = NEST C "clock_gettime";
  PROC now = INT: BEGIN [1 : 2] INT t; VOID (clock_gettime (SHORT 1, t)); t[1] * 1000000000 + t[2] END;
  INT n = 1000000;
  REF [] REAL x = HEAP [1 : n] REAL;
  FOR i TO n DO x[i] := (i MOD 1000) / 7.0 OD;
  [] REAL xv = x;
  REAL sink := 0.0;
  PROC time = (PROC VOID f) INT: BEGIN INT t0 = now; f; now - t0 END;
  [] REAL x1 = xv[1 : 1], y1 = xv[2 : 2];
  TO ROUNDS DO
    INT loop = time (VOID: BEGIN REAL s := 0.0; FOR i TO n DO s +:= xv[i] OD; sink +:= s END);
    INT plus1 = time (VOID: TO 100000 DO sink +:= (x1 + y1)[1] OD);
    INT sum1 = time (VOID: TO 100000 DO sink +:= sum_real (x1) OD);
    print (("round ", whole (loop, 0), " ", whole (plus1, 0), " ", whole (sum1, 0), newline))
  OD;
  print (((sink > 0.0 | "+" | "-"), newline))
END
'''.replace("ROUNDS", str(ROUNDS))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--table", action="store_true")
    ap.add_argument("--runs", type=int, default=5, help="runs of each program (the median of their ratios is taken)")
    ap.add_argument("--raw", help="a file to which every round's times are added")
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="readycost-", dir=os.environ.get("TMPDIR"))
    try:
        src = os.path.join(d, "cost.a68"); open(src, "w").write(PROGRAM)
        bad = 0
        for mode, flags in (("plain", []), ("opt", ["--opt"])):
            exe = os.path.join(d, "cost." + mode)
            r = run_limited(a.nc.split() + flags + [src, "-o", exe], 600, cwd=d)
            if r.returncode != 0: print("READYCOST FAIL the program does not compile (%s): %s" % (mode, r.stderr[-400:])); return 1
            ratios = {}   # (each ratio of every run, with the run's call and loop element)
            for run in range(a.runs):
                env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
                env["PA68_WORKERS"] = "1"
                r = run_limited([exe], 300, cwd=d, env=env)
                rounds = re.findall(r"^round (\d+) (\d+) (\d+)$", r.stdout, re.M)
                if r.returncode != 0 or len(rounds) != ROUNDS or not r.stdout.rstrip().endswith("+"):
                    print("READYCOST FAIL the program (%s): %s %s" % (mode, r.returncode, (r.stdout + r.stderr)[-300:])); return 1
                if a.raw: open(a.raw, "a").write("".join("%s %d round %s\n" % (mode, run, " ".join(t)) for t in rounds))
                times = {}
                for t in rounds:
                    for k, v in zip(("loop", "plus1", "sum1"), map(int, t)): times[k] = min(times.get(k, v), v)
                for k in ("plus1", "sum1"):   # (a ratio of one run: what one process on one processor did)
                    ratio = times[k] / 100000 / (times["loop"] / 1000000)
                    ratios.setdefault(k, []).append((ratio, times[k] / 100000, times["loop"] / 1000000))
            for k in ("plus1", "sum1"):
                ratio, call, element = sorted(ratios[k])[len(ratios[k]) // 2]; bound = BOUNDS[(mode, k)]   # (the median run)
                print("readycost: %-5s %-5s %7.2f ns a call, %6.2f elements of the loop's %.3f ns (bound %.1f; the median of %d runs, %.2f to %.2f)"
                      % (mode, k, call, ratio, element, bound, len(ratios[k]), min(ratios[k])[0], max(ratios[k])[0]))
                if ratio > bound and not a.table: bad += 1; print("READYCOST FAIL %s %s takes %.2f elements of the loop, more than %.1f" % (mode, k, ratio, bound))
        print("readycost: %d failures" % bad)
        return 1 if bad else 0
    finally:
        shutil.rmtree(d, ignore_errors=True)

if __name__ == "__main__":
    sys.exit(main())
