#!/usr/bin/env python3
"""piccost-check.py --nc "COMMAND ...": what reading the text of a picture costs a value.

A picture without a routine is staticized once for the text of its format and shared where it is met again; the texts are
found by their characters, the one a file's format had before first, then through the chains of a table.  A program that
read the picture's text again for every value (RR 10.3.5.b staticizes a picture whenever it is taken) would write the
same.  So pairs of loops are run that write the same integers, and the instructions of a value are counted
(tests/tools/steps.py), once every text has been met:

  - under $ 6d l $, and under the same picture behind a literal of 240 characters written no times; the format is given
    once;
  - the same two pictures, each value by a call that gives its format, and a call with another format follows it (the
    texts take turns in one state of the file, so each is found in the table);
  - under the first of two hundred formats, and under each of them in turn (more texts than the table has heads, all of
    one length, so that texts are found behind others in their chains).

The second of a pair takes at most so many times the instructions of the first: 1.3 where the format is given once
(measured 1.09; read again for every value 3.55), 1.8 for the formats in turn (1.61 and 2.99: a text is compared where it is
begun, and hashed where it is not the one the state had), 1.6 for the two hundred in turn (1.20; a text not found behind
others in its chain is kept again and read again at every turn: 1.94)."""
import argparse, os, re, sys, tempfile
import limited
import steps

COUNT = 20           # (values of a loop)
FORMATS = 200
LITERAL = "".join("abcdefghij"[k % 10] for k in range(240))
PAIRS = [("the format given once", 1.3, "once", COUNT), ("two formats in turn", 1.8, "turns", COUNT), ("two hundred formats in turn", 1.6, "many", COUNT)]
LOOPS = [
    ("once_short", COUNT, 'printf ($ 6d l $); FOR i TO %d DO printf (i) OD' % COUNT, "%06d\n"),
    ("once_long", COUNT, 'printf ($ 0"%s" 6d l $); FOR i TO %d DO printf (i) OD' % (LITERAL, COUNT), "%06d\n"),
    ("turns_short", COUNT, 'FOR i TO %d DO printf (($ 6d l $, i)); printf (($ "+" l $)) OD' % COUNT, "%06d\n+\n"),
    ("turns_long", COUNT, 'FOR i TO %d DO printf (($ 0"%s" 6d l $, i)); printf (($ "+" l $)) OD' % (COUNT, LITERAL), "%06d\n+\n"),
    ("many_short", COUNT, 'FOR i TO %d DO printf ((fs[1], i)) OD' % COUNT, "%06d\n"),
    ("many_long", COUNT, 'FOR i TO %d DO printf ((fs[i * %d], i)) OD' % (COUNT, FORMATS // COUNT), "%06d\n"),
]
PROGRAM = steps.LINK + "BEGIN\n" + steps.PROLOGUE + "  [] FORMAT fs = (%s);\n" % ", ".join('$ 0"a%03d" 6d l $' % k for k in range(1, FORMATS + 1)) \
    + "".join("  PROC %s = VOID: BEGIN %s END;\n" % (name, text) for name, _, text, _ in LOOPS) \
    + '  FOR i TO %d DO printf ((fs[i], i)) OD;\n' % FORMATS \
    + '  count ("nothing", VOID: SKIP);\n' \
    + ";\n".join('  %s; count ("%s", %s)' % (name, name, name) for name, _, _, _ in LOOPS) + "\nEND\n"   # (each once before it is counted: every text has been met)
WANT = "".join("%06d\n" % i for i in range(1, FORMATS + 1)) + "".join(2 * "".join(line % i for i in range(1, n + 1)) for _, n, _, line in LOOPS)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True)
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="piccost-") as tmp:
        try:
            s = steps.Steps(tmp); got = s.cases([s.compiled(a.nc, "pictures", PROGRAM)])
            if re.sub(r"^case .*\n", "", s.output, flags=re.M) != WANT: raise steps.Failed("the values are not written as they should be")
            for what, bound, name, n in PAIRS:
                short, long_ = got[name + "_short"][0] / n, got[name + "_long"][0] / n
                print("piccost: %s: %.3f times (%.0f instructions a value under the short picture, %.0f under the long one), at most %.2f" % (what, long_ / short, short, long_, bound))
                if long_ > bound * short: bad += 1; print("PICCOST FAIL %s: the text of a picture is read again for every value (%.2f times, at most %.2f)" % (what, long_ / short, bound))
        except steps.NotHad as e: steps.not_had("piccost", e)
        except steps.Failed as e: bad += 1; print("PICCOST FAIL: %s" % e)
    limited.report_flakes()
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
