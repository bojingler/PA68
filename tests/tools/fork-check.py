#!/usr/bin/env python3
"""fork-check.py: a fork in a program that has devices attached (X289; rt/c/pa68vec_fork.h, doc/vec.md, "A program that forks").

Usage: fork-check.py --build S0 --fake DIR:DIR [--jobs N] [--only TEXT] [--device LIST [--real]]

The programs of tests/vec/fork, natively and through C, with one worker and with four, on simulated devices and on the drivers' stand-ins, in shared memory and by
copies.  Judged:

  ends      the child ends in each of five ways, also one that forks again, and computes with rows of its own: the output and the message are those of the run without a device
  rows      the child touches one thing of the parent's: what lay in shared memory it has not, and ends with status 71 and a message, whoever reads or writes there; everything else it
            has as it was at the fork, whatever the parent writes meanwhile.  Which lists have shared memory is said here (SHARED); also under the collector's stress
  many      two hundred forks: nothing is left with the parent; and a fork behind shared memory that went back, in whose place the heap's rows lie: the child has them
  queued    a fork while a device computes for another task, or hangs: neither the child nor the fork waits for it
  parent    the parent's report is that of the run without the fork, line by line, and the scheduler's log is whole, with one end; the child says once that it has no device, and nothing else of the layer's; each line of
            both is one write (X308)
  library   a C library forks: on a thread of its own, in a call beside other constituents, in an ordinary call; each child reads what it was lent
  callback  the fork is made by a routine that a thread of a C library calls in the middle of a loop which began before: the child goes on in it, and finds every lock of the layer's taken
  session   the same in an input of the compiled session, which fails there in the child: the child reads on

The stand-ins abort where the child of a fork calls the driver, and their shared memory is not there in it.  Every run has a time limit: a child that waits for good is a failure.
No real driver is opened: --fake is needed, and its directories come first on the library path.  With --device `ends' and `rows' are judged on the items of LIST, and with
--real by the machine's own drivers: on demand, by whoever watches the machine."""
import argparse, difflib, importlib.util, os, re, shutil, socket, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
_spec = importlib.util.spec_from_file_location("sched_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "sched-check.py"))
sched = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(sched)
threading.stack_size(1 << 20)
RECORDS, PROGRAMS = os.path.abspath("tests/vec/records"), "tests/vec/fork"
CHILD = "pa68 vec: this process is the child of a fork: it has computed with the host alone; the devices are its parent's, and so is their report"
ALONE = "pa68: error F-implementation: the child of a fork needs a thread of the process that made it"
NOROW = "pa68: error F-resource-exhaustion: this row lies in a device's memory, which the child of a fork does not have: copy it before the fork into a row that is no VEC row, or run the program with PA68_VEC=none"
# through C every row lies in the heap, and so does a short one
SHARED = {"shared", "shared, verify", "cuda, verify", "on the device from the beginning", "two devices", "cuda", "both libraries"}   # (of `lists': there VEC rows, and what is made of them, lie in shared memory; the others compute by copies)
FORKS = r'''
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>
typedef struct { const double *a; int64_t n, step, said; } lent;
typedef struct { int64_t (*f)(int64_t); int64_t us, said; } later;
static pthread_t caller; static later call_it;
static void *calls(void *x) { later *l = x; usleep((useconds_t)l->us); l->said = l->f(1); return NULL; }
int64_t calls_later(int64_t (*f)(int64_t), int64_t us) { call_it = (later){ f, us, 0 }; return pthread_create(&caller, NULL, calls, &call_it); }
void rests(int64_t us) { usleep((useconds_t)us); }
int64_t held(void) { char l[200]; long k = -1; FILE *f = fopen("/proc/self/status", "r"); while (f && fgets(l, sizeof l, f)) if (sscanf(l, "RssAnon: %ld", &k) == 1) break; if (f) fclose(f); return k; }
double sum_of(const double *a, int64_t n, int64_t step) { double s = 0; for (int64_t i = 0; i < n; i++) s += a[i * step]; return s; }   /* (step: in elements) */
int64_t called(void) { pthread_join(caller, NULL); return call_it.said; }
int64_t forks_here(const double *a, int64_t n, int64_t step) {
  int fd[2]; int64_t said = -1; if (pipe(fd)) return -2;
  pid_t p = fork();
  if (p == 0) { said = (int64_t)sum_of(a, n, step); if (write(fd[1], &said, 8) != 8) _exit(9); exit(0); }
  close(fd[1]); if (read(fd[0], &said, 8) != 8) said = -3;
  close(fd[0]); int st = 1; waitpid(p, &st, 0); return st == 0 ? said : -1000 - st;
}
static void *on_it(void *x) { lent *l = x; l->said = forks_here(l->a, l->n, l->step); return NULL; }
int64_t forks_on_a_thread(const double *a, int64_t n, int64_t step) { lent l = { a, n, step, 0 }; pthread_t t; if (pthread_create(&t, NULL, on_it, &l)) return -4; pthread_join(t, NULL); return l.said; }
'''
failures, lock, runs = [], threading.Lock(), [0]
def fail(what):
    with lock: failures.append(what)

class Bench:
    def __init__(self, s0, scratch, fake):
        self.s0, self.scratch, self.fake, self.exes, self.wants, self.n = s0, scratch, fake, {}, {}, 0; c = os.path.join(scratch, "forks.c"); open(c, "w").write(FORKS)
        p = subprocess.run((os.environ.get("CC") or "cc").split() + ["-O1", "-shared", "-fPIC", c, "-o", os.path.join(scratch, "libpa68forks.so")], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        if p.returncode != 0: sys.exit("fork-check: the C library does not compile: %s" % p.stderr[-300:])
        # the stand-ins' facts, measured once: a word that is meant for the program's kernels does not meet the verification
        self.facts = os.path.join(scratch, "facts"); os.mkdir(self.facts); self.kept = {"XDG_CACHE_HOME": self.facts, "PA68_VEC_CACHE": None}; self.keep = False   # (keep: for every run)
    def facts_kept(self, libraries=("cuda", "opencl")):
        for l in libraries: self.run("ends", "native", l, "0\n", self.kept)
    def once(self, table, key, make):   # a thing of many runs made by the first
        with lock:
            first = key not in table
            if first: table[key] = [threading.Event(), None]
            e = table[key]
        if first:
            try: e[1] = make()
            finally: e[0].set()
        e[0].wait(); return e[1]
    def exe(self, name, path):
        def make():
            out = os.path.join(self.scratch, "%s.%s" % (name, path))
            text = os.path.join(PROGRAMS, name + ".a68"); gnu = [] if "NEST PA68" in open(text).read() else ["--gnu", "--standard", "rt/prelude/ga68compat.a68"]   # (a hole of the runtime's own: no digits in the bold words of the other dialect)
            p = run_limited([os.path.join(self.s0, "pa68nc" if path == "native" else "pa68cc"), "-L", self.scratch, "--standard", "rt/prelude/standard.a68", *gnu, "--vec=sim:/dev/null", text, "-o", out], 600)
            if p.returncode != 0: fail("%s (%s) does not compile: %s" % (name, path, p.stderr[-300:])); return None
            return out
        return self.once(self.exes, (name, path), make)
    def record(self, name, **keys):
        head, tail = open(os.path.join(RECORDS, name + ".rec")).read().split("[device]\n", 1)
        with lock: self.n += 1; path = os.path.join(self.scratch, "%s.%d.rec" % (name, self.n))
        open(path, "w").write(head + "[device]\n" + "".join("%s = %s\n" % (k.replace("_", ".", 1), v) for k, v in keys.items()) + tail); return path
    def run(self, name, path, devices, way="", env=None, tune="offload=always", limit=60, files=0):
        exe = path != "session" and self.exe(name, path); d, e = self.surroundings(devices, env, tune)
        if path == "session": return run_limited([os.path.join(self.s0, "pa68i"), "--native", "--vec=sim:/dev/null", "-L", self.scratch], limit, env=e, input=open(os.path.join(PROGRAMS, name + ".in")).read(), cwd=d)
        p = run_limited((["sh", "-c", "ulimit -n %d; exec \"$0\"" % files] if files else []) + [exe], limit, env=e, input=way, cwd=d) if exe else None
        if p: p.dir = d
        if p and os.path.exists(os.path.join(d, "strict")): fail("%s (%s) %s: %s" % (name, path, devices, open(os.path.join(d, "strict")).read()[:300]))
        return p
    def surroundings(self, devices, env, tune):   # a directory of the run's own, and its environment
        with lock: self.n += 1; d = os.path.join(self.scratch, "r%d" % self.n); runs[0] += 1
        os.mkdir(d); e = {k: v for k, v in os.environ.items() if not k.startswith(("PA68_VEC", "PA68_GC", "PA68_FAKE", "PA68_WORKERS"))}
        e.update({"PA68_VEC": devices, "PA68_VEC_CACHE": "off", "PA68_DEVICES": os.path.join(self.s0, "pa68devices"), "PA68_VEC_MEMORY": "64M", "TMPDIR": d, "STRICT_LOG": os.path.join(d, "strict"),
                  "PA68_VEC_TUNE": tune if "attach=" in tune else "attach=wait," + tune, "LD_LIBRARY_PATH": self.fake + ":" + self.scratch, "PA68_WORKERS": "4", "PA68_MEASURE_NS": "1"})
        e.update(self.kept if self.keep else {}); e.update(env or {}); return d, {k: v for k, v in e.items() if v is not None}
    def want(self, name, path, way, workers):   # the same program without a device
        return self.once(self.wants, (name, path, way, workers), lambda: self.run(name, path, "none", way, {"PA68_WORKERS": workers}))
def messages(err): return [re.sub(r"\S*/", "", l) for l in err.split("\n") if l and not l.startswith(("pa68 vec:", "pa68: vector kernels", "pa68devices: other programs kept "))]
def same(where, p, want):
    if p is None or want is None: return False
    bad = []
    if p.returncode != want.returncode: bad.append("status %s, not %s: %s" % (p.returncode, want.returncode, p.stderr[-300:]))
    if p.stdout != want.stdout: bad.append("its output is another: %r" % "\n".join(list(difflib.unified_diff(want.stdout.split("\n"), p.stdout.split("\n"), lineterm="", n=0))[:8]))
    if messages(p.stderr) != messages(want.stderr): bad.append("its messages are others: %r, not %r" % (messages(p.stderr)[:4], messages(want.stderr)[:4]))
    for b in bad: fail("%s: %s" % (where, b))
    return not bad

def lists(b):
    s = lambda r, **k: "sim:" + (b.record(r, **k) if k else os.path.join(RECORDS, r + ".rec"))
    return [("shared", s("body")), ("shared, verify", s("body") + ",verify"), ("cuda, verify", "cuda,verify"), ("on the device from the beginning", s("body", sim_resident="device")), ("copies", s("body_oclc_copies")), ("two devices", s("body_two")), ("cuda", "cuda"), ("cuda by copies", "cuda:copies"), ("opencl", "opencl"), ("both libraries", "cuda,opencl")]
def ends_jobs(b, items=None):
    def one(how, l, way, path, w):
        where = "ends: way %s (%s), %s, %s workers" % (way, path, how, w); p = b.run("ends", path, l, way + "\n", {"PA68_WORKERS": w, "PA68_VEC_VERBOSE": "1"}, "offload=always" + (",fork_held=yes" if w == "4" else ""))
        if not same(where, p, b.want("ends", path, way + "\n", w)): return
        n = p.stderr.split("\n").count(CHILD); lines = [x for x in p.stderr.split("\n") if x.startswith("pa68 vec: verify:")]
        if len(lines) != ("verify" in l) or lines and not lines[0].endswith(" compared, 0 different"): fail("%s: the word's lines: %r" % (where, lines))   # (V11)
        if n != (2 if way == "6" else 0 if way == "0" else 1): fail("%s: the child says %d times that it has no device" % (where, n))
    return [lambda j=(how, l, way, path, w): one(*j) for how, l in items or lists(b) for way in "123456" for path in ("native", "c") for w in ("1", "4")]
def gone(where, p, want, shared):   # the child ended where it touched a row in shared memory, and the parent is right; or, where there is none, all is as without a device
    if p is None or want is None: return
    if not shared: same(where, p, want); return
    lines = [x if not x.startswith("the child has ended") else "the child has ended with %d" % (71 * 256) for x in want.stdout.split("\n") if not re.match("the child has -?[0-9.]", x)]
    if p.returncode != 0 or p.stdout.split("\n") != lines or p.stderr.split("\n").count(NOROW) != 1: fail("%s: status %s, %r, %s" % (where, p.returncode, p.stdout, p.stderr[-300:]))
def lay(p, n, way, tune):
    """whether the row that the child of `rows` touches lay in shared memory; None: not known.  Where a row lies is the layer's choice, by its length and by the times that it has measured: its log and its report tell"""
    if way == "4": k = re.search(r"results made in shared memory (\d+)", p.stderr); return bool(k) and int(k[1]) > 0
    if "plan=driver" in tune: return True   # (no choice, and no log: every row that is long enough)
    units = re.findall(r"^pa68 sched: unit u=\d+ base=\S+ bytes=%d site=(\S+) kind=(\w+) " % (8 * int(n)), open(os.path.join(p.dir, "log"), errors="replace").read(), re.M)
    if way in "38": k = sum(kind == "value" for _, kind in units); return None if k == 1 else k > 1   # (b's, and that of the product that the parent makes behind the fork)
    return any(kind == "name" and site != "0" for site, kind in units)
def rows_jobs(b, items=None):
    made = []
    def one(how, l, path, w, way, n="100000", env=None, tune="offload=always"):
        where = "rows: way %s, %s elements (%s), %s, %s workers%s, %s" % (way, n, path, how, w, ", %s" % env if env else "", tune); text = "%s %s\n" % (n, way); p = b.run("rows", path, l, text, dict(env or {}, PA68_WORKERS=w, PA68_VEC_VERBOSE="2", PA68_VEC_LOG="log"), tune + ",min_shared=65536", 120)
        shared = (how in SHARED or bool(items) and ":copies" not in l and not l.startswith("opencl")) and path == "native" and way not in "29"
        if shared and p:
            shared = lay(p, n, way, tune); made.append(bool(shared))
            if shared is None: shared = NOROW in p.stderr
        gone(where, p, b.want("rows", path, text, w), shared)
    S = {"PA68_GC": "stress,poison"}; ways = "123456789"; ls = items or lists(b)
    jobs = [(how, l, "native", "4", way) for how, l in ls for way in ways] + [(how, l, "native", "1", way) for how, l in ls for way in "179"] + [(how, l, "c", "4", way) for how, l in ls for way in "149"]
    jobs += [(how, l, "native", "4", way, "1000000") for how, l in ls for way in "13489"]   # (a block that is mapped by itself: b is not in the first place)
    jobs += [(how, l, "native", w, way, "20000", S) for how, l in ls for w in ("1", "4") for way in "149"]
    if not items: jobs += [(how, l, "native", "4", way, "100000", None, t) for how, l in ls for way in "1349" for t in ("offload=model,margin=1e-9", "offload=always,plan=driver")]
    def judged():
        if 4 * sum(made) < 3 * len(made): fail("rows: only %d of %d rows that the child touches lay in shared memory" % (sum(made), len(made)))
    return [lambda j=j: one(*j) for j in jobs], judged
def many_jobs(b):
    def one(how, l): same("many forks: %s" % how, b.run("many", "native", l, "", files=40), b.want("many", "native", "", "4"))
    def given(how, l): same("shared memory given back: %s" % how, b.run("given", "native", l, "", tune="offload=always"), b.want("given", "native", "", "4"))
    # (a driver's stand-in says so where it is called in a child)
    def dead(how, l, w, env):
        where = "rows that nobody holds: %s, %s workers%s" % (how, w, ", %s" % env if env else ""); p = b.run("dead", "native", l, "", dict(env, PA68_WORKERS=w), "offload=always")
        if same(where, p, b.want("dead", "native", "", w)) and "STRICT" in p.stderr: fail("%s: %s" % (where, [x for x in p.stderr.split("\n") if "STRICT" in x][:3]))
    jobs = [(how, l, w, env) for how, l in lists(b) for w in ("1", "4") for env in ({}, {"PA68_GC": "poison"}, {"PA68_GC": "stress,poison"})]
    return [lambda j=j: one(*j) for j in lists(b)] + [lambda j=j: given(*j) for j in lists(b)[:6]] + [lambda j=j: dead(*j) for j in jobs]
def queued_jobs(b):
    b.facts_kept()
    def one(how, l, w, fake=None, tune="offload=always"):
        where = "queued: %s, %s workers" % (how, w); p = b.run("queued", "native", l, "", dict(dict(b.kept, PA68_FAKE_DRIVER=fake) if fake else {}, PA68_WORKERS=w, PA68_VEC_VERBOSE="1"), tune)
        if not same(where, p, b.want("queued", "native", "", w)): return
        done = "did not end" if "limit" in tune else r"^pa68 vec: bodies \d+:.* [1-9]\d* done on a device;"   # (that the launch was made, and hung where it was to hang)
        if not re.search(done, p.stderr, re.M): fail("%s: no launch as it was meant: %s" % (where, [x for x in p.stderr.split("\n") if "bodies" in x or "set aside" in x][:4]))
    late = "offload=always,launch_limit=1"
    jobs = [("a launch of 0.4 s", "sim:" + b.record(r, sim_busy="0.4"), w) for r in ("body", "body_oclc_copies", "body_two") for w in ("1", "4", "128")]
    jobs += [("a launch that never ends", "sim:" + b.record("body", sim_late=k), w, None, late) for k in (1, 2) for w in ("1", "4")]
    jobs += [("%s, %s" % (l, f), l, w, f, late if "late" in f else "offload=always") for l, fs in (("cuda", ("slow:1", "slow:2", "late:1", "late:2")), ("cuda:copies", ("slow:1", "late:1")), ("opencl", ("late:1", "late:2"))) for f in fs for w in ("1", "4")]
    return [lambda j=j: one(*j) for j in jobs]
def parent_jobs(b):
    b.facts_kept()
    clock = re.compile(r"\d+(?:\.\d+)?(?:e[-+]?\d+)? (?:ms|s|us)\b|0x[0-9a-f]+|(?<=late )\d+(?=; managed)")   # (what a clock says; a launch looked at before its end counts there as late)
    def report(p): return [clock.sub("#", l) for l in p.stderr.split("\n") if l.startswith("pa68 vec:") and l != CHILD]
    def one(how, l, w):
        # (a stand-in's facts measured once: on a busy machine two measurements may differ by enough for another decision)
        a, z = (b.run("ends", "native", l, way + "\n", dict({"PA68_WORKERS": w, "PA68_VEC_VERBOSE": "1"}, **({} if "sim:" in l else b.kept))) for way in "01")
        if a is None or z is None: return
        x, y = report(a), report(z)
        if len(x) < 8 or x != y: fail("parent: %s, %s workers: its report (%d lines) is not that of the run without a fork: %r" % (how, w, len(x), [d[:200] for d in difflib.unified_diff(x, y, lineterm="", n=0) if not d.startswith(("---", "+++", "@@"))][:6]))
    def whole(how, l):   # the standard error is a socket that keeps every write apart
        exe = b.exe("ends", "native"); d, e = b.surroundings(l, {"PA68_VEC_VERBOSE": "1"}, "offload=always"); here, there = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM); got = []
        if not exe: return
        def read():
            while True:
                x = here.recv(1 << 16)
                if x == b"end of the run": return
                got.append(x)
        r = threading.Thread(target=read); r.start()
        try: subprocess.run([exe], input=b"1\n", stdout=subprocess.DEVNULL, stderr=there, env=e, cwd=d, timeout=60)
        except subprocess.TimeoutExpired: fail("lines: %s: the run has not ended" % how)
        there.send(b"end of the run"); r.join(); cut = [x for x in got if not x.endswith(b"\n") or x.count(b"\n") != 1]
        if len(got) < 8 or cut: fail("lines: %s: of %d writes %d are no whole line: %r" % (how, len(got), len(cut), cut[:3]))
    def log(name, way, l):
        with lock: b.n += 1; path = os.path.join(b.scratch, "log%d" % b.n)
        p = b.run(name, "native", l, way, {"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": path}); where = "log: %s, input %r, %s" % (name, way, os.path.basename(l))
        if p is None: return
        lines = open(path, errors="replace").read().split("\n"); ends = [x for x in lines if "log-end" in x]
        if len(ends) != 1 or [x for x in lines if x][-1:] != ends: fail("%s: %d ends in the log" % (where, len(ends)))
        try: sched.check_lines(lines)
        except sched.Fail as e: fail("%s: sched-check: %s" % (where, e))
    r = os.path.join(RECORDS, "body.rec"); logs = [("ends", "%d\n" % k, "sim:" + r) for k in range(1, 7)] + [("rows", "100000 9\n", "sim:" + r), ("rows", "100000 1\n", "sim:" + r), ("rows", "100000 4\n", "cuda"), ("queued", "", "sim:" + b.record("body", sim_busy="0.3"))]
    return [lambda j=(how, l, w): one(*j) for how, l in lists(b) for w in ("1", "4")] + [lambda j=j: log(*j) for j in logs] + [lambda j=j: whole(*j) for j in lists(b)[:4]]
def library_jobs(b):
    def one(how, l, path, w):
        where = "library (%s), %s, %s workers" % (path, how, w); p, want = b.run("library", path, l, "", {"PA68_WORKERS": w}, "offload=always,min_shared=65536"), b.want("library", path, "", w)
        if how not in SHARED or path != "native" or p is None or want is None: same(where, p, want); return
        x = want.stdout.split(" "); x[5] = str(-1000 - 71 * 256)   # (the sixth is the row that was lent by its name)
        if p.returncode != 0 or p.stdout != " ".join(x) or p.stderr.split("\n").count(NOROW) != 1: fail("%s: status %s, %r, not %r, %s" % (where, p.returncode, p.stdout, " ".join(x), p.stderr[-300:]))
    return [lambda j=(how, l, path, w): one(*j) for how, l in lists(b) for path in ("native", "c") for w in ("1", "4")]
def loops_done(err): return sum(int(k) for l in err.split("\n") if re.match(r"pa68 vec: bodies \d", l) for k in re.findall(r"(\d+) done ", l))   # (by the parent's report: whole, or but for marked iterations)
def callback_jobs(b):
    went = []; b.facts_kept()   # (a run's time is the fork's: the verification of a stand-in compiles its loops)
    def one(how, l, us, w, tune, rest="20000", kind="1"):
        where = "callback: %s, loops of kind %s, after %s us, a rest of %s, %s workers, %s" % (how, kind, us, rest, w, tune); p = b.run("callback", "native", l, "%s %s %s\n" % (us, rest, kind), dict(b.kept, PA68_WORKERS=w, PA68_VEC_VERBOSE="1", **({"PA68_CHUNK_NS": "1"} if kind == "2" else {})), tune + ",fork_held=yes", limit=20)
        if p is None: return
        end = "the parent: 0 loops wrong, the child has ended with %d, called"; lone, lost = ALONE in p.stderr, NOROW in p.stderr
        if p.returncode != 0 or not (p.stdout.split("\n") == ["the child: 0 loops wrong", end % 0, ""] or p.stdout == end % (70 * 256) + "\n" and lone or p.stdout == end % (71 * 256) + "\n" and lost): fail("%s: status %s, %r, %s" % (where, p.returncode, p.stdout, p.stderr[-300:]))
        elif not lone: went.append(where)   # (it came out of the loop's join)
        lines = [x for x in p.stderr.split("\n") if x.startswith("pa68 vec: verify:")]
        if len(lines) != ("verify" in l) or lines and not lines[0].endswith(" compared, 0 different"): fail("%s: the word's lines: %r" % (where, lines))   # (V11: the parent's alone)
        if not tune.endswith("margin=1e9") and loops_done(p.stderr) < 2: fail("%s: no loop but the first was a device's" % where)
    jobs = [(how, l, us, w, t) for how, l in lists(b) for w, times in (("1", ("2000",)), ("4", ("1000", "5000", "14000"))) for us in times for t in ("offload=always,loops=divided", "offload=model,margin=1e-9", "offload=model,margin=1e9")]
    within = [(how, l, us, "4", "offload=always", "0", "2") for how, l in lists(b) for us in ("1000", "5000")]   # (the host's iterations of a loop are under way)
    def judged():
        if len(went) < len(jobs) // 4: fail("callback: only %d children of %d went on in their loop" % (len(went), len(jobs)))
    return [lambda j=j: one(*j) for j in jobs + within], judged
def session_jobs(b):
    def one(how, l, margin):
        where = "session: %s, margin %s" % (how, margin); p = b.run("session", "session", l, env={"PA68_VEC_VERBOSE": "1"}, tune="offload=model,margin=%s,fork_held=yes" % margin); done = loops_done(p.stderr)
        if margin == "1e-9" and done < 2: fail("%s: no loop but the first was a device's: %d" % (where, done))
        if p.returncode != 0 or "\nthe child has ended with 0\n" not in p.stdout or "error F-bounds" not in p.stdout + p.stderr: fail("%s: status %s, %r, %s" % (where, p.returncode, p.stdout[-300:], p.stderr[-300:]))
    return [lambda j=(how, l, m): one(*j) for how, l in lists(b)[:4] for m in ("1e9", "1e-9")]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--fake"); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default=""); ap.add_argument("--device"); ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    if a.real == bool(a.fake) or a.real and not a.device: sys.exit("fork-check: --fake DIR:DIR, or --real --device LIST")
    fake = os.environ.get("LD_LIBRARY_PATH", "") if a.real else ":".join(os.path.abspath(d) for d in a.fake.split(":"))
    for f in ("libOpenCL.so.1", "libcuda.so.1"):
        if not a.real and not any(os.path.exists(os.path.join(d, f)) for d in fake.split(":")): sys.exit("fork-check: no stand-in %s in %s" % (f, fake))
    scratch = tempfile.mkdtemp(prefix="fork-check.", dir=os.environ.get("TMPDIR")); b = Bench(os.path.abspath(a.build), scratch, fake); counts = []
    items = [(x, x) for x in a.device.split(",")] if a.device else None
    parts = (("ends", lambda b: ends_jobs(b, items)), ("rows", lambda b: rows_jobs(b, items))) + (() if items else (("queued", queued_jobs), ("many", many_jobs), ("parent", parent_jobs), ("library", library_jobs), ("callback", callback_jobs), ("session", session_jobs)))
    if a.only and a.only not in [n for n, _ in parts]: ap.error("no part %s" % a.only)
    try:
        if items: b.keep = True; b.facts_kept(sorted({x.split(":")[0] for x, _ in items}))
        for name, make in parts:
            if a.only and a.only != name: continue
            jobs = make(b); jobs, behind = jobs if isinstance(jobs, tuple) else (jobs, None)
            with ThreadPoolExecutor(max_workers=a.jobs) as pool:
                for f in [pool.submit(lambda j=j: len(failures) < 12 and j()) for j in jobs]: f.result()   # (what stands still costs its time limit: a dozen say enough)
            if behind: behind()
            counts.append("%s %d" % (name, len(jobs)))
    finally: shutil.rmtree(scratch, ignore_errors=True)
    if failures: print("\n".join(failures)); print("fork: %d failures" % len(failures)); return 1
    print("fork: %s: %d runs; every child ended, with the host alone, and with a message where it touched a row that it has not; no parent noticed" % (", ".join(counts), runs[0])); return 0
if __name__ == "__main__": sys.exit(main())
