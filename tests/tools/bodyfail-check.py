#!/usr/bin/env python3
"""bodyfail-check.py: the operations of a body whose operands leave what the host computes plainly (V7d).

Usage: bodyfail-check.py --build S0 --fakes RT/fake [--jobs N] [--keep DIR] [--only TEXT]

A table of operations, each with an operand for which the host fails (an integer beyond its size, a division by zero, a real
that is infinite or none, a conversion beyond the range, a code that is no character, a subscript outside its bounds, a
place outside the width of bits, an assertion that does not hold) or, with the check off, computes what the device does not (or both cut alike). For each a
program is written: a DPAR FOR loop over a row in which one element late in the loop is that operand and every other one is
harmless. On the host (PA68_VEC=none) the program must fail at that element (or run to its end, where the check is off); by
the body's text, through the stand-ins of CUDA's library (managed memory and copies) and of OpenCL's, it must print the same,
end with the same status and the same line of failure, and the report must say that the loop was done but for a marked
iteration, and that the host computed that one alone (V8a): a text that lacks a test yields a value there. The programs are compiled with and without --opt in turn. The operands for which
nothing fails are those of tests/vec/bodies/body_forms*.a68; here stand those next to a failure, which the device must not
give back (integers of 128 bits: a product that is just an integer, and the places at both ends of the width).

Only through the stand-ins: a subscript outside its bounds is no shape for a device.
"""
import argparse, math, os, re, shutil, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

threading.stack_size(1 << 20)
N, LATE = 60000, 50000
CHECKED, UNCHECKED = "bounds, overflow, real", "bounds"

FAILS, WRAPS, DONE = 1, 2, 3   # the host fails; it runs to its end and the device gives the loop back; the device does it: it computes the same

def lit64(v): return str(v) if v >= 0 else "(- %d)" % -v if v > -2 ** 63 else "(- 9223372036854775807 - 1)"

def cases():
    """(name, the row's mode, the harmless operand, the other one, the result's mode, the unit, the checks, what the host and the device do)"""
    cs = []
    def case(name, m, near, far, r, unit, checks=CHECKED, does=FAILS): cs.append((name, m, near, far, r, unit, checks, does))
    for k, w, s in ((0, 64, ""), (1, 32, "SHORT "), (2, 16, "SHORT SHORT "), (3, 8, "SHORT SHORT SHORT "), (-1, 128, "LONG ")):
        top = (1 << (w - 1)) - 1; m = s + "INT"
        def lit(v): return "%s%d" % (s, v) if v >= 0 else "(- %s%d)" % (s, -v) if -v <= top else "(- %s%d - %s1)" % (s, top, s)
        root = math.isqrt(top) + 1; half = 1 << (w // 2)
        for name, far, unit in (("plus, above", top, "a[i] + " + lit(1)), ("plus, below", -top - 1, "a[i] + " + lit(-1)),
                                ("minus, below", -top - 1, "a[i] - " + lit(1)), ("minus, above", top, "a[i] - " + lit(-1)),
                                ("times, by the sign", root, "a[i] * a[i]"), ("times, below", root, "a[i] * (- a[i])"),
                                ("times, by the upper half alone", half, "a[i] * a[i]"), ("times, the least", -top - 1, "a[i] * a[i]"),
                                ("negation", -top - 1, "- a[i]"), ("ABS", -top - 1, "ABS a[i]"),
                                ("OVER -1", -top - 1, "a[i] OVER " + lit(-1)), ("OVER 0", 0, lit(1) + " OVER a[i]"), ("MOD 0", 0, lit(1) + " MOD a[i]"),
                                ("+:=", top, "BEGIN %s v := a[i]; v +:= %s; v END" % (m, lit(1))), ("-:=", -top - 1, "BEGIN %s v := a[i]; v -:= %s; v END" % (m, lit(1))),
                                ("*:=", root, "BEGIN %s v := a[i]; v *:= a[i]; v END" % m), ("OVERAB", 0, "BEGIN %s v := %s; v OVERAB a[i]; v END" % (m, lit(1))),
                                ("MODAB", 0, "BEGIN %s v := %s; v MODAB a[i]; v END" % (m, lit(1)))):
            case(m + " " + name, m, lit(1), lit(far), m, unit)
        case(m + " / 0", m, lit(1), lit(0), "REAL" if k == 0 else "SHORT REAL" if k == 1 else "", lit(1) + " / a[i]")
        if k < 3:
            t = (1 << (w // 2 - 1)) - 1
            r = "INT" if w == 128 else "SHORT " + m
            case(m + " SHORTEN, above", m, lit(1), lit(t + 1), r, "SHORTEN a[i]"); case(m + " SHORTEN, below", m, lit(1), lit(-t - 2), r, "SHORTEN a[i]")
            case(m + " SHORTEN, the last", m, lit(1), lit(t), r, "SHORTEN a[i]", does=DONE); case(m + " SHORTEN, the least", m, lit(1), lit(-t - 1), r, "SHORTEN a[i]", does=DONE)
        case(m + " OVER 0, unchecked", m, lit(1), lit(0), m, lit(1) + " OVER a[i]", UNCHECKED)
        # (V8b) the ends themselves are no failure
        for name, far, unit in () if w < 64 else (("times 2, the end", (top + 1) // 2, "a[i] * " + lit(-2)), ("times 2, beyond", (top + 1) // 2, "a[i] * " + lit(2)), ("times 3, the last", top // 3, "a[i] * " + lit(3)),
                                ("times 3, beyond", top // 3 + 1, "a[i] * " + lit(3)), ("times -3, beyond", (top + 1) // 3 + 1, "a[i] * " + lit(-3)), ("times 1, the least", -top - 1, "a[i] * " + lit(1)),
                                ("times -1, the least", -top - 1, "a[i] * " + lit(-1)), ("plus, the end", top - 1, "a[i] + " + lit(1)), ("minus, the least", -top, "a[i] - " + lit(1)),
                                ("negation, the last", top, "- a[i]"), ("ABS, the least but one", -top, "ABS a[i]"), ("OVER 1, the least", -top - 1, "a[i] OVER " + lit(1)), ("MOD -1, the least", -top - 1, "a[i] MOD " + lit(-1))):
            fails = "beyond" in name or name == "times -1, the least"; case(m + " " + name, m, lit(1), lit(far), m, unit, does=FAILS if fails else DONE)
            if w == 128 and fails: case(m + " " + name + ", unchecked", m, lit(1), lit(far), m, unit, UNCHECKED, DONE)
        if w == 128:   # (the ways a product of two words leaves 128 bits: both high words, a cross product, a carry, the sign alone)
            for name, far, by in (("both high words", 1 << 64, 1 << 64), ("a cross product beyond a word", (1 << 100) + 1, (1 << 32) - 1), ("the carry of a cross product", (3 << 62 << 1) | 1, (1 << 62) * 3 // 2 * 2 + 1),
                                  ("the last bit", (1 << 63) + 1, (1 << 64) - 1), ("a square of a word", (1 << 64) - 1, (1 << 64) - 1),
                                  ("two words, an integer", 1 << 63, (1 << 64) - 1), ("two words, 2^127", 1 << 63, 1 << 64)):
                over = far * by > top; case("%s times, %s" % (m, name), m, lit(1), lit(far), m, "a[i] * " + lit(by), does=FAILS if over else DONE)
                case("%s times, %s, below 0" % (m, name), m, lit(1), lit(-far), m, "a[i] * " + lit(by), does=FAILS if far * by > top + 1 else DONE)
        # (V8c) powers: a denoted exponent and a computed one, the last that is an integer and the first that is none, the least integer as a power, an exponent below 0
        cube = 1 << (w - 1) // 3 + 1   # (halved down to the least whose third power is no integer)
        for b in range(w, -1, -1):
            if cube - (1 << b) > 0 and (cube - (1 << b)) ** 3 > top: cube -= 1 << b
        last = 1
        while 3 ** (last + 1) <= top: last += 1
        for name, base, far, unit, does in (("** 2", 1, root, "a[i] ** 2", FAILS), ("** 2, below", 1, -root, "a[i] ** 2", FAILS), ("** 3", 1, cube, "a[i] ** 3", FAILS), ("** 3, below", 1, -cube - 1, "a[i] ** 3", FAILS), ("** 3, the last", 1, cube - 1, "a[i] ** 3", DONE),
                                            ("** by a loop", 1, cube, "a[i] ** (i MOD 1 + 3)", FAILS), ("** by a loop, the last", 1, cube - 1, "a[i] ** (i MOD 1 + 3)", DONE), ("** 1, the least", 1, -top - 1, "a[i] ** 1", DONE), ("** 0, the least", 1, -top - 1, "a[i] ** 0", DONE)):
            case(m + " " + name, m, lit(base), lit(far), m, unit, does=does)
            if does == FAILS: case(m + " " + name + ", unchecked", m, lit(base), lit(far), m, unit, UNCHECKED, DONE)
        for name, far, by, does in (("the last exponent", last, 3, DONE), ("an exponent too far", last + 1, 3, FAILS), ("an exponent far beyond", 10 ** 15, 3, FAILS), ("the least integer", w - 1, -2, DONE), ("2 to the width less 1", w - 1, 2, FAILS), ("an exponent below 0", -1, 3, FAILS),
                                    ("the least exponent", -2 ** 63, 1, FAILS)):
            far = lit64(far); case("%s ** by %s" % (m, name), "INT", "1", far, m, "(%s) ** a[i]" % lit(by), does=does)
            if name in ("an exponent too far", "2 to the width less 1"): case("%s ** by %s, unchecked" % (m, name), "INT", "1", far, m, "(%s) ** a[i]" % lit(by), UNCHECKED, DONE)
            if name == "an exponent below 0": case("%s ** by %s, unchecked" % (m, name), "INT", "1", far, m, "(%s) ** a[i]" % lit(by), UNCHECKED)
        bits = s + "16r%x" % ((1 << w) // 3)
        for name, far in (("0", "0"), ("beyond", str(w + 1)), ("below", "(- %d)" % w), ("far", "max_int"), ("far below", "(- max_int)"), ("2^32 + 1", "4294967297"))[:6 if w >= 64 else 2]:
            case("a place of %sBITS, %s" % (s, name), "INT", "7", far, "BOOL", "a[i] ELEM " + bits); case("a place of %sBITS, %s, unchecked" % (s, name), "INT", "7", far, "BOOL", "a[i] ELEM " + bits, "overflow, no-bounds", DONE)
        for far in ("1", str(w)): case("a place of %sBITS, the end %s" % (s, far), "INT", "7", far, "BOOL", "a[i] ELEM " + bits, does=DONE)
    for s, big, small, over, under in (("", "1.7e308", "1.0e-300", "9223372036854775808.0", "9223372036854777856.0"), ("SHORT ", "3.0e38", "1.0e-38", "2147483648.0", "2147483904.0")):
        m = s + "REAL"; one = s + "1.0"; z = s + "0.0"
        for name, far, unit in (("plus", s + big, "a[i] + a[i]"), ("minus", s + big, "(- a[i]) - a[i]"), ("times", s + big, "a[i] * a[i]"), ("quotient", s + small, s + big + " / a[i]"),
                                ("1 / 0", z, one + " / a[i]"), ("0 / 0", z, "a[i] / a[i]"), ("sqrt", "- " + one, ("short_sqrt" if s else "sqrt") + " (a[i])"),
                                ("+:=", s + big, "BEGIN %s v := a[i]; v +:= a[i]; v END" % m), ("-:=", s + big, "BEGIN %s v := - a[i]; v -:= a[i]; v END" % m),
                                ("*:=", s + big, "BEGIN %s v := a[i]; v *:= a[i]; v END" % m), ("/:=", z, "BEGIN %s v := a[i]; v /:= a[i]; v END" % m)):
            case(m + " " + name, m, one, far, m, unit)
        # (V8c) powers: a value beyond the reals fails, a product beyond them whose reciprocal is asked for is none; a power that is 0 has no reciprocal
        for name, near, far, unit, does in (("** 2", one, s + big, "a[i] ** 2", FAILS), ("** 3", one, s + big, "a[i] ** 3", FAILS), ("** -1 of 0", one, z, "a[i] ** (- 1)", FAILS), ("** -2 of 0", one, z, "a[i] ** (- 2)", FAILS),
                                            ("** -3, a product that is 0", one, "1.0e-200" if not s else "SHORT 1.0e-45", "a[i] ** (- %d)" % (3 if not s else 8), FAILS), ("** -2 of the largest", one, s + big, "a[i] ** (- %d)" % (2 if not s else 5), DONE),
                                            ("** 0 of 0", one, z, "a[i] ** 0", DONE), ("** 1 of the largest", one, s + big, "a[i] ** 1", DONE), ("** by a loop", one, s + big, "a[i] ** (i MOD 1 + 2)", FAILS), ("** by a loop, -2 of 0", one, z, "a[i] ** (i MOD 1 - 2)", FAILS),
                                            ("** by a loop, -9 of the largest", one, s + big, "a[i] ** (i MOD 1 - 9)", DONE)):
            case(m + " " + name, m, near, far, m, unit, does=does)
            if does == FAILS: case(m + " " + name + ", unchecked", m, near, far, m, unit, "bounds, no-real", DONE)
        for op in ("ENTIER", "ROUND"):
            for side, far in (("above", s + over), ("below", "- " + s + under)):
                case("%s %s, %s" % (m, op, side), m, one, far, s + "INT", op + " a[i]")
                # (the device converts to 64 bits: what lies beyond the size and within these it cuts as the host does)
                case("%s %s, %s, unchecked" % (m, op, side), m, one, far, s + "INT", op + " a[i]", UNCHECKED, DONE if s else WRAPS)
                if s: case("%s %s, %s 64 bits, unchecked" % (m, op, side), m, one, ("- " if side == "below" else "") + s + "1.0e19", s + "INT", op + " a[i]", UNCHECKED, WRAPS)
        case(m + " by an integer 0", s + "INT", s + "1", s + "0", m, one + " / a[i]"); case("an integer by " + m + " 0", m, one, z, m, s + "1 / a[i]")
    case("REAL SHORTEN", "REAL", "1.0", "1.0e300", "SHORT REAL", "SHORTEN a[i]")
    case("ASSERT", "INT", "1", "5", "INT", "BEGIN ASSERT (a[i] /= 5); a[i] END")
    for far in ("(-1)", "55296", "57343", "1114112"): case("REPR " + far, "INT", "65", far, "CHAR", "REPR a[i]")
    for far in ("4", "10", "(- max_int)", "max_int"):
        for checks in (CHECKED, "overflow"):
            case("a subscript %s of [5 : 9], %s" % (far, checks), "INT", "7", far, "INT", "c[a[i]]", checks)
            case("a first subscript %s, %s" % (far, checks), "INT", "7", far, "INT", "m[a[i], 2]", checks)
            case("a second subscript %s, %s" % (far, checks), "INT", "7", far, "INT", "m[2, a[i]]", checks)
    return [c for c in cs if c[4]]

def text(c):
    name, m, near, far, r, unit, checks, does = c
    rows = "  VEC [5 : 9] INT c; FOR j FROM 5 TO 9 DO c[j] := j OD; VEC [1 : 9, 1 : 9] INT m; FOR j TO 9 DO FOR k TO 9 DO m[j, k] := j * k OD OD;\n" if "subscript" in name else ""
    if rows and "c[" not in unit: rows = rows.replace("[1 : 9, 1 : 9]", "[%s, %s]" % (("5 : 9", "1 : 9") if "m[a" in unit else ("1 : 9", "5 : 9"))) \
        .replace("FOR j TO 9 DO FOR k TO 9", "FOR j FROM 1 LWB m TO 9 DO FOR k FROM 2 LWB m TO 9")
    shown = "whole (r[%d], 0)" % LATE if r.endswith("INT") else "r[%d]" % LATE if r == "BOOL" else '"to the end"'
    return ("BEGIN\n  PR check %s PR\n  INT n = %d;\n%s  VEC [1 : n] %s a; FOR i TO n DO a[i] := (i = %d | %s | %s) OD;\n  [] %s r = DPAR FOR i TO n DO %s OD;\n  print ((%s, newline))\nEND\n"
            % (checks, N, rows, m, LATE, far, near, r, unit, shown))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--fakes", required=True); ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--keep"); ap.add_argument("--only", default=""); a = ap.parse_args()
    s0, fakes = os.path.abspath(a.build), os.path.abspath(a.fakes)
    d = a.keep and os.path.abspath(a.keep) or tempfile.mkdtemp(prefix="bodyfail-check."); os.makedirs(d, exist_ok=True)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("PA68_") and k != "LD_LIBRARY_PATH"}; wrong = []
    ways = {"cuda": ("cuda", fakes + "/cuda"), "cuda, copies": ("cuda:copies", fakes + "/cuda"), "opencl": ("opencl", fakes + "/opencl")}
    def env(way):
        if way is None: return dict(clean, PA68_VEC="none", PA68_MEASURE_NS="1", PA68_CHUNK_NS="1")
        lst, library = ways[way]
        return dict(clean, PA68_VEC=lst, LD_LIBRARY_PATH=library, PA68_VEC_TUNE="attach=wait,offload=always,min_shared=0", PA68_VEC_VERBOSE="1", PA68_VEC_MEMORY="64M", PA68_DEVICES=s0 + "/pa68devices",
                    XDG_CACHE_HOME=os.path.join(d, "facts"), PA68_MEASURE_NS="1", PA68_CHUNK_NS="1")
    def told(p): return [l for l in p.stderr.splitlines() if not l.startswith(("pa68 vec:", "pa68: vector kernels"))]
    def one(k, c, first=False):
        bad = []; name, does = c[0], c[7]; src = os.path.join(d, "f%03d.a68" % k); exe = os.path.join(d, "f%03d" % k); opt = ["--opt"] if k % 2 else []
        open(src, "w").write(text(c))
        q = run_limited([s0 + "/pa68nc", *opt, "--gnu", "--vec=sim:/dev/null", "-o", exe, src], 300, env=clean)
        if q.returncode != 0: return ["%s: not compiled: %s" % (name, (q.stdout + q.stderr)[-300:])]
        h = run_limited([exe], 60, env=env(None)); line = told(h)
        if (h.returncode, bool(line)) != ((1, True) if does == FAILS else (0, False)) or does == FAILS and "[%d]" % LATE not in " ".join(line):
            bad.append("%s: the host: status %s, %r: the table's operand is not what it says" % (name, h.returncode, line[:2]))
        for way in ways:
            p = run_limited([exe], 60, env=env(way)); m = re.search(r"^pa68 vec: (bodies \d+: .*)$", p.stderr, re.M)
            if (p.returncode, p.stdout, told(p)) != (h.returncode, h.stdout, line):
                bad.append("%s%s, %s: status %s, %r, %r; on the host status %s, %r, %r" % (name, " (--opt)" if opt else "", way, p.returncode, p.stdout[:80], told(p)[:2], h.returncode, h.stdout[:80], line[:2]))
            elif not m or m.group(1) != "bodies 1: 1 " + ("done on a device;" if does == DONE else "done but for marked iterations;"):
                bad.append("%s%s, %s: %s" % (name, " (--opt)" if opt else "", way, m.group(1) if m else "no line of the bodies"))
            elif "given back by it to the host %d;" % (does != DONE) not in p.stderr: bad.append("%s%s, %s: not one iteration came back" % (name, " (--opt)" if opt else "", way))
        if os.path.exists(exe): os.remove(exe)
        return bad
    cs = [c for c in cases() if a.only in c[0]]
    if not cs: ap.error("--only: no case has %r in its name (a text, no expression)" % a.only)
    if cs: wrong += one(0, cs[0])   # (the devices' facts verified once, before the programs run side by side)
    with ThreadPoolExecutor(a.jobs) as ex:
        for b in ex.map(lambda kc: one(*kc), list(enumerate(cs))[1:]): wrong += b
    for w in wrong: print("BODY FAIL " + w)
    print("bodyfail: %d operations beyond what the host computes plainly, by their texts through the stand-ins of CUDA's library (managed memory, copies) and OpenCL's: %d wrong" % (len(cs), len(wrong)))
    if not a.keep: shutil.rmtree(d, ignore_errors=True)
    return 1 if wrong or not cs else 0
sys.exit(main())
