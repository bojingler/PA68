#!/usr/bin/env python3
"""What the copies of routines made for the routines they are given may add to a compilation: bounds that are counts.

A routine that hands a routine parameter on to a deterministic body gets, at a call that gives it a known routine, a
copy of itself in which the parameter is that routine (X84: src/ir/opt.a68, inline_calls).  There is one copy for a
routine and what it is given, and that alone bounds nothing.  The programs here are generated; their shapes are those
the review of X84 found:
  words P R   a routine with P routine parameters, all handed to a body, that calls itself with the list shifted by one
              and each of R routines put in at the end: a copy is asked for every word over the routines.  With 8
              and 3 the optimiser made 19 680 copies and a dump of 1.1 million lines and held 11 GB (0.5 GB without
              the copies); with 8 and 4 it did not end in two minutes.
  long S N    a routine of S statements with one small body, called with N routines: with 300 and 40 the routine was
              written 40 times (224 000 lines of dump for 6 000).
  many M N    M small routines, each called with each of N routines: every routine has a bound of its own.
  medium S N  a routine of S statements with a small body, called with N routines (X90): a routine that weighs no
              more than the bound has four copies whatever they add (the loop of the library's reductions weighs
              481 instructions), and no fifth beyond the bound.
The copies of one routine may add no more instructions than the growth bound of the copies in place (inline-growth,
1000 in a processor record), a copy counted as its routine and the bodies that one makes, or four copies where the
routine weighs no more than that bound (X90); a call beyond gets none.
Counted in the optimised dump of each program (the program's routines and the copies behind them): the copies (their
lines say "copied from") and the instructions.  A case fails beyond its bounds, below the least number of copies
(the bound must not refuse what it leaves room for), when the dump does not end in time or holds more memory than
any of these takes, or when the tool fails.  The limits of time and memory are far above what a case takes (half a
second and half a GiB): a loaded machine does not break them, the counts decide.
Usage: copycost-check.py --ir "PA68IR --opt --standard ..." [--show] [--keep DIR]
(--show: the counts of every case; --keep: the generated programs and their dumps stay in DIR)"""
import argparse, os, re, shutil, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)

TOTAL = "  PURE PROC total = ([] INT r) INT: BEGIN INT s := 0; FOR i FROM LWB r TO UPB r DO s +:= r[i] OD; s END;\n"

def words(p, r):
    fs = ["f%d" % j for j in range(1, p + 1)]
    turned = lambda g: "turn (n - 1, " + ", ".join(fs[1:] + [g]) + ")"
    return ("BEGIN\n" + TOTAL
            + "".join("  PURE PROC put%d = (INT v) INT: v * %d + 1;\n" % (g, g) for g in range(1, r + 1))
            + "  PURE PROC turn = (INT n, PURE PROC (INT) INT " + ", ".join(fs) + ") INT:\n"
            + "    IF n = 0 THEN total (DPAR FOR i TO 2 DO " + " + ".join(f + " (i)" for f in fs) + " OD)\n"
            + "    ELSE " + " + ".join(turned("put%d" % g) for g in range(1, r + 1)) + "\n    FI;\n"
            + "  print ((whole (turn (2, " + ", ".join(["put1"] * p) + "), 0), newline))\nEND\n")

def long(s, n):
    return ("BEGIN\n" + TOTAL
            + "".join("  PURE PROC part%d = (INT v) INT: v * %d + %d;\n" % (g, g, g % 5) for g in range(1, n + 1))
            + "  PURE PROC wide = (INT n, PURE PROC (INT) INT f) INT:\n    BEGIN INT acc := total (DPAR FOR i TO n DO f (i) OD);\n"
            + "".join("          acc := (acc * %d + %d) MOD 1009;\n" % (3 + q % 7, q) for q in range(1, s + 1))
            + "          acc\n    END;\n"
            + "  print ((whole (" + " + ".join("wide (3, part%d)" % g for g in range(1, n + 1)) + ", 0), newline))\nEND\n")

def medium(s, n):
    return ("BEGIN\n" + TOTAL
            + "".join("  PURE PROC part%d = (INT v) INT: v * %d + %d;\n" % (g, g, g % 5) for g in range(1, n + 1))
            + "  PURE PROC middling = (INT n, PURE PROC (INT) INT f) INT:\n    BEGIN INT acc := total (DPAR FOR i TO n DO f (i) OD);\n"
            + "".join("          acc := (acc * %d + %d) MOD 1009;\n" % (3 + q % 7, q) for q in range(1, s + 1))
            + "          acc\n    END;\n"
            + "  print ((whole (" + " + ".join("middling (3, part%d)" % g for g in range(1, n + 1)) + ", 0), newline))\nEND\n")

def many(m, n):
    return ("BEGIN\n" + TOTAL
            + "".join("  PURE PROC part%d = (INT v) INT: v + %d;\n" % (g, g) for g in range(1, n + 1))
            + "".join("  PURE PROC over%d = (INT n, PURE PROC (INT) INT f) INT: total (DPAR FOR i TO n DO f (i) * %d OD);\n" % (k, k) for k in range(1, m + 1))
            + "  INT sum := 0;\n"
            + "".join("  sum +:= " + " + ".join("over%d (2, part%d)" % (k, g) for g in range(1, n + 1)) + ";\n" for k in range(1, m + 1))
            + "  print ((whole (sum, 0), newline))\nEND\n")

# (the name, the text, the least and the most copies, the most instructions of the program and its copies)
CASES = [("words 8 3", words(8, 3), 2, 60, 5000),
         ("words 8 4", words(8, 4), 2, 60, 5000),
         ("long 300 40", long(300, 40), 0, 0, 12000),
         ("many 12 100", many(12, 100), 240, 1200, 40000),
         ("medium 80 40", medium(80, 40), 8, 8, 6000)]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ir", required=True); ap.add_argument("--show", action="store_true"); ap.add_argument("--keep", default=None)
    a = ap.parse_args()
    work = a.keep or tempfile.mkdtemp(prefix="copycost-")
    os.makedirs(work, exist_ok=True)
    bad = 0
    try:
        for name, text, least, most, instructions in CASES:
            src = os.path.join(work, name.replace(" ", "_") + ".a68"); open(src, "w").write(text)
            p = limited.run_limited(a.ir.split() + [src], 120, mem_gib=16)
            copies = len(re.findall(r"^routine \d+ .* copied from ", p.stdout, re.M))
            count = len(re.findall(r"^\s+\d+: ", p.stdout, re.M))
            if a.keep: open(src[:-4] + ".ir", "w").write(p.stdout)
            why = ("the tool ended with %s: %s" % (p.returncode, p.stderr.strip().splitlines()[-1][:200] if p.stderr.strip() else "") if p.returncode != 0
                   else "%d copies, more than %d" % (copies, most) if copies > most
                   else "%d copies, fewer than %d" % (copies, least) if copies < least
                   else "%d instructions, more than %d" % (count, instructions) if count > instructions else "")
            if why: bad += 1; print("FAIL copycost %s: %s" % (name, why))
            elif a.show: print("copycost %s: %d copies (%d to %d), %d instructions (at most %d)" % (name, copies, least, most, count, instructions))
    finally:
        if not a.keep: shutil.rmtree(work, ignore_errors=True)
    print("copycost: %d programs that ask for copies without end or of long routines, %d beyond their bounds" % (len(CASES), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
