#!/usr/bin/env python3
"""cbcost-check.py --nc "COMMAND ..." --cc "COMMAND ..." --lib DIR [--runs N]: what a callback costs (X215).

A routine given to a C function is called through a stub, the adapter of its signature and the runtime's boundary around
it (pa_x_cb_enter, pa_x_cb_leave: rt/c/pa68par.c); nothing of it shows in a program's output, only in its time.  The
program here sorts 200000 integers ten times with the C library's qsort, each time once with a comparison of C's (the
test library's, by its address) and once with a routine of the program's that does the same, the two one after the
other in a round, and prints the nanoseconds a comparison of each took.  The difference is what the trampoline adds to a
comparison (with the routine's own call and its body): measured 6.6 ns natively and 5.3 ns through C (2026-12-13, X215),
where a park of the thread at every callback adds 20 ns more.  It runs with four workers whose threads a loop has
started (a park costs what it costs only then), natively and through C, N (3) times; the median of the differences is
bounded by 14 ns.  Within one run the two sorts alternate, so the load beside the check moves both (X185)."""
import argparse, os, statistics, sys, tempfile
import limited
from limited import run_limited

PROGRAM = """PR link "pa68ffitest" PR
BEGIN
  MODE Cmp = PROC (REF INT, REF INT) INT32;
  PROC (REF INT, INT, INT, Cmp) VOID qsort_routine = NEST C "qsort";
  PROC (REF INT, INT, INT, FOREIGN) VOID qsort_c = NEST C "qsort";
  PROC FOREIGN c_cmp = NEST C "ffitest_cmp64_address";
  PROC INT c_count = NEST C "ffitest_compared_count";
  PROC INT clock = NEST C "ffitest_ns";
  [] INT warm = DPAR FOR i TO 4096 DO i * i OD;
  INT n = 200000, rounds = 10; INT compared := 0;
  PROC ascending = (REF INT a, REF INT b) INT32: BEGIN compared +:= 1; SHORTEN SIGN (a - b) END;
  REF [] INT data = HEAP [1 : n] INT; INT seed := warm[2];
  PROC fill = VOID: FOR i TO n DO seed := (seed * 1103515245 + 12345) MOD 2147483648; data[i] := seed OD;
  INT tc := 0, tr := 0, cc := 0;
  TO rounds DO
    fill; INT t0 = clock; qsort_c (data[1], n, 8, c_cmp); tc +:= clock - t0; cc +:= c_count;
    fill; INT t1 = clock; qsort_routine (data[1], n, 8, ascending); tr +:= clock - t1
  OD;
  print ((fixed (tc / cc, 0, 3), " ", fixed (tr / compared, 0, 3), newline))
END
"""
BOUND = 14.0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--cc", required=True); ap.add_argument("--lib", required=True)
    ap.add_argument("--runs", type=int, default=3)
    a = ap.parse_args()
    failed = False
    with tempfile.TemporaryDirectory(prefix="cbcost.") as d:
        src = os.path.join(d, "cbcost.a68"); open(src, "w").write(PROGRAM)
        for name, cmd in (("native", a.nc), ("through C", a.cc)):
            exe = os.path.join(d, "cbcost_" + name.split()[0])
            r = run_limited(cmd.split() + ["-L", a.lib, "-o", exe, src], 600)
            if r.returncode != 0: print(f"FAIL cbcost {name}: the program does not compile:\n{r.stderr[-2000:]}"); failed = True; continue
            diffs = []
            for k in range(a.runs):
                r = run_limited([exe], 300, env=dict(os.environ, PA68_WORKERS="4", LD_LIBRARY_PATH=a.lib, PA68_MEASURE_NS="0", PA68_CHUNK_NS="0"))
                if r.returncode != 0: print(f"FAIL cbcost {name}: status {r.returncode}\n{r.stderr[-2000:]}"); failed = True; break
                c, routine = (float(x) for x in r.stdout.split())
                diffs.append(routine - c)
            if diffs:
                m = statistics.median(diffs)
                ok = m <= BOUND
                print(f"{'PASS' if ok else 'FAIL'} cbcost {name}: a callback adds {m:.2f} ns to a comparison (median of {len(diffs)}, bound {BOUND} ns; {', '.join('%.2f' % x for x in diffs)})")
                failed |= not ok
    sys.exit(1 if failed else 0)

if __name__ == "__main__": main()
