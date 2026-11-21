#!/usr/bin/env python3
"""toolcost-check.py --build BUILD [--tree DIR] [--core "ARGUMENTS"] [--show] [--table N]

What a tool of the bootstrap stage asks of the system for a compilation (X99).  A program that the bootstrap
compiler builds copies a row wherever it is yielded, given as a value or ascribed, a structure with all its rows,
and gives nothing back: what it asks for stays, and every page of it is a page fault.  A compilation of a program
of one line (which is the compilation of the standard prelude) took a gigabyte and 250 000 page faults so, and the
system time of a whole check is these faults: one takes 0.6 microseconds when a compilation runs alone and 2.8
with 32 side by side.  The largest askers are out (the text of a compilation handed on by its name and written
from its row, the facts about the modules found once a pass, the linked program handed up by its name, the
reports given the units alone; doc/validation.md, "What a compilation asks of the system"), and no output shows
that: only a count does.

So the tools are run here and two figures of each run are held against bounds: its page faults and its largest
resident set, both as the system counts them for the process (asked exactly, with wait4, by this file as its own
helper; for a tool that starts programs of its own, the compiled session, with theirs).  A bound is so much a
kibibyte of the texts given, so that it grows with the prelude as the storage does.  The runs:

  - every tool that the slice concerns (the pass tools from the modes on, the reference interpreter, the compiler
    natively and through C, each with and without the optimiser) on a program of one line, with the standard
    prelude and again with the layer of GNU names beside it, as the harness gives both;
  - the same compiler on a program of some three hundred lines (routines, loops, choices, rows, texts), natively,
    through C and as far as the lowering: a cost that grows with the text of the program is seen there;
  - a program that accesses three modules, each in a file of its own beside it and found by its name, natively
    and through C;
  - the session, interpreting and compiled, with no input and with three (a session compiles what it has for
    every input);
  - with --core (the Makefile gives the arguments of its own recipe): the compilation of the runtime core;
  - the tools that the slice does not move, bounded as they are: the lexer, the skeleton and the parser on the
    standard prelude, the neutralizer and the restyle tool (its check) on the largest module of the compiler.

The page faults of a run are the same from run to run within a part in two thousand (four in a thousand for a
run that takes next to nothing); its largest resident set scatters by up to a fortieth, and by four megabytes
for a tool that holds little (the system lays a program out a little differently every time).  The bounds: a
fiftieth above the most page faults of twelve runs, a twentieth and four megabytes above the largest resident
set of them.  --table N runs every case N times and prints the table of the bounds as it stands below, with
the least and the largest of each figure behind every line: a slice that lowers a cost runs it and puts the
new table in; one that must raise a bound says why; and on a system whose C library or kernel counts otherwise
the table is taken anew before anything is concluded.  The build before X99 is beyond the bounds of every run
but those of the tools that the slice does not move.

Every text is given by the name the harness and the Makefile give it by, from a directory of this check's own
that has copies of them (rt/prelude/standard.a68, the program beside it): a tool of the bootstrap stage keeps
the name of a unit in what it makes for every instruction of the unit, so its storage grows with the length of
that name (a prelude named by a path of 120 characters costs a native compilation 34 MB more than one of 52),
and the figures here must not depend on where the tree lies.

What would change the figures without a change of the tools is taken out of the way, and said in the last line
when there was something to take: the C library's settings of the allocator in the environment
(GLIBC_TUNABLES, every MALLOC_ variable) and whatever would stand before the C library (LD_PRELOAD, LD_AUDIT)
are not handed on to the tools, and the system's huge pages are not given to them (asked of the system for the
tool alone: with huge pages a tool takes a fifth of the page faults and twice the storage, and the build before
X99 passed a bound on the page faults alone).  A tool's stack limit is set to what it asks for itself
(src/sysio/ownstack.c), so that it does not begin a second time.

Where a tool is to write a text, the text must be there: a compiler that asked for little and wrote nothing
does not pass.

--show: what every run took."""
import argparse, ctypes, os, resource, sys, tempfile
import limited
from limited import run_limited

ONE = "BEGIN print ((whole (6 * 7, 0), new_line)) END\n"
INPUTS = "INT kept := 6\nkept * 7\nPROC more = (INT x) INT: x + kept\n"
MODULES = [("first.a68", "MODULE FIRST =\nDEF\n  PUB INT one = 1;\n  PUB PROC double = (INT x) INT: 2 * x;\n  SKIP\nFED\n"),
           ("second.a68", "MODULE SECOND =\nACCESS FIRST\nDEF\n  PUB INT two = double (one);\n  SKIP\nFED\n"),
           ("third.a68", "MODULE THIRD =\nACCESS SECOND\nDEF\n  PUB INT three = two + 1;\n  SKIP\nPOSTLUDE\n  SKIP\nFED\n")]
ACCESSING = "ACCESS FIRST, SECOND, THIRD\nBEGIN print ((whole (double (one) + two + three, 0), new_line)) END\n"

def long_program():
    """a program of some three hundred lines, the same every time: routines of five kinds and a call of each"""
    lines = ["BEGIN", "  INT total := 0;", "  [1 : 16] INT row; FOR i TO 16 DO row[i] := i * i OD;"]
    for k in range(1, 121):
        kind = k % 5
        if kind == 0: lines.append("  PROC step_%d = (INT x) INT: (x > %d | x - %d | x + %d);" % (k, k, k, k))
        elif kind == 1: lines += ["  PROC step_%d = (INT x) INT:" % k, "    BEGIN INT sum := 0; FOR i TO %d DO sum +:= i * x OD; sum END;" % (k % 7 + 2)]
        elif kind == 2: lines.append("  PROC step_%d = (INT x) INT: CASE x MOD 3 + 1 IN %d, x + %d, 2 * x OUT 0 ESAC;" % (k, k, k))
        elif kind == 3: lines += ["  PROC step_%d = (INT x) INT:" % k, "    BEGIN STRING text := \"\"; TO x MOD 4 + 1 DO text +:= \"%d\" OD; UPB text + row[x MOD 16 + 1] END;" % (k % 10)]
        else: lines.append("  PROC step_%d = (INT x) INT: BEGIN [1 : 4] INT part := (x, %d, x + 1, %d); part[x MOD 4 + 1] + part[1] END;" % (k, k, k + 1))
    for k in range(1, 121): lines.append("  total +:= step_%d (%d);" % (k, k % 9 + 1))
    lines += ["  print ((whole (total, 0), new_line))", "END"]
    return "\n".join(lines) + "\n"

# What a run may take: its page faults and the kilobytes of its largest resident set, each a kibibyte of the texts
# given.  Written by --table 12 on the build of X99 (a fiftieth above the most page faults; a twentieth and four
# megabytes above the largest resident set), with what the twelve runs took behind each line.
BOUNDS = {
    "modes":               (   115.45,    481.52),   # the modes: 31301 to 31312 page faults (0.04 %), 119868 to 122964 KB (2.52 %)
    "ident":               (   133.48,    555.22),   # the identification: 36191 to 36201 page faults (0.03 %), 140336 to 142380 KB (1.44 %)
    "coerce":              (   153.20,    636.87),   # the coercions: 41538 to 41549 page faults (0.03 %), 161828 to 163892 KB (1.26 %)
    "scope":               (   198.63,    823.53),   # the scopes: 53857 to 53871 page faults (0.03 %), 209980 to 213072 KB (1.45 %)
    "effects":             (   172.72,    718.55),   # the effects: 46835 to 46845 page faults (0.02 %), 181316 to 185412 KB (2.21 %)
    "ir":                  (   229.38,    955.73),   # the lowering: 62204 to 62211 page faults (0.01 %), 244788 to 247900 KB (1.26 %)
    "ir-opt":              (   303.47,   1258.83),   # the lowering and the optimiser: 82295 to 82306 page faults (0.01 %), 324664 to 327756 KB (0.94 %)
    "run":                 (   237.29,    986.77),   # the reference interpreter: 64346 to 64356 page faults (0.02 %), 254012 to 256080 KB (0.81 %)
    "c":                   (   308.84,   1289.83),   # the compiler through C: 83744 to 83761 page faults (0.02 %), 332992 to 335924 KB (0.87 %)
    "c-opt":               (   386.23,   1605.39),   # the compiler through C, the optimiser: 104743 to 104752 page faults (0.01 %), 416780 to 419064 KB (0.55 %)
    "native":              (   426.74,   1778.50),   # the compiler natively: 115729 to 115738 page faults (0.01 %), 460148 to 464672 KB (0.97 %)
    "native-opt":          (   461.49,   1917.14),   # the compiler natively, the optimiser: 125145 to 125163 page faults (0.01 %), 496704 to 501200 KB (0.90 %)
    "modes+gnu":           (   117.98,    490.30),   # the modes, the GNU names beside it: 32679 to 32687 page faults (0.02 %), 126032 to 128052 KB (1.58 %)
    "ident+gnu":           (   135.71,    566.44),   # the identification, the GNU names beside it: 37587 to 37599 page faults (0.03 %), 145428 to 148544 KB (2.10 %)
    "coerce+gnu":          (   155.44,    646.24),   # the coercions, the GNU names beside it: 43055 to 43065 page faults (0.02 %), 167960 to 170020 KB (1.21 %)
    "scope+gnu":           (   200.04,    829.03),   # the scopes, the GNU names beside it: 55410 to 55420 page faults (0.02 %), 217124 to 219216 KB (0.95 %)
    "effects+gnu":         (   175.22,    726.44),   # the effects, the GNU names beside it: 48533 to 48543 page faults (0.02 %), 189528 to 191604 KB (1.08 %)
    "ir+gnu":              (   231.35,    962.50),   # the lowering, the GNU names beside it: 64087 to 64095 page faults (0.01 %), 251996 to 255136 KB (1.23 %)
    "ir-opt+gnu":          (   304.99,   1263.03),   # the lowering and the optimiser, the GNU names beside it: 84483 to 84496 page faults (0.02 %), 332864 to 336016 KB (0.94 %)
    "run+gnu":             (   239.14,    992.70),   # the reference interpreter, the GNU names beside it: 66242 to 66253 page faults (0.02 %), 259148 to 263264 KB (1.56 %)
    "c+gnu":               (   310.58,   1296.99),   # the compiler through C, the GNU names beside it: 86035 to 86045 page faults (0.01 %), 342224 to 345156 KB (0.85 %)
    "c-opt+gnu":           (   387.26,   1609.17),   # the compiler through C, the optimiser, the GNU names beside it: 107275 to 107289 page faults (0.01 %), 426052 to 429172 KB (0.73 %)
    "native+gnu":          (   427.84,   1777.61),   # the compiler natively, the GNU names beside it: 118515 to 118530 page faults (0.01 %), 470072 to 474504 KB (0.93 %)
    "native-opt+gnu":      (   461.04,   1916.49),   # the compiler natively, the optimiser, the GNU names beside it: 127719 to 127728 page faults (0.01 %), 509172 to 511880 KB (0.53 %)
    "long-ir":             (   254.71,   1057.68),   # the lowering, a program of three hundred lines: 72582 to 72593 page faults (0.02 %), 288820 to 288928 KB (0.04 %)
    "long-c":              (   344.84,   1435.16),   # the compiler through C, a program of three hundred lines: 98266 to 98279 page faults (0.01 %), 389184 to 393436 KB (1.08 %)
    "long-native":         (   497.35,   2066.15),   # the compiler natively, a program of three hundred lines: 141735 to 141747 page faults (0.01 %), 566632 to 568132 KB (0.26 %)
    "modules-c":           (   325.74,   1359.17),   # the compiler through C, three modules found: 88429 to 88439 page faults (0.01 %), 352264 to 354572 KB (0.65 %)
    "modules-native":      (   446.33,   1858.29),   # the compiler natively, three modules found: 121170 to 121179 page faults (0.01 %), 482804 to 486212 KB (0.70 %)
    "session":             (     8.09,     59.92),   # the interpreting session, no input: 2182 to 2193 page faults (0.50 %), 11524 to 11884 KB (3.03 %)
    "session-3":           (   850.07,   3493.67),   # the interpreting session, three inputs: 230548 to 230558 page faults (0.00 %), 912536 to 916592 KB (0.44 %)
    "session-native":      (  1172.93,   4647.53),   # the compiled session, no input: 318052 to 318064 page faults (0.00 %), 1216784 to 1220360 KB (0.29 %)
    "session-native-3":    (  2241.03,   8909.03),   # the compiled session, three inputs: 607806 to 607822 page faults (0.00 %), 2337160 to 2343404 KB (0.27 %)
    "core":                (   349.52,   1453.33),   # the compiler on the runtime core: 136381 to 136396 page faults (0.01 %), 544832 to 547032 KB (0.40 %)
    "lex":                 (    87.85,    368.78),   # the lexer on the standard prelude: 23813 to 23821 page faults (0.03 %), 93188 to 93244 KB (0.06 %)
    "skel":                (    56.29,    248.35),   # the skeleton on the standard prelude: 15256 to 15265 page faults (0.06 %), 58392 to 61520 KB (5.08 %)
    "parse":               (   146.37,    617.67),   # the parser on the standard prelude: 39678 to 39690 page faults (0.03 %), 157728 to 158808 KB (0.68 %)
    "neutralize":          (    42.89,    220.29),   # the neutralizer on the largest module: 3242 to 3255 page faults (0.40 %), 11824 to 12340 KB (4.18 %)
    "restyle":             (    42.99,    216.15),   # the restyle tool's check of the largest module: 3317 to 3327 page faults (0.30 %), 12288 to 12348 KB (0.49 %)
}

def measure(out, stdin, cmd):
    """the helper: runs cmd without the system's huge pages and with the stack limit a tool of the stage asks for,
    writes the page faults that the system counted for it and the kilobytes of its largest resident set, ends as
    it ended"""
    pid = os.fork()
    if pid == 0:
        try: ctypes.CDLL(None, use_errno=True).prctl(41, 1, 0, 0, 0)   # (PR_SET_THP_DISABLE: kept by the program that is started)
        except Exception: pass
        try:
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK); want = int(os.environ.get("PA68_STACK_KB", "8388608")) * 1024
            if hard == resource.RLIM_INFINITY or hard >= want: resource.setrlimit(resource.RLIMIT_STACK, (want, hard))
        except Exception: pass
        os.dup2(os.open(stdin, os.O_RDONLY), 0)
        os.execv(cmd[0], cmd)
    _, status, usage = os.wait4(pid, 0)
    with open(out, "w") as f: f.write("%d %d" % (usage.ru_minflt + usage.ru_majflt, usage.ru_maxrss))
    sys.exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--core")
    ap.add_argument("--show", action="store_true"); ap.add_argument("--table", type=int, default=0)
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); stage0 = os.path.join(os.path.abspath(a.build), "stage0")
    standard = "rt/prelude/standard.a68"; gnu = "rt/prelude/ga68compat.a68"; largest = "src/syntax/parser.a68"; modes = "tools/restyle-modes.txt"
    core = a.core.split() if a.core else []
    out_of_the_way = sorted(k for k in os.environ if k in ("GLIBC_TUNABLES", "LD_PRELOAD", "LD_AUDIT") or k.startswith("MALLOC_"))
    bad = runs = 0; table = []
    with tempfile.TemporaryDirectory(prefix="toolcost-") as tmp:
        env = dict((k, v) for k, v in os.environ.items() if k not in out_of_the_way); env["TMPDIR"] = tmp
        def text(name, s):   # (a text of this check's own, in its directory, named as it is given to the tools)
            os.makedirs(os.path.dirname(os.path.join(tmp, name)), exist_ok=True)
            with open(os.path.join(tmp, name), "w") as f: f.write(s)
            return name
        for name in [standard, gnu, largest, modes] + [x for x in core if x.endswith(".a68")]:   # (the tree's texts under their names)
            text(name, open(os.path.join(tree, name)).read())
        one = text("one.a68", ONE); long = text("long.a68", long_program()); accessing = text("accessing.a68", ACCESSING)
        for name, s in MODULES: text(name, s)
        none = text("none.in", ""); three = text("three.in", INPUTS)
        def kib(*files): return sum(os.path.getsize(os.path.join(tmp, f)) for f in files) / 1024
        # (the key of its bounds, what is said of it, the tool, its arguments ("@" begins the name of a text it is to write), its
        #  standard input, the directory it runs in, the kibibytes of the texts given)
        cases = []
        for key, layer, preludes, given in (("", "", ["--prelude", standard], [standard]), ("+gnu", ", the GNU names beside it", ["--prelude", standard, "--gnu", "--prelude", gnu], [standard, gnu])):
            for k, what, tool, args in (("modes", "the modes", "pa68modes", []), ("ident", "the identification", "pa68ident", []), ("coerce", "the coercions", "pa68coerce", []),
                                        ("scope", "the scopes", "pa68scope", []), ("effects", "the effects", "pa68effects", []), ("ir", "the lowering", "pa68ir", []),
                                        ("ir-opt", "the lowering and the optimiser", "pa68ir", ["--opt"]), ("run", "the reference interpreter", "pa68run", []),
                                        ("c", "the compiler through C", "pa68c", ["-o", "@.c"]), ("c-opt", "the compiler through C, the optimiser", "pa68c", ["--opt", "-o", "@.c"]),
                                        ("native", "the compiler natively", "pa68c", ["--native", "-o", "@.s"]), ("native-opt", "the compiler natively, the optimiser", "pa68c", ["--native", "--opt", "-o", "@.s"])):
                cases.append((k + key, what + layer, tool, args + preludes + [one], none, kib(one, *given)))
        p = ["--prelude", standard]
        for k, what, tool, args in (("long-ir", "the lowering", "pa68ir", []), ("long-c", "the compiler through C", "pa68c", ["-o", "@.c"]), ("long-native", "the compiler natively", "pa68c", ["--native", "-o", "@.s"])):
            cases.append((k, what + ", a program of three hundred lines", tool, args + p + [long], none, kib(long, standard)))
        found = [name for name, _ in MODULES]
        for k, what, args in (("modules-c", "the compiler through C", ["-o", "@.c"]), ("modules-native", "the compiler natively", ["--native", "-o", "@.s"])):
            cases.append((k, what + ", three modules found", "pa68c", args + p + [accessing], none, kib(accessing, standard, *found)))
        for k, what, args, stdin in (("session", "the interpreting session, no input", [], none), ("session-3", "the interpreting session, three inputs", [], three),
                                     ("session-native", "the compiled session, no input", ["--native"], none), ("session-native-3", "the compiled session, three inputs", ["--native"], three)):
            cases.append((k, what, "pa68i", args + p, stdin, kib(stdin, standard)))
        if core:
            cases.append(("core", "the compiler on the runtime core", "pa68c", core + ["-o", "@.c"], none, kib(*[x for x in core if x.endswith(".a68")])))
        for k, what, tool, args, given in (("lex", "the lexer on the standard prelude", "pa68lex", [standard], [standard]), ("skel", "the skeleton on the standard prelude", "pa68skel", [standard], [standard]),
                                           ("parse", "the parser on the standard prelude", "pa68parse", [standard], [standard]),
                                           ("neutralize", "the neutralizer on the largest module", "pa68neutralize", [largest, "-o", "@.a68"], [largest]),
                                           ("restyle", "the restyle tool's check of the largest module", "pa68restyle", ["--modes", modes, "--check", largest], [largest, modes])):
            cases.append((k, what, tool, args, none, kib(*given)))
        count = os.path.join(tmp, "count")
        def once(tool, args, stdin):
            written = os.path.join(tmp, "written"); wanted = [written + x[1:] for x in args if x.startswith("@")]
            for w in wanted:
                if os.path.exists(w): os.remove(w)
            if os.path.exists(count): os.remove(count)
            cmd = [sys.executable, os.path.abspath(__file__), "--measure", count, os.path.join(tmp, stdin), os.path.join(stage0, tool)] + [(written + x[1:] if x.startswith("@") else x) for x in args]
            r = run_limited(cmd, 600, cwd=tmp, env=env)
            if limited.tool_crashed(r.stderr, r.returncode if isinstance(r.returncode, int) else None):   # (a tool that died on itself is run once more and noted)
                limited.flake("toolcost " + tool, r.stderr); r = run_limited(cmd, 600, cwd=tmp, env=env)
            faults, held = (int(x) for x in open(count).read().split()) if os.path.exists(count) else (-1, -1)
            return r, faults, held, [w for w in wanted if not os.path.exists(w) or os.path.getsize(w) == 0]
        for key, what, tool, args, stdin, given in cases:
            runs += 1
            if a.table:
                took = [once(tool, args, stdin) for _ in range(a.table)]
                f = [t[1] for t in took]; h = [t[2] for t in took]
                table.append((key, what, max(f) * 1.02 / given, (max(h) * 1.05 + 4096) / given, min(f), max(f), min(h), max(h), [t[0].returncode for t in took if t[0].returncode != 0 or t[3]]))
                continue
            r, faults, held, missing = once(tool, args, stdin)
            most_faults, most_held = BOUNDS.get(key, (0, 0))
            if a.show:
                print("  %-64s %7d page faults (%8.2f a kibibyte of %4d; the bound %8.2f), %7d KB at the most (%8.2f; the bound %8.2f)"
                      % (what, faults, faults / given, given, most_faults, held, held / given, most_held))
            if r.returncode != 0:
                bad += 1; print("TOOLCOST FAIL %s: status %s\n%s" % (what, r.returncode, r.stderr[:300]))
            elif missing:
                bad += 1; print("TOOLCOST FAIL %s: status 0 and the text is not written (%s)" % (what, os.path.basename(missing[0])))
            else:
                if faults > most_faults * given:
                    bad += 1
                    print("TOOLCOST FAIL %s: %d page faults, %.2f for a kibibyte of the %d given; the bound is %.2f a kibibyte (%d)"
                          % (what, faults, faults / given, given, most_faults, most_faults * given))
                if held > most_held * given:
                    bad += 1
                    print("TOOLCOST FAIL %s: %d KB held at the most, %.2f for a kibibyte of the %d given; the bound is %.2f a kibibyte (%d)"
                          % (what, held, held / given, given, most_held, most_held * given))
    limited.report_flakes()
    if a.table:
        for key, what, bf, bh, f0, f1, h0, h1, wrong in table:
            print("    %-22s (%9.2f, %9.2f),   # %s: %d to %d page faults (%.2f %%), %d to %d KB (%.2f %%)%s"
                  % ('"%s":' % key, bf, bh, what, f0, f1, 100.0 * (f1 - f0) / max(f1, 1), h0, h1, 100.0 * (h1 - h0) / max(h1, 1), "  WRONG: %s" % wrong if wrong else ""))
        return
    if out_of_the_way: print("toolcost: not handed on to the tools: " + ", ".join(out_of_the_way))
    if not a.core: print("toolcost: not tried: the compilation of the runtime core (no --core)")
    print("toolcost: %d runs of the tools of the bootstrap stage with bounds on their page faults and on the storage they hold, %d beyond them or wrong" % (runs, bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--measure"]: measure(sys.argv[2], sys.argv[3], sys.argv[4:])
    main()
