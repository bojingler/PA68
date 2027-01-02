#!/usr/bin/env python3
"""devtext-check.py --pa68ir "PA68IR [FLAGS]" [--jobs N] PROGRAM...: which bodies of DPAR FOR loops a device can run (V7a,
plan/vec/v7_design.md 2 and 6.1).  The verdicts of the compiler's predicate (DEVSUBSET, src/ir/devsubset.a68, as
`pa68ir --vec-bodies` prints them) are held, without the optimiser and with it, to two judges:

  - the program's own expectations: every body says on the line where it begins, in a comment `# V7: VERDICT #`, what
    must be found: `eligible` or `no, REASON` (the text of the first reason), the same with and without the optimiser,
    or `plain VERDICT; opt VERDICT`; `copied`: the optimiser's copies of the routine around it have verdicts of their own,
    which the second judge alone has.  Every body of the program has one, and every expectation meets a body;
  - a predicate of this tool's own over the IR dump (`pa68ir --all`: operation names, modes as they are spelt, slots and
    their depths), written from the design and not from the module: eligibility, the first reason and its instruction,
    the formats, the checks, the captures as the record of a chunk holds them, the result, and the profile.  Every body of
    the compilation (`--vec-bodies --all`) is compared line by line, and (V8g) every routine that the program uses as a value,
    which a loop may be handed.

A wrong verdict shows in no value: a wrong "not eligible" runs on the host, a wrong "eligible" may give the host's bits by
luck.  The runs with the optimiser give pa68ir --check=overflow,no-bounds, so that the checks a verdict takes are seen to
follow the switch.  A program without expectations is judged by the predicate alone, over every body of its compilation (the
library's, where it accesses a module of rt/lib), its checks taken as printed (it may hold a pragmat); one the front end
refuses (status 3) is counted as not judged.  --self-test: the comparison itself on verdicts made to differ (a verdict, a reason, a number, a block
dropped), each of which must fail.
Every eligible body has its two texts, OpenCL C and PTX; each is read (text_problems below; ptxbody-check.py's reader).
--hand TOOL (V8g; tests/native/hand_texts.c built): a body that calls routines, or that reads frames further out, has its texts in
parts.  The layer's own code puts them together, for launches chosen here: every routine whose operands fit, one at every call,
one at two calls, routines that call others to four deep.  The two readers then have the whole text, with every label, register and
name of it once, and the table of what the longer record holds."""
import argparse, importlib.util, os, random, re, sys, threading
threading.stack_size(16 << 20)
import limited   # the check tools' limits (V3): every program run through it
_spec = importlib.util.spec_from_file_location("ptxbody_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ptxbody-check.py"))
ptxbody = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ptxbody)   # (V7d) the reader of the PTX texts

VALUES = {"INT": ("integer", 8), "SHORT INT": ("integer", 4), "SHORT SHORT INT": ("integer", 2), "SHORT SHORT SHORT INT": ("integer", 1),
          "BITS": ("bits", 8), "SHORT BITS": ("bits", 4), "SHORT SHORT BITS": ("bits", 2), "SHORT SHORT SHORT BITS": ("bits", 1),
          "LONG INT": ("integer", 16), "LONG LONG INT": ("integer", 16), "LONG BITS": ("bits", 16), "LONG LONG BITS": ("bits", 16),   # (V8b)
          "REAL": ("binary64", 8), "SHORT REAL": ("binary32", 4), "BOOL": ("truth value", 1), "CHAR": ("character", 4)}
REASONS = ["eligible", "not the body of a DPAR FOR", "no DPAR FOR makes this body", "the loops that make this body capture other modes",
           "a value of a mode no device holds", "a captured value of a mode no device holds", "a load of a frame further out",
           "a store into a frame further out", "a value kept in a slot that a device does not hold",
           "a name made in the body that is no variable of a plain value",
           "a local name used otherwise than read, assigned or changed by an assigning operator", "storage made on the host",
           "a dereferencing that copies", "a call of a routine", "a widening no device makes", "a united value", "a field of a structure",
           "a slice that is no subscript of a captured row", "a bound of a row that is not captured",
           "an assignation to a name that is no variable of the body", "a comparison of names",
           "an operation of the standard environment no device does", "a jump out of the body", "a scope or the age of an environ", "a task",
           "a call of C", "an element put elsewhere than into the result", "an instruction no device runs",
           "a variable or a slot of the body read where a path has not written it", "a parameter or a result of a mode no device holds",
           "a routine taken from a row or a structure"]
# the operations a device runs as they stand (the design's table 2.2), and the reason of those it does not
PLAIN_OPS = {"nop", "label", "br", "brfalse", "brcase", "ret", "void", "relax", "assert", "fail", "enter", "leave", "loop-test",
             "loop-step", "loop-more", "task-index", "const", "skip"}
REFUSED = {"nil": 20, "identity": 20, "heap": 11, "display": 11, "rowed": 11, "straighten": 11, "splice": 11, "snapshot": 11,
           "deproc": 13, "call": 13, "closure": 13, "capture": 13, "unite": 15, "conforms": 15, "unwrap": 15, "select": 16,
           "jump": 22, "stop": 22, "check-scope": 23, "check-yield": 23, "env": 23, "spawn": 24, "dpar": 24, "dpar-for": 24,
           "async": 24, "await": 24, "par": 24, "foreign": 25, "foreign-object": 25, "lend-row": 25, "c-clean": 25}
# the holes (2.4), by their names without sizes
HOLES = set("""int plus|int minus|int times|int over|int mod|int div|int eq|int ne|int lt|int le|int gt|int ge|int neg|int id|int abs|int sign|int odd
int plusab|int minusab|int timesab|int overab|int modab|int leng|int shorten|int bin|int pow|real pow
real plus|real minus|real times|real div|real eq|real ne|real lt|real le|real gt|real ge|real neg|real id|real abs|real sign|real entier|real round
real floor|real plusab|real minusab|real timesab|real divab|real leng|real shorten
int real plus|int real minus|int real times|int real div|int real eq|int real ne|int real lt|int real le|int real gt|int real ge
real int plus|real int minus|real int times|real int div|real int eq|real int ne|real int lt|real int le|real int gt|real int ge
real int plusab|real int minusab|real int timesab|real int divab
bool or|bool and|bool not|bool eq|bool ne|bool abs|bool xor|bool andth|bool orel
char abs|char repr|char eq|char ne|char lt|char le|char gt|char ge
bits and|bits or|bits xor|bits not|bits eq|bits ne|bits le|bits ge|bits abs|sqrt|pi
bits shl|bits shr|bits elem|bits leng|bits shorten|bits set|bits clear|bits test
max int|min int|max real|min real|small real|int width|real width|exp width|bits width|bytes width|int lengths|int shorths|real lengths
real shorths|bits lengths|bits shorths|bytes lengths|bytes shorths|max abs char|null character|blank|max bits|infinity|minus infinity"""
            .replace("\n", "|").split("|"))

def split_top(s):
    """the parts of a list, at the commas outside every bracket"""
    parts = []; depth = 0; cur = ""
    for c in s:
        if c == "," and depth == 0: parts.append(cur.strip()); cur = ""; continue
        depth += c in "(["; depth -= c in ")]"; cur += c
    return parts + [cur.strip()] if cur.strip() else parts
def signature(m):
    """(V8g) the modes of a routine's parameters and of its result, None for another mode"""
    x = re.match(r"^(?:PURE )?PROC (.*)$", m or "")
    if not x: return None
    r = x.group(1)
    if not r.startswith("("): return [], r
    depth = 0
    for k, c in enumerate(r):
        depth += c == "("; depth -= c == ")"
        if depth == 0: return split_top(r[1:k]), r[k + 1:].strip()
def plain_routine(m): s = signature(m); return s is not None and all(value(p) for p in s[0] + [s[1]])
def holds_routine(m):
    x = re.match(r"^(?:FLEX )?\[,*\] (.*)$", m or "") or re.match(r"^STRUCT \((.*)\)$", m or "")
    if not x: return False
    return any(re.match(r"^(?:PURE )?PROC ", p) for p in (split_top(x.group(1)) if m.startswith("STRUCT") else [x.group(1)]))

def strip_sizes(name):
    r = name
    while True:
        for p in ("shortshort", "longlong", "short", "long", "word", " "):
            if r.startswith(p): r = r[len(p):]; break
        else: return r

def value(m): return VALUES.get(m)
def row(m):
    x = re.match(r"^(?:FLEX )?\[(,*)\] (.*)$", m or "")
    return (len(x.group(1)) + 1, value(x.group(2)), x.group(2)) if x and value(x.group(2)) else None
def referent(m):
    x = re.match(r"^REF (.*)$", m or "")
    return value(x.group(1)) if x else None
def kind_of(m):   # what a mode holds of the kinds, for the formats
    v = value(m) or (row(m) or (0, None))[1] or referent(m)
    return v[0] if v else None

def size_align(m):
    """the bytes and alignment of a value of mode m in a record (CABI's c_size_of, c_align_of), None where not judged here"""
    if value(m): return value(m)[1], value(m)[1]
    x = re.match(r"^((?:SHORT |LONG )*)(INT|BITS|REAL)$", m)
    if x:   # the sizes no device holds: LONG ones in sixteen bytes, short reals below binary32 in eight (CABI)
        size = x.group(1).count("LONG") - x.group(1).count("SHORT")
        b = (16 if size > 0 else 8) if x.group(2) == "REAL" else {1: 16, 2: 16, -1: 4, -2: 2, -3: 1}.get(size, 16 if size > 0 else 8)
        return b, b
    x = re.match(r"^(?:FLEX )?\[(,*)\] ", m)
    if x: return 16 + 24 * (len(x.group(1)) + 1), 8
    if m.startswith("REF "): return 16, 8
    if m.startswith("PROC ") or m.startswith("PURE PROC "): return 24, 8
    if m.startswith("FUT ") or m in ("FILE", "CHANNEL", "FORMAT"): return 8, 8
    if re.match(r"^(?:SHORT |LONG )*BYTES$", m): return 40, 8   # (L BYTES: a structure of one row of characters, D54)
    x = re.match(r"^STRUCT \((.*)\)$", m)
    if x:
        off = 0; al = 1
        for f in x.group(1).split(", "):
            fm = f.rsplit(" ", 1)[0]; sa = size_align(fm)
            if not sa: return None
            off = (off + sa[1] - 1) // sa[1] * sa[1] + sa[0]; al = max(al, sa[1])
        return (off + al - 1) // al * al, al
    return None

# ---- the dump ----
HEAD = re.compile(r"^routine (\d+) (\S+)(?: .*?)? (?:at|copied from) (\S+): (\d+) parameters, (\d+) slots, parent (\d+)(?:, (.*))?$")
def parse_dump(text):
    routines = {}; instrs = {}; cur = None
    for l in text.split("\n"):
        h = HEAD.match(l)
        if h:
            cur = int(h.group(1)); routines[cur] = {"kind": h.group(2), "pos": h.group(3), "np": int(h.group(4)), "ns": int(h.group(5)),
                                                     "parent": int(h.group(6)), "mode": h.group(7), "instrs": []}
            continue
        x = re.match(r"^  (\d+): (\S+)(?: (.*))?$", l)
        if x and cur is not None:
            i = int(x.group(1)); instrs[i] = parse_instr(x.group(2), x.group(3) or ""); instrs[i]["routine"] = cur
            routines[cur]["instrs"].append(i)
    return routines, instrs

def parse_instr(op, rest):
    d = {"op": op, "mode": None, "ops": [], "text": rest}
    def ids(s): return [int(v) for v in re.findall(r"%(-?\d+)", s)]
    m = None
    if op == "ld":
        m = re.match(r"^(.*) \[(\d+):(\d+)\]$", rest); d.update(mode=m.group(1), depth=int(m.group(2)), slot=int(m.group(3)))
    elif op == "st":
        m = re.match(r"^\[(\d+):(\d+)\] %(\d+)$", rest); d.update(depth=int(m.group(1)), slot=int(m.group(2)), ops=[int(m.group(3))])
    elif op == "slice":
        m = re.match(r"^(.*) %(\d+) \[(.*)\]$", rest); xs = ids(m.group(3))
        d.update(mode=m.group(1), ops=[int(m.group(2))], index=xs)
        q = 0
        while q < len(xs):
            if xs[q] == 1: d["ops"].append(xs[q + 1]); q += 2
            else: d["ops"] += [v for v in xs[q + 1:q + 4] if v]; d["trim"] = True; q += 4
    elif op == "hole":
        m = re.match(r"^(.*?) ([a-z?][a-z ]*) \(((?:%\d+ ?)*)\)$", rest)
        d.update(mode=m.group(1), name=strip_sizes(m.group(2)), ops=ids(m.group(3)))
    elif op == "const":
        for sp in sorted(VALUES, key=len, reverse=True):
            if rest.startswith(sp + " "): d["mode"] = sp; break
        else: d["mode"] = "?" + rest
    elif op == "skip": d["mode"] = rest
    elif op == "loc":
        m = re.match(r"^(.*?)( \((?:%\d+ ?)+\))?$", rest); d.update(mode=m.group(1), bounds=bool(m.group(2)))
    elif op == "deref":
        m = re.match(r"^(.*) %(\d+)( lent(?:, its own)?)?$", rest); d.update(mode=m.group(1), ops=[int(m.group(2))])
    elif op in ("assign", "loop-step"):
        m = re.match(r"^(.*) %(\d+) %(\d+)$", rest); d.update(mode=m.group(1), ops=[int(m.group(2)), int(m.group(3))])
    elif op in ("loop-test", "loop-more", "elem-put"):
        m = re.match(r"^(.*) %(\d+) %(\d+) %(\d+)$", rest); d.update(mode=m.group(1), ops=[int(m.group(k)) for k in (2, 3, 4) if int(m.group(k))])
    elif op in ("lwb", "upb", "elems"):
        m = re.match(r"^(.*?) %(\d+)(?: dim %(\d+))?$", rest); d.update(mode=m.group(1), ops=[int(m.group(2))] + ([int(m.group(3))] if m.group(3) else []))   # ((V7c) the mode is the shortest: "upb INT %r dim %k")
    elif op in ("label", "br"):
        d["label"] = int(re.match(r"^L(\d+)$", rest).group(1))
    elif op == "brfalse":
        m = re.match(r"^%(\d+) L(\d+)$", rest); d.update(ops=[int(m.group(1))], label=int(m.group(2)))
    elif op == "brcase":
        m = re.match(r"^%(\d+) \((.*)\)$", rest); d.update(ops=[int(m.group(1))], labels=[int(v) for v in re.findall(r"L(\d+)", m.group(2))])
    elif op == "dpar-for":
        m = re.match(r"^(.*) routine (\d+) \((.*)\)$", rest); d.update(mode=m.group(1), body=int(m.group(2)), ops=ids(m.group(3)))
    elif op == "call":
        m = re.match(r"^(.*?) %(\d+) \((.*)\)$", rest); d.update(mode=m.group(1), callee=int(m.group(2)), ops=ids(m.group(3)))
    elif op in ("closure", "capture"):
        m = re.match(r"^(.*?) routine (\d+)(.*)$", rest); d.update(mode=m.group(1), makes=int(m.group(2)), ops=ids(m.group(3)))
    elif op in ("nop", "enter", "leave", "fail"): pass
    else:   # one operand at the end, a mode before it (widen, void, relax, ret, task-index, assert, ...); of the others the mode
        m = re.match(r"^(?:(.*?) )?%(\d+)$", rest)
        if m: d.update(mode=m.group(1), ops=[int(m.group(2))])
        elif rest:
            e = re.search(r" %\d| \(%| \(\)| routine \d| \(L\d| field \d| class \d", " " + rest)
            d["mode"] = (" " + rest)[1:e.start()] if e else rest
    return d

def last_word(n): return n.split(" ")[-1]
def assigning(n): return last_word(n) in ("plusab", "minusab", "timesab", "overab", "modab", "divab")

def handed(routines, instrs):
    """(V8g) the pure routines whose values a program uses otherwise than by calling them: the value goes elsewhere than into a slot, or into one whose
    contents go elsewhere than into a call"""
    def owner(x, d):
        for _ in range(d): x = routines[x]["parent"] if x in routines else 0
        return x
    slot = lambda i: (owner(instrs[i]["routine"], instrs[i]["depth"]), instrs[i]["slot"])
    elsewhere = set(); stored = []
    for i, x in instrs.items():
        o = x["op"]; makes = lambda v: v in instrs and "makes" in instrs[v]
        if o == "st":
            if makes(x["ops"][0]): stored.append((slot(i), x["ops"][0])); continue
        if o in ("call", "closure", "capture", "slice"): elsewhere.update(x["ops"])
        elif o != "deproc": elsewhere.update(int(v) for v in re.findall(r"%(\d+)", x["text"]))
    loaded = {slot(i) for i in instrs if instrs[i]["op"] == "ld" and i in elsewhere}
    out = {x["makes"] for i, x in instrs.items() if "makes" in x and i in elsewhere} | {instrs[v]["makes"] for k, v in stored if k in loaded or k[0] not in routines}
    pure = lambda r: routines[r]["kind"] == "routine" and (routines[r]["mode"] or "").startswith("PURE PROC ")
    out = {r for r in out if pure(r)}; todo = out | {r for r in routines if routines[r]["kind"] == "dpar-for-body"}
    while todo:   # (and what these call of the frames around them)
        r = todo.pop()
        for i in routines[r]["instrs"]:
            x = instrs[i]; v = x.get("callee") if x["op"] == "call" else x["ops"][0] if x["op"] == "deproc" else None
            if v in instrs and instrs[v]["op"] == "ld":
                for k, m in stored:
                    if k == slot(v) and pure(instrs[m]["makes"]) and instrs[m]["makes"] not in out: out.add(instrs[m]["makes"]); todo.add(instrs[m]["makes"])
    return out

# ---- the predicate of this tool ----
def judge(routines, instrs, r, check_bits):
    rt = routines[r]; np, ns = rt["np"], rt["ns"]; fn = rt["kind"] == "routine"; ncap = 0 if fn else np - 5   # (V8g: fn, a routine that is handed on)
    makers = [i for i in sorted(instrs) if instrs[i]["op"] == "dpar-for" and instrs[i]["body"] == r]
    out = {"routine": r, "checks": check_bits}
    def refused(why): out.update(reason=why, at=0, b64=False, b32=False, r64=False, r32=False, captures=[], outer=[], calls=[], result=("none", 0), profile=[0] * 8 + [False]); return out
    if fn and not plain_routine(rt["mode"]): return refused(29)
    if not fn and not makers: return refused(2)
    capm = lambda mk: [instrs[v]["mode"] for v in instrs[mk]["ops"][3:]]
    if not fn and (ncap < 0 or len(instrs[makers[0]]["ops"]) != 3 + ncap or any(capm(m) != capm(makers[0]) for m in makers[1:])): return refused(3)
    caps = [] if fn else capm(makers[0]); body = rt["instrs"]; inside = set(body)
    I = lambda v: instrs[v]
    def parent_chain(x, d):
        for _ in range(d): x = routines[x]["parent"] if x in routines else 0
        return x
    def environment_constant(d, s):
        o = parent_chain(r, d)
        if o not in routines or not (1 <= s <= routines[o]["ns"]): return False
        sts = [(q, i) for q in routines for i in routines[q]["instrs"] if I(i)["op"] == "st" and parent_chain(q, I(i)["depth"]) == o and I(i)["slot"] == s]
        if len(sts) != 1: return False
        v = I(sts[0][1])["ops"][0]
        return v in instrs and I(v)["op"] == "hole" and not I(v)["ops"] and I(v)["name"] in HOLES
    ups = []   # (V8g) what the text reads of frames further out, each once
    for i in body:
        x = I(i)
        if x["op"] == "ld" and x["depth"] > 0 and not environment_constant(x["depth"], x["slot"]) and (x["depth"], x["slot"]) not in [u[:2] for u in ups]: ups.append((x["depth"], x["slot"], x["mode"]))
    capture_slot = lambda d, s: (not fn and d == 0 and 2 <= s <= 1 + ncap) or (d, s) in [u[:2] for u in ups]
    routine_load = lambda v: v in inside and I(v)["op"] == "ld" and capture_slot(I(v)["depth"], I(v)["slot"]) and plain_routine(I(v)["mode"]) and I(v)["mode"].startswith("PURE ")
    local_slot = lambda d, s: d == 0 and np < s <= ns
    captured_row = lambda v: v in inside and I(v)["op"] == "ld" and capture_slot(I(v)["depth"], I(v)["slot"]) and row(I(v)["mode"]) is not None
    named = {i for i in body if I(i)["op"] == "loc" and not I(i)["bounds"] and referent(I(i)["mode"])}
    name_slots = set(); more = True
    while more:
        more = False
        for i in body:
            x = I(i)
            if x["op"] == "st" and local_slot(x["depth"], x["slot"]) and x["ops"][0] in named and x["slot"] not in name_slots: name_slots.add(x["slot"]); more = True
            elif i not in named and ((x["op"] == "ld" and local_slot(x["depth"], x["slot"]) and x["slot"] in name_slots)
                                     or (x["op"] == "hole" and x["ops"] and assigning(x["name"]) and x["ops"][0] in named)
                                     or (x["op"] == "assign" and x["ops"][0] in named)):
                named.add(i); more = True
    def op_reason(i):
        x = I(i); o = x["op"]
        if o in PLAIN_OPS or o == "ld": return 0
        if o in ("call", "deproc"): return 0 if routine_load(x["callee"] if o == "call" else x["ops"][0]) else 13
        if o == "st":
            if x["depth"] != 0: return 7
            v = x["ops"][0]
            return 0 if v in named or (v in inside and value(I(v)["mode"])) else 8
        if o == "loc": return 0 if i in named else 9
        if o == "deref": return 0 if x["ops"][0] in named else 12
        if o == "widen":
            f = value(I(x["ops"][0])["mode"]) if x["ops"][0] in inside else None; t = value(x["mode"])
            return 0 if f and f[0] in ("integer", "binary64", "binary32") and t and t[0] in ("binary64", "binary32") else 14
        if o == "slice": return 0 if captured_row(x["ops"][0]) and not x.get("trim") else 17
        if o in ("lwb", "upb", "elems"): return 0 if captured_row(x["ops"][0]) else 18
        if o == "assign": return 0 if x["ops"][0] in named and x["ops"][1] not in named else 19
        if o == "hole":
            if x["name"] not in HOLES: return 21
            if assigning(x["name"]): return (0 if x["ops"][0] in named else 19) if x["ops"] else 21
            return 0
        if o == "elem-put":
            v = x["ops"][0]
            return 0 if not fn and v in inside and I(v)["op"] == "ld" and I(v)["depth"] == 0 and I(v)["slot"] == np else 26
        return REFUSED.get(o, 27)
    def mode_reason(i):
        x = I(i); m = x["mode"]
        if not m: return 0
        if i in named: return 0 if referent(m) else 4
        if value(m) or captured_row(i): return 0
        if x["op"] == "ld" and capture_slot(x["depth"], x["slot"]): return 30 if holds_routine(m) else 0 if routine_load(i) else 13 if plain_routine(m) else 5
        return 4
    def use_reason(i):
        x = I(i); o = x["op"]
        for v in x["ops"]:
            if v not in named: continue
            fine = ((o in ("deref", "void") and x["ops"][0] == v) or (o == "assign" and x["ops"][0] == v and x["ops"][1] != v)
                    or (o == "st" and local_slot(x["depth"], x["slot"]))
                    or (o == "hole" and assigning(x["name"]) and x["ops"][0] == v and x["ops"].count(v) == 1))
            if not fine: return 10
        return 0
    # (the review of V7a, finding 1) what the body reads of its own storage, a local slot or a variable, is written before
    # on every path from the routine's entry: a forward analysis over the instructions, the intersection where paths meet
    # (the head of a loop meets its entry); a variable is the loc that made a name, followed through the slots that keep
    # the name and what yields it again; a name of several variables is none known (a read through it is unwritten, a
    # write through it writes none); a loc unwrites nothing (before its first elaboration nothing has written its variable,
    # and a path that elaborates it again comes through a loop's head, which the first path reaches too)
    locs = {i for i in body if I(i)["op"] == "loc" and i in named}
    names = {i: {i} for i in locs}; slot_names = {}; more = True
    while more:
        more = False
        for i in body:
            x = I(i); o = x["op"]
            if o == "st" and local_slot(x["depth"], x["slot"]) and names.get(x["ops"][0]):
                got = slot_names.setdefault(x["slot"], set())
                if not names[x["ops"][0]] <= got: got |= names[x["ops"][0]]; more = True
            elif i in named and o != "loc":
                src = (slot_names.get(x["slot"], set()) if o == "ld" and local_slot(x["depth"], x["slot"])
                       else names.get(x["ops"][0], set()) if o in ("assign", "hole") and x["ops"] else set())
                got = names.setdefault(i, set())
                if not src <= got: got |= src; more = True
    def one_var(v):   # the variable a name is, or None where it may be several (or none known)
        ns_ = names.get(v, set()); return ("var", next(iter(ns_))) if len(ns_) == 1 else None
    def writes(x, i):
        o = x["op"]
        if o == "st" and local_slot(x["depth"], x["slot"]): return [("slot", x["slot"])]
        if o == "assign" and x["ops"][0] in named and one_var(x["ops"][0]): return [one_var(x["ops"][0])]
        return []   # (an assigning operator reads first: where that is fine its variable is written already)
    def unwritten_read(x, w):
        o = x["op"]
        if o == "ld": return local_slot(x["depth"], x["slot"]) and ("slot", x["slot"]) not in w
        if (o == "deref" or (o == "hole" and x["ops"] and assigning(x["name"]))) and x["ops"] and x["ops"][0] in named:
            v = one_var(x["ops"][0]); return v is None or v not in w
        return False
    seq = list(body); where = {I(i)["label"]: k for k, i in enumerate(seq) if I(i)["op"] == "label"}
    def succ(k):
        x = I(seq[k]); o = x["op"]; nxt = [k + 1] if k + 1 < len(seq) else []
        if o == "br": return [where[x["label"]]] if x["label"] in where else []
        if o == "brfalse": return nxt + ([where[x["label"]]] if x["label"] in where else [])
        if o == "brcase": return nxt + [where[l] for l in x["labels"] if l in where]
        if o in ("ret", "fail", "jump", "stop"): return []
        return nxt
    state = [None] * len(seq); state[0] = frozenset(); work = [0]
    while work:
        k = work.pop(); x = I(seq[k]); w = frozenset(set(state[k]) | set(writes(x, seq[k])))
        for k2 in succ(k):
            nw = w if state[k2] is None else state[k2] & w
            if nw != state[k2]: state[k2] = nw; work.append(k2)
    bad_reads = {seq[k] for k in range(len(seq)) if state[k] is not None and unwritten_read(I(seq[k]), state[k])}
    reason = at = 0; prof = [0] * 7; back = emulated = 0
    wide = lambda m: (value(m) or referent(m) or ("", 0))[0] in ("integer", "bits") and (value(m) or referent(m))[1] == 16
    label_at = {I(i)["label"]: i for i in body if I(i)["op"] == "label"}
    backward = lambda i, l: l in label_at and label_at[l] < i
    turns = False
    def exponent(v):   # (V8c) of a power: a number of at most 8 that is written there, with a sign or without; None another
        y = I(v)
        if v not in inside or y["op"] not in ("const", "hole"): return None
        if y["op"] == "const": m = re.match(r"^INT (-?\d+)(?: |$)", y["text"]); return int(m.group(1)) if m and abs(int(m.group(1))) <= 8 else None
        k = exponent(y["ops"][0]) if y["name"] in ("int neg", "int id") else None; return k if k is None or y["name"] == "int id" else -k
    def products(k): n = abs(k or 0); return 1 if k is None else max(n - 1, 1) + (k < -1)   # (its multiplications and the division of a negative one)
    for i in body:
        x = I(i); o = x["op"]
        why = op_reason(i) or mode_reason(i) or use_reason(i) or (28 if i in bad_reads else 0)
        if why and not reason: reason, at = why, i
        if o == "slice" and captured_row(x["ops"][0]): prof[0] += value(x["mode"])[1] if value(x["mode"]) else size_align(x["mode"])[0]
        elif o == "elem-put":
            sa = size_align(x["mode"])
            if sa: prof[1] += sa[0]
            else: prof.append("unsized")   # (an element this tool does not size: the profile not judged)
        elif o in ("br", "brfalse", "brcase", "loop-test", "loop-more", "assert"): prof[6] += 1
        elif o == "widen": prof[5] += 1
        elif o == "loop-step": prof[4] += 1
        elif o == "hole" and x["ops"]:
            n = x["name"]; w = last_word(n)
            if w in ("eq", "ne", "lt", "le", "gt", "ge"): prof[6] += 1
            elif w in ("leng", "shorten", "entier", "round", "floor", "repr"): prof[5] += 1
            elif w == "pow":
                k = exponent(x["ops"][1])
                if n == "int pow": prof[4] += products(k)
                elif value(x["mode"])[0] == "binary32" and k in (-1, 0, 1, 2): prof[3] += products(k)
                else: prof[2] += products(k); b64 = True
                if k is None: prof[4] += 1; prof[6] += 1; turns = True
            elif n.split(" ")[0] == "real" or n in ("sqrt", "int div") or n.startswith("int real"):
                short = kind_of(x["mode"]) == "binary32" or any(v in inside and kind_of(I(v)["mode"]) == "binary32" for v in x["ops"])
                prof[3 if short else 2] += 1
            else: prof[4] += 1
            # (V8b) 128 bits, and every quotient: more operations of words, and those a device alone needs
            quotient = w in ("over", "mod", "overab", "modab")
            if wide(x["mode"]) or any(v in inside and wide(I(v)["mode"]) for v in x["ops"]): more_of = (30, 869) if quotient else (4, 30) if w in ("times", "timesab") else tuple(z * products(exponent(x["ops"][1])) for z in (4, 30)) if w == "pow" else (1, 1)
            else: more_of = (9, 23) if quotient else (0, 0)
            prof[4] += more_of[0]; emulated += more_of[1]
        if o == "br" and backward(i, x["label"]): back += 1
        elif o == "brfalse" and backward(i, x["label"]): back += 1
        elif o == "brcase": back += sum(1 for l in x["labels"] if backward(i, l))
    captures = []; outer = []; off = 0
    for d, s, m in ups:   # (a part of the record of their own, from its beginning)
        sa = size_align(m)
        if sa is None: outer.append(None); break
        off = (off + sa[1] - 1) // sa[1] * sa[1]; rw = row(m); v = value(m)
        outer.append("%d links up, slot %d, offset %d, %d bytes, %s, width %d, dimensions %d" % (d, s, off, sa[0], v[0] if v else "row of " + rw[1][0] if rw else "none", v[1] if v else rw[1][1] if rw else 0, rw[0] if rw else 0))
        off += sa[0]
    at_outer = {u[:2]: k for k, u in enumerate(ups, 1)}
    calls = ["outer %d" % at_outer[I(v)["depth"], I(v)["slot"]] if I(v)["depth"] else "capture %d" % (I(v)["slot"] - 1) for v in ((I(i).get("callee") if I(i)["op"] == "call" else I(i)["ops"][0]) for i in body if I(i)["op"] in ("call", "deproc")) if routine_load(v)]
    off = 4
    for j, m in enumerate(caps, 1):
        sa = size_align(m)
        if sa is None: captures.append(None); break   # (a mode this tool does not size: the rest not judged)
        off = (off + sa[1] - 1) // sa[1] * sa[1]
        rw = row(m)
        if value(m): captures.append("slot %d, offset %d, %d bytes, %s, width %d" % (1 + j, off, sa[0], value(m)[0], value(m)[1]))
        elif rw: captures.append("slot %d, offset %d, %d bytes, row of %s, width %d, dimensions %d" % (1 + j, off, sa[0], rw[1][0], rw[1][1], rw[0]))
        else: captures.append("slot %d, offset %d, %d bytes, none" % (1 + j, off, sa[0]))
        off += sa[0]
    rv = signature(rt["mode"])[1] if fn else None; res = (1, value(rv), rv) if fn else row(instrs[makers[0]]["mode"])
    callees = [I(i).get("callee") if I(i)["op"] == "call" else I(i)["ops"][0] for i in body if I(i)["op"] in ("call", "deproc")]
    out["call_modes"] = [I(v)["mode"] for v in callees if routine_load(v)]
    out.update(reason=reason, at=at, needs=None, captures=captures, outer=outer, calls=calls, result=(res[1][0], res[1][1]) if res else ("none", 0),
               profile=None if "unsized" in prof else prof[:7] + [emulated, back > 1 or turns])
    return out

def render(v):
    """the verdict as pa68ir --vec-bodies prints it (without the routine's position): a list of lines; None for a capture not judged"""
    lines = ["eligible" if v["reason"] == 0 else "not eligible: " + REASONS[v["reason"]] + (" (instruction %d)" % v["at"] if v["at"] else "")]
    needs = v["needs"]   # (of the texts: needs_of_texts; what is printed where there are none)
    cb = v["checks"]; checks = ", ".join(w for w, b in (("bounds", 1), ("overflow", 2), ("real", 4)) if cb & b) or "nothing"
    lines.append("  needs %s; checks %s" % (needs, checks))
    lines.append("  result %s, %d bytes" % v["result"])
    for j, c in enumerate(v["captures"], 1): lines.append(None if c is None else "  capture %d: %s" % (j, c))
    for j, c in enumerate(v.get("outer", []), 1): lines.append(None if c is None else "  outer %d: %s" % (j, c))
    for j, c in enumerate(v.get("calls", []), 1): lines.append("  call %d: the routine of %s" % (j, c))
    p = v["profile"]
    if p is None: lines.append(None); return lines
    lines.append("  profile: read %d, written %d, binary64 %d, binary32 %d, integer %d, conversions %d, branches %d, emulated %d, own loop %s" % (tuple(p[:8]) + ("yes" if p[8] else "no",)))
    return lines

def parse_bodies(text, texts=None, ptx=None):
    """{routine: (line, [lines])} of --vec-bodies (or --vec-texts: (V7c, V7d) the lines of the texts, "  openclc: ..." or "  ptx: ..."
    and "  | ..." behind it, are no part of the verdict's block; they go to texts and to ptx, {routine: text or None})"""
    bodies = {}; cur = None; into = None
    for l in text.split("\n"):
        h = re.match(r"^(?:body|function) routine (\d+) at (\d+|\?):?(\d*): (.*)$", l)
        if h: cur = int(h.group(1)); bodies[cur] = (int(h.group(2)) if h.group(2) != "?" else 0, [h.group(4)]); continue
        if cur is not None and (l.startswith("  openclc: ") or l.startswith("  ptx: ")):
            into = texts if l.startswith("  openclc: ") else ptx
            if into is not None: into[cur] = None if re.match(r"^  \w+: none", l) else ""
            continue
        if cur is not None and l.startswith("  | "):
            if into is not None: into[cur] = (into.get(cur) or "") + l[4:] + "\n"
            continue
        if l.startswith("  ") and cur is not None: bodies[cur][1].append(l)
    return bodies

COMMENT_BOUNDS = "/* (a subscript: its bounds) */"
FORBIDDEN = ("fma(", "mad(", "native_", "half_", "mad24(", "mul24(", "mad_sat(", "-cl-fast-relaxed-math", "-cl-unsafe-math", "-cl-mad-enable")
# (V8b) the functions of a body's head that stand there only where it applies one of a group: the first of each, then the others
GROUPS = [("long pa_ipow",), ("double pa_rpow",), ("pa_wide pa_wpow",), ("ulong pa_shl",), ("uchar pa_elem",), ("ulong pa_bit",), ("pa_wide pa_w", "pa_wide", "pa_wof", "pa_wless", "pa_wadd", "pa_wsub", "pa_wneg", "pa_wabs", "pa_wfit"),
          ("pa_wide pa_wmul",), ("pa_wide pa_wshl", "pa_welem", "pa_wbit", "pa_wset", "pa_wclear", "pa_wtest"), ("pa_wide pa_wdivide", "pa_wover", "pa_wmod")]
# (V8a) how an iteration given up is marked, and the kernel around the body, word for word: they are the same in every text
NOTE = "#define PA_NOTE(m, q) (*((__global ulong *)((m) + 4) + (q)))\n"
MARKING = """static int pa_mark(__global int *flag, volatile __global uint *marks, ulong j, ulong n) {
  *flag = 1;
  uint at = atomic_inc(marks);
  atomic_min(marks + 1, (uint)(j / ((n >> 32) + 1UL)));
  if (at >= marks[2]) return 1;
  PA_NOTE(marks, at) = j;
  return 0;
}
__kernel void pa_vecbody(__constant uchar *rec, __global uchar *rows, __global uchar *res, __global int *flag, volatile __global uint *marks, long first, long last, long c0, long by) {
  ulong n = (ulong)(last - first) + 1UL;
  for (ulong j = get_global_id(0); j < n; j += get_global_size(0))
    if (pa_body(rec, rows, res, first, last, as_long((ulong)c0 + j * (ulong)by), first + (long)j, by) && pa_mark(flag, marks, j, n)) return;
}
"""
def text_problems(text, subscripts):
    """(V7c, judge 2) what is wrong with one body's OpenCL C text, which the dump says has `subscripts` subscripts of captured
    rows: the pragma FP_CONTRACT OFF its first line; cl_khr_fp64 enabled exactly where a double stands in it; no function that
    fuses, approximates or is the device's own; a bounds test before every element read of a captured row and one read a
    subscript (PA_LOAD: the macro a C reading checks); the result written through PA_STORE behind the test of its index; (V8b) the
    functions of bits and of 128-bit values there where the body applies one of their group, and nowhere else"""
    probs = []
    lines = text.split("\n")
    if "`" in text: probs.append("a mark is left in it")
    # (V8g) names: every variable of the body and every label once, every goto to a label of the body
    inner = text[text.find("static int pa_body("):text.rfind(NOTE) if NOTE in text else len(text)]
    names = re.findall(r"^  (?:__global \w+ \*|__constant \w+ \*|[a-z_]\w* )(\w+)(?: = .*)?;$", inner, re.M); labels = re.findall(r"^(\w+):;?$", inner, re.M)
    for what, all_of in (("the variable", [n for n in names if n != "goto"]), ("the label", labels)):
        for n in sorted({n for n in all_of if all_of.count(n) > 1}): probs.append("%s %s twice" % (what, n))
    for n in sorted({n for n in re.findall(r"^static [\w ]+ (pa_\w+)\(", text, re.M) if len(re.findall(r"^static [\w ]+ %s\(" % n, text, re.M)) > 1}): probs.append("the function %s twice" % n)
    for n in sorted(set(re.findall(r"\bgoto (\w+);", inner)) - set(labels)): probs.append("a goto to no label: %s" % n)
    if lines[0] != "#pragma OPENCL FP_CONTRACT OFF": probs.append("the first line is not the pragma FP_CONTRACT OFF: %r" % lines[0])
    fp64 = "#pragma OPENCL EXTENSION cl_khr_fp64 : enable" in lines
    double = re.search(r"\bdouble\b", text) is not None
    if fp64 != double: probs.append("cl_khr_fp64 %s, a double %s" % ("enabled" if fp64 else "not enabled", "stands in it" if double else "does not"))
    at = text.find("static int pa_body("); head, body = text[:at], text[at:]
    for group in GROUPS:   # (V8g: a routine's functions have its set of checks in their names, pa_w_c5: each set for itself; a type has none, and is of any)
        names, ways = [f.split(" ")[-1] for f in group], [""] + sorted(set(re.findall(r"\b(?:pa_\w+?)(_c\d+)\(", text)))
        there = {w for w in ways if "static %s%s(" % (group[0], w) in head}; used = {w for w in ways if any(re.search(r"\b%s%s\(" % (n, w), body) for n in names)}
        typed = "pa_wide" in names and re.search(r"\bpa_wide\b", body) is not None
        if names[0] == "pa_wmul": used |= {w for w in ways if "static pa_wide pa_wpow%s(" % w in head}   # (V8c: a power's products)
        for w in sorted(used - there): probs.append("the function %s%s is applied and not there" % (names[0], w))
        if there - used and not typed: probs.append("the function %s%s is there and not applied" % (names[0], sorted(there - used)[0]))
        if typed and not there: probs.append("the function %s is applied and not there" % names[0])
    for f in FORBIDDEN:
        if f in text: probs.append("it has %s" % f)
    if text.count(NOTE) != 1: probs.append("the place of a mark's number is not behind the four words of the head")
    if not text.endswith(MARKING) or text.count("pa_mark") != 2 or text.count("atomic_") != 2: probs.append("the marking of an iteration, or the kernel, is not the one every text has")
    tests = text.count(COMMENT_BOUNDS)
    if tests != subscripts: probs.append("%d bounds tests for %d subscripts of captured rows" % (tests, subscripts))
    body_loads = len(re.findall(r"= PA_LOAD\(", text))
    if body_loads > subscripts: probs.append("%d element reads for %d subscripts" % (body_loads, subscripts))
    for k, l in enumerate(lines):
        if l.strip().startswith("PA_STORE(") and not (k > 0 and "first ||" in lines[k - 1] and "goto pa_flag" in lines[k - 1]):
            probs.append("a result written without the test of its index: %r" % l.strip())
    return probs

def subscripts_of(instrs, r):
    """the subscripts of captured rows in body routine r of the dump: the indexers of its slices"""
    n = 0
    for ins in instrs.get(r, []):
        if ins.startswith("slice "): n += len(re.findall(r"%1 ", ins + " ")) if "[" in ins else 0
    return n

def options_of_kernels():
    """the options the OpenCL backend builds its kernels with and those it builds a body's text with (rt/c/pa68vec_kernels.c):
    the second must be exactly the first and -w (the coordinator's condition on -w: nothing else may come in with it)"""
    t = open("rt/c/pa68vec_kernels.c").read()
    k = re.search(r'const char pa_vec_opencl_options\[\] = "([^"]*)";', t)
    b = re.search(r'const char pa_vec_opencl_body_options\[\] = "([^"]*)";', t)
    return (k.group(1) if k else None, b.group(1) if b else None)

NEEDS = ("binary64", "binary32", "roots of binary64", "roots of binary32")
def needs_of_texts(text, ptx):
    """what a loop needs of a device, read from its two texts alone and from nothing the compiler says of them: a format where a register, a variable, a load or a conversion has its type, a
    root where one is taken.  (what is printed, the problems: where the two texts are not of one mind)"""
    code = [re.sub(r"//.*", "", l) for l in ptx.split("\n")]; has = lambda w: any(re.search(w, l) for l in code)
    of_ptx = [has(r"\.f64\b"), has(r"\.f32\b"), has(r"\bsqrt\.rn\.f64\b"), has(r"\bsqrt\.rn\.f32\b")]
    plain = re.sub(r"/\*.*?\*/", "", text, flags=re.S); body = plain[plain.index("static int pa_body"):]
    # (the functions before the body stand there where it applies one of their kind: a type named in one that it does not apply is no need, but binary64 is an extension that the text must ask for)
    of_ocl = [bool(re.search(r"\bdouble\b|\bconvert_double_rte\b|\bpa_(rd|entier|round)\(", body)), bool(re.search(r"\bfloat\b|\bconvert_float_rte\b|\bpa_(rf|entierf|roundf)\(", body))]
    probs = ["OpenCL C %s %s, PTX %s" % (("needs", w, "does not") if o else ("does not need", w, "does")) for w, o, p in zip(NEEDS, of_ocl, of_ptx) if o != p]
    if bool(re.search(r"\bsqrt\(", body)) != (of_ptx[2] or of_ptx[3]): probs.append("a root in one of the texts alone")
    if ("cl_khr_fp64" in text or re.search(r"\bdouble\b", plain)) and not of_ocl[0]: probs.append("OpenCL C asks for binary64 and computes nothing in it")
    return ", ".join(w for w, f in zip(NEEDS, of_ptx) if f) or "nothing", probs

def compare(got, mine, checks_known=True):
    """the problems of one body: its printed block against this tool's rendering, line by line"""
    probs = []
    if not checks_known and len(mine) > 1 and len(got) > 1 and mine[1] is not None:   # (the checks as printed, the needs compared)
        mine = mine[:1] + [mine[1].split("; checks ")[0] + "; checks " + got[1].split("; checks ")[-1]] + mine[2:]
    if len(got) != len([x for x in mine if x is not None]) and None not in mine: probs.append("%d lines printed, %d expected" % (len(got), len(mine)))
    for k, want in enumerate(mine):
        if want is None: break
        have = got[k] if k < len(got) else "(nothing)"
        if have != want: probs.append("printed %r, this tool finds %r" % (have, want))
    return probs

def expectations(path):
    """{line: {"plain": (eligible, reason), "opt": ...}} from the comments `# V7: ... #`"""
    exp = {}
    for n, l in enumerate(open(path).read().split("\n"), 1):
        m = re.search(r"# V7: (.*?) #", l)
        if not m: continue
        parts = {}
        for clause in m.group(1).split(";"):
            c = clause.strip(); which = ("plain", "opt")
            w = re.match(r"^(plain|opt) (.*)$", c)
            if w: which = (w.group(1),); c = w.group(2)
            v = (None, None) if c == "copied" else (True, None) if c == "eligible" else (False, re.match(r"^no, (.*)$", c).group(1))
            for x in which: parts[x] = v
        assert set(parts) == {"plain", "opt"}, (path, n, l)
        exp[n] = parts
    return exp

class Refused(Exception): pass

def run(cmd):
    p = limited.run_limited(["bash", "-c", 'ulimit -s 8388608; exec "$@"', "x"] + cmd, 600)
    if p.returncode == 3: raise Refused()
    if p.returncode != 0: raise RuntimeError("%s ended with %s: %s" % (" ".join(cmd), p.returncode, p.stderr[-400:]))
    return p.stdout

def check(pa68ir, program, tool=None, keep=None):
    """(failures, bodies judged, refused, launches put together); `keep`, a list, gets what `composed` says of every body with a text in parts"""
    failures = []; judged = launches = 0
    exp = expectations(program); met = set(); hand = bool(exp)
    try:
      for variant, extra, bits in (("plain", [], 1 + 4), ("opt", ["--opt", "--check=overflow,no-bounds"], 2 + 4)):
        dump = run(pa68ir + extra + ["--all", program])
        routines, instrs = parse_dump(dump)
        own = parse_bodies(run(pa68ir + extra + ["--vec-bodies", program])) if hand else {}
        values = handed(routines, instrs)   # (V8g)
        texts = {}; ptx = {}   # (V7c, V7d) the texts of every body, read with the verdicts
        every = parse_bodies(run(pa68ir + extra + ["--vec-texts", "--all", program]), texts, ptx)
        judged_of = {}
        if hand and not own: failures.append("%s: %s: no body printed" % (program, variant))
        for r in sorted(every):
            if r not in routines or not (routines[r]["kind"] == "dpar-for-body" or r in values): failures.append("%s: %s: routine %d is no body of the dump" % (program, variant, r)); continue
            try:
                judged_of[r] = judge(routines, instrs, r, bits); printed = re.match(r"^  needs (.*); checks ", (every[r][1] + ["", ""])[1]); judged_of[r]["needs"] = printed.group(1) if printed else "?"
                if alone(every[r][1], r in values) and texts.get(r) is not None and ptx.get(r) is not None:
                    judged_of[r]["needs"], apart = needs_of_texts(texts[r], ptx[r])
                    for p in apart: failures.append("%s: %s: body routine %d: its texts: %s" % (program, variant, r, p))
                mine = render(judged_of[r])
            except Exception as e: failures.append("%s: %s: body routine %d: this tool cannot judge it: %r" % (program, variant, r, e)); continue
            judged += 1
            for p in compare(every[r][1], mine, hand): failures.append("%s: %s: body routine %d: %s" % (program, variant, r, p))
            if alone(every[r][1], r in values):   # (V7c) its OpenCL C text
                if texts.get(r) is None: failures.append("%s: %s: body routine %d is eligible and has no OpenCL C text" % (program, variant, r))
                else:
                    for p in text_problems(texts[r], subscripts_of(instrs_by_routine(dump), r)): failures.append("%s: %s: body routine %d: its text: %s" % (program, variant, r, p))
                if ptx.get(r) is None: failures.append("%s: %s: body routine %d is eligible and has no PTX text" % (program, variant, r))
                else:   # (V7d) its PTX, held to the captures and the result as the verdict prints them (judged above)
                    slices = sum(1 for ins in instrs_by_routine(dump).get(r, []) if ins.startswith("slice "))
                    for p in ptxbody.problems(ptx[r], ptxbody.captures_of(every[r][1]), ptxbody.result_of(every[r][1]), slices): failures.append("%s: %s: body routine %d: its PTX: %s" % (program, variant, r, p))
        if tool and all(r in judged_of for r in every):
            f, n = composed(tool, program, variant, routines, instrs, every, texts, ptx, judged_of, keep); failures += f; launches += n
        missing = [r for r in routines if (routines[r]["kind"] == "dpar-for-body" or r in values) and r not in every]
        if missing: failures.append("%s: %s: bodies not printed: %s" % (program, variant, missing))
        for r in sorted(own):
            line, lines = own[r]
            if line not in exp: failures.append("%s: %s: body routine %d at line %d has no expectation" % (program, variant, r, line)); continue
            met.add(line); want = exp[line][variant]; head = lines[0]
            if want[0] is None: continue   # (V8g: copies)
            ok = head == "eligible" if want[0] else head.startswith("not eligible: " + want[1]) and (head == "not eligible: " + want[1] or head[len("not eligible: " + want[1]):].startswith(" (instruction "))
            if not ok: failures.append("%s: %s: line %d: expected %s, printed %r" % (program, variant, line, "eligible" if want[0] else "no, " + want[1], head))
    except Refused: return [], 0, True, 0
    for line in sorted(set(exp) - met): failures.append("%s: the expectation of line %d meets no body" % (program, line))
    return failures, judged, False, launches

KIND_CODES = {"none": 0, "integer": 1, "bits": 2, "truth value": 3, "character": 4, "binary64": 5, "binary32": 6}
CODE_KINDS = {v: k for k, v in KIND_CODES.items()}
LISTS, CALLS, DEPTH = 24, 8, 4   # (V8g) launches tried of a body, in one variant; the layer's bounds
def composed(tool, program, variant, routines, instrs, every, texts, ptx, judged_of, keep=None):
    """(V8g) the texts of the bodies that have them in parts, put together by the layer: (failures, launches judged); `keep` gets (name, body's
    PTX, routines' PTX, PTX put together) of each launch, (name, body's PTX, routines' PTX, None) of one the layer keeps, and
    (name, body's PTX, [], None) of a body no routine of the program fits"""
    fails = []; items = {}; words = []; counts = slices_of(instrs, routines)
    def held(l):   # offset kind width dims bytes of a capture or an outer value as the verdict prints it
        m = re.search(r"offset (\d+), (\d+) bytes, (?:row of )?(.*?)(?:, width (\d+)(?:, dimensions (\d+))?)?$", l)
        return (int(m[1]), KIND_CODES[m[3]], int(m[4] or 0), int(m[5] or 0), int(m[2]))
    pair = lambda m: (KIND_CODES[value(m)[0]], value(m)[1])
    for r, (_, lines) in every.items():
        if lines[0] != "eligible" or alone(lines, routines[r]["kind"] == "routine") or not texts.get(r) or not ptx.get(r): continue
        caps = [held(l) for l in lines if l.startswith("  capture ")]; outs = [held(l) for l in lines if l.startswith("  outer ")]
        places = [m.groups() for m in (re.match(r"^  call \d+: the routine of (capture|outer) (\d+)$", l) for l in lines) if m]
        sigs = [tuple(pair(p) for p in signature(m)[0] + [signature(m)[1]]) for m in judged_of[r]["call_modes"]]
        calls = [((caps if w == "capture" else outs)[int(k) - 1][0] if w == "capture" else -1 - outs[int(k) - 1][0], s) for (w, k), s in zip(places, sigs)]
        fn = routines[r]["kind"] == "routine"
        items[r] = dict(fn=fn, caps=caps, outs=outs, calls=calls, sig=tuple(pair(p) for p in signature(routines[r]["mode"])[0] + [signature(routines[r]["mode"])[1]]) if fn else None,
                        needs=sum(b for b, q in ((1, "needs binary64"), (2, "binary32"), (4, "roots of binary64"), (8, "roots of binary32")) if q in lines[1]), result=ptxbody.result_of(lines), slices=counts[r][0], subscripts=counts[r][1])
    bodies = [r for r in items if not items[r]["fn"]]
    if not bodies: return [], 0
    flat = lambda vs: " ".join(str(x) for v in vs for x in v)
    def common(it): return "%s\n%s\n" % (flat(it["outs"]), " ".join("%d %d %s" % (at, len(s) - 1, flat(s)) for at, s in it["calls"]))
    def text(r): return "T %d %d\n%s%s\n" % (len(texts[r]), len(ptx[r]), texts[r], ptx[r])
    size = lambda vs: max([o + b for o, _, _, _, b in vs] or [0])
    ids = {r: k for k, r in enumerate(sorted(r for r in items if items[r]["fn"]))}
    for r, k in sorted(ids.items()):
        it = items[r]; words.append("F %d %d %d %d %d %d\n%s\n%s%s" % (k, size(it["outs"]), it["needs"], len(it["sig"]) - 1, len(it["outs"]), len(it["calls"]), flat(it["sig"]), common(it), text(r)))
    rnd = random.Random(len(items)); fits = lambda s: [r for r in sorted(ids) if items[r]["sig"] == s]
    def tree(r, path, pick, deep=DEPTH, other=False):   # the routines of r's calls as they are met: a value is one routine with one set of its own, whoever calls it; None: none fits
        bound = {}; out = []
        for at, s in items[r]["calls"]:
            if at not in bound:
                can = [f for f in fits(s) if f not in path and (len(path) + 1 < deep or not items[f]["calls"])]
                if other: can = [f for f in sorted(ids) if items[f]["sig"] != s and not items[f]["calls"]]   # (one that does not fit)
                sub = None
                while can and sub is None:
                    f = pick(can); can.remove(f); sub = tree(f, path + [f], pick, deep)
                if sub is None: return None
                bound[at] = [f] + sub
            out += bound[at]
        return out
    asked = []
    for b in bodies:
        it = items[b]; words.append("B %d %d %d %d %d %d %d %d\n%s\n%s%s" % (size(it["caps"]) or 4, size(it["outs"]), it["needs"], KIND_CODES[it["result"][0]], it["result"][1], len(it["caps"]), len(it["outs"]), len(it["calls"]), flat(it["caps"]), common(it), text(b)))
        most = max([LISTS] + [len(fits(s)) for _, s in it["calls"]])   # (each routine that fits is called once at least)
        seen = set(); picks = [lambda c, q=q: c[q % len(c)] for q in range(most)] + [lambda c: max(c, key=lambda f: len(items[f]["calls"])), lambda c: rnd.choice(c)] + [lambda c: rnd.choice(c)] * LISTS
        for p in picks:
            t = tree(b, [], p)
            if t is None or tuple(t) in seen or len(seen) >= most: continue
            seen.add(tuple(t)); asked.append((b, t, None)); words.append("L %d %s\n" % (len(t), " ".join(str(ids[f]) for f in t)))
        if keep is not None and not seen: keep.append(("%s: %s: body routine %d" % (program, variant, b), ptx[b], [], None))
        # and what the layer has to keep: a call more than four deep, a routine of other operands or of another value
        chain = lambda c: min(c, key=lambda f: (not items[f]["calls"], len(items[f]["calls"])))   # (narrow: few calls, and some while it may)
        def depth_of(r, t):   # how deep the routines of a launch call each other; t is used up
            return max([1 + depth_of(t.pop(0), t) for _ in items[r]["calls"]] or [0])
        five = tree(b, [], chain, DEPTH + 1)
        for t, why in ((five if five and depth_of(b, list(five)) > DEPTH else None, "more than %d deep" % DEPTH), (tree(b, [], lambda c: rnd.choice(c), DEPTH, True), "other values than the call")):
            if t and not (tuple(t) in seen): asked.append((b, t, why)); words.append("L %d %s\n" % (len(t), " ".join(str(ids[f]) for f in t)))
    if not asked: return [], 0
    p = limited.run_limited([tool], 120, input="".join(words))
    if p.returncode: return ["%s: %s: %s ended with %s: %s" % (program, variant, tool, p.returncode, p.stderr[-300:])], 0
    out = p.stdout; at = 0; done = 0
    def line():
        nonlocal at
        e = out.index("\n", at); l = out[at:e]; at = e + 1; return l
    for b, t, why in asked:
        name = "%s: %s: body routine %d with %s" % (program, variant, b, t); l = line()
        while l.startswith("WRONG"): fails.append("%s: %s" % (name, l)); l = line()
        if why:
            if not l.startswith("kept") or (why not in l and not (len(t) > CALLS and "more than %d calls" % CALLS in l)): fails.append("%s: %s, and it is said: %s" % (name, why, l))
            if l.startswith("kept"): continue
        if l.startswith("kept"):
            if not (len(t) > CALLS and "more than %d calls" % CALLS in l or "capture more than 64" in l or "too large" in l): fails.append("%s: %s" % (name, l))
            if keep is not None: keep.append((name, ptx[b], [ptx[f] for f in t], None))
            continue
        if len(t) > CALLS: fails.append("%s: %d calls and a text" % (name, len(t)))
        nf, record, needs, ncl, npx = (int(x) for x in l.split()[1:]); fields = []; want = items[b]["needs"]
        l = line()
        while l.startswith("WRONG"): fails.append("%s: %s" % (name, l)); l = line()
        for k in range(nf): fields.append(tuple(int(x) for x in l.split())); l = line() if k < nf - 1 else ""
        cl = out[at:at + ncl]; at += ncl; px = out[at:at + npx]; at += npx; done += 1
        if keep is not None: keep.append((name, ptx[b], [ptx[f] for f in t], px))
        for f in t: want |= items[f]["needs"]
        if needs != want: fails.append("%s: it needs %d, its parts %d" % (name, needs, want))
        for o, k, w, d in fields:   # (a device reads no value at a place that is no multiple of its size; of 16 bytes two words)
            if o % (8 if d or not k else min(w, 8)): fails.append("%s: a value of %d bytes at %d of its record" % (name, w, o))
        spans = sorted((o, o + (16 + 24 * d if d else w)) for o, k, w, d in fields)
        if any(x[1] > y[0] for x, y in zip(spans, spans[1:])) or spans and spans[-1][1] > record: fails.append("%s: values that overlap in its record, or beyond it: %s" % (name, spans))
        captures = [(o, 0, CODE_KINDS[k], w, d) for o, k, w, d in fields if k]
        n, m = (items[b][w] + sum(items[f][w] for f in t) for w in ("slices", "subscripts"))
        for x in text_problems(cl, m): fails.append("%s: its text: %s" % (name, x))
        for x in ptxbody.problems(px, captures, items[b]["result"], n): fails.append("%s: its PTX: %s" % (name, x))
    return fails, done
def slices_of(instrs, routines):
    """{routine: (slices, subscripts)} of the parsed dump: the slices of a body or of a routine that is handed on are of captured rows"""
    return {r: (sum(1 for i in rt["instrs"] if instrs[i]["op"] == "slice"), sum(len(instrs[i]["index"]) // 2 for i in rt["instrs"] if instrs[i]["op"] == "slice")) for r, rt in routines.items()}

def alone(lines, function):
    """(V8g) a body whose text stands by itself: no routine that is handed on, no call of one, nothing of a frame further out"""
    return lines[0] == "eligible" and not function and not any(l.startswith("  call ") or l.startswith("  outer ") for l in lines)

def instrs_by_routine(dump):
    """{routine: [instruction text without its number]} of a dump"""
    out = {}; cur = None
    for l in dump.split("\n"):
        m = re.match(r"^routine (\d+) ", l)
        if m: cur = int(m.group(1)); out[cur] = []; continue
        m = re.match(r"^\s+\d+: (.*)$", l)
        if m and cur is not None: out[cur].append(m.group(1))
    return out

GOOD_TEXT = """#pragma OPENCL FP_CONTRACT OFF
#pragma OPENCL EXTENSION cl_khr_fp64 : enable
#ifndef PA_LOAD
#define PA_LOAD(T, b, o) (*(__global const T *)((b) + (o)))
#define PA_STORE(T, b, o) (*(__global T *)((b) + (o)))
""" + NOTE + """#endif
static int pa_body(void) {
  double v3;
  if (v2 < (*(__constant long *)(rec + 24)) || v2 > (*(__constant long *)(rec + 32))) goto pa_flag;   /* (a subscript: its bounds) */
  v3 = PA_LOAD(double, rows, (ulong)v2);
  if (v4 < first || v4 > last) goto pa_flag;
  PA_STORE(double, res, (ulong)(v4 - first) * sizeof(double)) = v3;
  return 0;
}
""" + MARKING
GOOD_PTX = "// row: 8 bytes an element, .f32\n  .reg .f64 %v3;\n  ld.global.f64 %v3, [%rows];\n"
def needs_self_test():
    """the reader of the needs on texts of which each says something else"""
    detour = GOOD_TEXT.replace("double v3;", "float v3;").replace("PA_LOAD(double", "PA_LOAD(float").replace("PA_STORE(double", "PA_STORE(float").replace("sizeof(double)", "sizeof(float)")
    single = detour.replace("#pragma OPENCL EXTENSION cl_khr_fp64 : enable\n", ""); short = GOOD_PTX.replace("f64", "f32")
    cases = [(GOOD_TEXT, GOOD_PTX, "binary64", 0), (single, short, "binary32", 0), (single, GOOD_PTX, "binary64", 2), (detour, short, "binary32", 1),
             (detour.replace("v3 = PA_LOAD", "v3 = (float)(double)PA_LOAD"), short + "  cvt.f64.f32 %x, %v3;\n", "binary64, binary32", 0),
             (GOOD_TEXT.replace("v3 = PA_LOAD", "v3 = sqrt(2.0) + PA_LOAD"), GOOD_PTX + "  sqrt.rn.f64 %y, %v3;\n", "binary64, roots of binary64", 0), (GOOD_TEXT.replace("v3 = PA_LOAD", "v3 = sqrt(2.0) + PA_LOAD"), GOOD_PTX, "binary64", 1),
             (single.replace("float", "long"), GOOD_PTX.replace("f64", "b64"), "nothing", 0)]
    wrong = [(k, needs_of_texts(t, p)) for k, (t, p, n, apart) in enumerate(cases) if (lambda got: (got[0], len(got[1])))(needs_of_texts(t, p)) != (n, apart)]
    print("devtext: self-test: the needs read from %d pairs of texts, %d wrongly%s" % (len(cases), len(wrong), ": %s" % wrong if wrong else "")); return 1 if wrong else 0
def text_self_test():
    """(V7c) the reader of the texts on a good text and on texts made wrong: each wrong one found, the good one clean"""
    if text_problems(GOOD_TEXT, 1): print("devtext: self-test: the good text is refused: %s" % text_problems(GOOD_TEXT, 1)); return 1
    kernels, body = options_of_kernels()
    if kernels is None or body != kernels + " -w": print("devtext: self-test: a body's build options are %r, the kernels' %r: not the kernels' and -w" % (body, kernels)); return 1
    bad = [GOOD_TEXT.replace("#pragma OPENCL FP_CONTRACT OFF\n", ""), GOOD_TEXT.replace("#pragma OPENCL EXTENSION cl_khr_fp64 : enable\n", ""),
           GOOD_TEXT.replace("double v3;", "long v3;").replace("PA_LOAD(double", "PA_LOAD(long").replace("PA_STORE(double", "PA_STORE(long").replace("sizeof(double)", "sizeof(long)"),
           GOOD_TEXT.replace("   /* (a subscript: its bounds) */", ""), GOOD_TEXT.replace("v3 = PA_LOAD", "v3 = fma(1.0, 1.0, 0.0) + PA_LOAD"),
           GOOD_TEXT.replace("  if (v4 < first || v4 > last) goto pa_flag;\n", ""), GOOD_TEXT.replace("v3 = PA_LOAD", "v3 = native_sqrt(2.0) + PA_LOAD"),
           # (V8a) a mark that is not counted, whose least is not kept, that ends its work-item, or whose number stands in the head
           GOOD_TEXT.replace("atomic_inc(marks)", "marks[0]++"), GOOD_TEXT.replace("  atomic_min(marks + 1, (uint)(j / ((n >> 32) + 1UL)));\n", ""),
           GOOD_TEXT.replace("  return 0;\n}\n__kernel", "  return 1;\n}\n__kernel"), GOOD_TEXT.replace("((m) + 4)", "((m) + 2)"),
           # (V8b) a function that the body does not apply, and one it applies that is not there
           GOOD_TEXT.replace("static int pa_body(", "static ulong pa_shl(ulong b, long n) { return b << n; }\nstatic int pa_body("), GOOD_TEXT.replace("v3 = PA_LOAD", "v3 = pa_welem(1L, s2, &pa_bad) + PA_LOAD"),
           # (V8g) the same in a text put together, where a routine's functions have its checks in their names: one set for another, the type without its functions
           GOOD_TEXT.replace("static int pa_body(", "static ulong pa_shl_c5(ulong b, long n) { return b << n; }\nstatic int pa_body("), GOOD_TEXT.replace("v3 = PA_LOAD", "v3 = pa_shl_c5(1UL, 2L) + PA_LOAD"),
           GOOD_TEXT.replace("static int pa_body(", "static ulong pa_shl_c4(ulong b, long n) { return b << n; }\nstatic int pa_body(").replace("v3 = PA_LOAD", "v3 = pa_shl_c5(1UL, 2L) + PA_LOAD"),
           GOOD_TEXT.replace("  double v3;", "  double v3;\n  pa_wide v9;")]
    for t in (GOOD_TEXT.replace("static int pa_body(", "static ulong pa_shl_c5(ulong b, long n) { return b << n; }\nstatic int pa_body(").replace("v3 = PA_LOAD", "v3 = pa_shl_c5(1UL, 2L) + PA_LOAD"),
              GOOD_TEXT.replace("static int pa_body(", "static pa_wide pa_w_c5(ulong hi, ulong lo) { pa_wide r; r.lo = lo; r.hi = hi; return r; }\nstatic int pa_body(").replace("  double v3;", "  double v3;\n  pa_wide v9;")):
        if text_problems(t, 1): print("devtext: self-test: a good text put together is refused: %s" % text_problems(t, 1)); return 1
    found = sum(1 for t in bad if text_problems(t, 1))
    if found != len(bad): print("devtext: self-test: %d of %d wrong texts found" % (found, len(bad))); return 1
    print("devtext: self-test: %d of %d wrong texts found, the build options the kernels'" % (found, len(bad)))
    return 0

def self_test():
    """the comparison on verdicts made to differ: each must be found"""
    v = {"routine": 7, "checks": 5, "reason": 0, "at": 0, "needs": "binary64", "result": ("binary64", 8),
         "captures": ["slot 2, offset 8, 40 bytes, row of binary64, width 8, dimensions 1"], "profile": [8, 8, 1, 0, 2, 0, 3, 4, False]}
    good = render(v); found = 0
    variants = [["not eligible: a call of a routine (instruction 9)"] + good[1:], good[:1] + ["  needs nothing; checks bounds, real"] + good[2:],
                good[:4] + [good[4].replace("read 8", "read 16")], good[:4] + [good[4].replace("emulated 4", "emulated 5")], good[:3] + good[4:], good[:-1]]
    for g in variants:
        if compare(g, good): found += 1
        else: print("devtext: self-test: a difference not found: %s" % g)
    if compare(good, good): print("devtext: self-test: the same block differs"); return 1
    print("devtext: self-test: %d of %d differences found" % (found, len(variants)))
    return 0 if found == len(variants) else 1

ENTRY = re.compile(r"^\S+p:\n\s+\.long (\d+(?:, \d+){7})$", re.M)
PROFILE = re.compile(r"^  profile: read (\d+), written (\d+), binary64 (\d+), binary32 (\d+), integer (\d+), conversions (\d+), branches (\d+), emulated (\d+), own loop (yes|no)", re.M)
def entry_profiles(text, dump):
    """(V8b) the profiles in the entries of a native text and in the dump's verdicts, as the entry has them: eight words, the last the operations that a device alone
    does, doubled, and whether the body has a loop of its own.  A wrong one changes only which loops the model gives a device, which no run shows"""
    got = {tuple(int(x) for x in m.group(1).split(", ")) for m in ENTRY.finditer(text)}
    blocks = re.split(r"^(?=(?:body|function) routine )", dump, flags=re.M)
    alones = "\n".join(b for b in blocks if b.startswith("body") and alone([re.sub(r"^body routine \S+ at \S+ ", "", b.split("\n")[0])] + b.split("\n")[1:], False))
    want = {tuple(int(x) for x in m.groups()[:7]) + (2 * int(m.group(8)) + (m.group(9) == "yes"),) for m in PROFILE.finditer(alones)}
    return got, want
def entries(pa68c, pa68ir, program):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "p.s"); n = limited.run_limited(pa68c + ["-o", out, program], 300)
        i = limited.run_limited(pa68ir + ["--all", "--vec-bodies", program], 300)
        if n.returncode or i.returncode: return ["%s: a tool ended with %d and %d" % (program, n.returncode, i.returncode)], 0
        text = open(out, errors="replace").read()
    got, want = entry_profiles(text, i.stdout); bad = []
    if not want: bad.append("%s: no body with a profile" % program)
    if got != want: bad.append("%s: the native text's entries carry %s, the dump's bodies %s" % (program, sorted(got - want), sorted(want - got)))
    if not bad and entry_profiles(re.sub(r"(p:\n\s+\.long .*, )(\d+)$", lambda m: m.group(1) + str(int(m.group(2)) + 2), text, flags=re.M), i.stdout)[0] == want: bad.append("%s: self-test: another last word is not told" % program)
    return bad, len(want)

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pa68ir", required=True); ap.add_argument("--self-test", action="store_true"); ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--entries", metavar="PA68C", help="hold the profiles in the entries of the programs' native texts, as this command writes them, to the dump's, and no more")
    ap.add_argument("--hand", metavar="TOOL", help="put texts in parts together by this program and judge them whole"); ap.add_argument("programs", nargs="*")
    a = ap.parse_args()
    if a.entries:
        rs = [entries(a.entries.split(), a.pa68ir.split(), p) for p in a.programs]; bad = [f for r in rs for f in r[0]]
        for f in bad: print("devtext: entries: " + f)
        if not bad: print("devtext: entries: %d profiles of %d programs are the dump's in the native texts" % (sum(r[1] for r in rs), len(rs)))
        return 1 if bad or not rs else 0
    if a.self_test and (self_test() or text_self_test() or needs_self_test() or ptxbody.self_test()): return 1
    def one(program):
        try: return check(a.pa68ir.split(), program, a.hand)
        except RuntimeError as e: return ["%s: %s" % (program, e)], 0, False, 0
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool: results = list(pool.map(one, a.programs))   # (verdicts in the order of the names)
    failures = [f for r in results for f in r[0]]; bodies = sum(r[1] for r in results); refused = [p for p, r in zip(a.programs, results) if r[2]]
    for f in failures: print("devtext: " + f)
    if refused: print("devtext: not judged (the front end refuses them without their flags): %s" % " ".join(refused))
    if failures: print("devtext: %d failures" % len(failures)); return 1
    print("devtext: %d verdicts of %d programs are the expected ones and this tool's own, with the optimiser and without" % (bodies, len(a.programs) - len(refused)))
    if a.hand: print("devtext: %d launches with routines have their two texts whole, as the layer puts them together, and what they capture in the record" % sum(r[3] for r in results))
    return 0

if __name__ == "__main__":
    sys.exit(main())
