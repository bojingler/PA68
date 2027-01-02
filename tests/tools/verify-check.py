#!/usr/bin/env python3
"""verify-check.py: the word `verify` in a list of devices (V11; spec/vec.md 6.1.4, 6.1.5; doc/vec/verify.md).

Usage: verify-check.py --build S0 --fake DIR:DIR [--jobs N] [--only TEXT] [--device LIST]
       verify-check.py --build S0 --real --device LIST [--jobs N]

With the word the host does again what a device has done, and compares before the program has the result.  Judged:

  right     programs whose devices are right: the program's own output, nothing different, and as many computations compared as the
            layer's report says that devices have done: no computation is left out.  Simulated devices, one and two, in shared memory
            and by copies, with 1, 4 and 128 workers, under the collector's stress and poison; the drivers' stand-ins
  wrong     a device that gives one wrong bit: at the first, a middle and the last element, in every launch of a program in turn: a map, a
            sum, a node of a sum in pieces or divided, a loop, one part of a loop on two or three devices, beside marked iterations, in results
            of every width.  The program's output is right all the same, and one line tells the computation, the device, the element
            and both values, which are looked at: they differ in the last bit
  given     a device that gives a value where the program fails: it fails as without devices, and the value is told as a difference
  line      the last line: for every list and every way out of a program, natively and through C, once or not at all
  same      the word moves no work: the log of all choices, cuts, moves and places is the same with it and without it, but for the lines
            of the word itself and what a clock says
  lost      a device that is lost, or hangs, before, during and behind a computation: no loss is told as a difference
  forked    a routine that is served there forks: the child goes on in the loop, has no wrong value of the device's either, and says nothing
  inside    while a loop is computed again the main thread serves the calls that threads of a C library make: loops, operations, sums, rows, collections and waits begin and end
            there, in any order, or the routine fails.  Every computation is compared as itself, and nothing noted of a loop stays behind

No real driver is opened: --fake is needed, and its directories come first on the library path.  With --device `right' alone is judged, on the items of LIST
(cuda, cuda:copies, opencl), and with --real by the machine's own drivers: on demand, by whoever watches the machine."""
import argparse, difflib, glob, importlib.util, os, re, shutil, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
_spec = importlib.util.spec_from_file_location("sched_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "sched-check.py"))
sched = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(sched)
threading.stack_size(1 << 20)
RECORDS, PROGRAMS = os.path.abspath("tests/vec/records"), {"verify": "tests/vec/verify", "bodies": "tests/vec/bodies", "offer": "tests/vec/offer", "gc": "tests/gc"}
LINE = re.compile(r"^pa68 vec: verify: (.*)$", re.M)
LAST = re.compile(r"^(?:INCOMPLETE: (\d+) computations? (?:was|were) NOT compared \(no memory\), and nothing is known of (?:it|them); )?(\d+) computations? compared, (\d+) different$")
DIFFERENT = re.compile(r"^DIFFERENT: (.*), on (sim|cuda|opencl) (\d+) \"([^\"]*)\": (.*): the device 16r([0-9a-f]+), the host (?:16r([0-9a-f]+)|has no value there)$")
CALLS = r'''/* threads of a C library that call a routine of the program's, each when the scheduler's log, the file log, says that one more second computation has begun, or (when = 1) that one more
   loop has marks that the host computes (or, of a divided one, that the devices have ended) */
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static _Atomic int over; static _Atomic int64_t back, inside;   /* calls that have come back, and those that came back while a second computation was still under way */
 static int64_t (*fn)(int64_t); static int64_t times, nthreads, marks; static pthread_t thread[8]; static long from;   /* where the log stood when the calls were asked for */
static int64_t ended;   /* (one thread's: how many second computations the log says are over) */
static int64_t begun(FILE *f, int64_t *n) {   /* how often the log has said so */
  char l[4096]; clearerr(f);
  while (fgets(l, sizeof l, f)) if (strstr(l, "sched: verify-runs ") && strstr(l, " by=-1\n")) ++ended; else if (marks ? strstr(l, "sched: redo ") || (strstr(l, "sched: divided ") && strstr(l, "-> end\n")) : strstr(l, "sched: verify-runs ") && strstr(l, " by=1\n")) ++*n;
  return *n;
}
static void *calls(void *x) {
  FILE *f = NULL; int64_t n = 0, seen = 0;
  while (!f && !atomic_load(&over)) if (!(f = fopen("log", "r"))) usleep(100);
  if (f) fseek(f, from, SEEK_SET);
  for (int64_t k = 1; f && k <= times; k++) {
    while (begun(f, &n) <= seen && !atomic_load(&over)) usleep(50);
    if (atomic_load(&over)) break;
    fn((int64_t)(intptr_t)x * 100 + k); atomic_fetch_add(&back, 1); seen = begun(f, &n); if (seen > ended) atomic_fetch_add(&inside, 1);
  }
  if (f) fclose(f);
  return NULL;
}
int64_t calls_begin(int64_t (*f)(int64_t), int64_t threads, int64_t each, int64_t when) {
  marks = when; fn = f; times = each; nthreads = threads; FILE *l = fopen("log", "r"); if (l) { fseek(l, 0, SEEK_END); from = ftell(l); fclose(l); }
  for (int64_t i = 0; i < threads; i++) if (pthread_create(&thread[i], NULL, calls, (void *)(intptr_t)i)) return 1;
  return 0;
}
int64_t calls_here(int64_t (*f)(int64_t), int64_t us) { usleep((useconds_t)(us / 2)); int64_t v = f(1); usleep((useconds_t)(us / 2)); return v; }
int64_t calls_end(void) { atomic_store(&over, 1); for (int64_t i = 0; i < nthreads; i++) pthread_join(thread[i], NULL); fprintf(stderr, "calls: %d made, %d inside\n", (int)atomic_load(&back), (int)atomic_load(&inside)); return atomic_load(&back); }
int64_t rests(int64_t us) { usleep((useconds_t)us); return us; }
int64_t held(void) { char l[200]; long k = -1; FILE *f = fopen("/proc/self/status", "r"); while (f && fgets(l, sizeof l, f)) if (sscanf(l, "RssAnon: %ld", &k) == 1) break; if (f) fclose(f); return k; }
'''
failures, lock, runs = [], threading.Lock(), [0]
def fail(what):
    with lock: failures.append(what)

class Bench:
    def __init__(self, s0, scratch, fake, jobs): self.s0, self.scratch, self.fake, self.jobs, self.exes, self.dirs = s0, scratch, fake, jobs, {}, 0
    def library(self):   # (what the programs `calls` and `kept` call)
        c = os.path.join(self.scratch, "calls.c"); open(c, "w").write(CALLS)
        p = subprocess.run((os.environ.get("CC") or "cc").split() + ["-O1", "-shared", "-fPIC", c, "-o", os.path.join(self.scratch, "libpa68calls.so"), "-lpthread"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        if p.returncode != 0: sys.exit("verify-check: the C library does not compile: %s" % p.stderr[-300:])
    def compile(self, name, path="native"):
        """a program of the tests, once: (the executable, the output, the message, the status wanted)"""
        key = (name, path)
        with lock:
            if key in self.exes: ev, first = self.exes[key][0], False
            else: ev, first = threading.Event(), True; self.exes[key] = [ev, None]
        if not first: ev.wait(); return self.exes[key][1]
        kind, stem = name.split("/"); src = os.path.join(PROGRAMS[kind], stem)
        flags = open(src + ".flags").read().split() if os.path.exists(src + ".flags") else ["--vec=sim:/dev/null"]
        own = stem in ("calls", "kept", "forked", "lent") or "--no-gnu" in flags; flags = [f for f in flags if f != "--no-gnu"] or ["--vec=sim:/dev/null"]   # (own: a program in PA/68's own dialect, NEST PA68)
        exe = os.path.join(self.scratch, "%s.%s.%s" % (kind, stem, path))
        p = run_limited([os.path.join(self.s0, "pa68nc" if path == "native" else "pa68cc"), "--standard", "rt/prelude/standard.a68"] + ([] if own else ["--gnu", "--standard", "rt/prelude/ga68compat.a68"]) + flags + ["-L", self.scratch, src + ".a68", "-o", exe], 600)
        if p.returncode != 0: fail("%s (%s) does not compile: %s" % (name, path, p.stderr[-300:])); exe = None
        text = lambda ext, other: open(src + ext).read() if os.path.exists(src + ext) else other
        got = (exe, text(".out", None), text(".diag", ""), int(text(".status", "0")))
        self.exes[key][1] = got; ev.set(); return got
    def record(self, name, first_only=False, **keys):   # a record of the tests with further keys, for its first device or for all: a file of this check
        head, tail = open(os.path.join(RECORDS, name + ".rec")).read().split("[device]\n", 1)
        with lock: self.dirs += 1; path = os.path.join(self.scratch, "%s.%d.rec" % (name, self.dirs))
        more = "".join("%s = %s\n" % (k.replace("_", ".", 1), v) for k, v in keys.items())
        for k in keys: tail = re.sub(r"(?m)^%s = .*\n" % re.escape(k.replace("_", ".", 1)), "", tail)
        open(path, "w").write(head + "[device]\n" + more + (tail if first_only else tail.replace("[device]\n", "[device]\n" + more))); return path
    def run(self, exe, devices, env=None, stdin="", limit=120, tune="offload=always", memory="64M"):
        with lock: self.dirs += 1; d = os.path.join(self.scratch, "r%d" % self.dirs); runs[0] += 1
        os.mkdir(d); e = {k: v for k, v in os.environ.items() if not k.startswith(("PA68_VEC", "PA68_GC", "PA68_FAKE", "PA68_WORKERS"))}
        e.update({"PA68_VEC": devices, "PA68_VEC_CACHE": "off", "PA68_DEVICES": os.path.join(self.s0, "pa68devices"), "PA68_VEC_MEMORY": memory, "TMPDIR": d,
                  "PA68_VEC_TUNE": "attach=wait," + tune, "LD_LIBRARY_PATH": self.fake + ":" + self.scratch, "PA68_WORKERS": "4", "PA68_CHUNK_NS": "20000", "PA68_MEASURE_NS": "1"})
        e.update(env or {}); e = {k: v for k, v in e.items() if v is not None}
        return run_limited([exe] if isinstance(exe, str) else exe, limit, env=e, input=stdin, cwd=d), d

def told(err):
    """the word's lines of a run's standard error: the last one's (not compared, compared, different), the differences"""
    lines = LINE.findall(err)
    if not lines: return None, []
    m = LAST.match(lines[-1]); diffs = [DIFFERENT.match(x) for x in lines[:-1]]
    if not m or None in diffs: return "unread: %r" % lines, []
    return (int(m[1] or 0), int(m[2]), int(m[3])), diffs
def devices_did(err):
    """the computations that devices have done, or parts of, by the layer's report: at least, and at most (of a loop of which everything from an iteration on came back a device may have given nothing)"""
    n = 0; m = re.search(r"^pa68 vec: bodies \d+:.* (\d+) given back by the flag;", err, re.M); some = int(m[1]) if m else 0
    for head, words in (("offers", (r"(\d+) done on a device;", r"(\d+) divided between a device and the host;")), ("bodies", (r"(\d+) done on a device;", r"(\d+) done but for marked iterations;"))):
        m = re.search(r"^pa68 vec: %s \d+:(.*)$" % head, err, re.M)
        if m: n += sum(int(x) for w in words for x in re.findall(w, m[1]))
    return n, n + some
def bare(line):   # a message without directories, and without the positions in the library's texts, as the .diag files have it
    return re.sub(r"\b(rows|parallel)\.a68(?::\d+)+", r"\1.a68", re.sub(r"[^\s@]*/(\w+\.a68)", r"\1", line))
def same_text(where, p, want):
    exe, out, diag, status = want; bad = []
    first = next((l for l in p.stderr.split("\n") if ": error F-" in l), "")
    if p.returncode != status: bad.append("status %s, not %d: %s" % (p.returncode, status, p.stderr[-300:]))
    if p.stdout != out: bad.append("its output is another: %r" % "\n".join(list(difflib.unified_diff(out.split("\n"), p.stdout.split("\n"), lineterm="", n=0))[:6]))
    if diag and bare(first) != bare(diag.split("\n")[0]): bad.append("it fails with %r, not %r" % (first, diag.split("\n")[0]))
    for b in bad: fail("%s: %s" % (where, b))
    return not bad

# ---- right devices ----
compared, most = {}, {}   # how many computations each configuration has compared, and the most that a run of each program has
def programs(kind, *left_out): return ["%s/%s" % (kind, os.path.basename(f)[:-4]) for f in sorted(glob.glob(os.path.join(PROGRAMS[kind], "*.a68"))) if os.path.basename(f)[:-4] not in left_out]
def right(b, name, how, devices, env=None, path="native", exact=True, least=0, **more):
    want = b.compile(name, path); where = "right: %s (%s), %s" % (name, path, how)
    if want[0] is None: return
    p, _ = b.run(want[0], devices + ",verify", dict(env or {}, PA68_VEC_VERBOSE="1"), **more); last, diffs = told(p.stderr); did = devices_did(p.stderr)
    if not same_text(where, p, want): return
    if not isinstance(last, tuple): fail("%s: no last line: %r" % (where, last or p.stderr[-200:])); return
    if diffs or last[2]: fail("%s: a difference on a right device: %s" % (where, "; ".join(LINE.findall(p.stderr))[:600])); return
    if last[0]: fail("%s: %d not compared" % (where, last[0]))
    with lock: compared[how] = compared.get(how, 0) + last[1]; most[name] = max(most.get(name, 0), last[1])
    if exact and not did[0] <= last[1] <= did[1]: fail("%s: %d compared, and the report says that devices did %d to %d" % (where, last[1], did[0], did[1]))
    if name == "verify/none" and last[1]: fail("%s: %d compared, and the device gave nothing" % (where, last[1]))
    if last[1] < least: fail("%s: %d compared, at least %d expected" % (where, last[1], least))
def device_jobs(b, items):   # (--device: every program of the tests on each item, and how much was compared)
    names = programs("bodies", "body_build_many", "body_many", "body_true_time") + [n for n in programs("offer") if not re.search(r"/(late|leak|lost|reap|end_late|exit_offer|queued|big_host|waits)", n)] + ["verify/mixed", "verify/kinds"]
    timed = re.compile(r"cancel|fail|bounds|overflow|checked|inf$|none$|stop|slow|product|left")
    return [lambda n=n, i=i: right(b, n, i, i, None, "native", not timed.search(n), 4 if n.startswith("verify/") else 0, limit=300) for i in items for n in names]
def right_jobs(b):
    sim = lambda r: "sim:" + os.path.join(RECORDS, r + ".rec")
    # (left out: a program that makes a fork's child or a time its matter, or runs for long by design; body_cancel and its kin end by another task's failure, and what is compared by then is a matter of time)
    bodies = programs("bodies", "body_build_many", "body_many", "body_true_time"); offers = [n for n in programs("offer") if not re.search(r"/(late|leak|lost|reap|end_late|exit_offer|queued|big_host|waits)", n)]
    timed = re.compile(r"cancel|fail|bounds|overflow|checked|inf$|none$|stop|slow|product|left")
    jobs = []
    for n in bodies: jobs += [(n, how, sim(r), None, "native", not timed.search(n)) for how, r in (("a device", "body"), ("by copies", "body_oclc_copies"))]
    for n in bodies[::3]: jobs += [(n, "two devices, divided", sim("body_two"), {"PA68_WORKERS": "128"}, "native", not timed.search(n), 0, "offload=always,loops=divided")]
    for n in offers: jobs += [(n, "a device, " + p, sim("m2" if p == "native" else "copies"), None, p, not timed.search(n)) for p in ("native", "c")]
    for n in ("verify/mixed", "verify/kinds", "bodies/body_marks", "offer/ops"):
        for w in ("1", "4", "128"): jobs.append((n, w + " workers, shared memory", sim("body"), {"PA68_WORKERS": w}, "native", True, 4))
        jobs += [(n, "stress and poison", sim("body"), {"PA68_GC": "stress,poison"}, "native", True, 1), (n, "three devices", sim("body_three"), None, "native", True, 1),
                 (n, "divided operations", sim("body"), None, "native", True, 1, "offload=always,split=0.4,min_shared=100000"), (n, "cuda", "cuda", None, "native", True, 1),
                 (n, "cuda by copies", "cuda:copies", None, "native", True, 1), (n, "opencl", "opencl", None, "native", True, 1)]
    # comparisons in many tasks at once, whose rows the collector looks at whenever one of them allocates
    jobs += [("gc/vec_offer", "stress and poison, %s workers, %s" % (w, r), sim(r), {"PA68_GC": "stress,poison", "PA68_WORKERS": w}, "native", False, 1) for w in ("1", "4", "128") for r in ("m2", "copies")]
    jobs += [("verify/none", "nothing given, " + r, sim(r), None, "native", False, 0) for r in ("body", "body_oclc_copies")]
    jobs += [("verify/mixed", "in pieces", sim("body"), None, "native", True, 4, "offload=always,piece=128K", "1M"), ("verify/mixed", "in pieces, cuda", "cuda", None, "native", True, 1, "offload=always", "4M")]
    def one(j):
        n, how, devices, env, path, exact = j[:6]; least = j[6] if len(j) > 6 else 0
        right(b, n, how, devices, env, path, exact, least, tune=j[7] if len(j) > 7 else "offload=always", memory=j[8] if len(j) > 8 else "64M", limit=300)
    def judged():   # (a program of which no device had anything in any run has tested nothing here: loops that no device may have, on local rows, or too small are meant so; the programs of `timed` are not asked)
        idle = {n for n, k in most.items() if k == 0 and not timed.search(n)}; known = {"bodies/body_ineligible", "bodies/body_local", "bodies/body_tiny"}
        if idle != known: fail("right: nothing compared, and not known for it: %s; known for it, and something compared: %s" % (sorted(idle - known), sorted(known - idle)))
    return [lambda j=j: one(j) for j in jobs], judged

# ---- a wrong bit ----
def wrong(b, name, how, devices, launches=1, env=None, only_last_bit=True, element=None, which=None, **more):
    want = b.compile(name); where = "wrong: %s, %s" % (name, how)
    if want[0] is None: return None
    p, _ = b.run(want[0], devices + ",verify", dict(env or {}), **more); last, diffs = told(p.stderr)
    if not same_text(where, p, want): return None
    if not isinstance(last, tuple): fail("%s: no last line: %r" % (where, last or p.stderr[-200:])); return None
    if not diffs or not last[2]: return 0   # (the launch was not made: the caller knows how many there are)
    for m in diffs:
        what, dev, at, device, host = m[1], m[2], m[5], m[6], m[7]
        if host is None: fail("%s: the host has no value: %s" % (where, m[0]))
        elif only_last_bit and int(device, 16) ^ int(host, 16) != 1 and not at.startswith(("its value", "the part")): fail("%s: the values differ in more than the last bit: %s" % (where, m[0]))
        elif device == host: fail("%s: the same values: %s" % (where, m[0]))
        if element and not re.fullmatch(element, at): fail("%s: %r is not the element expected, %r" % (where, at, element))
        if which and not re.search(which, what): fail("%s: %r is not the computation expected, %r" % (where, what, which))
    return len(diffs)
def wrong_jobs(b):
    jobs = []
    def every(name, how, record, most, env=None, at=None, **more):   # every launch of the program in turn (at: always there; a marked iteration is the host's whatever the device gives)
        def one(k, at):
            n = wrong(b, name, "%s, launch %d, the %s" % (how, k, at), "sim:" + b.record(record, sim_wrong=k, sim_wrong_at=at), env=env, **more)
            with lock: seen.setdefault((name, how), {})[(k, at)] = n
        return [lambda k=k: one(k, at or ("first", "middle", "last")[k % 3]) for k in range(1, most + 1)]
    jobs += every("offer/ops", "whole operations", "m2", 40) + every("offer/ops", "by copies", "copies", 40)
    jobs += every("verify/mixed", "loops and operations", "body", 49) + every("verify/mixed", "in pieces", "body", 60, tune="offload=always,piece=128K", memory="1M")
    jobs += every("verify/mixed", "divided operations", "body", 40, tune="offload=always,split=0.4") + every("verify/mixed", "divided loops", "body_two", 24, tune="offload=always,loops=divided")
    jobs += every("bodies/body_marks", "beside marks", "body", 12, at="first") + every("verify/kinds", "every width", "body", 5) + every("verify/kinds", "every width, by copies", "body_oclc_copies", 5)
    # one of three parts, and the element that the line tells: the last of a loop is the loop's last
    def three(at, element): return lambda: seen.setdefault(("three", at), {}).update({(1, at): wrong(b, "verify/kinds", "three devices, the %s" % at, "sim:" + b.record("body_three", sim_wrong=1, sim_wrong_at=at), element=element, which=r"^the loop at (\S*/)?kinds\.a68:\d+:\d+$", tune="offload=always,loops=divided")})
    jobs += [three("first", r"element \d+ of 60000"), three("last", r"element \d+ of 60000")]
    jobs += [lambda: seen.setdefault(("the last", ""), {}).update({(1, ""): wrong(b, "verify/kinds", "the last element", "sim:" + b.record("body", sim_wrong=5, sim_wrong_at="last"), element="element 60000 of 60000")})]
    # one thread and many, a collection at every allocation, and two tasks whose loops two devices compute at once, both wrong from the first launch on
    def found(name, how, record, keys, env, least=1, **more):
        n = wrong(b, name, how, "sim:" + b.record(record, **keys), env=env, **more)
        if n is not None and n < least: fail("wrong: %s, %s: %d differences told, at least %d expected" % (name, how, n, least))
    P = {"PA68_GC": "stress,poison"}
    jobs += [lambda name=name, k=k, how=how, env=env: found(name, "%s, launch %d" % (how, k), "body", {"sim_wrong": k}, env) for name, ks in (("verify/kinds", (1, 4)), ("verify/mixed", (1, 2, 9, 20)))
             for k in ks for how, env in (("one worker", {"PA68_WORKERS": "1"}), ("128 workers", {"PA68_WORKERS": "128"}), ("stress and poison", P))]
    jobs += [lambda r=r, env=env, how=how: found("bodies/body_two_tasks", "two devices wrong, %s, %s" % (r, how), r, {"sim_wrong": 1, "sim_wrong_times": 1000}, env, 2) for r in ("body_two", "body_two_copies")
             for how, env in (("16 workers", {"PA68_WORKERS": "16"}), ("128 workers", {"PA68_WORKERS": "128"}), ("stress and poison", dict(P, PA68_WORKERS="16")))]
    # a device that is wrong for good is wrong once: it is set aside, where one task has one computation there at a time; another device goes on
    def once(name, record, tune="offload=always", first_only=False):
        want = b.compile(name); where = "once: %s, %s" % (name, record); p, _ = b.run(want[0], "sim:" + b.record(record, first_only, sim_wrong=1, sim_wrong_times=1000) + ",verify", {"PA68_VEC_VERBOSE": "1"}, tune=tune); last, diffs = told(p.stderr)
        if not same_text(where, p, want): return
        if not isinstance(last, tuple) or len(diffs) != 1 or last[2] != 1: fail("%s: one difference expected: %r" % (where, LINE.findall(p.stderr))); return
        if 'set aside: the host\'s result of a computation was another (verify)' not in p.stderr: fail("%s: the report does not say why the device is set aside" % where)
        if first_only and last[1] != 5: fail("%s: %d computations compared, 5 expected: the other device does the rest" % (where, last[1]))
    jobs += [lambda a=a: once(*a) for a in (("verify/kinds", "body"), ("verify/mixed", "body"), ("offer/ops", "m2"), ("offer/ops", "copies"), ("verify/mixed", "body", "offload=always,split=0.4"), ("verify/kinds", "body_two", "offload=always,loops=divided", True))]
    # the element told is the first that differs, however many do, and whoever finds one first
    def least(name, record):
        want = b.compile(name); at = []
        for how in ("first", "all"):
            for k in range(6 if how == "all" else 1):
                p, _ = b.run(want[0], "sim:" + b.record(record, sim_wrong=1, sim_wrong_at=how) + ",verify", {"PA68_WORKERS": "16"}); _, diffs = told(p.stderr); at.append([m[5] for m in diffs])
        if not at[0] or any(x != at[0] for x in at): fail("least: %s, %s: %r" % (name, record, at))
    jobs += [lambda: least("verify/kinds", "body"), lambda: least("verify/mixed", "body"), lambda: least("offer/ops", "m2"), lambda: least("verify/more", "m2")]
    # the drivers' stand-ins: facts verified before, so that the wrong kernel is the program's
    facts = os.path.join(b.scratch, "facts"); os.mkdir(facts)
    for lib in ("cuda", "opencl"): right(b, "verify/kinds", "%s, its facts kept" % lib, lib, {"XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None}, least=5)
    for lib in ("cuda", "cuda:copies", "opencl"):
        for name, most in (("verify/kinds", 5), ("verify/mixed", 24)):
            def one(k, lib=lib, name=name):
                n = wrong(b, name, "%s, kernel %d" % (lib, k), lib, env={"PA68_FAKE_DRIVER": "wrong:%d" % k, "XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None})
                with lock: seen.setdefault((name, lib), {})[(k, "")] = n
            jobs += [lambda k=k, one=one: one(k) for k in range(1, most + 1)]
    # short rows, whose buffers on the device are longer than they are: the last bit of the middle element is another
    def short(k, lib):
        n = wrong(b, "verify/small", "%s, kernel %d" % (lib, k), lib, env={"PA68_FAKE_DRIVER": "wrong:%d" % k, "XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None}, element=r"element (?:19\d|2\d\d) of 400")   # (the middle of what is behind the host's first iterations)
        with lock: seen.setdefault(("the small loops", lib), {})[(k, "middle")] = n   # (one of them must be told: a loop may be done with the host's first iterations)
    jobs += [lambda k=k, lib=lib: short(k, lib) for lib in ("cuda:copies", "opencl") for k in range(1, 6)]
    # a program whose path is long: the name, the line and the column are told
    def long_path(name, record, which):
        deep = os.path.join(b.scratch, "deep", *["a_directory_with_a_long_name_%d_\u00e4\u00f6\u00fc" % k for k in range(8)]); src = os.path.join(deep, os.path.basename(name) + ".a68"); exe = os.path.join(b.scratch, "deep", os.path.basename(name)); os.makedirs(deep, exist_ok=True)
        shutil.copy(os.path.join(PROGRAMS[name.split("/")[0]], os.path.basename(name) + ".a68"), src)
        q = run_limited([os.path.join(b.s0, "pa68nc"), "--standard", os.path.abspath("rt/prelude/standard.a68"), "--gnu", "--standard", os.path.abspath("rt/prelude/ga68compat.a68"), "--vec=sim:/dev/null", src, "-o", exe], 600)
        if q.returncode != 0: fail("a long path: %s does not compile: %s" % (name, q.stderr[-300:])); return
        p, _ = b.run(exe, "sim:" + b.record(record, sim_wrong=1) + ",verify"); last, diffs = told(p.stderr)
        if p.returncode != 0 or len(diffs) != 1 or not re.search(which, diffs[0][1]): fail("a long path: %s: status %s, %r" % (name, p.returncode, LINE.findall(p.stderr) or p.stderr[-300:]))
    jobs += [lambda: long_path("verify/kinds", "body", r"^the loop at \.\.\.\S*/kinds\.a68:\d+:\d+$"), lambda: long_path("verify/more", "m2", r"made at \.\.\.\S*/more\.a68:\d+:\d+")]
    # no storage for a loop's second row: nothing is known of it, and the last line says so before anything else
    def without():
        want = b.compile("verify/kinds"); p, _ = b.run(want[0], "sim:" + os.path.join(RECORDS, "body.rec") + ",verify", tune="offload=always,verify_room=100000"); last, diffs = told(p.stderr)
        if same_text("no storage", p, want) and (not isinstance(last, tuple) or last[0] == 0 or last[0] + last[1] != 5 or diffs or "verify: INCOMPLETE: " not in p.stderr): fail("no storage: %r" % LINE.findall(p.stderr))
    # more differences than lines are kept: two devices, wrong all the time, sixteen tasks; every line that is there can be read
    return jobs + [without]
seen = {}
def wrong_seen():
    # (how many launches of each program were made and found: none may be passed over between two that were found, where one task makes them in one order)
    for (name, how), got in sorted(seen.items()):
        found = sorted(k for k, n in got.items() if n); quiet = sorted(k for k, n in got.items() if n == 0)
        if not found: fail("wrong: %s, %s: no wrong value was found in any launch" % (name, how)); continue
        # a bit of a sum's node may vanish in the sum of the kernel's own tree (the stand-ins' first kernels): not a value the device gave
        if not name.startswith("the ") and how not in ("cuda", "cuda:copies", "opencl"):
            lost = [k for k in quiet if k < found[-1]]
            if lost: fail("wrong: %s, %s: the launches %s gave a wrong value and nothing was told (found: %d)" % (name, how, lost[:8], len(found)))

# ---- a value where the program fails ----
def given_jobs(b):
    def one(name, record, tune, which, k=1):
        want = b.compile(name); where = "given: %s, %s" % (name, record)
        if want[0] is None: return
        p, _ = b.run(want[0], "sim:" + b.record(record, sim_wrong=k, sim_wrong_how="given") + ",verify", tune=tune); last, diffs = told(p.stderr)
        if not same_text(where, p, want): return
        if not isinstance(last, tuple) or len(diffs) != 1 or last[2] != 1 or diffs[0][7] is not None: fail("%s: a value where the host has none was not told: %r" % (where, LINE.findall(p.stderr))); return
        if not re.search(which, diffs[0][0]): fail("%s: %r, expected %r" % (where, diffs[0][0], which))
    # a wrong value before the iteration at which the program fails: both are told
    def before():
        want = b.compile("bodies/body_marks_fail"); p, _ = b.run(want[0], "sim:" + b.record("body", sim_wrong=1, sim_wrong_at="first") + ",verify"); last, diffs = told(p.stderr)
        if same_text("before the failure", p, want) and (not isinstance(last, tuple) or len(diffs) != 1 or diffs[0][7] is None): fail("a wrong value before the failure was not told: %r" % LINE.findall(p.stderr))
    A = "offload=always"
    return [before] + [lambda a=a: one(*a) for a in (("bodies/body_fail_mid", "body", A, r"element 100000 of 200000:"), ("bodies/body_fail_mid", "body_oclc", A, r"element 100000 of 200000:"),
            ("bodies/body_fail_mid", "body_oclc_copies", A, r"element 100000 of 200000:"), ("bodies/body_fail_last", "body", A, r"element 200000 of 200000:"),
            ("bodies/body_marks_fail", "body", A, r"element 150001 of 200000:"), ("offer/fail_overflow", "m2", A, r"a \* b, \[\] INT of 64 elements, .*element 33 of 64:"),
            ("offer/fail_overflow", "copies", A, r"element 33 of 64:"), ("offer/fail_sum", "m2", A, r"the sum of a, .*: its value:"), ("offer/fail_division", "m2", A, r"a / b, \[\] REAL of"))]

# ---- the last line ----
def line_jobs(b):
    sim = lambda r: "sim:" + os.path.join(RECORDS, r + ".rec"); some, none = "some", "none"
    def one(name, path, devices, want, status=0, stdin="", env=None, **more):
        c = b.compile(name, path); where = "line: %s (%s) %s, input %r, %s" % (name, path, (devices or "the list recorded in it")[:60], stdin, env or "")
        if c[0] is None: return
        p, _ = b.run(c[0], devices, env, stdin=stdin, **more); last, diffs = told(p.stderr); n = len(LINE.findall(p.stderr))
        if status is not None and p.returncode != status: fail("%s: status %s, not %d: %s" % (where, p.returncode, status, p.stderr[-200:]))
        if want is None:
            if n: fail("%s: %d lines of the word, none expected: %r" % (where, n, LINE.findall(p.stderr)))
        elif n != 1 or not isinstance(last, tuple) or last[2] or (last[1] == 0) != (want == none): fail("%s: %r, expected one line with %s compared" % (where, LINE.findall(p.stderr), want))
    jobs = []
    for path in ("native", "c"):
        for devices, want in ((None, none), ("verify", none), ("verify,verify", none),   # (None: what --vec has recorded in the program)
                               (sim("m2") + ",verify", none), ("sim:/dev/null,verify", none), ("", None), ("none", None), (sim("m2"), None), ("frob,verify", None), ("verify:0", None),
                              (sim("m2") + ":hmm,verify", None), ("sim:verify", None), ("sim:%0300d,verify" % 1, None), ("verify," * 600 + "verify", None)):
            jobs.append(("verify/nothing", path, devices, want))
        for env in ({"PA68_VEC_MEMORY": "0"}, {"PA68_VEC_TUNE": "attach=wait,offload=never"}, {"PA68_VEC_TUNE": "attach=async"}): jobs.append(("verify/kinds", path, "verify," + sim("copies"), none, 0, "", env))
        jobs += [("verify/kinds", path, "verify," + sim("attach_fail"), none), ("verify/kinds", path, "verify,sim:/no/such/file", none)]
        for way, status, want in ((1, 0, some), (2, 1, some), (3, 0, some), (4, 71, some), (5, 3, some), (7, None, some), (8, 0, None)): jobs.append(("verify/ways", path, "verify," + sim("m2" if path == "native" else "copies"), want, status, "%d\n" % way))
        jobs.append(("verify/ways", path, "verify", none, 0, "6\n"))   # (a fork: the child's end tells nothing)
    # the reference interpreter makes no check and says nothing, nor do the tools; a session tells at its end, once, and one that interprets does not
    def tool(argv, stdin, want, devices="verify"):
        d = os.path.join(b.scratch, "t%d" % id(argv)); os.mkdir(d); e = dict(os.environ, PA68_VEC=devices, TMPDIR=d, LD_LIBRARY_PATH=b.fake, PA68_VEC_CACHE="off")
        p = run_limited([os.path.join(b.s0, argv[0])] + argv[1:], 600, env=e, input=stdin); n = len(LINE.findall(p.stderr + p.stdout))
        if p.returncode != 0 or n != want: fail("line: %s: status %s, %d lines of the word, %d expected: %s" % (" ".join(argv[:2]), p.returncode, n, want, p.stderr[-300:]))
    P = "tests/vec/verify/nothing.a68"; S = ["--standard", "rt/prelude/standard.a68"]
    more = [lambda a=a: tool(*a) for a in ((["pa68run"] + S + [P], "", 0), (["pa68run", "--vec=verify"] + S + [P], "", 0), (["pa68devices", "verify"], "", 0), (["pa68c"] + S + [P, "-o", os.path.join(b.scratch, "x.c")], "", 0), (["pa68i"] + S, "print (1)\n", 0),
                                           (["pa68i", "--native"] + S, "print (1)\nprint (2)\n", 1), (["pa68i", "--native", "--vec=verify"] + S, "INT i = 1 % 0\nprint (2)\n", 1), (["pa68jrun"] + S + [P], "", 1), (["pa68nrun"] + S + [P], "", 1))]
    return [lambda j=j: one(*j) for j in jobs] + more

# ---- the same work ----
CLOCKS = ("at", "from", "now", "stood", "before", "waits")
def read_log(path):
    """the scheduler's lines without the word's own and without what a clock says; an address by its arena and its place there, any other name by its turn"""
    arenas, names, out = [], {}, []
    for line in open(path, errors="replace"):
        if line.startswith("pa68 sim:") or re.match(r"pa68 sched: (again|lies|verify)", line) or not line.startswith("pa68 sched:"): continue
        m = re.match(r"pa68 sched: arena dev=\d+ base=(0x[0-9a-f]+) bytes=(\d+)", line)
        if m and (int(m[1], 16), int(m[2])) not in arenas: arenas.append((int(m[1], 16), int(m[2])))
        def name(h):
            a = int(h[0], 16)
            for i, (base, n) in enumerate(arenas):
                if base <= a < base + n: return "arena %d + %#x" % (i, a - base)
            return names.setdefault(a, "name %d" % len(names)) if a else "0"
        line = re.sub(r"\b0x[0-9a-f]+", name, line.rstrip("\n"))
        for c in CLOCKS: line = re.sub(r"(?<= )%s=\S+" % c, c + "=", line)
        out.append(line)
    return out
def same_jobs(b):
    def one(name, record, tune, memory, least):
        want = b.compile(name); where = "same: %s, %s, %s, %s" % (name, record, tune, memory); logs = []
        if want[0] is None: return
        rec = b.record(record, sim_first_each="1e-7", sim_host_each="1e-7", sim_host_mark="1e-7")
        for word in ("", ",verify"):
            p, d = b.run(want[0], "sim:" + rec + word, {"PA68_WORKERS": "1", "PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log"}, tune=tune, memory=memory, limit=300)
            if not same_text(where + word, p, want): return
            log = os.path.join(d, "log")
            try: sched.check_lines(open(log, errors="replace").read().split("\n"))
            except sched.Fail as e: fail("%s%s: sched-check: %s" % (where, word, e))
            logs.append(read_log(log))
        last, _ = told(p.stderr); back = sum(1 for l in open(log, errors="replace") if l.startswith("pa68 sched: again u="))
        if last[1] < least or last[2]: fail("%s: %r, at least %d compared expected" % (where, last, least))
        if "copies" not in record and not back: fail("%s: nothing went back behind a comparison: the log says nothing of the word" % where)
        other = [l for l in difflib.unified_diff(logs[0], logs[1], lineterm="", n=0) if not l.startswith(("---", "+++", "@@"))]
        if other: fail("%s: the word changes %d lines of %d: %s" % (where, len(other), len(logs[0]), " | ".join(x[:200] for x in other[:4])))
    # many tasks at once, by the real clock: the judge works out every line, what the layer counts of the second computations too
    # (by the default margin the host has loops of its own while the pool computes another task's a second time: its turn counts that one as a loop beside it, and one such turn is wanted)
    def many(name, record, workers, tune="offload=model,margin=1e-9"):
        want = b.compile(name); where = "log: %s, %s, %s workers, %s" % (name, record, workers, tune); beside = 0
        for turn in range(1 if "margin" in tune else 8):
            p, d = b.run(want[0], "sim:" + os.path.join(RECORDS, record + ".rec") + ",verify", {"PA68_WORKERS": workers, "PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log"}, tune=tune)
            if not same_text(where, p, want): return
            lines = open(os.path.join(d, "log"), errors="replace").read().split("\n")
            try: sched.check_lines(lines)
            except sched.Fail as e: fail("%s: sched-check: %s" % (where, e)); return
            if "margin" in tune: return
            begun = [(int(m[1]), int(m[2])) for m in (re.match(r"pa68 sched: verify-runs now=(\d+) by=(-?1)$", l) for l in lines) if m]
            for m in (re.match(r"pa68 sched: turn .* from=(\d+) at=(\d+) .* side=0 .* loops=(\S+)", l) for l in lines): beside += bool(m and float(m[3]) > 1 and any(int(m[1]) < now < int(m[2]) for now, _ in begun))
            if beside: return
        fail("%s: no turn of the host's had a second computation beside it" % where)
    return [lambda a=a: many(*a) for a in (("bodies/body_two_tasks", "body_two", "16"), ("bodies/body_copies_beside", "body_two", "16"), ("bodies/body_two_tasks", "body_two", "128"), ("bodies/body_two_tasks", "body_two_copies", "16"), ("bodies/body_two_tasks", "body_two", "16", "offload=model"), ("bodies/body_two_tasks", "body_two", "8", "offload=model"))] + [lambda a=a: one(*a) for a in (("verify/mixed", "body", "clock=sim", "64M", 30), ("verify/mixed", "body", "clock=sim", "4M", 30), ("verify/mixed", "body", "clock=sim", "2M", 30), ("verify/mixed", "body", "clock=sim,offload=always", "1M", 30),
            ("verify/mixed", "body_two", "clock=sim", "4M", 30), ("verify/mixed", "body_three", "clock=sim", "64M", 20), ("verify/mixed", "body_oclc_copies", "clock=sim", "64M", 10), ("bodies/body_marks", "body", "clock=sim", "64M", 8),
            ("offer/ops", "m2", "clock=sim,offload=always", "64M", 60))]

# ---- a loss is no difference ----
def lost_jobs(b):
    def one(name, record, keys, tune="offload=always", env=None):
        want = b.compile(name); where = "lost: %s, %s %s" % (name, record, keys)
        if want[0] is None: return
        p, _ = b.run(want[0], "sim:" + b.record(record, **keys) + ",verify", env, tune=tune, limit=300); last, diffs = told(p.stderr)
        died = p.returncode == 71 and "the device that held these values was lost" in p.stderr
        if not died and not same_text(where, p, want): return
        if not isinstance(last, tuple): fail("%s: no last line (status %s): %s" % (where, p.returncode, p.stderr[-300:])); return
        if diffs or last[2]: fail("%s: a loss told as a difference: %r" % (where, LINE.findall(p.stderr)))
    jobs = []
    for name, record in (("verify/mixed", "body"), ("verify/mixed", "body_two"), ("offer/ops", "m2"), ("verify/kinds", "body_oclc_copies")):
        jobs += [(name, record, {"sim_lost_at": k}) for k in (1, 2, 5, 9)] + [(name, record, {"sim_lost_at_move": k}) for k in (2, 3, 4, 7, 12)] + [(name, record, {"sim_lost_at_home": k}) for k in (1, 3)] + [(name, record, {"sim_lost_at_look": k}) for k in (1, 2, 40)]
        jobs += [(name, record, {"sim_late": 3}, "offload=always,launch_limit=0.3"), (name, record, {"sim_copy_fail": 3}), (name, record, {"sim_alloc_fail": 2}), (name, record, {"sim_launch_fail": 4})]
    # lost where a loop's row is to go back behind the comparison: the loop's result is lost with the device, the row is at home, and the program goes on
    def back():
        want = b.compile("verify/kinds"); p, _ = b.run(want[0], "sim:" + b.record("body", sim_lost_at_move=3) + ",verify"); last, diffs = told(p.stderr)
        if same_text("lost behind a comparison", p, want) and (last != (0, 1, 0) or diffs): fail("lost behind a comparison: %r" % LINE.findall(p.stderr))
    # a driver that tells of a loss at the first call behind a kernel that ended well: what the host reads of the device's rows meanwhile is something else
    # (`short`: rows of a granule's part in shared memory, so that what the host reads for the comparison may lie on the device alone)
    ends = {}
    def behind(name, k, lst, word="ended_ecc", memory="64M"):
        want = b.compile(name); p, _ = b.run(want[0], lst + ",verify", {"PA68_FAKE_DRIVER": "%s:%d" % (word, k), "XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None}, tune="offload=always" + (",min_shared=4096" if name == "verify/short" else ""), memory=memory); last, diffs = told(p.stderr); where = "lost behind a kernel or a copy home: %s, %s, %s, %s:%d" % (name, lst, memory, word, k)
        died = p.returncode == 71 and "the device that held these values was lost" in p.stderr
        with lock: ends[(name, word, memory)] = ends.get((name, word, memory), 0) + died
        at_end = p.returncode == 71 and "a device on which this program computed was lost" in p.stderr   # (it held nothing any more, and nobody knows what the program had read there: spec/vec.md 4.4)
        if not died and not at_end and not same_text(where, p, want): return
        if not isinstance(last, tuple) or diffs or last[2]: fail("%s: %r" % (where, LINE.findall(p.stderr) or p.stderr[-200:]))
    def lost_there():   # (that something lay on the device alone and went with it, or nothing was tried)
        for (name, word, memory), n in sorted(ends.items()):
            if name == "verify/short" and n < 3: fail("lost behind a kernel or a copy home: %s, %s, %s: only %d runs lost anything" % (name, word, memory, n))
    facts = os.path.join(b.scratch, "facts_lost"); os.mkdir(facts)
    for lib in ("cuda", "opencl"): right(b, "verify/kinds", "%s, its facts kept" % lib, lib, {"XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None}, least=5)
    # launches that never end, beside comparisons in other tasks: the word adds no wait without an end (a device that hangs is waited for as long as without it, launch_limit)
    def hangs(name, lst, k):
        want = b.compile(name); env = {"PA68_WORKERS": "16"}
        if lst.startswith("sim:"): lst = "sim:" + b.record(lst[4:], sim_late=k)
        else: env.update({"PA68_FAKE_DRIVER": "late:%d" % k, "XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None})
        p, _ = b.run(want[0], lst + ",verify", env, tune="offload=always,launch_limit=0.3", limit=60); last, diffs = told(p.stderr); where = "a launch that never ends: %s, %s, launch %d" % (name, lst, k)
        if same_text(where, p, want) and (not isinstance(last, tuple) or diffs or last[2]): fail("%s: %r" % (where, LINE.findall(p.stderr) or p.stderr[-200:]))
    losses = [lambda n=n, l=l, k=k: hangs(n, l, k) for n in ("bodies/body_two_tasks", "bodies/body_copies_beside", "offer/par", "verify/mixed") for l in ("sim:body_two", "sim:body_oclc_copies" if n.startswith("bodies/") else "sim:m2", "cuda", "cuda:copies", "opencl") for k in (1, 2, 5)] + [back] + [lambda k=k, n=n: behind(n, k, "cuda") for n, most in (("verify/kinds", 5), ("verify/mixed", 24)) for k in range(1, most + 1)] + [lambda k=k, n=n, m=m: behind(n, k, "cuda", "home_ended", m) for n, most in (("verify/short", 14), ("verify/kinds", 40), ("verify/mixed", 60)) for m in ("64M", "192K" if n == "verify/short" else "2M") for k in range(1, most + 1)] + [lambda k=k, m=m: behind("verify/short", k, "cuda", "ended_ecc", m) for m in ("64M", "192K") for k in range(1, 15)]
    # a task that is cancelled in the middle of the second computation: nothing is compared, and nothing said but the failure that has cancelled it
    # (that the second computation is over before the first unit has read the log happens on a busy machine: it is tried again then)
    def cancelled():
        want = b.compile("verify/cancel"); how = []
        for turn in range(6):
            p, d = b.run(want[0], "sim:" + os.path.join(RECORDS, "body.rec") + ",verify", {"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log"}); last, diffs = told(p.stderr); log = open(os.path.join(d, "log"), errors="replace").read()
            if not same_text("cancelled", p, want): return
            if diffs or not isinstance(last, tuple) or last[2]: fail("cancelled: %r" % LINE.findall(p.stderr)); return
            begun, over = bool(re.search(r"^pa68 sched: verify-runs now=\d+ by=1$", log, re.M)), "pa68 sched: verify loop -> " in log
            if begun and not over and last == (0, 0, 0): return
            how.append("%s, %s, %r" % ("begun" if begun else "not begun", "over" if over else "not over", last))
        fail("cancelled: the second computation came to its end every time: %s" % "; ".join(how))
    return [lambda a=a: one(*a) for a in jobs] + losses + [cancelled], lost_there

# ---- another computation in the middle of a loop's second one ----
def deepest(lines):   # of the second computations under way at a time: the most, how many are left at the end, how many were at an input's end by failure
    now = most = 0; left = []
    for l in lines:
        m = re.match(r"pa68 sched: verify-runs now=\d+ by=(-?1)$", l)
        if m: now += int(m[1]); most = max(most, now)
        elif l.startswith("pa68 sched: left "): left.append(now)
    return most, now, left
TURNS = 40   # how often a meeting that is the machine's affair is tried: a load costs turns and not the verdict (tests/native/second_test.c forces it)
def inside_jobs(b):
    text = open(os.path.join(PROGRAMS["verify"], "calls.a68")).read().split("\n")
    outer, inner, before = ([str(k + 1) for k, l in enumerate(text) if w in l] for w in ("DPAR FOR i TO n DO REAL s := a[i]", "DPAR FOR i TO m DO b[i]", "DPAR FOR i TO m DO w[i]")); assert len(outer) == len(inner) == len(before) == 1
    # (of a divided loop the log does not say that marks came back)
    # kind: what the routine does; threads, each: who calls and how often; beside: the loops are one constituent of two; marks: the calls come before the second computation, in the loop's join
    def one(how, devices, kind, threads=1, each=3, beside=0, marks=0, wrong=0, env=None, tune="offload=always", memory="64M"):
        want = b.compile("verify/calls"); where = "inside: routine %d, %d threads, %d calls each%s%s, %s%s" % (kind, threads, each, ("", ", beside other loops", ", beside calls that call back")[beside], ", in the join" if marks else "", how, ", launch %d wrong" % wrong if wrong else ""); seen = []
        if want[0] is None: return None
        for turn in range(TURNS):   # (whether a call falls into the time meant is the machine's affair: once it must)
            p, d = b.run(want[0], devices + ",verify", dict({"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log"}, **(env or {})), "%d %d %d %d %d\n" % (kind, threads, each, beside, marks), 120, tune, memory); last, diffs = told(p.stderr); lines = open(os.path.join(d, "log"), errors="replace").read().split("\n")
            if kind == 7:
                if p.returncode != 1 or p.stdout or "error F-division-by-zero" not in p.stderr: fail("%s: status %s, %r, %s" % (where, p.returncode, p.stdout, p.stderr[-300:])); return None
            elif p.returncode != 0 or p.stdout != want[1]: fail("%s: status %s, %r, %s" % (where, p.returncode, p.stdout, p.stderr[-300:])); return None
            did = devices_did(p.stderr); most, open_, _ = deepest(lines); m = re.search(r"^calls: (\d+) made, (\d+) inside$", p.stderr, re.M); within = int(m[2]) if m else 0
            if not isinstance(last, tuple) or last[0] or last[2] != len(diffs) or len(diffs) > (wrong > 0) or kind != 7 and (not did[0] <= last[1] <= did[1] + len(diffs) or open_): fail("%s: %r, the devices did %d to %d, %d not over" % (where, LINE.findall(p.stderr), did[0], did[1], open_)); return None
            try: sched.check_lines(lines)
            except sched.Fail as e: fail("%s: sched-check: %s" % (where, e)); return None
            if wrong:
                if not diffs: return 0
                x = re.match(r"the loop at (?:\S*/)?calls\.a68:(\d+):\d+$", diffs[0][1]); n = re.match(r"element \d+ of (\d+)$", diffs[0][5])   # (the difference is that loop's whose launch was wrong)
                if x and (not n or (x[1], n[1]) not in ((outer[0], "2000"), (inner[0], "60000"), (before[0], "50000"), (before[0], "60000"))): fail("%s: %r" % (where, diffs[0][0]))
                return 1
            if marks:   # (the called loop's rows are noted behind the marks of the outer one and before its own rows)
                order = "".join("r" if "sched: redo " in l else "i" if re.search(r"sched: lies-begin .*:480000:", l) else "o" if re.search(r"sched: lies-begin .*:400000:", l) else "" for l in lines)
                if re.search("ri+o", order): return None
                seen.append(order[:40])
            elif kind == 7:
                if open_: return None
                seen.append("none open")
            else:
                if (within or kind in (4, 6)) and (kind not in (1, 4, 6) or most > 1): return None   # (a routine that waits, or makes forty rows, lets the loop go on, which may end before it)
                seen.append("%d inside, %d deep" % (within, most))
        fail("%s: no call came when it was meant to: %s" % (where, "; ".join(seen))); return None
    sim = lambda r: "sim:" + os.path.join(RECORDS, r + ".rec"); big = "sim:" + b.record("body", memory_total="2000M")
    places = [("a device", sim("body"), "offload=always"), ("two devices, divided", sim("body_two"), "offload=always,loops=divided"), ("by copies", sim("body_oclc_copies"), "offload=always"), ("cuda", "cuda", "offload=always"), ("opencl", "opencl", "offload=always"), ("by the model", sim("body"), "offload=model,margin=1e-9")]
    jobs = [lambda k=k, h=h, l=l, t=t: one(h, l, k, tune=t) for h, l, t in places for k in (1, 2, 3, 5, 6)] + [lambda k=k, h=h, l=l, t=t: one(h, l, k, marks=1, tune=t) for h, l, t in places if l != sim("body_two") for k in (1, 6)]
    jobs += [lambda k=k, h=h, l=l, t=t, m=m: one(h, l, k, 3, 3, 1, m, tune=t) for h, l, t in places for k in (1, 6) for m in ((0, 1) if l != sim("body_two") else (0,))] + [lambda k=k, h=h, l=l, t=t: one(h, l, k, 1, 3, 2, tune=t) for h, l, t in places for k in (1, 3)] + [lambda k=k: one("a device", sim("body"), k, 4, 3, env={"PA68_WORKERS": "16"}) for k in (1, 3, 6)] + [lambda k=k: one("stress and poison", sim("body"), k, env={"PA68_GC": "stress,poison"}) for k in (1, 2)]
    # the scheduler's table of the pieces of shared memory grows meanwhile and moves: what is given back is filled with another byte
    jobs += [lambda k=k: one("rows in forty pieces, %d calls" % k, big, 4, each=k, env={"MALLOC_PERTURB_": "165"}, memory=None) for k in (2, 3)] + [lambda: one("a device", sim("body"), 7, each=1)]
    # every launch wrong in turn, the outer loop's or the called one's: one difference, and it is that loop's
    def every(kind, how, record, **more):
        got = {}
        def launch(k):
            n = one(how, "sim:" + b.record(record, sim_wrong=k, sim_wrong_at="last"), kind, wrong=k, **more)
            with lock: seen.setdefault(("verify/calls", "routine %d, %s" % (kind, how)), {})[(k, "last")] = n
        return [lambda k=k: launch(k) for k in range(1, 15)]   # (the first three make the rows)
    jobs += every(1, "a device", "body") + every(1, "by copies", "body_oclc_copies") + every(2, "a device", "body") + every(6, "three threads", "body", threads=3) + every(1, "called back", "body", beside=2)
    # what is noted of a loop goes with it
    def kept():
        want = b.compile("verify/kept"); p, _ = b.run(want[0], sim("body") + ",verify", {"PA68_VEC_VERBOSE": "1"}); last, diffs = told(p.stderr); did = devices_did(p.stderr)   # (a loop whose first iterations are all of it is offered to nobody)
        if same_text("kept", p, want) and (not isinstance(last, tuple) or last[0] or last[1] < 5000 or not did[0] <= last[1] <= did[1] or last[2] or diffs): fail("kept: %r, the devices did %d to %d" % (LINE.findall(p.stderr), did[0], did[1]))
    # the routine writes into the row that the loop reads (X293: the loop has a copy while such a routine may be called)
    def lent(how, devices):
        want = b.compile("verify/lent"); p, _ = b.run(want[0], devices + ",verify", {"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log"}, "", 40, "offload=always"); last, diffs = told(p.stderr)
        if same_text("lent, " + how, p, want) and (not isinstance(last, tuple) or last[0] or last[1] < 1 or last[2] or diffs): fail("lent: %s: a right device: %r" % (how, LINE.findall(p.stderr)))
    jobs += [lambda x=x: lent(*x) for x in (("by copies", sim("body_oclc_copies")), ("cuda", "cuda"), ("cuda:copies", "cuda:copies"), ("opencl", "opencl")) for _ in range(3)]
    # an input of a session ends there, by the routine's failure
    def session(how, devices):
        src = open(os.path.join(PROGRAMS["verify"], "session.in")).read(); seen = []
        for turn in range(TURNS):
            p, d = b.run([os.path.join(b.s0, "pa68i"), "--native", "--standard", os.path.abspath("rt/prelude/standard.a68"), "--vec=sim:/dev/null", "-L", b.scratch], devices + ",verify", {"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log"}, src, 300); last, diffs = told(p.stderr); lines = open(os.path.join(d, "log"), errors="replace").read().split("\n")
            if p.returncode != 0 or (p.stdout + p.stderr).count("0 loops wrong") != 3 or "error F-division-by-zero" not in p.stdout + p.stderr or "not here" in p.stdout: fail("inside: session, %s: status %s, %r, %s" % (how, p.returncode, p.stdout[-300:], p.stderr[-300:])); return
            did = devices_did(p.stderr); most, open_, left = deepest(lines)
            if not isinstance(last, tuple) or last[0] or last[2] or diffs or last[1] < 10 or open_: fail("inside: session, %s: %r, the devices did %d, %d second computations are not over" % (how, LINE.findall(p.stderr), did[0], open_)); return
            try: sched.check_lines(lines)
            except sched.Fail as e: fail("inside: session, %s: sched-check: %s" % (how, e)); return
            if left == [1, 1]: return   # (both inputs ended in the middle of one)
            seen.append(repr(left))
        fail("inside: session, %s: not both inputs ended in a second computation: %s" % (how, "; ".join(seen)))
    # and there a call of the driver has told that a kernel ended the context: a row that the routine wanted.  The device is set aside by the next computation, and nothing holds the session up
    facts = os.path.join(b.scratch, "facts_session"); os.mkdir(facts); right(b, "verify/kinds", "cuda, the facts of a session", "cuda", {"XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None}, least=5)
    def session_ended():
        src = open(os.path.join(PROGRAMS["verify"], "session_ended.in")).read(); seen = []
        for turn in range(TURNS):
            p, d = b.run([os.path.join(b.s0, "pa68i"), "--native", "--standard", os.path.abspath("rt/prelude/standard.a68"), "--vec=sim:/dev/null", "-L", b.scratch], "cuda,verify",
                         {"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log", "PA68_FAKE_DRIVER": "managed:2", "XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None}, src, 120, memory="256M")
            lines = open(os.path.join(d, "log"), errors="replace").read().split("\n"); at = lambda what: next((k for k, l in enumerate(lines) if l.startswith("pa68 sched: " + what)), None); left, aside = at("left "), at("aside ")
            if p.returncode != 0 or (p.stdout + p.stderr).count("0 loops wrong") != 2 or "error F-division-by-zero" not in p.stdout + p.stderr or "not here" in p.stdout: fail("inside: session, its context ended: status %s, %r, %s" % (p.returncode, p.stdout[-300:], p.stderr[-300:])); return
            if aside is None or "set aside: a computation failed on it" not in p.stderr: fail("inside: session, its context ended: nothing told of it: %s" % p.stderr[-300:]); return
            if left is not None and left < aside and deepest(lines[:left])[1]: return   # (the input ended in the middle of a second computation, and the device was set aside behind it)
            seen.append(repr((left, aside)))
        fail("inside: session, its context ended: never in the middle of a second computation: %s" % "; ".join(seen))
    return jobs + [kept, session_ended] + [lambda x=x: session(*x) for x in (("a device", sim("body")), ("by copies", sim("body_oclc_copies")))]

# ---- a fork in the middle ----
ALONE, NOROW = "the child of a fork needs a thread of the process that made it", "this row lies in a device's memory, which the child of a fork does not have"
def forked_jobs(b):
    went = {}
    def one(how, devices, shared, rest, kind, wrong=0, tune="offload=always", room=None, env=None):
        want = b.compile("verify/forked"); where = "forked: %s, after a rest of %s, %s%s%s" % (how, rest, ("the device has it all", "the last iterations are the host's", "half is the host's")[kind], ", launch %d wrong" % wrong if wrong else "", ", no storage" if room else "")
        if want[0] is None: return
        for turn in range(3):
            p, _ = b.run(want[0], devices + ",verify", dict({"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log"}, **(env or {})), "%s %d\n" % (rest, kind), 40, tune + ",fork_held=yes" + (",verify_room=1000" if room else "")); last, diffs = told(p.stderr); n = len(LINE.findall(p.stderr))
            m = re.search(r"^the parent: 0 loops wrong, forked in loop (\d+), the child has ended with (\d+)$", p.stdout, re.M); c = re.search(r"^the child: (\d+) loops wrong, forked in loop (\d+)$", p.stdout, re.M)
            if p.returncode != 0 or not m or p.stdout.count("\n") != 1 + bool(c): fail("%s: status %s, %r, %s" % (where, p.returncode, p.stdout, p.stderr[-300:])); return
            if n != 1 + len(diffs) or not isinstance(last, tuple) or last[2] != bool(diffs) or len(diffs) > 2 * (wrong > 0) or bool(last[0]) != bool(room): fail("%s: the word's lines are not the parent's alone: %r" % (where, LINE.findall(p.stderr))); return
            if "STRICT" in p.stderr: fail("%s: %s" % (where, [x for x in p.stderr.split("\n") if "STRICT" in x][:3])); return   # (a stand-in is called in the child)
            at, end = int(m[1]), int(m[2]); ends = {0: "went on", 70 * 256: "alone", 71 * 256: "no row"}.get(end, "status %d" % end)
            if at == 0: continue   # (no call came)
            if ends == "went on" and (not c or c[1] != "0") or c and ends != "went on" or ends == "alone" and (not kind or ALONE not in p.stderr) or ends == "no row" and (not shared or NOROW not in p.stderr) or ends.startswith("status"): fail("%s: the child: %r, %s: %s" % (where, c and c[0], ends, p.stderr[-300:])); return
            with lock: went.setdefault((how, kind, bool(room)), []).append((ends, wrong == at + 2))   # (two loops make the rows)
    sim = lambda r, k: "sim:" + (b.record(r, sim_wrong=k, sim_wrong_at="first") if k else os.path.join(RECORDS, r + ".rec"))
    jobs = []
    for how, r, shared in (("by copies", "body_oclc_copies", False), ("by copies, two devices, divided", "body_two_copies", False), ("shared", "body", True)):
        for kind in (0, 1, 2):
            jobs += [lambda how=how, r=r, shared=shared, kind=kind, rest=rest, k=k, room=room: one(how, sim(r, k), shared, rest, kind, k, "offload=always,loops=divided" if "two" in how else "offload=always", room) for rest in ("0", "1000", "30000") for k in (0, 3, 4) for room in (None, True)]   # (the call comes in the first loop mostly)
    jobs += [lambda l=l, kind=kind, rest=rest: one(l, l, l == "cuda", rest, kind) for l in ("cuda", "cuda:copies", "opencl") for kind in (0, 1, 2) for rest in ("0", "30000")]
    # the last iteration fails, where the first launch gives a value: the child fails as the parent does
    def fails(how, record, rest):
        want = b.compile("verify/forked"); where = "forked: a loop that fails, %s, after a rest of %s" % (how, rest); seen = []
        for turn in range(TURNS):
            p, _ = b.run(want[0], "sim:" + b.record(record, sim_wrong=3, sim_wrong_how="given") + ",verify", {"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": "log"}, "%s 3\n" % rest, 40, "offload=always,fork_held=yes"); last, diffs = told(p.stderr); n = p.stderr.count("error F-division-by-zero: integral division by zero in task main/DPAR FOR@"); m = p.stderr.count("[20000]")
            if p.returncode != 1 or p.stdout not in ("", "forked\n") or len(diffs) != 1 or diffs[0][7] is not None or last != (0, 3, 1): fail("%s: status %s, %r, %s" % (where, p.returncode, p.stdout, p.stderr[-300:])); return
            gone = NOROW in p.stderr and record == "body"
            if n != m or n + gone != (2 if p.stdout else 1): fail("%s: %d failures told, %r: %s" % (where, n, p.stdout, p.stderr[-300:])); return
            if p.stdout: return
        fail("%s: no call came" % where)
    jobs += [lambda how=how, r=r, rest=rest: fails(how, r, rest) for how, r in (("by copies", "body_oclc_copies"), ("shared", "body")) for rest in ("0", "1000", "30000") for _ in range(3)]
    facts = os.path.join(b.scratch, "facts_forked"); os.mkdir(facts); right(b, "verify/kinds", "cuda:copies, its facts kept", "cuda:copies", {"XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None}, least=5)
    jobs += [lambda k=k, kind=kind, rest=rest: one("cuda:copies, a wrong kernel", "cuda:copies", False, rest, kind, k, env={"PA68_FAKE_DRIVER": "wrong:%d" % k, "XDG_CACHE_HOME": facts, "PA68_VEC_CACHE": None}) for k in (3, 4) for kind in (0, 1, 2) for rest in ("0", "30000")]
    def judged():
        for (how, kind, room), got in sorted(went.items()):
            on = [w for ends, w in got if ends == "went on"]
            if how.startswith("by copies") and (len(on) < 5 or sum(on) < 2): fail("forked: %s, %d, %s: %d children of %d went on, %d of them in a loop with a wrong value" % (how, kind, "no storage" if room else "with storage", len(on), len(got), sum(on)))
            if how == "shared" and not any(ends == "no row" for ends, _ in got): fail("forked: shared, %d: no child touched the row that it has not" % kind)
    return jobs, judged

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--fake"); ap.add_argument("--real", action="store_true"); ap.add_argument("--device"); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default="")
    a = ap.parse_args()
    if a.real == bool(a.fake) or a.real and not a.device: sys.exit("verify-check: --fake DIR:DIR, or --real --device LIST")
    fake = os.environ.get("LD_LIBRARY_PATH", "") if a.real else ":".join(os.path.abspath(d) for d in a.fake.split(":"))
    for f in ("libOpenCL.so.1", "libcuda.so.1"):
        if not a.real and not any(os.path.exists(os.path.join(d, f)) for d in fake.split(":")): sys.exit("verify-check: no stand-in %s in %s" % (f, fake))
    scratch = tempfile.mkdtemp(prefix="verify-check.", dir=os.environ.get("TMPDIR")); b = Bench(os.path.abspath(a.build), scratch, fake, a.jobs); b.library(); counts = []
    if a.only and a.only not in ("right", "wrong", "given", "line", "same", "lost", "inside", "forked"): ap.error("no part %s" % a.only)
    try:
        for name, make in (("device", lambda b: device_jobs(b, a.device.split(","))),) if a.device else (("right", right_jobs), ("wrong", wrong_jobs), ("given", given_jobs), ("line", line_jobs), ("same", same_jobs), ("lost", lost_jobs), ("inside", inside_jobs), ("forked", forked_jobs)):
            if a.only and a.only != name: continue
            jobs = make(b); behind_all = None
            if isinstance(jobs, tuple): jobs, behind_all = jobs
            with ThreadPoolExecutor(max_workers=a.jobs) as pool:
                for f in [pool.submit(j) for j in jobs]: f.result()
            if name in ("wrong", "inside"): wrong_seen(); seen.clear()
            if behind_all: behind_all()
            counts.append("%s %d" % (name, len(jobs)))
    finally: shutil.rmtree(scratch, ignore_errors=True)
    if a.device: print("verify: compared: %s" % ", ".join("%s %d" % x for x in sorted(compared.items())))
    if failures: print("\n".join(failures)); print("verify: %d failures" % len(failures)); return 1
    print("verify: %s: %d runs; %s" % (", ".join(counts), runs[0], "nothing different" if a.device else "every computation of a device compared, every wrong value told and none of it in a program's output, the last line where it is owed, no work moved by the word")); return 0
if __name__ == "__main__": sys.exit(main())
