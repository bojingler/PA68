#!/usr/bin/env python3
"""vecgen.py: random programs whose DPAR FOR bodies a device may run (the profile `vec` of a68gen.py).

A program declares rows of every value mode a device takes, in every kind of storage a body can capture (VEC, HEAP, LOC
and flexible variables, rows a loop yielded, trims by name and by value, columns, fields of structures, rows of a module,
parameters), and computes with them in the bodies of DPAR FOR loops: formulas over every operation a device does, variables
of the body, choices, inner loops.  The loops stand at the outer level, in routines, in loops, in futures, in the
constituents of a parallel clause, in the units of a DPAR and in the body of another DPAR FOR; they begin anywhere, step
either way, run up to both ends of the integers, or make no turn.  Among them stand loops that no device runs (each with
the reason the compiler must give) and the library's operations on whole rows.

What a loop yields is told by its bounds, a hash in which any one wrong bit shows, and its first and last element; reals are
told by their bits.  A row that holds something that is no number is told twice: with one pattern for every such value, and on
a line that begins with ~ with how many there are and the bits as they are.

Every text says of itself what is expected of it, so that it can be judged alone, also after it has been reduced:
  - the first line: the switches it needs, the check that is meant to fail (or none);
  - the PR check ... PR behind it: the checks its operations take, whatever the command line says;
  - in a third of the programs that are to fail nowhere, behind the program the text of a module that is compiled apart, under the checks that the program does not have, and as the last loop
    one whose body has operations of both (X310; `parts` takes the two texts apart; its head says that it fails `perhaps`);
  - a body calls routines too: small ones of the program, one that is a parameter of the routine around the loop and is given another routine at
    every call, one declared where the loop is repeated, so that its text is the same and what it reads is not (`handed`);
  - behind the head of every loop: `{ loop 3: eligible }`, `{ loop 3: no, REASON }` (`{ loop 3: no }`: for more than one reason) or, for a body that calls a routine
    which the launch finds no text for, `{ loop 3: kept }`; behind it how many times the loop runs: `2 runs`, and each time it
    must ask for a device, or `at most 2 runs`; the storage of the rows its body reads, the furthest from a device named:
    `rows: VEC` (a device that shares the host's memory reaches them, lent as they are), `rows: HEAP` (a device with
    memory of its own gets copies of them), `rows: LOC` (the stack: no device); and `may leave the numbers` where a value
    that is no number may arise, which raises the flag also where nothing checks: `{ loop 3: eligible, 2 runs; rows: VEC }`.
    The loop that is meant to fail ends its note with `fails'.
    "rows: VEC" on the first line: every row that a body of the program reads lies in storage that a device sharing the
    host's memory reaches, and is lent to the body.  "rows: VEC, plainly read": and the compiler's table of vector
    generators sees every body that reads one.
The integers are followed by intervals: under a check nothing overflows that was not meant to, and a subscript is always
within its row and a dimension its row's (no program reads outside a row without the check that finds it).

Loops that run beside each other (constituents of a parallel clause, units of a DPAR, a future and what the program does before
it awaits it) are different loops over different rows; where nothing checks the reals one of them may make a value that is
no number, and the other none.  A loop that runs again meets another value, on which its result hangs, and a routine that is
called again other rows (`turned`, `again`).

What occurs is not left to chance where it matters: places, sources, ranges, result modes, operations that fail and their
iterations are dealt out like cards (`deal`), so that a batch of consecutive seeds has each of them.

`generate (seed, size)` yields the text; `shapes (text)` what the text's own notes say occurs in it."""
import contextlib, math, random, re, struct

# ---- the modes ----
INTS = {"i64": 64, "i32": 32, "i16": 16, "i8": 8, "i128": 128}
BITS = {"b64": 64, "b32": 32, "b16": 16, "b8": 8, "b128": 128}
REALS = {"r64": 64, "r32": 32}
WIDTH = {**INTS, **BITS, **REALS}
MODES = list(INTS) + list(REALS) + list(BITS) + ["bool", "char"]
SIZES = {128: "LONG ", 64: "", 32: "SHORT ", 16: "SHORT SHORT ", 8: "SHORT SHORT SHORT "}
FAR = 1 << 63


def decl(t):
    if t == "bool": return "BOOL"
    if t == "char": return "CHAR"
    return SIZES[WIDTH[t]] + {"i": "INT", "r": "REAL", "b": "BITS"}[t[0]]


def prefix(t): return SIZES[WIDTH[t]]
def shorten(t): return prefix(t).replace("LONG", "LENG").replace("SHORT", "SHORTEN")   # (from 64 bits to the size of t)
def lengthen(t): return prefix(t).replace("LONG", "SHORTEN").replace("SHORT ", "LENG ")
def named(t): return prefix(t).lower().replace(" ", "_")
def low(t): return -(1 << (WIDTH[t] - 1))
def high(t): return (1 << (WIDTH[t] - 1)) - 1
def number(v): return str(v) if v >= 0 else "- %d" % -v if v > -FAR else "- 9223372036854775807 - 1"


def int_denotation(v, t):
    p = prefix(t)
    if v == low(t): return "(- %s%d - %s1)" % (p, high(t), p)
    return "(- %s%d)" % (p, -v) if v < 0 else "(%s%d)" % (p, v) if p else str(v)


def real_bits(v, t): return struct.unpack("<q", struct.pack("<d", v))[0] if t == "r64" else struct.unpack("<i", struct.pack("<f", v))[0]


# the ends and the edges of every size; the reals by their bits (both zeros, infinities, what is no number, halves, the least)
INT_EDGES = {t: [0, 1, -1, 2, -2, 3, 7, -7, high(t), low(t), high(t) - 1, low(t) + 1] for t in INTS}
INT_EDGES["i64"] += [2**31 - 1, 2**31, -2**31, 2**32, 2**53 + 1, -2**62, 3037000500, 1000000007]
INT_EDGES["i32"] += [46341, -46341, 65536, 2**24 + 1, -2**30]
INT_EDGES["i16"] += [181, 182, 255, -2**14]
INT_EDGES["i8"] += [11, 12, 64, -64]
INT_EDGES["i128"] += [2**63 - 1, 2**63, -2**63, -2**63 - 1, 2**64 - 1, 2**64, -2**64, 2**64 + 1, 2**32, 13043817825332782212, 13043817825332782213, 1000000007, 1000000000000000003, (2**127 - 1) // 3]
REAL_EDGES = {
    "r64": [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 1.5, -2.5, 0.49999999999999994, 4503599627370495.5, 2.0**53, 2.0**53 + 2, 2.0**63,
            -2.0**63, 9223372036854774784.0, -9223372036854777856.0, 1.7976931348623157e308, 2.2250738585072014e-308, 5e-324, 0.1, 1 / 3, -3.5],
    "r32": [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 1.5, -2.5, 0.4999999701976776, 8388607.5, 2.0**24, 2.0**24 + 2, 2.0**31, -2.0**31, 2.0**63,
            3.4028234663852886e38, 1.1754943508222875e-38, 1.401298464324817e-45, 0.1, 1 / 3, -3.5]}
NO_NUMBER = {"r64": [real_bits(math.inf, "r64"), real_bits(-math.inf, "r64"), 0x7ff8000000000000, 0x7ff8000000000123, -(1 << 51)],
             "r32": [real_bits(math.inf, "r32"), real_bits(-math.inf, "r32"), 0x7fc00000, 0x7fc00123, -(1 << 22)]}
TAME = {"r64": 2.0**53 + 2, "r32": 2.0**24 + 2}   # the edges that a real under its check may have: no sum or product of them is lost
LARGEST = {"r64": 1.0e300, "r32": 1.0e37}   # what a formula that is to stay finite may reach

# ---- the classes that are dealt out ----
RESULTS = ["i64", "r64", "i32", "r32", "i16", "r64", "i8", "bool", "char", "b64", "b32", "b16", "b8", "i64", "r32", "i128", "b128", "i128"]
SOURCES = ["vec", "heap", "loc", "flex", "yield", "vecname", "trimname", "trimvalue", "column", "special", "matrix", "field", "module", "fed", "special", "special"]
PLACES = ["top", "block", "routine", "parameter", "name parameter", "pure parameter", "repeat", "future", "par", "unit", "nested", "inner routine"]
RANGES = ["to", "to", "from", "by", "down", "last", "first", "bounds", "none", "few"]
KINDS = ["free", "fail", "checked", "fail", "free", "fail", "real free", "fail", "integers free", "free"]
POSITIONS = ["first", "second", "middle", "last but one", "last"]
# the iterations that fail: (name, the check that finds it or None, the mode of the failing formula)
FAILURES = ([("overflow " + o + " " + t, "overflow", t) for t in INTS for o in ("plus", "times")]
            + [("overflow minus i64", "overflow", "i64"), ("overflow neg i16", "overflow", "i16"), ("overflow abs i32", "overflow", "i32"), ("overflow neg i64", "overflow", "i64"),
               ("overflow plusab i8", "overflow", "i8"), ("overflow timesab i64", "overflow", "i64"), ("overflow minusab i32", "overflow", "i32"),
               ("overflow shorten i32", "overflow", "i32"), ("overflow shorten i16", "overflow", "i16"), ("overflow shorten i8", "overflow", "i8"),
               ("overflow minus i128", "overflow", "i128"), ("overflow neg i128", "overflow", "i128"), ("overflow abs i128", "overflow", "i128"), ("overflow plusab i128", "overflow", "i128"),
               ("overflow minusab i128", "overflow", "i128"), ("overflow timesab i128", "overflow", "i128"), ("overflow shorten i64", "overflow", "i64"), ("overflow over i128", "overflow", "i128"),
               ("overflow overab i128", "overflow", "i128"), ("zero over i128", None, "i128"), ("zero mod i128", None, "i128"), ("zero modab i128", None, "i128"),
               ("bounds place b64", "bounds", "bool"), ("bounds place b16", "bounds", "bool"), ("bounds place b128", "bounds", "bool"),
               ("overflow over i64", "overflow", "i64"), ("overflow overab i16", "overflow", "i16"), ("overflow entier", "overflow", "i64"), ("overflow round", "overflow", "i64"), ("overflow short entier", "overflow", "i32"), ("overflow short round", "overflow", "i32"),
               ("zero over i64", None, "i64"), ("zero mod i32", None, "i32"), ("zero over i8", None, "i8"), ("zero modab i64", None, "i64"), ("zero overab i16", None, "i16"),
               ("bounds one", "bounds", "r64"), ("bounds below", "bounds", "i64"), ("bounds first of two", "bounds", "r64"), ("bounds second of two", "bounds", "i64"), ("bounds far", "bounds", "i64"),
               ("bounds dimension", "bounds", "i64"), ("bounds dimension far", "bounds", "i64"),
               ("repr negative", None, "char"), ("repr surrogate", None, "char"), ("repr beyond", None, "char"),
               ("overflow power i64", "overflow", "i64"), ("overflow power i16", "overflow", "i16"), ("overflow power i128", "overflow", "i128"), ("negative power i64", None, "i64"), ("negative power i128", None, "i128"),
               ("real power", "real", "r64"), ("real zero power", "real", "r64"), ("real short power", "real", "r32"),
               ("real plus", "real", "r64"), ("real times", "real", "r64"), ("real short times", "real", "r32"), ("real divide by zero", "real", "r64"), ("real zero by zero", "real", "r64"),
               ("real short divide", "real", "r32"), ("real root", "real", "r64"), ("real leng", "real", "r32"), ("real shorten", "real", "r32"), ("real int divide", "real", "r64"), ("real divab", "real", "r64"),
               ("assert", None, "bool"), ("assert of the control", None, "bool")])
# the bodies no device runs: (name, the reason the compiler gives; kept: eligible, and a launch finds no text for what it calls; eligible: a value
# of a frame further out that goes with the launch)
REFUSED = [("real power", "an operation of the standard environment no device does"),
           ("exponential", "an operation of the standard environment no device does"), ("text of a number", "a united value"),
           ("structure", "a captured value of a mode no device holds"), ("long real", "a value of a mode no device holds"),
           ("complex", "a widening no device makes"), ("union", "a united value"), ("names compared", "a comparison of names"),
           ("local row", "a name made in the body that is no variable of a plain value"), ("heap", "storage made on the host"), ("display", "storage made on the host"),
           ("trim in the body", "a slice that is no subscript of a captured row"), ("task", "a task"), ("C", "a call of C"),
           ("recursion", "kept"), ("unwritten", "a variable or a slot of the body read where a path has not written it"),
           ("read by a chosen name", "a variable or a slot of the body read where a path has not written it"), ("skip", "a value of a mode no device holds"), ("truth values of bits", "a widening no device makes"), ("small real", "a value of a mode no device holds"),
           ("routine value", "a call of a routine"), ("routine made in the body", "a call of a routine"), ("row held", "a value kept in a slot that a device does not hold"),
           ("standard environment", "eligible"), ("written in a loop", "a variable or a slot of the body read where a path has not written it"),
           ("written in a case clause", "a variable or a slot of the body read where a path has not written it"), ("text", "a value of a mode no device holds"), ("field of an element", "a captured value of a mode no device holds")]
# variables that are declared without a value and read first
REFUSED += [("no value given " + q, "a name made in the body that is no variable of a plain value" if q == "text" else "a variable or a slot of the body read where a path has not written it")
                        for q in ("i64", "i32", "i8", "r64", "r32", "b64", "b8", "bool", "in a loop", "text")]

HEAD = """  PROC (REF INT, REF REAL, INT) VOID bits_of_reals = NEST C "memcpy";
  PROC (REF SHORT INT, REF SHORT REAL, INT) VOID bits_of_short_reals = NEST C "memcpy";
  PROC (REF REAL, REF INT, INT) VOID reals_of_bits = NEST C "memcpy";
  PROC (REF SHORT REAL, REF SHORT INT, INT) VOID short_reals_of_bits = NEST C "memcpy";
  PROC tell = (STRING what, INT at, REF [] INT e) VOID:   { the bounds, a hash in which any one wrong bit shows, both ends }
    BEGIN INT n = UPB e; INT h := 0; FOR q TO n DO h := (h * 31 + e[q] MOD 1000000007) MOD 1000000007 OD;
          print ((what, whole (at, 0), ":", whole (at + n - 1, 0), " ", whole (h, 0), (n >= 1 | " " + whole (e[1], 0) + " " + whole (e[n], 0) | ""), newline))
    END;"""
TELL = {
    # (of 128 bits the low and the high word of each)
    "i128": """  PROC tell_i128 = (STRING what, [] LONG INT r) VOID:
    BEGIN [1 : 2 * ELEMS r] INT e; FOR q TO ELEMS r DO LONG BITS b = BIN r[LWB r + q - 1]; e[2 * q - 1] := ABS SHORTEN b; e[2 * q] := ABS SHORTEN (b SHR 64) OD; tell (what, LWB r, e) END;""",
    "b128": """  PROC tell_b128 = (STRING what, [] LONG BITS r) VOID:
    BEGIN [1 : 2 * ELEMS r] INT e; FOR q TO ELEMS r DO LONG BITS b = r[LWB r + q - 1]; e[2 * q - 1] := ABS SHORTEN b; e[2 * q] := ABS SHORTEN (b SHR 64) OD; tell (what, LWB r, e) END;""",
    "i64": """  PROC tell_i64 = (STRING what, [] INT r) VOID: BEGIN [1 : ELEMS r] INT e := r[@ 1]; tell (what, LWB r, e) END;""",
    "bool": """  PROC tell_bool = (STRING what, [] BOOL r) VOID:
    BEGIN [1 : ELEMS r] INT e; FOR q TO UPB e DO e[q] := ABS r[LWB r + q - 1] OD; tell (what, LWB r, e) END;""",
    "char": """  PROC tell_char = (STRING what, [] CHAR r) VOID:
    BEGIN [1 : ELEMS r] INT e; FOR q TO UPB e DO e[q] := ABS r[LWB r + q - 1] OD; tell (what, LWB r, e) END;""",
    "r64": """  PROC tell_r64 = (STRING what, [] REAL r) VOID:   { by their bits; what is no number: as it is on a line of its own, with how many there are, and as -1 }
    BEGIN INT n = ELEMS r; [1 : n] INT e; [1 : n] REAL y := r[@ 1]; INT none := 0;
          IF n > 0 THEN bits_of_reals (e[1], y[1], 8 * n) FI;
          FOR q TO n DO (y[q] /= y[q] | none +:= 1) OD;
          IF none > 0 THEN tell ("~" + what + whole (none, 0) + " of them, ", LWB r, e); FOR q TO n DO (y[q] /= y[q] | e[q] := -1) OD FI;
          tell (what, LWB r, e)
    END;""",
    "r32": """  PROC tell_r32 = (STRING what, [] SHORT REAL r) VOID:
    BEGIN INT n = ELEMS r; [1 : n] SHORT INT b; [1 : n] INT e; [1 : n] SHORT REAL y := r[@ 1]; INT none := 0;
          IF n > 0 THEN bits_of_short_reals (b[1], y[1], 4 * n) FI;
          FOR q TO n DO (y[q] /= y[q] | none +:= 1); e[q] := LENG b[q] OD;
          IF none > 0 THEN tell ("~" + what + whole (none, 0) + " of them, ", LWB r, e); FOR q TO n DO (y[q] /= y[q] | e[q] := -1) OD FI;
          tell (what, LWB r, e)
    END;"""}
for _t in ("i32", "i16", "i8"):
    TELL[_t] = """  PROC tell_%s = (STRING what, [] %s r) VOID:
    BEGIN [1 : ELEMS r] INT e; FOR q TO UPB e DO e[q] := %sr[LWB r + q - 1] OD; tell (what, LWB r, e) END;""" % (_t, decl(_t), lengthen(_t))
for _t in ("b64", "b32", "b16", "b8"):
    TELL[_t] = """  PROC tell_%s = (STRING what, [] %s r) VOID:
    BEGIN [1 : ELEMS r] INT e; FOR q TO UPB e DO %s b = r[LWB r + q - 1]; %s half = %s; e[q] := (b >= half | - 1 - %sABS (b AND NOT half) | %sABS b) OD; tell (what, LWB r, e) END;""" % (
        _t, decl(_t), decl(_t), decl(_t), "%s16r%x" % (prefix(_t), 1 << (WIDTH[_t] - 1)), lengthen(_t), lengthen(_t))


def certain(count):
    """the classes and operations that occur with certainty in any so many programs of consecutive seeds: what is dealt out like
    cards returns at once, what is drawn has been counted over long runs of seeds, and the numbers here lie above what was found"""
    ints, reals = list(INTS), list(REALS); compare = ("=", "/=", "<", "<=", ">", ">="); found = []
    for every, names in (
            (30, ["result " + t for t in MODES] + ["place " + p for p in PLACES] + ["kind " + k for k in KINDS] + ["range " + r for r in RANGES]
                 + ["range failing", "another value", "another row", "loops beside each other", "choice", "case", "elif", "while", "inner loop", "assigning statement", "repr", "a body that calls a routine", "handed top", "handed block", "handed repeat", "rows in VEC storage alone", "rows plainly read"]),
            (40, ["source " + x for x in ("vec", "heap", "loc", "yield", "trim", "column", "field")] + ["library", "completer", "jump over", "jump back"]),
            (100, ["%s %s" % (o, t) for t in ints for o in ("plus", "minus", "times", "mod", "neg", "assigning", "from max", "leng", "shorten", "power")]
                  + ["%s %s" % (o, t) for t in ("i64", "i32") for o in ("entier", "round")] + ["%s i64" % o for o in ("sign", "abs char", "abs bool", "bounds", "id", "enquiry")]
                  + ["%s %s" % (o, t) for t in reals for o in ("plus", "minus", "times", "divide", "neg", "abs", "root", "constant", "widened", "ints divided", "leng or shorten", "id", "times and plus", "mixed", "assigning", "power")]
                  + ["%s %s" % (o, t) for t in BITS for o in ("AND", "OR", "XOR", "NOT", "SHL", "SHR", "BIN", "elem")] + ["and", "or", "not", "andth", "odd", "included", "truths", "bits", "chars", "name held", "name chosen"]
                  + ["two routines handed", "a routine handed that reads a row", "two iterations fail", "many captures", "a dozen captures", "a record beyond a kilobyte", "a flag beside none", "reals without a check", "source flex", "source module", "chained"] + ["fails at the %s iteration" % p for p in POSITIONS]),
            (180, ["%s %s" % (o, t) for t in ints for o in ("abs", "abs bits", "over")] + ["%s %s" % (o, t) for t in BITS for o in ("leng", "shorten")]),
            (320, ["%s %s" % (o, t) for t in BITS for o in ("SET", "CLEAR", "test")]), (1000, ["by -1 " + t for t in ints]),
            (400, ["fails " + f[0] for f in FAILURES]),
            (320, ["%s %s" % (o, t) for t in ints + reals for o in compare]
                  + ["%s %s" % (o, t) for t in ints for o in ("overab", "modab")] + ["divab r64", "divab r32", "iterations fail from one on"]),
            (1000, ["bounds", "a module compiled apart", "the bounds of a computed dimension", "a row without elements", "a step of zero"] + ["refused " + x[0] for x in REFUSED] + ["%s %s" % (o, u) for u in ("i64 r64", "r64 i64", "i32 r32", "r32 i32") for o in compare])):
        if count >= every: found += names
    return list(dict.fromkeys(found))


class Value:
    """a unit of the body: its text and, for a number, the interval it lies in (None: anything, also what is no number)"""
    __slots__ = ("text", "lo", "hi")

    def __init__(self, text, lo=None, hi=None): self.text, self.lo, self.hi = text, lo, hi
    def within(self, a, b): return self.lo is not None and self.lo >= a and self.hi <= b
    def par(self):
        s = self.text
        if s[0] == "(":
            d = 0
            for k, c in enumerate(s):
                d += (c == "(") - (c == ")")
                if d == 0:
                    if k == len(s) - 1: return s
                    break
        return s if all(c.isalnum() or c == "_" for c in s) else "(%s)" % s


class Row:
    """a row a body may capture: the name, the elements' mode, the bounds of its dimensions, the interval of its elements,
    whether a device that shares the host's memory reaches it (it lies in VEC storage and the body is lent it)"""

    def __init__(self, name, t, dims, lo=None, hi=None, writable=False, storage="value", near=False):
        self.name, self.t, self.dims, self.lo, self.hi, self.writable, self.storage, self.near = name, t, dims, lo, hi, writable, storage, near

    def renamed(self, name, near): return Row(name, self.t, self.dims, self.lo, self.hi, False, self.storage, near)


class Loop:
    def __init__(self, k): self.k, self.note = k, "eligible"


CLOSERS = re.compile(r"\s*(FI|OD|ELSE|ELIF|OUT|ESAC|END|\))")


APART = "COMMENT a module of its own, compiled apart with --check="   # (X310: the line between the program's text and the module's)


def parts(text):
    """the program's text, the module's or None, and the module's checks"""
    own, line, module = text.partition("\n" + APART); return (own + "\n", module.partition("COMMENT\n")[2], module.split(" ", 1)[0]) if line else (text, None, None)


def settled(text):
    """the text without a semicolon before the end of a clause: every statement ends its line with one, so that a line can be dropped"""
    lines = text.split("\n")
    for k in range(len(lines) - 1):
        if lines[k].endswith(";") and CLOSERS.match(lines[k + 1]): lines[k] = lines[k][:-1]
    return "\n".join(lines)


def deal(what, cards, x):
    """the x-th card of an endless sequence in which every len (cards) consecutive ones are all the cards, in some order"""
    b, q = divmod(x, len(cards)); return shuffled(what, cards, b)[q]


def shuffled(what, cards, b):
    order = list(range(len(cards))); random.Random("%s %d" % (what, b)).shuffle(order); return [cards[k] for k in order]


def position(x):
    """where the x-th failure stands: the failures that one check finds are dealt the positions among themselves"""
    b, q = divmod(x, len(FAILURES)); check = lambda f: f[0].split()[0]; order = shuffled("failure", FAILURES, b); mine = check(order[q])
    return deal("position of " + mine, POSITIONS, b * sum(check(f) == mine for f in FAILURES) + sum(check(f) == mine for f in order[:q]))


class Gen:
    def __init__(self, seed, size=12):
        self.seed, self.r, self.loops = seed, random.Random("vec %d" % seed), max(2, 1 + size // 3)
        self.kind = deal("kind", KINDS, seed); self.vector = deal("rows", [True, False, False], seed)
        self.ordinal = seed // len(KINDS) * KINDS.count("fail") + sum(1 for s in range(seed % len(KINDS)) if deal("kind", KINDS, seed - seed % len(KINDS) + s) == "fail")   # (of the failing programs)
        self.fail = deal("failure", FAILURES, self.ordinal) if self.kind == "fail" else None
        if self.fail and "dimension" in self.fail[0]: self.vector = False   # (whose bounds a body asks, that row is a copy on the heap)
        self.checks = self.choose_checks(); self.gnu = self.r.random() < 0.35 or self.fail is not None and self.fail[0].startswith("assert")   # (ASSERT, XOR of truth values, ANDTH, min int, infinity)
        self.count = 0; self.rows, self.scalars, self.routines = [], [], []; self.out, self.used, self.modules, self.classes = [], set(), [], []
        self.locals, self.free_special, self.ops, self.turn = [], False, [], None
        self.h = random.Random("vec, routines handed, %d" % seed); self.what = ""; self.called = 0   # (V8g)
        self.q = random.Random("vec, the second loop, %d" % seed)   # (for what was added to the programs of a seed without another draw between the old ones)

    # ---- the checks of the program ----
    def choose_checks(self):
        r = self.r
        if self.kind == "checked": return {"bounds", "overflow", "real"}
        if self.kind == "free": return set() if r.random() < 0.7 else {"bounds"}
        if self.kind == "real free": return {"bounds", "overflow"} if r.random() < 0.7 else {"overflow"}
        if self.kind == "integers free": return {"bounds", "real"} if r.random() < 0.7 else {"real"}
        need = self.fail[1]
        c = {"bounds", "overflow", "real"} if r.random() < 0.6 else {x for x in ("bounds", "overflow", "real") if r.random() < 0.5}
        return c | ({need} if need else set())

    @property
    def wraps(self): return "overflow" not in self.checks
    @property
    def reals_flow(self): return "real" not in self.checks

    def fresh(self, p):
        self.count += 1
        return "%s%d" % (p, self.count)

    def did(self, op): self.ops.append(op)

    @contextlib.contextmanager
    def other_draws(self, own=None):
        """what is made here draws from a sequence of its own"""
        kept = self.r; self.r = own or self.q
        try: yield self.r
        finally: self.r = kept

    # ---- denotations ----
    def literal(self, t):
        r = self.r
        if t[0] == "i":
            v = r.choice([0, 1, 2, 3, 5, 7, 10, 13, 100, 119]) * r.choice([1, 1, -1]) if r.random() < 0.7 else r.choice(INT_EDGES[t])
            return Value(int_denotation(v, t), v, v)
        if t[0] == "r":
            s = r.choice(["0.0", "1.0", "2.0", "0.5", "0.1", "3.25", "0.333333333333333333", "1.00000005960464477539063", "16777217.0", "123456.789", "4.9e-3", "7.0", "1.0e10", "1.0e-10",
                          "1.0e-40", "1.17549435e-38"] + (["5.0e-324", "2.2250738585072011e-308", "1.0e100"] if t == "r64" else []))
            m = r.random() < 0.3; v = float(s)
            return Value("(%s%s%s)" % ("- " if m else "", prefix(t), s), -v if m else v, -v if m else v)
        if t == "bool": return Value(r.choice(["TRUE", "FALSE"]))
        if t == "char": return Value(r.choice(['"a"', '"Z"', '" "', '"7"', "blank", "null_character"]))
        w = WIDTH[t]
        if self.gnu and w > 8 and r.random() < 0.15: return Value(named(t) + "max_bits")
        return Value("(%s16r%x)" % (prefix(t), r.choice([0, 1, (1 << w) - 1, 1 << (w - 1), 0xf0, ((1 << w) - 1) // 3 * 2, r.getrandbits(w)])))

    # ---- fitting a value: within an interval, not zero ----
    def fit(self, v, t, a, b):
        """the integer v, brought into a .. b where its interval does not say that it lies there"""
        if v.within(a, b): return v
        p = prefix(t)
        if a < 0 < b and self.r.random() < 0.5: a = 0   # a remainder as it is
        m = min(b - a + 1, high(t)); s = "%s MOD %s%d" % (v.par(), p, m)
        if a: s = "%s %s %s%d" % (s, "+" if a > 0 else "-", p, abs(a))
        return Value("(%s)" % s, a, a + m - 1)

    def not_zero(self, v, t):
        if v.lo is not None and (v.lo > 0 or v.hi < 0): return v
        z = self.fresh("z"); p = prefix(t)
        return Value("(%s %s = %s; (%s = %s0 | %s1 | %s))" % (decl(t), z, v.text, z, p, p, z), low(t), high(t)) if v.lo is None else Value(
            "(%s %s = %s; (%s = %s0 | %s1 | %s))" % (decl(t), z, v.text, z, p, p, z), min(v.lo, 1), max(v.hi, 1))

    # ---- subscripts ----
    def subscript(self, lw, up, d):
        """an INT unit that lies within lw .. up: the control of the loop as it is, moved or turned round, an element of a row, any formula"""
        r = self.r
        if self.turn is not None and r.random() < 0.7:
            a, b, step, n = self.turn; c = []
            if lw <= a and b <= up: c += ["i"] * 3
            if b - a <= up - lw:
                k = r.choice([lw - a, up - b])
                if k > 0 and k < FAR: c.append("i + %d" % k)
                if k < 0 and k > -FAR: c.append("i - %d" % -k)
                k = r.choice([lw + b, up + a])
                if -FAR < k < FAR: c.append("%s - i" % number(k))
            elif n <= up - lw + 1 and self.start is not None and b - a < FAR:
                s, base = abs(step), self.start
                c.append("(i - %s) OVER %d + %s" % (("(%s)" % number(base) if base < 0 else number(base)), s, number(lw)) if step > 0 else
                         "(%s - i) OVER %d + %s" % (number(base), s, number(lw)))
            if c: return self.move(r.choice(c))
        if r.random() < 0.15: return number(r.randint(lw, up))
        v = self.expr("i64", d - 1) if d > 0 and self.nest < 3 and r.random() < 0.6 else self.leaf("i64")
        return self.move(self.fit(v, "i64", lw, up).text)

    @staticmethod
    def move(s): return s.replace("+ - ", "- ").replace("- - ", "+ ")

    # ---- leaves ----
    nest = 0; start = None

    def edge(self, t):
        """an element of a captured row that holds the ends and edges of the mode t, where there is one: the operand of an operation itself"""
        c = [row for row in self.rows if row.t == t and row.name in self.edged and (self.free_special or row.lo is not None)] if self.nest < 3 else []
        if not c: return None
        x = self.r.choice(c); self.nest += 1; s = "%s[%s]" % (x.name, ", ".join(self.subscript(l, u, 1) for l, u in x.dims)); self.nest -= 1
        return Value(s, x.lo, x.hi)

    def leaf(self, t):
        r = self.r; c = []
        for row in self.rows if self.nest < 3 else []:
            if row.t == t and all(u >= l for l, u in row.dims) and (self.free_special or row.lo is not None or t[0] != "r"): c += [row] * (4 if row.name in self.favoured else 2)
        c += [x for x in self.scalars if x[1] == t] + [x for x in self.locals if x[1] == t] * 3
        if t == "i64" and self.turn is not None: c += [("i", "i64", self.turn[0], self.turn[1])] * 2
        if not c or r.random() < 0.12: return self.literal(t)
        x = r.choice(c)
        if not isinstance(x, Row): return Value(x[0], x[2], x[3])
        self.nest += 1
        s = "%s[%s]" % (x.name, ", ".join(self.subscript(l, u, 1) for l, u in x.dims))
        self.nest -= 1
        return Value(s, x.lo, x.hi)

    # ---- formulas ----
    def expr(self, t, d):
        r = self.r
        if d <= 0 or r.random() < 0.08: return self.leaf(t)
        if r.random() < 0.2:
            x = self.edge(t)
            if x: return x
        c = [q for q in self.routines if q[1] == t] if self.calls and self.called < 4 else []   # (a launch takes eight calls, those of the routines among them)
        if c and r.random() < 0.5:
            self.called += 1
            name, _, ps, lo, hi = r.choice(c)
            return Value("%s (%s)" % (name, ", ".join(self.argument(p, a, b, d - 1) for p, a, b in ps)), lo, hi)
        x = r.random(); b = "BOOL " if t == "bool" else ""
        if x > 0.98:
            c, u, v = self.expr("bool", 1), self.expr(t, d - 1), self.expr(t, d - 1); l = self.fresh("l"); self.did("completer")
            return self.union("%s((%s | GOTO %s); %s EXIT %s: %s)" % (b, c.text, l, u.text, l, v.text), u, v)
        if x < 0.10:
            c, u, v = self.expr("bool", d - 1), self.expr(t, d - 1), self.expr(t, d - 1); self.did("choice")
            return self.union("%s(%s | %s | %s)" % (b, c.text, u.text, v.text), u, v)
        if x < 0.13:
            k, u, v, w, o = self.expr("i64", d - 1), self.expr(t, d - 1), self.expr(t, d - 2), self.expr(t, d - 2), self.expr(t, d - 2); self.did("case")
            return self.union("%s(CASE %s MOD 5 IN %s, %s, %s OUT %s ESAC)" % (b, k.par(), u.text, v.text, w.text, o.text), u, v, w, o)
        if x < 0.15:
            c, e, u, v, w = self.expr("bool", d - 1), self.expr("bool", d - 2), self.expr(t, d - 2), self.expr(t, d - 2), self.expr(t, d - 2); self.did("elif")
            return self.union("%s(%s | %s |: %s | %s | %s)" % (b, c.text, u.text, e.text, v.text, w.text), u, v, w)
        return {"i": self.integer, "r": self.real}.get(t[0], self.truth if t == "bool" else self.char if t == "char" else self.bits)(t, d)

    def argument(self, t, lo, hi, d):
        v = self.expr(t, d)
        if t[0] == "i" and lo is not None: v = self.fit(v, t, lo, hi)
        if t[0] == "r" and lo is not None and not v.within(lo, hi): v = self.literal(t) if self.r.random() < 0.5 else Value("(%s z = %s; (ABS z < %s1.0e5 | z | %s1.0))" % (decl(t), v.text, prefix(t), prefix(t)), -1e5, 1e5)
        return v.text

    @staticmethod
    def union(s, *vs):
        return Value(s, min(v.lo for v in vs), max(v.hi for v in vs)) if all(v.lo is not None for v in vs) else Value(s)

    def settled(self, s, t, lo, hi):
        """an integral formula with the interval its operands give it: None where a check would find it"""
        if low(t) <= lo and hi <= high(t): return Value(s, lo, hi)
        return Value(s, low(t), high(t)) if self.wraps else None

    def small(self, t, d, share=1):
        """an operand whose sum or product with another one (share 1: a sum, 2: a product) stays within the mode"""
        v = self.expr(t, d)
        if self.wraps or v.lo is None and False: return v
        w = WIDTH[t]; m = high(t) // 2 if share == 1 else (1 << ((w - 1) // 2)) - 1
        return v if v.within(-m, m) else self.fit(v, t, -m, m)

    def span(self, v, t): return (v.lo, v.hi) if v.lo is not None else (low(t), high(t))

    def integer(self, t, d):
        r = self.r; w = WIDTH[t]; p = prefix(t); D = decl(t); e = lambda ty=t, k=1: self.expr(ty, d - k)
        o = r.choice(["plus", "minus", "times", "plus", "minus", "times", "over", "mod", "neg", "abs", "assigning", "assigning", "abs bits", "from max", "leng", "shorten", "power"]
                     + (["sign", "entier", "round", "abs char", "abs bool", "bounds", "sign", "id", "enquiry"] if w == 64 else ["entier", "round"] if w == 32 else []))
        if w >= 32 and r.random() < 0.3 and self.edge("r%d" % w): o = r.choice(["entier", "round"])   # (the halves, the odd numbers without a half)
        if w == 64 and self.asks and self.rows and r.random() < 0.15: o = "bounds"
        self.did(o + " " + t)
        if o in ("plus", "minus", "times", "assigning"):
            q = r.choice(["+", "-", "*"]) if o == "assigning" else {"plus": "+", "minus": "-", "times": "*"}[o]
            a, b = self.small(t, d - 1, 2 if q == "*" else 1), self.small(t, d - 1, 2 if q == "*" else 1)
            (al, ah), (bl, bh) = self.span(a, t), self.span(b, t)
            lo, hi = (al + bl, ah + bh) if q == "+" else (al - bh, ah - bl) if q == "-" else (min(al * bl, al * bh, ah * bl, ah * bh), max(al * bl, al * bh, ah * bl, ah * bh))
            z = self.fresh("z")
            v = self.settled("(%s %s := %s; %s %s:= %s; %s)" % (D, z, a.text, z, q, b.par(), z) if o == "assigning" else "(%s %s %s)" % (a.par(), q, b.par()), t, lo, hi)
            return v or self.fit(a, t, -(1 << (w // 2 - 2)), 1 << (w // 2 - 2))
        if o in ("over", "mod"):
            a, b = e(), self.not_zero(e(), t)
            if r.random() < 0.1:   # (by -1, also the least of all: the quotient that no processor has)
                self.did("by -1 " + t); b = Value("(- %s1)" % p, -1, -1)
                if r.random() < 0.5: a = Value("(- %smax_int - %s1)" % (named(t), p), low(t), low(t))
            (al, ah), (bl, bh) = self.span(a, t), self.span(b, t); m = max(abs(al), abs(ah))
            ab = r.random() < 0.35; z = self.fresh("z")
            s = "(%s %s := %s; %s %s %s; %s)" % (D, z, a.text, z, "OVERAB" if o == "over" else "MODAB", b.par(), z) if ab else "(%s %s %s)" % (a.par(), o.upper(), b.par())
            if ab: self.did(o + "ab " + t)
            if o == "mod": return Value(s, 0, max(abs(bl), abs(bh)) - 1)
            v = self.settled(s, t, -m, m)
            return v or a
        if o in ("neg", "abs", "id"):
            a = e(); al, ah = self.span(a, t); m = max(abs(al), abs(ah))
            s = "(%s%s)" % ({"neg": "- ", "abs": "ABS ", "id": "+ "}[o], a.par())
            return (Value(s, al, ah) if o == "id" else self.settled(s, t, -ah, -al) if o == "neg" else self.settled(s, t, 0, m)) or a
        if o == "abs bits":
            b = e("b%d" % w)
            if self.wraps and r.random() < 0.6: return Value("(ABS %s)" % b.par(), low(t), high(t))
            return Value("(ABS (%s AND %s16r%x))" % (b.par(), p, high(t) if r.random() < 0.5 else 0x3f), 0, high(t))
        if o == "from max":
            a = e(); al, ah = self.span(a, t)
            if not self.wraps and al < 0: a = self.fit(a, t, 0, high(t) // 2); al, ah = a.lo, a.hi
            if self.gnu and w > 8 and r.random() < 0.4 and (self.wraps or al >= 0): return self.settled("(%smin_int + %s)" % (named(t), a.par()), t, low(t) + al, low(t) + ah)
            return self.settled("(%smax_int - %s)" % (named(t), a.par()), t, high(t) - ah, high(t) - al)
        if o == "power":   # (V8c) the exponent denoted, or computed
            n = r.choice([0, 1, 2, 2, 3, 3, 4, 5, 7, 8, 9]); a = e(); m = 0
            if not self.wraps:
                for b in range(w - 2, -1, -1):   # (the largest whose power is one of the mode's)
                    if (m + (1 << b)) ** max(n, 1) <= high(t): m += 1 << b
                a = self.fit(a, t, -m, m)
            k = str(n)
            if r.random() < 0.4: k = self.fit(self.expr("i64", d - 1), "i64", 0, n).par()
            al, ah = self.span(a, t); m = max(1, abs(al), abs(ah)) ** n
            return self.settled("(%s %s %s)" % (a.par(), r.choice(["**", "**", "^"]), k), t, -m, m) or a
        if o == "leng":
            if w == 8: return self.leaf(t)
            a = e("i%d" % (w // 2)); return Value("(LENG %s)" % a.par(), *self.span(a, "i%d" % (w // 2)))
        if o == "shorten":
            if w == 128: return self.leaf(t)
            a = e("i%d" % (w * 2))
            if not self.wraps: a = self.fit(a, "i%d" % (w * 2), low(t), high(t))
            return self.settled("(SHORTEN %s)" % a.par(), t, *self.span(a, "i%d" % (w * 2)))
        if o == "sign":
            ty = r.choice(["i64", "i32", "i16", "i8", "r64", "r32", "i128", "i128"]); a = e(ty)
            if ty[0] == "r" and a.lo is None: ty = "i64"; a = e(ty)
            return Value("(SIGN %s)" % a.par(), -1, 1)
        if o in ("entier", "round"):
            y = "r%d" % w; a = r.random() < 0.7 and self.edge(y) or e(y); q = "FLOOR" if o == "entier" and self.gnu and r.random() < 0.4 else o.upper(); m = 9.0e18 if w == 64 else 2.1e9
            if a.within(-m, m): return Value("(%s %s)" % (q, a.par()), int(math.floor(a.lo)) - 1, int(math.ceil(a.hi)) + 1)
            if a.lo is None and self.wraps and self.free_special and r.random() < 0.5: return Value("(%s %s)" % (q, a.par()), low(t), high(t))
            z = self.fresh("z"); k = 1e6
            return Value("(%s %s = %s; (ABS %s < %s1.0e6 | %s %s | %s0))" % (decl(y), z, a.text, z, p, q, z, p), -10**6 - 1, 10**6 + 1)
        if o == "enquiry":   # of the environment: a constant the text holds
            q = r.choice([x + y for x in ("", "short_", "short_short_") for y in ("int_width", "real_width", "exp_width", "bits_width", "bytes_width")]
                         + [x + y for x in ("int", "real", "bits", "bytes") for y in ("_lengths", "_shorths")] + ["max_abs_char"] * 3)
            return Value(q, 0, 1114111 if q[0] == "m" else 400)
        if o == "abs char": return Value("(ABS %s)" % e("char").par(), 0, 1114111)
        if o == "abs bool": return Value("(ABS %s)" % e("bool").par(), 0, 1)
        if self.rows and self.asks and not self.pure and r.random() < 0.12:   # a row without elements, its bounds far apart
            f = self.fresh("a"); l, u = r.choice([(7, -2), (1, 0), (0, -100), (3, 1)]); self.out.append("  HEAP [%d : %s] %s %s;" % (l, number(u), decl(r.choice(MODES)), f)); self.did("a row without elements")
            q = r.choice(["LWB", "UPB", "ELEMS", "ELEMS"]); v = {"LWB": l, "UPB": u, "ELEMS": 0}[q]; return Value("(%s %s)" % (q, f), v, v)
        if self.rows and self.asks:   # the bounds of a captured row: the body has a copy of it
            row = r.choice([x for x in self.rows if len(x.dims) > 1 and r.random() < 0.7] or self.rows); k = r.randrange(len(row.dims)); l, u = row.dims[k]; one = len(row.dims) == 1; q = r.choice(["LWB", "UPB", "ELEMS"]); self.did("bounds")
            if q == "ELEMS":
                n = 1
                for a, b in row.dims: n *= max(0, b - a + 1)
                return Value("(ELEMS %s)" % row.name, n, n)
            if one or k == 0 and r.random() < 0.3: return Value("(%s %s)" % (q, row.name), *((l, l) if q == "LWB" else (u, u)))
            if r.random() < 0.4: return Value("(%d %s %s)" % (k + 1, q, row.name), *((l, l) if q == "LWB" else (u, u)))
            v = [x[0] if q == "LWB" else x[1] for x in row.dims]; self.did("the bounds of a computed dimension")
            return Value("((%s MOD %d + 1) %s %s)" % (self.expr("i64", d - 2).par(), len(row.dims), q, row.name), min(v), max(v))
        return self.leaf(t)

    def real(self, t, d):
        r = self.r; w = WIDTH[t]; p = prefix(t); D = decl(t); I = "i%d" % w; top = LARGEST[t]; e = lambda ty=t, k=1: self.expr(ty, d - k)
        o = r.choice(["plus", "minus", "times", "times and plus", "divide", "neg", "abs", "root", "mixed", "mixed", "mixed", "assigning", "assigning", "ints divided", "constant", "widened", "leng or shorten", "id", "power"])
        self.did(o + " " + t); z = self.fresh("z")
        def told(s, lo, hi): return Value(s, lo, hi) if lo is not None and -top <= lo and hi <= top else None
        def spans(q, a, b):
            if a.lo is None or b.lo is None: return None, None
            al, ah, bl, bh = float(a.lo), float(a.hi), float(b.lo), float(b.hi)
            if q == "+": return al + bl, ah + bh
            if q == "-": return al - bh, ah - bl
            c = [al * bl, al * bh, ah * bl, ah * bh]; return min(c), max(c)
        def loose(s, *vs):   # a formula that may leave the numbers: only where nothing checks and the loop is meant to
            return Value(s) if self.reals_flow and self.free_special else None
        if o in ("plus", "minus", "times", "mixed", "assigning"):
            q = {"plus": "+", "minus": "-", "times": "*"}.get(o) or r.choice("+-*")
            a, b = e(), e(I if o == "mixed" or o == "assigning" and r.random() < 0.3 else t)
            if o == "mixed" and r.random() < 0.5: a, b = b, a
            s = "(%s %s := %s; %s %s:= %s; %s)" % (D, z, a.text, z, q, b.par(), z) if o == "assigning" else "(%s %s %s)" % (a.par(), q, b.par())
            return told(s, *spans(q, a, b)) or loose(s) or a if o != "mixed" else told(s, *spans(q, a, b)) or loose(s) or self.leaf(t)
        if o == "times and plus":
            a, b, c = e(), e(), e(); q = r.choice("+-"); m = Value("", *spans("*", a, b)); s = "(%s * %s %s %s)" % (a.par(), b.par(), q, c.par())
            return told(s, *spans(q, m, c)) or loose(s) or c
        if o in ("divide", "ints divided"):
            ty = I if o == "ints divided" else t; a = e(ty); k = I if o == "divide" and r.random() < 0.3 else ty; b = e(k)
            if self.free_special and self.reals_flow and k[0] == "r" and r.random() < 0.6: return Value("(%s / %s)" % (a.par(), b.par()))
            one = "%s1%s" % (p, "" if k[0] == "i" else ".5")
            if k[0] == "i": b = self.fit(b, k, -(high(k) // 2), high(k) // 2)
            if b.lo is None or a.lo is None: return self.leaf(t)
            m = max(abs(float(a.lo)), abs(float(a.hi)))
            if k[0] == "i" and (b.lo > 0 or b.hi < 0): return told("(%s / %s)" % (a.par(), b.par()), -m, m) or self.leaf(t)
            s = "(%s / (ABS %s + %s))" % (a.par(), b.par(), one)
            if r.random() < 0.3 and o == "divide": s = "(%s %s := %s; %s /:= (ABS %s + %s); %s)" % (D, z, a.text, z, b.par(), one, z); self.did("divab " + t)
            return told(s, -m, m) or self.leaf(t)
        if o == "power":   # (V8c) as an integer's; below 0 of what is not 0
            n = r.choice([0, 1, 2, 2, 3, 3, 5, 8, 9, 13]); a = e(); below = r.random() < 0.35; k = str(n)
            if r.random() < 0.4: k = self.fit(self.expr("i64", d - 1), "i64", 0, n).par()
            if a.lo is None or self.free_special and self.reals_flow and r.random() < 0.3: return Value("(%s ** %s)" % (a.par(), k if not below else "(- %s)" % k)) if self.free_special and self.reals_flow else self.leaf(t)
            if below: return Value("((ABS %s + %s1.5) ** (- %s))" % (a.par(), p, k), 0, 1)
            m = max(1.0, abs(float(a.lo)), abs(float(a.hi)))
            if n * math.log10(m) > 290 if w == 64 else n * math.log10(m) > 35: return a
            return told("(%s ** %s)" % (a.par(), k), -(m ** n), m ** n) or a
        if o in ("neg", "abs", "id"):
            a = e(); s = "(%s%s)" % ({"neg": "- ", "abs": "ABS ", "id": "+ "}[o], a.par())
            if a.lo is None: return Value(s)
            m = max(abs(a.lo), abs(a.hi)); return Value(s, -m, m)
        if o == "root":
            a = e()
            if a.lo is None: return Value("%ssqrt (%s)" % (named(t), a.text)) if self.free_special and self.reals_flow else self.leaf(t)
            m = max(abs(a.lo), abs(a.hi)); s = "%ssqrt (%s)" % (named(t), a.text if a.lo >= 0 else "ABS " + a.par())
            return Value(s, 0, math.sqrt(m) + 1)
        if o == "constant":
            a = e(); c, v = r.choice([("pi", 4.0), ("small_real", 1.0)] + ([("max_real", None)] if self.free_special and self.reals_flow else []) + ([("infinity", None), ("minus_infinity", None), ("min_real", None)] if self.gnu and self.free_special and self.reals_flow else []))
            s = "(%s * %s%s)" % (a.par(), named(t), c)
            if a.lo is None or v is None: return Value(s) if self.reals_flow and self.free_special else a
            m = v * max(abs(a.lo), abs(a.hi)); return told(s, -m, m) or a
        if o == "widened":
            a = e(I); return Value("(%s %s = %s; %s)" % (D, z, a.text, z), *(self.span(a, I)))
        a = e("r32" if w == 64 else "r64")
        if w == 64: return Value("(LENG %s)" % a.par(), a.lo, a.hi)
        if a.within(-top, top): return Value("(SHORTEN %s)" % a.par(), a.lo, a.hi)
        if self.free_special and self.reals_flow and r.random() < 0.6: return Value("(SHORTEN %s)" % a.par())
        return Value("(REAL %s = %s; (ABS %s < 1.0e30 | SHORTEN %s | SHORT 0.0))" % (z, a.text, z, z), -1e30, 1e30)

    def truth(self, t, d):
        r = self.r; e = lambda ty: self.expr(ty, d - 1).par(); q = r.choice(["=", "/=", "<", "<=", ">", ">="])
        o = r.choice(["ints", "ints", "reals", "reals", "mixed", "chars", "bits", "included", "and", "or", "not", "truths", "odd", "andth", "elem", "elem", "test"])
        if o in ("elem", "test") and (o == "elem" or self.gnu):   # (a place outside the width: FALSE where nothing checks; the bit of TEST has no check)
            ty = r.choice(list(BITS)); w = WIDTH[ty]; k = self.expr("i64", d - 1); self.did(o + " " + ty)
            if o == "test": return Value("(%s TEST %s)" % (e(ty), (k if r.random() < 0.4 else self.fit(k, "i64", 0, w - 1)).par()))
            return Value("(%s ELEM %s)" % ((k if "bounds" not in self.checks and r.random() < 0.5 else self.fit(k, "i64", 1, w)).par(), e(ty)))
        if o in ("elem", "test"): o = "bits"
        if o in ("ints", "reals"): ty = r.choice(list(INTS if o == "ints" else REALS)); self.did("%s %s" % (q, ty)); return Value("(%s %s %s)" % (e(ty), q, e(ty)))
        if o == "mixed":
            w = r.choice(["64", "32"]); a, b = "r" + w, "i" + w
            if r.random() < 0.5: a, b = b, a
            self.did("%s %s %s" % (q, a, b)); return Value("(%s %s %s)" % (e(a), q, e(b)))
        self.did(o)
        if o == "chars": return Value("(%s %s %s)" % (e("char"), q, e("char")))
        if o in ("bits", "included"): ty = r.choice(list(BITS)); return Value("(%s %s %s)" % (e(ty), r.choice(["=", "/="] if o == "bits" else ["<=", ">="]), e(ty)))
        if o == "truths": return Value("(%s %s %s)" % (e("bool"), r.choice(["=", "/="]), e("bool")))
        if o == "not": return Value("(NOT %s)" % e("bool"))
        if o == "odd": return Value("(ODD %s)" % e(r.choice(list(INTS))))
        return Value("(%s %s %s)" % (e("bool"), r.choice(["ANDTH", "OREL", "XOR"]) if o == "andth" and self.gnu else "OR" if o == "or" else "AND", e("bool")))

    def char(self, t, d):
        if self.r.random() < 0.3: return self.leaf(t)
        a = self.expr("i64", d - 1); self.did("repr"); lo, hi = self.r.choice([(0, 55295), (32, 126), (57344, 1114111)])
        return Value("(REPR %s)" % self.fit(a, "i64", lo, hi).par())

    def bits(self, t, d):
        r = self.r; w = WIDTH[t]; o = r.choice(["AND", "OR", "XOR", "NOT", "SHL", "SHR", "SHL", "SHR", "BIN", "leng", "shorten"] + ["SET", "CLEAR"] * self.gnu); self.did(o + " " + t)
        if o == "BIN": return Value("(BIN %s)" % self.expr("i%d" % w, d - 1).par())
        if o in ("leng", "shorten"):
            u = w // 2 if o == "leng" else w * 2
            return Value("(%s %s)" % ("LENG" if o == "leng" else "SHORTEN", self.expr("b%d" % u, d - 1).par())) if 8 <= u <= 128 else self.leaf(t)
        a = self.expr(t, d - 1).par()
        if o in ("SHL", "SHR", "SET", "CLEAR"):   # any distance: most of them about the width, on both sides of 0
            k = self.expr("i64", d - 1); return Value("(%s %s %s)" % (a, o, (k if r.random() < 0.3 else self.fit(k, "i64", -w - 3, w + 3)).par()))
        return Value("(NOT %s)" % a if o == "NOT" else "(%s %s %s)" % (a, o, self.expr(t, d - 1).par()))

    # ---- the variables and statements of a body: a line a statement, so that a line can be dropped ----
    def variable(self, t, d):
        """a variable of the body: (name, mode, interval it is kept in), and the lines that declare it"""
        r = self.r; v = self.fresh("v"); e = self.expr(t, d)
        if t[0] == "i": lo, hi = (low(t), high(t)) if self.wraps else (-min(high(t), 1000), min(high(t), 1000)); e = e if self.wraps else self.fit(e, t, lo, hi)
        elif t[0] == "r":
            lo, hi = (None, None) if self.free_special else (-1.0e6, 1.0e6); e = self.held(e, t, lo, hi)
        else: lo = hi = None
        if r.random() < 0.2: lines = ["%s %s;" % (decl(t), v), "%s := %s;" % (v, e.text)]
        elif r.random() < 0.15: lines = ["%s %s;" % (decl(t), v), "(%s | %s := %s | %s := %s);" % (self.expr("bool", 1).text, v, e.text, v, self.held(self.literal(t), t, lo, hi).text)]
        else: lines = ["%s %s := %s;" % (decl(t), v, e.text)]
        return (v, t, lo, hi), lines

    def held(self, e, t, lo, hi):
        """the value kept within lo .. hi, the interval of a variable"""
        if lo is None or e.within(lo, hi): return e
        if t[0] == "i": return self.fit(e, t, lo, hi)
        if t[0] == "r": z = self.fresh("z"); p = prefix(t); return Value("(%s %s = %s; (ABS %s < %s1.0e6 | %s | %s1.0))" % (decl(t), z, e.text, z, p, z, p), lo, hi)
        return e

    def statement(self, d, deep):
        """the lines of one statement"""
        r = self.r; own = [x for x in self.locals if x[0][0] == "v"]
        name, t, lo, hi = r.choice(own); x = r.random(); value = lambda: self.held(self.expr(t, d), t, lo, hi).text
        inner = lambda k: ["  " + l for q in range(k) for l in self.statement(d - 1, deep - 1)]
        if x < 0.28 or deep <= 0:
            same = [y[0] for y in own if y[1:] == (t, lo, hi) and y[0] != name]; x = r.random() if deep > 0 else 1
            if x < 0.15 and same: self.did("chained"); return ["%s := %s := %s;" % (name, r.choice(same), value())]
            if x < 0.30: l = self.fresh("l"); self.did("jump over"); return ["BEGIN", "  (%s | GOTO %s);" % (self.expr("bool", 1).text, l)] + inner(1) + ["  %s: %s := %s;" % (l, name, value()), "END;"]
            if x < 0.45:
                l, c = self.fresh("l"), self.fresh("w"); self.did("jump back"); return ["BEGIN", "  INT %s := %s;" % (c, self.fit(self.expr("i64", 1), "i64", 0, 4).text), "  %s: %s -:= 1;" % (l, c), "  BEGIN"] + ["  " + z for z in inner(1)] + ["  END;", "  (%s > 0 | GOTO %s);" % (c, l), "END;"]
            return ["%s := %s;" % (name, value())]
        if x < 0.42:   # an assigning operator, on a variable or on the one of two that a choice yields
            same = [y[0] for y in own if y[1] == t and y[2:] == (lo, hi)]; self.did("name chosen" if len(same) > 1 else "assigning statement")
            to = name if len(same) < 2 or r.random() < 0.4 else "(%s | %s | %s)" % (self.expr("bool", 1).text, *r.sample(same, 2)) if r.random() < 0.6 or len(same) < 3 else "CASE %s MOD 4 IN %s, %s OUT %s ESAC" % (self.expr("i64", 1).par(), *r.sample(same, 3))
            free = to == name and (t[0] == "i" and self.wraps or t[0] == "r" and lo is None)   # (what is read through a chosen name counts as not written: no device)
            if free: return ["%s %s %s;" % (to, r.choice(["+:=", "-:=", "*:="]), self.expr(r.choice([t, t, "i%d" % WIDTH[t]]) if t[0] == "r" else t, d).par())]
            return ["%s := %s;" % (to, value())]
        if x < 0.50 and len([y for y in own if y[1:] == (t, lo, hi)]) > 1:   # a name held by an identity, only assigned through
            a, b = r.sample([y[0] for y in own if y[1:] == (t, lo, hi)], 2); n = self.fresh("n"); self.did("name held")
            return ["(REF %s %s = (%s | %s | %s); %s := %s);" % (decl(t), n, self.expr("bool", 1).text, a, b, n, value())]
        if x < 0.62:
            s = ["IF %s THEN" % self.expr("bool", d).text] + inner(r.randint(1, 2))
            return s + (["ELSE"] + inner(1) if r.random() < 0.6 else []) + ["FI;"]
        if x < 0.70:
            s = ["CASE %s MOD 4 IN (" % self.expr("i64", 1).par()] + inner(1) + ["), ("] + inner(1)
            return s + ([") OUT"] + inner(1) if r.random() < 0.5 else [")"]) + ["ESAC;"]
        if x < 0.90: return self.inner_loop(d, inner)
        c = self.fresh("w"); self.did("while")
        return ["INT %s := %s;" % (c, self.fit(self.expr("i64", 1), "i64", 0, 5).text), "WHILE %s > 0 DO" % c, "  %s -:= 1;" % c] + inner(1) + ["OD;"]

    def inner_loop(self, d, inner):
        r = self.r; j = self.fresh("j"); keep = list(self.locals); x = r.random(); self.did("inner loop")
        if x < 0.12: self.locals.append((j, "i64", 2**63 - 3, 2**63 - 1)); head = "FOR %s FROM max_int - 2%s DO" % (j, " TO max_int" if x < 0.06 else "")   # (without a limit the end of the integers ends it)
        elif x < 0.20: self.locals.append((j, "i64", -2**63, -2**63 + 2)); head = "FOR %s FROM 2 - max_int - 1 BY - 1%s DO" % (j, " TO - max_int - 1" if x < 0.16 else "")
        elif x < 0.30: head = "TO %s DO" % self.fit(self.leaf("i64"), "i64", 0, 4).text
        elif x < 0.33:   # a step of zero: the condition alone ends the loop
            c = self.fresh("n"); a = r.choice([1, 0, -3, 5]); self.locals.append((j, "i64", a, a)); self.did("a step of zero")
            s = ["BEGIN INT %s := 0;" % c, "  FOR %s FROM %s BY 0 TO %s WHILE %s < %d DO %s +:= 1;" % (j, number(a), number(a + r.choice([-2, 0, 3])), c, r.randint(1, 4), c)] + ["  " + l for l in inner(r.randint(1, 2))] + ["  OD", "END;"]
            self.locals = keep; return s
        elif x < 0.45:   # bounds and step worked out by the body
            a, b, by = self.fit(self.leaf("i64"), "i64", 0, 5), self.fit(self.leaf("i64"), "i64", 3, 9), self.fit(self.leaf("i64"), "i64", 1, 3); self.locals.append((j, "i64", 0, 9))
            head = "FOR %s FROM %s BY %s TO %s DO" % (j, a.text, by.text, b.text)
        else:
            a, by, n = r.choice([1, 0, -3, 5]), r.choice([1, 1, 2, 3, -1, -2]), r.randint(0, 5); b = a + by * n - (by > 0) + (by < 0) if r.random() < 0.3 else a + by * (n - 1)
            self.locals.append((j, "i64", min(a, b) - 3, max(a, b) + 3)); head = "FOR %s FROM %s BY %s TO %s%s DO" % (j, number(a), number(by), number(b), " WHILE %s" % self.expr("bool", 1).text if r.random() < 0.2 else "")
        s = [head] + inner(r.randint(1, 2)) + ["OD;"]
        self.locals = keep
        return s

    # ---- rows ----
    def fill(self, t, k, wild):
        """a unit of mode t made from the INT unit k (0 <= k < 100000), and its interval"""
        r = self.r
        if t[0] == "i":
            if t == "i128" and (wild and self.wraps or r.random() < 0.3):   # (both words: 2^126 and less where a check would find more)
                return "(LENG (%s * 2654435761 MOD 9223372036854775783) * LONG %d - LONG %d)" % (k, 9223372036854775807, 2**125), -2**125, 2**126 + 2**125
            if wild and self.wraps: return "%s(%s * %d + %d)" % (shorten(t), k, r.choice([2654435761, 6364136223846793005, 1099511628211]), r.randint(0, 99)), low(t), high(t)
            m = {128: 2000003, 64: 2000003, 32: 200003, 16: 251, 8: 61}[WIDTH[t]]; h = m // 2
            return "%s(%s * %d MOD %d - %d)" % (shorten(t), k, r.choice([1, 7, 31, 7919]), m, h), -h, m - 1 - h
        if t[0] == "r":
            s, m = r.choice([("%s / 7.0", 1.5e4), ("(%s MOD 11 - 5) * 0.1", 1.0), ("%s * 1.0e-3 - 0.5", 101.0), ("(%s MOD 23) - 11.5", 12.0), ("(ODD %s | - 0.0 | 0.0)", 0.0), ("1.0e-41 * %s", 1.0),
                             ("%s * 1.0e20 / 3.0", 1.0e25), ("0.1 ** (%s MOD 30)", 1.0)])
            return "%s(%s)" % (shorten(t), s % k), -m, m
        if t == "bool": return "ODD (%s OVER %d)" % (k, r.randint(1, 5)), None, None
        if t == "char": return "REPR (%s * %d MOD 1000)" % (k, r.choice([1, 7, 97])), None, None
        if t == "b128": return "(ODD %s | NOT BIN w | BIN w) SHR (%s MOD 67)".replace("w", "(LENG (%s * 2654435761 MOD 9223372036854775783) * LONG 18446744073709551557)" % k) % (k, k), None, None
        return "%s(ODD %s | NOT BIN (%s * 1099511628211) | BIN (%s * 1099511628211 MOD 1000003))" % (shorten(t), k, k, k), None, None

    def table(self, t):
        """a row with the ends and edges of the mode t, made once a program: its name and length"""
        k = (t, self.free_special)
        if k in self.tables: return self.tables[k]
        n = self.fresh("edges")
        if t[0] == "i": v = INT_EDGES[t]; self.out.append("  [] %s %s = (%s);" % (decl(t), n, ", ".join(int_denotation(x, t) for x in v)))
        else:
            v = [real_bits(x, t) for x in REAL_EDGES[t]] + NO_NUMBER[t] if self.free_special else [real_bits(x, t) for x in REAL_EDGES[t] if abs(x) <= TAME[t]]; i = "i%d" % WIDTH[t]; self.used.add("in " + t)
            self.out.append("  [] %s %s = BEGIN [1 : %d] %s b := (%s); [1 : %d] %s x; %s (x[1], b[1], %d); x END;" % (
                decl(t), n, len(v), decl(i), ", ".join(int_denotation(x, i) for x in v), len(v), decl(t), "reals_of_bits" if t == "r64" else "short_reals_of_bits", len(v) * WIDTH[t] // 8))
        self.tables[k] = (n, len(v)); return self.tables[k]

    def source(self, kind, t, n):
        """a row of mode t by the source kind, with n elements at the least in one of its dimensions; its declaration goes out"""
        r = self.r; name = self.fresh("a"); d = decl(t); lw = r.choice([1, 1, 1, 0, -5, 7]); up = lw + n - 1 + r.choice([0, 0, 2]); wild = r.random() < 0.5
        put = self.out.append; L, U = number(lw), number(up); sto = "VEC" if self.vector else r.choice(["VEC", "VEC", "HEAP"]); off = "q - %s" % L if lw > 0 else "q + %d" % -lw if lw < 0 else "q"
        text, lo, hi = self.fill(t, "(%s)" % off, wild)
        make = "FOR q FROM %s TO %s DO %s[q] := %s OD;" % (L, U, name, text)
        if kind == "special" and t[0] in "ir":
            e, m = self.table(t); s = r.choice([1, 3, 5, 7]); self.edged.add(name); put("  VEC [%s : %s] %s %s; FOR q FROM %s TO %s DO %s[q] := %s[(%s) * %d MOD %d + 1] OD;" % (L, U, d, name, L, U, name, e, off, s, m))
            return self.keep(Row(name, t, [(lw, up)], *((low(t), high(t)) if t[0] == "i" else (None, None) if self.free_special else (-TAME[t], TAME[t])), True, "vec", True))
        if kind in ("vec", "heap", "special"): put("  %s [%s : %s] %s %s; %s" % ("HEAP" if kind == "heap" else "VEC", L, U, d, name, make)); return self.keep(Row(name, t, [(lw, up)], lo, hi, True, "heap" if kind == "heap" else "vec", kind != "heap"))
        if kind == "loc": put("  [%s : %s] %s %s; %s" % (L, U, d, name, make)); return self.keep(Row(name, t, [(lw, up)], lo, hi, True, "loc"))
        if kind == "flex": put("  FLEX [1 : 0] %s %s; %s := HEAP [%s : %s] %s; %s" % (d, name, name, L, U, d, make)); return self.keep(Row(name, t, [(lw, up)], lo, hi, True, "flex"))
        if kind == "vecname": put("  REF [] %s %s = VEC [%s : %s] %s; %s" % (d, name, L, U, d, make)); return self.keep(Row(name, t, [(lw, up)], lo, hi, True, "vec", True))
        if kind in ("yield", "fed", "module"):
            text = self.fill(t, "q", wild); s = "DPAR FOR q TO %d DO %s OD" % (n, text[0])
            if kind == "module":
                m = "Kept%d" % self.count; put("  MODULE %s = DEF PUB [] %s %s = %s; SKIP FED;" % (m, d, name, s)); self.modules.append(m)
            else: put("  [] %s %s = %s;" % (d, name, s))
            return self.keep(Row(name, t, [(1, n)], text[1], text[2], False, "module" if kind == "module" else "yield", True), kind == "module")
        if kind in ("trimname", "trimvalue"):
            at = r.choice([1, 0, 3, -4]); base = self.fresh("a"); a, b = r.choice([1, 5, 300]), r.choice([0, 2])
            text = self.fill(t, "q", wild)
            put("  %s [1 : %d] %s %s; FOR q TO %d DO %s[q] := %s OD;" % (sto, n + a + b, d, base, n + a + b, base, text[0]))
            how = "" if at == 1 and r.random() < 0.5 else " @ %s" % number(at)
            put("  %s[] %s %s = %s[%d : %d%s];" % ("REF " if kind == "trimname" else "", d, name, base, a + 1, n + a, how)); self.keep(Row(base, t, [(1, n + a + b)], text[1], text[2], True, sto.lower(), sto == "VEC"))
            return self.keep(Row(name, t, [(at, at + n - 1)], text[1], text[2], kind == "trimname", "trim", kind == "trimname" and sto == "VEC"))
        c = r.randint(2, 4); g = r.randint(1, c)
        if kind == "column":
            base = self.fresh("a"); text = self.fill(t, "(p * 7 + q)", wild)
            put("  %s [1 : %d, 1 : %d] %s %s; FOR p TO %d DO FOR q TO %d DO %s[p, q] := %s OD OD;" % (sto, n, c, d, base, n, c, base, text[0]))
            ref = "REF " if self.vector else r.choice(["REF ", "REF ", ""]); put("  %s[] %s %s = %s[, %d];" % (ref, d, name, base, g)); self.keep(Row(base, t, [(1, n), (1, c)], text[1], text[2], True, sto.lower(), sto == "VEC"))
            return self.keep(Row(name, t, [(1, n)], text[1], text[2], False, "column", bool(ref) and sto == "VEC"))
        if kind == "matrix":
            l2 = r.choice([1, 0, -2]); three = r.random() < 0.3; dims = [(lw, up), (l2, l2 + c - 1)] + ([(1, 2)] if three else [])
            if r.random() < 0.4: dims[0], dims[1] = dims[1], dims[0]
            v = ["p", "q", "s"][:len(dims)]; put("  %s [%s] %s %s;" % (sto, ", ".join("%s : %s" % (number(a), number(b)) for a, b in dims), d, name))
            text = self.fill(t, "((%s) MOD 100000)" % " + ".join(x + s for x, s in zip(v, [" * 7", "", " * 3"])), wild)
            put("  %s %s[%s] := %s %s;" % (" ".join("FOR %s FROM %s TO %s DO" % (x, number(a), number(b)) for x, (a, b) in zip(v, dims)), name, ", ".join(v), text[0], " ".join("OD" for x in v)))
            return self.keep(Row(name, t, dims, text[1], text[2], True, sto.lower(), sto == "VEC"))
        t2 = r.choice(MODES); base = self.fresh("a"); other = self.fresh("a"); x, y = self.fill(t, "q", wild), self.fill(t2, "(q * 3)", wild)
        put("  %s [1 : %d] STRUCT (%s f, %s g) %s; FOR q TO %d DO f OF %s[q] := %s; g OF %s[q] := %s OD;" % (sto, n, d, decl(t2), base, n, base, x[0], base, y[0]))
        put("  REF [] %s %s = f OF %s; REF [] %s %s = g OF %s;" % (d, name, base, decl(t2), other, base))
        self.keep(Row(other, t2, [(1, n)], y[1], y[2], False, "field", sto == "VEC")); return self.keep(Row(name, t, [(1, n)], x[1], x[2], False, "field", sto == "VEC"))

    def keep(self, row, hidden=False):
        if not hidden: self.rows.append(row)
        self.lengths[row.name] = row; self.classes.append("source " + row.storage); return row

    # ---- the range of a loop ----
    def range(self, kind, loop):
        """FROM, BY and TO of the kind; the interval and step of the control, and the number of turns"""
        r = self.r; n = r.choice([257, 300, 300, 520, 520, 700]) if r.random() < 0.9 else r.choice([64, 1000, 3000])
        if kind == "few": n = r.choice([1, 2, 3, 5, 8, 33])
        a, by = 1, 1; text = None
        if kind == "none":
            n = 0; text = r.choice(["TO 0", "FROM 5 TO 4", "FROM 1 BY - 1 TO 9", "FROM - 3 TO - 100", "FROM 10 BY 3 TO 9"]); a = 1
        elif kind == "from": a = r.choice([0, -7, 5, 1000])
        elif kind == "by": a, by = r.choice([1, -20, 3]), r.choice([2, 3, 7])
        elif kind == "down": a, by = r.choice([0, 50, 900]), - r.choice([1, 2, 5])
        elif kind == "last": by = r.choice([1, 1, 3]); a = FAR - 1 - (n - 1) * by; text = "FROM max_int - %d%s TO max_int" % ((n - 1) * by, " BY %d" % by if by > 1 else "")
        elif kind == "first": by = - r.choice([1, 1, 2]); a = -FAR - (n - 1) * by; text = "FROM - max_int + %d BY - %d TO - max_int - 1" % ((n - 1) * -by - 1, -by)
        elif kind == "bounds":
            row = next((q for q in reversed(self.rows) if len(q.dims) == 1 and 8 <= q.dims[0][1] - q.dims[0][0] <= 1100), None)
            if row: a = row.dims[0][0]; n = row.dims[0][1] - a + 1; text = "FROM LWB %s TO UPB %s" % (row.name, row.name); self.renames = row.name
        b = a + by * (n - 1)
        if text is None:
            more = r.randint(0, abs(by) - 1) if r.random() < 0.3 else 0
            text = ("" if a == 1 and r.random() < 0.7 else "FROM %s " % number(a)) + ("BY %s " % number(by) if by != 1 else "") + "TO %s" % number(b + (more if by > 0 else -more))
        self.turn = (min(a, b), max(a, b), by, n) if n else (1, 1, 1, 1); self.start = a
        return "DPAR FOR i %s DO" % text, n

    def stored(self, body, place):
        """the storage of the rows the lines of a body read, the furthest from a device named"""
        words = set(re.findall(r"\w+", " ".join(body))); asked = set(re.findall(r"(?:LWB|UPB|ELEMS) (\w+)", " ".join(body))); far = 0
        for q in list(self.lengths.values()) + self.captured + self.rows:
            if q.name in words: far = max(far, 2 if q.storage == "loc" else 0 if q.near and q.name not in asked and not (self.copied and q.name[0] == "p") and place not in ("future", "unit") and not (place == "nested" and q.name == self.renames) and q.storage not in ("yield", "fed", "module") else 1)   # (what a loop yielded lies where that loop ran; a loop around takes the row whose bounds it asks as a value)
        return ("VEC", "HEAP", "LOC")[far]

    # ---- a failing iteration ----
    def failing(self, name, at, n):
        """the lines of the body that fail at the at-th iteration only: the operand is taken from a row or from a choice"""
        r = self.r; z = self.fresh("z"); a, b, by, _ = self.turn; i = self.start + (at - 1) * by
        def pick(t, bad, good):   # bad at the iteration, good elsewhere
            if self.pure or self.no_rows or r.random() < 0.5 or n < 2: self.many_fail = self.from_there; return "(i %s %s | %s | %s)" % ("=" if not self.from_there else ">=" if by > 0 else "<=", number(i), bad, good)
            f = self.fresh("a"); self.out.append("  VEC [1 : %d] %s %s; FOR q TO %d DO %s[q] := %s OD; %s[%d] := %s;" % (n, decl(t), f, n, f, good, f, at, bad))
            row = Row(f, t, [(1, n)], storage="vec", near=True); self.captured.append(row)
            return "%s[%s]" % (f, "i - %s" % ("(%s)" % number(self.start - 1) if self.start < 1 else number(self.start - 1)) if by == 1 else ("(i - %s) OVER %d + 1" % ("(%s)" % number(self.start) if self.start < 0 else number(self.start), by) if by > 0 else "(%s - i) OVER %d + 1" % (number(self.start), -by)))
        w = name.split(); t = w[-1] if w[-1] in INTS else "i64"; p = prefix(t); D = decl(t); most, least, seven = "%smax_int" % named(t), "(- %smax_int - %s1)" % (named(t), p), "%s7" % p
        if name.startswith("overflow plusab"): return ["%s %s := %s; %s +:= %s1;" % (D, z, pick(t, most, seven), z, p)]
        if name.startswith("overflow minusab"): return ["%s %s := %s; %s -:= %s1;" % (D, z, pick(t, least, seven), z, p)]
        if name.startswith("overflow timesab"): return ["%s %s := %s; %s *:= %s2;" % (D, z, pick(t, most, seven), z, p)]
        if name.startswith("overflow plus"): return ["%s %s = %s + %s3;" % (D, z, pick(t, most, seven), p)]
        if name.startswith("overflow minus"): return ["%s %s = %s - %s3;" % (D, z, pick(t, least, seven), p)]
        if name.startswith("overflow times"): return ["%s %s = %s * %s;" % (D, z, pick(t, most, seven), r.choice(["%s2" % p, "(- %s3)" % p]))]
        if "power" in name and name[:4] != "real":   # (V8c: by the base, or by the exponent)
            x = r.choice(["", "loop"])
            if w[0] == "negative": return ["%s %s = %s ** %s;" % (D, z, seven, pick("i64", number(r.choice([-1, -2, -FAR])), "2"))]
            if r.random() < 0.5: return ["%s %s = %s ** %s;" % (D, z, pick(t, most, seven), "2" if not x else "(i MOD 1 + 2)")]
            return ["%s %s = %s3 ** %s;" % (D, z, p, pick("i64", "81", "2"))]
        if name.startswith("overflow overab"): return ["%s %s := %s; %s OVERAB %s;" % (D, z, least, z, pick(t, "(- %s1)" % p, seven))]
        if name.startswith("overflow over"): return ["%s %s = %s OVER %s;" % (D, z, least, pick(t, "(- %s1)" % p, seven))]
        if name.startswith("overflow neg"): return ["%s %s = - %s;" % (D, z, pick(t, least, seven))]
        if name.startswith("overflow abs"): return ["%s %s = ABS %s;" % (D, z, pick(t, least, seven))]
        if name.startswith("overflow shorten"): u = "i%d" % (WIDTH[t] * 2); return ["%s %s = SHORTEN %s;" % (D, z, pick(u, int_denotation(high(t) + 1, u), "%s7" % prefix(u)))]
        if name.startswith("overflow short"): return ["SHORT INT %s = %s %s;" % (z, w[-1].upper(), pick("r32", "SHORT 3.0e9", "SHORT 7.5"))]
        if name.startswith("overflow"): return ["INT %s = %s %s;" % (z, w[-1].upper(), pick("r64", r.choice(["1.0e19", "- 1.0e19", "9223372036854775808.0"]), "7.5"))]
        if name.startswith("zero"):
            o = w[1].upper(); y = pick(t, "%s0" % p, seven)
            return ["%s %s := %s; %s %s %s;" % (D, z, seven, z, o, y)] if o.endswith("AB") else ["%s %s = %s %s %s;" % (D, z, seven, o, y)]
        if name.startswith("bounds"):
            if "place" in name:   # (V8b: a place of ELEM outside the width)
                u = w[-1]; v = WIDTH[u]; return ["BOOL %s = %s ELEM %s16r%x;" % (z, pick("i64", number(r.choice([0, v + 1, -v, FAR - 1, 1 - FAR, 2**32 + 1])), number(r.randint(1, v))), prefix(u), (1 << v) // 3)]
            if "dimension" in name:   # (a bound of a dimension the row has not)
                row = next((q for q in self.rows if q.name not in self.away and all(u >= l for l, u in q.dims)), None) or self.source("heap", "i64", 9); m = len(row.dims)
                s = pick("i64", number(r.choice([1000001, -1000001, 1 << 40, FAR - 1, 2 - FAR]) if "far" in name else r.choice([m + 1, 0, -1, m + 2, -m])), number(r.randint(1, m)))
                return ["INT %s = %s %s %s;" % (z, s if s[0] == "(" and s[-1] == ")" or s[-1] == "]" else "(%s)" % s, r.choice(["LWB", "UPB", "ELEMS"]), row.name)]
            two = "two" in name; row = next((q for q in self.rows if (len(q.dims) == 2) == two and len(q.dims) < 3 and q.name not in self.away and all(u >= l for l, u in q.dims)), None)
            if row is None: row = self.pair() if two else self.source("vec", "r64", 9)
            k = 1 if "second" in name else 0; l, u = row.dims[k]
            s = pick("i64", number(l - 1 if "below" in name else u + 1000000007 if "far" in name else u + 1), number(l))
            return ["%s %s = %s[%s];" % (decl(row.t), z, row.name, ", ".join(s if q == k else number(row.dims[q][0]) for q in range(len(row.dims))))]
        if name.startswith("repr"): return ["CHAR %s = REPR %s;" % (z, pick("i64", {"negative": "- 1", "surrogate": "55296", "beyond": "1114112"}[w[1]], "65"))]
        if name == "assert": return ["ASSERT (%s < 9);" % pick("i64", "9", "8")]
        if name == "assert of the control": return ["ASSERT (i /= %s);" % number(i)]
        if name == "real power": return ["REAL %s = %s ** %s;" % (z, pick("r64", "1.0e200", "1.0"), r.choice(["2", "5", "(i MOD 1 + 3)"]))]
        if name == "real zero power": return ["REAL %s = %s ** %s;" % (z, pick("r64", "0.0", "2.0"), r.choice(["(- 1)", "(- 4)", "(i MOD 1 - 2)"]))]
        if name == "real short power": return ["SHORT REAL %s = %s ** %s;" % (z, pick("r32", "SHORT 1.0e20", "SHORT 1.0"), r.choice(["2", "3", "(i MOD 1 + 2)"]))]
        if name == "real plus": return ["REAL %s = %s + 1.0e308;" % (z, pick("r64", "1.7e308", "1.0"))]
        if name == "real times": return ["REAL %s = %s * 1.0e200;" % (z, pick("r64", "1.0e200", "1.0"))]
        if name == "real short times": return ["SHORT REAL %s = %s * SHORT 1.0e20;" % (z, pick("r32", "SHORT 1.0e20", "SHORT 1.0"))]
        if name == "real divide by zero": return ["REAL %s = 1.0 / %s;" % (z, pick("r64", "0.0", "2.0"))]
        if name == "real zero by zero": y = pick("r64", "0.0", "2.0"); return ["REAL %s = %s / %s;" % (z, y, y)]
        if name == "real short divide": return ["SHORT REAL %s = SHORT 1.0 / %s;" % (z, pick("r32", "SHORT 0.0", "SHORT 2.0"))]
        if name == "real root": return ["REAL %s = sqrt (%s);" % (z, pick("r64", "- 4.0", "4.0"))]
        if name == "real leng":   # (an infinity that no operation has made: the lengthening finds it)
            f = self.fresh("inf"); self.used.add("in r32"); self.out.append("  SHORT REAL %s = BEGIN SHORT INT b := SHORT 2139095040; SHORT REAL x; short_reals_of_bits (x, b, 4); x END;" % f)
            return ["REAL %s = LENG %s;" % (z, pick("r32", f, "SHORT 1.0"))]
        if name == "real shorten": return ["SHORT REAL %s = SHORTEN %s;" % (z, pick("r64", "1.0e39", "1.0"))]
        if name == "real int divide": return ["REAL %s = 3 / %s;" % (z, pick("i64", "0", "2"))]
        return ["REAL %s := 1.0; %s /:= %s;" % (z, z, pick("r64", "0.0", "2.0"))]

    def pair(self):
        name = self.fresh("a"); self.out.append("  VEC [1 : 7, 2 : 4] INT %s; FOR p TO 7 DO FOR q FROM 2 TO 4 DO %s[p, q] := p * q OD OD;" % (name, name))
        return self.keep(Row(name, "i64", [(1, 7), (2, 4)], 2, 28, True, "vec", True))

    # ---- a body no device runs ----
    def refused(self, what):
        """the mode of the result, and the lines of the body"""
        r = self.r; x = self.fit(self.leaf("i64"), "i64", -1000, 1000).par()
        rows = [q for q in self.rows if len(q.dims) == 1 and q.t == "r64" and q.lo is not None and q.dims[0][1] >= q.dims[0][0] and max(abs(q.lo), abs(q.hi)) < 1.0e5]
        y = "%s[%s]" % (rows[0].name, self.subscript(*rows[0].dims[0], 0)) if rows else "(%s / 7.0)" % x
        s = {"real power": ("r64", ["ABS %s ** 0.5" % y]), "exponential": ("r64", ["exp (%s MOD 5 / 8.0)" % x]), "text of a number": ("i64", ["ELEMS whole (%s, 0)" % x]),
             "structure": ("r64", ["re OF pair_of * %s" % y]), "long real": ("r64", ["SHORTEN (LENG %s * LENG 2.0)" % y]),
             "complex": ("r64", ["COMPL z = %s;" % y, "re OF z"]), "union": ("i64", ["UNION (INT, REAL) u = %s;" % x, "(u | (INT k): k | 0)"]),
             "names compared": ("i64", ["INT s := %s;" % x, "REF INT n = s;", "(n IS s | s | 0)"]), "local row": ("r64", ["[1 : 2] REAL t;", "t[1] := %s;" % y, "t[1]"]),
             "heap": ("i64", ["REF INT h = HEAP INT := %s;" % x, "h + 1"]), "display": ("i64", ["[] INT t = (%s, 5);" % x, "t[1] + t[2]"]),
             "task": ("i64", ["[] INT t = DPAR FOR k TO 3 DO k * %s OD;" % x, "t[1] + t[3]"]), "C": ("r64", ["c_floor (%s)" % y]), "recursion": ("i64", ["factorial (%s MOD 6)" % x]),
             "unwritten": ("i64", ["INT s;", "(%s > - 2000 | s := %s);" % (x, x), "s"]), "read by a chosen name": ("i64", ["INT s := %s;" % x, "INT t := 5;", "(ODD i | s | t) +:= 3;", "s - t"]),
             "skip": ("i64", ["INT s := %s;" % x, "IF s > 5 THEN", "  s := 5", "ELSE", "  SKIP", "FI;", "s"]), "truth values of bits": ("bool", ["[] BOOL t = (%s > 0 | 16r5 | 16rfe);" % x, "t[bits_width]"]),
             "routine value": ("r64", ["PROC (REAL) REAL g = sqrt;", "g (ABS %s)" % y]), "routine made in the body": ("i64", ["PROC g = (INT a) INT: a + 1;", "g (%s)" % x]),
             "standard environment": ("i64", ["(flip = \"T\" | %s | 0)" % x]), "written in a loop": ("i64", ["INT s;", "FOR j TO ABS %s MOD 4 + 1 DO s := j * 3 OD;" % x, "s"]),
             "written in a case clause": ("i64", ["INT s;", "CASE ABS %s MOD 2 + 1 IN s := 4, s := %s ESAC;" % (x, x), "s"]), "text": ("i64", ["CHAR c = \"some\"[ABS %s MOD 4 + 1];" % x, "ABS c"]),
             "small real": ("i64", ["SHORT SHORT REAL t = SHORTEN SHORTEN 1.5;", "(t > SHORT SHORT 1.0 | %s | 0)" % x]),
             "field of an element": ("r64", ["re OF pairs_of[1 + ABS %s MOD 2]" % x]),
             "no value given i64": ("i64", ["INT s;", "s +:= %s;" % x, "s"]), "no value given i32": ("i32", ["SHORT INT s;", "s +:= SHORTEN %s;" % x, "s"]),
             "no value given i8": ("i8", ["SHORT SHORT SHORT INT s, t := SHORT SHORT SHORT 5;", "t -:= s;", "s := t;", "s"]), "no value given r64": ("r64", ["REAL s;", "s +:= %s;" % y, "s"]),
             "no value given r32": ("r32", ["SHORT REAL s;", "s := s + SHORT 1.5;", "s"]), "no value given b64": ("b64", ["BITS s;", "s := s XOR (%s > 0 | 16rff | 16r1);" % x, "s"]),
             "no value given b8": ("b8", ["SHORT SHORT SHORT BITS s;", "(ODD i | s := NOT s);", "s"]), "no value given bool": ("bool", ["BOOL s;", "(ODD i | s := NOT s);", "s"]),
             "no value given in a loop": ("i64", ["INT t := 0;", "FOR j TO 3 DO", "  INT s;", "  s +:= j * %s;" % x, "  t +:= s", "OD;", "t"]),
             "no value given text": ("i64", ["STRING s;", "(ODD i | s := \"ab\");", "ELEMS s"])}
        if what in ("trim in the body", "row held"):
            row = next((q for q in self.rows if len(q.dims) == 1 and q.dims[0][1] >= q.dims[0][0]), None) or self.source("vec", "i64", 9); l = row.dims[0][0]
            if what == "row held": b = self.fresh("b"); return row.t, ["[] %s %s = %s;" % (decl(row.t), b, row.name), "%s[%s]" % (b, self.subscript(*row.dims[0], 0))]
            return row.t, ["%s[%s : %s][1]" % (row.name, number(l), number(l))]
        if what == "structure": self.used.add("pair_of")
        if what == "field of an element": self.used.add("pairs_of")
        if what == "C": self.used.add("c_floor")
        if what == "recursion": self.used.add("factorial")
        return s[what]

    # ---- a loop, in its place ----
    def loop(self, k):
        r = self.r; x = self.seed * self.loops + k; loop = Loop(k + 1); last = k == self.loops - 1; t = deal("result", RESULTS, x); place = deal("place", PLACES, x)
        routine = place in ("routine", "inner routine", "parameter", "name parameter", "pure parameter", "future"); self.behind += routine
        if self.vector and self.seed // 3 % 2: place = {"par": "top", "unit": "block", "nested": "repeat"}.get(place, "top" if routine and self.behind > 1 else place)
        elif place in ("par", "unit", "nested") or self.behind > 1: self.hidden = True   # (a reader that the table of sites does not see as a body a device runs: two bodies whose places it does not know are one of several routines)
        failing = last and self.kind == "fail"; self.locals, self.captured, self.away, self.renames = [], [], set(), None; ops_before = len(self.ops)
        what = deal("eligible", ["yes"] * 7 + ["refused", "routine", "many"], x); self.free_special = self.reals_flow and not failing and r.random() < (0.7 if t[0] == "r" else 0.3)
        if failing: what = "yes"
        elif what == "many" and x % 3: what = "captures"
        if what == "refused" and place in ("par", "unit"): place = "top"
        if what == "refused" and place == "pure parameter": place = "routine"
        span = deal("range", RANGES, x) if not failing else r.choice(["to", "from", "by", "down", "last", "to"])
        if span == "bounds" and self.vector and place == "nested": place = "repeat"   # (the loop around takes the row whose bounds it asks as a value, a copy on the heap)
        head, n = self.range(span, loop)
        kind = deal("source", SOURCES, x); taken = place in ("future", "unit")   # (there a variable is taken as a value, a copy on the heap)
        if taken and r.random() < 0.6: kind = r.choice(["yield", "fed"])
        if self.vector:   # (no row of the heap or the stack, none that a body takes as a value, none that an earlier loop yielded)
            if kind not in ("vec", "vecname", "trimname", "column", "matrix", "field", "special"): kind = "vec"
            if place == "parameter": place = "name parameter"
        if failing and self.fail[0].startswith("bounds") and (place == "pure parameter" or self.vector and taken): place = "name parameter"; taken = False
        self.pure = place == "pure parameter"; s = t if r.random() < 0.5 else r.choice(MODES)
        if self.free_special and r.random() < 0.6: kind = "special"; s = t if t[0] == "r" else r.choice(list(REALS)); self.classes.append("reals without a check")
        if kind == "special": s = r.choice([s if s[0] in "ir" else "r64", "r64", "r32", r.choice(list(INTS)), t if t[0] in "ir" else "i64"])
        if kind == "fed" and self.yields: row = r.choice(self.yields); self.rows.append(row) if row not in self.rows else None
        else: row = self.source(kind, s, max(n, 1))
        self.favoured = {row.name}; module = self.modules[-1] if kind == "module" else None
        if module and place in ("future", "par", "unit", "nested", "pure parameter"): place = "routine"
        saved = list(self.rows)
        if r.random() < 0.8 and row.near: self.rows = [q for q in self.rows if q.near and (not taken or q.storage in ("yield", "fed"))]   # (a loop that captures one row of the heap stays on the host where the memory is shared)
        if module: self.rows.append(row)
        self.no_rows = self.vector and taken
        if self.no_rows: self.rows = []
        whole = list(self.scalars)
        # a routine's parameters: rows and values under other names
        ps = []; self.given = {}; self.formal = []; self.copied = False   # (whether the rows given to a pure routine are copied)
        if "parameter" in place:
            c = [q for q in self.rows if len(q.dims) < 3 and q.storage != "module" and (place != "name parameter" or q.writable and q.storage != "flex")]; take = r.sample(c, min(len(c), r.randint(1, 3)))
            if row in c and row not in take: take[0:1] = [row]
            for q in take:
                self.given[q.name] = q; a = self.fresh("p"); self.formal.append(q.renamed(a, q.near and place != "parameter")); self.rows = [z for z in self.rows if z is not q] + self.formal[-1:]; ps.append(("%s[%s] %s %s" % ("REF " if place == "name parameter" else "", ", " * (len(q.dims) - 1), decl(q.t), a), q.name))
                if q is row: self.favoured = {a}
                if q.name == self.renames: head = head.replace(q.name, a)
            if place == "pure parameter":   # a pure routine applies constants and its parameters only
                self.rows = [q for q in self.rows if q.name[0] == "p"]; self.scalars = [q for q in self.scalars if q[0] in self.constants]
                if self.renames and "LWB p" not in head: head, n = self.range("from", loop)
            a = self.fresh("p"); v = r.randint(-9, 99); v = abs(v) if self.vector else v; self.copied = v < 0 and place == "pure parameter"; self.scalars.append((a, "i64", -9, 99)); ps.append(("INT %s" % a, number(v)))   # (a formula, a negative number too, beside a row costs the pure routine a copy of the row)
        # the body
        self.what = what; self.called = 0; self.calls = what == "routine"; self.asks = r.random() < 0.3 and not self.vector
        if what == "refused": name, why = deal("refused", [q for q in REFUSED if q[0] != "row held"] if self.vector else REFUSED, x // 10); loop.note = why if why in ("kept", "eligible") else "no, " + why; self.classes.append("refused " + name); t, body = self.refused(name); self.hidden = self.hidden or name == "task"   # (the loop inside it reads rows out of the table's sight)
        else: body = self.body(t, r.randint(1, 4))
        if what == "routine" and any(re.search(r"\b%s \(" % q[0], l) for q in self.routines for l in body): self.classes.append("a body that calls a routine")   # (an operand drawn may have been given up again)
        if what == "many":
            c = self.fresh("many"); self.out.append("  INT " + ", ".join("%s%s = %d" % (c, "x" * q, q * q) for q in range(1, 71)) + ";")
            body[-1:] = ["INT %s = (%s) MOD 1000;" % (c, " + ".join("%s%s" % (c, "x" * q) for q in range(1, 71))), "INT %sn := %s;" % (c, c)] + body[-1:]; self.classes.append("many captures")
        if what == "captures": body = self.captures(t, body, place)
        if failing:
            at = {"first": 1, "second": 2, "middle": n // 2 + 1, "last but one": n - 1, "last": n}; f = self.ordinal; where = position(f); k1 = max(1, min(n, at[where])); self.from_there, self.many_fail = f % 6 == 1, False; lines = self.failing(self.fail[0], k1, n); self.from_there = False   # (V8a: every iteration from that one on: a loop with many marks)
            self.classes += ["iterations fail from one on"] * self.many_fail
            self.classes += ["fails " + self.fail[0], "fails at the %s iteration" % where]
            if f % 3 == 0:   # a second one, by another check: of the two the least counts
                c = [q for q in FAILURES if (q[1] is None or q[1] in self.checks) and q[0] != self.fail[0] and (self.gnu or not q[0].startswith("assert")) and not ((self.no_rows or self.pure) and q[0].startswith("bounds")) and not (self.vector and "dimension" in q[0])]; q = r.choice(c); k2 = r.choice([z for z in (1, 2, 5, n // 2, n // 2 + 2, n - 1, n) if z != k1 and 1 <= z <= n])
                more = self.failing(q[0], k2, n); lines = lines + more if r.random() < 0.5 else more + lines; self.classes.append("two iterations fail"); self.note_fail = "%s at %d, %s at %d" % (self.fail[0], k1, q[0], k2)
            else: self.note_fail = "%s at %d" % (self.fail[0], k1)
            if r.random() < 0.2: j, c = self.fresh("j"), self.fresh("n"); lines = ["INT %s := 0;" % c, "FOR %s TO 3 DO" % j] + ["  " + l for l in lines] + ["  %s +:= 1;" % c, "OD;"]
            at = r.randint(0, len(body) - 1) if self.can_insert else 0; body[at:at] = lines
        self.classes += ["place " + place, "range " + ("%s" % deal("range", RANGES, x) if not failing else "failing"), "kind " + self.kind, "rows in VEC storage alone" if self.vector else "rows of every storage"] + ["result " + t] * (what != "refused")
        self.far = self.stored(body, place); self.rows = saved; self.scalars = whole
        self.counted = what != "many"; self.wrap(loop, place, t, head, body, ps, n, module)
        self.locals = []; self.turn = self.start = None

    can_insert = True

    # ---- what a second launch meets ----
    @staticmethod
    def two(t):
        """two different values of the mode"""
        p = prefix(t) if t in WIDTH else ""
        return {"i": (p + "3", p + "5"), "r": (p + "1.5", p + "2.5"), "b": (p + "16r1", p + "16r2")}[t[0]] if t in WIDTH else ("TRUE", "FALSE") if t == "bool" else ('"a"', '"b"')

    @staticmethod
    def told_by(row):
        """a truth value that hangs on an element of the row, another one at the next iteration"""
        e = "%s[%s]" % (row.name, ", ".join("i MOD %d + %s" % (u - l + 1, number(l) if l >= 0 else "(%s)" % number(l)) for l, u in row.dims)); p = prefix(row.t) if row.t in WIDTH else ""
        return {"i": "ODD " + e, "r": "%s > %s0.0" % (e, p), "b": "(%s AND %s16r1) = %s16r1" % (e, p, p)}[row.t[0]] if row.t in WIDTH else e if row.t == "bool" else "ODD ABS " + e

    def turned(self, t, body, by, rows=()):
        """the body, its result hanging on the INT `by', whose next value has the other parity, and on an element of every one of the rows"""
        a, b = self.two(t); w = a
        if rows: c = " /= ".join("(%s)" % self.told_by(q) for q in rows[:2]); w = "%s(%s | %s | %s)" % ("BOOL " if t == "bool" else "", c, a, b)
        return body[:-1] + ["%s(ODD i = ODD %s | %s | %s)" % ("BOOL " if t == "bool" else "", by, body[-1], w)]

    def again(self, ps):
        """the actual parameters of a second call: rows with the bounds and the interval of the first ones and other elements, another value"""
        out = []
        for formal, actual in ps:
            if formal.startswith("INT "): v = int(actual.replace(" ", "")); out.append(number(v - 1 if v > 0 else v + 1)); continue
            q = self.given[actual]; b = self.fresh("a"); v = ["p", "q", "s"][:len(q.dims)]; (l, u) = q.dims[0]; k = ["(p = %s | %s | p + 1)" % (number(u), number(l))] + v[1:]
            self.out.append("  %s [%s] %s %s; %s %s[%s] := %s%s[%s] %s;" % ("VEC" if q.near else "HEAP", ", ".join("%s : %s" % (number(x), number(y)) for x, y in q.dims), decl(q.t), b,
                            " ".join("FOR %s FROM %s TO %s DO" % (c, number(x), number(y)) for c, (x, y) in zip(v, q.dims)), b, ", ".join(v), "- " if q.t[0] == "r" else "", actual, ", ".join(k), " ".join("OD" for c in v)))
            out.append(b)
        return " (%s)" % ", ".join(out)

    def captures(self, t, body, place):
        """the body takes a dozen captures and more, which a launch still takes: rows, each forty bytes of the launch's record, or where it takes none values"""
        with self.other_draws() as r:
            k = r.choice([12, 28, 36, 40, 44, 48]); c = self.fresh("many"); names = ["%s%s%s" % (c, chr(97 + q // 26), chr(97 + q % 26)) for q in range(k)]; self.classes.append("a dozen captures")
            if self.pure or self.no_rows: self.out.append("  INT " + ", ".join("%s = %d" % (x, q * q) for q, x in enumerate(names)) + ";"); e = names
            else:
                self.out.append("  VEC [1 : 3] INT %s; FOR q TO 3 DO %s OD;" % (", ".join(names), "; ".join("%s[q] := q * %d" % (x, q + 1) for q, x in enumerate(names)))); e = [x + "[i MOD 3 + 1]" for x in names]
                self.classes += ["a record beyond a kilobyte"] * (k > 25); self.captured += [Row(x, "i64", [(1, 3)], storage="vec", near=True) for x in names]
            return body[:-1] + ["INT %s = %s;" % (c, " + ".join(e)), "%s(ODD %s | %s | %s)" % ("BOOL " if t == "bool" else "", c, body[-1], self.two(t)[0])]

    # ---- a loop beside another one ----
    def beside(self, loop, place):
        """a second loop, to run beside the one that was made last: its range, rows, mode and body are its own.  Where nothing checks the reals and
        the first makes none, it may make a value that is no number, in one iteration"""
        kept = {k: getattr(self, k) for k in ("locals", "captured", "away", "renames", "rows", "free_special", "turn", "start", "favoured", "pure", "no_rows", "calls", "asks", "copied")}
        with self.other_draws() as r:
            raises = self.reals_flow and not self.free_special and r.random() < 0.8; taken = place in ("future", "unit"); other = Loop(self.loops + loop.k)
            self.locals, self.captured, self.away, self.renames = [], [], set(), None; self.free_special = self.pure = self.calls = self.asks = self.copied = False; self.no_rows = self.vector and taken
            t = r.choice(["r64", "r64", "r32"] if raises else MODES); head, n = self.range(r.choice(["to", "from", "by", "down", "last"] + ["few"] * (not raises)), other)
            if self.no_rows: self.rows = []
            else:
                old = [q for q in self.rows if q.near and not taken and q.storage not in ("yield", "fed") and r.random() < 0.3]
                row = self.source(r.choice(["vec", "vecname", "trimname", "matrix"] + ["heap", "loc"] * (not self.vector)), r.choice(MODES), n); self.rows = old + [row]; self.favoured = {row.name}
            body = self.body(t, r.randint(1, 3))
            if raises:
                z = self.fresh("z"); p = prefix(t); at = number(self.start + self.turn[2] * r.choice([n - 1, n - 1, n // 2]))
                body[-1:] = ["%s %s = (i = %s | %s0.0 | %s2.0);" % (decl(t), z, at, p, p), "(i = %s | %s / %s | %s)" % (at, z, z, body[-1])]
            made = (other, t, head, body, n, self.stored(body, place), True, raises); self.classes += ["loops beside each other"] + ["a flag beside none"] * raises
        for k, v in kept.items(): setattr(self, k, v)
        return made

    def body(self, t, d):
        r = self.r; lines = []; self.can_insert = True; self.nest = 0
        if r.random() < 0.6:
            for _ in range(r.randint(1, 4)):
                ty = r.choice([r.choice(MODES), t]); v, more = self.variable(ty, min(d, 2)); lines += more; self.locals.append(v)
            for _ in range(r.randint(1, 4)): lines += self.statement(min(d, 3), 2)
            self.can_insert = False
            if self.gnu and r.random() < 0.3: lines.append("ASSERT (%s OR TRUE);" % self.expr("bool", d).par())
        v = self.expr(t, d); s = v.text
        return lines + ["(%s)" % s if s.startswith("REF") else s]

    def tell(self, t, tag, row):
        self.used.add(t); return "tell_%s (\"%s \", %s);" % (t, tag, row)

    def wrap(self, loop, place, t, head, body, ps, n, module):
        """the loop in its place, with what tells its result"""
        r = self.r; put = self.out.append; d = decl(t); tag = "loop %d" % loop.k; res = "[] " + d; name = self.fresh("r")
        first = (loop, t, head, body, n, self.far, self.counted, self.free_special); failing = self.kind == "fail" and loop.k == self.loops; turns = not failing and loop.note[:2] != "no"

        def said(ind, runs, before, after, made=first):
            """the loop's lines, with something before the first and behind the last; the note says what is expected of it"""
            loop, t, head, body, n, far, counted, free = made; k = loop.note
            if k == "kept": k += ", %d runs; rows: HEAP" % runs   # (the layer is asked for no device: it finds no text for what the loop calls)
            if k == "eligible":   # (the host computes the first iteration, and the layer is asked for the rest)
                must = n >= 2 and counted
                k += ", %s%d runs; rows: %s%s%s" % ("" if must else "at most ", runs, far, "; may leave the numbers" if free else "", "; fails" if failing and loop is first[0] else "")
            put("%s%s%s  { loop %d: %s }" % (ind, before, head, loop.k, k)); self.out.extend(ind + "  " + l for l in body); put(ind + "OD" + after)

        def turning(made, by, rows=()):   # (a row that the body did not read before may lie further from a device)
            lines = self.turned(made[1], made[3], by, rows); kept = self.rows; self.rows = kept + list(rows); far = self.stored(lines, place) if rows else made[5]; self.rows = kept
            if made[0].note == "eligible" and made[4] >= 2 and made[6]: self.classes += ["another value"] + ["another row"] * bool(rows and far != "LOC")   # (counted where a device must run it)
            return (*made[:3], lines, made[4], far, *made[6:])
        opened, closed = ("ACCESS %s (" % module, ")") if module else ("", "")
        if loop.note == "eligible" and place in ("top", "block", "repeat") and self.what in ("yes", "routine") and n >= 1 and (self.hidden or not self.vector) and self.h.random() < 0.6: return self.handed(first, place, said, turning if turns else None, opened, closed)
        if place in ("top", "block", "future"):
            if place == "future":
                how = self.q.choice(["at once", "a future", "the program", "a future", "the program"]); other = None if how == "at once" else self.beside(loop, "future" if how == "a future" else "top"); s = self.fresh("s")
                said("  ", 1, "FUT %s f%s = ASYNC (" % (res, name), ");")
                if other:   # (what the program does before it awaits the future; of two futures the second is awaited first)
                    if how == "a future": said("  ", 1, "FUT [] %s f%s = ASYNC (" % (decl(other[1]), s), ");", other); put("  [] %s %s = AWAIT f%s;" % (decl(other[1]), s, s))
                    else: said("  ", 1, "[] %s %s = " % (decl(other[1]), s), ";", other)
                    put("  " + self.tell(other[1], "loop %d" % other[0].k, s))
                put("  %s %s = AWAIT f%s;" % (res, name, name))
            elif place == "block": put("  %s %s = BEGIN" % (res, name)); put("    INT %s = %d;" % (self.fresh("c"), r.randint(1, 99))); said("    ", 1, opened, closed); put("  END;")
            else: said("  ", 1, "%s %s = %s" % (res, name, opened), closed + ";")
            put("  " + self.tell(t, tag, name))
            if n >= 1: self.yields.append(Row(name, t, [(1, n)], *((low(t), high(t)) if t[0] == "i" else (None, None)), False, "fed", True))
        elif place in ("routine", "parameter", "name parameter", "pure parameter", "inner routine"):
            f = self.fresh("f"); twice = r.random() < 0.5; formal = "(%s) " % ", ".join(a for a, b in ps) if ps else ""; actual = " (%s)" % ", ".join(b for a, b in ps) if ps else ""
            twice = twice or bool(ps) and self.q.random() < 0.8; g = None
            if twice and turns:   # the second call meets another value, and other rows
                rows = [q for q in self.formal if all(u >= l for l, u in q.dims)]
                if ps: first = turning(first, next(a.split()[-1] for a, b in ps if a.startswith("INT ")), rows)
                else: g = self.fresh("g"); put("  INT %s := 3;" % g); first = turning(first, g)
            if place == "inner routine": put("  PROC %s = %s: BEGIN INT level = 1;" % (f, res)); said("    ", 1 + twice, "PROC deep = %s: %s" % (res, opened), closed + ";", first); put("    deep"); put("  END;")
            else: said("  ", 1 + twice, "%sPROC %s = %s%s: %s" % ("PURE " if place == "pure parameter" else "", f, formal, res, opened), closed + ";", first)
            put("  " + self.tell(t, tag + "a", f + actual))
            if twice:
                if g: put("  %s := 4;" % g)
                put("  " + self.tell(t, tag + "b", f + (self.again(ps) if ps and turns else actual)))
        elif place == "repeat":
            put("  FOR turn TO 3 DO"); w = [q for q in self.rows if q.writable and all(u >= l for l, u in q.dims)]
            for q in r.sample(w, min(2, len(w))):   # the host writes into a row between two runs of the loop
                v = self.fill(q.t, "(turn * 13)", False)
                if q.lo is None or v[1] is None or v[1] >= q.lo and v[2] <= q.hi: put("    %s[%s] := %s;" % (q.name, ", ".join(number(r.randint(l, u)) for l, u in q.dims), v[0]))
            said("    ", 3, "%s %s = %s" % (res, name, opened), closed + ";", turning(first, "turn") if turns else first); put("    " + self.tell(t, tag, name)[:-1]); put("  OD;")
        elif place in ("par", "unit"):   # beside another loop, once or three times
            other = self.beside(loop, place); s = self.fresh("s"); many = not failing and self.q.random() < 0.6; ind, runs = ("    ", 3) if many else ("  ", 1); d2 = decl(other[1]); both = [(first, name, "x"), (other, s, "y")]
            if self.q.random() < 0.5: both.reverse()
            if many: put("  FOR turn TO 3 DO"); both = [(turning(m, "turn") if m[0].note[:2] != "no" else m, a, b) for m, a, b in both]
            if place == "par":
                put("%sFLEX [1 : 0] %s %s; FLEX [1 : 0] %s %s;" % (ind, d, name, d2, s)); put(ind + "PAR (")
                for k, (m, a, b) in enumerate(both): said(ind + "  ", runs, a + " := ", "," * (1 - k), m)
                put(ind + ");"); told = [self.tell(m[1], "loop %d" % m[0].k, a) for m, a, b in both]
            else:
                put("%sSTRUCT (%s) %s = DPAR (" % (ind, ", ".join("[] %s %s" % (decl(m[1]), b) for m, a, b in both), name))
                for k, (m, a, b) in enumerate(both): said(ind + "  ", runs, "", "," * (1 - k), m)
                put(ind + ");"); told = [self.tell(m[1], "loop %d" % m[0].k, "%s OF %s" % (b, name)) for m, a, b in both]
            put(ind + told[0]); put(ind + (told[1][:-1] if many else told[1]))
            if many: put("  OD;")
        else:   # nested: in the body of another parallel loop, which no device runs
            put("  [] %s %s = DPAR FOR turn TO 3 DO  { loop %d: no }" % (res, name, loop.k)); put("    INT kept = turn;"); said("    ", 3, "", "", turning(first, "kept") if turns else first); put("  OD;")
            put("  FOR turn TO 3 DO"); put("    " + self.tell(t, tag, "%s[turn]" % name)[:-1]); put("  OD;")

    # ---- loops that are handed routines (V8g) ----
    def value_routine(self, t, more=()):
        """a pure routine text from the mode to itself, over its parameter, constants and rows that no assignation reaches; (the text, whether it reads a row)"""
        kept = {k: getattr(self, k) for k in ("locals", "rows", "scalars", "free_special", "calls", "asks", "no_rows", "pure", "favoured", "turn")}; x = self.fresh("x"); r = self.r; self.turn = None; p = prefix(t) if t in WIDTH else ""
        lo, hi = (-100, 100) if t in ("i8", "i16") else (-1000, 1000) if t[0] == "i" else (-1e5, 1e5) if t[0] == "r" else (None, None)
        self.free_special = self.asks = self.pure = self.no_rows = False; self.calls = r.random() < 0.4; self.called = 3   # (one call at most)
        self.rows = [] if self.vector else [q for q in self.rows if q.storage in ("yield", "fed") and all(u >= l for l, u in q.dims)]; self.favoured = {q.name for q in self.rows}
        self.scalars = [q for q in self.scalars if q[0] in self.constants] + list(more); self.locals = [(x, t, lo, hi)]; read = [q.name for q in self.rows]
        v = self.expr(t, 2).text; w = self.expr(t, 1).text
        for k, z in kept.items(): setattr(self, k, z)
        small = {"i": "%s > %s AND %s < %s" % (x, number(lo) if t == "i64" else "- %s%d" % (p, -lo) if lo else "", x, "%s%d" % (p, hi) if hi else ""), "r": "ABS %s < %s1.0e5" % (x, p)}.get(t[0]) if t in INTS or t in REALS else None
        e = "(%s | %s | %s)" % (small, v, x) if small else "(%s | %s | %s)" % (x, v, w) if t == "bool" else "(%s = %s | %s | %s)" % (x, w, v, x)
        text = "(%s %s) %s: %s" % (decl(t), x, decl(t), e)
        return text, any(re.search(r"\b%s\b" % q, text) for q in read)

    def handed(self, made, place, said, turning, opened, closed):
        """a loop whose body hands its value on to a routine: a parameter, given another routine at every call, or one declared in every turn of a loop"""
        loop, t, head, body, n, far, counted, free = made; put = self.out.append; d = decl(t); tag = "loop %d" % loop.k; name = self.fresh("r"); f, g, k, v = self.fresh("f"), self.fresh("g"), self.fresh("k"), self.fresh("v")
        routine = "PURE PROC (%s) %s" % (d, d); failing = self.kind == "fail" and loop.k == self.loops
        with self.other_draws(self.h) as r:
            two = r.random() < 0.3; self.classes += ["handed " + place, "a body that calls a routine"] + ["two routines handed"] * two; self.hidden = True   # (the optimiser's copies of the routine around the loop are several readers of a row)
            texts = [self.value_routine(t, [(k, "i64", -9, 99)] if place != "repeat" else [("turn", "i64", 1, 3)]) for _ in range(3)]
        self.classes += ["a routine handed that reads a row"] * any(q for _, q in texts); far = "HEAP" if far == "VEC" and any(q for _, q in texts) else far
        lines = body[:-1] + (["%s %s = %s;" % (d, v, body[-1]), "(ODD i | %s (%s) | %sx (%s))" % (g, v, g, v)] if two else ["%s (%s)" % (g, body[-1])]); made = (loop, t, head, lines, n, far, counted, free)
        res = "[] " + d; formal = "(%s %s%s)" % (routine, g, ", %sx" % g if two else ""); give = lambda *a: " (%s)" % ", ".join(a[:1 + two])
        if place == "repeat":
            put("  FOR turn TO 3 DO"); put("    PURE PROC %s = %s;" % (g, texts[0][0]))
            if two: put("    PURE PROC %sx = %s;" % (g, texts[1][0]))
            said("    ", 3, "%s %s = %s" % (res, name, opened), closed + ";", turning(made, "turn") if turning and not two else made); put("    " + self.tell(t, tag, name)[:-1]); put("  OD;"); return
        first = self.fresh("g"); constant = "  INT %s = 7;" % k; put(constant); put("  PURE PROC %s = %s;" % (first, texts[0][0])); self.constants.add(k); self.scalars.append((k, "i64", -9, 99))
        if place == "block":   # (the routine around the loop in a range of its own, called where it is declared)
            put("  %s %s = BEGIN" % (res, name)); said("    ", 1, "PROC %s = %s %s: %s" % (f, formal, res, opened), closed + ";", made); put("    %s%s" % (f, give(first, texts[1][0]))); put("  END;"); put("  " + self.tell(t, tag, name))
        else:
            said("  ", 1 if failing else 4, "PROC %s = %s %s: %s" % (f, formal, res, opened), closed + ";", made)
            put("  %s %s = %s%s;" % (res, name, f, give(first, texts[1][0]))); put("  " + self.tell(t, tag + "a", name))
            if not failing:   # (the same routine again at another place, and a text whose surroundings are another call's)
                h = self.fresh("h"); put("  " + self.tell(t, tag + "b", f + give(texts[2][0], first)))
                put("  PROC %s = (INT %s) VOID: %s;" % (h, k, self.tell(t, tag + "c", f + give(texts[1][0], first))[:-1])); put("  %s (5); %s (12);" % (h, h))
        self.yields.append(Row(name, t, [(1, n)], *((low(t), high(t)) if t[0] == "i" else (None, None)), False, "fed", True))

    # ---- the routines the optimiser puts in place ----
    def small_routine(self):
        r = self.r; name = self.fresh("f"); t = r.choice(["i64", "r64", "r32", "i32", "bool", "char"]); ps = []; self.calls = self.asks = False
        for _ in range(r.randint(1, 3)):
            ty = r.choice([t, "i64", "r64"]); lo, hi = (-1000, 1000) if ty == "i64" else (-100, 100) if ty[0] == "i" else (-1e5, 1e5) if ty[0] == "r" else (None, None); ps.append((self.fresh("p"), ty, lo, hi))
        rows, scalars, self.rows, self.scalars, self.locals = self.rows, self.scalars, [], [], list(ps); v = self.expr(t, 2)
        self.rows, self.scalars, self.locals = rows, scalars, []
        self.out.append("  PURE PROC %s = (%s) %s: %s;" % (name, ", ".join("%s %s" % (decl(q[1]), q[0]) for q in ps), decl(t), v.text))
        lo, hi = (v.lo, v.hi) if v.lo is not None else ((low(t), high(t)) if t[0] == "i" else (None, None))
        self.routines.append((name, t, [q[1:] for q in ps], lo, hi))

    # ---- the library's operations on whole rows, beside the bodies ----
    def library(self):
        """operations of ROWS and PARALLEL over rows with values that stay finite; what the devices' own kernels compute"""
        r = self.r; n = r.choice([300, 700, 4096]); a, b, k = self.fresh("a"), self.fresh("a"), self.fresh("k"); tag = "library"; self.used |= {"r64", "i64"}; self.classes.append("library")
        s = ["  VEC [1 : %d] REAL %s, %s; VEC [1 : %d] INT %s;" % (n, a, b, n, k),
             "  FOR q TO %d DO %s[q] := (q MOD 91 - 45) / 7.0; %s[q] := (ODD q | - 0.5 | q * 1.0e-3); %s[q] := q * 7919 MOD 2003 - 1001 OD;" % (n, a, b, k)]
        real = ["%s + %s" % (a, b), "%s * %s - %s" % (a, b, a), "%s / (ABS %s + %s)" % (a, b, self.ones(s, n)), "2.5 * %s" % a, "- %s" % a, "%s * %s + 0.125 * %s" % (a, a, b)]
        ints = ["%s + %s" % (k, k), "%s * %s - %s" % (k, k, k), "3 * %s" % k, "ENTIER %s" % a, "ROUND %s" % a]
        for e in r.sample(real, 2): s.append("  " + self.tell("r64", tag, "ACCESS ROWS (%s)" % e))
        s.append("  " + self.tell("i64", tag, "ACCESS ROWS (%s)" % r.choice(ints)))
        s.append("  ACCESS PARALLEL ([1 : 1] REAL one; one[1] := sum_real (%s); %s; [1 : 1] INT all; all[1] := sum_int (%s); %s);" % (r.choice([a, b]), self.tell("r64", tag, "one")[:-1], k, self.tell("i64", tag, "all")[:-1]))
        self.out += s

    def ones(self, s, n):
        c = self.fresh("a"); s[1:1] = ["  VEC [1 : %d] REAL %s; FOR q TO %d DO %s[q] := 1.0 OD;" % (n, c, n, c)]; return c

    # ---- a loop with operations of a module that is compiled apart, under other checks (X310) ----
    def compiled_apart(self):
        """the module's text, and behind the program's loops one whose body has its operations beside the program's own; its choices are its own, so that every other program of a seed stays as it is.
        The checks of the module are those that the program does not have.  Whether the loop fails, and where, is the interpreter's to say"""
        b = random.Random("vec, compiled apart, %d" % self.seed)
        if self.note_fail != "nothing" or b.random() >= 0.35: return None
        whole = lambda: b.choice([2, 3, 7, 1000, 10 ** b.randint(4, 18), 2 ** b.randint(10, 62)]); real = lambda: "1.0e%s%d" % (b.choice(["", "-"]), b.choice([1, 3, 10, 100, 200, 300]))
        def ints(d, leaves, reals_of):
            if d == 0: return b.choice(leaves)
            x = ints(d - 1, leaves, reals_of); o = b.choice(["%s * %d", "%s * %s", "%s * %s", "%s + %d", "%s - %d", "- %s", "ABS %s", "%s MOD %d", "%s OVER %d", "LENG SHORTEN %s", "%s + %s", "%s + ROUND %s", "%s ** 2", "%s ** 3"])
            return "(" + (o % (x, reals_of(1)) if "ROUND" in o else o % (x, whole()) if "%d" in o else o % ((x, ints(d - 1, leaves, reals_of)) if o.count("%s") == 2 else x)) + ")"
        def reals(d, leaves, ints_of):
            if d == 0: return b.choice(leaves)
            x = reals(d - 1, leaves, ints_of); o = b.choice(["%s * {r}", "%s * %s", "%s / %s", "%s + {r}", "%s - %s", "- %s", "sqrt (ABS %s)", "LENG SHORTEN %s", "%s + {i}", "%s ** 2", "%s ** (- 1)"]).format(r=real(), i=ints_of(1))
            return "(" + o % ((x, reals(d - 1, leaves, ints_of)) if o.count("%s") == 2 else x) + ")"
        far = ints(2, ["a"], lambda d: "y"); off = reals(2, ["y"], lambda d: "a"); n = b.choice([40, 60, 300]); at, ar, r = self.fresh("a"), self.fresh("a"), self.fresh("r"); k = 2 * self.loops + 1; self.used.add("i64")
        here = ["far (%s[i], %s[i])" % (at, ar)] + ["%s[i]" % at, "i"] * b.choice([0, 1]); there = ["off (%s[i], %s[i])" % (at, ar)] + ["%s[i]" % ar] * b.choice([0, 1])
        e = ints(b.randint(0, 2), here, lambda d: reals(d, there, lambda d: "i")); z = reals(b.randint(0, 2), there, lambda d: b.choice(here))
        self.out += ["  VEC [1 : %d] INT %s; FOR q TO %d DO %s[q] := (q * 7919 MOD 2003 - 1001) * (q MOD 5 = 0 | 4000000000 |: q MOD 5 = 1 | 1000 | 1) OD;" % (n, at, n, at),
                     "  VEC [1 : %d] REAL %s; FOR q TO %d DO %s[q] := (q * 104729 MOD 2003 - 1001) * (q MOD 7 = 0 | 1.0e200 |: q MOD 7 = 1 | 1.0e-200 | 0.001) OD;" % (n, ar, n, ar),
                     "  [] INT %s = DPAR FOR i TO %d DO  { loop %d: eligible, 1 runs; rows: VEC; may leave the numbers }" % (r, n, k)]
        e = e if "far (" in e or "off (" in e else "(%s + %s)" % (e, here[0])
        self.out += ["    %s" % e] if b.random() < 0.5 else ["    REAL z = %s;" % z, "    (ABS z < 1.0e12 | ENTIER (z * 1000.0) |: z > 0.0 | 1 |: z < 0.0 | 2 | 3) + %s MOD 1000" % here[0]]
        self.out += ["  OD;", "  " + self.tell("i64", "loop %d" % k, r)]; self.note_fail = "perhaps"; self.classes.append("a module compiled apart")
        return "%s%s COMMENT\nMODULE APARTLY = DEF\n  PUB PURE PROC far = (INT a, REAL y) INT: %s;\n  PUB PURE PROC off = (INT a, REAL y) REAL: %s;\n  SKIP\nFED\n" % (APART, ",".join(["none"] + [c for c in ("bounds", "overflow", "real") if c not in self.checks]), far, off)

    # ---- the program ----
    def program(self):
        r = self.r; self.edged, self.tables, self.lengths, self.yields, self.favoured, self.note_fail, self.calls, self.asks = set(), {}, {}, [], set(), "nothing", False, False; self.constants = set(); self.from_there = self.many_fail = False
        for _ in range(r.randint(1, 3)): self.small_routine()
        for _ in range(r.randint(1, 2)):
            self.source(r.choice(["vec", "matrix"] if self.vector else ["vec", "heap", "loc", "matrix"]), r.choice(MODES), r.randint(1, 40))
        for _ in range(r.randint(3, 6)):   # values a body captures, a constant or a variable
            t = r.choice(MODES); c = self.fresh("c"); self.free_special = False; v = self.literal(t); fixed = r.random() < 0.5; self.constants |= {c} if fixed else set(); self.out.append("  %s %s %s %s;" % (decl(t), c, "=" if fixed else ":=", v.text)); self.scalars.append((c, t, v.lo, v.hi))
        where = r.randint(0, self.loops - 1) if r.random() < 0.35 else -1; self.hidden = False; self.behind = 0
        for k in range(self.loops):
            if k == where: self.library()
            self.loop(k)
        if self.vector and not self.hidden: self.classes.append("rows plainly read")
        beside = self.compiled_apart()
        s = ["COMMENT a68gen.py --profile vec, seed %d; flags:%s;%s fails: %s COMMENT" % (self.seed, " --gnu" if self.gnu else "", " rows: VEC%s;" % ("" if self.hidden else ", plainly read") if self.vector else "", self.note_fail), "PR check %s PR" % ",".join(["none"] + sorted(self.checks))] + ["ACCESS APARTLY"] * (beside is not None) + ["BEGIN", HEAD]
        extra = {"pair_of": "  COMPL pair_of = 1.5 I 0.5;", "pairs_of": "  [] COMPL pairs_of = (1.5 I 0.5, 2.5 I 3.0);", "c_floor": "  PURE PROC (REAL) REAL c_floor = NEST PURE C \"floor\";", "factorial": "  PURE PROC factorial = (INT k) INT: (k <= 1 | 1 | k * factorial (k - 1));"}
        s += [TELL[t] for t in TELL if t in self.used] + [extra[x] for x in extra if x in self.used] + self.out + ["  print ((\"end\", newline))", "END"]
        return settled("\n".join(s) + "\n") + (beside or "")


def generate(seed, size=12): return Gen(seed, size).program()


def described(seed, size=12):
    """the text, the classes that occur in it, the operations its bodies do"""
    g = Gen(seed, size); text = g.program()
    return text, g.classes, g.ops


if __name__ == "__main__":
    import sys
    sys.stdout.write(generate(int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 12))
