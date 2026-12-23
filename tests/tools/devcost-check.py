#!/usr/bin/env python3
"""devcost-check.py --build S0 [--rounds R] [--keep]: the scheduler of shared memory on the machine's CUDA device, judged
by the wall clock (X177g; plan/x177_design.md 6.4; doc/vec/checks.md, "The scheduler on a device"): what it saves
against the driver alone (PA68_VEC_TUNE=plan=driver: the same program, the same launches, every move left to the driver's faults).

Rows of 2^23 binary64 elements (64 MiB) in VEC storage, a budget of 4 GiB, one worker, every computation offered to the
device (offload=always):
  moves     a row the host wrote, summed five times: the scheduler brings it to the device by one prefetch before the
            first launch, the driver alone by the device's faults: the scheduler's run at most --moves (0.75) of the
            driver alone's (measured 0.48 to 0.53 on driver 620.73.04, 0.44 to 0.54 on 595.91.07);
  results   a + b five times, the host reading every 64th element of each result: the scheduler moves the operands to
            the device before the first launch and each fresh result before its launch, the driver alone lets the device
            fault them in; a result of 64 MiB is beyond `return` (1 MiB) and comes home by the host's faults either way:
            at most --results (0.88) (0.72 to 0.75 on 620, 0.73 to 0.77 on 595);
  hostonly  a VEC row the host alone writes and reads: at most --hostonly (1.10) of the same program with the row on the
            heap (0.95 to 1.02 on 620, 0.91 to 1.07 on 595: the row's pages are the host's, nothing moves);
  returns   a row summed five times, the host writing one element in each of its granules between two sums: measured and
            not held.  The scheduler returns the row home by moves behind each sum (the table's rule: the host writes after
            a consumer) and the plan moves it back; the driver alone lets the host's writes and the next launch fault it
            home and back, and on this device the two take 0.92 to 0.96 of each other's time: too close for a bound of the
            wall clock.  The return rule's decisions are judged on the sim (sched-check.py in make check-vec).
Each program times itself (a clock read behind the host's filling and before its end through C's clock_gettime: the
start of a program on this driver scatters by 50 ms); the ways of a shape run one after the other in a round, the order
turned every round; a bound holds the median over --rounds (7) of the within-round ratio (X185).  Every way prints the
same, and the scheduler's runs say that the device computed (the report's offers done there).

Not here, by the rules for the device: a working set beyond the device's memory (P7's three passes over 1.25 times it)
probes the edge of the device's storage, and goes to the simulated device (schedcost-check.py's evict); nothing here
addresses anything beyond its own buffers or comes near the device's memory.  The table of sites changes nothing
measurable on this device in these shapes (with PA68_VEC_SITES=off every ratio is within 0.01 of the table's: the
history of the first offer decides the rest), so the table is judged on the sim (schedcost-check.py).
The facts are measured first, into the check's own directory (pa68devices --measure cuda).  Not tried where no CUDA
device attaches.  On demand and in the nightly (make check-vec-device), never in a validation."""
import argparse, os, re, shutil, statistics, sys, tempfile, threading
threading.stack_size(16 << 20)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

N = 1 << 23
CLOCK = """  PROC (SHORT INT, REF [] INT) SHORT INT clock_gettime = NEST C "clock_gettime";
  PROC now = INT: BEGIN [1 : 2] INT t; VOID (clock_gettime (SHORT 1, t)); t[1] * 1000000000 + t[2] END;"""
# shape: (rows, body, the ways in a round, the way the ratio is taken against, the bound's option)
SHAPES = {
    "moves": ("d", "TO 5 DO s +:= sum_real (d) OD", ("sched", "driver"), "driver", "moves"),
    "results": ("ab", "TO 5 DO [] REAL c = a + b; FOR i FROM 1 BY 64 TO n DO s +:= c[i] OD OD", ("sched", "driver"), "driver", "results"),
    "returns": ("d", "TO 5 DO s +:= sum_real (d); FOR i FROM 1 BY 8192 TO n DO d[i] := d[i] + 1.0 OD OD", ("sched", "driver"), "driver", None),
    "hostonly": ("d", "TO 5 DO FOR i TO n DO d[i] := d[i] + 1.0 OD OD", ("sched", "heap"), "heap", "hostonly"),
}

def program(shape, gen):
    rows, body = SHAPES[shape][0], SHAPES[shape][1]
    decl = ("  %s [1 : n] REAL d;\n  FOR i TO n DO d[i] := i / 3.0 OD;" % gen if rows == "d" else
            "  %s [1 : n] REAL a, b;\n  FOR i TO n DO a[i] := i / 3.0; b[i] := 0.5 OD;" % gen)
    return "\n".join(["COMMENT devcost-check.py: %s, %s rows of %d elements COMMENT" % (shape, gen, N), "ACCESS PARALLEL, ROWS", "BEGIN", CLOCK,
                      "  INT n = %d;" % N, decl, "  REAL s := 0.0;", "  INT t0 = now;", "  " + body + ";", "  INT t1 = now;",
                      "  print ((fixed (s, 0, 3), newline));", "  print ((\"pa68-elapsed \", whole (t1 - t0, 0), newline))", "END"]) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--rounds", type=int, default=7); ap.add_argument("--keep", action="store_true")
    ap.add_argument("--moves", type=float, default=0.75); ap.add_argument("--results", type=float, default=0.88); ap.add_argument("--hostonly", type=float, default=1.10)
    ap.add_argument("--shape", default=None)
    a = ap.parse_args(); s0 = os.path.abspath(a.build); tree = os.getcwd()
    devs = run_limited([os.path.join(s0, "pa68devices"), "cuda"], 120)
    u = re.search(r"^uuid = ([0-9a-f]{32})", devs.stdout, re.M)
    if devs.returncode != 0 or not u: print("devcost-check: not tried (no CUDA device attaches)"); return 0
    scratch = tempfile.mkdtemp(prefix="devcost-", dir=os.environ.get("TMPDIR")); facts = os.path.join(scratch, "facts")
    bad = []
    def fail(m): print("devcost-check: FAIL " + m, flush=True); bad.append(m)
    try:
        p = run_limited([os.path.join(s0, "pa68devices"), "--measure", "cuda", "--uuid", u.group(1), "--limit", "120"], 600,
                        env=dict({k: v for k, v in os.environ.items() if not k.startswith("PA68_")}, XDG_CACHE_HOME=facts))
        if p.returncode != 0: print("devcost-check: FAIL the facts of the device: status %s: %s" % (p.returncode, p.stderr[-400:])); return 1
        exes = {}
        for shape in SHAPES:
            if a.shape and shape != a.shape: continue
            for gen in (("VEC", "HEAP") if "heap" in SHAPES[shape][2] else ("VEC",)):
                src = os.path.join(scratch, "%s_%s.a68" % (shape, gen)); open(src, "w").write(program(shape, gen))
                c = run_limited([os.path.join(s0, "pa68nc"), "--standard", "rt/prelude/standard.a68", src, "-o", src[:-4]], 900, cwd=tree)
                if c.returncode != 0: print("devcost-check: FAIL compiling %s: %s" % (src, c.stderr[-600:])); return 1
                exes[(shape, gen)] = src[:-4]
        def env_for(way):
            e = {k: v for k, v in os.environ.items() if not k.startswith("PA68_") and k != "XDG_CACHE_HOME"}
            e.update({"PA68_VEC": "cuda", "PA68_VEC_TUNE": "attach=wait,offload=always" + (",plan=driver" if way == "driver" else ""),
                      "PA68_VEC_VERBOSE": "1", "PA68_VEC_MEMORY": "4G", "PA68_WORKERS": "1", "PA68_DEVICES": os.path.join(s0, "pa68devices"),
                      "XDG_CACHE_HOME": facts})
            return e
        for shape, (rows, body, ways, against, opt) in SHAPES.items():
            if a.shape and shape != a.shape: continue
            times = {w: [] for w in ways}; outs = set()
            for r in range(a.rounds):
                for way in (ways if r % 2 == 0 else tuple(reversed(ways))):
                    d = tempfile.mkdtemp(dir=scratch)
                    p = run_limited([exes[(shape, "HEAP" if way == "heap" else "VEC")]], 300, env=env_for(way), cwd=d)
                    el = [l for l in p.stdout.splitlines() if l.startswith("pa68-elapsed ")]
                    if p.returncode != 0 or len(el) != 1: fail("%s %s: status %s: %s %s" % (shape, way, p.returncode, p.stdout[-200:], p.stderr[-600:])); break
                    times[way].append(int(el[0].split()[1]) * 1e-9)
                    outs.add("\n".join(l for l in p.stdout.splitlines() if not l.startswith("pa68-elapsed ")))
                    if way == "sched" and against == "driver" and not re.search(r"^pa68 vec: offers 5: 5 done on a device;", p.stderr, re.M):
                        fail("%s: the scheduler's run did not do every offer on the device: %s" % (shape, " | ".join(l for l in p.stderr.splitlines() if "offers" in l)[:300])); break
                    shutil.rmtree(d, ignore_errors=True)
                else: continue
                break
            if any(len(times[w]) != a.rounds for w in ways): continue
            if len(outs) != 1: fail("%s: the ways print differently: %s" % (shape, " | ".join(sorted(outs))[:400]))
            rat = [x / y for x, y in zip(times["sched"], times[against])]; m = statistics.median(rat); bound = getattr(a, opt) if opt else None
            print("devcost-check: %-8s sched %.1f ms, %s %.1f ms (medians); within the rounds sched / %s %.3f (%s), %s" %
                  (shape, statistics.median(times["sched"]) * 1e3, against, statistics.median(times[against]) * 1e3, against, m,
                   " ".join("%.2f" % x for x in rat), "bound %.2f" % bound if bound else "not held (below)"), flush=True)
            if bound and m > bound: fail("%s: the scheduler's run %.3f of the %s's, the bound %.2f" % (shape, m, "driver alone" if against == "driver" else "heap", bound))
    finally:
        if not a.keep: shutil.rmtree(scratch, ignore_errors=True)
        else: print("devcost-check: kept " + scratch)
    if bad: print("devcost-check: %d failures" % len(bad)); return 1
    print("devcost-check: ok"); return 0

if __name__ == "__main__":
    sys.exit(main())
