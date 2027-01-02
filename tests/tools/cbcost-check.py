#!/usr/bin/env python3
"""cbcost-check.py --nc "COMMAND ..." --cc "COMMAND ..." --lib DIR [--table]: what a callback costs.

A routine given to a C function is called through a stub, the adapter of its signature and the runtime's boundary around
it (pa_x_cb_enter, pa_x_cb_leave: rt/c/pa68par.c); nothing of it shows in a program's output, only in what it costs.
The program here sorts the same 200 integers with the C library's qsort, once with a comparison of C's (the test
library's, by its address) and once with a routine of the program's that does the same, and counts the instructions of
both (tests/tools/steps.py).  The difference, a comparison, is what the trampoline adds to it (with the routine's own
call and its body).  The program runs with four workers whose threads a loop has started: a park of the thread costs what
it costs only then.

Bounded are, natively and through C:

  - the instructions a callback adds: 237 natively and 192 through C as measured; a lock taken at every callback adds 67,
    a park 92, writing to every line of a room of four kilobytes 334;
  - the instructions among them that lock the bus, and the calls of the system: none for a callback (a park, a lock taken
    or a shared counter at every callback is one at least; the sort as a whole has a few, whatever its length).

A program without callbacks pays for what callbacks need of the parallel clauses at one place each, a test of one word
(cb_ever, rt/c/pa68par.c).  So a second program without any counts a turn of two constituents (an UP and a DOWN each), a
clause of three, a jump out of a clause and a jump out of a routine, with one worker, and each has a bound in instructions;
the locked ones among them have one too, for a store into a fiber's state needs no lock.

--table prints the counts and passes."""
import argparse, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steps

N = 200
PROGRAM = 'PR link "pa68ffitest" PR\n' + steps.LINK + "BEGIN\n" + steps.PROLOGUE + """  MODE Cmp = PROC (REF INT, REF INT) INT32;
  PROC (REF INT, INT, INT, Cmp) VOID qsort_routine = NEST C "qsort";
  PROC (REF INT, INT, INT, FOREIGN) VOID qsort_c = NEST C "qsort";
  PROC FOREIGN c_cmp = NEST C "ffitest_cmp64_address";
  [] INT warm = DPAR FOR i TO 4096 DO i * i OD;
  INT n = %d; INT compared := 0;
  PROC ascending = (REF INT a, REF INT b) INT32: BEGIN compared +:= 1; SHORTEN SIGN (a - b) END;
  REF [] INT data = HEAP [1 : n] INT;
  PROC fill = VOID: BEGIN INT seed := warm[2]; FOR i TO n DO seed := (seed * 1103515245 + 12345) MOD 2147483648; data[i] := seed OD END;
  FOREIGN cmp = c_cmp;
  TO 2 DO
    count ("nothing", VOID: SKIP);
    fill; count ("c", VOID: qsort_c (data[1], n, 8, cmp));
    fill; compared := 0; count ("routine", VOID: qsort_routine (data[1], n, 8, ascending));
    print (("compared ", whole (compared, 0), newline))
  OD
END
""" % N
PLAIN = steps.LINK + "BEGIN\n" + steps.PROLOGUE + """  INT s := 0; SEMA never = LEVEL 0;
  PROC turns = VOID: (SEMA a = LEVEL 0, b = LEVEL 0; PAR (TO 500 DO UP a; DOWN b OD, TO 500 DO DOWN a; UP b OD));
  PROC clauses = VOID: TO 50 DO PAR (s := 1, s := 2, s := 3) OD;
  PROC jump_out = VOID: TO 50 DO BEGIN PAR (DOWN never, GOTO out, DOWN never); SKIP EXIT out: SKIP END OD;
  PROC jump_far = VOID: TO 1000 DO BEGIN PROC p = VOID: GOTO out; p; SKIP EXIT out: SKIP END OD;
  TO 2 DO count ("nothing", VOID: SKIP); count ("turn", turns); count ("clause", clauses); count ("jump_out", jump_out); count ("jump_far", jump_far) OD
END
"""
# a case: how often it does the thing, the bound natively and through C in instructions each, and in locked ones
WITHOUT = {"turn": (1000, 440, 385, 1), "clause": (50, 7200, 6900, 5), "jump_out": (50, 7800, 7500, 8), "jump_far": (1000, 265, 213, 0)}
BOUND = {"native": 270, "through C": 220}   # (instructions a callback)
FEW = 0.05                                    # (locked instructions and calls of the system a callback: less than one in twenty)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--cc", required=True); ap.add_argument("--lib", required=True); ap.add_argument("--table", action="store_true")
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="cbcost.") as d:
        try:
            s = steps.Steps(d)
            for name, command in (("native", a.nc), ("through C", a.cc)):
                exe = s.compiled(command + " -L " + a.lib, "cbcost_" + name.split()[0], PROGRAM)
                got = s.cases([exe], {"PA68_WORKERS": "4", "PA68_MEASURE_NS": "0", "PA68_CHUNK_NS": "0", "LD_LIBRARY_PATH": a.lib})
                compared = int(s.output.rstrip().rsplit(" ", 1)[1])
                if compared < N: raise steps.Failed("%s: the routine was called %d times" % (name, compared))
                adds, locked, calls = ((r - c) / compared for r, c in zip(got["routine"], got["c"]))
                print("cbcost: %-9s a callback adds %.1f instructions to a comparison (bound %d), %.3f of them locked and %.3f calls of the system (bound %.2f; %d comparisons)"
                      % (name, adds, BOUND[name], locked, calls, FEW, compared))
                if a.table: continue
                if adds > BOUND[name]: bad += 1; print("FAIL cbcost %s: a callback adds %.1f instructions, more than %d" % (name, adds, BOUND[name]))
                if locked > FEW or calls > FEW: bad += 1; print("FAIL cbcost %s: a callback takes a lock or calls the system: %.3f locked instructions, %.3f calls a callback" % (name, locked, calls))
                plain = s.cases([s.compiled(command, "cbcost_plain_" + name.split()[0], PLAIN)], {"PA68_WORKERS": "1"})
                for k, (times, native, through_c, few) in WITHOUT.items():
                    n, locked, _ = (x / times for x in plain[k]); most = native if name == "native" else through_c
                    print("cbcost: %-9s without callbacks a %-8s %8.1f instructions (bound %d), %.2f of them locked (bound %.1f)" % (name, k, n, most, locked, few))
                    if a.table: continue
                    if n > most: bad += 1; print("FAIL cbcost %s: a %s of a program without callbacks takes %.1f instructions, more than %d" % (name, k, n, most))
                    if locked > few: bad += 1; print("FAIL cbcost %s: a %s of a program without callbacks takes %.2f locked instructions, more than %.1f" % (name, k, locked, few))
        except steps.NotHad as e: steps.not_had("cbcost", e); return 0
        except steps.Failed as e: print("FAIL cbcost: %s" % e); return 1
    print("cbcost: %d failures" % bad)
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
