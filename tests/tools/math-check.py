#!/usr/bin/env python3
"""The correctly rounded elementary functions against MPFR (WP L2, plan/l_design.md): random, special and boundary arguments
for every function, the oracle's bit patterns against the engine's.  Usage:
  math-check.py --oracle BIN --engine ENGINE --preludes "..." [--format 64|32] [--count N] [--functions f,g] [--slow] [--seed S]
ENGINE runs a PA/68 program (pa68run, pa68crun, pa68nrun): the tool writes tests/math/eval_gen.a68 holding the cases as BITS
denotations, runs it, and compares line by line.  --slow makes the program take every result through the slow path."""
import argparse, os, random, struct, subprocess, sys, tempfile

ONE_ARG = ["exp", "ln", "log", "sin", "cos", "tan", "arcsin", "arccos", "arctan"]
TWO_ARG = ["arctan2", "pow"]

def bits(d): return struct.unpack("<Q", struct.pack("<d", d))[0]
def of_bits(b): return struct.unpack("<d", struct.pack("<Q", b))[0]

def arguments(f, n, rnd):
    """bit patterns of arguments for f: specials, boundaries, then random ones over the function's useful range"""
    special = [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 2.0, 1e-300, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308,
               -1.7976931348623157e308, 709.782712893384, -745.1332191019411, 0.7071067811865476, 1.5707963267948966, 3.141592653589793,
               6.283185307179586, 1e22, 1e-10, 1e-5, 0.1, 0.9999999999999999, 1.0000000000000002, 10.0, 100.0]
    if f in ("ln", "log"): rng = lambda: of_bits(rnd.getrandbits(63))   # every positive binary64
    elif f in ("arcsin", "arccos"): rng = lambda: rnd.uniform(-1.0, 1.0) if rnd.random() < 0.8 else of_bits(rnd.getrandbits(64))
    elif f == "exp": rng = lambda: rnd.uniform(-750.0, 710.0) if rnd.random() < 0.7 else of_bits(rnd.getrandbits(64))
    elif f in ("sin", "cos", "tan"): rng = lambda: [rnd.uniform(-10.0, 10.0), rnd.uniform(-1e6, 1e6), of_bits(rnd.getrandbits(64)), rnd.uniform(-1e-5, 1e-5)][rnd.randrange(4)]
    else: rng = lambda: [rnd.uniform(-10.0, 10.0), of_bits(rnd.getrandbits(64)), rnd.uniform(-1e-8, 1e-8)][rnd.randrange(3)]
    out = [bits(x) for x in special]
    while len(out) < n: out.append(bits(rng()))
    return out[:n]

def pairs(f, n, rnd):
    out = [(bits(a), bits(b)) for a, b in [(1.0, 1.0), (2.0, 0.5), (2.0, 3.0), (-8.0, 1.0 / 3.0), (0.0, -1.0), (-2.0, 3.0), (10.0, -2.0), (1.0, 1e300),
                                            (0.0, 0.0), (-0.0, 1.0), (1.0, -1.0), (3.0, 4.0), (-1.0, -1.0), (1e308, 1e308)]]
    while len(out) < n:
        if f == "pow": a = rnd.uniform(0.01, 100.0) if rnd.random() < 0.8 else of_bits(rnd.getrandbits(64)); b = rnd.uniform(-20.0, 20.0) if rnd.random() < 0.8 else float(rnd.randint(-50, 50))
        else: a, b = (rnd.uniform(-10.0, 10.0), rnd.uniform(-10.0, 10.0)) if rnd.random() < 0.8 else (of_bits(rnd.getrandbits(64)), of_bits(rnd.getrandbits(64)))
        out.append((bits(a), bits(b)))
    return out[:n]

def program(cases, fmt, slow):
    """the PA/68 program: for every case the function's bit pattern through REALMATH"""
    lines = ["BEGIN", "  FILE scratch; INT dummy = create (scratch, stand_back_channel);",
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
    lines.append("END")
    return "\n".join(lines) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oracle", required=True); ap.add_argument("--engine", required=True); ap.add_argument("--preludes", required=True)
    ap.add_argument("--format", type=int, default=64); ap.add_argument("--count", type=int, default=200); ap.add_argument("--functions", default="")
    ap.add_argument("--slow", action="store_true"); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--keep", action="store_true")
    a = ap.parse_args(); rnd = random.Random(a.seed)
    funcs = a.functions.split(",") if a.functions else ONE_ARG + TWO_ARG
    cases = [(f, pairs(f, a.count, rnd) if f in TWO_ARG else arguments(f, a.count, rnd)) for f in funcs]
    src = os.path.join("tests", "math", "eval_gen.a68"); open(src, "w").write(program(cases, a.format, a.slow))
    oracle_in = "".join(("%s %x %x\n" % (f, x[0], x[1]) if f in TWO_ARG else "%s %x\n" % (f, x)) for f, args in cases for x in args)
    want = subprocess.run([a.oracle, str(a.format)], input=oracle_in, capture_output=True, text=True).stdout.split("\n")
    got = subprocess.run([a.engine] + a.preludes.split() + [src], capture_output=True, text=True)
    if got.returncode != 0 or got.stderr.strip():
        print("the program failed:", got.stderr.strip()[:600]); sys.exit(1)
    gl = got.stdout.split("\n"); bad = 0; total = 0
    def value(h, fmt):   # the real a hexadecimal pattern of the oracle denotes
        if fmt == 32: return struct.unpack("<f", struct.pack("<I", int(h, 16)))[0]
        return of_bits(int(h, 16))
    def agrees(expected, got_hex, status):   # the oracle's value against the engine's value and status
        g = of_bits(int(got_hex, 16))
        if status == 0: return expected == g or (expected != expected and g != g)
        if status in (1, 3): return expected == float("inf") * (1 if g >= 0 else -1) or (expected == float("inf") and g >= 0) or (expected == float("-inf") and g < 0)
        if status == 2: return expected != expected
        if status == 4: return expected == 0.0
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
    if not a.keep: os.remove(src)
    sys.exit(1 if bad else 0)
if __name__ == "__main__": main()
