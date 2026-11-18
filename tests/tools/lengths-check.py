#!/usr/bin/env python3
"""No number of elements is formed as UPB x - LWB x + 1, and no row is trimmed whole without a comparison first, in the
runtime core, the prelude and the library (X86).

The bounds of a row are any integers, and a row whose upper bound is less than its lower one has no elements,
however far apart the two lie: [max int : - max int] is such a row, and the difference of its bounds is no integer.
A text that subtracts the lower bound of a row from its upper bound to count the elements counts three there, or
two, or as many as the integers reach (the text operators of the runtime core failed on such a text; ELEMS was 3
natively).  The number of elements of a row is ELEMS, which compares first on every engine.

This tool reads every ALGOL 68 text of the directories given (comments and string denotations taken out) and
refuses a difference `UPB x - LWB x` (also `n UPB x - n LWB x`, x an identifier, a selection or a slice) unless

  it stands behind its own comparison on the same line: (UPB x < LWB x | 0 | UPB x - LWB x + 1), or
  the allow-list names the file and a text of the line, with the reason why the bounds of that row are known
  (a row the text itself has made: never one that a program gives).

And a trim of a whole row.  The bounds of a trim are d and d + (u - l), d being the revised lower bound or 1, and
the trim cannot be had where that upper bound is no integer: of the row from max int to - max int no trim from 1
and none from any other d (bytes pack read its string as a[@1] and failed on such a text).  So the tool refuses a
slice that trims a dimension whole, with or without a revised lower bound: x[@ d], x[:], x[: @ d], and the same
with the row's own bounds written out, x[LWB x : UPB x], x[LWB x :], x[: UPB x], unless

  it stands behind the comparison of that row on the same line: (UPB x < LWB x | "" | x[@ 1]), or
  the allow-list names the line, with the reason why that row has elements or its trim an integral upper bound.

An entry of the allow-list that matches no line any more is refused too.  These two forms are what a text can be
asked for.  A length worked out some other way (UPB s - m + 1 behind a subtraction elsewhere) and a trim between
bounds that are expressions (s[start : UPB s], whose bounds lie far apart only where start does) cannot be told
from their text: some forty such trims stand in the three directories, of rows the texts made themselves or
behind tests of their own, and an allow-list of forty lines would be read by nobody.  They are what the tests of
rows without elements are for (tests/rows/flat.a68, tests/lib/flat_rows.a68).

Usage: lengths-check.py --allow FILE DIRECTORY-OR-FILE...
       lengths-check.py --self-test"""
import os, re, sys

OPERAND = r"(?:[a-z_0-9]+\s+OF\s+)*[a-z_0-9]+(?:\s*\[[^\]]*\])?"
FORM = re.compile(r"\b(?:[a-z_0-9]+\s+)?UPB\s+(" + OPERAND + r")\s*-\s*(?:[a-z_0-9]+\s+)?LWB\s+(" + OPERAND + r")")

def plain(text):
    """the text with its comments and string denotations blanked (the lines keep their numbers and columns)"""
    out = []; i = 0; n = len(text)
    def blank(j):   # the stretch i .. j - 1 as blanks, newlines kept
        out.append("".join(c if c == "\n" else " " for c in text[i:j]))
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == '"':
                    if j + 1 < n and text[j + 1] == '"': j += 2; continue
                    break
                j += 1
            blank(j + 1); i = j + 1
        elif c == "{":
            j = text.find("}", i + 1); j = n if j < 0 else j + 1; blank(j); i = j
        elif c == "#":
            j = text.find("#", i + 1); j = n if j < 0 else j + 1; blank(j); i = j
        elif text.startswith("COMMENT", i) and (i == 0 or not text[i - 1].isalnum()):
            j = text.find("COMMENT", i + 7); j = n if j < 0 else j + 7; blank(j); i = j
        else: out.append(c); i += 1
    return "".join(out)

def squeezed(s): return " ".join(s.split())

SLICE = re.compile(r"\[([^\[\]]*)\]"); BEFORE = re.compile(r"([a-z_0-9]+|\)|\])\s*$")   # (a slice stands behind an identifier, a parenthesis or a slice)

def whole_trims(line):
    """the slices of a line that trim a dimension whole: (the row, where the slice stands); the row is None where it is
    no identifier (a selection in parentheses, an element of a row of rows: no comparison can be recognised for it)"""
    for m in SLICE.finditer(line):
        before = BEFORE.search(line[:m.start()])
        if not before: continue   # (a declarer)
        x = before.group(1) if before.group(1) not in (")", "]") else None
        for part in m.group(1).split(","):
            p = squeezed(part)
            if ":" not in p and "@" not in p: continue   # (a subscript)
            lo, _, hi = p.partition("@")[0].partition(":")
            lo, hi = squeezed(lo), squeezed(hi)
            if lo in ("", "LWB " + str(x)) and hi in ("", "UPB " + str(x)): yield x, m.start(); break

def found(text):
    """the unguarded forms of a text: (line number, the line, "length" or "trim"); one of a kind a line"""
    bad = []
    for number, line in enumerate(plain(text).split("\n"), 1):
        for m in FORM.finditer(line):
            x = squeezed(m.group(1))
            if squeezed(m.group(2)) != x: continue   # (the bounds of two rows: no length of one)
            guard = re.compile(r"UPB\s+" + r"\s*".join(re.escape(p) for p in x.split()) + r"\s*<\s*LWB\s+" + r"\s*".join(re.escape(p) for p in x.split()) + r"\s*\|\s*0\s*\|\s*$")
            if guard.search(line[:m.start()]): continue
            bad.append((number, squeezed(line), "length")); break
        for x, at in whole_trims(line):
            if x and re.search(r"UPB\s+" + re.escape(x) + r"\s*<\s*LWB\s+" + re.escape(x) + r"\s*\|", line[:at]): continue
            bad.append((number, squeezed(line), "trim")); break
    return bad

def self_test():
    cases = [("INT n = UPB s - LWB s + 1;", 1), ("INT n = (UPB s < LWB s | 0 | UPB s - LWB s + 1);", 0), ("INT n = ELEMS s;", 0),
             ("n +:= UPB parts[k] - LWB parts[k] + 1", 1), ("INT n = 2 UPB m - 2 LWB m + 1", 1), ("{ UPB s - LWB s } INT n = 1", 0),
             ("print (\"UPB s - LWB s\")", 0), ("INT n = (UPB t < LWB t | 0 | UPB s - LWB s + 1)", 1), ("INT k = UPB r OF h - LWB r OF h + 1", 1),
             ("FOR i FROM LWB a TO UPB a DO a[i] + b[i - LWB a + LWB b] OD", 0), ("# never UPB - LWB + 1 #\nINT d = UPB a - LWB b", 0),
             ("COMMENT UPB s - LWB s COMMENT INT top = UPB s - m + 1", 0), ("INT la = UPB a - LWB a + 1, lb = UPB b - LWB b + 1", 1),
             ("[] INT r = found[@ 1]", 1), ("(UPB found < LWB found | none | found[@ 1])", 0), ("BEGIN INT n = UPB a[@1]; [1 : w] CHAR c;", 1),
             ("c[i] := (i <= n | a[@1][i] | null_character)", 1), ("t := s[LWB s : UPB s]", 1), ("t := s[LWB s : UPB s @ 0]", 1), ("t := s[:]", 1),
             ("t := s[ : ]", 1), ("t := s[: @ 3]", 1), ("t := s[LWB s :]", 1), ("t := s[: UPB s]", 1), ("t := s[: n]", 0), ("t := s[2 : UPB s]", 0),
             ("t := s[LWB s : LWB s + 7]", 0), ("x := s[i]", 0), ("r := m[i, @ 1]", 1), ("x := m[i, j]", 0), ("[1 : n] CHAR c; c[1 : n] := d[1 : n]", 0),
             ("(UPB t < LWB t | \"\" | s[@ 1])", 1), ("{ s[@ 1] } INT n = 1", 0), ("p := (lines OF r)[@ 0]", 1), ("q := rows[k][@ 1]", 1),
             ("PROC f = ([] REAL r, INT lwb) [] REAL: r[@ lwb];", 1), ("INT n = UPB s - LWB s + 1; t := s[@ 1]", 2), ("(UPB s < LWB s | \"\" | s[@ 1]) + s[@ 1]", 0),
             ("[lo : hi] INT a; [, ] INT m = (a, a)", 0), ("FOR i TO 3 DO [1 : 3] INT t; t[i] := i OD", 0)]
    wrong = [text for text, want in cases if len(found(text)) != want]
    for text in wrong: print(f"lengths-check: the self-test is wrong about: {text!r}")
    print(f"lengths-check: self-test, {len(cases)} texts, {len(wrong)} wrong")
    sys.exit(1 if wrong else 0)

def main():
    args = sys.argv[1:]
    if args == ["--self-test"]: self_test()
    if len(args) < 3 or args[0] != "--allow": sys.exit(__doc__.split("Usage:")[1].strip())
    allow = []   # (file, a text of the line, the reason, used)
    for number, line in enumerate(open(args[1]), 1):
        if line.startswith("#") or not line.strip(): continue
        fields = [f.strip() for f in line.rstrip("\n").split("|")]
        if len(fields) != 3 or not fields[2]: sys.exit(f"lengths-check: {args[1]}:{number}: three fields are wanted: the file | a text of the line | the reason")
        allow.append([fields[0], squeezed(fields[1]), fields[2], False])
    files = []
    for path in args[2:]:
        if os.path.isdir(path): files += sorted(os.path.join(path, n) for n in os.listdir(path) if n.endswith(".a68"))
        else: files.append(path)
    bad = 0; seen = {"length": 0, "trim": 0}; allowed = 0
    for path in files:
        for number, line, kind in found(open(path).read()):
            seen[kind] += 1
            entry = next((e for e in allow if os.path.normpath(e[0]) == os.path.normpath(path) and e[1] in line), None)
            if entry: entry[3] = True; allowed += 1; continue
            bad += 1
            if kind == "length": print(f"LENGTHS FAIL {path}:{number}: a number of elements as UPB x - LWB x: write ELEMS x (a row without elements may have bounds whose difference is no integer)\n    {line[:200]}")
            else: print(f"LENGTHS FAIL {path}:{number}: a whole row trimmed: compare first, (UPB x < LWB x | ... | x[@ d]), or read it by ELEMS x from LWB x on (of a row without elements whose bounds lie far apart no trim can be had: its upper bound would be no integer)\n    {line[:200]}")
    for e in allow:
        if not e[3]: bad += 1; print(f"LENGTHS FAIL {args[1]}: the entry for {e[0]} matches no line any more: {e[1][:120]}")
    print(f"lengths: {len(files)} texts, {seen['length']} differences of bounds and {seen['trim']} trims of a whole row that are not behind their comparison, {allowed} of them allowed with a reason; {bad} failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
