#!/usr/bin/env python3
"""operators-check.py --tool PA68COERCE --standard PRELUDE --out DIR [--self-test]

The operators of the Revised Report's standard prelude (RR 10.2.3, 10.2.4; the operators of 10.2.1.n, o) and its
constants and functions (10.2.1, 10.2.3.12), each at every length PA/68 has (spec/manifest.md section 2, D29: integers
and bits from SHORT SHORT SHORT to LONG LONG, reals and complex numbers likewise (FP4, FP8, binary32, binary64, FP80;
LONG LONG REAL is a mode of its own), bytes from SHORT SHORT to LONG LONG) and in every representation PA/68 has for
the Report's symbols (9.4.1.c and the declarations of 10.2.3: the ASCII forms; `^` is PA/68's own spelling of the up
symbol, beside `**` and UP, wherever the Report declares that symbol).  X166, 2026-11-29.

One program is written (DIR/operators.a68), a line for every application, and the front end (pa68coerce) is run on
it; a line it refuses is an operator the prelude lacks.  Every application is checked three ways:

  1. its operands are values (identities) of exactly the Report's modes, or variables where the Report's operand is a
     name: an operator the prelude declares for other modes, or not at all, is refused (E-MODE-127);
  2. its yield is the Report's mode: `mk RESx (a S b)` with an operator RESx of this program declared for a marker and
     exactly that mode (a firm position: no widening, so a REAL where the Report yields an INT is refused);
  3. a dyadic operator's priority is the Report's (10.2.3.0): with LOWx of priority p - 1 declared for a marker and the
     yield, `mk LOWx a S b` is a formula only where S binds tighter than p - 1; with HIGx of priority p + 1 declared on
     two markers and yielding the right operand's mode, `a S mk HIGx mk` is one only where S binds no tighter than p.

What the Report has and PA/68 lacks on purpose or for now stands in KNOWN with the reason; the check says when such a
line is no longer refused (take the mark out then).  A missing PRIO is E-SYN-30 on its line.

The sizes beyond the platform's (X168, decision D103): a second program (DIR/beyond.a68) makes the same checks at LONG
LONG LONG and SHORT SHORT SHORT SHORT (BYTES: SHORT SHORT SHORT and LONG LONG LONG).  With --fold-sizes each such size is
the longest or the shortest, one mode with it, so every check passes as at that size (LENG and SHORTEN are left out:
their yields lie beyond again and have no declaration; the identifiers of the standard environment are tags, which
nothing folds); without the switch the program is refused, by E-SYN-54 alone, at every declaration of a size beyond.

With --self-test the check is first run with copies of the prelude with one defect each (an operator taken out, a
priority changed, a yield changed), each of which must be told; then on the prelude as it stands."""
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

# the ladder (D29): prefix, the identifiers' prefix
SIZES = ["SHORT SHORT SHORT ", "SHORT SHORT ", "SHORT ", "", "LONG ", "LONG LONG "]
BYTES_SIZES = SIZES[1:]   # (bytes shorths: SHORT SHORT to LONG LONG)
def tagpre(L): return L.lower().replace(" ", "_")

# the Report's symbols in the representations PA/68 has (9.4.1.c with the symbol sets of 10.2.3)
OR_ = ["OR"]; AND_ = ["&", "AND"]; NOT_ = ["~", "NOT"]
EQ_ = ["=", "EQ"]; NE_ = ["/=", "NE"]; LT_ = ["<", "LT"]; LE_ = ["<=", "LE"]; GE_ = [">=", "GE"]; GT_ = [">", "GT"]
TIMES_ = ["*"]; OVER_ = ["%", "OVER"]; MOD_ = ["%*", "MOD"]; UP_ = ["**", "UP", "^"]; I_ = ["+*", "I"]
SHL_ = ["UP", "SHL", "^"]; SHR_ = ["DOWN", "SHR"]; ELEM_ = ["ELEM"]
R_ALL = EQ_ + NE_ + LT_ + LE_ + GE_ + GT_
E_ALL = EQ_ + NE_
MINUSAB_ = ["-:=", "MINUSAB"]; PLUSAB_ = ["+:=", "PLUSAB"]; TIMESAB_ = ["*:=", "TIMESAB"]; DIVAB_ = ["/:=", "DIVAB"]
OVERAB_ = ["%:=", "OVERAB"]; MODAB_ = ["%*:=", "MODAB"]; PLUSTO_ = ["+=:", "PLUSTO"]
PRIO = {}
for s in MINUSAB_ + PLUSAB_ + TIMESAB_ + DIVAB_ + OVERAB_ + MODAB_ + PLUSTO_: PRIO[s] = 1
for s in OR_: PRIO[s] = 2
for s in AND_: PRIO[s] = 3
for s in EQ_ + NE_: PRIO[s] = 4
for s in LT_ + LE_ + GE_ + GT_: PRIO[s] = 5
for s in ["-", "+"]: PRIO[s] = 6
for s in TIMES_ + ["/"] + OVER_ + MOD_ + ELEM_: PRIO[s] = 7
for s in UP_ + SHL_ + SHR_ + ["LWB", "UPB"]: PRIO[s] = 8
for s in I_: PRIO[s] = 9

class App:
    """one application: section of the Report, symbol, operand modes (one or two; a mode beginning with REF is a
    variable of the rest), yield (None: VOID), or an identifier applied (ident) with its arguments"""
    def __init__(self, sec, sym, ops, yields, ident=False):
        self.sec, self.sym, self.ops, self.yields, self.ident = sec, sym, ops, yields, ident
    def name(self):
        if self.ident: return f"{self.sym}" + (f" ({', '.join(self.ops)})" if self.ops else "") + (f" {self.yields}" if self.yields else "")
        return f"{self.sym} ({', '.join(self.ops)}) {self.yields or 'VOID'}"

def table(sizes=SIZES, bytes_sizes=BYTES_SIZES, beyond=False):
    A = []
    def op(sec, syms, ops, y):
        for s in syms: A.append(App(sec, s, ops, y))
    # 10.2.1.n, o: characters and their integral equivalents
    op("10.2.1.n", ["ABS"], ["CHAR"], "INT"); op("10.2.1.o", ["REPR"], ["INT"], "CHAR")
    # 10.2.3.1: rows (rows is a union of row modes: a few of them)
    for rows in ["[] INT", "[,] REAL", "STRING", "[] [] CHAR", "REF [] INT"]:
        for s in ["LWB", "UPB"]:
            op("10.2.3.1.b, c", [s], ["INT", rows], "INT"); op("10.2.3.1.d, e", [s], [rows], "INT")
    # 10.2.3.2: truth values
    op("10.2.3.2.a", OR_, ["BOOL", "BOOL"], "BOOL"); op("10.2.3.2.b", AND_, ["BOOL", "BOOL"], "BOOL")
    op("10.2.3.2.c", NOT_, ["BOOL"], "BOOL"); op("10.2.3.2.d", EQ_, ["BOOL", "BOOL"], "BOOL")
    op("10.2.3.2.e", NE_, ["BOOL", "BOOL"], "BOOL"); op("10.2.3.2.f", ["ABS"], ["BOOL"], "INT")
    for k, L in enumerate(sizes):
        I, R, C, B = L + "INT", L + "REAL", L + "COMPL", L + "BITS"
        LI = (sizes[k + 1] if k + 1 < len(sizes) and not beyond else None)
        # 10.2.3.3: integers
        for sec, syms in (("10.2.3.3.a", LT_), ("10.2.3.3.b", LE_), ("10.2.3.3.c", EQ_), ("10.2.3.3.d", NE_), ("10.2.3.3.e", GE_), ("10.2.3.3.f", GT_)):
            op(sec, syms, [I, I], "BOOL")
        op("10.2.3.3.g", ["-"], [I, I], I); op("10.2.3.3.h", ["-"], [I], I); op("10.2.3.3.i", ["+"], [I, I], I)
        op("10.2.3.3.j", ["+"], [I], I); op("10.2.3.3.k", ["ABS"], [I], I); op("10.2.3.3.l", TIMES_, [I, I], I)
        op("10.2.3.3.m", OVER_, [I, I], I); op("10.2.3.3.n", MOD_, [I, I], I); op("10.2.3.3.o", ["/"], [I, I], R)
        op("10.2.3.3.p", UP_, [I, "INT"], I)
        if LI is not None:
            op("10.2.3.3.q", ["LENG"], [I], LI + "INT"); op("10.2.3.3.r", ["SHORTEN"], [LI + "INT"], I)
        op("10.2.3.3.s", ["ODD"], [I], "BOOL"); op("10.2.3.3.t", ["SIGN"], [I], "INT"); op("10.2.3.3.u", I_, [I, I], C)
        # 10.2.3.4: reals
        for sec, syms in (("10.2.3.4.a", LT_), ("10.2.3.4.b", LE_), ("10.2.3.4.c", EQ_), ("10.2.3.4.d", NE_), ("10.2.3.4.e", GE_), ("10.2.3.4.f", GT_)):
            op(sec, syms, [R, R], "BOOL")
        op("10.2.3.4.g", ["-"], [R, R], R); op("10.2.3.4.h", ["-"], [R], R); op("10.2.3.4.i", ["+"], [R, R], R)
        op("10.2.3.4.j", ["+"], [R], R); op("10.2.3.4.k", ["ABS"], [R], R); op("10.2.3.4.l", TIMES_, [R, R], R)
        op("10.2.3.4.m", ["/"], [R, R], R)
        if LI is not None:
            op("10.2.3.4.n", ["LENG"], [R], LI + "REAL"); op("10.2.3.4.o", ["SHORTEN"], [LI + "REAL"], R)
        op("10.2.3.4.p", ["ROUND"], [R], I); op("10.2.3.4.q", ["SIGN"], [R], "INT"); op("10.2.3.4.r", ["ENTIER"], [R], I)
        op("10.2.3.4.s", I_, [R, R], C)
        # 10.2.3.5: integers with reals
        for s in ["-", "+"] + TIMES_ + ["/"]:
            op("10.2.3.5.a", [s], [R, I], R); op("10.2.3.5.b", [s], [I, R], R)
        op("10.2.3.5.c", R_ALL, [R, I], "BOOL"); op("10.2.3.5.d", R_ALL, [I, R], "BOOL")
        op("10.2.3.5.e", I_, [R, I], C); op("10.2.3.5.f", I_, [I, R], C); op("10.2.3.5.g", UP_, [R, "INT"], R)
        # 10.2.3.7: complex numbers
        op("10.2.3.7.a", ["RE"], [C], R); op("10.2.3.7.b", ["IM"], [C], R); op("10.2.3.7.c", ["ABS"], [C], R)
        op("10.2.3.7.d", ["ARG"], [C], R); op("10.2.3.7.e", ["CONJ"], [C], C); op("10.2.3.7.f", EQ_, [C, C], "BOOL")
        op("10.2.3.7.g", NE_, [C, C], "BOOL"); op("10.2.3.7.h", ["-"], [C, C], C); op("10.2.3.7.i", ["-"], [C], C)
        op("10.2.3.7.j", ["+"], [C, C], C); op("10.2.3.7.k", ["+"], [C], C); op("10.2.3.7.l", TIMES_, [C, C], C)
        op("10.2.3.7.m", ["/"], [C, C], C)
        if LI is not None:
            op("10.2.3.7.n", ["LENG"], [C], LI + "COMPL"); op("10.2.3.7.o", ["SHORTEN"], [LI + "COMPL"], C)
        for s in ["-", "+"] + TIMES_ + ["/"]:
            op("10.2.3.7.p", [s], [C, I], C); op("10.2.3.7.q", [s], [C, R], C)
            op("10.2.3.7.r", [s], [I, C], C); op("10.2.3.7.s", [s], [R, C], C)
        op("10.2.3.7.t", UP_, [C, "INT"], C)
        op("10.2.3.7.u", E_ALL, [C, I], "BOOL"); op("10.2.3.7.v", E_ALL, [C, R], "BOOL")
        op("10.2.3.7.w", E_ALL, [I, C], "BOOL"); op("10.2.3.7.x", E_ALL, [R, C], "BOOL")
        # 10.2.3.8: bits
        op("10.2.3.8.a", EQ_, [B, B], "BOOL"); op("10.2.3.8.b", NE_, [B, B], "BOOL"); op("10.2.3.8.c", OR_, [B, B], B)
        op("10.2.3.8.d", AND_, [B, B], B); op("10.2.3.8.e", LE_, [B, B], "BOOL"); op("10.2.3.8.f", GE_, [B, B], "BOOL")
        op("10.2.3.8.g", SHL_, [B, "INT"], B); op("10.2.3.8.h", SHR_, [B, "INT"], B); op("10.2.3.8.i", ["ABS"], [B], I)
        op("10.2.3.8.j", ["BIN"], [I], B); op("10.2.3.8.k", ELEM_, ["INT", B], "BOOL")
        A.append(App("10.2.3.8.l", f"{tagpre(L)}bits_pack", ["[] BOOL"], B, ident=True))
        op("10.2.3.8.m", NOT_, [B], B)
        if LI is not None:
            op("10.2.3.8.n", ["LENG"], [B], LI + "BITS"); op("10.2.3.8.o", ["SHORTEN"], [LI + "BITS"], B)
        # 10.2.3.11: with assignations
        for syms, modes in ((MINUSAB_, [I, R, C]), (PLUSAB_, [I, R, C]), (TIMESAB_, [I, R, C]), (OVERAB_, [I]), (MODAB_, [I]), (DIVAB_, [R, C])):
            for m in modes: op("10.2.3.11.a to m", syms, ["REF " + m, m], "REF " + m)
        for syms in (MINUSAB_, PLUSAB_, TIMESAB_, DIVAB_):
            op("10.2.3.11.n", syms, ["REF " + R, I], "REF " + R); op("10.2.3.11.o", syms, ["REF " + C, I], "REF " + C)
            op("10.2.3.11.p", syms, ["REF " + C, R], "REF " + C)
        # 10.2.3.12: constants and functions; 10.2.1: enquiries
        l = tagpre(L)
        A.append(App("10.2.3.12.a", f"{l}pi", [], R, ident=True))
        for f in ["sqrt", "exp", "ln", "cos", "arccos", "sin", "arcsin", "tan", "arctan"]:
            A.append(App("10.2.3.12.b to j", f"{l}{f}", [R], R, ident=True))
        A.append(App("10.2.3.12.k", f"{l}next_random", ["REF " + I], R, ident=True))
        A.append(App("10.2.1.c", f"{l}max_int", [], I, ident=True))
        A.append(App("10.2.1.f", f"{l}max_real", [], R, ident=True)); A.append(App("10.2.1.g", f"{l}small_real", [], R, ident=True))
        A.append(App("10.2.1.j", f"{l}bits_width", [], "INT", ident=True))
        A.append(App("10.3.2.1.b, c, d", f"{l}int_width", [], "INT", ident=True))
        A.append(App("10.3.2.1.b, c, d", f"{l}real_width", [], "INT", ident=True)); A.append(App("10.3.2.1.b, c, d", f"{l}exp_width", [], "INT", ident=True))
    for k, L in enumerate(bytes_sizes):
        Y = L + "BYTES"; LY = (bytes_sizes[k + 1] + "BYTES" if k + 1 < len(bytes_sizes) and not beyond else None)
        op("10.2.3.9.a", R_ALL, [Y, Y], "BOOL"); op("10.2.3.9.b", ELEM_, ["INT", Y], "CHAR")
        A.append(App("10.2.3.9.c", f"{tagpre(L)}bytes_pack", ["STRING"], Y, ident=True))
        A.append(App("10.2.1.m", f"{tagpre(L)}bytes_width", [], "INT", ident=True))
        if LY is not None:
            op("10.2.3.9.d", ["LENG"], [Y], LY); op("10.2.3.9.e", ["SHORTEN"], [LY], Y)
    for name in ["int_lengths", "int_shorths", "real_lengths", "real_shorths", "bits_lengths", "bits_shorths", "bytes_lengths", "bytes_shorths", "max_abs_char"]:
        A.append(App("10.2.1", name, [], "INT", ident=True))
    for name in ["null_character", "flip", "flop", "errorchar", "blank"]:
        A.append(App("10.2.1.q to u", name, [], "CHAR", ident=True))
    A.append(App("10.5.1.a", "last_random", [], "REF INT", ident=True)); A.append(App("10.5.1.b", "random", [], "REAL", ident=True))
    # 10.2.3.6: characters; 10.2.3.10: strings
    op("10.2.3.6.a", R_ALL, ["CHAR", "CHAR"], "BOOL"); op("10.2.3.6.b", ["+"], ["CHAR", "CHAR"], "STRING")
    op("10.2.3.10.a to f", R_ALL, ["STRING", "STRING"], "BOOL"); op("10.2.3.10.g", R_ALL, ["STRING", "CHAR"], "BOOL")
    op("10.2.3.10.h", R_ALL, ["CHAR", "STRING"], "BOOL"); op("10.2.3.10.i", ["+"], ["STRING", "STRING"], "STRING")
    op("10.2.3.10.j", ["+"], ["STRING", "CHAR"], "STRING"); op("10.2.3.10.k", ["+"], ["CHAR", "STRING"], "STRING")
    op("10.2.3.10.l", TIMES_, ["STRING", "INT"], "STRING"); op("10.2.3.10.m", TIMES_, ["INT", "STRING"], "STRING")
    op("10.2.3.10.n", TIMES_, ["CHAR", "INT"], "STRING"); op("10.2.3.10.o", TIMES_, ["INT", "CHAR"], "STRING")
    op("10.2.3.11.q", PLUSAB_, ["REF STRING", "STRING"], "REF STRING"); op("10.2.3.11.r", PLUSTO_, ["STRING", "REF STRING"], "REF STRING")
    op("10.2.3.11.s", PLUSAB_, ["REF STRING", "CHAR"], "REF STRING"); op("10.2.3.11.t", PLUSTO_, ["CHAR", "REF STRING"], "REF STRING")
    op("10.2.3.11.u", TIMESAB_, ["REF STRING", "INT"], "REF STRING")
    # 10.2.4: semaphores
    op("10.2.4.b", ["LEVEL"], ["INT"], "SEMA"); op("10.2.4.c", ["LEVEL"], ["SEMA"], "INT")
    op("10.2.4.d", ["DOWN"], ["SEMA"], None); op("10.2.4.e", ["UP"], ["SEMA"], None)
    return [a for a in A if not (beyond and a.ident)]

# what the Report has and PA/68 lacks, with the reason (a line here that the front end takes is told: take it out then)
KNOWN = {}
for L in SIZES:
    if L: KNOWN[f"{tagpre(L)}next_random (REF {L}INT) {L}REAL"] = \
        "10.2.3.12.k at the other lengths: only the plain generator (10.5.1) is there; the narrow reals need a design (a real below 1 at FP4)"

def letters(n):
    s = ""
    n += 1
    while n: n, r = divmod(n - 1, 26); s = chr(65 + r) + s
    return s

def var(mode): return "v" + re.sub(r"[^a-z0-9]", "", mode.lower().replace("[,]", "rowtwo").replace("[]", "row"))

def program(apps):
    """the text, and for every line that is a check the application and what it checks"""
    values, names = set(), set()
    for a in apps:
        for m in a.ops: (names.add(m[4:]) if m.startswith("REF ") else values.add(m))
    results = sorted({a.yields for a in apps if a.yields})
    lines, what = ["BEGIN", "MODE OPCHECKMARK = STRUCT (CHAR m);", "OPCHECKMARK mk = SKIP;"], {}
    for m in sorted(values): lines.append(f"{m} {var(m)} = SKIP;")
    for m in sorted(names): lines.append(f"REF {m} r{var(m)[1:]} = SKIP;")   # (a name as an identity: a row needs no bounds)
    res = {}
    for k, y in enumerate(results):
        res[y] = "RES" + letters(k)
        lines.append(f"PRIO {res[y]} = 5; OP {res[y]} = (OPCHECKMARK m, {y} y) BOOL: TRUE;")
    low, high = {}, {}
    for a in apps:
        if a.ident or len(a.ops) != 2: continue
        p = PRIO[a.sym]
        if p > 1 and (p, a.yields) not in low:
            low[(p, a.yields)] = "LOW" + letters(len(low)); n = low[(p, a.yields)]
            lines.append(f"PRIO {n} = {p - 1}; OP {n} = (OPCHECKMARK m, {a.yields} y) OPCHECKMARK: m;")
        if p < 9 and (p, a.ops[1]) not in high:
            high[(p, a.ops[1])] = "HIG" + letters(len(high)); n = high[(p, a.ops[1])]
            lines.append(f"PRIO {n} = {p + 1}; OP {n} = (OPCHECKMARK m, n) {a.ops[1]}: SKIP;")
    def operand(m): return "r" + var(m[4:])[1:] if m.startswith("REF ") else var(m)
    for a in apps:
        args = [operand(m) for m in a.ops]
        if a.ident:
            f = a.sym + (f" ({', '.join(args)})" if args else "")
        elif len(args) == 1: f = f"{a.sym} {args[0]}"
        else: f = f"{args[0]} {a.sym} {args[1]}"
        if a.yields: lines.append(f"mk {res[a.yields]} ({f});"); what[len(lines)] = (a, "yield")
        else: lines.append(f"{f};"); what[len(lines)] = (a, "yield")
        if not a.ident and len(args) == 2:
            p = PRIO[a.sym]
            if p > 1: lines.append(f"mk {low[(p, a.yields)]} {f};"); what[len(lines)] = (a, f"priority above {p - 1}")
            if p < 9: lines.append(f"{args[0]} {a.sym} mk {high[(p, a.ops[1])]} mk;"); what[len(lines)] = (a, f"priority below {p + 1}")
    lines += ["SKIP", "END"]
    return "\n".join(lines) + "\n", what

def run(tool, standard, out, quiet=False, flags=(), apps=None, name="operators.a68"):
    """the findings: (application, what, diagnostic) for the lines refused, and the known lines taken"""
    apps = table() if apps is None else apps
    text, what = program(apps)
    path = os.path.join(out, name)
    with open(path, "w") as f: f.write(text)
    p = run_limited([tool] + list(flags) + ["--standard", standard, path], 600)
    if p.returncode not in (0, 1, 3):
        return None, f"the front end did not run as a check: status {p.returncode}\n{p.stderr[-2000:]}"
    refused = {}
    for ln in p.stderr.splitlines():
        m = re.match(r".*" + re.escape(name) + r":(\d+):\d+: error (\S+): (.*)", ln)
        if m: refused.setdefault(int(m.group(1)), []).append(f"{m.group(2)}: {m.group(3)}")
        elif re.match(r".*" + re.escape(name) + r":\d+:\d+: warning", ln): continue
        elif "error" in ln: return None, f"a diagnostic on no checked line: {ln}"
    stray = [n for n in refused if n not in what]
    if stray: return None, f"line {stray[0]} of {path} is no check and was refused: {refused[stray[0]][0]}"
    found, known_ok = [], []
    for n, (a, w) in sorted(what.items()):
        key = a.name()
        if n in refused: found.append((a, w, refused[n][0], KNOWN.get(key)))
        elif key in KNOWN and w == "yield": known_ok.append(key)
    return (found, known_ok, len(apps), len(what)), None

def report(res, err):
    if err: print("operators-check:", err); return 1
    found, known_ok, napps, nlines = res
    bad = [f for f in found if not f[3]]
    for a, w, d, k in found:
        if k: print(f"KNOWN RR {a.sec} {a.name()}: {k}")
    for a, w, d, k in bad: print(f"MISSING RR {a.sec} {a.name()} ({w}): {d}")
    for key in known_ok: print(f"KNOWN {key} is no longer refused: take its line out of KNOWN")
    print(f"operators-check: {napps} applications in {nlines} checks, {len(bad)} refused, {len({f[0].name() for f in found if f[3]})} known, {len(known_ok)} known taken")
    return 1 if bad or known_ok else 0

BEYOND = ["SHORT SHORT SHORT SHORT ", "LONG LONG LONG "]; BYTES_BEYOND = ["SHORT SHORT SHORT ", "LONG LONG LONG "]

def beyond(tool, standard, out):
    """(X168, D103) the program of the sizes beyond the platform's: every check passes with --fold-sizes, and without it
    every declaration of such a size is refused by E-SYN-54 and nothing else is said; the lines that are wrong"""
    apps = table(BEYOND, BYTES_BEYOND, beyond=True); bad = []
    res, err = run(tool, standard, out, flags=["--fold-sizes"], apps=apps, name="beyond.a68")
    if err: bad.append("with --fold-sizes: " + err)
    else: bad += [f"with --fold-sizes RR {a.sec} {a.name()} ({w}): {d}" for a, w, d, k in res[0]]
    path = os.path.join(out, "beyond.a68"); lines = open(path).read().splitlines()
    sized = {n + 1 for n, l in enumerate(lines) if l.endswith(" = SKIP;") and any(l.startswith(L) or l.startswith("REF " + L) for L in BEYOND + BYTES_BEYOND)}
    p = run_limited([tool, "--standard", standard, path], 600)
    told = re.findall(r"beyond\.a68:(\d+):\d+: error (\S+):", p.stderr)
    other = sorted({c for n, c in told if c != "E-SYN-54"})
    untold = sorted(sized - {int(n) for n, c in told if c == "E-SYN-54"})
    if p.returncode != 3 or other or untold or not sized:
        bad.append(f"without --fold-sizes: status {p.returncode}, other codes {other}, {len(untold)} of {len(sized)} declarations of a size beyond not refused")
    print(f"operators-check: sizes beyond: {len(apps)} applications with --fold-sizes, {len(sized)} declarations refused without it: {len(bad)} wrong")
    return bad

DEFECTS = [   # (what, old text of the generated prelude, new text): each must be told.  (The priorities of the other symbols
              # are the front end's own table, src/syntax/skeleton.a68, which the prelude's PRIO cannot change: & has none
              # there, so the prelude's & = 3 is what decides, and is what a copy of the prelude can put wrong)
    ("UP of INT taken out", 'UP = (INT a, INT b) INT: NEST PA68 "int pow",', ''),
    ("& of BITS taken out", '& = (BITS a, b) BITS: NEST PA68 "bits and",', ''),
    ("the priority of & 2", '& = 3,', '& = 2,'),
    ("the priority of & 4", '& = 3,', '& = 4,'),
    ("& of BOOL yielding INT", '& = (BOOL a, b) BOOL: NEST PA68 "bool and"', '& = (BOOL a, b) INT: NEST PA68 "bool and"'),
    ("^ of COMPL with a REAL exponent", '^ = (COMPL a, INT b) COMPL: NEST PA68 "compl pow"', '^ = (COMPL a, REAL b) COMPL: NEST PA68 "compl pow"'),
    ("ABS of BOOL yielding BOOL", 'ABS = (BOOL a) INT: NEST PA68 "bool abs"', 'ABS = (BOOL a) BOOL: NEST PA68 "bool abs"'),
]

def self_test(tool, standard, out):
    text = open(standard).read()
    ok = True
    for what, old, new in DEFECTS:
        if text.count(old) != 1:
            print(f"operators-check --self-test: the defect '{what}' cannot be put in: its text occurs {text.count(old)} times"); ok = False; continue
        d = tempfile.mkdtemp(prefix="opcheck-", dir=out)
        prel = os.path.join(d, "standard.a68")
        with open(prel, "w") as f: f.write(text.replace(old, new))
        res, err = run(tool, prel, d)
        told = err is None and any(not f[3] for f in res[0])
        if err: print(f"operators-check --self-test: {what}: {err}")
        print(f"operators-check --self-test: {what}: {'told' if told else 'NOT TOLD'}")
        ok = ok and told
        if told: shutil.rmtree(d)
    return ok

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    ap.add_argument("--tool", required=True, help="pa68coerce"); ap.add_argument("--standard", required=True)
    ap.add_argument("--out", required=True, help="a directory for the program"); ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.self_test and not self_test(a.tool, a.standard, a.out): return 1
    res, err = run(a.tool, a.standard, a.out)
    rc = report(res, err)
    wrong = beyond(a.tool, a.standard, a.out)
    for w in wrong: print("SIZES " + w)
    return 1 if rc or wrong else 0

if __name__ == "__main__":
    sys.exit(main())
