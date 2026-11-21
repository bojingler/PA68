#!/usr/bin/env python3
"""A program in a file of any name (X79).

The emitters write the names of a program's files into its text: for the positions of failures, for the debugger.
A quote in such a name ended the string it stood in (the program was no assembler text and no C text), a backslash
began an escape, a newline ended the comment a position stood in, and a directory called x* ended a comment of the C
text.  So a program is written under a name with a quote, a backslash, a blank and a newline in it, in a directory
whose name ends in a star, and run on every engine given: it prints its line and then fails, and the diagnostic
names the file as it is called.  (X117) And other control characters: a carriage return, which the C compiler took
for the end of a line (no program in such a file compiled through C), a tab, the characters 1 and 127; the
emitters write them as three octal digits.
Usage: names-check.py --engine "ENGINE [options]" [--engine ...]"""
import argparse, os, sys, tempfile
from limited import run_limited

DIRECTORY = "starred*"
NAME = DIRECTORY + '/odd "name\\ of a file\nwith a second line\r, a tab\t, \x01 and \x7f.a68'
PROGRAM = 'BEGIN\n  print (("it runs", new_line));\n  INT zero = 0;\n  print ((whole (1 OVER zero, 0), new_line))\nEND\n'

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--engine", action="append", required=True)
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="pa68names.") as d:
        os.mkdir(os.path.join(d, DIRECTORY)); open(os.path.join(d, NAME), "w").write(PROGRAM)
        for engine in a.engine:
            path = os.path.join(d, NAME)   # (the engines run where this tool was started: their options name files from there)
            p = run_limited(engine.split() + [path], 600, env=dict(os.environ, TMPDIR=d))
            want = path.replace("\r", "\n") + ":4:"   # (the streams are read as text, whose newlines are universal: a carriage return comes as a newline)
            if p.returncode != 1 or p.stdout != "it runs\n" or not p.stderr.startswith(want) or "error F-division-by-zero" not in p.stderr:
                bad += 1; print("NAMES FAIL %s: status %s, written %r, said %r" % (engine.split()[0].split("/")[-1], p.returncode, p.stdout[:60], p.stderr[:200]))
    print("names: a program in a file with a quote, a backslash, a blank, a newline, a carriage return, a tab and two other control characters in its name, in a directory x*, on %d engines, %d failures" % (len(a.engine), bad))
    sys.exit(1 if bad else 0)

main()
