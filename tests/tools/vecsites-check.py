#!/usr/bin/env python3
"""vecsites-check.py --compiler "PA68C [FLAGS]" [--expect FILE] PROGRAM: the tables of sites of a program's vector generators
(X172b, plan/x172_design.md 5.1; rt/c/pa68vec.h) read out of the texts the compiler writes, natively (with and without
--opt) and through C, and compared with FILE (default PROGRAM with .sites for .a68).  No run shows what a table says:
the scheduler reads it (V11), placement changes no value.  A line of FILE (and of the output with --print):

    site K at LINE:COLUMN: dims D bounds BOUNDS loop L elem E mode MODE; consumers N, writes W, reads R, escapes X
    site K consumer KIND op O at LINE:COLUMN: depth D, shared S
    profile P: read R, written W, binary64 A, binary32 B, integer I, conversions C, branches X, flags F

BOUNDS the constant bounds of the first four dimensions ("[1:3, 0:9]", "?" for a bound known only when the generator is
elaborated, "-" for no row), L the loop depth in its routine, E the bytes of an element that may lie where a device
computes (0: none), MODE the generated mode's spelling (natively; the C text has no descriptors, and its lines are
compared without it).  (X177a) Format 2: W and R are host writes and reads (0 none, 1 only before the first consumer, 2 after
a consumer, -1 unknown), X the escapes' bits, and a line a consumer (offer real, int, widen, entier: the library's work; body:
a DPAR FOR's), with the operation's code, its position, its loop depth and the loops it shares with the generator, as the
pass VECSITES (src/ir/vecsites.a68) found them.  A site that the optimiser removed is "site K unknown".  The format word and
the header's count are checked as well.  (V7a) Format 3 where a consumer of the unit's sites is a body, else 2: a body's
line says what (the bits of DEVSUBSET's verdict: 1 eligible, 2 binary64, 4 binary32) and op (its profile, 1 up, 0 none),
and the profiles the header names follow the unit's lines (one pass through the body: the bytes read and written, the
operations by class, flags 1 a loop of its own).  --opt-expect FILE gives the optimised native text a golden of its own;
--c-compiler gives the C text a compiler of its own (a module compiled for linking needs the interfaces its engine made),
--c-expect a golden of its own."""
import argparse, os, re, shutil, subprocess, sys, tempfile, threading
threading.stack_size(16 << 20)
import limited   # the check tools' limits (V3): every program run through it

UNKNOWN = -9223372036854775808

def run(cmd, out):
    r = limited.run_limited(["bash", "-c", 'ulimit -s 8388608; exec "$@"', "x"] + cmd + ["-o", out], 900)
    return r.returncode, (r.stderr or "")

def native_uses(text):
    """{unit: [(kind, what, op, access, shared, depth, node)]} from the lines behind pa_vecuses_U: (X177a)"""
    uses = {}; lines = text.split("\n")
    for k, l in enumerate(lines):
        m = re.match(r"^pa_vecuses_(\d+):$", l)
        if not m: continue
        recs = []; j = k + 1
        while j + 1 < len(lines) and lines[j].strip().startswith(".long") and lines[j + 1].strip().startswith(".quad"):
            a = [int(x) for x in lines[j].strip()[5:].split(",")]; nd = int(lines[j + 1].strip()[5:])
            if len(a) != 6: break
            recs.append(tuple(a) + (nd,)); j += 2
        uses[int(m.group(1))] = recs
    return uses

def native_profiles(text):
    """{unit: [(8 numbers)]} from the lines behind pa_vecprofiles_U: (V7a)"""
    profs = {}; lines = text.split("\n")
    for k, l in enumerate(lines):
        m = re.match(r"^pa_vecprofiles_(\d+):$", l)
        if not m: continue
        recs = []; j = k + 1
        while j < len(lines) and lines[j].strip().startswith(".long"):
            a = [int(x) for x in lines[j].strip()[5:].split(",")]
            if len(a) != 8: break
            recs.append(tuple(a)); j += 1
        profs[int(m.group(1))] = recs
    return profs

def c_profiles(text):
    profs = {}
    for m in re.finditer(r"static const pa_vecprofile pa_vecprofiles_(\d+)\[\] = \{\n(.*?)\n\};", text, re.S):
        recs = []
        for l in m.group(2).split("\n"):
            mm = re.match(r"\{ " + ", ".join([r"(-?\d+)"] * 8) + r" \}$", l.strip().rstrip(","))
            assert mm, l
            recs.append(tuple(int(x) for x in mm.groups()))
        profs[int(m.group(1))] = recs
    return profs

def native_tables(text):
    """{unit: [(format, site, node, desc, elem, dims, loop, bounds, v11, cons)]} from the .long/.quad lines behind pa_vecsites_U:"""
    tables = {}; lines = text.split("\n"); i = 0
    names = {}
    for k, l in enumerate(lines):
        m = re.match(r"^pa_name_(\d+):$", l)
        if m and k + 1 < len(lines):
            s = re.match(r'\s*\.string "(.*)"$', lines[k + 1])
            if s: names["pa_desc_" + m.group(1)] = s.group(1)
    while i < len(lines):
        m = re.match(r"^pa_vecsites_(\d+):$", lines[i])
        if not m: i += 1; continue
        un = int(m.group(1)); words = []; i += 1
        def take(kind, count):
            nonlocal i
            w = lines[i].strip(); assert w.startswith(kind), (un, lines[i]); i += 1
            v = [x.strip() for x in w[len(kind):].split(",")]; assert len(v) == count, (un, lines[i - 1]); return v
        recs = []
        while True:
            if i >= len(lines) or not re.match(r"\.long \d+,", lines[i].strip()): break
            fs = take(".long", 2); a = take(".quad", 3); dl = take(".long", 2); bd = take(".quad", 8); v11 = take(".long", 4); cons = take(".quad", 1)
            recs.append((int(fs[0]), int(fs[1]), int(a[0]), names.get(a[1], a[1]), int(a[2]), int(dl[0]), int(dl[1]), [int(x) for x in bd], [int(x) for x in v11], cons[0]))
        tables[un] = recs
    return tables

def c_uses(text):
    uses = {}
    for m in re.finditer(r"static const pa_vecuse pa_vecuses_(\d+)\[\] = \{\n(.*?)\n\};", text, re.S):
        recs = []
        for l in m.group(2).split("\n"):
            mm = re.match(r"\{ (-?\d+), (-?\d+), (-?\d+), (-?\d+), (-?\d+), (-?\d+), (-?\d+) \}$", l.strip().rstrip(","))
            assert mm, l
            recs.append(tuple(int(x) for x in mm.groups()))
        uses[int(m.group(1))] = recs
    return uses

def c_tables(text):
    tables = {}
    for m in re.finditer(r"static const pa_vecsite pa_vecsites_(\d+)\[\] = \{\n(.*?)\n\};", text, re.S):
        recs = []
        for l in m.group(2).split("\n"):
            l = l.strip().rstrip(",")
            mm = re.match(r"\{ (-?\d+), (-?\d+), (-?\d+), (\w+), (.+?), (-?\d+), (-?\d+), \{ (.*?) \}, (-?\d+), (-?\d+), (-?\d+), (-?\d+), ((?:\(const pa_vecuse \*\) )?\w+(?: \+ \d+)?) \}$", l)
            assert mm, l
            elem = mm.group(5).replace("(int64_t)", "")
            bd = [UNKNOWN if b.strip().startswith("(int64_t)(-9223372036854775807") else int(b) for b in mm.group(8).split(",")]
            recs.append((int(mm.group(1)), int(mm.group(2)), int(mm.group(3)), None, elem, int(mm.group(6)), int(mm.group(7)), bd,
                         [int(mm.group(i)) for i in (9, 10, 11, 12)], mm.group(13)))
        tables[int(m.group(1))] = recs
    return tables

def native_calls(text):
    """per site (unit, k) of the program's units, what its generator's instructions call: the referent by pa_x_vec_d or
    pa_x_heap_d, the storage's initialisation with the site's record, with the heap's 1, or none (the comment of an io_heap
    instruction, # %N heap MODE B K at ..., begins the stretch)"""
    calls = {}; cur = None
    for l in text.split("\n"):
        m = re.match(r"^# %\d+ (\S+) (-?\d+) (-?\d+) (-?\d+) at ", l)
        if m:
            cur = None
            if m.group(1) == "heap" and int(m.group(4)) > 0: cur = int(m.group(4)); calls.setdefault(cur, []).append(["?", "none", None])
            continue
        if cur is None: continue
        c = calls[cur][-1]
        mm = re.match(r"\s*leaq pa_vecsites_(\d+)\+(\d+)\(%rip\), %(rcx|r8)$", l)
        if mm:
            if int(mm.group(2)) != 128 * cur: c[2] = "the record %d handed in for site %d" % (int(mm.group(2)) // 128, cur)
            if mm.group(3) == "r8": c[1] = "site"
            continue
        if re.match(r"\s*movl \$1, %r8d$", l): c[1] = "heap"
        elif re.match(r"\s*call pa_x_vec_d$", l): c[0] = "vec"
        elif re.match(r"\s*call pa_x_heap_d$", l) and c[0] == "?": c[0] = "heap"
        elif re.match(r"\s*call pa_n_init_storage$", l): cur = None
    return calls

def c_calls(text):
    """per site k, through C: the referent made by pa_x_vec_c, and how many row allocations name the site's record"""
    calls = {}
    for m in re.finditer(r"\.p = \(pa_vec_on \? pa_x_vec_c\([^;]*?&pa_vecsites_\d+\[(\d+)\]\)", text): calls.setdefault(int(m.group(1)), [0, 0])[0] += 1
    for m in re.finditer(r"->data = \(char \*\)\(pa_vec_on \? pa_x_vec_c\([^;]*?&pa_vecsites_\d+\[(\d+)\]\)", text): calls.setdefault(int(m.group(1)), [0, 0])[1] += 1
    return calls

def render_calls(text, native, nsites):
    out = []
    if native:
        calls = native_calls(text)
        for k in range(1, nsites + 1):
            for ref, init, bad in calls.get(k, []):
                out.append("site %d calls: referent %s, storage %s" % (k, ref, init) + ("" if bad is None else " (" + bad + ")"))
    else:
        calls = c_calls(text)
        for k in range(1, nsites + 1):
            ref, rows = calls.get(k, [0, 0])
            out.append("site %d C calls: referent %s, rows %d" % (k, "vec" if ref else "heap", rows))
    return out

def positions(text, native):
    pos = {}
    if native:
        on = False
        for l in text.split("\n"):
            if re.match(r"^pa\w*npos:$", l): on = True; continue
            if on:
                m = re.match(r"\s*\.long (\d+), (\d+), (\d+), (\d+)$", l)
                if not m: on = False; continue
                pos[int(m.group(1))] = (int(m.group(3)), int(m.group(4)))
    else:
        m = re.search(r"static const int32_t pa_npos\[\]\[4\] = \{\n(.*?)\n\};", text, re.S)
        if m:
            for mm in re.finditer(r"\{ (\d+), (\d+), (\d+), (\d+) \}", m.group(1)): pos[int(mm.group(1))] = (int(mm.group(3)), int(mm.group(4)))
    return pos

def use_offset(cons, un, native):
    """the first consumer record a site's pointer names: pa_vecuses_U+32*I natively, pa_vecuses_U + I through C; None for 0"""
    if cons in ("0",): return None
    m = re.match(r"pa_vecuses_(\d+)(?:\+(\d+)| \+ (\d+))?$", cons)
    if not m or int(m.group(1)) != un: return "bad"
    if native: return int(m.group(2) or 0) // 32 if int(m.group(2) or 0) % 32 == 0 else "bad"
    return int(m.group(3) or 0)

KINDS = {1: "offer", 2: "body"}; WHATS = {1: "real", 2: "int", 3: "widen", 4: "entier"}

def render(tables, pos, native, uses, profiles):
    out = []; problems = []
    for un in sorted(tables):
        recs = tables[un]
        if not recs: problems.append("unit %d: an empty table" % un); continue
        h = recs[0]
        fmt = 3 if any(u[0] == 2 for u in uses.get(un, [])) else 2   # (V7a) format 3 where a consumer is a body
        profs = profiles.get(un, [])
        if h[0] != fmt or h[1] != 0 or h[2] != len(recs) - 1: problems.append("unit %d: the header says format %d, site %d, %d sites for %d records" % (un, h[0], h[1], h[2], len(recs) - 1))
        if fmt == 3 and (h[8] != [len(profs), -1, -1, -1] or (h[9] not in ("0",)) != (len(profs) > 0)
                         or (profs and not h[9].endswith("pa_vecprofiles_%d" % un))):
            problems.append("unit %d: the header of format 3 says %s %s for %d profiles" % (un, h[8], h[9], len(profs)))
        if fmt == 2 and profs: problems.append("unit %d: %d profiles behind a table of format 2" % (un, len(profs)))
        if h[3] not in ("pa_vec_layer", None) and not (h[3] is None): problems.append("unit %d: the header names %s, not the layer" % (un, h[3]))
        for k, r in enumerate(recs[1:], 1):
            fmt, site, node, desc, elem, dims, loop, bd, v11, cons = r
            if fmt != h[0] or site != k: problems.append("unit %d record %d: format %d site %d" % (un, k, fmt, site))
            if node == 0 and dims == -1:
                if v11 != [-1, -1, -1, -1] or cons != "0": problems.append("unit %d site %d: an unknown site with %s %s" % (un, k, v11, cons))
                out.append("site %d unknown" % k); continue
            nuse, writes, escapes, reads = v11
            first = use_offset(cons, un, native)
            if (nuse > 0) != (first is not None) or first == "bad" or (nuse > 0 and first + nuse > len(uses.get(un, []))):
                problems.append("unit %d site %d: %d consumers at %s" % (un, k, nuse, cons)); nuse = 0
            line, col = pos.get(node, (0, 0))
            if dims <= 0: bounds = "-"
            else:
                parts = []
                for d in range(min(dims, 4)):
                    l, u = bd[2 * d], bd[2 * d + 1]
                    parts.append("%s:%s" % ("?" if l == UNKNOWN else l, "?" if u == UNKNOWN else u))
                bounds = "[" + ", ".join(parts) + "]" + ("" if dims <= 4 else " and %d more" % (dims - 4))
                rest = bd[2 * min(dims, 4):]
                if any(b != UNKNOWN for b in rest): problems.append("unit %d site %d: bounds beyond the dimensions: %s" % (un, k, rest))
            e = str(elem)
            text = "site %d at %d:%d: dims %d bounds %s loop %d elem %s" % (k, line, col, dims, bounds, loop, e)
            if native: text += " mode " + str(desc)
            out.append(text + "; consumers %d, writes %d, reads %d, escapes %d" % (nuse, writes, reads, escapes))
            for (kind, what, op, access, shared, depth, nd) in (uses.get(un, [])[first:first + nuse] if nuse else []):
                at = "%d:%d" % pos.get(nd, (0, 0)) if nd else "?"
                if access != 1: problems.append("unit %d site %d: a consumer with access %d" % (un, k, access))
                out.append("site %d consumer %s%s op %d at %s: depth %d, shared %d" % (k, KINDS.get(kind, "?%d" % kind), " what %d" % what if kind == 2 else " " + WHATS.get(what, "?"), op, at, depth, shared))
                if kind == 2 and not (0 <= op <= len(profs) and (op > 0) == (what & 1 == 1)): problems.append("unit %d site %d: a body with bits %d and profile %d of %d" % (un, k, what, op, len(profs)))
        for q, p in enumerate(profs, 1):
            out.append("profile %d: read %d, written %d, binary64 %d, binary32 %d, integer %d, conversions %d, branches %d, flags %d" % ((q,) + p))
    return out, problems

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--compiler", required=True); ap.add_argument("--expect"); ap.add_argument("--opt-expect"); ap.add_argument("--print", action="store_true")
    ap.add_argument("--c-compiler", help="the compiler for the C text, where it needs other switches (an interface the C path made)")
    ap.add_argument("--c-expect", help="the C text's golden, where it is not FILE (the C text compiled with other switches)")
    ap.add_argument("program")
    a = ap.parse_args()
    expect = a.expect or re.sub(r"\.a68$", ".sites", a.program)
    want = open(expect).read().rstrip("\n").split("\n") if os.path.exists(expect) else None
    want_opt = open(a.opt_expect).read().rstrip("\n").split("\n") if a.opt_expect else want
    want_c = open(a.c_expect).read().rstrip("\n").split("\n") if a.c_expect else want
    tmp = tempfile.mkdtemp(prefix="vecsites-", dir=os.environ.get("TMPDIR")); made.append(tmp)
    comp = a.compiler.split(); ccomp = (a.c_compiler or a.compiler).split(); failures = 0
    for kind, extra, native, w in (("native", ["--native"], True, want), ("native --opt", ["--native", "--opt"], True, want_opt), ("C", [], False, want_c)):
        out = os.path.join(tmp, "text"); st, err = run((comp if native else ccomp) + extra + [a.program], out)
        if st != 0: print("vecsites: %s: %s: the compiler ended with %d: %s" % (a.program, kind, st, err[-500:])); failures += 1; continue
        text = open(out, errors="replace").read(); os.remove(out)
        tables = native_tables(text) if native else c_tables(text)
        got, problems = render(tables, positions(text, native), native, native_uses(text) if native else c_uses(text), native_profiles(text) if native else c_profiles(text))
        nsites = max([len(r) - 1 for r in tables.values()] or [0])
        got += render_calls(text, native, nsites)
        if a.print: print("\n".join("%s: %s" % (kind, g) for g in got))
        for p in problems: print("vecsites: %s: %s: %s" % (a.program, kind, p)); failures += 1
        if w is None: continue
        cmp_w = [x for x in w if " calls: " not in x or (x.startswith("site") and " C calls: " not in x) == native]
        if not native: cmp_w = [re.sub(r" mode [^;]*", "", x) for x in cmp_w]
        if got != cmp_w:
            failures += 1; print("vecsites: %s: %s: the tables differ from %s" % (a.program, kind, expect))
            for x in cmp_w:
                if x not in got: print("  expected: " + x)
            for x in got:
                if x not in cmp_w: print("  got:      " + x)
    if failures: print("vecsites: %s: %d failures" % (a.program, failures)); return 1
    print("vecsites: %s: the tables of the native text, the optimised one and the C text are the expected ones" % a.program)
    return 0

made = []   # (X197) the scratch directory main makes
def checked():   # (X197) the scratch directory goes whatever the outcome
    try:
        return main()
    finally:
        for d in made: shutil.rmtree(d, ignore_errors=True)

sys.exit(checked())
