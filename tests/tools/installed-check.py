#!/usr/bin/env python3
"""installed-check.py --tool EXE --repo DIR

The standard environment as a tool finds it (X134, D79): beside its own directory, ../share/pa68/prelude/standard.a68,
the directory being that of the program's file as the system names it (links resolved).  EXE is an engine that runs a
program's file: pa68run of the bootstrap stage and of stage 1, so that both variants of HOSTTEXT's own_program are
tried (the bootstrap one through src/sysio/wholefile.c, PA/68's through readlink).

  1. a copy of the tool with no installation beside it says where it looked and ends with the status 2, writing
     nothing on the standard output;
  2. a copy in a directory whose name goes beyond ASCII (an o with two dots, a blank, a snowman), with an
     installation beside it (share/pa68/prelude and share/pa68/lib, links to the tree's rt/prelude and rt/lib), runs a
     program; so does a link to it from elsewhere (the link's place is not the installation's); it finds a module of
     the library beside its standard prelude; with --gnu it takes the GNU names too;
  3. (X268) given --pa68-record alone, a tool that PA/68 built answers as every program of it does, with the record under
     which it was made itself (spec/observability.md O-4.2), and one of the bootstrap stage, which has none, refuses the
     switch; both refuse it before a file."""
import argparse, os, shutil, sys, tempfile
from limited import run_limited, tool_crashed, flake, report_flakes

PROGRAM = "BEGIN print ((whole (6 * 7, 0), newline)) END\n"
LIBRARY = 'ACCESS TEXTS BEGIN print ((whole (find_text ("a needle", "needle"), 0), newline)) END\n'
GNU = 'BEGIN puts ("gnu") END\n'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True); ap.add_argument("--repo", required=True)
    a = ap.parse_args()
    tool, repo = os.path.abspath(a.tool), os.path.abspath(a.repo); name = os.path.basename(tool)
    scratch = tempfile.mkdtemp(prefix="installed-")
    env = dict(os.environ, TMPDIR=scratch)
    bad = []; tried = 0
    def run(cmd):
        nonlocal tried
        tried += 1
        p = run_limited(cmd, 300, cwd=scratch, env=env, input="")
        if tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
            flake(" ".join(cmd[-2:]), p.stderr); p = run_limited(cmd, 300, cwd=scratch, env=env, input="")
        return p
    try:
        for file, text in (("program.a68", PROGRAM), ("library.a68", LIBRARY), ("gnu.a68", GNU)):
            open(os.path.join(scratch, file), "w").write(text)
        # ---- 1. no installation beside it ----
        alone = os.path.join(scratch, "alone", "bin"); os.makedirs(alone); shutil.copy2(tool, alone)
        p = run([os.path.join(alone, name), "program.a68"])
        looked = os.path.join(scratch, "alone", "share", "pa68", "prelude", "standard.a68")
        if p.returncode != 2 or p.stdout or ("%s: no standard environment: %s is not there" % (name, looked)) not in p.stderr:
            bad.append("a copy with no installation beside it: status %s, %r %r (status 2 and the place it looked at are expected)"
                       % (p.returncode, p.stdout[:40], p.stderr.strip()[:240]))
        # ---- 2. an installation beside it, in a directory beyond ASCII ----
        home = os.path.join(scratch, "jörg ☃")
        os.makedirs(os.path.join(home, "bin")); os.makedirs(os.path.join(home, "share", "pa68"))
        installed = os.path.join(home, "bin", name); shutil.copy2(tool, installed)
        os.symlink(os.path.join(repo, "rt", "prelude"), os.path.join(home, "share", "pa68", "prelude"))
        os.symlink(os.path.join(repo, "rt", "lib"), os.path.join(home, "share", "pa68", "lib"))
        link = os.path.join(scratch, "linked"); os.symlink(installed, link)
        for how, cmd, want in (("in a directory beyond ASCII", [installed, "program.a68"], "42"),
                               ("through a link from elsewhere", [link, "program.a68"], "42"),
                               ("with a module of the library beside its standard prelude", [installed, "library.a68"], "3"),
                               ("with --gnu, the GNU names", [installed, "--gnu", "gnu.a68"], "gnu")):
            p = run(cmd)
            if p.returncode != 0 or p.stdout.strip() != want or p.stderr.strip():
                bad.append("a copy %s: status %s, %r %r (%s is expected)" % (how, p.returncode, p.stdout[:40], p.stderr.strip()[:240], want))
        # ---- 3. the record ----
        made = b"record unit program\0" in open(tool, "rb").read()
        for cmd, answers in (([installed, "--pa68-record"], made), ([installed, "--pa68-record", "program.a68"], False)):
            p = run(cmd)
            told = p.returncode == 0 and p.stdout.startswith("record unit program\nrecord manifest ") and p.stdout.count("\n") == 8 and not p.stderr
            refused = p.returncode == 2 and not p.stdout and "unknown switch --pa68-record" in p.stderr
            if not (told if answers else refused):
                bad.append("%s: status %s, %r %r (%s is expected)" % (" ".join(cmd[1:]), p.returncode, p.stdout[:60], p.stderr.strip()[:160], "its record" if answers else "a refusal"))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    report_flakes()
    for b in bad: print("INSTALLED FAIL %s: %s" % (name, b))
    print("installed: %s, %d runs: %d failures" % (tool, tried, len(bad)))
    return 1 if bad else 0

sys.exit(main())
