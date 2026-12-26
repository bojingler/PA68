#!/usr/bin/env python3
"""ptxbody-check.py --pa68ir "PA68IR [FLAGS]" [--cuda DIR] [--jobs N] [--self-test] PROGRAM...: the PTX text of a body of a DPAR
FOR loop (src/backend/nvptx.a68, as `pa68ir --vec-texts` prints it), without a device.  Two judges:

  - a reader of this tool's own (`problems`, which devtext-check.py asks for every text too), written from the PTX ISA and
    from what a body may touch (doc/vec/bodies.md): only the forms of FORMS, each with the types of its operands, every real
    operation with its rounding (.rn) and none that fuses, flushes or approximates; every register declared once; every
    branch to a label of the text; and, by following each address from where it is made to where it is used:
      * the record is read at the captures' places alone;
      * an element of a captured row is read at rows + data + off + the sum over its dimensions of (subscript - lw) * st, with
        the type of the row's elements, behind both tests of every subscript; as many reads as the dump has slices;
      * the result is written at res + (k - first) * its bytes behind both tests of k; the flag word gets a 1 at one place,
        where an iteration given up is marked too (V8a: rt/c/pa68vec.h), and nowhere else is anything counted;
      * a division's divisor is not 0, and not -1 where the dividend may be the least integer; a real becomes an integer
        behind the test that it lies among them; a real result is tested (finite, or a number) before anything else uses it;
  - ptxas and nvdisasm of the CUDA Toolkit (--cuda DIR, else as ptx-check.py finds them): every distinct text is valid PTX for
    the architectures of ARCHS, without a warning, and its machine code with contraction allowed is that with it forbidden.
    "not tried" where the toolkit is absent.

--self-test: a good text is taken, and each of a list of texts made wrong in one place is refused by the reader."""
import argparse, importlib.util, os, re, shutil, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited

ARCHS = ["sm_75", "sm_89"]
SIGNATURE = (".visible .entry pa_vecbody(.param .u64 p_rec, .param .u64 p_rows, .param .u64 p_res, .param .u64 p_flag, "
             ".param .u64 p_marks, .param .u64 p_first, .param .u64 p_last, .param .u64 p_c0, .param .u64 p_by)")
PARAMS = ("rec", "rows", "res", "flag", "marks", "first", "last", "c0", "by")
BYTES = {"s8": 1, "u8": 1, "s16": 2, "u16": 2, "s32": 4, "u32": 4, "f32": 4, "s64": 8, "u64": 8, "f64": 8}
B64, B32, F64, F32, PRED, IMM = "b64", "b32", "f64", "f32", "pred", "imm"   # (a register's type; imm: a number written)
# the forms, {mnemonic: (type of the destination, types of the sources)}: "b64" takes a register or a number of its type
FORMS = {"mov.b64": (B64, (B64,)), "mov.b32": (B32, (B32,)), "mov.f64": (F64, (F64,)), "mov.f32": (F32, (F32,)), "mov.u32": (B32, ("special",)),
         "mul.wide.u32": (B64, (B32, B32)), "neg.s64": (B64, (B64,)), "not.b64": (B64, (B64,)), "not.pred": (PRED, (PRED,)),
         "selp.b64": (B64, (B64, B64, PRED)), "selp.b32": (B32, (B32, B32, PRED)), "shl.b64": (B64, (B64, IMM)), "shr.s64": (B64, (B64, IMM)),
         "shr.u64": (B64, (B64, IMM)), "div.u64": (B64, (B64, B64)),
         "cvt.rn.f64.s64": (F64, (B64,)), "cvt.rn.f32.s64": (F32, (B64,)), "cvt.f64.f32": (F64, (F32,)), "cvt.rn.f32.f64": (F32, (F64,)),
         "cvt.rzi.s64.f64": (B64, (F64,)), "cvt.rzi.s64.f32": (B64, (F32,)), "cvt.u64.u32": (B64, ("b32 or b64",)), "cvt.u32.u64": (B32, (B64,))}
for o in ("add.s64", "add.u64", "sub.s64", "mul.lo.s64", "mul.hi.s64", "div.s64", "rem.s64", "and.b64", "or.b64", "xor.b64"): FORMS[o] = (B64, (B64, B64))
for o in ("and.b32", "or.b32", "xor.b32"): FORMS[o] = (B32, (B32, B32))
for o in ("and.pred", "or.pred"): FORMS[o] = (PRED, (PRED, PRED))
for w in ("8", "16", "32"): FORMS["cvt.s64.s" + w] = (B64, (B64,))
for w in ("8", "16"): FORMS["cvt.u64.u" + w] = (B64, (B64,))
for ty, r in (("f64", F64), ("f32", F32)):
    for o in ("add.rn.", "sub.rn.", "mul.rn.", "div.rn.", "copysign."): FORMS[o + ty] = (r, (r, r))
    for o in ("sqrt.rn.", "neg.", "abs.", "cvt.rmi.%s." % ty, "cvt.rzi.%s." % ty): FORMS[o + ty] = (r, (r,))
    for o in ("testp.finite.", "testp.notanumber."): FORMS[o + ty] = (PRED, (r,))
    for c in ("eq", "neu", "lt", "le", "gt", "ge"): FORMS["setp.%s.%s" % (c, ty)] = (PRED, (r, r))
for c in ("eq", "ne", "lt", "le", "gt", "ge"):
    for ty in ("s64", "u64"): FORMS["setp.%s.%s" % (c, ty)] = (PRED, (B64, B64))
    FORMS["setp.%s.u32" % c] = (PRED, (B32, B32))
REAL_OP = re.compile(r"^(add|sub|mul|div|sqrt|neg|abs)(\.rn)?\.(f32|f64)$")
LOADS = {"s8": B64, "u8": None, "s16": B64, "u16": B64, "s32": B64, "u32": None, "s64": B64, "u64": B64, "f64": F64, "f32": F32}   # (None: 32 or 64 bits)
KINDS = {("integer", 8): "s64", ("integer", 4): "s32", ("integer", 2): "s16", ("integer", 1): "s8", ("bits", 8): "u64", ("bits", 4): "u32", ("bits", 2): "u16",
         ("bits", 1): "u8", ("truth value", 1): "u8", ("character", 4): "u32", ("binary64", 8): "f64", ("binary32", 4): "f32"}
LEAST = -2 ** 63
PREAMBLE = """ld.param.u64 %rec, [p_rec]|ld.param.u64 %rows, [p_rows]|ld.param.u64 %res, [p_res]|ld.param.u64 %flag, [p_flag]
ld.param.u64 %marks, [p_marks]|ld.param.u64 %first, [p_first]|ld.param.u64 %last, [p_last]|ld.param.u64 %c0, [p_c0]|ld.param.u64 %by, [p_by]
sub.s64 %n, %last, %first|add.s64 %n, %n, 1|mov.u32 %block, %ctaid.x|mov.u32 %threads, %ntid.x|mov.u32 %thread, %tid.x|mov.u32 %blocks, %nctaid.x
mul.wide.u32 %j, %block, %threads|cvt.u64.u32 %tid64, %thread|add.u64 %j, %j, %tid64|mul.wide.u32 %stride, %blocks, %threads""".replace("\n", "|").split("|")

# the text's end: the thread's next iteration; one given up (V8a): the flag word raised, the marks counted, the least kept, the number
# written where there is room and the thread's next; where there is none, the thread's end
ENDS = """PA_STEP:|add.u64 %j, %j, %stride;|bra PA_NEXT;|PA_FLAG:|mov.b32 %one, 1;|st.global.u32 [%flag], %one;|atom.global.add.u32 %at, [%marks], %one;
shr.u64 %unit, %n, 32;|add.u64 %unit, %unit, 1;|div.u64 %unit, %j, %unit;|cvt.u32.u64 %least, %unit;|red.global.min.u32 [%marks+4], %least;
ld.global.u32 %room, [%marks+8];|setp.ge.u32 %full, %at, %room;|@%full bra PA_DONE;|mul.wide.u32 %place, %at, 8;|add.u64 %place, %place, %marks;
st.global.u64 [%place+16], %j;|bra PA_STEP;|PA_DONE:|ret;""".replace("\n", "|").split("|")
NE = len(ENDS)
OWN = {"%at", "%least", "%room", "%unit", "%place", "%full", "%one"}   # (registers of the end alone)

def captures_of(block):
    """[(offset, bytes, kind, width, dims)] of a verdict's lines as pa68ir prints them (dims 0: a scalar)"""
    out = []
    for l in block:
        m = re.match(r"^  capture \d+: slot \d+, offset (\d+), (\d+) bytes, (row of )?(.*?), width (\d+)(?:, dimensions (\d+))?$", l)
        if m: out.append((int(m.group(1)), int(m.group(2)), m.group(4), int(m.group(5)), int(m.group(6) or 0)))
    return out
def result_of(block):
    m = next((m for m in (re.match(r"^  result (.*), (\d+) bytes$", l) for l in block) if m), None)
    return (m.group(1), int(m.group(2))) if m else None

class Text:
    def __init__(self, text): self.probs = []; self.reg = {}; self.ins = []; self.labels = {}; self.read(text)
    def bad(self, what):
        if len(self.probs) < 8: self.probs.append(what)
    def read(self, text):
        lines = text.rstrip("\n").split("\n"); k = 0
        while k < len(lines) and lines[k].startswith("//"): k += 1
        self.notes = lines[:k]
        want = [".version 6.0", ".target sm_60", ".address_size 64", SIGNATURE, "{"]
        if lines[k:k + 5] != want: self.bad("the head is not %s" % want); return
        if lines[-1] != "}" or text.count("{") != 1 or text.count("}") != 1: self.bad("not one kernel"); return
        for l in lines[k + 5:-1]:
            s = l.strip()
            m = re.match(r"^\.reg \.(b64|b32|f64|f32|pred) (.*);$", s)
            if m:
                for name in m.group(2).split(", "):
                    f = re.match(r"^(%\w+)<(\d+)>$", name)
                    for x in ([f.group(1) + str(j) for j in range(int(f.group(2)))] if f else [name]):
                        if x in self.reg: self.bad("the register %s declared twice" % x)
                        self.reg[x] = m.group(1)
                continue
            m = re.match(r"^(\w+):$", s)
            if m:
                if m.group(1) in self.labels: self.bad("the label %s twice" % m.group(1))
                self.labels[m.group(1)] = len(self.ins); self.ins.append((None, "label", [m.group(1)], s)); continue
            m = re.match(r"^(?:@(!?%\w+) )?([a-z][\w.]*)(?: (.*))?;$", s)
            if not m: self.bad("no line of a body's text: %r" % s); continue
            self.ins.append((m.group(1), m.group(2), re.split(r", ", m.group(3)) if m.group(3) else [], s))

def number(x):
    if re.fullmatch(r"-?\d+|0x[0-9a-fA-F]+", x):
        v = int(x, 0) if x.startswith("0x") else int(x); return v - 2 ** 64 if v >= 2 ** 63 else v
    if re.fullmatch(r"\d+U|0x[0-9a-fA-F]+U", x): v = int(x[:-1], 0) if x.startswith("0x") else int(x[:-1]); return v - 2 ** 64 if v >= 2 ** 63 else v
    return None

def problems(text, captures, result, slices):
    """what is wrong with one body's PTX: captures and result as the verdict prints them, `slices` the element reads of the dump"""
    t = Text(text)
    if t.probs: return t.probs
    bad = t.bad; ins = t.ins
    # ---- the forms and the registers ----
    def operand(x, want, line):
        if want == "special": return x in ("%tid.x", "%ntid.x", "%ctaid.x", "%nctaid.x") or bad("no special register: %r" % line)
        if x.startswith("%"):
            if want == IMM: bad("a number is wanted: %r" % line)
            elif want == "b32 or b64" and t.reg.get(x) in (B32, B64): pass   # (the low bits of a wider register: PTX takes them)
            elif x not in t.reg: bad("the register %s is not declared: %r" % (x, line))
            elif t.reg[x] != want: bad("%s is .%s where .%s is wanted: %r" % (x, t.reg[x], want, line))
        elif want in (B64, B32, IMM):
            v = number(x)
            if v is None or (want == B32 and not 0 <= v < 2 ** 32): bad("no number of its type: %s in %r" % (x, line))
        elif want in (F64, F32):
            if not re.fullmatch(r"0d[0-9A-F]{16}" if want == F64 else r"0f[0-9A-F]{8}", x): bad("no pattern of its type: %s in %r" % (x, line))
        else: bad("no operand: %s in %r" % (x, line))
    for g, op, a, line in ins:
        if op == "label": continue
        if g is not None:
            if op not in ("bra", "mov.b64", "mov.b32", "mov.f64", "mov.f32"): bad("a guard on what is no branch and no copy: %r" % line)   # (an assignation through a name that is one of several variables)
            operand(g.lstrip("!"), PRED, line)
        if op == "bra":
            if len(a) != 1 or a[0] not in t.labels: bad("a branch to no label: %r" % line)
        elif op == "ret":
            if a: bad("ret with operands: %r" % line)
        elif op.startswith("ld.param."):
            if line not in PREAMBLE: pass   # (told below: the preamble is compared whole)
        elif op in ("atom.global.add.u32", "red.global.min.u32"):
            if line not in ENDS: bad("no atomic operation of a body's text: %r" % line)
        elif op.startswith("ld.global.") or op.startswith("st.global."):
            ty = op[len("ld.global."):]; load = op.startswith("ld.")
            place = a[1 if load else 0] if len(a) == 2 else ""; other = a[0 if load else 1] if len(a) == 2 else ""
            m = re.fullmatch(r"\[(%\w+)(?:\+(\d+))?\]", place)
            if ty not in LOADS or not m: bad("no access of a body: %r" % line); continue
            operand(m.group(1), B64, line)
            if other not in t.reg: bad("the register %s is not declared: %r" % (other, line))
            elif t.reg[other] not in ((LOADS[ty],) if LOADS[ty] else (B64, B32)): bad("%s is .%s: %r" % (other, t.reg[other], line))
        elif op in FORMS:
            to, sources = FORMS[op]
            if len(a) != 1 + len(sources): bad("so many operands: %r" % line); continue
            if not a[0].startswith("%"): bad("no destination: %r" % line)
            operand(a[0], to, line)
            for x, w in zip(a[1:], sources): operand(x, w, line)
        else: bad("no form of a body's text%s: %r" % (" (a real operation without .rn, or one that fuses, flushes or approximates)" if re.search(r"\.(f32|f64)$", op) else "", line))
    if t.probs: return t.probs
    # ---- the frame of the text: the preamble, the grid's loop, the ends ----
    n = len(PREAMBLE)
    if [i[3].rstrip(";") for i in ins[:n]] != PREAMBLE: bad("the preamble is not the eight parameters and the grid's numbers"); return t.probs
    if "PA_NEXT" not in t.labels or [i[3] for i in ins[-NE:]] != ENDS: bad("the end is not the step, the flag, the marks and the return"); return t.probs
    top = t.labels["PA_NEXT"]
    if [i[3] for i in ins[top + 1:top + 6]] != ["setp.ge.u64 %over, %j, %n;", "@%over bra PA_DONE;", "add.u64 %k, %first, %j;", "mul.lo.s64 %ctl, %j, %by;", "add.s64 %ctl, %ctl, %c0;"]:
        bad("an iteration does not begin with its number and its control"); return t.probs
    written = [i[2][0] for i in ins[:top] if i[1] not in ("label", "bra", "ret") and not i[1].startswith("st.")]
    kept = set(written) - {"%j"}   # (what the head gives and the loop reads)
    for i in ins[top:-NE]:
        if i[1] not in ("label", "bra", "ret") and not i[1].startswith("st.") and i[2][0] in kept | {"%j", "%over"} | OWN and i[3] != "setp.ge.u64 %over, %j, %n;":
            bad("the loop writes what the head gave: %r" % i[3])
    for i in ins[n:top]:
        if i[0] is not None or i[1] in ("label", "bra", "ret") or i[1].startswith("st."): bad("the head does more than load the record: %r" % i[3])
        elif i[2][0] in ("%rec", "%rows", "%res", "%flag", "%marks", "%first", "%last", "%c0", "%by", "%n", "%j", "%stride"): bad("the head writes %s again" % i[2][0])
    if t.probs: return t.probs
    # ---- values followed through each stretch between labels: what the head loaded stands for all of them ----
    rows = {c[0]: c for c in captures if c[4] > 0}; scalars = {c[0]: c for c in captures if c[4] == 0}
    head = {}; env = head; facts = set(); fresh = [0]
    def opaque(): fresh[0] += 1; return ("?", fresh[0])
    def value(x):
        v = number(x)
        if v is not None: return ("n", v)
        if not x.startswith("%"): return ("real", x)
        if x in env: return env[x]
        if x in head: return head[x]
        env[x] = opaque(); return env[x]
    def add(x, y):   # a sum as the set of its terms, numbers together
        terms, c = [], 0
        for z in (x, y):
            for w in (z[1] if z[0] == "sum" else [z]):
                if w[0] == "n": c += w[1]
                else: terms.append(w)
        if c: terms.append(("n", c))
        return ("sum", tuple(sorted(terms, key=repr))) if len(terms) != 1 else terms[0]
    def holds(p, truth):   # what is known behind a branch not taken: p is `truth`
        if p[0] == "not": holds(p[1], not truth)
        elif p[0] == "or" and not truth: holds(p[1], False); holds(p[2], False)
        elif p[0] == "and" and truth: holds(p[1], True); holds(p[2], True)
        facts.add((p, truth))
    reads = 0; judged = {}   # judged: the register of a real result -> its line, until it is tested
    def element(address, ty, line, load):
        """the terms of an address: a captured row's element, a bound's place, the result's element"""
        nonlocal reads
        terms = list(address[1]) if address[0] == "sum" else [address]
        if not load:
            w = result[1]; good = ("mem", "res")
            for x in terms:
                if x[0] == "mul" and x[2] == ("n", w) and x[1][0] == "sub" and x[1][2] == ("mem", "first"):
                    k = x[1][1]
                    if sorted(terms, key=repr) != sorted([good, x], key=repr): break
                    if (("lt", k, ("mem", "first")), False) not in facts or (("gt", k, ("mem", "last")), False) not in facts: bad("the result written without both tests of its index: %r" % line)
                    elif KINDS.get((result[0], w), "").replace("s", "x").replace("u", "x") != ty.replace("s", "x").replace("u", "x"): bad("the result's element is no .%s: %r" % (ty, line))
                    return
            bad("a store elsewhere than into the result's element: %r" % line); return
        if ("mem", "rows") in terms:
            for at, c in rows.items():
                if ("rec", at, "u64") in terms:
                    dims = c[4]; rest = [x for x in terms if x not in (("mem", "rows"), ("rec", at, "u64"), ("rec", at + 8, "u64"))]
                    if ("rec", at + 8, "u64") not in terms or len(rest) != dims: bad("an element's place is not the row's with a term a dimension: %r" % line); return
                    for d in range(dims):
                        lw, up, st = (("rec", at + 16 + 8 * (p * dims + d), "u64") for p in range(3))
                        hit = [x for x in rest if x[0] == "mul" and x[2] == st and x[1][0] == "sub" and x[1][2] == lw]
                        if len(hit) != 1: bad("no term (subscript - lw) * st of dimension %d: %r" % (d + 1, line)); return
                        sub = hit[0][1][1]
                        if (("lt", sub, lw), False) not in facts or (("gt", sub, up), False) not in facts: bad("an element read without both tests of subscript %d: %r" % (d + 1, line))
                    if KINDS.get((c[2], c[3])) != ty: bad("an element of %s, %d bytes, read as .%s: %r" % (c[2], c[3], ty, line))
                    reads += 1; return
            bad("an element of no captured row: %r" % line); return
        if ("mem", "rec") in terms:   # a bound of a dimension the body names: rec + 8 * d + the place before the first
            for x in terms:
                if x[0] == "shl" and x[2] == ("n", 3):
                    c = sum(y[1] for y in terms if y[0] == "n"); d = x[1]
                    for at, r in rows.items():
                        if c in (at + 8, at + 8 + 8 * r[4]) and len(terms) == 3 and ty == "u64":
                            if (("lt", d, ("n", 1)), False) not in facts or (("gt", d, ("n", r[4])), False) not in facts: bad("a bound read without the tests of its dimension: %r" % line)
                            return
        bad("a load from no place of the launch: %r" % line)
    for i, (g, op, a, line) in enumerate(ins[:-NE]):
        if op == "label":
            if i >= top: env = {}; facts = set()
            for r, l in judged.items(): bad("a real result not tested before a label: %r" % l)
            judged = {}; continue
        if op == "bra":
            if g is not None: holds(value(g.lstrip("!")), g.startswith("!"))
            if judged and not (g and value(g.lstrip("!"))[0] == "judge"): bad("a real result not tested before a branch: %r" % list(judged.values())[0])
            if g and value(g.lstrip("!"))[0] == "judge":
                p = value(g.lstrip("!"))
                if a[0] != "PA_FLAG" or (p[1] == "finite") != g.startswith("!"): bad("a test of a real that does not lead to the flag: %r" % line)
                judged.pop(p[2], None)
            continue
        if op == "ret": continue
        if op.startswith("ld.param."): env[a[0]] = ("mem", a[0][1:]); continue
        if op.startswith("ld.global."):
            m = re.fullmatch(r"\[(%\w+)(?:\+(\d+))?\]", a[1]); base = value(m.group(1)); at = int(m.group(2) or 0); ty = op[len("ld.global."):]
            if base == ("mem", "rec"):
                fields = {}
                for c in rows.values():
                    for f in range(2 + 3 * c[4]): fields[c[0] + 8 * f] = "u64"
                for c in scalars.values(): fields[c[0]] = KINDS.get((c[2], c[3]))
                if fields.get(at) != ty: bad("the record read where no capture of that type lies: %r" % line)
                env[a[0]] = ("rec", at, ty)
            else: element(add(base, ("n", at)) if at else base, ty, line, True); env[a[0]] = opaque()
            if i < top and base != ("mem", "rec"): bad("the head reads more than the record: %r" % line)
            continue
        if op.startswith("st.global."):
            m = re.fullmatch(r"\[(%\w+)\]", a[0])
            if not m: bad("a store with an offset: %r" % line); continue
            if a[1] in judged: bad("a real result stored before its test: %r" % line)
            element(value(m.group(1)), op[len("st.global."):], line, False); continue
        src = [value(x) for x in a[1:]]
        # a real result: the next that reads it is its test, the rounding into the result's size, or ROUND's cut
        for x in a[1:]:
            if x in judged:
                if op.startswith("testp."): pass
                elif op == "cvt.rn.f32.f64" or op.startswith("cvt.rzi.f"): judged.pop(x)
                elif op.startswith("mov.f"): pass
                else: bad("a real result used before its test: %r" % line)
        if op in ("mov.b64", "mov.b32", "mov.f64", "mov.f32", "mov.u32"): v = src[0] if op != "mov.u32" else opaque()
        elif op in ("add.s64", "add.u64"): v = add(src[0], src[1])
        elif op == "sub.s64": v = ("sub", src[0], src[1])
        elif op == "mul.lo.s64": v = ("mul", src[0], src[1])
        elif op == "shl.b64": v = ("shl", src[0], src[1])
        elif op in ("and.pred", "or.pred"): v = (op[:-5], src[0], src[1])
        elif op == "not.pred": v = ("not", src[0])
        elif op.startswith("setp."):
            c, ty = op.split(".")[1:]; v = ((c if ty in ("s64", "f64", "f32") else c + ty), src[0], src[1])
        elif op.startswith("testp."):
            v = ("judge", op.split(".")[1], a[1])
            if a[1] not in judged: v = opaque()
        elif op == "selp.b64": v = ("selp",) + tuple(src)
        elif op in ("div.s64", "rem.s64"):
            y = src[1]; v = opaque()
            minus = ("eq", y[2], ("n", -1)) if y[0] == "selp" else None
            if y[0] != "selp" or y[1] != ("n", 1) or (("eq", y[2], ("n", 0)), False) not in facts: bad("a divisor not tested against 0: %r" % line)
            elif y[3] != minus and y[3] not in (("and", ("eq", src[0], ("n", LEAST)), minus), ("and", minus, ("eq", src[0], ("n", LEAST)))): bad("the least integer by -1 is not kept from the division: %r" % line)
        elif op.startswith("cvt.rzi.s64."):
            low, high = (("real", "0dC3E0000000000000"), ("real", "0d43E0000000000000")) if op.endswith("f64") else (("real", "0fDF000000"), ("real", "0f5F000000"))
            if (("ge", src[0], low), True) not in facts or (("lt", src[0], high), True) not in facts: bad("a real made an integer without the test that it is one: %r" % line)
            v = opaque()
        else: v = opaque()
        if g is not None: v = opaque()   # (written on one of the ways)
        if a[0] in judged: judged.pop(a[0])   # (written again)
        if REAL_OP.match(op): judged[a[0]] = line
        elif op == "cvt.rn.f32.f64": judged[a[0]] = line
        elif op == "cvt.f64.f32" and i + 1 < len(ins) and ins[i + 1][1] in ("testp.finite.f64", "testp.notanumber.f64") and ins[i + 1][2][1] == a[0]: judged[a[0]] = line   # (LENG: tested; an operand made wider: not)
        env[a[0]] = v   # (facts are of values, not of registers: a register written again is another value)
    if reads != slices: bad("%d elements read for %d slices of the dump" % (reads, slices))
    return t.probs

GOOD = """// PA/68: the self-test's body: (i <= n | a[i] * 2.0 / k + 1 % 3 | ...)
// result: 8 bytes an element
// row: descriptor at 8 of the record, 1 dimensions, 8 bytes an element
.version 6.0
.target sm_60
.address_size 64
""" + SIGNATURE + """
{
  .reg .b64 %rec, %rows, %res, %flag, %marks, %first, %last, %c0, %by, %n, %j, %stride, %tid64, %k, %ctl, %unit, %place;
  .reg .b32 %block, %threads, %thread, %blocks, %one, %at, %least, %room;
  .reg .pred %over, %full;
  .reg .b64 %l<12>;
  .reg .pred %p<15>;
  .reg .f64 %d<5>;
  .reg .b64 %r1base, %r1off, %r1lw1, %r1up1, %r1st1, %c2;
  .reg .f64 %v1, %v2, %v3;
  .reg .b64 %v4;
""" + "".join("  %s;\n" % l for l in PREAMBLE) + """  ld.global.u64 %r1base, [%rec+8];
  ld.global.u64 %r1off, [%rec+16];
  add.u64 %r1base, %r1base, %r1off;
  add.u64 %r1base, %r1base, %rows;
  ld.global.u64 %r1lw1, [%rec+24];
  ld.global.u64 %r1up1, [%rec+32];
  ld.global.u64 %r1st1, [%rec+40];
  ld.global.s64 %c2, [%rec+48];
PA_NEXT:
  setp.ge.u64 %over, %j, %n;
  @%over bra PA_DONE;
  add.u64 %k, %first, %j;
  mul.lo.s64 %ctl, %j, %by;
  add.s64 %ctl, %ctl, %c0;
  mov.b64 %l1, %r1base;
  setp.lt.s64 %p1, %ctl, %r1lw1;
  setp.gt.s64 %p2, %ctl, %r1up1;
  or.pred %p3, %p1, %p2;
  @%p3 bra PA_FLAG;
  sub.s64 %l2, %ctl, %r1lw1;
  mul.lo.s64 %l3, %l2, %r1st1;
  add.s64 %l1, %l1, %l3;
  ld.global.f64 %v1, [%l1];
  mul.rn.f64 %v2, %v1, 0d4000000000000000;
  testp.notanumber.f64 %p4, %v2;
  @%p4 bra PA_FLAG;
  setp.eq.s64 %p5, %c2, 0;
  @%p5 bra PA_FLAG;
  setp.eq.s64 %p6, %k, 0x8000000000000000;
  setp.eq.s64 %p7, %c2, -1;
  and.pred %p8, %p6, %p7;
  selp.b64 %l4, 1, %c2, %p8;
  div.s64 %l5, %k, %l4;
  cvt.rmi.f64.f64 %d1, %v2;
  setp.ge.f64 %p9, %d1, 0dC3E0000000000000;
  setp.lt.f64 %p10, %d1, 0d43E0000000000000;
  and.pred %p11, %p9, %p10;
  @!%p11 bra PA_FLAG;
  cvt.rzi.s64.f64 %l6, %d1;
  setp.eq.s64 %p14, %l6, %l5;
  @%p14 bra L7;
  mov.f64 %v2, 0d0000000000000000;
L7:
  setp.lt.s64 %p12, %k, %first;
  setp.gt.s64 %p13, %k, %last;
  or.pred %p1, %p12, %p13;
  @%p1 bra PA_FLAG;
  sub.s64 %l7, %k, %first;
  mul.lo.s64 %l8, %l7, 8;
  add.s64 %l9, %res, %l8;
  st.global.f64 [%l9], %v2;
""" + "".join(("%s\n" if l.endswith(":") else "  %s\n") % l for l in ENDS) + "}\n"
GOOD_CAPTURES = [(8, 40, "binary64", 8, 1), (48, 8, "integer", 8, 0)]
def self_test():
    p = problems(GOOD, GOOD_CAPTURES, ("binary64", 8), 1)
    if p: print("ptxbody: self-test: the good text is refused: %s" % p); return 1
    wrong = [("the rounding dropped", "mul.rn.f64 %v2", "mul.f64 %v2"), ("a flush", "mul.rn.f64 %v2, %v1, 0d4000000000000000", "mul.rn.ftz.f64 %v2, %v1, 0d4000000000000000"),
             ("a fused operation", "mul.rn.f64 %v2, %v1, 0d4000000000000000", "fma.rn.f64 %v2, %v1, 0d4000000000000000, %v1"),
             ("an approximation", "mul.rn.f64 %v2, %v1, 0d4000000000000000", "rcp.approx.ftz.f64 %v2, %v1"),
             ("no lower test of the subscript", "  setp.lt.s64 %p1, %ctl, %r1lw1;", "  setp.lt.s64 %p1, %ctl, %r1up1;"),
             ("no upper test of the subscript", "  setp.gt.s64 %p2, %ctl, %r1up1;", "  setp.gt.s64 %p2, %ctl, %r1lw1;"),
             ("the tests joined by and", "or.pred %p3, %p1, %p2", "and.pred %p3, %p1, %p2"), ("another subscript tested", "setp.gt.s64 %p2, %ctl", "setp.gt.s64 %p2, %k"),
             ("the test leads on", "@%p3 bra PA_FLAG", "@!%p3 bra PA_FLAG"), ("the test's branch left out", "  @%p3 bra PA_FLAG;\n", ""),
             ("the stride left out", "mul.lo.s64 %l3, %l2, %r1st1", "mul.lo.s64 %l3, %l2, 8"), ("the lower bound not taken off", "sub.s64 %l2, %ctl, %r1lw1", "sub.s64 %l2, %ctl, 1"),
             ("the offset left out", "  add.u64 %r1base, %r1base, %r1off;\n", ""), ("the base left out", "  add.u64 %r1base, %r1base, %rows;\n", ""),
             ("an element of another type", "ld.global.f64 %v1, [%l1]", "ld.global.f64 %v1, [%l1+8]"), ("a scalar read elsewhere", "[%rec+48]", "[%rec+56]"),
             ("a scalar of another width", "ld.global.s64 %c2", "ld.global.s32 %c2"), ("the result's tests left out", "  @%p1 bra PA_FLAG;\n", ""),
             ("the result's first not taken off", "sub.s64 %l7, %k, %first", "sub.s64 %l7, %k, 0"), ("the result's width", "mul.lo.s64 %l8, %l7, 8", "mul.lo.s64 %l8, %l7, 16"),
             ("a store into the rows", "add.s64 %l9, %res, %l8", "add.s64 %l9, %rows, %l8"), ("a result not tested", "  @%p4 bra PA_FLAG;\n", ""),
             ("a result tested the other way", "@%p4 bra PA_FLAG", "@!%p4 bra PA_FLAG"), ("the divisor not tested", "  @%p5 bra PA_FLAG;\n", ""),
             ("the least integer by -1", "selp.b64 %l4, 1, %c2, %p8", "selp.b64 %l4, 1, %c2, %p5"), ("a real beyond the integers", "@!%p11 bra PA_FLAG", "@%p11 bra PA_FLAG"),
             ("a real above the integers", "0d43E0000000000000", "0d43F0000000000000"), ("a register not declared", "%l<12>", "%l<9>"), ("a register declared twice", "%v1, %v2, %v3", "%v1, %v2, %v2"),
             ("a register of another type", "  .reg .f64 %v1, %v2, %v3;", "  .reg .b64 %v1, %v2, %v3;"), ("a guard on an operation", "  add.s64 %l1, %l1, %l3;", "  @%p3 add.s64 %l1, %l1, %l3;"), ("a branch to no label", "@%p14 bra L7", "@%p14 bra L8"),
             ("the flag elsewhere", "st.global.u32 [%flag], %one", "st.global.u32 [%res], %one"), ("the head's register written in the loop", "  mov.b64 %l1, %r1base;", "  mov.b64 %l1, %r1base;\n  mov.b64 %first, %k;"),
             ("another kernel", "pa_vecbody(", "pa_vecbodyx("), ("another version", ".version 6.0", ".version 8.0"), ("the grid's step", "add.u64 %j, %j, %stride", "add.u64 %j, %j, 1"),
             ("the least mark left out", "  red.global.min.u32 [%marks+4], %least;\n", ""), ("the marks not counted", "atom.global.add.u32 %at, [%marks], %one", "mov.b32 %at, 0"),
             ("a mark written without its room", "  @%full bra PA_DONE;\n", ""), ("a mark that ends its thread", "st.global.u64 [%place+16], %j;\n  bra PA_STEP", "st.global.u64 [%place+16], %j;\n  bra PA_DONE"),
             ("something counted beside the marks", "  sub.s64 %l7, %k, %first;", "  atom.global.add.u32 %at, [%marks], 1;\n  sub.s64 %l7, %k, %first;"),
             ("a store in the head", "PA_NEXT:\n", "  st.global.u64 [%res], %c2;\nPA_NEXT:\n"), ("a second read of the element", "  ld.global.f64 %v1, [%l1];\n", "  ld.global.f64 %v1, [%l1];\n  ld.global.f64 %v3, [%l1];\n"),
             ("facts carried over a label", "  sub.s64 %l2, %ctl, %r1lw1;", "L9:\n  sub.s64 %l2, %ctl, %r1lw1;")]
    missed = 0
    for name, old, new in wrong:
        if GOOD.count(old) != 1: print("ptxbody: self-test: %s: planted at %d places" % (name, GOOD.count(old))); missed += 1; continue
        if not problems(GOOD.replace(old, new), GOOD_CAPTURES, ("binary64", 8), 1): print("ptxbody: self-test: not found: %s" % name); missed += 1
    print("ptxbody: self-test: %d of %d wrong texts found" % (len(wrong) - missed, len(wrong)))
    return 1 if missed else 0

def texts_of(out):
    """{routine: (the verdict's lines, the PTX or None)} of `pa68ir --vec-texts`"""
    bodies = {}; cur = None; which = None
    for l in out.split("\n"):
        h = re.match(r"^body routine (\d+) at \S*?: (.*)$", l) or re.match(r"^body routine (\d+) at .*?: (.*)$", l)
        if h: cur = int(h.group(1)); bodies[cur] = [[h.group(2)], None]; which = None; continue
        if cur is None: continue
        m = re.match(r"^  (openclc|ptx): (.*)$", l)
        if m:
            which = m.group(1)
            if which == "ptx": bodies[cur][1] = None if m.group(2).startswith("none") else ""
        elif l.startswith("  | "):
            if which == "ptx": bodies[cur][1] += l[4:] + "\n"
        elif l.startswith("  "): bodies[cur][0].append(l)
        else: cur = None
    return bodies

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pa68ir", default=""); ap.add_argument("--cuda", default=""); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--self-test", action="store_true")
    ap.add_argument("programs", nargs="*")
    a = ap.parse_args()
    if a.self_test and self_test(): return 1
    if not a.programs: return 0
    spec = importlib.util.spec_from_file_location("ptx_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ptx-check.py"))
    ptx = importlib.util.module_from_spec(spec); spec.loader.exec_module(ptx); ptx.ARCHS = ARCHS
    ptxas, nvdisasm = ptx.toolkit(a.cuda)
    if not ptxas: print("ptxbody: ptxas and nvdisasm: not tried (no CUDA Toolkit)"); return 0
    work = tempfile.mkdtemp(prefix="ptxbody.", dir=os.environ.get("TMPDIR")); fails = []; texts = {}; refused = 0
    def dump(job):
        p = limited.run_limited(["bash", "-c", 'ulimit -s 8388608; exec "$@"', "x"] + a.pa68ir.split() + job[1] + ["--vec-texts", "--all", job[0]], 600); return job, p
    from concurrent.futures import ThreadPoolExecutor
    try:
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:
            for (f, extra), p in pool.map(dump, [(f, e) for f in a.programs for e in ([], ["--opt", "--check=overflow,no-bounds"])]):
                if p.returncode == 3: refused += 1; continue
                if p.returncode != 0: fails.append("%s: pa68ir %s: status %d: %s" % (f, " ".join(extra), p.returncode, p.stderr[-200:])); continue
                for r, (block, text) in texts_of(p.stdout).items():
                    if block[0] == "eligible" and text is None: fails.append("%s: body routine %d is eligible and has no PTX" % (f, r))
                    elif text:   # (one text of those that differ by numbers of instructions alone)
                        names = {}; key = re.sub(r"%[vxs]\d+|\bL\d+\b", lambda m: names.setdefault(m.group(0), "%%#%d" % len(names)), re.sub(r"(?m)^//.*\n", "", text))
                        texts.setdefault(key, (text, "%s: body routine %d" % (f, r)))
            def judge(item):
                text, where = item; d = tempfile.mkdtemp(dir=work); found, tried = ptx.machine(ptxas, nvdisasm, text, d); shutil.rmtree(d, ignore_errors=True)
                return ["%s: %s: %s" % (where, arch, what) for arch, what in found]
            for x in pool.map(judge, texts.values()): fails += x
    finally: shutil.rmtree(work, ignore_errors=True)
    for x in fails: print("PTXBODY FAIL: " + x)
    print("ptxbody: %d distinct texts of %d programs through ptxas and nvdisasm (%s) for %s: %d problems%s"
          % (len(texts), len(a.programs), os.path.dirname(ptxas), " ".join(ARCHS), len(fails), "; %d compilations refused by the front end" % refused if refused else ""))
    return 1 if fails or not texts else 0

if __name__ == "__main__":
    threading.stack_size(16 << 20)
    sys.exit(main())
