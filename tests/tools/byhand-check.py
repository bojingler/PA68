#!/usr/bin/env python3
"""byhand-check.py --build BUILD --programs "NAME ..." [--shipped "NAME ..."] --unit EXE --readme README.md

The tools as a user starts them (X91).  Every other check runs its programs under the stack limit of the Makefile's
recipes (tools/limits.sh, 8 GiB); a user's shell gives 8 MiB, and under that `pa68i --native`, the second line the
README shows a reader, ended with "the stack is exhausted" before its first input, for nobody knows how long.  This
check runs what a user types under a soft limit of 8 MiB, as a shell has it:

  1. the rule of src/sysio/ownstack.c on a program linked with that object (EXE: tests/native/ownstack_test.c):
     the soft limit becomes PA68_STACK_KB (8 GiB unless set) or the hard limit where that is lower, a limit that
     grows holds for a stack of a gigabyte (the program has executed itself again; with the address space not
     randomised, where a limit raised in place ends at 128 MiB for certain), the arguments are kept;
  2. every program of the bootstrap stage has the object (its routine is among the program's symbols), and so has every
     program of stage 1 that an installation ships (SHIPPED: D108), whose parser recurses on the machine stack: the
     interpreter of stage 1 parses brackets nested a thousand deep under the limit of a shell;
  3. the compiler alone writes native text for a program of one line, and the lines of the README's first program
     run as they stand there, in their order and in one directory: the paths of the build and of the prelude put
     in the place of `../build/` and `rt/`, an input of one line for the session (a line that starts a tool of the
     build must write something, the session the answer to that input).

A case that this run cannot set up (no limit at all, where the run itself has one) is named as not tried."""
import argparse, os, re, resource, shutil, sys, tempfile
from limited import run_limited, tool_crashed, flake, report_flakes

DEFAULT_KB = 8388608
SHELL_KB = 8192
HELLO = "BEGIN print ((whole (6 * 7, 0), newline)) END\n"
INPUT = "print ((whole (6 * 7, 0), newline))\n"

def under(soft, hard, command):
    """the command line of a shell that sets the limits a case wants and becomes the command"""
    limits = "ulimit -S -s %s; " % soft + ("ulimit -H -s %s; " % hard if hard else "")
    return ["bash", "-c", limits + command]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--programs", required=True)
    ap.add_argument("--unit", required=True); ap.add_argument("--readme", required=True)
    ap.add_argument("--shipped", default="", help="the programs of stage 1 that an installation ships (D108)")
    a = ap.parse_args()
    s0 = os.path.join(os.path.abspath(a.build), "stage0"); repo = os.path.dirname(os.path.abspath(a.readme))
    s1 = os.path.join(os.path.abspath(a.build), "stage1")
    ours = resource.getrlimit(resource.RLIMIT_STACK)[1]
    ours_kb = None if ours == resource.RLIM_INFINITY else ours // 1024
    def capped(kb): return kb if ours_kb is None else min(kb, ours_kb)
    env = {k: v for k, v in os.environ.items() if k != "PA68_STACK_KB"}
    scratch = tempfile.mkdtemp(prefix="byhand-")
    bad = []; tried = 0; skipped = []
    def run(cmd, given=None, stdin=None, limit=300):
        e = dict(env, TMPDIR=scratch) if given is None else dict(env, TMPDIR=scratch, PA68_STACK_KB=given)
        kw = dict(cwd=scratch, env=e)
        if stdin is not None: kw["input"] = stdin
        p = run_limited(cmd, limit, **kw)
        if tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
            flake(" ".join(cmd[-1].split()[-4:]), p.stderr); p = run_limited(cmd, limit, **kw)
        return p
    try:
        # ---- 1. the rule ----
        unit = os.path.abspath(a.unit)
        cases = [   # name, soft, hard, PA68_STACK_KB, arguments, the lines expected
            ("the limit of a shell", SHELL_KB, None, None, "one two", ["stack %d KB, 2 arguments" % capped(DEFAULT_KB)]),
            ("the limit named", SHELL_KB, None, "262144", "", ["stack %d KB, 0 arguments" % capped(262144)]),
            ("a limit above the one named, set in place", 1048576, None, "65536", "x", ["stack 65536 KB, 1 arguments"]),
            ("no number named", SHELL_KB, None, "abc", "", ["stack %d KB, 0 arguments" % capped(DEFAULT_KB)]),
            ("a number and more", SHELL_KB, None, "65536k", "", ["stack %d KB, 0 arguments" % capped(DEFAULT_KB)]),
            ("nothing named", SHELL_KB, None, "", "", ["stack %d KB, 0 arguments" % capped(DEFAULT_KB)]),
            ("zero named", SHELL_KB, None, "0", "", ["stack %d KB, 0 arguments" % capped(DEFAULT_KB)]),
            ("a number that bytes cannot say", SHELL_KB, None, "18014398509481985", "", ["stack %d KB, 0 arguments" % capped(DEFAULT_KB)]),
            ("a hard limit below the default", SHELL_KB, 65536, None, "", ["stack 65536 KB, 0 arguments"]),
            ("a hard limit below the one named", SHELL_KB, 65536, "1000000", "", ["stack 65536 KB, 0 arguments"]),
            ("a hard limit above the one named", SHELL_KB, 65536, "16384", "", ["stack 16384 KB, 0 arguments"]),
            ("the limit that is wanted already", 131072, None, "131072", "deep 100", ["deep 100 MiB: done", "stack 131072 KB, 2 arguments"]),
        ]
        # The system lays the address space out at exec: below the stack lie 128 MiB and a distance it draws at random (up
        # to 16 GiB), then the mappings.  A limit raised in place, without the second exec, therefore holds for a
        # gigabyte of stack most times and for 200 MiB never where the address space is not randomised: the cases of
        # the rule run so (setarch -R), or the one that tells the two apart would pass by chance.
        fixed = shutil.which("setarch")
        if fixed: unit = "%s %s -R %s" % (fixed, os.uname().machine, unit)
        if fixed and capped(DEFAULT_KB) >= 2 * 1048576:
            cases.append(("a gigabyte of stack from the limit of a shell", SHELL_KB, None, None, "deep 1024",
                          ["deep 1024 MiB: done", "stack %d KB, 2 arguments" % capped(DEFAULT_KB)]))
            cases.append(("the same below the limit named", SHELL_KB, None, "2097152", "deep 1024", ["deep 1024 MiB: done", "stack 2097152 KB, 2 arguments"]))
        else: skipped.append("a gigabyte of stack (%s)" % ("the hard limit of this run is below 2 GiB" if fixed else "no setarch to switch the randomisation of the address space off"))
        if ours_kb is None:
            cases.append(("no limit at all", "unlimited", None, None, "", ["stack %d KB, 0 arguments" % DEFAULT_KB]))
            cases.append(("no limit at all and one named", "unlimited", None, "65536", "", ["stack 65536 KB, 0 arguments"]))
        else: skipped.append("no limit at all (this run has a hard limit of %d KB)" % ours_kb)
        for name, soft, hard, given, args, want in cases:
            tried += 1
            p = run(under(soft, hard, "exec %s %s" % (unit, args)), given)
            got = p.stdout.splitlines()
            if p.returncode != 0 or got != want:
                bad.append("the rule, %s: status %s, %r where %r is expected %s" % (name, p.returncode, got, want, p.stderr.strip()[:200]))
        # ---- 2. every program has the object ----
        for name in [os.path.join(s0, n) for n in a.programs.split()] + [os.path.join(s1, n) for n in a.shipped.split()]:
            tried += 1
            p = run(["nm", name], limit=120)
            if p.returncode != 0 or not re.search(r"\bpa68_own_stack$", p.stdout, re.M):
                bad.append("%s is linked without src/sysio/ownstack.c (no pa68_own_stack among its symbols)" % os.path.relpath(name, a.build))
        if "pa68run" in a.shipped.split():   # (D108) what the object is there for in a program of stage 1
            tried += 1
            deep = os.path.join(scratch, "deep.a68")
            open(deep, "w").write("BEGIN INT x = " + "(" * 1000 + "6 * 7" + ")" * 1000 + ";\n  print ((whole (x, 0), newline))\nEND\n")
            p = run(under(SHELL_KB, None, "%s/pa68run --standard %s deep.a68" % (s1, os.path.join(repo, "rt/prelude/standard.a68"))))
            if p.returncode != 0 or p.stdout.strip() != "42":
                bad.append("the interpreter of stage 1 on brackets nested 1000 deep: status %s, output %r %s" % (p.returncode, p.stdout[:80], p.stderr.strip()[:200]))
        # ---- 3. what a user types ----
        for name in ("alone.a68", "hello.a68"): open(os.path.join(scratch, name), "w").write(HELLO)
        prelude = os.path.join(repo, "rt/prelude/standard.a68")
        tried += 1
        p = run(under(SHELL_KB, None, "%s/pa68c --native --standard %s alone.a68 -o alone.s" % (s0, prelude)))
        text = os.path.join(scratch, "alone.s")
        if p.returncode != 0 or not os.path.exists(text) or os.path.getsize(text) < 1000:
            bad.append("pa68c --native by hand: status %s %s" % (p.returncode, p.stderr.strip()[:200]))
        block = re.search(r"A first program[^\n]*\n\s*```\n(.*?)```", open(a.readme).read(), re.S)
        lines = [l for l in (block.group(1).splitlines() if block else []) if l.strip()]
        if len([l for l in lines if l.startswith(("../build/stage0/", "../build/stage1/"))]) < 2:
            bad.append("the README's first program is not found (two lines that begin with ../build/stage0/ or ../build/stage1/ in the block behind \"A first program\")")
        for line in lines:   # (in their order, in one directory: a line may write the program the next one compiles)
            tried += 1
            typed = line.replace("../build/", os.path.abspath(a.build) + "/").replace(" rt/", " " + repo + "/rt/")
            p = run(under(SHELL_KB, None, typed), stdin=INPUT)
            tool = line.startswith(("../build/stage0/", "../build/stage1/"))
            if p.returncode != 0 or (tool and not p.stdout.strip()) or ("pa68i" in line and "42" not in p.stdout):
                bad.append("the README's line `%s`: status %s, output %r %s" % (line, p.returncode, p.stdout[:80], p.stderr.strip()[:200]))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    report_flakes()
    for b in bad: print("BYHAND FAIL " + b)
    for s in skipped: print("byhand: not tried: " + s)
    print("byhand: %d runs under the stack limit of a shell (%d KB): %d failures" % (tried, SHELL_KB, len(bad)))
    return 1 if bad else 0

sys.exit(main())
