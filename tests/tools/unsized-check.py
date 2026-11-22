#!/usr/bin/env python3
"""unsized-check.py --build BUILD [--tree DIR] [--stage1 DIR]

A file that tells no size, and a directory (X114).  Every tool read a file by its size and took for an empty
text, with the status 0 and not a word, whatever the system gives no size for: the standard input given by its
name when it is a pipe (`cat prog.a68 | pa68run /dev/stdin`, a process substitution of the shell), a named pipe, a
file of /proc; and a directory, whose bytes cannot be read.  The tools read through SYSIO's read_text_file, which
takes such a file to its end now and refuses a directory: `cannot read DIR: Is a directory`, with the status the
tool has for a file it cannot open.

Tried here, for each tool of the bootstrap stage that takes a program's file (the dump tools of the passes, the
neutralizer, the restyle tool's check, the reference interpreter, the session given a file, the compiler and the
run wrapper of the native engine), against what it does with a plain file of the same text (its standard output
and its status, the file's name taken out where the tool writes it):

  the text given as /dev/stdin, the standard input a pipe          the same output and status
  the text in a named pipe, written in two parts with a pause       the same output and status
  a directory                                                       the status of a file that is not there, and
                                                                    `cannot read DIR: Is a directory` as the last
                                                                    line of the standard error
and for the lexer's dump and the reference interpreter: a text of some 300 KB through the pipe (more than one
piece and more than the first block), the same as from a plain file; for the lexer's dump a file of /proc (it tells
the size 0 and has bytes: /proc/sys/kernel/ostype), the same as a plain file of its bytes; for the lexer's dump an
empty file (one token, the end); and for the reference interpreter the module finder with a directory of the
module's file name in the working directory: it is passed over and the file beside the program is found, as the
finder passed over such a directory before (its text was empty and defined nothing); and the reference
interpreter, whose fopen reads through the same routine, opens a file and a directory 200 times, closing each,
under a limit of 64 descriptors: every open is taken (what asks whether a descriptor is a directory leaves
nothing open); and the reference interpreter given six preludes and then a directory as its program, under a
limit of 8 descriptors: the directory is refused still (a copy of a descriptor left open by every file read
would fill the table, and the question whether the eighth file is a directory would go unanswered: an open
takes the lowest descriptor free, so the opens themselves go on).  And a program's book on the stand back channel (the prelude's `open`), of the standard input given by
its name when it is a pipe of some 70 KB (more than one piece of the prelude's reading, and its text growing): every
line is there, on the reference interpreter, natively and through C (the prelude read such a book by its size and
found it empty on the compiled engines).

With --stage1 DIR (make check-fp-stage1): the tools that PA/68 built, DIR/pa68lex, pa68ir, pa68run and pa68c,
the same ways (their reader is the runtime's, and the directory is asked of the C library)."""
import argparse, os, resource, sys, tempfile, threading, time
import limited
from limited import run_limited

PROGRAM = "BEGIN print ((whole (6 * 7, 0), new_line)) END\n"
LONG = ("BEGIN\n  COMMENT a long text: more than one piece of a pipe and more than the first block\n" +
        "".join("    line %05d of the comment, which the lexer skips and the interpreter too, to make the text long\n" % k for k in range(3000)) +
        "  COMMENT\n  print ((whole (6 * 7, 0), new_line))\nEND\n")
MODULE = "MODULE Finder =\nDEF\n  PUB INT answer = 42;\n  SKIP\nFED\n"
ACCESSOR = "ACCESS Finder BEGIN print ((whole (answer, 0), new_line)) END\n"
MANY = ("BEGIN INT taken := 0;\n  FOR k TO 200 DO\n    INT fd = fopen ((ODD k | \"%s\" | \"%s\"), file_o_rdonly);\n"
        "    IF fd >= 0 THEN taken +:= 1; VOID (fclose (fd)) FI\n  OD;\n  print ((whole (taken, 0), new_line))\nEND\n")

BOOK = ("BEGIN\n  FILE f; INT lines := 0; STRING last := \"\";\n"
        "  IF open (f, \"/dev/stdin\", stand_back_channel) = 0 THEN\n"
        "    on_logical_file_end (f, (REF FILE g) BOOL: GOTO finished);\n"
        "    DO STRING s; get (f, (s, new_line)); lines +:= 1; last := s OD;\n"
        "  finished:\n    print ((whole (lines, 0), \" \", last, new_line)); close (f)\n  FI\nEND\n")
BOOK_TEXT = "".join(("line %05d " % k).ljust(99, "x") + "\n" for k in range(1, 701))

def eight_descriptors():
    resource.setrlimit(resource.RLIMIT_NOFILE, (8, 8)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def few_descriptors():
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--stage1")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); s0 = os.path.join(os.path.abspath(a.build), "stage0")
    prelude = ["--standard", os.path.join(tree, "rt/prelude/standard.a68")]
    bad = []; tried = 0
    with tempfile.TemporaryDirectory(prefix="unsized-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        def run(cmd, text=None, cwd=None, limit=None):
            kw = dict(input=text) if text is not None else {}
            if limit: kw["preexec_fn"] = limit
            p = run_limited(cmd, 300, cwd=cwd or tmp, env=env, **kw)
            if limited.tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
                limited.flake(os.path.basename(cmd[0]), p.stderr); p = run_limited(cmd, 300, cwd=cwd or tmp, env=env, **kw)
            return p
        def plain(name, text):
            path = os.path.join(tmp, name)
            with open(path, "w") as f: f.write(text)
            return path
        def masked(out, path):   # the file's name taken out of what a tool writes
            return out.replace(path, "FILE").replace(os.path.basename(path), "FILE")
        fifos = [0]
        def through_fifo(cmd_of, text):
            """the tool on a named pipe that a thread writes the text into, in two parts with a pause between"""
            fifos[0] += 1; path = os.path.join(tmp, "fifo%d.a68" % fifos[0]); os.mkfifo(path)
            def writer():
                try:
                    with open(path, "w") as f:
                        f.write(text[: len(text) // 2]); f.flush(); time.sleep(0.2); f.write(text[len(text) // 2:])
                except OSError: pass
            t = threading.Thread(target=writer, daemon=True); t.start()
            p = run(cmd_of(path))
            if t.is_alive():   # the tool never opened the pipe: open it for reading, so that the writer ends
                try:
                    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK); t.join(5); os.close(fd)
                except OSError: pass
            return p, path
        out_dir = os.path.join(tmp, "out"); os.mkdir(out_dir)
        def tools_of(stage_dir, stage1):
            """(what is said of it, the command for a file NAME, whether it writes into a file -o, which texts)"""
            t = lambda name: os.path.join(stage_dir, name)
            if stage1:
                return [("pa68lex", lambda n: [t("pa68lex"), n], None, "long proc empty"),
                        ("pa68ir", lambda n: [t("pa68ir")] + prelude + [n], None, ""),
                        ("pa68run", lambda n: [t("pa68run")] + prelude + [n], None, "long many"),
                        ("pa68c natively", lambda n: [t("pa68c"), "--native"] + prelude + [n, "-o", os.path.join(out_dir, "s1.s")], os.path.join(out_dir, "s1.s"), "")]
            return [("pa68lex", lambda n: [t("pa68lex"), n], None, "long proc empty"),
                    ("pa68neutralize", lambda n: [t("pa68neutralize"), n], None, ""),
                    ("pa68restyle --check", lambda n: [t("pa68restyle"), "--check", "--modes", os.path.join(tree, "tools/restyle-modes.txt"), n], None, "quiet"),
                    ("pa68skel", lambda n: [t("pa68skel"), n], None, ""),
                    ("pa68parse", lambda n: [t("pa68parse"), n], None, ""),
                    ("pa68ir", lambda n: [t("pa68ir")] + prelude + [n], None, ""),
                    ("pa68run", lambda n: [t("pa68run")] + prelude + [n], None, "long finder many"),
                    ("pa68i given a file", lambda n: [t("pa68i")] + prelude + [n], None, ""),
                    ("pa68c natively", lambda n: [t("pa68c"), "--native"] + prelude + [n, "-o", os.path.join(out_dir, "s0.s")], os.path.join(out_dir, "s0.s"), ""),
                    ("pa68nrun", lambda n: [t("pa68nrun")] + prelude + [n], None, "")]
        stage_dir = os.path.abspath(a.stage1) if a.stage1 else s0
        what_stage = "the tool that PA/68 built" if a.stage1 else "the tool of the bootstrap stage"
        base = plain("plain.a68", PROGRAM); long_plain = plain("long.a68", LONG); empty = plain("empty.a68", "")
        directory = os.path.join(tmp, "a_directory.a68"); os.mkdir(directory)
        missing = os.path.join(tmp, "not_there.a68")
        def result(p, path, written):
            out = open(written).read() if written and os.path.exists(written) else ""
            if written and os.path.exists(written): os.remove(written)
            return (p.returncode, masked(p.stdout + out, path))
        for what, cmd_of, written, texts in tools_of(stage_dir, bool(a.stage1)):
            what = "%s %s" % (what_stage, what)
            want = result(run(cmd_of(base)), base, written); tried += 1
            if want[0] != 0 or (want[1] == "" and "quiet" not in texts):
                bad.append("%s on a plain file: status %s and %d characters of output (0 and a text are expected)" % (what, want[0], len(want[1])))
                continue
            # the standard input by its name, a pipe
            got = result(run(cmd_of("/dev/stdin"), PROGRAM), "/dev/stdin", written); tried += 1
            if got != want:
                bad.append("%s on /dev/stdin, a pipe: status %s and %r, where the plain file gives %s and %r" % (what, got[0], got[1][:80], want[0], want[1][:80]))
            # a named pipe
            p, path = through_fifo(cmd_of, PROGRAM); got = result(p, path, written); tried += 1
            if got != want:
                bad.append("%s on a named pipe: status %s and %r, where the plain file gives %s and %r" % (what, got[0], got[1][:80], want[0], want[1][:80]))
            # a directory: the status of a file that is not there, and the line
            gone = run(cmd_of(missing)); p = run(cmd_of(directory)); tried += 2
            last = p.stderr.strip().splitlines()[-1] if p.stderr.strip() else ""
            if gone.returncode in (0, None) or not isinstance(gone.returncode, int):
                bad.append("%s on a file that is not there: status %s (another than 0 is expected)" % (what, gone.returncode))
            elif p.returncode != gone.returncode or last != "cannot read %s: Is a directory" % directory:
                bad.append("%s on a directory: status %s and %r as the last line of the standard error (status %s, its status for a file that is not there, and `cannot read %s: Is a directory` are expected)"
                           % (what, p.returncode, last[:120], gone.returncode, os.path.basename(directory)))
            if "long" in texts:   # more than one piece and more than the first block
                want_long = result(run(cmd_of(long_plain)), long_plain, written)
                got = result(run(cmd_of("/dev/stdin"), LONG), "/dev/stdin", written); tried += 2
                if want_long[0] != 0 or got != want_long:
                    bad.append("%s on a text of %d characters through a pipe: status %s and %d characters of output, where the plain file gives %s and %d"
                               % (what, len(LONG), got[0], len(got[1]), want_long[0], len(want_long[1])))
            if "proc" in texts:
                proc = "/proc/sys/kernel/ostype"
                if os.path.exists(proc) and os.path.getsize(proc) == 0:
                    copy = plain("ostype.a68", open(proc).read())
                    want_proc = result(run(cmd_of(copy)), copy, written); got = result(run(cmd_of(proc)), proc, written); tried += 2
                    if got != want_proc or "1:1 eof" in got[1]:
                        bad.append("%s on %s (a file that tells the size 0): status %s and %r, where a plain file of its bytes gives %s and %r" % (what, proc, got[0], got[1][:80], want_proc[0], want_proc[1][:80]))
                else: print("unsized: not tried: a file of /proc that tells the size 0 (%s)" % proc)
            if "empty" in texts:
                got = result(run(cmd_of(empty)), empty, written); tried += 1
                if got[0] != 0 or got[1].split() != ["1:1", "eof"]:
                    bad.append("%s on an empty file: status %s and %r (0 and the end alone are expected)" % (what, got[0], got[1][:80]))
            if "finder" in texts:   # a directory named like the module's file in the working directory is passed over
                work = os.path.join(tmp, "work"); there = os.path.join(tmp, "there")
                for d in (work, there): os.makedirs(d, exist_ok=True)
                os.makedirs(os.path.join(work, "finder.a68"), exist_ok=True)
                with open(os.path.join(there, "finder.a68"), "w") as f: f.write(MODULE)
                with open(os.path.join(there, "accessor.a68"), "w") as f: f.write(ACCESSOR)
                p = run(cmd_of(os.path.join(there, "accessor.a68")), cwd=work); tried += 1
                if p.returncode != 0 or p.stdout != "42\n":
                    bad.append("%s, a module beside the program and a directory of its file's name in the working directory: status %s, %r and %r (0 and 42 are expected)"
                               % (what, p.returncode, p.stdout[:40], p.stderr.strip()[-120:]))
            if "many" in texts:   # a file and a directory opened and closed 200 times under 64 descriptors
                many = plain("many.a68", MANY % (base, directory))
                p = run(cmd_of(many)[:1] + prelude + ["--gnu", "--standard", os.path.join(tree, "rt/prelude/ga68compat.a68"), many], limit=few_descriptors); tried += 1
                if p.returncode != 0 or p.stdout != "200\n":
                    bad.append("%s, fopen of a file and of a directory 200 times under a limit of 64 descriptors: status %s, %r opens taken and %r (0 and 200 are expected)"
                               % (what, p.returncode, p.stdout.strip()[:20], p.stderr.strip()[-120:]))
                extra = []
                for k in range(1, 7):
                    extra += ["--prelude", plain("empty%d.a68" % k, "MODULE Empty%d = DEF SKIP FED\n" % k)]
                p = run(cmd_of(directory)[:1] + prelude + extra + [directory], limit=eight_descriptors); tried += 1
                last = p.stderr.strip().splitlines()[-1] if p.stderr.strip() else ""
                if p.returncode != gone.returncode or last != "cannot read %s: Is a directory" % directory:
                    bad.append("%s, six preludes and then a directory under a limit of 8 descriptors: status %s and %r (status %s and `cannot read %s: Is a directory` are expected)"
                               % (what, p.returncode, last[:120], gone.returncode, os.path.basename(directory)))
        # a program's book on the stand back channel of a pipe given by its name
        book = plain("book.a68", BOOK); want = "700 " + BOOK_TEXT.splitlines()[-1] + "\n"
        engines = [("the reference interpreter", os.path.join(stage_dir, "pa68run"))] + ([] if a.stage1 else [("the native engine", os.path.join(s0, "pa68nrun")), ("the C path", os.path.join(s0, "pa68crun"))])
        for what, engine in engines:
            p = run([engine] + prelude + [book], BOOK_TEXT); tried += 1
            if p.returncode != 0 or p.stdout != want:
                bad.append("%s %s, a book of the standard input given by its name, a pipe of %d characters: status %s and %r (0 and %r are expected) %s"
                           % ("stage 1," if a.stage1 else "stage 0,", what, len(BOOK_TEXT), p.returncode, p.stdout[:60], want[:30], p.stderr.strip()[-120:]))
    for b in bad: print("UNSIZED FAIL " + b)
    limited.report_flakes()
    print("unsized: %d runs of %s on files that tell no size, on a directory and on plain files, %d findings" % (tried, "the tools that PA/68 built" if a.stage1 else "the tools of the bootstrap stage", len(bad)))
    sys.exit(1 if bad else 0)

main()
