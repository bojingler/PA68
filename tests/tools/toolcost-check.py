#!/usr/bin/env python3
"""toolcost-check.py --build BUILD [--tree DIR] [--core "ARGUMENTS"] [--show] [--table N]

What a tool of the bootstrap stage asks of the system for a compilation (X99).  A program that the bootstrap
compiler builds copies a row wherever it is yielded, given as a value or ascribed, a structure with all its rows,
and gives nothing back: what it asks for stays, and every page of it is a page fault.  A compilation of a program
of one line (which is the compilation of the standard prelude) took a gigabyte and 250 000 page faults so, and the
system time of a whole check is these faults: one takes 0.6 microseconds when a compilation runs alone and 2.8
with 32 side by side.  The largest askers are out (the text of a compilation handed on by its name and written
from its row, the facts about the modules found once a pass, the linked program handed up by its name, the
reports given the units alone; doc/validation/properties.md, "What a compilation asks of the system"), and no output
shows that: only a count does.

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
  - a program with one parallel loop of fifty statements, natively with --vec and by pa68ir --vec-texts: the texts of a
    loop's body for devices, written a line a directive (a copy of the whole text for every line took five gigabytes and
    more, by the square of the body's length);
  - a program with a module of four hundred routines that a C function may be given, and one durable trampoline,
    natively and through C: whose text each of them stands in is told the runtime (callback_texts in IR), and the
    rows of the program given to a routine for each took sixty gigabytes of the compiler on itself;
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

def body_program(n):
    """a DPAR FOR whose body has n statements, all of which a device can do: its texts for devices grow with n"""
    lines = ["BEGIN", "  INT n = 900; VEC [1 : n] REAL a; VEC [1 : n] INT b; FOR q TO n DO a[q] := q / 7.0; b[q] := q * 31 MOD 1009 OD;",
             "  [] REAL r = DPAR FOR i TO n DO REAL x := a[i], y := 1.0; INT k := b[i];"]
    for j in range(n):
        lines.append("    x := x * 0.%d + a[(i + %d) MOD n + 1]; (k > %d | y := y + x; k := k * 5 MOD 1013 | k := k + b[(k + %d) MOD n + 1]);" % (j % 89 + 10, j * 7, j * 13 % 1000, j))
    lines += ["    x + y + k OD;", "  print ((fixed (r[n], 0, 4), new_line))", "END"]
    return "\n".join(lines) + "\n"

def callback_program(n):
    """a module with n routines whose mode maps as a callback, each handed on as a value, and one durable trampoline"""
    lines = ["BEGIN", "  MODE Handler = PROC (INT) INT; PROC durable = (Handler h) FOREIGN: NEST PA68 \"callback\";", "  MODULE Many =", "    DEF PUB [1 : %d] Handler table; INT base := 1;" % n]
    for k in range(1, n + 1): lines.append("        PROC step_%d = (INT x) INT: x + base + %d; table[%d] := step_%d;" % (k, k, k, k))
    lines += ["        SKIP", "    POSTLUDE print ((\"the postlude\", new_line))", "    FED;", "  ACCESS Many BEGIN FOREIGN f = durable (table[1]); print ((whole (table[2] (3), 0), new_line)) END", "END"]
    return "\n".join(lines) + "\n"

# What a run may take: its page faults and the kilobytes of its largest resident set, each a kibibyte of the texts
# given.  Written by --table 12 on the build of X99 (a fiftieth above the most page faults; a twentieth and four
# megabytes above the largest resident set), with what the twelve runs took behind each line.
# Taken anew for the formats series (X130, X127, X131, X132; 2026-11-22) on its top: a compilation asks within 2.3 %
# a kibibyte of what it asked with X126's prelude, the native one 0.5 % less (X130 put the states of a file's format
# and its picture taken ahead in a record of their own, X127 names a text by its place in a table: before, every
# transput routine's mode spelled the states and pictures in full for the descriptors' names of the native text,
# and the series' first form asked 11.6 % more); the lowering's +2 % is a step, the IR of a program of one line
# crossing 32768 instructions, where its rows double.
# Taken anew for X153 (2026-11-28) on its top, against the build before (b1a1daa) run by run: the effects pass asks
# 1.9 % more for a program of one line (rows a node for the analysis of modules of ranges and of modes whose bounds are
# routines, D80), the lowering 1.5 % (its marks), the compiler through C 2.6 % (behind the lowering, the C emitter's
# table of the truth offsets of rows lent whole: a string an instruction) and natively 0.8 %; the sessions 0.3 to 1.2 %;
# the passes before the effects and the base tools as they were (within 0.03 %).  Nothing of it is a copy at a call.
# The interpreting session's two lines taken anew for X256: it elaborates the units given before its first prompt, as the
# compiled session does, so it compiles the standard prelude that this check gives it once more, with no input and with
# three.  "session-start" is the start of a session that is given no unit, as a user has it: nothing is compiled there.
# The compiled session's two lines taken anew for X171c (2026-11-30): it writes every routine of the prelude natively at
# the build's level, and the text is longer there (the scalar SSE lines in their VEX forms from x86-64-v4 on, the REAL
# homes' stores and loads), 3.8 % (no input) and 1.9 % (three inputs) more than X171a; counted by source line, the more
# is the copy of the longer text out of emit_chunk.  A program compiled natively asks within 0.6 % of what it asked.
# The six lines of the compiler through C taken anew for X221 (2026-12-18) on its top, against the build before (dee4929f)
# run by run: 2.1 to 2.5 % more page faults (a program of one line 108 428 to 110 792; the optimiser's 133 027 to 136 232),
# counted by source line the C emitter's raw_hole, 13 MB to 20 MB: the complex operations of the prelude and of the program
# under the real check, their parts made, checked and then made into the value (mk_c, st_c).  Natively and every pass before
# the emitters as they were (within 0.03 %): the coercer's denotation check by NUMTEXT (E-MODE-139) asks nothing to speak of.
BOUNDS = {
    "modes":               (   108.92,    452.87),   # the modes: 33175 to 33187 page faults (0.04 %), 128024 to 130140 KB (1.63 %)
    "ident":               (   128.24,    532.39),   # the identification: 39059 to 39073 page faults (0.04 %), 152632 to 153676 KB (0.68 %)
    "coerce":              (   148.13,    615.37),   # the coercions: 45125 to 45132 page faults (0.02 %), 175136 to 178236 KB (1.74 %)
    "scope":               (   193.50,    802.05),   # the scopes: 58944 to 58956 page faults (0.02 %), 230436 to 233488 KB (1.31 %)
    "effects":             (   172.04,    712.12),   # the effects: 52406 to 52417 page faults (0.02 %), 203856 to 206872 KB (1.46 %)
    "ir":                  (   235.42,    975.07),   # the lowering: 71721 to 71730 page faults (0.01 %), 281644 to 284700 KB (1.07 %)
    "ir-opt":              (   308.60,   1276.13),   # the lowering and the optimiser: 94017 to 94026 page faults (0.01 %), 368688 to 373808 KB (1.37 %)
    "run":                 (   243.46,   1010.01),   # the reference interpreter: 74168 to 74178 page faults (0.01 %), 291900 to 295040 KB (1.06 %)
    "c":                   (   325.53,   1353.12),   # the compiler through C: 110792 to 110804 page faults (0.01 %), 438332 to 443520 KB (1.17 %)
    "c-opt":               (   400.26,   1659.78),   # the compiler through C, the optimiser: 136232 to 136244 page faults (0.01 %), 542796 to 544920 KB (0.39 %)
    "native":              (   428.90,   1780.45),   # the compiler natively: 130672 to 130680 page faults (0.01 %), 519308 to 523076 KB (0.72 %)
    "native-opt":          (   466.53,   1933.19),   # the compiler natively, the optimiser: 142135 to 142143 page faults (0.01 %), 564408 to 568284 KB (0.68 %)
    "modes+gnu":           (   111.08,    460.82),   # the modes, the GNU names beside it: 34524 to 34532 page faults (0.02 %), 134176 to 135260 KB (0.80 %)
    "ident+gnu":           (   130.08,    538.81),   # the identification, the GNU names beside it: 40426 to 40437 page faults (0.03 %), 156764 to 158812 KB (1.29 %)
    "coerce+gnu":          (   149.97,    623.56),   # the coercions, the GNU names beside it: 46609 to 46622 page faults (0.03 %), 181328 to 184404 KB (1.67 %)
    "scope+gnu":           (   194.57,    806.56),   # the scopes, the GNU names beside it: 60476 to 60486 page faults (0.02 %), 237584 to 239668 KB (0.87 %)
    "effects+gnu":         (   174.06,    721.73),   # the effects, the GNU names beside it: 54098 to 54110 page faults (0.02 %), 210948 to 214052 KB (1.45 %)
    "ir+gnu":              (   236.60,    979.43),   # the lowering, the GNU names beside it: 73540 to 73552 page faults (0.02 %), 288824 to 291872 KB (1.04 %)
    "ir-opt+gnu":          (   309.37,   1277.88),   # the lowering and the optimiser, the GNU names beside it: 96161 to 96173 page faults (0.01 %), 378940 to 382000 KB (0.80 %)
    "run+gnu":             (   244.48,   1017.06),   # the reference interpreter, the GNU names beside it: 75995 to 76002 page faults (0.01 %), 298052 to 303236 KB (1.71 %)
    "c+gnu":               (   325.81,   1355.72),   # the compiler through C, the GNU names beside it: 114218 to 114232 page faults (0.01 %), 454704 to 457848 KB (0.69 %)
    "c-opt+gnu":           (   399.71,   1656.55),   # the compiler through C, the optimiser, the GNU names beside it: 140132 to 140143 page faults (0.01 %), 558172 to 560312 KB (0.38 %)
    "native+gnu":          (   429.13,   1782.38),   # the compiler natively, the GNU names beside it: 133393 to 133403 page faults (0.01 %), 530700 to 534352 KB (0.68 %)
    "native-opt+gnu":      (   465.42,   1928.19),   # the compiler natively, the optimiser, the GNU names beside it: 144676 to 144684 page faults (0.01 %), 572904 to 578384 KB (0.95 %)
    "long-ir":             (   248.35,   1028.95),   # the lowering, a program of three hundred lines: 79088 to 79094 page faults (0.01 %), 311340 to 314428 KB (0.98 %)
    "long-c":              (   349.73,   1452.19),   # the compiler through C, a program of three hundred lines: 123854 to 123863 page faults (0.01 %), 493580 to 495728 KB (0.43 %)
    "long-native":         (   480.81,   1994.26),   # the compiler natively, a program of three hundred lines: 153113 to 153126 page faults (0.01 %), 608444 to 613068 KB (0.75 %)
    # (V7d) a body's texts for devices: with a trim of the text for every line of it the first took 10.4 GB and 2 608 267 page faults,
    # the second 38.9 GB; the build before V7d, with one text the less, 5.2 and 18.2 GB.  Written by --table 12
    "body-native":         (   522.18,   2165.26),   # the compiler natively with --vec, a parallel loop of fifty statements: 198590 to 198605 page faults (0.01 %), 791676 to 796104 KB (0.56 %)
    "body-texts":          (   274.78,   1138.76),   # the texts of bodies for devices, a parallel loop of fifty statements: 104498 to 104509 page faults (0.01 %), 413732 to 416840 KB (0.75 %)
    "callbacks-c":         (   361.56,   1502.25),   # the compiler through C, a module of callbacks: 150007 to 150017 page faults (0.01 %), 598048 to 601600 KB (0.59 %)
    "callbacks-native":    (   502.50,   2084.07),   # the compiler natively, a module of callbacks: 208482 to 208498 page faults (0.01 %), 830884 to 836112 KB (0.63 %)
    "modules-c":           (   340.96,   1416.96),   # the compiler through C, three modules found: 116141 to 116156 page faults (0.01 %), 461868 to 465024 KB (0.68 %)
    "modules-native":      (   446.86,   1854.90),   # the compiler natively, three modules found: 136266 to 136278 page faults (0.01 %), 541884 to 545628 KB (0.69 %)
    "session":             (   293.31,   1216.53),   # the interpreting session, no input: 109772 to 109784 page faults (0.01 %), 435264 to 438424 KB (0.72 %)
    "session-start":       (     7.72,     47.65),   # the interpreting session given no unit, no input: 2880 to 2890 page faults (0.35 %), 13356 to 13424 KB (0.51 %)
    "session-3":           (  1105.88,   4533.52),   # the interpreting session, three inputs: 413971 to 413980 page faults (0.00 %), 1640520 to 1644704 KB (0.25 %)
    "session-native":      (  1199.43,   4755.66),   # the compiled session, no input: 374143 to 374163 page faults (0.01 %), 1434836 to 1437248 KB (0.17 %)
    "session-native-3":    (  2305.68,   9187.23),   # the compiled session, three inputs: 719360 to 719387 page faults (0.00 %), 2771552 to 2780672 KB (0.33 %)
    "core":                (   348.40,   1447.02),   # the compiler on the runtime core: 147730 to 147740 page faults (0.01 %), 590068 to 592184 KB (0.36 %)
    "lex":                 (    82.87,    345.55),   # the lexer on the standard prelude: 25240 to 25247 page faults (0.03 %), 97312 to 98360 KB (1.07 %)
    "skel":                (    60.93,    260.96),   # the skeleton on the standard prelude: 20386 to 20395 page faults (0.04 %), 79924 to 80960 KB (1.28 %)
    # (X214) the prelude of X214 has more tokens than the lexer's row holds after its eighth doubling (2 n + 256: 65280),
    # and the skeleton tool copies that row whole where the bootstrap compiler yields it: the ninth doubling is a step of
    # a quarter in its page faults (16 658 on the prelude of X213, 20 183 on that of X214, the same with the tool of
    # the build before); the lexer and the parser on the same text stay within their bounds
    "parse":               (   140.42,    591.29),   # the parser on the standard prelude: 42768 to 42776 page faults (0.02 %), 168988 to 171084 KB (1.23 %)
    "neutralize":          (    42.88,    220.24),   # the neutralizer on the largest module: 3246 to 3254 page faults (0.25 %), 12296 to 12336 KB (0.32 %)
    "restyle":             (    43.92,    215.79),   # the restyle tool's check of the largest module: 3396 to 3404 page faults (0.24 %), 12292 to 12348 KB (0.45 %)
    # (X219) the lexer keeps at most 200 diagnostics of either kind and makes no message beyond them (without the bound a
    # malformed sequence in each of 100 000 comments took 2.2 GB, and the build before X219 704 MB on the second text);
    # the tool says what it found and ends with 3, and the first 200 by their places are said (the second text has more
    # than 200 of each kind: 400 said is the cut left out).  Written by --table 12
    "lex-malformed":       (    15.40,     62.47),   # the lexer on 100 000 comments with a malformed sequence each: 11787 to 11793 page faults (0.05 %), 42528 to 42580 KB (0.12 %)
    "lex-unworthy":        (   131.17,    537.44),   # the lexer on 100 000 lines: a character not allowed, one in a format text, a malformed comment: 58601 to 58607 page faults (0.01 %), 227040 to 229376 KB (1.02 %)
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
        for key, layer, preludes, given in (("", "", ["--standard", standard], [standard]), ("+gnu", ", the GNU names beside it", ["--standard", standard, "--gnu", "--standard", gnu], [standard, gnu])):
            for k, what, tool, args in (("modes", "the modes", "pa68modes", []), ("ident", "the identification", "pa68ident", []), ("coerce", "the coercions", "pa68coerce", []),
                                        ("scope", "the scopes", "pa68scope", []), ("effects", "the effects", "pa68effects", []), ("ir", "the lowering", "pa68ir", []),
                                        ("ir-opt", "the lowering and the optimiser", "pa68ir", ["--opt"]), ("run", "the reference interpreter", "pa68run", []),
                                        ("c", "the compiler through C", "pa68c", ["-o", "@.c"]), ("c-opt", "the compiler through C, the optimiser", "pa68c", ["--opt", "-o", "@.c"]),
                                        ("native", "the compiler natively", "pa68c", ["--native", "-o", "@.s"]), ("native-opt", "the compiler natively, the optimiser", "pa68c", ["--native", "--opt", "-o", "@.s"])):
                cases.append((k + key, what + layer, tool, args + preludes + [one], none, kib(one, *given)))
        p = ["--standard", standard]
        for k, what, tool, args in (("long-ir", "the lowering", "pa68ir", []), ("long-c", "the compiler through C", "pa68c", ["-o", "@.c"]), ("long-native", "the compiler natively", "pa68c", ["--native", "-o", "@.s"])):
            cases.append((k, what + ", a program of three hundred lines", tool, args + p + [long], none, kib(long, standard)))
        body = text("body.a68", body_program(50))
        for k, what, tool, args in (("body-native", "the compiler natively with --vec", "pa68c", ["--native", "--vec=sim:/dev/null", "-o", "@.s"]),
                                    ("body-texts", "the texts of bodies for devices", "pa68ir", ["--vec-texts"])):
            cases.append((k, what + ", a parallel loop of fifty statements", tool, args + p + [body], none, kib(body, standard)))
        calls = text("calls.a68", callback_program(400))
        for k, what, args in (("callbacks-c", "the compiler through C", ["-o", "@.c"]), ("callbacks-native", "the compiler natively", ["--native", "-o", "@.s"])):
            cases.append((k, what + ", a module of callbacks", "pa68c", args + p + [calls], none, kib(calls, standard)))
        found = [name for name, _ in MODULES]
        for k, what, args in (("modules-c", "the compiler through C", ["-o", "@.c"]), ("modules-native", "the compiler natively", ["--native", "-o", "@.s"])):
            cases.append((k, what + ", three modules found", "pa68c", args + p + [accessing], none, kib(accessing, standard, *found)))
        cases.append(("session-start", "the interpreting session given no unit, no input", "pa68i", [], none, kib(standard)))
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
        many_bad = os.path.join(tmp, "many_bad.a68"); many_odd = os.path.join(tmp, "many_odd.a68")
        open(many_bad, "wb").write(b"BEGIN\n" + b"# a\x80b #\n" * 100000 + b"SKIP END\n")
        open(many_odd, "wb").write(b"BEGIN\n" + (b"\x01\n" + b"$ \x01 $\n" + b"# \x80 #\n") * 33334 + b"SKIP END\n")
        for k, what, text in (("lex-malformed", "the lexer on 100 000 comments with a malformed sequence each", many_bad),
                              ("lex-unworthy", "the lexer on 100 000 lines: a character not allowed, one in a format text, a malformed comment", many_odd)):
            cases.append((k, what, "pa68lex", [os.path.basename(text)], none, kib(os.path.basename(text))))   # (named in tmp, where it runs: the length of a path moves page faults)
        refused = {"lex-malformed", "lex-unworthy"}   # (X219) the tool refuses the text: status 3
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
                table.append((key, what, max(f) * 1.02 / given, (max(h) * 1.05 + 4096) / given, min(f), max(f), min(h), max(h), [t[0].returncode for t in took if t[0].returncode != (3 if key in refused else 0) or t[3]]))
                continue
            r, faults, held, missing = once(tool, args, stdin)
            most_faults, most_held = BOUNDS.get(key, (0, 0))
            if a.show:
                print("  %-64s %7d page faults (%8.2f a kibibyte of %4d; the bound %8.2f), %7d KB at the most (%8.2f; the bound %8.2f)"
                      % (what, faults, faults / given, given, most_faults, held, held / given, most_held))
            if r.returncode != (3 if key in refused else 0):
                bad += 1; print("TOOLCOST FAIL %s: status %s\n%s" % (what, r.returncode, r.stderr[:300]))
            elif key in refused and r.stderr.count(": error E-LEX-") != 200:
                bad += 1; print("TOOLCOST FAIL %s: %d diagnostics said, where the lexer keeps the first 200 by their places" % (what, r.stderr.count(": error E-LEX-")))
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
