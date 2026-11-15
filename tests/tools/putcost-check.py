#!/usr/bin/env python3
"""What a value written costs: bounds on time and on storage.

The characters of a string, a number or a text are written to their book as many at once as the line takes
(rt/prelude/transput.a68; doc/transput.md, "What a value written costs"); written one by one, each with a row made
for it, a line of 24 characters left a kilobyte behind in a program compiled through C and took seven
microseconds.  A result does not show that: only time and storage do (cost.py).  So tests/tools/putcost.a68 is
compiled through C and writes, with a limit on its time and a bound on what it leaves behind, both well above what
it takes and well below what it took before:
- 200000 strings of 24 characters, integers and reals with a newline each, by print;
- a line of 20000 characters put into a book in memory a character at a time (the line was a string of its length,
  made anew for every character: 4.6 GB).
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
             ("a line of 20000 characters put into a book in memory one by one", "20000 4\n", 20000, 60, 48)]
    bad = cost.bounded("putcost", "tests/tools/putcost.a68", a.cc, a.tree, cases, a.show)
    print("putcost: %d runs of values written with bounds on time and storage, %d beyond them or wrong" % (len(cases), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
