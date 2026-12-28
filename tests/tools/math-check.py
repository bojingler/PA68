#!/usr/bin/env python3
"""The correctly rounded elementary functions against MPFR (WP L2, plan/l_design.md): random, special and boundary arguments
for every function, the oracle's bit patterns against the engine's.  Usage:
  math-check.py --oracle BIN --engine ENGINE --preludes "..." [--format 64|32] [--count N] [--functions f,g] [--slow] [--seed S]
ENGINE runs a PA/68 program (pa68run, pa68crun, pa68nrun): the tool writes tests/math/eval_gen.a68 holding the cases as BITS
denotations, runs it, and compares line by line.  --slow makes the program take every result through the slow path."""
import math, argparse, os, random, re, shutil, struct, subprocess, sys, tempfile
from limited import run_limited

ONE_ARG = ["exp", "ln", "log", "sin", "cos", "tan", "arcsin", "arccos", "arctan"]
TWO_ARG = ["arctan2", "pow"]

def bits(d): return struct.unpack("<Q", struct.pack("<d", d))[0]
def of_bits(b): return struct.unpack("<d", struct.pack("<Q", b))[0]

def drawn(rnd, lo, hi):
    """(X306) a real from lo to hi that uses every bit of its mantissa, its exponent drawn apart: random.uniform yields multiples of the last place
    of the greater bound, so that of 1 + x and x no bit was ever lost, whatever a function took for exact"""
    top = math.frexp(max(abs(lo), abs(hi)))[1]
    while True:
        x = math.ldexp(rnd.getrandbits(52) | 1 << 52, top - 53 - int(rnd.expovariate(0.5))); x = -x if rnd.getrandbits(1) else x
        if lo <= x <= hi: return x

def arguments(f, n, rnd):
    """bit patterns of arguments for f: specials, boundaries, then random ones over the function's useful range"""
    special = [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 2.0, 1e-300, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308,
               -1.7976931348623157e308, 709.782712893384, -745.1332191019411, 0.7071067811865476, 1.5707963267948966, 3.141592653589793,
               6.283185307179586, 1e22, 1e-10, 1e-5, 0.1, 0.9999999999999999, 1.0000000000000002, 10.0, 100.0]
    if f in ("ln", "log"): rng = lambda: of_bits(rnd.getrandbits(63)) if rnd.random() < 0.7 else of_bits(bits(1.0) + rnd.randrange(-1 << 48, 1 << 48) // (1 << rnd.randrange(48)))   # every positive binary64, and beside 1
    elif f in ("arcsin", "arccos"): rng = lambda: drawn(rnd, -1.0, 1.0) if rnd.random() < 0.8 else of_bits(rnd.getrandbits(64))
    elif f == "exp": rng = lambda: drawn(rnd, -750.0, 710.0) if rnd.random() < 0.7 else of_bits(rnd.getrandbits(64))
    elif f in ("sin", "cos", "tan"): rng = lambda: [drawn(rnd, -10.0, 10.0), drawn(rnd, -1e6, 1e6), of_bits(rnd.getrandbits(64)), drawn(rnd, -1e-5, 1e-5)][rnd.randrange(4)]
    else: rng = lambda: [drawn(rnd, -10.0, 10.0), of_bits(rnd.getrandbits(64)), drawn(rnd, -1e-8, 1e-8)][rnd.randrange(3)]
    out = [bits(x) for x in special]
    while len(out) < n: out.append(bits(rng()))
    return out[:n]

def low_word(h, rnd):
    """(X306) what a 64-bit mantissa may have behind the 53 bits of the pattern h: a real of at most half its last place.  A long operand widened from a real
    has 0 there, and nothing that handles those bits is ever tried"""
    e = h >> 52 & 0x7ff
    return 0 if e < 120 or e == 0x7ff else bits(math.ldexp(rnd.randrange(-1024, 1025), e - 1086))

def pairs(f, n, rnd):
    out = [(bits(a), bits(b)) for a, b in [(1.0, 1.0), (2.0, 0.5), (2.0, 3.0), (-8.0, 1.0 / 3.0), (0.0, -1.0), (-2.0, 3.0), (10.0, -2.0), (1.0, 1e300),
                                            (0.0, 0.0), (-0.0, 1.0), (1.0, -1.0), (3.0, 4.0), (-1.0, -1.0), (1e308, 1e308),
                                            (-0.0, -3.0), (-0.0, -2.0), (0.0, -3.0), (-0.0, 0.0), (0.0, -0.0), (-0.0, -0.0), (-0.0, -1.0), (-0.0, 3.0), (-1.0, -0.0)]]   # the signed zeros
    least, short = 5e-324, 2.0 ** -149   # (X303) middles of the formats, and quotients whose arctangent lies beside one (tests/tools/middles-check.py makes many)
    out += [(bits(a), bits(b)) for a, b in ([(4097.0, 2.0), (65 * 2.0 ** -32, 4.0), (841 * 2.0 ** -32, 2.5), (94906267.0, 2.0), (105 * 2.0 ** -64, 8.0), (2505889.0, 2.5), (4294967297.0, 2.0), (3.0, 41.0), (10.0, -310.0), (2.0, -1075.0), (1.5, -1830.0)] if f == "pow"
                                             else [(3 * least, 2.0), (-7 * least, 2.0), (5 * least, 2.0), (11 * least, 4.0), (3 * short, 2.0), (-7 * short, 2.0), (5 * short, 2.0), (13 * short, 8.0)])]
    while len(out) < n:
        if f == "pow": a = drawn(rnd, 0.01, 100.0) if rnd.random() < 0.8 else of_bits(rnd.getrandbits(64)); b = drawn(rnd, -20.0, 20.0) if rnd.random() < 0.8 else float(rnd.randint(-50, 50))
        else: a, b = (drawn(rnd, -10.0, 10.0), drawn(rnd, -10.0, 10.0)) if rnd.random() < 0.8 else (of_bits(rnd.getrandbits(64)), of_bits(rnd.getrandbits(64)))
        out.append((bits(a), bits(b)))
    return out[:n]

PRELUDE_NAME = {"exp": "exp", "ln": "ln", "log": "log", "sin": "sin", "cos": "cos", "tan": "tan", "arcsin": "arcsin", "arccos": "arccos", "arctan": "arctan"}
def program_prelude(cases, fmt):
    """the same cases through the standard prelude's functions (the holes of the engines, the runtime core's compiled module): status 0"""
    lines = ["BEGIN", "  FILE scratch; INT dummy = create (scratch, stand_back_channel);",
             "  PROC bits_of = (REAL x) BITS: BEGIN reset (scratch); put_bin (scratch, x); reset (scratch); BITS b; get_bin (scratch, b); b END;",
             "  PROC ldexp = (REAL x, INT k) REAL: BEGIN REAL r := x; INT n := k; REAL two64 = 65536.0 * 65536.0 * 65536.0 * 65536.0;",
             "    WHILE n >= 64 DO r := r * two64; n -:= 64 OD; WHILE n <= -64 DO r := r / two64; n +:= 64 OD;",
             "    WHILE n > 0 DO r := r * 2.0; n -:= 1 OD; WHILE n < 0 DO r := r * 0.5; n +:= 1 OD; r END;",
             "  PROC real_of = (BITS b) REAL:",
             "    BEGIN INT e = ABS ((b SHR 52) AND 16r7ff); INT m = ABS (b AND 16rfffffffffffff); BOOL neg = ABS (b SHR 63) = 1;",
             "          REAL v = (e = 0 | ldexp (m, -1074) |: e = 2047 | (m = 0 | ldexp (1.0, 1023) * 2.0 | 0.0 / 0.0) | ldexp (m + 4503599627370496, e - 1075));",
             "          (neg | -v | v) END;",
             "  PROC hex = (BITS b) STRING: BEGIN STRING s := \"\"; FOR k FROM 60 BY -4 TO 0 DO s +:= \"0123456789abcdef\"[ABS ((b SHR k) AND 16rf) + 1] OD; s END;"]
    for f, args in cases:
        for a in args:
            if f == "pow": lines.append("  print ((\"pow \", hex (16r%016x), \" \", hex (16r%016x), \" \", hex (bits_of (real_of (16r%016x) ** real_of (16r%016x))), \" 0\", newline));" % (a[0], a[1], a[0], a[1]))
            elif f == "arctan2": lines.append("  print ((\"arctan2 \", hex (16r%016x), \" \", hex (16r%016x), \" \", hex (bits_of (ARG (real_of (16r%016x) I real_of (16r%016x)))), \" 0\", newline));" % (a[0], a[1], a[1], a[0]))
            else: lines.append("  print ((\"%s \", hex (16r%016x), \" \", hex (bits_of (%s (real_of (16r%016x)))), \" 0\", newline));" % (f, a, PRELUDE_NAME[f], a))
    lines[-1] = lines[-1].rstrip(";")   # (no semicolon before END: W-separator)
    lines.append("END")
    return "\n".join(lines) + "\n"

def program(cases, fmt, slow):
    """the PA/68 program: for every case the function's bit pattern through REALMATH"""
    lines = ["ACCESS REALMATH", "BEGIN", "  FILE scratch; INT dummy = create (scratch, stand_back_channel);",
             "  PROC bits_of = (REAL x) BITS: BEGIN reset (scratch); put_bin (scratch, x); reset (scratch); BITS b; get_bin (scratch, b); b END;",
             "  PROC ldexp = (REAL x, INT k) REAL: BEGIN REAL r := x; INT n := k; REAL two64 = 65536.0 * 65536.0 * 65536.0 * 65536.0;",
             "    WHILE n >= 64 DO r := r * two64; n -:= 64 OD; WHILE n <= -64 DO r := r / two64; n +:= 64 OD;",
             "    WHILE n > 0 DO r := r * 2.0; n -:= 1 OD; WHILE n < 0 DO r := r * 0.5; n +:= 1 OD; r END;",
             "  PROC real_of = (BITS b) REAL:   # the binary64 a bit pattern denotes, by arithmetic #",
             "    BEGIN INT e = ABS ((b SHR 52) AND 16r7ff); INT m = ABS (b AND 16rfffffffffffff); BOOL neg = ABS (b SHR 63) = 1;",
             "          REAL v = (e = 0 | ldexp (m, -1074) |: e = 2047 | (m = 0 | ldexp (1.0, 1023) * 2.0 | 0.0 / 0.0) | ldexp (m + 4503599627370496, e - 1075));",
             "          (neg | -v | v) END;",
             "  PROC hex = (BITS b) STRING: BEGIN STRING s := \"\"; FOR k FROM 60 BY -4 TO 0 DO s +:= \"0123456789abcdef\"[ABS ((b SHR k) AND 16rf) + 1] OD; s END;",
             "  INT st;",
             "  realmath_force_slow (%s);" % ("TRUE" if slow else "FALSE")]
    for f, args in cases:
        for a in args:
            if f in TWO_ARG:
                lines.append("  BEGIN REAL v = %s_%d (real_of (16r%016x), real_of (16r%016x), st); print ((\"%s \", hex (16r%016x), \" \", hex (16r%016x), \" \", hex (bits_of (v)), \" \", whole (st, 0), newline)) END;" % (f, fmt, a[0], a[1], f, a[0], a[1]))
            else:
                lines.append("  BEGIN REAL v = %s_%d (real_of (16r%016x), st); print ((\"%s \", hex (16r%016x), \" \", hex (bits_of (v)), \" \", whole (st, 0), newline)) END;" % (f, fmt, a, f, a))
    lines[-1] = lines[-1].rstrip(";")   # (no semicolon before END: W-separator)
    lines.append("END")
    return "\n".join(lines) + "\n"

def program80(cases, slow):
    """the PA/68 program for the x87 format: the prelude's long functions on arguments given as two binary64 bit patterns each, whose sum they are, the results as
    x87 bit patterns (sign and exponent in four hexadecimal digits, the 64-bit significand in sixteen)"""
    lines = ["BEGIN",
             "  PROC ldexp = (REAL x, INT k) REAL: BEGIN REAL r := x; INT n := k; REAL two64 = 65536.0 * 65536.0 * 65536.0 * 65536.0;",
             "    WHILE n >= 64 DO r := r * two64; n -:= 64 OD; WHILE n <= -64 DO r := r / two64; n +:= 64 OD;",
             "    WHILE n > 0 DO r := r * 2.0; n -:= 1 OD; WHILE n < 0 DO r := r * 0.5; n +:= 1 OD; r END;",
             "  PROC real_of = (BITS b) REAL:",
             "    BEGIN INT e = ABS ((b SHR 52) AND 16r7ff); INT m = ABS (b AND 16rfffffffffffff); BOOL neg = ABS (b SHR 63) = 1;",
             "          REAL v = (e = 0 | ldexp (m, -1074) |: e = 2047 | (m = 0 | ldexp (1.0, 1023) * 2.0 | 0.0 / 0.0) | ldexp (m + 4503599627370496, e - 1075));",
             "          (neg | -v | v) END;",
             "  PROC lldexp = (LONG REAL x, INT k) LONG REAL: BEGIN LONG REAL r := x; INT n := k; LONG REAL two64 = LENG (65536.0 * 65536.0 * 65536.0 * 65536.0);",
             "    WHILE n >= 64 DO r := r * two64; n -:= 64 OD; WHILE n <= -64 DO r := r / two64; n +:= 64 OD;",
             "    WHILE n > 0 DO r := r * LONG 2.0; n -:= 1 OD; WHILE n < 0 DO r := r * LONG 0.5; n +:= 1 OD; r END;",
             "  PROC hex = (BITS b) STRING: BEGIN STRING s := \"\"; FOR k FROM 60 BY -4 TO 0 DO s +:= \"0123456789abcdef\"[ABS ((b SHR k) AND 16rf) + 1] OD; s END;",
             "  PROC hex4 = (INT v) STRING: BEGIN STRING s := \"\"; INT w := v; FOR k TO 4 DO s := \"0123456789abcdef\"[w MOD 16 + 1] + s; w := w OVER 16 OD; s END;",
             "  PROC hex16 = (LONG INT v) STRING: BEGIN STRING s := \"\"; LONG INT w := v; FOR k TO 16 DO s := \"0123456789abcdef\"[SHORTEN (w MOD LENG 16) + 1] + s; w := w OVER LENG 16 OD; s END;",
             "  PROC bits80 = (LONG REAL x) STRING:   # sign and exponent, then the significand with its integer bit #",
             "    IF x /= x THEN \"7fffc000000000000000\"",
             "    ELIF x = LONG 0.0 THEN (LONG 1.0 / x < LONG 0.0 | \"8000\" | \"0000\") + \"0000000000000000\"",   # the sign of a zero: its reciprocal's (--check=no-real)
             "    ELSE BOOL neg = x < LONG 0.0; LONG REAL a = ABS x; INT sign = (neg | 32768 | 0);",
             "         IF a > lldexp (LONG 1.0, 16383) * (LONG 2.0 - lldexp (LONG 1.0, -63)) THEN hex4 (sign + 32767) + \"8000000000000000\"",
             "         ELSE LONG REAL m := a; INT e := 0;",
             "              WHILE m >= LONG 2.0 DO m := m * LONG 0.5; e +:= 1 OD; WHILE m < LONG 1.0 AND e > -16382 DO m := m * LONG 2.0; e -:= 1 OD;",
             "              INT biased = (m < LONG 1.0 | 0 | e + 16383);",
             "              LONG INT mant = ENTIER (m * lldexp (LONG 1.0, 63));",
             "              hex4 (sign + biased) + hex16 (mant) FI FI;",
             "  INT st;"]
    operand = lambda h, l: "(LENG real_of (16r%016x) + LENG real_of (16r%016x))" % (h, l) if l << 1 & (1 << 64) - 1 else "LENG real_of (16r%016x)" % h   # (the sum has 64 bits at most; without a low word none, for the sign of a zero)
    for f, args in cases:
        for a in args:
            words = [operand(*w) for w in a]; shown = ", \" \", ".join("hex (16r%016x)" % q for w in a for q in w)
            # (the prelude has no routine of two arguments: the operators that the module answers, as program_prelude has them)
            call = "%s ** %s" % (words[0], words[1]) if f == "pow" else "ARG (%s I %s)" % (words[1], words[0]) if f in TWO_ARG else "long %s (%s)" % (f, words[0])
            lines.append("  print ((\"%s \", %s, \" \", bits80 (%s), \" 0\", newline));" % (f, shown, call))
    lines[-1] = lines[-1].rstrip(";")   # (no semicolon before END: W-separator)
    lines.append("END")
    return "\n".join(lines) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oracle", required=True); ap.add_argument("--engine", required=True); ap.add_argument("--preludes", required=True)
    ap.add_argument("--format", type=int, default=64); ap.add_argument("--count", type=int, default=200); ap.add_argument("--functions", default="")
    ap.add_argument("--slow", action="store_true"); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--keep", action="store_true")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds for the oracle and for the program")
    ap.add_argument("--prelude", action="store_true", help="through the standard prelude's functions (the engines' holes and the runtime core) instead of the module directly")
    a = ap.parse_args(); rnd = random.Random(a.seed)
    funcs = a.functions.split(",") if a.functions else ONE_ARG + TWO_ARG
    cases = [(f, pairs(f, a.count, rnd) if f in TWO_ARG else arguments(f, a.count, rnd)) for f in funcs]
    if a.format == 80:   # every operand in two words; the first cases, chosen by hand, as they are, but for the 1 among them
        first = lambda f, i, h: i < 26 and not (f not in TWO_ARG and h == bits(1.0))
        cases = [(f, [[(h, 0 if first(f, i, h) else low_word(h, rnd)) for h in (x if f in TWO_ARG else (x,))] for i, x in enumerate(args)]) for f, args in cases]
    # the generated program lies in a directory of its own, never in the tree (it did, in tests/math, until 2026-11-11:
    # two checks at once wrote the same file); --keep leaves it and says where
    tmp = tempfile.mkdtemp(prefix="pa68math."); src = os.path.join(tmp, "eval_gen.a68")
    open(src, "w").write(program80(cases, a.slow) if a.format == 80 else program_prelude(cases, a.format) if a.prelude else program(cases, a.format, a.slow))
    oracle_in = "".join("%s %s\n" % (f, " ".join("%x %x" % w for w in x)) for f, args in cases for x in args) if a.format == 80 else "".join(("%s %x %x\n" % (f, x[0], x[1]) if f in TWO_ARG else "%s %x\n" % (f, x)) for f, args in cases for x in args)
    want = run_limited([a.oracle, str(a.format)], a.timeout, input=oracle_in).stdout.split("\n")
    got = run_limited([a.engine] + a.preludes.split() + [src], a.timeout)
    noise = lambda line: ("note:" in line or "retrying without" in line or "In function" in line or line.lstrip().startswith(("|", "^", "~"))
                          or re.match(r"\s*\d+\s*\|", line) is not None or not line.strip())   # cc's variable-tracking notes on a large program
    got.stderr = "\n".join(line for line in got.stderr.split("\n") if not noise(line))
    if got.returncode != 0 or got.stderr.strip():
        print("the program failed:", got.stderr.strip()[:600]); sys.exit(1)
    gl = got.stdout.split("\n"); bad = 0; total = 0
    def value(h, fmt):   # the real a hexadecimal pattern of the oracle denotes
        if fmt == 32: return struct.unpack("<f", struct.pack("<I", int(h, 16)))[0]
        return of_bits(int(h, 16))
    def special80(h):   # "+inf", "-inf", "nan" for an x87 pattern with the exponent field all ones (the integer bit may be absent), None otherwise
        h = h.lower()
        if h[:4] not in ("7fff", "ffff"): return None
        if h[4:] in ("0000000000000000", "8000000000000000"): return "-inf" if h[0] == "f" else "+inf"
        return "nan"
    if a.format == 80:   # the patterns compared as text (the program prints the prelude's result, infinities and NaNs as their patterns)
        for w, g in zip(want, gl):
            if not w.strip(): continue
            total += 1
            wf = w.split(); gf = g.split()
            same = len(gf) == len(wf) + 1 and wf[0] == gf[0] and all(int(x, 16) == int(y, 16) for x, y in zip(wf[1:-1], gf[1:-2])) and wf[-1].lower() == gf[-2].lower()
            if not same and len(gf) == len(wf) + 1 and special80(wf[-1]) is not None and special80(wf[-1]) == special80(gf[-2]): same = True   # an infinity of the same sign, or NaNs
            if not same:
                bad += 1
                if bad <= 40: print("MISMATCH", w.strip(), "| got", g.strip())
        print(f"math: {total} cases, {bad} mismatches (format 80, engine {os.path.basename(a.engine)})")
        (print("kept:", src) if a.keep else shutil.rmtree(tmp, ignore_errors=True))
        sys.exit(1 if bad else 0)
    def agrees(expected, got_hex, status):   # the oracle's value against the engine's value and status
        g = of_bits(int(got_hex, 16))
        if status == 0: return (expected == g and (g != 0.0 or math.copysign(1.0, expected) == math.copysign(1.0, g))) or (expected != expected and g != g)   # zeros with their signs
        if status in (1, 3): return expected == float("inf") * (1 if g >= 0 else -1) or (expected == float("inf") and g >= 0) or (expected == float("-inf") and g < 0)
        if status == 2: return expected != expected
        if status == 4: return expected == 0.0 and math.copysign(1.0, expected) == math.copysign(1.0, g)
        return False
    for w, g in zip(want, gl):
        if not w.strip(): continue
        total += 1
        wf = w.split(); gf = g.split()
        same = len(gf) == len(wf) + 1 and wf[0] == gf[0] and all(int(x, 16) == int(y, 16) for x, y in zip(wf[1:-1], gf[1:-2])) and agrees(value(wf[-1], a.format), gf[-2], int(gf[-1]))
        if not same:
            bad += 1
            if bad <= 12: print("MISMATCH", w.strip(), "| got", g.strip())
    print(f"math: {total} cases, {bad} mismatches ({'slow path' if a.slow else 'fast path'}, format {a.format}, engine {os.path.basename(a.engine)})")
    (print("kept:", src) if a.keep else shutil.rmtree(tmp, ignore_errors=True))
    sys.exit(1 if bad else 0)
if __name__ == "__main__": main()
