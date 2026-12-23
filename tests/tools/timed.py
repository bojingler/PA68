#!/usr/bin/env python3
"""timed.py: the rule for a figure that only a clock can give, for the check tools that have one.

Where the cost of a thing is a number of instructions, page faults or bytes, a tool counts it (tests/tools/steps.py and
others), and what runs beside the check does not matter.  What is left for the clock (threads that must run at once, the
time a system call takes) is judged so:

  - a figure is a ratio formed within a round, of runs one after the other, so that a machine that is slower for a while
    is slower on both sides; the bound holds for a quantile over all rounds;
  - a check that is quick in the usual case makes few rounds and is done where every one of them, and all together, are
    within the bound.  Otherwise it makes all its further rounds, and the figure of all of them, the first ones too,
    is the verdict: the check is made longer once, never repeated until it passes.  A slowing that four rounds in five
    show passes less than one time in ten;
  - a figure that still misses is a failure of the code unless something other than the figure says that the machine
    gave the check no processors: the system's own account (/proc/PID/task/TID/schedstat) of the time in which the
    threads of the measured programs stood ready and had no processor, against the time in which they ran.  Then the
    tool says NOT HAD (steps.not_had), which is neither.  What else runs on the machine is no excuse by itself: with
    a processor for every thread of its own a check fails beside any load."""
import os, statistics, subprocess, sys, threading, time
# no memory watch: the one program started here is the self-test's, which counts for a second (limited.py)
threading.stack_size(16 << 20)

WAITED = 0.10        # the part of the measured threads' time in which they stood ready and had no processor

def quantile(values, at):
    """the median for 0.5; else the value below which the part `at` of the values lies"""
    v = sorted(values)
    return statistics.median(v) if at == 0.5 else v[int(at * len(v))]

def account(pid, tid=None):
    """the seconds in which a thread ran and in which it stood ready without a processor; none where it is gone"""
    try:
        with open("/proc/%d/schedstat" % pid if tid is None else "/proc/%d/task/%d/schedstat" % (pid, tid)) as f: ran, waited = f.read().split()[:2]
        return int(ran) / 1e9, int(waited) / 1e9
    except (OSError, ValueError): return None

class Threads:
    """the account of the threads of the programs that are run with run_limited (..., started=THREADS.started): read again and again
    while a program runs, the last reading of every thread kept"""
    def __init__(self): self.ran = self.waited = 0.0; self.lock = threading.Lock()
    def add(self, ran, waited):
        with self.lock: self.ran += ran; self.waited += waited
    def started(self, proc):
        def look():
            last = {}
            while proc.returncode is None:
                try: tids = [int(t) for t in os.listdir("/proc/%d/task" % proc.pid)]
                except OSError: break
                for t in tids:
                    got = account(proc.pid, t)
                    if got: last[t] = got
                time.sleep(0.02)
            for ran, waited in last.values(): self.add(ran, waited)
        threading.Thread(target=look, daemon=True).start()
    def part(self): return self.waited / max(self.ran + self.waited, 1e-9)

class State:
    disturbed = False; why = ""

def judged(one, missed, rounds, more, threads=None, seconds=120):
    """`one (k)` makes round k and yields its figures, `missed (list of rounds)` says whether the figures of these rounds
    together miss a bound; the further rounds end after `seconds`.  Yields the rounds and a State: disturbed where they
    miss and `threads`, the account of the programs measured, says that they had no processors"""
    state = State(); t0 = time.monotonic(); got = [one(k) for k in range(rounds)]
    if missed(got) or any(missed([g]) for g in got):
        while len(got) < rounds + more and time.monotonic() - t0 < seconds: got.append(one(len(got)))
    if threads and missed(got):
        time.sleep(0.05); part = threads.part()   # (the last reading is taken over a moment behind a program's end)
        if part > WAITED: state.disturbed = True; state.why = "the measured threads stood ready without a processor for %.0f %% of their time" % (100 * part)
    return got, state

def self_test():
    """the rule on figures that are made up, and the account on threads that share one processor"""
    bad = []
    def run(figures, bound=1.5, threads=None):
        it = iter(figures); got, state = judged(lambda k: next(it), lambda g: quantile(g, 0.5) > bound, 3, 4, threads); return got, quantile(got, 0.5) > bound, state.disturbed
    def expect(what, had, want):
        if had != want: bad.append("%s: %r, not %r" % (what, had, want))
    expect("a figure within its bound", run([1, 1, 1, 9, 9, 9, 9])[0:2], ([1, 1, 1], False))
    expect("two rounds of the first off, no other", run([2, 2, 1, 1, 1, 1, 1])[0:2], ([2, 2, 1, 1, 1, 1, 1], False))
    expect("a slowing that two of the first rounds do not show", run([1, 2, 1, 2, 2, 1, 2])[0:2], ([1, 2, 1, 2, 2, 1, 2], True))
    expect("a miss without an account", run([2] * 7)[2], False)
    spin = Threads()   # (four threads that count, on one processor: three quarters of their time they wait for it)
    p = subprocess.Popen([sys.executable, "-c", "import os, time\nos.sched_setaffinity(0, {min(os.sched_getaffinity(0))})\nfor _ in range(2): os.fork()\nt = time.time()\nwhile time.time() - t < 1: pass"], stdin=subprocess.DEVNULL)
    spin.started(p); p.wait(timeout=60); time.sleep(0.1)
    expect("threads that share a processor", spin.part() > 0.3, True); expect("their miss", run([2] * 7, threads=spin)[1:], (True, True))
    rest = Threads(); rest.add(1.0, 0.01); expect("a miss of threads that had their processors", run([2] * 7, threads=rest)[1:], (True, False))
    for what in bad: print("TIMED FAIL " + what)
    print("timed: the rule of the figures by the clock: %s" % ("%d wrong" % len(bad) if bad else "ok")); return 1 if bad else 0

if __name__ == "__main__": sys.exit(self_test() if sys.argv[1:] == ["--self-test"] else "usage: timed.py --self-test (a module of the checks that bound a time)")
