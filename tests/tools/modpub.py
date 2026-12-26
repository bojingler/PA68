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
    postludes are elaborated in inverse order when the enclosed clause has yielded;
  - (X153; D80 as the owner extended it) a module declared in a range (a serial clause, a module's prelude) is made where
    its definition is elaborated: an access clause that names it before that, and does not find it invoked, fails
    (F-undefined-value) and ends the program; (X167) so does one that invokes it through the head of a module it
    invokes (LB 3.6.2.b), tested before anything is invoked, behind the module whose head calls it.
Operands are taken left to right.

`mutant (g, p)` gives a program once more with PUB taken from a publicized module of a unique indication that is
called through a revelation: a text that must be refused (E-MOD-2 for a module of that declaration).

(V12) In half the programs modules publicize operators with their priorities as well, each under a bold word of its own
(PUB PRIO Mx... = p; PUB OP Mx... = (INT a, INT b) INT: a * k + b), and serial clauses declare an operator and priority
of such a word, which a revelation inside hides; formulas (x OP l + r) apply them, so that the value shows which
declaration and which priority were taken (the model follows the ranges as for modes).  All of it is made by a second
random stream, so a program without it keeps its text.  `mutants (g, p, seed)` gives the texts of a program that must be
refused with their codes: clashes in one revelation (E-MOD-3), an operator whose priority is not publicized (E-SYN-30),
a cycle of heads (E-MOD-8).

(X258) Every third access clause of a program is the clause of a cast, INT for a value and VOID for a statement;
nothing is drawn for it, and the model needs nothing.

Options (mod-gen.py --opts): nopk (no packet modules), noearly (no access before the declaration), nohide (every
indication of its own), nohead (no heads), noop (no operators)."""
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
    def __init__(s, kind): s.kind = kind; s.ids = {}; s.modes = {}; s.mods = {}; s.ops = {}

class Ctx:
    def __init__(s, **kw): s.__dict__.update(kw)
    def but(s, **kw): d = dict(s.__dict__); d.update(kw); return Ctx(**d)

class Gen:
    def __init__(s, seed, opts=()):
        s.r = random.Random(seed); s.seed = seed; s.opts = set(opts); s.k = 0; s.uid = 0; s.seqn = 0
        s.shapes = {}; s.calls = []; s.all = []; s.acc_budget = 16
        # (V12) the second stream: operators with priorities that modules publicize (and that serial clauses declare under
        #  their bold words, which a revelation hides), applied in formulas whose value shows the priority and the
        #  declaration taken.  Every decision about them is this stream's, so a program without them keeps its text
        s.r2 = random.Random(seed * 7919 + 23); s.v12 = "noop" not in s.opts and s.r2.random() < 0.5; s.replaced = 0
        s.opuses = []; s.reveals = []; s.siblings = []; s.blockops = set(); s.hidable = []
        s.taken = []; s.run_clause = None   # (X208) the modules head_taken gave a routine, in the order of their texts; the clause that invokes one
        s.reveal_calls = []   # (X218) beside reveals: the call of each module of the revelation, (indication, frames outer first)
    def note(s, x): s.shapes[x] = s.shapes.get(x, 0) + 1
    def opname(s, uid):
        t = ""; n = uid
        while True:
            t = chr(97 + n % 26) + t; n //= 26
            if n == 0: return "Mx" + t
    def give_op(s, m):
        """(V12) an operator of module m with its priority (its own bold word: no two modules of a revelation clash), most of
        them publicized, with the priority publicized with it"""
        m.ops = []
        if s.v12 and s.r2.random() < 0.5:
            m.ops.append((s.opname(m.uid), s.r2.choice([2, 3, 7, 8]), s.r2.randint(2, 9), s.r2.random() < 0.85)); s.replaced += 1
            m.sframe.ops[m.ops[0][0]] = (m.ops[0][1], m.ops[0][2], m.uid)
    def op_items(s, ops):
        return [x for (n, prio, k, pub) in ops for x in (("prio", pub, n, prio), ("op", pub, n, k, prio))]
    def vis_ops(s, c):
        out = {}
        for f in reversed(c.chain):
            for n, v in f.ops.items():
                if n not in out: out[n] = (v, f.kind == "rev")
        return out
    def opwrap(s, c, x):
        """(V12) a leaf that the main stream made, or a formula (x OP l + r) of a visible operator in which it stands"""
        if not s.v12: return x
        ops = s.vis_ops(c)
        if not ops or s.r2.random() >= 0.2: return x
        n = s.r2.choice(sorted(ops)); (prio, k, uid), via = ops[n]
        s.opuses.append((n, uid, via and uid not in c.inside)); s.note("op.applied" + (".revealed" if via else "")); s.replaced += 1
        return ("opf", n, x, ("const", s.r2.randint(0, 9)), ("const", s.r2.randint(0, 9)))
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
            for (n, prio, k, pub) in getattr(m, "ops", []):
                if pub: f.ops[n] = (prio, k, m.uid)   # (V12: a bold word of the module's own, no clash)
            for (pub, _, h) in m.head:
                if pub: add(h)
        for m in decls: add(m)
        f.srcs = seen; f.built = []   # (X218) the modules whose publications this range holds; the calls that made it
        return f if ok[0] else None
    def keeps(s, a, b, name):
        """(X218) whether some revelation of a and b still names both where a module of that indication is added to b's
        prelude with PUB.  A call is identified in the frames of its chain, nearest first (LB 3.6.1.a, d: a module call is
        identified in the nest outside its revelation, and a revelation is a range of that nest; 4.9.1.c for a head); the
        new module is seen in b's own range and in every frame of a revelation that holds b's publications, and it takes a
        call of its word where such a frame is as near as the module the call names, or nearer.  What a frame of a
        revelation holds is decided by the calls that made it and by the PUB head calls of the modules it holds, so those
        calls are asked too, transitively.  (Seed 3071, program 30: Zqh added to Kappa took the call ACCESS Zqh in the
        head of a module between, the revelation's Kappa then named the inner Kappa, and nothing clashed)"""
        byuid = {m.uid: m for m in s.all}
        def retaken(call):
            n, chain = call
            if n != name: return False
            j = max([i for i, f in enumerate(chain) if name in f.mods] or [0])
            return any(f is b.sframe or (f.kind == "rev" and b.uid in getattr(f, "srcs", ())) for f in chain[j:])
        def names_both(calls):
            seen = set(); work = list(calls)
            while work:
                call = work.pop()
                if id(call) in seen: continue
                seen.add(id(call))
                if retaken(call): return False
                for f in call[1]:
                    if f.kind != "rev": continue
                    work += getattr(f, "built", [])
                    for u in getattr(f, "srcs", ()):
                        work += [hc for (pub, hc) in getattr(byuid.get(u), "headcalls", []) if pub]
            return True
        return any(names_both([rc[a.uid], rc[b.uid]]) for rc in s.reveal_calls if a.uid in rc and b.uid in rc)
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
                s.give_op(m)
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
                    if w in (2, 7): s.siblings.append((m, x))   # (V12: a module whose head calls a module of its frame: a cycle to be made of it)
                    if w in (2, 7) and not x.pub and m.pub: s.note("head.private-sibling-of-publicized")
                    if w in (2, 7) and x.pub and m.pub: s.note("head.publicized-sibling-of-publicized")
                    if via: s.calls.append((x.uid, x.parent is not None and x.parent.uid not in c.inside))   # (from outside the text of the module that publicizes it)
            m.head = head
            m.headcalls = [(pub, (n, c.chain)) for (pub, n, _) in head]   # (X218: the calls of a head are identified around the module)
            m.hframe = s.rev_frame([h for (_, _, h) in head]); m.hframe.built = [call for (_, call) in m.headcalls]
            cm = Ctx(chain=c.chain + [m.hframe, m.sframe], inside=c.inside | {m.uid}, cur=m)
            s.decide_heads(cm, m.groups, m.sframe, m)
            s.seqn += 1; m.end = s.seqn
    # ---- texts
    def module_text(s, m):
        c = Ctx(chain=m.chain + [m.hframe, m.sframe], inside=frozenset(m.inside), cur=m, place="prelude", rec=None)
        priv = [("priv", s.r.choice(["var", "const", "proc"])) for _ in range(s.r.randint(0, 2))]
        slots = [("g", gi) for gi in range(len(m.groups))] + [("pub", i) for i in range(len(m.pubids))] + priv + [("stmt",)] * s.r.randint(1, 3)
        m.items = s.op_items(getattr(m, "ops", [])) + s.range_items(c, m.sframe, m.groups, slots, m, 2)
        m.items += s.head_taken(c, m)   # (X208: no draw)
        cp = c.but(place="postlude")
        if s.r.random() < 0.6:
            m.post = [("print", "-" + m.name, s.expr(cp, 1))]
            if s.r.random() < 0.25: m.post.append(s.stmt(cp, 1))
    def head_taken(s, c, m):
        """(X208) for module m, declared in another module's prelude: a routine of its prelude whose text is an access
        clause of a module x declared outside m whose head calls a module h of another module's prelude that m's text
        does not hold and nothing around invokes (m takes h from whoever invokes m), and a statement that calls it.  The
        first such x in the order of the modules; nothing drawn"""
        if m.parent is None: return []
        around = set(); q = m
        while q is not None: around.add(q.uid); q = q.parent
        nest = set(around)
        for u in list(around):
            for y in s.all:
                if y.uid == u: nest |= s.closure(y)
        cr = c.but(place="routine")
        for n, (x, via, f) in sorted(s.vis_mods(cr).items(), key=lambda kv: kv[1][0].uid):
            if via or x.uid in around or not x.declared or m.uid in {y.uid for y in x.path()} or not s.callable(cr, x, via): continue
            if any(h.parent is not None and h.parent.uid not in around and h.uid not in nest for (_, _, h) in x.head):
                s.note("call.head-taken.in-routine"); s.taken.append(m)
                name, par = f"hq{m.uid}", f"hk{m.uid}"
                acc = ("acc", [[n]], ("blk", ("block", [], ("const", 0), [], {}, {})))
                return [("proc", False, name, par, ("bin", "+", ("id", par), acc)), ("stmt", ("print", f"th{m.uid}", ("call", name, ("const", 1))))]
        return []
    def taken_run(s, c, groups):
        """(X208, the review's F3) the routines of head_taken run only where their module is invoked, and nothing invokes
        such a module by itself: at the end of the program's top block, a clause that invokes the first such module m
        whose module around (O) the block declares and publicizes m, through O (ACCESS O ACCESS m), so that m takes the
        module its routine invokes from the clause's invocation of O; nothing drawn"""
        here = [x for (_, ms) in groups for x in ms]
        vis = s.vis_mods(c)
        for m in s.taken:
            o = m.parent
            if o is None or o not in here or not m.pub or o.name not in vis or vis[o.name][0] is not o or not s.callable(c, o, False): continue
            f = s.rev_frame([o])
            if f is None or f.mods.get(m.name) is not m: continue
            s.note("call.head-taken.run")
            return ("stmt", ("acc", [[o.name], [m.name]], ("blk", ("block", [("stmt", ("print", f"tq{m.uid}", ("const", 0)))], None, [], {}, {}))))
        return None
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
        bops = []
        if s.v12 and s.r2.random() < 0.2:
            names = sorted({n for m in s.all for (n, _, _, _) in getattr(m, "ops", [])})
            if names:
                n = s.r2.choice(names); bops = [(n, s.r2.choice([2, 3, 7, 8]), s.r2.randint(2, 9), True)]
                s.uid += 1; frame.ops[n] = (bops[0][1], bops[0][2], -s.uid); s.blockops.add(n); s.note("op.declared-by-a-serial-clause"); s.replaced += 1
        s.decide_heads(cb, groups, frame, None)
        slots = [("g", gi) for gi in range(len(groups))] + [("priv", s.r.choice(["var", "const", "proc"])) for _ in range(s.r.randint(0, 3 if top else 1))]
        slots += [("stmt",)] * (s.r.randint(3, 6) if top else s.r.randint(0, 2))
        items = s.op_items(bops) + s.range_items(cb, frame, groups, slots, None, d)
        final = s.expr(cb, d) if value else None
        if not value and (not items or items[-1][0] != "stmt"): items.append(("stmt", s.stmt(cb, 0)))
        if top:   # (X208: no draw; make decides on the program without the clause, as before)
            run = s.taken_run(cb, groups)
            if run is not None: items.append(run); s.run_clause = (items, run)
        return ("block", items, final, [m for (_, g) in groups for m in g], dict(frame.modes), dict(frame.ops))
    def leaf(s, c):
        ids = s.vis_ids(c, ("var", "const"))
        if ids and s.r.random() < 0.7: return ("id", s.r.choice(ids[-8:]) if s.r.random() < 0.7 else s.r.choice(ids))
        return ("const", s.r.randint(0, 9))
    def expr(s, c, d):
        r = s.r.random()
        if d <= 0 or r < 0.2: return s.opwrap(c, s.leaf(c))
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
            f.built = [(n, c1.chain) for (n, _, _) in pick]; s.reveal_calls.append({x.uid: (n, c1.chain) for (n, x, _) in pick})   # (X218)
            revs.append([n for (n, _, _) in pick]); c1 = c1.but(chain=c1.chain + [f]); s.reveals.append([x for (_, x, _) in pick])
        if not revs: return None
        s.acc_budget -= 1
        before = set(s.vis_ops(c))
        k = s.r.random()
        if k < 0.6: enc = ("blk", s.block(c1, d - 1, value)); s.note("enc.closed")
        elif k < 0.8 and not value: enc = ("loop", s.r.randint(1, 3), s.block(c1, d - 1, False)); s.note("enc.loop")
        elif k < 0.8: enc = ("blk", s.block(c1, d - 1, value)); s.note("enc.closed")
        else: enc = ("cond", s.expr(c1, 1), s.block(c1, d - 1, value), s.block(c1, d - 1, value)); s.note("enc.choice")
        cast = "" if s.acc_budget % 3 else "INT " if value else "VOID "   # (X258)
        if cast: s.note("cast." + cast.strip())
        acc = ("acc", revs, enc, cast)
        # (V12) an access clause of one revelation whose module publicizes an operator that is not seen around the clause: a
        #  text that hides the module (hidden.a68) and applies the operator in the enclosed clause finds the formula no formula
        if len(revs) == 1 and enc[0] == "blk":
            for (n, x, via) in pick:
                rest = s.rev_frame([y for (_, y, _) in pick if y is not x])   # (what the other modules of the revelation reveal: not the operator)
                if x.ops and x.ops[0][3] and x.ops[0][0] not in before and rest is not None and x.ops[0][0] not in rest.ops: s.hidable.append((acc, n, x.ops[0][0]))
        return acc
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
                s.give_op(m)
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
    def __init__(s, depub=None, pubify=None, extra=None, prio_private=None, head_more=None, wrap=None):
        s.depub = depub; s.pubify = pubify   # (pubify: the module whose group gets a PUB it may not have: X118)
        s.extra = extra or {}; s.prio_private = prio_private; s.head_more = head_more or {}   # (V12: what the texts that must be refused change)
        s.wrap = wrap or {}
    def expr(s, e):
        k = e[0]
        if k == "const": return str(e[1])
        if k == "id": return e[1]
        if k == "bin": return f"({s.expr(e[2])} {e[1]} {s.expr(e[3])})"
        if k == "call": return f"{e[1]} ({s.expr(e[2])})"
        if k == "self": return f"{e[1]} ({e[2]} - 1)"
        if k == "inc": return f"({e[1]} +:= {s.expr(e[2])})"
        if k == "pair": return f"({e[1]} zz = ({s.expr(e[2])}, {s.expr(e[3])}); a OF zz * 3 + b OF zz)"
        if k == "opf": return f"({s.expr(e[2])} {e[1]} {s.expr(e[3])} + {s.expr(e[4])})"
        if k == "acc": return s.acc(e)
        raise ValueError(k)
    def acc(s, e):
        if id(e) in s.wrap: w = s.wrap.pop(id(e)); text = s.acc(e); s.wrap[id(e)] = w; return f"BEGIN {w}; {text} END"   # (V12: hidden.a68)
        t = (e[3] if len(e) > 3 else "") + " ".join("ACCESS " + ", ".join(r) for r in e[1]); enc = e[2]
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
        head = [(p, n) for (p, n, _) in m.head] + s.head_more.get(m.uid, [])
        h = ("ACCESS " + ", ".join(("PUB " if p else "") + n for (p, n) in head) + " ") if head else ""
        t = f"{m.name} = {h}DEF " + ";\n ".join([s.item(i, True, m) for i in m.items] + s.extra.get(m.uid, []))
        if m.post: t += "\n POSTLUDE " + "; ".join(s.stmt(x) for x in m.post)
        return t + " FED"
    def item(s, i, inmod, m=None):
        k = i[0]
        if k == "raw": return i[1]   # (V12: a declaration a text that must be refused puts first)
        if k == "prio": return ("PUB " if inmod and i[1] and not (m is not None and m.uid == s.prio_private) else "") + f"PRIO {i[2]} = {i[3]}"
        if k == "op": return ("PUB " if inmod and i[1] else "") + f"OP {i[2]} = (INT a, INT b) INT: a * {i[3]} + b"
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
class Undefined(Exception):   # (X153) an access clause that names a module of a range whose definition is not elaborated yet
    def __init__(s, m): s.m = m
class Fr:
    def __init__(s, parent): s.parent = parent; s.vars = {}; s.modes = {}; s.mods = {}; s.invoked = {}; s.ops = {}; s.elab = set()
class Inv:
    def __init__(s, m): s.m = m; s.frame = None; s.heads = []

class Model:
    def __init__(s): s.lines = []; s.ticks = 0; s.stats = {}; s.failed = None; s.G = None; s.old_end = None   # (X220b: see access)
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
        for (n, prio, k, pub) in getattr(m, "ops", []):
            if pub: fr.ops[n] = (prio, k)
        for (pub, hinv) in inv.heads:
            if pub: s.reveal(fr, hinv, seen)
    def mark(s, fr, inv):
        fr.invoked[(inv.m.uid, id(inv.env))] = inv
        for (_, h) in inv.heads: s.mark(fr, h)
    def need(s, mv, nest, R, made):
        m, env = mv; key = (m.uid, id(env))
        inv = s.find_inv(nest, key) or R.invoked.get(key)
        if inv is not None: s.stats["shared"] = s.stats.get("shared", 0) + 1; return inv
        # (X153, X220b) a module of a range whose definition is not elaborated fails where LB 3.6.2.b takes its indication:
        # before the modules its head invokes, behind every module invoked before it
        if env is not s.G and id(m) not in env.elab: raise Undefined(m)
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
            R = Fr(env); made = []; seen = set()
            def failed_before(mv):   # (X220b) whether the revelation would have failed before X220b, when every call was tested first
                x, frm = mv; key = (x.uid, id(frm))
                if key in seen or s.find_inv(env, key) is not None: return False
                seen.add(key)
                if frm is not s.G and id(x) not in frm.elab: return True
                return any(failed_before(s.find(frm, "mods", hn)) for (_, hn, _) in x.head)
            # (X220b) where it would have failed then, what the model had there chooses the program (make)
            if s.old_end is None and any(failed_before(s.find(env, "mods", n)) for n in revs[i]): s.old_end = (len(s.lines), dict(s.stats))
            for n in revs[i]:   # (X220b) each call tested where `need` invokes its module (LB 3.6.2.b)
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
            elif k == "op": fr.ops[i[2]] = (i[4], i[3])   # (V12: priority, factor)
            elif k == "mods": fr.elab.update(id(x) for x in i[2])   # (X153) the definitions are elaborated here
    def block(s, b, env):
        fr = Fr(env); s.items(b[1], fr, b[3], b[4])
        if len(b) > 5: s.stats["op.blocks"] = s.stats.get("op.blocks", 0) + len(b[5])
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
        if k == "opf":
            prio, f = s.find(env, "ops", e[1]); x = s.expr(e[2], env); y = s.expr(e[3], env); z = s.expr(e[4], env)
            s.stats["op.formulas"] = s.stats.get("op.formulas", 0) + 1
            return s.val((x * f + y) + z if prio > 6 else x * f + (y + z))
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
        G = Fr(None); s.G = G
        for m in g.packets: G.mods[m.name] = (m, G)
        around, b = p
        try:
            if around: s.access(("acc", [[m.name for m in around]], ("blk", b)), G)
            else: s.block(b, G)
        except Undefined as u:
            s.failed = u.m.name; s.stats["access before the definition (fails)"] = s.stats.get("access before the definition (fails)", 0) + 1
        return "".join(l + "\n" for l in s.lines)

USUAL, MOST = 200, 10000
def make(seed, opts=()):
    """the first of the seed's candidates that is worth a run: publicized modules are invoked twice at least and three lines
    printed.  One candidate in twenty is (one in seventy without packets, --opts nopk).  (X269c) USUAL of them had no
    program for one seed in some ten thousand, by chance alone, and the tool ended there; the candidates go on to MOST in
    the same order, so a seed that had its program keeps it, and g.attempt says which candidate it was"""
    for attempt in range(MOST):
        g = Gen(seed * 1000 + attempt, opts); g.seed = seed
        p = g.program()
        mo = Model()
        run = g.run_clause   # (X208) taken_run's clause: the program is accepted or not without it, as before, so a seed keeps its programs
        if run is not None: assert run[0][-1] is run[1]; run[0].pop()
        try: exp = mo.run(g, p)
        except (Budget, RecursionError): continue   # (a recursion deeper than this interpreter goes is beyond the budget too: it came before the steps ran out)
        # (X220b) a program is chosen by what its model had where the program ended before X220b (the first revelation
        # whose calls were then all tested before anything was invoked), so that a seed keeps its programs
        lines, stats = (mo.old_end if mo.old_end is not None else (len(mo.lines), mo.stats))
        if stats.get("invoked publicized", 0) < 2 or lines < 3: continue
        if run is not None:   # (then with it; where that goes beyond the budget, the program stays without it)
            run[0].append(run[1]); mo2 = Model()
            try: exp, mo = mo2.run(g, p), mo2
            except (Budget, RecursionError): run[0].pop(); g.shapes["call.head-taken.run"] -= 1
        g.attempt = attempt
        return g, p, exp, mo
    raise SystemExit(f"mod-gen: none of {MOST} candidates of seed {seed} is a program worth a run (options: {','.join(opts) or 'none'})")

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

def mutants(g, p, seed):
    """(V12) texts of the program that must be refused, each with the code the reference interpreter must give; drawn with a
    stream of their own, so the program and the other texts are as they were:
      clash.a68     a module of the program's own text that one revelation reveals with another module is given a
                    publicized declaration of what the other publicizes: an identifier, a mode, a module or an operator of
                    that word (E-MOD-3); a module only where the revelation still names both (X218: Gen.keeps);
      noprio.a68    a module whose operator is applied through a revelation outside its text publicizes the operator and
                    not its priority: the accessor's formula has no priority for it (E-SYN-30; not where a serial clause
                    declares one, nor a module of a packet, whose file is the program's);
      cycle.a68     a module whose head calls a module of its frame is called in that one's head (E-MOD-8);
      hidden.a68    an access clause of one revelation put in a closed clause that declares a mode indication of the word of
                    a module it calls, its enclosed clause given a formula of that module's operator (E-MOD-19, and the
                    formula's operator not found: X220c reads the formula as written where the module is hidden);
      postlude.a68  (X220a) a declaration at the head of a module's postlude (E-MOD-6);
      prelude.a68   (X220f, D123) a label or a completer at the end of a module's prelude (E-SYN-54)"""
    import copy
    r = random.Random(seed * 31 + 7); out = []
    def own(m): return not m.path()[0].packet
    cands = [(a, b) for rev in g.reveals for a in rev for b in rev if a is not b and own(b)]
    rev_of = {(id(a), id(b)): rev for rev in g.reveals for a in rev for b in rev}
    if cands:
        a, b = r.choice(cands); what = []; unsure = set()
        if a.pubids: k, n = r.choice(a.pubids); what.append((f"PUB INT {n} = 0", f"identifier {n}"))
        for (n, fl, pub) in a.modes:
            if pub: what.append((f"PUB MODE {n} = STRUCT (INT a, INT b)", f"mode {n}"))
        for (pub, ms) in a.groups:
            if pub:
                for x in ms:
                    if x.name not in {m.name for m in rev_of[(id(a), id(b))]}:   # (a module of that word in b may change which module a call of the revelation names)
                        what.append((f"PUB MODULE {x.name} = DEF PUB INT zz = 0 FED", f"module {x.name}"))
                        # (X218) and changes which module a call of that word names wherever b's publications are seen
                        #  at least as near as what the call names: the revelation itself may then name other modules
                        #  and reveal no clash (seed 3071, program 30: a legal text that every engine ran).  keeps asks
                        #  the calls that decide what the revelation names; the first test, the calls of the revelation
                        #  itself, is a narrower case of it.  Such a candidate stays in the list, so that the draw takes
                        #  from the stream what it took before and the other texts stay
                        if not g.keeps(a, b, x.name): unsure.add(what[-1][0])
        for (n, prio, k, pub) in getattr(a, "ops", []):
            if pub: what.append((f"PUB OP {n} = (INT a, INT b) INT: a + b", f"operator {n}"))
        if what:
            t, w = r.choice(what)
            if t in unsure:   # (X218: another of the pair's candidates, drawn with a stream of its own; none, no text)
                rest = [(t2, w2) for (t2, w2) in what if t2 not in unsure]
                t, w = random.Random(seed * 31 + 11).choice(rest) if rest else (None, None)
        if what and t is not None:
            out.append(("clash.a68", Render(extra={b.uid: [t]}).program(p), "E-MOD-3", f"{t} is added to module {b.name}, which a revelation reveals with {a.name}, which publicizes the {w}"))
    mine = {m.uid for m in g.all if own(m)}   # (not a packet's module: the packets' files are written as they are)
    uses = sorted({(n, uid) for (n, uid, outside) in g.opuses if outside and n not in g.blockops and uid in mine})
    if uses:
        n, uid = r.choice(uses)
        out.append(("noprio.a68", Render(prio_private=uid).program(p), "E-SYN-30", f"the priority of operator {n} is not publicized, and a formula applies it through a revelation"))
    accs = sites(p); cands = []
    for acc, n, op in g.hidable:
        if op in g.blockops: continue   # (a serial clause declares an operator of that word: the formula may take that one)
        at = [i for i, (e, blk, pk) in enumerate(accs) if e is acc and not pk]
        if at: cands.append((at[0], n, op))
    if cands:
        i, n, op = r.choice(cands); p2 = copy.deepcopy(p); e2 = sites(p2)[i][0]
        e2[2][1][1].insert(0, ("raw", f"INT zzop = 1 {op} 2 + 3"))
        # (X220c: the tokens read a hidden call on as if nothing hid it, so the formula is read as written and its operator
        #  is not identified, E-MODE-127, behind E-MOD-19; X136's form had the parser's syntax errors there)
        out.append(("hidden.a68", Render(wrap={id(e2): f"MODE {n} = INT"}).program(p2), ["E-MOD-19", "E-MODE-127"],
                    f"BEGIN MODE {n} = INT; ACCESS {n} ... END, the enclosed clause given a formula of {n}'s operator {op}"))
    pairs = [(m, x) for (m, x) in g.siblings if own(x)]
    if pairs:
        m, x = r.choice(pairs)
        out.append(("cycle.a68", Render(head_more={x.uid: [(r.random() < 0.5, m.name)]}).program(p), "E-MOD-8", f"the head of {m.name} calls {x.name} of its frame, whose head is given a call of it"))
    # (X220a) a declaration at the head of the postlude of a module of the program's own text (E-MOD-6: a postlude is units
    #  alone, Lindsey and Boom 4.9.1.f); drawn behind the others, so that they are as they were
    ptext = Render().program(p); at = [i for i in range(len(ptext)) if ptext.startswith(" POSTLUDE ", i)]
    if at:
        i = r.choice(at) + len(" POSTLUDE ")
        out.append(("postlude.a68", ptext[:i] + "INT zpost1 = 1; " + ptext[i:], "E-MOD-6", "a declaration stands at the head of the postlude of a module"))
        # (X220f, D123) a label or a completer at the end of the prelude of such a module (E-SYN-54: Foundation 4.10,
        #  Lindsey and Boom 4.9.1.e), drawn behind the postlude's text
        i = r.choice(at); kind = r.choice(["label", "completer"])
        out.append(("prelude.a68", ptext[:i] + ("; zpre1: SKIP" if kind == "label" else "; SKIP EXIT zpre1: SKIP") + ptext[i:], "E-SYN-54",
                    f"a {kind} stands at the end of the prelude of a module"))
    return out

def sites(p):
    """(V12) the access clauses of the tree, in the order of a walk, each with the serial clause it stands in directly (a
    block; None in a module's prelude or postlude, and in the text of a packet) and whether it stands in a packet's text"""
    out = []; seen = set()
    def walk(x, blk, pk):
        if isinstance(x, Mod):
            if id(x) in seen: return
            seen.add(id(x)); pk = pk or x.packet
            for it in x.items or []: walk(it, None, pk)
            for st in x.post: walk(st, None, pk)
        elif isinstance(x, tuple) and x and x[0] == "block":
            for y in x[1:]: walk(y, x, pk)
        elif isinstance(x, (tuple, list)):
            if isinstance(x, tuple) and x and x[0] == "acc": out.append((x, None if pk else blk, pk))   # (a packet's text: its file is written as it is)
            for y in x: walk(y, blk, pk)
    walk(p, None, False)
    return out

def misplaced(g, p):
    """(X118) the program p of g with PUB before the declaration of a module that a block of the program's own text
    declares, outside every module: nothing is publicized there (E-MOD-7); None where the program has no such module"""
    cand = [m for m in g.all if m.parent is None and not m.path()[0].packet]
    if not cand: return None
    m = g.r.choice(cand); text = Render(pubify=m.uid).program(p)
    assert text != Render().program(p), "the text with PUB does not differ"
    return text
