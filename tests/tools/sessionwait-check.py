#!/usr/bin/env python3
"""sessionwait-check.py --session "BIN --native ..." [--workers N]: the compiled session's wait for its next input is a
wait of the pool's (X158).  An input starts a future of a second or so that an idle worker runs; the session then waits
three and a half seconds for its next input, which awaits the future.  The pool asks for collections while idle workers run
futures; with the main thread counted as at work during its read, every collection waited for the next input and the
future made no progress meanwhile (it then took its whole time after that input).  The answer to the awaiting input
must come no later than half a second after the answer to an input that awaits nothing, given behind it.
A second case, the compilations: an input starts a future of a second or so, six inputs follow that print a word each,
then one that awaits the future and one that prints a word: the answer to the awaiting input must come no later than
half a second behind the time a plain input takes.  With the main thread counted as at work while the session compiled
an input, every collection asked for waited out the compilation and stopped every worker with it: the future made
little progress while the session compiled.  A third: an input leaves two futures behind that never end and that
nothing reaches, while a future that the session keeps runs on (the pool asks for collections all the time), and
eight inputs follow; the session is run once with that input and once without, and the processor time of the two runs
may differ by two seconds at most.  Each collection that waited out a compilation counted the compilation as its own
time, which put the watcher's next request seconds away: the two futures ran through all the compilations.
Usage: sessionwait-check.py --session "BUILD/stage0/pa68i --native --standard rt/prelude/standard.a68" """
import argparse, os, signal, subprocess, sys, threading, time
import limited
LAST_ARGS = None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--session", required=True); ap.add_argument("--workers", default="4")
    ap.add_argument("--attempts", type=int, default=3)
    a = ap.parse_args()
    global LAST_ARGS; LAST_ARGS = a
    env = dict(os.environ, PA68_WORKERS=a.workers)
    last = None
    for attempt in range(1, a.attempts + 1):
        proc = limited.watched(subprocess.Popen(["bash", "-c", 'ulimit -s 8388608; exec "$@"', "x"] + a.session.split(), stdin=subprocess.PIPE,
                                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True, env=env))
        lines = []
        def read():
            for l in proc.stdout: lines.append((time.monotonic(), l))
        reader = threading.Thread(target=read, daemon=True); reader.start()
        def give(text): proc.stdin.write(text + "\n"); proc.stdin.flush()
        def answer(word, since, limit=60):
            until = time.monotonic() + limit
            while time.monotonic() < until:
                for t, l in lines:
                    if word in l and t >= since: return t
                time.sleep(0.01)
            return None
        try:
            give("PURE PROC spin = (INT n) INT: BEGIN INT s := 0; FOR i TO n DO s +:= i MOD 3 OD; s END")
            give('print (("ready", new_line))')
            if answer("ready", time.monotonic() - 1) is None: last = "the session gave no answer"; continue
            give("FUT INT f = ASYNC (spin (1200000000))")   # (the session then waits for the next input: the future runs meanwhile)
            time.sleep(3.5)
            t1 = time.monotonic(); give('print (("value ", whole (AWAIT f, 0), new_line))'); v = answer("value 1200000000", t1)
            t2 = time.monotonic(); give('print (("plain", new_line))'); p = answer("plain", t2)
            proc.stdin.close(); proc.wait(timeout=60)
        finally:
            try: os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        if v is None or p is None: last = "an answer did not come (value %s, plain %s)" % (v, p); continue
        awaited, plain = v - t1, p - t2
        if awaited <= plain + 0.5:
            print("sessionwait: the awaiting input answered in %.2f s, an input that awaits nothing in %.2f s" % (awaited, plain)); return 0
        last = "the awaiting input took %.2f s, an input that awaits nothing %.2f s: the future did not run while the session waited" % (awaited, plain)
    print("SESSIONWAIT FAIL: " + last); return 1

def compile_case(a):
    env = dict(os.environ, PA68_WORKERS=a.workers)
    last = None
    for attempt in range(1, a.attempts + 1):
        proc = limited.watched(subprocess.Popen(["bash", "-c", 'ulimit -s 8388608; exec "$@"', "x"] + a.session.split(), stdin=subprocess.PIPE,
                                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True, env=env))
        lines = []
        def read():
            for l in proc.stdout: lines.append((time.monotonic(), l))
        reader = threading.Thread(target=read, daemon=True); reader.start()
        def answer(word, limit=120):
            until = time.monotonic() + limit
            while time.monotonic() < until:
                for t, l in lines:
                    if word in l: return t
                time.sleep(0.01)
            return None
        try:
            inputs = ["PURE PROC spin = (INT n) INT: BEGIN INT s := 0; FOR i TO n DO s +:= i MOD 3 OD; s END", 'print (("ready", new_line))']
            proc.stdin.write("".join(t + "\n" for t in inputs)); proc.stdin.flush()
            if answer("ready") is None: last = "the session gave no answer"; continue
            inputs = ["FUT INT f = ASYNC (spin (1200000000))"] + ['print (("word%d", new_line))' % k for k in range(1, 7)] + \
                     ['print (("value ", whole (AWAIT f, 0), new_line))', 'print (("plain", new_line))']
            proc.stdin.write("".join(t + "\n" for t in inputs)); proc.stdin.close()
            w, v, p = answer("word6"), answer("value 1200000000"), answer("plain")
            proc.wait(timeout=120)
        finally:
            try: os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        if w is None or v is None or p is None: last = "an answer did not come (word6 %s, value %s, plain %s)" % (w, v, p); continue
        awaited, plain = v - w, p - v
        if awaited <= plain + 0.5:
            print("sessionwait: behind six compilations the awaiting input answered in %.2f s, a plain one in %.2f s" % (awaited, plain)); return 0
        last = "behind six compilations the awaiting input took %.2f s, a plain one %.2f s: the future did not run while the session compiled" % (awaited, plain)
    print("SESSIONWAIT FAIL: " + last); return 1

LITTER = ["PURE PROC forever = (INT k) INT: BEGIN INT s := k; WHILE s >= 0 DO s := (s + 1) MOD 1000 OD; s END",
          "PROC litter = (INT k) INT: BEGIN FUT INT a = ASYNC (forever (k)); FUT INT b = ASYNC (forever (k + 1)); k END"]
def session_cpu(session, env, inputs):   # the processor time (user and system) of a session given these inputs, or None
    proc = limited.watched(subprocess.Popen(["bash", "-c", 'ulimit -s 8388608; exec "$@"', "x"] + session.split(), stdin=subprocess.PIPE,
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True, start_new_session=True, env=env))
    try:
        proc.stdin.write("".join(t + "\n" for t in inputs)); proc.stdin.close()
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            pid, status, use = os.wait4(proc.pid, os.WNOHANG)
            if pid == proc.pid: proc.returncode = 0; return use.ru_utime + use.ru_stime if os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0 else None
            time.sleep(0.05)
        return None
    finally:
        try: os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError: pass

def litter_case(a):
    env = dict(os.environ, PA68_WORKERS=a.workers)
    keep = ["FUT INT keep = ASYNC (forever (7))"] + ["INT b%d = %d" % (k, k) for k in range(1, 5)]
    rest = ["INT a%d = %d" % (k, k) for k in range(1, 9)] + ['print (("done", new_line))']
    last = None
    for attempt in range(1, a.attempts + 1):
        plain = session_cpu(a.session, env, LITTER + keep + ["1 + 1"] + rest)
        left = session_cpu(a.session, env, LITTER + keep + ["litter (1)"] + rest)
        if plain is None or left is None: last = "a session did not end well (%s, %s)" % (plain, left); continue
        if left <= plain + 2.0:
            print("sessionwait: two futures left behind cost the session %.2f s of processor time (%.2f s against %.2f s)" % (left - plain, left, plain)); return 0
        last = "two futures left behind cost the session %.2f s of processor time (%.2f s against %.2f s): they ran on while the session compiled" % (left - plain, left, plain)
    print("SESSIONWAIT FAIL: " + last); return 1

if __name__ == "__main__":
    st = main()
    sys.exit(st or compile_case(LAST_ARGS) or litter_case(LAST_ARGS))
