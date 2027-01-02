#!/usr/bin/env python3
"""testlists-check.py [--doc doc/testlists.md] [--spec spec/foundation_specification.md] [--self-test]

(X238) The record of the Foundation's test lists (doc/testlists.md: Foundation 1.3.1 section 10.3's lists for its
Amendments 2 to 9, Amendment 1's rule of section 4.3, section 10.4's category 4) against the tree, one row an item of a
list:

  | Id | Item | Tests | Run by | §10.7 |

The record is the document given and those in the directory of its name (doc/testlists/*.md), read as one.

  1. every row quotes the list's own words ("..." in its Item cell), and the quotation occurs in the Foundation's text
     (blanks folded, backquotes taken off both): a row goes stale loudly when the owner revises a list;
  2. every row names at least one test (backquoted paths under tests/, or globs that match at least one file), and
     every path is a file of the tree;
  3. every target the row names (backquoted in Run by) is a target of the whole check (CHECKS_ONE or CHECKS_TWO of the
     Makefile, by its definition there) that runs tests (check-style and check-codes read texts and run none), it runs
     at least one path of the row, and every path of the row is run by at least one target the row names; a target runs
     a test where one of its recipe lines names an engine that runs programs (pa68run, pa68i, pa68crun, pa68nrun,
     pa68jrun) and the test (itself, by a glob, by a directory), or runs the test itself (a check tool that is its
     programs' peer, as mended-check.py): a line that hands a test to the compiler or a dump only does not run it;
  4. every configuration of Foundation 10.7 the row claims holds on a command line of a target the row names that runs
     a path of the row: ref (the reference interpreter, pa68run), aot (pa68crun or pa68nrun), jit (pa68jrun or pa68i),
     opt (--opt), workers (PA68_WORKERS or --workers above 1); a dash claims none;
  5. the ids are distinct, and a second kind of table (| Id | Item | Why no test |) lists items no test holds, each
     with its quotation (rule 1) and a reason;
  6. every part of the lists (the paragraphs of 10.3 that begin "The tests for", cut at their semicolons, colons, commas
     and full stops; the opening up to "shall include" and a part a colon closes excepted) is quoted by some row of
     either table: a dropped row whose words were the only quotation of a part, and an item the owner adds, are told;
  7. (X257) the same for the lists of the callbacks' tests in Companion F (spec/foreign_interface.md section 10.2): a row
     may quote an item of theirs instead of the Foundation, and every part of every item is quoted by some row.

"Runs" is read from the Makefile as make would expand it: the target's own recipe lines, with every variable defined
there expanded; a path is run by a line where the line names it, names a glob that matches it (a star does not cross a
slash) or names a directory that holds it; the engines of a line are those it names (a `for e in ...` loop's too).

With --self-test the checker is first run on copies of the texts with one defect each (a test path removed from the
tree, a test taken out of its target's recipe, a row without a test, a target outside the halves, a target that runs
none of the row's tests, one that reads tests and runs none, a configuration no line has and one that a line at one
worker would give, a test below the directory of a glob, a quotation the Foundation lacks and none at all, a doubled
id, a row of the second table without a reason or with a quotation the Foundation lacks, rows run by targets that only
compile or dump their tests (the listing, the levels of the native text, the devices' texts: the review's F2), a row
dropped whose words were the only quotation of a part of a list, an item added to a list, both for Companion F's lists too,
and that companion without its section 10.2), each of which must be told and named; then on the texts as they stand.

What it does not hold (the record says so): how many rows an item needs where a list says "for each event" or "at every
size" (rows that repeat one quotation divide it by event or size; one of them dropped is not told), and whether a test
does what its row says (a test of another event in the row's place is not told): that is the record's reading."""
import argparse, fnmatch, os, re, sys

NOT_RUNNERS = {"check-style", "check-codes"}
CONFIGS = ("ref", "aot", "jit", "opt", "workers")
COMPANION = "spec/foreign_interface.md"   # its section 10.2 lists the tests of the callbacks

class Tree:
    """the texts of the tree, with the edits of a self-test laid over them (a path to a text, or to None: gone)"""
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
    def isdir(self, rel):
        return os.path.isdir(os.path.join(self.root, rel.rstrip("/")))
    def glob(self, pattern):
        """the files of the tree a glob names (a star does not cross a slash), with the edits laid over"""
        d = os.path.dirname(pattern)
        try: names = os.listdir(os.path.join(self.root, d))
        except FileNotFoundError: names = []
        got = {os.path.join(d, n) for n in names if os.path.isfile(os.path.join(self.root, d, n))}
        for rel, t in self.over.items():
            if os.path.dirname(rel) == d: (got.add if t is not None else got.discard)(rel)
        return sorted(r for r in got if fnmatch.fnmatchcase(os.path.basename(r), os.path.basename(pattern)))
    def derived(self, **edits):
        t = Tree(self.root, self.over); t.cache = self.cache; t.over.update(edits); return t

# ---------------------------------------------------------------- the Makefile
def logical_lines(text):
    """the Makefile's lines with their continuations joined (a continued recipe line goes on behind its own prefix)"""
    out = []; cur = None
    for raw in text.splitlines():
        if cur is not None: cur += " " + (raw[1:] if raw.startswith(">") else raw).strip()
        else: cur = raw
        if cur.endswith("\\"): cur = cur[:-1]; continue
        out.append(cur); cur = None
    if cur is not None: out.append(cur)
    return out

def read_make(text):
    """the variables (NAME := / = / += / ?= value) and the targets (prerequisites, recipe lines) of a Makefile whose
    recipe prefix is '>'"""
    variables = {}; targets = {}; cur = None
    for line in logical_lines(text):
        if line.startswith(">"):
            if cur is not None: targets[cur]["recipe"].append(line[1:].strip())
            continue
        if not line.strip() or line.lstrip().startswith("#"): continue
        m = re.match(r"^\s*(?:override\s+|export\s+)?([A-Za-z0-9_]+)\s*(:=|\+=|\?=|::=|=)\s*(.*)$", line)
        if m:
            name, op, value = m.groups()
            if op == "+=": variables[name] = (variables.get(name, "") + " " + value).strip()
            elif op == "?=": variables.setdefault(name, value)
            else: variables[name] = value
            cur = None; continue
        m = re.match(r"^([^\s:#=][^:=]*?):(?![=:])\s*(.*)$", line)
        if m:
            names = m.group(1).split()
            for n in names:
                targets.setdefault(n, {"prereq": [], "recipe": []})["prereq"] += m.group(2).split()
            cur = names[0] if len(names) == 1 else None; continue
        cur = None
    return variables, targets

def expand(s, variables, busy=()):
    """$(NAME) by its definition (a name inside its own expansion stands for nothing), $(wildcard X) as X, $(shell ...)
    as nothing, another function as its arguments; $$ stays a dollar of the shell"""
    out = []; i = 0
    while i < len(s):
        if s.startswith("$$", i): out.append("$$"); i += 2; continue
        if s.startswith("$(", i):
            depth = 0; j = i + 1
            while j < len(s):
                if s[j] == "(": depth += 1
                elif s[j] == ")":
                    depth -= 1
                    if depth == 0: break
                j += 1
            inner = s[i + 2:j]; i = j + 1
            if inner.startswith("wildcard "): out.append(expand(inner[9:], variables, busy)); continue
            if inner.startswith("shell "): continue
            if " " in inner or "," in inner:
                out.append(expand(inner.split(" ", 1)[1].replace(",", " ") if " " in inner else "", variables, busy)); continue
            if inner in busy: continue
            out.append(expand(variables.get(inner, ""), variables, busy + (inner,))); continue
        out.append(s[i]); i += 1
    return "".join(out)

ENGINE = re.compile(r"\b(pa68run|pa68i|pa68crun|pa68nrun|pa68jrun)\b")   # (the engines that run a program: not pa68c, pa68ir
                                                                       # nor the wrappers that only compile, pa68nc, pa68cc)
EXECUTED = re.compile(r"(?:^|[;&|(]|\bdo\b|\bthen\b)\s*(?:[A-Z_][A-Z0-9_]*=\S*\s+)*(?:env\s+(?:[A-Z_][A-Z0-9_]*=\S*\s+)*)?"
                      r"(?:timeout\s+\S+\s+)?(?:python3\s+(?:-\w+\s+)*|bash\s+|sh\s+)?(tests/[^\s;&|)]+)")

class Line:
    """a command line of a target: the paths it names, its engines, its configurations"""
    def __init__(self, target, text):
        self.target = target; self.text = text
        loops = {v: vals.split() for v, vals in re.findall(r"\bfor (\w+) in ([^;]*);", text)}
        loops = {v: [x.strip("\"'") for x in vals] for v, vals in loops.items()}
        self.tokens = [t.strip("\"'();|&") for t in re.split(r"[\s=]+", text)]
        self.paths = [t for t in self.tokens if t.startswith("tests/")]
        engines = set(ENGINE.findall(text))   # (the values of a `for e in ...` loop stand in the line's text)
        self.engines = engines
        self.executed = set(EXECUTED.findall(text))   # the programs under tests/ the line runs itself (a check tool)
        conf = set()
        if "pa68run" in engines: conf.add("ref")
        if engines & {"pa68crun", "pa68nrun"}: conf.add("aot")
        if engines & {"pa68jrun", "pa68i"}: conf.add("jit")
        if re.search(r"(?<![\w-])--opt\b", text): conf.add("opt")
        counts = []
        for m in re.finditer(r"PA68_WORKERS=(\S+)|--workers[ =](\S+)", text):
            v = (m.group(1) or m.group(2)).strip("\"';")
            if re.fullmatch(r"\d+", v): counts.append(int(v))
            else:
                n = re.match(r"\$\$?\{?(\w+)", v)
                if n: counts += [int(x) for x in loops.get(n.group(1), []) if x.isdigit()]
        if any(c > 1 for c in counts): conf.add("workers")
        self.conf = conf

def glob_match(pattern, path):
    """a shell glob against a path, component by component (a star does not cross a slash)"""
    p = pattern.rstrip("/").split("/"); q = path.split("/")
    return len(p) == len(q) and all(fnmatch.fnmatchcase(b, a) for a, b in zip(p, q))

class Runs:
    """which command lines of which targets run which paths"""
    def __init__(self, tree):
        self.tree = tree
        self.variables, self.targets = read_make(tree.read("Makefile"))
        self.halves = expand(self.variables.get("CHECKS_ONE", ""), self.variables).split() + \
                      expand(self.variables.get("CHECKS_TWO", ""), self.variables).split()
        self.lines = {}
    def lines_of(self, target):
        """the target's own recipe lines, expanded (a row names the target whose recipe runs its tests)"""
        if target not in self.lines:
            self.lines[target] = [Line(target, expand(r, self.variables)) for r in self.targets.get(target, {"recipe": []})["recipe"]]
        return self.lines[target]
    def covers(self, token, path):
        if any(c in token for c in "*?["): return glob_match(token, path)
        if token == path: return True
        if self.tree.isdir(token) and path.startswith(token.rstrip("/") + "/"): return True
        return False
    def line_runs(self, line, path):
        """the line runs the test on an engine: it names an engine that runs programs and the test (itself, by a glob, by
        a directory), or the test is the program the line runs (a check tool that is its programs' peer); a line that
        hands the test to a compiler or a dump only (pa68c, pa68ir: the listing, the levels, the homes, the devices'
        texts) runs nothing of it (the review of X238, F2)"""
        if path in line.executed: return True
        return bool(line.engines) and any(self.covers(tok, path) for tok in line.paths)

# ---------------------------------------------------------------- the record
def tables(text):
    out = []; rows = None
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
            if rows is None: rows = [cells]
            elif not all(re.fullmatch(r":?-+:?", c) for c in cells): rows.append(cells)
        elif rows is not None: out.append(rows); rows = None
    return out

def fold(s):
    return re.sub(r"\s+", " ", s.replace("`", "").replace("\u2019", "'").replace("\u2018", "'")).strip()

def companion_items(tree):
    """the items of the lists of Companion F's section 10.2, folded; none where the section is not there"""
    t = tree.read(COMPANION); a, b = t.find("### 10.2 "), t.find("\n## 11. ")
    return [fold(x).rstrip(";.") for x in re.findall(r"(?m)^- (.*(?:\n  .*)*)", t[a:b])] if 0 <= a < b else []

def unquoted(f, quotes, opened):
    """the parts of a list's text, cut at its semicolons, colons, commas and full stops, that no quotation touches (before
    `shall include` where the text opens with that, and what a colon closes in such a text, excepted)"""
    spans = [(i, i + len(q)) for q in quotes for i in [m.start() for m in re.finditer(re.escape(q), f)]]
    start = 0; parts = []; out = []; whole = opened
    for m in re.finditer(r"; |: |, |\. ", f): parts.append((start, m.start(), m.group(0))); start = m.end()
    parts.append((start, len(f) - (1 if f.endswith(".") else 0), "."))
    for s_, e_, sep in parts:
        if not opened: opened = "shall include" in f[s_:e_]; continue
        if (sep == ": " and not whole) or not f[s_:e_].strip(" ."): continue
        if not any(x < e_ and y > s_ for x, y in spans): out.append(f[s_:e_])
    return out

def parts_of(tree, doc):
    """the record's further documents: those of the directory with its name"""
    return tree.glob(os.path.splitext(doc)[0] + "/*.md")

def check(tree, doc, spec):
    bad = []; facts = {"rows": 0, "paths": 0, "untestable": 0}
    text = "\n\n".join(tree.read(x) for x in [doc] + parts_of(tree, doc)); spec_text = fold(tree.read(spec)); items = companion_items(tree)
    runs = Runs(tree)
    seen_ids = set()
    quotes = []
    def quote_of(rid, cell):
        m = re.search(r'"([^"]+)"', cell)
        if not m: bad.append("the row %s quotes none of the list's words" % rid); return
        quotes.append(fold(m.group(1)))
        if fold(m.group(1)) not in spec_text and not any(fold(m.group(1)) in x for x in items):
            bad.append("the row %s quotes words that %s does not have, nor section 10.2 of %s: \"%s\"" % (rid, spec, COMPANION, m.group(1)))
    for t in tables(text):
        head = t[0]
        if head[:4] == ["Id", "Item", "Tests", "Run by"] and len(head) == 5 and head[4] in ("§10.7", "10.7"):
            for r in t[1:]:
                if len(r) != 5: bad.append("a row of %d cells where 5 belong: %s" % (len(r), " | ".join(r))); continue
                rid, item, tests, by, conf = r
                facts["rows"] += 1
                if rid in seen_ids: bad.append("the id %s stands twice" % rid)
                seen_ids.add(rid)
                quote_of(rid, item)
                named_paths = re.findall(r"`(tests/[^`]+)`", tests)
                if not named_paths: bad.append("the row %s names no test" % rid); continue
                paths = []
                for p in named_paths:
                    if any(c in p for c in "*?["):
                        got = tree.glob(p)
                        if not got: bad.append("the row %s names %s, which matches no file of the tree" % (rid, p))
                        paths += got
                    else:
                        if not tree.exists(p): bad.append("the row %s names %s, which is not in the tree" % (rid, p))
                        paths.append(p)
                facts["paths"] += len(paths)
                named = re.findall(r"`([a-z0-9-]+)`", by)
                if not named: bad.append("the row %s names no target that runs its tests" % rid); continue
                lines = []
                for tg in named:
                    if tg not in runs.halves:
                        bad.append("the row %s names %s, which is no target of CHECKS_ONE or CHECKS_TWO" % (rid, tg)); continue
                    if tg in NOT_RUNNERS:
                        bad.append("the row %s names %s, which reads its tests and runs none" % (rid, tg)); continue
                    mine = [l for l in runs.lines_of(tg) if any(runs.line_runs(l, p) for p in paths)]
                    if not mine: bad.append("the row %s names %s, which runs none of its tests" % (rid, tg))
                    lines += mine
                for p in paths:
                    if tree.exists(p) and not any(runs.line_runs(l, p) for l in lines):
                        bad.append("the row %s: %s is run by none of the targets it names (%s)" % (rid, p, ", ".join(named)))
                claimed = [c for c in re.findall(r"[a-z]+", conf)]
                for c in claimed:
                    if c not in CONFIGS: bad.append("the row %s claims %s, which is no configuration (%s)" % (rid, c, ", ".join(CONFIGS))); continue
                    if not any(c in l.conf for l in lines):
                        bad.append("the row %s claims %s, which no line of %s that runs its tests has" % (rid, c, ", ".join(named)))
        elif head[:3] == ["Id", "Item", "Why no test"]:
            for r in t[1:]:
                rid = r[0]; facts["untestable"] += 1
                if rid in seen_ids: bad.append("the id %s stands twice" % rid)
                seen_ids.add(rid)
                quote_of(rid, r[1])
                if len(r) < 3 or len(r[2]) < 20: bad.append("the row %s says no test can hold its item and gives no reason" % rid)
    if facts["rows"] == 0: bad.append("%s has no table | Id | Item | Tests | Run by | §10.7 |: this tool reads it the wrong way" % doc)
    # every part of the lists (10.3's paragraphs "The tests for ..."), cut at its semicolons, colons, commas and full
    # stops, is quoted by some row, its own or with its neighbours (the paragraph's opening up to "shall include" and
    # a part that a colon closes, which says over what the items range, excepted): a row dropped whose words were the
    # only quotation of a part, and an item the owner adds, are told
    raw = tree.read(spec)
    a, b = raw.find("### 10.3 "), raw.find("#### 10.3.1")
    if a < 0 or b < a: bad.append("%s has no section 10.3 with 10.3.1 behind it: this tool reads it the wrong way" % spec)
    else:
        paras = [fold(x) for x in raw[a:b].split("\n\n") if x.startswith("The tests for")]
        if not paras: bad.append("%s's section 10.3 has no paragraph \"The tests for ...\": this tool reads it the wrong way" % spec)
        for f in paras:
            for x in unquoted(f, quotes, False): bad.append("a list of 10.3 has words that no row quotes: \"%s\" (in \"%s ...\")" % (x, f[:60]))
    # (X257) the lists of Companion F's section 10.2, item by item
    if not items: bad.append("%s has no section 10.2 with lists: this tool reads it the wrong way" % COMPANION)
    for f in items:
        for x in unquoted(f, quotes, True): bad.append("a list of 10.2 of %s has words that no row quotes: \"%s\" (in \"%s ...\")" % (COMPANION, x, f[:60]))
    return bad, facts

def self_test(tree, doc, spec):
    text = tree.read(doc); make = tree.read("Makefile")
    rows = [l for l in text.splitlines() if re.match(r"\| [A-Z]\d+ \| ", l) and len(re.split(r"(?<!\\)\|", l)) == 7]
    assert rows, "no rows to plant defects in"
    def row_with(pred):
        for l in rows:
            if pred(l): return l
        raise AssertionError("no row for a planted defect")
    cases = []
    # a test path removed from the tree
    r = rows[0]; p = re.findall(r"`(tests/[^`]+)`", r.split("|")[3])[0]
    cases.append(("a test removed", tree.derived(**{p: None}), "%s, which is not in the tree" % p))
    # a test taken out of its target: a path that the Makefile names once as a word, deleted there, where no other line
    # of the row's targets runs it (the first such of the rows); the record's row must say that no target it names runs it
    taken = None
    for r in rows:
        for q in re.findall(r"`(tests/[^`]+)`", r.split("|")[3]):
            if any(c in q for c in "*?["): continue
            hits = [m.start() for m in re.finditer(r"(?<=[ \t])%s(?=[ \n\\])" % re.escape(q), make)]
            if len(hits) != 1: continue
            m2 = make[:hits[0]] + make[hits[0] + len(q):]
            got, _ = check(tree.derived(Makefile=m2), doc, spec)
            if any("%s is run by none of the targets" % q in g for g in got):
                taken = (q, m2); break
        if taken: break
    assert taken, "no row has a test that one line of the Makefile alone runs"
    cases.append(("a test taken out of its target", tree.derived(Makefile=taken[1]), "%s is run by none of the targets" % taken[0]))
    r = rows[0]
    # a row without a test
    cells = r.split("|")
    cases.append(("a row without a test", tree.derived(**{doc: text.replace(r, "|".join(cells[:3] + [" missing "] + cells[4:]), 1)}),
                  "names no test"))
    # a target outside the halves
    cases.append(("a target outside the halves", tree.derived(**{doc: text.replace(r, "|".join(cells[:4] + [" `check-workers` "] + cells[5:]), 1)}),
                  "check-workers, which is no target of CHECKS_ONE or CHECKS_TWO"))
    # a target of the halves that runs none of the row's tests
    cases.append(("a target that runs none", tree.derived(**{doc: text.replace(r, "|".join(cells[:4] + [cells[4].rstrip() + ", `check-lex` "] + cells[5:]), 1)}),
                  "names check-lex, which runs none of its tests"))
    # a target that reads its tests and runs none (the style check names every test of tests/run)
    cases.append(("a target that runs nothing", tree.derived(**{doc: text.replace(r, "|".join(cells[:4] + [cells[4].rstrip() + ", `check-style` "] + cells[5:]), 1)}),
                  "names check-style, which reads its tests and runs none"))
    # a configuration that no line has: a row whose lines have no workers, made to claim them
    def no_workers(l):
        rid = l.split("|")[1].strip()
        return "workers" not in l.split("|")[5]
    r2 = row_with(no_workers); c2 = r2.split("|")
    cases.append(("a false configuration", tree.derived(**{doc: text.replace(r2, "|".join(c2[:5] + [" workers "] + c2[6:]), 1)}),
                  "claims workers, which no line"))
    # a quotation the Foundation lacks
    r3 = rows[-1]; c3 = r3.split("|"); qm = re.search(r'"([^"]+)"', c3[2])
    cases.append(("a quotation the spec lacks", tree.derived(**{doc: text.replace(r3, r3.replace(qm.group(0), '"' + qm.group(1) + ' never said"', 1), 1)}),
                  "quotes words that"))
    # a row without a quotation
    cases.append(("a row without a quotation", tree.derived(**{doc: text.replace(r3, r3.replace(qm.group(0), qm.group(1), 1), 1)}),
                  "quotes none of the list's words"))
    # one worker taken for many: every line of check-testlists at four workers made one
    cases.append(("one worker for many", tree.derived(Makefile=make.replace("PA68_WORKERS=4 ", "PA68_WORKERS=1 ")), "claims workers, which no line"))
    # a star does not cross a slash: a test in a directory below tests/run, which check-run's glob does not reach
    sub = "tests/run/below/x238_self_test.a68"
    cases.append(("a star across a slash", tree.derived(**{sub: "BEGIN SKIP END\n", doc: text.replace(r, "|".join(cells[:3] + [" `%s` " % sub] + cells[4:]), 1)}),
                  "%s is run by none of the targets" % sub))
    # the second table: a quotation the Foundation lacks, a reason missing
    us = [l for l in text.splitlines() if re.match(r"\| U\d+ \| ", l)]
    assert us, "no row of the second table to plant defects in"
    u = us[0]; uc = u.split("|"); uq = re.search(r'"([^"]+)"', uc[2])
    cases.append(("a quotation the spec lacks, second table", tree.derived(**{doc: text.replace(u, u.replace(uq.group(0), '"' + uq.group(1) + ' never said"', 1), 1)}),
                  "the row %s quotes words that" % uc[1].strip()))
    cases.append(("no reason", tree.derived(**{doc: text.replace(u, "|".join(uc[:3] + [" none "] + uc[4:]), 1)}),
                  "the row %s says no test can hold its item and gives no reason" % uc[1].strip()))
    # (the review of X238, F2) targets that hand a row's tests to a compiler or a dump only: the listing (check-ir), the
    # levels and the homes of the native text (check-maps), the devices' texts of the IR (check-vec)
    def rowid(rid): return next(l for l in rows if l.startswith("| %s | " % rid))
    for rid, tg, tests in (("P1", "check-ir", None), ("I1", "check-maps", None), ("I15", "check-vec", " `tests/run/mixed_forms.a68` ")):
        rr = rowid(rid); cc = rr.split("|")
        cc = cc[:3] + [tests if tests else cc[3]] + [" `%s` " % tg] + [" - "] + cc[6:]
        cases.append(("%s run by %s alone, which runs none of its tests" % (rid, tg), tree.derived(**{doc: text.replace(rr, "|".join(cc), 1)}),
                      "names %s, which runs none of its tests" % tg))
    # a row dropped whose words are the only quotation of a part of a list (a book another agent extends)
    rb = [l for l in rows if "another agent extends" in l]
    assert rb, "no row quotes the book that another agent extends"
    cases.append(("a row dropped", tree.derived(**{doc: text.replace(rb[0] + "\n", "", 1)}), "words that no row quotes: \"They shall also include a book"))
    # an item the owner adds to a list
    sp = tree.read(spec); old = "and each event that the Report does not test again."
    assert sp.count(old) == 1, "the transput list's last item is not where the self-test looks"
    cases.append(("an item added to a list", tree.derived(**{spec: sp.replace(old, "each event that the Report does not test again, and a routine that hums.", 1)}),
                  "words that no row quotes: \"and a routine that hums\""))
    # (X257) the lists of Companion F: a row dropped, an item added, the section gone, words that only another section has
    def stands(words):   # the document of the record that has the one row with these words, its text and the row
        at = [(x, tree.read(x), l) for x in [doc] + parts_of(tree, doc) for l in tree.read(x).splitlines() if re.match(r"\| [A-Z]\d+ \| ", l) and words in l]
        assert len(at) == 1, "%s is not where the self-test looks" % words
        return at[0]
    comp = tree.read(COMPANION); cx, ct, rc = stands('"two names of one storage'); item = "- two names of one storage, which are one name;\n"
    assert comp.count(item) == 1, "the two names of one storage are not where the self-test looks"
    cases.append(("a row of the companion's lists dropped", tree.derived(**{cx: ct.replace(rc + "\n", "", 1)}), "words that no row quotes: \"two names of one storage\""))
    cases.append(("an item added to a list of the companion", tree.derived(**{COMPANION: comp.replace(item, item + "- a routine that\n  hums;\n", 1)}),
                  "words that no row quotes: \"a routine that hums\""))
    cases.append(("the companion without its lists", tree.derived(**{COMPANION: comp.replace("### 10.2 ", "### 10.9 ", 1)}), "has no section 10.2 with lists"))
    cases.append(("a quotation from another section of the companion", tree.derived(**{cx: ct.replace(rc, re.sub(r'"[^"]*"', '"Foreign code is outside the language"', rc, count=1), 1)}),
                  "quotes words that"))
    # the record's further documents are read with it: a row dropped there, and an id that stands in both
    parts = parts_of(tree, doc)
    assert parts, "the record has no further document"
    px, pt, pd = stands("rejected as `DPAR (u1)` is"); pr = [l for l in pt.splitlines() if re.match(r"\| [A-Z]\d+ \| ", l)]
    assert px in parts, "the DPAR of one unit is not where the self-test looks"
    cases.append(("a row dropped from a further document", tree.derived(**{px: pt.replace(pd + "\n", "", 1)}), "words that no row quotes: \"rejected as DPAR (u1) is\""))
    cases.append(("an id in two documents", tree.derived(**{px: pt.replace(pr[0], re.sub(r"^\| \w+ \|", "| " + rows[0].split("|")[1].strip() + " |", pr[0]), 1)}),
                  "the id %s stands twice" % rows[0].split("|")[1].strip()))
    # an id twice
    rid0 = rows[0].split("|")[1].strip(); rid1 = rows[1].split("|")[1].strip()
    cases.append(("an id twice", tree.derived(**{doc: text.replace(rows[1], rows[1].replace("| " + rid1 + " |", "| " + rid0 + " |", 1), 1)}),
                  "the id %s stands twice" % rid0))
    failed = 0
    for name, t, want in cases:
        got, _ = check(t, doc, spec)
        if not any(want in g for g in got):
            print("SELF-TEST FAILED: %s was not told (wanted a line with %r); it said:\n  %s" % (name, want, "\n  ".join(got) or "nothing"))
            failed += 1
        else:
            print("self-test: %s told" % name)
    return failed

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default="doc/testlists.md"); ap.add_argument("--spec", default="spec/foundation_specification.md")
    ap.add_argument("--tree", default="."); ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    tree = Tree(a.tree)
    if a.self_test and self_test(tree, a.doc, a.spec): sys.exit(1)
    bad, facts = check(tree, a.doc, a.spec)
    for b in bad: print("TESTLISTS: " + b)
    print("testlists: %d rows, %d test paths, %d items no test can hold, %d problems" % (facts["rows"], facts["paths"], facts["untestable"], len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
