#!/usr/bin/env python3
"""schedscale-check.py --build S0: what the scheduler of shared memory costs grows no faster than the work (the review of
X177b+c, F8, F10, F11).  Four shapes, each at two sizes, natively on the sim (tests/vec/records/sched_big.rec):

  fewunits   one row of 4 KiB summed n times (every sum's result a unit until its block is freed, but in a list of
             candidates only while it lies on the device: at most four units listed; the second review's N1)
  results    a map's result below `return` (sent home behind its computation, a unit still) summed n times (N1: the
             result comes back by a prefetch at every plan; with the result no unit, every plan found its granules dead
             and pinned, and the dead list was walked and filled again; that walk is counted in the steps now)
  evictsort  m rows of 4 KiB kept and each summed twice on a device whose budget holds them only just (every plan evicts;
             twenty thousand units in the lists at the larger size)
  resident   the same with room for all (the units on the device: a plan touches W's alone)
  manyunits  m rows of 4 KiB in VEC storage kept, each a unit (an allocation finds its place in the treap)

A dead list that pinned granules keep filling cannot be made otherwise: a pinned granule lies under a unit of the working
set that pins it, and a unit lives until its block is freed; the scheduler says `dead-kept` where it meets one and
sched-check refuses it.

For each the scheduler's own count of its work (PA68_VEC_VERBOSE=1: "scheduler: ... steps N"), per offer (per row for
manyunits), may grow from the smaller size to the larger by at most STEP_LOG times the ratio of their logarithms (a
treap's depth grows so; the scheduler before the review grew by the ratio of the sizes, linear work an item).  Under
plan=driver the count must be nothing at all (the layer calls nothing of the scheduler there: the review's F10).

What that count leaves out is seen in the instructions: the last ITEMS items of a run, which find every unit there, are
counted on the thread that offers (tests/tools/steps.py), with the scheduler and with the driver alone
(PA68_VEC_TUNE=plan=driver: nothing of the scheduler runs).  What the scheduler adds to an item may grow as the count
may, and is at most MOST at the larger size.  These figures move by some hundred instructions
from run to run, whatever else the machine does.  (Until X270 the time of a whole run was held against three times the driver
alone's: a walk through eighty thousand units waits for the memory where the driver's run does not, and beside programs that
want it manyunits took ten times as long with the same instructions.)  What no count shows is a scheduler that sleeps or waits."""
import argparse, math, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steps

STEP_LOG = 2.0      # (the steps an item may grow by twice the growth of the logarithm of the size: a treap's depth)
ITEMS = 8           # the items whose instructions are counted
MOST = {"offer": 25000, "row": 4000}   # the instructions that the scheduler adds to an item (as measured: 7400 to 12 600 an offer, 1950 a row)
SHAPES = {
    "fewunits": ((12500, 50000), "16M", """ACCESS PARALLEL
BEGIN
  VEC [1 : 512] REAL a; FOR i TO 512 DO a[i] := i OD;
  REAL s := 0.0;
  PROC item = (INT k) VOID: s +:= sum_real (a);
{items}
  print ((fixed (s, 0, 1), newline))
END
"""),
    "results": ((5000, 40000), "16M", """ACCESS ROWS, PARALLEL
BEGIN
  PROC mk = [] REAL: BEGIN VEC [1 : 512] REAL a, b; FOR i TO 512 DO a[i] := i; b[i] := 0.5 OD; a + b END;
  [] REAL c = mk;
  REAL s := 0.0;
  PROC item = (INT k) VOID: s +:= sum_real (c);
{items}
  print ((fixed (s, 0, 1), newline))
END
"""),
    "evictsort": ((2000, 20000), None, """ACCESS PARALLEL
BEGIN
  INT m = {n};
  [1 : m] REF [] REAL keep;
  FOR k TO m DO keep[k] := VEC [1 : 512] REAL; FOR i TO 512 DO keep[k][i] := i + k OD OD;
  PROC go = (REF [] REAL r) REAL: sum_real (r);
  REAL s := 0.0;
  PROC item = (INT k) VOID: s +:= go (keep[k]);
  FOR k TO m DO item (k) OD;
{items}
  print ((fixed (s, 0, 1), newline))
END
"""),
    "resident": ((2000, 20000), "1G", None),
    "manyunits": ((10000, 80000), "64M", """BEGIN
  INT m = {n};
  [1 : m] REF [] REAL keep;
  PROC item = (INT k) VOID: BEGIN keep[k] := VEC [1 : 512] REAL; keep[k][1] := k END;
{items}
  REAL s := 0.0; FOR k TO m DO s +:= keep[k][1] OD;
  print ((fixed (s, 0, 1), newline))
END
"""),
}

def program(text, n):
    """a shape of n items, the last of them counted"""
    items = '  FOR k TO %d DO item (k) OD;\n  count ("nothing", VOID: SKIP); count ("items", VOID: FOR k FROM %d TO %d DO item (k) OD);' % (n - ITEMS, n - ITEMS + 1, n)
    return steps.LINK + text.replace("BEGIN\n", "BEGIN\n" + steps.PROLOGUE, 1).replace("{items}", items).replace("{n}", str(n))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--records", default="tests/vec/records")
    a = ap.parse_args()
    s0 = os.path.abspath(a.build); rec = os.path.abspath(os.path.join(a.records, "sched_big.rec"))
    scratch = tempfile.mkdtemp(prefix="schedscale.", dir=os.environ.get("TMPDIR")); bad = []
    counts = steps.Steps(scratch)
    def once(exe, mem, tune):
        """the instructions of an item (none where the processor does not count them), what the program printed, the report"""
        try: got = counts.cases([exe], {"PA68_VEC": "sim:" + rec, "PA68_VEC_TUNE": "attach=wait,offload=" + tune, "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "1",
                                        "PA68_VEC_MEMORY": mem, "PA68_DEVICES": os.path.join(s0, "pa68devices")})["items"][0] / ITEMS
        except steps.NotHad as e: got = None; not_had.add(str(e))
        return got, [l for l in counts.output.splitlines() if not l.startswith("case ")], counts.report
    not_had = set()
    for shape, (sizes, mem, text) in SHAPES.items():
        text = text or SHAPES["evictsort"][2]
        per, added = [], []; what = "row" if shape == "manyunits" else "offer"
        for n in sizes:
            m = mem or "%dK" % (n * 4 + 64)   # (evictsort: a budget the rows fill: every plan evicts)
            try:
                exe = counts.compiled(os.path.join(s0, "pa68nc"), "%s_%d" % (shape, n), program(text, n))
                with_it, printed, report = once(exe, m, "always"); alone, printed_alone, report_alone = once(exe, m, "always,plan=driver")
            except steps.Failed as e: bad.append("%s %d: %s" % (shape, n, e)); continue
            if printed != printed_alone: bad.append("%s %d: the scheduler printed %r, the driver alone %r" % (shape, n, printed, printed_alone)); continue
            st = re.search(r"scheduler: units \d+ \(at most \d+\), listed at most (\d+), steps (\d+)", report)
            of = re.search(r"offers (\d+):", report)
            if not st: bad.append("%s %d: no count of the scheduler's work in the report" % (shape, n)); continue
            work = int(of.group(1)) if (of and what == "offer") else n
            per.append(int(st.group(2)) / max(work, 1))
            if not re.search(r"scheduler: units 0 \(at most 0\), listed at most 0, steps 0 ", report_alone):   # (F10: under plan=driver nothing of the scheduler runs)
                bad.append("%s %d: under plan=driver the scheduler worked: %r" % (shape, n, (re.search(r"scheduler: [^\n]*", report_alone) or re.search("", "")).group(0)))
            if shape in ("fewunits", "results") and int(st.group(1)) > 4:   # (F11, N1: a result at home is in no list)
                bad.append("%s %d: %s units listed at most, the row and a result or two expected" % (shape, n, st.group(1)))
            if with_it is not None and alone is not None: added.append(with_it - alone)
            print("schedscale: %-9s %6d  %8.1f steps a %s; %s" % (shape, n, per[-1], what, "%.0f instructions, the driver alone %.0f" % (with_it, alone) if len(added) == len(per) else "its instructions not had"))
            if n == sizes[-1] and len(added) == len(per) and added[-1] > MOST[what]: bad.append("%s %d: the scheduler adds %.0f instructions to a %s (at most %d)" % (shape, n, added[-1], what, MOST[what]))
        allowed = STEP_LOG * math.log2(sizes[1]) / math.log2(sizes[0])
        if len(added) == 2 and added[1] > allowed * added[0]:
            bad.append("%s: the scheduler adds %.0f instructions to a %s at %d, %.0f at %d: more than %.2f times" % (shape, added[0], what, sizes[0], added[1], sizes[1], allowed))
        if len(per) == 2 and per[1] > allowed * per[0]:
            bad.append("%s: %.1f steps an item at %d, %.1f at %d: more than %.2f times" % (shape, per[0], sizes[0], per[1], sizes[1], allowed))
    shutil.rmtree(scratch, ignore_errors=True)
    for why in not_had: steps.not_had("schedscale, the instructions of an item", why)
    for b in bad: print("schedscale: " + b)
    print("schedscale: %s" % ("the scheduler's work grows with the work, not with what it holds" if not bad else "%d failures" % len(bad)))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
