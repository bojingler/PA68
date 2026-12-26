#!/usr/bin/env python3
"""watchcost-check.py --nc "COMMAND ...": what the registry of watched frames costs a deep recursion (X132).

Since X132 a file asks whether the environ of a format's routines lives where it calls one (D76, X123's witnesses), and
the witness of a format over a frame on a stack puts the frame into the registry of the compiled engines
(rt/c/pa68par.c) until it ends.  A recursion that writes under a format over its own frame at every level has every
level in the registry.  X132's first form scanned the registry whole at every witness, every question and every
return: 16000 levels took 0.40 s for 0.05, 64000 levels 4.5 s.  A program does not show that; what it does shows it.  So the
instructions of a stretch are counted (tests/tools/steps.py) in pairs of programs.  In the first pair a recursion writes a value
under a format over its parameter at every level, 8000 and 32000 deep, and its last eight levels are counted: eight
witnesses, eight questions, eight returns.  In the second pair the format of the deepest level of a recursion writes on, 20
and 20000 levels deep, and eight values are counted (every value asks whether the routine's environ lives).  The deeper program
may take at most BOUND times the instructions of the other; they are the same number today.  (Until X270 the processor times of
whole runs were compared.  The deeper program goes through more memory, and beside programs that want it one round in twelve
was beyond its bound of six times, or of 1.6 times.)  Both are compiled natively (--nc: pa68nc with its prelude)."""
import argparse, os, sys, tempfile
import steps

def recursion(depth):
    return steps.LINK + "BEGIN\n" + steps.PROLOGUE + """
  FILE g; STRING s; associate (g, s);
  PROC r = (INT d) VOID:
    IF d > 0 THEN putf (g, ($ n (1 + d MOD 3) d $, d MOD 10));
      IF d = 9 THEN count ("nothing", VOID: SKIP); count ("stretch", VOID: r (d - 1)) ELSE r (d - 1) FI
    FI;
  r (%d);
  close (g); print ((whole (UPB s, 0), new_line))
END
""" % depth
def bottom(depth):
    return steps.LINK + "BEGIN\n" + steps.PROLOGUE + """
  FILE g; STRING s; associate (g, s);
  PROC r = (INT d) VOID:
    IF d > 0 THEN putf (g, ($ n (1 + d MOD 3) d $, d MOD 10)); r (d - 1)
    ELSE INT w := 2; putf (g, $ n (w) d $); FOR i TO %d DO putf (g, i MOD 100) OD;
      count ("nothing", VOID: SKIP); count ("stretch", VOID: FOR i TO 8 DO putf (g, i MOD 100) OD)
    FI;
  r (%d);
  close (g); print ((whole (UPB s, 0), new_line))
END
""" % (VALUES, depth)
def written(depth):   # the characters a level writes: 1 + d MOD 3 digits
    return sum(1 + d % 3 for d in range(1, depth + 1))
VALUES, BOUND = 100, 1.1
PAIRS = [("the last eight levels of a recursion that writes under a format at every level", recursion, 8000, 32000, written),
         ("eight values under the format of the deepest level", bottom, 20, 20000, lambda depth: written(depth) + 2 * (VALUES + 8))]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True)
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="watchcost-") as tmp:
        counts = steps.Steps(tmp)
        for k, (what, program, short, deep, chars) in enumerate(PAIRS):
            took = []
            try:
                for depth in (short, deep):
                    got = counts.cases([counts.compiled(a.nc, "p%d_%d" % (k, depth), program(depth))])["stretch"][0]
                    if counts.output.splitlines()[-1] != str(chars(depth)): raise steps.Failed("%d levels deep: %r is printed, not %d" % (depth, counts.output[-80:], chars(depth)))
                    took.append(got)
            except steps.Failed as e: print("WATCHCOST FAIL %s: %s" % (what, e)); bad += 1; continue
            except steps.NotHad as e: steps.not_had("watchcost, " + what, e); continue
            print("watchcost: %s: %d instructions %d levels deep, %d instructions %d levels deep, at most %.2f times" % (what, took[0], short, took[1], deep, BOUND))
            if took[1] > BOUND * took[0]:
                print("WATCHCOST FAIL %s: the registry of watched frames is scanned whole (%.2f times, at most %.2f)" % (what, took[1] / took[0], BOUND)); bad += 1
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
