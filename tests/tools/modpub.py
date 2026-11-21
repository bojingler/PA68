"""Generated programs in which modules publicize modules: the generator, the renderer and the model that
tests/tools/mod-gen.py runs as its kind `publicized`.

A program declares modules in its ranges and in one or two packets of its own.  A module declares modules in its
prelude, to four levels, most of them publicized (`PUB MODULE`), many under an indication that a module of a range
around or another publicized module has too.  Modules publicize identifiers and modes: structures of two fields in
one order or the other, so that a mode taken from the wrong module shows in a value.  Heads call siblings, the module
around, modules of the ranges around and publicized modules, with and without PUB.  Access clauses call what is seen
where they stand, in one revelation or a chain of two, around a closed clause, a loop or a choice, as a statement or
for a value, in preludes, postludes and routines, textually before the declaration too.

What a program prints is worked out by an interpreter of its tree that follows Companion M (spec/modules.md) and
never asks an engine:
  - a module call names the module of the nearest range around the call; a revelation is one range around its
    enclosed clause (around the prelude and the postlude, for the head of a module text) and reveals what its modules
    publicize: identifiers, modes, modules, and what their heads call with PUB; the calls of a revelation are
    resolved outside it; a declaration is seen in the whole of its range;
  - a publicized module is a module of the invocation of the module whose prelude declares it; an access clause
    invokes, heads first and in textual order, what is not invoked in its nest (its own text, the heads of its text,
    the access clauses around); every invocation elaborates the text anew in the environ of the declaration; the
    postludes are elaborated in inverse order when the enclosed clause has yielded.
Operands are taken left to right.

`mutant (g, p)` gives a program once more with PUB taken from a publicized module of a unique indication that is
called through a revelation: a text that must be refused (E-MOD-2 for a module of that declaration).

Options (mod-gen.py --opts): nopk (no packet modules), noearly (no access before the declaration), nohide (every
indication of its own), nohead (no heads)."""
import random, sys
sys.setrecursionlimit(20000)

MNAMES = ["Alpha", "Beta", "Gamma", "Delta", "Kappa", "Sigma"]
DNAMES = ["Pair", "Duo", "Twin"]

class Mod:
    def __init__(s, uid, name, parent, pub):
        s.uid = uid; s.name = name; s.parent = parent; s.pub = pub
        s.head = []; s.pubids = []; s.modes = []; s.groups = []; s.items = None; s.post = []
        s.early = False; s.declared = False; s.gi = 0; s.seq = None; s.end = None
        s.sframe = None; s.hframe = None; s.chain = None; s.packet = False; s.lex = parent; s.inside = None
    def path(s):
        out = []; p = s
        while p is not None: out.append(p); p = p.lex
        return out[::-1]
    def ancestors(s):
        out = set(); p = s.parent
        while p is not None: out.add(p.uid); p = p.parent
        return out

class SF:
    def __init__(s, kind): s.kind = kind; s.ids = {}; s.modes = {}; s.mods = {}

class Ctx:
    def __init__(s, **kw): s.__dict__.update(kw)
    def but(s, **kw): d = dict(s.__dict__); d.update(kw); return Ctx(**d)

class Gen:
    def __init__(s, seed, opts=()):
        s.r = random.Random(seed); s.seed = seed; s.opts = set(opts); s.k = 0; s.uid = 0; s.seqn = 0
        s.shapes = {}; s.calls = []; s.all = []; s.acc_budget = 16
    def note(s, x): s.shapes[x] = s.shapes.get(x, 0) + 1
    def idn(s, p): s.k += 1; return f"{p}{s.k}"
    def uname(s):
        s.k += 1; n = s.k; t = ""
        while True:
            t = chr(97 + n % 26) + t; n //= 26
            if n == 0: break
        return "Zq" + t
    # ---- what is visible
    def vis_mods(s, c):
        out = {}
        for f in reversed(c.chain):
            for n, m in f.mods.items():
                if n not in out: out[n] = (m, f.kind == "rev", f)
        return out
    def hidden_count(s, c, name):
        return sum(1 for f in c.chain if name in f.mods)
    def vis_ids(s, c, kinds):
        out = []
        for f in c.chain:
            for n, k in f.ids.items():
                if k in kinds: out.append(n)
        return out
    def vis_modes(s, c):
        out = {}
        for f in reversed(c.chain):
            for n, v in f.modes.items():
                if n not in out: out[n] = v
        return out
    def closure(s, m):
        seen = set(); st = [m]
        while st:
            x = st.pop()
            for (_, _, h) in x.head:
                if h.uid not in seen: seen.add(h.uid); st.append(h)
        return seen
    def rev_frame(s, decls):
        """the range a revelation of these modules opens; None where two declarations of one bold word meet"""
        f = SF("rev"); seen = set(); ok = [True]
        def add(m):
            if m.uid in seen: return
            seen.add(m.uid)
            for (k, n) in m.pubids: f.ids[n] = k
            for (n, fl, pub) in m.modes:
                if pub:
                    if n in f.modes and f.modes[n][1] != m.uid: ok[0] = False
                    f.modes[n] = (fl, m.uid)
            for (pub, ms) in m.groups:
                if pub:
                    for x in ms:
                        if x.name in f.mods and f.mods[x.name] is not x: ok[0] = False
                        f.mods[x.name] = x
            for (pub, _, h) in m.head:
                if pub: add(h)
        for m in decls: add(m)
        return f if ok[0] else None
    def callable(s, c, m, via):
        if m.uid in c.inside: return False
        if s.closure(m) & c.inside: return False
        if not (via or m.early or m.declared): return False
        if c.cur is not None and not s.before(m, c.cur): return False
        return True
    def before(s, m, a):
        """m may be accessed from the text of a: a descendant of a in the text, or before it in the order of the texts"""
        pm = m.path(); pa = a.path(); i = 0
        while i < len(pm) and i < len(pa) and pm[i] is pa[i]: i += 1
        if i == len(pa): return True
        if i == len(pm): return False
        return pm[i].seq is not None and pa[i].seq is not None and pm[i].seq < pa[i].seq
    # ---- signatures
    def make_groups(s, frame, depth, parent, ngroups, taken, lex=None):
        groups = []
        for gi in range(ngroups):
            ms = []
            for _ in range(1 if s.r.random() < 0.65 else 2):
                if "nohide" not in s.opts and s.r.random() < 0.6:
                    cand = [n for n in MNAMES if n not in taken]
                    name = s.r.choice(cand) if cand else s.uname()
                else: name = s.uname()
                taken.add(name)
                s.uid += 1; m = Mod(s.uid, name, parent, False); m.gi = gi; s.all.append(m); m.lex = parent if parent is not None else lex
                m.early = "noearly" not in s.opts and s.r.random() < 0.4
                for _ in range(s.r.randint(1, 3)):
                    k = s.r.choice(["var", "const", "proc", "proc"]); m.pubids.append((k, s.idn(k[0])))
                dn = set()
                for _ in range(s.r.choice([0, 0, 1, 1, 2])):
                    n = s.r.choice(DNAMES)
                    if n not in dn: dn.add(n); m.modes.append((n, s.r.randint(0, 1), s.r.random() < 0.75))
                m.sframe = SF("own")
                for (n, fl, pub) in m.modes: m.sframe.modes[n] = (fl, m.uid)
                if depth < 3:
                    ng = s.r.choice([0, 1, 1, 2] if depth < 2 else [0, 0, 1])
                    m.groups = s.make_groups(m.sframe, depth + 1, m, ng, set())
                ms.append(m); frame.mods[name] = m
            pub = parent is not None and s.r.random() < 0.75
            for m in ms: m.pub = pub
            groups.append((pub, ms))
        return groups
    def decide_heads(s, c, groups, frame, parent):
        ms = [m for (_, g) in groups for m in g]
        early = [m for m in ms if m.early]; s.r.shuffle(early)
        late = [m for m in ms if not m.early]
        late.sort(key=lambda m: (m.gi, s.r.random()))
        for m in early + late:
            s.seqn += 1; m.seq = s.seqn; m.chain = c.chain; m.inside = c.inside | {m.uid}
            vis = s.vis_mods(c); cands = []
            for n, (x, via, f) in vis.items():
                if x is m: continue
                if f is frame:
                    if x.seq is not None and (x.early or (not m.early and x.gi <= m.gi)): cands.append((n, x, via, 2 if parent is None else 7))
                elif parent is not None and x is parent: cands.append((n, x, via, 3))
                elif x.uid not in c.inside and x.seq is not None and (via or x.early or x.declared) and s.before(x, m): cands.append((n, x, via, 5 if via else 1))
            head = []
            if cands and "nohead" not in s.opts and s.r.random() < 0.6:
                for _ in range(s.r.choice([1, 1, 2, 3])):
                    tot = sum(w for (_, _, _, w) in cands); t = s.r.random() * tot
                    for (n, x, via, w) in cands:
                        t -= w
                        if t <= 0: break
                    if any(h is x for (_, _, h) in head): continue
                    new = head + [(s.r.random() < 0.5, n, x)]
                    if s.rev_frame([h for (_, _, h) in new]) is None: continue
                    m.head = new
                    if s.rev_frame([m]) is None: m.head = head; s.note("avoided.clash-with-own"); continue
                    head = new
                    s.note("head." + ("publicized" if via else "parent" if x is parent else "sibling" if w in (2, 7) else "outer") + (".PUB" if head[-1][0] else ""))
                    if w in (2, 7) and not x.pub and m.pub: s.note("head.private-sibling-of-publicized")
                    if w in (2, 7) and x.pub and m.pub: s.note("head.publicized-sibling-of-publicized")
                    if via: s.calls.append((x.uid, x.parent is not None and x.parent.uid not in c.inside))   # (from outside the text of the module that publicizes it)
            m.head = head
            m.hframe = s.rev_frame([h for (_, _, h) in head])
            cm = Ctx(chain=c.chain + [m.hframe, m.sframe], inside=c.inside | {m.uid}, cur=m)
            s.decide_heads(cm, m.groups, m.sframe, m)
            s.seqn += 1; m.end = s.seqn
    # ---- texts
    def module_text(s, m):
        c = Ctx(chain=m.chain + [m.hframe, m.sframe], inside=frozenset(m.inside), cur=m, place="prelude", rec=None)
        priv = [("priv", s.r.choice(["var", "const", "proc"])) for _ in range(s.r.randint(0, 2))]
        slots = [("g", gi) for gi in range(len(m.groups))] + [("pub", i) for i in range(len(m.pubids))] + priv + [("stmt",)] * s.r.randint(1, 3)
        m.items = s.range_items(c, m.sframe, m.groups, slots, m, 2)
        cp = c.but(place="postlude")
        if s.r.random() < 0.6:
            m.post = [("print", "-" + m.name, s.expr(cp, 1))]
            if s.r.random() < 0.25: m.post.append(s.stmt(cp, 1))
    def range_items(s, c, frame, groups, slots, m, d):
        for (_, ms) in groups:
            for x in ms:
                if x.early: s.module_text(x)
        s.r.shuffle(slots); items = []
        gs = [i for i, sl in enumerate(slots) if sl[0] == "g"]
        for k, i in enumerate(gs): slots[i] = ("g", k)   # the groups stand in their order
        for sl in slots:
            if sl[0] == "g":
                pub, ms = groups[sl[1]]
                for x in ms: x.declared = True
                for x in ms:
                    if not x.early: s.module_text(x)
                items.append(("mods", pub, ms))
            elif sl[0] in ("pub", "priv"):
                if sl[0] == "pub": kind, name = m.pubids[sl[1]]; pub = True
                else: kind = sl[1]; name = s.idn(kind[0]); pub = False
                if kind == "proc":
                    par = s.idn("k"); pf = SF("own"); pf.ids[par] = "const"
                    rec = s.r.random() < 0.2
                    cb = c.but(chain=c.chain + [pf], place="routine")
                    if rec:
                        body = ("rec", par, s.expr(cb.but(rec=(name, par)), d), s.expr(cb, 1)); frame.ids[name] = "rproc"
                    else:
                        body = s.expr(cb, d); frame.ids[name] = "proc"
                    items.append(("proc", pub, name, par, body))
                else:
                    e = s.expr(c, d); frame.ids[name] = kind; items.append((kind, pub, name, e))
            else: items.append(("stmt", s.stmt(c, d)))
        for (n, (fl, uid)) in frame.modes.items():
            pub = True
            if m is not None: pub = [p for (x, f, p) in m.modes if x == n][0]
            items.insert(s.r.randint(0, len(items)), ("mode", pub, n, fl))
        return items
    def block(s, c, d, value, top=False):
        frame = SF("own"); cb = c.but(chain=c.chain + [frame])
        for _ in range(s.r.choice([0, 0, 1])):
            n = s.r.choice(DNAMES)
            if n not in frame.modes: s.uid += 1; frame.modes[n] = (s.r.randint(0, 1), -s.uid)
        ng = s.r.choice([2, 2, 3]) if top else (s.r.choice([0, 0, 0, 1]) if d > 0 else 0)
        groups = s.make_groups(frame, 0 if top else 2, None, ng, set(), c.cur)
        s.decide_heads(cb, groups, frame, None)
        slots = [("g", gi) for gi in range(len(groups))] + [("priv", s.r.choice(["var", "const", "proc"])) for _ in range(s.r.randint(0, 3 if top else 1))]
        slots += [("stmt",)] * (s.r.randint(3, 6) if top else s.r.randint(0, 2))
        items = s.range_items(cb, frame, groups, slots, None, d)
        final = s.expr(cb, d) if value else None
        if not value and (not items or items[-1][0] != "stmt"): items.append(("stmt", s.stmt(cb, 0)))
        return ("block", items, final, [m for (_, g) in groups for m in g], dict(frame.modes))
    def leaf(s, c):
        ids = s.vis_ids(c, ("var", "const"))
        if ids and s.r.random() < 0.7: return ("id", s.r.choice(ids[-8:]) if s.r.random() < 0.7 else s.r.choice(ids))
        return ("const", s.r.randint(0, 9))
    def expr(s, c, d):
        r = s.r.random()
        if d <= 0 or r < 0.2: return s.leaf(c)
        if r < 0.36: return ("bin", s.r.choice("++-"), s.expr(c, d - 1), s.expr(c, d - 1))
        if r < 0.52:
            ps = s.vis_ids(c, ("proc",)); rs = s.vis_ids(c, ("rproc",))
            if rs and s.r.random() < 0.3: return ("call", s.r.choice(rs), ("const", s.r.randint(0, 2)))
            if ps: return ("call", s.r.choice(ps[-6:]) if s.r.random() < 0.7 else s.r.choice(ps), s.expr(c, d - 1))
            return s.leaf(c)
        if r < 0.58:
            vs = s.vis_ids(c, ("var",))
            if vs: return ("inc", s.r.choice(vs), s.expr(c, d - 1))
            return s.leaf(c)
        if r < 0.66:
            ms = s.vis_modes(c)
            if ms: return ("pair", s.r.choice(sorted(ms)), s.expr(c, d - 1), s.leaf(c))
            return s.leaf(c)
        if r < 0.72 and c.rec: return ("bin", "+", ("self", c.rec[0], c.rec[1]), s.leaf(c))
        a = s.access(c, d, True)
        return a if a else s.leaf(c)
    def access(s, c, d, value):
        if s.acc_budget <= 0: return None
        c1 = c; revs = []
        for depth in range(2 if s.r.random() < 0.3 else 1):
            vis = s.vis_mods(c1)
            cands = [(n, x, via) for n, (x, via, f) in vis.items() if s.callable(c1, x, via)]
            if not cands: break
            pick = []
            for _ in range(s.r.choice([1, 1, 1, 2, 3])):
                ws = [(8 if via else 1) for (_, _, via) in cands]
                (n, x, via) = s.r.choices(cands, ws)[0]
                if any(p[1] is x for p in pick): continue
                if s.rev_frame([p[1] for p in pick] + [x]) is None: s.note("avoided.clash"); continue
                pick.append((n, x, via))
            if not pick: break
            f = s.rev_frame([p[1] for p in pick])
            for (n, x, via) in pick:
                s.calls.append((x.uid, via and x.parent is not None and x.parent.uid not in c1.inside))
                if via:
                    s.note("call.publicized"); s.note("call.publicized.in-" + c.place)
                    if depth == 1: s.note("call.publicized.chained")
                    if x.parent is not None and x.parent.pub: s.note("call.publicized-of-publicized")
                    if x.head: s.note("call.publicized.with-head")
                if not via and x.early and not x.declared: s.note("call.before-declaration")
                if s.hidden_count(c1, n) > 1: s.note("call.hides" + (".by-publicized" if via else ".by-own"))
                if x.packet: s.note("call.packet")
            revs.append([n for (n, _, _) in pick]); c1 = c1.but(chain=c1.chain + [f])
        if not revs: return None
        s.acc_budget -= 1
        k = s.r.random()
        if k < 0.6: enc = ("blk", s.block(c1, d - 1, value)); s.note("enc.closed")
        elif k < 0.8 and not value: enc = ("loop", s.r.randint(1, 3), s.block(c1, d - 1, False)); s.note("enc.loop")
        elif k < 0.8: enc = ("blk", s.block(c1, d - 1, value)); s.note("enc.closed")
        else: enc = ("cond", s.expr(c1, 1), s.block(c1, d - 1, value), s.block(c1, d - 1, value)); s.note("enc.choice")
        return ("acc", revs, enc)
    def stmt(s, c, d):
        r = s.r.random()
        if d <= 0 or r < 0.35: return ("print", s.idn("t"), s.expr(c, d))
        if r < 0.45:
            vs = s.vis_ids(c, ("var",))
            if vs: return ("asg", s.r.choice(vs), s.expr(c, d))
        if r < 0.55: return ("loop", s.r.randint(1, 3), s.block(c, d - 1, False))
        if r < 0.62: return ("if", s.expr(c, 1), s.block(c, d - 1, False), s.block(c, d - 1, False))
        a = s.access(c, d, False)
        return a if a else ("print", s.idn("t"), s.expr(c, d))
    def program(s):
        g = SF("own"); s.packets = []
        if "nopk" not in s.opts and s.r.random() < 0.65:
            for i in range(s.r.choice([1, 1, 2])):
                name = "Pk" + "".join(chr(97 + int(ch)) for ch in str(s.seed)) + "xyz"[i]
                s.uid += 1; m = Mod(s.uid, name, None, False); m.packet = True; m.early = True; m.declared = True; s.all.append(m)
                for _ in range(s.r.randint(1, 3)):
                    k = s.r.choice(["var", "const", "proc", "proc"]); m.pubids.append((k, s.idn(k[0])))
                if s.r.random() < 0.5: m.modes.append((s.r.choice(DNAMES), s.r.randint(0, 1), True))
                m.sframe = SF("own")
                for (n, fl, pub) in m.modes: m.sframe.modes[n] = (fl, m.uid)
                m.groups = s.make_groups(m.sframe, 1, m, s.r.choice([1, 1, 2]), set())
                s.seqn += 1; m.seq = s.seqn; m.chain = [g]; m.inside = frozenset({m.uid})
                if s.packets and s.r.random() < 0.6:
                    m.head = [(s.r.random() < 0.5, s.packets[0].name, s.packets[0])]
                    if s.rev_frame([m]) is None: m.head = [(False, s.packets[0].name, s.packets[0])]
                m.hframe = s.rev_frame([h for (_, _, h) in m.head])
                s.decide_heads(Ctx(chain=[g, m.hframe, m.sframe], inside=frozenset({m.uid}), cur=m), m.groups, m.sframe, m)
                s.seqn += 1; m.end = s.seqn
                g.mods[name] = m; s.packets.append(m)
            for m in s.packets: s.module_text(m)
        c = Ctx(chain=[g], inside=frozenset(), cur=None, place="program", rec=None)
        around = []
        if s.packets and s.r.random() < 0.5:
            around = [m for m in s.packets if s.r.random() < 0.8] or [s.packets[0]]
            f = s.rev_frame(around)
            if f is None: around = around[:1]; f = s.rev_frame(around)
            c = c.but(chain=[g, f]); s.note("program.in-access-of-packet")
        return (around, s.block(c, 3, False, top=True))

class Render:
    def __init__(s, depub=None, pubify=None): s.depub = depub; s.pubify = pubify   # (pubify: the module whose group gets a PUB it may not have: X118)
    def expr(s, e):
        k = e[0]
        if k == "const": return str(e[1])
        if k == "id": return e[1]
        if k == "bin": return f"({s.expr(e[2])} {e[1]} {s.expr(e[3])})"
        if k == "call": return f"{e[1]} ({s.expr(e[2])})"
        if k == "self": return f"{e[1]} ({e[2]} - 1)"
        if k == "inc": return f"({e[1]} +:= {s.expr(e[2])})"
        if k == "pair": return f"({e[1]} zz = ({s.expr(e[2])}, {s.expr(e[3])}); a OF zz * 3 + b OF zz)"
        if k == "acc": return s.acc(e)
        raise ValueError(k)
    def acc(s, e):
        t = " ".join("ACCESS " + ", ".join(r) for r in e[1]); enc = e[2]
        if enc[0] == "blk": return f"{t} {s.block(enc[1])}"
        if enc[0] == "loop": return f"{t} TO {enc[1]} DO {s.block(enc[2], False)} OD"
        return f"{t} IF {s.expr(enc[1])} > 0 THEN {s.block(enc[2], False)} ELSE {s.block(enc[3], False)} FI"
    def stmt(s, x):
        k = x[0]
        if k == "print": return f'print (("{x[1]} ", whole ({s.expr(x[2])}, 0), new_line))'
        if k == "asg": return f"{x[1]} := {s.expr(x[2])}"
        if k == "loop": return f"TO {x[1]} DO {s.block(x[2], False)} OD"
        if k == "if": return f"IF {s.expr(x[1])} > 0 THEN {s.block(x[2], False)} ELSE {s.block(x[3], False)} FI"
        if k == "acc": return s.acc(x)
        raise ValueError(k)
    def mdef(s, m):
        h = ("ACCESS " + ", ".join(("PUB " if p else "") + n for (p, n, _) in m.head) + " ") if m.head else ""
        t = f"{m.name} = {h}DEF " + ";\n ".join(s.item(i, True) for i in m.items)
        if m.post: t += "\n POSTLUDE " + "; ".join(s.stmt(x) for x in m.post)
        return t + " FED"
    def item(s, i, inmod):
        k = i[0]
        if k == "mods":
            pub = (i[1] and not any(m.uid == s.depub for m in i[2])) or any(m.uid == s.pubify for m in i[2])
            return ("PUB " if pub else "") + "MODULE " + ",\n   ".join(s.mdef(m) for m in i[2])
        if k == "stmt": return s.stmt(i[1])
        p = "PUB " if (inmod and i[1]) else ""
        if k == "var": return f"{p}INT {i[2]} := {s.expr(i[3])}"
        if k == "const": return f"{p}INT {i[2]} = {s.expr(i[3])}"
        if k == "proc":
            b = i[4]
            if b[0] == "rec": return f"{p}PROC {i[2]} = (INT {i[3]}) INT: IF {b[1]} > 0 THEN {s.expr(b[2])} ELSE {s.expr(b[3])} FI"
            return f"{p}PROC {i[2]} = (INT {i[3]}) INT: {s.expr(b)}"
        if k == "mode": return f"{p}MODE {i[2]} = STRUCT (" + ("INT a, INT b" if i[3] == 0 else "INT b, INT a") + ")"
        raise ValueError(k)
    def block(s, b, paren=True):
        parts = [s.item(i, False) for i in b[1]]
        if b[2] is not None: parts.append(s.expr(b[2]))
        t = ";\n".join(parts)
        return f"({t})" if paren else t
    def program(s, p):
        around, b = p
        t = "BEGIN\n" + s.block(b, False) + "\nEND\n"
        return ("ACCESS " + ", ".join(m.name for m in around) + "\n" + t) if around else t

# ---------------------------------------------------------------------------------------------------------- the model
class Budget(Exception): pass
class Fr:
    def __init__(s, parent): s.parent = parent; s.vars = {}; s.modes = {}; s.mods = {}; s.invoked = {}
class Inv:
    def __init__(s, m): s.m = m; s.frame = None; s.heads = []

class Model:
    def __init__(s): s.lines = []; s.ticks = 0; s.stats = {}
    def tick(s):
        s.ticks += 1
        if s.ticks > 60000 or len(s.lines) > 300: raise Budget()
    def val(s, v):
        if abs(v) > 10 ** 12: raise Budget()
        return v
    def find(s, env, table, name):
        f = env
        while f is not None:
            t = getattr(f, table)
            if name in t: return t[name]
            f = f.parent
        raise KeyError(f"{table} {name}")
    def find_inv(s, env, key):
        f = env
        while f is not None:
            if key in f.invoked: return f.invoked[key]
            f = f.parent
        return None
    def reveal(s, fr, inv, seen=None):
        seen = seen if seen is not None else set()
        if id(inv) in seen: return
        seen.add(id(inv)); m = inv.m
        for (k, n) in m.pubids:
            if n in inv.frame.vars: fr.vars[n] = inv.frame.vars[n]
        for (n, fl, pub) in m.modes:
            if pub:
                if n in fr.modes and fr.modes[n][1] != m.uid: raise KeyError("clash mode " + n)
                fr.modes[n] = (fl, m.uid)
        for (pub, ms) in m.groups:
            if pub:
                for x in ms:
                    if x.name in fr.mods and (fr.mods[x.name][0] is not x or fr.mods[x.name][1] is not inv.frame): raise KeyError("clash module " + x.name)
                    fr.mods[x.name] = (x, inv.frame)
        for (pub, hinv) in inv.heads:
            if pub: s.reveal(fr, hinv, seen)
    def mark(s, fr, inv):
        fr.invoked[(inv.m.uid, id(inv.env))] = inv
        for (_, h) in inv.heads: s.mark(fr, h)
    def need(s, mv, nest, R, made):
        m, env = mv; key = (m.uid, id(env))
        inv = s.find_inv(nest, key) or R.invoked.get(key)
        if inv is not None: s.stats["shared"] = s.stats.get("shared", 0) + 1; return inv
        inv = Inv(m); inv.env = env
        for (pub, hn, _) in m.head:
            inv.heads.append((pub, s.need(s.find(env, "mods", hn), nest, R, made)))
        H = Fr(env)
        for (_, h) in inv.heads: s.reveal(H, h); s.mark(H, h)
        F = Fr(H); inv.frame = F; F.invoked[key] = inv
        s.stats["invoked"] = s.stats.get("invoked", 0) + 1
        if m.pub: s.stats["invoked publicized"] = s.stats.get("invoked publicized", 0) + 1
        s.items(m.items, F, [x for (_, g) in m.groups for x in g], {n: (fl, m.uid) for (n, fl, _) in m.modes})
        R.invoked[key] = inv; made.append(inv)
        return inv
    def access(s, e, env):
        revs, enc = e[1], e[2]
        def go(i, env):
            if i == len(revs):
                if enc[0] == "blk": return s.block(enc[1], env)
                if enc[0] == "loop":
                    for _ in range(enc[1]): s.block(enc[2], env)
                    return None
                return s.block(enc[2] if s.expr(enc[1], env) > 0 else enc[3], env)
            R = Fr(env); made = []
            for n in revs[i]:
                inv = s.need(s.find(env, "mods", n), env, R, made); s.reveal(R, inv)
            v = go(i + 1, R)
            for inv in reversed(made):
                for st in inv.m.post: s.stmt(st, inv.frame)
            return v
        return go(0, env)
    def items(s, items, fr, mods, modes):
        for x in mods: fr.mods[x.name] = (x, fr)
        fr.modes.update(modes)
        for i in items:
            k = i[0]
            if k == "stmt": s.stmt(i[1], fr)
            elif k == "var": fr.vars[i[2]] = ["var", s.expr(i[3], fr)]
            elif k == "const": fr.vars[i[2]] = ["const", s.expr(i[3], fr)]
            elif k == "proc": fr.vars[i[2]] = ["proc", i, fr]
    def block(s, b, env):
        fr = Fr(env); s.items(b[1], fr, b[3], b[4])
        return s.expr(b[2], fr) if b[2] is not None else None
    def expr(s, e, env):
        s.tick(); k = e[0]
        if k == "const": return e[1]
        if k == "id": return s.find(env, "vars", e[1])[1]
        if k == "bin":
            a = s.expr(e[2], env); b = s.expr(e[3], env); return s.val(a + b if e[1] == "+" else a - b)
        if k in ("call", "self"):
            p = s.find(env, "vars", e[1])
            arg = s.expr(e[2], env) if k == "call" else s.find(env, "vars", e[2])[1] - 1
            _, i, penv = p; fr = Fr(penv); fr.vars[i[3]] = ["const", arg]; b = i[4]
            if b[0] == "rec": return s.expr(b[2] if arg > 0 else b[3], fr)
            return s.expr(b, fr)
        if k == "inc":
            v = s.expr(e[2], env); cell = s.find(env, "vars", e[1]); cell[1] = s.val(cell[1] + v); return cell[1]
        if k == "pair":
            fl = s.find(env, "modes", e[1])[0]; x = s.expr(e[2], env); y = s.expr(e[3], env)
            return s.val(x * 3 + y if fl == 0 else y * 3 + x)
        if k == "acc": return s.access(e, env)
        raise ValueError(k)
    def stmt(s, x, env):
        s.tick(); k = x[0]
        if k == "print": s.lines.append(f"{x[1]} {s.expr(x[2], env)}")
        elif k == "asg":
            v = s.expr(x[2], env); s.find(env, "vars", x[1])[1] = v
        elif k == "loop":
            for _ in range(x[1]): s.block(x[2], env)
        elif k == "if": s.block(x[2] if s.expr(x[1], env) > 0 else x[3], env)
        elif k == "acc": s.access(x, env)
        else: raise ValueError(k)
    def run(s, g, p):
        G = Fr(None)
        for m in g.packets: G.mods[m.name] = (m, G)
        around, b = p
        if around: s.access(("acc", [[m.name for m in around]], ("blk", b)), G)
        else: s.block(b, G)
        return "".join(l + "\n" for l in s.lines)

def make(seed, opts=()):
    for attempt in range(200):
        g = Gen(seed * 1000 + attempt, opts); g.seed = seed
        p = g.program()
        mo = Model()
        try: exp = mo.run(g, p)
        except (Budget, RecursionError): continue   # (a recursion deeper than this interpreter goes is beyond the budget too: it came before the steps ran out)
        if mo.stats.get("invoked publicized", 0) < 2 or len(mo.lines) < 3: continue
        return g, p, exp, mo
    raise SystemExit(f"no program for seed {seed}")

def mutant(g, p):
    """the program p of g with PUB taken from a publicized module of a unique indication that is called through a
    revelation, and the indications of that declaration; None where the program has no such module"""
    names = {}
    for m in g.all: names[m.name] = names.get(m.name, 0) + 1
    via = {u for (u, v) in g.calls if v}
    cand = [m for m in g.all if m.pub and m.uid in via and names[m.name] == 1 and not m.path()[0].packet]   # (in the program's own text)
    if not cand: return None
    m = g.r.choice(cand); text = Render(depub=m.uid).program(p)
    assert text != Render().program(p), "the mutant does not differ"
    return text, [x.name for (pb, ms) in m.parent.groups if any(y is m for y in ms) for x in ms]

def misplaced(g, p):
    """(X118) the program p of g with PUB before the declaration of a module that a block of the program's own text
    declares, outside every module: nothing is publicized there (E-MOD-7); None where the program has no such module"""
    cand = [m for m in g.all if m.parent is None and not m.path()[0].packet]
    if not cand: return None
    m = g.r.choice(cand); text = Render(pubify=m.uid).program(p)
    assert text != Render().program(p), "the text with PUB does not differ"
    return text
