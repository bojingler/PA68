#!/usr/bin/env python3
"""The prelude's readers of reals against another implementation.

tests/tools/realread.a68 reads texts of real numbers, without a format and under one, and writes the values it took
them for with 17 significant digits (21 for LONG REAL), which tell a value of the format from every other.  This tool
makes the texts by a rule (digit strings of every length with exponents over the whole range, the shortest texts of
values drawn at random, the texts of values that lie exactly between two neighbours and a digit to either side of
them, the smallest and the largest values) and compares what the program says with the correctly rounded value:
Python's own conversion for REAL, exact rational arithmetic for the format of LONG REAL (64 significand bits,
smallest normal exponent -16382).
Usage: realread-check.py --engine "COMMAND ..." [--tree DIR] [--seed N] [--count N] [--long] [--timeout S]
(--long: the engine's LONG REAL is the x87 format; the first-stage reference interpreter computes it in binary64)"""
import argparse, os, random, struct, sys, tempfile
from fractions import Fraction
from decimal import Decimal, getcontext
import limited
from limited import run_limited

def bits(x): return struct.unpack("<Q", struct.pack("<d", x))[0]

def rounded(q, p, emin):
    """the Fraction q >= 0 rounded to p significand bits, ties to even, subnormals below 2**emin"""
    if q == 0: return q
    e = q.numerator.bit_length() - q.denominator.bit_length()
    if Fraction(2) ** e > q: e -= 1
    e = max(e, emin)
    unit = Fraction(2) ** (e - p + 1)
    n, rest = divmod(q, unit)
    if rest * 2 > unit or (rest * 2 == unit and n % 2 == 1): n += 1
    return n * unit

def texts(rng, count):
    out = []
    def digits(n): return "".join(rng.choice("0123456789") for _ in range(n))
    while len(out) < count * 4 // 10:                       # digit strings of every length, the whole range of exponents
        n = rng.randint(1, 24); d = digits(n).lstrip("0") or "7"; p = rng.randint(0, len(d))
        e = rng.randint(-330, 300)
        t = ((d[:p] or "0") + "." + d[p:] if p < len(d) else d) + "e" + str(e - p)   # (a point is followed by a digit)
        if 0 < Fraction(Decimal(t)) < Fraction(17, 10) * 10 ** 308: out.append(t)
    while len(out) < count * 7 // 10:                       # the shortest text of a value drawn at random
        x = struct.unpack("<d", struct.pack("<Q", rng.getrandbits(63)))[0]
        if x == x and x not in (float("inf"),): out.append(repr(x))
    getcontext().prec = 1200
    while len(out) < count:                                 # exactly between two neighbours, and a digit to either side
        x = struct.unpack("<d", struct.pack("<Q", rng.getrandbits(62) % (0x7fe << 52)))[0]
        y = struct.unpack("<d", struct.pack("<Q", bits(x) + 1))[0]
        mid = (Fraction(x) + Fraction(y)) / 2
        t = format(Decimal(mid.numerator) / Decimal(mid.denominator), "e")
        m, e = t.split("e"); m = m.rstrip("0") if "." in m else m
        last = int(m[-1])
        out += [m + "e" + e, m[:-1] + str(last - 1) + "9e" + e if last > 0 else m + "e" + e, m + "1e" + e]
    out += ["4.9406564584124654e-324", "2.4703282292062328e-324", "2.4703282292062327e-324", "0", "0.0e5", "5e-324",
            "2.2250738585072014e-308", "2.2250738585072011e-308", "1.7976931348623157e308", "1.7976931348623158e308",
            "9007199254740993", "9007199254740995", "0.1", "2.01", "3.10", "1e23", "8.5e22", "123456789012345678901234567890"]
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--tree", default=".")
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=1500)
    ap.add_argument("--long", action="store_true"); ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    plain = texts(rng, a.count)
    pictured = []
    while len(pictured) < a.count // 3:
        x = struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0]
        if x != x or abs(x) == float("inf") or (x != 0 and abs(x) < 1e-290): continue
        m, e = ("%+.16e" % x).split("e")
        pictured.append("%se%+04d" % (m, int(e)))
    long = [t for t in texts(rng, a.count // 3)] if a.long else []
    text = "%d %d %d\n" % (len(plain), len(pictured), len(long)) + "".join(t + "\n" for t in plain + pictured + long)
    with tempfile.TemporaryDirectory(prefix="realread-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        r = run_limited(a.engine.split() + ["tests/tools/realread.a68"], a.timeout, input=text, cwd=a.tree, env=env)
    lines = r.stdout.split("\n")
    wrong = []
    if r.returncode != 0 or len(lines) < len(plain) + len(pictured) + len(long):
        print("REALREAD FAIL: the program ended with status %s after %d of %d values\n%s" % (r.returncode, len(lines) - 1, len(plain) + len(pictured) + len(long), r.stderr[:400]))
        sys.exit(1)
    for k, t in enumerate(plain + pictured):
        want = float(t); got = float(lines[k].replace(" ", ""))
        if bits(want) != bits(got): wrong.append((t, repr(want), lines[k].strip()))
    for k, t in enumerate(long):
        want = rounded(Fraction(Decimal(t)), 64, -16382)
        got = rounded(Fraction(Decimal(lines[len(plain) + len(pictured) + k].replace(" ", ""))), 64, -16382)
        if want != got: wrong.append((t, "(the value of 64 bits)", lines[len(plain) + len(pictured) + k].strip()))
    for t, want, got in wrong[:12]:
        print("REALREAD FAIL %s: the correctly rounded value is %s, read as %s" % (t[:60], want, got))
    print("realread: %d texts read without a format, %d under a format, %d as LONG REAL: %d differ from the correctly rounded value"
          % (len(plain), len(pictured), len(long), len(wrong)))
    sys.exit(1 if wrong else 0)

if __name__ == "__main__":
    main()
