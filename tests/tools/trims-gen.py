#!/usr/bin/env python3
"""Trims and revised lower bounds: a generator of cases with a model in exact integers (X86).

Usage: trims-gen.py SOURCE [--seed N] [--random N] [--counts]     writes a table of cases for SOURCE (tests/rows/trims.a68)
       trims-gen.py SOURCE --verify CASES                         says where a table is not what the model says of its cases

The table is read by tests/tools/rows-check.py, which runs every case on every engine.  What a case must do is worked
out here from the rules, never taken from an engine:

  the row      [l1 : u1, ...] INT on the heap.  Its bounds are any integers: a dimension with u < l has no elements,
               however far apart they lie.  `apart` (the failure implementation, "a bound, or the number of
               elements of a dimension, beyond the integers") where some dimension has elements and more than the
               integers count (u >= l and u - l above max int - 1), whatever the other dimensions are; else
               `beyond` (resource exhaustion, "a row beyond the address space") where the row has elements and
               they take 2^47 bytes or more; else the row is made (never more than 64 elements here).
  a slice      first every trimscript is checked against the bounds L : U of its dimension: a subscript i needs
               L <= i <= U; a trimmer from l (L where none is given) to u (U where none) is checked only where it
               has elements (l <= u): L <= l and u <= U; else `index` (the failure bounds, "index outside the bounds
               of the row").  Then the bounds of every dimension that is left: d and d + (u - l), d being the revised
               lower bound, 1 where a trimmer gives none, L where there is no trimmer at all (the bounds stay);
               worked out exactly, and `apart` where d + (u - l) is no integer.  The difference u - l of a trim
               without elements may be beyond the integers while the bound is not: that trim is made.
  the first-stage reference engine keeps bounds in the 32 bits of its host: behind the language's rules a row or a
               trim with a bound that those do not hold (or with elements and a length that they do not hold) is
               the failure implementation of the host (`host`), at the generator or at the slice.  A row without
               elements may have bounds as far apart as 32 bits reach there.

The model keeps a row as its bounds and, for every element, the place in the store; a slice of a name shows its
bounds and elements, adds 5000 to its first and 7000 to its last element, and the whole row is shown: so a slice that
stands for other storage than the model's is seen.

The cases.  Rows and trimscripts are drawn around the places that matter: the bounds of the row and one beside them,
the ends of the integers and one inside them, the bounds at which a difference or a sum is the last integer or the
first that is none, the ends of the host's 32 bits, 0 and 1.  The table of the tree (tests/rows/trims.cases, seed
8600) is filled by quota, so that no shape is left to chance: for every one of the 50 forms a slice with and one
without elements, a refusal by the bounds check and (where the form has a trim) one by the rule; and counts for
every boundary by name (--counts prints them).  --random N writes N cases drawn without quotas instead (the seed
says which): `make fuzz-trims SEED=n COUNT=n` runs such a table on every engine."""
import argparse, random, re, sys
MAX = (1 << 63) - 1; MIN = -(1 << 63); LIMIT = 1 << 47; H = 1 << 31; LIMIT_TURNS = 300000

class Stop(Exception):
    def __init__(self, kind, where): self.kind, self.where = kind, where

class T:   # a trimmer (colon) or a trimscript without one: lo, hi, at name the numbers given (None: not written)
    def __init__(self, lo=None, hi=None, at=None, colon=True): self.lo, self.hi, self.at, self.colon = lo, hi, at, colon
class S:   # a subscript
    def __init__(self, i): self.i = i
left = lambda: T(colon=False)
FORMS = {   # the form: the dimensions of the row, the slices one behind the other, each a trimscript a dimension that is left
    "lo_hi": (1, [[T("p1", "q1")]]), "lo": (1, [[T("p1")]]), "hi": (1, [[T(None, "q1")]]), "all": (1, [[T()]]), "at": (1, [[T(at="r1", colon=False)]]),
    "lo_hi_at": (1, [[T("p1", "q1", "r1")]]), "lo_at": (1, [[T("p1", None, "r1")]]), "hi_at": (1, [[T(None, "q1", "r1")]]), "all_at": (1, [[T(at="r1")]]),
    "trim_at": (1, [[T("p1", "q1")], [T(at="r1", colon=False)]]), "at_trim": (1, [[T(at="r1", colon=False)], [T("p2", "q2", "r2")]]), "sub": (1, [[S("p1")]]),
    "both": (2, [[T("p1", "q1"), T("p2", "q2")]]), "sub_trim": (2, [[S("p1"), T("p2", "q2", "r2")]]), "trim_sub": (2, [[T("p1", "q1", "r1"), S("p2")]]),
    "left_trim": (2, [[left(), T("p2", "q2")]]), "at_at": (2, [[T(at="r1", colon=False), T(at="r2", colon=False)]]),
    "both_at": (2, [[T("p1", "q1", "r1"), T("p2", "q2", "r2")]]), "sub_left": (2, [[S("p1"), left()]]), "left_sub": (2, [[left(), S("p2")]]),
    "three": (3, [[T("p1", "q1", "r1"), T("p2", "q2", "r2"), T("p3", "q3", "r3")]]), "sub_left_trim": (3, [[S("p1"), left(), T("p3", "q3")]]),
    "at_sub_hi": (3, [[T(at="r1", colon=False), S("p2"), T(None, "q3", "r3")]]), "lo_sub_sub": (3, [[T("p1"), S("p2"), S("p3")]]),
    "subs": (3, [[S("p1"), S("p2"), S("p3")]]),
}
ORDER = ["lo_hi", "lo", "hi", "all", "at", "lo_hi_at", "lo_at", "hi_at", "all_at", "trim_at", "at_trim", "sub",
         "both", "sub_trim", "trim_sub", "left_trim", "at_at", "both_at", "sub_left", "left_sub", "three", "sub_left_trim", "at_sub_hi", "lo_sub_sub", "subs"]
NAMES = ["l1", "u1", "l2", "u2", "l3", "u3", "p1", "q1", "r1", "p2", "q2", "r2", "p3", "q3", "r3"]

def holds(bits, lw, up):   # the integers of so many bits hold a dimension with these bounds: both, and its length where it has elements
    lim = 1 << (bits - 1)
    return -lim <= lw < lim and -lim <= up < lim and (up < lw or up - lw <= lim - 2)

def run(form, named, g, bits, tags=None):
    """the line the program prints; Stop where it fails.  bits: 64 the language's integers alone, 32 with the host of the first-stage reference engine"""
    note = (lambda t: tags.add(t)) if tags is not None else (lambda t: None)
    dims, slices = FORMS[form]
    bounds = [(g["l%d" % (d + 1)], g["u%d" % (d + 1)]) for d in range(dims)]
    for lw, up in bounds:   # the generator: the number of elements of every dimension that has any, first
        if up - lw == MIN: note("row: no element, u - l is the least integer")
        if up - lw == MIN - 1: note("row: no element, u - l is one below the least integer")
        if up - lw < MIN - 1: note("row: no element, u - l far below the integers")
        if (lw, up) == (MAX, -MAX): note("row: max int to - max int")
        if up - lw == MAX - 1: note("row: u - l is max int - 1")
        if up - lw == MAX: note("row: u - l is max int")
        if up - lw > MAX: note("row: u - l far above the integers")
    if any(up - lw > MAX - 1 for lw, up in bounds):
        if any(up < lw for lw, up in bounds): note("row: a dimension of more elements than the integers count beside one of none")
        raise Stop("apart", "row%d" % dims)
    lens = [max(0, up - lw + 1) for lw, up in bounds]; n = 1
    for k in lens: n *= k
    if n * 8 >= LIMIT: raise Stop("beyond", "row%d" % dims)
    assert n <= 64, (form, g)
    if bits == 32:
        for lw, up in bounds:
            if lw == -H or up == -H: note("row: a bound is the least integer of 32 bits")
            if -H <= lw < H and -H <= up < H and up - lw < -H: note("row: both bounds in 32 bits, none between them, their difference beyond 32 bits")
        if any(not holds(32, lw, up) for lw, up in bounds): raise Stop("host", "row%d" % dims)
    store = {}   # the 0-based place of an element in the row -> its value
    def fill(prefix, d):
        if d == dims:
            store[prefix] = sum((i + 1) * 10 ** (dims - 1 - k) for k, i in enumerate(prefix)); return
        for i in range(lens[d]): fill(prefix + (i,), d + 1)
    if n > 0: fill((), 0)   # (a row without elements may have a dimension as long as the integers count)
    # a view: for every dimension of the row a fixed place ("at", i) or a range ("run", first place, lw, up)
    view = [("run", 0, lw, up) for lw, up in bounds]
    def ranges(v): return [x for x in v if x[0] == "run"]
    def elements(v):   # the places of the elements of the view, in row-major order
        if any(x[0] == "run" and x[3] < x[2] for x in v): return []
        out = [()]
        for x in v:
            if x[0] == "at": out = [p + (x[1],) for p in out]
            else: out = [p + (x[1] + o,) for p in out for o in range(max(0, x[3] - x[2] + 1))]
        return out
    def show(v):
        rs = ranges(v)
        return " ".join("%d:%d" % (x[2], x[3]) for x in rs) + " " + " ".join(str(max(0, x[3] - x[2] + 1)) for x in rs) + " =" + "".join(" %d" % store[p] for p in elements(v))
    for number, indexers in enumerate(slices):
        where = "%s%d" % ("slice", number + 1); rs = ranges(view); assert len(rs) == len(indexers)
        seen = []
        for x, ix in zip(rs, indexers):   # the checks, of every trimscript
            L, U = x[2], x[3]
            if isinstance(ix, S):
                i = g[ix.i]
                if not -H <= i < H and L <= 0 <= U: note("index: a subscript beyond 32 bits, of a row that has the element 0")
                if not L <= i <= U: raise Stop("index", where)
                seen.append(i)
            else:
                lo = g[ix.lo] if ix.lo else L; hi = g[ix.hi] if ix.hi else U
                if lo <= hi and (lo < L or hi > U):
                    if not (-H <= lo < H and -H <= hi < H) and L <= 0 <= U: note("index: a trimmer's bound beyond 32 bits, of a row that has the element 0")
                    raise Stop("index", where)
                seen.append((lo, hi, g[ix.at] if ix.at else 1 if ix.colon else L))
        fresh = []; far = lost = False
        for x, ix, got in zip(rs, indexers, seen):   # the bounds that are left
            L = x[2]
            if isinstance(ix, S): fresh.append(("at", x[1] + got - L)); continue
            lo, hi, at = got; more = hi - lo; up = at + more   # (exact: the integers of the model have no end)
            if more == MIN: note("trim: u - l is the least integer")
            if more == MIN - 1: note("trim: u - l is one below the least integer")
            if more < MIN - 1: note("trim: u - l far below the integers")
            if more < MIN and MIN <= up <= MAX: note("trim: u - l below the integers, the upper bound in them")
            if more < MIN and up == MIN: note("trim: u - l below the integers, the upper bound the least integer")
            if more < MIN and up == MIN - 1: note("trim: u - l below the integers, the upper bound one below the least integer")
            if (lo, hi, at) == (MAX, -MAX, MAX): note("trim: from max int to - max int at max int")
            if not ix.colon and not ix.at and more < MIN: note("trim: a dimension left as it is whose bounds lie further apart than the integers reach")
            if up == MAX: note("trim: the upper bound is max int")
            if up == MAX + 1: note("trim: the upper bound is max int + 1")
            if up == MIN: note("trim: the upper bound is the least integer")
            if up == MIN - 1: note("trim: the upper bound is one below the least integer")
            if not MIN <= up <= MAX: far = True
            elif bits == 32:
                if up == H - 1: note("trim: the upper bound is the greatest integer of 32 bits")
                if up == H: note("trim: the upper bound is one above the greatest integer of 32 bits")
                if at == -H: note("trim: the lower bound is the least integer of 32 bits")
                if at == -H - 1: note("trim: the lower bound is one below the least integer of 32 bits")
                if -H <= at < H and -H <= up < H and up - at < -H: note("trim: both bounds in 32 bits, none between them, their difference beyond 32 bits")
                if not holds(32, at, up): lost = True
            fresh.append(("run", x[1] + (lo - L if lo <= hi else 0), at, up))
        if far: raise Stop("apart", where)
        if lost: raise Stop("host", where)
        it = iter(fresh); view = [next(it) if x[0] == "run" else x for x in view]
    whole = [("run", 0, lw, up) for lw, up in bounds]
    if not ranges(view):   # subscripts alone: an element
        place = tuple(x[1] for x in view)
        if not named: return str(store[place])
        store[place] += 5000; return show(whole)
    if not named: return show(view)
    text = show(view); places = elements(view)
    if places: store[places[0]] += 5000; store[places[-1]] += 7000
    return text + " ; " + show(whole)

def outcome(form, named, g, bits, tags=None):
    try: return ("fine", "-", run(form, named, g, bits, tags))
    except Stop as s: return (s.kind, s.where, "-")

# ---- the cases ----
def clamp(vs): return [v for v in vs if MIN <= v <= MAX]
ROWS = [   # (weight, a routine that draws the bounds of a dimension)
    (40, lambda r: (lambda lw, n: (lw, lw + n - 1))(r.choice([1, 1, 1, 0, -2, 3]), r.choice([1, 2, 3, 4, 4]))),          # a few elements, near 0
    (8, lambda r: (lambda lw, k: (lw, lw - k))(r.choice([1, 1, 0, 5, -3]), r.choice([1, 1, 2, 4]))),                      # none
    (8, lambda r: (lambda n, back: (MAX - back - n + 1, MAX - back))(r.choice([1, 2, 3, 4]), r.choice([0, 0, 1, 5]))),   # at the upper end of the integers
    (8, lambda r: (lambda n, on: (MIN + on, MIN + on + n - 1))(r.choice([1, 2, 3, 4]), r.choice([0, 0, 1, 5]))),         # at the lower end
    (5, lambda r: r.choice([(0, MIN), (5, MIN + 5), (MAX, -1), (1, MIN + 1), (MAX - 2, -3), (2, MIN + 3)])),             # none, the bounds as far apart as their difference is an integer, and nearly
    (10, lambda r: r.choice([(MAX, MIN), (MAX, -MAX), (MAX, -MAX), (1, MIN), (MAX, -2), (6, MIN + 5), (MAX - 1, MIN + 1), (2, MIN), (1 << 62, -(1 << 62) - 1)])),   # none, further apart than the integers reach
    (3, lambda r: r.choice([(0, MAX), (MIN, MAX), (-1, MAX - 1), (MIN, 0), (MIN, -1)])),                                    # more elements than the integers count
    (2, lambda r: r.choice([(1, MAX), (MIN, -2), (2, MAX), (-(1 << 62), 1 << 62)])),                                        # beyond the address space
    (8, lambda r: r.choice([(H - 4, H - 1), (H - 2, H + 1), (-H, -H + 2), (-H - 1, -H + 1), (H, H + 2), (-H + 1, -H + 3), (H - 1, H - 1), (-H, -H),
                            (H - 1, -H), (H - 2, -H), (0, -H), (1, -H)])),   # at the ends of 32 bits
    (3, lambda r: r.choice([(1 << 62, (1 << 62) + 2), (-(1 << 62) - 2, -(1 << 62)), (1 << 40, (1 << 40) + 1)])),
]
def pick(r, weighted):
    total = sum(w for w, _ in weighted); x = r.randrange(total)
    for w, f in weighted:
        if x < w: return f(r)
        x -= w
def near(r, L, U):   # a bound or a subscript: in the row, beside it, far from it
    cands = [L, L, L + 1, U, U, U - 1, L - 1, U + 1, (L + U) // 2 if MIN <= L + U <= MAX else L]
    if r.randrange(4) == 0: cands = [MIN, MIN + 1, MAX, MAX - 1, 0, 1, (1 << 62) + 1, -(1 << 62) - 1, H - 1, H, -H, -H - 1, 1 << 40, -(1 << 40)]
    return r.choice(clamp(cands))
def revised(r, lo, hi):   # a revised lower bound for a trim from lo to hi
    more = hi - lo
    cands = [1, 1, 0, -1, 2, 7, lo]
    if r.randrange(2) == 0:
        cands = [MAX - more, MAX - more + 1, MAX - more - 1, MIN - more, MIN - more - 1, MIN - more + 1, MAX, MAX - 1, MIN, MIN + 1,
                 H - 1 - more, H - more, -H, -H - 1, -H - more, -H - more - 1, 1 << 62, -(1 << 62)]
    return r.choice(clamp(cands) or [1])
def draw(r, form):
    dims, slices = FORMS[form]; g = {n: 1 for n in NAMES}
    for d in range(dims): g["l%d" % (d + 1)], g["u%d" % (d + 1)] = pick(r, ROWS)
    if dims > 1 and r.randrange(3) > 0:   # mostly one dimension of several is the unusual one
        keep = r.randrange(dims)
        for d in range(dims):
            if d != keep: g["l%d" % (d + 1)], g["u%d" % (d + 1)] = ROWS[0][1](r)
    view = [(g["l%d" % (d + 1)], g["u%d" % (d + 1)]) for d in range(dims)]
    for indexers in slices:
        fresh = []
        for (L, U), ix in zip(view, indexers):
            if isinstance(ix, S):
                g[ix.i] = near(r, L, U) if r.randrange(5) == 0 or not L <= U else r.randrange(L, U + 1) if U - L < 100 else L
                continue
            lo, hi = L, U
            if ix.lo: lo = g[ix.lo] = near(r, L, U)
            if ix.hi: hi = g[ix.hi] = near(r, L, U)
            if ix.lo and ix.hi and r.randrange(6) == 0:   # a trim without elements, asked for with bounds from anywhere
                lo, hi = r.choice([(0, MIN), (1, MIN), (MAX, MIN), (2, MIN), ((1 << 62) + 1, -(1 << 62) - 1), (MAX, MAX - 5), (5, 4), (MIN + 1, MIN), (1, MIN + 1), (H, -H), (H - 1, -H),
                                   (H - 1, -H - 1), (2, -H), (H - 2, -H)])
                g[ix.lo], g[ix.hi] = lo, hi
            at = 1 if ix.colon else L
            if ix.at: at = g[ix.at] = revised(r, lo, hi)
            fresh.append((at, at + hi - lo))
        view = [(max(MIN, min(MAX, a)), max(MIN, min(MAX, b))) for a, b in fresh]   # (what the next slice is drawn around; the model decides what it is)
    return g

def token(v): return "M-%d" % (MAX - v) if v > (1 << 62) else "m+%d" % (v - MIN) if v < -(1 << 62) else "=%d" % v

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("source"); ap.add_argument("--seed", type=int, default=8600)
    ap.add_argument("--random", type=int, default=0); ap.add_argument("--counts", action="store_true"); ap.add_argument("--verify", default="")
    a = ap.parse_args(); r = random.Random(a.seed)
    src = open(a.source).read().split("\n")
    def line_of(proc): return next(i for i, l in enumerate(src) if re.match(r"\s*PROC %s = " % proc, l))
    def position(call, where):
        if where.startswith("row"):   # the identifier of the row's declaration
            i = line_of(where) + 1; return "%d:%d" % (i + 1, src[i].index(" INT a;") + 6)
        i = line_of(call); m = re.search(r"(?<![A-Za-z_0-9])[av]\[", src[i]); col = m.end()   # the bracket that opens the trimscripts
        if where == "slice2": col = src[i].index("][", col) + 2
        return "%d:%d" % (i + 1, col)
    if a.verify:   # every line of a table against the model: the numbers are read, what must happen is worked out again
        bad = 0; lines = 0
        for n, line in enumerate(open(a.verify), 1):
            if line.startswith("#") or not line.strip(): continue
            fields = [f.strip() for f in line.rstrip("\n").split("|")]; call = fields[0]; lines += 1
            numbers = [MAX - int(t[2:]) if t[:2] == "M-" else MIN + int(t[2:]) if t[:2] == "m+" else int(t[1:]) for t in fields[1].split()]
            g = dict(zip(NAMES, numbers)); form, named = call[2:], call[0] == "n"
            new = outcome(form, named, g, 64); old = outcome(form, named, g, 32)
            want = [call, fields[1], new[0], position(call, new[1]) if new[0] != "fine" else "-", new[2]] + (["first host " + position(call, old[1])] if old != new else [])
            if fields != want: bad += 1; print("%s:%d: the model says: %s" % (a.verify, n, " | ".join(want)))
        print("trims: %d cases of %s against the model; %d that differ" % (lines, a.verify, bad))
        sys.exit(1 if bad else 0)
    chosen = []; seen = set(); counts = {}; tagcount = {}
    def key(form, named, g): return (form, named, tuple(g[n] for n in NAMES))
    def take(form, named, g, new, old, tags):
        chosen.append((form, named, g, new, old)); seen.add(key(form, named, g))
        for t in tags: tagcount[t] = tagcount.get(t, 0) + 1
        c = (("n_" if named else "v_") + form, klass(new)); counts[c] = counts.get(c, 0) + 1
    def klass(o):
        if o[0] != "fine": return o[0] + " " + ("at the row" if o[1].startswith("row") else "at the slice")
        return "fine, " + ("no element" if re.search(r" 0( \d+)* =$", " " + o[2].split(" ; ")[0]) else "elements")
    if a.random:
        while len(chosen) < a.random:
            form = r.choice(ORDER); named = r.randrange(2) == 0; g = draw(r, form)
            if key(form, named, g) in seen: continue
            tags = set(); new = outcome(form, named, g, 64, tags); old = outcome(form, named, g, 32, tags); take(form, named, g, new, old, tags)
    else:
        TAGS = ["row: no element, u - l is the least integer", "row: no element, u - l is one below the least integer", "row: no element, u - l far below the integers",
                "row: max int to - max int", "row: u - l is max int - 1", "row: u - l is max int", "row: u - l far above the integers",
                "row: a dimension of more elements than the integers count beside one of none", "row: a bound is the least integer of 32 bits",
                "trim: u - l is the least integer", "trim: u - l is one below the least integer", "trim: u - l far below the integers",
                "trim: u - l below the integers, the upper bound the least integer", "trim: u - l below the integers, the upper bound one below the least integer",
                "trim: from max int to - max int at max int", "trim: a dimension left as it is whose bounds lie further apart than the integers reach",
                "trim: the upper bound is max int", "trim: the upper bound is max int + 1", "trim: the upper bound is the least integer",
                "trim: the upper bound is one below the least integer", "trim: the upper bound is the greatest integer of 32 bits",
                "trim: the upper bound is one above the greatest integer of 32 bits", "trim: the lower bound is the least integer of 32 bits",
                "trim: the lower bound is one below the least integer of 32 bits",
                "row: both bounds in 32 bits, none between them, their difference beyond 32 bits",
                "trim: both bounds in 32 bits, none between them, their difference beyond 32 bits",
                "trim: u - l below the integers, the upper bound in them", "index: a subscript beyond 32 bits, of a row that has the element 0",
                "index: a trimmer's bound beyond 32 bits, of a row that has the element 0"]
        want = {}   # the quotas
        for form in ORDER:
            trims = any(isinstance(ix, T) and (ix.lo or ix.hi or ix.at) for s in FORMS[form][1] for ix in s)
            subs = any(isinstance(ix, S) or (isinstance(ix, T) and (ix.lo or ix.hi)) for s in FORMS[form][1] for ix in s)
            for p in ("n_", "v_"):
                want[(p + form, "fine, elements")] = 1
                if any(isinstance(ix, T) for s in FORMS[form][1] for ix in s): want[(p + form, "fine, no element")] = 1
                if subs: want[(p + form, "index at the slice")] = 1
                if trims: want[(p + form, "apart at the slice")] = 1
        tagwant = {t: 5 for t in TAGS}; beyond = [3]; first = {}   # (first: the outcomes of the first-stage engine that are its own)
        turns = 0
        while (any(counts.get(c, 0) < n for c, n in want.items()) or any(tagcount.get(t, 0) < n for t, n in tagwant.items()) or beyond[0] > 0
               or first.get("host at the slice", 0) < 8 or first.get("fine with a bound of 32 bits", 0) < 5):
            turns += 1; assert turns < LIMIT_TURNS, ([c for c, n in want.items() if counts.get(c, 0) < n], [t for t, n in tagwant.items() if tagcount.get(t, 0) < n], first)
            form = r.choice(ORDER); named = r.randrange(2) == 0; g = draw(r, form)
            if key(form, named, g) in seen: continue
            tags = set(); new = outcome(form, named, g, 64, tags); old = outcome(form, named, g, 32, tags)
            c = (("n_" if named else "v_") + form, klass(new)); useful = counts.get(c, 0) < want.get(c, 0) or any(tagcount.get(t, 0) < tagwant[t] for t in tags)
            if new[0] == "beyond" and beyond[0] > 0: beyond[0] -= 1; useful = True
            if old[0] == "host" and old[1].startswith("slice") and first.get("host at the slice", 0) < 8: first["host at the slice"] = first.get("host at the slice", 0) + 1; useful = True
            edge = old[0] == "fine" and any("of 32 bits" in t and ("greatest" in t or "least" in t) and "one " not in t for t in tags)
            if edge and first.get("fine with a bound of 32 bits", 0) < 5: first["fine with a bound of 32 bits"] = first.get("fine with a bound of 32 bits", 0) + 1; useful = True
            if useful: take(form, named, g, new, old, tags)
    chosen.sort(key=lambda c: (ORDER.index(c[0]), not c[1]))
    if a.counts:
        for c in sorted(counts): print("%-22s %-22s %d" % (c[0], c[1], counts[c]), file=sys.stderr)
        for t in sorted(tagcount): print("%-70s %d" % (t, tagcount[t]), file=sys.stderr)
        olds = {}
        for c in chosen: k = c[4][0] + (" (as the compiled engines)" if c[4] == c[3] else ""); olds[k] = olds.get(k, 0) + 1
        print("the first-stage reference engine:", olds, file=sys.stderr)
    print("# the cases of trims.a68 (tests/tools/rows-check.py): the alternative of its case clause | the bounds of the row l1 u1 l2 u2 l3 u3 and, for")
    print("# each dimension, a lower bound or subscript p, an upper bound q and a revised lower bound r (=n is n, M-n is max int - n, m+n is the")
    print("# least integer + n) | what must happen | where the failure is, line:column | the line the program prints | what the first-stage")
    print("# reference engine does where it is another thing.  fine: the slice is made.  index: the failure `bounds`, index outside the")
    print("# bounds of the row.  apart: the failure `implementation`, a bound, or the number of elements of a dimension, beyond the integers.  beyond:")
    print("# the failure `resource exhaustion`, a row beyond the address space.  host: the first-stage reference engine keeps bounds in the 32")
    print("# bits of its host and fails with `implementation` where those do not hold them.  Worked out from the rules by a model in exact")
    print("# integers (tests/tools/trims-gen.py, seed %d%s), not from an engine." % (a.seed, ", %d cases without quotas" % a.random if a.random else ""))
    for form, named, g, new, old in chosen:
        call = ("n_" if named else "v_") + form
        line = "%-17s | %s | %-6s | %-6s | %s" % (call, " ".join(token(g[n]) for n in NAMES), new[0], position(call, new[1]) if new[0] != "fine" else "-", new[2])
        if old != new: assert old[0] == "host", (call, g, new, old); line += " | first host " + position(call, old[1])
        print(line)
    if a.counts: print("trims-gen: %d cases" % len(chosen), file=sys.stderr)

if __name__ == "__main__":
    main()
