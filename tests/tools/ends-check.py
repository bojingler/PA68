#!/usr/bin/env python3
"""The end of a program while another thread writes out its lines.

What a program prints is written out by whichever thread first calls a C function, and that may be a worker with a
future nobody awaits.  The program may be at its end before that write is.  Every text here prints, computes for some
milliseconds without a call of C, and ends, while a future calls a C function all the time; tests/native/slowwrites.c
(--shim) makes the worker's write last, or cuts it in pieces.  Each runs natively, with the optimiser, through C and
on the interactive engine, with 4 and with 128 workers:

- ended: the ordinary end, into a pipe, into a file, and with a write in pieces, some of them interrupted: the text is
  there, once, and the status is 0; on a full device (/dev/full) the refusal is told, status 1;
- long: the same without the shim, more text than the pipe takes, and a slow reader;
- stopped: a jump to stop in a constituent of a parallel clause while another waits in a C function;
- exhausted: a recursion without an end behind the print: status 71 and the message;
- late: the C library's exit in a thread of its own, while the program goes on;
- both: the standard output is a named pipe opened for both, whose reader begins 4.5 seconds later;
- logger: a thread of the program itself reads the standard output and passes it on, to a reader that begins 5 seconds
  later;
- first: a worker's stack ends, or its data stack, while another worker writes, and the program comes to its last unit, a
  stop or a failure a little later: the end that comes first decides the status and the message;
- endless: a text printed again and again, a write for every line, while a thread of C's calls exit: the end comes behind
  the write that it finds, not when it is lucky (the writes that begin behind the call, in five runs together:
  about five, some hundreds without the rule);
- session: a compiled session whose last input prints beside such a future.

And what the waiting must not cost: talk, a line on the standard output and one on the standard error again and again
beside such a future, for which the program does not wait as an end does; small, a callback that prints on a small stack of C's.
A stack that ends inside the layer's part of a print loses the held lines (status 71): the frames of that part are read
from the layer's object and may not grow (FRAMES).
Usage: ends-check.py --build DIR --shim LIB [--jobs N]"""
import argparse, concurrent.futures, fcntl, os, re, select, subprocess, sys, tempfile, threading, time
from limited import run_limited

HEAD = """BEGIN
  PURE PROC (REAL) REAL c_sin = NEST PURE C "sin";
  PURE PROC turns = (INT n) REAL: BEGIN REAL y := 0.5; TO n DO y := c_sin (y + 1.0) OD; y END;
  PROC fib = (INT n) INT: (n < 2 | n | fib (n - 1) + fib (n - 2));
  FUT REAL never = ASYNC (turns (2000000000));
  INT begun = fib (30);
"""
ENDED = HEAD + """  print (("the last line", newline));
  (fib (30) /= begun | print ("not here"))
END
"""
FRAMES = {"pa68_sys_write": 296, "put": 328}        # bytes: what the prologue takes, the same at every processor level
LINK = 'PR link "slowwrites" PR\n'
LONG = LINK + HEAD.replace("REAL y := 0.5", 'PURE PROC (REAL) REAL ends_later = NEST PURE C "ends_later"; REAL y := ends_later (0.5)') + """  [1 : 40] CHAR piece; FOR i TO 40 DO piece[i] := "x" OD;
  STRING text := "";
  FOR i TO 1000 DO text +:= whole (i, -5) + piece + REPR 10 OD;
  print (text);
  TO 60 DO (fib (30) /= begun | print ("not here")) OD
END
"""
LONG_WANT = "".join("%5d%s\n" % (i, "x" * 40) for i in range(1, 1001))
STOPPED = HEAD + """  PROC (INT32) INT32 c_usleep = NEST BLOCKING C "usleep";
  PAR (VOID (c_usleep (SHORT 9000000)),
       BEGIN print (("the last line", newline)); (fib (30) = begun | GOTO stop) END);
  print (("not here", newline))
END
"""
EXHAUSTED = HEAD + """  PROC down = (INT n) INT: 1 + down (n + 1);
  print (("the last line", newline));
  print ((down (1), newline))
END
"""
LATE = LINK + HEAD + """  PROC (INT32, INT32) INT32 ends_exit_in = NEST C "ends_exit_in";
  VOID (ends_exit_in (SHORTEN 400, SHORTEN 3));
  print (("the last line", newline));
  DO (fib (30) /= begun | print ("not here")) OD
END
"""
LOGGER = LONG.replace("  [1 : 40] CHAR", """  PROC INT32 ends_logger = NEST C "ends_logger";
  VOID (ends_logger);
  [1 : 40] CHAR""")
ENDLESS = LINK + """BEGIN
  PROC (INT32, INT32) INT32 ends_exit_in = NEST C "ends_exit_in";
  STRING text := ""; FOR i TO 1000 DO text +:= whole (i, -5) + "%s" + REPR 10 OD;
  VOID (ends_exit_in (SHORTEN 300, SHORTEN 3));
  DO print (text) OD
END
""" % ("x" * 40)
TALK = HEAD + """  FOR i TO 5000 DO VOID (fputs (stdout, "a line of the output" + REPR 10)); VOID (fputs (stderr, "a line of the error" + REPR 10)) OD
END
"""
FIRST = LINK + """BEGIN
  PURE PROC (REAL) REAL c_writer = NEST PURE C "ends_writer";
  PURE PROC turns = (INT n) REAL: BEGIN REAL y := 0.5; TO n DO y := c_writer (y) OD; y END;
  PURE PROC (INT32) INT32 c_deep = NEST PURE C "ends_deep";
  PURE PROC large = (INT n) INT: (VOID (c_deep (SHORTEN 0)); [1 : n] INT row; row[n] := 1; row[n]);
  REF INT32 waiting = NEST C "&ends_waiting", how = NEST C "&ends_how", ready = NEST C "&ends_ready", printed = NEST C "&ends_printed";
  INT way = LENG how; INT k := 0; [1 : 40] CHAR piece; FOR i TO 40 DO piece[i] := "x" OD;
  STRING text := ""; FOR i TO 1000 DO text +:= whole (i, -5) + piece + REPR 10 OD;
  FUT REAL never = ASYNC (turns (2000000000));
  FUT INT ends = ASYNC (way > 2 | large (400000000) | LENG c_deep (SHORTEN 1));
  WHILE LENG ready < 2 DO k := (k + 1) MOD 1000003 OD;
  print (text); printed := SHORTEN 1;
  WHILE LENG waiting = 0 DO k := (k + 1) MOD 1000003 OD;
  CASE way MOD 3 + 1 IN SKIP, GOTO stop, ([1 : 3] INT a; a[k + 5] := 1) ESAC
END
"""
ENDINGS = ("last unit", "stop", "failure")          # (the failure gives way)
SMALL = LINK + """BEGIN
  PROC (PROC (INT32) INT32, INT32) INT32 on = NEST C "ends_on_context";
  VOID (on ((INT32 x) INT32: BEGIN print (("in the callback", newline)); x END, SHORTEN STACK));
  print (("behind it", newline))
END
"""
STACKS = {"natively": 24, "natively with --opt": 24, "through C": 14}    # KiB: two more than what the callback needs
SESSION = """PURE PROC (REAL) REAL c_sin = NEST PURE C "sin"
PURE PROC turns = (INT n) REAL: BEGIN REAL y := 0.5; TO n DO y := c_sin (y + 1.0) OD; y END
PROC fib = (INT n) INT: (n < 2 | n | fib (n - 1) + fib (n - 2))
FUT REAL never = ASYNC (turns (2000000000))
BEGIN INT begun = fib (30); print (("the last line", newline)); (fib (30) /= begun | print ("not here")) END
"""
REFUSED = "pa68: error F-transput: the standard output cannot be written: No space left on device\n"
END_OF_STACKS = ["pa68: error F-resource-exhaustion: the stack is exhausted\n", "pa68: error F-resource-exhaustion: the data stack is exhausted\n"]
END_OF_STACK = "pa68: error F-resource-exhaustion: the stack is exhausted in task main\n"

def frames(layer):
    """the bytes that the prologues of a print's routines take, from the system layer's object"""
    text = subprocess.run(["objdump", "-d", "--no-show-raw-insn", layer], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    found = {}
    for m in re.finditer(r"^[0-9a-f]+ <(?:(pa68_sys_write)|_RNv\w*_7pa68sys3(put)|\w*7pa68sys9(not_grown)\w*)>:\n((?:.*\n){1,20})", text, re.M):
        head = m[4].split("\n\n")[0]; sub = re.search(r"\bsub +\$0x([0-9a-f]+),%rsp", head)
        found[m[1] or m[2] or m[3]] = 8 * len(re.findall(r"\bpush ", head[:sub.start()] if sub else head)) + (int(sub[1], 16) if sub else 0)
    if not set(FRAMES) <= set(found): raise SystemExit(f"ends-check: {layer}: only {sorted(found)} of {sorted(FRAMES)} found")
    return found
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--shim", required=True); ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    s0 = os.path.join(os.path.abspath(a.build), "stage0"); shim = os.path.abspath(a.shim)
    bad = []; said = threading.Lock(); runs = [0]
    def fail(what): 
        with said: bad.append(what)
    with tempfile.TemporaryDirectory(prefix="pa68ends.") as d:
        plain = {k: v for k, v in os.environ.items() if k not in ("PA68_OUT_LINES", "PA68_MAIN_STACK", "PA68_WORKERS")}
        plain["TMPDIR"] = d
        plain["LD_LIBRARY_PATH"] = ":".join([os.path.dirname(shim)] + [x for x in [os.environ.get("LD_LIBRARY_PATH")] if x])
        plain["PA68_REACH_NS"] = "0"        # no collection is asked for while nobody allocates: the program would wait for the worker's write there
        texts = {"ended": ENDED, "long": LONG, "stopped": STOPPED, "exhausted": EXHAUSTED, "late": LATE, "both": LONG, "logger": LOGGER, "first": FIRST, "talk": TALK, "endless": ENDLESS}
        texts.update({"small" + str(k): SMALL.replace("STACK", str(k * 1024)) for k in set(STACKS.values())})
        for n, t in texts.items(): open(os.path.join(d, n + ".a68"), "w").write(t)
        ways = {"natively": ["pa68nc"], "natively with --opt": ["pa68nc", "--opt"], "through C": ["pa68cc"]}
        def compiled(name, way):
            exe = os.path.join(d, name + "." + str(list(ways).index(way)))
            p = run_limited([os.path.join(s0, ways[way][0])] + ways[way][1:] + ["--gnu"] * (name == "talk") + ["-L", os.path.dirname(shim), os.path.join(d, name + ".a68"), "-o", exe], 600, env=plain)
            if p.returncode != 0 or not os.path.exists(exe): fail(f"{name} {way}: the compiler failed (status {p.returncode}) {p.stderr[:300]}"); return None
            return [exe]
        def run(what, cmd, want, status=0, err="", workers=4, slow=None, to="a pipe", env={}, stdin=None):
            """one run; `to` is where the standard output goes"""
            if cmd is None: return
            e = dict(plain, PA68_WORKERS=str(workers), **env)
            if slow: e.update(LD_PRELOAD=shim, PA68_SLOW_WRITES=slow)
            what = f"{what}, {workers} workers, into {to}" + (f", writes of {slow} (ms, bytes)" if slow else "")
            kept = tempfile.TemporaryFile(dir=d) if to == "a file" else open("/dev/full", "w") if to == "a full device" else None
            told = tempfile.TemporaryFile(dir=d)
            if to == "a named pipe opened for both":
                name = tempfile.mktemp(dir=d); os.mkfifo(name); reads = os.open(name, os.O_RDONLY | os.O_NONBLOCK); os.set_blocking(reads, True)
                kept = os.fdopen(os.open(name, os.O_RDWR), "r+b", buffering=0); fcntl.fcntl(reads, fcntl.F_SETPIPE_SZ, 4096)
            p = subprocess.Popen(cmd, env=e, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL, stdout=kept or subprocess.PIPE, stderr=told, start_new_session=True,
                                 pipesize=4096 if to in ("a pipe read slowly", "a pipe read after 5 s") else -1)   # (set before the program starts: a full pipe is not made smaller)
            timer = threading.Timer(120, lambda: os.killpg(p.pid, 9)); timer.start()
            if stdin is not None: p.stdin.write(stdin.encode()); p.stdin.close()
            out = b""
            if to == "a named pipe opened for both":
                kept.close(); kept = None; time.sleep(4.5)
                with os.fdopen(reads, "rb") as f: out = f.read()
            elif kept is None:
                if to == "a pipe read after 5 s": time.sleep(5)
                if to == "a pipe read slowly":
                    time.sleep(1.0)
                    while True:
                        b = os.read(p.stdout.fileno(), 1000)
                        if not b: break
                        out += b; time.sleep(0.002)
                else: out = p.stdout.read()
                p.stdout.close()
            st = p.wait(); timer.cancel()
            if to == "a file": kept.seek(0); out = kept.read()
            told.seek(0); said_err = told.read().decode("utf-8", "replace"); told.close()
            if kept is not None: kept.close()
            with said: runs[0] += 1
            out = out.decode("utf-8", "replace")
            if callable(want): right = want(out)
            else: right = to == "a full device" or out == want
            told_right = err is None or (err(said_err) if callable(err) else said_err == err)
            if st != status or not right or not told_right:
                fail(f"{what}: status {st} for {status}, {len(out)} characters" + ("" if right else f", not the text ({out[-60:]!r})") + ("" if told_right else f", the standard error ends in {said_err[-200:]!r}"))
        def first(what, cmd, stack, k, workers):
            """a worker's end and then the program's by ENDINGS[k]: nobody reads until both sleep"""
            if cmd is None: return
            r, w = os.pipe()
            p = subprocess.Popen(cmd, env=dict(plain, PA68_WORKERS=str(workers), LD_PRELOAD=shim, PA68_TWO_ENDS=f"{3 * stack + k} {w}"), stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, pipesize=4096, pass_fds=(w,))
            os.close(w); timer = threading.Timer(120, lambda: os.killpg(p.pid, 9)); timer.start()
            stands = ENDINGS[k] == "failure"           # (its message asks for the lines: it stands at their lock and does not sleep)
            both = bool(select.select([r], [], [], 1 if stands else 60)[0]) and os.read(r, 1) == b"x" or stands
            out = p.stdout.read().decode("utf-8", "replace"); told = p.stderr.read().decode("utf-8", "replace"); st = p.wait(); timer.cancel(); p.stdout.close(); p.stderr.close(); os.close(r)
            with said: runs[0] += 1
            late = stack == 1 and stands               # (between the lines of an ordinary end and the process's end a failure may still speak)
            if st != 71 or out != LONG_WANT or not both or not (told.startswith(END_OF_STACKS[stack]) if late else told == END_OF_STACKS[stack]):
                fail(f"{what}, {workers} workers, the {('', 'data ')[stack]}stack before a {ENDINGS[k]}: status {st} for 71, {len(out)} characters, the standard error {told[-200:]!r}" + ("" if both else ", the program's end did not wait"))
        def writes_behind(cmd):
            """how many writes began behind the call of exit, with a reader that is slower than the program"""
            if cmd is None: return 0
            p = subprocess.Popen(cmd, env=dict(plain, PA68_WORKERS="4", PA68_OUT_LINES="1", LD_PRELOAD=shim, PA68_COUNT_WRITES="1"), stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, pipesize=4096)
            timer = threading.Timer(120, lambda: os.killpg(p.pid, 9)); timer.start(); out = b""
            while b := os.read(p.stdout.fileno(), 1000): out += b; time.sleep(0.001)
            told = p.stderr.read().decode("utf-8", "replace"); st = p.wait(); timer.cancel(); p.stdout.close(); p.stderr.close()
            with said: runs[0] += 1
            if st not in (3, 98) or not told.startswith("writes ") or not (LONG_WANT.encode() * (len(out) // len(LONG_WANT) + 1)).startswith(out):
                fail(f"endless: status {st} for 3, {len(out)} characters, the standard error {told[-200:]!r}"); return 0
            return int(told.split()[1])
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
            made = {(n, w): pool.submit(compiled, n, w) for n in ("ended", "long", "stopped", "exhausted", "late", "both", "logger", "first", "talk", "endless") for w in ways}
            small = {w: pool.submit(compiled, "small" + str(k), w) for w, k in STACKS.items()}
            cmds = {k: f.result() for k, f in made.items()}
            for n in ("ended", "long", "stopped", "exhausted", "late", "both", "logger", "first"): cmds[n, "on the interactive engine"] = [os.path.join(s0, "pa68jrun"), "-L", os.path.dirname(shim), os.path.join(d, n + ".a68")]
            def few_sleeps(e):          # (an end that meets the worker's write sleeps a millisecond or more; a message that waited as an end does slept thousands of times)
                lines, _, n = e.rpartition("sleeps "); return lines == "a line of the error\n" * 5000 and int(n) < 100
            tasks = []; behind = {}
            def later(*args, **kw): tasks.append(pool.submit(run, *args, **kw))
            for (n, way), cmd in cmds.items():
                what = f"{n} {way}"
                for w in (4, 128):
                    if n == "ended":
                        later(what, cmd, "the last line\n", workers=w, slow="300 0")
                        later(what, cmd, "the last line\n", workers=w, slow="50 5")
                        later(what, cmd, "the last line\n", workers=w, slow="300 0", to="a file")
                        later(what, cmd, "", 1, REFUSED, workers=w, slow="300 0", to="a full device")
                    elif n == "long": later(what, cmd, LONG_WANT, workers=w, to="a pipe read slowly")
                    elif n == "both": later(what, cmd, LONG_WANT, workers=w, to="a named pipe opened for both")
                    elif n == "logger": later(what, cmd, LONG_WANT, workers=w, to="a pipe read after 5 s")
                    elif n == "late": later(what, cmd, "the last line\n", 3, workers=w, slow="1500 0")
                    elif n == "first":
                        for q in range(2 * len(ENDINGS)): tasks.append(pool.submit(first, what, cmd, q // len(ENDINGS), q % len(ENDINGS), w))
                    elif n == "endless":
                        if w == 4: behind[way] = [pool.submit(writes_behind, cmd) for _ in range(5)]
                    elif n == "talk": later(what, cmd, "a line of the output\n" * 5000, 0, few_sleeps, workers=w, to="a file", env={"LD_PRELOAD": shim, "PA68_COUNT_SLEEPS": "1"})
                    elif n == "stopped": later(what, cmd, "the last line\n", workers=w, slow="300 0")
                    else: later(what, cmd, "the last line\n", 71, END_OF_STACK, workers=w, slow="300 0", env={"PA68_MAIN_STACK": "4M"})   # (a small one ends before the write does)
            for way, k in STACKS.items(): later(f"small {way}, {k} KiB", small[way].result(), "in the callback\nbehind it\n")
            for w in (4, 128): later("session", [os.path.join(s0, "pa68i"), "--native"], lambda out: out.count("the last line\n") == 1, 0, None, workers=w, slow="300 0", stdin=SESSION)
            for t in tasks: t.result()
            for way, five in behind.items():
                n = [t.result() for t in five]
                if sum(n) > 50: fail(f"endless {way}: {' + '.join(map(str, n))} writes began behind the call of exit, more than 50")
    for n, size in sorted(frames(os.path.join(a.build, "rt", "libpa68sys.a")).items()):
        if n not in FRAMES: bad.append(f"frames: {n} stands apart from put and adds {size} bytes to every write")
        elif size > FRAMES[n]: bad.append(f"frames: {n} takes {size} bytes of the stack for {FRAMES[n]}")
    for b in sorted(bad): print("ENDS FAIL " + b)
    print(f"ends: {runs[0]} runs of programs that end while a worker writes, {len(bad)} failed")
    return 1 if bad else 0
sys.exit(main())
