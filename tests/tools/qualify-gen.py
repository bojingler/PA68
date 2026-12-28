#!/usr/bin/env python3
"""Generated programs for the qualification by position (Foundation 6.2, 6.3, 2.13.4.1; the test list of 10.3): what a
routine text, the identifier of a standard routine and a routine value of the program's own are, where a PURE PROC is
required, and what an operator with a balanced operand is identified as.

What the front end decides is the same for every engine, so no engine is the judge: the tool has a model.  A case is a tree
(units under parentheses, choice clauses, completers, casts, access clauses) in a position; the model works the verdict out
from the four conditions of 6.3 and the rules of 2.6 and 2.13 by enumerating the derivations: which leaves have the mode of
their declaration and which are qualified.  A case that is taken prints which routine its value is, a value that the model
knows as well.

One case a line: the front end's errors are read by their lines.  The cases that are taken are run on the engines given.

Usage: qualify-gen.py --tool PA68EFFECTS [--engines PATH...] [--opt] --seed N --count N [--jobs N] [--show N]"""
import argparse, itertools, math, os, random, re, subprocess, sys, tempfile, concurrent.futures as cf
import limited   # (the watcher on the memory in use of the programs this tool starts)

NUMBER = ("UNION (SHORT SHORT SHORT INT, SHORT SHORT INT, SHORT INT, INT, LONG INT, LONG LONG INT, SHORT SHORT SHORT REAL, SHORT SHORT REAL, "
          "SHORT REAL, REAL, LONG REAL, LONG LONG REAL)")
# ---- modes: ("pure", F) and ("proc", F) with a family F of parameters and result, ("row", M), ("union", {M...}), ("int",) ----
SIGS = {"r": "(REAL) REAL", "i": "(INT) INT", "w": "(Num, INT) STRING", "v": "(INT, INT) STRING", "z": "REAL"}
ARGS = {"r": "(9.0)", "i": "(9)", "w": "(9, 0)", "v": "(9, 0)", "z": ""}
def pure(f): return ("pure", f)
def proc(f): return ("proc", f)
def row(m): return ("row", m)
def union(*ms): return ("union", frozenset(ms))
INT = ("int",)
def spell(m):
    k = m[0]
    if k == "pure": return "PURE PROC " + SIGS[m[1]]
    if k == "proc": return "PROC " + SIGS[m[1]]
    if k == "row": return "[] " + spell(m[1])
    if k == "union": return "UNION (" + ", ".join(sorted(spell(x) for x in m[1])) + ")"
    if k == "ref": return "REF " + spell(m[1])
    return "INT"

# ---- the leaves: kind, family, text, own mode, what a call prints ----
class Leaf:
    def __init__(self, kind, family, text, mode, value, eligible=False, dirty=False):
        self.kind, self.family, self.text, self.mode, self.value, self.eligible, self.dirty = kind, family, text, mode, value, eligible, dirty
    def leaves(self): return [self]
def fmt(x): return f"{x:.3f}".replace("-0.", "-.") if x < 0 else f"{x:.3f}".lstrip("0") if x < 1 else f"{x:.3f}"   # (fixed (x, 0, 3))
STANDARD = {"sqrt": math.sqrt, "exp": math.exp, "ln": math.log, "sin": math.sin, "cos": math.cos, "arctan": math.atan}
class Gen:
    def __init__(self, rng): self.rng = rng; self.marker = 0; self.labels = 0
    def leaf(self, family):
        r = self.rng; self.marker += 1; k = self.marker
        if family == "r":
            what = r.choice(["text"] * 5 + ["dirty"] + ["std"] * 6 + ["own", "own", "pure", "pure", "pure", "purevar", "procvar", "shadow", "slot", "skip"])
            if what == "text": return Leaf("text", "r", f"(REAL x) REAL: x + {k}.0", proc("r"), fmt(9.0 + k))
            if what == "dirty": return Leaf("text", "r", f"(REAL x) REAL: (counter +:= 1; x + {k}.0)", proc("r"), fmt(9.0 + k), dirty=True)
            if what == "std": n = r.choice(sorted(STANDARD)); return Leaf("name", "r", n, proc("r"), fmt(STANDARD[n](9.0)), eligible=True)
            if what == "own": return Leaf("name", "r", "p1", proc("r"), "1009.000")
            if what == "pure": return Leaf("name", "r", "g1", pure("r"), "2009.000")
            if what == "purevar": return Leaf("name", "r", "gv", ("ref", pure("r")), "2009.000")
            if what == "procvar": return Leaf("name", "r", "pv", ("ref", proc("r")), "1009.000")
            if what == "shadow": return Leaf("name", "r", "tan", proc("r"), "3009.000")   # (the program's own tan)
            if what == "slot": return Leaf("name", "r", "gs[2]", pure("r"), "4009.000")
            return Leaf("skip", "r", "SKIP", None, None)
        if family == "i":
            what = r.choice(["text", "text", "own", "pure", "skip"])
            if what == "text": return Leaf("text", "i", f"(INT x) INT: x + {k}", proc("i"), str(9 + k))
            if what == "own": return Leaf("name", "i", "pi", proc("i"), "1009")
            if what == "pure": return Leaf("name", "i", "gi", pure("i"), "2009")
            return Leaf("skip", "i", "SKIP", None, None)
        if family in "wv":
            what = r.choice(["whole", "whole", "wrapper", "own", "pure"])
            sig = "(Num x, INT width) STRING: " if family == "w" else "(INT x, width) STRING: "
            if what == "whole": return Leaf("name", "w", "whole", proc("w"), "9", eligible=True)
            if what == "wrapper": return Leaf("text", family, sig + f'whole (x, width) + "w{k}"', proc(family), f"9w{k}")
            if what == "own": return Leaf("name", family, {"w": "pw", "v": "pvi"}[family], proc(family), "9p")
            return Leaf("name", family, {"w": "gw", "v": "gvi"}[family], pure(family), "9g")
        what = r.choice(["text", "random", "own", "pure"])
        if what == "text": return Leaf("text", "z", f"REAL: {k}.0", proc("z"), fmt(float(k)))
        if what == "random": return Leaf("name", "z", "random", proc("z"), None)
        if what == "own": return Leaf("name", "z", "pz", proc("z"), "1009.000")
        return Leaf("name", "z", "gz", pure("z"), "2009.000")

    def tree(self, family, depth, body, other=0.0):
        """a tree of units of the family; `other`: the chance of a leaf of another one"""
        r = self.rng
        if depth <= 0 or r.random() < 0.3:
            return self.leaf(r.choice("ri") if family in "ri" and r.random() < other else family)
        def sub(): return self.tree(family, depth - 1, body, other)
        what = r.choice(["closed", "closed", "begin", "if", "if", "case", "conformity", "exit", "cast", "access"])
        if what == "access" and body: what = "closed"
        return Node(self, what, [sub() for _ in range({"closed": 1, "begin": 1, "cast": 1, "access": 1}.get(what) or r.choice((2, 2, 3)))], family)

class Node:
    """a clause: its text, its alternatives, and which of them the run takes (`live`)"""
    def __init__(self, g, what, subs, family):
        r = g.rng; self.what, self.subs = what, subs; t = [s.text for s in subs]; n = len(subs); self.mode = None
        two = n if what == "case" else min(n, 2)   # (the clauses that take two parts and no more)
        self.live = r.choice([i for i in range(two) if not undefined(subs[i])] or [0])   # (a SKIP is not what is called)
        if what == "closed": self.text = f"({t[0]})"
        elif what == "begin": self.text = f"BEGIN INT k = one; {t[0]} END"
        elif what == "access": self.text = f"ACCESS PARALLEL ({t[0]})"
        elif what == "cast": self.mode = r.choice((pure(family), pure(family), proc(family))); self.text = f"{spell(self.mode)} ({t[0]})"
        elif what == "if":
            self.subs = subs[:2]
            self.text = (f"({('no', 'yes')[self.live == 0]} | {t[0]} | {t[1]})" if r.random() < 0.6 else f"IF {('no', 'yes')[self.live == 0]} THEN {t[0]} ELSE {t[1]} FI")
        elif what == "case":
            self.text = (f"CASE {('one', 'two', 'seven')[2 if self.live == n - 1 else self.live]} IN {', '.join(t[:-1])} OUT {t[-1]} ESAC" if n == 3
                         else f"CASE {('one', 'two')[self.live]} IN {t[0]}, {t[1]} ESAC")
        elif what == "conformity":
            self.subs = subs[:2]
            self.text = f"CASE {('ui', 'ur')[self.live]} IN (INT i): {t[0]}, (REAL x): {t[1]} ESAC"
        elif what == "exit":
            self.subs = subs[:2]; g.labels += 1; l = f"l{g.labels}"
            self.text = f"BEGIN IF {('no', 'yes')[self.live]} THEN GOTO {l} FI; {t[0]} EXIT {l}: {t[1]} END"
    def leaves(self): return [self] if self.mode else [x for s in self.subs for x in s.leaves()]
def everything(t): return [t] + [x for s in t.subs for x in everything(s)] if isinstance(t, Node) else [t]
def undefined(t): return isinstance(live(t), Leaf) and live(t).kind == "skip"
def live(t): return live(t.subs[t.live]) if isinstance(t, Node) else t

# ---- the model: derivations as sets of qualified leaves ----
STRONG, FIRM, WEAK = 3, 2, 1
def own_way(m, to, s):
    """a coercion from the mode m to the mode `to` in a position of the strength s, no unit being qualified (RR 6, Foundation 2.13.4)"""
    if m == to: return True
    if m[0] == "ref": return own_way(m[1], to, s)                                    # dereferencing (no name of a name here)
    if m[0] == "pure" and to == ("proc", m[1]): return s == STRONG                   # relaxing
    if to[0] == "union" and s >= FIRM:
        if m in to[1]: return True                                                   # uniting: what is united is meek
        return s == STRONG and m[0] == "pure" and ("proc", m[1]) in to[1]            # relaxing, then uniting
    if to[0] == "row" and s == STRONG: return own_way(m, to[1], STRONG)              # rowing: what is rowed is strong
    return False
def required_pure(to):
    """the PURE PROC mode that the position requires of the unit itself, through rowing (RR 6.6.1.a), or None"""
    while to[0] == "row": to = to[1]
    return to if to[0] == "pure" else None
def qualifiable(leaf, to, barred=False):
    want = required_pure(to)
    return (want is not None and not barred and not isinstance(leaf, Node) and leaf.mode == ("proc", want[1])
            and (leaf.kind == "text" or leaf.eligible))
def derivations(t, to, s, barred=False):
    """the derivations of the tree t in the mode `to`: a set of frozensets of the leaves that are qualified"""
    if isinstance(t, Leaf) or t.mode:
        if isinstance(t, Leaf) and t.kind == "skip": return {frozenset()} if s == STRONG else set()
        if own_way(t.mode, to, s): return {frozenset()}
        return {frozenset([t])} if s == STRONG and qualifiable(t, to, barred) else set()
    def product(sets): return {frozenset().union(*c) for c in itertools.product(*sets)}
    strong = [derivations(x, to, STRONG, barred) for x in t.subs]
    if s == STRONG: return product(strong)
    out = set()
    for i, x in enumerate(t.subs):                                                   # (RR 3.2.1.e: one yield has the sort of the position)
        out |= product([derivations(x, to, s, barred) if i == j else strong[j] for j in range(len(t.subs))])
    return out

class Verdict:
    """codes: the errors (empty: taken); extra: errors that may be told beside them; qualified: the leaves that are pure; where: the
    operands by what decides them, for the account"""
    def __init__(self): self.codes = set(); self.extra = set(); self.qualified = frozenset(); self.where = ""

def strong_codes(t, to, v, body, barred=False, direct=True):
    """a tree in a strong position of the mode `to`: every yield stands there by itself"""
    q = set()
    for x in ([t] if not isinstance(t, Node) or t.mode else [None]):
        if x is None:
            for s in t.subs: q |= strong_codes(s, to, v, body, barred, False)
        elif isinstance(x, Leaf) and x.kind == "skip": pass
        elif own_way(x.mode, to, STRONG): pass
        elif qualifiable(x, to, barred and not (direct and isinstance(x, Leaf) and x.kind == "text")): q.add(x)
        elif isinstance(x, Leaf) and x.kind == "text" and required_pure(to) and not (barred and not direct): v.codes.add("E-MODE-110")
        elif required_pure(to) and unqualified(x.mode): v.codes.add("E-MODE-3")   # (a unit that is rowed is told as one of the element's mode)
        else: v.codes.add("E-MODE-110")
    return q
def unqualified(m): return (m[1] if m[0] == "ref" else m)[0] == "proc"

def inside(t, v, body):
    """the casts in a tree are strong positions of their own; a body holds no unqualified routine of the program"""
    q = set()
    for x in everything(t):
        if isinstance(x, Node) and x.mode: q |= strong_codes(x.subs[0], x.mode, v, body)
        if isinstance(x, Leaf) and body:
            if x.kind == "name" and x.text in ("p1", "pi", "pw", "pvi", "pv", "pz", "tan"): v.codes.add("E-CAP-2" if x.text == "pv" else "E-CAP-1")
            if x.text == "random": v.codes.add("E-EFF-4")
    return q

def finish(t, q, v, body):
    v.qualified = frozenset(q)
    for x in everything(t):
        if isinstance(x, Leaf) and x.dirty:
            if body == "text unit" and x in q: v.codes.add("E-PURE-1")   # (a unit of a DPAR that is a pure text is the text's body, no other)
            elif body: v.codes.add("E-EFF-1"); v.extra.add("E-PURE-1")
            elif x in q: v.codes.add("E-PURE-1")

# ---- the positions ----
def shown(expression, family):
    return f"show ({expression})" if family in "rz" else (f"print (({expression}, newline))" if family in "wv" else f"print ((whole ({expression}, 0), newline))")
def case_strong(g):
    r = g.rng; family = r.choice("rrrrrriwvz"); body = False
    to = r.choice([pure(family)] * 9 + [proc(family), row(pure(family)), row(proc(family)), union(pure(family), proc(family)), union(pure(family), INT), union(proc(family), INT)])
    if family == "z" and to[0] not in ("pure", "proc"): to = pure(family)
    if to[0] in ("pure", "row") and required_pure(to) and r.random() < 0.25: body = True
    t = g.tree(family, r.choice((0, 1, 1, 2, 2, 3)), body, 0.05)
    if undefined(t): return None
    m = spell(to); u = t.text; a = ARGS[family]
    def use(x):   # a call of the value x of the mode `to`, printed
        if to[0] == "row": return shown(f"{x}[1] {a}", family)
        if to[0] == "union":
            parts = [f'({spell(p)} f): (print (("{p[0]} ")); {shown("f " + a, family)})' if p != INT else '(INT i): print (("integer", newline))' for p in sorted(to[1], key=str)]
            return f"CASE {x} IN {', '.join(parts)} ESAC"
        return shown(f"{x} {a}", family)
    if body:
        fields = f"STRUCT ({m} a, INT b)"
        s = r.choice([f"{fields} q = DPAR ({u}, one); " + use("(a OF q)"), f"[] {m} q = DPAR FOR i TO 3 DO {u} OD; " + use("q[2]" if to[0] != "row" else "(q[2])"),
                      f"FUT {m} q = ASYNC " + (u if isinstance(t, Node) and t.what != "cast" and len(u) % 2 else f"({u})") + "; " + use("(AWAIT q)")])   # (an enclosed clause needs no brackets of its own: 5.8)
    else:
        s = r.choice([f"{m} f = {u}; " + use("f"), f"{'REF ' + m + ' f = LOC ' + (m if to[0] != 'row' else '[1 : 1] ' + spell(to[1]))} := {u}; " + use("f"),
                      f"PROC ap = ({m} f) VOID: {use('f')}; ap ({u})", f"STRUCT (INT n, {m} f) q = (1, {u}); " + use("(f OF q)"),
                      f"[] {m} fs = ({u}, {u}); " + use("fs[2]" if to[0] != "row" else "(fs[2])"),
                      f"PROC ro = (INT i) {m}: {u}; " + use("ro (1)" if to[0] != "row" else "(ro (1))"),
                      f"{m} f = {m} ({u}); " + use("f"), f"PURE PROC ro = (INT i) {m}: {u}; " + use("ro (1)" if to[0] != "row" else "(ro (1))")])
        if s.startswith("PURE PROC ro"): body = "text"
    if body is True and "= DPAR (" in s and isinstance(t, Leaf): body = "text unit"
    v = Verdict(); q = strong_codes(t, to, v, body); q |= inside(t, v, body)
    if body == "text":   # the unit stands in a pure routine text of the program: what it applies is held to 6.2.1
        for x in everything(t):
            if isinstance(x, Leaf) and x.text in ("gv", "yes", "no", "ui", "ur", "one", "two", "seven"): v.codes.add("E-PURE-1")
            if isinstance(x, Leaf) and x.text == "pv": v.codes.discard("E-CAP-2"); v.codes.add("E-PURE-1")
            if isinstance(x, Leaf) and x.dirty: v.codes.add("E-PURE-1")
            if isinstance(x, Node) and x.what not in ("closed", "cast"): v.codes.add("E-EFF-9" if x.what == "access" else "E-PURE-1")   # (its enquiry applies a variable)
        v.extra |= {"E-PURE-1", "E-EFF-1", "E-CAP-1", "E-EFF-9"}; v.qualified = frozenset(q)
    else: finish(t, q, v, body)
    x = live(t); value = x.value
    if to[0] == "union" and not v.codes:
        lm = t_mode(t); lm = lm[1] if lm[0] == "ref" else lm
        value = f"{(lm if lm in to[1] else ('proc', lm[1]))[0]} {x.value}"
    return s, v, value
def t_mode(t): return (t.mode if t.mode else t_mode(t.subs[t.live])) if isinstance(t, Node) else t.mode

def related(a, b):
    """firmly related: one is firmly coerced to the other (RR 7.1.1; relaxing is no firm coercion)"""
    if a == b: return True
    parts = lambda m: m[1] if m[0] == "union" else {m}
    return bool(parts(a) & parts(b)) if "union" in (a[0], b[0]) else False
def three_steps(ts, ops):
    """the operator of the formula as Foundation 2.13.4.1 finds it: every operand as it stands; else one operand qualified; else both.  ops: (depth, modes, number);
    the number, or the code of the refusal"""
    seen = [(d, ms, k) for d, ms, k in ops if not any(d2 > d and all(related(a, b) for a, b in zip(ms, o)) for d2, o, _ in ops)]   # (a hidden one is a candidate in no step)
    def need(ms):   # which operands are qualified, or None where the operator does not take them
        ways = [derivations(t, m, FIRM) for t, m in zip(ts, ms)]
        return None if not all(ways) else tuple(i for i, w in enumerate(ways) if frozenset() not in w)
    found = [(need(ms), d, k) for d, ms, k in seen if need(ms) is not None]
    for step in range(len(ts) + 1):
        here = [f for f in found if len(f[0]) == step]
        if len({f[0] for f in here}) > 1: return "E-MODE-5"
        if here: nearest = [f for f in here if f[1] == max(x[1] for x in here)]; return nearest[0][2] if len(nearest) == 1 else "E-MODE-114"
    return "E-MODE-127"
def case_operand(g):
    """an operator with a balanced operand: declared in one to three ranges, each with one to three operand modes"""
    r = g.rng; nops = 1 if r.random() < 0.75 else 2
    kinds = [pure("r")] * 8 if r.random() < 0.4 else [pure("r")] * 5 + [proc("r")] * 4 + [row(pure("r")), pure("i"), proc("i"), union(pure("r"), INT), union(proc("r"), INT), union(pure("r"), proc("r"))]
    ops = []; text = ""; number = 0
    pairs = nops == 2 and r.random() < 0.5   # (operators that part two operands: most ask one of them to be qualified)
    couples = [(pure("r"), proc("r")), (proc("r"), pure("r"))] * 3 + [(pure("r"), pure("r")), (union(proc("r"), INT), pure("r")), (pure("r"), union(proc("r"), INT)), (union(pure("r"), INT), proc("r")), (union(pure("r"), INT), union(proc("r"), INT))]
    for depth in range(r.choice((1, 1, 2, 3))):
        text += "BEGIN "
        for _ in range(r.choice((1, 1, 2, 2, 3))):
            ms = list(r.choice(couples)) if pairs else [r.choice(kinds) for _ in range(nops)]
            if any(d == depth and all(related(a, b) for a, b in zip(ms, o)) for d, o, _ in ops): continue
            number += 1; ops.append((depth, ms, number))
            text += "OP WH = (" + ", ".join(f"{spell(m)} f{i}" for i, m in enumerate(ms)) + f') INT: {number}; '
    ranges = ops[-1][0] + 1 if ops else 1
    ts = []
    while len(ts) < nops:
        t = g.tree("r", r.choice((1, 1, 2)), False, 0.08)
        if r.random() < (0.9 if pairs else 0.4): t = Node(g, "if", r.sample([Leaf("name", "r", "g1", pure("r"), "2009.000"), t], 2), "r")   # (one that supplies the mode)
        if isinstance(t, Leaf) and t.kind in ("text", "skip"): t = Node(g, "closed", [t], "r")
        ts.append(t)
    formula = f"WH {ts[0].text}" if nops == 1 else f"{ts[0].text} WH {ts[1].text}"
    text = "PRIO WH = 5; " * (nops == 2) + text + f"print ((whole ({formula}, 0), newline))" + " END" * text.count("BEGIN ")
    v = Verdict(); q = set()
    for t in ts: q |= inside(t, v, False)
    if not ops: return None
    # every complete derivation: an operator that is not hidden (RR 7.2.1.a) and, for each operand, one of its derivations
    every = []
    for d, ms, k in ops:
        if any(d2 > d and all(related(a, b) for a, b in zip(ms, o)) for d2, o, _ in ops): continue
        for choice in itertools.product(*[derivations(t, m, FIRM) for t, m in zip(ts, ms)]): every.append((d, k, frozenset().union(*choice), ms))
    # condition 4: a leaf is qualified only where no complete derivation has it in the mode of its declaration
    admitted = [e for e in every if all(all(l in e2[2] for e2 in every) for l in e[2])]
    if not every: v.codes.add("E-MODE-127"); value = None
    elif not admitted:   # two operators, each of which qualifies what the other does not: neither is admitted, in whatever ranges
        v.codes.add("E-MODE-5"); value = None
    else:
        nearest = max(e[0] for e in admitted); best = [e for e in admitted if e[0] == nearest]
        if len({e[1] for e in best}) > 1: v.codes.add("E-MODE-114"); value = None
        else:
            q |= best[0][2]; value = str(best[0][1])
            v.where = ("qualified" if best[0][2] else "kept") if any(e[2] for e in every) else ""
    if "E-MODE-5" in v.codes: v.where = "tie in one range" if len({e[0] for e in every}) == 1 else "tie in more"
    steps = three_steps(ts, ops); assert str(steps) == (value or [c for c in v.codes if c in ("E-MODE-5", "E-MODE-114", "E-MODE-127")][0]), (text, steps, value, v.codes)   # (the two models are one rule)
    if "E-MODE-127" in v.codes and len(v.codes) > 1: v.extra.add("E-MODE-127")   # (an operand with an error has no mode to say it of)
    for t in ts: finish(t, q, v, False)
    if v.codes - {"E-PURE-1", "E-MODE-127", "E-MODE-114", "E-MODE-5"}: v.extra |= {"E-MODE-127", "E-MODE-114", "E-MODE-5", "E-PURE-1"}
    if v.codes & {"E-MODE-127", "E-MODE-114", "E-MODE-5"}: v.codes.discard("E-PURE-1"); v.extra.add("E-PURE-1")
    return text, v, value
def case_primary(g):
    """the primary of a call: no mode is required, so that every unit keeps the mode of its declaration"""
    t = Node(g, "if", [g.tree("r", 1, False), g.tree("r", 1, False)], "r")
    if undefined(t): return None
    # (not where PROC (REAL) REAL has to come from the variable pv alone: the primary is settled in a weak position, where
    # the Report has a meek one for a call, so that the name of a routine with parameters gives a balance no mode)
    modes = [x.mode for x in t.leaves() if x.mode]
    if ("ref", proc("r")) in modes and proc("r") not in modes and any(m != ("ref", proc("r")) for m in modes): return None
    v = Verdict(); q = inside(t, v, False)
    if v.codes: v.extra |= {"E-MODE-112", "E-MODE-125"}
    # (all of them come to PROC (REAL) REAL where one has it as it stands, else to PURE PROC (REAL) REAL)
    finish(t, q, v, False); return f"show ({t.text} (9.0))", v, live(t).value
def case_row_primary(g):
    """the primary of a slice: a row of pure routines beside units that are rowed"""
    t = Node(g, "if", [Node(g, "closed", [Leaf("name", "r", "gs", row(pure("r")), "2009.000")], "r"), g.tree("r", 1, False)], "r")
    if undefined(t): return None
    v = Verdict(); q = inside(t, v, False); to = row(pure("r"))
    every = derivations(t, to, WEAK)
    if every: q |= min(every, key=len)
    else: v.codes.add("E-MODE-112")
    if v.codes: v.extra |= {"E-MODE-112", "E-MODE-124", "E-MODE-125"}
    finish(t, q, v, False)
    if "E-MODE-112" in v.codes: v.codes.discard("E-PURE-1"); v.extra.add("E-PURE-1")
    return f"show ({t.text}[1] (9.0))", v, live(t).value
def case_source(g):
    """the source of a PURE OP declaration with its plan is a routine text itself (6.3): nothing else is qualified there, and nothing
    else stands there (X280): E-MODE-152 where the coercer has not refused something inside already"""
    t = g.tree("r", g.rng.choice((0, 0, 1, 2)), False); v = Verdict()
    if undefined(t): return None
    q = strong_codes(t, pure("r"), v, False, barred=True); q |= inside(t, v, False); finish(t, q, v, False)
    if not (isinstance(t, Leaf) and t.kind == "text"):
        v.extra.add("E-MODE-152")
        if not any(c.startswith("E-MODE-") for c in v.codes): v.codes.add("E-MODE-152")
    return f"PURE OP (REAL) REAL WH = {t.text}; show (WH 9.0)", v, live(t).value
def case_abbreviated(g):
    """PURE PROC f = a routine text, and nothing else becomes pure there"""
    t = g.leaf("r")
    if t.kind == "skip" or t.mode[0] == "ref": return None
    v = Verdict(); q = {t} if t.kind == "text" else set()
    if t.kind != "text" and t.mode[0] != "pure": v.codes.add("E-MODE-3")
    finish(t, q, v, False); return f"PURE PROC f = {t.text}; show (f (9.0))", v, t.value

def case_list(g):
    """a defining list of routine texts that apply one another, in a range that ends (6.2.3): only where every source is a pure text whose own
    value is ascribed (none in parentheses, none rowed) may a text apply itself or one further on; and what a text applies is frozen"""
    r = g.rng; n = r.choice((1, 2, 2, 2, 3, 3)); dims = r.choice((0, 0, 1, 1, 1, 2)); to = pure("r")
    for _ in range(dims > 0): to = row(to)
    bare = [r.random() < 0.85 for _ in range(n)]; group = dims == 0 and all(bare); sub = ("", "[1]", "[1, 1]")[dims]; name = lambda i: "abc"[i] + "m"
    uses = []; texts = []; v = Verdict()
    for i in range(n):
        j = r.choice([None] + list(range(i)) * 3 + [q for q in range(i, n) if r.random() < (0.8 if group else 0.08)]); c = r.randrange(1, 9)
        what = "" if j is None else r.choice(("call", "call", "bound")) if dims else "call"
        uses.append((j, c, what))
        if j is not None and j >= i and not group: v.codes.add("E-PURE-3")
        other = {"": "0.0", "call": f"{name(j or 0)}{sub} (x - 1.0)", "bound": f"{'2 ' * (dims == 2)}UPB {name(j or 0)}"}[what]
        t = f"(REAL x) REAL: (x < 1.0 | {c}.0 | k + {other})"; texts.append(t if bare[i] else f"({t})")
    def value(i, x, k):
        j, c, what = uses[i]
        return float(c) if x < 1.0 else k + (0.0 if j is None else 1.0 if what == "bound" else value(j, x - 1.0, k))
    m = r.randrange(n); call = f"{name(m)}{sub} (3.0)"; first = r.randrange(n)
    use = r.choice((call, f"(FUT REAL q = ASYNC ({call}); AWAIT q)", f"([] REAL q = DPAR FOR i TO 2 DO {call} OD; q[2])", f"([] PURE PROC (REAL) REAL q = ({name(first)}{sub}, {name(m)}{sub}); q[2] (3.0))",
                    f"(FUT PURE PROC (REAL) REAL q = ASYNC ({name(m)}{sub}); (AWAIT q) (3.0))"))
    declarer = {0: "", 1: "[] ", 2: "[, ] "}[dims] + "PURE PROC (REAL) REAL"
    s = f"PROC run = (REAL k) REAL: BEGIN {declarer} " + ", ".join(f"{name(i)} = {texts[i]}" for i in range(n)) + f"; {use} END; show (run (2.0) + run (3.0))"
    applied = any(j is not None for j, _, _ in uses); v.where = ("list, rowed" if dims else "list, a group" if group else "list") if applied and n > 1 else ""
    return s, v, fmt(value(m, 3.0, 2.0) + value(m, 3.0, 3.0))

HEAD = """BEGIN
  MODE Num = %s;
  BOOL yes := TRUE, no := FALSE; INT one := 1, two := 2, seven := 7, counter := 0;
  UNION (INT, REAL) ui := 1, ur := 1.0;
  PROC show = (REAL x) VOID: print ((fixed (x, 0, 3), newline));
  PROC (REAL) REAL p1 = (REAL x) REAL: x + 1000.0; PURE PROC (REAL) REAL g1 = (REAL x) REAL: x + 2000.0;
  PROC (REAL) REAL pv := p1; PURE PROC (REAL) REAL gv := g1; [] PURE PROC (REAL) REAL gs = (g1, (REAL x) REAL: x + 4000.0);
  PROC tan = (REAL x) REAL: x + 3000.0;
  PROC pi = (INT x) INT: x + 1000; PURE PROC gi = (INT x) INT: x + 2000;
  PROC pw = (Num x, INT w) STRING: whole (x, w) + "p"; PURE PROC gw = (Num x, INT w) STRING: whole (x, w) + "g";
  PROC pvi = (INT x, w) STRING: whole (x, w) + "p"; PURE PROC gvi = (INT x, w) STRING: whole (x, w) + "g";
  PROC pz = REAL: 1009.0; PURE PROC gz = REAL: 2009.0;
""" % NUMBER
KINDS = [case_strong] * 10 + [case_operand] * 7 + [case_primary] * 2 + [case_row_primary] + [case_source] + [case_abbreviated] + [case_list] * 2

# what is rowed is told of its element's mode, also where a row is one of itself: such a text is refused, and the tool ends
ENDLESS = ["MODE Row = [] Row; Row a = q; [] Row b = (yes | q | q); SKIP", "MODE Turn = [] PURE PROC Turn; Turn a = q; Turn b = (yes | (INT x) INT: x | q); SKIP",
           "MODE Ma = [] Mb, Mb = [, ] Ma; Ma a = q; PURE PROC (Ma) Mb b = (Ma x) Mb: q; SKIP"]
def cases(seed, count):
    out = []; g = Gen(random.Random(seed))
    while len(out) < count:
        c = g.rng.choice(KINDS)(g)
        if c is None or (c[2] is None and not c[1].codes): continue   # (random's value is not known)
        out.append(c)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True); ap.add_argument("--flags", default=""); ap.add_argument("--engines", nargs="*", default=[]); ap.add_argument("--opt", action="store_true")
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=1000); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--show", type=int, default=10)
    a = ap.parse_args(); whole = lambda w: os.path.abspath(w) if os.path.exists(w) else w   # (the cases run in a directory of their own)
    flags = [whole(w) for w in a.flags.split()]; a.tool = whole(a.tool)
    a.engines = [whole(e) for e in a.engines]
    every = cases(a.seed, a.count); bad = []; taken = refused = 0; codes_seen = {}
    where = [v.where for _, v, _ in every]; strongly = sum(1 for _, v, _ in every if v.qualified and not v.codes and not v.where)
    with tempfile.TemporaryDirectory(prefix="qualify.") as tmp:
        first_line = HEAD.count("\n") + 1; size = 60
        def part(k):
            batch = every[k:k + size]; path = os.path.join(tmp, f"front{k}.a68")
            open(path, "w").write(HEAD + "".join(f"  BEGIN {s} END;\n" for s, _, _ in batch) + "  SKIP\nEND\n")
            r = limited.run_limited([a.tool, *flags, path], 300, cwd=tmp)
            told = {}
            for l in (r.stderr + r.stdout).splitlines():
                m = re.search(r"front\d+\.a68:(\d+):\d+: error ([EF]-[A-Z]+-\d+)", l)
                if m: told.setdefault(int(m.group(1)) - first_line, set()).add(m.group(2))
            return k, told, r.returncode, r.stderr[-200:]
        good = []
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            for k, told, status, tail in ex.map(part, range(0, len(every), size)):
                if status not in (0, 3): bad.append((k, "", f"the front end ended with status {status}: {tail}"))
                for i, (s, v, value) in enumerate(every[k:k + size]):
                    codes = told.get(i, set())
                    if not v.codes and not codes: taken += 1; good.append((k + i, s, value))
                    elif v.codes and codes and v.codes & codes and codes <= v.codes | v.extra: refused += 1
                    else: bad.append((k + i, s, f"model {sorted(v.codes) or 'taken'}, front end {sorted(codes) or 'taken'}"))
                    for c in v.codes: codes_seen[c] = codes_seen.get(c, 0) + 1
        for k, s in enumerate(ENDLESS):
            path = os.path.join(tmp, f"endless{k}.a68"); open(path, "w").write(f"BEGIN BOOL yes = TRUE; PROC (INT) INT q = (INT n) INT: n; {s} END\n")
            r = limited.run_limited([a.tool, *flags, path], 60, cwd=tmp)
            if r.returncode != 3 or "E-MODE-2:" not in r.stderr: bad.append((-1 - k, s, f"a mode that is a row of itself: status {r.returncode}: {r.stderr[-200:]}"))
        # the cases that are taken, run
        size = 40
        def run(job):
            engine, k = job; batch = good[k:k + size]; d = os.path.join(tmp, f"run{os.path.basename(engine)}{k}"); os.makedirs(d)
            path = os.path.join(d, "p.a68")
            open(path, "w").write(HEAD + "".join(f'  print (("#{n} ")); BEGIN {s} END;\n' for n, s, _ in batch) + "  SKIP\nEND\n")
            r = limited.run_limited([engine, *(["--opt"] if a.opt else []), *flags, path], 600, cwd=d)
            lines = dict((m.group(1), m.group(2)) for m in re.finditer(r"#(\d+) (.*)", r.stdout)); out = []
            for n, s, value in batch:
                if lines.get(str(n)) != value: out.append((n, s, f"{os.path.basename(engine)}: model {value!r}, run {lines.get(str(n))!r}" + (f" (status {r.returncode}: {(r.stderr or r.stdout)[-160:]!r})" if r.returncode else "")))
            return out
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            for out in ex.map(run, [(e, k) for e in a.engines for k in range(0, len(good), size)]): bad.extend(out)
    for n, s, why in bad[:a.show]: print(f"QUALIFY case {n}: {why}\n    {s}")
    told = ", ".join(f"{c} {k}" for c, k in sorted(codes_seen.items()))
    print(f"qualify: seed {a.seed}: {len(every)} cases, {taken} taken (run on {len(a.engines)} engines), {refused} refused ({told}); "
          f"taken with a qualified unit {strongly}, in a balanced operand {where.count('qualified')}, an operand that keeps the modes as they are although "
          f"a qualification would fit too {where.count('kept')}, two operators of which neither is admitted {where.count('tie in one range')} in one range and "
          f"{where.count('tie in more')} in more, defining lists whose texts apply one another {sum(w.startswith('list') for w in where)} "
          f"({where.count('list, a group')} recursive groups, {where.count('list, rowed')} rowed); {len(bad)} disagree")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
