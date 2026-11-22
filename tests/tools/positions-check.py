#!/usr/bin/env python3
"""positions-check.py --compiler "COMMAND ..." [--gnu-prelude FILE]

The unit of a position where a text ends (X99).  The compiler's texts carry a table of positions: for a node of
the program its unit, line and column, from which a failure names its place.  The emitters find the unit of a
node's token from the units where they stand (unit_at in src/backend/amdsysv.a68 and cgen.a68: the unit whose
tokens the token lies among), and the last token of a unit is the end of its text.  A node stands there where a
text ends in a declaration: the program is then as long as its text, and what it yields has no symbol of its
own.  A table that gave such a node no unit would name no file for it.

So three texts that end so (a routine, an operator, a variable declared as the last thing, with nothing behind
it, not a newline) are compiled natively and through C, with the standard prelude and with the GNU names beside
it (the program is the second unit, or the third), and the tables are read:

  - natively the table has every node (pa_npos, a line `.long node, unit, line, column` each): a row stands at
    the end of the text, line 1 and the column behind its last character, or this check would prove nothing,
    and that row has the program's unit; every row has a unit that there is, and a row of the program's unit
    stands in line 1;
  - through C the table has the nodes that the text names (pa_npos, `{ node, unit, line, column },`): every row
    has a unit that there is."""
import argparse, os, re, sys, tempfile
import limited
from limited import run_limited

TEXTS = [("a routine", "PROC nothing = VOID: SKIP"), ("an operator", "OP TWICE = (INT a) INT: a + a"), ("a variable", "UNION (INT, BOOL) either")]

def native_rows(text):
    rows = []; inside = False
    for line in text.splitlines():
        if line == "pa_npos:": inside = True; continue
        if inside:
            m = re.fullmatch(r"\s+\.long (-?\d+), (-?\d+), (-?\d+), (-?\d+)", line)
            if not m: break
            row = tuple(int(x) for x in m.groups())
            if row == (0, 0, 0, 0): break
            rows.append(row)
    return rows
def c_rows(text):
    at = text.find("pa_npos[][4] = {"); rows = []
    if at < 0: return rows
    for line in text[at:].splitlines()[1:]:
        m = re.fullmatch(r"\s*\{ (-?\d+), (-?\d+), (-?\d+), (-?\d+) \},", line)
        if not m: break
        rows.append(tuple(int(x) for x in m.groups()))
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--gnu-prelude")
    a = ap.parse_args()
    compiler = a.compiler.split(); here = os.getcwd(); bad = []; tried = 0
    with tempfile.TemporaryDirectory(prefix="positions-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        def run(cmd):
            p = run_limited(cmd, 300, cwd=here, env=env)   # (the command names its prelude from where the check is started)
            if limited.tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
                limited.flake(os.path.basename(cmd[0]), p.stderr); p = run_limited(cmd, 300, cwd=here, env=env)
            return p
        layers = [("", [], 2)] + ([(", the GNU names beside the prelude", ["--gnu", "--standard", a.gnu_prelude], 3)] if a.gnu_prelude else [])
        for k, (name, text) in enumerate(TEXTS):
            program = os.path.join(tmp, "ends%d.a68" % k)
            with open(program, "w") as f: f.write(text)   # (no newline: the end of the text stands behind its last character)
            end = (1, len(text) + 1)
            for layer, more, unit in layers:
                what = "a text that ends in %s declared%s" % (name, layer)
                out = os.path.join(tmp, "ends.s"); p = run(compiler + ["--native"] + more + [program, "-o", out]); tried += 1
                rows = native_rows(open(out).read()) if p.returncode == 0 and os.path.exists(out) else []
                if not rows: bad.append("%s, natively: status %s and no table of positions %s" % (what, p.returncode, p.stderr.strip()[-160:])); continue
                at_end = [r for r in rows if r[2:] == end and r[1] != 1]; no_unit = [r for r in rows if not 1 <= r[1] <= unit]
                if not at_end: bad.append("%s, natively: no node stands at the end of the text (%d:%d): the check proves nothing" % ((what,) + end))
                if no_unit: bad.append("%s, natively: %d rows of the table have a unit that there is not, the first: node %d, unit %d, %d:%d" % ((what, len(no_unit)) + no_unit[0]))
                elif [r for r in at_end if r[1] != unit]: bad.append("%s, natively: the node at the end of the text has the unit %d, the program is the unit %d" % (what, at_end[0][1], unit))
                elif not [r for r in rows if r[1] == unit and r[2] == 1 and r[3] == 1]: bad.append("%s, natively: no row of the program's unit at 1:1" % what)
                out = os.path.join(tmp, "ends.c"); p = run(compiler + more + [program, "-o", out]); tried += 1
                rows = c_rows(open(out).read()) if p.returncode == 0 and os.path.exists(out) else []
                if not rows: bad.append("%s, through C: status %s and no table of positions %s" % (what, p.returncode, p.stderr.strip()[-160:])); continue
                no_unit = [r for r in rows if not 1 <= r[1] <= unit]
                if no_unit: bad.append("%s, through C: %d rows of the table have a unit that there is not, the first: node %d, unit %d, %d:%d" % ((what, len(no_unit)) + no_unit[0]))
                elif not [r for r in rows if r[1] == unit]: bad.append("%s, through C: no row of the program's unit" % what)
    for b in bad: print("POSITIONS FAIL " + b)
    limited.report_flakes()
    print("positions: %d compilations of texts that end in a declaration, the units of their tables of positions, %d findings" % (tried, len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
