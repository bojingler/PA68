#!/usr/bin/env python3
"""lookupcost-check.py --build BUILD [--tree DIR] [--show]

What the front end's lookups cost as a program grows (X173).  Until X173 the parser, the mode pass, the identification
and the coercer answered their questions by scans of every entry of the compilation: the indicants of a bold word for
every range around it (also where the word is declared in many other ranges), every mode at every interning, every key of a round of the mode equivalence, every declaration
in force for a formula's operator or an identifier, every carrier for a balance.  A program twice as long took four
times as long there.  The lookups follow chains of their key now, and no output shows which way they went: only the
time does.

So programs are generated here at two sizes, one for each kind of lookup, and the front end
of the bootstrap stage (pa68coerce: lexer, parser, modes, identification, coercions) is run on each.  What a size
costs is its time less that of a program of one line (the standard prelude, which every compilation pays); four
times the text must cost less than RATIO (8) times the smaller one, and a little (SLACK, 0.2 s).  A scan of every
entry grows with the square of the text (sixteen times), a chain with the text (four).  The build before X173 is
beyond the bound in every shape (its figures are in the slice's commit message).  (X188) The shape "ranges" is the
pass of the effects too (it reads the routine bounds of the modes module's bound_facts): blocks that declare the same spellings, the first form of
X188f's rule walked every declaration of a spelling for every lookup.  (X186) One shape is the effects
pass's (pa68effects): the walk of D80's candidates along a chain of texts, once for every candidate until the review
of X186c (a bound of the walk made once is the remedy).  (X200's review) Three shapes are the walk of what applying a mode
brings (bound_reach): a chain of modes whose plain bounds generate the one before (the scope pass), and levels of modes
that generate the level below three times, applied in a body (the effects pass) and in a routine text (the scope pass):
the first form of X200 was quadratic on the chain and exponential on the levels; and levels of two modes that generate
both modes below (a walk without its marks goes through 2 to the n paths).  (X209, the second Beta 1 review's F1 and
F3) Four shapes are X205's judgments of what a pure routine text calls (pa68effects): a chain of identities each
choosing the identity before twice, one each a case clause of seven alternatives, one of routines that yield routines
chosen so (the yields), and a plain chain of a thousand identities.  X205 followed every path (2 to the n, 7 to the n:
2.6 GB at twenty links) and refused a chain longer than 32 links; every judgment is asked once a node now.  (X248)
Two texts are compared with a twin of the same length: a module compiled apart with a chain of pure routines, each a
second name of the one before or calling it, and the same module without the word PURE.  What the interface says of the
purity of each follows from the one before; the first form of X248 went over the whole chain again for every link.
The one must cost at most TWIN (1.5) times the other (pa68c --native --module).  The texts are written into a
directory of the check's own; a run that ends with a diagnostic fails.  Each shape is measured in ROUNDS rounds (five):
the program of one line, the small text and the large one in turn, each time the least of two runs, the differences
formed within the round, and the bound applied to the medians of the differences over the rounds (X180: a baseline
measured once at the start, under the load of a validation's lanes, read twice its time and failed the check).

--show prints the figures of every run; --only NAME,... measures those shapes alone."""
import argparse, statistics, os, resource, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)

RATIO, SLACK, SMALL, RANGES, TWIN = 8.0, 0.2, 3000, 16000, 1.5

def indicants(n):   # the parser's role_of and prio_of: operators with priorities in the outer range, formulas deep inside
    head = ["PRIO OP%dX = 5;\nOP OP%dX = (INT a, b) INT: a + b;" % (k, k) for k in range(n)]
    body = ["v := v OP%dX 1;" % k for k in range(n)]
    return "BEGIN\n" + "\n".join(head) + "\nINT v := 0;\n" + "(((((\n" + "\n".join(body) + "\nSKIP)))));\nprint ((whole (v, 0), newline))\nEND\n"

def carriers(n):    # the coercer's carriers: balances in the operands of formulas, each settled when its operator is found
    lines = ["v := v + (b | 1 | 2) * (b | %d | 3);" % (k % 7) for k in range(n)]
    return "BEGIN\nBOOL b = TRUE; INT v := 0;\n" + "\n".join(lines) + "\nprint ((whole (v, 0), newline))\nEND\n"

def modes(n):       # the mode pass: many structures that refer to themselves (refine's keys, cycle_avoiding's marks)
    decls = ["MODE M%dX = STRUCT (INT f%d, REF M%dX next);" % (k, k, k) for k in range(n)]
    return "BEGIN\n" + "\n".join(decls) + "\nSKIP\nEND\n"

def interning(n):   # find_or_add: routines of distinct modes, every one interned as the passes ask for it
    decls = ["PROC p%d = (STRUCT (INT a%d, REAL b) s) INT: a%d OF s;" % (k, k, k) for k in range(n)]
    return "BEGIN\n" + "\n".join(decls) + "\nSKIP\nEND\n"

def identifiers(n): # the identification: many declarations in one range, the first of them applied deep inside again and again
    decls = ["INT i%d = %d;" % (k, k) for k in range(n)]
    uses = ["v := i0 + i0 - v;" for k in range(n)]
    return "BEGIN\n" + "\n".join(decls) + "\nINT v := 0;\n((((\n" + "\n".join(uses) + "\nSKIP))));\nprint ((whole (v, 0), newline))\nEND\n"

def siblings(n):    # one mode indication, priority and operator declared and applied in each of many sibling ranges: a lookup
                    # in one range must not pass the word's indicants and declarations of all the others (role_of, prio_of,
                    # find_declared; the first form of X173 keyed its chains by the symbol alone)
    blocks = ["BEGIN MODE Ma = INT; PRIO PLUS = %d; OP PLUS = (Ma a, b) Ma: a + b; Ma v = %d; Ma w = v PLUS 1; SKIP END;"
              % (1 + k % 9, k) for k in range(n)]
    return "BEGIN\n" + "\n".join(blocks) + "\nSKIP\nEND\n"

def routines(n):    # a local mode of one name in each of many routines, as programs declare a node type where they use it,
                    # applied in a range inside the routine's (a lookup there finds none of its own, then the routine's)
    decls = ["PROC r%d = (INT x) INT: (MODE Node = STRUCT (INT v, REF Node next); (Node a, b; REF Node r = a; next OF a := b;"
             " v OF a := x; v OF r));" % k for k in range(n)]
    return "BEGIN\n" + "\n".join(decls) + "\nSKIP\nEND\n"

def chains(n):      # (X186) the effects pass's walk of D80's candidates: an identifier declared before a mode whose bound
                    # applies it (a candidate: the mode is there from the beginning of its range), the mode applied in a
                    # routine that calls the routine before it, so that every candidate's text leads along the whole chain
    lines = ["PROC p0 = INT: 0;"] + ["INT n%d = %d;\nMODE M%dX = [1 : n%d] INT;\nPROC p%d = INT: (M%dX a; UPB a + p%d);"
                                     % (k, k % 7 + 1, k, k, k, k, k - 1) for k in range(1, n + 1)]
    return "BEGIN\n" + "\n".join(lines) + "\nprint ((whole (p%d, 0), newline))\nEND\n" % n

def ranges(n):      # (X188) many blocks that declare the same spellings, each bound naming its own mode in a branch never
                    # taken: the first form of routine_bounds (now bound_facts) looked a mode up among every declaration of its spelling, in every range
    blocks = ["BEGIN MODE A = [1 : (FALSE | UPB HEAP A | %d)] INT; A a; total +:= UPB a END;" % (k % 7 + 1) for k in range(n)]
    return "BEGIN\nINT total := 0;\n" + "\n".join(blocks) + "\nprint ((whole (total, 0), newline))\nEND\n"

def mode_chain(n):  # (X200's review) a chain of modes, each plain bound generating the mode before, the last applied in a
                    # body: what applying a mode brings is walked once an application (bound_reach, the modes module); the
                    # first form of X200 walked the rest of the chain at every generator of a bound in the scope pass
    lines = ["MODE M0X = [1 : c] INT;"] + ["MODE M%dX = [1 : UPB HEAP M%dX + 1] INT;" % (k, k - 1) for k in range(1, n)]
    return ("BEGIN\nPROC holder = (INT c) INT:\nBEGIN\n" + "\n".join(lines)
            + "\n[] INT r = DPAR FOR i TO 3 DO M%dX x; UPB x OD;\nr[3]\nEND;\nprint ((whole (holder (2), 0), newline))\nEND\n" % (n - 1))

def mode_fan(n, body):   # (X200's review) n levels of modes, each plain bound generating the mode below three times: a walk
                         # without marks went through every path (3 to the n); applied in a body (the effects pass) or in a
                         # routine text (the scope pass)
    lines = ["MODE M0X = [1 : c] INT;"] + ["MODE M%dX = [1 : UPB HEAP M%dX + UPB HEAP M%dX + UPB HEAP M%dX] INT;" % (k, k - 1, k - 1, k - 1) for k in range(1, n)]
    use = ("[] INT r = DPAR FOR i TO 3 DO M%dX x; UPB x OD;\nr[3]" % (n - 1)) if body else ("PROC f = INT: (M%dX x; UPB x);\nf" % (n - 1))
    return "BEGIN\nPROC holder = (INT c) INT:\nBEGIN\n" + "\n".join(lines) + "\n" + use + "\nEND;\nprint ((whole (holder (1), 0), newline))\nEND\n"

def mode_diamond(n, body):   # (X200's repair) n levels of two modes, each plain bound generating both modes of the level below:
                             # 2 to the n paths through the graph of what applying a mode names; the marks of bound_reach visit
                             # each mode once a walk (the fan above names one mode three times from one bound, one edge)
    lines = ["MODE A0X = [1 : c] INT;", "MODE B0X = [1 : c] INT;"]
    for k in range(1, n):
        lines.append("MODE A%dX = [1 : UPB HEAP A%dX + UPB HEAP B%dX] INT;" % (k, k - 1, k - 1))
        lines.append("MODE B%dX = [1 : UPB HEAP B%dX + UPB HEAP A%dX] INT;" % (k, k - 1, k - 1))
    use = ("[] INT r = DPAR FOR i TO 3 DO A%dX x; UPB x OD;\nr[3]" % (n - 1)) if body else ("PROC f = INT: (A%dX x; UPB x);\nf" % (n - 1))
    return "BEGIN\nPROC holder = (INT c) INT:\nBEGIN\n" + "\n".join(lines) + "\n" + use + "\nEND;\nprint ((whole (holder (1), 0), newline))\nEND\n"

def firsts(n):      # routine modes whose first parameter is one mode: the interning behind the mode pass keys every child
    decls = ["PROC p%d = (INT i, STRUCT (INT a%d, REAL b) s) INT: a%d OF s + i;" % (k, k, k) for k in range(n)]
    return "BEGIN\n" + "\n".join(decls) + "\nSKIP\nEND\n"

def pure_chain(n, link, head, call):   # (X209) a pure routine text with a chain of n links, the last called
    lines = ["PURE PROC p = (BOOL c, INT k, INT x) INT:", "(PROC sq = (INT y) INT: y * y; PROC cu = (INT y) INT: y * y * y;", head]
    lines += [link % {"k": k, "j": k - 1} + ";" for k in range(2, n + 1)]
    lines.append(call % {"n": n} + ");")
    return "BEGIN\n" + "\n".join(lines) + "\nprint ((whole (p (TRUE, 1, 3), 0), newline))\nEND\n"

def purity_choices(n):   # each link chooses the one before twice; the last called, and yielded by a routine (the yields)
    return pure_chain(n, "PROC (INT) INT h%(k)d = (c | h%(j)d | h%(j)d)", "PROC (INT) INT h1 = (c | sq | cu);",
                      "PROC PROC (INT) INT mk = PROC (INT) INT: h%(n)d; h%(n)d (x) + mk (x)")

def purity_cases(n):     # each link a case clause of seven alternatives that all name the link before
    return pure_chain(n, "PROC (INT) INT h%(k)d = CASE k IN h%(j)d, h%(j)d, h%(j)d, h%(j)d, h%(j)d, h%(j)d OUT h%(j)d ESAC",
                      "PROC (INT) INT h1 = sq;", "h%(n)d (x)")

def purity_yields(n):    # routines that yield routines, each link choosing the one before twice: the yield of the last called
    return pure_chain(n, "PROC PROC (INT) INT m%(k)d = (c | m%(j)d | m%(j)d)", "PROC PROC (INT) INT m1 = PROC (INT) INT: sq;",
                      "m%(n)d (x)")

def purity_identities(n):   # a plain chain of identities (X205 refused one of more than 32 links as a cycle)
    return pure_chain(n, "PROC (INT) INT h%(k)d = h%(j)d", "PROC (INT) INT h1 = sq;", "h%(n)d (x)")

def marks_names(n, pure):    # (X248) every routine is a second name of the one before, the first a C function
    p = "PURE " if pure else ""
    return ("MODULE CHAIN = DEF PUB MODE Fn = %sPROC (REAL) REAL;\nFn f0 = NEST %sC \"floor\";\n" % (p, p)
            + "\n".join("PUB Fn f%d = f%d;" % (k, k - 1) for k in range(1, n + 1)) + "\nSKIP FED\n")

def marks_calls(n, pure):    # (X248) every routine calls the one before
    p = "PURE " if pure else ""
    return ("MODULE CHAIN = DEF PUB %sPROC (REAL) REAL p0 = NEST %sC \"floor\";\n" % (p, p)
            + "\n".join("PUB %sPROC p%d = (REAL x) REAL: p%d (x) + 1;" % (p, k, k - 1) for k in range(1, n + 1)) + "\nSKIP FED\n")

TWINS = [("marks_names", marks_names, 12000), ("marks_calls", marks_calls, 6000)]

# (the shape, the smaller of its two sizes and the tool: the identification's walks are diluted by the standard
#  prelude's declarations, which every walk met too, until the program's own are many more)
SHAPES = [("indicants", indicants, SMALL), ("carriers", carriers, SMALL), ("modes", modes, SMALL),
          ("interning", interning, SMALL), ("identifiers", identifiers, 4 * SMALL),
          ("siblings", siblings, SMALL), ("routines", routines, SMALL), ("firsts", firsts, SMALL),
          ("chains", chains, SMALL, "pa68effects"), ("ranges", ranges, RANGES, "pa68effects"),
          ("mode_chain", mode_chain, 2000, "pa68scope"), ("mode_fan_body", lambda n: mode_fan (n, True), 4, "pa68effects"),
          ("mode_fan_text", lambda n: mode_fan (n, False), 4, "pa68scope"),
          ("mode_diamond_body", lambda n: mode_diamond (n, True), 6, "pa68effects"),
          ("mode_diamond_text", lambda n: mode_diamond (n, False), 6, "pa68scope"),
          ("purity_choices", purity_choices, 5, "pa68effects"), ("purity_cases", purity_cases, 2, "pa68effects"),
          ("purity_yields", purity_yields, 5, "pa68effects"), ("purity_identities", purity_identities, 250, "pa68effects")]

ROUNDS = 5

def run(cmd, cwd):
    """the least time of two runs of cmd, and its status and diagnostics"""
    best = None
    for _ in range(2):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        p = limited.run_limited(cmd, 600, cwd=cwd)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        t = (after.ru_utime - before.ru_utime) + (after.ru_stime - before.ru_stime)
        best = t if best is None else min(best, t)
        if p.returncode != 0: return best, p.returncode, p.stderr
    return best, 0, p.stderr

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default=".")
    ap.add_argument("--show", action="store_true"); ap.add_argument("--only", default="")
    a = ap.parse_args()
    def tool_of(shape): return os.path.join(os.path.abspath(a.build), "stage0", shape[3] if len(shape) > 3 else "pa68coerce")
    tool = tool_of(("one", None, 0))
    std = os.path.join(os.path.abspath(a.tree), "rt", "prelude", "standard.a68")
    failures = 0
    with tempfile.TemporaryDirectory(prefix="lookupcost-") as d:
        one = os.path.join(d, "one.a68"); open(one, "w").write("BEGIN SKIP END\n")
        _, status, err = run([tool, "--standard", std, one], d)
        if status != 0 or err.strip(): sys.exit("lookupcost-check: a program of one line is refused: " + err.strip()[:200])
        only = [x for x in a.only.split(",") if x]
        for shape in [x for x in SHAPES if not only or x[0] in only]:
            name, make, small = shape[:3]; tool = tool_of(shape)
            paths = []
            for n in (small, 4 * small):
                path = os.path.join(d, "%s_%d.a68" % (name, n))
                open(path, "w").write(make(n)); paths.append(path)
            smalls, larges, ones, refused = [], [], [], False
            for _ in range(ROUNDS):   # (the baseline and both texts in turn: what a round reads, it reads under one load)
                t0, _, _ = run([tool, "--standard", std, one], d)
                round_times = []
                for n, path in zip((small, 4 * small), paths):
                    t, status, err = run([tool, "--standard", std, path], d)
                    if status != 0 or err.strip():
                        print("LOOKUP COST FAIL %s at %d: status %s, %s" % (name, n, status, (err.strip().splitlines() or ["no diagnostic"])[0]))
                        refused = True; break
                    round_times.append(t - t0)
                if refused: break
                ones.append(t0); smalls.append(round_times[0]); larges.append(round_times[1])
            if refused: failures += 1; continue
            t_small, t_large, t_one = statistics.median(smalls), statistics.median(larges), statistics.median(ones)
            bound = RATIO * t_small + SLACK
            ok = t_large <= bound
            if not ok: failures += 1
            if a.show or not ok:
                print("%s %s: %.2f s for %d, %.2f s for %d beyond a program of one line (%.2f s; medians of %d rounds); bound %.2f s, ratio %.1f"
                      % ("PASS" if ok else "LOOKUP COST FAIL", name, t_small, small, t_large, 4 * small, t_one, ROUNDS, bound, t_large / max(t_small, 1e-6)))
        for name, make, n in [x for x in TWINS if not only or x[0] in only]:
            paths = []
            for pure in (True, False):
                path = os.path.join(d, "%s_%s.a68" % (name, "pure" if pure else "plain")); open(path, "w").write(make(n, pure)); paths.append(path)
            ratios, times, refused = [], [], ""
            for _ in range(ROUNDS):
                pair = []
                for path in paths:
                    t, status, err = run([os.path.join(os.path.abspath(a.build), "stage0", "pa68c"), "--standard", std, "--native", "--module",
                                          "-o", path + ".s", path], d)
                    if status != 0 or err.strip(): refused = "status %s, %s" % (status, (err.strip().splitlines() or ["no diagnostic"])[0])
                    pair.append(t)
                if refused: break
                ratios.append(pair[0] / pair[1]); times.append(pair)
            ok = not refused and statistics.median(ratios) <= TWIN
            if not ok: failures += 1
            if refused: print("LOOKUP COST FAIL %s at %d: %s" % (name, n, refused))
            elif a.show or not ok:
                print("%s %s: %.2f s for %d pure routines, %.2f s for as many without the word; ratio %.2f (the median of %d rounds), bound %.1f"
                      % ("PASS" if ok else "LOOKUP COST FAIL", name, statistics.median(p[0] for p in times), n, statistics.median(p[1] for p in times),
                         statistics.median(ratios), ROUNDS, TWIN))
    print("lookupcost-check: %d shapes, %d beyond the bound" % (len([x for x in SHAPES + TWINS if not only or x[0] in only]), failures))
    sys.exit(1 if failures else 0)

main()
