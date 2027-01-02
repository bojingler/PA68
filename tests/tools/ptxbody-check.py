#!/usr/bin/env python3
"""ptxbody-check.py --pa68ir "PA68IR [FLAGS]" [--cuda DIR] [--jobs N] [--self-test] [--hand TOOL] PROGRAM...: the PTX text of a body of a DPAR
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
      * a value of 128 bits is read and written as two words, the high one 8 bytes behind the low one;
      * a division's divisor is not 0, and not -1 where the dividend may be the least integer (of 128 bits: before the call
        of the function that divides); a real becomes an integer
        behind the test that it lies among them; a real result is tested (finite, or a number) before anything else uses it;
      * (V8b) in front of the kernel stand the functions it calls and those they call, no other, each of the forms of a body and
        without an access to memory; what they compute is devwide-check.py's to judge;
  - ptxas and nvdisasm of the CUDA Toolkit (--cuda DIR, else as ptx-check.py finds them): every distinct text is valid PTX for
    the architectures of ARCHS, without a warning, and its machine code with contraction allowed is that with it forbidden.
    "not tried" where the toolkit is absent.

(V8g) The text of a loop that is handed a routine, or reads frames further out, is in parts, with marks no ptxas knows, and so is the
routine's.  --hand TOOL (tests/native/hand_texts.c, the layer's own file) puts them together as the layer does at a launch, with the
routines of the program that fit (devtext-check.py makes the lists and has the reader judge what comes), and ptxas reads what comes.
Without --hand such a text is a problem, and so is one that is neither put together, nor kept by the layer, nor without a routine that fits.

--self-test: a good text is taken, and each of a list of texts made wrong in one place is refused by the reader; with --hand, texts
put together and then made wrong in a routine's part are refused by ptxas."""
import argparse, importlib.util, os, re, shutil, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited

ARCHS = ["sm_75", "sm_89"]
SIGNATURE = (".visible .entry pa_vecbody(.param .u64 p_rec, .param .u64 p_rows, .param .u64 p_res, .param .u64 p_flag, "
             ".param .u64 p_marks, .param .u64 p_first, .param .u64 p_last, .param .u64 p_c0, .param .u64 p_by)")
PARAMS = ("rec", "rows", "res", "flag", "marks", "first", "last", "c0", "by")
BYTES = {"s8": 1, "u8": 1, "s16": 2, "u16": 2, "s32": 4, "u32": 4, "f32": 4, "s64": 8, "u64": 8, "f64": 8}
B64, B32, F64, F32, PRED, IMM = "b64", "b32", "f64", "f32", "pred", "imm"   # (a register's type; imm: a number written)
DIST = "a distance"   # (V8b: of a shift: a number written, or a register of 32 bits)
# the forms, {mnemonic: (type of the destination, types of the sources)}: "b64" takes a register or a number of its type
FORMS = {"mov.b64": (B64, (B64,)), "mov.b32": (B32, (B32,)), "mov.f64": (F64, (F64,)), "mov.f32": (F32, (F32,)), "mov.u32": (B32, ("special",)),
         "mul.wide.u32": (B64, (B32, B32)), "neg.s64": (B64, (B64,)), "not.b64": (B64, (B64,)), "not.pred": (PRED, (PRED,)),
         "selp.b64": (B64, (B64, B64, PRED)), "selp.b32": (B32, (B32, B32, PRED)), "shl.b64": (B64, (B64, DIST)), "shr.s64": (B64, (B64, DIST)),
         "shr.u64": (B64, (B64, DIST)), "div.u64": (B64, (B64, B64)), "rem.u64": (B64, (B64, B64)), "mul.hi.u64": (B64, (B64, B64)), "min.u64": (B64, (B64, B64)), "clz.b64": (B32, (B64,)),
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
         ("bits", 1): "u8", ("integer", 16): "u64", ("bits", 16): "u64", ("truth value", 1): "u8", ("character", 4): "u32", ("binary64", 8): "f64", ("binary32", 4): "f32"}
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
    def __init__(self, text): self.probs = []; self.reg = {}; self.ins = []; self.labels = {}; self.functions = {}; self.read(text)
    def bad(self, what):
        if len(self.probs) < 8: self.probs.append(what)
    def read(self, text):
        lines = text.rstrip("\n").split("\n"); k = 0
        while k < len(lines) and lines[k].startswith("//"): k += 1
        self.notes = lines[:k]
        want = [".version 6.0", ".target sm_60", ".address_size 64"]
        if lines[k:k + 3] != want: self.bad("the head is not %s" % want); return
        k += 3
        while k < len(lines) and lines[k].startswith(".func "):   # (V8b) the functions, each to its brace at a line's beginning
            m = re.fullmatch(r"\.func \(\.param \.align 8 \.b8 r\[(\d+)\]\) (pa_\w+)\((.*)\)", lines[k])
            e = lines.index("}", k) if "}" in lines[k:] else -1
            if not m or e < 0 or lines[k + 1] != "{" or int(m.group(1)) % 8: self.bad("no function: %r" % lines[k]); return
            given = re.findall(r"^\.param \.(b64|f64) p|, \.param \.(b64|f64) p", m.group(3)); given = [a or b for a, b in given]   # (V8c: a word or a real)
            if m.group(3) != ", ".join(".param .%s p%d" % (ty, q + 1) for q, ty in enumerate(given)): self.bad("a function's parameters: %r" % lines[k]); return
            f = Text.__new__(Text); f.probs = self.probs; f.reg = {}; f.ins = []; f.labels = {}; f.functions = dict(self.functions); f.lines_of(lines[k + 2:e])
            if m.group(2) in self.functions: self.bad("the function %s twice" % m.group(2))
            self.functions[m.group(2)] = (given, int(m.group(1)) // 8, f); k = e + 1
        if lines[k:k + 2] != [SIGNATURE, "{"]: self.bad("no kernel behind the head"); return
        if lines[-1] != "}" or "}" in lines[k:-1]: self.bad("not one kernel"); return
        self.lines_of(lines[k + 2:-1])
    def call_of(self, block):
        """(V8b) the lines of a call's block as one instruction: the function, what it is given, the registers its words go to"""
        m = re.fullmatch(r"    \.param \.align 8 \.b8 (\w+)\[(\d+)\];", block[0]) if len(block) > 2 else None
        c = re.fullmatch(r"    call \((\w+)\), (\w+), \((.*)\);", block[1]) if m else None
        if not c or c.group(1) != m.group(1) or c.group(2) not in self.functions: self.bad("no call: %r" % block[:3]); return
        given, words, f = self.functions[c.group(2)]; args = c.group(3).split(", ")
        got = [re.fullmatch(r"    ld\.param\.(b64|f64) (%\w+), \[" + m.group(1) + r"\+(\d+)\];", l) for l in block[2:]]
        kinds = {i[2][0]: i[1][9:] for i in f.ins if i[1].startswith("st.param.")}   # (of each word of the result, as the function writes it)
        if len(args) != len(given) or int(m.group(2)) != 8 * words or None in got or [int(g.group(3)) for g in got] != [8 * q for q in range(words)] or any(kinds.get("[r+%s]" % g.group(3)) != g.group(1) for g in got): self.bad("a call of other words than the function has: %r" % block); return
        self.ins.append((None, "call", [c.group(2), args, [g.group(2) for g in got], given, [g.group(1) for g in got]], block[1].strip()))
    def lines_of(self, lines):
        block = None
        for l in lines:
            if l == "  {" and block is None: block = []; continue
            if l == "  }" and block is not None: self.call_of(block); block = None; continue
            if block is not None: block.append(l); continue
            s = l.strip()
            if re.fullmatch(r"// (PA/68: the routine at node \d+ \(routine \d+\); checks: .*|row: descriptor at \d+ of the record, \d+ dimensions, \d+ bytes an element)", s): self.notes.append(s); continue   # (V8g: a block's)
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
        if block is not None: self.bad("a call's block that does not end")

def number(x):
    if re.fullmatch(r"-?\d+|0x[0-9a-fA-F]+", x):
        v = int(x, 0) if x.startswith("0x") else int(x); return v - 2 ** 64 if v >= 2 ** 63 else v
    if re.fullmatch(r"\d+U|0x[0-9a-fA-F]+U", x): v = int(x[:-1], 0) if x.startswith("0x") else int(x[:-1]); return v - 2 ** 64 if v >= 2 ** 63 else v
    return None

def forms(t, function=None):
    """the forms and the registers of a kernel, or (V8b) of a function: its parameters and words of result"""
    bad = t.bad
    def operand(x, want, line):
        if want == "special": return x in ("%tid.x", "%ntid.x", "%ctaid.x", "%nctaid.x") or bad("no special register: %r" % line)
        if x.startswith("%"):
            if want == IMM: bad("a number is wanted: %r" % line)
            elif want == DIST: t.reg.get(x) == B32 or bad("%s is no distance: %r" % (x, line))
            elif want == "b32 or b64" and t.reg.get(x) in (B32, B64): pass   # (the low bits of a wider register: PTX takes them)
            elif x not in t.reg: bad("the register %s is not declared: %r" % (x, line))
            elif t.reg[x] != want: bad("%s is .%s where .%s is wanted: %r" % (x, t.reg[x], want, line))
        elif want in (B64, B32, IMM, DIST):
            v = number(x)
            if want == DIST and v is not None and not 0 < v < 64: bad("a shift by %d: %r" % (v, line))
            if v is None or (want == B32 and not 0 <= v < 2 ** 32): bad("no number of its type: %s in %r" % (x, line))
        elif want in (F64, F32):
            if not re.fullmatch(r"0d[0-9A-F]{16}" if want == F64 else r"0f[0-9A-F]{8}", x): bad("no pattern of its type: %s in %r" % (x, line))
        else: bad("no operand: %s in %r" % (x, line))
    called = set()
    for g, op, a, line in t.ins:
        if op == "label": continue
        if op == "call":
            called.add(a[0])
            for x, w in zip(a[1] + a[2], a[3] + a[4]): operand(x, w, line)
            continue
        if function and op in ("ld.param.b64", "st.param.b64", "ld.param.f64", "st.param.f64"):
            place = re.fullmatch(r"\[p(\d+)\]" if op[0] == "l" else r"\[r\+(\d+)\]", a[1 if op[0] == "l" else 0]) if len(a) == 2 else None
            q = int(place.group(1)) if place else -1
            if g is not None or not (1 <= q <= len(function[0]) and function[0][q - 1] == op[9:] if op[0] == "l" else 0 <= q < 8 * function[1] and q % 8 == 0): bad("no parameter and no word of the function's: %r" % line)
            else: operand(a[0 if op[0] == "l" else 1], op[9:], line)
            continue
        if function and (".global." in op or op.startswith("ld.") or op.startswith("st.") or op == "mov.u32" or op.startswith("atom.") or op.startswith("red.")): bad("a function reaches beyond its registers: %r" % line); continue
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
    if function and (not t.ins or t.ins[-1][1] != "ret" or sorted(i[2][0] for i in t.ins if i[1].startswith("st.param.")) != sorted("[r+%d]" % (8 * q) for q in range(function[1]))): bad("a function that does not end with its words written once each")
    return called

def problems(text, captures, result, slices):
    """what is wrong with one body's PTX: captures and result as the verdict prints them, `slices` the element reads of the dump"""
    t = Text(text)
    if t.probs: return t.probs
    bad = t.bad; ins = t.ins
    # ---- the forms and the registers ----
    called = forms(t); wanted = set()
    for name, (given, words, f) in reversed(list(t.functions.items())):
        if name in called | wanted: wanted |= forms(f, (given, words))
        else: bad("the function %s is not called" % name)
    if t.probs: return t.probs
    overflow_on = any("checks: overflow on" in l for l in t.notes)
    # ---- the frame of the text: the preamble, the grid's loop, the ends ----
    n = len(PREAMBLE)
    if [i[3].rstrip(";") for i in ins[:n]] != PREAMBLE: bad("the preamble is not the eight parameters and the grid's numbers"); return t.probs
    if "PA_NEXT" not in t.labels or [i[3] for i in ins[-NE:]] != ENDS: bad("the end is not the step, the flag, the marks and the return"); return t.probs
    top = t.labels["PA_NEXT"]
    if [i[3] for i in ins[top + 1:top + 6]] != ["setp.ge.u64 %over, %j, %n;", "@%over bra PA_DONE;", "add.u64 %k, %first, %j;", "mul.lo.s64 %ctl, %j, %by;", "add.s64 %ctl, %ctl, %c0;"]:
        bad("an iteration does not begin with its number and its control"); return t.probs
    def targets(i): return i[2][2] if i[1] == "call" else [i[2][0]]
    written = [i[2][0] for i in ins[:top] if i[1] not in ("label", "bra", "ret", "call") and not i[1].startswith("st.")]
    kept = set(written) - {"%j"}   # (what the head gives and the loop reads)
    for i in ins[top:-NE]:
        if i[1] not in ("label", "bra", "ret") and not i[1].startswith("st.") and set(targets(i)) & (kept | {"%j", "%over"} | OWN) and i[3] != "setp.ge.u64 %over, %j, %n;":
            bad("the loop writes what the head gave: %r" % i[3])
    if any(i[1] in ("div.u64", "rem.u64") for i in ins[top:-NE]): bad("a division of words outside the functions")
    for i in ins[n:top]:
        if i[0] is not None or i[1] in ("label", "bra", "ret", "call") or i[1].startswith("st."): bad("the head does more than load the record: %r" % i[3])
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
    def words(tag, x, y): v = (tag, x, y); return v if len(repr(v)) < 600 else opaque()   # (V8b) a logical operation, as long as it is short
    reads = 0; halves = {0: 0, 8: 0}; stored = {0: 0, 8: 0}; judged = {}   # halves, stored: (V8b) the reads and writes of the words of 128 bits; judged: the register of a real result -> its line, until it is tested
    def element(address, ty, line, load):
        """the terms of an address: a captured row's element, a bound's place, the result's element"""
        nonlocal reads
        terms = list(address[1]) if address[0] == "sum" else [address]
        if not load:
            w = result[1]; good = ("mem", "res"); half = 8 if w == 16 and ("n", 8) in terms else 0
            if half: terms.remove(("n", 8))
            for x in terms:
                if x[0] == "mul" and x[2] == ("n", w) and x[1][0] == "sub" and x[1][2] == ("mem", "first"):
                    k = x[1][1]
                    if sorted(terms, key=repr) != sorted([good, x], key=repr): break
                    if (("lt", k, ("mem", "first")), False) not in facts or (("gt", k, ("mem", "last")), False) not in facts: bad("the result written without both tests of its index: %r" % line)
                    elif KINDS.get((result[0], w), "").replace("s", "x").replace("u", "x") != ty.replace("s", "x").replace("u", "x"): bad("the result's element is no .%s: %r" % (ty, line))
                    stored[half] += 1; return
            bad("a store elsewhere than into the result's element: %r" % line); return
        if ("mem", "rows") in terms:
            for at, c in rows.items():
                if ("rec", at, "u64") in terms:
                    half = 8 if c[3] == 16 and ("n", 8) in terms else 0
                    dims = c[4]; rest = [x for x in terms if x not in (("mem", "rows"), ("rec", at, "u64"), ("rec", at + 8, "u64")) + ((("n", 8),) if half else ())]
                    if ("rec", at + 8, "u64") not in terms or len(rest) != dims: bad("an element's place is not the row's with a term a dimension: %r" % line); return
                    for d in range(dims):
                        lw, up, st = (("rec", at + 16 + 8 * (p * dims + d), "u64") for p in range(3))
                        hit = [x for x in rest if x[0] == "mul" and x[2] == st and x[1][0] == "sub" and x[1][2] == lw]
                        if len(hit) != 1: bad("no term (subscript - lw) * st of dimension %d: %r" % (d + 1, line)); return
                        sub = hit[0][1][1]
                        if (("lt", sub, lw), False) not in facts or (("gt", sub, up), False) not in facts: bad("an element read without both tests of subscript %d: %r" % (d + 1, line))
                    if KINDS.get((c[2], c[3])) != ty: bad("an element of %s, %d bytes, read as .%s: %r" % (c[2], c[3], ty, line))
                    if c[3] == 16: halves[half] += 1
                    reads += half == 0; return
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
        if op == "call":   # (V8b) a quotient behind the tests of its operands; (V8g) a block's function is the body's with _h behind it
            a = [a[0].removesuffix("_h")] + a[1:]
            if a[0] in ("pa_wover", "pa_wmod"):
                xl, xh, yl, yh = (value(x) for x in a[1])
                if (("eq", words("or.b64", yl, yh), ("n", 0)), False) not in facts: bad("a divisor not tested against 0: %r" % line)
                least = ("eq", words("or.b64", words("xor.b64", xh, ("n", LEAST)), xl), ("n", 0)); minus = ("eq", words("and.b64", yl, yh), ("n", -1))
                if a[0] == "pa_wover" and overflow_on and not any((("and",) + p, False) in facts for p in ((least, minus), (minus, least))): bad("the least integer by -1 is not kept from the division: %r" % line)
            elif a[0] in ("pa_wipow", "pa_wpow"):   # (V8c) a power of integers: behind the test that its exponent is not below 0; to its first product that leaves them where that is checked
                n, stop = value(a[1][-2]), value(a[1][-1])
                if (("lt", n, ("n", 0)), False) not in facts: bad("an exponent not tested against 0: %r" % line)
                if stop != ("n", -1 if overflow_on else 0): bad("a power that goes on otherwise than the overflow check says: %r" % line)
            elif a[0] not in ("pa_wmul", "pa_wshl", "pa_wrpow"): bad("a body calls %s: %r" % (a[0], line))
            for x, w in zip(a[2], a[4]):
                env[x] = opaque(); judged.pop(x, None)
                if w == F64: judged[x] = line   # (V8c: a real result as any)
            continue
        if op.startswith("ld.param."): env[a[0]] = ("mem", a[0][1:]); continue
        if op.startswith("ld.global."):
            m = re.fullmatch(r"\[(%\w+)(?:\+(\d+))?\]", a[1]); base = value(m.group(1)); at = int(m.group(2) or 0); ty = op[len("ld.global."):]
            if base == ("mem", "rec"):
                fields = {}
                for c in rows.values():
                    for f in range(2 + 3 * c[4]): fields[c[0] + 8 * f] = "u64"
                for c in scalars.values():
                    fields[c[0]] = KINDS.get((c[2], c[3]))
                    if c[3] == 16: fields[c[0] + 8] = "u64"
                if fields.get(at) != ty: bad("the record read where no capture of that type lies: %r" % line)
                env[a[0]] = ("rec", at, ty)
            else: element(add(base, ("n", at)) if at else base, ty, line, True); env[a[0]] = opaque()
            if i < top and base != ("mem", "rec"): bad("the head reads more than the record: %r" % line)
            continue
        if op.startswith("st.global."):
            m = re.fullmatch(r"\[(%\w+)(\+8)?\]", a[0])
            if not m or (m.group(2) and result[1] != 16): bad("a store with an offset: %r" % line); continue
            if a[1] in judged: bad("a real result stored before its test: %r" % line)
            element(add(value(m.group(1)), ("n", 8)) if m.group(2) else value(m.group(1)), op[len("st.global."):], line, False); continue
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
        elif op in ("or.b64", "xor.b64", "and.b64"): v = words(op, src[0], src[1])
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
    if halves[0] != halves[8] or (result[1] == 16 and stored[0] != stored[8]): bad("a value of 128 bits read or written by one of its words")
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
# (V8c) the first product by a function: what it computes is not this reader's
POWER = GOOD.replace(SIGNATURE, """.func (.param .align 8 .b8 r[8]) pa_wrpow(.param .f64 p1, .param .b64 p2)
{
  .reg .f64 %a, %q;
  .reg .b64 %n;
  ld.param.f64 %a, [p1];
  ld.param.b64 %n, [p2];
  mul.rn.f64 %q, %a, %a;
  st.param.f64 [r+0], %q;
  ret;
}
""" + SIGNATURE, 1).replace("  mul.rn.f64 %v2, %v1, 0d4000000000000000;\n", """  {
    .param .align 8 .b8 pa_r[8];
    call (pa_r), pa_wrpow, (%v1, %c2);
    ld.param.f64 %v2, [pa_r+0];
  }
""", 1)
POWER_WRONG = [("a function's real yielded as a word", "st.param.f64 [r+0], %q", "st.param.b64 [r+0], %n"), ("a real given for a word", "(%v1, %c2)", "(%v1, %v1)"), ("a word given for a real", "(%v1, %c2)", "(%c2, %c2)"),
               ("a call's real not tested", "  @%p4 bra PA_FLAG;\n", ""), ("a call's real taken as a word", "ld.param.f64 %v2, [pa_r+0]", "ld.param.b64 %l11, [pa_r+0]"), ("a function's product without its rounding", "mul.rn.f64 %q", "mul.f64 %q"),
               ("a parameter loaded as another type", "ld.param.f64 %a, [p1]", "ld.param.b64 %n, [p1]"), ("a function that fuses", "mul.rn.f64 %q, %a, %a", "fma.rn.f64 %q, %a, %a, %a")]
# and a quotient's place taken by a power of integers
WHOLE_POWER = GOOD.replace(SIGNATURE, """.func (.param .align 8 .b8 r[16]) pa_wipow(.param .b64 p1, .param .b64 p2, .param .b64 p3)
{
  .reg .b64 %a, %n, %stop;
  ld.param.b64 %a, [p1];
  ld.param.b64 %n, [p2];
  ld.param.b64 %stop, [p3];
  st.param.b64 [r+0], %a;
  st.param.b64 [r+8], %n;
  ret;
}
""" + SIGNATURE, 1).replace("  div.s64 %l5, %k, %l4;\n", """  setp.lt.s64 %p4, %c2, 0;
  @%p4 bra PA_FLAG;
  {
    .param .align 8 .b8 pa_r[16];
    call (pa_r), pa_wipow, (%k, %c2, 0);
    ld.param.b64 %l5, [pa_r+0];
    ld.param.b64 %l10, [pa_r+8];
  }
""", 1)
WHOLE_WRONG = [("an exponent not tested", "  setp.lt.s64 %p4, %c2, 0;\n  @%p4 bra PA_FLAG;\n", ""), ("another number tested", "setp.lt.s64 %p4, %c2, 0", "setp.lt.s64 %p4, %k, 0"),
               ("a power that stops where nothing is checked", "(%k, %c2, 0)", "(%k, %c2, -1)")]
# (V8b) a body of 128-bit integers: a[i] OVER c + a[i], by a function that divides (what it computes is not this reader's)
WIDE = """// PA/68: the self-test's body of 128 bits; checks: overflow on, real on, bounds always
// result: 16 bytes an element
// row: descriptor at 16 of the record, 1 dimensions, 16 bytes an element
.version 6.0
.target sm_60
.address_size 64
.func (.param .align 8 .b8 r[16]) pa_wdivide(.param .b64 p1, .param .b64 p2, .param .b64 p3)
{
  .reg .b64 %l, %h, %n;
  .reg .b32 %d;
  .reg .pred %p;
  ld.param.b64 %l, [p1];
  ld.param.b64 %h, [p2];
  ld.param.b64 %n, [p3];
  min.u64 %n, %n, 64;
  cvt.u32.u64 %d, %n;
  setp.ne.s64 %p, %h, 0;
  @%p bra HIGH;
  div.u64 %l, %l, %n;
HIGH:
  shr.u64 %h, %h, %d;
  st.param.b64 [r+0], %l;
  st.param.b64 [r+8], %h;
  ret;
}
.func (.param .align 8 .b8 r[16]) pa_wover(.param .b64 p1, .param .b64 p2, .param .b64 p3, .param .b64 p4)
{
  .reg .b64 %a, %b, %c, %d, %e, %f;
  ld.param.b64 %a, [p1];
  ld.param.b64 %b, [p2];
  ld.param.b64 %c, [p3];
  ld.param.b64 %d, [p4];
  {
    .param .align 8 .b8 q[16];
    call (q), pa_wdivide, (%a, %b, %c);
    ld.param.b64 %e, [q+0];
    ld.param.b64 %f, [q+8];
  }
  xor.b64 %f, %f, %d;
  st.param.b64 [r+0], %e;
  st.param.b64 [r+8], %f;
  ret;
}
""" + SIGNATURE + """
{
  .reg .b64 %rec, %rows, %res, %flag, %marks, %first, %last, %c0, %by, %n, %j, %stride, %tid64, %k, %ctl, %unit, %place;
  .reg .b32 %block, %threads, %thread, %blocks, %one, %at, %least, %room;
  .reg .pred %over, %full;
  .reg .b64 %l<12>;
  .reg .pred %p<15>;
  .reg .b64 %r1base, %r1off, %r1lw1, %r1up1, %r1st1;
  .reg .b64 %c2, %c2h;
  .reg .b64 %v1, %v1h, %v2, %v2h, %v3, %v3h;
""" + "".join("  %s;\n" % l for l in PREAMBLE) + """  ld.global.u64 %r1base, [%rec+16];
  ld.global.u64 %r1off, [%rec+24];
  add.u64 %r1base, %r1base, %r1off;
  add.u64 %r1base, %r1base, %rows;
  ld.global.u64 %r1lw1, [%rec+32];
  ld.global.u64 %r1up1, [%rec+40];
  ld.global.u64 %r1st1, [%rec+48];
  ld.global.u64 %c2, [%rec+64];
  ld.global.u64 %c2h, [%rec+72];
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
  ld.global.u64 %v1, [%l1];
  ld.global.u64 %v1h, [%l1+8];
  or.b64 %l4, %c2, %c2h;
  setp.eq.s64 %p4, %l4, 0;
  @%p4 bra PA_FLAG;
  xor.b64 %l5, %v1h, 0x8000000000000000;
  or.b64 %l6, %l5, %v1;
  and.b64 %l7, %c2, %c2h;
  setp.eq.s64 %p5, %l6, 0;
  setp.eq.s64 %p6, %l7, -1;
  and.pred %p7, %p5, %p6;
  @%p7 bra PA_FLAG;
  {
    .param .align 8 .b8 pa_r[16];
    call (pa_r), pa_wover, (%v1, %v1h, %c2, %c2h);
    ld.param.b64 %v2, [pa_r+0];
    ld.param.b64 %v2h, [pa_r+8];
  }
  add.u64 %v3, %v2, %v1;
  add.u64 %v3h, %v2h, %v1h;
  setp.lt.s64 %p8, %k, %first;
  setp.gt.s64 %p9, %k, %last;
  or.pred %p10, %p8, %p9;
  @%p10 bra PA_FLAG;
  sub.s64 %l8, %k, %first;
  mul.lo.s64 %l9, %l8, 16;
  add.s64 %l10, %res, %l9;
  st.global.u64 [%l10], %v3;
  st.global.u64 [%l10+8], %v3h;
""" + "".join(("%s\n" if l.endswith(":") else "  %s\n") % l for l in ENDS) + "}\n"
WIDE_CAPTURES = [(16, 40, "integer", 16, 1), (64, 16, "integer", 16, 0)]
WIDE_WRONG = [("the high word read as the low one", "ld.global.u64 %v1h, [%l1+8]", "ld.global.u64 %v1h, [%l1]"), ("the high word read further on", "[%l1+8]", "[%l1+16]"),
              ("the high word not read", "  ld.global.u64 %v1h, [%l1+8];\n", "  mov.b64 %v1h, 0;\n"), ("the high word not written", "  st.global.u64 [%l10+8], %v3h;\n", ""),
              ("the high word written over the low one", "st.global.u64 [%l10+8], %v3h", "st.global.u64 [%l10], %v3h"), ("half a width as the result's", "mul.lo.s64 %l9, %l8, 16", "mul.lo.s64 %l9, %l8, 8"),
              ("a scalar's high word elsewhere", "[%rec+72]", "[%rec+80]"), ("the divisor not tested", "  @%p4 bra PA_FLAG;\n", ""), ("one word of the divisor tested", "or.b64 %l4, %c2, %c2h", "or.b64 %l4, %c2, %c2"),
              ("the least integer by -1", "  @%p7 bra PA_FLAG;\n", ""), ("a word of a call left out", "    ld.param.b64 %v2h, [pa_r+8];\n", ""), ("a call's words the other way", "[pa_r+0];\n    ld.param.b64 %v2h, [pa_r+8]", "[pa_r+8];\n    ld.param.b64 %v2h, [pa_r+0]"),
              ("a call of too few words", "(%v1, %v1h, %c2, %c2h)", "(%v1, %v1h, %c2)"), ("a call of no function", "call (pa_r), pa_wover", "call (pa_r), pa_wmod"), ("the body calls the inner function", "call (pa_r), pa_wover, (%v1, %v1h, %c2, %c2h)", "call (pa_r), pa_wdivide, (%v1, %v1h, %c2)"),
              ("a call's register of another type", "    ld.param.b64 %v2, [pa_r+0]", "    ld.param.b64 %p11, [pa_r+0]"), ("a call that writes what the head gave", "    ld.param.b64 %v2, [pa_r+0]", "    ld.param.b64 %first, [pa_r+0]"),
              ("a block that does not end", "    ld.param.b64 %v2h, [pa_r+8];\n  }\n", "    ld.param.b64 %v2h, [pa_r+8];\n"), ("a function that is not called", "    call (q), pa_wdivide, (%a, %b, %c);", "    call (q), pa_wdivides, (%a, %b, %c);"),
              ("a function that loads", "  min.u64 %n, %n, 64;", "  ld.global.u64 %n, [%n];"), ("a function that stores", "  min.u64 %n, %n, 64;", "  st.global.u64 [%n], %n;"), ("a function that asks for its thread", "  cvt.u32.u64 %d, %n;", "  mov.u32 %d, %tid.x;"),
              ("a distance of 64 bits", "shr.u64 %h, %h, %d", "shr.u64 %h, %h, %n"), ("a distance beyond the width", "shr.u64 %h, %h, %d", "shr.u64 %h, %h, 64"), ("a word of a function's result left out", "  st.param.b64 [r+8], %h;\n", ""),
              ("a parameter the function has not", "  ld.param.b64 %n, [p3];", "  ld.param.b64 %n, [p4];"), ("a branch out of a function", "@%p bra HIGH", "@%p bra PA_FLAG"), ("a division in the body", "  or.b64 %l4, %c2, %c2h;", "  or.b64 %l4, %c2, %c2h;\n  div.u64 %l11, %v1, %l4;")]
def self_test():
    p = problems(GOOD, GOOD_CAPTURES, ("binary64", 8), 1)
    if p: print("ptxbody: self-test: the good text is refused: %s" % p); return 1
    p = problems(WIDE, WIDE_CAPTURES, ("integer", 16), 1)
    if p: print("ptxbody: self-test: the good text of 128 bits is refused: %s" % p); return 1
    for name, good in (("with a power of a real", POWER), ("with a power of integers", WHOLE_POWER)):
        p = problems(good, GOOD_CAPTURES, ("binary64", 8), 1)
        if p: print("ptxbody: self-test: the good text %s is refused: %s" % (name, p)); return 1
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
    for name, old, new in WIDE_WRONG:
        if WIDE.count(old) != 1: print("ptxbody: self-test: %s: planted at %d places" % (name, WIDE.count(old))); missed += 1; continue
        if not problems(WIDE.replace(old, new), WIDE_CAPTURES, ("integer", 16), 1): print("ptxbody: self-test: not found: %s" % name); missed += 1
    for good, cases in ((POWER, POWER_WRONG), (WHOLE_POWER, WHOLE_WRONG)):   # (V8c)
        for name, old, new in cases:
            if good.count(old) != 1: print("ptxbody: self-test: %s: planted at %d places" % (name, good.count(old))); missed += 1; continue
            if not problems(good.replace(old, new), GOOD_CAPTURES, ("binary64", 8), 1): print("ptxbody: self-test: not found: %s" % name); missed += 1
    n = len(wrong) + len(WIDE_WRONG) + len(POWER_WRONG) + len(WHOLE_WRONG); print("ptxbody: self-test: %d of %d wrong texts found" % (n - missed, n))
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

def unmarked(key, text):
    """one text of those that differ by numbers of instructions alone"""
    names = {}; return key.sub(lambda m: names.setdefault(m.group(0), "%%#%d" % len(names)), re.sub(r"(?m)^//.*\n", "", text))

def wrong_in_a_routine(text):
    """[(what, the text with it)]: defects in the part of a routine, whose registers end in the number of its call: `%v12_1`"""
    r = re.findall(r"(?m)^  \.reg \.\w+ (%v\d+_\d+);\n", text); out = []
    used = [v for v in r if len(re.findall(re.escape(v) + r"\b", text)) > 2]   # (declared, written, read)
    if used:
        v = used[-1]; at = text.rindex(v)
        out = [("a register of a routine never declared", re.sub(r"(?m)^  \.reg \.\w+ %s;\n" % re.escape(v), "", text)), ("a register declared twice", text.replace("  .reg .pred %over", "  .reg .b32 %s;\n  .reg .pred %%over" % v, 1)),
               ("a register read that is never declared", text[:at] + v + "9" + text[at + len(v):])]
    back = re.search(r"(?m)^PA_BACK_\d+:\n", text)
    if back: out.append(("no label to come back to", text.replace(back.group(0), "", 1)))
    return out

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pa68ir", default=""); ap.add_argument("--cuda", default=""); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--hand", metavar="TOOL", help="put texts in parts together by this program"); ap.add_argument("programs", nargs="*")
    a = ap.parse_args()
    if a.self_test and self_test(): return 1
    if a.hand and not a.programs: ap.error("--hand is for programs")
    if not a.programs: return 0
    def beside(name):
        spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    ptx = beside("ptx-check"); ptx.ARCHS = ARCHS
    ptxas, nvdisasm = ptx.toolkit(a.cuda)
    if not ptxas: print("ptxbody: ptxas and nvdisasm: not tried (no CUDA Toolkit)"); return 0
    work = tempfile.mkdtemp(prefix="ptxbody.", dir=os.environ.get("TMPDIR")); fails = []; texts = {}; refused = 0
    names = re.compile(r"%[vxs]\d+|\bL\d+\b"); parts = {}; handed = []; whole = {}; read = set(); without = set()   # (V8g: the bodies in parts; the programs with them; what the layer made of them)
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
                    elif text and "`" in text:   # (V8g) in parts
                        parts.setdefault(unmarked(names, text), "%s: body routine %d" % (f, r))
                        if f not in handed: handed.append(f)
                    elif text: texts.setdefault(unmarked(names, text), (text, "%s: body routine %d" % (f, r)))
            if a.hand:   # (V8g) put together
                devtext = beside("devtext-check")
                def together(f): kept = []; return devtext.check(a.pa68ir.split(), f, a.hand, kept)[0], kept
                for said, kept in pool.map(together, handed):
                    if not kept: fails += said   # (what the reader says of the texts stands in check-vec; here it is why there are none)
                    for name, body, routines, made in kept:
                        if made is None: without.add(unmarked(names, body)); continue
                        read.add(unmarked(names, body)); whole.setdefault(unmarked(names, made), (made, name))
                texts.update(whole)
            fails += ["%s: its text is in parts and was not put together" % where for key, where in parts.items() if key not in read | without]
            def judge(item):
                text, where = item; d = tempfile.mkdtemp(dir=work); found, tried = ptx.machine(ptxas, nvdisasm, text, d); shutil.rmtree(d, ignore_errors=True)
                return ["%s: %s: %s" % (where, arch, what) for arch, what in found]
            for x in pool.map(judge, texts.values()): fails += x
            if a.self_test and whole:   # (V8g) ptxas alone, over the texts put together: the longest, and that of the most calls
                some = {max((t for t, _ in whole.values()), key=len), max((t for t, _ in whole.values()), key=lambda t: t.count("PA_BACK_"))}
                plants = [x for t in sorted(some) for x in wrong_in_a_routine(t)]
                missed = [what for (what, _), told in zip(plants, pool.map(judge, [(t, what) for what, t in plants])) if not any("ptxas --fmad" in x for x in told)]
                for what in missed: fails.append("self-test: ptxas says nothing of a text put together with " + what)
                if len(plants) < 4: fails.append("self-test: %d defects could be planted into the texts put together" % len(plants))
                print("ptxbody: self-test: %d of %d texts put together and made wrong in a routine's part refused by ptxas" % (len(plants) - len(missed), len(plants)))
    finally: shutil.rmtree(work, ignore_errors=True)
    for x in fails: print("PTXBODY FAIL: " + x)
    print("ptxbody: %d distinct texts of %d programs through ptxas and nvdisasm (%s) for %s: %d problems%s"
          % (len(texts), len(a.programs), os.path.dirname(ptxas), " ".join(ARCHS), len(fails), "; %d compilations refused by the front end" % refused if refused else ""))
    if a.hand: print("ptxbody: %d of them put together by the layer from the parts of %d loops and the routines they are handed; %d loops only that no routine of their program fits or that the layer keeps"
                     % (len(whole), len(read), len(without - read)))
    return 1 if fails or not texts or a.hand and not whole else 0

if __name__ == "__main__":
    threading.stack_size(16 << 20)
    sys.exit(main())
