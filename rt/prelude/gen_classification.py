#!/usr/bin/env python3
"""The purity classification of the standard environment (Foundation 5.12.1, 9.3; plan/d_design.md D2).
Reads the prelude texts (rt/prelude/standard.a68, ga68compat.a68), finds every PUB PROC and PUB OP declaration,
classifies each as eligible (a deterministic primitive) or ineligible with the effect class of Foundation 6.1
that justifies it, and writes the artifact doc/purity.md and the module src/sema/primitives.a68 the effects pass
consults. --tests DIR writes the programs of tests/tools/purity-check.py: every eligible call inside ASYNC (must
pass) and every ineligible one (must be rejected); every routine's identifier where a PURE PROC with exactly its
parameter and result modes is required (Foundation 6.3: the eligible ones pass, every other one is E-MODE-3), and the
eligible ones where the mode required differs from theirs (E-MODE-3). Run: make classification."""
import os, re, sys
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.join(here, "..", "..")

def statements(text, keyword):
    """every 'PUB PROC'/'PUB OP' statement up to its ';' at depth 0, comments and strings skipped"""
    out = []; i = 0
    while True:
        i = text.find(keyword, i)
        if i < 0: return out
        j = i + len(keyword); depth = 0; quote = False; comment = False; brace = 0
        while j < len(text):
            c = text[j]
            if comment: comment = c != "#"
            elif quote: quote = c != '"'
            elif brace: brace -= c == "}"
            elif c == "#": comment = True
            elif c == '"': quote = True
            elif c == "{": brace = 1
            elif c == "(": depth += 1
            elif c == ")": depth -= 1
            elif c == ";" and depth == 0: break
            elif c == "P" and depth == 0 and text.startswith("PUB ", j): break   # a joined declaration continued by a new PUB (the generator's COMPL lines)
            j += 1
        out.append(text[i + len(keyword):j]); i = j

def split_top(s):
    parts, depth, cur, quote, comment = [], 0, "", False, False
    for ch in s:
        if comment: comment = ch != "#"; cur += ch; continue
        if quote: quote = ch != '"'; cur += ch; continue
        if ch == "#": comment = True
        elif ch == '"': quote = True
        elif ch == "(": depth += 1
        elif ch == ")": depth -= 1
        elif ch == "," and depth == 0: parts.append(cur); cur = ""; continue
        cur += ch
    parts.append(cur); return parts

def strip_comments(s): return re.sub(r"#[^#]*#|\{[^}]*\}", " ", s)

def declarations(text, keyword):
    """(name, signature) pairs: signature is the routine mode text before the body"""
    decls = []
    for stmt in statements(text, keyword):
        for part in split_top(stmt):
            part = " ".join(strip_comments(part).split())
            m = re.match(r"(.*?) = (.*)$", part)
            if not m: continue
            name, rest = m.group(1).strip(), m.group(2)
            # the signature ends at the first ':' at parenthesis depth 0
            depth = 0; k = 0
            while k < len(rest):
                c = rest[k]
                if c == "(": depth += 1
                elif c == ")": depth -= 1
                elif c == ":" and depth == 0 and rest[k:k + 2] != ":=": break
                k += 1
            decls.append((name, rest[:k].strip()))
    return decls

def folded(name):
    """the compiler's spelling of an identifier: spaces and underscores dropped (the lexer folds them)"""
    return name.replace(" ", "").replace("_", "")
SIZE_WORDS = ("long", "short")
def base_name(name):
    name = folded(name)
    while any(name.startswith(w) for w in SIZE_WORDS):
        for w in SIZE_WORDS:
            if name.startswith(w): name = name[len(w):]
    return name
ELIGIBLE_ROUTINES = {"sqrt", "exp", "ln", "log", "cos", "arccos", "sin", "arcsin", "tan", "arctan", "whole", "fixed", "float",
                     "charinstring", "stringinstring", "bitspack", "bytespack", "complparts", "assert", "stringtoreal", "stringtolongreal", "stringtolonglongreal", "nextrandom",
                     "pa68vecsumreal", "pa68vecsumint", "pa68vecrealrows", "pa68vecrealscalar", "pa68vecrealmonadic", "pa68vecintrows",
                     "pa68vecintscalar", "pa68vecintmonadic", "pa68vecwiden", "pa68vecrealtoint", "pa68vecfindchar", "pa68vecfindlastchar",
                     "pa68veccountchar", "pa68vecready", "pa68vecofferreal", "pa68vecofferint", "pa68vecofferwiden", "pa68vecofferentier"}
GROUP = {"sqrt": "mathematical function (RR 10.2.3.12)", "exp": "mathematical function", "ln": "mathematical function", "log": "mathematical function (GNU)",
         "cos": "mathematical function", "arccos": "mathematical function", "sin": "mathematical function", "arcsin": "mathematical function",
         "tan": "mathematical function", "arctan": "mathematical function", "whole": "conversion (RR 10.3.2.1)", "fixed": "conversion",
         "float": "conversion", "charinstring": "conversion (its REF INT is a private name)", "stringinstring": "conversion",
         "bitspack": "packing (RR 10.2.3.8)", "bytespack": "packing", "complparts": "complex parts", "assert": "failure only",
         **{k: "conversion (GNU: the Report's string to L real; its REF is the caller's name)" for k in (
             "stringtoreal", "stringtolongreal", "stringtolonglongreal")},
         "nextrandom": "the step of the generator (RR 10.2.3.12.k: its REF INT is the caller's name)",
         **{k: "a vector kernel of the runtime; a REF INT is the caller's private name" for k in (
             "pa68vecsumreal", "pa68vecsumint", "pa68vecrealrows", "pa68vecrealscalar", "pa68vecrealmonadic", "pa68vecintrows",
             "pa68vecintscalar", "pa68vecintmonadic", "pa68vecwiden", "pa68vecrealtoint", "pa68vecfindchar", "pa68vecfindlastchar",
             "pa68veccountchar")},
         **{k: "the offer of whole-row work to a device; its effect is time" for k in (
             "pa68vecready", "pa68vecofferreal", "pa68vecofferint", "pa68vecofferwiden", "pa68vecofferentier")}}
SHARED = {"random": "shared read / write: the generator's state (RR 10.5.1)", "lastrandom": "shared read / write (RR 10.5.1)",
          "errno": "shared read: the process's error number"}

def classify_routine(name, sig):
    base = base_name(name)
    if base in ELIGIBLE_ROUTINES: return True, GROUP[base]
    if base in SHARED: return False, SHARED[base]
    if re.search(r"\b(FILE|CHANNEL|FORMAT)\b", sig) or folded(name) in TRANSPUT_NAMES: return False, "transput"
    if folded(name) in POSIX: return False, "transput: POSIX descriptors, streams and the process environment (GNU prelude)"
    if folded(name).startswith("word"): return True, "mathematical function (GNU word form)"
    return False, "?"
TRANSPUT_NAMES = set()
POSIX = {"argc", "argv", "strerror", "fopen", "fcreate", "fconnect", "fclose", "fsize", "lseek", "getchar", "putchar", "fgetc",
         "fputc", "gets", "puts", "fgets", "fputs", "posixexit", "perror", "getenv"}

def classify_operator(sym, sig):
    if "SEMA" in sig: return False, "synchronization (RR 10.2.4)"
    return True, "arithmetic, comparison or combined assignation (RR 10.2.3)"

# modes of the prelude that have no name in a program, by their fields (conversion keys, RR 10.3.1.2.d)
HIDDEN = {"Pa68Book": "STRUCT (INT pa68_record)", "Pa68Conv": "STRUCT (INT pa68_key)"}   # (and SIMPLOUT, SIMPLIN, from the prelude's text: X280e) #
def mode_cast(mode):
    """a value of the mode for the generated test calls: a cast of SKIP"""
    for name, fields in HIDDEN.items(): mode = re.sub(rf"\b{name}\b", fields, mode)
    return mode + " (SKIP)"

def params_of(sig):
    """the parameter modes of a signature '(M a, b, N c) R' or '' for none; a mode with several names expands"""
    if not sig.startswith("("): return []
    depth = 0
    for k, c in enumerate(sig):
        if c == "(": depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0: inner = sig[1:k]; break
    modes = []
    for p in split_top(inner):
        p = p.strip(); words = p.split()
        # 'MODE a' or 'MODE a, b' handled by split: a part is 'MODE name' or just 'name' (a further name of the previous mode)
        if len(words) == 1 and modes: modes.append(modes[-1])
        else: modes.append(" ".join(words[:-1]))
    return modes

def main():
    tests_dir = sys.argv[sys.argv.index("--tests") + 1] if "--tests" in sys.argv else None
    # --out DIR: the artifact and the module go to DIR/doc/purity.md and DIR/src/sema/primitives.a68 instead of the tree
    # (tests/tools/purity-check.py compares them with the committed ones: a check writes nothing into the sources)
    out_root = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else root
    for d in ("doc", os.path.join("src", "sema")): os.makedirs(os.path.join(out_root, d), exist_ok=True)
    std = open(os.path.join(here, "standard.a68")).read(); HIDDEN.update(re.findall(r"^  MODE (\w+) = (UNION \(.*\));$", std, re.M)); gnu = open(os.path.join(here, "ga68compat.a68")).read()
    for f in ("transput.a68", "formats.a68", "binary.a68"):
        for name, _ in declarations(open(os.path.join(here, f)).read(), "PUB PROC"): TRANSPUT_NAMES.add(folded(name))
    rows = []   # (section, kind, name, signature, eligible, class)
    for section, text in (("Standard environment", std), ("GNU prelude (ga68compat.a68)", gnu)):
        for name, sig in declarations(text, "PUB PROC"):
            ok, cls = classify_routine(name, sig); rows.append((section, "PROC", name, sig, ok, cls))
        for sym, sig in declarations(text, "PUB OP"):
            ok, cls = classify_operator(sym, sig); rows.append((section, "OP", sym, sig, ok, cls))
    unknown = [r for r in rows if r[5] == "?"]
    if unknown:
        print("unclassified: " + ", ".join(f"{r[2]} {r[3]}" for r in unknown), file=sys.stderr); sys.exit(1)
    # ---- the artifact ----
    doc = ["""# Purity of the standard environment

Which routines and operators of the standard environment a deterministic body or a pure routine text may apply. A
deterministic body is a unit of `DPAR`, the body of a `DPAR FOR` or an `ASYNC` clause.

## In short

| What | In a body or a pure routine text |
|---|---|
| mathematical functions, `whole`, `fixed`, `float`, the other conversions, packing | yes |
| every operator, but for those of `SEMA` | yes |
| `assert` | yes |
| `L next random`, of a name of the body's own | yes |
| `L random`, `L last random` | no: they share one state |
| operators of `SEMA` | no |
| transput, and what the prelude for GNU Algol 68 has for files and the process | no |

A body that needs random numbers takes a generator of its own:
[the module `RANDOM`](libraries.md#random-random-numbers-from-a-seed).

An application that is not allowed is `E-EFF-2`, `E-EFF-3` or `E-EFF-4` ([diagnostics.md](diagnostics.md)).

## A routine handed over by its name

The name of a routine that is allowed stands where a `PURE PROC` is required, with exactly the routine's own parameters and
result: `map_real (a, sqrt)`. Any other is [`E-MODE-3`](diagnostics/syntax.md#e-mode-3) there.

This holds for the routines of the tables. An operator has no name to hand over: write a routine text that applies it.

## What the tables do not judge

They are about the standard environment alone, the units that define `STANDARD`, `GA68` and `JIT`. A body applies
their routines and operators without a capture.

### Declarations of modules

A module of the library or of your own is treated as your program is:

| What the text applies | Rule |
|---|---|
| a routine or an operator of a module | its mode must be pure: `E-EFF-4`, `E-CAP-4` |
| a variable of a module, in a pure routine text | refused: `E-PURE-1` |
| a variable of a module, in a deterministic body | the body has its value from the start on; `E-EFF-1` where the name is needed |

### Bounds of a mode

A declarer elaborates the bounds of the modes that it names (RR 4.6.2). So where a generator or a variable declaration
of a body names a mode declared outside, its bounds come under the rules of the body.

| What the bound has | What happens |
|---|---|
| calls and operators | checked as the body's own |
| a value | captured by the body |
| a variable | `E-PURE-1` in a pure routine text, `E-EFF-1` in a deterministic body |
| a declaration, a loop, a local generator, a routine text, or its own mode again | refused in an `ASYNC` clause and in a pure routine text: `E-EFF-100` |

## How to read the tables

`L` stands for a size, the same at every place of a line: nothing, or some `SHORT`s or `LONG`s. In a name it is
written small, as in `long_sqrt`.

`LONG L` is the next longer size, also where `L` is some `SHORT`s: `LENG` of a `SHORT INT` is an `INT`.

The column of sizes says from which to which size of `L` there is such a declaration. A dash is a line without `L`.

Operators of the same mode stand in one line.

You may write blanks in a name in the place of underscores.

### The unions in the tables

`NUMBER` is the union of the integers and the reals of every size, which `whole`, `fixed` and `float` take. A program may
write it, as in `PURE PROC (NUMBER, INT) STRING text = whole`.

`SIMPLOUT` and `SIMPLIN` are the values that are written and the names that are read into. The Report hides them (RR
10.3.2.2.a, b), and so does PA/68: a program that wants one declares it."""]
    # a family of declarations that differ in one size is one line
    SIZE = re.compile(r"\b((?:(?:LONG|SHORT) )*)(INT|REAL|COMPL|BITS|BYTES)\b")
    def steps(size): return size.split().count("LONG") - size.split().count("SHORT")
    def size_name(n): return "`" + " ".join(["LONG" if n > 0 else "SHORT"] * abs(n)) + "`" if n else "none"
    def folds(items):
        """the declarations as lines (name, mode, sizes, class): those that differ in one size alone are one line, with L for it"""
        families = {}
        for k, name, sig, cls in items:
            pre = re.match(r"(?:(?:long|short)_)*", name).group(0) if k == "PROC" else ""
            sizes = [steps(m.group(1)) for m in SIZE.finditer(sig)]; own = steps(pre.replace("_", " ").upper())
            families.setdefault((k, name[len(pre):], SIZE.sub(r"\2", sig), cls), []).append((own, sizes, name, sig))
        out = []
        for (k, base, bare, cls), members in families.items():
            varies = [len({m[1][i] for m in members}) > 1 for i in range(len(members[0][1]))]
            named = len({m[0] for m in members}) > 1
            def differing(m): return [m[1][i] for i, v in enumerate(varies) if v] + ([m[0]] if named else [])
            shape = {tuple(x - min(differing(m)) for x in differing(m)) for m in members} if any(varies) or named else set()
            got = sorted(min(differing(m)) for m in members) if len(shape) == 1 and max(min(shape)) <= 1 else []   # (L and LONG L alone)
            if got and got == list(range(got[0], got[0] + len(got))):
                offsets = iter(min(shape)); n = iter(varies)
                def shown(m): return ("LONG L " if next(offsets) else "L ") + m.group(2) if next(n) else m.group(0)
                out.append((k, ("L_" if named else "") + base, SIZE.sub(shown, members[0][3]), f"{size_name(got[0])} to {size_name(got[-1])}", cls))
            else:
                out += [(k, m[2], m[3], "-", cls) for m in members]
        return out
    TITLES = (("Standard environment", "The standard prelude"), ("GNU prelude (ga68compat.a68)", "The prelude for GNU Algol 68"))
    KINDS = (("On complex numbers", "COMPL"), ("On bits", "BITS"), ("On bytes", "BYTES"), ("On characters and strings", "CHAR|STRING"), ("On truth values", "BOOL"))
    NUMBERS = {("INT",): "On integers", ("REAL",): "On reals", ("INT", "REAL"): "On an integer and a real"}
    def by_operands(lines):
        """the lines of a long table by the kinds of their operands: [(heading, lines)], the numbers first, no line left out"""
        groups = {x: [] for x in [*NUMBERS.values(), *(k[0] for k in KINDS)]}
        for l in lines:
            operands = l[2][:l[2].index(")")]; numbers = tuple(sorted(set(re.findall(r"\b(?:INT|REAL)\b", operands))))
            groups[next((k for k, words in KINDS if re.search(rf"\b(?:{words})\b", operands)), NUMBERS.get(numbers))].append(l)
        return [(k, v) for k, v in groups.items() if v]
    def together(lines):
        """operators of one mode, sizes and class as one line that names them all"""
        same = {}
        for k, n, sig, z, c in lines: same.setdefault((k, sig, z, c), []).append(f"`{n}`")
        return [(k, ", ".join(dict.fromkeys(ns)), sig, z, c) for (k, sig, z, c), ns in same.items()]
    def library(r): return folded(r[2]).startswith("pa68vec")
    for section, title in TITLES:
        doc += ["", f"## {title}"]
        if section != "Standard environment": doc += ["", "It is there with `--gnu`."]
        for ok, verdict in ((False, "not allowed"), (True, "allowed")):
            for kind, what in (("PROC", "Routines"), ("OP", "Operators")):
                sel = [(r[1], r[2], r[3], r[5]) for r in rows if r[0] == section and r[1] == kind and r[4] == ok and not library(r)]
                if not sel: continue
                lines = folds(sel); one = len({l[4] for l in lines}) == 1
                doc += ["", f"### {what} that are {verdict}", ""]
                if one: doc += [f"All of them: {lines[0][4]}.", ""]
                head = ["| Name | Mode | Sizes |", "|---|---|---|"] if one else ["| Name | Mode | Sizes | Why |", "|---|---|---|---|"]
                groups = by_operands(lines) if kind == "OP" and len(lines) > 40 else [("", lines)]   # (a long table is one for each kind of operand)
                for name, part in groups:
                    if name: doc += [f"#### {name}", ""]; part = together(part)
                    doc += head + [f"| {n if name else f'`{n}`'} | `{s}` | {z} |" + ("" if one else f" {c} |") for _, n, s, z, c in part] + ([""] if name else [])
                if groups[0][0]: doc.pop()
    sel = [(r[1], r[2], r[3], r[5]) for r in rows if library(r)]
    doc += ["", "## Routines for the library alone", "",
            "The library's pure routines apply these. A program that names one is refused with `E-FFI-13`.", "",
            "| Name | Mode | What it is |", "|---|---|---|"] + [f"| `{n}` | `{s}` | {c} |" for _, n, s, _, c in folds(sel)]
    ne = sum(1 for r in rows if r[4]); ni = len(rows) - ne
    doc += ["", f"""## How the tables are made

`make classification` runs `rt/prelude/gen_classification.py`. It reads the preludes, {len(rows)} declarations, and
writes this document and `src/sema/primitives.a68`, the table that the effects pass reads.

A routine that the script does not know stops it. Whoever adds a routine to a prelude says there to which class it
belongs (Foundation 5.12.1, 6.1, 9.3).

## How this is checked

| Check | What it holds |
|---|---|
| `make check-purity` | document and table are what the script makes; a call of every line, inside an `ASYNC` clause, is taken or refused as said |
| `tests/effects/mod*.a68`, `tests/mod/purity.a68` | the declarations of modules |
| `tests/effects/bounds*.a68`, `tests/run/outerbounds.a68` | the bounds of modes |"""]
    open(os.path.join(out_root, "doc", "purity.md"), "w").write("\n".join(doc) + "\n")
    # ---- the module ----
    elig = sorted({folded(r[2]) for r in rows if r[1] == "PROC" and r[4]})
    inel = sorted({(folded(r[2]), r[5]) for r in rows if r[1] == "PROC" and not r[4]})
    def row_text(items, indent):
        lines, cur = [], ""
        for s in items:
            piece = f'"{s}"'
            if len(cur) + len(piece) > 100: lines.append(cur.rstrip()); cur = ""
            cur += piece + ", "
        lines.append(cur.rstrip().rstrip(","))
        return (",\n" + " " * indent).join(l.rstrip(",") for l in lines)
    mod = ['COMMENT PRIMITIVES - the deterministic primitive set (Foundation 5.12.1, 9.3): the standard routines that',
           '  deterministic bodies and pure routine texts may call, and the effect classes of the others. Generated from',
           '  the prelude texts by rt/prelude/gen_classification.py together with doc/purity.md; do not edit, run',
           '  make classification. COMMENT', '', 'MODULE PRIMITIVES =', 'DEF', '',
           '  [] STRING eligible_names = (' + row_text(elig, 30) + ');',
           '  [] STRING ineligible_names = (' + row_text([n for n, _ in inel], 32) + ');',
           '  [] STRING ineligible_classes = (' + row_text([c.split(":")[0].split(" (")[0] for _, c in inel], 34) + ');', '',
           '  PUB PROC eligible_primitive = (STRING name) BOOL:   { a standard routine of the deterministic primitive set }',
           '    BEGIN BOOL found := FALSE;',
           '          FOR i TO UPB eligible_names WHILE NOT found DO found := eligible_names[i] = name OD;',
           '          found',
           '    END;', '',
           '  PUB PROC effect_class_of = (STRING name) STRING:   { the effect class that makes a standard routine ineligible, "" if unknown }',
           '    BEGIN STRING found := "";',
           '          FOR i TO UPB ineligible_names WHILE found = "" DO IF ineligible_names[i] = name THEN found := ineligible_classes[i] FI OD;',
           '          found',
           '    END;', '', '  SKIP', 'FED', '']
    open(os.path.join(out_root, "src", "sema", "primitives.a68"), "w").write("\n".join(mod))
    # ---- the test programs ----
    if tests_dir:
        def call(name, sig):
            ps = params_of(sig)
            return name + (" (" + ", ".join(mode_cast(m) for m in ps) + ")" if ps else "")
        def op_call(sym, sig):
            ps = params_of(sig)
            return (f"{mode_cast(ps[0])} {sym} {mode_cast(ps[1])}" if len(ps) == 2 else f"{sym} {mode_cast(ps[0])}")
        def program(items, void_result):
            body = ";\n    ".join(f"VOID ({it})" for it in items)
            return "BEGIN\n  FUT INT f = ASYNC (\n    " + body + ";\n    0);\n  SKIP\nEND\n"
        # (X170c) the vector kernels of the runtime are the library's (E-FFI-13): no program may apply them, and the
        # library's pure texts that call them are their test
        good = [call(n, s) if k == "PROC" else op_call(n, s) for _, k, n, s, ok, _ in rows if ok and not n.replace("_", "").startswith("pa68vec")]
        bad = [call(n, s) if k == "PROC" else op_call(n, s) for _, k, n, s, ok, _ in rows if not ok]
        os.makedirs(tests_dir, exist_ok=True)
        open(os.path.join(tests_dir, "eligible_calls.a68"), "w").write(program(good, False))
        open(os.path.join(tests_dir, "ineligible_calls.a68"), "w").write(program(bad, False))
        open(os.path.join(tests_dir, "ineligible_count.txt"), "w").write(str(len(bad)) + "\n")
        # the identifiers as values where a PURE PROC is required (Foundation 6.3), one declaration a line
        def pure_mode(sig, change=lambda ps, result: (ps, result)):
            ps = params_of(sig); depth = 0; result = sig
            if sig.startswith("("):
                for k, c in enumerate(sig):
                    depth += (c == "(") - (c == ")")
                    if depth == 0: result = sig[k + 1:].strip(); break
            for name, fields in HIDDEN.items(): ps = [re.sub(rf"\b{name}\b", fields, p) for p in ps]; result = re.sub(rf"\b{name}\b", fields, result)
            ps, result = change(ps, result)
            return "PURE PROC " + ("(" + ", ".join(ps) + ") " if ps else "") + result
        routines = [(n, s, ok) for _, k, n, s, ok, _ in rows if k == "PROC" and not n.replace("_", "").startswith("pa68vec")]
        changes = (lambda ps, result: (ps + ["BOOL"], result), lambda ps, result: (ps, "BOOL" if result != "BOOL" else "CHAR"),
                   lambda ps, result: (["BOOL" if ps[:1] != ["BOOL"] else "CHAR"] + ps[1:], result))   # one parameter more, another result, another first parameter
        def values(items): return "BEGIN\n" + "".join(f"  {m} v{i} = {n};\n" for i, (m, n) in enumerate(items)) + "  SKIP\nEND\n"
        good = [(pure_mode(s), n) for n, s, ok in routines if ok]; bad = [(pure_mode(s), n) for n, s, ok in routines if not ok]
        other = [(pure_mode(s, c), n) for n, s, ok in routines if ok for c in changes]
        for name, items in (("eligible_values", good), ("ineligible_values", bad), ("other_modes", other)):
            open(os.path.join(tests_dir, name + ".a68"), "w").write(values(items))
    print(f"classification: {len(rows)} declarations, {ne} eligible, {ni} ineligible")

if __name__ == "__main__":
    main()
