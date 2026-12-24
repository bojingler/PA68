#!/usr/bin/env python3
"""A program in a file of any name (X79).

The emitters write the names of a program's files into its text: for the positions of failures, for the debugger.
A quote in such a name ended the string it stood in (the program was no assembler text and no C text), a backslash
began an escape, a newline ended the comment a position stood in, and a directory called x* ended a comment of the C
text.  So a program is written under a name with a quote, a backslash, a blank and a newline in it, in a directory
whose name ends in a star, and run on every engine given: it prints its line and then fails, and the diagnostic
names the file as it is called.  (X117) And other control characters: a carriage return, which the C compiler took
for the end of a line (no program in such a file compiled through C), a tab, the characters 1 and 127; the
emitters write them as three octal digits.

And a TMPDIR of any name (X256).  The files an engine makes lie in a directory below what TMPDIR names, and the programs it
starts (the C compiler, readelf, objcopy, the linker) are given their names.  A program with a library, a C function and a
C object, one that is refused, and a session with an input of each kind (`--session`, the interactive engine's command)
behave in a directory whose name has a blank, quotes, a comma, a semicolon, a dollar sign, parentheses, a star and a
backslash as in one of a plain name, and leave it empty; in three whose names hold a command as a shell writes it,
no command is run (it would make the file PA68_RAN names); a C compiler that is a script without a line of "#!" serves; a directory of -L of an odd name serves too, for a library
and for the one it needs; and where the C compiler fails at an input's object the
directory is empty as well.  A C object with such a name is linked by the compilers, and named as it is called where a
hole's symbol is its own.
Usage: names-check.py --engine "ENGINE [options]" [--engine ...] [--session "ENGINE [options]" ...] [--jobs N]"""
import argparse, os, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited

DIRECTORY = "starred*"
NAME = DIRECTORY + '/odd "name\\ of a file\nwith a second line\r, a tab\t, \x01 and \x7f.a68'
PROGRAM = 'BEGIN\n  print (("it runs", new_line));\n  INT zero = 0;\n  print ((whole (1 OVER zero, 0), new_line))\nEND\n'

ODD = "a b'c\"d, e;f$ORIGIN&h(i)*j\\k"   # ($ORIGIN: the loader gives it a meaning in a path)
FAILING = """#!/bin/bash
case " $* " in *" -shared "*/pa68i.*/a[0-9]*.so*) exit 1;; esac
PATH=${PATH#*:} exec cc "$@"
"""   # (a C compiler that does everything but link an input's object)
SCRIPT = 'PATH=${PATH#*:}\nexec cc "$@"\n'   # (a C compiler that is a script without a first line of "#!", which only a shell starts)
SCRIPTED = "by a script" + ODD
ODD_L = ODD.replace(";", "").replace("$ORIGIN", "$g")   # (the loader parts a list of directories at a semicolon and at a colon)
COMMANDS = ("a;touch $PA68_RAN;b", "$(touch $PA68_RAN)", "`touch $PA68_RAN`")
LINKED = """PR link "m" PR PR link "pa68oddfirst" PR
BEGIN
  PROC (REAL) REAL root = NEST C "cbrt"; REF SHORT INT index = NEST C "&optind"; PROC INT first = NEST C "pa68_test_first";
  print ((fixed (root (27.0), 0, 3), " and ", whole (index, 0), " and ", whole (first, 0), new_line))
END
"""
REFUSED = """BEGIN PROC (REAL) REAL root = NEST C "pa68_test_no_such_function"; print ((fixed (root (27.0), 0, 3), new_line)) END
"""
INPUTS = """print (("no hole", new_line))
PR link "m" PR PROC (REAL) REAL root = NEST C "cbrt"; PROC (SHORT INT) SHORT INT dup = NEST C "dup", close = NEST C "close"
SHORT INT held = dup (SHORTEN 0); print ((fixed (root (27.0), 0, 3), new_line))
PROC (INT) INT size = NEST C "labs"
print ((whole (size (- 5), 0), " beside a descriptor", new_line)); SHORT INT gone = close (held)
PR link "pa68oddfirst" PR PROC INT first = NEST C "pa68_test_first"; REF SHORT INT index = NEST C "&optind"
print ((whole (index, 0), " of an object and ", whole (first, 0), new_line))
PROC (REAL) REAL none = NEST C "pa68_test_no_such_function"
print ((fixed (root (64.0), 0, 3), new_line))
"""
WANTED = {"linked": ("3.000 and 1 and 78\n",), "refused": ("the C symbol pa68_test_no_such_function of a formal hole is in no library",),
          "session": ("no hole", "3.000", "5 beside a descriptor", "1 of an object and 78", "pa68_test_no_such_function", "4.000")}

def odd_directories(engines, sessions, jobs):
    """the engines with a TMPDIR of a plain name, of an odd one, of names that hold commands"""
    bad = []
    with tempfile.TemporaryDirectory(prefix="pa68tmpdir.") as d:
        for name, text in (("linked", LINKED), ("refused", REFUSED)): open(os.path.join(d, name + ".a68"), "w").write(text)
        ran = os.path.join(d, "ran"); os.mkdir(os.path.join(d, "bin"))
        with open(os.path.join(d, "defined.a68"), "w") as f: f.write(LINKED.replace("pa68_test_first", "pa68_test_given"))
        with open(os.path.join(d, "bin", "cc"), "w") as f: f.write(FAILING)
        os.chmod(os.path.join(d, "bin", "cc"), 0o755); os.mkdir(os.path.join(d, "script"))
        with open(os.path.join(d, "script", "cc"), "w") as f: f.write(SCRIPT)
        os.chmod(os.path.join(d, "script", "cc"), 0o755)
        libs = os.path.join(d, ODD_L); os.mkdir(libs)
        for name, c, need in (("second", "long pa68_test_second(void) { return 77; }", []), ("first", "extern long pa68_test_second(void); long pa68_test_first(void) { return pa68_test_second() + 1; }", ["-L" + libs, "-lpa68oddsecond"])):
            with open(os.path.join(d, name + ".c"), "w") as f: f.write(c)
            p = run_limited(["cc", "-shared", "-fPIC", os.path.join(d, name + ".c")] + need + ["-o", os.path.join(libs, "libpa68odd%s.so" % name)], 60)
            if p.returncode != 0: bad.append("the C compiler: " + p.stderr[:200])
        # a C object of an odd name given to the link: of no hole's symbol, and of one, which is refused with the object's name
        given = os.path.join(d, ODD_L, ODD + ".o"); objects = 0
        with open(os.path.join(d, "given.c"), "w") as f: f.write("long pa68_test_given(void) { return 1; }")
        run_limited(["cc", "-fPIC", "-c", os.path.join(d, "given.c"), "-o", given], 60)
        for e in engines:
            where, tool = os.path.split(e.split()[0])
            if tool not in ("pa68nrun", "pa68crun"): continue
            for name in ("linked", "defined"):
                p = run_limited([os.path.join(where, {"pa68nrun": "pa68nc", "pa68crun": "pa68cc"}[tool])] + e.split()[1:] + ["-L", libs, os.path.join(d, name + ".a68"), given, "-o", os.path.join(d, "exe")], 600)
                objects += 1
                if (p.returncode, p.stderr) != (0, "") if name == "linked" else p.returncode == 0 or "pa68_test_given of a formal hole is defined by the object " + given + " given" not in p.stderr:
                    bad.append("%s, %s, with an object called %s: status %s, said %r" % (tool, name, ODD, p.returncode, p.stderr[-300:]))
        def one(job):
            k, engine, what, name = job
            tmp = os.path.join(d, "%d" % k, name); os.makedirs(tmp)
            p = run_limited(engine.split() + (["-L", libs] if what != "refused" else []) + ([] if what == "session" else [os.path.join(d, what + ".a68")]), 600, input=INPUTS if what == "session" else "",
                            env=dict(os.environ, TMPDIR=tmp, PA68_RAN=ran, **({"PATH": os.path.join(d, "bin" if name == "unbuilt" else "script") + ":" + os.environ["PATH"]} if name in ("unbuilt", SCRIPTED) else {})))
            return p.returncode, p.stdout, p.stderr, sorted(os.listdir(tmp))
        work = [(e, w) for e in engines for w in ("linked", "refused")] + [(e, "session") for e in sessions]
        todo = [(e, w, n) for e, w in work for n in ("plain", ODD) + (COMMANDS if w != "refused" else ())]
        todo += [(e, w, n) for n in ("unbuilt", SCRIPTED) for e, w in work if w != "refused" and ("--native" in e.split() or "pa68jrun" in e)]
        with ThreadPoolExecutor(jobs) as pool: got = dict(zip(todo, pool.map(one, [(k,) + t for k, t in enumerate(todo)])))
        for e, w, n in todo:
            is_, plain = got[(e, w, n)], got[(e, w, "plain")]
            name = " ".join([e.split()[0].split("/")[-1]] + [o for o in e.split()[1:] if o in ("--opt", "--native")])
            if is_[3]: bad.append("%s, %s: leaves %s in a TMPDIR called %s" % (name, w, " ".join(is_[3][:4]), n))
            if n == "plain":
                if not all(s in is_[1] + is_[2] for s in WANTED[w]) or is_[0] != (3 if w == "refused" else 0): bad.append("%s, %s: status %s, written %r, said %r" % (name, w, is_[0], is_[1][-200:], is_[2][:200]))
            elif n == "unbuilt":
                if is_[0] == 0 or "could not be built" not in is_[2]: bad.append("%s, %s, with a C compiler that fails: status %s, said %r" % (name, w, is_[0], is_[2][:200]))
            elif is_[:3] != plain[:3]: bad.append("%s, %s, in a TMPDIR called %s: status %s for %s, written %r, said %r" % (name, w, n, is_[0], plain[0], is_[1][-100:], is_[2][:200]))
        if os.path.exists(ran): bad.append("a command in the name of a TMPDIR was run")
    for l in bad: print("NAMES FAIL " + l)
    print("names: a TMPDIR of an odd name, and of names that hold commands: %d runs, and an object of an odd name given to %d links, on %d engines and %d session engines, %d failures" % (len(todo), objects, len(engines), len(sessions), len(bad)))
    return len(bad)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--engine", action="append", required=True)
    ap.add_argument("--session", action="append", default=[]); ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="pa68names.") as d:
        os.mkdir(os.path.join(d, DIRECTORY)); open(os.path.join(d, NAME), "w").write(PROGRAM)
        for engine in a.engine:
            path = os.path.join(d, NAME)   # (the engines run where this tool was started: their options name files from there)
            p = run_limited(engine.split() + [path], 600, env=dict(os.environ, TMPDIR=d))
            want = path.replace("\r", "\n") + ":4:"   # (the streams are read as text, whose newlines are universal: a carriage return comes as a newline)
            if p.returncode != 1 or p.stdout != "it runs\n" or not p.stderr.startswith(want) or "error F-division-by-zero" not in p.stderr:
                bad += 1; print("NAMES FAIL %s: status %s, written %r, said %r" % (engine.split()[0].split("/")[-1], p.returncode, p.stdout[:60], p.stderr[:200]))
    print("names: a program in a file with a quote, a backslash, a blank, a newline, a carriage return, a tab and two other control characters in its name, in a directory x*, on %d engines, %d failures" % (len(a.engine), bad))
    bad += odd_directories(a.engine, a.session, a.jobs)
    sys.exit(1 if bad else 0)

main()
