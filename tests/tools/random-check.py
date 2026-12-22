#!/usr/bin/env python3
"""The generators of pseudo-random numbers against a model in exact whole numbers: L next random, L random and L last random of
every size (RR 10.2.3.12.k, 10.5.1; doc/libraries.md, "RANDOM") and the library module RANDOM.  A generated program steps every
generator from states drawn at random and from the ends of its integers, negative ones too, and prints each new state and
each real as the whole number it is over the steps in [0, 1) of its size; with --library the module gives the seeds of
integers drawn at random, of small ones and of the ends, two draws of each, a later seed and a row.  Every line is
compared with the model.  --self-test asks the model itself: the published outputs of SplitMix64, the whole period of the two small sizes
with every real equally often, the ends of every size, that no two sizes draw the same numbers, and simple statistics of every generator and of the first draws of
small seeds (equal shares, neighbours, triples).
Usage: random-check.py --self-test | random-check.py --engine "BIN FLAGS" [--seed N] [--count N] [--long | --short] [--library]
--long: the long reals to the last bit (an engine of the bootstrap stage holds them in the host's 64 bits: twelve places
there); --short: without the long sizes, for an engine that has no LONG REAL"""
import argparse, os, random, sys, tempfile
from fractions import Fraction
from limited import run_limited

# size: (the bits of the integer without its sign, the multiplier, the increment, the bits of the state a draw keeps)
SIZES = {"SHORT SHORT SHORT ": (7, 93, 53, 1), "SHORT SHORT ": (15, 6349, 23987, 4), "SHORT ": (31, 1537436533, 506952121, 24),
         "": (63, 6364136223846793005, 1442695040888963407, 53),
         "LONG ": (127, 153768694881664918790288820067665170669, 109868892285679042574255323937582682217, 64),
         "LONG LONG ": (127, 50141207163067146115882814002305138341, 53870916543990694728593683146796803677, 64)}
def step(size, x):
    bits, a, c, kept = SIZES[size]
    return (a * x + c) % (1 << bits)
def numerator(size, x): return x >> SIZES[size][0] - SIZES[size][3]
def begins(size): return 1 << SIZES[size][0] - 1          # round (L max int / 2)

M64 = (1 << 64) - 1
GAMMA = 0x9E3779B97F4A7C15
def mixed(z):
    z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9 & M64; z = (z ^ z >> 27) * 0x94D049BB133111EB & M64
    return z ^ z >> 31
def seed_of(n): return mixed((1 << 63) + n * GAMMA & M64) or mixed(1 << 63)
def next_seed(s): s ^= s >> 12; s ^= s << 25 & M64; return s ^ s >> 27
def value_of(s): return (s * 2685821657736338717 & M64) >> 11          # over 2 ** 53

def self_test():
    bad = 0
    def say(what, good):
        nonlocal bad
        if not good: bad += 1; print("RANDOM FAIL (the model): " + what)
    s = 1234567; out = []
    for _ in range(5): s = s + GAMMA & M64; out.append(mixed(s))
    say("SplitMix64 of 1234567", out == [6457827717110365317, 3203168211198807973, 9817491932198370423, 4593380528125082431, 16408922859458223821])
    for z in ("SHORT SHORT SHORT ", "SHORT SHORT "):
        x = begins(z); seen = set(); share = {}
        while x not in seen: seen.add(x); share[numerator(z, x)] = share.get(numerator(z, x), 0) + 1; x = step(z, x)
        say(z + "passes every integer, every real equally often", len(seen) == 1 << SIZES[z][0] and len(share) == 1 << SIZES[z][3] and len(set(share.values())) == 1)
    for z, (bits, a, c, kept) in SIZES.items():
        say(z + "has the full period", a % 8 == 5 and c % 2 == 1 and a < 1 << bits and c < 1 << bits)
        say(z + "yields no 1", numerator(z, (1 << bits) - 1) == (1 << kept) - 1)
    names = list(SIZES)
    def common(one, other, start):
        """at how many of the first eight places two sizes agree, cut to the steps of the coarser one (2 ** 24 at the most)"""
        x, y = ((begins(z) if start is None else start) for z in (one, other)); n = 0; k = min(SIZES[one][3], 24)
        for _ in range(8): x, y = step(one, x), step(other, y); n += x >> SIZES[one][0] - k == y >> SIZES[other][0] - k
        return n
    for start in [None] + list(range(17)):
        where = "the beginning" if start is None else str(start)
        for i, one in enumerate(names):
            for other in names[i + 1:]:
                # two values, sixteen, then at least 2 ** 24: only the finer sizes can be asked to differ at every place
                say("%sand %sdraw the same numbers from %s" % (one, other or "plain ", where), common(one, other, start) < {1: 8, 4: 4}.get(SIZES[one][3], 1))
    for start in (None, 0):
        say("two sizes begin in the same sixteenth", len({step(z, begins(z) if start is None else 0) >> SIZES[z][0] - 4 for z in names[1:]}) == 5)
    say("two sizes have a multiplier or an increment in common", all(len({SIZES[z][k] for z in names}) == 6 for k in (1, 2)))
    def statistics(what, draws):
        """draws as whole numbers below 2 ** 24: sixty-four equal shares, pairs of neighbours in 16 x 16 cells, triples in 8 x 8 x 8"""
        n = len(draws); one = [0] * 64; two = [0] * 256; three = [0] * 512
        for i, d in enumerate(draws):
            one[d >> 18] += 1
            if i > 0: two[(draws[i - 1] >> 20) * 16 + (d >> 20)] += 1
            if i > 1: three[(draws[i - 2] >> 21) * 64 + (draws[i - 1] >> 21) * 8 + (d >> 21)] += 1
        off = [(sum((x - m / len(t)) ** 2 for x in t) / (m / len(t)) - (len(t) - 1)) / (2 * (len(t) - 1)) ** 0.5 for t, m in ((one, n), (two, n - 1), (three, n - 2))]
        print("  %-52s %d draws, chi square off by %5.2f %5.2f %5.2f deviations" % (what, n, *off))
        say(what + ": the shares are not equal", all(abs(x) < 4.5 for x in off))
    n = 100000
    for z in ("SHORT ", "", "LONG ", "LONG LONG "):
        x = begins(z); d = []
        for _ in range(n): x = step(z, x); d.append(x >> SIZES[z][0] - 24)
        statistics(z.lower().replace(" ", "_") + "random", d)
    s = seed_of(42); d = []
    for _ in range(n): s = next_seed(s); d.append(value_of(s) >> 29)
    statistics("RANDOM, the draws of one seed", d)
    statistics("RANDOM, the first draws of the seeds of 0, 1, 2 ...", [value_of(next_seed(seed_of(k))) >> 29 for k in range(n)])
    statistics("RANDOM, the first draws of the seeds of 0, -1, -2 ...", [value_of(next_seed(seed_of(-k))) >> 29 for k in range(n)])
    seeds = {seed_of(k) for k in range(-n, n)}
    say("two integers have two seeds, none of them zero", len(seeds) == 2 * n and 0 not in seeds)
    print("random-check: the model: " + ("%d faults" % bad if bad else "the outputs published, the periods, the ends and the shares hold")); return bad

def deno(L, x): return ("- " if x < 0 else "") + L + str(abs(x))
def program(rng, count, long, library, short):
    """the text, and what the model says it prints"""
    text, want = (["ACCESS RANDOM"] if library else []) + ["BEGIN"], []
    for L, (bits, a, c, kept) in SIZES.items():
        if short and bits > 63: continue
        t = L.lower().replace(" ", "_"); top = (1 << bits) - 1; wide = bits > 63
        states = [0, 1, top, top - 1] + [rng.randrange(-top, top + 1) for _ in range(count)]
        num = {7: "ROUND (LENG LENG LENG x * 2.0)", 15: "ROUND (LENG LENG x * 16.0)", 31: "ROUND (LENG x * 16777216.0)", 63: "ROUND (x * 9007199254740992.0)"}.get(bits, f"ROUND (x * {L}18446744073709551616.0)")
        shown = "fixed (x, 0, 12)" if wide and not long else f"whole ({num}, 0)"
        def draw(x):
            q = numerator(L, x)
            if not wide or long: return str(q)
            f = Fraction(q, 1 << kept); k = (2 * f.numerator * 10 ** 12 + f.denominator) // (2 * f.denominator)
            return ("1." if k == 10 ** 12 else ".") + str(k % 10 ** 12).rjust(12, "0")
        text += ["  BEGIN", f"    [] {L}INT states = ({', '.join(deno(L, x) for x in states)});",
                 f"    FOR i TO UPB states DO {L}INT s := states[i]; {L}REAL x = {t}next_random (s); print ((whole (s, 0), \" \", {shown}, newline)) OD;",
                 f"    {t}last_random := states[{4 + count}];",
                 f"    TO 3 DO {L}REAL x = {t}random; print ((whole ({t}last_random, 0), \" \", {shown}, newline)) OD", "  END;"]
        for x in states: y = step(L, x); want.append(f"{y} {draw(y)}")
        y = states[-1]
        for _ in range(3): y = step(L, y); want.append(f"{y} {draw(y)}")
    if not library: return "\n".join(text + ["  SKIP", "END"]) + "\n", want
    top = (1 << 63) - 1
    ints = [0, 1, 2, 3, -1, -2, -3, top, -top] + [rng.randrange(-top, top + 1) >> rng.choice([0, 0, 20, 40, 56]) for _ in range(count)]
    text += ["  PROC show = (Seed s) VOID: print ((whole (ABS (s SHR 1), 0), (64 ELEM s | \" 1 \" | \" 0 \")));",
             "  PROC part = (REAL x) STRING: whole (ROUND (x * 9007199254740992.0), 0);",
             f"  [] INT ints = ({', '.join(deno('', x) for x in ints)}, - max_int - 1);",
             "  FOR i TO UPB ints DO",
             "    Seed s = seed_of (ints[i]); Draw d = draw (s), e = draw (next OF d);",
             "    show (s); show (next OF e); show (nth_seed (s, i)); print ((part (value OF d), \" \", part (value OF e), newline));",
             "    [] REAL r = random_row (s, 3); print ((part (r[1]), \" \", part (r[2]), \" \", part (r[3]), newline))", "  OD", "END"]
    def show(s): return "%d %d " % (s >> 1, s & 1)
    for i, k in enumerate(ints + [-top - 1]):
        s = seed_of(k); run = [s]
        for _ in range(max(3, i + 1)): run.append(next_seed(run[-1]))
        want.append(show(s) + show(run[2]) + show(run[i + 1]) + "%d %d" % (value_of(run[1]), value_of(run[2])))
        want.append("%d %d %d" % tuple(value_of(x) for x in run[1:4]))
    return "\n".join(text) + "\n", want

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine"); ap.add_argument("--self-test", action="store_true"); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--count", type=int, default=24); ap.add_argument("--long", action="store_true"); ap.add_argument("--library", action="store_true"); ap.add_argument("--short", action="store_true"); ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    if a.self_test: sys.exit(1 if self_test() else 0)
    if not a.engine: ap.error("--engine or --self-test")
    text, want = program(random.Random(a.seed), a.count, a.long, a.library, a.short)
    with tempfile.TemporaryDirectory(prefix="random-check-") as tmp:
        path = os.path.join(tmp, "generators.a68")
        with open(path, "w") as f: f.write(text)
        r = run_limited(a.engine.split() + [path], a.timeout, input="", env=dict(os.environ, TMPDIR=tmp))
    got = r.stdout.split("\n")[:-1]; wrong = [(k, w, g) for k, (w, g) in enumerate(zip(want, got)) if w != g]
    for k, w, g in wrong[:8]: print("RANDOM FAIL line %d: the model has %s, the engine %s" % (k + 1, w, g))
    if r.returncode != 0 or len(got) != len(want): print("RANDOM FAIL: status %s after %d of %d lines\n%s" % (r.returncode, len(got), len(want), r.stderr[:600]))
    ok = not wrong and r.returncode == 0 and len(got) == len(want)
    print("random-check: %s: %d lines, %s" % (a.engine.split()[0].split("/")[-1] + (" --opt" if "--opt" in a.engine else ""), len(want), "as the model has them" if ok else "%d missing or different" % (len(wrong) + abs(len(want) - len(got)))))
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
