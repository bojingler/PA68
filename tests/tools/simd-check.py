#!/usr/bin/env python3
"""simd-check.py --build BUILD [--floor N] [--jobs N] [--only PREFIX]: the runtime's vector kernels as programs see them (X170c): the
library's routines that give their work to a kernel (ROWS's operations and conversions, PARALLEL's sum_real and sum_int,
TEXTS's find_char, find_last_char and count_char) against the library's own loops, bit for bit, on every engine.

Generated programs: rows of every length from 0 to 70 and at both sides of every threshold (the vector widths, the
nodes of the tree, short_tree, the leaves of TEXTS, reduction_leaf), local (the data stack's far end) and on the heap,
from their first element and from their third (16 bytes off), of values that make the kernels' work tell (signed
zeros, subnormals, reals of unlike magnitude that tell the tree of a sum from its neighbours, integers near the ends,
results that are not finite and integers that leave the integers, which the kernels decline).  Each program prints
every element of every result as a decimal of 17 places (which tells every binary64 from every other, signed zeros
included), and compares every element with the plain loop written in the program, bit for bit (a zero's sign by
1 / x, where the check of reals is off).
- The reference interpreter declines every kernel: it runs the library's own loops, and is the oracle for the
  shorter programs (the longer ones would take it gigabytes).
- The native engine at the processor's level, at PA68_ISA=avx2 in a build for x86-64-v3 or the baseline (and in a
  baseline build at sse2 and sse4), with and without --opt, and the C path: the same text as the oracle where it ran, and none of the program's own comparisons
  fails anywhere.
- PA68_VEC_VERBOSE=1 makes the runtime say at its end how many calls its kernels took and declined: a compiled run
  takes some (else the check proves nothing of them) and the reference interpreter's line is absent.  (X269b) It counts
  the first call too: a program with exactly one search, or one count, says one taken.
The texts of failures: the overflow of an INT operation and a sum fail on the reference interpreter and the
interactive engine (which check overflow) where the kernel declined, at the library's element: a program apart."""
import argparse, os, re, shutil, subprocess, sys, tempfile, threading, concurrent.futures
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
threading.stack_size(16 * 1024 * 1024)

SHORT = list(range(0, 71)) + [127, 128, 129, 255, 256, 257, 511, 512, 513]   # (the reference interpreter runs these)
LONG = [1023, 1024, 1025, 2047, 2048, 2049, 12287, 12288, 12289, 16383, 16384, 16385, 16386, 65537]

def program(lengths, seed):
    """the text of a program over rows of these lengths"""
    out = ["ACCESS ROWS, PARALLEL, TEXTS", "BEGIN",
           "  INT state := %d;" % seed,
           "  PROC next = INT: BEGIN state := (state * 1103515245 + 12345) MOD 2147483648; state OVER 8192 END;   { the upper 18 places }",
           "  PROC a_real = REAL:",
           "    CASE next MOD 9 + 1 IN 9007199254740992.0, -9007199254740992.0, 1.0, - 0.0, 0.0, 1e-310, next / 7.0, 3.0e300, next / 262144.0 - 0.5 ESAC;",
           "  PROC an_int = INT: CASE next MOD 5 + 1 IN next - 131072, max int - 300000 - next, - max int + 300000 + next, next * next, - next ESAC;",
           "  INT failures := 0;",
           "  PROC same = (REAL x, y) BOOL: x = y AND (x /= 0.0 | TRUE | 1.0 / x = 1.0 / y);   { bit for bit, a zero's sign too (no NaN here) }",
           "  PROC one = (REAL x) STRING: (x - x = 0.0 | float (x, 25, 17, 4) | \"not finite\");",
           "  PROC show = ([] REAL r) VOID:   { every element of a short row; the ends of a long one, whose elements the program compares itself }",
           "    IF ELEMS r <= 70 THEN FOR i FROM LWB r TO UPB r DO print ((one (r[i]), (i MOD 4 = 0 | newline | \" \"))) OD",
           "    ELSE print ((one (r[LWB r]), \" \", one (r[LWB r + 1]), \" \", one (r[UPB r - 1]), \" \", one (r[UPB r]), newline)) FI;",
           "  PROC show_int = ([] INT r) VOID:",
           "    IF ELEMS r <= 70 THEN FOR i FROM LWB r TO UPB r DO print ((whole (r[i], 0), (i MOD 8 = 0 | newline | \" \"))) OD",
           "    ELSE print ((whole (r[LWB r], 0), \" \", whole (r[UPB r], 0), newline)) FI;",
           "  PROC check = (STRING what, BOOL ok) VOID: IF NOT ok THEN failures +:= 1; print ((\"MISMATCH \", what, newline)) FI;"]
    blocks = 0
    for n in lengths:
        for where in ("LOC", "HEAP"):
            for first in (1, 3):
                tag = "%d %s %d" % (n, where, first); blocks += 1
                out += ["  PROC block%d = VOID:   { a routine a block: the C compiler takes each by itself }" % blocks, "  BEGIN",
                        "    REF [] REAL xs = %s [1 : %d + 2] REAL, ys = %s [1 : %d + 2] REAL; REF [] INT ks = %s [1 : %d + 2] INT, ms = %s [1 : %d + 2] INT;" % (where, n, where, n, where, n, where, n),
                        "    FOR i TO %d + 2 DO xs[i] := a_real; ys[i] := a_real; ks[i] := an_int; ms[i] := next - 131072 OD;" % n,
                        "    [] REAL x = xs[%d : %d + %d - 1], y = ys[%d : %d + %d - 1]; [] INT k = ks[%d : %d + %d - 1], m = ms[%d : %d + %d - 1];" % ((first, first, n) * 4),
                        "    REAL s = ys[%d + 1];   { a signed zero now and then: a broadcast must keep its sign }" % n,
                        '    print (("rows %s", newline));' % tag]
                # element-wise REAL: the result and the plain loop
                for op, expr in (("+", "x[i] + y[i]"), ("-", "x[i] - y[i]"), ("*", "x[i] * y[i]"), ("/", "x[i] / y[i]")):
                    out += ["    BEGIN [] REAL r = x %s y; BOOL ok := TRUE;" % op,
                            "          FOR i FROM LWB x TO UPB x DO REAL want = %s; (want - want = 0.0 | ok := ok AND same (r[i], want)) OD;" % expr,
                            '          check ("%s %s", ok); show (r) END;' % (tag, op)]
                for op, expr in (("x + s", "x[i] + s"), ("s + x", "s + x[i]"), ("x - s", "x[i] - s"), ("s - x", "s - x[i]"), ("x * s", "x[i] * s"),
                                 ("s * x", "s * x[i]"), ("x / s", "x[i] / s"), ("- x", "- x[i]"), ("ABS x", "ABS x[i]")):
                    out += ["    BEGIN [] REAL r = %s; BOOL ok := TRUE;" % op,
                            "          FOR i FROM LWB x TO UPB x DO REAL want = %s; (want - want = 0.0 | ok := ok AND same (r[i], want)) OD;" % expr,
                            '          check ("%s %s", ok); show (r) END;' % (tag, op)]
                # element-wise INT on values that do not leave the integers (k + m, k - m with m small; m * m), and conversions
                for op, expr in (("k + m", "k[i] + m[i]"), ("k - m", "k[i] - m[i]"), ("m * m", "m[i] * m[i]"), ("- k", "- k[i]"), ("ABS k", "ABS k[i]"),
                                 ("m + 7", "m[i] + 7"), ("7 + m", "7 + m[i]"), ("m - 7", "m[i] - 7"), ("m * 3", "m[i] * 3"), ("3 * m", "3 * m[i]")):
                    out += ["    BEGIN [] INT r = %s; BOOL ok := TRUE;" % op,
                            "          FOR i FROM LWB k TO UPB k DO ok := ok AND r[i - LWB k + LWB r] = %s OD;" % expr,
                            '          check ("%s %s", ok); show_int (r) END;' % (tag, op)]
                out += ["    BEGIN [] REAL r = WIDEN k; BOOL ok := TRUE; FOR i FROM LWB k TO UPB k DO ok := ok AND same (r[i], k[i]) OD;",
                        '          check ("%s WIDEN", ok); show (r) END;' % tag,
                        "    BEGIN [] REAL h = x / 7.0e290; [] INT r = ROUND h, e = ENTIER h; BOOL ok := TRUE;",
                        "          FOR i FROM LWB h TO UPB h DO ok := ok AND r[i] = ROUND h[i] AND e[i] = ENTIER h[i] OD;",
                        '          check ("%s ROUND ENTIER", ok); show_int (r); show_int (e) END;' % tag]
                # a column of a matrix: elements with a stride (an element-wise operation declines it, a sum takes it).  The
                # column is sliced from a row value: a slice of a name is dereferenced into a fresh row of its own, whose
                # elements lie side by side, and would never show the helpers a stride
                out += ["    BEGIN REF [, ] REAL g = %s [1 : %d, 1 : 3] REAL; FOR i TO %d DO g[i, 1] := xs[i]; g[i, 2] := ys[i]; g[i, 3] := - xs[i] OD;" % (where, n, n),
                        "          [, ] REAL gv = g; [] REAL r = gv[, 2] + x, q = x + gv[, 2], p = - gv[, 3]; BOOL ok := TRUE;",
                        "          FOR i FROM LWB x TO UPB x DO REAL want = gv[i, 2] + x[i]; (want - want = 0.0 | ok := ok AND same (r[i], want) AND same (q[i], want)) OD;",
                        "          FOR i FROM LWB x TO UPB x DO ok := ok AND same (p[i], xs[i]) OD;",
                        '          check ("%s column", ok); show (r); print ((float (sum_real (gv[, 2]), 25, 17, 4), " ", float (sum_real (gv[, 3]), 25, 17, 4), newline)) END;' % tag]
                # the sums: printed (the reference interpreter's loop is the tree); the characters
                out += ['    print ((float (sum_real (x), 25, 17, 4), " ", float (sum_real (y), 25, 17, 4), " ", whole (sum_int (m), 0), " ", whole (sum_int (ms), 0), newline));',
                        "    [1 : %d] CHAR t; FOR i TO %d DO t[i] := REPR (97 + next MOD 3) OD;" % (n, n),
                        '    print ((whole (find_char (t, "c"), 0), " ", whole (find_last_char (t, "c"), 0), " ", whole (count_char (t, "a"), 0), " ",',
                        '            whole (find_char (t, "z"), 0), " ", whole (find_last_char (t, "z"), 0), newline))',
                        "  END;"]
    out += ["  block%d;" % k for k in range(1, blocks + 1)]
    out += ['  print (("failures ", whole (failures, 0), newline))', "END"]
    return "\n".join(out) + "\n"

# the rule of rt/c/pa68rt.h's pa_vec_alone, written again: which element-wise operations go to a kernel alone
ALONE_ANY, ALONE_FEW, FEW_WORKERS = 1 << 15, 1 << 19, 4
def alone(n, workers): return n <= ALONE_ANY or workers <= 1 or (workers <= FEW_WORKERS and n <= ALONE_FEW)
POLICY = [ALONE_ANY, ALONE_ANY + 1, ALONE_FEW, ALONE_FEW + 1]

def policy_program():
    """one element-wise operation of finite reals on a row of each of the lengths of POLICY and nothing else that a
    kernel is asked for: the calls taken and declined are those of the rule (the elements compared with the loop's)"""
    out = ["ACCESS ROWS", "BEGIN", "  INT failures := 0;"]
    for k, n in enumerate(POLICY):
        out += ["  BEGIN REF [] REAL x = HEAP [1 : %d] REAL, y = HEAP [1 : %d] REAL;" % (n, n),
                "        FOR i TO %d DO x[i] := i / 7.0; y[i] := 3.0 - i / 9.0 OD;" % n,
                "        [] REAL r = x + y; FOR i TO %d DO (r[i] /= x[i] + y[i] | failures +:= 1) OD END;" % n]
    out += ['  print (("failures ", whole (failures, 0), newline))', "END"]
    return "\n".join(out) + "\n"

def lax_program():
    """(the review of X170, F7) where the program's check set leaves a result alone, the loop's result is the kernel's: a
    real sum and a quotient with an infinity under --check=no-real, a sum, a sum of integers and a product that wrap
    without --check=overflow; each is taken (5 calls, none declined), and its elements are the plain loop's"""
    return "\n".join([
        "ACCESS ROWS, PARALLEL", "BEGIN", "  INT failures := 0; REAL zero := 0.0;",
        "  REF [] REAL x = HEAP [1 : 1000] REAL; REF [] INT k = HEAP [1 : 1000] INT;",
        "  FOR i TO 1000 DO x[i] := (i = 7 | 1.0 / zero | i * 0.5); k[i] := max_int - i OD;",
        "  [] REAL xv = x; [] INT kv = k;",
        "  [] REAL q = xv / 2.0; FOR i TO 1000 DO (q[i] /= xv[i] / 2.0 | failures +:= 1) OD;",
        "  REAL s = sum_real (xv); (s /= xv[7] | failures +:= 1);",
        "  [] INT w = kv + 1000; FOR i TO 1000 DO (w[i] /= kv[i] + 1000 | failures +:= 1) OD;",
        "  [] INT p = kv * 6364136223846793005; FOR i TO 1000 DO (p[i] /= kv[i] * 6364136223846793005 | failures +:= 1) OD;",
        "  INT t = sum_int (kv); INT u := 0; FOR i TO 1000 DO u +:= kv[i] OD; (t /= u | failures +:= 1);",
        '  print (("failures ", whole (failures, 0), newline))', "END"]) + "\n"

ONE_CALL = ["find_char", "find_last_char", "count_char"]
def one_call_program(name):
    """(X269b) one search or count and no other kernel call: the first call of a process, which the report must have"""
    return "ACCESS TEXTS BEGIN STRING s = \"a text of thirty characters: abc\"; print ((whole (%s (s, \"c\"), 0), newline)) END\n" % name

def cpuinfo_level():
    for line in open("/proc/cpuinfo"):
        if not line.startswith("flags"): continue
        f = set(line.split(":", 1)[1].split())
        v2 = {"pni", "ssse3", "sse4_1", "sse4_2", "popcnt", "cx16", "lahf_lm"} <= f
        v3 = v2 and {"avx", "avx2", "bmi1", "bmi2", "fma", "f16c", "abm", "movbe", "xsave"} <= f
        v4 = v3 and {"avx512f", "avx512bw", "avx512cd", "avx512dq", "avx512vl"} <= f
        return 3 if v4 else 2 if v3 else 1 if v2 else 0
    return 0
LEVEL = cpuinfo_level()
def form_of(isa):
    """the form the kernels take at the processor's level as PA68_ISA lowers it"""
    level = min(LEVEL, {"sse2": 0, "sse4": 1, "avx2": 2, "avx512": 3}[isa]) if isa else LEVEL
    return "v4" if level >= 3 else "v3" if level == 2 else "base"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--floor", type=int, default=3)
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--keep", default=None)
    ap.add_argument("--only", default="", help="the programs whose names begin so (one_, policy, lax, short, long, many)")
    a = ap.parse_args()
    s0 = os.path.join(os.path.abspath(a.build), "stage0")
    scratch = tempfile.mkdtemp(prefix="simd-check-")
    progs = []
    for k in range(0, len(SHORT), 8): progs.append(("short%02d" % (k // 8), SHORT[k:k + 8], True))
    for k, n in enumerate(LONG): progs.append(("long%d" % k, [n], False))
    progs.append(("many", [1048577], None))   # (a long row at sixteen workers: ROWS's loop takes it, the sums' leaves the kernel)
    progs.append(("policy", POLICY, "policy"))   # (the rule for long rows at one, two, four, five and sixteen workers)
    for name in ONE_CALL: progs.append(("one_" + name, [31], "one"))   # (X269b: the report has the first call)
    progs.append(("lax", [1000], "lax"))   # (what the check set leaves alone is taken: --check=no-real, no overflow check)
    progs = [p for p in progs if p[0].startswith(a.only)]
    levels = [""] + (["avx2"] if a.floor <= 2 else []) + (["sse4", "sse2"] if a.floor == 0 else [])   # (below the build's level its start check refuses)
    runs, bad = [], []
    def one(prog):
        name, lengths, short = prog
        d = os.path.join(scratch, name); os.makedirs(d)
        src = os.path.join(d, name + ".a68")
        open(src, "w").write(policy_program() if short == "policy" else lax_program() if short == "lax" else one_call_program(name[4:]) if short == "one" else program(lengths, 4242 + len(lengths) * 7 + lengths[0]))
        outs, notes = {}, []
        if short == "policy":
            for w in (1, 2, 4, 5, 16):
                e = dict(os.environ, PA68_VEC_VERBOSE="1", TMPDIR=d, PA68_WORKERS=str(w))
                r = run_limited([os.path.join(s0, "pa68nrun"), src], 600, cwd=d, env=e)
                took = re.search(r"vector kernels \(form (\w+)\): (\d+) taken, (\d+) declined", r.stderr or "")
                want = (sum(alone(n, w) for n in lengths), sum(not alone(n, w) for n in lengths))
                if r.returncode != 0 or "failures 0\n" not in r.stdout: notes.append("policy at %d workers: status %s: %s" % (w, r.returncode, (r.stdout + (r.stderr or ""))[-300:]))
                elif not took or (int(took.group(2)), int(took.group(3))) != want:
                    notes.append("policy at %d workers: %s, the rule says %d taken, %d declined" % (w, took.group(0) if took else "no line", want[0], want[1]))
            return name, 5, notes
        if short == "one":
            text = "a text of thirty characters: abc"
            want = "%d\n" % {"find_char": text.index("c") + 1, "find_last_char": text.rindex("c") + 1, "count_char": text.count("c")}[name[4:]]
            for e in ("pa68nrun", "pa68crun", "pa68jrun"):
                r = run_limited([os.path.join(s0, e), src], 600, cwd=d, env=dict(os.environ, PA68_VEC_VERBOSE="1", TMPDIR=d))
                took = re.search(r"vector kernels \(form (\w+)\): (\d+) taken, (\d+) declined", r.stderr or "")
                if r.returncode != 0 or r.stdout != want: notes.append("%s %s: status %s: %s" % (name, e, r.returncode, (r.stdout + (r.stderr or ""))[-300:]))
                elif not took or (int(took.group(2)), int(took.group(3))) != (1, 0): notes.append("%s %s: %s, not 1 taken" % (name, e, took.group(0) if took else "no line"))
            return name, 3, notes
        if short == "lax":
            for opt in ("", "--opt"):
                for e in ("pa68nrun", "pa68crun"):
                    env = dict(os.environ, PA68_VEC_VERBOSE="1", TMPDIR=d)
                    r = run_limited([os.path.join(s0, e)] + ([opt] if opt else []) + ["--check=no-real", src], 600, cwd=d, env=env)
                    took = re.search(r"vector kernels \(form (\w+)\): (\d+) taken, (\d+) declined", r.stderr or "")
                    if r.returncode != 0 or "failures 0\n" not in r.stdout: notes.append("lax %s %s: status %s: %s" % (e, opt, r.returncode, (r.stdout + (r.stderr or ""))[-300:]))
                    elif not took or (int(took.group(2)), int(took.group(3))) != (5, 0):
                        notes.append("lax %s %s: %s, not 5 taken and none declined (what the check set leaves alone is the loop's result)" % (e, opt, took.group(0) if took else "no line"))
            return name, 4, notes
        engines = [("reference", [os.path.join(s0, "pa68run"), "--check=no-real", src], {})] if short else []
        if short is None:   # one worker (every operation by a kernel) against sixteen (the long element-wise ones by the loop)
            engines = [("native one worker", [os.path.join(s0, "pa68nrun"), "--check=no-real", src], {}),
                       ("native sixteen workers", [os.path.join(s0, "pa68nrun"), "--check=no-real", src], {"PA68_WORKERS": "16"})]
        for opt in (("", "--opt") if short is not None else ()):
            for lv in levels:
                engines.append(("native %s %s" % (lv or "level", opt), [os.path.join(s0, "pa68nrun")] + ([opt] if opt else []) + ["--check=no-real", src], {"PA68_ISA": lv} if lv else {}))
        if short is not None: engines.append(("c", [os.path.join(s0, "pa68crun"), "--check=no-real", src], {}))
        if short: engines.append(("jit", [os.path.join(s0, "pa68jrun"), "--check=no-real", src], {}))
        for label, cmd, env in engines:
            e = dict(os.environ, PA68_VEC_VERBOSE="1", TMPDIR=d, **env)
            r = run_limited(cmd, 1800, cwd=d, env=e)
            took = re.search(r"vector kernels \(form (\w+)\): (\d+) taken, (\d+) declined", r.stderr or "")
            if r.returncode != 0: notes.append("%s %s: status %s: %s" % (name, label, r.returncode, (r.stderr or "")[-300:])); continue
            if "MISMATCH" in r.stdout or "failures 0\n" not in r.stdout: notes.append("%s %s: %s" % (name, label, "; ".join(l for l in r.stdout.splitlines() if l.startswith("MISMATCH"))[:300]))
            if label == "reference":
                if took: notes.append("%s reference: its kernels took calls (%s)" % (name, took.group(0)))
            elif not took or int(took.group(2)) == 0: notes.append("%s %s: the kernels took no call (%s)" % (name, label, took.group(0) if took else "no line"))
            elif label == "native sixteen workers" and int(took.group(3)) == 0: notes.append("%s %s: the long rows were not given to the loop (%s)" % (name, label, took.group(0)))
            elif took.group(1) != form_of(env.get("PA68_ISA")): notes.append("%s %s: the form %s, not %s" % (name, label, took.group(1), form_of(env.get("PA68_ISA"))))
            outs[label] = r.stdout
        base = outs.get("reference") or outs.get("c") or outs.get("native one worker")
        for label, text in outs.items():
            if base is not None and text != base: notes.append("%s %s: another text than %s" % (name, label, "the reference interpreter's" if short else "the C path's"))
        return name, len(outs), notes
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for name, n, notes in pool.map(one, progs):
            runs.append(n); bad += notes
            for x in notes: print("SIMD FAIL " + x, flush=True)
    if a.keep: shutil.copytree(scratch, a.keep, dirs_exist_ok=True)
    shutil.rmtree(scratch, ignore_errors=True)
    print("simd-check: %d programs, %d runs, %d failures" % (len(progs), sum(runs), len(bad)))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
