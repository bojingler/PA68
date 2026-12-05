#!/usr/bin/env python3
"""blankcost-check.py [--table] --nc "COMMAND ...": what blanking the characters of a new row costs natively (X170d).

A generator of a row gives every character of its elements a blank (D16).  Until X170d the native backend did that
with a call of its storage routine for every element: the cost hunt of 2026-11-29 found a program that makes a local
row of 4096 characters at every turn 6.2 times slower for it.  Since X170d an element without rows inside is made once
and copied over the rest.  A program compiled natively (--nc: pa68nc with its prelude) times, the least of five turns
of 2000 rows each, making a local row of 4096 integers (only cleared), of 4096 characters and of 4096 structures of an
integer and a character; it runs three times, the ratios are formed within a run and their medians over the runs are
compared (X185: the least time of each kind over the runs may come from different runs).  A row of characters may take at most
CHARS times a row of integers, a row of the structures at most CELLS times: the build before X170d took
51 and 169 times, X170d 1.35 and 4.9, so the build before fails both.
--table prints the ratios and passes."""
import argparse, os, re, shutil, statistics, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

CHARS, CELLS = 3.0, 12.0
PROGRAM = r'''BEGIN
  PROC (SHORT INT, REF [] INT) SHORT INT clock_gettime = NEST C "clock_gettime";
  PROC now = INT: BEGIN [1 : 2] INT t; VOID (clock_gettime (SHORT 1, t)); t[1] * 1000000000 + t[2] END;
  MODE Cell = STRUCT (INT count, CHAR mark);
  INT n = 4096, rounds = 2000;
  INT sum := 0;
  PROC best = (PROC VOID f) INT: BEGIN INT b := 0; TO 5 DO INT t0 = now; f; INT d = now - t0; (b = 0 OR d < b | b := d) OD; b END;
  INT ints = best (VOID: FOR r TO rounds DO [1 : n] INT b; b[r MOD n + 1] := r; sum +:= b[(r * 7) MOD n + 1] OD);
  INT chars = best (VOID: FOR r TO rounds DO [1 : n] CHAR b; b[r MOD n + 1] := "x"; sum +:= ABS b[(r * 7) MOD n + 1] OD);
  INT cells = best (VOID: FOR r TO rounds DO [1 : n] Cell b; mark OF b[r MOD n + 1] := "x"; sum +:= ABS mark OF b[(r * 7) MOD n + 1] OD);
  print (("ints ", whole (ints, 0), " chars ", whole (chars, 0), " cells ", whole (cells, 0), " ", whole (sum MOD 7, 0), newline))
END
'''

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="blankcost-")
    try:
        src = os.path.join(d, "blank.a68"); open(src, "w").write(PROGRAM); exe = os.path.join(d, "blank")
        r = run_limited(a.nc.split() + [src, "-o", exe], 600)   # from the working directory: --nc may name files relatively
        if r.returncode != 0: print("BLANKCOST FAIL the program does not compile: " + r.stderr[-400:]); return 1
        times = {}; ratios = {"chars": [], "cells": []}
        for _ in range(3):
            r = run_limited([exe], 300, cwd=d)
            m = re.match(r"ints (\d+) chars (\d+) cells (\d+) ", r.stdout)
            if r.returncode != 0 or not m: print("BLANKCOST FAIL the program: %s %s" % (r.returncode, (r.stdout + r.stderr)[-300:])); return 1
            run = dict(zip(("ints", "chars", "cells"), map(int, m.groups())))
            for k, v in run.items(): times[k] = min(times.get(k, v), v)
            for k in ratios: ratios[k].append(run[k] / max(run["ints"], 1))
        bad = 0
        for k, bound in (("chars", CHARS), ("cells", CELLS)):
            ratio = statistics.median(ratios[k])
            print("blankcost: a row of 4096 %-5s %8.3f ms at the least, %.2f times a row of integers, the median of %d runs (%s; integers %.3f ms; bound %.2f)"
                  % (k, times[k] / 1e6, ratio, len(ratios[k]), " ".join("%.2f" % x for x in ratios[k]), times["ints"] / 1e6, bound))
            if ratio > bound and not a.table: bad += 1; print("BLANKCOST FAIL a row of %s takes %.2f times a row of integers, more than %.2f" % (k, ratio, bound))
        print("blankcost: %d failures" % bad)
        return 1 if bad else 0
    finally:
        shutil.rmtree(d, ignore_errors=True)

if __name__ == "__main__":
    sys.exit(main())
