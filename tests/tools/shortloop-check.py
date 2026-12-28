#!/usr/bin/env python3
"""shortloop-check.py --nc "PA68NC ..." [--table]: what a short DPAR FOR pays with several workers (X273).

A loop of cheap iterations is run by its creator alone, who measures the first ones: it queues nothing and wakes nobody.
While each part of it runs the rest is offered to others, who take it where the part goes on; of that a short loop is to
notice nothing.  A program compiled natively makes loops of 1, 2, 10, 100 and 1000 iterations that add one, at sixteen
workers, and the instructions its thread executes are counted (tests/tools/steps.py), the locked ones and the calls of
the system apart: once with nothing offered (PA68_LATE_NS=0) and once with everything offered and nothing ever late.

  a loop         offering takes at most LOOP instructions more in a loop with a rest, and NONE in a loop of one iteration
  a part         of a loop made to look at the clock behind every iteration, offering takes at most PART more in each
  either way     no locked instruction and no call of the system more: a locked one waits until the results before it
                 are in the cache, which took a loop of a hundred iterations a tenth of its time
  in all         a loop of one and of two iterations within ALL instructions
  no worker      in a program whose workers are not made yet: the allocator is in its mode for many threads from the first loop with a rest on, and
                 the program's thread notes what the workers are to have of it: at most FIRST instructions more (ALONE for a loop of one iteration,
                 which notes nothing), three calls of the system, and one locked instruction (a refill of the allocator's), all within ALL and
                 a hundred.  (Each loop has a note here, for it takes long while it is stepped through; in a program one loop in 20 us has)

--table prints the counts and passes."""
import argparse, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steps

SIZES, CALLS = (1, 2, 10, 100, 1000), 10
NONE, LOOP, PART, ALONE, FIRST, ALL = 30, 90, 30, 120, 330, {1: 3300, 2: 3700}   # (as measured: 0 to 14, 41 to 68, 20, 3110 and 3500; the allocator's refills fall in one run or the other)
PROGRAM = steps.LINK + "BEGIN\n" + steps.PROLOGUE + '''  INT sink := 0;
  PROC loops = (INT n) VOID: TO %d DO [] INT t = DPAR FOR k TO n DO k + 1 OD; sink +:= t[n] OD;
  STRUCT (INT a, b) both = DPAR (1, 2); sink +:= a OF both;   { the workers are there: from here on every allocation is one of a program of many threads }
  loops (2);   { and the thread that takes what is late (one that is made while its maker is counted would be stepped too) }
  TO 2 DO
    count ("nothing", VOID: SKIP);
%s
  OD;
  print (((sink > 0 | "+" | "-"), newline))
END
''' % (CALLS, ";\n".join('    count ("%d", VOID: loops (%d))' % (n, n) for n in SIZES))
i = PROGRAM.index("  STRUCT (INT a, b) both"); j = PROGRAM.index("  loops (2);", i); WITHOUT = PROGRAM[:i] + PROGRAM[j:]   # (without the clause that makes the workers)
NEVER = "1000000000000000"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--table", action="store_true")
    a = ap.parse_args(); bad = []
    with tempfile.TemporaryDirectory(prefix="shortloop-") as d:
        try:
            s = steps.Steps(d); exe = s.compiled(a.nc, "short", PROGRAM)
            alone = s.compiled(a.nc, "alone", WITHOUT)
            def counts(late, exe=exe, **more):
                got = s.cases([exe], dict({"PA68_WORKERS": "16", "PA68_LATE_NS": late}, **more))
                if not s.output.rstrip().endswith("+"): raise steps.Failed("the program yields %r" % s.output[-60:])
                return got
            for name, env, per in (("a loop", {"PA68_MEASURE_NS": NEVER}, lambda n: CALLS), ("a part", {"PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": NEVER}, lambda n: CALLS * max(n - 1, 1))):
                off, on = counts("0", **env), counts("3600000000000", **env)
                for n in SIZES:
                    x, y = off[str(n)], on[str(n)]; more = tuple((q - p) / per(n) for p, q in zip(x, y)); most = NONE if n == 1 else LOOP if name == "a loop" else PART if n >= 100 else None
                    print("shortloop: %s, %4d iterations: %8.1f instructions a loop, offered %5.1f more %s, locked %4.1f more, calls of the system %4.1f more" % (name, n, x[0] / CALLS, more[0], name, more[1], more[2]))
                    if most is not None and more[0] > most: bad.append("%s of %d iterations: offering takes %.1f instructions, more than %d" % (name, n, more[0], most))
                    if more[1] > 0.5 or more[2] > 0.5: bad.append("%s of %d iterations: offering takes %.2f locked instructions and %.2f calls of the system" % (name, n, more[1], more[2]))
                    if name == "a loop" and n in ALL and y[0] / CALLS > ALL[n]: bad.append("a loop of %d iterations takes %.0f instructions, more than %d" % (n, y[0] / CALLS, ALL[n]))
            off, on = counts("0", exe=alone, PA68_MEASURE_NS=NEVER), counts("3600000000000", exe=alone, PA68_MEASURE_NS=NEVER)
            for n in SIZES:
                x, y = off[str(n)], on[str(n)]; more = tuple((q - p) / CALLS for p, q in zip(x, y))
                print("shortloop: no worker, %4d iterations: %8.1f instructions a loop, offered %5.1f more, locked %4.1f more, calls of the system %4.1f more" % (n, x[0] / CALLS, more[0], more[1], more[2]))
                if more[0] > (ALONE if n == 1 else FIRST) or more[1] > 1.5 or more[2] > (0.5 if n == 1 else 3.5) or n in ALL and y[0] / CALLS > ALL[n] + 100: bad.append("no worker, %d iterations: offering takes %.1f instructions, %.2f locked ones and %.2f calls of the system" % (n, more[0], more[1], more[2]))
        except steps.NotHad as e: steps.not_had("shortloop", e); return 0
        except steps.Failed as e: print("SHORTLOOP FAIL %s" % e); return 1
    if a.table: return 0
    for b in bad: print("SHORTLOOP FAIL " + b)
    print("shortloop: %d failures" % len(bad))
    return 1 if bad else 0

if __name__ == "__main__": sys.exit(main())
