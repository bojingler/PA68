#!/usr/bin/env python3
"""When a program asks the system to write (X76).

The finished lines of an output that is no terminal wait in the system layer until a block of 64 KiB has come
together; on a terminal every line is written as it ends.  Neither shows in what a program prints.  So programs are
compiled (--compiler) and looked at from outside:

1. A program that prints LINES lines, run under tests/native/countwrites.c (--shim, loaded before the C library,
   counts the writes to the standard output):
   - into a pipe it asks the system at most --max times, and at least twice when its text is longer than a block
     (the block is written when it is full, not kept until the end);
   - on a terminal (a pseudo-terminal of this tool) it asks at least once a line;
   - with PA68_OUT_LINES=1 in the environment it asks at least once a line into a pipe too.
   What it wrote is compared every time.  And a program that writes every line to the standard output and to a
   file by turns: each of the two keeps its block (a write to one writes out only what is held for the same file).
2. A program writes to the standard output, to a second descriptor of the same pipe and to the standard error by
   turns and then fails, all into one pipe: every line stands where the program wrote it.
3. A program writes a line to a pipe of this tool and reads the answer from another: the tool answers when the
   line has come.  The line goes out before the program waits for input.
4. The same with a constituent of a parallel clause waiting in a C function for the answer while another writes
   the line: it goes out before the main thread waits for the function.
5. A program writes a line to one pipe of this tool and then more to a second descriptor (a pipe; a terminal)
   than that takes while nobody reads it: the tool reads the second when the line has come.  The line goes out
   before the program waits in a write.
6. A program writes an unfinished line to the standard output, flushes it (flush, D77, X145) and sleeps in a C
   function (whose call writes out only finished lines): the line comes while it sleeps.
Usage: writes-check.py --compiler "PA68NC [options]" --shim LIB [--lines N] [--max N]"""
import argparse, os, pty, select, subprocess, sys, tempfile
from limited import run_limited

BLOCK = 1 << 16
TURNS = """BEGIN
  INT other = fcreate ("/dev/stdout", 8r644);
  print (("one", new_line));
  VOID (fputs (other, "two" + REPR 10));
  print (("three", new_line));
  VOID (fputs (other, "four" + REPR 10));
  VOID (fputs (2, "five" + REPR 10));
  print (("six", new_line, "open"));
  VOID (fputs (2, "seven" + REPR 10));
  print ((" and closed", new_line));
  INT zero = 0;
  print ((whole (1 OVER zero, 0), new_line))
END
"""
TURNS_WANT = "one\ntwo\nthree\nfour\nfive\nsix\nopenseven\n and closed\n"
TWO = """BEGIN
  STRING tmp = getenv ("TMPDIR");
  INT beside = fcreate ((tmp = "" | "/tmp" | tmp) + "/pa68-writes-two.txt", 8r644);
  FOR i TO %d DO print ((whole (i, 0), new_line)); VOID (fputs (beside, whole (i, 0) + REPR 10)) OD
END
"""
# descriptor 40 is read, 41 written: the two pipes of this tool
ASKS = """BEGIN
  VOID (fputs (41, "ping" + REPR 10));
  STRING answer = fgets (40, 4);
  print ((answer, new_line))
END
"""
FILLS = """BEGIN
  VOID (fputs (41, "ping" + REPR 10));
  FOR i TO %d DO VOID (fputs (42, whole (i, 0) + REPR 10)) OD
END
"""
FLUSHES = """BEGIN
  PROC (INT32) INT32 c_usleep = NEST C "usleep";
  print ("ping");
  flush (stand_out);
  VOID (c_usleep (SHORT 2000000));
  print (("done", new_line))
END
"""
WAITS = """BEGIN
  PROC (INT32, REF [] BITS8) INT c_read = NEST BLOCKING C "read";
  [1 : 4] BITS8 answer;
  INT got := 0;
  PAR (BEGIN got := c_read (SHORT 40, answer) END,
       BEGIN VOID (fputs (41, "ping" + REPR 10)) END);
  print ((whole (got, 0), " ", whole (ABS answer[1], 0), " ", whole (ABS answer[4], 0), new_line))
END
"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--shim", required=True)
    ap.add_argument("--lines", type=int, default=20000); ap.add_argument("--max", type=int, default=8)
    a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory(prefix="pa68writes.") as d:
        def compiled(name, text):
            src = os.path.join(d, name + ".a68"); exe = os.path.join(d, name)
            open(src, "w").write(text)
            p = run_limited(a.compiler.split() + [src, "-o", exe], 600, env=dict(os.environ, TMPDIR=d))
            if p.returncode != 0 or not os.path.exists(exe):
                print(f"writes: the compiler failed on {name} (status {p.returncode})\n{p.stderr[:600]}"); sys.exit(1)
            return exe
        plain = {k: v for k, v in os.environ.items() if k != "PA68_OUT_LINES"}
        exe = compiled("lines", "BEGIN\n  FOR i TO %d DO print ((whole (i, 0), new_line)) OD\nEND\n" % a.lines)
        count = os.path.join(d, "count.txt")
        want = "".join("%d\n" % i for i in range(1, a.lines + 1)).encode()
        env = dict(plain, LD_PRELOAD=os.path.abspath(a.shim), PA68_COUNT_WRITES=count, TMPDIR=d)
        def counted():
            n = int(open(count).read()) if os.path.exists(count) else -1
            if os.path.exists(count): os.remove(count)
            return n
        # into a pipe
        r = subprocess.run([exe], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        piped = counted()
        least = 2 if len(want) > BLOCK + 4096 else 1
        if r.returncode != 0 or r.stdout != want: bad.append(f"into a pipe: status {r.returncode}, {len(r.stdout)} bytes for {len(want)}")
        if not least <= piped <= a.max: bad.append(f"into a pipe the program asked the system {piped} times for {a.lines} lines of {len(want)} bytes ({least} to {a.max})")
        # into a pipe, every line as it ends
        r = subprocess.run([exe], env=dict(env, PA68_OUT_LINES="1"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        asked = counted()
        if r.returncode != 0 or r.stdout != want: bad.append(f"into a pipe with PA68_OUT_LINES=1: status {r.returncode}, {len(r.stdout)} bytes for {len(want)}")
        if asked < a.lines: bad.append(f"into a pipe with PA68_OUT_LINES=1 the program asked the system {asked} times for {a.lines} lines (once a line at least)")
        # two files by turns: each keeps its block
        two = compiled("two", TWO % a.lines)
        r = subprocess.run([two], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        both = counted()
        beside = os.path.join(d, "pa68-writes-two.txt")
        text = open(beside, "rb").read() if os.path.exists(beside) else b""
        if r.returncode != 0 or r.stdout != want or text != want: bad.append(f"two files by turns: status {r.returncode}, {len(r.stdout)} and {len(text)} bytes for {len(want)}")
        if not 2 * least <= both <= 2 * a.max: bad.append(f"two files by turns: the program asked the system {both} times for {a.lines} lines to each ({2 * least} to {2 * a.max})")
        # on a terminal: the lines come as they end
        master, slave = pty.openpty()
        child = subprocess.Popen([exe], env=env, stdout=slave, stderr=subprocess.PIPE); os.close(slave)
        got = b""
        while True:
            try: chunk = os.read(master, 1 << 16)
            except OSError: break
            if not chunk: break
            got += chunk
        child.wait(timeout=120); os.close(master)
        shown = counted()
        if child.returncode != 0 or got.replace(b"\r\n", b"\n") != want: bad.append(f"on a terminal: status {child.returncode}, {len(got)} bytes")
        if shown < a.lines: bad.append(f"on a terminal the program asked the system {shown} times for {a.lines} lines (once a line at least)")
        # three descriptors of one pipe by turns
        turns = compiled("turns", TURNS)
        r = subprocess.run([turns], env=dict(plain, TMPDIR=d), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        text = r.stdout.decode(errors="replace")
        if r.returncode != 1 or not text.startswith(TURNS_WANT) or "error F-division-by-zero" not in text[len(TURNS_WANT):]:
            bad.append("three descriptors of one pipe by turns (status %d): %r" % (r.returncode, text[:160]))
        # a line to a peer that answers when it has come
        def answered(name, text, want_out):
            exe = compiled(name, text)
            to_r, to_w = os.pipe(); from_r, from_w = os.pipe()
            os.dup2(to_r, 40, inheritable=True); os.dup2(from_w, 41, inheritable=True)
            child = subprocess.Popen([exe], env=dict(plain, TMPDIR=d), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, pass_fds=(40, 41))
            for fd in (to_r, from_w, 40, 41): os.close(fd)
            ready, _, _ = select.select([from_r], [], [], 20)
            line = os.read(from_r, 100) if ready else b""
            if line == b"ping\n": os.write(to_w, b"pong")
            else: child.kill()
            os.close(to_w)
            out, err = child.communicate(timeout=60); os.close(from_r)
            if line != b"ping\n": bad.append(f"{name}: the program waits and the line it wrote has not come ({line!r})")
            elif child.returncode != 0 or out.decode(errors="replace") != want_out: bad.append(f"{name}: status {child.returncode}, {out[:80]!r} {err[:160]!r}")
        answered("asks", ASKS, "pong\n")
        answered("waits", WAITS, "4 112 103\n")
        # a line to one descriptor, then more to another than it takes while nobody reads: the reader waits for the line
        fills = compiled("fills", FILLS % a.lines)
        def filled(kind):
            a_r, a_w = os.pipe()
            b_r, b_w = os.pipe() if kind == "pipe" else pty.openpty()
            os.dup2(a_w, 41, inheritable=True); os.dup2(b_w, 42, inheritable=True)
            child = subprocess.Popen([fills], env=dict(plain, TMPDIR=d), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, pass_fds=(41, 42))
            for fd in (a_w, b_w, 41, 42): os.close(fd)
            ready, _, _ = select.select([a_r], [], [], 20)
            line = os.read(a_r, 100) if ready else b""
            got = b""
            if line == b"ping\n":
                while True:
                    try: chunk = os.read(b_r, 1 << 16)
                    except OSError: break
                    if not chunk: break
                    got += chunk
            else: child.kill()
            out, err = child.communicate(timeout=60); os.close(a_r); os.close(b_r)
            if line != b"ping\n": bad.append(f"a line, then much to a {kind}: the program waits in a write and the line it wrote before has not come ({line!r})")
            elif child.returncode != 0 or got.replace(b"\r\n", b"\n") != want: bad.append(f"a line, then much to a {kind}: status {child.returncode}, {len(got)} bytes for {len(want)} {err[:160]!r}")
        filled("pipe")
        filled("terminal")
        # (X145, D77) an unfinished line that flush writes out comes while the program sleeps
        flushes = compiled("flushes", FLUSHES)
        child = subprocess.Popen([flushes], env=dict(plain, TMPDIR=d), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        ready, _, _ = select.select([child.stdout.fileno()], [], [], 1.0)
        first = os.read(child.stdout.fileno(), 100) if ready else b""
        out, err = child.communicate(timeout=60)
        if first != b"ping": bad.append(f"a flushed line: it has not come while the program sleeps ({first!r})")
        elif child.returncode != 0 or first + out != b"pingdone\n": bad.append(f"a flushed line: status {child.returncode}, {first + out!r} {err[:160]!r}")
    for b in bad: print("WRITES FAIL " + b)
    print(f"writes: {a.lines} lines: {piped} writes into a pipe, {asked} with PA68_OUT_LINES=1, {shown} on a terminal, {both} for two files; descriptors by turns; a line before a wait; a flushed line; {len(bad)} failures")
    sys.exit(1 if bad else 0)

main()
