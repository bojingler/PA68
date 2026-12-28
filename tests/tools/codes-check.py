#!/usr/bin/env python3
"""codes-check.py --doc doc/diagnostics.md [--options doc/options.md] [--frozen tests/codes.frozen] [--self-test] [--digests]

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
     E- codes;
  7. the frozen list (tests/codes.frozen, whose head says what a code promises): every row of the catalogue has a line there and
     every line a row, so a code is neither removed nor added without a line; the row begins with the title of the line in
     bold, so a number keeps its meaning; no title stands twice, so a meaning keeps its number and its class; told, guard,
     reserved and retired are what the row's third and fourth columns say, and a failure's status is the line's; a code
     that a source writes is shown by a test, or is a guard; a new number below 100 is one that a document of spec/ names;
     a block that is closed has the digest that stands here (CLOSED), so that nothing in it changes together with its row,
     and the list's head, which says what a code promises, has its digest too (HEAD); no comment stands behind the head.
     A block has the name of the version that makes it: the blocks follow each other as their versions do, and an open
     one is of the version being made or a later one.  A release (a version without `-dev`) closes every block up to its
     own; from the first version that has a block on, it has no block of a later one.  `--digests` prints the digests;
  8. a code inside a longer text of a source (`error E-MOD-2: the object ...`: the wrappers, the drivers) is a row that is
     told; the passes are not asked there.

What this tool cannot see, and a reader of a change must: that the text behind a title says something else than the
title; that a source tells a code for a condition its title does not name (a second place, or a place that widens); a
code that a source puts together from parts; an F- class that reaches the failing routine through a variable; that two
titles fit one program.

With --self-test the checker is first run on copies of the texts with one defect each (a row taken out, a code new
in a source, a golden with an unknown code, a pass, a test, a status, a document gone wrong, a frozen code removed, renumbered,
given to another condition or another class), each of which must be told and named; then on the texts as they stand."""
import argparse, hashlib, os, re, sys

# the closed blocks of tests/codes.frozen and their digests (sha256 of the block's lines, blanks run together): a closed block
# is never changed; a digest is added here when a release closes its block
CLOSED = {
    "before the ranges were parted": "125b7fabc3a5169ffd8af0c2e5c85215a922cfd9168f25805b12ea1b62406d9a",
}
STATES = ("told", "guard", "reserved", "retired")
CHANGES = {("reserved", "told"), ("reserved", "guard"), ("reserved", "retired"), ("told", "guard"), ("told", "retired"), ("guard", "told"), ("guard", "retired")}
HEAD = "82207d4827a8b50c176b3cd8d863bbc57e45889bd2a11def0779141b4c4d3730"
CODE = r"[EWF]-[A-Za-z]+(?:-[A-Za-z0-9]+)*"

NOT_CODES = {"W-grammar": "a two-level grammar (van Wijngaarden's), not a warning",
             "W-n": "the family of warnings (spec/observability.md O-2.4)", "W-name": "the same, as X245.patch writes it",
             "F-name": "the family of failures there",
             "W-word": "a placeholder in the skill", "F-class": "a placeholder for a failure class"}
SOURCE_TOPS = ("src", "rt", "tools")
SOURCE_EXTS = (".a68", ".c", ".h", ".rs", ".py", ".in", ".sh")
DOC_TOPS = ("doc", "spec", "skills")
DOC_FILES = ("README.md", "ROADMAP.md", "CHANGELOG.md")
NOT_ISSUED = ("never issued", "retired")
CODE_IN_GOLDEN = re.compile(r"(?:error|warning) ([EWF]-[A-Za-z]+(?:-[A-Za-z0-9]+)*):")
CODE_IN_SOURCE = re.compile(r'"([EW]-[A-Za-z]+(?:-[A-Za-z0-9]+)*)"')
CODE_IN_LINE = re.compile(r"\b(?:error|warning) ([EW]-[A-Za-z]+(?:-[A-Za-z0-9]+)*):")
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

def frozen_blocks(text):
    """the blocks of the frozen list: a name and its lines each, comments and empty lines left out; and what is malformed"""
    blocks = []; bad = []; inside = False
    for i, line in enumerate(text.splitlines(), 1):
        l = " ".join(line.split())
        if not l or l.startswith("#"): continue
        if l.startswith("block ") and not inside: blocks.append((l[6:], [])); inside = True
        elif l == "end" and inside: inside = False
        elif inside: blocks[-1][1].append(l)
        else: bad.append("line %d of the frozen list stands in no block: %s" % (i, l[:80]))
    if inside: bad.append("the last block of the frozen list has no end")
    return blocks, bad

def head_of(text):
    """the lines of the frozen list before its first block, blanks run together"""
    return [" ".join(l.split()) for l in re.split(r"(?m)^block ", text)[0].splitlines() if l.strip()]

def version_key(name):
    """a version as what it is compared by, None where it is none: a release comes behind its beta versions"""
    m = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)(?:-([a-z]+)\.([0-9]+))?", name)
    return m and (int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4) is None, m.group(4) or "", int(m.group(5) or 0))

def digest_of(lines): return hashlib.sha256("\n".join(lines).encode()).hexdigest()

def check_frozen(tree, frozen, doc, rows, bad):
    """rule 7; the lines by their codes"""
    if not tree.exists(frozen): bad.append("%s is not there" % frozen); return {}
    blocks, wrong = frozen_blocks(tree.read(frozen)); bad.extend(wrong)
    spec = " ".join(tree.read(d) for d in tree.walk("spec", (".md",)))
    got = {}; titles = {}
    for nr, (name, lines) in enumerate(blocks):
        for l in lines:
            m = re.fullmatch(r"change (%s) (\w+)" % CODE, l)
            if m:
                c, state = m.groups()
                if c not in got: bad.append("%s: a change of %s, which no line before gives" % (frozen, c)); continue
                if (got[c]["state"], state) not in CHANGES: bad.append("%s: %s goes from %s to %s, which no code does" % (frozen, c, got[c]["state"], state))
                got[c]["state"] = state; continue
            m = re.fullmatch(r"(%s) (%s) (-|[0-9]+) (\S.*)" % (CODE, "|".join(STATES)), l)
            if not m: bad.append("%s: a line that is none of a code: %s" % (frozen, l[:80])); continue
            c, state, status, title = m.groups()
            if c in got: bad.append("%s has two lines in %s: a number is given once" % (c, frozen)); continue
            if title.lower() in titles: bad.append("%s and %s have one title in %s: a meaning keeps its number and its class" % (titles[title.lower()], c, frozen))
            titles.setdefault(title.lower(), c); got[c] = {"state": state, "status": status, "title": title}
            number = re.fullmatch(r"E-[A-Z]+-([0-9]+)", c)
            if nr > 0 and number and int(number.group(1)) < 100 and not holds(spec, c):
                bad.append("%s is a new number below 100 that no document of spec/ names: the implementation counts from 100" % c)
    for c in sorted(set(rows) - set(got)): bad.append("%s has a row in %s and no line in %s: a new code goes into its last block" % (c, doc, frozen))
    for c in sorted(set(got) - set(rows)): bad.append("%s is frozen and has no row in %s: a code is retired, never removed" % (c, doc))
    for c in sorted(set(got) & set(rows)):
        r = rows[c]; f = got[c]
        state = {"never issued": "reserved", "retired": "retired"}.get(r["third"]) or ("guard" if r["shown"] == "unreachable" else "told")
        if state != f["state"]: bad.append("%s is %s in %s and %s in %s" % (c, state, doc, f["state"], frozen))
        if state == "told" and r["shown"] in ("—", "-", ""): bad.append("%s is told, and its row in %s names no test that shows it" % (c, doc))
        status = r["third"] if r["head"] == "Status" and re.fullmatch(r"[0-9]+", r["third"]) else "-"
        if status != f["status"]: bad.append("%s ends with the status %s in %s and with %s in %s: a code keeps its class" % (c, status, doc, f["status"], frozen))
        m = re.match(r"\*\*(.+?)\*\*", r["meaning"])
        if not m: bad.append("the row of %s in %s does not begin with its title in bold" % (c, doc))
        elif " ".join(m.group(1).split()) != f["title"]:
            other = titles.get(" ".join(m.group(1).split()).lower())
            bad.append("%s has the title %r in %s and %r in %s: a number keeps its meaning%s" % (c, m.group(1), doc, f["title"], frozen, "" if other in (None, c) else " (that is the title of %s)" % other))
    # ---- the closed blocks ----
    names = [n for n, _ in blocks]; first = version_key(names[1]) if len(names) > 1 else None   # (the promise begins with the first version that has a block) #
    for name in CLOSED:
        if name not in names: bad.append("the closed block %r is not in %s" % (name, frozen))
    version = re.search(r'pa68_version = "([^"]*)"', tree.read("src/sysio/sysio.a68")).group(1)
    made = version[:-len("-dev")] if version.endswith("-dev") else version; before = None
    if version_key(made) is None: bad.append("the version %r is none this tool reads" % version)
    for name in names[1:]:   # (the first block has the codes given before) #
        key = version_key(name)
        if key is None: bad.append("the block %r of %s has the name of no version" % (name, frozen)); continue
        if before and key <= before: bad.append("the block %r of %s does not come behind the one of an earlier version" % (name, frozen))
        before = key
        if version_key(made) is None: continue
        if version.endswith("-dev") and name not in CLOSED and key < version_key(made):
            bad.append("the version being made is %s, and the open block of %s is %r: a new code goes into a block of its own version" % (made, frozen, name))
        if not version.endswith("-dev") and key > version_key(made) and first and version_key(made) >= first: bad.append("the version is %s, a release, and %s has the block %r of a later one" % (version, frozen, name))
    if digest_of(head_of(tree.read(frozen))) != HEAD:
        bad.append("the head of %s, which says what a code promises, has changed (its digest is not HEAD in tests/tools/codes-check.py)" % frozen)
    for i, l in enumerate(re.split(r"(?m)^block ", tree.read(frozen), maxsplit=1)[-1].splitlines()):
        if l.lstrip().startswith("#"): bad.append("a comment behind the head of %s, which no digest holds: %s" % (frozen, l.strip()[:80]))
    for nr, (name, lines) in enumerate(blocks):
        if name in CLOSED:
            if digest_of(lines) != CLOSED[name]: bad.append("the block %r of %s is closed and has changed (its digest is not the one in tests/tools/codes-check.py): what is new goes into the last block" % (name, frozen))
        elif nr + 1 < len(blocks): bad.append("the block %r of %s is followed by another and is not closed: its digest is wanted in tests/tools/codes-check.py" % (name, frozen))
        elif not version.endswith("-dev") and version_key(made) and version_key(name) and version_key(name) <= version_key(made):
            bad.append("the version is %s, a release, and the block %r of %s is not closed: its digest is wanted in tests/tools/codes-check.py" % (version, name, frozen))
    return got

def check(tree, doc, options, frozen=None):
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
    held = check_frozen(tree, frozen, doc, rows, bad) if frozen else {}
    pass_of_source = {s: p for p, ss in passes.items() for s in ss}

    # ---- what the sources write ----
    written = {}; fclasses = {}; told_in_text = {}
    for top in SOURCE_TOPS:
        for rel in tree.walk(top, SOURCE_EXTS):
            s = tree.read(rel)
            for c in CODE_IN_SOURCE.findall(s): written.setdefault(c, set()).add(rel)
            for c in CODE_IN_LINE.findall(s): told_in_text.setdefault(c, set()).add(rel)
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
    for c in sorted(told_in_text):   # (rule 8) #
        where = ", ".join(sorted(told_in_text[c]))
        if c not in rows: bad.append("%s is told by a line of %s and has no row in %s" % (c, where, doc))
        elif not issued(c): bad.append("%s is %s in %s, and a line of %s tells it" % (c, rows[c]["third"], doc, where))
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
                 docs=len(docs), shown=shown, passes=len(passes), held=len(held), unshown=sorted(c for c in rows if issued(c) and rows[c]["shown"] in ("—", "-", "")),
                 unreachable=sorted(c for c in rows if rows[c]["shown"] == "unreachable"))
    return bad, facts

def self_test(tree, doc, options, frozen):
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
    coerce = tree.read("src/sema/coerce.a68"); header = tree.read("rt/c/pa68rt.h"); effects = tree.read("src/sema/effects.a68")
    froz = tree.read(frozen); sysio = tree.read("src/sysio/sysio.a68")
    def title(code): return re.search(r"(?m)^%s +\w+ +\S+ +(\S.*)$" % re.escape(code), froz).group(1).replace("|", "\\|")
    def retitled(code, new, of=None): return (of or text).replace("| `%s` | **%s**" % (code, title(code)), "| `%s` | **%s**" % (code, new))
    def line(code): return re.search(r"(?m)^%s .*\n" % re.escape(code), froz).group(0)
    def in_list(old, new):
        if froz.count(old) != 1: raise SystemExit("self-test: %r stands %d times in %s" % (old, froz.count(old), frozen))
        return froz.replace(old, new)
    def versioned(v): return re.sub(r'pa68_version = "[^"]*"', 'pa68_version = "%s"' % v, sysio)
    def open_block(lines): return froz.rstrip("\n")[:-len("end")] + lines + "end\n"
    last = [l.split()[0] for l in frozen_blocks(froz)[0][-1][1] if not l.startswith("change ") and l.split()[1] != "reserved"][-1]   # (a code of the open block that a source writes) #
    renumbered = text.replace("| `E-EFF-3` |", "| `E-EFF-103` |")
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
        ("a frozen code removed: source, row and all", {doc: without_row("E-EFF-3")}, "E-EFF-3 is frozen and has no row"),
        ("a frozen code removed from the list too", {doc: without_row("E-EFF-3"), frozen: in_list(line("E-EFF-3"), "")}, "is closed and has changed"),
        ("a frozen code renumbered in source and catalogue", {doc: renumbered, "src/sema/effects.a68": effects.replace('"E-EFF-3"', '"E-EFF-103"')}, "E-EFF-103 has a row in"),
        ("a frozen code renumbered, with a line for the new number", {doc: renumbered, frozen: open_block("E-EFF-103 told - " + title("E-EFF-3") + "\n")}, "E-EFF-3 and E-EFF-103 have one title"),
        ("a number given to another condition", {doc: retitled("E-EFF-3", "a file inside a body")}, "a number keeps its meaning"),
        ("two codes whose meanings change places", {doc: retitled("E-EFF-3", title("E-EFF-5"), retitled("E-EFF-5", title("E-EFF-3")))}, "that is the title of E-EFF-5"),
        ("a number given to another condition, in the list too", {doc: retitled("E-EFF-3", "a file inside a body"), frozen: in_list(title("E-EFF-3"), "a file inside a body")}, "is closed and has changed"),
        ("a warning that becomes a refusal", {doc: text.replace("| `W-vec` |", "| `E-MODE-199` |"), frozen: open_block("E-MODE-199 told - " + title("W-vec") + "\n")}, "W-vec and E-MODE-199 have one title"),
        ("a failure with another status", {doc: row_edit("F-bounds", 2, "70")}, "F-bounds ends with the status 70"),
        ("a new code without a line", {doc: text.replace("| `E-EFF-9` |", "| `E-EFF-101` | **a new refusal** | effects | — |\n| `E-EFF-9` |")}, "E-EFF-101 has a row in"),
        ("a new number below 100 of ours", {frozen: open_block("E-EFF-10 told - a new refusal\n")}, "E-EFF-10 is a new number below 100"),
        ("a retired code told again", {frozen: open_block("change E-PURE-4 told\n")}, "E-PURE-4 goes from retired to told"),
        ("a retired code told again in the catalogue", {doc: row_edit("E-PURE-4", 2, "effects")}, "E-PURE-4 is told in"),
        ("a change of a code the list has not", {frozen: open_block("change E-EFF-999 retired\n")}, "a change of E-EFF-999"),
        ("a code that has two lines", {frozen: open_block("E-EFF-3 told - another refusal\n")}, "E-EFF-3 has two lines"),
        ("a line that is none", {frozen: open_block("E-EFF-3 is gone\n")}, "a line that is none of a code"),
        ("a line outside the blocks", {frozen: froz + "E-EFF-104 told - a new refusal\n"}, "stands in no block"),
        ("a block without an end", {frozen: froz.rstrip("\n")[:-len("end")]}, "has no end"),
        ("a row without its title", {doc: text.replace("| **%s**" % title("E-EFF-3"), "| " + title("E-EFF-3"))}, "the row of E-EFF-3 in"),
        ("a told code that no test shows", {doc: row_edit(last, 3, "—")}, "names no test that shows it"),
        ("a new block behind one that is open", {frozen: froz + "block 1.0.0-beta.2\nend\n"}, "is followed by another and is not closed"),
        ("a closed block taken out", {frozen: froz.replace("block before the ranges were parted", "block of another name")}, "is not in " + frozen),
        ("a release with its block open", {"src/sysio/sysio.a68": versioned("1.0.0-beta.1")}, "a release, and the block"),
        ("no list at all", {frozen: None}, frozen + " is not there"),
        ("an unknown code in a line of a wrapper", {"tools/pa68nc.in": tree.read("tools/pa68nc.in") + 'echo "pa68nc: error E-MOD-90: lost" >&2\n'}, "E-MOD-90 is told by a line of tools/pa68nc.in"),
        ("a retired code in a line of a driver", {"src/driver/driver.a68": tree.read("src/driver/driver.a68") + '# write_stderr ("error E-PURE-4: two operators") #\n'}, "a line of src/driver/driver.a68 tells it"),
        ("the promise changed", {frozen: in_list("# its class and its number:", "# its number:")}, "the head of " + frozen),
        ("the promise taken out", {frozen: froz[froz.index("\nblock ") + 1:]}, "the head of " + frozen),
        ("a comment behind the head", {frozen: open_block("# the codes below may change\n")}, "a comment behind the head"),
        ("a release whose block has another number", {"src/sysio/sysio.a68": versioned("1.0.0-beta.2"), frozen: froz + "block 1.0.0-beta.3\nend\n"}, "of a later one"),
        ("an open block of a version that is out", {"src/sysio/sysio.a68": versioned("9.0.0-dev")}, "a new code goes into a block of its own version"),
        ("a block named by no version", {frozen: froz + "block the next one\nend\n"}, "has the name of no version"),
        ("a block of an earlier version behind a later one", {frozen: froz + "block 0.0.1\nend\n"}, "does not come behind the one of an earlier version"),
        ("a version that is none", {"src/sysio/sysio.a68": versioned("next-dev")}, "is none this tool reads"),
        ("a source of no pass that writes a code", {"src/driver/pa68c.a68": tree.read("src/driver/pa68c.a68") + '\n# "E-SYN-10" #\n'}, "src/driver/pa68c.a68 writes E-SYN-10"),
    ]
    # what is allowed: the edits, and a word the report must not hold
    allowed = [
        ("a reserved code that becomes a guard", {frozen: open_block("change E-MOD-5 guard\n")}, "which no code does"),
        ("a told code that becomes a guard", {frozen: open_block("change E-EFF-5 guard\n")}, "which no code does"),
        ("a guard that a program reaches", {frozen: open_block("change E-IR-2 told\n")}, "which no code does"),
        ("a refusal that is lifted", {frozen: open_block("change E-EFF-5 retired\n")}, "which no code does"),
        ("a release before the first version that has a block", {"src/sysio/sysio.a68": versioned("0.6.0")}, "a release, and"),
        ("a block of a later version", {frozen: froz + "block 9.0.0-beta.1\nend\n"}, "earlier version"),
        ("a release behind its beta version", {frozen: froz + "block 9.0.0-beta.2\nend\nblock 9.0.0\nend\n"}, "earlier version"),
    ]
    failed = 0
    for what, edits, word in allowed:
        bad, _ = check(tree.derived(**edits), doc, options, frozen)
        for b in bad:
            if word in b: failed += 1; print("CODES SELF-TEST FAIL %s: refused: %s" % (what, b[:160]))
    for what, edits, word in cases:
        if all(tree.exists(p) and new == tree.read(p) for p, new in edits.items()): failed += 1; print("CODES SELF-TEST FAIL %s: the edit changes nothing" % what); continue
        bad, _ = check(tree.derived(**edits), doc, options, frozen)
        if not any(word in b for b in bad):
            failed += 1; print("CODES SELF-TEST FAIL %s: not told (%d other lines%s)" % (what, len(bad), ": " + bad[0][:160] if bad else ""))
    print("codes self-test: %d cases and %d that are allowed, %d wrong" % (len(cases), len(allowed), failed))
    return failed

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--doc", required=True); ap.add_argument("--options"); ap.add_argument("--frozen")
    ap.add_argument("--self-test", action="store_true"); ap.add_argument("--digests", action="store_true"); a = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(a.doc)))
    doc = os.path.relpath(os.path.abspath(a.doc), root); options = os.path.relpath(os.path.abspath(a.options), root) if a.options else None
    frozen = os.path.relpath(os.path.abspath(a.frozen), root) if a.frozen else None
    tree = Tree(root)
    if a.digests:
        for name, lines in frozen_blocks(tree.read(frozen or "tests/codes.frozen"))[0]: print('    "%s": "%s",' % (name, digest_of(lines)))
        print('HEAD = "%s"' % digest_of(head_of(tree.read(frozen or "tests/codes.frozen"))))
        return 0
    untold = self_test(tree, doc, options or "doc/options.md", frozen or "tests/codes.frozen") if a.self_test else 0   # (the texts as they stand are checked whatever it says)
    bad, f = check(tree, doc, options, frozen)
    for b in bad: print("CODES FAIL " + b)
    print("codes: %d rows (%d issued, %d never issued, %d retired), %d codes written by the sources, %d shown by the tests they name, "
          "%d goldens, %d documents, %d passes, %d held by the frozen list: %d failures" % (f["rows"], f["issued"], f["never"], f["retired"], f["written"], f["shown"],
                                                               f["goldens"], f["docs"], f["passes"], f["held"], len(bad)))
    print("codes issued that no test shows (%d): %s" % (len(f["unshown"]), " ".join(f["unshown"])))
    print("codes no program reaches, guards (%d): %s" % (len(f["unreachable"]), " ".join(f["unreachable"])))
    return 1 if bad or untold else 0

if __name__ == "__main__": sys.exit(main())   # (library-check.py takes the reading of a frozen list from here)
