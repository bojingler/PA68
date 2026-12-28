#!/usr/bin/env python3
"""schedcost-check.py --build S0 [--records DIR] [--programs DIR]: what the scheduler of shared memory saves, on the
simulated device's modelled clock (X177c; plan/x177_design.md 4.11).  A placement and a move change no value, so its
worth is a cost, and the sim counts it (its clocks, its moves by kind), which is the same whatever else runs on the
machine.  Each program of tests/vec/sched is compiled natively and run under tests/vec/records/sched.rec three ways:
with the scheduler and the table of sites, with PA68_VEC_SITES=off (no table: the history only), and with
PA68_VEC_TUNE=plan=driver (the driver alone: the build without the scheduler, the baseline).  Bounds, each one the
driver alone fails:

  evict (three rows, a budget of two)  the scheduler's modelled time at most 0.9 times the driver's; no fault of a
                                        launch (every granule moved by a prefetch before it); no host fault
  evict (a budget of all three)        the same: at most 0.6 times; no fault of a launch
  returns (rows written between)        one host fault, the one that teaches the rule which granule the host takes (the
                                        table's first return sends the row home whole, a guess made once; the second
                                        return nothing; from the third on the granule taken), and less time than the
                                        driver alone's (the second review's N5: the row went home whole every pass and
                                        the host never faulted, so the host's part was never learned);
                                        without the table the first pass faults (the history has not seen it yet), and
                                        that pass only, and no launch faults (the refresh sees what the host took home)
  results                               no host fault (results below `return` come home by a prefetch)
  hostonly                              the block in the host's memory, nothing moved
  sparse_returns (tests/vec/plans, 8 MiB rows, one element written between ten passes; sched_big.rec): the scheduler's
                                        modelled time and the host's faults together at most 0.45 times the driver's (the
                                        return rule sends home the granule the host took, not the row: the review's F7)
  retmove_100, retmove_60 (tests/vec/plans, the written granule moves every pass; sched_big.rec): at most 0.9 times the
                                        driver's (the second review's N4: the granules the host ever took went home
                                        every pass; 5.47 and 3.38 times on the build the review read, 0.67 and 0.63 now)
  a row of N granules written in its first granule between 100 passes, N = 1, 2, 15, 16, 17, 32 (both sides of the
  threshold of 16 granules the return rule had): every N at most 0.8 times the driver's (N5: a small unit went home
                                        whole and never learned the host's part; 1.59 and 1.67 times for 15 and 16
                                        on the build the review read, 0.52 to 0.53 for every N now)

The figures of 2026-12-04 (the scheduler against the driver alone): 0.375 against 0.457 ms, 0.225 against 0.457 ms,
returns 0.311 against 0.418 ms with 0 host faults against 9, results 0.128 against 0.208 ms with 0 against 3; after the review
of X177b+c sparse_returns 1.70 + 0.013 ms against 4.53 + 0.39 ms (the whole rows: 9.68 ms on the device)."""
import argparse, os, re, shutil, sys, tempfile, threading
threading.stack_size(16 << 20)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

THR = """ACCESS PARALLEL
BEGIN
  INT n = %d * 8192 - 2;
  VEC [1 : n] REAL d;
  FOR i TO n DO d[i] := 1.0 OD;
  REAL s := 0.0;
  FOR k TO 100 DO s +:= sum_real (d); d[1 + k] := 2.0 OD;
  print ((fixed (s, 0, 1), newline))
END
"""

def facts(report):
    def num(pat, cast=float):
        m = re.search(pat, report); return cast(m.group(1)) if m else None
    return {"time": num(r"modelled time ([0-9.e+-]+) s"), "launch_faults": num(r"launches' faults (\d+)", int),
            "host_faults": num(r"host faults (\d+)", int), "host_time": num(r"the host's faults ([0-9.e+-]+) s"),
            "moves": num(r"moves to the device (\d+)", int), "domain1": re.search(r"bytes in the host's memory", report) is not None,
            "shared": re.search(r"bytes in shared", report) is not None}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--records", default="tests/vec/records"); ap.add_argument("--programs", default="tests/vec/sched")
    a = ap.parse_args()
    s0 = os.path.abspath(a.build); rec = os.path.join(os.path.abspath(a.records), "sched.rec"); progs = os.path.abspath(a.programs)
    scratch = tempfile.mkdtemp(prefix="schedcost.", dir=os.environ.get("TMPDIR"))
    failures = []
    def run(name, memory, how="always", sites=None, where=None, record=None, want=True):
        where = where or progs; exe = os.path.join(scratch, name)
        if not os.path.exists(exe):
            p = run_limited([os.path.join(s0, "pa68nc"), os.path.join(where, name + ".a68"), "-o", exe], 900, cwd=scratch)
            if p.returncode != 0: failures.append("%s: the compilation ended with %d" % (name, p.returncode)); return None
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        env.update({"PA68_VEC": "sim:" + (record or rec), "PA68_VEC_TUNE": "attach=wait,offload=" + how, "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "1",
                    "PA68_VEC_MEMORY": memory, "PA68_DEVICES": os.path.join(s0, "pa68devices")})
        if sites: env["PA68_VEC_SITES"] = sites
        d = tempfile.mkdtemp(dir=scratch)
        p = run_limited([exe], 300, env=env, cwd=d)
        expected = open(os.path.join(where, name + ".out")).read() if want else p.stdout
        if p.returncode != 0 or p.stdout != expected: failures.append("%s (%s, %s): status %d, output %r" % (name, memory, how, p.returncode, p.stdout[:80])); return None
        f = facts(p.stderr); f["stdout"] = p.stdout
        print("schedcost: %-8s %-5s %-19s %-5s time %s s, launches' faults %s, host faults %s (%s s)" % (name, memory, how, sites or "table", f["time"], f["launch_faults"], f["host_faults"], f["host_time"]))
        return f
    def bound(what, ok):
        if not ok: failures.append(what)
    for memory, ratio in (("768K", 0.9), ("64M", 0.6)):
        s, d = run("evict", memory), run("evict", memory, "always,plan=driver")
        if s and d:
            bound("evict %s: the scheduler's modelled time %s s, more than %.1f times the driver's %s s" % (memory, s["time"], ratio, d["time"]), s["time"] <= ratio * d["time"])
            bound("evict %s: %s faults of a launch with the scheduler" % (memory, s["launch_faults"]), s["launch_faults"] == 0)
            bound("evict %s: %s host faults with the scheduler" % (memory, s["host_faults"]), s["host_faults"] == 0)
            bound("evict %s: the driver alone has no fault of a launch (the bound tells nothing)" % memory, d["launch_faults"] > 0)
    s, o, d = run("returns", "4M"), run("returns", "4M", sites="off"), run("returns", "4M", "always,plan=driver")
    if s and o and d:
        bound("returns: %s host faults (%s s) with the scheduler and the table, two expected (X177d: what the host took in two passes in a row goes home)" % (s["host_faults"], s["host_time"]), s["host_faults"] == 2)
        bound("returns: the scheduler's %s s with the host's faults, not below the driver alone's %s s" % (s["time"] + s["host_time"], d["time"] + d["host_time"]),
              s["time"] + s["host_time"] < d["time"] + d["host_time"])
        bound("returns: no host fault without the table (its first pass is before any history: the bound tells nothing)", o["host_faults"] > 0)
        # (without the table the history learns from the first pass: the refresh sees that the host took the row home, the
        # return rule sends it home behind the later passes, and the row's next move to the device is a prefetch)
        bound("returns without the table: %s host faults, the history did not learn after the second pass" % o["host_faults"], o["host_faults"] == 2)
        bound("returns without the table: %s faults of a launch: the refresh did not see the host take the row home" % o["launch_faults"], o["launch_faults"] == 0)
        bound("returns: no host fault by the driver alone (the bound tells nothing)", d["host_faults"] > 0)
    s, d = run("results", "4M"), run("results", "4M", "always,plan=driver")
    if s and d:
        bound("results: %s host faults with the scheduler" % s["host_faults"], s["host_faults"] == 0)
        bound("results: no host fault by the driver alone (the bound tells nothing)", d["host_faults"] > 0)
    plans = os.path.join(os.path.dirname(progs), "plans"); big = os.path.join(os.path.abspath(a.records), "sched_big.rec")
    s, d = run("sparse_returns", "64M", where=plans, record=big), run("sparse_returns", "64M", "always,plan=driver", where=plans, record=big)
    if s and d:
        st, dt = s["time"] + s["host_time"], d["time"] + d["host_time"]
        # (0.35 as built; 1.97 where a large row nothing is known of is sent home whole: the host's writes then fault
        # nothing, so nothing is ever known, and the row goes home whole behind every pass)
        bound("sparse_returns: the scheduler %s s with the host's faults, more than 0.45 times the driver's %s s" % (st, dt), st <= 0.45 * dt)
        bound("sparse_returns: no host fault by the driver alone (the bound tells nothing)", d["host_faults"] > 0)
    for name, worst in (("retmove_100", 0.9), ("retmove_60", 0.9)):
        s, d = run(name, "64M", where=plans, record=big), run(name, "64M", "always,plan=driver", where=plans, record=big)
        if s and d:
            st, dt = s["time"] + s["host_time"], d["time"] + d["host_time"]
            bound("%s: the scheduler %s s with the host's faults, more than %.1f times the driver's %s s" % (name, st, worst, dt), st <= worst * dt)
    # (N5) both sides of the threshold the return rule had: a row of N granules, one element of its first written between passes
    gen = tempfile.mkdtemp(prefix="thr.", dir=scratch); ratios = []
    for N in (1, 2, 15, 16, 17, 32):
        name = "thr_%d" % N
        open(os.path.join(gen, name + ".a68"), "w").write(THR % N)
        s = run(name, "64M", where=gen, record=big, want=False); d = run(name, "64M", "always,plan=driver", where=gen, record=big, want=False)
        if s and d:
            if s["stdout"] != d["stdout"]: failures.append("%s: the scheduler printed %r, the driver alone %r" % (name, s["stdout"], d["stdout"])); continue
            # (C1; the review of X177d) a host that takes the row every pass meets the return rule's probe every eighth return,
            # its cap (100 passes: 15 host faults as built; with a cap of 4 about 27; without a cap, about log2 of the passes, 9)
            bound("%s: %s host faults with the scheduler, more than sixteen" % (name, s["host_faults"]), s["host_faults"] <= 16)
            ratios.append((((s["time"] + s["host_time"]) / (d["time"] + d["host_time"])), name))
    if ratios:
        worst, name = max(ratios)
        print("schedcost: the rows of 1 to 32 granules written sparsely: at worst %.3f times the driver alone (%s)" % (worst, name))
        bound("%s: the scheduler at %.3f times the driver alone, more than 0.8" % (name, worst), worst <= 0.8)
    # (X177d, Q1) three passes over a working set of 1.25 budgets at the default piece: the kept part makes the second and the
    # third pass cheap (as built 0.14 for the sums and 0.31 for the maps since the review of X177d's C3; with the kept part
    # planted out 0.28 and 0.52)
    pieces_rec = os.path.join(os.path.abspath(a.records), "sched_pieces.rec")
    for name, worst in (("pieces_passes", 0.2), ("pieces_passes_map", 0.4)):
        s, d = run(name, "16M", record=pieces_rec), run(name, "16M", "always,plan=driver", record=pieces_rec)
        if s and d:
            st, dt = s["time"] + s["host_time"], d["time"] + d["host_time"]
            bound("%s: the scheduler %s s with the host's faults, more than %.1f times the driver's %s s" % (name, st, worst, dt), st <= worst * dt)
    # (X177d; X176e's review) a host that writes a different quarter or half of the row each pass: nothing goes home (what it
    # took in the last pass is not what it takes next), below the driver alone on the sim's clock (as built 0.78 and 0.80;
    # the rule of X177c, which sent the last pass's granules home, 1.17 and 1.04)
    for name, worst in (("retquarter", 0.9), ("rethalf", 0.9)):
        s, d = run(name, "64M", where=plans, record=big), run(name, "64M", "always,plan=driver", where=plans, record=big)
        if s and d:
            st, dt = s["time"] + s["host_time"], d["time"] + d["host_time"]
            bound("%s: the scheduler %s s with the host's faults, more than %.1f times the driver's %s s" % (name, st, worst, dt), st <= worst * dt)
    # (the review of X177d, C1) a host that wrote 40 granules of a row of 64 behind the first 150 of 300 sums: the probe's cap
    # learns the stop within 8 returns (as built 0.45 of the driver alone; without the cap 0.69, about a hundred returns late)
    s, d = run("retlong", "64M", where=plans, record=big), run("retlong", "64M", "always,plan=driver", where=plans, record=big)
    if s and d:
        st, dt = s["time"] + s["host_time"], d["time"] + d["host_time"]
        bound("retlong: the scheduler %s s with the host's faults, more than 0.55 times the driver's %s s" % (st, dt), st <= 0.55 * dt)
    # (C1) a host that stopped writing a row costs within a tenth of one that never wrote it (as built 1.004; 1.45 before)
    s, d = run("retstop", "64M", where=plans, record=big), run("retstop_never", "64M", where=plans, record=big)
    if s and d:
        st, dt = s["time"] + s["host_time"], d["time"] + d["host_time"]
        bound("retstop: the scheduler %s s with the host's faults, more than 1.1 times %s s where the host never writes" % (st, dt), st <= 1.1 * dt)
    s = run("hostonly", "4M")
    if s: bound("hostonly: the block is not in the host's memory, or something moved", s["domain1"] and not s["shared"] and s["moves"] == 0)
    shutil.rmtree(scratch, ignore_errors=True)
    if failures:
        print("\n".join(failures)); print("schedcost: %d failures" % len(failures)); return 1
    print("schedcost: the scheduler's moves cost less than the driver's alone on the sim's clock, and move by prefetch")
    return 0

if __name__ == "__main__":
    sys.exit(main())
