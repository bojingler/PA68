#!/usr/bin/env python3
"""cold-check.py --compiler CMD

(X121) A routine that fails on its only path (no branch, and the hole of a failure of the transput) is not copied into
its callers by the optimiser (`body_ok` in src/ir/opt.a68): it is a cold path, and copied, its values join the frame of
the routine that holds it, which clears them at every call.  The prelude's message for a write that the system
refused (`pa68_unwritten`), copied into the routines that write a character, made them 3 % slower.  No output shows
the decision; the native text does.  A program that writes and reads is compiled with CMD (the optimiser on), and:

  pa68_unwritten and pa68_undefined have bodies of their own, and pa68_unwritten holds the hole `transput error`;
  pa68_put_char_of, pa68_put_run and pa68_newline_of (the body of newline since X126) call pa68_unwritten and hold
  neither the hole `strerror` nor the hole `transput error` (the message and the failure are not in place there);
  pa68_newline_of calls pa68_undefined and holds no hole `transput error`.

Not shown here, and kept with its reason: a routine with a branch that fails on one path only (pa68_rec, which fails
where a handle is not open) stays a candidate for a copy; no caller copies it today.

(X187) ENTIER and ROUND of a REAL in place: what a real beyond the integers needs (the low bits from the exponent and the
significand without the overflow check, the test for -2^63 and the failure with it) is the routine's cold part, which
lies in .text.unlikely behind the routine; in line there is the conversion and one comparison.  A program that applies
both is compiled with CMD and with CMD --check=overflow, and: every routine's cold part (`pa_rN_NAME.cold:`) stands
directly behind `.pushsection .text.unlikely`, the low bits (`btsq $52`) and the test for -2^63 (its bits as a
`movabsq`) stand only there, and they stand there.  No output shows where code lies; a loop pays for it
(doc/native/processor.md, "ENTIER and ROUND in place").

(X251) ELEM of bits is written in place: the test of a place the program computes is one comparison whose failure stands in
the cold part, and a place that is a constant within the width needs no test.  A program with both is compiled with CMD
and with CMD --check=no-bounds, and the instructions of every ELEM are read: a constant place has a bit test, no comparison
and no jump; a computed one has one jump forward; the failure is called in the cold part alone, once for a computed place and
for a constant one outside the width, and nowhere without the check.

(X262) The bounds of a row that is reached through a name are tested for NIL, but not where the name is a variable's: it
never is NIL, and most loops ask it at their head.  A routine that asks the bounds of variables, its own and one of the
routine around it, holds no such test, a routine that asks them of a name it is given holds one for each.  Nor is the name of an element of a variable tested where
it is dereferenced or assigned to.  No output shows a test that never fails."""
import argparse, os, re, sys, tempfile
from limited import run_limited

PROGRAM = 'BEGIN print (("x", 1, new_line)); INT n; read (n); print ((n, new_line)) END\n'
WHOLE = 'BEGIN REAL x := 2.5; PROC touch = VOID: x := x; touch; print ((ENTIER x, ROUND x, ENTIER (x * 1.0e30), new_line)) END\n'
LOW, LEAST = "btsq $52, %rax", "movabsq $-4332462841530417152,"   # (the low bits; the bits of -2^63)

def placed(text):
    """the cold parts' offences in a native text, and how often the low bits and the test for -2^63 stand in line and
    in .text.unlikely"""
    bad = []; counts = {"line": {LOW: 0, LEAST: 0}, "cold": {LOW: 0, LEAST: 0}}; where = "line"; before = ""
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(".pushsection"): where = "cold" if s.startswith(".pushsection .text.unlikely") else "other"
        elif s.startswith(".popsection"): where = "line"
        elif re.match(r'^pa_r\d+_[a-z0-9_]*\.cold:', line) and not before.startswith(".pushsection .text.unlikely"):
            bad.append("%s does not stand in .text.unlikely" % line.strip())
        for k in (LOW, LEAST):
            if k in s and where in counts: counts[where][k] += 1
        if s: before = s
    return bad, counts

ELEMS = ('BEGIN BITS b := 16r5; LONG BITS w := LONG 16r5; INT i := 3; PROC touch = VOID: (i := i; b := b; w := w); touch;\n'
         '      print ((i ELEM b, i ELEM w,\n'
         '              1 ELEM b, 64 ELEM b, 1 ELEM w, 64 ELEM w, 65 ELEM w, 128 ELEM w,\n'
         '              65 ELEM b, 0 ELEM w, new_line)) END\n')
OUTSIDE = "index outside the width of the bits"

BOUNDS = ('BEGIN INT n := 3; PROC touch = VOID: n := n; touch; [1 : n] INT outer;\n'
          '  PROC variables = INT: BEGIN [1 : n] INT a; FLEX [1 : n] INT f; [1 : n, 1 : n] INT m; HEAP [1 : n] INT h; INT s := 0;\n'
          '    FOR i TO UPB a DO s +:= i OD; s + LWB f + (2 UPB m) + ELEMS h + UPB outer END;\n'
          '  PROC subnames = INT: BEGIN [1 : 2] INT a; a[1] := 1; a[2] := 2; a[1] + a[2] END;\n'
          '  PROC given = (REF [] INT a, REF FLEX [] INT f) INT: BEGIN INT s := 0; FOR i TO UPB a DO s +:= i OD; s + LWB f END;\n'
          '  PROC INT v := variables, w := subnames; PROC (REF [] INT, REF FLEX [] INT) INT g := given; v := v; w := w; g := g;\n'
          '  print ((v, w, g (HEAP [1 : n] INT, HEAP FLEX [1 : n] INT), new_line)) END\n')

def bounds(text):
    """the offences in a native text of BOUNDS: how many tests of a name whose bounds are asked, or that is used, its routines hold"""
    bad = []; numbers = {m.group(2): m.group(1) for m in re.finditer(r"^pa_r(\d+)_(variables|subnames|given):", text, re.M)}
    for name, words, want in (("variables", "bounds of", 0), ("subnames", "(?:dereferencing|assignment to)", 0), ("given", "bounds of", 2)):
        if name not in numbers: bad.append("the routine %s is not in the text" % name); continue
        n = len(re.findall(r'^\.LC%s_\d+:\n\s+\.string "%s NIL"' % (numbers[name], words), text, re.M))
        if n != want: bad.append("the routine %s holds %d tests of the name (%s NIL), %d wanted" % (name, n, words, want))
    return bad

def elems(text, checked):
    """the offences in a native text of ELEMS: its second line has the computed places, the third the constant ones within the
    width, the fourth those outside it"""
    bad = []; blocks = []; cur = None; cold = False; said = set(); label = ""; calls = {"line": 0, "cold": 0}
    lines = [l.strip() for l in text.splitlines()]
    for s in lines:   # the labels of the failure's words
        if s.endswith(":"): label = s[:-1]
        elif s == '.string "%s"' % OUTSIDE: said.add(label)
    for s in lines:
        if s.startswith(".pushsection"): cold = s.startswith(".pushsection .text.unlikely")
        elif s.startswith(".popsection"): cold = False
        if any("%s(%%rip)" % l in s for l in said): calls["cold" if cold else "line"] += 1
        if cold: continue
        if s.startswith("# %"):
            m = re.match(r"# %\d+ hole .*bits elem at .*elem\.a68:(\d+):", s)
            cur = [int(m.group(1)), []] if m else None
            if m: blocks.append(cur)
        elif cur is not None and s and not s.startswith((".", "#")): cur[1].append(s)
    want = {2: 2, 3: 6, 4: 2}
    for line, n in want.items():
        got = [b for b in blocks if b[0] == line]
        if len(got) != n: bad.append("ELEM: %d texts for line %d of the program, %d wanted" % (len(got), line, n))
        for b in got:
            jumps = [i for i in b[1] if i.startswith("j")]; tests = [i for i in b[1] if i.startswith(("cmp", "test", "sub"))]
            if line == 3 and (jumps or tests): bad.append("ELEM with a constant place within the width is tested: %s" % "; ".join(b[1]))
            if line == 2 and len(jumps) != 1: bad.append("ELEM with a computed place has %d jumps in line, one wanted: %s" % (len(jumps), "; ".join(b[1])))
            if not any(i.startswith("btq") for i in b[1]): bad.append("ELEM without a bit test: %s" % "; ".join(b[1]))
    if calls["line"]: bad.append("the failure of ELEM stands in line %d times" % calls["line"])
    if calls["cold"] != (4 if checked else 0): bad.append("the failure of ELEM stands in the cold parts %d times, %d wanted (%s)" % (calls["cold"], 4 if checked else 0, "checked" if checked else "no check"))
    return bad

def routines(text):
    """for every routine of the native text (its identifier without underscores): its lines, whether it has a body"""
    out = {}; cur = None
    for line in text.splitlines():
        m = re.match(r'^pa_r\d+_([a-z0-9_]+):', line)
        if m: cur = m.group(1); out[cur] = []; continue
        if cur is not None: out[cur].append(line)
    return out

def body(lines):
    for line in lines:
        s = line.strip()
        if s.startswith("#") or s.startswith(".") or not s: continue
        return not s.startswith("jmp .Lleft_out") and not s.startswith("movq $")   # a routine left out: its place, then the jump
    return False

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--compiler", required=True); a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory(prefix="cold-") as d:
        src = os.path.join(d, "writes.a68"); out = os.path.join(d, "writes.s")
        with open(src, "w") as f: f.write(PROGRAM)
        p = run_limited(a.compiler.split() + ["-o", out, src], 600)
        if p.returncode != 0 or not os.path.exists(out):
            print("COLD FAIL the compiler failed (status %s): %s" % (p.returncode, p.stderr[-300:])); sys.exit(1)
        rs = routines(open(out).read())
        whole_bad = []; elem_bad = []
        for extra, key in (([], LOW), (["--check=overflow"], LEAST)):
            src = os.path.join(d, "whole.a68"); out = os.path.join(d, "whole%d.s" % len(extra))
            with open(src, "w") as f: f.write(WHOLE)
            p = run_limited(a.compiler.split() + extra + ["-o", out, src], 600)
            if p.returncode != 0 or not os.path.exists(out):
                print("COLD FAIL the compiler failed on ENTIER and ROUND (status %s): %s" % (p.returncode, p.stderr[-300:])); sys.exit(1)
            offences, counts = placed(open(out).read())
            whole_bad.extend(offences)
            if counts["line"][LOW] or counts["line"][LEAST]: whole_bad.append("%s: the work beyond the integers stands in line (%s)" % (" ".join(extra) or "no check", counts["line"]))
            if not counts["cold"][key]: whole_bad.append("%s: no %r in a cold part" % (" ".join(extra) or "no check", key))
        for extra in ([], ["--check=no-bounds"]):
            src = os.path.join(d, "elem.a68"); out = os.path.join(d, "elem%d.s" % len(extra))
            with open(src, "w") as f: f.write(ELEMS)
            p = run_limited(a.compiler.split() + extra + ["-o", out, src], 600)
            if p.returncode != 0 or not os.path.exists(out):
                print("COLD FAIL the compiler failed on ELEM (status %s): %s" % (p.returncode, p.stderr[-300:])); sys.exit(1)
            elem_bad.extend(elems(open(out).read(), not extra))
        bounds_bad = []
        for extra in ([], ["--check=no-bounds"]):
            src = os.path.join(d, "bounds.a68"); out = os.path.join(d, "bounds%d.s" % len(extra))
            with open(src, "w") as f: f.write(BOUNDS)
            p = run_limited(a.compiler.split() + extra + ["-o", out, src], 600)
            if p.returncode != 0 or not os.path.exists(out):
                print("COLD FAIL the compiler failed on the bounds of names (status %s): %s" % (p.returncode, p.stderr[-300:])); sys.exit(1)
            bounds_bad.extend(bounds(open(out).read()))
    def holds_hole(name, hole): return any(re.search(r'# %\d+ hole [0-9 ]*' + hole + r' at ', l) for l in rs.get(name, []))
    def calls(name, callee): return any(re.match(r'\s+call pa_r\d+_' + callee + r'\s*$', l) for l in rs.get(name, []))
    for name in ("pa68unwritten", "pa68undefined"):
        if name not in rs or not body(rs[name]): bad.append("%s has no body of its own in the text (copied into its callers, or left out)" % name)
    if not holds_hole("pa68unwritten", "transput error"): bad.append("pa68unwritten does not hold the hole transput error")
    for name in ("pa68putcharof", "pa68putrun", "pa68newlineof"):
        if name not in rs: bad.append("%s is not in the text" % name); continue
        if not calls(name, "pa68unwritten"): bad.append("%s does not call pa68unwritten" % name)
        for hole in ("strerror", "transput error"):
            if holds_hole(name, hole): bad.append("%s holds the hole %s: the routine that fails was copied into it" % (name, hole))
    if "pa68newlineof" in rs and not calls("pa68newlineof", "pa68undefined"): bad.append("pa68_newline_of does not call pa68undefined")
    for b in bad + whole_bad + elem_bad + bounds_bad: print("COLD FAIL " + b)
    print("cold: a routine that fails on its only path is %s; ENTIER and ROUND beyond the integers are %s; ELEM is %s; the bounds of a variable are %s" % (
          "copied somewhere: FAILED" if bad else "called where the optimiser copies the routines around it, never copied",
          "in line: FAILED" if whole_bad else "in the routines' cold parts in .text.unlikely",
          "written otherwise: FAILED" if elem_bad else "in place, a constant place without a test",
          "tested otherwise: FAILED" if bounds_bad else "asked without a test for NIL, those of a name with one"))
    sys.exit(1 if bad or whole_bad or elem_bad or bounds_bad else 0)

main()
