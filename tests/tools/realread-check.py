#!/usr/bin/env python3
"""The prelude's readers of reals against another implementation.

tests/tools/realread.a68 reads texts of real numbers, without a format and under one, and writes the values it took
them for with 17 significant digits (21 for LONG REAL), which tell a value of the format from every other.  This tool
makes the texts by a rule (digit strings of every length with exponents over the whole range, the shortest texts of
values drawn at random, the texts of values that lie exactly between two neighbours, a digit to either side of
them, and a sixteenth and an eighth of the gap to either side, written out exactly; the smallest and the largest
values; texts whose exponent alone says that the value is zero, and texts whose exponent says nothing because
their digits begin or end with hundreds of zeros) and compares what the program says with the correctly rounded
value: Python's own conversion for REAL, exact rational arithmetic for the format of LONG REAL (64 significand
bits, smallest normal exponent -16382), whose texts go over its own range, five thousand powers of ten either way.
tests/tools/complread.a68 does the same for the parts of complex numbers of every size and for the reals of every size:
texts on, beside and hardly beside the middle of two values of the size, at its ends and beyond them, where the
routine for value errors is called once and the name of the part keeps its value.
Usage: realread-check.py --engine "COMMAND ..." [--tree DIR] [--seed N] [--count N] [--long] [--timeout S]
(--long: the engine's LONG REAL is the x87 format; the first-stage reference interpreter computes it in binary64)"""
import argparse, os, random, re, struct, sys, tempfile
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

def value_of(t):
    """the value of a text as a Fraction (an exponent beyond a million powers of ten makes it zero: Decimal holds no such)"""
    m, _, e = t.partition("e")
    if abs(int(e or "0")) > 10 ** 6:
        assert int(e) < 0 or not m.strip("0."), t
        return Fraction(0)
    return Fraction(Decimal(t))

def exact_text(v):
    """the digits of a Fraction whose denominator is a power of two, all of them"""
    k = v.denominator.bit_length() - 1
    return str(v.numerator) if k == 0 else str(v.numerator * 5 ** k) + "e-" + str(k)

def beside(mid, gap):
    """the texts a sixteenth and an eighth of the gap to either side of the middle"""
    return [exact_text(mid + s * gap / d) for d in (16, 8) for s in (-1, 1)]

def far_beside(mid, gap):
    """the texts beside the middle by less than the widest format holds beside it (for the middle of two subnormal
    values: rounded to the full number of bits first, such a text lies on the middle)"""
    return [exact_text(mid + s * gap / 2 ** 70) for s in (-1, 1)]

EXPONENTS = ["1e-400", "7e-5000", "1e-400000", "3.55e-9223372036854775807", "0e99999", "0.0e-99999", "0e9223372036854775807",
             "0." + "0" * 400 + "123e400", "123" + "0" * 400 + "e-400", "0." + "0" * 400 + "5e399", "5" + "0" * 400 + "e-401"]

def long_texts(rng, count):
    """texts for the format of 64 significand bits: digit strings, values at random, middles and what lies beside them,
    subnormal values, the edges"""
    out = []
    emin, emax = -16382, 16383
    top = (Fraction(2) ** 64 - 1) * Fraction(2) ** (emax - 63)
    def digits(n): return "".join(rng.choice("0123456789") for _ in range(n))
    def exponent(): return rng.randint(emin - 63, emax - 63) if rng.randrange(4) == 0 else rng.randint(-300, 300)
    while len(out) < count * 3 // 10:                       # digit strings, the whole range of exponents
        d = digits(rng.randint(1, 30)).lstrip("0") or "7"
        t = d + "e" + str(rng.randint(-4980, 4930) if rng.randrange(2) else rng.randint(-40, 40))
        if Fraction(Decimal(t)) <= top: out.append(t)
    while len(out) < count * 5 // 10:                       # 21 digits of a value drawn at random
        v = Fraction(rng.getrandbits(64) | 1 << 63) * Fraction(2) ** exponent()
        out.append(format(Decimal(v.numerator) / Decimal(v.denominator), ".20e"))
    while len(out) < count * 9 // 10:                       # between two neighbours, also subnormal ones, and beside that
        m = rng.getrandbits(64) | 1 << 63; e = exponent()
        if rng.randrange(6) == 0: m, e = rng.getrandbits(rng.randint(1, 63)), emin - 63
        gap = Fraction(2) ** e; mid = (Fraction(m) + Fraction(1, 2)) * gap
        t = exact_text(mid)
        m10, _, e10 = t.partition("e")
        out += [t, m10 + "1e" + str(int(e10 or "0") - 1), str(int(m10) - 1) + "9e" + str(int(e10 or "0") - 1)] + beside(mid, gap)
        if e == emin - 63: out += far_beside(mid, gap)
    least = Fraction(2) ** (emin - 63)
    out += [exact_text(least), exact_text(least / 2), exact_text(least / 2 + least / 1024), exact_text(least * 3 / 2),
            exact_text(Fraction(2) ** emin), exact_text(Fraction(2) ** emin - least), exact_text(top),
            exact_text(top + Fraction(2) ** (emax - 64) - 1), "0", "0.1", "2.01", "1e23", "1e4932", "1e-4951", "1e-4960"] + EXPONENTS
    return out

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
    for _ in range(count // 12):                            # a sixteenth and an eighth of the gap beside the middle
        x = struct.unpack("<d", struct.pack("<Q", rng.getrandbits(62) % (0x7fe << 52)))[0]
        y = struct.unpack("<d", struct.pack("<Q", bits(x) + 1))[0]
        out += beside((Fraction(x) + Fraction(y)) / 2, Fraction(y) - Fraction(x))
    for _ in range(count // 50):                            # between two subnormal neighbours, and hardly beside that
        gap = Fraction(2) ** -1074; mid = (rng.getrandbits(rng.randint(1, 52)) + Fraction(1, 2)) * gap
        out += [exact_text(mid)] + far_beside(mid, gap)
    out += EXPONENTS
    out += ["4.9406564584124654e-324", "2.4703282292062328e-324", "2.4703282292062327e-324", "0", "0.0e5", "5e-324",
            "2.2250738585072014e-308", "2.2250738585072011e-308", "1.7976931348623157e308", "1.7976931348623158e308",
            "9007199254740993", "9007199254740995", "0.1", "2.01", "3.10", "1e23", "8.5e22", "123456789012345678901234567890"]
    return out

# the sizes of a real, the shortest first: significand bits, smallest normal exponent, largest value (manifest 2.3)
SIZES = [(2, 0, Fraction(6)), (4, -6, Fraction(448)), (24, -126, (2 - Fraction(1, 2 ** 23)) * Fraction(2) ** 127),
         (53, -1022, (2 - Fraction(1, 2 ** 52)) * Fraction(2) ** 1023)] + [(64, -16382, (2 - Fraction(1, 2 ** 63)) * Fraction(2) ** 16383)] * 2

def decimal_text(v):
    """all the digits of a Fraction whose denominator is a power of two, in one of the forms a text may have"""
    t = exact_text(v); m, _, e = t.partition("e")
    if e and len(m) > -int(e): return m[:int(e)] + "." + m[int(e):]
    return t

def size_values(rng, size):
    """a value that a text of this size is made of: beside the middle of two neighbours, on a value, or beyond the ends"""
    p, emin, largest = SIZES[size - 1]
    kind = rng.randrange(8)
    if kind == 0: return largest + rng.choice([-1, 0, 1, 2, 3, 40]) * (Fraction(2) ** (largest.numerator.bit_length() - 1 - p + 1)) / 4
    if kind == 1: return largest * rng.choice([2, 10, 10 ** 20])
    m = rng.getrandbits(p - 1); how = rng.randrange(6)
    e = emin if how == 0 else rng.randint(emin, largest.numerator.bit_length() - 1) if how < 3 or p < 24 else rng.randint(-20, 20)
    if e == emin and rng.randrange(2): m -= 2 ** (p - 1)                          # (below the smallest normal value)
    gap = Fraction(2) ** (e - p + 1); v = (2 ** (p - 1) + m) * gap
    return v if kind == 2 else v + gap / 2 + (0 if kind < 5 else rng.choice([-1, 1]) * gap / 2 ** rng.choice([5, 60, 90]))

def complex_part(a, rng):
    """the numbers of tests/tools/complread.a68, its input and what it is to write, a line each: the parts and the errors"""
    sizes = [1, 1, 2, 2, 2, 3, 3, 3, 4] + ([5, 5, 6] if a.long else [])
    def want(text, size):
        p, emin, largest = SIZES[size - 1]; v = rounded(value_of(text.replace(" ", "").lstrip("+-")), p, emin)
        return None if v > largest else -v if "-" in text[:2] else v
    def plain(size):
        return rng.choice(["", "", "+", "-", "- "]) + decimal_text(size_values(rng, size))
    def pictured(size):
        while True:
            v = size_values(rng, size)
            with_41 = format(Decimal(v.numerator) / Decimal(v.denominator), ".40e"); m, e = with_41.split("e")
            if abs(int(e)) < 10 ** 4: return "%s%se%+05d" % (rng.choice("+-"), m, int(e))
    n = a.count // 2; lines = []; wants = []
    for k in range(2 * n):
        size = rng.choice(sizes); parts = [(plain if k < n else pictured)(size) for _ in range(2)]
        lines.append("%d %s%s%s" % (size, parts[0], rng.choice(["I", " I ", "i", "  i "]) if k < n else " I ", parts[1])); wants.append((size, [want(t, size) for t in parts]))
    for k in range(n):
        size = rng.choice(sizes); t = plain(size); lines.append("%d %s" % (size, t)); wants.append((size, [want(t, size), Fraction(3, 2)]))
    return "%d %d %d\n" % (n, n, n) + "".join(l + "\n" for l in lines), lines, wants

def check_complex(a, rng):
    text, lines, wants = complex_part(a, rng)
    with tempfile.TemporaryDirectory(prefix="realread-") as tmp:
        r = run_limited(a.engine.split() + ["tests/tools/complread.a68"], a.timeout, input=text, cwd=a.tree, env=dict(os.environ, TMPDIR=tmp))
    got = r.stdout.split("\n")
    if r.returncode != 0 or len(got) != len(lines) + 1:
        print("REALREAD FAIL: complread.a68 ended with status %s after %d of %d values\n%s" % (r.returncode, len(got) - 1, len(lines), r.stderr[:400])); return 1
    wrong = 0; beyond = 0
    for line, (size, parts), g in zip(lines, wants, got):
        p, emin, _ = SIZES[size - 1]; errors = 1 if None in parts else 0; beyond += errors
        f = re.sub(r"e +", "e", g).split()
        read = [rounded(abs(Fraction(Decimal(x))), p, emin) * (-1 if x.startswith("-") else 1) for x in f[:2]]
        if read != [Fraction(3, 2) if v is None else v for v in parts] or int(f[2]) != errors:
            wrong += 1
            if wrong <= 12: print("REALREAD FAIL size %s: %s was read as %s" % (line[0], line[2:150], g.strip()))
    print("realread: %d complex numbers without a format, %d under one, %d reals, of every size asked (%d beyond a size): %d wrong" % (len(lines) // 3, len(lines) // 3, len(lines) // 3, beyond, wrong))
    return 1 if wrong else 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--tree", default=".")
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=1500)
    ap.add_argument("--long", action="store_true"); ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    sys.set_int_max_str_digits(0)                           # (the middle of two small LONG REAL values has eleven thousand digits)
    plain = texts(rng, a.count)
    pictured = []
    while len(pictured) < a.count // 3:
        x = struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0]
        if x != x or abs(x) == float("inf") or (x != 0 and abs(x) < 1e-290): continue
        m, e = ("%+.16e" % x).split("e")
        pictured.append("%se%+04d" % (m, int(e)))
    getcontext().prec = 12000
    long = long_texts(rng, a.count // 3) if a.long else []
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
        want = rounded(value_of(t), 64, -16382)
        got = rounded(Fraction(Decimal(lines[len(plain) + len(pictured) + k].replace(" ", ""))), 64, -16382)
        if want != got: wrong.append((t, "(the value of 64 bits)", lines[len(plain) + len(pictured) + k].strip()))
    for t, want, got in wrong[:12]:
        print("REALREAD FAIL %s: the correctly rounded value is %s, read as %s" % (t[:60], want, got))
    print("realread: %d texts read without a format, %d under a format, %d as LONG REAL: %d differ from the correctly rounded value"
          % (len(plain), len(pictured), len(long), len(wrong)))
    sys.exit(1 if check_complex(a, rng) or wrong else 0)

if __name__ == "__main__":
    main()
