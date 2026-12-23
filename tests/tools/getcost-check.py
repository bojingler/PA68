#!/usr/bin/env python3
"""What a value read costs: bounds on time and on storage.

Formatless input put the text of every value together from strings, with a row made for every character it
tested, and a stream that was read kept every line it had read, copying them all whenever their row grew
(rt/prelude/transput.a68; doc/transput/inside.md, "What a value read costs"): in a program compiled through C a line of
forty characters left four kilobytes behind, an integer a kilobyte and a half.  A result does not show that: only
time and storage do (cost.py).  So tests/tools/getcost.a68 is compiled through C and reads, with a limit on its time
and a bound on what it leaves behind, both well above what it takes and well below what it took:
- 200000 integers, one a line and ten a line;
- 200000 reals, one a line;
- 200000 lines of 42 characters, each read as a string;
- (X131) 200000 integers and 200000 reals read under pictures, the format in the call: the characters of a value
  were joined to a string and the sets of characters a frame expects put together for every character (the build
  before X131 leaves 173 and 263 MB, X131 156 and 238).
The bounds are such that either half alone is beyond them: a stream that keeps its lines, and a value put
together from strings.
Usage: getcost-check.py --cc "COMMAND ..." [--tree DIR] [--show]
(the command that compiles a program through C: pa68cc with the prelude; --show: what every run took)"""
import argparse, sys
import cost

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cc", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    n = 200000; line = "a line of some forty characters to be read"
    # (what is run, its input, what it writes, seconds, megabytes)
    cases = [("200000 integers, one a line", "%d 1\n" % n + "12345\n" * n, 12345 * n, 60, 128),
             ("200000 integers, ten a line", "%d 1\n" % n + ("12345 " * 10 + "\n") * (n // 10), 12345 * n, 60, 80),
             ("200000 reals, one a line", "%d 2\n" % n + "1.2345678\n" * n, n, 60, 200),
             ("200000 lines of 42 characters", "%d 3\n" % n + (line + "\n") * n, len(line) * n, 60, 320),
             ("200000 integers under a picture, the format in the call", "%d 4\n" % n + "123456\n" * n, 123456 * n, 60, 165),
             ("200000 reals under a picture, the format in the call", "%d 5\n" % n + "123.456\n" * n, 123 * n, 60, 250)]
    bad = cost.bounded("getcost", "tests/tools/getcost.a68", a.cc, a.tree, cases, a.show)
    print("getcost: %d runs of values read with bounds on time and storage, %d beyond them or wrong" % (len(cases), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
