#!/usr/bin/env python3
"""What a parallel loop over a row variable costs through C: a bound on storage.

The body of a DPAR FOR that only subscripts a row variable is lent the row (X82: src/sema/effects.a68); until then
every loop took a copy.  A result does not show that.  For the native engine the collector's report bounds what a
program allocates (gc-check.py --max-total-kib); a program compiled through C gives nothing back, so the largest
resident set of a run is what it made (cost.py): tests/gc/lend_large.a68, twenty loops over a local row of 8 MB,
holds 18 MB at its end and held 178 MB with the copies.
Usage: lendcost-check.py --cc "COMMAND ..." [--tree DIR] [--show]
(the command that compiles a program through C: pa68cc with the prelude; --show: what the run took)"""
import argparse, sys
import cost

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cc", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    cases = [("twenty loops over a row of 8 MB", "", "lend_large 1020921", 60, 60)]
    bad = cost.bounded("lendcost", "tests/gc/lend_large.a68", a.cc, a.tree, cases, a.show)
    # (X83) the same for a row given to a pure routine that only reads it in place: 18 MB held, 338 with the copies
    calls = [("forty calls over a row of 8 MB", "", "lend_call_large 320630", 60, 60)]
    bad += cost.bounded("lendcost", "tests/gc/lend_call_large.a68", a.cc, a.tree, calls, a.show)
    # (X302) the same while a durable callback lives, for a row that nobody but its variable's own text writes: 19 MB held, 332 with the copies
    own = [("forty loops and calls over a row of 8 MB while a durable callback lives", "", "lend_own_large 2629", 60, 60)]
    bad += cost.bounded("lendcost", "tests/ffi/lend_own_large.a68", a.cc, a.tree, own, a.show)
    print("lendcost: %d runs of loops and calls over a row variable with a bound on storage, %d beyond it or wrong" % (len(cases) + len(calls) + len(own), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
