#!/usr/bin/env python3
"""mended-check.py --build BUILD [--tree DIR] [--stage1 DIR] [--jobs N] [--show]

(X213, D118) An event routine that yields TRUE has mended the condition it was called for where the condition no longer
holds when it is asked again at the same position, or where it has changed the state of the file; one that has changed
nothing fails (F-event-not-mended).  The logical end of a stream that is read is asked of its descriptor again, not of
a remembered end: a routine may have waited for more input, and a terminal, a pipe or a file that grows has more.  No
test of the run harness can show that, since the input must come while the program runs; so this tool is the
program's peer, on every engine (the reference interpreter, through C, natively, the interactive engine):

1. A named pipe read through the Report's get on a stream (open on the stand in channel).  The tool writes a line and
   closes the pipe; the routine for the logical end prints "waiting" and waits for a word on a second named pipe; the
   tool opens the first pipe again, writes a second line, closes it, and gives the word: the routine yields TRUE, the
   end is asked of the descriptor again, the second line is there and is read.  At the next end the routine jumps out.
2. The same where the tool writes no second line: asked again, the pipe is at its end, nothing of the file has
   changed, and the program fails with F-event-not-mended (status 1).
3. The standard input a terminal (a pseudo-terminal of the tool, in its canonical mode, no echo): a line, then the
   end of the input (control-D at the start of a line); the routine prints "waiting" and yields TRUE at once; asked
   again, the terminal waits for the next line, which the tool types: it is read.  At the next end the routine jumps
   out.
4. The same where the tool gives the end once more: the program fails with F-event-not-mended.
A step that does not come within 20 s is a failure.  The build before fails cases 1 and 3 (a routine that yields TRUE
was asked a hundred times, at once, and the transput went on at the end) and cases 2 and 4 (it ended well).  With
--stage1 DIR the interpreter that PA/68 built (DIR/pa68run) alone (make check-fp-stage1: its reads go through the
runtime's reader)."""
import argparse, os, pty, select, signal, subprocess, sys, tempfile, termios, threading, time
import limited

PIPE = """BEGIN
  FILE f; INT calls := 0;
  IF open (f, getenv ("PIPE"), stand_in_channel) /= 0 THEN print (("not opened", new_line))
  ELSE on_logical_file_end (f, (REF FILE g) BOOL:
         IF (calls +:= 1) = 1 OR getenv ("AGAIN") /= "" THEN
           print (("waiting", new_line));
           INT go = fopen (getenv ("GO"), file_o_rdonly); STRING word = fgets (go, 0); VOID (fclose (go));
           TRUE
         ELSE GOTO finished
         FI);
       DO STRING s; get (f, (s, new_line)); print (("got ", s, new_line)) OD;
  finished:
       print (("end", new_line)); close (f)
  FI
END
"""
TERMINAL = """BEGIN
  INT calls := 0;
  on_logical_file_end (stand_in, (REF FILE g) BOOL:
    IF (calls +:= 1) = 1 OR getenv ("AGAIN") /= "" THEN print (("waiting", new_line)); TRUE ELSE GOTO finished FI);
  DO STRING s; get (stand_in, (s, new_line)); print (("got ", s, new_line)) OD;
finished:
  print (("end", new_line))
END
"""
WAIT = 20
NOT_MENDED = "F-event-not-mended: the routine given to on logical file end yields TRUE and changes nothing of the file"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--stage1")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); s0 = os.path.join(os.path.abspath(a.build), "stage0")
    flags = ["--standard", os.path.join(tree, "rt/prelude/standard.a68"), "--gnu", "--standard", os.path.join(tree, "rt/prelude/ga68compat.a68")]
    engines = [("the reference interpreter", os.path.join(s0, "pa68run")), ("through C", os.path.join(s0, "pa68crun")),
               ("natively", os.path.join(s0, "pa68nrun")), ("on the interactive engine", os.path.join(s0, "pa68jrun"))]
    if a.stage1: engines = [("the interpreter that PA/68 built", os.path.join(os.path.abspath(a.stage1), "pa68run"))]
    with tempfile.TemporaryDirectory(prefix="mended-") as tmp:
        progs = {}
        for key, text in (("pipe", PIPE), ("terminal", TERMINAL)):
            progs[key] = os.path.join(tmp, key + ".a68")
            with open(progs[key], "w") as f: f.write(text)
        runs = [0]; lock = threading.Lock()

        def opened(path, mode, limit):
            """the named pipe opened by a thread (an open waits for the other end), or None after limit seconds"""
            box = []
            t = threading.Thread(target=lambda: box.append(open(path, mode, buffering=0)), daemon=True); t.start(); t.join(limit)
            if not box:
                try: fd = os.open(path, (os.O_RDONLY if "w" in mode else os.O_WRONLY) | os.O_NONBLOCK); t.join(5); os.close(fd)
                except OSError: pass
                return None
            return box[0]

        def dialogue(engine, key, steps, again):
            with lock: runs[0] += 1; n = runs[0]
            d = os.path.join(tmp, "run%d" % n); os.mkdir(d)
            env = dict(os.environ, TMPDIR=d, AGAIN=("yes" if again else ""))
            master = None; peer = None; failed = None; seen = b""
            if key == "pipe":
                path = os.path.join(d, "pipe"); go = os.path.join(d, "go"); os.mkfifo(path); os.mkfifo(go)
                env.update(PIPE=path, GO=go)
                p = limited.watched(subprocess.Popen([engine] + flags + [progs[key]], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                     stderr=subprocess.PIPE, env=env, cwd=d, start_new_session=True))
                peer = opened(path, "wb", 300)   # (the engines that compile first take their time before the open)
                if peer is None: failed = "the program never opened the pipe"
            else:
                master, slave = pty.openpty()
                attrs = termios.tcgetattr(slave); attrs[3] &= ~(termios.ECHO | termios.ECHONL); termios.tcsetattr(slave, termios.TCSANOW, attrs)
                p = limited.watched(subprocess.Popen([engine] + flags + [progs[key]], stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                     env=env, cwd=d, start_new_session=True))
                os.close(slave)
            def wait_for(text, limit):
                nonlocal seen
                t0 = time.time()
                while text.encode() not in seen:
                    left = limit - (time.time() - t0)
                    if left <= 0: return False
                    r, _, _ = select.select([p.stdout], [], [], left)
                    if not r: return False
                    chunk = os.read(p.stdout.fileno(), 65536)
                    if not chunk: return False
                    seen += chunk
                return True
            ended = None
            try:
                first = True
                for step in ([] if failed else steps):
                    kind = step[0]
                    if kind == "write":
                        if master is not None: os.write(master, step[1].encode())
                        else: peer.write(step[1].encode())
                    elif kind == "close": peer.close()
                    elif kind == "open":
                        peer = opened(path, "wb", WAIT)
                        if peer is None: failed = "the pipe could not be opened again within %d s" % WAIT; break
                    elif kind == "go":
                        g = opened(go, "wb", WAIT)
                        if g is None: failed = "the routine did not wait for the word within %d s" % WAIT; break
                        g.write(step[1].encode()); g.close()
                    elif kind == "wait":
                        if not wait_for(step[1], 300 if first else WAIT):
                            failed = "%r did not come within %d s" % (step[1], WAIT); break
                        first = False
                    elif kind == "end":
                        try: p.wait(timeout=WAIT)
                        except subprocess.TimeoutExpired: failed = "the program did not end within %d s" % WAIT; break
                        err = p.stderr.read().decode(errors="replace")
                        ended = (p.returncode, err)
                        if p.returncode != step[1] or step[2] not in err:
                            failed = "it ended with status %s and %r where %s and %r were wanted" % (p.returncode, err.strip()[-200:], step[1], step[2])
            except BrokenPipeError: failed = "the program closed the pipe"
            except OSError as e: failed = "the peer could not write: %s" % e
            try: os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait()
            if master is not None: os.close(master)
            if peer is not None and not peer.closed:
                try: peer.close()
                except OSError: pass
            err = ended[1] if ended else p.stderr.read().decode(errors="replace")
            why = limited.verdict(p)
            if why: failed = "ended for its memory: " + why
            if failed: failed += "; the output was %r%s" % (seen.decode(errors="replace")[:120], ("; the standard error ends %r" % err.strip()[-200:]) if err.strip() else "")
            if a.show: print("  %s %s: %s" % (engine, key, failed or "ok"))
            return failed

        cases = [
            ("a named pipe that has more when the routine has waited", "pipe", False,
             [("write", "one\n"), ("wait", "got one\n"), ("close",), ("wait", "waiting\n"), ("open",), ("write", "two\n"), ("close",),
              ("go", "go\n"), ("wait", "got two\n"), ("wait", "end\n"), ("end", 0, "")]),
            ("a named pipe that has nothing more when the routine has waited", "pipe", True,
             [("write", "one\n"), ("wait", "got one\n"), ("close",), ("wait", "waiting\n"), ("go", "go\n"), ("end", 1, NOT_MENDED)]),
            ("a terminal that waits for the next line behind the routine", "terminal", False,
             [("write", "one\n"), ("wait", "got one\n"), ("write", "\x04"), ("wait", "waiting\n"), ("write", "two\n"), ("wait", "got two\n"),
              ("write", "\x04"), ("wait", "end\n"), ("end", 0, "")]),
            ("a terminal that gives its end again behind the routine", "terminal", True,
             [("write", "one\n"), ("wait", "got one\n"), ("write", "\x04"), ("wait", "waiting\n"), ("write", "\x04"), ("end", 1, NOT_MENDED)]),
        ]
        jobs = [("%s, %s" % (what, case), engine, key, steps, again) for what, engine in engines for case, key, again, steps in cases]
        from concurrent.futures import ThreadPoolExecutor
        threading.stack_size(4 << 20)
        bad = []
        with ThreadPoolExecutor(max_workers=a.jobs) as ex:
            for (name, *_), failed in zip(jobs, ex.map(lambda j: dialogue(j[1], j[2], j[3], j[4]), jobs)):
                if failed: bad.append("%s: %s" % (name, failed))
    for b in bad: print("MENDED FAIL " + b)
    print("mended: %d runs of a routine for the logical end of a stream whose input comes while it runs, %d failed" % (len(jobs), len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
