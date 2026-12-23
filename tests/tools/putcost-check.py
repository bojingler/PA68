#!/usr/bin/env python3
"""What a value written costs: bounds on time and on storage.

The characters of a string, a number or a text are written to their book as many at once as the line takes
(rt/prelude/transput.a68; doc/transput/inside.md, "What a value written costs"); written one by one, each with a row made
for it, a line of 24 characters left a kilobyte behind in a program compiled through C and took seven
microseconds.  A result does not show that: only time and storage do (cost.py).  So tests/tools/putcost.a68 is
compiled through C and writes, with a limit on its time and a bound on what it leaves behind, both well above what
it takes and well below what it took before:
- 200000 strings of 24 characters, integers and reals with a newline each, by print;
- a line of 20000 characters put into a book in memory a character at a time (the line was a string of its length,
  made anew for every character: 4.6 GB);
- values under pictures (every value made three pictures anew, a string for every literal and a state of its
  format, 5 to 8 KB a value): with a literal, with the digits of a real, under a format given once, where a
  picture is taken ahead and used by the next call or dropped for another format, and in a collection.  What a
  value leaves now is the row of the values of its call and the digits of a real; the bounds are such that a
  picture that is not given back, or a store of literals that is not emptied, is beyond them; and (X130) a picture
  with a dynamic replicator, the format in the call: a state that stayed busy behind the picture would be made anew
  at every call.
Usage: putcost-check.py --cc "COMMAND ..." [--tree DIR] [--show]
(the command that compiles a program through C: pa68cc with the prelude; --show: what every run took)"""
import argparse, sys
import cost

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cc", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    def lines(n, width):
        """the output is n lines of so many characters"""
        def wrong(out):
            got = out.split("\n")
            if len(got) == n + 1 and got[n] == "" and all(len(l) == width for l in got[:n]): return None
            return "%d lines written where %d of %d characters are expected" % (len(got) - 1, n, width)
        return wrong
    # (what is run, its input, what it writes, seconds, megabytes)
    cases = [("200000 strings of 24 characters, each with a newline", "200000 1\n", lines(200000, 24), 60, 96),
             ("200000 integers, each with a newline", "200000 2\n", lines(200000, 20), 60, 128),
             ("200000 reals, each with a newline", "200000 3\n", lines(200000, 22), 60, 160),
             ("a line of 20000 characters put into a book in memory one by one", "20000 4\n", 20000, 60, 48),
             ("200000 integers behind a literal, the format in the call", "200000 5\n", lines(200000, 44), 60, 128),
             ("100000 reals under a picture with an exponent, the format in the call", "100000 6\n", lines(100000, 24), 60, 160),
             ("200000 integers under a format given once", "200000 7\n", lines(200000, 7), 60, 96),
             ("200000 digits under a format of two pictures given once, a value a call", "200000 8\n", lines(100000, 3), 60, 96),
             ("200000 digits under the first of two pictures, the format in the call", "200000 9\n", lambda out: None if len(out) == 200000 else "%d characters written where 200000 are expected" % len(out), 60, 128),
             ("100000 pairs of digits under a collection", "100000 10\n", lines(100000, 4), 60, 128),
             ("200000 digits under a picture with a dynamic replicator, the format in the call", "200000 11\n", lines(200000, 1), 60, 128)]
    bad = cost.bounded("putcost", "tests/tools/putcost.a68", a.cc, a.tree, cases, a.show)
    print("putcost: %d runs of values written with bounds on time and storage, %d beyond them or wrong" % (len(cases), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
