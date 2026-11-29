#!/usr/bin/env python3
"""codes-check.py --doc doc/diagnostics.md [--options doc/options.md] [--self-test]

The catalogue of the diagnostic codes (doc/diagnostics.md, X152) against the sources, the goldens and the documents of
the repository, both ways:

  1. every code a source writes is a row: an E- or W- code as a string of a source under src/, rt/ or tools/ (the
     form `"E-SYN-41"`); an F- code as the failure class a failing routine of an engine is given, every string of
     that argument (`pa_fail("bounds",` in the runtime's C, `fail (task, (v = 2 | "scope" | "transput"),` in the
     reference interpreter, `fail_call ("bounds",` in the native emitter, `pa_fail(", q ("bounds")` and
     `fail_expr ("bounds",` in the C emitter) or as a written line (`error F-resource-exhaustion:`);
  2. every row is written by a source, or is marked `never issued` or `retired`, and then no source writes it;
  3. the passes the column "Said by" of a row names are those whose sources (the table headed "Pass") write the code,
     and every source that writes a code is the source of a pass;
  4. the test the column "Shown by" names exists and its golden (FILE.diag beside it, NAME.out for tests/repl/NAME.in)
     or a line of the Makefile that names it holds the code; a row that says `unreachable` (X157) is a guard of a
     source that no program reaches (its meaning says why): a source writes it and no golden holds it, and it is not
     among the codes that no test shows; a row that names none (a dash) has a code that no golden
     holds;
  5. every code in a golden (tests/**/*.diag, tests/repl/*.out) and every code a document (doc/, spec/, skills/, the
     README, the roadmap, the change log) or a check tool (tests/tools/*.py) names is a row, and no golden holds a
     code that is never issued or retired;
  6. the status of every failure is the one the runtimes give its class (status_of_class in the reference
     interpreter, pa_status_of_class in rt/c/pa68rt.h), and doc/options.md's table of statuses agrees: a row there
     that names a failure has its status, every status of the failures has a row there, the row of 3 names the
     E- codes.

With --self-test the checker is first run on copies of the texts with one defect each (a row taken out, a code new
in a source, a golden with an unknown code, a pass, a test, a status, a document gone wrong), each of which must be
told and named; then on the texts as they stand."""
import argparse, os, re, sys

NOT_CODES = {"W-grammar": "a two-level grammar (van Wijngaarden's), not a warning",
             "W-n": "the family of warnings (spec/observability.md O-2.4)",
             "W-word": "a placeholder in the skill", "F-class": "a placeholder for a failure class"}
SOURCE_TOPS = ("src", "rt", "tools")
SOURCE_EXTS = (".a68", ".c", ".h", ".rs", ".py", ".in", ".sh")
DOC_TOPS = ("doc", "spec", "skills")
DOC_FILES = ("README.md", "ROADMAP.md", "CHANGELOG.md")
NOT_ISSUED = ("never issued", "retired")
CODE_IN_GOLDEN = re.compile(r"(?:error|warning) ([EWF]-[A-Za-z]+(?:-[A-Za-z0-9]+)*):")
CODE_IN_SOURCE = re.compile(r'"([EW]-[A-Za-z]+(?:-[A-Za-z0-9]+)*)"')
CODE_IN_TEXT = re.compile(r"(?<![A-Za-z0-9_-])([EW]-[A-Z]+-[0-9]+|[WF]-[a-z]+(?:-[a-z]+)*)(?![A-Za-z0-9_])")
FAIL_CALLS = re.compile(r'\bpa_fail(?:_string)?\(|\bfail \([a-z_]+, |\bfail_call \(|\bfail_expr \(')   # (the class is the argument behind)
FAIL_FORMS = [re.compile(p) for p in (
    r'pa_fail(?:_string)?\([^a-z"]*q \("([a-z ]+)"\)',     # the C emitter: pa_fail(", q ("bounds"), ...
    r'error F-([a-z]+(?:-[a-z0-9]+)*)')]                     # a line written as it stands

def first_argument(s, at):
    """the text from at to the first comma outside brackets and strings (a doubled quote of ALGOL 68 opens and closes)"""
    depth = 0; inside = False; i = at
    while i < len(s) and i < at + 400:
        ch = s[i]
        if ch == '"': inside = not inside
        elif not inside:
            if ch in "([": depth += 1
            elif ch in ")]":
                if depth == 0: break
                depth -= 1
            elif ch == "," and depth == 0: break
        i += 1
    return s[at:i]

def failure_classes(s):
    """the classes a source gives its failing routines: every string in the class argument, a choice of two included"""
    got = [c for m in FAIL_CALLS.finditer(s) for c in re.findall(r'"+([a-z][a-z ]*)"', first_argument(s, m.end()))]
    return got + [c for form in FAIL_FORMS for c in form.findall(s)]

class Tree:
    """the texts of the repository, with the edits of a self-test laid over them (a path to a text, or to None: gone)"""
    def __init__(self, root, over=None):
        self.root = root; self.over = dict(over or {}); self.cache = {}
    def read(self, rel):
        if rel in self.over:
            if self.over[rel] is None: raise FileNotFoundError(rel)
            return self.over[rel]
        if rel not in self.cache: self.cache[rel] = open(os.path.join(self.root, rel), errors="replace").read()
        return self.cache[rel]
    def exists(self, rel):
        return self.over[rel] is not None if rel in self.over else os.path.isfile(os.path.join(self.root, rel))
    def walk(self, top, exts):
        got = set()
        for d, dirs, files in os.walk(os.path.join(self.root, top)):
            dirs[:] = [x for x in dirs if not x.startswith(".")]
            for f in files:
                if f.endswith(exts): got.add(os.path.relpath(os.path.join(d, f), self.root))
        for rel, t in self.over.items():
            if rel.startswith(top + "/") and rel.endswith(exts):
                (got.add if t is not None else got.discard)(rel)
        return sorted(got)
    def derived(self, **edits):
        t = Tree(self.root, self.over); t.cache = self.cache; t.over.update(edits); return t

def tables(text):
    """the tables of a Markdown text: for each the cells of its head and its rows (an escaped bar stays in its cell)"""
    out = []; rows = None
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
            if rows is None: rows = [cells]
            elif not all(re.fullmatch(r":?-+:?", c) for c in cells): rows.append(cells)
        elif rows is not None: out.append(rows); rows = None
    return out

def holds(text, code):
    return re.search(r"(?<![A-Za-z0-9_-])%s(?![A-Za-z0-9_-])" % re.escape(code), text) is not None

def check(tree, doc, options):
    bad = []; facts = {}
    text = tree.read(doc)
    # ---- the catalogue ----
    rows = {}; passes = {}
    for t in tables(text):
        head = t[0]
        if head[0] == "Pass":
            for r in t[1:]:
                passes[r[0]] = re.findall(r"`([^`]+)`", r[1])
                for s in passes[r[0]]:
                    if not tree.exists(s): bad.append("the pass %s names the source %s, which is not there" % (r[0], s))
        elif head[0] == "Code":
            if len(head) != 4: bad.append("a table of codes has %d columns, 4 are expected: %s" % (len(head), head)); continue
            for r in t[1:]:
                if len(r) != 4: bad.append("the row %s has %d cells" % (r[0][:40], len(r))); continue
                m = re.fullmatch(r"`([EWF]-[A-Za-z]+(?:-[A-Za-z0-9]+)*)`", r[0])
                if not m: bad.append("the first cell %r of a row is no code" % r[0]); continue
                c = m.group(1)
                if c in rows: bad.append("%s has two rows" % c)
                rows[c] = {"meaning": r[1], "third": r[2], "shown": r[3], "head": head[2]}
    if not passes: bad.append("the table of the passes (headed \"Pass\") is not found")
    if len(rows) < 100: bad.append("only %d rows of codes are found: this tool reads the catalogue the wrong way" % len(rows))
    def issued(c): return rows[c]["third"] not in NOT_ISSUED
    pass_of_source = {s: p for p, ss in passes.items() for s in ss}

    # ---- what the sources write ----
    written = {}; fclasses = {}
    for top in SOURCE_TOPS:
        for rel in tree.walk(top, SOURCE_EXTS):
            s = tree.read(rel)
            for c in CODE_IN_SOURCE.findall(s): written.setdefault(c, set()).add(rel)
            for cls in failure_classes(s): fclasses.setdefault("F-" + cls.replace(" ", "-"), set()).add(rel)
    for c in sorted(written):
        if c not in rows: bad.append("%s is written by %s and has no row in %s" % (c, ", ".join(sorted(written[c])), doc)); continue
        if not issued(c): bad.append("%s is %s in %s, and %s writes it" % (c, rows[c]["third"], doc, ", ".join(sorted(written[c]))))
        if rows[c]["head"] != "Said by": bad.append("%s stands in a table of failures" % c); continue
        said = set(x.strip() for x in rows[c]["third"].split(","))
        for p in sorted(said - set(passes)): bad.append("the row of %s names the pass %r, which the table of the passes has not" % (c, p))
        found = set()
        for rel in written[c]:
            if rel in pass_of_source: found.add(pass_of_source[rel])
            else: bad.append("%s writes %s and is the source of no pass in the table of the passes" % (rel, c))
        if said & set(passes) != found:
            bad.append("the row of %s says it is said by %s; the sources say %s" % (c, ", ".join(sorted(said)), ", ".join(sorted(found)) or "none"))
    for c in sorted(fclasses):
        if c not in rows: bad.append("the failure %s is raised in %s and has no row in %s" % (c, ", ".join(sorted(fclasses[c])), doc))
        elif not issued(c): bad.append("the failure %s is %s in %s, and %s raises it" % (c, rows[c]["third"], doc, ", ".join(sorted(fclasses[c]))))
    for c in sorted(rows):
        if issued(c) and c not in written and c not in fclasses:
            bad.append("%s has a row in %s and no source writes it (mark it never issued or retired)" % (c, doc))

    # ---- the goldens and the tests the rows name ----
    goldens = tree.walk("tests", (".diag",)) + [g for g in tree.walk("tests/repl", (".out",))]
    in_golden = {}
    for g in goldens:
        for c in CODE_IN_GOLDEN.findall(tree.read(g)): in_golden.setdefault(c, []).append(g)
    for c in sorted(in_golden):
        if c not in rows: bad.append("%s is in the golden %s and has no row in %s" % (c, in_golden[c][0], doc))
        elif not issued(c): bad.append("%s is %s in %s, and the golden %s holds it" % (c, rows[c]["third"], doc, in_golden[c][0]))
    makefile = tree.read("Makefile").splitlines()
    shown = 0
    for c, r in sorted(rows.items()):
        cell = r["shown"]
        if cell in ("—", "-", ""):
            if c in in_golden: bad.append("the row of %s names no test, and the golden %s shows it: name it" % (c, in_golden[c][0]))
            continue
        if cell == "unreachable":   # (X157) a guard that no program reaches
            if c in in_golden: bad.append("the row of %s says that no program reaches it, and the golden %s holds it: name that test" % (c, in_golden[c][0]))
            if not issued(c): bad.append("the row of %s says unreachable, and it is %s: a guard is written by a source" % (c, r["third"]))
            continue
        m = re.fullmatch(r"`(tests/[^`]+)`", cell)
        if not m: bad.append("the row of %s shows %r: a test's path in backquotes or a dash is expected" % (c, cell)); continue
        path = m.group(1)
        if not tree.exists(path): bad.append("the row of %s names %s, which is not there" % (c, path)); continue
        stem = re.sub(r"\.(a68\.md|a68|in|sh)$", "", path)   # (M3: a test of tests/sep is its run.sh, its golden run.diag) #
        golden = stem + (".out" if path.startswith("tests/repl/") else ".diag")
        if tree.exists(golden) and holds(tree.read(golden), c): shown += 1; continue
        if any(path in line and holds(line, c) for line in makefile): shown += 1; continue
        bad.append("the row of %s names %s, and neither its golden %s nor a line of the Makefile that names it holds the code" % (c, path, golden))

    # ---- the documents and the check tools ----
    docs = [d for top in DOC_TOPS for d in tree.walk(top, (".md",))] + [d for d in DOC_FILES if tree.exists(d)]
    docs += [t for t in tree.walk("tests/tools", (".py",)) if not t.endswith("codes-check.py")]
    named = {}
    for d in docs:
        for c in CODE_IN_TEXT.findall(tree.read(d)):
            if c not in NOT_CODES: named.setdefault(c, d)
    for c in sorted(named):
        if c not in rows: bad.append("%s names %s, which has no row in %s" % (named[c], c, doc))

    # ---- the statuses ----
    def classes_status(text, form, default_form):
        got = {m.group(1): int(m.group(2)) for m in re.finditer(form, text)}
        d = re.search(default_form, text)
        return got, (int(d.group(1)) if d else None)
    interp, idef = classes_status(tree.read("src/engine/interp.a68"), r'class = "([a-z ]+)" \| ([0-9]+)', r'PROC status_of_class = \(STRING class\) INT:.*\| ([0-9]+)\);')
    header = tree.read("rt/c/pa68rt.h")
    body = header[header.index("static int pa_status_of_class"):] if "static int pa_status_of_class" in header else ""
    body = body[:body.index("\n}")] if "\n}" in body else body
    crt, cdef = classes_status(body, r'strcmp\(cls, "([a-z ]+)"\)\) return ([0-9]+);', r'\n  return ([0-9]+);')
    if not interp or idef is None: bad.append("status_of_class is not found in src/engine/interp.a68: this tool reads it the wrong way")
    if not crt or cdef is None: bad.append("pa_status_of_class is not found in rt/c/pa68rt.h: this tool reads it the wrong way")
    statuses = {}
    for c, r in rows.items():
        if r["head"] != "Status" or not issued(c): continue
        if not re.fullmatch(r"[0-9]+", r["third"]): bad.append("the status of %s is %r, a number is expected" % (c, r["third"])); continue
        st = int(r["third"]); statuses[c] = st; cls = c[2:].replace("-", " ")
        for who, table, default in (("the reference interpreter", interp, idef), ("the runtime", crt, cdef)):
            if table.get(cls, default) != st:
                bad.append("%s ends %s with %s, %s says %d" % (who, c, table.get(cls, default), doc, st))
    for who, table in (("the reference interpreter", interp), ("the runtime", crt)):
        for cls in sorted(table):
            if "F-" + cls.replace(" ", "-") not in statuses: bad.append("%s gives the class %r a status, and %s has no failure of it" % (who, cls, doc))
    if options:
        status_rows = {}
        for t in tables(tree.read(options)):
            if t[0][0] == "Status":
                for r in t[1:]:
                    if re.fullmatch(r"[0-9]+", r[0]): status_rows[int(r[0])] = r[1]
        if not status_rows: bad.append("%s has no table headed \"Status\"" % options)
        for st, meaning in sorted(status_rows.items()):
            for c in CODE_IN_TEXT.findall(meaning):
                if c.startswith("F-") and statuses.get(c) not in (None, st):
                    bad.append("%s gives %s the status %d, %s %d" % (options, c, st, doc, statuses[c]))
                if c.startswith("F-") and c not in statuses: bad.append("%s names %s in its row of %d, and %s has no failure of that name" % (options, c, st, doc))
        for st in sorted(set(statuses.values())):
            if st not in status_rows: bad.append("%s ends %s with %d, and the table of statuses in %s has no row for %d" % (doc, ", ".join(sorted(c for c in statuses if statuses[c] == st)), st, options, st))
        if "E-" not in status_rows.get(3, ""): bad.append("the row of the status 3 in %s does not name the E- codes" % options)
    facts.update(rows=len(rows), issued=sum(1 for c in rows if issued(c)), never=sum(1 for c in rows if rows[c]["third"] == "never issued"),
                 retired=sum(1 for c in rows if rows[c]["third"] == "retired"), written=len(written) + len(fclasses), goldens=len(goldens),
                 docs=len(docs), shown=shown, passes=len(passes), unshown=sorted(c for c in rows if issued(c) and rows[c]["shown"] in ("—", "-", "")),
                 unreachable=sorted(c for c in rows if rows[c]["shown"] == "unreachable"))
    return bad, facts

def self_test(tree, doc, options):
    """each case: the edits of one defect, and a word the report must hold; the checker must tell every one"""
    text = tree.read(doc); opt = tree.read(options)
    def row_edit(code, cell, new):
        lines = text.splitlines(True)
        for i, l in enumerate(lines):
            if l.startswith("| `%s` |" % code):
                cells = re.split(r"(?<!\\)\|", l.rstrip("\n"))
                cells[cell + 1] = " " + new + " "; lines[i] = "|".join(cells) + "\n"; return "".join(lines)
        raise SystemExit("self-test: no row of %s in %s" % (code, doc))
    def without_row(code): return "".join(l for l in text.splitlines(True) if not l.startswith("| `%s` |" % code))
    coerce = tree.read("src/sema/coerce.a68"); header = tree.read("rt/c/pa68rt.h")
    cases = [
        ("a row taken out of the catalogue", {doc: without_row("E-MOD-2")}, "E-MOD-2 is written by"),
        ("a failure's row taken out", {doc: without_row("F-loop-step")}, "the failure F-loop-step is raised"),
        ("a new code in a source", {"src/sema/coerce.a68": coerce + '\n# error (n, "E-MODE-199", "a new refusal") #\n'}, "E-MODE-199 is written by"),
        ("a new failure class in the runtime", {"rt/c/pa68rt.h": header + '\nstatic void pa_x_probe(void) { pa_fail("lost thread", 0, "?"); }\n'}, "F-lost-thread"),
        ("a golden with an unknown code", {"tests/run/codes_probe.diag": "codes_probe.a68:1:1: error E-SYN-99: unknown\n"}, "E-SYN-99 is in the golden"),
        ("a golden with a code never issued", {"tests/run/codes_probe.diag": "codes_probe.a68:1:1: error E-MOD-4: an import\n"}, "E-MOD-4 is never issued"),
        ("a code written by a source marked never issued", {doc: row_edit("E-ID-4", 2, "never issued")}, "E-ID-4 is never issued"),
        ("a code no source writes, not marked", {doc: row_edit("E-PURE-4", 2, "effects")}, "E-PURE-4 has a row"),
        ("the wrong pass", {doc: row_edit("E-ID-2", 2, "parser")}, "the row of E-ID-2 says"),
        ("a pass that is no pass", {doc: row_edit("E-ID-2", 2, "identifier")}, "names the pass 'identifier'"),
        ("a test whose golden lacks the code", {doc: row_edit("E-SYN-38", 3, "`tests/run/separator.a68`")}, "the row of E-SYN-38 names tests/run/separator.a68"),
        ("a test that is not there", {doc: row_edit("E-SYN-38", 3, "`tests/run/no_such_test.a68`")}, "which is not there"),
        ("no test named where a golden shows the code", {doc: row_edit("E-SYN-38", 3, "—")}, "the row of E-SYN-38 names no test"),
        ("a code said unreachable that a golden holds", {doc: row_edit("E-SYN-38", 3, "unreachable")}, "the row of E-SYN-38 says that no program reaches it"),
        ("a status that is not the runtime's", {doc: row_edit("F-deadlock", 2, "1")}, "ends F-deadlock with 72"),
        ("a status the options do not list", {options: opt.replace("| 72 |", "| 73 |")}, "has no row for 72"),
        ("a status the options give otherwise", {options: re.sub(r"\| 71 \|", "| 1 |", opt, count=1)}, "gives F-resource-exhaustion the status 1"),
        ("a document that names an unknown code", {"README.md": tree.read("README.md") + "\nA refusal E-FOO-7 is told.\n"}, "names E-FOO-7"),
        ("a check tool that names an unknown code", {"tests/tools/skill-check.py": tree.read("tests/tools/skill-check.py") + "\n# W-nonsense #\n"}, "names W-nonsense"),
        ("a source of no pass that writes a code", {"src/driver/pa68c.a68": tree.read("src/driver/pa68c.a68") + '\n# "E-SYN-10" #\n'}, "src/driver/pa68c.a68 writes E-SYN-10"),
    ]
    failed = 0
    for what, edits, word in cases:
        bad, _ = check(tree.derived(**edits), doc, options)
        if not any(word in b for b in bad):
            failed += 1; print("CODES SELF-TEST FAIL %s: not told (%d other lines%s)" % (what, len(bad), ": " + bad[0][:160] if bad else ""))
    print("codes self-test: %d cases, %d not told" % (len(cases), failed))
    return failed

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--doc", required=True); ap.add_argument("--options")
    ap.add_argument("--self-test", action="store_true"); a = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(a.doc)))
    doc = os.path.relpath(os.path.abspath(a.doc), root); options = os.path.relpath(os.path.abspath(a.options), root) if a.options else None
    tree = Tree(root)
    untold = self_test(tree, doc, options or "doc/options.md") if a.self_test else 0   # (the texts as they stand are checked whatever it says)
    bad, f = check(tree, doc, options)
    for b in bad: print("CODES FAIL " + b)
    print("codes: %d rows (%d issued, %d never issued, %d retired), %d codes written by the sources, %d shown by the tests they name, "
          "%d goldens, %d documents, %d passes: %d failures" % (f["rows"], f["issued"], f["never"], f["retired"], f["written"], f["shown"],
                                                               f["goldens"], f["docs"], f["passes"], len(bad)))
    print("codes issued that no test shows (%d): %s" % (len(f["unshown"]), " ".join(f["unshown"])))
    print("codes no program reaches, guards (%d): %s" % (len(f["unreachable"]), " ".join(f["unreachable"])))
    return 1 if bad or untold else 0

sys.exit(main())
