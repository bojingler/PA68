#!/usr/bin/env python3
"""constcost-check.py [--bound R] INTERPRETER...: what a denotation costs the reference interpreter.

The reference interpreter keeps the value of a denotation from the first execution of its instruction on.  Converted at
every execution (a real by the exact reader of NUMTEXT, an integer digit by digit), it costs far more than an identity,
and no output shows it.  So a loop is run that adds three real and two integer denotations a turn, and one that adds
the same values through identities declared before it, and the instructions the interpreter executes for a turn of
either are counted (tests/tools/steps.py: the interpreted program brackets the loops by the library's calls).  The first
takes at most R (1.10) times those of the second: a denotation costs what an identity costs (measured 0.98 at the
bootstrap stage and 0.96 where the interpreter is built by PA/68; converted at every execution 3.97 and 2.76).

The interpreters are given with their switches, the standard prelude among them, e.g. "build/stage0/pa68run --standard
rt/prelude/standard.a68"."""
import argparse, os, sys, tempfile
import limited
import steps

TURNS = 40
PROGRAM = steps.LINK + "BEGIN\n" + steps.PROLOGUE + """  REAL s := 0.0; INT k := 0; REAL eighth = 0.125, sixteenth = 0.0625, one_and_a_half = 1.5; INT three = 3, one = 1;
  PROC denotations = (INT n) VOID: TO n DO s := s + 0.125 - 0.0625 + 1.5; k := k + 3 - 1 OD;
  PROC identities = (INT n) VOID: TO n DO s := s + eighth - sixteenth + one_and_a_half; k := k + three - one OD;
  denotations (1); identities (1);   { the first execution of every instruction is behind }
  count ("nothing", VOID: denotations (0)); count ("denotations", VOID: denotations (%d));
  count ("nothing", VOID: identities (0)); count ("identities", VOID: identities (%d));
  print ((fixed (s, 0, 4), " ", whole (k, 0), new_line))
END
""" % (TURNS, TURNS)
WANT = "%.4f %d" % ((TURNS + 1) * 2 * 1.5625, (TURNS + 1) * 4)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bound", type=float, default=1.10)
    ap.add_argument("interpreters", nargs="+")
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="constcost-") as tmp:
        try:
            s = steps.Steps(tmp); path = os.path.join(tmp, "turns.a68")
            with open(path, "w") as f: f.write(PROGRAM)
            for interp in a.interpreters:
                what = interp.split()[0]
                got = s.cases(interp.split() + ["-L", tmp, path], limit=600)
                last = s.output.strip().splitlines()[-1]
                if last != WANT: print("CONSTCOST FAIL %s: %r where %r is expected" % (what, last[:60], WANT)); bad += 1; continue
                d, i = got["denotations"][0] / TURNS, got["identities"][0] / TURNS
                print("constcost: %s: %.3f times (%.0f instructions a turn with denotations, %.0f with identities), at most %.2f" % (what, d / i, d, i, a.bound))
                if d > a.bound * i: print("CONSTCOST FAIL %s: a denotation costs %.3f times what an identity costs (at most %.2f)" % (what, d / i, a.bound)); bad += 1
        except steps.NotHad as e: steps.not_had("constcost", e)
        except steps.Failed as e: print("CONSTCOST FAIL %s" % e); bad += 1
    limited.report_flakes()
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
