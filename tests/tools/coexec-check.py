#!/usr/bin/env python3
"""coexec-check.py --build S0 [--rounds R] [--case NAME]: co-execution (X177f; plan/x177_design.md 5.2) judged by the wall
clock on the simulated device: one computation divided between a device and the host where the model says it pays.

The device is the sim of a record that works on the host's memory (memory.unified: nothing moves, the sim's emulation of
moves costs nothing) and sleeps its modelled time (sim.sleep: a job takes what its model says, where that is longer than
the sim's own computing).  So the device of a record is as fast as the record says, and the host as fast as this machine
is: the record's [host] section is calibrated here first, from what the programs below take on the host alone
(offload=never) at one and two workers, the fixed parts of a run taken off (a program of the same rows that offers
nothing); the co-execution terms (rate.help_at, rate.split_lat) are pa68devices' measurement of this machine.  The
records are made from that (P9's cases on this machine: a host of one and of two threads, and a link that moves nothing):

  balanced1   one worker; the device takes one and a half times the host's time: the model gives the device two fifths,
              and the divided run must beat the faster side alone (at most --divided of it, 0.9: the model's own figure
              is 0.6; measured 0.69 for the map on a quiet machine and 0.81 beside 64 spinning processes, the sum 0.59
              and 0.60: two threads stream the same memory and write fresh pages of the result)
  balanced2   two workers (the caller and one helper of the pool: pa_x_help_run): the device twice the host's at two
  slowdev     the device a thousand times slower: its share is below half a granule, the model gives the whole to the
              host, and the run must be within --whole (1.08) of the host alone (the same work on both sides: what
              is measured is the scatter, and the model's cost per offer)

For each case and program (a map, a + b, of 2^22 elements offered 60 times, and a sum by PARALLEL's tree of 2^24
elements offered 30 times: rows beyond the caches) the variants run one after the other in a round (the order turned every round), each of them --each (3) times
interleaved: the host alone (offload=never), the device alone (split=never; not where the device is a thousand times
slower), the model (offload=model); and the program that offers nothing.  A round takes each variant's least time of its
runs in the round (other programs beside the check, a whole check's other half or a validation's lanes, slow a single
run by up to two fifths: slowdev's sum, the same work on both sides, had rounds of 0.74 to 1.44 beside a whole check
with one run a variant, and 0.76 to 1.44 in a defects run's clean copy); its ratio is the model's run over the faster
of the two alone, the fixed part taken off each; the bound holds the median over --rounds (7) rounds (X185's rule: least
times taken at other moments are no figure, so the least is taken within the round).  Every variant must print the
same; the report must say how the model decided: three offers in four divided at least over all the model's runs of a
case (the first offer may find the pool's threads only starting, and a division that a passing delay made slow keeps
a few offers whole until the history comes back), or every offer given to the host in every run; at two workers the
pool's other worker is called for three divisions in four at least and comes to half the calls at least (it is idle,
or still looking for a task behind the division before: a pool that calls idle workers only left it out, and the
timing alone did not tell, 0.875 of the faster side for the sum).  And the device
alone must take what its record says (offers x (launch latency + N / rate)): at most --device (1.2) of it, the median
of the rounds (with rows of 2^22 elements for both programs: 1.02 to 1.07 for the maps and the sum at one worker,
quiet, beside 64 spinning processes and beside a whole check, and 1.13 to 1.31 a round for the sum at two workers,
whose device's offer was a millisecond; with the sum's rows of 2^24, 0.99 to 1.06 for all four; a sim that sleeps its
model's time on top of its own computing took 1.25 to 2.2, and no other bound here saw it).

With --cuda (X177g) the same programs run on the machine's CUDA device instead, by the device's and the host's facts
as pa68devices measures them (cuda_main below: P9's table there, at 16 workers, the rows home or still).

What this does not see: F_split (the division's own cost) on the sim is a few microseconds, so a rule that leaves it out
loses nothing here; sched-check.py judges every division's decision from the model instead (P9's 1.54 times is a figure
of a real device, X177g's).  The scheduler's shared memory is judged for bits and decisions by vec-check.py, not for time:
the sim emulates every move by changing the protection of the granule, which no model counts."""
import argparse, collections, os, re, shutil, statistics, sys, tempfile, threading, time
threading.stack_size(16 << 20)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

N_OF = {"map": 1 << 22, "sum": 1 << 24}   # (rows beyond the caches: a sum of 2^22 reads one row of 32 MiB, a chiplet's L3,
                                          # and its time went with what else ran there; a map reads two and writes one)
ROUNDS_IN = {"map": 60, "sum": 30}   # (offers a run: the offers' time well above what a run's start scatters by)

def program(kind, rounds):
    body = {"map": "[] REAL r = a + b; x +:= r[n]", "sum": "x +:= sum_real (a)"}[kind]
    return "\n".join([
        "COMMENT coexec-check.py: %s, %d offers of rows of %d elements in VEC storage COMMENT" % (kind, rounds, N_OF[kind]),
        "ACCESS ROWS, PARALLEL", "BEGIN",
        "  INT n = %d, rounds = %d;" % (N_OF[kind], rounds),
        "  REF [] REAL a = VEC [1 : n] REAL, b = VEC [1 : n] REAL;",
        "  FOR i TO n DO a[i] := i / 3.0; b[i] := 0.5 OD;",
        "  REAL x := 0.0;",
        "  TO rounds DO %s OD;" % body,
        "  print ((float (x, 25, 17, 4), newline))", "END"]) + "\n"

def record(name, uuid, dev_rate, host):
    return "\n".join([
        "pa68 device record 1", "# coexec-check.py: %s (made by the check from this machine's host)" % name, "[device]",
        "name = sim %s" % name, "uuid = %s" % uuid, "memory.kinds = M0", "memory.unified = yes", "memory.total = 1G",
        "binary64 = native", "binary32.denormals = yes", "binary32.div = correct", "sim.sleep = yes",
        "rate.launch_lat = 1e-5", "rate.device_bw = 1e14", "rate.binary64 = %.6g" % dev_rate, "rate.int64 = %.6g" % dev_rate,
        "rate.conversion = %.6g" % dev_rate, "[host]"] + host) + "\n"


# ---- (X177g) on the machine's CUDA device: --cuda ----
CUDA_PLACES = ("home", "still")

def program_cuda(kind, place, rounds):
    """as program (), timed inside (a clock through C behind the filling and before the end: a start on this driver
    scatters by 50 ms); `home`: the host writes one element in every 8192 of each operand between two offers (a
    granule's pages each: what lies on the device comes home by the host's faults, every offer finds its rows home)"""
    body = {"map": "[] REAL r = a + b; x +:= r[n]", "sum": "x +:= sum_real (a)"}[kind]
    touch = "FOR i FROM 1 BY 8192 TO n DO a[i] := a[i] + 0.0; b[i] := b[i] + 0.0 OD; " if place == "home" else ""
    return "\n".join([
        "COMMENT coexec-check.py --cuda: %s, rows %s, %d offers of rows of %d elements in VEC storage COMMENT" % (kind, place, rounds, N_OF[kind]),
        "ACCESS ROWS, PARALLEL", "BEGIN",
        "  PROC (SHORT INT, REF [] INT) SHORT INT clock_gettime = NEST C \"clock_gettime\";",
        "  PROC now = INT: BEGIN [1 : 2] INT t; VOID (clock_gettime (SHORT 1, t)); t[1] * 1000000000 + t[2] END;",
        "  INT n = %d, rounds = %d;" % (N_OF[kind], rounds),
        "  REF [] REAL a = VEC [1 : n] REAL, b = VEC [1 : n] REAL;",
        "  FOR i TO n DO a[i] := i / 3.0; b[i] := 0.5 OD;",
        "  REAL x := 0.0;", "  INT t0 = now;",
        "  TO rounds DO %s%s OD;" % (touch, body), "  INT t1 = now;",
        "  print ((float (x, 25, 17, 4), newline));", "  print ((\"pa68-elapsed \", whole (t1 - t0, 0), newline))", "END"]) + "\n"

def cuda_main(a, s0, tree, scratch):
    """P9's table on the machine's CUDA device (plan/x177_design.md 6.4): at --cuda-workers (16) workers, the map and the
    sum with their rows home (the host touches every granule between two offers) and still (nothing touches them):
    the host alone (offload=never), the device alone (split=never), the model and a division forced at half
    (offload=always,split=0.5), each program timing its offers itself (a clock read before the first and behind the
    last: nothing fixed to take off); the variants one after the other in a round, the order turned every round, each
    --each times and its least taken.  Held: every variant prints the same (the forced division
    gives the whole's bits on the device, and the report says it divided every offer); with the rows home the model's
    run takes at most --cuda-whole (1.15) of the faster side alone (the median over the rounds of the within-round
    ratio; measured: the sum 1.017 and the map 1.062 on driver 620.73.04, 1.009 and 1.035, 1.065 and 1.105 on 595.91.07,
    where the model gives the host every offer: the
    host alone has the rows on the heap, the table of sites seeing no consumer on a device, the model's run has them in
    CUDA's managed memory, where the host's map takes that much longer; a model that sends such offers to the device
    takes twelve times as long).  Rows
    that stay where they are (still) are measured and not held: the model decides each offer alone, and a row the host
    does not touch is not moved for the offers to come where one offer does not pay its move (on the RTX 4090 the
    device alone took 0.63 to 0.70 of the model's run there: ROADMAP, the VEC item).  Not tried where no CUDA device
    attaches.  Only on demand (make check-vec-device), never in a validation."""
    devs = run_limited([os.path.join(s0, "pa68devices"), "cuda"], 120)
    u = re.search(r"^uuid = ([0-9a-f]{32})", devs.stdout, re.M)
    if devs.returncode != 0 or not u: print("coexec-check: --cuda: not tried (no CUDA device attaches)"); return 0
    facts = os.path.join(scratch, "facts"); os.makedirs(facts, exist_ok=True)
    fenv = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}; fenv["XDG_CACHE_HOME"] = facts
    for what in (["--measure", "cuda", "--uuid", u.group(1), "--limit", "120"], ["--measure", "host"]):
        p = run_limited([os.path.join(s0, "pa68devices")] + what, 600, env=fenv)
        if p.returncode != 0: print("coexec-check: --cuda: pa68devices %s: status %s: %s" % (" ".join(what[:2]), p.returncode, p.stderr[-400:])); return 1
    failures = []
    def fail(m): failures.append(m); print("FAIL " + m, flush=True)
    exes = {}
    for kind in ("map", "sum"):
        for place in CUDA_PLACES:
            src = os.path.join(scratch, "cuda_%s_%s.a68" % (kind, place)); open(src, "w").write(program_cuda(kind, place, ROUNDS_IN[kind]))
            p = run_limited([os.path.join(s0, "pa68nc"), "--standard", "rt/prelude/standard.a68", src, "-o", src[:-4]], 900, cwd=tree)
            if p.returncode != 0: print("coexec-check: %s does not compile: %s" % (src, p.stderr[-400:])); return 1
            exes[(kind, place)] = src[:-4]
    tunes = {"never": "offload=never", "always": "offload=always,split=never", "model": "offload=model", "half": "offload=always,split=0.5"}
    def run(kind, place, v):
        env = {k: v2 for k, v2 in os.environ.items() if not k.startswith("PA68_") and k != "XDG_CACHE_HOME"}
        env.update({"PA68_VEC": "cuda", "PA68_VEC_TUNE": "attach=wait," + tunes[v], "PA68_VEC_VERBOSE": "1", "PA68_VEC_MEMORY": "4G",
                    "PA68_DEVICES": os.path.join(s0, "pa68devices"), "XDG_CACHE_HOME": facts, "PA68_WORKERS": str(a.cuda_workers)})
        d = tempfile.mkdtemp(dir=scratch)
        p = run_limited([exes[(kind, place)]], 300, env=env, cwd=d)
        shutil.rmtree(d, ignore_errors=True)
        el = [l for l in p.stdout.splitlines() if l.startswith("pa68-elapsed ")]
        if p.returncode != 0 or len(el) != 1: fail("--cuda %s %s %s: status %s: %s" % (kind, place, v, p.returncode, p.stderr[-400:])); return None, "", ""
        return (int(el[0].split()[1]) * 1e-9, "\n".join(l for l in p.stdout.splitlines() if not l.startswith("pa68-elapsed ")),
                "\n".join(l for l in p.stderr.splitlines() if l.startswith("pa68 vec:")))
    for kind in ("map", "sum"):
        for place in CUDA_PLACES:
            ratios = []; outputs = set(); forced = 0
            for turn in range(a.rounds):
                order = ["never", "always", "model", "half"]
                if turn % 2: order.reverse()
                t = {}
                for each in range(a.each):
                    for v in order:
                        tv, out, rep = run(kind, place, v)
                        if tv is None: return 1
                        t[v] = min(t.get(v, tv), tv)
                        outputs.add(out)
                        if v == "half" and re.search(r"offers %d: %d divided between a device and the host;" % (ROUNDS_IN[kind], ROUNDS_IN[kind]), rep): forced += 1
                ratios.append(t["model"] / max(min(t["never"], t["always"]), 1e-6))
                print("coexec-check: --cuda %s %s round %d: host %.1f ms, device %.1f ms, model %.1f ms, half %.1f ms: ratio %.3f" %
                      (kind, place, turn + 1, t["never"] * 1e3, t["always"] * 1e3, t["model"] * 1e3, t["half"] * 1e3, ratios[-1]), flush=True)
            if len(outputs) != 1: fail("--cuda %s %s: the variants print differently: %r" % (kind, place, sorted(outputs)))
            if forced != a.rounds * a.each: fail("--cuda %s %s: the forced division divided every offer in %d runs of %d" % (kind, place, forced, a.rounds * a.each))
            med = statistics.median(ratios)
            if place == "home":
                print("coexec-check: --cuda %s %s: the model's run over the faster side alone, the median %.3f (bound %.2f)" % (kind, place, med, a.cuda_whole), flush=True)
                if med > a.cuda_whole: fail("--cuda %s %s: the model's run takes %.3f of the faster side alone (bound %.2f)" % (kind, place, med, a.cuda_whole))
            else:
                print("coexec-check: --cuda %s %s: the model's run over the faster side alone, the median %.3f (not held: the model decides each offer alone)" % (kind, place, med), flush=True)
    if failures: print("coexec-check: --cuda: %d failures" % len(failures)); return 1
    print("coexec-check: --cuda: ok"); return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--rounds", type=int, default=7)
    ap.add_argument("--divided", type=float, default=0.9); ap.add_argument("--whole", type=float, default=1.08)
    ap.add_argument("--case", default=None); ap.add_argument("--keep", action="store_true"); ap.add_argument("--each", type=int, default=3)
    ap.add_argument("--device", type=float, default=1.2)
    ap.add_argument("--cuda", action="store_true"); ap.add_argument("--cuda-workers", type=int, default=16); ap.add_argument("--cuda-whole", type=float, default=1.15)
    a = ap.parse_args()
    s0 = os.path.abspath(a.build); root = os.path.abspath(os.path.join(s0, "..", ".."))
    tree = os.getcwd()
    scratch = tempfile.mkdtemp(prefix="coexec.", dir=os.environ.get("TMPDIR"))
    if a.cuda:
        try: return cuda_main(a, s0, tree, scratch)
        finally:
            if not a.keep: shutil.rmtree(scratch, ignore_errors=True)
    failures = []
    def fail(m): failures.append(m); print("FAIL " + m, flush=True)
    exes = {}
    for kind in ("map", "sum"):
        for rounds in (ROUNDS_IN[kind], 0):
            src = os.path.join(scratch, "%s%d.a68" % (kind, rounds)); open(src, "w").write(program(kind, rounds))
            exe = src[:-4]
            p = run_limited([os.path.join(s0, "pa68nc"), "--standard", "rt/prelude/standard.a68", "--gnu", "--standard", "rt/prelude/ga68compat.a68", src, "-o", exe], 900, cwd=tree)
            if p.returncode != 0: print("coexec-check: %s does not compile: %s" % (src, p.stderr[-400:])); return 1
            exes[(kind, rounds)] = exe
    facts = os.path.join(scratch, "facts"); os.makedirs(facts)
    def run(kind, rounds, rec, tune, workers, verbose="1"):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        env.update({"PA68_VEC": "sim:" + rec, "PA68_VEC_TUNE": "attach=wait," + tune, "PA68_VEC_VERBOSE": verbose, "PA68_VEC_MEMORY": "512M",
                    "PA68_DEVICES": os.path.join(s0, "pa68devices"), "XDG_CACHE_HOME": facts, "PA68_WORKERS": str(workers)})
        t0 = time.monotonic(); p = run_limited([exes[(kind, rounds)]], 300, env=env, cwd=scratch); t = time.monotonic() - t0
        if p.returncode != 0: fail("%s %s (%s, %d workers): status %d: %s" % (kind, os.path.basename(rec), tune, workers, p.returncode, p.stderr[-300:]))
        return t, p.stdout, "\n".join(l for l in p.stderr.splitlines() if l.startswith("pa68 vec:" if verbose == "1" else "pa68 "))
    def explain(kind, rec, workers):   # (where the model divided too little: its run again with the scheduler's log, the decisions summed up)
        _, _, log = run(kind, ROUNDS_IN[kind], rec, "offload=model", workers, verbose="2")
        seen = collections.Counter(); first = []
        for l in log.splitlines():
            if not l.startswith("pa68 sched: split "): continue
            f = dict(m.groups() for m in re.finditer(r"(\w+)=(\S+)", l)); how = l.rsplit(" ", 1)[-1]
            seen[(f.get("w"), how)] += 1
            if how == "whole" and len(first) < 3: first.append("tag=%s w=%s kd=%s kh=%s t=%s" % (f.get("tag"), f.get("w"), f.get("kd"), f.get("kh"), f.get("t")))
        print("coexec-check: %s again with the log: decisions by the workers claimed: %s; the first kept whole: %s" %
              (kind, ", ".join("w=%s %s %d" % (w, how, c) for (w, how), c in sorted(seen.items())), "; ".join(first) or "none"), flush=True)
    # the host's co-execution terms, as pa68devices measures them here
    h = run_limited([os.path.join(s0, "pa68devices"), "--measure", "host"], 300, env=dict(os.environ, PA68_VEC_CACHE="off"))
    m1 = re.search(r"^rate\.help_at = ([0-9 ]+) \[measured\]$", h.stdout, re.M); m2 = re.search(r"^rate\.split_lat = (\S+) \[measured\]$", h.stdout, re.M)
    if h.returncode != 0 or not m1 or not m2: print("coexec-check: pa68devices --measure host: %d %r" % (h.returncode, h.stdout[-400:])); return 1
    help2 = m1.group(1).split()[1] if len(m1.group(1).split()) > 1 else "0"
    # the calibration: the host alone at one and two workers, the fixed part (no offers) taken off; a record with no rates
    plain = os.path.join(scratch, "plain.rec")
    open(plain, "w").write(record("plain", "5049a000-0177-f0c0-0000-000000000001", 1e9, ["limits.compute_units = 1"]))
    per = {}
    for kind in ("map", "sum"):
        for w in (1, 2):
            got = []
            for turn in range(3):
                t1, _, _ = run(kind, ROUNDS_IN[kind], plain, "offload=never", w); t0, _, _ = run(kind, 0, plain, "offload=never", w)
                got.append((t1 - t0) / ROUNDS_IN[kind])
            per[(kind, w)] = statistics.median(got)
            print("coexec-check: calibration: %s at %d workers: %.3f ms an offer on the host" % (kind, w, per[(kind, w)] * 1e3), flush=True)
    def host_section(kind):   # elements a second at 1 and 2 threads (tens of millions), as --measure host writes them
        r1, r2 = N_OF[kind] / per[(kind, 1)], N_OF[kind] / per[(kind, 2)]
        key = "rate.binary64_at" if kind == "map" else "rate.tree_at"
        lines = ["limits.compute_units = 2", "rate.help_at = 0 %s" % help2, "rate.split_lat = %s" % m2.group(1)]
        for k in ("rate.binary64_at", "rate.int64_at", "rate.conversion_at", "rate.tree_at"):
            lines.append("%s = %d %d" % (k, max(1, round(r1 / 1e7)), max(1, round(r2 / 1e7))) if k == key else "%s = 1 1" % k)
        return lines, r1, r2
    # (the programs whose device alone is held to its record's time: every one, a device's offer of milliseconds)
    cases = [("balanced1", 1, lambda r1, r2: r1 / 1.5, "divided", ("map", "sum")), ("balanced2", 2, lambda r1, r2: r2 / 2.0, "divided", ("map", "sum")),
             ("slowdev", 1, lambda r1, r2: r1 / 1000.0, "whole", ())]
    for name, workers, dev, want, held in cases:
        if a.case and a.case != name: continue
        for kind in ("map", "sum"):
            lines, r1, r2 = host_section(kind)
            rec = os.path.join(scratch, "%s_%s.rec" % (name, kind))
            drate = dev(r1, r2)
            open(rec, "w").write(record("%s %s" % (name, kind), "5049a000-0177-f0c0-0000-0000000000%02d" % (len(name) * 3 + (kind == "sum")), drate, lines))
            ratios = []; outputs = set(); divided = offered = called = came = 0; runs = []; dratios = []
            for turn in range(a.rounds):
                order = ["never", "always", "model", "setup"] if want == "divided" else ["never", "model", "setup"]   # (the device a thousand times slower alone: minutes)
                if turn % 2: order.reverse()
                t = {}
                for each in range(a.each):   # (each variant --each times, interleaved; the round takes each one's least)
                    for v in order:
                        tune = {"never": "offload=never", "always": "offload=always,split=never", "model": "offload=model", "setup": "offload=never"}[v]
                        tv, out, rep = run(kind, 0 if v == "setup" else ROUNDS_IN[kind], rec, tune, workers)
                        t[v] = min(t.get(v, tv), tv)
                        if v != "setup": outputs.add(out)
                        if v == "model":
                            m = re.search(r"offers %d:.* (\d+) divided between a device and the host;" % ROUNDS_IN[kind], rep)
                            divided += int(m.group(1)) if m else 0; offered += ROUNDS_IN[kind]
                            h = re.search(r"helpers called (\d+), came (\d+)", rep)
                            if h: called += int(h.group(1)); came += int(h.group(2))
                            runs.append([l for l in rep.splitlines() if "offers" in l])
                            if want == "whole" and not re.search(r"offers %d: %d the model chose the host;" % (ROUNDS_IN[kind], ROUNDS_IN[kind]), rep):
                                fail("%s %s: the model did not give every offer to the host: %r" % (name, kind, runs[-1]))
                base = min(t["never"], t["always"]) - t["setup"] if want == "divided" else t["never"] - t["setup"]
                ratios.append((t["model"] - t["setup"]) / max(base, 1e-6))
                if "always" in t: dratios.append((t["always"] - t["setup"]) / (ROUNDS_IN[kind] * (1e-5 + N_OF[kind] / drate)))   # (the record's launch latency and rate)
                print("coexec-check: %s %s round %d: host %.3f s, device %s, model %.3f s, nothing offered %.3f s: ratio %.3f" %
                      (name, kind, turn + 1, t["never"], "%.3f s" % t["always"] if "always" in t else "not run", t["model"], t["setup"], ratios[-1]), flush=True)
            if len(outputs) != 1: fail("%s %s: the variants print differently: %r" % (name, kind, sorted(outputs)))
            if want == "divided":   # (over every run of the model: a run that met a passing delay may keep a few offers whole)
                print("coexec-check: %s %s: the model divided %d offers of %d; helpers called %d, came %d" % (name, kind, divided, offered, called, came), flush=True)
                if workers > 1 and (4 * called < 3 * divided or 2 * came < called):   # (the pool's other worker, idle or still looking, is called and comes)
                    fail("%s %s: helpers called %d and came %d for %d divisions" % (name, kind, called, came, divided))
                if 4 * divided < 3 * offered:
                    fail("%s %s: the model divided fewer than three offers in four (%d of %d): %r" % (name, kind, divided, offered, runs))
                    explain(kind, rec, workers)
            if dratios:   # (the device is as fast as its record says: what the cases above stand on, sim.sleep's promise)
                medd = statistics.median(dratios)
                print("coexec-check: %s %s: the device alone took %.3f of what its record says (%s)" % (name, kind, medd, "bound %.2f" % a.device if kind in held else "not held"), flush=True)
                if kind in held and medd > a.device: fail("%s %s: the device alone took %.3f of what its record says (bound %.2f)" % (name, kind, medd, a.device))
            med = statistics.median(ratios); bound = a.divided if want == "divided" else a.whole
            print("coexec-check: %s %s: median ratio %.3f (bound %.2f)" % (name, kind, med, bound), flush=True)
            if med > bound: fail("%s %s: the model's run takes %.3f of %s (bound %.2f)" % (name, kind, med, "the faster side alone" if want == "divided" else "the host alone", bound))
    if not a.keep: shutil.rmtree(scratch, ignore_errors=True)
    if failures: print("coexec-check: %d failures" % len(failures)); return 1
    print("coexec-check: ok"); return 0

if __name__ == "__main__":
    sys.exit(main())
