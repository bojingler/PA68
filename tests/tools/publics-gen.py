#!/usr/bin/env python3
"""publics-gen.py: generated programs whose modules hand on values that are or hold routines, compiled whole and apart.

A program is a chain of one to three module packets and a particular program that accesses them.  A module publicizes
values of every kind a routine can be or stand in (a routine by its text, by another name, yielded by a clause that
declares routines of its own, chosen, picked by a call; pure ones and others; in a variable, a row, a structure, a union,
behind a name; a routine that yields routines; operators of one operand and of two; a routine that reads a row; a format
whose replicator calls one; a future) and variables of modes made at random of rows, names, structures, unions, routines and
futures (a row in every position of their declarers), among integers, modes with an operator = of their own, private declarations and
declarations joined by commas (behind a comma the list goes on, or a new declaration of any kind follows), so that the
places of an object, what an interface carries and what it leaves to a hole come in every order.  The program
applies each of them in place, through a routine, through a variable of its own, in a loop, in a routine text and in the
bodies of a parallel loop, assigns to the variables it sees and applies the routines again.  At its end a program may give
a module's variable, or one of its own that is older than every module, a routine that is newer than the variable: F-scope
there, and nowhere else; a routine that applies nothing of a module is kept and called behind the access clauses.  A module
may have a routine that fails, which a later module calls in its prelude or in a routine: the failure names the module and
the line of the text that failed, whatever object its code is in.

The expected output is the model's (this file interprets what it writes; no engine is asked).  The scope of a routine is
that of the newest module whose declarations its text applies; the modules one access clause invokes have one scope (Lindsey
and Boom 3.6.2.c).  Every program runs
  whole     from its sources on the reference interpreter, plain and optimised, and compiled with the optimiser (native);
  apart     every module compiled for linking and the program against the interfaces, natively and through C, without the
            optimiser, with it, and with it on some of the texts only; on the reference interpreter and in the
            interactive engine against the interfaces.

usage: publics-gen.py --build BUILD/stage0 [--seed N] [--count N] [--jobs N] [--engines LIST] [--out DIR] [--model-only]
A program that disagrees is kept in DIR with what every engine said.  The last line counts the programs and the shapes
that matter; the run fails too where a shape has become rare."""
import argparse, os, random, re, shutil, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
from limited import run_limited
threading.stack_size(16 * 1024 * 1024)

RR = "PROC (INT) INT"
RW = "PROC ([] INT) INT"

class Cell:
    """a variable of the model"""
    def __init__(self, v): self.v = v

class Routine:
    """a routine value: what it computes, the modules whose declarations its text applies, the module its text stands in"""
    def __init__(self, f, mods, own): self.f, self.mods, self.own = f, frozenset(mods), own
    def __call__(self, *a): return self.f(*a)

class Decl:
    """what a name stands for: kind, how it is written, its value in the model, the module that declares it (0: the clause or
    the program at hand), whether its mode is that of a pure routine"""
    def __init__(self, kind, name, val, mod, pure=False):
        self.kind, self.name, self.val, self.mod, self.pure, self.calls_variable = kind, name, val, mod, pure, False

class RowModes:
    """variables whose modes are made of rows, names, structures, unions, routines and futures inside one another, so that a
    row stands in every position a declarer has (actual, virtual, formal: RR 4.6.1), with their values and what is read of
    them.  A mode: ("int",), ("row", elements, flexible, m), ("ref", m), ("struct", [(field, m)...]), ("proc", parameter, yield),
    ("union", m), ("fut", m).  A value: an integer, the list of the elements or the fields, else the value of the inner mode"""
    def __init__(self, seed): self.r = random.Random(f"rows of {seed}"); self.n = 0
    def fresh(self, stem): self.n += 1; return f"{stem}{self.n}"
    def mode(self, depth, inside=""):
        r = self.r; k = r.randrange(100)
        if depth == 0 or k < 10 and inside: return ("int",)
        if inside == "fut": return ("row", r.randrange(2, 4), False, self.mode(depth - 1, "fut")) if k < 70 else ("int",)   # (what a future yields holds no name)
        if k < 35: return ("row", r.randrange(2, 4), r.random() < 0.3, self.mode(depth - 1, "row"))
        if k < 60: return ("ref", self.mode(depth - 1, "ref"))
        if k < 72: return ("struct", [(self.fresh("fd"), self.mode(depth - 1, "struct")) for _ in range(2)])
        if k < 86: return ("proc", self.mode(depth - 1, "proc"), self.mode(depth - 1, "proc"))
        if k < 97: return ("union", self.mode(depth - 1, "union")) if inside != "union" else ("int",)
        return ("fut", ("row", 2, False, self.mode(depth - 1, "fut")))
    def bare(self, m):
        """whether a row of the mode stands in a virtual or formal position of a variable's declarer"""
        if m[0] == "row": return self.bare(m[3])
        if m[0] == "struct": return any(self.bare(f) for _, f in m[1])
        return "'row'" in str(m[1:])
    def declarer(self, m, at):
        """how the mode is written in the position at: actual, virtual or formal"""
        k = m[0]
        if k == "int": return "INT"
        if k == "row":
            flex = m[2] and at != "formal"; bounds = "[]" if at != "actual" else "[1 : 0]" if flex else f"[1 : {m[1]}]"
            return ("FLEX " if flex else "") + bounds + " " + self.declarer(m[3], at)
        if k == "ref": return "REF " + self.declarer(m[1], "virtual")
        if k == "struct": return "STRUCT (" + ", ".join(self.declarer(f, at) + " " + q for q, f in m[1]) + ")"
        if k == "proc": return f"PROC ({self.declarer(m[1], 'formal')}) {self.declarer(m[2], 'formal')}"
        if k == "union": return f"UNION ({self.declarer(m[1], 'formal')}, BOOL)"
        return "FUT " + self.declarer(m[1], "formal")
    def value(self, m):
        """(the text of a unit in a strong position of the mode, the value)"""
        k = m[0]
        if k == "int": v = self.r.randrange(100); return str(v), v
        if k in ("row", "struct"):
            parts = [self.value(f) for f in ([m[3]] * m[1] if k == "row" else [f for _, f in m[1]])]
            return "(" + ", ".join(t for t, _ in parts) + ")", [v for _, v in parts]
        if k == "ref": t, v = self.value(m[1]); return f"(HEAP {self.declarer(m[1], 'actual')} := {t})", v
        if k == "proc": t, v = self.value(m[2]); return f"(({self.declarer(m[1], 'formal')} {self.fresh('pa')}) {self.declarer(m[2], 'formal')}: {t})", v
        t, v = self.value(m[1]); inner = f"{self.declarer(m[1], 'formal')} ({t})"
        return (inner if k == "union" else f"ASYNC ({inner})"), v
    def read(self, m, e):
        """(a formula over the primary e of the mode that yields an integer, the integer as a function of the value)"""
        k = m[0]
        if k == "int": return e, lambda v: v
        if k == "row": q = self.r.randrange(m[1]); t, f = self.read(m[3], f"{e}[{q + 1}]"); return t, lambda v: f(v[q])
        if k == "struct": q = self.r.randrange(2); t, f = self.read(m[1][q][1], f"({m[1][q][0]} OF {e})"); return t, lambda v: f(v[q])
        if k == "ref": return self.read(m[1], e)
        if k == "proc": return self.read(m[2], f"{e} ({self.value(m[1])[0]})")
        if k == "union": x = self.fresh("un"); t, f = self.read(m[1], x); return f"({e} | ({self.declarer(m[1], 'formal')} {x}): {t} | -1)", f
        return self.read(m[1], f"(AWAIT {e})")
    def variables(self):
        """two variables joined, publicized or applied by a routine of the module alone: (the lines of the module, the statements of
        a program that sees them, what those print)"""
        m = self.mode(3)
        while not self.bare(m): m = self.mode(3)
        v, w, reader = self.fresh("rv"), self.fresh("rv"), self.fresh("rd"); hidden = self.r.random() < 0.25; (t, a), (u, b) = self.value(m), self.value(m); own, f = self.read(m, v)
        lines = [("" if hidden else "PUB ") + self.r.choice(("", "", "HEAP ", "LOC ")) + self.declarer(m, "actual") + f" {v} := {t}, {w} := {u}", f"PUB PROC {reader} = INT: {own}"]
        body = []; want = []
        def show(text, value): body.append(f"print ((whole ({text}, 0), newline))"); want.append(f"{value}\n")
        def look(e, value): text, g = self.read(m, e); show(text, g(value))
        show(reader, f(a))
        if not hidden:   # (what the program assigns is what the module's own text reads)
            look(v, a); look(w, b); t, c = self.value(m); body.append(f"{v} := {t}"); look(v, c); show(reader, f(c)); body.append(f"{w} := {v}"); look(w, c)
        return lines, body, "".join(want)

def known_to_pure(env): return [d for d in env if d.kind == "int" or d.pure and d.kind not in ("pvar",)]

class Gen:
    def __init__(self, seed):
        self.r = random.Random(seed); self.n = 0; self.shapes = set(); self.module = 0; self.rows = RowModes(seed)
        self.late = False   # the unit at hand is elaborated at every call of a routine: no variable decides what it yields

    def fresh(self, stem):
        self.n += 1; return f"{stem}{self.n}"
    def pick(self, *weighted):
        """one of the thunks, by weight"""
        k = self.r.randrange(sum(w for w, _ in weighted))
        for w, f in weighted:
            if k < w: return f()
            k -= w

    # ---- integers: (text, thunk, the modules applied)
    def ival(self, env):
        r = self.r; opts = [(3, lambda: (lambda c: (str(c), lambda a: c, set()))(r.randrange(10)))]
        ints = [d for d in env if d.kind == "int"]; vs = [d for d in env if d.kind == "ivar"]
        if ints: opts.append((3, lambda: (lambda d: (d.name, lambda a: d.val, {d.mod}))(r.choice(ints))))
        if vs: opts.append((3, lambda: (lambda d: (d.name, lambda a: d.val.v, {d.mod}))(r.choice(vs))))
        return self.pick(*opts)

    def body(self, env, x):
        """the unit of a routine text over its parameter x: (text, function of the parameter's value, the modules applied)"""
        r = self.r; k = r.randrange(1, 4); t, f, ms = self.ival(env)
        of = lambda *kinds: [d for d in env if d.kind in kinds]
        fs, vs, ops, dys, rows = of("proc"), of("pvar"), of("op1"), of("op2"), of("reader")
        opts = [(4, lambda: (f"{x} * {k} + {t}", lambda a: a * k + f(a), ms))]
        def call(d): return (f"{d.name} ({x}) + {t}", lambda a: d.val(a) + f(a), ms | {d.mod})
        if fs: opts.append((3, lambda: call(r.choice(fs))))
        if vs: opts.append((2, lambda: (lambda d: (f"{d.name} ({x} + {k}) + {t}", lambda a: d.val.v(a + k) + f(a), ms | {d.mod}))(r.choice(vs))))
        if ops: opts.append((2, lambda: (lambda d: (f"{d.name} {x} + {t}", lambda a: d.val(a) + f(a), ms | {d.mod}))(r.choice(ops))))
        if dys: opts.append((2, lambda: (lambda d: (f"({x} {d.name} {k}) + {t}", lambda a: d.val(a, k) + f(a), ms | {d.mod}))(r.choice(dys))))
        if rows: opts.append((2, lambda: (lambda d: (f"{d.name} (({x}, {k})) + {t}", lambda a: d.val([a, k]) + f(a), ms | {d.mod}))(r.choice(rows))))
        return self.pick(*opts)

    def text(self, env, long=False, pure=False):
        if pure: env = known_to_pure(env)
        x = self.r.choice("xyz"); t, f, ms = self.body(env, x)
        if long:   # (more than the interface carries: a hole with the fact that it is a routine's text)
            u = self.fresh("s"); lines = " ".join(f"{u} := ({u} * {q} + {x}) MOD 1000003;" for q in range(3, 53))
            def g(a, f=f):
                s = f(a)
                for q in range(3, 53): s = (s * q + a) % 1000003
                return s
            self.shapes.add("long")
            return f"(INT {x}) INT: BEGIN INT {u} := {t}; {lines} {u} END", Routine(g, ms, self.module)
        return f"(INT {x}) INT: {t}", Routine(f, ms, self.module)

    # ---- routine values: (text of a unit in a position that wants PROC (INT) INT, or PURE PROC (INT) INT; the routine)
    def rval(self, env, depth=0, pure=False, direct=True):
        """direct: the unit is the source itself (a pure routine's text may stand there and in no alternative or clause)"""
        r = self.r
        if pure: env = known_to_pure(env)
        of = lambda kind: [d for d in env if d.kind == kind]
        fs, vs, makers, pickers = of("proc"), [] if self.late else of("pvar"), of("maker"), of("picker")
        opts = [(6 if depth < 2 else 1, lambda: self.clause(env, depth, pure))]
        if direct or not pure: opts.append((2, lambda: self.text(env, pure=pure)))
        if fs: opts.append((2, lambda: (lambda d: (d.name, d.val))(r.choice(fs))))
        if vs: opts.append((1, lambda: (lambda d: (d.name, d.val.v))(r.choice(vs))))
        if makers: opts.append((1, lambda: (lambda d, k: (f"{d.name} ({k})", d.val(k)))(r.choice(makers), r.randrange(5))))
        if pickers and depth < 2 and not pure:
            def picked():
                d = r.choice(pickers); t, f = self.operand(env); return f"{d.name} ({t})", d.val(f)
            opts.append((3, picked))
        if depth < 2: opts.append((2, lambda: self.choice(env, depth, pure)))
        return self.pick(*opts)

    def operand(self, env):
        """a routine as an actual parameter: a name or a text"""
        fs = [d for d in env if d.kind == "proc"]
        if fs and self.r.random() < 0.6: d = self.r.choice(fs); return d.name, d.val
        return self.text(env)

    def settled(self, env): return [d for d in env if d.kind != "ivar"] if self.late else env

    def choice(self, env, depth, pure):
        r = self.r; t, c, _ = self.ival(self.settled(env)); k = r.randrange(10); a, fa = self.rval(env, depth + 1, pure, False); b, fb = self.rval(env, depth + 1, pure, False)
        self.shapes.add("choice")
        if r.random() < 0.7:
            v = c(0)
            return f"({t} > {k} | {a} | {b})", (fa if v > k else fb)
        i = r.randrange(1, 3); return f"CASE {i} IN {a}, {b} ESAC", (fa if i == 1 else fb)

    def clause(self, env, depth, pure=False):
        """a closed clause with declarations of its own that yields a routine: what its routines apply is older than the clause"""
        r = self.r; own = []; helpers = []; ints = []; parts = []; mark = "PURE " if pure else ""
        for _ in range(r.randrange(1, 4)):
            k = r.randrange(7)
            if k <= 2: l = self.fresh("l"); t, f = self.text(env, self.n % 5 == 0, pure); parts.append(f"{mark}PROC {l} = {t}"); own.append(Decl("proc", l, f, 0, pure))
            elif k == 3: l = self.fresh("i"); t, f, _ = self.ival(self.settled(env)); parts.append(f"INT {l} = {t}"); ints.append(Decl("int", l, f(0), 0))
            elif k == 4: l = self.fresh("q"); t, f = self.rval(env, 2, pure); parts.append(f"{mark}{RR} {l} = {t}"); own.append(Decl("proc", l, f, 0, pure))
            else:   # (one that applies the clause's own: it cannot be the yield)
                l = self.fresh("w"); t, f = self.text(env + own + helpers + ints, pure=pure); parts.append(f"{mark}PROC {l} = {t}"); d = Decl("proc", l, f, 0, pure); helpers.append(d)
                if r.random() < 0.5 and not self.late: l = self.fresh("i"); parts.append(f"INT {l} = {d.name} (2)"); ints.append(Decl("int", l, d.val(2), 0))
        self.shapes.add("clause"); (own or helpers) and self.shapes.add("local")
        if pure and not own: l = self.fresh("l"); t, f = self.text(env, pure=True); parts.append(f"PURE PROC {l} = {t}"); own.append(Decl("proc", l, f, 0, True))
        # the yield: one of the clause's routines that apply nothing of it, or chosen by a value of the clause
        fs = [d for d in env if d.kind == "proc"]
        if own: d = r.choice(own); t, f = d.name, d.val
        elif fs: d = r.choice(fs); t, f = d.name, d.val
        else: t, f = self.text(env, pure=pure)
        if own and r.random() < 0.3:
            e = r.choice(own); it, iv, _ = self.ival(ints); k = r.randrange(10)
            t, f = f"({it} > {k} | {t} | {e.name})", (f if iv(0) > k else e.val)
        return f"BEGIN {'; '.join(parts)}; {t} END", f

    def reader(self, env, pure):
        """a routine text that reads the row it is given (PROC ([] INT) INT)"""
        r = self.r; t, f, ms = self.ival(known_to_pure(env) if pure else env); k = r.randrange(1, 4); s = self.fresh("s"); q = self.fresh("j")
        if r.random() < 0.5: return f"([] INT a) INT: BEGIN INT {s} := {t}; FOR {q} FROM LWB a TO UPB a DO {s} +:= a[{q}] * {k} OD; {s} END", Routine(lambda a: f(0) + k * sum(a), ms, self.module)
        return f"([] INT a) INT: a[LWB a] * {k} + UPB a + {t}", Routine(lambda a: a[0] * k + len(a) + f(0), ms, self.module)

    # ---- the declarations of a module
    def decls(self, m, env):
        r = self.r; res = []; mine = []
        def add(kind, stem, make, pure=False):
            """make (name) yields (text of the declaration without PUB, value)"""
            nm = self.fresh(stem); text, val = make(nm); pub = r.random() < 0.75
            if pure: text = "PURE " + text; self.shapes.add("pure")
            keep(pub, text, Decl(kind, nm, val, m, pure))
        def keep(pub, text, d):
            words = set(re.findall(r"[A-Za-z]+[0-9]*", text)) - {d.name}
            d.calls_variable = any(z.name in words and (z.kind == "pvar" or z.calls_variable) for z in env + mine)
            mine.append(d); res.append((pub, text, d))
        E = lambda: env + mine
        def proc_text(nm, pure=False): t, f = self.text(E(), r.random() < 0.15, pure); return f"PROC {nm} = {t}", f
        def proc_bare(nm, pure=False):
            t, f = self.rval([d for d in E() if d.kind != "pvar"], 0, pure)   # (a name of a routine needs the declarer)
            if pure: return f"{RR} {nm} = {t}", f
            return f"PROC {nm} = {t}", f
        def proc_decl(nm, pure=False): t, f = self.rval(E(), 0, pure); return f"{RR} {nm} = {t}", f
        def pvar(nm, pure=False): t, f = self.rval(E(), 0, pure); return f"{RR} {nm} := {t}", Cell(f)
        def pvar_bare(nm, pure=False): t, f = self.text(E(), pure=pure); return f"{RR if pure else 'PROC'} {nm} := {t}", Cell(f)
        def prow(nm): a, fa = self.rval(E(), 1); b, fb = self.rval(E(), 1); return f"[] {RR} {nm} = ({a}, {b})", [fa, fb]
        def prowv(nm): a, fa = self.rval(E(), 1); b, fb = self.rval(E(), 1); return f"[1 : 2] {RR} {nm} := ({a}, {b})", [fa, fb]
        def pstruct(nm):
            a, fa = self.rval(E(), 1); c = r.randrange(9); modes = [d.name for d in E() if d.kind == "mode"]
            if modes: q = r.choice(modes); return f"{q} {nm} = ({a}, {c})", (fa, c, "n" + q[1:].lower())
            return f"STRUCT ({RR} f, INT n) {nm} = ({a}, {c})", (fa, c, "n")
        def punion(nm): a, fa = self.rval(E(), 1); return f"UNION (INT, {RR}) {nm} = {a}", fa
        def pheap(nm):   # (a name of the heap is older than every module: what it holds applies none)
            a, fa = self.rval([], 1); return f"REF {RR} {nm} = HEAP {RR} := {a}", Cell(fa)
        def maker(nm, pure=False):
            self.late = True; a, fa = self.rval(E(), 1, pure, False); b, fb = self.rval(E(), 1, pure, False); self.late = False; k = r.randrange(5)
            return f"PROC {nm} = (INT k) {'PURE ' if pure else ''}{RR}: (k > {k} | {a} | {b})", (lambda n: fa if n > k else fb)
        def picker(nm):
            a, fa = self.rval(E(), 1); v = self.fresh("w"); self.shapes.add("picker")
            if r.random() < 0.5: return f"PROC {nm} = ({RR} p) {RR}: BEGIN {RR} {v} := {a}; {v} := p; {v} END", (lambda f: f)
            return f"PROC {nm} = ({RR} p) {RR}: p", (lambda f: f)
        def op1():
            o = "Q" + letters(self.n)
            if r.random() < 0.4: t, f = self.text(E(), pure=pure); return f"OP {o} = {t}", f, o
            if pure: t, f = self.rval(known_to_pure(E()), 0, pure); l = self.fresh("l"); return f"OP (INT) INT {o} = (INT x) INT: BEGIN PURE {RR} {l} = {t}; {l} (x) END", f, o   # (X280: E-MODE-152)
            t, f = self.rval(E(), 0, pure); return f"OP (INT) INT {o} = {t}", f, o
        def op2():
            o = "Q" + letters(self.n); t, f, ms = self.body(known_to_pure(E()) if pure else E(), "x"); k = r.randrange(1, 4); w = r.randrange(3)
            text = f"(INT x, y) INT: {t} - y * {k}"; g = Routine(lambda a, b: f(a) - b * k, ms, m); l = self.fresh("l"); mark = "PURE " if pure else ""
            self.shapes.add("dyadic")
            if w == 0: return f"OP {o} = {text}", g, o
            if w == 1: return f"OP (INT, INT) INT {o} = {text}", g, o
            if pure: return f"OP (INT, INT) INT {o} = (INT x, y) INT: BEGIN PURE PROC {l} = {text}; {l} (x, y) END", g, o
            return f"OP (INT, INT) INT {o} = BEGIN {mark}PROC {l} = {text}; {l} END", g, o
        def reads(nm, pure=False):
            t, f = self.reader(E(), pure); w = r.randrange(3); l = self.fresh("l"); self.shapes.add("reader")
            if w == 0: return f"PROC {nm} = {t}", f
            if w == 1: return f"{RW} {nm} = {t}", f
            return f"{RW} {nm} = BEGIN {'PURE ' if pure else ''}PROC {l} = {t}; {l} END", f
        def ints(nm): t, f = self.rval(E(), 1); k = r.randrange(9); return f"INT {nm} = BEGIN {RR} e = {t}; e ({k}) END", f(k)
        def intc(nm): t, f, _ = self.ival(E()); return f"INT {nm} = {t}", f(0)
        def ivar(nm): t, f, _ = self.ival(E()); return f"INT {nm} := {t}", Cell(f(0))
        def mode():   # a structured mode, its operator = (a mark of a declaration too), and a routine that applies both
            b = "Z" + letters(self.n); pub = r.random() < 0.75; k = r.randrange(6); self.shapes.add("equals")
            n = "n" + b[1:].lower(); keep(pub, f"MODE {b} = STRUCT ({RR} f, INT {n})", Decl("mode", b, None, m))   # (a selector of its own: modes that are equal have related operators)
            keep(pub and r.random() < 0.6, f"OP = = ({b} p, q) BOOL: {n} OF p = {n} OF q", Decl("eq", b, None, m))
            i = "(INT z) INT: z"; add("proc", "f", lambda nm: (f"PROC {nm} = (INT x) INT: ABS ({b} ({i}, x) = {b} ({i}, {k}))", Routine(lambda a: int(a == k), {m}, m)))
        def fut(nm): t, f, _ = self.ival([d for d in E() if d.kind == "int"]); k = r.randrange(9); return f"FUT INT {nm} = ASYNC ({t} + {k})", f(0) + k
        def fmt(nm):
            fs = [d for d in E() if d.kind == "proc"]
            if fs: d = r.choice(fs); return f"FORMAT {nm} = $ n (ABS ({d.name} (1)) MOD 5 + 1) \"*\" l $", lambda: "*" * (abs(d.val(1)) % 5 + 1)
            return f"FORMAT {nm} = $ 3 \"*\" l $", lambda: "***"
        for _ in range(r.randrange(3, 9)):
            k = r.randrange(52); pure = r.random() < 0.35; mark = "PURE " if pure else ""
            if k < 5: add("proc", "f", lambda nm: proc_text(nm, pure), pure)
            elif k < 9: add("proc", "f", lambda nm: proc_bare(nm, pure), pure)
            elif k < 16: add("proc", "f", lambda nm: proc_decl(nm, pure), pure)
            elif k < 18: add("pvar", "v", lambda nm: pvar(nm, pure), pure)
            elif k < 19: add("pvar", "v", lambda nm: pvar_bare(nm, pure), pure)
            elif k < 20: add("prow", "r", prow)
            elif k < 21: add("prow", "r", prowv)
            elif k < 22: add("pstruct", "s", pstruct)
            elif k < 23: add("punion", "u", punion)
            elif k < 24: add("pvar", "h", pheap)
            elif k < 26: add("maker", "g", lambda nm: maker(nm, pure), pure)
            elif k < 29: add("picker", "k", picker)
            elif k < 34:
                self.fresh("o"); two = k >= 32; text, f, o = op2() if two else op1()
                d = Decl("op2" if two else "op1", o, f, m, pure); pub = r.random() < 0.75
                if two: keep(pub, f"PRIO {o} = {r.randrange(1, 10)}", Decl("prio", o, None, m))
                keep(pub, mark + text, d)
            elif k < 37: add("reader", "e", lambda nm: reads(nm, pure), pure)
            elif k < 39: add("int", "i", ints)
            elif k < 42: add("int", "i", intc)
            elif k < 45: add("ivar", "n", ivar)
            elif k < 47: add("fut", "z", fut)
            elif k < 49: add("fmt", "t", fmt)
            else: self.fresh("z"); mode()
        if self.trio and m < 3:   # what two modules have for a text of the third over both, and a variable of each that may keep it
            k = r.randrange(9); v = self.fresh("v"); keep(True, f"{RR} {v} := (INT z) INT: z + {k}", Decl("pvar", v, Cell(Routine(lambda a, k=k: a + k, set(), m)), m))
            if r.random() < 0.5: add("int", "i", intc); k = r.randrange(9); i = self.fresh("i"); keep(True, f"INT {i} = {k}", Decl("int", i, k, m))
            else: add("proc", "f", lambda nm: proc_text(nm)); f = self.fresh("f"); t, g = self.text([d for d in mine if d.kind == "int"]); g.mods |= {m}; q = self.fresh("i"); keep(False, f"INT {q} = 1", Decl("int", q, 1, m)); keep(True, f"PROC {f} = {t} * {q}", Decl("proc", f, g, m))
        if self.trio and m == 3:
            a, b = (r.choice([d for d in env if d.mod == q and d.kind in ("int", "proc")]) for q in (1, 2)); x = "x"; f = self.fresh("f")
            one = lambda d: (f"{d.name} (x)", d.val, set(d.val.mods) | {d.mod}) if d.kind == "proc" else (d.name, lambda z: d.val, {d.mod})
            (ta, fa, ma), (tb, fb, mb) = one(a), one(b); keep(True, f"PROC {f} = (INT x) INT: x * {ta} + {tb}", Decl("proc", f, Routine(lambda z: z * fa(z) + fb(z), ma | mb, m), m))
        if not any(p for p, _, _ in res): res = [(True,) + x[1:] for x in res]
        return res

    # ---- what the program does with a value: statements and the model's lines
    def use(self, d, env):
        r = self.r; k = r.randrange(6)
        def show(text, v): return f"print ((whole ({text}, 0), newline))", f"{v}\n"
        def applied(t, f, pure=False):
            """a routine value t applied in one of several ways"""
            w = r.randrange(9 if pure else 7)
            if w <= 1: return show(f"{t} ({k})", f(k))
            if w == 2: return show(f"apply ({t}, {k})", f(k))
            if w == 3: return show(f"chosen ({t}) ({k})", f(k))
            if w == 4: v = self.fresh("kept"); return f"BEGIN {RR} {v} := {t}; {show(v + f' ({k})', 0)[0]} END", f"{f(k)}\n"
            if w == 5: v = self.fresh("here"); return f"BEGIN PROC {v} = (INT x) INT: x + {t} ({k}); {show(v + ' (2)', 0)[0]} END", f"{2 + f(k)}\n"
            if w == 6: v = self.fresh("j"); return f"FOR {v} TO 2 DO {show(f'chosen ({t}) ({v})', 0)[0]} OD", f"{f(1)}\n{f(2)}\n"
            v = self.fresh("all"); self.shapes.add("body")
            return f"BEGIN [] INT {v} = DPAR FOR i TO 3 DO {t} (i) OD; print ((whole ({v}[1], 0), \" \", whole ({v}[3], 0), newline)) END", f"{f(1)} {f(3)}\n"
        K = d.kind
        if K == "proc": return applied(d.name, d.val, d.pure)
        if K == "pvar": return applied(d.name, d.val.v)
        if K == "prow": q = r.randrange(2); return applied(f"{d.name}[{q + 1}]", d.val[q])
        if K == "pstruct":
            if r.random() < 0.3: return show(f"{d.val[2]} OF {d.name}", d.val[1])
            return applied(f"(f OF {d.name})", d.val[0])
        if K == "punion": return f"CASE {d.name} IN (INT i): print ((\"int\", newline)), ({RR} p): {show(f'p ({k})', 0)[0]} ESAC", f"{d.val(k)}\n"
        if K == "maker": return applied(f"{d.name} ({k})", d.val(k))
        if K == "picker": t, f = self.operand(env); return show(f"{d.name} ({t}) ({k})", f(k))
        if K == "op1": return show(f"{d.name} {k}", d.val(k))
        if K == "op2": return show(f"({k} {d.name} 3)", d.val(k, 3))
        if K == "reader": return show(f"{d.name} (row)", d.val([4, 2, 7]))
        if K == "int": return show(d.name, d.val)
        if K == "ivar":
            if r.random() < 0.6: d.val.v = c = r.randrange(20, 90); self.shapes.add("assigned"); return f"{d.name} := {c}", ""
            return show(d.name, d.val.v)
        if K == "mode": return show(f"n{d.name[1:].lower()} OF {d.name} ((INT z) INT: z, {k})", k)
        if K == "eq": t = f"{d.name} ((INT z) INT: z, "; return show(f"ABS ({t}{k}) = {t}3))", int(k == 3))
        if K == "fut": return show(f"AWAIT {d.name}", d.val)
        if K == "fmt": return f"printf ({d.name})", d.val () + "\n"

    def program(self):
        r = self.r; n = r.choice((1, 2, 2, 2, 3, 3)); self.trio = n == 3 and r.random() < 0.4; mods = []; heads = {}
        for m in range(1, n + 1):
            name = f"Mod{letters(m)}"; head = []; env = []; self.module = m
            for q, (qn, _, vis) in enumerate(mods, 1):   # which of the modules before it the head calls, and what it hands on
                if r.random() < (1 if self.trio and m == 3 else 0.5 if self.trio else 0.85 if q == m - 1 else 0.4): head.append((r.random() < 0.4, qn)); env += [d for d in vis if d not in env]
            heads[m] = [q for q, (qn, _, _) in enumerate(mods, 1) if qn in [h for _, h in head]]
            ds = self.decls(m, env)
            own = [d for p, _, d in ds if p and d.kind != "prio"]
            handed = [d for p, qn in head if p for d in next(v for a, _, v in mods if a == qn)]
            text = f"MODULE {name} =\n" + ("ACCESS " + ", ".join(("PUB " if p else "") + q for p, q in head) + "\n" if head else "") + "DEF\n"
            i = 0
            while i < len(ds):   # (some declarations of one declarer joined)
                p, t, d = ds[i]
                alike = lambda u: re.match(r"(PURE )?((PROC|INT) [a-z]+[0-9]+ (=|:=) |PROC \(INT\) INT [a-z]+[0-9]+ (=|:=) )", u)
                while i + 1 < len(ds) and ds[i + 1][0] == p and r.random() < 0.8:
                    q, w = alike(t), alike(ds[i + 1][1]); h = [re.sub(r"[a-z]+[0-9]+", "", z.group(0)) if z else "" for z in (q, w)]
                    if not q or h[0] != h[1]: break
                    t += ", " + ds[i + 1][1][len(h[0].split(" =")[0].split(" :=")[0].rstrip()) + 1:]; i += 1; self.shapes.add("joined")
                first = lambda u: re.match(r"(PURE )?(PROC \(INT\) INT|[A-Z]+|\[)", u).group(0)
                i += 1; again = i < len(ds) and first(t) == first(ds[i][1]); also = i < len(ds) and r.random() < (0.9 if again else 0.35)   # (a comma followed by a new declaration, with its own words, of the same kind or another)
                if also and not ds[i][0] and re.match("OP = |FORMAT|Z", ds[i][1]) and re.search("^(PUB )?(MODE|PRIO|(PURE )?OP) ", t): also = False   # (behind such a comma the parser reads OP = and a mode indication as the list going on: ROADMAP)
                if also: self.shapes.add("anew")
                if also and again: self.shapes.add("again")
                text += "  " + ("PUB " if p else "") + t + (",\n" if also else ";\n")
            text += "  SKIP\nFED\n"
            mods.append((name, text, own + [d for d in handed if d not in own]))
        self.module = 0; self.shapes.add(f"chain{n}")
        calls = [mods[-1]] + [x for x in mods[:-1] if r.random() < 0.6]
        r.shuffle(calls); env = []
        for _, _, vis in calls: env += [d for d in vis if d not in env]
        # the access clauses: one, or one inside the other; the age of a module is that of the clause that invokes it
        cut = r.randrange(1, len(calls)) if len(calls) > 1 and r.random() < 0.7 else len(calls); clauses = [c for c in (calls[:cut], calls[cut:]) if c]
        if self.trio:   # each invoked alone, the third last, the two in either order
            two = [mods[0], mods[1]]; r.shuffle(two); calls = two + [mods[2]]; clauses = [[c] for c in calls]; env = []
            for _, _, vis in calls: env += [d for d in vis if d not in env]
        number = {q: m for m, (q, _, _) in enumerate(mods, 1)}; age = {0: 9}
        def invoke(m, a):
            for q in heads[m]: invoke(q, a)
            age.setdefault(m, a)
        for a, c in enumerate(clauses, 1):
            for q, _, _ in c: invoke(number[q], a)
        def scope(f): return max((age[m] for m in f.mods), default=0)
        def others(f): return len(f.mods) > 1 and f.own not in f.mods and age[f.own] != scope(f)   # over what two other modules declare, older than its own
        def one_of(zs): few = [z for z in zs if others(z.val)]; return r.choice(few or zs)
        body = []; want = ""; todo = list(env); r.shuffle(todo)
        todo += [d for d in env if d.kind in ("proc", "op1", "op2", "prow", "pvar", "maker", "reader") and r.random() < 0.7]
        for d in todo:
            t, w = self.use(d, env); body.append(t); want += w
            if d.kind == "pvar" and r.random() < (0.8 if self.trio else 0.4):   # (what the program gives it is no newer than its module, and does not call it)
                old = age[d.mod] if d.name[0] == "v" else 0
                fs = [z for z in env if z.kind == "proc" and (z.pure or not d.pure) and not z.calls_variable and scope(z.val) <= old]
                if fs and r.random() < 0.7: z = one_of(fs); t, f = z.name, z.val; others(f) and self.shapes.add("others")
                else: t, f = self.text([])
                self.shapes.add("assigned"); d.val.v = f; body.append(f"{d.name} := {t}"); t, w = self.use(d, env); body.append(t); want += w
        fail = False
        if r.random() < 0.8:   # a variable of a module is given a routine that is newer
            pairs = [(d, z) for d in env if d.kind == "pvar" for z in env if z.kind == "proc" and (z.pure or not d.pure) and scope(z.val) > (age[d.mod] if d.name[0] == "v" else 0)]
            if pairs: few = [p for p in pairs if others(p[1].val)]; d, z = r.choice(few or pairs); others(z.val) and self.shapes.add("others"); body.append(f"{d.name} := {z.name}"); body.append("print ((\"not reached\", newline))"); fail = True; self.shapes.add("newer")
        if fail: fail = ("F-scope", "prog", 0)
        behind = ""; routines = [z for z in env if z.kind == "proc"]
        if not fail and routines and r.random() < 0.7:   # a variable of the program, older than every module, is given one of their routines
            z = r.choice(routines); t = z.name if r.random() < 0.7 else f"chosen ({z.name})"; body.append(f"outer := {t}"); self.shapes.add("outer")
            if z.val.mods: body.append("print ((\"not reached\", newline))"); fail = ("F-scope", "prog", 0)
            else: behind = ";\n      print ((whole (outer (3), 0), newline))"; want += f"{z.val(3)}\n"
        self.shapes.add(f"clauses{len(clauses)}")
        # a routine of one module that fails, called by a later one: in its prelude, or in a routine that the program calls last
        k = r.random(); users = [m for m in heads if heads[m]]
        if users and (k < 0.1 or not fail and behind == "" and k < 0.7):
            called = [number[q] for q, _, _ in calls]; users = [m for m in users if (m in age if k < 0.1 else m in called)]
        else: users = []
        if users:
            j = r.choice(users); i = r.choice(heads[j]); trip = self.fresh("trip"); way = self.fresh("way"); self.shapes.add("tripped")
            code, unit = r.choice((("F-division-by-zero", "12 OVER (z - 3)"), ("F-bounds", "BEGIN [] INT t = (4, 2); t[z] END"), ("F-bounds", "ABS \"ab\"[z]")))
            def put(m, line):
                q, t, vis = mods[m - 1]; t = t[:-len("  SKIP\nFED\n")]; mods[m - 1] = (q, t + "  " + line + ";\n  SKIP\nFED\n", vis); return t.count("\n") + 1 + line.count("\n")
            before = r.choice(("", "", f"PUB REAL {trip}r = 0.5,\n  ", f"PUB INT {trip}i := 5,\n  ", f"PROC (INT) INT {trip}p = BEGIN PROC l = (INT z) INT: z; l END, "))   # (joined with a value that the interface leaves to the object)
            at = put(i, before + f"PUB PROC {trip} = (INT z) INT: {unit}")
            if k < 0.1: put(j, f"INT {way} = {trip} (3)"); want = ""
            else:   # (longer than the interface carries, more often than not: the text that failed is in the object of the module between)
                long = "BEGIN INT s := z; " + "s := (s * 3 + z) MOD 1009; " * 50 + f"{trip} (z) + s END"
                put(j, f"PUB PROC {way} = (INT z) INT: " + (long if r.random() < 0.7 else f"{trip} (z) + 1")); body.append(f"print ((whole ({way} (3), 0), newline))")
            fail = (code, mods[i - 1][0].lower(), at)
        # the variables of RowModes: in modules that the program calls, applied before everything else (a source of their own: what a seed drew before stays)
        for m in sorted(number[q] for q, _, _ in calls):
            if self.rows.r.random() < 0.5:
                lines, first, printed = self.rows.variables(); q, t, vis = mods[m - 1]; end = "  SKIP\nFED\n"
                mods[m - 1] = (q, t[:-len(end)] + "".join(f"  {l};\n" for l in lines) + end, vis); body = first + body; want = printed + want if k >= 0.1 or not users else ""; self.shapes.add("rows")
        main = (f"BEGIN PROC apply = ({RR} p, INT k) INT: p (k);\n      PROC chosen = ({RR} p) {RR}: BEGIN {RR} c := p; c END;\n      [1 : 3] INT row := (4, 2, 7); {RR} outer := (INT z) INT: z;\n"
                + "".join(f"      ACCESS {', '.join(q for q, _, _ in c)}\n" for c in clauses) + "      BEGIN\n        " + ";\n        ".join(body) + "\n      END" + behind + "\nEND\n")
        return [(q.lower(), t) for q, t, _ in mods], main, want, fail

def letters(n):
    s = ""
    while n > 0: n, d = divmod(n - 1, 26); s = chr(65 + d) + s
    return s

ENGINES = "e1,e1opt,e3opt,sep-e1,sep-e4,sep-e3,sep-e3opt,sep-e3mix,sep-e2,sep-e2opt,sep-e2mix"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=30)
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=60); ap.add_argument("--out", default="")
    ap.add_argument("--engines", default=ENGINES); ap.add_argument("--model-only", action="store_true")
    ap.add_argument("--standard", default="")
    a = ap.parse_args(); build = os.path.abspath(a.build); engines = a.engines.split(","); std = ["--standard", os.path.abspath(a.standard)] if a.standard else []
    kept = os.path.abspath(a.out) if a.out else ""
    scratch = tempfile.mkdtemp(prefix="publics.", dir=os.environ.get("TMPDIR"))
    counts = {}; progs = []
    for k in range(a.count):
        g = Gen(a.seed * 100003 + k); mods, prog, want, fail = g.program(); progs.append((k, mods, prog, want, fail))
        for s in g.shapes: counts[s] = counts.get(s, 0) + 1

    def step(cmd, d):
        for turn in (1, 2):
            p = run_limited([os.path.join(build, cmd[0])] + std + cmd[1:] if cmd[0].startswith("pa68") else cmd, a.timeout, mem_gib=16, cwd=d, env=dict(os.environ, TMPDIR=d))
            if p.returncode == 0 or not limited.tool_crashed(p.stderr, p.returncode): break
            limited.flake(f"publics-gen s{a.seed}, {' '.join(cmd)}", p.stderr)   # (the tool on itself, not the program: once more)
        return p.returncode, p.stdout, p.stderr
    def fill(d, mods, prog):
        os.makedirs(d); open(os.path.join(d, "prog.a68"), "w").write(prog)
        for q, t in mods: open(os.path.join(d, q + ".a68"), "w").write(t)
    def engine(e, k, mods, prog, top):
        d = os.path.join(top, e); fill(d, mods, prog)
        if e in ("e1", "e1opt"): return step(["pa68run"] + (["--opt"] if e == "e1opt" else []) + ["prog.a68"], d)
        if e == "e3opt": return step(["pa68nrun", "--opt", "prog.a68"], d)
        tool = "pa68cc" if e.startswith("sep-e2") else "pa68nc"
        opt = [e.endswith("opt") or (e.endswith("mix") and (k >> q) % 2 == (0 if q == 0 else 1)) for q in range(len(mods) + 1)]
        if e.endswith("mix") and len(set(opt)) == 1: opt[0] = not opt[0]
        for (q, _), o in zip(mods, opt):
            r = step([tool] + (["--opt"] if o else []) + ["-c", q + ".a68", "-o", q + ".o"], d)
            if r[0] != 0 or r[2] != "": return ("module " + q, r[1], r[2])   # (a warning at a module's compilation too: these programs deserve none)
        for q, _ in mods: os.remove(os.path.join(d, q + ".a68"))   # (nothing but the interfaces and the objects)
        if e in ("sep-e1", "sep-e4"): return step(["pa68run" if e == "sep-e1" else "pa68jrun", "prog.a68"], d)
        r = step([tool] + (["--opt"] if opt[-1] else []) + ["prog.a68", "-o", "prog"], d)
        if r[0] != 0: return ("program", r[1], r[2])
        s = step([os.path.join(d, "prog")], d); return (s[0], s[1], r[2] + s[2])
    def right(r, want, fail):
        if fail:   # (one failure, of the kind and at the place where it is)
            said = re.findall(r"(?m)^(?:\S*/)?(\S+)\.a68:(\d+):\d+: error (\S+): ", r[2]); code, name, line = fail
            return r[0] == 1 and r[1] == want and r[2].count("error") == 1 and len(said) == 1 and said[0][0] == name and said[0][2] == code and line in (0, int(said[0][1]))
        return r[0] == 0 and r[1] == want and r[2] == ""
    def one(item):
        k, mods, prog, want, fail = item; top = os.path.join(scratch, f"s{a.seed}p{k}"); os.makedirs(top); res = []
        for e in engines: res.append((e, engine(e, k, mods, prog, top)))
        bad = [(e, r) for e, r in res if not right(r, want, fail)]
        if bad and kept:
            d = os.path.join(kept, f"s{a.seed}p{k}"); shutil.rmtree(d, ignore_errors=True); fill(d, mods, prog)
            open(os.path.join(d, "want"), "w").write(want + (f"{fail[0]} in {fail[1]}.a68, line {fail[2]}\n" if fail else "")); open(os.path.join(d, "order"), "w").write("\n".join(q for q, _ in mods) + "\n")
            open(os.path.join(d, "said"), "w").write("".join(f"== {e}: status {r[0]}\n{r[1]}{r[2]}\n" for e, r in bad))
        shutil.rmtree(top, ignore_errors=True)
        return k, fail, bad
    fails = 0
    try:
        if a.model_only: work = []
        else: ex = ThreadPoolExecutor(a.jobs); work = ex.map(one, progs)
        for k, fail, bad in work:
            if bad:
                fails += 1; e, r = bad[0]
                first = (r[2] or r[1]).strip().split("\n")[0].replace(scratch, "")[:200]
                print(f"PUBLICS FAIL s{a.seed}p{k}: {', '.join(e for e, _ in bad)}: status {r[0]}{f' ({fail[0]} in {fail[1]}.a68 expected)' if fail else ''}: {first}", flush=True)
    finally: shutil.rmtree(scratch, ignore_errors=True)
    # (a run is one draw of many: two standard deviations below the part that is meant are chance)
    need = {"anew": 0.7, "again": 0.4, "equals": 0.2, "others": 0.08, "local": 0.7, "picker": 0.2, "joined": 0.1, "assigned": 0.2, "chain3": 0.15, "long": 0.1, "pure": 0.5, "dyadic": 0.05, "reader": 0.1, "rows": 0.4, "body": 0.05, "newer": 0.05, "outer": 0.3, "tripped": 0.15, "clauses2": 0.1}
    said = ", ".join(f"{s} {counts.get(s, 0)}" for s in ("chain1", "chain2", "chain3", "clauses2", "clause", "local", "choice", "picker", "joined", "anew", "again", "equals", "others", "assigned", "long", "pure", "dyadic", "reader", "rows", "body", "newer", "outer", "tripped"))
    if a.count >= 30:
        for s, part in need.items():   # (what the defects this tool is for need)
            if counts.get(s, 0) < max(1, part * a.count - 2 * (part * a.count) ** 0.5): print(f"PUBLICS FAIL the shape {s} has become rare: {counts.get(s, 0)} of {a.count} programs"); fails += 1
    print(f"publics-gen: seed {a.seed}, {a.count} programs, {len(engines) if not a.model_only else 0} engines, {fails} failed ({said})")
    sys.exit(1 if fails else 0)
main()
