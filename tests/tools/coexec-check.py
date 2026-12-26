#!/usr/bin/env python3
"""coexec-check.py --build S0 [--rounds R] [--case NAME] [--table]: co-execution judged by the clock on the simulated device:
one computation divided between a device and the host where the model says it pays.

The device is the sim of a record that works on the host's memory (memory.unified: nothing moves, the sim's emulation of
moves costs nothing) and sleeps its modelled time (sim.sleep: a job takes what its model says, where that is longer than
the sim's own computing).  So the device of a record is as fast as the record says, and the host as fast as this machine
is at the moment: the record is made from what the host's parts of a few divisions took a moment before (a division
forced at half on a device that takes no time), and the co-execution terms (rate.help_at, rate.split_lat) are
pa68devices' measurement of this machine, at most HELP_MOST and SPLIT_MOST.

The terms are some microseconds, and with them the model divides every offer of the first two cases, also where the host has
become many times faster than when its record was made.  Beside programs that hold the processors they come out larger, though
(until X272 a division's own cost was half a millisecond or two beside programs that want the memory: a quarter of what the host takes for a
map, and with such a record nothing is divided, rightly).  So a term beyond its bound is measured again, five times at the
beginning and once in every round; the record has the least, or the bound where that is still beyond it.  Where it never comes
below its bound the term is told as not had: a pa68devices that measures it wrongly looks the same.

The cases:

  balanced1   one worker, a device that takes one and a half times the host's time
  balanced2   two workers (the caller and one helper of the pool: pa_x_help_run), a device that takes three times the
              host's: one and a half times one thread's, as in balanced1 (the sim computes on one thread itself, and
              a device faster than that thread is no longer as fast as its record says where the machine is busy)
  slowdev     a device a thousand times slower: the model gives every offer whole to the host

and the programs a map (a + b, of 2^22 elements) and a sum by PARALLEL's tree (of 2^24: rows beyond the caches).  Every turn
of a program times one offer, on rows in VEC storage, and beside it the same operation on rows of the heap, which the host
does alone.  What is judged of a division is formed within the offer, from the time T of the offer, the time h of
the host's part of it (the runtime's own line, PA68_VEC_VERBOSE=2), the share k of n elements and the record's time D of the
device for the whole, so that a machine that is slower for a while, or for one offer, is slower on both sides:

  side    T over the longer of the two parts, h and D k / n: the parts run at once (one after the other: 2.0 to
          2.1; the second begun behind a third of the first: 1.3 to 1.4; measured 1.01 to 1.09), at most --side (1.2),
          the median over the offers
  eff     T over what a division right to the element would take, H D / (H + D), H = h n / (n - k): the parts run at
          once and the share is the right one (shares taken for one another: 1.5 to 1.6; measured 1.05 to 1.29), at
          most --eff (1.4), the median
  pay     T over the faster side alone, the least of the turn's operation on the heap and D: at most --pay (1), the median
          (a host's part of half the speed: 1.2 to 1.6; measured 0.3 to 0.93)
  device  the device alone (split=never) over what its record says: at most --device (1.2) for a tenth of the offers: the
          sleep of the sim may end late, never early (a sim that sleeps its model's time on top of its own computing:
          1.4 to 1.6; measured 1.00 to 1.03)

  helpers at two workers: the pool's other worker is called for three divisions in four at least and comes to three
          calls in four, both where it is asleep or still looking for a task as it happens, and in the forced divisions,
          where its search is made two seconds long (PA68_SEARCH_NS), so that it always looks (a pool that does not
          call a worker that looks: none comes there; measured 0.95 to 1)

  divided three offers in four at least.  The model keeps an offer whole behind a division that took longer than the
          record says, and comes back to dividing step by step; such an offer is left out (the runtime's own
          line has the corrections it went by), as long as the correction goes back from one such offer to the next.
          What is left is the model's own decision, and no wait for a processor excuses it; only where more than
          three offers in four are left out does the figure go by the clock as the others do

The time in which the program's threads stood ready and had no processor is read before and behind every offer
(tests/native/waited.c), and an offer in which that is more than a twentieth of its time is no figure: `side`, `device` and
the host's rate are formed of the others, and no load excuses them where twelve or more are left.  `eff` and `pay` go by
the share too, which the model takes from the divisions before; they are excused where the threads waited for a
tenth of all their time.  A figure that cannot be had is told as such (NOT HAD), and is neither a pass nor a failure.

Every variant must print the same.  --rounds (2) rounds are made, the records made anew in each; where one of them or both
together are beyond a bound --more (4) more are made, and the offers of all are judged together (tests/tools/timed.py).

slowdev has nothing to time: the same work is done on either way, and what the model's decision costs an offer is counted
(tests/tools/steps.py), on rows of 2^16 and 2^18 elements: the instructions of the thread that offers, above those
with offload=never, are at most --decision (40000; measured 25 200 to 27 300), so they do not grow with the rows; and the report
says that the model chose the host for every offer.

With --cuda (X177g) the same programs run on the machine's CUDA device instead, by the device's and the host's facts
as pa68devices measures them (cuda_main below: P9's table there, at 16 workers, the rows home or still).

What this does not see: F_split (the division's own cost) on the sim is a few microseconds, so a rule that leaves it out
loses nothing here; sched-check.py judges every division's decision from the model instead (P9's 1.54 times is a figure
of a real device, X177g's).  The scheduler's shared memory is judged for bits and decisions by vec-check.py, not for time:
the sim emulates every move by changing the protection of the granule, which no model counts."""
import argparse, json, math, os, re, shutil, statistics, sys, tempfile, threading
threading.stack_size(16 << 20)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
import steps, timed

N_OF = {"map": 1 << 22, "sum": 1 << 24}   # (rows beyond the caches: a sum of 2^22 reads one row of 32 MiB, a chiplet's L3,
                                          # and its time went with what else ran there; a map reads two and writes one)
ROUNDS_IN = {"map": 60, "sum": 30}   # (--cuda: offers a run)
TURNS = 24                          # (offers of a run on the sim)
WAITED, LEAST = 0.05, 12            # (an offer is no figure where the threads waited for a processor for more than this part of it; and how many offers a figure needs)
HELP_MOST, SPLIT_MOST = 50, 2e-5    # (the co-execution terms of a record at the most, microseconds and seconds: together less than the 9e-5 s that a division saves at the least, a map's
                                    # at two workers beside a host eight times as fast as its record: H k k / (3 + k) with k = 1/8, H = 8 times the 2.3 ms of this machine alone)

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

def record_of(name, uuid, dev_rate, kind, r1, r2, terms):
    """the record of a device of dev_rate elements a second beside this machine's host of r1 and r2 at one and two workers"""
    help2, split_lat = terms; key = "rate.binary64_at" if kind == "map" else "rate.tree_at"
    lines = ["limits.compute_units = 2", "rate.help_at = 0 %s" % help2, "rate.split_lat = %s" % split_lat]
    for k in ("rate.binary64_at", "rate.int64_at", "rate.conversion_at", "rate.tree_at"):   # (tens of millions a second, as --measure host writes them)
        lines.append("%s = %d %d" % (k, max(1, round(r1 / 1e7)), max(1, round(r2 / 1e7))) if k == key else "%s = 1 1" % k)
    return record(name, uuid, dev_rate, lines)

def timed_program(kind, n, turns):
    """every turn: the offer on rows in VEC storage and the same operation on rows of the heap, each by the clock"""
    body = {"map": "[] REAL r = %s + %s; x +:= r[n]", "sum": "x +:= sum_real (%s)"}[kind]
    vec, heap = (body % ("a", "b"), body % ("c", "d")) if kind == "map" else (body % "a", body % "c")
    return "\n".join([
        "COMMENT coexec-check.py: %s, %d offers of rows of %d elements COMMENT" % (kind, turns, n),
        'PR link "pa68waited" PR', "ACCESS ROWS, PARALLEL", "BEGIN",
        "  PROC (SHORT INT, REF [] INT) SHORT INT clock_gettime = NEST C \"clock_gettime\";",
        "  PROC INT waited = NEST C \"pa68_waited\";",
        "  PROC now = INT: BEGIN [1 : 2] INT t; VOID (clock_gettime (SHORT 1, t)); t[1] * 1000000000 + t[2] END;",
        "  INT n = %d, turns = %d;" % (n, turns),
        "  REF [] REAL a = VEC [1 : n] REAL, b = VEC [1 : n] REAL, c = HEAP [1 : n] REAL, d = HEAP [1 : n] REAL;",
        "  FOR i TO n DO a[i] := i / 3.0; b[i] := 0.5; c[i] := a[i]; d[i] := b[i] OD;",
        "  REAL x := 0.0; [1 : turns] INT t, u, v, w;",
        "  FOR k TO turns DO",
        "    INT w0 = waited; INT t0 = now; (%s); INT t1 = now; INT w1 = waited; INT t2 = now; (%s); INT t3 = now;" % (vec, heap),
        "    t[k] := t1 - t0; u[k] := t3 - t2; v[k] := w1 - w0; w[k] := waited - w1 OD;",
        "  print ((float (x, 25, 17, 4), newline));",
        "  FOR k TO turns DO print ((\"turn \", whole (t[k], 0), \" \", whole (u[k], 0), \" \", whole (v[k], 0), \" \", whole (w[k], 0), newline)) OD", "END"]) + "\n"

def counted_program(n):
    return steps.LINK + "ACCESS ROWS, PARALLEL BEGIN\n" + steps.PROLOGUE + """  INT n = %d; REF [] REAL a = VEC [1 : n] REAL, b = VEC [1 : n] REAL;
  FOR i TO n DO a[i] := i / 3.0; b[i] := 0.5 OD; REAL x := 0.0;
  TO 3 DO
    count ("nothing", VOID: SKIP);
    count ("map", VOID: BEGIN [] REAL r = a + b; x +:= r[n] END); count ("sum", VOID: x +:= sum_real (a))
  OD;
  print ((float (x, 25, 17, 4), newline))
END
""" % n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--rounds", type=int, default=2); ap.add_argument("--more", type=int, default=4)
    ap.add_argument("--side", type=float, default=1.2); ap.add_argument("--eff", type=float, default=1.4); ap.add_argument("--pay", type=float, default=1.0)
    ap.add_argument("--device", type=float, default=1.2); ap.add_argument("--decision", type=int, default=40000)
    ap.add_argument("--case", default=None); ap.add_argument("--keep", action="store_true"); ap.add_argument("--table", action="store_true")
    ap.add_argument("--raw", help="a file to which every round's figures are added")
    ap.add_argument("--cuda", action="store_true"); ap.add_argument("--cuda-rounds", type=int, default=7); ap.add_argument("--each", type=int, default=3)
    ap.add_argument("--cuda-workers", type=int, default=16); ap.add_argument("--cuda-whole", type=float, default=1.15)
    a = ap.parse_args()
    s0 = os.path.abspath(a.build)
    tree = os.getcwd()
    scratch = tempfile.mkdtemp(prefix="coexec.", dir=os.environ.get("TMPDIR"))
    if a.cuda:
        a.rounds = a.cuda_rounds
        try: return cuda_main(a, s0, tree, scratch)
        finally:
            if not a.keep: shutil.rmtree(scratch, ignore_errors=True)
    failures = []; threads = timed.Threads()
    def fail(m): failures.append(m); print("FAIL " + m, flush=True)
    facts = os.path.join(scratch, "facts"); os.makedirs(facts)
    pa68nc = "%s/pa68nc --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" % s0
    def environment(rec, tune, workers, verbose):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        env.update({"PA68_VEC": "sim:" + rec, "PA68_VEC_TUNE": "attach=wait," + tune, "PA68_VEC_VERBOSE": verbose, "PA68_VEC_MEMORY": "512M",
                    "PA68_DEVICES": os.path.join(s0, "pa68devices"), "XDG_CACHE_HOME": facts, "PA68_WORKERS": str(workers)})
        return env
    exes = {}
    p = run_limited((os.environ.get("CC") or "cc").split() + ["-std=gnu11", "-O1", "-shared", "-fPIC", "tests/native/waited.c", "-o", os.path.join(scratch, "libpa68waited.so")], 120, cwd=tree)
    if p.returncode != 0: print("coexec-check: tests/native/waited.c does not compile: %s" % p.stderr[-400:]); return 1
    for kind in ("map", "sum"):
        src = os.path.join(scratch, "%s.a68" % kind); open(src, "w").write(timed_program(kind, N_OF[kind], TURNS)); exes[kind] = src[:-4]
        p = run_limited(pa68nc.split() + ["-L", scratch, src, "-o", exes[kind]], 900, cwd=tree)
        if p.returncode != 0: print("coexec-check: %s does not compile: %s" % (src, p.stderr[-400:])); return 1
    class Wrong(Exception): pass
    def run(kind, rec, tune, workers, more=None):
        """the offers' times and the heap's (seconds; none where the threads waited for a processor meanwhile), the ends of the divisions by the
        offer's place, the program's line, the report"""
        p = run_limited([exes[kind]], 300, started=threads.started, env=dict(environment(rec, tune, workers, "2"), LD_LIBRARY_PATH=scratch, **(more or {})), cwd=scratch)
        lines = p.stdout.splitlines(); turns = [[int(x) * 1e-9 for x in l.split()[1:]] for l in lines if l.startswith("turn ")]
        if p.returncode != 0 or len(turns) != TURNS: raise Wrong("%s (%s, %d workers): status %s: %s" % (kind, tune, workers, p.returncode, p.stderr[-300:]))
        first = None; ends = {}
        for l in p.stderr.splitlines():
            m = re.match(r"pa68 sched: split(-end)? tag=(\d+) (.*)", l)
            if not m: continue
            if first is None: first = int(m.group(2))
            if m.group(1) and " ok=1 " in l: ends[int(m.group(2)) - first] = {x: float(y) for x, y in re.findall(r"(\w+)=([-\d.e+]+)", m.group(3))}
        return [t if v <= WAITED * t else None for t, _, v, _ in turns], [u if w <= WAITED * u else None for _, u, _, w in turns], ends, lines[0], p.stderr
    # the host's co-execution terms, as pa68devices measures them here (above: why they are measured again, and bounded)
    helps, costs = [], []
    def terms(times):
        """the terms of a record; measured `times` times more at the most, where they are not yet within their bounds"""
        while times and (not helps or min(helps) > HELP_MOST or min(costs) > SPLIT_MOST):
            h = run_limited([os.path.join(s0, "pa68devices"), "--measure", "host"], 300, env=dict(os.environ, PA68_VEC_CACHE="off"))
            m1 = re.search(r"^rate\.help_at = ([0-9 ]+) \[measured\]$", h.stdout, re.M); m2 = re.search(r"^rate\.split_lat = (\S+) \[measured\]$", h.stdout, re.M)
            if h.returncode != 0 or not m1 or not m2: raise Wrong("pa68devices --measure host: %d %r" % (h.returncode, h.stdout[-400:]))
            helps.append(int((m1.group(1).split() + ["0"])[1])); costs.append(float(m2.group(1))); times -= 1
        return str(min(HELP_MOST, *helps)), "%.6g" % min(SPLIT_MOST, *costs)
    def left_out(rep):
        """the offers that the model kept whole by the history of the divisions: a correction beyond a quarter on either side, nearer to 1 than at the offer before"""
        out = 0; before = None
        for kd, kh, how in re.findall(r"pa68 sched: split tag=.* kd=(\S+) kh=(\S+) .*-> (divide|whole)", rep):
            far = max(abs(math.log(max(float(x), 1e-9))) for x in (kd, kh))
            if how == "whole" and far > math.log(1.25) and (before is None or far < 0.98 * before): out += 1
            before = far if how == "whole" else None
        return out
    def helpers(rep):
        h = re.search(r"helpers called (\d+), came (\d+)", rep); return [int(x) for x in h.groups()] if h else [0, 0]
    def round_of(name, kind, workers, slower, turn):
        """one round: the host's rates from forced divisions, a record made of them, the model's run and the device alone"""
        rec = os.path.join(scratch, "%s_%s.rec" % (name, kind)); rates = {}; looking = [0, 0, 0]; cost = terms(1 if helps else 5)
        for w in range(1, workers + 1):
            open(rec, "w").write(record_of("fast", "5049a000-0177-f0c0-0000-000000000001", 1e13, kind, 1e9, 2e9, cost))
            t, _, ends, _, rep = run(kind, rec, "offload=always,split=0.5", w, {"PA68_SEARCH_NS": "2000000000"}); looking = [len(ends)] + helpers(rep)
            if 4 * len(ends) < 3 * TURNS: raise Wrong("%s %s: a division forced at half divided %d offers of %d" % (name, kind, len(ends), TURNS))
            rates[w] = statistics.median([(e["n"] - e["k"]) / e["host"] for i, e in ends.items() if t[i]] or [(e["n"] - e["k"]) / e["host"] for e in ends.values()])
        rate = rates[workers] / slower; D = 1e-5 + N_OF[kind] / rate   # (the record's launch latency and rate)
        open(rec, "w").write(record_of("%s %s" % (name, kind), "5049a000-0177-f0c0-0000-0000000000%02d" % (10 + turn), rate, kind, rates[1], rates.get(2, 2 * rates[1]), cost))
        got = {"side": [], "eff": [], "pay": [], "looking": looking}
        order = ["model", "always"] if turn % 2 == 0 else ["always", "model"]; outputs = set()
        for v in order:
            t, u, ends, out, rep = run(kind, rec, {"model": "offload=model", "always": "offload=always,split=never"}[v], workers); outputs.add(out)
            if v == "always": got["device"] = [x / D for x in t if x]; continue
            got["heap"] = [x * slower / D for x in u if x]; got["divided"] = len(ends); got["out"] = left_out(rep); got["helpers"] = helpers(rep)
            for i, e in ends.items():
                host, share = e["host"], e["k"] / e["n"]; H = host / (1 - share)
                if t[i]: got["side"].append(t[i] / max(host, 1e-5 + D * share)); got["eff"].append(t[i] * (H + D) / (H * D))
                if t[i] and u[i]: got["pay"].append(t[i] / min(u[i], D))
        if len(outputs) != 1: raise Wrong("%s %s: the variants print differently: %r" % (name, kind, sorted(outputs)))
        return got
    bounds = {"side": (a.side, 0.5, "the time of a division over the longer of its two parts"), "eff": (a.eff, 0.5, "the time of a division over what the right one would take"),
              "pay": (a.pay, 0.5, "the time of a division over the faster side alone"), "device": (a.device, 0.1, "the device alone over what its record says")}
    try:
        for name, workers, slower in (("balanced1", 1, 1.5), ("balanced2", 2, 3.0)):
            if a.case and a.case != name: continue
            for kind in ("map", "sum"):
                def one(turn):
                    got = round_of(name, kind, workers, slower, turn)
                    if a.raw: open(a.raw, "a").write(json.dumps(dict(got, name=name, kind=kind)) + "\n")
                    return got
                def helped(rounds): return ([sum(r["divided"] for r in rounds)] + [sum(r["helpers"][i] for r in rounds) for i in (0, 1)], [sum(r["looking"][i] for r in rounds) for i in (0, 1, 2)])
                def figure(rounds, w): x = [x for r in rounds for x in r[w]]; return timed.quantile(x, bounds[w][1]) if len(x) >= LEAST else 99.0
                def excuse(rounds, w):    # why a figure cannot be had; none where the miss is the code's
                    if w in bounds and figure(rounds, w) == 99.0: return "too few of the offers had their processors all the time"
                    if w in ("divided", "side", "device") or w == "helpers" and helped(rounds)[1][1] >= TURNS and helped(rounds)[1][2] == 0: return None
                    return state.why if state.disturbed else None
                def missed(rounds):
                    divided, out = (sum(r[x] for r in rounds) for x in ("divided", "out")); offered = TURNS * len(rounds)
                    return ((["divided"] if 4 * divided < 3 * (offered - out) else ["few"] if 4 * divided < offered else [])
                            + [w for w in bounds if figure(rounds, w) > bounds[w][0]]
                            + (["helpers"] if workers > 1 and any(4 * called < 3 * divided or 4 * came < 3 * called for divided, called, came in helped(rounds)) else []))
                threads = timed.Threads(); rounds, state = timed.judged(one, missed, a.rounds, 0 if a.table else a.more, threads)
                (divided, called, came), looking = helped(rounds); offered = TURNS * len(rounds); out = sum(r["out"] for r in rounds)
                figures = {w: figure(rounds, w) for w in bounds}; had = sum(len(r["device"]) for r in rounds)
                print("coexec-check: %s %s: %d rounds, %d offers of %d divided (%d left out), helpers called %d, came %d (%d and %d while they look); %s; %d offers of the device's %d without a wait; a part of %.3f waited" % (name, kind, len(rounds), divided, offered, out, called, came, looking[1], looking[2],
                      ", ".join("%s %s (bound %.2f)" % (w, "none" if figures[w] == 99.0 else "%.3f" % figures[w], bounds[w][0]) for w in bounds), had, offered, threads.part()), flush=True)
                if a.table: continue
                for w in missed(rounds):
                    if w in ("divided", "few"): text = "%s %s: the model divided %d offers of %d (%d left out), fewer than %s" % (name, kind, divided, offered, out, "three in four of the others" if w == "divided" else "one in four")
                    elif not divided: continue
                    elif w == "helpers": text = "%s %s: helpers were called %d times and came %d times for %d divisions, and %d and %d times for %d while they look for a task" % (name, kind, called, came, divided, looking[1], looking[2], looking[0])
                    else: text = "%s %s: %s, %s, is %.3f (bound %.2f)" % (name, kind, w, bounds[w][2], figures[w], bounds[w][0])
                    if excuse(rounds, w): steps.not_had("coexec-check", "%s; %s" % (text if w not in bounds or figures[w] != 99.0 else "%s %s: %s, %s" % (name, kind, w, bounds[w][2]), excuse(rounds, w)))
                    else: fail(text)
        if helps and min(helps) > HELP_MOST: steps.not_had("coexec-check", "what calling a helper costs: pa68devices measured %d microseconds at the least, %d times (the records have %d)" % (min(helps), len(helps), HELP_MOST))
        if costs and min(costs) > SPLIT_MOST: steps.not_had("coexec-check", "a division's own cost: pa68devices measured %.2g s at the least, %d times (the records have %g)" % (min(costs), len(costs), SPLIT_MOST))
        if not a.case or a.case == "slowdev":
            counts = steps.Steps(scratch); rec = os.path.join(scratch, "slowdev.rec")
            open(rec, "w").write(record("slowdev", "5049a000-0177-f0c0-0000-000000000003", 1e6, ["limits.compute_units = 2", "rate.help_at = 0 1e-6", "rate.split_lat = 1e-6",
                                 "rate.binary64_at = 100 200", "rate.int64_at = 1 1", "rate.conversion_at = 1 1", "rate.tree_at = 100 200"]))
            for n in (1 << 16, 1 << 18):
                exe = counts.compiled(pa68nc, "slow%d" % n, counted_program(n)); got = {}; outputs = set()
                for v in ("never", "model"):
                    got[v] = counts.cases([exe], environment(rec, "offload=" + v, 1, "1")); outputs.add(counts.output.strip().splitlines()[-1])
                if len(outputs) != 1: fail("slowdev: the variants print differently: %r" % sorted(outputs))
                if not re.search(r"offers 6: 6 the model chose the host;", counts.report): fail("slowdev: the model did not give every offer to the host: %s" % counts.report[-300:])
                for kind in ("map", "sum"):
                    more = got["model"][kind][0] - got["never"][kind][0]; calls = got["model"][kind][2] - got["never"][kind][2]
                    print("coexec-check: slowdev %s of %d elements: the model's decision takes %d instructions an offer (bound %d), %d calls of the system" % (kind, n, more, a.decision, calls), flush=True)
                    if more > a.decision and not a.table: fail("slowdev %s of %d elements: an offer the model gives to the host takes %d instructions more than one never offered (bound %d)" % (kind, n, more, a.decision))
    except steps.NotHad as e: steps.not_had("coexec-check", e)
    except (Wrong, steps.Failed) as e: fail(str(e))
    if not a.keep: shutil.rmtree(scratch, ignore_errors=True)
    if failures: print("coexec-check: %d failures" % len(failures)); return 1
    print("coexec-check: ok"); return 0

if __name__ == "__main__":
    sys.exit(main())
