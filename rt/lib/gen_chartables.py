#!/usr/bin/env python3
"""gen_chartables.py --ucd DIR [--out FILE]: writes the module CHARTABLES (rt/lib/chartables.a68) from the files of
the Unicode Character Database in DIR (UnicodeData.txt, SpecialCasing.txt, PropList.txt, DerivedCoreProperties.txt of
one version: contrib/download_prerequisites fetches them into the prerequisite cache, ucd/VERSION).

What the module holds, and where each comes from:
- the classes of characters as the Unicode regular-expression report defines them for the names of the C library
  (UTS #18, Annex C, the standard column): rows of ranges of code points;
- the simple case mappings (UnicodeData.txt, fields 12 and 13), a character for a character;
- the full case mappings where they differ from the simple ones (SpecialCasing.txt, the entries without a condition),
  a character for up to three; the one condition that is no matter of language, Final_Sigma, is a rule of the
  module CHARS and needs the classes Cased and Case_Ignorable, which are here too.
The text is generated: `make chartables` writes and restyles it, `make check-lib` verifies it is current when the
cache has the files. The data are Unicode's and are used under the Unicode License V3 (rt/lib/UNICODE-LICENSE.txt)."""
import argparse, os, re, sys

TOP = 0x110000

def read_unicode_data(path):
    """general category and simple case mappings of every code point (a code point not listed is unassigned, Cn)"""
    gc = ["Cn"] * TOP; upper = {}; lower = {}; first = None
    for line in open(path, encoding="utf-8"):
        f = line.rstrip("\n").split(";")
        if len(f) < 15: continue
        cp = int(f[0], 16)
        if f[1].endswith(", First>"): first = cp; continue
        if f[1].endswith(", Last>"):
            for c in range(first, cp + 1): gc[c] = f[2]
            first = None; continue
        gc[cp] = f[2]
        if f[12]: upper[cp] = int(f[12], 16)
        if f[13]: lower[cp] = int(f[13], 16)
    return gc, upper, lower

def read_properties(path, wanted):
    """the code points of each wanted property of a file of the form `range ; Property # comment`"""
    sets = {name: bytearray(TOP) for name in wanted}
    for line in open(path, encoding="utf-8"):
        line = line.split("#", 1)[0].strip()
        if not line: continue
        f = [x.strip() for x in line.split(";")]
        if len(f) < 2 or f[1] not in sets: continue
        lo, _, hi = f[0].partition("..")
        for c in range(int(lo, 16), int(hi or lo, 16) + 1): sets[f[1]][c] = 1
    return sets

def read_special_casing(path):
    """the full mappings without a condition: code point -> (lower, upper), each a list of code points"""
    special = {}
    for line in open(path, encoding="utf-8"):
        line = line.split("#", 1)[0].strip()
        if not line: continue
        f = [x.strip() for x in line.split(";")]
        if len(f) < 4: continue
        if len(f) > 4 and f[4]: continue   # (a condition: Final_Sigma is a rule of CHARS; the others are matters of a language)
        special[int(f[0], 16)] = ([int(x, 16) for x in f[1].split()], [int(x, 16) for x in f[3].split()])
    return special

def ranges_of(member):
    """the ranges of the code points for which member holds: [first, last, first, last, ...]"""
    out = []; start = None
    for c in range(TOP + 1):
        inside = c < TOP and member(c)
        if inside and start is None: start = c
        elif not inside and start is not None: out += [start, c - 1]; start = None
    return out

def tables(ucd):
    gc, upper, lower = read_unicode_data(os.path.join(ucd, "UnicodeData.txt"))
    derived = read_properties(os.path.join(ucd, "DerivedCoreProperties.txt"), ("Alphabetic", "Lowercase", "Uppercase", "Cased", "Case_Ignorable"))
    listed = read_properties(os.path.join(ucd, "PropList.txt"), ("White_Space", "Hex_Digit"))
    special = read_special_casing(os.path.join(ucd, "SpecialCasing.txt"))
    space = listed["White_Space"]
    # UTS #18, Annex C, the standard column
    classes = [
        ("alpha", lambda c: derived["Alphabetic"][c]),
        ("lower", lambda c: derived["Lowercase"][c]),
        ("upper", lambda c: derived["Uppercase"][c]),
        ("digit", lambda c: gc[c] == "Nd"),
        ("space", lambda c: space[c]),
        ("punct", lambda c: gc[c][0] == "P"),
        ("cntrl", lambda c: gc[c] == "Cc"),
        ("graph", lambda c: not space[c] and gc[c] not in ("Cc", "Cs", "Cn")),
        ("blank", lambda c: gc[c] == "Zs" or c == 9),
        ("xdigit", lambda c: gc[c] == "Nd" or listed["Hex_Digit"][c]),
        ("cased", lambda c: derived["Cased"][c]),
        ("case_ignorable", lambda c: derived["Case_Ignorable"][c]),
    ]
    # the full mappings that are not the simple ones
    full_upper = {c: up for c, (lo, up) in special.items() if up != [upper.get(c, c)]}
    full_lower = {c: lo for c, (lo, up) in special.items() if lo != [lower.get(c, c)]}
    return classes, upper, lower, full_upper, full_lower

def row(name, values, comment=None, width=116):
    """a public row of integers, packed: its numbers in decimal with a blank between, as lines of text that the
    module unpacks when it is elaborated (a display of fifteen thousand denotations cost every program that accesses
    the module half a second of its compilation; the lines cost it a twentieth)"""
    lines = []
    if comment: lines.append("  { " + comment + " }")
    texts = []; cur = ""
    for v in values:
        piece = str(v)
        if cur and len(cur) + 1 + len(piece) > width: texts.append(cur); cur = piece
        else: cur = (cur + " " + piece) if cur else piece
    if cur or not texts: texts.append(cur)
    head = f"  PUB [] INT {name} = unpacked ("
    if len(texts) == 1: return lines + [head + f'"{texts[0]}");']   # (one line: the text is rowed)
    lines.append(head + "(")
    for i, t in enumerate(texts): lines.append(f'    "{t}"' + ("," if i + 1 < len(texts) else "));"))
    return lines

def generate(ucd, version):
    classes, upper, lower, full_upper, full_lower = tables(ucd)
    out = []
    p = out.append
    p(f"COMMENT CHARTABLES - the classes and the case mappings of the characters, as tables for the module CHARS")
    p(f"  (doc/libraries.md).  Generated by rt/lib/gen_chartables.py from the Unicode Character Database, version {version}")
    p(f"  (UnicodeData.txt, SpecialCasing.txt, PropList.txt, DerivedCoreProperties.txt); do not edit, run make chartables.")
    p(f"  The data are Copyright (c) Unicode, Inc. and are used under the Unicode License V3, whose notice is the file")
    p(f"  rt/lib/UNICODE-LICENSE.txt beside this one.")
    p(f"  A class is a row of ranges, the first and the last code point of each, ascending.  A mapping is two rows of the")
    p(f"  same length, the code points that are mapped, ascending, and what each becomes.  A full mapping, of a character")
    p(f"  to several, has the code points mapped, where its characters begin in the row of codes, and how many they are.")
    p(f"  The rows are written as lines of text and unpacked when the module is elaborated. COMMENT")
    p("")
    p("MODULE CHARTABLES =")
    p("DEF")
    p(f'  PUB STRING tables_version = "{version}";   {{ the version of the Unicode Character Database the tables are of }}')
    p("")
    p("  { the numbers of lines of text, in each line decimal numbers with a blank between them; an empty line holds none }")
    p("  PURE PROC unpacked = ([] STRING lines) [] INT:")
    p("    BEGIN INT n := 0;")
    p("          FOR l FROM LWB lines TO UPB lines DO")
    p("            IF UPB lines[l] >= LWB lines[l] THEN n +:= 1; FOR i FROM LWB lines[l] TO UPB lines[l] DO (lines[l][i] = \" \" | n +:= 1) OD FI")
    p("          OD;")
    p("          [1 : n] INT all; INT k := 0;")
    p("          FOR l FROM LWB lines TO UPB lines DO")
    p("            IF UPB lines[l] >= LWB lines[l] THEN")
    p("              INT v := 0;")
    p("              FOR i FROM LWB lines[l] TO UPB lines[l] DO")
    p("                CHAR c = lines[l][i];")
    p("                IF c = \" \" THEN all[k +:= 1] := v; v := 0 ELSE v := 10 * v + ABS c - ABS \"0\" FI")
    p("              OD;")
    p("              all[k +:= 1] := v")
    p("            FI")
    p("          OD;")
    p("          all")
    p("    END;")
    p("")
    for name, member in classes:
        r = ranges_of(member)
        out.extend(row(f"{name}_ranges", r, f"{name}: {len(r) // 2} ranges, {sum(r[i + 1] - r[i] + 1 for i in range(0, len(r), 2))} code points"))
    p("")
    for name, mapping in (("upper", upper), ("lower", lower)):
        keys = sorted(mapping)
        out.extend(row(f"{name}_from", keys, f"the simple {name} case mapping: {len(keys)} code points"))
        out.extend(row(f"{name}_to", [mapping[k] for k in keys]))
    p("")
    for name, mapping in (("upper", full_upper), ("lower", full_lower)):
        keys = sorted(mapping); at = []; count = []; codes = []
        for k in keys: at.append(len(codes) + 1); count.append(len(mapping[k])); codes.extend(mapping[k])
        out.extend(row(f"full_{name}_from", keys, f"the full {name} case mapping where it is not the simple one: {len(keys)} code points"))
        out.extend(row(f"full_{name}_at", at)); out.extend(row(f"full_{name}_count", count)); out.extend(row(f"full_{name}_codes", codes))
    p("")
    p("  SKIP")
    p("FED")
    return "\n".join(out) + "\n"

def version_of(ucd):
    """the version the files name in their first line (DerivedCoreProperties-18.0.0.txt)"""
    m = re.match(r"# DerivedCoreProperties-(\d+\.\d+\.\d+)\.txt", open(os.path.join(ucd, "DerivedCoreProperties.txt"), encoding="utf-8").readline())
    if not m: sys.exit("gen_chartables: no version in the first line of DerivedCoreProperties.txt")
    return m.group(1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ucd", required=True, help="the directory with the files of one version of the Unicode Character Database")
    ap.add_argument("--out", help="the file to write (standard output unless given)")
    a = ap.parse_args()
    text = generate(a.ucd, version_of(a.ucd))
    if a.out: open(a.out, "w").write(text)
    else: sys.stdout.write(text)

if __name__ == "__main__":
    main()
