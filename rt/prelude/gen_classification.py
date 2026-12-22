#!/usr/bin/env python3
"""The purity classification of the standard environment (Foundation 5.12.1, 9.3; plan/d_design.md D2).
Reads the prelude texts (rt/prelude/standard.a68, ga68compat.a68), finds every PUB PROC and PUB OP declaration,
classifies each as eligible (a deterministic primitive) or ineligible with the effect class of Foundation 6.1
that justifies it, and writes the artifact doc/purity.md and the module src/sema/primitives.a68 the effects pass
consults. --tests DIR writes two programs for tests/tools/purity-check.py: every eligible call inside ASYNC (must
pass) and every ineligible one (must be rejected). Run: make classification."""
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
         **{k: "the runtime's vector kernels (X170c: whole-row work of the library; a REF INT is the caller's private name)" for k in (
             "pa68vecsumreal", "pa68vecsumint", "pa68vecrealrows", "pa68vecrealscalar", "pa68vecrealmonadic", "pa68vecintrows",
             "pa68vecintscalar", "pa68vecintmonadic", "pa68vecwiden", "pa68vecrealtoint", "pa68vecfindchar", "pa68vecfindlastchar",
             "pa68veccountchar")},
         **{k: "the offer to a device (X172d: the library's whole-row work; its effect is time)" for k in (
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
HIDDEN = {"Pa68Book": "STRUCT (INT pa68_record)", "Pa68Conv": "STRUCT (INT pa68_key)"}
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
    std = open(os.path.join(here, "standard.a68")).read(); gnu = open(os.path.join(here, "ga68compat.a68")).read()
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
    doc = ["# Purity classification of the standard environment", "",
           "Foundation 5.12.1 and 9.3: every routine and operator of the standard environment (`rt/prelude/standard.a68`,",
           "with the GNU prelude `ga68compat.a68`) is eligible inside deterministic bodies and pure routine texts, or",
           "ineligible with the effect class (Foundation 6.1) that justifies it. Generated by",
           "`rt/prelude/gen_classification.py` (`make classification`), which also writes `src/sema/primitives.a68`,",
           "the table the effects pass consults; `make check-purity` compiles a call of every entry inside `ASYNC`",
           "and checks the verdict. Operators on `SEMA` are the only ineligible operators; `L random` and `L last random`",
           "use shared state (the module `RANDOM` of the library has a generator whose state is a value, and `L next random`",
           "of a name of the body's own is eligible); everything of RR 10.3",
           "is transput.", "",
           "Only the standard environment is judged by this table: the units that define the modules `STANDARD`, `GA68`",
           "and `JIT`. Their facilities are bound statically (5.12), so a body or a pure routine text applies them without",
           "a capture. A declaration of any other unit, a module of a library or of the user as much as one of the program,",
           "comes under the rules of 5.3 and 6.2 like the program's own: a variable of a module is no dependency a pure",
           "routine text may have (`E-PURE-1`), a deterministic body holds its value from the initiation on (rule C2,",
           "`E-EFF-1` where the name is needed), and a routine or operator of a module must be of a pure mode to be applied",
           "there (`E-EFF-4`, `E-CAP-4`). Until X26 every unit before the program was taken for the standard environment,",
           "and a pure routine or the body of a `DPAR FOR` could write a public variable of a module unnoticed",
           "(`tests/effects/mod*.a68`, `tests/mod/purity.a68`).", "",
           "What a body elaborates belongs to it, also where the text stands outside: an actual declarer elaborates the",
           "bounds of the modes it names (RR 4.6.2), so the bound units of a mode declared outside a pure routine text or a",
           "deterministic body and applied in a generator or a variable declaration inside it come under the body's rules",
           "(X27). Their calls and operators are checked like the body's own; a value they apply is a capture of the body;",
           "a variable is `E-PURE-1` in a pure routine text and `E-EFF-1` in a deterministic body (there it would be the",
           "value held from the initiation on, while the bound was written as a name); a bound that holds a routine text",
           "or a clause with a body of its own is refused (`tests/effects/bounds*.a68`, `tests/run/outerbounds.a68`).", ""]
    for section in ("Standard environment", "GNU prelude (ga68compat.a68)"):
        for kind, title in (("PROC", "routines"), ("OP", "operators")):
            sel = [r for r in rows if r[0] == section and r[1] == kind]
            if not sel: continue
            doc += [f"## {section}: {title}", "", "| Name | Mode | Verdict | Effect class or group |", "|---|---|---|---|"]
            for _, _, name, sig, ok, cls in sel:
                doc.append(f"| `{name}` | `{sig}` | {'eligible' if ok else 'ineligible'} | {cls} |")
            if kind == "PROC": doc.append("\nRoutine names are matched by the compiler with spaces and underscores dropped, as the lexer folds them.\n")
            doc.append("")
    ne = sum(1 for r in rows if r[4]); ni = len(rows) - ne
    doc.append(f"{len(rows)} declarations: {ne} eligible, {ni} ineligible.")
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
    print(f"classification: {len(rows)} declarations, {ne} eligible, {ni} ineligible")

if __name__ == "__main__":
    main()
