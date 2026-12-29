#!/usr/bin/env python3
"""mathbound-check.py --engine "ENGINE [SWITCHES]" [--count N] [--seed S] [--table] [--functions f,g]: how far the elementary functions' own values lie from the true ones, before they are rounded.

A fast path of REALMATH and REALMATHL (rt/core) yields a value in two words, and a rounding test that trusts a claim: that the value is
within so much of the true one.  A claim that is false shows in a wrong last bit only where a middle is near, so results alone
seldom tell.  This tool takes copies of the two modules in which the tests write down what they are given, the value and the bound,
applies every function to operands of every branch and holds the relative error to the bound.  It does the same with the slow path's value (400
bits kept, of which the reduction of an argument beside a multiple of pi / 2 costs some: 2^-200 is asked), and with the results, rounded once from the true value.

The operands use every bit of their mantissas: a drawn integer for the significand and an exponent drawn apart, never a sum or a
product that has been rounded.  Each branch has its own: tiny, ordinary, large, beside 1 and 1/2, beside the multiples of pi / 2, beside the breakpoints of the tables.

Two things more are judged, which the distance of a value does not show:

  - the rounding tests themselves (decided_32, decided_64, decided_80), on pairs of words made around the middles of a format, around its powers of two on either side
    and at the ends of its range.  A pair that a test decides must be rounded right wherever within the bound the true value lies; one that it leaves must have
    a middle near by, or lie where the test says that it decides nothing.  The judge computes with integers;
  - the shortcuts at the head of the functions ("by the signs alone", "x itself", "a constant"), each at its very border: the values of the format next to it on either
    side, of either sign, by their results.

The judge is Python's decimal arithmetic with 200 digits: exp, ln and log10 are its own, the others are summed here."""
import argparse, decimal, math, os, random, re, struct, sys, tempfile
from decimal import Decimal as D
from fractions import Fraction as F
from limited import run_limited
TREE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); C = decimal.getcontext(); C.prec = 200; C.Emax = 10 ** 9; C.Emin = -10 ** 9
SLOW = -200.0   # the hardest arguments of 64 bits ask for about 2^-150
LEAST = {24: D(2) ** -126, 53: D(2) ** -1022, 64: D(2) ** -960}
FORMAT = {24: (-126, 127), 53: (-1022, 1023), 64: (-16382, 16383)}
# ---- the judge ----
def machin():
    def arc(k):   # arctan (1 / k)
        s = t = D(1) / k; n = 1
        while abs(t) > D(10) ** -(decimal.getcontext().prec + 5): t = -t / (k * k); n += 2; s += t / n
        return s
    return 4 * (4 * arc(5) - arc(239))
with decimal.localcontext() as c:
    c.prec = 5400; PI_LONG = machin()
PI = +PI_LONG; EPS = D(10) ** -205
def series(x, first, step):   # x - x^3 / 3! ... (first 1) or 1 - x^2 / 2! ... (first 0)
    s = t = x if first else D(1); n = first; q = x * x
    while abs(t) > abs(s) * EPS: t = -t * q / ((n + 1) * (n + 2)); n += 2; s += t
    return s
def turned(x):   # x less the nearest multiple of pi / 2, and which one
    with decimal.localcontext() as c:
        c.prec = max(200, x.adjusted() + 260) if x else 200; k = (x / (PI_LONG / 2)).to_integral_value(decimal.ROUND_HALF_EVEN); r = x - k * (PI_LONG / 2)
    return +r, int(k) % 4
def sin(x): r, k = turned(x); return (series(r, 1, 2), series(r, 0, 2), -series(r, 1, 2), -series(r, 0, 2))[k]
def cos(x): r, k = turned(x); return (series(r, 0, 2), -series(r, 1, 2), -series(r, 0, 2), series(r, 1, 2))[k]
def arctan(x):
    if x < 0: return -arctan(-x)
    if x > 1: return PI / 2 - arctan(1 / x)
    n = 0
    while x > D("0.02"): x = x / (1 + (1 + x * x).sqrt()); n += 1
    s = t = x; k = 1; q = x * x
    while abs(t) > abs(s) * EPS: t = -t * q; k += 2; s += t / k
    return s * 2 ** n
def arcsin(x): return arctan(x / ((1 - x) * (1 + x)).sqrt()) if abs(x) < 1 else PI / 2 * int(x)
def arccos(x): return 2 * arctan(((1 - x) / (1 + x)).sqrt()) if x != -1 else PI
def arg(y, x): a = arctan(abs(y / x)); a = PI - a if x < 0 else a; return -a if y < 0 else a
def power(x, y):   # (of a negative base for an integral y alone, None: there is no such number; of what lies far beyond the range something beyond it)
    if x < 0 and y != y.to_integral_value(): return None
    t = y * abs(x).ln(); s = -1 if x < 0 and int(y) % 2 else 1; return s * min(max(t, D(-20000)), D(20000)).exp()
TRUE = {"exp": lambda x: min(max(x, D(-20000)), D(20000)).exp(), "ln": lambda x: x.ln(), "log": lambda x: x.log10(), "sin": sin, "cos": cos, "tan": lambda x: sin(x) / cos(x), "arcsin": arcsin, "arccos": arccos, "arctan": arctan, "ARG": arg, "**": lambda x, y: power(x, y)}
def rounded(v, prec, ends=False):   # v rounded to even in the format, (m, e): fewer bits below the normal range; "large" beyond it, "zero" where nothing is left
    if not v: raise ValueError("0 is not rounded here")
    a = abs(v); e = a.adjusted() * 3322 // 1000 - 2
    while a >= D(2) ** (e + 1): e += 1
    while a < D(2) ** e: e -= 1
    q = max(e, FORMAT[prec][0]) - prec + 1; a *= D(2) ** -q; a = decimal.Context(prec=170).plus(a) if ends else a   # (a power may end, on a middle too, where 200 digits of it lie beside it)
    m = int(a.to_integral_value(decimal.ROUND_HALF_EVEN)); m, q = (m, q) if m >> prec == 0 else (m >> 1, q + 1)
    return "zero" if m == 0 else "large" if m.bit_length() + q > FORMAT[prec][1] + 1 else ((-m if v < 0 else m), q)
# ---- the operands: (m, e), m of all the format's bits ----
class Draw:   # (an operand no format has, 0 or beyond the range, is drawn again)
    def __init__(s, r, prec): s.r, s.prec = r, prec
    def full(s, lo, hi, neg=True):   # 2^e to 2^(e + 1), e from lo to hi
        m = s.r.getrandbits(s.prec - 1) | 1 << (s.prec - 1); m |= s.r.random() < 0.8; return (-m if neg and s.r.random() < 0.5 else m), s.r.randint(lo, hi) - s.prec + 1
    def beside(s, value, near, far):   # the value of the format nearest to value (1 + d), d of 2^-far to 2^-near either way
        d = D(1 + s.r.random()) * D(2) ** -s.r.randint(near, far); return rounded(value * (1 + (d if s.r.random() < 0.5 else -d)), s.prec)
    def next_to(s, value): m, e = rounded(value, s.prec); return m + s.r.randint(-40, 40), e   # one of the values of the format that stand next to value
    def nearest(s, value): return rounded(value, s.prec)
    def within(s, lo, hi): return rounded(D(lo) + D(s.r.getrandbits(80)) / D(2) ** 80 * (D(hi) - D(lo)), s.prec)
def branches(prec, r):
    d = Draw(r, prec); lo, hi = FORMAT[prec]; big = {24: 80, 53: 700, 64: 11000}[prec]; every = prec + 6; two = D(2)
    top, bottom = two.ln() * (hi + 1), two.ln() * lo; least = two.ln() * (lo - prec); some = lambda k: r.randrange(1 << k, 2 << k)
    one = {"exp": {"next to 0": lambda: d.full(lo, -prec), "next to the ends of the range": lambda: d.next_to(r.choice([top, bottom, least])), "beside the ends of the range": lambda: d.beside(r.choice([top, bottom, least]), 8, prec - 4), "results below the normal range": lambda: d.within(least, bottom), "next to the end of the fast path": lambda: d.next_to(r.choice([D(709), D(-708)]) if prec == 64 else top), "tiny": lambda: d.full(-prec - 4, -6), "up to 1": lambda: d.full(-6, -1), "ordinary": lambda: d.within(-30, 30), "large": lambda: d.within(-big, big), "beside a breakpoint": lambda: d.beside(r.choice([-1, 1]) * D(r.randint(1, 4000) * 2 + 1) * two.ln() / 128, 8, 40)},
           "ln": {"next to 1": lambda: d.next_to(D(1)), "below the normal range": lambda: (r.getrandbits(r.randint(1, prec - 1)) | 1, lo - prec + 1), "next to the ends of the range": lambda: d.next_to(r.choice([two ** lo, two ** (hi + 1) * (1 - two ** -(prec - 7))])), "next to the ends of the fast path": lambda: d.next_to(r.choice([D("0.75"), D("1.5")] + ([two ** -1023, two ** 1024] if prec == 64 else []))), "beside 1": lambda: d.beside(D(1), 2, prec - 2), "beside 3/4 and 3/2": lambda: d.beside(r.choice([D("0.75"), D("1.5")]), 4, 40), "ordinary": lambda: d.full(-10, 10, False), "every exponent": lambda: d.full(lo, hi - 1, False), "beside a breakpoint": lambda: d.beside((1 + D(2 * r.randint(0, 63) + 1) / 128) * two ** r.randint(-3, 3), 7, 40)},
           "sin": {"next to 0": lambda: d.full(lo, -prec), "the nearest to a multiple of pi / 2": lambda: d.nearest(D(some(r.randint(0, 19))) * PI / 2), "the nearest to an odd multiple of pi / 4": lambda: d.nearest(D(some(r.randint(0, 20)) | 1) * PI / 4),
               "the nearest to a multiple beyond the fast path": lambda: d.nearest(D(some(r.randint(20, 60))) * PI / 2), "next to the end of the fast path": lambda: d.next_to(two ** 20 * PI / 2), "tiny": lambda: d.full(-prec, -8), "up to 1": lambda: d.full(-8, -1), "ordinary": lambda: d.within(-100, 100), "large": lambda: d.full(7, 19), "beside a multiple of pi / 2": lambda: d.beside(D(r.randint(1, 60)) * PI / 2, 4, prec), "beside a large multiple of pi / 2": lambda: d.beside(D(r.randint(1 << 12, (1 << 20) - 2)) * PI / 2, prec - 12, prec + 3), "beyond the fast path": lambda: d.full(21, min(hi - 1, 1099))},
           "arcsin": {"next to 0": lambda: d.full(lo, -prec), "next to 1 and -1": lambda: d.next_to(D(r.choice([-1, 1]))), "next to 1/2 and -1/2": lambda: d.next_to(D(r.choice([-1, 1])) / 2), "tiny": lambda: d.full(-prec, -8), "up to 1/2": lambda: d.full(-8, -2), "above 1/2": lambda: d.full(-1, -1), "beside 1/2": lambda: d.beside(D("0.5"), 4, 40), "beside 1": lambda: d.beside(D(1), 3, prec - 1)},
           "arctan": {"next to 0": lambda: d.full(lo, -prec), "next to 1 and the breakpoints": lambda: d.next_to(D(r.choice([1, 1, 3, 5, 7, 9, 11, 13, 15])) / 16 * r.choice([1, 16]) if r.random() < 0.5 else D(1)), "next to the ends of the range": lambda: d.next_to(r.choice([two ** (hi + 1) * (1 - two ** -(prec - 7)), two ** 60 if prec > 24 else two ** 26])), "tiny": lambda: d.full(-prec, -8), "up to 1": lambda: d.full(-8, -1), "beside 1": lambda: d.beside(D(1), 3, prec - 2), "above 1": lambda: d.full(0, 20), "large": lambda: d.full(20, min(hi - 1, 1000)), "beside a breakpoint": lambda: d.beside(D(2 * r.randint(0, 7) + 1) / 16, 5, 40)}}
    edge = {24: -27, 53: -27, 64: -34}[prec]   # sin, tan, arcsin and arctan of less than 2^-27 (long: 2^-33) are x itself, with nothing for a rounding test to say: what lies just below that, by its results
    if prec == 64: one["ln"]["far from 1"] = lambda: d.full(*r.choice([(-1023, -880), (880, 1024)]), False); one["arctan"]["pi / 2 less little"] = lambda: d.full(*r.choice([(30, 80), (480, 540), (980, 1030)]))
    for f in ("sin", "arcsin", "arctan"): one[f]["where x itself is taken"] = lambda: d.full(edge, edge + 1)
    one["log"] = one["ln"]; one["cos"] = one["tan"] = one["sin"]; one["arccos"] = one["arcsin"]
    def powered(x):   # an exponent for which y ln x, which multiplies the logarithm's error, is near the end of the range
        l = value(*x).ln(); return x, (rounded(r.choice([-1, 1]) * D(big) * D(r.randint(700, 1000)) / 1000 / l, prec) if l else None)
    def ended(x):
        l = value(*x).ln(); return x, (d.nearest(r.choice([top, bottom, least]) * (1 + D(r.randint(-9, 9)) * two ** -r.randint(10, prec - 4)) / l) if l else None)
    pair = {"ARG": {"next to the axes": lambda: r.choice([lambda: (d.full(lo // 2 - 8, lo // 2 + 8), d.full(-3, 3)), lambda: (d.full(-3, 3), d.full(lo // 2 - 8, lo // 2 + 8))])(), "next to a diagonal": lambda: (lambda m, e: ((r.choice([-1, 1]) * m, e), (r.choice([-1, 1]) * (m + r.randint(1, 40)), e)))(*d.full(-6, 6, False)), "results below the normal range": lambda: (d.full(lo // 2 - prec // 2, lo // 2), d.full(hi // 2 - 4, hi // 2)), "ordinary": lambda: (d.full(-6, 6), d.full(-6, 6)), "a small quotient": lambda: (d.full(-60, -20), d.full(-3, 3)), "a large quotient": lambda: (d.full(20, 60), d.full(-3, 3)), "beside a diagonal": lambda: (d.beside(D(1), 4, 40), d.beside(D(r.choice([-1, 1])), 4, 40)), "every exponent": lambda: (d.full(lo // 2, hi // 2), d.full(lo // 2, hi // 2))},
            "**": {"a base next to 1": lambda: (d.next_to(D(1)), d.full(0, prec)), "results next to 1": lambda: (d.full(-3, 3, False), d.full(-prec - 3, -prec + 6)), "beside the ends of the range": lambda: ended(d.full(-20, 20, False)), "ordinary": lambda: (d.full(-4, 4, False), d.full(-4, 3)), "large results": lambda: powered(d.full(-20, 20, False)), "a base beside 1": lambda: (d.beside(D(1), 4, prec - 2), d.full(0, prec)), "a small exponent": lambda: (d.full(-60, 60, False), d.full(-40, -5)), "every exponent": lambda: (d.full(lo, hi - 1, False), d.full(-12, 0))}}
    return one, pair
def borders(prec):   # {function: [(what, its operands)]}
    lo, hi = FORMAT[prec]; two = D(2); near = lambda v, n=3: [(m + k, e) for m, e in [rounded(D(v), prec)] for k in range(-n, n + 1)]; both = lambda xs: xs + [(-m, e) for m, e in xs]
    least = [(1, lo - prec + 1), (3, lo - prec + 1)]; most = [((1 << prec) - k, hi - prec + 1) for k in (1, 2, 3)]; itself = near(two ** (-33 if prec == 64 else -27)); unit = [rounded(1 + k * two ** -(prec if k < 0 else prec - 1), prec) for k in (-3, -2, -1, 1, 2, 3)]
    over, under = {24: ("88.8", "-104.0"), 53: ("709.8", "-745.2"), 64: ("11356.6", "-11399.6")}[prec]; run = lambda v, n: [(m + k, e) for m, e in [rounded(D(v), prec)] for k in range(0, n)]
    out = {"exp": [("beyond the range", near(over) + near(under) + most + [(-m, e) for m, e in most]), ("the ends of the range", near(two.ln() * (hi + 1)) + near(two.ln() * (lo - prec)) + near(two.ln() * lo)),
                   ("1 itself", both(near(two ** -prec) + near(two ** -(prec + 1)) + run(two ** -(prec + 1), 40) + near(two ** -(prec - 1)) + least))],
           "ln": [("next to 1", unit), ("the ends of the range", least + near(two ** lo) + most), ("the ends of the fast path", near("0.75") + near("1.5") + (near(two ** -1022) + near(two ** 1024) + near(two ** 996) + near(two ** 900) + near(two ** -900) + near(two ** -960) + near(D("1.1") * two ** -1023) + near(D("1.3") * two ** -1030) if prec == 64 else []))],
           "sin": [("x itself", both(itself + least)), ("the end of the fast path", both(near(two ** 20 * PI / 2) + [q for k in ((1 << 20) + 1, (1 << 20) + 3, (1 << 21) - 1) for q in near(k * PI / 2, 1)])), ("a reduced argument too small", both([q for k in (1, 2, 3, 355, 710, 1 << 19) for d in (two ** -36, -(two ** -36)) for q in near(k * PI / 2 + d, 1)])), ("far out", both(near(two ** 1000)) if prec == 64 else both(most))],
           "arcsin": [("x itself", both(itself + least)), ("1", both([(1, 0)] + [q for q in unit if value(*q) < 1])), ("1/2", both(near("0.5")))],
           "arctan": [("x itself", both(itself + least)), ("1", both(near(1))), ("pi / 2 less 1 / x", both(near(two ** 60) + near(two ** 64) + near(two ** 26) + most + (near(two ** 512) + near(D("1e300")) if prec > 24 else []))),
                      ("the ends of the table's rows", both([q for k in range(1, 16, 2) for q in near(D(k) / 16, 1) + near(16 / D(k), 1)]))]}
    out["log"] = out["ln"]; out["tan"] = out["sin"]; root = near((two ** -prec).sqrt())
    out["cos"] = out["sin"] + [("1 itself", both(root + run((two ** -prec).sqrt(), 40) + near((two ** -(prec - 1)).sqrt())))]
    out["arccos"] = [(n, [q for q in xs if q != (1, 0)]) for n, xs in out["arcsin"]] + [("next to 0", both(near(two ** -prec) + near(two ** -(prec + 1))))]
    edge = near(two ** 62) + near(two ** 63) + near(two ** 64) + [rounded(D(k) / 100 * two ** 62, prec) for k in range(101, 146, 4)] + most; whole = {24: 23, 53: 52, 64: 63}[prec]; minus = lambda xs: [(-m, e) for m, e in xs]
    out["**"] = [("an exponent next to where the signs decide", [(x, y) for x in unit[2:4] + minus(unit[2:4]) for y in both(edge)]), ("the base -1", [((-1, 0), y) for y in both(near(two ** (whole - 1), 4) + near(two ** whole, 4) + near(two ** (whole + 1), 4) + near(two ** (whole + 2), 4) + edge + [(1, 0), (2, 0), (3, 0)])]),
                 ("the sign of a negative base", [((-3, -1), y) for y in both([(1, 0), (2, 0), (3, 0), (7, 0), (10, 0)])] + [((-m, e), y) for m, e in unit[2:4] for y in both(near(two ** whole, 4) + near(two ** (whole + 1), 4))])]
    axes = [(1, 0), (3, -1)]; out["ARG"] = [("the axes and the diagonals", [((a * m, e), (b * n, f)) for m, e in axes + least + most[:1] for n, f in axes + least + most[:1] for a in (1, -1) for b in (1, -1)]), ("next to a diagonal", [(x, y) for x in both(near(1, 1)) for y in both(near(1, 1))])]
    return {f: [("the border: " + n, [x if f in ("ARG", "**") else (x,) for x in xs if x is not None]) for n, xs in l] for f, l in out.items()}
# ---- the rounding tests ----
def pairs(prec, r, n):   # [(what, hi, lo)]: made around places v of the format, v (1 + d) for d around 0 and around the bound, either way
    out = []; lo, hi = FORMAT[prec] if prec < 64 else (-960, 1023); beta = {0: F(1, 1 << 96), 1: F(1, 1 << 86)}
    def pair(what, v):
        try: h = float(v)   # (rounded to even, exactly)
        except OverflowError: return
        l = float(v - F(h)) if math.isfinite(h) else 0.0; out.append((what, h, l))
    def around(what, v, b):
        for d in (0, F(1, 1 << 104), b / 2, b * 9 / 10, b * 11 / 10, 2 * b, 5 * b, F(1, 1 << 80), F(1, 1 << 70)):
            for s in (1, -1): pair(what, v * (1 + s * d))
    two = lambda k: F(2) ** k
    for i in range(n):
        for loose in ((0, 1) if prec < 64 else (0,)):
            b = beta[loose]; k = len(out); e = r.choice([r.randint(lo + prec + 2 if prec < 64 else lo + 2, hi - 1), r.randint(-3, 3), lo + r.randint(0, 2), hi - r.randint(0, 1)]); m = r.getrandbits(prec - 1) | 1 << prec - 1; u = two(e - prec + 1); s = r.choice([1, -1])
            around("a middle", s * (2 * m + 1) * u / 2, b); around("a value of the format", s * m * u, b)
            p = two(e); around("above a power of two, the middle", s * (p + u / 2), b); around("below a power of two, the middle", s * (p - u / 4), b); around("a power of two", s * p, b); around("a quarter above a power of two", s * (p + u / 4), b); around("three eighths below a power of two", s * (p - u * 3 / 8), b)
            around("the largest and what rounds beyond it", s * (two(hi + 1) - two(hi - prec)), b); around("the least normal", s * two(lo), b)
            out[k:] = [(w, h, l, loose) for w, h, l in out[k:]]
    return out
def decision(prec, h, l, loose, yes, got):   # what is wrong with one decision, or nothing: got the value decided
    v = F(h) + F(l); beta = F(1, 1 << (86 if loose else 96)); lo, hi = FORMAT[prec] if prec < 64 else (-960, 1023)
    def near(x):   # x rounded to even in the format without an end below, as an integral multiple of its unit
        a = abs(x); e = a.numerator.bit_length() - a.denominator.bit_length(); e -= a < F(2) ** e; u = F(2) ** (e - prec + 1); q = a / u; m = q.numerator // q.denominator; d = q - m; m += d > F(1, 2) or d == F(1, 2) and m & 1; return (1 if x > 0 else -1) * m * u, e
    one = lambda w: near(v * (1 - w * beta))[0] == near(v * (1 + w * beta))[0]   # no middle within w bounds
    if yes:
        if F(got) != near(v)[0]: return "decided as %s, and the pair rounds to %s" % (float(got).hex() if prec < 64 else float(F(got)).hex(), float(near(v)[0]).hex())
        return None if one(1) else "decided, and a middle lies within the bound"
    at, e = near(v); least = {24: lo, 53: lo, 64: lo}[prec]
    if abs(at) >= F(2) ** (hi + 1) or e <= least or abs(at) <= F(2) ** least or not math.isfinite(h): return None   # (the ends, which the slow path has)
    if prec == 53 and e < lo + 60: return None   # (a low word below the normal range has its own allowance)
    if prec == 24 and (F(h) / F(2) ** (e - prec)).denominator == 1 and int(F(h) / F(2) ** (e - prec)) & 1: return None   # (decided_32 rounds the high word first: one that is a middle itself is the slow path's, whatever the low word says)
    return "not decided, and no middle lies near" if one(max(4, F(1, 1 << 74) / beta if prec == 24 else 0)) else None   # (four times the bound; decided_32 adds in binary64 what lies beside half a unit: to 2^-77 of the value, on the safe side)
CODES = "exp ln log sin cos tan arcsin arccos arctan ARG **".split()
# ---- the modules that tell, and the program ----
def told(text, path, edits):
    for old, new in edits:
        text, n = re.subn(old, new, text)
        if n != 1: raise SystemExit("mathbound-check: %s: %d places for %s" % (path, n, old))
    return text
def modules(where, tree):
    m = open(tree + "/rt/core/realmath.a68").read(); by = "PROC decided_by = " in m
    m = told(m, "realmath.a68", [(r"(?m)^  BOOL slow_always := FALSE;", "  PUB INT seen := 0; PUB Dd seen_v := (zero, zero); PUB TREAL seen_bound := zero; PUB Fx seen_fx := fx_of_int (0);\n  BOOL slow_always := FALSE;"),
        (r"(?m)^  PROC %s = \((.*?)\) BOOL: (NOT slow_always AND .*);$" % ("decided_by" if by else "decided"), r"  PROC %s = (\1) BOOL: BEGIN seen +:= 1; seen_v := v; seen_bound := %s; \2 END;" % (("decided_by", "bound + least_low / ABS hi OF v") if by else ("decided", "fast_bound"))),
        (r"(?m)^  PROC rounded = \((.*?)\) TREAL: (round_fx .*);$", r"  PROC rounded = (\1) TREAL: BEGIN seen_fx := v; \2 END;")] + ([(r"(?m)^  PROC decided_64 = ", "  PUB PROC decided_64 = "), (r"(?m)^  PROC decided_32 = ", "  PUB PROC decided_32 = ")]))
    l = told(open(tree + "/rt/core/realmathl.a68").read(), "realmathl.a68", [(r"(?m)^  PROC decided_80 = \((.*?)\) BOOL:\n    BEGIN ", r"  PUB BOOL forced := FALSE;\n  PUB PROC decided_80 = (\1) BOOL:\n    BEGIN seen +:= 1; seen_v := v; seen_bound := fast_bound; "),
        (r"IF c = lzero OR c /= c OR ABS c > lhuge THEN FALSE", "IF forced OR c = lzero OR c /= c OR ABS c > lhuge THEN FALSE"), (r"(?m)^  PROC rounded = \((.*?)\) LONG REAL: (round_fx_80 .*);$", r"  PROC rounded = (\1) LONG REAL: BEGIN seen_fx := v; \2 END;")])
    open(where + "/realmath.a68", "w").write(m); open(where + "/realmathl.a68", "w").write(l)
PROGRAM = """ACCESS BIGNUM, REALMATH, REALMATHL
BEGIN PR check none PR   { reads lists of operands (the function, the format, whether the slow path is forced, how many) and tells of each what the rounding test was given }
  PROC (REF REAL, REF INT, INT) VOID to_real = NEST C "memcpy"; PROC (REF INT, REF REAL, INT) VOID of_real = NEST C "memcpy";
  PROC (REF LONG REAL, REF INT, INT) VOID to_long = NEST C "memcpy"; PROC (REF INT, REF LONG REAL, INT) VOID of_long = NEST C "memcpy";
  [1 : 4] INT head;
  WHILE read (head); head[1] > 0 DO
    INT f = head[1], p = head[2], n = head[4]; BOOL long = p = 64; [1 : 4 * n] INT xs; read (xs); realmath_force_slow (head[3] = 1 AND f < 12); forced := head[3] = 1 AND f < 12;
    [1 : 9] INT out;
    FOR i TO n DO
      INT at = 4 * (i - 1); INT st := 0; FOR q TO 9 DO out[q] := 0 OD; seen := 0; seen_v := (0.0, 0.0); seen_fx := fx_of_int (0);
      IF f = 12 THEN   { a pair of words to a rounding test }
        REAL h := 0.0, l := 0.0, z := 0.0; LONG REAL w := LONG 0.0; to_real (h, xs[at + 1], 8); to_real (l, xs[at + 3], 8); REAL b = (head[3] = 1 | power_bound | fast_bound);
        out[3] := ABS CASE p OVER 20 IN decided_32 ((h, l), b, z), decided_64 ((h, l), b, z), decided_80 ((h, l), w) ESAC;
        IF long THEN of_long (out[1], w, 10) ELSE of_real (out[1], z, 8) FI
      ELIF long THEN
        LONG REAL x := LONG 0.0, y := LONG 0.0; to_long (x, xs[at + 1], 10); to_long (y, xs[at + 3], 10);
        LONG REAL z := CASE f IN lexp (x, st), lln (x, st), llog (x, st), lsin (x, st), lcos (x, st), ltan (x, st), larcsin (x, st), larccos (x, st), larctan (x, st), larctan2 (x, y, st), lpow (x, y, st) ESAC; of_long (out[1], z, 10)
      ELSE
        REAL x := 0.0, y := 0.0; to_real (x, xs[at + 1], 8); to_real (y, xs[at + 3], 8);
        REAL z := IF p = 53 THEN CASE f IN exp_64 (x, st), ln_64 (x, st), log_64 (x, st), sin_64 (x, st), cos_64 (x, st), tan_64 (x, st), arcsin_64 (x, st), arccos_64 (x, st), arctan_64 (x, st), arctan2_64 (x, y, st), pow_64 (x, y, st) ESAC
                  ELSE CASE f IN exp_32 (x, st), ln_32 (x, st), log_32 (x, st), sin_32 (x, st), cos_32 (x, st), tan_32 (x, st), arcsin_32 (x, st), arccos_32 (x, st), arctan_32 (x, st), arctan2_32 (x, y, st), pow_32 (x, y, st) ESAC FI; of_real (out[1], z, 8)
      FI;
      IF f < 12 THEN out[3] := st FI; out[4] := seen; REAL h := hi OF seen_v, l := lo OF seen_v, b := seen_bound; of_real (out[5], h, 8); of_real (out[6], l, 8); of_real (out[7], b, 8);
      Big m = mant OF seen_fx; out[8] := (neg OF seen_fx | 1 | 0); out[9] := exp OF seen_fx;
      FOR q TO 9 DO print ((whole (out[q], 0), " ")) OD; FOR q TO n OF m DO print ((whole ((limb OF m)[q], 0), " ")) OD; print (newline)
    OD
  OD
END
"""
def word(q): return struct.unpack("<d", struct.pack("<q", q))[0]
def words(m, e, prec):   # an operand as the program takes it: binary64, or the x87 format in two words
    if prec < 64: return [struct.unpack("<q", struct.pack("<d", math.ldexp(m, e)))[0], 0]
    a = abs(m); x = e + a.bit_length() - 1 + 16383; a, x = (a << 64 - a.bit_length(), x) if x > 0 else (a << e + 16445, 0); return [a - (1 << 64) if a >> 63 else a, x | (m < 0) << 15]
def value(m, e): return D(m << e) if e >= 0 else D(m) * D(2) ** e   # (exactly where the reduction of a large argument needs it)
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--engine", required=True); ap.add_argument("--count", type=int, default=120); ap.add_argument("--slow", type=int, default=6); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--table", action="store_true"); ap.add_argument("--functions", default="")
    ap.add_argument("--formats", default="24,53,64"); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--tree", default=TREE); a = ap.parse_args(); r = random.Random(a.seed); lists = []; only = a.functions.split(",") if a.functions else CODES
    for prec in map(int, a.formats.split(",")):
        one, pair = branches(prec, r)
        for f in CODES:
            if f not in only: continue
            for name, make in (one.get(f) or pair[f]).items():
                for slow, n in ((0, a.count), (1, a.slow)):
                    ops = []
                    while len(ops) < n:
                        x = make(); x = x if f in pair else (x,)
                        if any(q is None or isinstance(q, str) or q[0] == 0 or abs(q[0]).bit_length() + q[1] > FORMAT[prec][1] + 1 for q in x) or (f in ("ln", "log") and x[0][0] < 0) or (f == "**" and x[0][0] < 0): continue
                        if (f in ("arcsin", "arccos") and abs(value(*x[0])) >= 1) or (f in ("ln", "log") and value(*x[0]) == 1): continue
                        if f == "**" and (value(*x[0]) == 1 or abs(value(*x[1]) * value(*x[0]).ln()) > {24: 120, 53: 760, 64: 11500}[prec]): continue
                        ops.append(x)
                    lists.append((prec, f, name, slow, ops))
        edges = borders(prec)
        for f in CODES:
            if f in only: lists += [(prec, f, name, 0, ops) for name, ops in edges[f]]
    tests_of = [] if a.functions else [(prec, pairs(prec, r, max(2, a.count // 25))) for prec in map(int, a.formats.split(","))]
    raw = lambda x: struct.unpack("<q", struct.pack("<d", x))[0]; groups = [(prec, loose, [q for q in ps if q[3] == loose]) for prec, ps in tests_of for loose in (0, 1)]
    decide = "".join("12 %d %d %d\n" % (prec, loose, len(ps)) + "".join("%d 0 %d 0\n" % (raw(h), raw(l)) for _, h, l, _ in ps) for prec, loose, ps in groups if ps)
    data = decide + "".join("%d %d %d %d\n" % (CODES.index(f) + 1, prec, slow, len(ops)) + "".join("%d %d %d %d\n" % tuple(words(*x[0], prec) + (words(*x[1], prec) if len(x) > 1 else [0, 0])) for x in ops) for prec, f, name, slow, ops in lists) + "0 0 0 0\n"
    with tempfile.TemporaryDirectory(prefix="mathbound-check.") as d:
        modules(d, a.tree); open(d + "/p.a68", "w").write(PROGRAM); std = "--standard %s/rt/prelude/standard.a68 --standard %s/rt/prelude/ga68compat.a68" % (a.tree, a.tree)
        got = run_limited(a.engine.split() + std.split() + ["--prelude", a.tree + "/src/sysio/platform_pa68.a68", "--prelude", a.tree + "/rt/core/bignum.a68", "--prelude", d + "/realmath.a68", "--prelude", d + "/realmathl.a68", d + "/p.a68"], 1200, input=data)
    out = got.stdout.split("\n")[:-1]; asked = sum(len(ps) for *_, ps in groups); want = asked + sum(len(ops) for *_, ops in lists)
    if got.returncode or len(out) != want: print("MATHBOUND FAIL the program: status %s, %d lines of %d: %s" % (got.returncode, len(out), want, got.stderr[:900])); return 1
    from concurrent.futures import ProcessPoolExecutor
    bad = at = 0
    for prec, loose, ps in groups:
        if not ps: continue
        wrong = {}; yes = 0
        for (what, h, l, _), line in zip(ps, out[at:at + len(ps)]):
            w = list(map(int, line.split())); yes += w[2]; m = w[0] & (1 << 64) - 1
            got = F(0) if not w[2] else F(word(w[0])) if prec < 64 else F(-m if w[1] >> 15 & 1 else m) * F(2) ** ((w[1] & 0x7fff) - 16446); say = decision(prec, h, l, loose, w[2], got)
            if say: wrong.setdefault(what, []).append("%s and %s: %s" % (h.hex(), l.hex(), say))
        at += len(ps); size = {24: "SHORT REAL", 53: "REAL", 64: "LONG REAL"}[prec]
        for what, l in wrong.items(): bad += 1; print("MATHBOUND FAIL the rounding test of a %s, %s: %d pairs of words judged wrongly: %s" % (size, what, len(l), l[0]))
        if a.table: print("%-10s the rounding test%s: %d pairs of words, %d decided" % (size, ", a power's bound" if loose else "", len(ps), yes))
    parts = []
    for l in lists: n = len(l[4]); parts.append((l, out[at:at + n])); at += n
    with ProcessPoolExecutor(a.jobs) as pool: rows = list(pool.map(judged, parts))
    tests = 0
    for (prec, f, name, slow, ops), (worst, bound, at, wrong, first, passed) in zip(lists, rows):
        far = worst > bound; tests += len(ops); size = {24: "SHORT REAL", 53: "REAL", 64: "LONG REAL"}[prec]
        if a.table and worst > -9000: print("%-10s %-7s %-28s %s 2^%.1f, asked 2^%.0f; %d of %d operands decided apart" % (size, f, name, "slow" if slow else "fast", worst, bound, passed, len(ops)))
        if far: bad += 1; print("MATHBOUND FAIL %s %s, %s: the %s path is within 2^%.1f of the true value, not 2^%.0f: %s" % (size, f, name, "slow" if slow else "fast", worst, bound, at))
        if wrong: bad += 1; print("MATHBOUND FAIL %s %s, %s: %d of %d results are not the true value rounded: %s" % (size, f, name, wrong, len(ops), first))
    print("mathbound: %d applications, %d branches, %d pairs of words to the rounding tests, %d against their claims" % (tests, len(lists), asked, bad)); return bad != 0
def judged(part):
    (prec, f, name, slow, ops), out = part; worst = -9999.0; claim = bound = SLOW if slow else -96.0; where = first = ""; wrong = passed = 0
    for i, x in enumerate(ops):
        w = list(map(int, out[i].split())); xs = [value(*p) for p in x]; true = TRUE[f](*xs); shown = " and ".join("%d * 2^%d" % p for p in x)
        if prec == 64: m = w[0] & (1 << 64) - 1; res = value(-m if w[1] >> 15 & 1 else m, max(w[1] & 0x7fff, 1) - 16446) if m else D(0)
        else: res = D(word(w[0]))
        right = rounded(true, prec, f == "**") if true is not None else "none"
        want = ([0, 0], 2) if right == "none" else ([0, 0], 4) if right == "zero" else ([0, 0], 1) if right == "large" else (words(*right, prec), 0)
        if want[1] != w[2] or want[1] == 0 and w[:2] != want[0]: wrong += 1; first = first or "%s: %s with status %d, %s wanted" % (shown, res.normalize(decimal.Context(prec=22)), w[2], right if isinstance(right, str) else value(*right).normalize(decimal.Context(prec=22)))
        if slow: have = any(w[9:]); n = sum(l << 15 * q for q, l in enumerate(w[9:])); v = value(n, w[8]) * (-1 if w[7] else 1) if have and n.bit_length() > 68 else None   # (a short one is made for one rounding: fx_quotient, fx_power)
        else: have = w[3] > 0; v = D(word(w[4])) + D(word(w[5])) if have else None; claim = math.log2(word(w[6])) if have else claim
        if v is None or true is None or not v.is_finite() or (not slow and abs(v) < LEAST[prec]): passed += 1; continue   # (the test itself hands these to the slow path)
        e = abs((abs(v) - abs(true)) / true); e = math.log2(float(e)) if e > D("1e-300") else -996.0
        if where == "" or e - claim > worst - bound: worst, bound, where = e, claim, shown   # (the nearest to its claim, or the farthest beyond it)
    return worst, bound, where, wrong, first, passed
if __name__ == "__main__": sys.exit(main())
