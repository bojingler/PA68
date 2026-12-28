#!/usr/bin/env python3
"""pipes-check.py --build BUILD [--tree DIR] [--stage1 DIR] [--show]

(X151) What a program reads from a pipe given by its name, and when.  Until X151 every engine read such a pipe at its
end only: the reference interpreter read a file whole at its open, and the compiled engines' reader took everything
there was at its first read, so a program that answers a named pipe line by line got its first line when the writer
closed the pipe.  Now a read takes what the descriptor has when it is asked: a line is there when its newline is.  No
output shows when a line came, so this tool is the program's peer and looks from outside:

1. A named pipe read line by line, on every engine (the reference interpreter, through C, natively, the interactive
   engine): through the GNU layer's fgets (fd, 0), its fgetc, and the Report's get on a stream (open on the stand in
   channel).  The tool writes a line, waits for the program's answer "got LINE" on its standard output (a pipe of the
   tool: the program's finished lines are held until it reads, X76), then writes the next; at the end it closes the
   pipe and waits for "end".  A line that is not answered within 20 s is a failure: the program waits for the end.
2. The same with the standard input given by its name (/dev/stdin), a pipe of the tool.
3. A constituent of a parallel clause reads a line from a named pipe while the other writes "tick"; the tool writes
   the line only when it has seen the tick (compiled engines, one and four workers): the read is a wait of the
   runtime, as a read of the standard input is (F6b-3), which lets the other constituent run.  And the same where
   the constituent opens the pipe, which waits for the tool's end, opened behind the tick.  And two constituents
   that read one descriptor of a named pipe (opened for both, so that its open does not wait) while a third writes
   the pipe, the second after a pause (a C function that sleeps on the main thread) in which the first is inside its
   read: the second waits inside its own wait for the first, not in the main thread.  The reference
   interpreter's reads are plain calls of its host and hold the other constituents (not tried).
4. A program opens a file, writes a line into a pipe of the tool (descriptor 41) and then reads the file until the
   answer stands there (behind the open: an open writes the held lines out, X76); the tool writes the answer when the line has come (natively and through C): the line goes out before the
   program asks the system for input, also where that is a file (X76), so the program does not wait for ever.
5. A file of 1.5 million lines (64 MB) read line by line through a stream, natively: the largest resident set of the run
   is below 64 MB (the reader keeps a window of 64 KiB, not the file: the build before held the whole file in a buffer
   that doubled, 120 MB and more).
6. Two constituents read one descriptor of a named pipe, one by lines (fgets (fd, 0)), one by characters (fgetc), while
   the tool writes 400 lines of 1500 characters into it, a line at a time (compiled engines, 1, 4 and 128 workers,
   twelve runs each): the characters and the newlines add up, whoever took what, and no run dies.  (X287: a third
   constituent wrote forty lines.  A write that waits holds the constituents beside it, so the program stood still where
   the pipe was smaller than the text, and a pipe has two pages where its user has many of them open.)  The reader
   once handed a call the answer it had found for another (a line longer than that call's room, given to a call of
   fgetc with a room of eight bytes): the stack of fgetc was written over in 9 runs of 40.
7. The standard input given by its name after a prompt that is no line: the prompt comes before the program waits
   (a read of the standard input's file is a read of the standard input, MC28); the standard input read through
   descriptor 0 and through its name in turns, and two descriptors of one named pipe read in turns, the peer writing
   two or three lines at once: what one descriptor has read ahead is there for the other (one window for one pipe),
   no line waits for the end of the pipe.  On every engine.
8. The standard output is a file that is read through another descriptor (not made empty: the shell's 1<>): a read
   gives what the program printed before it, a finished line and an unfinished one (the standard output's line has
   its file's identity, MC28, X76).  On every engine.
9. Bytes that are no UTF-8 (a byte of Latin-1, a sequence cut short, a byte that begins nothing, a continuation byte
   alone, a surrogate, a sequence a newline cuts) read by every way a program reads: fgets (fd, 0), fgets (fd, 1) to
   the end, fgetc, the Report's get on a stream, the standard input: every way gives the characters Python's decoder
   gives with errors="replace" (the Unicode Standard's substitution of maximal subparts: an ill-formed sequence is one
   U+FFFD and never takes the well-formed bytes behind it).  On every engine and, with --stage1, on the interpreter
   that PA/68 built (X219: the reference interpreter of the bootstrap stage read through the library of GNU Algol 68,
   which decoded otherwise; it reads through HOSTTEXT's reader now).
10. A named pipe made by fcreate, and one opened by the Report on the stand out channel: a line written, then the answer
   read from another named pipe: the line is in the pipe before the program waits (not held for the close: the open of
   the other pipe writes it out, and so does the read where that pipe was opened before the line was written); flush of
   the Report's file gives what was put to the pipe once (not again at the next flush or the close); the same with the
   answer read from the standard input (the read of the standard input writes the line out); a line of 70 000
   characters without its end written to a named pipe, the answer read from a pipe opened before: the line is written
   out beyond 64 KiB, it does not wait for its end.  On every engine.
11. A program opens /dev/null until it is refused, under a limit of 64 descriptors: every engine is refused by the
   system (errno 24, EMFILE) near the limit, the reference interpreter too (until X151 its descriptors were its own, a
   book each, and such a program did not end).
12. A session whose standard input is a pipe of the tool, written whole before the session reads it: an input reads
   the next line by the name /dev/stdin.  The session's own reads have taken the whole pipe into the buffer of
   descriptor 0, so the line is there only where the reader of /dev/stdin reads through that buffer (the compiled
   session, and the interpreting one whose library reads a byte a system call).
13. A session puts a line and the beginning of another into a file, and the tool looks into the file before it gives the
   next input: the finished line is there, the unfinished one is not; the next input steps back in it, and it is
   there when the session has ended.  In the compiled session and the interpreting one.  A program given to pa68i as a
   file is no input that others follow: the unfinished line is there when it has ended.
The GNU program of case 1 asks lseek where it stands first: a pipe cannot be positioned (-1, errno 29).
With --stage1 DIR (make check-fp-stage1): the interpreter that PA/68 built (DIR/pa68run), cases 1 and 2: its reads go
through the runtime's reader."""
import argparse, os, select, signal, subprocess, sys, tempfile, threading, time
import limited

GNU = """BEGIN
  INT fd = fopen (getenv ("PIPE"), file_o_rdonly);
  LONG LONG INT at = lseek (fd, LONG LONG 0, seekcur);
  puts ("seek " + whole (at, 0) + " " + whole (errno, 0) + REPR 10);
  BOOL more := TRUE;
  WHILE more DO
    STRING s = fgets (fd, 0);
    IF UPB s < 1 THEN more := FALSE ELSE puts ("got " + s) FI
  OD;
  puts ("end" + REPR 10);
  VOID (fclose (fd))
END
"""
GETC = """BEGIN
  INT fd = fopen (getenv ("PIPE"), file_o_rdonly);
  BOOL more := TRUE; STRING line := "";
  WHILE more DO
    CHAR c = fgetc (fd);
    IF c = eof_char THEN more := FALSE
    ELSE line +:= c;
         IF c = REPR 10 THEN puts ("got " + line); line := "" FI
    FI
  OD;
  puts ("end" + REPR 10);
  VOID (fclose (fd))
END
"""
REPORT = """BEGIN
  FILE f;
  IF open (f, getenv ("PIPE"), stand_in_channel) /= 0 THEN print (("not opened", new_line))
  ELSE on_logical_file_end (f, (REF FILE g) BOOL: GOTO finished);
       DO STRING s; get (f, (s, new_line)); print (("got ", s, new_line)) OD;
  finished:
       print (("end", new_line)); close (f)
  FI
END
"""
PAR = """BEGIN
  INT fd = fopen (getenv ("PIPE"), file_o_rdonly);
  PAR (BEGIN STRING s = fgets (fd, 0); puts ("got " + s) END,
       puts ("tick" + REPR 10));
  VOID (fclose (fd));
  puts ("end" + REPR 10)
END
"""
PAR_OPEN = """BEGIN
  INT fd := -1;
  PAR (BEGIN fd := fopen (getenv ("PIPE"), file_o_rdonly); puts ("got " + fgets (fd, 0)) END,
       puts ("tick" + REPR 10));
  VOID (fclose (fd));
  puts ("end" + REPR 10)
END
"""
TWO = """BEGIN
  PROC (INT32) INT32 c_usleep = NEST C "usleep";
  INT fd = fopen (getenv ("PIPE"), file_o_rdwr);
  PAR (puts ("A " + fgets (fd, 0)),
       BEGIN VOID (c_usleep (SHORT 300000)); puts ("B " + fgets (fd, 0)) END,
       BEGIN INT w = fopen (getenv ("PIPE"), file_o_wronly); VOID (fputs (w, "one" + REPR 10 + "two" + REPR 10)); VOID (fclose (w)) END);
  VOID (fclose (fd));
  puts ("end" + REPR 10)
END
"""
# descriptor 41 is a pipe of this tool, written by the program
ANSWER = """BEGIN
  INT fd = fopen (getenv ("ANSWER"), file_o_rdonly);
  VOID (fputs (41, "ping" + REPR 10));
  STRING got := "";
  WHILE UPB got < 1 DO got := fgets (fd, 0) OD;
  print (("answer ", got))
END
"""
MIX = """BEGIN
  INT fd = fopen (getenv ("PIPE"), file_o_rdonly);
  INT line_chars := 0, lines := 0, chars := 0, newlines := 0, other := 0;
  PAR (BEGIN BOOL more := TRUE;
             WHILE more DO STRING s = fgets (fd, 0); IF UPB s < 1 THEN more := FALSE ELSE line_chars +:= UPB s; lines +:= 1 FI OD
       END,
       BEGIN BOOL more := TRUE;
             WHILE more DO
               CHAR c = fgetc (fd);
               IF c = eof_char THEN more := FALSE ELSE chars +:= 1; (c = REPR 10 | newlines +:= 1) FI
             OD
       END,
       FOR i TO 20000 DO STRING t = whole (i, 0) + "y"; other +:= UPB t OD);
  puts ("all " + whole (line_chars + chars, 0) + " newlines " + whole (lines + newlines, 0) + REPR 10);
  VOID (fclose (fd))
END
"""
PROMPT = """BEGIN
  print ("ask? ");
  INT fd = fopen ("/dev/stdin", file_o_rdonly);
  BOOL more := TRUE;
  WHILE more DO STRING s = fgets (fd, 0); IF UPB s < 1 THEN more := FALSE ELSE puts ("got " + s) FI OD;
  puts ("end" + REPR 10)
END
"""
BOTH = """BEGIN
  STRING a = fgets (stdin, 0); puts ("a " + a);
  INT fd = fopen ("/dev/stdin", file_o_rdonly);
  STRING b = fgets (fd, 0); puts ("b " + b);
  STRING c = fgets (stdin, 0); puts ("c " + c);
  STRING d = fgets (fd, 0); puts ("d " + d);
  STRING e = fgets (fd, 0), f = fgets (stdin, 0);
  puts ("end" + REPR 10)
END
"""
PING = """BEGIN
  INT w = fcreate (getenv ("QPIPE"), 8r644);
  VOID (fputs (w, "ping" + REPR 10));
  INT r = fopen (getenv ("PIPE"), file_o_rdonly);
  puts ("got " + fgets (r, 0));
  VOID (fclose (w)); STRING e = fgets (r, 0);
  puts ("end" + REPR 10)
END
"""
PING_FIRST = """BEGIN
  INT r = fopen (getenv ("PIPE"), file_o_rdonly);
  INT w = fcreate (getenv ("QPIPE"), 8r644);
  VOID (fputs (w, "ping" + REPR 10));
  puts ("got " + fgets (r, 0));
  VOID (fclose (w)); STRING e = fgets (r, 0);
  puts ("end" + REPR 10)
END
"""
PING_STDIN = """BEGIN
  INT w = fcreate (getenv ("QPIPE"), 8r644);
  VOID (fputs (w, "ping" + REPR 10));
  puts ("got " + fgets (stdin, 0));
  VOID (fclose (w)); STRING e = fgets (stdin, 0);
  puts ("end" + REPR 10)
END
"""
LONG_LINE = """BEGIN
  INT r = fopen (getenv ("PIPE"), file_o_rdonly);
  INT w = fcreate (getenv ("QPIPE"), 8r644);
  [1 : 70000] CHAR long; FOR i TO 70000 DO long[i] := "x" OD;
  VOID (fputs (w, long));
  puts ("got " + fgets (r, 0));
  VOID (fclose (w)); STRING e = fgets (r, 0);
  puts ("end" + REPR 10)
END
"""
REPORT_PING = """BEGIN
  FILE out, in;
  IF open (out, getenv ("QPIPE"), stand_out_channel) /= 0 THEN print (("not opened", new_line)) FI;
  put (out, ("ping", new_line));
  IF open (in, getenv ("PIPE"), stand_in_channel) /= 0 THEN print (("not opened", new_line)) FI;
  STRING s; get (in, (s, new_line));
  print (("got ", s, new_line));
  put (out, ("again", new_line)); flush (out);
  print (("flushed", new_line));
  put (out, ("last", new_line)); close (out);
  print (("end", new_line))
END
"""
OPEN_ALL = """BEGIN
  INT n := 0; BOOL more := TRUE;
  WHILE more DO INT fd = fopen ("/dev/null", file_o_rdonly); IF fd < 0 THEN more := FALSE ELSE n +:= 1 FI OD;
  puts ("opened " + whole (n, 0) + ", then errno " + whole (errno, 0) + REPR 10)
END
"""
TWO_FDS = """BEGIN
  STRING p = getenv ("PIPE");
  INT x = fopen (p, file_o_rdonly), y = fopen (p, file_o_rdonly);
  puts ("x " + fgets (x, 0));
  puts ("y " + fgets (y, 0));
  puts ("x " + fgets (x, 0));
  STRING e = fgets (x, 0), f = fgets (y, 0);
  puts ("end" + REPR 10)
END
"""
# the standard output is the file OUT, read through a descriptor of the program's own
STDOUT_READ = """BEGIN
  INT r = fopen (getenv ("OUT"), file_o_rdonly);
  STRING a = fgets (r, 0);
  print (("1111", new_line, "2222", new_line));
  STRING b = fgets (r, 0);
  print ("33");
  STRING c = fgets (r, 0);
  print (("|", new_line, "[", a[1 : 4], "] [", b[1 : 4], "] [", c[1 : 4], "]", new_line));
  VOID (fclose (r))
END
"""
DECODE = """BEGIN
  PROC show = (STRING what, STRING s) VOID:
    BEGIN STRING t := what; FOR i FROM LWB s TO UPB s DO t +:= " " + whole (ABS s[i], 0) OD; puts (t + REPR 10) END;
  STRING p = getenv ("BYTES");
  INT a = fopen (p, file_o_rdonly); show ("line", fgets (a, 0)); VOID (fclose (a));
  INT b = fopen (p, file_o_rdonly); STRING s := ""; BOOL more := TRUE;
  WHILE more DO STRING t = fgets (b, 1); IF UPB t < 1 THEN more := FALSE ELSE s +:= t FI OD;
  show ("one by one", s); VOID (fclose (b));
  INT c = fopen (p, file_o_rdonly); STRING u := ""; more := TRUE;
  WHILE more DO CHAR ch = fgetc (c); IF ch = eof_char THEN more := FALSE ELSE u +:= ch FI OD;
  show ("fgetc", u); VOID (fclose (c));
  FILE f; VOID (open (f, p, stand_in_channel)); STRING v; get (f, v); show ("get", v); close (f);
  show ("stdin", fgets (stdin, 0))
END
"""
LINES = """BEGIN
  FILE f; INT n := 0, chars := 0;
  IF open (f, getenv ("PIPE"), stand_in_channel) /= 0 THEN print (("not opened", new_line))
  ELSE on_logical_file_end (f, (REF FILE g) BOOL: GOTO finished);
       DO STRING s; get (f, (s, new_line)); n +:= 1; chars +:= UPB s OD;
  finished:
       print ((whole (n, 0), " ", whole (chars, 0), new_line)); close (f)
  FI
END
"""
WAIT = 20

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--stage1")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); s0 = os.path.join(os.path.abspath(a.build), "stage0")
    flags = ["--standard", os.path.join(tree, "rt/prelude/standard.a68"), "--gnu", "--standard", os.path.join(tree, "rt/prelude/ga68compat.a68")]
    if a.stage1:
        engines = [("the interpreter that PA/68 built", os.path.join(os.path.abspath(a.stage1), "pa68run"))]
    else:
        engines = [("the reference interpreter", os.path.join(s0, "pa68run")), ("through C", os.path.join(s0, "pa68crun")),
                   ("natively", os.path.join(s0, "pa68nrun")), ("on the interactive engine", os.path.join(s0, "pa68jrun"))]
    bad = []; tried = 0
    with tempfile.TemporaryDirectory(prefix="pipes-") as tmp:
        def write(name, text):
            path = os.path.join(tmp, name)
            with open(path, "w") as f: f.write(text)
            return path
        progs = {"fgets": write("gnu.a68", GNU), "fgetc": write("getc.a68", GETC), "get": write("report.a68", REPORT),
                 "par": write("par.a68", PAR), "par_open": write("par_open.a68", PAR_OPEN), "answer": write("answer.a68", ANSWER), "two": write("two.a68", TWO),
                 "lines": write("lines.a68", LINES), "mix": write("mix.a68", MIX), "prompt": write("prompt.a68", PROMPT),
                 "both": write("both.a68", BOTH), "ping": write("ping.a68", PING), "ping_first": write("ping_first.a68", PING_FIRST), "ping_stdin": write("ping_stdin.a68", PING_STDIN),
                 "long_line": write("long_line.a68", LONG_LINE), "open_all": write("open_all.a68", OPEN_ALL), "report_ping": write("report_ping.a68", REPORT_PING), "decode": write("decode.a68", DECODE), "two_fds": write("two_fds.a68", TWO_FDS), "stdout_read": write("stdout_read.a68", STDOUT_READ)}
        runs = [0]
        def dialogue(engine, prog, by_stdin, steps, workers=None):
            """the program on a pipe of the tool; steps: what to do, ("write", text) or ("wait", text): what failed, or None"""
            runs[0] += 1
            d = os.path.join(tmp, "run%d" % runs[0]); os.mkdir(d)
            qbox = []; qseen = [b""]
            env = dict(os.environ, TMPDIR=d)
            if workers: env["PA68_WORKERS"] = workers
            if by_stdin:
                env["PIPE"] = "/dev/stdin"
                if any(kind in ("qwait", "qend") for kind, _ in steps):   # a named pipe, which the program writes
                    q = os.path.join(d, "q"); os.mkfifo(q); env["QPIPE"] = q
                    threading.Thread(target=lambda: qbox.append(open(q, "rb", buffering=0)), daemon=True).start()
                p = limited.watched(subprocess.Popen([engine] + flags + [prog], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                     env=env, cwd=d, start_new_session=True))
                peer = p.stdin
            else:
                path = os.path.join(d, "pipe"); os.mkfifo(path); env["PIPE"] = path
                if any(kind in ("qwait", "qend") for kind, _ in steps):   # a second named pipe, which the program writes
                    q = os.path.join(d, "q"); os.mkfifo(q); env["QPIPE"] = q
                    threading.Thread(target=lambda: qbox.append(open(q, "rb", buffering=0)), daemon=True).start()
                p = limited.watched(subprocess.Popen([engine] + flags + [prog], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                     env=env, cwd=d, start_new_session=True))
                def open_peer(limit):
                    box = []
                    opener = threading.Thread(target=lambda: box.append(open(path, "wb")), daemon=True); opener.start()
                    opener.join(limit)
                    if not box:
                        try: fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK); opener.join(5); os.close(fd)   # (so that the opener ends)
                        except OSError: pass
                        return None
                    return box[0]
                # the peer opens at once (the engines that compile first take their time before their open), or at an "open" step
                peer = "later" if ("open", "") in steps else open_peer(300)
            seen = b""; failed = None
            def qwait(text, limit, to_end):
                t1 = time.time()
                while not qbox:
                    if time.time() - t1 > limit: return False
                    time.sleep(0.05)
                while to_end or text.encode() not in qseen[0]:
                    left = limit - (time.time() - t1)
                    if left <= 0: return False
                    r, _, _ = select.select([qbox[0]], [], [], left)
                    if not r: return False
                    chunk = os.read(qbox[0].fileno(), 65536)
                    if not chunk: break
                    qseen[0] += chunk
                return qseen[0] == text.encode() if to_end else True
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
            if peer is None: failed = "the program never opened the pipe"
            else:
                try:
                    first = True
                    for kind, text in steps:
                        if kind == "open":
                            peer = open_peer(WAIT)
                            if peer is None: failed = "the program did not open the pipe within %d s" % WAIT; break
                        elif kind == "write": peer.write(text.encode()); peer.flush()
                        elif kind == "close": peer.close()
                        elif kind in ("qwait", "qend"):
                            if not qwait(text, WAIT, kind == "qend"):
                                failed = "the pipe the program writes had %r where %r was wanted within %d s" % (qseen[0][:60], text, WAIT); break
                        elif not wait_for(text, (300 if first and by_stdin else WAIT)):
                            failed = "%r did not come within %d s (it came at the end of the pipe or not at all)" % (text, WAIT); break
                        if kind == "wait": first = False
                except BrokenPipeError: failed = "the program closed the pipe"
            try: os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait(); err = p.stderr.read().decode(errors="replace").strip()
            why = limited.verdict(p)
            if why: failed = "ended for its memory: " + why
            if failed: failed += "; the output was %r%s" % (seen.decode(errors="replace")[:100], ("; the standard error ends %r" % err[-160:]) if err else "")
            if a.show: print("  %s" % (failed or "ok"))
            return failed
        lines = ["one\n", "two\n", "three\n"]
        line_steps = [s for l in lines for s in (("write", l), ("wait", "got " + l))] + [("close", ""), ("wait", "end\n")]
        jobs = []
        for what, engine in engines:
            for how, key in (("fgets (fd, 0) of the GNU layer", "fgets"), ("fgetc of the GNU layer", "fgetc"), ("get on a stream", "get")):
                jobs.append(("%s, a named pipe read by %s" % (what, how), engine, progs[key], False,
                             line_steps + ([("wait", "seek -1 29\n")] if key == "fgets" else []), None))
            for how, key in (("fgets (fd, 0) of the GNU layer", "fgets"), ("get on a stream", "get")):
                jobs.append(("%s, the standard input by its name, a pipe, read by %s" % (what, how), engine, progs[key], True, line_steps, None))
            jobs.append(("%s, a prompt that is no line, then the standard input by its name" % what, engine, progs["prompt"], True,
                         [("wait", "ask? "), ("write", "one\n"), ("wait", "got one\n"), ("close", ""), ("wait", "end\n")], None))
            jobs.append(("%s, the standard input through descriptor 0 and by its name in turns" % what, engine, progs["both"], True,
                         [("write", "1\n2\n"), ("wait", "a 1\n"), ("wait", "b 2\n"), ("write", "3\n4\n"), ("wait", "c 3\n"), ("wait", "d 4\n"), ("close", ""), ("wait", "end\n")], None))
            jobs.append(("%s, a named pipe made by fcreate written, the answer read from another" % what, engine, progs["ping"], False,
                         [("qwait", "ping\n"), ("write", "pong\n"), ("wait", "got pong\n"), ("close", ""), ("wait", "end\n")], None))
            jobs.append(("%s, a named pipe made by fcreate written while the pipe of the answer is open already" % what, engine, progs["ping_first"], False,
                         [("qwait", "ping\n"), ("write", "pong\n"), ("wait", "got pong\n"), ("close", ""), ("wait", "end\n")], None))
            jobs.append(("%s, a named pipe made by fcreate written, the answer read from the standard input" % what, engine, progs["ping_stdin"], True,
                         [("qwait", "ping\n"), ("write", "pong\n"), ("wait", "got pong\n"), ("close", ""), ("wait", "end\n")], None))
            jobs.append(("%s, a line of 70 000 characters without its end written to a named pipe, the answer read from a pipe opened before" % what,
                         engine, progs["long_line"], False, [("qwait", "x" * 65537), ("write", "pong\n"), ("wait", "got pong\n"), ("close", ""), ("wait", "end\n")], None))
            jobs.append(("%s, a named pipe opened by the Report on the stand out channel, put and flushed" % what, engine, progs["report_ping"], False,
                         [("qwait", "ping\n"), ("write", "pong\n"), ("wait", "got pong\n"), ("wait", "flushed\n"), ("qwait", "ping\nagain\n"), ("close", ""),
                          ("wait", "end\n"), ("qend", "ping\nagain\nlast\n")], None))
            jobs.append(("%s, two descriptors of one named pipe read in turns" % what, engine, progs["two_fds"], False,
                         [("write", "1\n2\n3\n"), ("wait", "x 1\n"), ("wait", "y 2\n"), ("wait", "x 3\n"), ("close", ""), ("wait", "end\n")], None))
            if not a.stage1 and engine.endswith(("pa68crun", "pa68nrun", "pa68jrun")):
                for workers in ("1", "4"):
                    jobs.append(("%s with %s worker(s), a constituent reads a named pipe while the other writes a tick" % (what, workers), engine, progs["par"], False,
                                 [("wait", "tick\n"), ("write", "one\n"), ("wait", "got one\n"), ("close", ""), ("wait", "end\n")], workers))
                    jobs.append(("%s with %s worker(s), a constituent opens a named pipe while the other writes a tick" % (what, workers), engine, progs["par_open"], False,
                                 [("wait", "tick\n"), ("open", ""), ("write", "one\n"), ("wait", "got one\n"), ("close", ""), ("wait", "end\n")], workers))
                    jobs.append(("%s with %s worker(s), two constituents read one descriptor of a named pipe that a third writes" % (what, workers), engine, progs["two"], False,
                                 [("wait", "A one\n"), ("wait", "B two\n"), ("wait", "end\n"), ("close", "")], workers))
        from concurrent.futures import ThreadPoolExecutor
        threading.stack_size(4 << 20)
        with ThreadPoolExecutor(max_workers=8) as ex:
            for (what, *_), failed in zip(jobs, ex.map(lambda j: dialogue(*j[1:]), jobs)):
                tried += 1
                if failed: bad.append("%s: %s" % (what, failed))
        if not a.stage1:   # a program that writes to a pipe and then reads a file for the answer: the line goes out before the read
            for what, wrapper in (("natively", "pa68nc"), ("through C", "pa68cc")):
                exe = os.path.join(tmp, "answer_" + wrapper); answer = os.path.join(tmp, "answer_%s.txt" % wrapper); open(answer, "w").close()
                tried += 1
                r = limited.run_limited([os.path.join(s0, wrapper)] + flags + [progs["answer"], "-o", exe], 600, cwd=tmp, env=dict(os.environ, TMPDIR=tmp))
                if r.returncode != 0: bad.append("%s, the program that asks through a pipe is not compiled: status %s %s" % (what, r.returncode, r.stderr[-300:])); continue
                from_r, from_w = os.pipe()
                os.dup2(from_w, 41, inheritable=True)
                child = limited.watched(subprocess.Popen([exe], env=dict(os.environ, TMPDIR=tmp, ANSWER=answer), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                         stderr=subprocess.PIPE, pass_fds=(41,), start_new_session=True))
                os.close(from_w); os.close(41)
                ready, _, _ = select.select([from_r], [], [], WAIT)
                asked = os.read(from_r, 64) if ready else b""
                if asked == b"ping\n":
                    with open(answer, "a") as f: f.write("pong\n")
                try: out, err = child.communicate(timeout=WAIT)
                except subprocess.TimeoutExpired: os.killpg(child.pid, signal.SIGKILL); out, err = child.communicate()
                os.close(from_r)
                if asked != b"ping\n" or out != b"answer pong\n":
                    bad.append("%s, a line written to a pipe and a file read for the answer: the pipe had %r within %d s, the program wrote %r (the line was held while the program read a file?)"
                               % (what, asked, WAIT, out[:60]))
        # the standard output is a file read through another descriptor
        for what, engine in engines:
            tried += 1
            d = tempfile.mkdtemp(dir=tmp); out = os.path.join(d, "out.txt")
            with open(out, "w") as f: f.write("aaaa\nbbbb\ncccc\ndddd\neeee\nffff\ngggg\n")
            with open(out, "r+b") as o:   # (read and written, not made empty: the shell's 1<>)
                p = limited.watched(subprocess.Popen([engine] + flags + [progs["stdout_read"]], stdin=subprocess.DEVNULL, stdout=o, stderr=subprocess.PIPE,
                                                     cwd=d, env=dict(os.environ, TMPDIR=d, OUT=out), start_new_session=True))
                try: _, err = p.communicate(timeout=300)
                except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); _, err = p.communicate()
            want = "1111\n2222\n33|\n[aaaa] [2222] [33cc]\n"
            got = open(out).read(); err = err.decode(errors="replace").strip()
            if p.returncode != 0 or got != want:
                bad.append("%s, the standard output's file read through another descriptor: status %s, the file holds %r where %r is expected%s"
                           % (what, p.returncode, got[:80], want, ("; the standard error ends %r" % err[-160:]) if err else ""))
        # bytes that are no UTF-8, read by every way (X219: the bootstrap stage's interpreter too)
        raw = b"\xe9t\xe2\x82A\xc0\xaf\xed\xa0\x80\x80B\xf0\x9f\x98\n"
        codes = " ".join(str(ord(ch)) for ch in raw.decode("utf-8", errors="replace"))
        want = "".join("%s %s\n" % (w, codes if w != "get" else codes[:codes.rindex(" ")]) for w in ("line", "one by one", "fgetc", "get", "stdin"))
        for what, engine in engines:
            tried += 1
            d = tempfile.mkdtemp(dir=tmp); path = os.path.join(d, "bytes.txt")
            with open(path, "wb") as f: f.write(raw)
            with open(path, "rb") as given:   # (the same bytes as the standard input)
                p = limited.watched(subprocess.Popen([engine] + flags + [progs["decode"]], stdin=given, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                     cwd=d, env=dict(os.environ, TMPDIR=d, BYTES=path), start_new_session=True))
                try: out, err = p.communicate(timeout=300)
                except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); out, err = p.communicate()
            out = out.decode(errors="replace")
            if p.returncode != 0 or out != want:
                bad.append("%s, bytes that are no UTF-8: status %s, written %r where %r is expected%s" % (what, p.returncode, out[:200], want[:200],
                           ("; the standard error ends %r" % err.decode(errors="replace")[-160:]) if err else ""))
        # a program opens until it is refused, under a limit of 64 descriptors
        import re, resource
        for what, engine in engines:
            tried += 1
            d = tempfile.mkdtemp(dir=tmp)
            r = limited.run_limited([engine] + flags + [progs["open_all"]], 300, cwd=d, env=dict(os.environ, TMPDIR=d),
                                    preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64)))
            m = re.fullmatch(r"opened (\d+), then errno 24\n", r.stdout)
            if r.returncode != 0 or not m or not 40 <= int(m.group(1)) <= 61:
                bad.append("%s, descriptors opened until refused under a limit of 64: status %s, written %r%s" % (what, r.returncode, r.stdout[:80],
                           ("; the standard error ends %r" % r.stderr[-160:]) if r.stderr else ""))
        # a session reads its next line by the name /dev/stdin
        if not a.stage1:
            session = ["INT fd = fopen (\"/dev/stdin\", file_o_rdonly)\n", "print ((fgets (fd, 0)))\n", "the line read by name\n",
                       "print ((\"end\", new_line))\n"]
            for what, more in (("the compiled session", ["--native"]), ("the interpreting session", [])):
                tried += 1
                d = tempfile.mkdtemp(dir=tmp)
                p = limited.watched(subprocess.Popen([os.path.join(s0, "pa68i")] + more + flags, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                     stderr=subprocess.STDOUT, cwd=d, env=dict(os.environ, TMPDIR=d), start_new_session=True))
                try: out, _ = p.communicate("".join(session).encode(), timeout=300)
                except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); out, _ = p.communicate()
                out = out.decode(errors="replace")
                if p.returncode != 0 or "the line read by name" not in out or "end" not in out:
                    bad.append("%s, the next line read by the name /dev/stdin: status %s, written %r" % (what, p.returncode, out[-200:]))
        if not a.stage1:   # the lines of a session's file between two inputs
            for what, more in (("the compiled session", ["--native"]), ("the interpreting session", [])):
                tried += 1
                d = tempfile.mkdtemp(dir=tmp); path = os.path.join(d, "lines.txt"); seen = []
                p = limited.watched(subprocess.Popen([os.path.join(s0, "pa68i")] + more + flags, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                     stderr=subprocess.STDOUT, cwd=d, env=dict(os.environ, TMPDIR=d), start_new_session=True))
                def there(): return open(path).read() if os.path.exists(path) else ""
                p.stdin.write(b'FILE f; VOID (establish (f, "%s", stand_out_channel, 0, 0, 0)); put (f, ("line", new_line, "half"))\n' % path.encode()); p.stdin.flush()
                until = time.monotonic() + 120
                while "\n" not in there() and time.monotonic() < until and p.poll() is None: time.sleep(0.05)
                time.sleep(0.3); between = there()
                try: out, _ = p.communicate(b'backspace (f); put (f, "ve")\n', timeout=300)
                except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); out, _ = p.communicate()
                if p.returncode != 0 or between != "line\n" or there() != "line\nhalve":
                    bad.append("%s, a file's lines between two inputs and at the end: status %s, the file held %r and holds %r; written %r" % (
                        what, p.returncode, between, there(), out.decode(errors="replace")[-200:]))
                program = os.path.join(d, "one.a68"); os.remove(path) if os.path.exists(path) else None
                with open(program, "w") as g: g.write('BEGIN FILE f; VOID (establish (f, "%s", stand_out_channel, 0, 0, 0)); put (f, "half") END\n' % path)
                r = limited.run_limited([os.path.join(s0, "pa68i")] + more + flags + [program], 300, cwd=d, env=dict(os.environ, TMPDIR=d))
                if r.returncode != 0 or there() != "half":
                    bad.append("%s, a program given as a file: status %s, the file holds %r; written %r" % (what, r.returncode, there(), (r.stdout + r.stderr)[-200:]))
        if not a.stage1:   # two constituents read one descriptor of a named pipe that the tool writes, many times
            for what, wrapper in (("natively", "pa68nc"), ("through C", "pa68cc")):
                exe = os.path.join(tmp, "mix_" + wrapper)
                r = limited.run_limited([os.path.join(s0, wrapper)] + flags + [progs["mix"], "-o", exe], 600, cwd=tmp, env=dict(os.environ, TMPDIR=tmp))
                if r.returncode != 0: tried += 1; bad.append("%s, the program of the mixed reads is not compiled: status %s %s" % (what, r.returncode, r.stderr[-300:])); continue
                def mixed(workers, i):
                    d = tempfile.mkdtemp(dir=tmp); path = os.path.join(d, "pipe"); os.mkfifo(path)
                    def write_lines():   # (its open waits for the program's)
                        try:
                            with open(path, "wb", buffering=0) as f:
                                for _ in range(400):
                                    line = b"x" * 1500 + b"\n"
                                    while line: line = line[f.write(line):]
                        except OSError: pass   # (the program has ended before: its status and its sums say how)
                    writer = threading.Thread(target=write_lines, daemon=True); writer.start()
                    r = limited.run_limited([exe], 120, cwd=d, env=dict(os.environ, TMPDIR=d, PIPE=path, PA68_WORKERS=workers))
                    if writer.is_alive(): os.close(os.open(path, os.O_RDONLY | os.O_NONBLOCK)); writer.join(10)   # (a program that never opened the pipe leaves the writer waiting)
                    if r.returncode != 0 or r.stdout != "all 600400 newlines 400\n":
                        return "%s with %s worker(s), run %d of the mixed reads of one named pipe: status %s, written %r%s" % (
                            what, workers, i, r.returncode, r.stdout[:60], ("; the standard error ends %r" % r.stderr[-160:]) if r.stderr else "")
                    return None
                runs_of = [(w, i) for w in ("1", "4", "128") for i in range(12)]
                with ThreadPoolExecutor(max_workers=8) as ex:
                    for failed in ex.map(lambda wi: mixed(*wi), runs_of):
                        tried += 1
                        if failed: bad.append(failed)
        if not a.stage1:   # the reader keeps a window, not the file
            exe = os.path.join(tmp, "lines"); peak = os.path.join(tmp, "peak")
            r = limited.run_limited([os.path.join(s0, "pa68nc")] + flags + [progs["lines"], "-o", exe], 600, cwd=tmp, env=dict(os.environ, TMPDIR=tmp))
            text = os.path.join(tmp, "lines.txt"); n = 1500000; line = "a line of forty-two characters to be read."
            with open(text, "w") as f: f.write((line + "\n") * n)
            tried += 1
            if r.returncode != 0: bad.append("the program that reads a file line by line is not compiled natively: status %s %s" % (r.returncode, r.stderr[-300:]))
            else:
                cost = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cost.py")
                r = limited.run_limited([sys.executable, cost, "--measure", peak, exe], 120, cwd=tmp, env=dict(os.environ, TMPDIR=tmp, PIPE=text))
                held = int(open(peak).read()) // 1024 if os.path.exists(peak) else -1
                if a.show: print("  a file of %d lines natively: status %s, %d MB at the most" % (n, r.returncode, held))
                want = "%d %d" % (n, n * len(line))
                if r.returncode != 0 or r.stdout.strip() != want:
                    bad.append("a file of %d lines read natively: status %s, written %r where %r is expected" % (n, r.returncode, r.stdout.strip()[:40], want))
                elif held > 64:
                    bad.append("a file of %d lines (%d MB) read natively held %d MB at the most; the bound is 64 MB (the reader keeps the file?)" % (n, n * (len(line) + 1) >> 20, held))
    for b in bad: print("PIPES FAIL " + b)
    print("pipes: %d runs of programs that read pipes given by their names, %d failed" % (tried, len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
