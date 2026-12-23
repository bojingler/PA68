#!/usr/bin/env python3
"""simdcost-check.py --nc "PA68NC ..." [--table]: what the runtime's vector kernels must save.

A leaf of a sum of PARALLEL, a map of ROWS and a search of TEXTS are given to a kernel of the runtime, and a library that
declines it, or copies the row on the way, computes the same.  A program compiled natively with the optimiser counts the
instructions (tests/tools/steps.py) of these calls at one worker, against a plain loop of its own over the same row:

  sum, plus, count     sum_real, x + y and count_char of ten thousand elements, an element;
  plus1, count1        x + y and count_char of one element, a call (the kernel must not make a short call dear);
  var and val          sum_real of a row variable against that of a row value of 1, 17 and 1024 elements: a variable is
                       lent, and a copy of it costs a call hundreds of instructions more, at every length.

Measured: the loop executes 56 instructions an element, sum 4.5, plus 1.5 and count 0.5; a call of plus1 1009 and one of
count1 262; a variable costs 12 more than a value at every length.  A library that declines the kernel of the sums
takes 53 instructions an element there; one that copies the variable takes 337, 358 and 835 more than for the value.

At sixteen workers the instructions of a call are spread over the threads.  What must hold there is the same: the kernels
are taken as often as at one worker, by the runtime's own count (PA68_VEC_VERBOSE=1), and the sum is the tree's tasks, by
the pool's (PA68_POOL_VERBOSE=1).  Which rows a map gives to its parallel loop instead of the kernel is the program
"policy" of tests/tools/simd-check.py.

--table prints the counts and passes."""
import argparse, os, re, sys, tempfile
import steps
from limited import run_limited

N = 10000; CALLS = 100
A_LOOP = {"sum": 0.35, "plus": 0.25, "count": 0.1}      # (an element, in elements of the program's own loop)
A_CALL = {"plus1": 1500, "count1": 500}                 # (instructions a call)
LENT = 60                                                 # (instructions a call: the variable's above the value's)
PROGRAM = steps.LINK + 'ACCESS PARALLEL, ROWS, TEXTS\nBEGIN\n' + steps.PROLOGUE + r'''  INT n = NN;
  REF [] REAL x = HEAP [1 : n] REAL, y = HEAP [1 : n] REAL; REF [] CHAR t = HEAP [1 : n] CHAR;
  FOR i TO n DO x[i] := (i MOD 1000) / 7.0; y[i] := i / 3.0; t[i] := (i MOD 7 = 0 | "a" | "b") OD;
  [] REAL xv = x, yv = y; [] CHAR tv = t;
  REAL sink := 0.0; INT found := 0;
  [] REAL x1 = xv[1 : 1], y1 = yv[1 : 1]; [] CHAR t1 = tv[7 : 7];
  [1 : 1] REAL v1; [1 : 17] REAL v17; [1 : 1024] REAL v1024;
  FOR i TO 1 DO v1[i] := xv[i] OD; FOR i TO 17 DO v17[i] := xv[i] OD; FOR i TO 1024 DO v1024[i] := xv[i] OD;
  [] REAL w1 = xv[1 : 1], w17 = xv[1 : 17], w1024 = xv[1 : 1024];
  TO 2 DO
    count ("nothing", VOID: SKIP);
    count ("loop", VOID: BEGIN REAL s := 0.0; FOR i TO n DO s +:= xv[i] OD; sink +:= s END);
    count ("sum", VOID: sink +:= sum_real (xv));
    count ("plus", VOID: sink +:= (xv + yv)[n]);
    count ("count", VOID: found +:= count_char (tv, "a"));
    count ("plus1", VOID: TO CALLS DO sink +:= (x1 + y1)[1] OD);
    count ("count1", VOID: TO CALLS DO found +:= count_char (t1, "a") OD);
    count ("var1", VOID: TO CALLS DO sink +:= sum_real (v1) OD); count ("val1", VOID: TO CALLS DO sink +:= sum_real (w1) OD);
    count ("var17", VOID: TO CALLS DO sink +:= sum_real (v17) OD); count ("val17", VOID: TO CALLS DO sink +:= sum_real (w17) OD);
    count ("var1024", VOID: TO CALLS DO sink +:= sum_real (v1024) OD); count ("val1024", VOID: TO CALLS DO sink +:= sum_real (w1024) OD)
  OD;
  print (((sink > 0.0 | "+" | "-"), whole (found, 0), newline))
END
'''.replace("CALLS", str(CALLS)).replace("NN", str(N))
WANT = "+%d" % (2 * (N // 7 + CALLS))
LONG = r'''ACCESS PARALLEL, TEXTS
BEGIN
  INT n = 1000000; INT which; read (which);
  REF [] REAL x = HEAP [1 : n] REAL; REF [] CHAR t = HEAP [1 : n] CHAR;
  FOR i TO n DO x[i] := i MOD 8; t[i] := (i MOD 7 = 0 | "a" | "b") OD;
  [] REAL xv = x; [] CHAR tv = t;
  print ((whole ((which = 1 | ENTIER sum_real (xv) | count_char (tv, "a")), 0), newline))
END
'''

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--table", action="store_true")
    a = ap.parse_args(); bad = 0
    def fail(text):
        nonlocal bad
        if not a.table: bad += 1; print("SIMDCOST FAIL " + text)
    with tempfile.TemporaryDirectory(prefix="simdcost-") as d:
        try:
            s = steps.Steps(d)
            got = {k: v[0] for k, v in s.cases([s.compiled(a.nc, "cost", PROGRAM, ["--opt"])], {"PA68_WORKERS": "1"}).items()}
            if s.output.strip().splitlines()[-1] != WANT: raise steps.Failed("the program writes %r where %r is expected" % (s.output.strip().splitlines()[-1][:60], WANT))
            for k, bound in A_LOOP.items():
                print("simdcost: %-5s %6.2f instructions an element, %.3f of the loop's %.1f (bound %.2f)" % (k, got[k] / N, got[k] / got["loop"], got["loop"] / N, bound))
                if got[k] > bound * got["loop"]: fail("%s takes %.3f of the loop's instructions, more than %.2f" % (k, got[k] / got["loop"], bound))
            for k, bound in A_CALL.items():
                print("simdcost: %-6s %6.0f instructions a call (bound %d)" % (k, got[k] / CALLS, bound))
                if got[k] > bound * CALLS: fail("%s takes %.0f instructions a call, more than %d" % (k, got[k] / CALLS, bound))
            for n in ("1", "17", "1024"):
                var, val = got["var" + n] / CALLS, got["val" + n] / CALLS
                print("simdcost: sum_real of a row variable of %4s elements: %.0f instructions a call above the %.0f of a row value (bound %d)" % (n, var - val, val, LENT))
                if var - val > LENT: fail("sum_real of a row variable of %s elements takes %.0f instructions more than of a row value: the variable is copied" % (n, var - val))
            exe = s.compiled(a.nc, "long", LONG, ["--opt"])
            for which, k, want in ((1, "sum", "3500000"), (2, "count", "142857")):
                taken, tasks = {}, {}
                for workers in (1, 16):
                    r = run_limited([exe], 300, input="%d\n" % which, env=dict(os.environ, PA68_WORKERS=str(workers), PA68_VEC_VERBOSE="1", PA68_POOL_VERBOSE="1"))
                    m = re.search(r"vector kernels \(form [^)]*\): (\d+) taken, (\d+) declined", r.stderr); q = re.search(r"(\d+) tasks queued", r.stderr)
                    if r.returncode != 0 or r.stdout.strip() != want or not q: raise steps.Failed("%s of a million elements at %d workers: status %s, %r, %s" % (k, workers, r.returncode, r.stdout[:40], r.stderr[-300:]))
                    taken[workers], tasks[workers] = int(m.group(1)) if m else 0, int(q.group(1))   # (a run that asked for no kernel says nothing of them)
                print("simdcost: %-5s of a million elements: %d kernels taken at one worker, %d at sixteen; %d tasks queued there" % (k, taken[1], taken[16], tasks[16]))
                if taken[1] < 1 or taken[16] != taken[1]: fail("%s of a million elements: %d kernels taken at one worker, %d at sixteen" % (k, taken[1], taken[16]))
                if k == "sum" and tasks[16] < 60: fail("sum of a million elements queues %d tasks at sixteen workers: the tree's halves are no tasks" % tasks[16])
        except steps.NotHad as e: steps.not_had("simdcost", e)
        except steps.Failed as e: bad += 1; print("SIMDCOST FAIL %s" % e)
    print("simdcost: %d failures" % bad)
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
