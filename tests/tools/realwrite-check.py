#!/usr/bin/env python3
"""The digits of a real that is written, against another implementation.

tests/tools/realwrite.a68 reads numbers and writes each under a picture of the form `+n(b)d.n(a)d e+n(w)d`: b digits
before the point, a behind it, and the power of ten that was taken out.  This tool makes the numbers by a rule
(values drawn at random over the whole range, subnormal ones included; short decimal texts; values that lie exactly
on a tie of the picture, and their neighbours to either side; nines that carry into a new digit; zero; the smallest
and the largest values) and the pictures with them (from one digit to more than tell two values apart), and compares
what the program writes with the digits of the exact value, rounded once, a tie away from zero: rational arithmetic
on the value of the format (53, 24 or 64 significand bits).
And the same numbers by `fixed (x, 0, a)` and by `float` with b digits before the point and a behind it, where a
goes as far as the value has digits (a thousand for a REAL, sixteen thousand for a LONG REAL) and beyond: the cut
lies among the zeros before the first digit, in the middle, at the last digit, behind it.
And `fixed (x, width, after)` and `float (x, width, after, exp)` with widths, places and exponent widths of either
sign, too small as often as not: the texts of RR 10.3.2.1.b to g worked out in rational arithmetic, with the two
things that are not as the Report's letter has them (the zero before the point stands where the rounded number has
no digit there; an undefined call with width 0 yields one error character).
Usage: realwrite-check.py --engine "COMMAND ..." [--tree DIR] [--seed N] [--count N] [--long] [--timeout S]
(--long: the engine's LONG REAL is the x87 format; the first-stage reference interpreter computes it in binary64)"""
import argparse, decimal, math, os, random, struct, sys, tempfile
from fractions import Fraction
from decimal import Decimal
import limited
from limited import run_limited

FORMATS = {"real": (53, -1022), "short": (24, -126), "long": (64, -16382)}

def unit_of(q, p, emin):
    """the distance of the values of p significand bits around the Fraction q > 0 (subnormals below 2**emin)"""
    e = q.numerator.bit_length() - q.denominator.bit_length()
    if Fraction(2) ** e > q: e -= 1
    return Fraction(2) ** (max(e, emin) - p + 1)

def rounded(q, p, emin):
    """the Fraction q >= 0 rounded to p significand bits, ties to even"""
    if q == 0: return q
    unit = unit_of(q, p, emin)
    n, rest = divmod(q, unit)
    if rest * 2 > unit or (rest * 2 == unit and n % 2 == 1): n += 1
    return n * unit

def value_of(text, size):
    """the value a reader of that size takes the text for (the readers are exact: realread-check.py), and its sign"""
    q = Fraction(Decimal(text))
    return rounded(abs(q), *FORMATS[size]), q < 0

def written(form, b, a, w, q, negative):
    """the text of the magnitude q under the picture: b digits, the point, a digits, the exponent in w digits"""
    if q == 0: digits, p, negative = "0" * (b + a), 0, False
    else:
        t = (q.numerator.bit_length() - q.denominator.bit_length()) * 30103 // 100000   # the power of ten of the first digit
        while Fraction(10) ** t > q: t -= 1
        while Fraction(10) ** (t + 1) <= q: t += 1
        p = t + 1 - b
        r = math.floor(q / Fraction(10) ** (p - a) + Fraction(1, 2))     # rounded once, a tie away from zero
        if r >= 10 ** (b + a): r, p = 10 ** (b + a - 1), p + 1           # the rounding carried into a new digit
        digits = str(r)
    plus = " " if form == 3 else "+"
    return ((negative and "-" or plus) + digits[:b] + ("" if form == 2 else ".") + digits[b:]
            + "e" + (p < 0 and "-" or plus) + str(abs(p)).zfill(w))

def first_power(q):
    """the power of ten of the first digit of the Fraction q > 0"""
    t = (q.numerator.bit_length() - q.denominator.bit_length()) * 30103 // 100000
    while Fraction(10) ** t > q: t -= 1
    while Fraction(10) ** (t + 1) <= q: t += 1
    return t

def fixed_text(a, q, negative):
    """fixed (x, 0, a): the digits the number needs before the point (none below one), a behind it"""
    r = (q.numerator * 10 ** a * 2 + q.denominator) // (2 * q.denominator)    # rounded once, a tie away from zero
    before, behind = divmod(r, 10 ** a)
    return (("-" if negative else "") + (str(before) if before > 0 or a == 0 else "")
            + ("." + str(behind).rjust(a, "0") if a else ""))

def float_text(b, a, w, q, negative):
    """float with b digits before the point, a behind it and an exponent of a sign and w digits"""
    if q == 0:
        body = "+" + ("0" if b > 0 else "") + ("." + "0" * a if a else "")
        return body.rjust(1 + b + (a + 1 if a else 0)) + "e" + "+0".rjust(w + 1)
    p = first_power(q) + 1 - b
    scale = p - a                                                              # the last digit kept counts 10**scale
    num, den = (q.numerator, q.denominator * 10 ** scale) if scale >= 0 else (q.numerator * 10 ** -scale, q.denominator)
    r = (num * 2 + den) // (2 * den)
    if r >= 10 ** (b + a): r, p = 10 ** (b + a - 1), p + 1
    digits = str(r)
    return (("-" if negative else "+") + digits[:b] + ("." + digits[b:] if a else "") + "e" + ("%+d" % p).rjust(w + 1))

def report_whole(v, width):
    """whole (RR 10.3.2.1.b) of an integer"""
    s = str(abs(v)); s = ("-" if v < 0 else "+" if width > 0 else "") + s
    if width == 0: return s
    return abs(width) * "*" if len(s) > abs(width) else s.rjust(abs(width))

def report_subfixed(y, width, after):
    """subfixed (f) of a Fraction y >= 0: the digits of y rounded to `after` places, error characters where they exceed width"""
    r = (y.numerator * 10 ** after * 2 + y.denominator) // (2 * y.denominator)
    before, behind = divmod(r, 10 ** after)
    s = (str(before) if before > 0 else "") + ("." + str(behind).rjust(after, "0") if after > 0 else "")
    return width * "*" if len(s) > width else s

def report_fixed(q, negative, width, after):
    """fixed (c) of the Fraction q >= 0 with its sign"""
    length = abs(width) - (1 if negative or width > 0 else 0)
    if not (after >= 0 and (length > after or width == 0)): return (1 if width == 0 else abs(width)) * "*"
    if width == 0:
        length = 1 if after == 0 else 0
        while q + Fraction(1, 2) / 10 ** after >= 10 ** length: length += 1
        length += 0 if after == 0 else after + 1
    s = report_subfixed(q, length, after)
    if "*" in s: return report_fixed(q, negative, width, after - 1) if after > 0 else abs(width) * "*"
    if length > len(s) and s[:1] in ("", "."): s = "0" + s
    s = ("-" if negative else "+" if width > 0 else "") + s
    return s.rjust(abs(width)) if width != 0 else s

def report_float(q, negative, width, after, exp):
    """float (d) with standardize (g) of the Fraction q >= 0 with its sign"""
    before = abs(width) - abs(exp) - (after + 1 if after != 0 else 0) - 2
    sign = lambda v: (v > 0) - (v < 0)
    if sign(before) + sign(after) <= 0: return (1 if width == 0 else abs(width)) * "*"
    y, p = q, 0
    if q != 0:
        p = first_power(q) + 1 - before; y = q / Fraction(10) ** p
        if y + Fraction(1, 2) / 10 ** after >= 10 ** before: y, p = Fraction(10) ** (before - 1), p + 1
    s = report_fixed(y, negative, sign(width) * (abs(width) - abs(exp) - 1), after) + "e" + report_whole(p, exp)
    if exp == 0 or "*" in s:
        return report_float(q, negative, width, after - 1 if after != 0 else 0, exp + 1 if exp > 0 else exp - 1)
    return s

def any_width(rng, count, size):
    """lines (form, width, after, exp, text) for fixed (form 6) and float (form 7) in any width"""
    bits, emin = FORMATS[size]
    out = []
    def number():
        k = rng.randrange(8)
        if k < 3: return rng.choice(("", "-")) + str(rng.randint(0, 99999)) + "e" + str(rng.randint(-8, 4))
        if k < 5: return rng.choice(("", "-")) + "9" * rng.randint(1, 8) + rng.choice(("", "4", "5", "49", "51")) + "e" + str(rng.randint(-12, 3))
        if k < 6: return rng.choice(("0", "-0.0", "1", "0.5", "0.05", "9.5", "0.95", "0.0995", "-0.45", "1e10", "1e-10"))
        d = str(rng.randint(1, 10 ** rng.randint(1, 17)))    # (the number stays within the smallest of the ranges asked for)
        e = rng.randint(-30, 30 - len(d)) if size == "short" else rng.randint(-300, 300 - len(d)) if rng.randrange(3) else rng.randint(-20, 20)
        return rng.choice(("", "-")) + d + "e" + str(e)
    while len(out) < count:
        t = number()
        if rng.randrange(2): out.append((6, rng.randint(-26, 26), rng.randint(-1, 20), 0, t))
        else: out.append((7, rng.randint(-28, 28), rng.randint(-1, 18), rng.randint(-5, 5), t))
    return out

def deep(rng, count, size):
    """lines (form, b, a, w, text) for fixed (form 4) and float (form 5) with the digits a value has"""
    bits, emin = FORMATS[size]
    w = 5 if size == "long" else 4
    out = []
    def text_of(v):                                         # 25 digits: more than tell the value from its neighbours
        return format(Decimal(v.numerator) / Decimal(v.denominator), ".24e")
    def value():
        k = rng.randrange(10)
        if k < 5:                                           # the significand and the exponent at random
            m = rng.getrandbits(bits) | 1 << (bits - 1) if rng.randrange(8) else rng.getrandbits(rng.randint(1, bits))
            e = rng.randint(emin - bits + 1, -emin + 1 - bits + 1)
            if rng.randrange(3) == 0: e = rng.randint(-bits - 40, 40)          # around one
            v = rounded(Fraction(m) * Fraction(2) ** e, bits, emin)
        elif k < 7: v = Fraction(2) ** rng.randint(emin - bits + 1, -emin)     # a power of two: its digits end early
        elif k < 9: v = rounded(Fraction(Decimal(str(rng.randint(1, 99999)) + "e" + str(rng.randint(-30, 30)))), bits, emin)
        else: v = rounded(Fraction(rng.randint(1, 10 ** rng.randint(1, 18))), bits, emin)   # an integer
        if v == 0 or v >= Fraction(2) ** (-emin + 2) - Fraction(2) ** (-emin + 2 - bits): return None
        return v
    while len(out) < count:
        v = value()
        if v is None: continue
        behind = v.denominator.bit_length() - 1             # the digits behind the point (the denominator is 2**behind)
        t = first_power(v)
        zeros = -t - 1 if t < 0 else 0                      # zeros between the point and the first digit
        all_digits = (t + 1 if t >= 0 else -zeros) + behind # the digits from the first to the last
        text = rng.choice(("", "-")) + text_of(v)
        if rng.randrange(2):
            a = rng.choice((rng.randint(0, 25), behind + rng.randint(-3, 3), zeros + rng.randint(-2, 6),
                            rng.randint(0, behind + 8), 4 * rng.randint(0, (behind + 8) // 4) + rng.randint(-1, 1)))
            out.append((4, 0, max(a, 0), w, text))
        else:
            b = rng.choice((0, 1, 1, 1, 2, 3, rng.randint(4, 40)))
            n = rng.choice((rng.randint(1, 25), all_digits + rng.randint(-3, 3), rng.randint(1, all_digits + 8),
                            4 * rng.randint(0, (all_digits + 8) // 4) + rng.randint(-1, 1)))
            a = max(n - b, 0)
            if a + b == 0: a = 1
            out.append((5, b, a, w, text))
    for t in ["0", "-0.0", "1", "0.1", "0.5", "0.9995", "9.9995", "0.00049999"]:
        out += [(4, 0, 3, w, t), (5, 1, 3, w, t), (5, 0, 4, w, t), (4, 0, 0, w, t)]
    return out

def exact(text, size):
    q = Fraction(Decimal(text))
    return rounded(abs(q), *FORMATS[size]) == abs(q)

def cases(rng, count, size):
    """lines (form, b, a, w, text) for one size"""
    bits, emin = FORMATS[size]
    most = {"real": 17, "short": 9, "long": 21}[size] + 3
    w = 5 if size == "long" else 4
    out = []
    def picture(n=None):
        n = n or rng.randint(1, most)
        form = rng.choice((1, 1, 1, 2, 3))
        b = n if form == 2 else rng.randint(0, min(n, 6))
        return form, b, n - b
    def add(text, n=None):
        form, b, a = picture(n)
        out.append((form, b, a, w, text))
    def at_random():
        if size == "real":
            x = struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0]
            return None if x != x or abs(x) == float("inf") else repr(x)
        if size == "short":
            x = struct.unpack("<f", struct.pack("<I", rng.getrandbits(32)))[0]
            return None if x != x or abs(x) == float("inf") else repr(x)
        d = "".join(rng.choice("0123456789") for _ in range(rng.randint(1, 24))).lstrip("0") or "3"
        e = rng.randint(-4940, 4920) if rng.randrange(2) == 0 else rng.randint(-400, 400)
        return rng.choice(("", "-")) + d[0] + "." + (d[1:] or "0") + "e" + str(e)
    while len(out) < count * 5 // 10:                       # drawn at random over the whole range
        t = at_random()
        if t is not None: add(t)
    while len(out) < count * 6 // 10:                       # short decimal texts
        d = str(rng.randint(1, 99999)); e = rng.randint(-30, 30)
        add(rng.choice(("", "-")) + d + "e" + str(e))
    while len(out) < count * 9 // 10:                       # on a tie of the picture, and the neighbours of that value
        n = rng.randint(1, {"real": 15, "short": 6, "long": 18}[size])
        d = str(rng.randint(10 ** (n - 1), 10 ** n - 1)) + "5"
        t = d + "e" + str(rng.randint(-n - 6, 12 - n))
        if not exact(t, size): continue
        q = Fraction(Decimal(t)); ulp = unit_of(q, bits, emin)
        form, b, a = picture(n)
        for v in (q, q - ulp, q + ulp):
            dec = Decimal(v.numerator) / Decimal(v.denominator)
            if Fraction(dec) == v: out.append((form, b, a, w, rng.choice(("", "-")) + format(dec, "e")))
    while len(out) < count:                                 # nines that carry
        n = rng.randint(1, most - 3)
        add("9" * rng.randint(n, n + 4) + rng.choice(("", "4", "5", "6")) + "e" + str(rng.randint(-40, 20)), n)
    edge = {"real": ["4.9406564584124654e-324", "2.2250738585072014e-308", "1.7976931348623157e308"],
            "short": ["1.4012984643e-45", "1.17549435e-38", "3.40282347e38"],
            "long": ["3.6451995318824746025e-4951", "3.3621031431120935063e-4932", "1.18973149535723176502e4932"]}[size]
    for t in edge + ["0", "-0.0", "1", "0.1", "1e23", "-2.5", "0.125", "123456.789", "1e-300", "1e300"]:
        if size == "short" and t in ("1e-300", "1e300"): continue
        for n in (1, 2, most - 3, most):
            add(t, n)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--tree", default=".")
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=1200)
    ap.add_argument("--long", action="store_true"); ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    decimal.getcontext().prec = 12000                        # (the texts of the neighbours are exact)
    sys.set_int_max_str_digits(0)                            # (a LONG REAL has five thousand digits before the point)
    sets = [("real", cases(rng, a.count, "real") + deep(rng, a.count // 3, "real") + any_width(rng, a.count * 2, "real")),
            ("short", cases(rng, a.count // 3, "short") + deep(rng, a.count // 8, "short") + any_width(rng, a.count // 3, "short")),
            ("long", cases(rng, a.count // 2, "long") + deep(rng, a.count // 5, "long") + any_width(rng, a.count // 2, "long") if a.long else [])]
    text = "%d %d %d\n" % tuple(len(c) for _, c in sets)
    text += "".join("%d %d %d %d %s\n" % line for _, c in sets for line in c)
    with tempfile.TemporaryDirectory(prefix="realwrite-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        r = run_limited(a.engine.split() + ["tests/tools/realwrite.a68"], a.timeout, input=text, cwd=a.tree, env=env)
    lines = r.stdout.split("\n")
    total = sum(len(c) for _, c in sets)
    if r.returncode != 0 or len(lines) < total:
        print("REALWRITE FAIL: the program ended with status %s after %d of %d numbers\n%s" % (r.returncode, len(lines) - 1, total, r.stderr[:400]))
        sys.exit(1)
    wrong = []; k = 0
    for size, c in sets:
        for form, b, n_after, w, t in c:
            q, negative = value_of(t, size)
            want = (fixed_text(n_after, q, negative) if form == 4 else float_text(b, n_after, w, q, negative) if form == 5
                    else "[" + report_fixed(q, negative, b, n_after) + "]" if form == 6
                    else "[" + report_float(q, negative, b, n_after, w) + "]" if form == 7
                    else written(form, b, n_after, w, q, negative))
            if lines[k] != want: wrong.append((size, t, form, b, n_after, want, lines[k]))
            k += 1
    for size, t, form, b, n_after, want, got in wrong[:12]:
        at = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), min(len(want), len(got)))
        print("REALWRITE FAIL %s %s, form %d with %d and %d digits: the digits of the value are %s, written %s (%d and %d characters, the first difference at %d)"
              % (size, t[:50], form, b, n_after, want[max(at - 30, 0):at + 12], got[max(at - 30, 0):at + 12], len(want), len(got), at + 1))
    print("realwrite: %d REAL, %d SHORT REAL, %d LONG REAL written under a picture, by fixed and by float: %d differ from the text of the value"
          % (len(sets[0][1]), len(sets[1][1]), len(sets[2][1]), len(wrong)))
    sys.exit(1 if wrong else 0)

if __name__ == "__main__":
    main()
