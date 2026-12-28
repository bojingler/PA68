#!/usr/bin/env python3
"""middles-check.py --engine "NAME=ENGINE [SWITCHES]" ... [--formats 24,53,64] [--count N] [--seed S] [--again N] [--seconds N]: powers of two reals
and arctangents of quotients (ARG) that lie in the middle between two neighbouring values of the result's format, or so near to one that no
approximation tells the side, beside their neighbours, and the arguments for which a function of a SHORT REAL rounded to
binary64 and then to binary32 is not the one rounded once.

No engine and no library is the judge: a power is worked out in integers and rounded to even, an arctangent of a quotient
below 2^-200 is the quotient less a trifle, and the functions' results were found by MPFR over every argument of the format.

--seconds bounds the processor time of each engine, whose program computes the short exact powers --again times more: each one that
an approximation decided would cost it a millisecond."""
import argparse, math, os, random, resource, struct, sys, tempfile
from limited import run_limited

FORMATS = {24: ("SHORT ", -126, 127), 53: ("", -1022, 1023), 64: ("LONG ", -16382, 16383)}
# a function, its argument and its value rounded once, as the bits of binary32: every argument of the format was tried (there is no short log)
ONCE = [
    ("ln", 0x41178feb, 0x400fe5e7),
    ("ln", 0x65d890d3, 0x4254d1f9),
    ("ln", 0x4c5d65a5, 0x418f034b),
    ("ln", 0x6f31a8ec, 0x42845a89),
    ("ln", 0x3c413d3a, 0xc08e158f),
    ("sin", 0x46199998, 0xbeb1fa5d),
    ("sin", 0xc6199998, 0x3eb1fa5d),
    ("cos", 0xe115cb11, 0x3f78142f),
    ("cos", 0x6115cb11, 0x3f78142f),
    ("cos", 0x5f18b878, 0x3f7f14bb),
    ("cos", 0xdf18b878, 0x3f7f14bb),
    ("arccos", 0x328885a3, 0x3fc90fdb),
    ("arccos", 0x39826222, 0x3fc907b5),
    ("arctan", 0xbd8d6b23, 0xbd8d31c3),
    ("arctan", 0x3d8d6b23, 0x3d8d31c3)]

def rounded(num, den, prec, below=False):
    """num / den > 0, or (below) what is less by a trifle, rounded to even: (m, e), the value m 2^e; None beyond the format"""
    if below: num, den = (num << 400) - 1, den << 400
    lo, hi = FORMATS[prec][1:]; lead = num.bit_length() - den.bit_length()
    if (num << max(-lead, 0)) < (den << max(lead, 0)): lead -= 1
    e = max(lead, lo) - prec + 1; n, d = (num << -e, den) if e < 0 else (num, den << e)
    q, r = divmod(n, d); q += 2 * r > d or (2 * r == d and q & 1)
    return None if q and e + q.bit_length() - 1 > hi else (q, e)

def bits(m, e, prec, neg=False):
    """the bits of m 2^e, a value of the format, as the words that hold them"""
    lo, hi = FORMATS[prec][1:]
    if m:
        while m.bit_length() < prec and e > lo - prec + 1: m <<= 1; e -= 1
        while m.bit_length() > prec or e < lo - prec + 1: assert not m & 1; m >>= 1; e += 1
    exponent = e + prec - 1 + hi if m.bit_length() == prec else 0
    if prec == 64: return [m - (1 << 64) if m >> 63 else m, exponent | neg << 15]
    word = (exponent << (prec - 1)) + (m & ((1 << (prec - 1)) - 1)) | neg << (31 if prec == 24 else 63)
    width = 32 if prec == 24 else 64
    return [word - (1 << width) if word >> (width - 1) else word]

def power(m, e, k, j):
    """(m 2^e) ^ (k / 2^j), whose root ends"""
    for _ in range(j): m = math.isqrt(m); assert not e & 1; e >>= 1
    num, den = (m ** k, 1) if k >= 0 else (1, m ** -k); f = e * k
    return (num << f, den) if f >= 0 else (num, den << -f)

def powers(prec, count, rnd):
    """(x, y, wanted) with x and y as (m, e, negative), and how many of the first of them are short exact powers"""
    lo, hi = FORMATS[prec][1:]; out = []
    def add(m, e, k, j, neg=False):
        if m.bit_length() > prec or not lo - prec + 1 <= e <= hi - m.bit_length() or abs(k).bit_length() > prec: return False
        v = rounded(*power(m, e, k, j), prec)
        if v is None: return False
        out.append(((m, e, neg), (abs(k), -j, k < 0), bits(v[0], v[1], prec, neg and not j and k & 1 == 1))); return True
    def shift(k, j): q = rnd.choice([0, 1, -1, rnd.randrange(lo // (2 * abs(k)), hi // (2 * abs(k)))]); return q << j
    while len(out) < count:   # an odd s with s^k of one bit more than the format has: the middle; its neighbours; roots of every depth
        k = rnd.choice([2, 2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 21, 34, 41]); top = 1 << (prec + 1)
        s = rnd.randrange(int((top >> 1) ** (1 / k)), int(top ** (1 / k)) + 2) | 1
        if s < 3 or (s ** k).bit_length() != prec + 1: continue
        j = rnd.choice([0, 0, 1, 2, 3, 4, 5]) if k & 1 else 0
        while (s ** (1 << j)).bit_length() > prec: j -= 1
        m, e = s ** (1 << j), shift(k, j)
        if add(m, e, k, j, not j and rnd.random() < 0.3) and not j: add(s + 2, e, k, 0); add(s, e, -k, 0)
    least = lo - prec + 1
    for k in (1, 2, 3, 5, 9, 10):   # below the normal range: a power in the middle between two multiples of the least value, or of one half of it
        for s in (3, 5, 7, 9, 1):
            if (least - 1) % k == 0: add(s, (least - 1) // k, k, 0); add(s, (least - 2) // k + 1, k, 0)
    for n in (least, least - 1, least - 2): add(1, 1, n, 0); add(1, -1, -n, 0); add(1, 2, n, 1) if n & 1 else None
    short = len(out)
    for n in range(-lo * 3 // 10 - 2, (prec - lo) * 3 // 10 + 3, max(1, prec // 9)): add(10, 0, -n, 0)      # 10 ^ -n
    for m in (5, 7, 11, 1000003): k = min(-lo // 10, 4000 // m.bit_length()); add(m, (lo - 9) // k - m.bit_length(), k, 0); add(m, (-lo + 5) // k - m.bit_length() + 1, -k, 0)
    # powers that do not end, for which the exact way must say no: x ^ (k / 2) of an odd power of 2, and of a number beside a square, in the normal range and below it
    for n in range(count // 3):
        s = rnd.randrange(3, 1 << (prec // 2 - 1)) | 1; m = rnd.choice([s * s, s * s + 8, s * s + 16, 1, rnd.getrandbits(prec - 1) | 1]); k = rnd.choice([1, 1, 3, 5, -1, -3])
        e = rnd.randrange(-40, 40) if n % 2 else (2 * lo - rnd.randrange(0, 2 * prec - 4)) // k - m.bit_length(); e |= m in (s * s, 1)
        if not lo - prec + 1 <= e <= hi - m.bit_length() or (m == 1 and e == 0): continue
        num, den = (m ** k, 1) if k > 0 else (1, m ** -k); f = e * k; num, den = (num << f, den) if f >= 0 else (num, den << -f)
        up = max(0, 2 * prec + 8 - num.bit_length() + den.bit_length()); square = (num << 2 * up) * den; root = math.isqrt(square)
        v = rounded(2 * root + (root * root != square), 2 * den << up, prec)
        if v: out.append(((m, e, False), (abs(k), -1, k < 0), bits(v[0], v[1], prec)))
    return out, short

def quotients(prec, count, rnd):
    """(y, x, wanted) for ARG (x I y): a quotient in the middle between two multiples of the least value, or beside one"""
    lo = FORMATS[prec][1]; least = lo - prec + 1; out = []
    while len(out) < count:
        k = rnd.choice([1, 3, 5, 7, 9, 11, 101, 4097]); f = rnd.choice([1, 2, 5, prec, -lo // 2]); d = rnd.choice([1, 1, 1, 3, 7]); u = rnd.choice([0, 0, 1])
        y = (k * d, least + rnd.choice([0, 0, 0, 4]) + u, rnd.random() < 0.3); x = (d, f + u, False)
        e = y[1] - x[1]; num, den = (y[0] << e, x[0]) if e >= 0 else (y[0], x[0] << -e); v = rounded(num, den, prec, True)
        out.append((y, x, bits(v[0], v[1], prec, y[2])))
    m, e = {24: (13176795, -22), 53: (0x1921FB54442D18, -51), 64: (0xC90FDAA22168C235, -62)}[prec]   # pi, rounded: the angle where x is below 0
    return out + [((3, least, neg), (1, f, True), bits(m, e, prec, neg)) for neg in (False, True) for f in (1, 0, -7)]

def program(formats, count, rnd, again):
    wants = []; t = ["BEGIN PR check none PR",
        '  PROC (REF SHORT REAL, REF SHORT INT, INT) VOID to_short = NEST C "memcpy"; PROC (REF SHORT INT, REF SHORT REAL, INT) VOID of_short = NEST C "memcpy";',
        '  PROC (REF REAL, REF INT, INT) VOID to_real = NEST C "memcpy"; PROC (REF INT, REF REAL, INT) VOID of_real = NEST C "memcpy";']
    if 64 in formats: t.append('  PROC (REF LONG REAL, REF INT, INT) VOID to_long = NEST C "memcpy"; PROC (REF INT, REF LONG REAL, INT) VOID of_long = NEST C "memcpy";')
    def row(vs): return "(" + ",\n      ".join(", ".join(("- %d - 1" % (-v - 1) if v == -(1 << 63) else "- %d" % -v if v < 0 else "%d" % v) for v in vs[i : i + 6]) for i in range(0, len(vs), 6)) + ")"
    names = {24: "short", 53: "real", 64: "long"}
    for prec in formats:
        p, w = FORMATS[prec][0], 2 if prec == 64 else 1
        made = "[] INT z = (b[{0}], b[{0} + 1]); [1 : 2] INT s := z; %sREAL r := %s0.0; to_long (r, s[1], 10); r" % (p, p) if w == 2 else "SHORT INT s := SHORTEN b[{0}]; SHORT REAL r := SHORT 0.0; to_short (r, s, 4); r" if prec == 24 else "INT s := b[{0}]; REAL r := 0.0; to_real (r, s, 8); r"
        told = "[1 : 2] INT s := (0, 0); LONG REAL v := r; of_long (s[1], v, 10); print ((whole (s[1], 0), \" \", whole (s[2], 0), newline))" if w == 2 else "SHORT INT s := SHORT 0; SHORT REAL v := r; of_short (s, v, 4); print ((whole (LENG s, 0), newline))" if prec == 24 else "INT s := 0; REAL v := r; of_real (s, v, 8); print ((whole (s, 0), newline))"
        for what, (cs, short), op in (("power", powers(prec, count, rnd), "a ** c"), ("quotient", (quotients(prec, count // 4, rnd), 0), "ARG (c I a)")):
            words = [x for a, c, _ in cs for v in (a, c) for x in bits(v[0], v[1], prec, v[2])]
            t.append("  BEGIN   { %sREAL, %ss }\n    [] INT b = %s;\n    PROC made = (INT i) %sREAL: BEGIN %s END; PROC tell = (%sREAL r) VOID: BEGIN %s END;" % (p, what, row(words), p, made.format("i"), p, told))
            t.append("    FOR i BY %d TO UPB b DO %sREAL a = made (i), c = made (i + %d); %stell (%s) OD\n  END;" % (2 * w, p, w, "TO (i <= %d | %d | 0) DO %sREAL again = %s; SKIP OD; " % (2 * w * short, again, p, op) if again and short else "", op))
            wants += [("%sREAL %s of %s and %s" % (p, what, a, c), " ".join(map(str, z))) for a, c, z in cs]
        if prec == 24:
            for f in dict.fromkeys(f for f, _, _ in ONCE):
                cs = [(a, z) for g, a, z in ONCE if g == f]; signed = lambda v: v - (1 << 32) if v >> 31 else v
                t.append("  BEGIN [] INT b = %s; FOR i TO UPB b DO SHORT INT s := SHORTEN b[i]; SHORT REAL r := SHORT 0.0; to_short (r, s, 4); r := short_%s (r); of_short (s, r, 4); print ((whole (LENG s, 0), newline)) OD END;" % (row([signed(a) for a, _ in cs]) if len(cs) > 1 else "[] INT (%s)" % row([signed(cs[0][0])])[1:-1], f))
                wants += [("%s (%08x) of a SHORT REAL" % (f, a), str(signed(z))) for a, z in cs]
    return "\n".join(t) + "\n  SKIP\nEND\n", wants

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--engine", action="append", required=True); ap.add_argument("--formats", default="24,53,64"); ap.add_argument("--count", type=int, default=120)
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--seconds", type=float, default=0); ap.add_argument("--again", type=int, default=0); ap.add_argument("--keep"); a = ap.parse_args()
    text, wants = program([int(f) for f in a.formats.split(",")], a.count, random.Random(a.seed), a.again); bad = 0
    with tempfile.TemporaryDirectory(prefix="middles-check.") as d:
        path = os.path.join(a.keep or d, "middles.a68"); open(path, "w").write(text)
        for spec in a.engine:
            name, _, engine = spec.partition("="); spent = resource.getrusage(resource.RUSAGE_CHILDREN)
            r = run_limited(engine.split() + [path], 600); now = resource.getrusage(resource.RUSAGE_CHILDREN); took = now.ru_utime + now.ru_stime - spent.ru_utime - spent.ru_stime
            got = r.stdout.split("\n")[:-1]
            if r.returncode or len(got) != len(wants): print("MIDDLES FAIL %s: status %d, %d lines of %d: %s" % (name, r.returncode, len(got), len(wants), (r.stderr or r.stdout)[:600])); bad += 1; continue
            wrong = [(w, g, z) for g, (w, z) in zip(got, wants) if g != z]; bad += len(wrong)
            for w, g, z in wrong[:6]: print("MIDDLES FAIL %s: %s: %s, %s wanted" % (name, w, g, z))
            if a.seconds and took > a.seconds: print("MIDDLES FAIL %s: %.1f s of processor time, more than %.1f: an approximation decides what is exact" % (name, took, a.seconds)); bad += 1
            print("middles: %s: %d values, %d wrong, %.1f s of processor time" % (name, len(wants), len(wrong), took))
    return bad != 0

if __name__ == "__main__": sys.exit(main())
