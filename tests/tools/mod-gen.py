#!/usr/bin/env python3
"""Generated programs with modules: every engine against a model.

A program declares modules in its ranges (in the program, in routines, loops, the preludes of other modules, the
enclosed clauses of access clauses), with heads that call modules of the same range, of the ranges around and of
packets, and accesses them wherever it likes: in routines that call themselves, in loops, in the texts of modules, in
the constituents of parallel clauses, textually before the declaration.  Modules have variables, constants, strings,
routines, preludes that print and postludes; texts jump out of access clauses, to `fin` and to `stop`.  (V12) Two
programs in five also declare modules in the enquiry clauses of conditional, brief and case clauses and in the WHILE
parts of loops, whose parts (the DO part) access them and whose FROM part accesses a module of the indication that the
WHILE part hides; and call routines of the packets whose texts access the packet itself.  These shapes are made with a
second random stream in place of a statement or an expression the first stream made, with names and numbers of their
own: a program without them keeps the text it had before them.  (X258) Every third access clause of a program is the
clause of a cast, INT where it yields a value and VOID where it yields none; nothing is drawn for it, and the model
needs nothing: the cast's value is the clause's.

Every program is a tree, and what it prints is worked out here, by an interpreter of that tree that follows Companion
M (spec/modules.md), never by an engine:
  - a module call names the module declared in the nearest range around it (a declaration is seen in the whole of its
    range), else a packet's module; a module of a range hides the packet's of that indication inside its range;
  - an access clause invokes, in textual order and heads first, what is not invoked in its nest; every invocation has
    storage of its own and is elaborated in the environ of the declaration (the ranges around are shared); the
    postludes are elaborated in inverse order when the enclosed clause has yielded, not after a jump; `fin` elaborates
    what is pending, innermost first; a module's text finds itself and the modules invoked for it invoked;
  - (X153; D80 as the owner extended it) a module of a range is made where its definition is elaborated: an access
    clause that invokes it before that, in the activation of its range, fails (F-undefined-value, naming the module)
    and ends the program; (X167) so does one that invokes it through the head of a module it invokes (LB 3.6.2.b
    applies the call in the head there).  The calls are tested before anything is invoked, in the order of LB's
    search (a call of the clause, then the calls of the head of its module); a module invoked in the nest is no
    application (3.6.2.d) and is not tested.  The engines may warn (W-before) where they see such an access: their
    warnings are not judged.
So the reference interpreter is judged like the compiled engines.  The programs have no input and no unbounded loop.

Usage: mod-gen.py --build STAGE0 [--kind ranges|publicized] [--seed N] [--count N] [--engines e2,e3,e3opt,e4] [--jobs N]
                  [--out DIR] [--opts a,b] [--model-only]
--model-only makes the programs and runs their model and asks no engine: the generator and the model checked on a
seed's programs in seconds (a candidate whose model recursed deeper than the interpreter goes once ended the tool).
(X269c) Every seed has its programs: candidates are drawn until one is worth a run, and the last line says how many
programs needed more of them than the tool once drew (seed 3591 of the kind publicized has such a one).
Program k of a seed is made with the options of its place in a round of three: none; `parjump` (parallel clauses stand
in the program's own flow only, and their constituents may jump out of the clause, to `fin` or `stop`, and call every
routine); `genpk,parjump` (one to three packet modules of the program's own, with modules in their preludes).  --opts
gives every program the same options instead (also: nopar, nojump, nopacket, nohide, nohead, nonest, nostr, noenq, noself).
A disagreement leaves its program, its packet modules and what the model expects in DIR (a temporary directory unless
given, removed when nothing disagreed).

(M3) --sep: the programs of the kind ranges (no packet of their own: their packets access the others inside
their texts, which a module compiled separately cannot), each inside an access clause of the three packet modules,
which are compiled for linking once an engine (pa68cc -c, pa68nc -c; --opt for e2opt, e3opt) into a directory of their
own; a program is compiled against their interfaces in a directory that holds it alone, linked, run and judged by the
model; the reference interpreter runs it with the sources the interfaces hold (-I).  A program that an engine refuses
with E-MOD-14 (an access clause that would invoke a packet elsewhere) counts as not separable: the run fails where
more than a tenth are.
--kind publicized runs the programs of the second generator, tests/tools/modpub.py, in the same way: modules that
publicize modules to four levels, with hiding among them, modes that come through revelations and chains of
revelations (its heading says what a program holds and what its model follows; its options are nopk, noearly, nohide,
nohead).  The packets of such a program are found by their names; every second program is given them with --prelude.
Where a program has a publicized module of a unique indication that is called through a revelation, the program
with that PUB taken out is given to the reference interpreter as well, which must refuse it (E-MOD-2 for a module
of that declaration); and (X118) where a program declares a module in a block of its own text, outside every module,
the program with PUB before that declaration, which the reference interpreter must refuse with E-MOD-7 (nothing is
publicized there).  (V12) And of the programs of both kinds the texts that ranges_mutants and modpub.mutants make,
each of which the reference interpreter must refuse with its code: a cycle of heads (E-MOD-8), a mode indication, an
operator or a priority that hides a module (E-MOD-19), two modules of one revelation that publicize one word (E-MOD-3),
an identifier the enclosed clause of an access clause does not see (E-ID-2, the review of M2d-1), an operator whose
priority is not publicized (E-SYN-30)."""
import argparse, os, random, re, shutil, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited
import limited
import modpub   # (the second generator: --kind publicized)

threading.stack_size(64 << 20)   # (a finite stack limit gives every thread the whole of it otherwise; the generator and the model recurse)
sys.setrecursionlimit(20000)
ENGINES = {"e2": ("pa68crun", []), "e3": ("pa68nrun", []), "e2opt": ("pa68crun", ["--opt"]), "e3opt": ("pa68nrun", ["--opt"]), "e4": ("pa68jrun", [])}

LOCAL_NAMES = ["Alpha", "Beta", "Gamma", "Delta", "Omega", "Sigma"]

def letters(x):
    """a number in small letters"""
    t = ""
    while True:
        t = chr(ord("a") + x % 26) + t; x //= 26
        if x == 0: return t

class Mod:
    def __init__(self, **kw): self.__dict__.update(kw)

def packet_modules():
    """the three packet modules, as trees of the same kind as the generated ones"""
    pka = Mod(id="Pka", name="Pka", packet=True, wild=False, head=[], post=[("print", "-Pka", ("var", "pan"))],
              items=[("mint", True, "pan", ("const", 0)),
                     ("mproc", True, "pabump", "pak", ("inc", ("var", "pan"), ("bin", "+", ("var", "pak"), ("const", 1))), True),
                     ("mstmt", ("print", "+Pka", ("const", 0)))],
              pvars=["pan"], pconsts=[], pprocs=[("pabump", True)], pstrs=[])
    # (V12) a routine of the packet whose text accesses the packet itself (Companion M 3.5, the last sentence: no cycle for
    #  the finder, and the invocation is shared); not among pprocs, so the main draws do not see it: calls of pabump are
    #  turned into calls of it by the second stream
    pka.items.append(("mproc", True, "paself", "pas", self_access("Pka", ("mvar", "Pka", "pan"), "pas"), True)); pka.selfprocs = ["paself"]
    pkb = Mod(id="Pkb", name="Pkb", packet=True, wild=False, head=[(False, "Pka")], post=[("print", "-Pkb", ("var", "pbt"))],
              items=[("mint", True, "pbt", ("const", 100)),
                     ("mproc", True, "pbadd", "pbk", ("inc", ("var", "pbt"), ("mcall", "Pka", "pabump", ("var", "pbk"))), True),
                     ("mstmt", ("print", "+Pkb", ("mvar", "Pka", "pan")))],
              pvars=["pbt"], pconsts=[], pprocs=[("pbadd", True)], pstrs=[])
    pkc = Mod(id="Pkc", name="Pkc", packet=True, wild=False, head=[(True, "Pka")], post=[("print", "-Pkc", ("mvar", "Pka", "pan"))],
              items=[("mproc", True, "pctwice", "pck", ("bin", "+", ("mcall", "Pka", "pabump", ("var", "pck")), ("mcall", "Pka", "pabump", ("var", "pck"))), True),
                     ("mstmt", ("print", "+Pkc", ("const", 0)))],
              pvars=[], pconsts=[], pprocs=[("pctwice", True)], pstrs=[])
    return {"Pka": pka, "Pkb": pkb, "Pkc": pkc}

def self_access(m, value, k):
    """(V12) the body of a routine of module m that accesses m itself: ACCESS m BEGIN (value + k) END"""
    b = dict(bid=-1, ints=[], strs=[], procs=[], mods=[], stmts=[], labels={}, y=("bin", "+", value, ("var", k)))
    return ("access", [m], [m], ("closed", b), dict(mvis=[], own=[]))

class End(Exception): pass
class Budget(Exception): pass
class Undefined(Exception):   # (X153) an access clause that names a module of a range whose definition is not elaborated yet
    def __init__(self, m): self.m = m
class Jump(Exception):
    def __init__(self, act, label): self.act = act; self.label = label

class Ctx:
    def __init__(self, **kw): self.__dict__.update(kw)
    def but(self, **kw): d = dict(self.__dict__); d.update(kw); return Ctx(**d)

# ---------------------------------------------------------------- the generator
class Gen:
    def __init__(self, seed, opts=()):
        self.r = random.Random(seed); self.k = 0; self.shapes = {}; self.blocks = 0; self.size = 0; self.opts = set(opts)
        # (V12) the second stream: what the shapes of V12 decide and make.  A statement or an expression that the main stream
        #  has made may be replaced by one of a new shape made with this stream and with names, numbers and modules of its own
        #  (aside); so a program in which nothing was replaced keeps its text, and the main stream's draws never move
        self.r2 = random.Random(seed * 7919 + 17); self.aside_at = [100000, 100000, 1000]; self.replaced = 0
        self.v12 = self.r2.random() < 0.4   # (two programs in five have such shapes: the others keep their text)
        self.accesses = 0   # (X258: the access clauses made so far, of which every third stands in a cast)
        self.decl = dict(packet_modules()) if "nopacket" not in self.opts else {}
        self.nmods = 0; self.genpk = []
        if "genpk" in self.opts: self.gen_packets(seed)
    def gen_packets(self, seed):
        """packet modules of this program's own (genpk): written like the modules of ranges, with modules in their preludes;
        their indications are made of the seed, so that one directory holds those of a whole batch"""
        tag = ""; x = seed
        while True:
            tag = chr(ord("a") + x % 26) + tag; x //= 26
            if x == 0: break
        c = Ctx(vars=[], ro=[], consts=[], strs=[], procs=[], selfp=None, mods={n: n for n in self.decl}, mvis=frozenset(), nest=frozenset(), own=frozenset(), labels=[], in_par=False, clean_only=True,
                in_routine=False, in_loop=False, in_module=None, invoking={}, mdepth=0, self_depth=0, before_decl={}, late_ok=frozenset(), mrd=0, post_nested=frozenset())
        for i in range(self.pick([(2, 1), (3, 2), (2, 3)])):
            name = "Pq" + tag + "abc"[i]
            m = Mod(id=name, name=name, packet=True, wild=self.r.random() < 0.15, head=[], items=[], post=[], pvars=[], pconsts=[], pprocs=[], pstrs=[], where="a packet")
            cands = sorted(c.mods.values(), key=str)
            if not m.wild: cands = [x for x in cands if not self.decl[x].wild]
            for _ in range(self.pick([(4, 0), (4, 1), (2, 2)])):
                if not cands: break
                h = self.r.choice(cands); cands.remove(h); pub = self.r.random() < 0.45; m.head.append((pub, h))
                self.note("generated packet module: its head calls a packet module" + (" with PUB" if pub else ""))
            self.decl[name] = m; self.genpk.append(m)
            self.module_text(m, c.but(mods=dict(c.mods), clean_only=not m.wild))
            # (V12) a routine whose text accesses the packet itself, made of what is drawn (no draw): calls of the packet's
            #  routines may become calls of it (the second stream)
            mine = (m.pvars + m.pconsts)[:1]
            m.items.append(("mproc", True, name.lower() + "self", "pqs", self_access(name, ("mvar", name, mine[0]) if mine else ("const", 1), "pqs"), True))
            m.selfprocs = [name.lower() + "self"]
            c.mods[name] = name
            self.note("generated packet module" + (" with a module in its prelude" if any(it[0] == "mmod" for it in m.items) else ""))
    def name(self, p): self.k += 1; return f"{p}{self.k}"
    def aside(self, make):
        """(V12) make () with the second stream and with names, clause numbers and module numbers of its own: what it makes
        moves no draw of the main stream and no name or number of what the main stream makes after it (inside, it is make ())"""
        if self.r is self.r2: return make()
        self.replaced += 1
        saved = (self.r, self.k, self.blocks, self.nmods, self.size)
        self.r = self.r2; self.k, self.blocks, self.nmods = self.aside_at
        try: return make()
        finally:
            self.aside_at = [self.k, self.blocks, self.nmods]
            self.r, self.k, self.blocks, self.nmods, self.size = saved
    def note(self, s): self.shapes[s] = self.shapes.get(s, 0) + 1
    def pick(self, pairs):
        tot = sum(w for w, _ in pairs); x = self.r.uniform(0, tot)
        for w, v in pairs:
            x -= w
            if x <= 0: return v
        return pairs[-1][1]
    # ---- what modules are
    def closure(self, m, acc=None):
        acc = set() if acc is None else acc
        for _, h in self.decl[m].head:
            if h not in acc: acc.add(h); self.closure(h, acc)
        return acc
    def reveals(self, m, acc=None):
        acc = set() if acc is None else acc
        acc.add(m)
        for pub, h in self.decl[m].head:
            if pub and h not in acc: self.reveals(h, acc)
        return acc
    def newly(self, mods, nest):
        nest = set(nest); out = []
        def inv(m):
            if m in nest: return
            for _, h in self.decl[m].head: inv(h)
            nest.add(m); out.append(m)
        for m in mods: inv(m)
        return out, nest

    # ---- expressions (all INT)
    def leaf(self, c):
        opts = [(3, ("const", self.r.randint(0, 4)))]
        for v in c.vars + c.ro + c.consts: opts.append((2, ("var", v)))
        for m in sorted(c.mvis, key=str):
            d = self.decl[m]
            for v in d.pvars + d.pconsts: opts.append((2, ("mvar", m, v)))
        return self.pick(opts)
    def target(self, c):
        opts = [(2, ("var", v)) for v in c.vars]
        for m in sorted(c.mvis, key=str):
            for v in self.decl[m].pvars: opts.append((2, ("mvar", m, v)))
        return self.pick(opts) if opts else None
    def starget(self, c):
        opts = [(2, ("var", v)) for v in c.strs]
        for m in sorted(c.mvis, key=str):
            for v in self.decl[m].pstrs: opts.append((2, ("mvar", m, v)))
        return self.pick(opts) if opts else None
    def callables(self, c):
        out = [("call", p[0]) for p in c.procs if p[1] or not c.clean_only]
        for m in sorted(c.mvis, key=str):
            for (p, clean) in self.decl[m].pprocs:
                if clean or not c.clean_only: out.append(("mcall", m, p))
        return out
    def expr(self, c, d, place="operand"):
        self.size += 1
        if d <= 0 or self.size > 220: return self.leaf(c)
        opts = [(4, "leaf"), (3, "bin"), (4, "access"), (1, "cond"), (1, "case"), (1, "block")]
        calls = self.callables(c)
        if calls: opts.append((4, "call"))
        if c.selfp and (c.selfp[2] or not c.clean_only) and not c.in_par: opts.append((2, "rec"))
        if self.target(c): opts.append((2, "inc"))
        k = self.pick(opts)
        if k == "leaf": return self.leaf(c)
        if k == "bin": return ("bin", self.r.choice("+-"), self.expr(c, d - 1), self.expr(c, d - 1))
        if k == "access": return self.access(c, d, place, True)
        if k == "cond":
            e = ("cond", self.cmp(c, d - 1), self.expr(c, d - 1, "alternative"), self.expr(c, d - 1, "alternative"))
            return self.aside(lambda: self.enquiry_value(c, d, "brief")) if self.enquiry_ok(c, d) else e
        if k == "case":
            e = ("case", self.expr(c, d - 1), [self.expr(c, d - 1, "alternative") for _ in range(2)], self.expr(c, d - 1, "alternative"))
            return self.aside(lambda: self.enquiry_value(c, d, "case")) if self.enquiry_ok(c, d) else e
        if k == "block": return ("enc", ("closed", self.block(c, d - 1, True, "closed clause as an operand")))
        if k == "call":
            x = self.r.choice(calls)
            if x[0] == "call": return ("call", x[1], self.expr(c, d - 1, "parameter"))
            self.note("call of a routine of a module" + (" of a range" if not self.decl[x[1]].packet else " of a packet"))
            arg = self.expr(c, d - 1, "parameter")
            mine = getattr(self.decl[x[1]], "selfprocs", [])
            if mine and self.v12 and "noself" not in self.opts and self.r2.random() < 0.35:   # (V12) a routine of the packet that accesses the packet itself
                self.note("call of a routine of a packet whose text accesses the packet itself"); self.replaced += 1; return ("mcall", x[1], mine[0], arg)
            return ("mcall", x[1], x[2], arg)
        if k == "rec":
            if c.in_module is not None: self.note("the text of a module calls the routine around its declaration (recursion)")
            return ("rec", c.selfp[0], c.selfp[1], self.expr(c, d - 1, "alternative"))
        if k == "inc":
            t = self.target(c)
            return ("inc", t, self.expr(c, d - 1))
    def cmp(self, c, d): return ("cmp", self.r.choice(["<", ">", "=", "/="]), self.expr(c, d), self.expr(c, d))

    def access(self, c, d, place, value, only=None):
        names = sorted(c.mods)
        if only is not None: names = [n for n in names if c.mods[n] in only]   # (V12: an access clause that names one of these modules)
        if c.clean_only: names = [n for n in names if not self.decl[c.mods[n]].wild]
        # a module whose head needs a module the text of which is being elaborated would read what is not declared yet
        names = [n for n in names if c.mods[n] in c.own or not (self.closure(c.mods[n]) & (c.own - c.late_ok))]
        if not names: return self.leaf(c) if value else ("skip",)
        # local modules are what this is about: prefer them
        w = [(6 if not self.decl[c.mods[n]].packet else 1, n) for n in names]
        chosen = []
        for _ in range(self.pick([(5, 1), (3, 2), (1, 3)])):
            n = self.pick(w)
            if n not in chosen: chosen.append(n)
        if self.r.random() < 0.05: chosen = chosen + [chosen[0]]
        mods = [c.mods[n] for n in chosen]
        new, nest = self.newly(mods, c.nest)
        if c.in_par and new:
            keep = [(n, m) for n, m in zip(chosen, mods) if not self.newly([m], c.nest)[0]]
            if not keep: return self.leaf(c) if value else ("skip",)
            chosen = [n for n, _ in keep]; mods = [m for _, m in keep]; new, nest = [], set(c.nest)
        mvis = set(c.mvis)
        for m in mods:
            for q in self.reveals(m):
                if q not in c.own: mvis.add(q)
        where = ("in a constituent of a parallel clause" if c.in_par else "in the text of a module of a range" if c.in_module is not None and not self.decl[c.in_module].packet else
                 "in a routine" if c.in_routine else "in a loop" if c.in_loop else "in the program")
        self.note(f"access {where}: " + ("invokes %d" % min(len(new), 4) if new else "invokes nothing"))
        for m in new:
            self.note("invoked by a clause: a module " + ("of a packet" if self.decl[m].packet else "of a range"))
        for n, m in zip(chosen, mods):
            dm = self.decl[m]
            if not dm.packet and c.before_decl.get(m, False): self.note("access clause textually before the declaration of its module")
            if not dm.packet and dm.name in ("Pka", "Pkb", "Pkc"): self.note("access of a module of a range that hides a packet module")
        if any(m in c.post_nested for m in mods): self.note("a postlude accesses a module of its prelude")
        if any(self.closure(m) & c.own for m in mods if m not in c.own): self.note("the text of a module accesses a module whose head calls it (its own invocation is shared)")
        if any(not self.decl[m].packet for m in new) and c.self_depth > 0: self.note("module of a range invoked inside a routine that calls itself")
        if any(getattr(self.decl[m], "pub", False) and self.decl[m].outer not in c.own for m in mods): self.note("access of a publicized module outside the text of the module that declares it")
        c2 = c.but(mods=self.with_publicized(c.mods, mods, c.own), mvis=frozenset(mvis), nest=frozenset(nest), invoking={b: v + (1 if new else 0) for b, v in c.invoking.items()})
        form = self.pick([(6, "closed"), (2, "cond"), (1, "case"), (2, "access"), (1 if not value else 0, "loop")])
        if form == "closed": enc = ("closed", self.block(c2, d - 1, value, "enclosed clause of an access clause"))
        elif form == "cond": enc = ("condb", self.cmp(c2, d - 1), self.block(c2, d - 1, value, "branch"), self.block(c2, d - 1, value, "branch"))
        elif form == "case": enc = ("caseb", self.expr(c2, d - 1), [self.block(c2, d - 1, value, "branch") for _ in range(2)], self.block(c2, d - 1, value, "branch"))
        elif form == "access":
            inner = self.access(c2, d - 1, "enclosed clause of an access clause", value)
            enc = ("accessenc", inner) if inner[0] == "access" else ("closed", self.block(c2, d - 1, value, "enclosed clause of an access clause"))
        else: enc = ("loopb", self.name("ix"), self.expr(c2.but(in_loop=True), 1), self.block(c2.but(in_loop=True), d - 1, False, "loop body"))
        # (the fifth field: what is seen inside, by this generator's rules)
        #  (cast: X258, the declarer of the cast around it; the clause that another access clause encloses has none)
        self.accesses += 1; cast = "" if self.accesses % 3 or place == "enclosed clause of an access clause" else "INT " if value else "VOID "
        if cast: self.note("access clause in a cast to " + cast.strip())
        return ("access", mods, chosen, enc, dict(mvis=sorted(mvis, key=str), own=sorted(c.own, key=str), cast=cast))

    def with_publicized(self, scope, mods, own):
        """the modules in scope where these modules are accessed: with those that they, and what they pass on with PUB,
        publicize (as far as their texts are made; the text of a module that is being made is passed by)"""
        scope = dict(scope)
        for m in mods:
            for q in sorted(self.reveals(m), key=str):
                if q in own: continue
                for it in self.decl[q].items:
                    if it[0] == "mmod" and getattr(it[1], "pub", False): scope[it[1].name] = it[1].id
        return scope

    # ---- statements
    def stmt(self, c, d):
        self.size += 1
        opts = [(4, "print"), (1, "skip")]
        if self.target(c): opts.append((3, "assign"))
        if "nostr" not in self.opts and self.starget(c): opts += [(2, "sapp"), (2, "sprint")]
        if d > 0 and self.size < 220:
            opts += [(4, "access"), (2, "if"), (2, "for"), (1, "block"), (2, "expr")]
            if not c.in_par and not c.clean_only and "nopar" not in self.opts and not ("parjump" in self.opts and (c.in_routine or c.in_module is not None)):
                opts.append((3 if "parjump" in self.opts else 1, "par"))
        if not c.clean_only and "nojump" not in self.opts:
            if c.labels: opts.append((3, "goto"))
            opts += [(0.3, "fin"), (0.15, "stop")]
        k = self.pick(opts)
        if k == "print": return ("print", self.name("T"), self.expr(c, d - 1, "print"))
        if k == "skip": return ("skip",)
        if k == "assign": return (self.r.choice(["assign", "addto"]), self.target(c), self.expr(c, d - 1, "source"))
        if k == "sapp": return ("sapp", self.starget(c), self.expr(c, d - 1, "source"))
        if k == "sprint": return ("sprint", self.name("S"), self.starget(c))
        if k == "access":
            x = self.access(c, d, "statement", self.r.random() < 0.5)
            return x if x[0] == "skip" else ("expr", x)
        if k == "if":
            s = ("if", self.cmp(c, d - 1), self.block(c, d - 1, False, "branch"), self.block(c, d - 1, False, "branch") if self.r.random() < 0.5 else None)
            return self.aside(lambda: self.enquiry_if(c, d)) if self.enquiry_ok(c, d) else s
        if k == "for":
            ix = self.name("ix")
            s = ("for", ix, self.expr(c.but(in_loop=True), d - 1), self.block(c.but(ro=c.ro + [ix], in_loop=True), d - 1, False, "loop body"))
            return self.aside(lambda: self.while_loop(c, d)) if self.enquiry_ok(c, d) else s
        if k == "block": return ("blockstmt", self.block(c, d - 1, False, "closed clause"))
        if k == "expr": return ("expr", self.expr(c, d, "statement"))
        if k == "par":
            c2 = c.but(in_par=True, clean_only=True, labels=[])
            if "parjump" in self.opts: c2 = c.but(in_par=True); self.note("parallel clause whose constituents may jump out, end the program, and call any routine")
            self.note("parallel clause")
            return ("par", [self.stmt(c2, d - 1) for _ in range(self.r.randint(2, 3))])
        if k == "goto":
            lab = self.r.choice(c.labels)
            self.note("jump" + (", out of the text of a module" if c.in_module is not None else "") + (", out of %d access clause(s) that invoke" % min(c.invoking.get(lab[1], 0), 3) if c.invoking.get(lab[1], 0) else ""))
            return ("goto", lab[0], lab[1], lab[2])
        if k == "fin": self.note("jump to fin"); return ("fin",)
        if k == "stop": self.note("jump to stop"); return ("stop",)

    # ---- (V12) modules declared in enquiry clauses and WHILE parts (RR 3.4.1, 3.5.1: the parts of a choice clause lie in the
    #      range of its enquiry clause, the DO part of a loop in that of its WHILE part; the FROM part lies outside).  Each is
    #      made aside (the second stream) in place of what the main stream made, and its parts name a module of the enquiry
    def enquiry_ok(self, c, d):
        """whether a choice clause or a loop that the main stream made may become one of these, and the second stream's draw"""
        if not self.v12 or "noenq" in self.opts or c.in_par or d <= 0 or self.size >= 180: return False
        return self.r2.random() < (0.1 if self.r is self.r2 else 0.25)
    def hiders(self, c, names=None):
        """an indication of a module of the ranges around (or of these) that a module of the enquiry is to hide, or none"""
        pool = sorted(n for n in (c.mods if names is None else names) if n in LOCAL_NAMES or n in ("Pka", "Pkb", "Pkc"))
        return [self.r.choice(pool)] if pool and self.r.random() < 0.7 else []
    def forced(self, c, mods, d, value):
        """an access clause that names a module of mods: one of those the enquiry clause or the WHILE part declares"""
        x = self.access(c, max(d, 1), "a part that lies in the range of an enquiry", value, only={q.id for q in mods})
        if x[0] == "access": self.note("access clause in a part of the module of its enquiry clause or WHILE part")
        return x
    def enquiry_if(self, c, d):
        def parts(cf, mods):
            tail = lambda ct: ("print", self.name("T"), self.forced(ct, mods, d - 1, True))
            return {"then": self.block(cf, d - 1, False, "branch", tail=tail), "else": self.block(cf, d - 1, False, "branch")}
        b = self.block(c, d, False, "enquiry clause", enq=dict(kind="if", parts=parts, prefer=self.hiders(c)))
        self.note("enquiry clause of a conditional clause" + (" that declares modules" if b["mods"] else ""))
        return ("ifq", b)
    def enquiry_value(self, c, d, kind):
        def parts(cf, mods):
            first = self.forced(cf, mods, d - 1, True)
            if kind == "brief": return {"then": first, "else": self.expr(cf, d - 1, "alternative")}
            return {"in": [first, self.expr(cf, d - 1, "alternative")], "out": self.expr(cf, d - 1, "alternative")}
        b = self.block(c, d, kind == "case", "enquiry clause", enq=dict(kind=kind, parts=parts, prefer=self.hiders(c)))
        self.note(("enquiry clause of a brief conditional clause" if kind == "brief" else "enquiry clause of a case clause") + (" that declares modules" if b["mods"] else ""))
        return ("condq" if kind == "brief" else "caseq", b)
    def while_loop(self, c, d):
        ix = self.name("ix"); cl = c.but(in_loop=True)
        fr = self.access(cl, 1, "FROM part of a loop", True)
        names = fr[2] if fr[0] == "access" else []
        def parts(cf, mods):
            tail = lambda ct: ("print", self.name("T"), self.forced(ct, mods, d - 1, True))
            return {"do": self.block(cf.but(in_loop=True), d - 1, False, "loop body", tail=tail)}
        b = self.block(cl.but(ro=c.ro + [ix]), d, False, "WHILE part", enq=dict(kind="while", parts=parts, prefer=self.hiders(c, names)))
        self.note("WHILE part" + (" that declares modules" if b["mods"] else ""))
        if names and any(q.name in names for q in b["mods"]): self.note("FROM part that accesses a module of an indication that the WHILE part declares too")
        return ("whileq", ix, fr, self.r.randint(1, 3), b)

    # ---- modules
    def module_sigs(self, c, count, where, prefer=()):
        """the modules a range declares: indications, heads (no cycles: a head calls what is before it in a hidden order,
        or what the ranges around declare), the names of what they declare.  Returns the modules in dependence order."""
        mods = []; scope = dict(c.mods); taken = set()
        for _ in range(count):
            pool = [n for n in LOCAL_NAMES if n not in taken]
            if "nohide" not in self.opts and "nopacket" not in self.opts: pool += [n for n in ("Pka", "Pkb", "Pkc") if n not in taken] if self.r.random() < 0.25 else []
            if "nohide" in self.opts: pool = [n for n in pool if n not in c.mods]
            if not pool: break
            want = [x for x in prefer if x not in taken]   # (V12: indications that hide those of a range around, for the shapes of the second stream)
            n = want[0] if want else self.r.choice(pool); taken.add(n)
            self.nmods += 1
            m = Mod(id=self.nmods, name=n, packet=False, wild=(not c.clean_only and not c.in_par and "nojump" not in self.opts and self.r.random() < 0.2), head=[], items=[], post=[], pvars=[], pconsts=[], pprocs=[], pstrs=[], where=where)
            mods.append(m); self.decl[m.id] = m
        # the names of this range hide the outer ones for every head of the range
        for m in mods: scope[m.name] = m.id
        order = list(mods); self.r.shuffle(order)
        for i, m in enumerate(order):
            if "nohead" in self.opts: break
            cands = [x for x in sorted(set(scope.values()), key=str) if x != m.id and not (isinstance(x, int) and x in [q.id for q in order[i:]])]
            if not m.wild: cands = [x for x in cands if not self.decl[x].wild]
            for _ in range(self.pick([(5, 0), (4, 1), (2, 2)])):
                if not cands: break
                h = self.pick([(1 if self.decl[x].packet else 4, x) for x in cands]); cands.remove(h)
                pub = self.r.random() < 0.45
                if pub and self.reveals(h) & c.own:   # (h itself, or a module that h passes on with PUB, is a module whose text this stands in)
                    self.note("the head of a module inside a module calls the module around it with PUB")
                m.head.append((pub, h))
                dh = self.decl[h]
                self.note("head: calls a module " + ("of a packet" if dh.packet else "of the same range" if h in [q.id for q in mods] else "of a range around") + (" with PUB" if pub else ""))
        for m in mods:
            if self.v12 and "noself" not in self.opts and self.r2.random() < 0.15:   # (V12, the second stream)
                self.r2.random()   # (X280) a head that called the module itself stood here: refused now (E-MOD-8), a text of ranges_mutants; the draws stay
            if c.mods.get(m.name) is not None:
                self.note("module of a range hides " + ("a packet module" if self.decl[c.mods[m.name]].packet else "a module of a range around") + " of its indication")
            self.note("module declared " + where + (" (wild: its prelude may jump)" if m.wild else ""))
            if c.self_depth > 0: self.note("module declared in a routine that calls itself")
        return order, scope

    def module_text(self, m, c):
        """c: the context of the declaring range (with every module of that range in scope)"""
        own = c.own | {m.id}
        mvis = set(c.mvis)
        for _, h in m.head:
            for q in self.reveals(h):
                if q not in own: mvis.add(q)
        nest = set(c.nest) | {m.id} | self.closure(m.id)
        cm = c.but(mods=self.with_publicized(c.mods, [h for _, h in m.head], own), mvis=frozenset(mvis), nest=frozenset(nest), own=frozenset(own), in_module=m.id, in_loop=False, in_par=False, clean_only=not m.wild,
                   labels=list(c.labels) if m.wild else [], invoking={b: v + 1 for b, v in c.invoking.items()}, mdepth=c.mdepth + 1, mrd=0)
        d = 3 if c.mdepth == 0 else 2
        # nested modules: seen in the whole prelude, used from an item on
        nitems = self.pick([(2, 2), (4, 3), (3, 4), (1, 5)])
        nested = []; nscope = dict(cm.mods)
        if c.mdepth < 2 and "nonest" not in self.opts and self.r.random() < (0.35 if c.mdepth == 0 else 0.15):
            nested, nscope = self.module_sigs(cm, self.pick([(4, 1), (1, 2)]), "in the prelude of a module")
            for q in nested:
                # every second one is publicized (PUB MODULE), under an indication of its own in the whole program
                q.outer = m.id; q.pub = q.id % 2 == 1
                if q.pub: q.name = "Pubm" + letters(q.id); self.note("module that a module publicizes")
            av = self.r.randint(0, nitems - 1)
            for q in nested: q.avail = av; q.at = self.r.randint(q.avail, nitems)
        vars_ = list(cm.vars); consts_ = list(cm.consts); procs = list(cm.procs); strs_ = list(cm.strs)
        hidden = {q.name for q in nested}
        def ctx(i, **kw):
            scope = {n: x for n, x in cm.mods.items() if n not in hidden}
            for q in nested:
                if q.avail <= i: scope[q.name] = q.id
            base = dict(vars=list(vars_), consts=list(consts_), procs=list(procs), strs=list(strs_), mods=scope, before_decl={q.id: q.at > i for q in nested}); base.update(kw)
            return cm.but(**base)
        items = []
        items.append(("mstmt", ("print", f"+{m.name}{m.id}", self.expr(ctx(-1), 1))))
        for i in range(nitems):
            for q in nested:
                if q.avail == i: self.module_text(q, ctx(i))
            for q in nested:
                if q.at == i: items.append(("mmod", q))
            kind = self.pick([(3, "mint"), (2, "mident"), (4, "mproc"), (3, "mstmt"), (0 if "nostr" in self.opts else 2, "mstr")])
            pub = self.r.random() < 0.7
            if kind == "mstr":
                v = self.name("ms"); items.append(("mstr", pub, v, self.expr(ctx(i), d - 1))); strs_.append(v)
                if pub: m.pstrs.append(v)
            elif kind == "mint":
                v = self.name("mv"); items.append(("mint", pub, v, self.expr(ctx(i), d - 1))); vars_.append(v)
                if pub: m.pvars.append(v)
            elif kind == "mident":
                v = self.name("mc"); items.append(("mident", pub, v, self.expr(ctx(i), d - 1))); consts_.append(v)
                if pub: m.pconsts.append(v)
            elif kind == "mproc":
                p = self.name("mp"); kp = self.name("kp"); clean = cm.clean_only or self.r.random() < 0.5
                cp = ctx(i, ro=cm.ro + [kp], in_routine=True, in_loop=False, clean_only=clean, labels=list(c.labels) if not clean else [], selfp=(p, kp, clean), self_depth=cm.self_depth + 1,
                         procs=procs + [(p, clean)], mrd=1)
                form = self.pick([(3, "access"), (3, "block"), (3, "expr")])
                if form == "access": body = self.access(cp, d, "body of a routine", True)
                elif form == "block": body = ("enc", ("closed", self.block(cp, d - 1, True, "body of a routine of a module")))
                else: body = self.expr(cp, d - 1)
                items.append(("mproc", pub, p, kp, body, clean)); procs.append((p, clean))
                if pub: m.pprocs.append((p, clean))
            else:
                items.append(("mstmt", self.stmt(ctx(i), d - 1)))
        for q in nested:
            if q.at == nitems: items.append(("mmod", q))
        if self.r.random() < 0.5:
            # a routine that the prelude does not call: it may access the modules whose heads call this one
            p = self.name("mp"); kp = self.name("kp"); clean = cm.clean_only or self.r.random() < 0.5
            cp = ctx(nitems, ro=cm.ro + [kp], in_routine=True, in_loop=False, clean_only=clean, labels=list(c.labels) if not clean else [], selfp=(p, kp, clean), self_depth=cm.self_depth + 1,
                     procs=procs + [(p, clean)], late_ok=cm.late_ok | {m.id}, mrd=1)
            body = self.access(cp, d, "body of a routine", True) if self.r.random() < 0.6 else ("enc", ("closed", self.block(cp, d - 1, True, "body of a routine of a module")))
            items.append(("mproc", True, p, kp, body, clean)); m.pprocs.append((p, clean))
        m.items = items
        if self.r.random() < 0.75:
            cpost = ctx(nitems, clean_only=True, labels=[], late_ok=cm.late_ok | {m.id})
            if nested: cpost = cpost.but(post_nested=cm.post_nested | {q.id for q in nested})
            m.post = [("print", f"-{m.name}{m.id}", self.expr(cpost, 1))]
            if self.r.random() < 0.4: m.post.append(self.stmt(cpost, d - 1)); self.note("postlude with a second unit")
            if m.wild and self.r.random() < 0.15: m.post.append(("fin",)); self.note("postlude that jumps to fin")
        if nested: self.note("module with a module in its prelude")

    def block(self, c, d, value, where, enq=None, tail=None):
        """a serial clause: INT declarations, routines, module declarations among the statements, statements, the yield.
        (V12) enq: the serial clause is the enquiry clause of a choice clause or the WHILE part of a loop, a dict with "kind"
        (if, brief, case, while), "parts" (a routine of the final context and the modules declared here that makes the parts,
        which lie in this range: RR 3.4.1, 3.5.1) and "prefer" (indications the modules take first, to hide those of the
        ranges around); such a clause declares modules where it can, has no labels of its own, and ends in a comparison
        (case: in the integral yield).  tail: a routine of the final context that makes a last statement"""
        self.blocks += 1; bid = self.blocks
        nstm = self.pick([(2, 1), (4, 2), (3, 3), (1, 4)]) if d > 0 else 1
        # the modules of this range
        mods = []; scope = dict(c.mods)
        can = d > 0 and not c.in_par and self.size < 200
        if can and (enq is not None or self.r.random() < (0.55 if c.mdepth == 0 else 0.2)):
            if c.in_module is not None and c.mrd >= 2: self.note("a module declared in a routine inside a routine of a module")
            place = ("in a constituent of a parallel clause" if c.in_par else "in a routine" if c.in_routine and c.in_module is None else "in a routine of a module" if c.in_routine else
                     "in the text of a module (a clause there)" if c.in_module is not None else "in a loop body" if c.in_loop else "in the program")
            mods, scope = self.module_sigs(c, self.pick([(5, 1), (3, 2), (1, 3)]), place + (", " + where if where in ("enclosed clause of an access clause", "branch", "enquiry clause", "WHILE part") else ""),
                                           prefer=enq["prefer"] if enq is not None else ())
        mine = {q.name for q in mods}
        c0 = c.but(mods={n: x for n, x in c.mods.items() if n not in mine})
        ints = []; vars_ = list(c.vars); consts_ = list(c.consts)
        for _ in range(self.pick([(3, 0), (4, 1), (2, 2)])):
            if self.r.random() < 0.35:
                v = self.name("cn"); ints.append(("ident", v, self.expr(c0.but(vars=list(vars_), consts=list(consts_)), d - 1))); consts_.append(v)
            else:
                v = self.name("va"); ints.append(("int", v, self.expr(c0.but(vars=list(vars_), consts=list(consts_)), d - 1))); vars_.append(v)
        strs = []; strs_ = list(c.strs)
        if "nostr" not in self.opts and self.r.random() < 0.3:
            v = self.name("sv"); strs.append((v, self.expr(c0.but(vars=list(vars_), consts=list(consts_)), d - 1))); strs_.append(v)
        labels = list(c.labels); my_labels = []
        if enq is None and not c.in_par and not c.clean_only and d > 0 and "nojump" not in self.opts and self.r.random() < 0.4:
            for _ in range(self.pick([(3, 1), (1, 2)])):
                at = self.r.randint(0, nstm - 1 if not value else nstm)
                lb = self.name("lb"); ct = self.name("ct"); ints.append(("int", ct, ("const", 0)))
                my_labels.append((lb, bid, ct, at))
        labels = labels + [(l[0], l[1], l[2]) for l in my_labels]
        first_label = min([l[3] for l in my_labels], default=nstm)
        for q in mods: q.at = self.r.randint(0, first_label)
        inv = dict(c.invoking); inv[bid] = 0
        sigs = []
        if d > 0 and not c.in_par and self.r.random() < 0.45:
            for _ in range(self.pick([(3, 1), (1, 2)])):
                sigs.append((self.name("pr"), self.name("kp"), c.clean_only or self.r.random() < 0.4))
        procs = list(c.procs) + [(p, clean) for p, kp, clean in sigs]
        cb = c.but(vars=vars_, consts=consts_, strs=strs_, labels=labels, invoking=inv, procs=procs, mods=scope, before_decl=dict(c.before_decl))
        for q in mods: self.module_text(q, cb)
        pdecls = []
        for p, kp, clean in sigs:
            cp = cb.but(ro=cb.ro + [kp], selfp=(p, kp, clean), in_routine=True, in_loop=False, clean_only=clean, in_par=False, labels=labels if not clean else [], self_depth=cb.self_depth + 1, mrd=cb.mrd + 1,
                        before_decl={**cb.before_decl, **{q.id: True for q in mods}})
            form = self.pick([(4, "access"), (3, "block"), (2, "expr")])
            if form == "access": body = self.access(cp, d, "body of a routine", True)
            elif form == "block": body = ("enc", ("closed", self.block(cp, d - 1, True, "body of a routine")))
            else: body = self.expr(cp, d - 1)
            pdecls.append((p, kp, body, clean))
        stmts = []
        for i in range(nstm):
            stmts.append(self.stmt(cb.but(before_decl={**cb.before_decl, **{q.id: q.at > i for q in mods}}), d))
        cf = cb.but(before_decl={**cb.before_decl, **{q.id: False for q in mods}})
        if tail is not None: stmts.append(tail(cf))
        y = self.expr(cf, d - 1, "yield") if value else None
        if len(mods) > 1 and len({q.at for q in mods}) < len(mods): self.note("joined module definitions")
        b = dict(bid=bid, ints=ints, strs=strs, procs=pdecls, mods=mods, stmts=stmts, labels={i: [l[0] for l in my_labels if l[3] == i] for i in set(l[3] for l in my_labels)}, y=y)
        if enq is not None:
            if enq["kind"] != "case": b["cond"] = self.cmp(cf, max(d - 1, 0))
            b["enq"] = enq["kind"]; b["parts"] = enq["parts"](cf, mods)
        return b

    def program(self):
        c = Ctx(vars=[], ro=[], consts=[], strs=[], procs=[], selfp=None, mods={n: n for n in self.decl if self.decl[n].packet}, mvis=frozenset(), nest=frozenset(), own=frozenset(), labels=[], in_par=False, clean_only=False,
                in_routine=False, in_loop=False, in_module=None, invoking={}, mdepth=0, self_depth=0, before_decl={}, late_ok=frozenset(), mrd=0, post_nested=frozenset())
        revoke = "nojump" not in self.opts and self.r.random() < 0.15
        outer = None
        if "sep" in self.opts and self.decl:   # (M3) every packet module invoked once, around the program #
            names = sorted(c.mods); mods = [c.mods[n] for n in names]
            new, nest = self.newly(mods, c.nest); mvis = set()
            for m in mods: mvis |= self.reveals(m)
            c = c.but(mvis=frozenset(mvis), nest=frozenset(nest)); outer = (mods, names); self.note("program: an access clause of every packet module around it (sep)")
        elif self.decl and self.r.random() < 0.25:
            names = self.r.sample(sorted(c.mods), self.r.randint(1, 2)); mods = [c.mods[n] for n in names]
            new, nest = self.newly(mods, c.nest); mvis = set()
            for m in mods: mvis |= self.reveals(m)
            c = c.but(mvis=frozenset(mvis), nest=frozenset(nest)); outer = (mods, names); self.note("program: an access clause of packet modules around it")
        body = self.block(c, 4, False, "the program")
        if revoke: self.note("PR stop: revoke PR")
        return ("program", revoke, outer, body)

# ---------------------------------------------------------------- rendering
class Render:
    def __init__(self, decl): self.decl = decl
    def expr(self, e):
        k = e[0]
        if k == "const": return str(e[1])
        if k == "raw": return e[1]
        if k == "var": return e[1]
        if k == "mvar": return e[2]
        if k == "bin": return f"({self.expr(e[2])} {e[1]} {self.expr(e[3])})"
        if k == "inc": return f"({self.expr(e[1])} +:= {self.expr(e[2])}; {self.expr(e[1])})"
        if k == "access": return f"{e[4].get('cast', '')}ACCESS {', '.join(e[2])} {self.enc(e[3])}"
        if k == "cond": return f"({self.cmp(e[1])} | {self.expr(e[2])} | {self.expr(e[3])})"
        if k == "case": return f"CASE 1 + ABS ({self.expr(e[1])}) MOD 3 IN {', '.join(self.expr(x) for x in e[2])} OUT {self.expr(e[3])} ESAC"
        if k == "condq": return f"({self.block(e[1])} | {self.expr(e[1]['parts']['then'])} | {self.expr(e[1]['parts']['else'])})"
        if k == "caseq": return f"CASE {self.block(e[1])} IN {', '.join(self.expr(x) for x in e[1]['parts']['in'])} OUT {self.expr(e[1]['parts']['out'])} ESAC"
        if k == "enc": return self.enc(e[1])
        if k == "call": return f"{e[1]} (ABS ({self.expr(e[2])}) MOD 3)"
        if k == "mcall": return f"{e[2]} (ABS ({self.expr(e[3])}) MOD 3)"
        if k == "rec": return f"({e[2]} > 0 | {e[1]} ({e[2]} - 1) | {self.expr(e[3])})"
        raise Exception(k)
    def cmp(self, e): return f"{self.expr(e[2])} {e[1]} {self.expr(e[3])}"
    def enc(self, e):
        k = e[0]
        if k == "closed": return "BEGIN " + self.block(e[1]) + " END"
        if k == "condb": return f"IF {self.cmp(e[1])} THEN {self.block(e[2])} ELSE {self.block(e[3])} FI"
        if k == "caseb": return f"CASE 1 + ABS ({self.expr(e[1])}) MOD 3 IN {', '.join('(' + self.block(b) + ')' for b in e[2])} OUT {self.block(e[3])} ESAC"
        if k == "accessenc": return self.expr(e[1])
        if k == "loopb": return f"FOR {e[1]} TO ABS ({self.expr(e[2])}) MOD 3 DO {self.block(e[3])} OD"
        raise Exception(k)
    def stmt(self, s):
        k = s[0]
        if k == "print": return f'print (("{s[1]} ", whole ({self.expr(s[2])}, 0), new_line))'
        if k == "skip": return "SKIP"
        if k == "assign": return f"{self.expr(s[1])} := {self.expr(s[2])}"
        if k == "addto": return f"{self.expr(s[1])} +:= {self.expr(s[2])}"
        if k == "sapp": return f"{self.expr(s[1])} +:= whole ({self.expr(s[2])}, 0)"
        if k == "sprint": return f'print (("{s[1]} ", {self.expr(s[2])}, new_line))'
        if k == "expr":
            t = self.expr(s[1])
            return t if s[1][0] in ("access", "enc", "call", "mcall", "case") else f"VOID ({t})"
        if k == "blockstmt": return "BEGIN " + self.block(s[1]) + " END"
        if k == "if": return f"IF {self.cmp(s[1])} THEN {self.block(s[2])}" + (f" ELSE {self.block(s[3])}" if s[3] else "") + " FI"
        if k == "for": return f"FOR {s[1]} TO ABS ({self.expr(s[2])}) MOD 4 DO {self.block(s[3])} OD"
        if k == "ifq": return f"IF {self.block(s[1])} THEN {self.block(s[1]['parts']['then'])} ELSE {self.block(s[1]['parts']['else'])} FI"
        if k == "whileq": return f"FOR {s[1]} FROM ABS ({self.expr(s[2])}) MOD 2 TO {s[3]} WHILE {self.block(s[4])} DO {self.block(s[4]['parts']['do'])} OD"
        if k == "par": return "PAR (" + ", ".join("(" + self.stmt(x) + ")" for x in s[1]) + ")"
        if k == "goto": return f"IF {s[3]} < 1 THEN {s[3]} +:= 1; GOTO {s[1]} FI"
        if k == "fin": return "GOTO fin"
        if k == "stop": return "stop"
        raise Exception(k)
    def mdef(self, m):
        head = ""
        calls = list(m.head) + ([(m.selfhead, m.id)] if getattr(m, "selfhead", None) is not None else [])   # (V12: a call of the module itself last; X280: in own.a68 alone)
        if calls: head = "ACCESS " + ", ".join(("PUB " if pub else "") + self.decl[h].name for pub, h in calls) + " "
        parts = []
        for it in m.items:
            k = it[0]
            if k == "mint": parts.append(("PUB " if it[1] else "") + f"INT {it[2]} := {self.expr(it[3])}")
            elif k == "mident": parts.append(("PUB " if it[1] else "") + f"INT {it[2]} = {self.expr(it[3])}")
            elif k == "mstr": parts.append(("PUB " if it[1] else "") + f'STRING {it[2]} := "s" + whole ({self.expr(it[3])}, 0)')
            elif k == "mproc": parts.append(("PUB " if it[1] else "") + f"PROC {it[2]} = (INT {it[3]}) INT: {self.expr(it[4])}")
            elif k == "mstmt": parts.append(self.stmt(it[1]))
            elif k == "mmod": parts.append(("PUB " if getattr(it[1], "pub", False) else "") + "MODULE " + self.mdef(it[1]))
        text = f"{m.name} = {head}DEF\n" + ";\n".join(parts)
        if m.post: text += "\nPOSTLUDE\n" + ";\n".join(self.stmt(s) for s in m.post)
        return text + "\nFED"
    def block(self, b):
        parts = list(b.get("extra", []))   # (V12: a declaration a text that must be refused puts first)
        for d in b["ints"]: parts.append(f"INT {d[1]} := {self.expr(d[2])}" if d[0] == "int" else f"INT {d[1]} = {self.expr(d[2])}")
        for v, e in b["strs"]: parts.append(f'STRING {v} := "s" + whole ({self.expr(e)}, 0)')
        for p, kp, body, clean in b["procs"]: parts.append(f"PROC {p} = (INT {kp}) INT: {self.expr(body)}")
        n = len(b["stmts"])
        def mods_at(i):
            ms = [q for q in b["mods"] if q.at == i]
            if ms: parts.append("MODULE " + ",\n".join(self.mdef(q) for q in ms))
        for i, s in enumerate(b["stmts"]):
            mods_at(i)
            parts.append("".join(l + ": " for l in b["labels"].get(i, [])) + self.stmt(s))
        mods_at(n)
        if b.get("cond") is not None: parts.append(self.cmp(b["cond"]))   # (V12: an enquiry clause, a WHILE part)
        elif b.get("enq") == "case": parts.append(f"1 + ABS ({self.expr(b['y'])}) MOD 3")
        elif b["y"] is not None: parts.append("".join(l + ": " for l in b["labels"].get(n, [])) + self.expr(b["y"]))
        elif any(q.at == n for q in b["mods"]): parts.append("SKIP")
        return ";\n".join(parts)
    def program(self, p):
        _, revoke, outer, body = p[:4]
        text = "BEGIN " + self.block(body) + " END"
        if outer: text = "ACCESS " + ", ".join(outer[1]) + " " + text
        return ("PR stop: revoke PR\n" if revoke else "") + text + "\n"

# ---------------------------------------------------------------- (V12) texts that must be refused, made of a program
def sites(p):
    """what the program's own text holds: its access clauses with the serial clause they stand in directly (None in the
    prelude or postlude of a module, and for the second call of a chain ACCESS A ACCESS B, whose call lies in the
    revelation of the first), and the modules it declares with the range that declares them"""
    accs, mods, clauses = [], [], []; seen = set(); chained = set()
    def walk(x, blk, rng):
        if isinstance(x, Mod):
            if id(x) in seen: return
            seen.add(id(x)); mods.append((x, rng))
            for it in x.items: walk(it, None, ("module", id(x)))
            for st in x.post: walk(st, None, None)
        elif isinstance(x, dict):
            if "stmts" in x:
                blk = x; clauses.append(x)
                for q in x["mods"]: walk(q, x, ("clause", id(x)))
            for key, v in x.items():
                if key != "mods": walk(v, blk, rng)
        elif isinstance(x, (tuple, list)):
            if isinstance(x, tuple) and len(x) == 5 and x[0] == "access" and isinstance(x[4], dict): accs.append((x, None if id(x) in chained else blk))
            if isinstance(x, tuple) and len(x) == 2 and x[0] == "accessenc": chained.add(id(x[1]))
            for y in x: walk(y, blk, rng)
    walk(p, None, None)
    return accs, mods, clauses

def ranges_mutants(g, p, seed):
    """texts of the program that must be refused, each with the code the reference interpreter must give (V12):
      cycle.a68   a module of a range whose head calls a module of its range, which is given a call of it in its head
                  (E-MOD-8);
      own.a68     (X280) a module of a range whose head is given a call of the module itself, with PUB or without (E-MOD-8:
                  a module is invoked for its series, behind DEF, and not for its head, Companion M 3.5);
      hidden.a68  a mode indication, an operator or a priority of a module's indication declared in the serial clause
                  where an access clause names the module, which that hides (E-MOD-19; not a module that a module
                  publicizes: the revelation that brings it may lie inside that serial clause, and then it is the nearer);
      clash.a68   two modules of one revelation that both publicize an identifier: PUB INT x = 0 added to one (E-MOD-3);
      twice.a68   a mode indication, an operator or a priority of a module's indication in the serial clause that
                  declares the module (E-SYN-39; hidden.a68 must not draw it);
      standard.a68  an access clause that names STANDARD (E-MOD-18: the standard environment is no module);
      pubpacket/  the program with its packets, PUB before the module of one it finds (E-MOD-7);
      unseen.a68  (the review of M2d-1, its gen_neg.py) into the enclosed clause of an access clause one declaration that
                  applies an identifier which is not seen there: one an accessed module does not publicize (private), one
                  a module publicizes that an accessed module calls in its head without PUB (nopub), one of a module
                  declared inside an accessed module (inner), one of a module the clause does not access (other)
                  (E-ID-2 for that identifier);
      postlude.a68  (X220a) a declaration or a label at the head of a module's postlude (E-MOD-6 for the declaration,
                    E-SYN-54 for the label: Foundation 4.10, D124);
      prelude.a68   (X220f, D123) a label or a completer at the end of a module's prelude (E-SYN-54).
    Each is drawn with its own stream, so the program and the other texts are as they were"""
    import copy
    r = random.Random(seed * 31 + 5); out = []
    def again(): return copy.deepcopy((p, g.decl))
    accs, mods, clauses = sites(p)
    # a cycle
    pairs = [(m, h) for m, rng in mods for _, h in m.head if isinstance(h, int) and rng is not None and any(q is g.decl[h] and qr == rng for q, qr in mods)]
    if pairs:
        m, h = r.choice(pairs); p2, d2 = again(); d2[h].head.append((False, m.id))
        out.append(("cycle.a68", Render(d2).program(p2), "E-MOD-8", f"the head of module {d2[m.id].name} calls {d2[h].name} of its range, whose head is given a call of it"))
    # (X280) a module whose head calls the module itself, drawn with a stream of its own
    own = random.Random(seed * 31 + 280)
    if mods:
        m, _ = own.choice(mods); p2, d2 = again(); d2[m.id].selfhead = own.random() < 0.5
        out.append(("own.a68", Render(d2).program(p2), "E-MOD-8: module %s is accessed by its own head" % m.name.upper(), f"the head of module {m.name} is given a call of the module itself"))
    # a mode indication, an operator or a priority that hides a module
    cands = [(i, n) for i, (e, blk) in enumerate(accs) if blk is not None for m, n in zip(e[1], e[2]) if n not in {q.name for q in blk["mods"]} and not getattr(g.decl[m], "pub", False)]
    if cands:
        i, n = r.choice(cands); p2, d2 = again(); blk = sites(p2)[0][i][1]
        decl = r.choice([f"MODE {n} = INT", f"PRIO {n} = 5", f"OP {n} = (INT a) INT: a"])
        blk["extra"] = [decl]
        out.append(("hidden.a68", Render(d2).program(p2), ["E-MOD-19", "!E-SYN-39"], f"{decl} stands in the serial clause of an access clause of module {n}"))
    # the standard environment named in an access clause
    if accs:
        i = r.randrange(len(accs)); p2, d2 = again(); e2 = sites(p2)[0][i][0]; j = r.randrange(len(e2[2])); was = e2[2][j]; e2[2][j] = "STANDARD"
        out.append(("standard.a68", Render(d2).program(p2), "E-MOD-18", f"an access clause names STANDARD where it named {was}"))
    # PUB before the module of a packet that the program finds by its name
    text = Render(g.decl).program(p)
    fixed = packet_modules(); every = list(fixed.values()) + g.genpk
    reached = {k for e, blk in accs for k in e[1] if isinstance(k, str)} | {h for m, rng in mods for _, h in m.head if isinstance(h, str)}
    if p[2]: reached |= {k for k in p[2][0] if isinstance(k, str)}
    for _ in every:
        for m in every:
            if m.name in reached: reached |= {h for _, h in m.head if isinstance(h, str)}   # (a packet's head calls others: found too)
    pks = [m for m in every if m.name in reached]
    if pks:
        m = r.choice(pks); files = {"pubpacket/prog.a68": text}
        for q in every:
            files["pubpacket/" + q.name.lower() + ".a68"] = ("PUB " if q is m else "") + "MODULE " + Render(g.decl if q in g.genpk else fixed).mdef(q) + "\n"
        out.append(("pubpacket/prog.a68", files, ["E-MOD-7: PUB before the module of a packet", "!E-MOD-7: PUB outside the prelude"],
                    f"PUB stands before the module of the packet {m.name} (told once, by the link: X116)"))
    # a module and a mode indication, an operator or a priority of one bold word in one serial clause
    cands = [(i, q.name) for i, b in enumerate(clauses) for q in b["mods"]]
    if cands:
        i, n = r.choice(cands); p2, d2 = again(); blk = sites(p2)[2][i]
        decl = r.choice([f"MODE {n} = INT", f"PRIO {n} = 5", f"OP {n} = (INT a) INT: a"])
        blk["extra"] = [decl]
        out.append(("twice.a68", Render(d2).program(p2), "E-SYN-39", f"{decl} stands in the serial clause that declares module {n}"))
    # two modules of one revelation that publicize an identifier
    own = {id(m) for m, rng in mods}
    def pubs(m): return m.pvars + m.pconsts + [x for x, _ in m.pprocs] + m.pstrs
    cands = [(i, a, b) for i, (e, blk) in enumerate(accs) for a in e[1] for b in e[1]
             if a != b and id(g.decl[b]) in own and pubs(g.decl[a])]
    if cands:
        i, a, b = r.choice(cands); x = r.choice(pubs(g.decl[a])); p2, d2 = again()
        d2[b].items.append(("mident", True, x, ("const", 0)))
        out.append(("clash.a68", Render(d2).program(p2), "E-MOD-3", f"PUB INT {x} = 0 is added to module {d2[b].name}, which a revelation reveals with {d2[a].name}, which publicizes {x}"))
    # an identifier that the enclosed clause of an access clause does not see
    def closure(m, acc):
        for _, h in g.decl[m].head:
            if h not in acc: acc.add(h); closure(h, acc)
        return acc
    def nested(m, acc):
        for it in g.decl[m].items:
            if it[0] == "mmod": acc.add(it[1].id); nested(it[1].id, acc)
        return acc
    cands = []
    for i, (e, blk) in enumerate(accs):
        if e[3][0] != "closed": continue
        mvis, own_, named = set(e[4]["mvis"]), set(e[4]["own"]), set(e[1])
        heads = set(); inner = set()
        for q in named: closure(q, heads)
        for q in mvis | named: nested(q, inner)
        for key in sorted(g.decl, key=str):
            m = g.decl[key]
            if key in own_: continue
            ids = [(it[2], it[0] == "mstr", it[1]) for it in m.items if it[0] in ("mint", "mident", "mstr")]
            if key in named: cands += [(i, "private", x, st) for x, st, pub in ids if not pub]
            elif key not in mvis:
                kind = "nopub" if key in heads else "inner" if key in inner else "other"
                cands += [(i, kind, x, st) for x, st, pub in ids if pub]
    if cands:
        kind = r.choice(sorted({c[1] for c in cands})); i, kind, x, st = r.choice([c for c in cands if c[1] == kind])
        p2, d2 = again(); e2 = sites(p2)[0][i][0]
        e2[3][1]["ints"].append(("ident", "unseen1", ("raw", ("UPB " if st else "") + x)))
        out.append(("unseen.a68", Render(d2).program(p2), f"E-ID-2: identifier {x} is not declared", f"INT unseen1 = {x} stands in the enclosed clause of an access clause, which does not see it ({kind})"))
    # (X220a) a declaration or a label at the head of the postlude of a module of the program's own text (E-MOD-6: a
    #  postlude is units alone, Lindsey and Boom 4.9.1.f); drawn behind the others, so that they are as they were
    ptext = Render(g.decl).program(p); at = [i for i in range(len(ptext)) if ptext.startswith("\nPOSTLUDE\n", i)]
    if at:
        i = r.choice(at) + len("\nPOSTLUDE\n"); kind = r.choice(["declaration", "label"])
        out.append(("postlude.a68", ptext[:i] + ("INT zpost1 = 1;\n" if kind == "declaration" else "zpost1: ") + ptext[i:],
                    "E-MOD-6" if kind == "declaration" else "E-SYN-54", f"a {kind} stands at the head of the postlude of a module"))
        # (X220f, D123) a label or a completer at the end of the prelude of such a module (E-SYN-54: a prelude is
        #  declarations and units separated by go-on symbols, Foundation 4.10, Lindsey and Boom 4.9.1.e), drawn behind
        #  the postlude's text
        i = r.choice(at); kind = r.choice(["label", "completer"])
        out.append(("prelude.a68", ptext[:i] + (";\nzpre1: SKIP" if kind == "label" else ";\nSKIP EXIT zpre1: SKIP") + ptext[i:], "E-SYN-54",
                    f"a {kind} stands at the end of the prelude of a module"))
    return out

def write_packets(d):
    os.makedirs(d, exist_ok=True); pk = packet_modules(); r = Render(pk)
    for m in pk.values():
        open(os.path.join(d, m.name.lower() + ".a68"), "w").write("COMMENT a packet module of the generated module programs (tests/tools/mod-gen.py) COMMENT\nMODULE " + r.mdef(m) + "\n")

# ---------------------------------------------------------------- the model
class Act:
    def __init__(self, parent, env, nest, bid=None):
        self.parent = parent; self.env = env; self.nest = nest; self.bid = bid; self.vars = {}; self.procs = {}; self.moddecls = set()
        self.elab = set()   # (X153) the modules this activation declares whose definitions are elaborated
    def find(self, v):
        a = self
        while a is not None:
            if v in a.vars: return a
            a = a.parent
        raise Exception("no variable " + v)
    def proc(self, p):
        a = self
        while a is not None:
            if p in a.procs: return a.procs[p]
            a = a.parent
        raise Exception("no routine " + p)
    def block_act(self, bid):
        a = self
        while a is not None:
            if a.bid == bid: return a
            a = a.parent
        raise Exception("no clause for the label")
    def decl_act(self, m):
        a = self
        while a is not None:
            if m in a.moddecls: return a
            a = a.parent
        raise Exception("no declaration of module %s in reach" % m)

class Inv:
    def __init__(self, m): self.m = m; self.act = None; self.heads = {}

class Model:
    def __init__(self, decl, revoke):
        self.decl = decl; self.revoke = revoke; self.lines = []; self.pending = []; self.steps = 0; self.stats = {}
        self.failed = None   # (X153) the module whose access ended the program, or None
        self.old_end = None   # (X220b) the lines and counts where the program ended before X220b, if it ended at an access
        self.top = Act(None, {}, {})
    def note(self, s): self.stats[s] = self.stats.get(s, 0) + 1
    def out(self, s): self.lines.append(s); self.tick(1)
    def tick(self, k=1):
        self.steps += k
        if self.steps > 9000 or len(self.lines) > 300: raise Budget()
    def fin(self):
        while self.pending:
            inv = self.pending.pop(); self.note("postlude elaborated by fin"); self.postlude(inv)
        raise End()
    def stop(self):
        if self.revoke: self.fin()
        raise End()
    def postlude(self, inv):
        for s in self.decl[inv.m].post: self.stmt(s, inv.act)
    def reveal(self, env, m, obj):
        env[m] = obj
        for pub, h in self.decl[m].head:
            if pub: self.reveal(env, h, obj.heads[h])
    def invoke(self, m, nest, a, made):
        if m in nest: return
        self.defined(m, a)   # (X220b) the indication is taken where the search for the first uninvoked module meets it
        d = self.decl[m]
        for _, h in d.head: self.invoke(h, nest, a, made)
        da = self.top if d.packet else self.declaring(m, a, True)
        obj = Inv(m); obj.heads = {h: nest[h] for _, h in d.head}
        env = dict(da.env)
        for _, h in d.head: self.reveal(env, h, nest[h])
        env[m] = obj
        tn = dict(da.nest); tn[m] = obj
        def clos(x, o):
            for _, h in self.decl[x].head:
                if h not in tn or True: tn[h] = o.heads[h]; clos(h, o.heads[h])
        clos(m, obj)
        ma = Act(da, env, tn); obj.act = ma
        self.note("invocation of a module " + ("of a packet" if d.packet else "of a range"))
        if not d.packet and any(x.m == m for x in self.pending): self.note("invocation of a module of a range while another invocation of that declaration is pending")
        for it in d.items:
            if it[0] == "mmod": ma.moddecls.add(it[1].id)
        for it in d.items:
            k = it[0]
            if k == "mmod": ma.elab.add(it[1].id)   # (X153) its definition is elaborated here
            if k in ("mint", "mident"): ma.vars[it[2]] = self.expr(it[3], ma)
            elif k == "mstr": ma.vars[it[2]] = "s" + str(self.expr(it[3], ma))
            elif k == "mproc": ma.procs[it[2]] = (("proc", it[2], it[3], it[4]), ma)
            elif k == "mstmt": self.stmt(it[1], ma)
        nest[m] = obj; self.pending.append(obj); made.append(obj)
    def declaring(self, m, a, noted=False):
        """the activation of the range that declares the module m (not of a packet): around the place a, or, for a module
        that a module publicizes and that is accessed outside that module's text, the invocation of that module which the
        place sees; (X220b) a recursion beyond the interpreter met here is no missing declaration: it goes on to make2"""
        try: return a.decl_act(m)
        except RecursionError: raise
        except Exception:
            if noted: self.note("invocation of a publicized module outside the text of the module that declares it")
            return a.env[self.decl[m].outer].act
    def made(self, m, a):
        """(X153) whether a module of a range is made where an access clause in the activation a calls it: its definition
        is elaborated in the activation of its range (a packet's module always is)"""
        return self.decl[m].packet or m in self.declaring(m, a).elab
    def defined(self, m, a):
        """(X153) a module of a range named by an access clause whose definition is not elaborated in the activation of its
        range: the program fails there.  (X167) the modules the clause invokes through the heads of the modules it
        invokes are tested as well; a module invoked in the nest is not.  (X220b) Each where LB 3.6.2.b takes its
        indication: the search for the first uninvoked module takes a call, then the calls of its module's head, and
        invokes; behind every invocation it begins again.  So a call is tested before the modules its module's head
        invokes and behind every module invoked before it (`invoke` calls this first)"""
        if not self.made(m, a): raise Undefined(m)
    def failed_before(self, ms, a, seen):
        """(X220b) whether the clause would have failed where it began before X220b, when every call was tested first
        (the calls of the clause and of the heads, a module invoked in the nest or met before passed by)"""
        for m in ms:
            if m in a.nest or m in seen: continue
            seen.add(m)
            if not self.made(m, a) or self.failed_before([h for _, h in self.decl[m].head], a, seen): return True
        return False
    def access(self, e, a):
        nest = dict(a.nest); mark = len(self.pending); made = []
        # (X220b) where the clause would have failed before X220b: what the model had there chooses the program (make2)
        if self.old_end is None and self.failed_before(e[1], a, set()): self.old_end = (len(self.lines), dict(self.stats))
        try:
            for m in e[1]: self.invoke(m, nest, a, made)
            self.note("access clause elaborated, invoking %d" % min(len(made), 4))
            if len(self.pending) >= 4: self.note("four or more invocations pending at once")
            env = dict(a.env)
            for m in e[1]: self.reveal(env, m, nest[m])
            v = self.enc(e[3], Act(a, env, nest))
            for obj in reversed(made):
                top = self.pending.pop(); assert top is obj
                self.postlude(obj)
        except Jump:
            if len(self.pending) > mark: self.note("jump left %d invocation(s) of one access clause" % min(len(self.pending) - mark, 3))
            del self.pending[mark:]; raise
        return v
    def lvalue(self, t, a):
        if t[0] == "var": return a.find(t[1]).vars, t[1]
        return a.env[t[1]].act.vars, t[2]
    def expr(self, e, a):
        self.tick(); k = e[0]
        if k == "const": return e[1]
        if k == "var": return a.find(e[1]).vars[e[1]]
        if k == "mvar": return a.env[e[1]].act.vars[e[2]]
        if k == "bin":
            x = self.expr(e[2], a); y = self.expr(e[3], a); return x + y if e[1] == "+" else x - y
        if k == "inc":
            v = self.expr(e[2], a); d, n = self.lvalue(e[1], a); d[n] += v; return d[n]
        if k == "access": return self.access(e, a)
        if k == "cond": return self.expr(e[2], a) if self.cmp(e[1], a) else self.expr(e[3], a)
        if k in ("condq", "caseq"): return self.block(e[1], a)
        if k == "case":
            s = 1 + abs(self.expr(e[1], a)) % 3
            return self.expr(e[2][s - 1], a) if s <= len(e[2]) else self.expr(e[3], a)
        if k == "enc": return self.enc(e[1], a)
        if k == "call": return self.call(a.proc(e[1]), abs(self.expr(e[2], a)) % 3)
        if k == "mcall":
            arg = abs(self.expr(e[3], a)) % 3
            return self.call(a.env[e[1]].act.procs[e[2]], arg)
        if k == "rec":
            kv = a.find(e[2]).vars[e[2]]
            return self.call(a.proc(e[1]), kv - 1) if kv > 0 else self.expr(e[3], a)
        raise Exception(k)
    def cmp(self, e, a):
        x = self.expr(e[2], a); y = self.expr(e[3], a)
        return {"<": x < y, ">": x > y, "=": x == y, "/=": x != y}[e[1]]
    def call(self, closure, arg):
        node, da = closure; a = Act(da, da.env, da.nest); a.vars[node[2]] = arg
        return self.expr(node[3], a)
    def enc(self, e, a):
        k = e[0]
        if k == "closed": return self.block(e[1], a)
        if k == "condb": return self.block(e[2], a) if self.cmp(e[1], a) else self.block(e[3], a)
        if k == "caseb":
            s = 1 + abs(self.expr(e[1], a)) % 3
            return self.block(e[2][s - 1], a) if s <= len(e[2]) else self.block(e[3], a)
        if k == "accessenc": return self.expr(e[1], a)
        if k == "loopb":
            n = abs(self.expr(e[2], a)) % 3
            for i in range(1, n + 1):
                a2 = Act(a, a.env, a.nest); a2.vars[e[1]] = i; self.block(e[3], a2)
            return None
        raise Exception(k)
    def block(self, b, parent):
        a = Act(parent, parent.env, parent.nest, b["bid"])
        for q in b["mods"]: a.moddecls.add(q.id)
        for d in b["ints"]: a.vars[d[1]] = self.expr(d[2], a)
        for v, e in b["strs"]: a.vars[v] = "s" + str(self.expr(e, a))
        for p, kp, body, clean in b["procs"]: a.procs[p] = (("proc", p, kp, body), a)
        stmts = b["stmts"]; pc = 0; n = len(stmts); arrived = False
        def elaborate(i):   # (X153) the definitions that stand before statement i (a label behind them: passed over by a jump to it)
            for q in b["mods"]:
                if q.at == i: a.elab.add(q.id)
        while True:
            try:
                while pc < n:
                    if not arrived: elaborate(pc)
                    arrived = False
                    self.stmt(stmts[pc], a); pc += 1
                if not arrived: elaborate(n)
                arrived = False
                if "enq" in b: return self.enquiry(b, a)
                return self.expr(b["y"], a) if b["y"] is not None else None
            except Jump as j:
                if j.act is not a: raise
                self.note("jump arrived at its label")
                pc = [i for i, ls in b["labels"].items() if j.label in ls][0]; arrived = True
    def enquiry(self, b, a):
        """(V12) the end of an enquiry clause or a WHILE part and the parts, which lie in its range: in its activation a"""
        k = b["enq"]; parts = b["parts"]
        if k == "case":
            v = 1 + abs(self.expr(b["y"], a)) % 3
            self.note("case clause of an enquiry that declares modules"); return self.expr(parts["in"][v - 1] if v <= len(parts["in"]) else parts["out"], a)
        c = self.cmp(b["cond"], a)
        if k == "if": self.block(parts["then"] if c else parts["else"], a); return None
        if k == "brief": return self.expr(parts["then"] if c else parts["else"], a)
        if c: self.note("DO part elaborated in the range of its WHILE part"); self.block(parts["do"], a)
        return c
    def stmt(self, s, a):
        self.tick(); k = s[0]
        if k == "print": v = self.expr(s[2], a); self.out(f"{s[1]} {v}")
        elif k == "skip": pass
        elif k == "assign": v = self.expr(s[2], a); d, n = self.lvalue(s[1], a); d[n] = v
        elif k == "addto": v = self.expr(s[2], a); d, n = self.lvalue(s[1], a); d[n] += v
        elif k == "sapp":
            v = self.expr(s[2], a); d, n = self.lvalue(s[1], a); d[n] += str(v)
            if len(d[n]) > 400: raise Budget()
        elif k == "sprint": d, n = self.lvalue(s[2], a); self.out(f"{s[1]} {d[n]}")
        elif k == "expr": self.expr(s[1], a)
        elif k == "blockstmt": self.block(s[1], a)
        elif k == "if":
            if self.cmp(s[1], a): self.block(s[2], a)
            elif s[3]: self.block(s[3], a)
        elif k == "ifq": self.block(s[1], a)
        elif k == "whileq":
            f = abs(self.expr(s[2], a)) % 2
            for i in range(f, s[3] + 1):
                a2 = Act(a, a.env, a.nest); a2.vars[s[1]] = i
                if not self.block(s[4], a2): break
        elif k == "for":
            t = abs(self.expr(s[2], a)) % 4
            for i in range(1, t + 1):
                a2 = Act(a, a.env, a.nest); a2.vars[s[1]] = i; self.block(s[3], a2)
        elif k == "par":
            for x in s[1]: self.stmt(x, a)
        elif k == "goto":
            h = a.find(s[3])
            if h.vars[s[3]] >= 1: return
            h.vars[s[3]] += 1
            self.note("jump taken, %d pending" % min(len(self.pending), 4)); raise Jump(a.block_act(s[2]), s[1])
        elif k == "fin": self.note("fin taken, %d pending" % min(len(self.pending), 4)); self.fin()
        elif k == "stop": self.note("stop taken, %d pending" % min(len(self.pending), 4)); self.stop()
        else: raise Exception(k)
    def run(self, p):
        _, revoke, outer, body = p[:4]
        try:
            if outer: self.access(("access", outer[0], outer[1], ("closed", body)), self.top)
            else: self.block(body, self.top)
        except End: pass
        except Undefined as u:
            self.failed = self.decl[u.m].name; self.note("access of a module of a range before its definition is elaborated (fails)")
        return "".join(l + "\n" for l in self.lines)

UNINIT = [0]
USUAL, MOST = 400, 10000   # (X269c: the candidates drawn before the tool gave a seed up, and now; modpub.make says why)
def make2(seed, opts=()):
    for attempt in range(MOST):
        g = Gen(seed * 1000 + attempt, opts); p = g.program()
        if g.nmods == 0: continue
        m = Model(g.decl, p[1])
        try: out = m.run(p)
        except (Budget, RecursionError): continue   # (a recursion deeper than this interpreter goes is beyond the budget too: it came before the steps ran out; V10)
        except KeyError as e:
            UNINIT[0] += 1; continue   # (a program that reads what is not yet declared: left out; counted)
        # (X220b) a program is chosen by what its model had where the program ended before X220b (the first clause
        # whose calls were then all tested before anything was invoked), so that a seed keeps its programs
        lines, stats = (m.old_end if m.old_end is not None else (len(m.lines), m.stats))
        if lines < 3: continue
        if not stats.get("invocation of a module of a range"): continue
        g.note("programs"); g.attempt = attempt; g.undefined = m.failed
        return p, g, out, m.stats
    raise SystemExit("mod-gen: none of %d candidates of seed %d is a program worth a run (options: %s)" % (MOST, seed, ",".join(opts) or "none"))

def make(seed, opts=()):
    p, g, out, stats = make2(seed, opts)
    return Render(g.decl).program(p), out, g.shapes, stats

ROUND = [[], ["parjump"], ["genpk", "parjump"]]

def guarded(make):
    """(V12) the texts that must be refused, or none where copying or writing them goes deeper than this interpreter does
    (V10: a recursion that ends the tool ends the lane of a validation)"""
    try: return make()
    except RecursionError: return []

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--engines", default="e2,e3,e3opt,e4"); ap.add_argument("--jobs", type=int, default=16); ap.add_argument("--out", default=None)
    ap.add_argument("--prelude", default="rt/prelude/standard.a68"); ap.add_argument("--timeout", type=int, default=300); ap.add_argument("--opts", default=None)
    ap.add_argument("--kind", default="ranges", choices=["ranges", "publicized"]); ap.add_argument("--model-only", action="store_true")
    ap.add_argument("--sep", action="store_true")   # (M3) #
    a = ap.parse_args()
    out = a.out or tempfile.mkdtemp(prefix="pa68mod."); os.makedirs(out, exist_ok=True)
    build = os.path.abspath(a.build); prelude = os.path.abspath(a.prelude); engines = [e for e in a.engines.split(",") if e]
    # the programs and what the model says of them, one after the other (the generator keeps counts)
    made = []; shapes = {}; stats = {}; late = []; usual = USUAL if a.kind == "ranges" else modpub.USUAL
    for k in range(a.count):
        d = os.path.join(out, f"s{a.seed}p{k}"); os.makedirs(d, exist_ok=True)
        if a.kind == "ranges":
            opts = [o for o in a.opts.split(",") if o] if a.opts is not None else ROUND[k % 3]
            if a.sep: opts = [o for o in opts if o != "genpk"] + ["sep"]
            p, g, expect, st = make2(a.seed * 1000 + k, opts)
            text = Render(g.decl).program(p); flags = []; refused = None; noted = g.shapes; undefined = g.undefined
            write_packets(d)
            for m in g.genpk:
                open(os.path.join(d, m.name.lower() + ".a68"), "w").write("COMMENT a packet module of this program's own (tests/tools/mod-gen.py) COMMENT\nMODULE " + Render(g.decl).mdef(m) + "\n")
            more = guarded(lambda: ranges_mutants(g, p, a.seed * 1000 + k))   # (V12)
        else:
            g, p, expect, mo = modpub.make(a.seed * 1000 + k, [o for o in (a.opts or "").split(",") if o])
            text = modpub.Render().program(p); st = mo.stats; noted = g.shapes; undefined = mo.failed
            for m in g.packets:
                open(os.path.join(d, m.name.lower() + ".a68"), "w").write("COMMENT a packet module of this program's own (tests/tools/modpub.py) COMMENT\nMODULE " + modpub.Render().mdef(m) + "\n")
            flags = [x for m in g.packets for x in ("--prelude", m.name.lower() + ".a68")] if k % 2 == 1 else []   # (given, where the others are found by their names)
            mu = modpub.mutant(g, p); refused = None
            if mu is not None: open(os.path.join(d, "refused.a68"), "w").write(mu[0]); refused = mu[1]
            mp = modpub.misplaced(g, p)   # (X118: drawn behind the first mutant, so that one is as it was)
            if mp is not None: open(os.path.join(d, "misplaced.a68"), "w").write(mp); refused = (refused or []) + ["(misplaced)"]
            more = guarded(lambda: modpub.mutants(g, p, a.seed * 1000 + k))   # (V12: drawn behind the others, with their own stream)
        if g.attempt >= usual: late.append(f"program {k}: {g.attempt + 1}")   # (X269c)
        for f, t, code, what in more:
            for name, body in (t.items() if isinstance(t, dict) else [(f, t)]):   # (a text with packets of its own: a directory)
                os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True); open(os.path.join(d, name), "w").write(body)
        more = [(f, code, what) for f, t, code, what in more]
        open(os.path.join(d, "prog.a68"), "w").write(text); open(os.path.join(d, "prog.expect"), "w").write(expect)
        if undefined is not None: open(os.path.join(d, "prog.fails"), "w").write(f"F-undefined-value: the module {undefined.upper()}\n")   # (X153)
        for key, v in noted.items(): shapes[key] = shapes.get(key, 0) + v
        for key, v in st.items(): stats[key] = stats.get(key, 0) + v
        made.append((k, d, expect, flags, refused, more, undefined))
    drawn = f"programs that took more than {usual} candidates: " + (f"{len(late)} (" + ", ".join(late) + ")" if late else "none")   # (X269c)
    if a.model_only:   # (the generator and its model on the programs of a seed, no engine: a candidate that ends the tool shows here in seconds)
        if not a.out: shutil.rmtree(out, ignore_errors=True)
        print(f"mod-gen: {a.count} programs from seed {a.seed} made and their model run ({a.kind}), no engine asked; {drawn}")
        sys.exit(0)

    # (M3) --sep: the packets compiled for linking once an engine, in a directory of their own #
    SEP = {"e2": ("pa68cc", []), "e3": ("pa68nc", []), "e2opt": ("pa68cc", ["--opt"]), "e3opt": ("pa68nc", ["--opt"])}
    if a.sep:
        if a.kind != "ranges" or [e for e in engines if e not in SEP]: sys.exit("mod-gen: --sep takes the kind ranges and the engines " + ", ".join(SEP))
        for e in sorted(set(engines) | {"e3"}):
            pk = os.path.join(out, "packets." + e); write_packets(pk); left = sorted(f for f in os.listdir(pk) if f.endswith(".a68"))
            for _ in range(len(left) + 1):   # (a packet waits for the interfaces of the packets its head calls)
                nxt = [f for f in left if run_limited([os.path.join(build, SEP[e][0]), "--standard", prelude] + SEP[e][1] + ["-c", f, "-o", f[:-4] + ".o"],
                                                       a.timeout, mem_gib=8, cwd=pk, env=dict(os.environ, TMPDIR=pk)).returncode != 0]
                if len(nxt) == len(left): break
                left = nxt
            if left: sys.exit(f"mod-gen: the packets {left} do not compile for linking on {e} ({pk})")
    def run_sep(k, d, e):
        """the program alone in a directory, against the interfaces of the packets of the engine (the reference interpreter: e1)"""
        w = os.path.join(d, "sep." + e); os.makedirs(w, exist_ok=True); shutil.copy(os.path.join(d, "prog.a68"), w)
        env = dict(os.environ, TMPDIR=w)
        if e == "e1":
            p = run_limited([os.path.join(build, "pa68run"), "--standard", prelude, "-I", os.path.join(out, "packets.e3"), "prog.a68"], a.timeout, mem_gib=8, cwd=w, env=env)
            return p.returncode, p.stdout, p.stderr
        nc, more = SEP[e]
        p = run_limited([os.path.join(build, nc), "--standard", prelude] + more + ["-I", os.path.join(out, "packets." + e), "prog.a68", "-o", "prog"], a.timeout, mem_gib=8, cwd=w, env=env)
        if p.returncode != 0: return p.returncode, p.stdout, p.stderr
        p = run_limited([os.path.join(w, "prog")], a.timeout, mem_gib=8, cwd=w, env=env)
        return p.returncode, p.stdout, p.stderr
    def separable(r): return not (r[0] == 3 and "error E-MOD-14" in r[2])
    unseparable = [0]

    def run(k, d, tool, more, text):
        cmd = [os.path.join(build, tool), "--standard", prelude] + more + [text]
        p = run_limited(cmd, a.timeout, mem_gib=8, cwd=d, env=dict(os.environ, TMPDIR=d))
        if p.returncode != 0 and limited.tool_crashed(p.stderr, p.returncode):   # (the tool on itself, not the program: once more)
            limited.flake(f"mod-gen s{a.seed}p{k}, {tool} {' '.join(more)}", p.stderr)
            p = run_limited(cmd, a.timeout, mem_gib=8, cwd=d, env=dict(os.environ, TMPDIR=d))
        return p.returncode, p.stdout, p.stderr

    def agrees(r, expect, undefined):
        """(X153) what the model says: the lines, and status 0 with nothing on the standard error, or status 1 with the one
        failure of the module the model names; the engines' warnings W-before are not judged"""
        status, out, err = r
        said = [l for l in err.splitlines() if ": warning W-before: " not in l]
        if undefined is None: return status == 0 and out == expect and not said
        return (status == 1 and out == expect and len(said) == 1 and
                f"error F-undefined-value: the module {undefined.upper()} is applied before its declaration is elaborated" in said[0])

    def one(item):
        k, d, expect, flags, refused, more, undefined = item
        if a.sep:   # (M3) #
            res = [run_sep(k, d, e) for e in ["e1"] + engines]
            if not all(separable(r) for r in res):
                unseparable[0] += 1; shutil.rmtree(d, ignore_errors=True)
                return k, True, res, expect, None, None, [], [], undefined
            more = []
        else:
            res = [run(k, d, tool, more + flags, "prog.a68") for tool, more in [("pa68run", [])] + [ENGINES[e] for e in engines]]
        good = all(agrees(r, expect, undefined) for r in res)
        accepted = None   # (the text that must be refused: what the reference interpreter said of it, where it did not refuse it so)
        names = [w for w in (refused or []) if w != "(misplaced)"]
        if names:
            status, _, err = run(k, d, "pa68run", flags, "refused.a68")
            if status != 3 or "IR fault" in err or "E-IR-" in err or not any(f"E-MOD-2: module {w.upper()} " in err for w in names): accepted = (status, err, "refused.a68")
        if accepted is None and refused is not None and "(misplaced)" in refused:   # (X118)
            status, _, err = run(k, d, "pa68run", flags, "misplaced.a68")
            if status != 3 or "IR fault" in err or "E-IR-" in err or "E-MOD-7: PUB outside the prelude of a module" not in err: accepted = (status, err, "misplaced.a68")
        taken = []   # (V12: the texts that must be refused with a code, which the reference interpreter did not refuse so)
        for f, code, what in more:
            status, _, err = run(k, os.path.join(d, os.path.dirname(f)), "pa68run", flags, os.path.basename(f))
            codes = code if isinstance(code, list) else [code]   # (every one must come)
            if status != 3 or "IR fault" in err or "E-IR-" in err or not all(bool(re.search("error " + re.escape(c.lstrip("!")) + r"\b", err)) != c.startswith("!") for c in codes):
                taken.append((f, code, what, status, err))   # (a code with ! must not come)
        if good and accepted is None and not taken: shutil.rmtree(d, ignore_errors=True)
        return k, good, res, expect, refused, accepted, more, taken, undefined

    bad = texts = misplaced = unrefused = 0; mores = {}; untold = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for k, good, res, expect, refused, accepted, more, taken, undefined in ex.map(one, made):
            for f, code, what in more:
                key = (code[0] if isinstance(code, list) else code).split(":")[0]; mores[key] = mores.get(key, 0) + 1
            for f, code, what, status, err in taken:
                untold += 1
                print(f"MOD FAIL seed {a.seed} program {k} ({out}/s{a.seed}p{k}/{f}): {what}, and the reference interpreter does not refuse the text with {code}: "
                      f"status {status}: {err[:200]!r}", flush=True)
            if not good:
                bad += 1
                print(f"MOD FAIL seed {a.seed} program {k} ({out}/s{a.seed}p{k}/prog.a68; the model: {len(expect.splitlines())} lines in prog.expect" +
                      (f", then F-undefined-value of {undefined.upper()}" if undefined is not None else "") + "):\n" +
                      "\n".join(f"   {name}: " + ("as the model says" if agrees(r, expect, undefined) else f"status {r[0]}: {(r[2] or first_difference(expect, r[1]))[:200]!r}")
                                 for name, r in zip(["e1"] + engines, res)), flush=True)
            if refused is not None:
                texts += len([w for w in refused if w != "(misplaced)"][:1]); misplaced += "(misplaced)" in refused
            if accepted is not None:
                unrefused += 1
                if accepted[2] == "refused.a68":
                    print(f"MOD FAIL seed {a.seed} program {k} ({out}/s{a.seed}p{k}/refused.a68): PUB is taken from the declaration of {', '.join(w for w in refused if w != '(misplaced)')}, and the reference "
                          f"interpreter does not refuse the text with E-MOD-2 for one of them: status {accepted[0]}: {accepted[1][:200]!r}", flush=True)
                else:
                    print(f"MOD FAIL seed {a.seed} program {k} ({out}/s{a.seed}p{k}/misplaced.a68): PUB stands before a module that a block declares outside every module, and the "
                          f"reference interpreter does not refuse the text with E-MOD-7: status {accepted[0]}: {accepted[1][:200]!r}", flush=True)
    if not bad and not unrefused and not a.out: shutil.rmtree(out, ignore_errors=True)
    limited.report_flakes()
    def count(table, prefix): return sum(v for key, v in table.items() if key.startswith(prefix))
    if a.kind == "ranges":
        print(f"mod-gen: {a.count} programs from seed {a.seed} on e1, {', '.join(engines)}: {bad} with a disagreement "
              f"({count(shapes, 'module declared')} modules declared in ranges, {stats.get('invocation of a module of a range', 0)} invocations of them "
              f"({stats.get('access of a module of a range before its definition is elaborated (fails)', 0)} programs end where one is accessed before it is made) and "
              f"{stats.get('invocation of a module of a packet', 0)} of packet modules in the model, "
              f"{stats.get('invocation of a publicized module outside the text of the module that declares it', 0)} of publicized modules from outside, {count(stats, 'jump left')} jumps out of invocations, "
              f"{count(stats, 'fin taken')} fin, {shapes.get('parallel clause', 0)} parallel clauses, {sum(v for key, v in shapes.items() if key.startswith('enquiry clause of') and key.endswith('declares modules'))} enquiry clauses and {shapes.get('WHILE part that declares modules', 0)} WHILE parts that declare modules, "
              f"{count(shapes, 'access clause in a cast')} access clauses in casts); "
              f"{sum(mores.values())} texts that must be refused ({', '.join(f'{v} {c}' for c, v in sorted(mores.items()))}), {untold} not refused; {drawn}")
    else:
        print(f"mod-gen: {a.count} programs with publicized modules from seed {a.seed} on {', '.join(['e1'] + engines)}: {bad} with a disagreement "
              f"({stats.get('invoked publicized', 0)} invocations of publicized modules in the model, {stats.get('access before the definition (fails)', 0)} programs that end where a module is accessed before it is made, {shapes.get('call.publicized', 0)} calls of them through revelations, "
              f"{shapes.get('call.publicized.chained', 0)} in a chain, {count(shapes, 'call.hides')} calls of an indication that hides another, {count(shapes, 'head.publicized')} heads that call them, "
              f"{shapes.get('enc.loop', 0)} loops and {shapes.get('enc.choice', 0)} choices as enclosed clauses, {count(shapes, 'cast.')} access clauses in casts, {shapes.get('call.head-taken.in-routine', 0)} routines whose clause invokes a module their module takes through a head (X208; {shapes.get('call.head-taken.run', 0)} programs invoke one), {shapes.get('op.applied', 0)} formulas of publicized operators); {texts + misplaced + sum(mores.values())} texts that must be refused ({misplaced} with PUB where nothing is publicized{''.join(f', {v} {c}' for c, v in sorted(mores.items()))}), {unrefused + untold} not refused; {drawn}")
    if a.sep:   # (M3) #
        print(f"mod-gen: --sep: {a.count - unseparable[0]} of {a.count} programs compiled against the interfaces of the packets, {unseparable[0]} not separable (E-MOD-14)")
        if unseparable[0] * 10 > a.count: print("MOD FAIL --sep: more than a tenth of the programs are not separable"); bad += 1
    sys.exit(1 if bad or unrefused or untold else 0)

def first_difference(expect, got):
    e = expect.splitlines(); g = got.splitlines()
    for i in range(max(len(e), len(g))):
        x = e[i] if i < len(e) else "(the end)"; y = g[i] if i < len(g) else "(the end)"
        if x != y: return f"line {i + 1}: the model has {x!r}, the engine {y!r}"
    return "the same lines, another ending"

if __name__ == "__main__":
    main()
