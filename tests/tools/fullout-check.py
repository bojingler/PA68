#!/usr/bin/env python3
"""fullout-check.py --build BUILD [--tree DIR] [--stage1 DIR]

A program whose output cannot be written receives the system's error (X121, decision D73: "A program whose output
cannot be written because of a "disk full error" shall receive this exact error").  The standard output of a program
is a device without space (/dev/full, which takes nothing and answers ENOSPC, "No space left on device"), and each
program fails with the status 1 and `F-transput: the standard output cannot be written: No space left on device` on
the standard error:

  line     prints a line, then a line on the    the reference interpreter of the bootstrap stage writes every line
           standard error                       at its end and fails at that write, in the prelude (the line on the
                                                standard error never comes); the compiled engines hold the finished
                                                lines of a descriptor that is no terminal and fail at the end of the
                                                run (`pa68: error F-transput: ...`)
  open     prints a text without a new line     the same at the end (the unfinished line is the last thing written)
  long     prints 100 KB, then a line on the    fails at the write the system refused (the compiled engines write a
           standard error                       block at 64 KiB): the line on the standard error never comes
  read     a line, a read of the standard       the compiled engines write the held line before the read, the system
           input, a line, the standard error    refuses it there, and the program is told at its next write of the
                                                standard output: the line on the standard error never comes
  call     the same with a call of a C          the same (held lines are written before a C function is called)
           function in place of the read
  prompt   a text without a new line, a read,   the same for an unfinished line (it is written before the standard
           a text, the standard error           input is read); not at the interpreter PA/68 built, which holds its
                                                own output (it fails at its end)
  stderr   a text without a new line, a line    the same: the unfinished line is written before anything goes to
           on the standard error, a line, the   the standard error, refused there, and told at the next write
           standard error again
  gnu      two lines by the POSIX layer's puts  at the end (puts says nothing of a held line)
  exit     the same, ended by the layer's exit  the same (that exit is an end of the run)
  same     a file made on the same device, a    the same at the end: a write to another descriptor of the same file
           line by puts, a line into the file,  writes the standard output's held lines first, the system refuses them
           the file closed                      there (the file's own close says so to the program, which ignores it)
  flush    a text without a new line, flush,    the refusal at the flush (X145): the text is written there, the
           a line on the standard error         system refuses it, and the line on the standard error never comes
  stops    a parallel clause: one constituent   the same: the end of the run that a stop makes while a function is
           in a C function that may wait, the   out (the native engine, the interactive engine), or at the write
           other prints a line and stops
  fails    prints a text without a new line,    the failure's own (F-bounds, status 1) and no F-transput beside it:
           then fails with an index out of      the refusal of the text comes when the failure is written, and a run
           bounds                               that has failed keeps its failure
  nothing  writes nothing                       status 0 and nothing on the standard error

and each but the last once more with its standard output in a file: the status it has there (0, `fails` 1) and the
whole text, no F-transput.  And `long` a third time into a file that may not grow beyond sixteen bytes, with the
signal that the system sends with such a write in force, as a shell has it under a plain `ulimit -f` (X146): status
1 and `F-transput: the standard output cannot be written: File too large`, not the end by the signal (on the compiled
engines the program is compiled first and runs alone under the limit; not on the interactive engine, which compiles
in the process that runs the program).  The runs go side by side (--jobs, 16 by default), each in a directory of its own; the
findings are told in the order of the engines and the programs.  On every engine of the bootstrap stage: the reference interpreter, natively (also with
the optimiser), through C, the interactive engine.  With --stage1 DIR (make check-fp-stage1): the interpreter that
PA/68 built (its own output goes through its runtime, which holds the lines and fails at its end), and a tool that
PA/68 built, DIR/pa68lex, whose dump has no other way of telling a full standard output (it ended with 0 until X121)."""
import argparse, os, resource, signal, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import limited
from limited import run_limited

PROGRAMS = {   # name: (text, the lines in a file, the status there)
    "line": ('BEGIN print (("a line", new_line)); VOID (fputs (stderr, "after the lines" + REPR 10)) END\n', 1, 0),
    "open": ('BEGIN print ("a text without a new line at the end") END\n', 1, 0),
    "long": ('BEGIN\n  FOR k TO 2000 DO print (("a line of fifty characters ............................", new_line)) OD;\n'
             '  VOID (fputs (stderr, "after the lines" + REPR 10))\nEND\n', 2000, 0),
    "read": ('BEGIN\n  print (("a line", new_line));\n  STRING got = fgets (stdin, 1);\n  print (("another line", new_line));\n'
             '  VOID (fputs (stderr, "after the lines" + REPR 10))\nEND\n', 2, 0),
    "call": ('BEGIN\n  PROC INT32 c_getpid = NEST C "getpid";\n  print (("a line", new_line));\n  INT32 pid = c_getpid;\n'
             '  print (("another line", new_line));\n  VOID (fputs (stderr, "after the lines" + REPR 10))\nEND\n', 2, 0),
    "prompt": ('BEGIN\n  print ("a prompt: ");\n  STRING got = fgets (stdin, 1);\n  print ("an answer");\n'
               '  VOID (fputs (stderr, "after the lines" + REPR 10))\nEND\n', 1, 0),
    "stderr": ('BEGIN\n  print ("a text");\n  VOID (fputs (stderr, "a note" + REPR 10));\n  print (("another line", new_line));\n'
               '  VOID (fputs (stderr, "after the lines" + REPR 10))\nEND\n', 1, 0),
    "gnu": ('BEGIN puts ("a line" + REPR 10); puts ("another" + REPR 10) END\n', 2, 0),
    "exit": ('BEGIN puts ("a line" + REPR 10); puts ("another" + REPR 10); posix_exit (0) END\n', 2, 0),
    "same": ('BEGIN\n  INT f = fcreate ("/dev/full", 8r644);\n  puts ("a line" + REPR 10);\n  INT n = fputs (f, "x" + REPR 10);\n'
             '  VOID (fclose (f))\nEND\n', 1, 0),
    "flush": ('BEGIN\n  print ("a text");\n  flush (stand_out);\n  VOID (fputs (stderr, "after the lines" + REPR 10))\nEND\n', 1, 0),
    "stops": ('BEGIN\n  PROC (BITS32) INT32 c_usleep = NEST BLOCKING C "usleep";\n'
              '  PAR (VOID (c_usleep (SHORT 16r30000)), (print (("a line", new_line)); stop))\nEND\n', 1, 0),
    "fails": ('BEGIN\n  [1 : 2] INT a; INT i := 3;\n  print ("a text");\n  a[i] := 1\nEND\n', 1, 1),
}
NOTHING = 'BEGIN SKIP END\n'
WANT = "F-transput: the standard output cannot be written: No space left on device"
AFTER = "after the lines"
BIG = "F-transput: the standard output cannot be written: File too large"
def sixteen():
    """for the program alone: no file grows beyond sixteen bytes, and the signal of such a write in force (X146)"""
    resource.setrlimit(resource.RLIMIT_FSIZE, (16, 16)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGXFSZ, signal.SIG_DFL)

def stops(name, kind):
    """whether the program goes no further than the refused write (its line on the standard error never comes)"""
    return {"line": kind == "s0i", "long": True, "read": True, "call": True, "prompt": kind != "s1i", "stderr": True, "flush": True}.get(name, False)

def judge(name, kind, p):
    """what is wrong with the run of the program with its standard output a device without space, or None"""
    if name == "fails":
        if p.returncode != 1 or "F-bounds" not in p.stderr or "F-transput" in p.stderr:
            return "status 1 and the failure F-bounds alone are expected"
        return None
    if p.returncode != 1 or WANT not in p.stderr:
        return "status 1 and `%s` are expected" % WANT
    if stops(name, kind) and AFTER in p.stderr:
        return "the line on the standard error must never come"
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--stage1")
    ap.add_argument("--jobs", type=int, default=16)
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); s0 = os.path.join(os.path.abspath(a.build), "stage0")
    flags = ["--standard", os.path.join(tree, "rt/prelude/standard.a68"), "--gnu", "--standard", os.path.join(tree, "rt/prelude/ga68compat.a68")]
    if not os.path.exists("/dev/full"):
        print("fullout: not tried: this system has no /dev/full"); sys.exit(0)
    bad = []; tried = 0
    with tempfile.TemporaryDirectory(prefix="fullout-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        progs = {}
        for name, text in [(n, t[0]) for n, t in PROGRAMS.items()] + [("nothing", NOTHING)]:
            progs[name] = os.path.join(tmp, name + ".a68")
            with open(progs[name], "w") as f: f.write(text)
        def run(cmd, out, here=None, limit=None):
            """the command with its standard output the file out (a path), its standard input nothing (the shell puts
            the output there: the tool's own pipe is the standard error's alone then), in the directory here (its
            TMPDIR too; the scratch directory where none is given)"""
            here = here or tmp
            shell = ["sh", "-c", 'exec "$0" "$@" > "$FULLOUT_TO" < /dev/null'] + cmd
            kw = dict(preexec_fn=limit) if limit else {}
            p = run_limited(shell, 300, cwd=here, env=dict(env, FULLOUT_TO=out, TMPDIR=here), **kw)
            if limited.tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
                limited.flake(os.path.basename(cmd[0]), p.stderr); p = run_limited(shell, 300, cwd=here, env=dict(env, FULLOUT_TO=out, TMPDIR=here), **kw)
            return p
        if a.stage1:
            s1 = os.path.abspath(a.stage1)
            engines = [("the interpreter that PA/68 built", [os.path.join(s1, "pa68run")] + flags, "s1i")]
        else:   # s0i: the reference interpreter of the bootstrap stage writes every line at its end; c: an engine that holds lines
            engines = [("the reference interpreter", [os.path.join(s0, "pa68run")] + flags, "s0i"),
                       ("the native engine", [os.path.join(s0, "pa68nrun")] + flags, "c"),
                       ("the native engine with the optimiser", [os.path.join(s0, "pa68nrun"), "--opt"] + flags, "c"),
                       ("the C path", [os.path.join(s0, "pa68crun")] + flags, "c"),
                       ("the interactive engine", [os.path.join(s0, "pa68jrun")] + flags, "c")]
        def case(job):
            """one program on one engine, in a directory of its own: the runs made and what is wrong"""
            what, cmd, kind, name = job
            here = tempfile.mkdtemp(prefix="run.", dir=tmp); found = []
            if name == "nothing":
                p = run(cmd + [progs["nothing"]], "/dev/full", here)
                if p.returncode != 0 or p.stderr.strip() != "":
                    found.append("%s, a program that writes nothing, the standard output a device without space: status %s and %r (0 and nothing are expected)"
                                 % (what, p.returncode, p.stderr.strip()[-160:]))
                return 1, found
            text, want_lines, want_status = PROGRAMS[name]
            p = run(cmd + [progs[name]], "/dev/full", here)
            wrong = judge(name, kind, p)
            if wrong:
                found.append("%s, %s, the standard output a device without space: status %s and %r (%s)"
                             % (what, name, p.returncode, p.stderr.strip()[-200:], wrong))
            out = os.path.join(here, "out.txt"); p = run(cmd + [progs[name]], out, here)
            lines = open(out, errors="replace").read().splitlines()
            if p.returncode != want_status or len(lines) != want_lines or "F-transput" in p.stderr:
                found.append("%s, %s, the standard output a file: status %s (%d expected), %d lines of %d, %r"
                             % (what, name, p.returncode, want_status, len(lines), want_lines, p.stderr.strip()[-160:]))
            if name == "long" and (kind != "c" or what in makers):   # (X146) a file that may not grow beyond sixteen bytes, the signal in force
                target = cmd + [progs[name]]
                if what in makers:   # (the limit is the program's alone: a wrapper that compiles would write its files under it)
                    exe = os.path.join(here, "long.exe")
                    q = run_limited(makers[what] + [progs[name], "-o", exe], 600, cwd=here, env=dict(env, TMPDIR=here))
                    if q.returncode != 0:
                        found.append("%s, %s: not compiled for the run under a limit (status %s)" % (what, name, q.returncode)); return 2, found
                    target = [exe]
                p = run(target, os.path.join(here, "small.txt"), here, limit=sixteen)
                if p.returncode != 1 or BIG not in p.stderr:
                    found.append("%s, %s, the standard output a file that may not grow beyond sixteen bytes, the signal in force: status %s and %r (status 1 and `%s` are expected)"
                                 % (what, name, p.returncode, p.stderr.strip()[-200:], BIG))
                return 3, found
            return 2, found
        # (X146) the compiled engines' programs that run under a limit are made first; the interactive engine compiles
        # in the process that runs the program, so a limit cannot be the program's alone there, and it is not tried so
        makers = {} if a.stage1 else {"the native engine": [os.path.join(s0, "pa68nc")] + flags,
                                       "the native engine with the optimiser": [os.path.join(s0, "pa68nc"), "--opt"] + flags,
                                       "the C path": [os.path.join(s0, "pa68cc")] + flags}
        jobs = [(what, cmd, kind, name) for what, cmd, kind in engines for name in list(PROGRAMS) + ["nothing"]]
        with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
            for n, found in pool.map(case, jobs):   # (in the order of the jobs)
                tried += n; bad += found
        if a.stage1:   # a tool that PA/68 built: its dump goes through its runtime
            lex = os.path.join(os.path.abspath(a.stage1), "pa68lex")
            p = run([lex, progs["line"]], "/dev/full"); tried += 1
            if p.returncode != 1 or WANT not in p.stderr:
                bad.append("the lexer that PA/68 built, its dump into a device without space: status %s and %r (status 1 and `%s` are expected)" % (p.returncode, p.stderr.strip()[-160:], WANT))
            out = os.path.join(tmp, "lex.txt"); p = run([lex, progs["line"]], out); tried += 1
            if p.returncode != 0 or os.path.getsize(out) == 0:
                bad.append("the lexer that PA/68 built, its dump into a file: status %s, %d bytes" % (p.returncode, os.path.getsize(out)))
    for b in bad: print("FULLOUT FAIL " + b)
    limited.report_flakes()
    print("fullout: %d runs of %s with the standard output a device without space, a file and a file that may not grow, %d findings"
          % (tried, "the interpreter and a tool that PA/68 built" if a.stage1 else "the engines of the bootstrap stage", len(bad)))
    sys.exit(1 if bad else 0)

main()
