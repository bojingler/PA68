#!/usr/bin/env python3
"""sessionwait-check.py --session "BIN --native ..." [--workers N]: the compiled session's wait for its next input is a
wait of the pool's, and so is its compilation of an input.

The pool asks for collections while idle workers run futures.  With the session's main thread counted as at work during
its read or its compilation, every collection waits for it and stops every worker meanwhile.  No output shows that.  The
answers' times do, but they move with everything else the machine does; so this check asks the system for the processor
time that each thread of the session has had (/proc/PID/task/TID/schedstat) and compares the threads of the one session.

  waiting    an input starts a future of a second or so, which an idle worker runs; the session is given nothing until no
             thread of it has anything to do.  Then an input awaits the future.  Bounded is the part of the workers'
             whole time that they had before that input (SHARE): with the main thread counted as at work the future
             makes no progress, and has its whole time after the input
  compiling  an input starts such a future and six inputs follow that print a word each, then one that awaits the future.
             Bounded is the part of the workers' whole time that they had when the sixth word was there (SHARE): the
             future is over long before
  litter     an input leaves two futures behind that never end and that nothing reaches, while a future that the session
             keeps runs on (the pool asks for collections all the time), and eight inputs follow.  Bounded is the time of
             all workers together over that of the busiest, which runs the future that is kept (RUNNING): the two are
             stopped at the next collection.  When each collection counted the compilation it waited for as its own time,
             the watcher's next request was seconds away, and the two ran through all the compilations

The threads of one session share what the machine gives, so a figure stays where it is beside other work.  It is the
median of two rounds; where one of them is beyond the bound five more are made and judged with them (tests/tools/timed.py).
Usage: sessionwait-check.py --session "BUILD/stage0/pa68i --native --standard rt/prelude/standard.a68" [--show]"""
import argparse, concurrent.futures, os, shutil, signal, subprocess, sys, tempfile, threading, time
import limited, timed

SHARE = 0.6        # (measured: 1.0; with the main thread counted as at work 0.0 to 0.1)
RUNNING = 1.7      # (measured: 1.0 to 1.1; with the two futures left to run 2.1 to 2.9)
QUIET = 0.5        # seconds in which no thread of the session ran or was ready to
SPIN = "PURE PROC spin = (INT n) INT: BEGIN INT s := 0; FOR i TO n DO s +:= i MOD 3 OD; s END"
FOREVER = "PURE PROC forever = (INT k) INT: BEGIN INT s := k; WHILE s >= 0 DO s := (s + 1) MOD 1000 OD; s END"
LITTER = "PROC litter = (INT k) INT: BEGIN FUT INT a = ASYNC (forever (k)); FUT INT b = ASYNC (forever (k + 1)); k END"
START = "FUT INT f = ASYNC (spin (1200000000))"
AWAIT = 'print (("value ", whole (AWAIT f, 0), new_line))'

class Gone (Exception): pass

class Session:
    """a session under observation: inputs are given, answers awaited, and its threads' times read; it has a TMPDIR of its own, because
    the signal that ends it leaves the directory of its objects behind"""
    def __init__(self, command, workers):
        self.tmp = tempfile.mkdtemp(prefix="sessionwait.")
        self.proc = limited.watched(subprocess.Popen(["bash", "-c", 'ulimit -s 8388608; exec "$@"', "x"] + command.split(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                     stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True, env=dict(os.environ, PA68_WORKERS=workers, TMPDIR=self.tmp)))
        self.lines = []; self.new = threading.Condition()
        def read():
            for l in self.proc.stdout:
                with self.new: self.lines.append(l); self.new.notify_all()
            with self.new: self.lines.append(None); self.new.notify_all()   # (the session has ended)
        threading.Thread(target=read, daemon=True).start()
    def give(self, *inputs):
        try: self.proc.stdin.write("".join(t + "\n" for t in inputs)); self.proc.stdin.flush()
        except OSError: raise Gone("the session took no input")
    def answer(self, word, limit=120):
        until = time.monotonic() + limit; at = 0
        with self.new:
            while True:
                for l in self.lines[at:]:
                    if l is None: raise Gone("the session ended before %r was there" % word)
                    if word in l: return
                at = len(self.lines)
                if not self.new.wait(until - time.monotonic()) and time.monotonic() >= until: raise Gone("no answer %r in %d s" % (word, limit))
    def threads(self):
        """the processor time of every thread in seconds, the main thread's under 0, and whether one of them runs or is ready to"""
        at = "/proc/%d/task" % self.proc.pid; had = {}; busy = False
        for t in os.listdir(at):
            try:
                with open("%s/%s/schedstat" % (at, t)) as f: had[0 if int(t) == self.proc.pid else int(t)] = int(f.read().split()[0]) / 1e9
                with open("%s/%s/stat" % (at, t)) as f: busy |= f.read().rsplit(")", 1)[1].split()[0] == "R"
            except OSError: pass   # (a thread that has ended)
        return had, busy
    def workers(self): return {t: s for t, s in self.threads()[0].items() if t != 0}
    def quiet(self, limit=60):
        """waits until no thread has had a processor, or stood ready for one, for QUIET seconds (the pool's watcher looks now and then: a hundredth of the time)"""
        until = time.monotonic() + limit; since = time.monotonic(); before = sum(self.threads()[0].values())
        while time.monotonic() - since < QUIET:
            if time.monotonic() > until: return False
            time.sleep(0.02); had, busy = self.threads(); now = sum(had.values())
            if busy or now - before > 0.01 * QUIET: since = time.monotonic(); before = now
        return True
    def end(self):
        try: os.killpg(self.proc.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        self.proc.wait(); shutil.rmtree(self.tmp, ignore_errors=True)

def waiting(s):
    s.give(SPIN, 'print (("ready", new_line))'); s.answer("ready"); none = sum(s.workers().values())
    s.give(START); time.sleep(0.05)
    if not s.quiet(): raise Gone("the session's threads are at work a minute after its input")
    before = sum(s.workers().values()) - none
    s.give(AWAIT); s.answer("value 1200000000"); return before / max(sum(s.workers().values()) - none, 1e-9)

def compiling(s):
    s.give(SPIN, 'print (("ready", new_line))'); s.answer("ready"); none = sum(s.workers().values())
    s.give(START, *['print (("word%d", new_line))' % k for k in range(1, 7)]); s.answer("word6"); before = sum(s.workers().values()) - none
    s.give(AWAIT); s.answer("value 1200000000"); return before / max(sum(s.workers().values()) - none, 1e-9)

def litter(s):
    s.give(FOREVER, LITTER, "FUT INT keep = ASYNC (forever (7))", *["INT b%d = %d" % (k, k) for k in range(1, 5)], 'print (("kept", new_line))'); s.answer("kept")
    before = s.workers(); s.give("litter (1)", *["INT a%d = %d" % (k, k) for k in range(1, 9)], 'print (("done", new_line))'); s.answer("done")
    had = [t - before.get(w, 0) for w, t in s.workers().items()]; return sum(had) / max(max(had, default=0), 1e-9)

CASES = (("waiting", waiting, lambda f: f < SHARE, "the workers had %.2f of the time of a future of an earlier input while the session waited for its next one (at least " + "%.1f)" % SHARE),
         ("compiling", compiling, lambda f: f < SHARE, "the workers had %.2f of the time of a future of an earlier input while the session compiled the next six (at least " + "%.1f)" % SHARE),
         ("litter", litter, lambda f: f > RUNNING, "with one future kept and two left behind, all workers together had %.2f times the time of the busiest (at most " + "%.1f)" % RUNNING))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--session", required=True); ap.add_argument("--workers", default="4"); ap.add_argument("--show", action="store_true")
    ap.add_argument("--only", default=""); a = ap.parse_args()
    def judge(name, case, beyond, text):
        def one(k):
            s = Session(a.session, a.workers)
            try: return case(s)
            finally: s.end()
        try: got, _ = timed.judged(one, lambda g: beyond(timed.quantile(g, 0.5)), 2, 5)
        except Gone as e: return "SESSIONWAIT FAIL %s: %s" % (name, e)
        line = text % timed.quantile(got, 0.5); figures = "  %s: %s\n" % (name, " ".join("%.3f" % x for x in got)) if a.show else ""
        if not beyond(timed.quantile(got, 0.5)): return figures + "sessionwait: " + line
        return figures + "SESSIONWAIT FAIL %s, the median of %d rounds" % (line, len(got))
    cases = [c for c in CASES if not a.only or a.only == c[0]]; bad = 0
    with concurrent.futures.ThreadPoolExecutor(len(cases)) as pool:   # (side by side: a session's threads are compared with one another)
        for said in pool.map(lambda c: judge(*c), cases): print(said); bad += "SESSIONWAIT FAIL" in said
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
