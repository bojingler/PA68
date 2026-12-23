#!/usr/bin/env python3
"""readycost-check.py --nc "PA68NC ..." [--table]: what an operation of ROWS and a sum of PARALLEL cost with nothing
attached.  Before its kernel an operation asks whether a device is ready, and offers it the work where one is: a load
and a branch an operation.  A program compiled natively, once plainly and once with the optimiser, counts at one worker
the instructions (tests/tools/steps.py) of

  plus1   a sum x + y of rows of one element (ROWS), row values
  sum1    a sum_real of a row of one element (PARALLEL), a row value
  loop    an element of the loop that sums a thousand reals from left to right, written in the program

and each call is bounded by a number of instructions (BOUNDS).  The defect the bounds are for is the first form of the
offer (its row of operands declared in the operator and in sum_real, whose zero pattern the prologue then writes at every
entry, offered or not), a seventh of a call:

                 a call   the first form   bound
     plain plus1   1020           1164     1080
     plain sum1     363            407      390
     opt   plus1   1009           1006     1080
     opt   sum1     225            327      270

With the optimiser the offer's routine is put in place in ROWS's operators and its slots with it, so the first form
changes nothing in plus1 there: that bound holds the figure as it is.  The loop's element is printed beside them; the
check bounded times by it until its bounds failed beside a validation's lanes and passed alone.

--table prints the counts and passes."""
import argparse, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steps

BOUNDS = {("plain", "plus1"): 1080, ("plain", "sum1"): 390, ("opt", "plus1"): 1080, ("opt", "sum1"): 270}
CALLS = 200
PROGRAM = steps.LINK + 'ACCESS PARALLEL, ROWS\nBEGIN\n' + steps.PROLOGUE + r'''  INT n = 1000;
  REF [] REAL x = HEAP [1 : n] REAL;
  FOR i TO n DO x[i] := (i MOD 1000) / 7.0 OD;
  [] REAL xv = x;
  REAL sink := 0.0;
  [] REAL x1 = xv[1 : 1], y1 = xv[2 : 2];
  TO 2 DO
    count ("nothing", VOID: SKIP);
    count ("loop", VOID: BEGIN REAL s := 0.0; FOR i TO n DO s +:= xv[i] OD; sink +:= s END);
    count ("plus1", VOID: TO CALLS DO sink +:= (x1 + y1)[1] OD);
    count ("sum1", VOID: TO CALLS DO sink +:= sum_real (x1) OD)
  OD;
  print (((sink > 0.0 | "+" | "-"), newline))
END
'''.replace("CALLS", str(CALLS))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--table", action="store_true")
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="readycost-") as d:
        try:
            s = steps.Steps(d)
            for mode, flags in (("plain", []), ("opt", ["--opt"])):
                got = s.cases([s.compiled(a.nc, "cost_" + mode, PROGRAM, flags)], {"PA68_WORKERS": "1"})
                if not s.output.rstrip().endswith("+"): raise steps.Failed("the program (%s) yields %r" % (mode, s.output[-60:]))
                for k in ("plus1", "sum1"):
                    call, bound = got[k][0] / CALLS, BOUNDS[(mode, k)]
                    print("readycost: %-5s %-5s %7.1f instructions a call (bound %d; an element of the loop %.1f)" % (mode, k, call, bound, got["loop"][0] / 1000))
                    if call > bound and not a.table: bad += 1; print("READYCOST FAIL %s %s takes %.1f instructions a call, more than %d" % (mode, k, call, bound))
        except steps.NotHad as e: steps.not_had("readycost", e); return 0
        except steps.Failed as e: print("READYCOST FAIL %s" % e); return 1
    print("readycost: %d failures" % bad)
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
