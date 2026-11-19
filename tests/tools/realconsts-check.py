#!/usr/bin/env python3
"""The constants of REALMATH's slow path are the numbers meant (X96).

rt/core/realmath.a68 holds three numbers written out as rows of 15-bit limbs (least significant first), which
rt/core/gen_realconsts.py writes from the series the module summed at every start until X96 (`make
check-generated` compares the module's text with what that script writes):

  pi_big       pi 2^1400                 (by Machin's formula)
  artanh3_big  artanh (1 / 3) 2^408      (ln 2 = 2 artanh (1 / 3))
  artanh9_big  artanh (1 / 9) 2^408      (ln 10 = 3 ln 2 + 2 artanh (1 / 9))

This tool does not know those series.  It reads the rows out of the module's text and asks that each is a
well-formed number of BIGNUM (limbs below 2^15, no leading zero limb) and is the number meant, worked out by other
formulas with 200 guard bits in Python's integers: pi by Stoermer's formula (176 arctan (1 / 57) + 28 arctan
(1 / 239) - 48 arctan (1 / 682) + 96 arctan (1 / 12943)), artanh (1 / 3) as ln 2 / 2 from ln 2 = 18 artanh
(1 / 26) - 2 artanh (1 / 4801) + 8 artanh (1 / 8749), and artanh (1 / 9) as (ln 10 - 3 ln 2) / 2 with ln 10 =
46 artanh (1 / 31) + 34 artanh (1 / 49) + 20 artanh (1 / 161).  A row may lie below its number by what the
module's series dropped (a unit a quotient at most: less than 700 units of the last place for pi's 1400 bits,
less than 300 for the 408 bits of the other two) and never above it by more than a unit.

And each row is, limb for limb, the number the module's series gave on the commit before X96, on the bootstrap
compiler's host and on PA/68's (PINNED: the hashes of the limbs as that build printed them).  The low bits lie far
below what a result needs, but a result of the slow path is these numbers rounded, and a change of them is a
change of results that must be meant: whoever changes the series in the generator renews the hashes here and
says what moved.

Usage: realconsts-check.py MODULE          checks the rows of the module (rt/core/realmath.a68)
       realconsts-check.py --self-test     the tool's own questions"""
import hashlib, math, re, sys

LIMB = 15; PI_BITS = 1400; FX_BITS = 400
NAMES = ("pi_big", "artanh3_big", "artanh9_big")

def value(row): return sum(l << (LIMB * i) for i, l in enumerate(row))

def rows_of(text):
    found = {}
    for m in re.finditer(r"\bBig (\w+) = big_of_limbs \(\((.*?)\)\);", text, re.S):
        body = re.sub(r"#[^#]*#", " ", m.group(2))
        found[m.group(1)] = [int(x) for x in re.findall(r"\d+", body)]
    return found

def meant():
    """the three numbers times 2^1400, 2^408, 2^408, rounded down"""
    def at(q, g):   # arctan (1 / q) 2^g, to a few units
        t = (1 << g) // q; s, k, sign = t, 1, -1
        while t:
            t = t // (q * q); s += sign * (t // (2 * k + 1)); k += 1; sign = -sign
        return s
    def ah(q, g):   # artanh (1 / q) 2^g, to a few units
        t = (1 << g) // q; s, k = t, 1
        while t:
            t = t // (q * q); s += t // (2 * k + 1); k += 1
        return s
    g = PI_BITS + 200; pi = 176 * at(57, g) + 28 * at(239, g) - 48 * at(682, g) + 96 * at(12943, g)
    h = FX_BITS + 8 + 200
    ln2 = 18 * ah(26, h) - 2 * ah(4801, h) + 8 * ah(8749, h); ln10 = 46 * ah(31, h) + 34 * ah(49, h) + 20 * ah(161, h)
    return {"pi_big": pi >> 200, "artanh3_big": (ln2 // 2) >> 200, "artanh9_big": ((ln10 - 3 * ln2) // 2) >> 200}

BELOW = {"pi_big": 700, "artanh3_big": 300, "artanh9_big": 300}
# the limbs of each number, written in decimal with a blank between, as the series of the module gave them until X96
PINNED = {"pi_big": "d6a7ba75026eceef36c410d43356b404c0a3b6e6904bd1865a42c1934a0b6133",
          "artanh3_big": "fb5f9f4df10ee3b78725db4904c6a781e94108414b51e53295a91915397c6d39",
          "artanh9_big": "26c7631aa0ba47387b653febc3677ab9684fe61a7568e8579d7b626ccd403763"}
def pinned(row): return hashlib.sha256(" ".join(map(str, row)).encode()).hexdigest()

def check(text, pins=True):
    bad = []; have = rows_of(text); want = meant()
    for name in NAMES:
        if name not in have: bad.append("%s: no such row in the module" % name); continue
        row = have[name]
        if any(l < 0 or l >= 1 << LIMB for l in row): bad.append("%s: a limb beyond 15 bits" % name)
        if len(row) > 1 and row[-1] == 0: bad.append("%s: a leading limb that is zero" % name)
        d = want[name] - value(row)
        if d < -1 or d > BELOW[name]: bad.append("%s: %d units of its last place %s the number meant (%d limbs)" % (name, abs(d), ("below" if d > 0 else "above"), len(row)))
        elif pins and pinned(row) != PINNED[name]: bad.append("%s: the number meant, and not limb for limb the one the series gave until X96 (%d units below the number)" % (name, d))
    return bad

def limbs(v):
    out = []
    while v: out.append(v & ((1 << LIMB) - 1)); v >>= LIMB
    return out or [0]

def written(name, row): return "  Big %s = big_of_limbs ((   # a row of the self-test: %d limbs #\n     %s));\n" % (name, len(row), ", ".join(map(str, row)))

def self_test():
    want = meant(); wrong = []
    good = "".join(written(n, limbs(want[n])) for n in NAMES)
    if check(good, False): wrong.append("the numbers meant themselves are refused: %s" % check(good, False))
    for name in NAMES:   # (of three numbers a unit apart, each the number meant within the allowance, two at least are not the series' own)
        near = [good.replace(written(name, limbs(want[name])), written(name, limbs(want[name] - k))) for k in range(3)]
        if any(check(t, False) for t in near): wrong.append("%s: a number a unit or two below the number meant is refused" % name)
        if sum(1 for t in near if any(name in c for c in check(t))) < 2: wrong.append("%s: numbers that are not limb for limb those of the series are taken" % name)
    for name in NAMES:
        row = limbs(want[name])
        for label, other in (("a low limb changed by 2^10", [row[0] ^ 1024] + row[1:]), ("a middle limb changed", row[:9] + [row[9] ^ 1] + row[10:]), ("the first limb dropped", row[1:]),
                             ("the last limb dropped", row[:-1]), ("a zero limb more", row + [0]), ("a limb of 2^15", row[:2] + [1 << LIMB] + row[3:]),
                             ("a unit below the allowance", limbs(want[name] - BELOW[name] - 1)), ("two units above", limbs(want[name] + 2))):
            if not check(good.replace(written(name, row), written(name, other)), False): wrong.append("%s: %s is not seen" % (name, label))
        if not check(good.replace("Big %s =" % name, "Big other_%s =" % name), False): wrong.append("%s: the missing row is not seen" % name)
    if len(limbs(want["pi_big"])) != 94: wrong.append("pi 2^1400 has %d limbs" % len(limbs(want["pi_big"])))
    # (the first fifty bits against the system's mathematical library, to four units of the fiftieth: a third witness)
    for name, bits, number in (("pi_big", PI_BITS, math.pi), ("artanh3_big", FX_BITS + 8, math.log(2) / 2), ("artanh9_big", FX_BITS + 8, math.log(1.25) / 2)):
        if abs((want[name] >> (bits - 50)) - int(number * 2 ** 50)) > 4: wrong.append("%s: its first fifty bits are not those of %r" % (name, number))
    for w in wrong: print("realconsts-check: the self-test: " + w)
    print("realconsts: self-test, %d questions wrong" % len(wrong)); sys.exit(1 if wrong else 0)

def main():
    args = sys.argv[1:]
    if args == ["--self-test"]: self_test()
    if len(args) != 1: sys.exit(__doc__.split("Usage:")[1].strip())
    bad = check(open(args[0]).read())
    for b in bad: print("REALCONSTS FAIL %s: %s" % (args[0], b))
    print("realconsts: 3 rows of %s against other formulas and against the numbers of before, limb for limb; %d failures" % (args[0], len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
