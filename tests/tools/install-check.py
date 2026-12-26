#!/usr/bin/env python3
"""install-check.py --build BUILD --programs "NAME ..." [--shipped "NAME ..."] [--make MAKE]

make install, and the installation used where the build and the tree are not (X135).  From the tree (the working
directory), `make install PREFIX=A` into a scratch directory outside the build and the tree; A is copied to B, in a directory whose name
goes beyond ASCII, and removed: the installation has moved.  Then, from a scratch working directory with B/bin first on
the PATH:

  1. no text file of B names the build directory or the tree (the programs of the bootstrap stage and the runtime's
     archives are left out: their debugging information names the sources they were compiled from), nor does a
     wrapper of the build directory; B holds the programs of the stage (PROGRAMS) and the wrappers, the runtime, and
     the standard environment, the library, the skill and the documents as the tree has them; the programs SHIPPED are
     the build's stage-1 ones (D108: the interpreter and the interactive engine PA/68 builds), byte for byte;
  2. the first program of the README by every way a user has: pa68nc and pa68cc (then the program), pa68nrun,
     pa68crun, pa68run, pa68jrun, an input to pa68i --native; a program that accesses a module of the library; a
     program written for GNU Algol 68 with --gnu; a wrapper through a link from elsewhere; --version of a tool
     and of a wrapper;
  3. where strace runs (ptrace may be refused): a compilation by pa68nc, the program it made, and pa68run on the
     library's program opened and executed no file under the build directory or the tree; else that is named as
     not tried."""
import argparse, glob, os, shlex, shutil, subprocess, sys, tempfile
from limited import run_limited, tool_crashed, flake, report_flakes

HELLO = 'BEGIN print (("Hello, world", newline)) END\n'
LIBRARY = 'ACCESS TEXTS BEGIN print ((whole (find_text ("a needle", "needle"), 0), newline)) END\n'
GNU = 'BEGIN puts ("gnu") END\n'
INPUT = "print ((whole (6 * 7, 0), newline))\n"
HINT = 'BEGIN print ((is_lower ("a"), newline)) END\n'
COLUMN = 'BEGIN\n  [,] INT m = ((1, 2), (3, 4), (5, 6)); [] INT second = m[, 2];\n  print ((UPB second, newline))\nEND\n'   # (X266) a row whose elements lie apart
VEC = 'BEGIN VEC [1 : 4096] INT v; v[4096] := 7; print ((v[4096], newline)) END\n'   # (X172c) a program with a vector generator
RECORD = 'pa68 device record 1\n[device]\nname = sim installed\nmemory.kinds = M0,M2\nmemory.total = 16M\nshared.min_shared = 4096\n'   # (X165) the hint comes from the index installed with the library

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--make", default="make"); ap.add_argument("--programs", required=True)
    ap.add_argument("--shipped", default="", help="the programs of stage 1 that an installation ships (D108)")
    a = ap.parse_args()
    build, tree = os.path.abspath(a.build), os.path.abspath(".")
    scratch = tempfile.mkdtemp(prefix="install-check-")   # (outside the build and the tree: what is opened there is the finding)
    bad = []; tried = 0; skipped = []
    try:
        first = os.path.join(scratch, "a")
        p = run_limited([a.make, "-s", "O=" + build, "PREFIX=" + first, "install"], 1200, cwd=tree)
        if p.returncode != 0:
            print("INSTALL FAIL make install: status %s %s" % (p.returncode, (p.stdout + p.stderr).strip()[-600:])); return 1
        moved = os.path.join(scratch, "möved ☃", "b")
        shutil.copytree(first, moved, symlinks=True); shutil.rmtree(first)
        # ---- 1. nothing names the build or the tree ----
        for root, _, files in os.walk(moved):
            for f in files:
                path = os.path.join(root, f); data = open(path, "rb").read()
                if data[:4] == b"\x7fELF" or data[:8] == b"!<arch>\n": continue
                for what, place in (("the build directory", build), ("the tree", tree)):
                    if place.encode() in data: bad.append("%s names %s (%s)" % (os.path.relpath(path, moved), what, place))
        # ---- 1b. what an installation holds: the programs and the wrappers, the runtime, the standard environment,
        #      the library, the skill and the documents as the tree has them ----
        wrappers = ["pa68nc", "pa68cc", "pa68nrun", "pa68crun", "pa68jrun", "pa68tune"]
        for name in a.programs.split() + wrappers + ["pa68devices"]:
            path = os.path.join(moved, "bin", name)
            if not os.access(path, os.X_OK): bad.append("bin/%s is not there, or cannot be run" % name)
        for name in a.shipped.split():   # (D108) the stage-1 program, not the bootstrap stage's of the same name
            path, built = os.path.join(moved, "bin", name), os.path.join(build, "stage1", name)
            if not (os.path.isfile(path) and os.path.isfile(built) and open(path, "rb").read() == open(built, "rb").read()):
                bad.append("bin/%s is not the build's stage1/%s" % (name, name))
        for name in ("libpa68rt.a", "libpa68sys.a", "pa68main.o", "pa68start.o"):
            if not os.path.isfile(os.path.join(moved, "lib", "pa68", name)): bad.append("lib/pa68/%s is not there" % name)
        # (X170b) the build's level beside the preludes, as the build has it (one line: x86-64-v4, x86-64-v3 or x86-64)
        level = os.path.join(moved, "share", "pa68", "level")
        if not os.path.isfile(level) or open(level).read() not in ("x86-64-v4\n", "x86-64-v3\n", "x86-64\n") \
           or open(level).read() != open(os.path.join(build, "share", "pa68", "level")).read():
            bad.append("share/pa68/level is not there, or is not the build's level")
        same = [("share/pa68/prelude/standard.a68", "rt/prelude/standard.a68"), ("share/pa68/prelude/ga68compat.a68", "rt/prelude/ga68compat.a68"),
                ("share/pa68/lib/texts.a68", "rt/lib/texts.a68"), ("share/pa68/lib/UNICODE-LICENSE.txt", "rt/lib/UNICODE-LICENSE.txt"),
                ("share/pa68/lib/modules.index", "rt/lib/modules.index"), ("share/pa68/gdb/pa68-gdb.py", "tools/pa68-gdb.py"),
                ("share/pa68/skills/pa68/SKILL.md", "skills/pa68/SKILL.md"), ("share/pa68/skills/pa68/reference/traps.md", "skills/pa68/reference/traps.md"),
                ("share/doc/pa68/README.md", "README.md"), ("share/doc/pa68/LICENSE", "LICENSE"),
                ("share/doc/pa68/THIRD-PARTY-NOTICES", "THIRD-PARTY-NOTICES")]
        # every document, those in the directories of doc/ too: their links lead from one to the other
        documents = [os.path.relpath(p, tree) for top in ("doc", "spec") for p in glob.glob(os.path.join(tree, top, "**", "*.md"), recursive=True)]
        if len(documents) < 20: bad.append("the tree has %d documents: the list is not read right" % len(documents))
        same += [("share/doc/pa68/" + p, p) for p in documents]
        for there, here in same:
            path = os.path.join(moved, there)
            if not os.path.isfile(path) or open(path, "rb").read() != open(os.path.join(tree, here), "rb").read():
                bad.append("%s is not the tree's %s" % (there, here))
        # the build directory's own wrappers name no directory either (a copied build runs its own runtime)
        for name in wrappers:
            text = open(os.path.join(build, "stage0", name), "rb").read()
            if build.encode() in text or tree.encode() in text: bad.append("the build's %s names a directory" % name)
        # ---- 2. the tools from there ----
        work = os.path.join(scratch, "work"); os.makedirs(work)
        for name, text in (("hello.a68", HELLO), ("library.a68", LIBRARY), ("gnu.a68", GNU), ("hint.a68", HINT), ("vec.a68", VEC), ("column.a68", COLUMN), ("sim.rec", RECORD)):
            open(os.path.join(work, name), "w").write(text)
        env = dict(os.environ, PATH=os.path.join(moved, "bin") + os.pathsep + "/usr/bin:/bin", TMPDIR=work)
        env.pop("PA68_LIB", None)
        for k in [k for k in env if k.startswith("PA68_VEC") or k == "PA68_DEVICES"]: env.pop(k)
        def run(command, stdin=""):
            nonlocal tried
            tried += 1
            p = run_limited(["bash", "-c", command], 600, cwd=work, env=env, input=stdin)
            if tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
                flake(command[:60], p.stderr); p = run_limited(["bash", "-c", command], 600, cwd=work, env=env, input=stdin)
            return p
        cases = [("pa68nc hello.a68 -o hello && ./hello", "", "Hello, world"),
                 ("pa68cc hello.a68 -o hello_c && ./hello_c", "", "Hello, world"),
                 ("pa68nrun hello.a68", "", "Hello, world"), ("pa68crun hello.a68", "", "Hello, world"),
                 ("pa68run hello.a68", "", "Hello, world"), ("pa68jrun hello.a68", "", "Hello, world"),
                 ("pa68i --native --prompt=", INPUT, "42"),
                 ("pa68run library.a68", "", "3"), ("pa68nc library.a68 -o library && ./library", "", "3"),
                 ("pa68nc --gnu gnu.a68 -o gnu && ./gnu", "", "gnu"),
                 # (X172c) the installed run wrapper gives a program the pa68devices beside it, which verifies the device
                 # (X177c: under the driver alone, whose placement is by min_shared; the scheduler puts a row only host code uses on the host)
                 ("PA68_VEC=sim:sim.rec PA68_VEC_MEMORY=8M PA68_VEC_TUNE=attach=wait,plan=driver PA68_VEC_CACHE=off PA68_VEC_VERBOSE=1 pa68nrun vec.a68 2>&1 | "
                  "grep -c -e 'facts: verified now' -e 'bytes in shared' -e '^ *+7$'", "", "3"),
                 ("pa68devices --version | cut -d' ' -f1-2", "", "pa68devices (PA/68)"),
                 # (X266) a program compiled with -g in gdb, with the installed package: print alone does not find such a row
                 ("pa68nc -g column.a68 -o column && gdb -nx -batch -x %s -ex 'break column.a68:3' -ex run -ex 'pa68 print second' ./column 2>/dev/null | tail -n 1"
                  % shlex.quote(os.path.join(moved, "share", "pa68", "gdb", "pa68-gdb.py")), "", "{2, 4, 6}"),
                 # a wrapper through a link from elsewhere: it finds the compiler and the runtime beside its own file
                 ("ln -sf %s mync && ./mync hello.a68 -o linked && ./linked" % shlex.quote(os.path.join(moved, "bin", "pa68nc")), "", "Hello, world")]
        for command, stdin, want in cases:
            p = run(command, stdin)
            if p.returncode != 0 or p.stdout.strip() != want:
                bad.append("`%s`: status %s, %r %r (%r is expected)" % (command, p.returncode, p.stdout[:60], p.stderr.strip()[:240], want))
        p = run("pa68run hint.a68")
        if p.returncode != 3 or "identifier islower is not declared; the library module CHARS publicizes it (ACCESS CHARS)" not in p.stderr:
            bad.append("`pa68run hint.a68`: status %s, %r (status 3 and the hint of CHARS are expected)" % (p.returncode, p.stderr.strip()[:240]))
        for tool in ("pa68c", "pa68nc"):
            p = run(tool + " --version")
            if p.returncode != 0 or not p.stdout.startswith(tool + " (PA/68) "):
                bad.append("`%s --version`: status %s, %r" % (tool, p.returncode, p.stdout[:60]))
        # ---- 3. what is opened: nothing of the build or the tree ----
        strace = shutil.which("strace")
        probe = run_limited(["strace", "-f", "-qq", "-e", "trace=none", "true"], 60) if strace else None
        if probe is None or probe.returncode != 0:
            skipped.append("what the installed tools open (no strace, or ptrace refused)")
        else:
            log = os.path.join(work, "opened.txt")
            for command in ("pa68nc hello.a68 -o traced && ./traced", "pa68run library.a68"):
                p = run("strace -f -qq -e trace=open,openat,execve -o %s bash -c '%s'" % (log, command))
                if p.returncode != 0: bad.append("`%s` under strace: status %s %s" % (command, p.returncode, p.stderr.strip()[:200])); continue
                for line in open(log, errors="replace"):
                    if (build in line or tree in line) and "ENOENT" not in line:
                        bad.append("`%s` opened %s" % (command, line.strip()[:200])); break
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    report_flakes()
    for b in bad: print("INSTALL FAIL " + b)
    for s in skipped: print("install: not tried: " + s)
    print("install: an installation moved, %d runs: %d failures" % (tried, len(bad)))
    return 1 if bad else 0

sys.exit(main())
