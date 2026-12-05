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
treap's depth grows so; the scheduler before the review grew by the ratio of the sizes, linear work an item), and the wall time with the scheduler
may exceed TIME_FACTOR times the driver alone's (PA68_VEC_TUNE=plan=driver: nothing of the scheduler runs) by at most
TIME_SLACK seconds at the larger size: the two run one after the other in each of three rounds (the order turned every
round), and the median over the rounds of the excess of a round is bounded (X185: the least of three of either, taken at
other moments, moved with the load beside the check).  The count is exact and judges the growth; the time is a coarse guard (load moves it).  Under
plan=driver the count must be nothing at all (the layer calls nothing of the scheduler there: the review's F10)."""
import argparse, math, os, re, shutil, statistics, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

STEP_LOG = 2.0      # (the steps an item may grow by twice the growth of the logarithm of the size: a treap's depth)
TIME_FACTOR, TIME_SLACK = 3.0, 0.25
SHAPES = {
    "fewunits": ((12500, 50000), "16M", """ACCESS PARALLEL
BEGIN
  VEC [1 : 512] REAL a; FOR i TO 512 DO a[i] := i OD;
  REAL s := 0.0;
  TO {n} DO s +:= sum_real (a) OD;
  print ((fixed (s, 0, 1), newline))
END
"""),
    "results": ((5000, 40000), "16M", """ACCESS ROWS, PARALLEL
BEGIN
  PROC mk = [] REAL: BEGIN VEC [1 : 512] REAL a, b; FOR i TO 512 DO a[i] := i; b[i] := 0.5 OD; a + b END;
  [] REAL c = mk;
  REAL s := 0.0;
  TO {n} DO s +:= sum_real (c) OD;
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
  TO 2 DO FOR k TO m DO s +:= go (keep[k]) OD OD;
  print ((fixed (s, 0, 1), newline))
END
"""),
    "resident": ((2000, 20000), "1G", None),
    "manyunits": ((10000, 80000), "64M", """BEGIN
  INT m = {n};
  [1 : m] REF [] REAL keep;
  FOR k TO m DO keep[k] := VEC [1 : 512] REAL; keep[k][1] := k OD;
  REAL s := 0.0; FOR k TO m DO s +:= keep[k][1] OD;
  print ((fixed (s, 0, 1), newline))
END
"""),
}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--records", default="tests/vec/records")
    a = ap.parse_args()
    s0 = os.path.abspath(a.build); rec = os.path.abspath(os.path.join(a.records, "sched_big.rec"))
    scratch = tempfile.mkdtemp(prefix="schedscale.", dir=os.environ.get("TMPDIR")); bad = []
    def once(exe, mem, tune):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        env.update({"PA68_VEC": "sim:" + rec, "PA68_VEC_TUNE": "attach=wait,offload=" + tune, "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "1",
                    "PA68_VEC_MEMORY": mem, "PA68_DEVICES": os.path.join(s0, "pa68devices")})
        t0 = time.monotonic(); p = run_limited([exe], 300, env=env, cwd=scratch); return p, time.monotonic() - t0
    def rounds_of(exe, mem):
        """three rounds of a run with the scheduler and one with the driver alone, the order turned every round: the last
        runs of either, the medians of their times, the median of the rounds' excess over TIME_FACTOR times the driver's"""
        ts, tds, excess = [], [], []
        for j in range(3):
            for tune in (("always", "always,plan=driver") if j % 2 == 0 else ("always,plan=driver", "always")):
                q, t = once(exe, mem, tune)
                if tune == "always": p = q; ts.append(t)
                else: pd = q; tds.append(t)
            excess.append(ts[-1] - TIME_FACTOR * tds[-1])
        return p, pd, statistics.median(ts), statistics.median(tds), statistics.median(excess)
    for shape, (sizes, mem, text) in SHAPES.items():
        text = text or SHAPES["evictsort"][2]
        per = []
        for n in sizes:
            src = os.path.join(scratch, "%s_%d.a68" % (shape, n)); exe = src[:-4]
            open(src, "w").write(text.replace("{n}", str(n)))
            c = run_limited([os.path.join(s0, "pa68nc"), src, "-o", exe], 300, cwd=scratch)
            if c.returncode: bad.append("%s %d: the compilation failed: %s" % (shape, n, c.stderr[-300:])); continue
            m = mem or "%dK" % (n * 4 + 64)   # (evictsort: a budget the rows fill: every plan evicts)
            p, q, t, td, over = rounds_of(exe, m)
            if p.returncode or q.returncode: bad.append("%s %d: status %d, the driver alone %d" % (shape, n, p.returncode, q.returncode)); continue
            if p.stdout != q.stdout: bad.append("%s %d: the scheduler printed %r, the driver alone %r" % (shape, n, p.stdout[:60], q.stdout[:60])); continue
            st = re.search(r"scheduler: units \d+ \(at most \d+\), listed at most (\d+), steps (\d+)", p.stderr)
            of = re.search(r"offers (\d+):", p.stderr)
            if not st: bad.append("%s %d: no count of the scheduler's work in the report" % (shape, n)); continue
            work = int(of.group(1)) if (of and shape != "manyunits") else n
            per.append(int(st.group(2)) / max(work, 1))
            if not re.search(r"scheduler: units 0 \(at most 0\), listed at most 0, steps 0 ", q.stderr):   # (F10: under plan=driver nothing of the scheduler runs)
                bad.append("%s %d: under plan=driver the scheduler worked: %r" % (shape, n, (re.search(r"scheduler: [^\n]*", q.stderr) or re.search("", "")).group(0)))
            if shape in ("fewunits", "results") and int(st.group(1)) > 4:   # (F11, N1: a result at home is in no list)
                bad.append("%s %d: %s units listed at most, the row and a result or two expected" % (shape, n, st.group(1)))
            print("schedscale: %-9s %6d  %8.1f steps a %s; %.3f s, the driver alone %.3f s (medians of 3 rounds; the excess over %.1f times the driver's %.3f s)"
                  % (shape, n, per[-1], "row" if shape == "manyunits" else "offer", t, td, TIME_FACTOR, over))
            if n == sizes[-1] and over > TIME_SLACK: bad.append("%s %d: %.3f s against the driver alone's %.3f s, an excess of %.3f s over %.1f times it (the median of 3 rounds; at most %.2f s)" % (shape, n, t, td, over, TIME_FACTOR, TIME_SLACK))
        allowed = STEP_LOG * math.log2(sizes[1]) / math.log2(sizes[0])
        if len(per) == 2 and per[1] > allowed * per[0]:
            bad.append("%s: %.1f steps an item at %d, %.1f at %d: more than %.2f times" % (shape, per[0], sizes[0], per[1], sizes[1], allowed))
    shutil.rmtree(scratch, ignore_errors=True)
    for b in bad: print("schedscale: " + b)
    print("schedscale: %s" % ("the scheduler's work grows with the work, not with what it holds" if not bad else "%d failures" % len(bad)))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
