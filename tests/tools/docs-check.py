#!/usr/bin/env python3
"""docs-check.py --allow FILE [--repo DIR] [--self-test] [--stock] [--print-held]

The documents of doc/ and of spec/ against the tree and against the rules they are written by.

REFERENCES, from every text of the repository (the documents, spec/, the README, the roadmap, the contributors' guide, the
skill, the sources, the tests, the tools, the Makefile; not the change log, which is history):

  document   a document that is named (doc/transput.md, spec/modules.md) is there;
  title      a section that is named by its title behind the document (doc/native/emitter.md, "Targets") is a heading of
             that document: a section that stands in a chapter is named with the chapter, not with its overview.  A
             heading may go on behind the title in parentheses, behind a colon or a comma.  A paragraph that begins with
             **Title.** counts.  A title that a document marked `todo` does not have is counted as waiting: whoever writes
             that document anew settles it;
  number     a section of spec/ that is named by its number is there: behind the file's name, and in the documents of doc/ and spec/ also behind
             "Foundation", "manifest", "companion M" or, with the mark, "M §"; "§2.1" alone in a document of spec/ is a section of that document
             (of the Foundation in spec/observability.md, which says so), "O-2.4" one of that companion.  What goes on behind a comma, "and" or
             "to" is of the same document;
  link       a link of a Markdown text leads to a file, and its anchor to a heading.

  spec/foundation_specification.md is maintained by the owner alone: a reference there that leads nowhere is printed as
  "for the owner" and fails nothing.

RULES of a document, held for every one that the allow-list does not mark `todo`:

  slice, decision, date, version, review, plan
             no name of a slice (letters and a number), no number of a decision, no date, no version of PA/68, no finding
             of a review, no path into the planning directory: the commits and the change log have them;
  measured   no time, ratio, percentage, amount of memory or count of a run, no threshold ("from 1024 elements", "at five
             workers"), and no table row of figures.  Measurements stand apart, a platform each.  A figure that is part of a
             meaning a program or a command line can tell (the width of a mode, a documented limit, a default that a switch
             or a variable sets) has a line in the allow-list with that reason;
  history    no word of how it was before;
  paragraph  a paragraph, a list item or a cell of a table has at most 40 words, and a paragraph at most three sentences: one
             thought each;
  stretch    between two headings stand at most 120 words, examples and tables not counted: a reader finds a fact from the
             headings alone (the chapter the bound was taken from has 88 at the most);
  length     a document has at most 600 lines;
  path       a path of the repository in backquotes is there (a `*` and a {brace, list} are expanded; NAME, FILE and DIR
             stand for anything);
  inner      a section named "above" or "below", or as `section "Title"`, is a heading of the document; and every row of a section that says
             "(below)" has a heading of its own behind it, before the next section, with a word of the row (a title that is changed is told
             where the others cannot serve every row);
  tests      a document for users names tests and check targets in its last section alone, "How this is checked": a rule is
             said in words;
  index      a document is linked from doc/README.md, and one in a directory doc/X/ from doc/X.md too;
  quote      the mark of a quotation (>) stands at the beginning of each of its lines and nowhere inside one;
  contents   (spec/ alone) every section with a number, `##` or `###`, is linked from the document's table of contents;
  subject    (spec/ alone) a paragraph that follows a heading does not begin with It, They, Its, Their or Such, nor with That, This, These, Those,
             Each or Both without a noun behind it: a rule is quoted and cited without its heading, so it names what it is about.

The documents of spec/ keep these rules without `length`, `index` and `tests`: the Foundation, the sources and the documents cite them by section, so
each stays one file, and the conformance statement names a test in its rows.  `measured` is narrower there: a time, a ratio, a percentage, a count of a
run, a price.  S1 to S10 are names of the manifest's own.  An amount of memory, a number of bytes, elements or characters is a limit or a width in a normative text, which is full of them.
spec/foundation_specification.md is the owner's and spec/assessments.md a record of its day: of those two only the references are held.

A document that is marked `todo` and keeps every rule fails: take the mark out.  So the marks go as the documents are done.

THE ALLOW-LIST, a line an entry, parts separated by " | ":
  todo | DOCUMENT | why
  allow | DOCUMENT | RULE | a text of the paragraph (empty: the whole document) | why
An entry that allows nothing any more is refused.

--stock prints for every document that is still to do what it would fail by, rule by rule, and the titles that wait.  --print-held prints the names
of the documents that are held (make gives them to skill-check.py, which runs their examples).  --self-test runs the
tool on a small tree with one fault at a time, each of which must be told, and on that tree without any."""
import argparse, collections, glob, os, re, shutil, sys, tempfile

TOPS = ("README.md", "ROADMAP.md", "CONTRIBUTING.md", "Makefile", "doc", "spec", "skills", "src", "rt", "tests", "tools", "contrib", "web", ".github",
        "THIRD-PARTY-NOTICES")
SELF = "tests/tools/docs-check.py"   # (its own text names documents that are not there)
WORDS, SENTENCES, STRETCH, LINES = 40, 3, 120, 600
CHECKED = "How this is checked"

NUMBER_WORD = r"(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|sixteen|twenty|thirty|forty|fifty|sixty|ninety|hundred|thousand|a hundred|a thousand|a million|a few|several)"
FIGURE = r"(?:2\^\d+|\d[\d.,]*(?: \d{3})*|%s)" % NUMBER_WORD
PART = r"(?:half|third|quarter|fifth|sixth|seventh|eighth|tenth|twelfth|fifteenth|twentieth|fiftieth|hundredth)"
TIMED = (   # what is a measurement in every document
    r"\b\d[\d.,  ]*\s?(?:ns|µs|us|ms|s|seconds?|minutes?|hours?|cycles|page faults|instructions)(?!\w)",      # a time, a count of a run
    r"(?-i:\b(?:[Nn]ano|[Mm]icro|[Mm]illi)seconds?\b)", r"\b%s (?:seconds|minutes|hours|cycles|page faults)\b" % NUMBER_WORD,
    r"\d ?%(?!\w)", r"\bper ?cent(?:age)?s?\b",
    r"\b%s times (?:as|the|its|that|more|less|faster|slower|longer|larger|smaller|main)\b" % FIGURE, r"\btwice (?:as|the (?:time|cost|storage|memory))\b",
    r"\b(?:a|one|by a|two|three) %ss? (?:faster|slower|more|less|of (?:the|its|a) (?:time|cost|storage|memory|run))\b|\bby a %s\b" % (PART, PART),
    r"\bat %s workers\b" % FIGURE, r"\bcosts? (?:about |only |some )?%s\b" % FIGURE,
    r"\b(?:was|were) (?:timed|measured)\b|\bmeasured (?:on|over|with|natively|at)\b")
SIZED = (   # what is one in doc/, and a limit or a width in spec/
    r"\bmeasured by\b",
    r"\b\d[\d.,  ]*\s?(?:TB|GB|MB|KB|kB|TiB|GiB|MiB|KiB)(?!\w)",                                              # an amount of memory
    r"\b(?:from|above|below|beyond|under|over|up to|at most|at least|more than|fewer than|less than|longer than|shorter than|as few as|as many as) (?:about )?%s(?: and more| or more)? (?:[a-z]+ )?"
    r"(?:elements|characters|iterations|turns|cells|levels|bytes|workers|calls|granules|pages|lines|kilobytes|megabytes|gigabytes)\b" % FIGURE,   # a threshold
    r"\b%s (?:elements|characters|iterations|turns|bytes|workers) (?:or|and) (?:more|fewer|less)\b" % FIGURE,
    r"\b\d{1,3}(?: \d{3})+\b", r"\b(?:\d+|%s) (?:thousand|million|billion)\b" % NUMBER_WORD,                       # a large count
    r"\b(?:kilo|mega|giga)bytes?\b")
RULES = [
    ("slice", re.compile(r"\b(?:X\d{1,3}[a-z]?\d?|V\d{1,2}[a-z]?|M2[a-e](?:-\d\w?)?|M3[a-z]?|MC\d+|SL\d|ST\d\w?|F\d[a-z]?(?:-\d\w?)?|R[0-2](?:\.\d)?|WP [A-Z]\d?|S\d{1,2}|L2[a-z]?|W\d)\b(?! cache)")),
    ("decision", re.compile(r"\bD\d{1,3}\b")),
    ("date", re.compile(r"\b20\d\d-\d\d(?:-\d\d)?\b|\b(?:January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d\b")),
    ("version", re.compile(r"(?<![\d.])0\.\d{1,2}\.\d{1,2}\b|\brelease 0\.\d")),
    ("review", re.compile(r"\b(?:the|a|first|second|third|whose) review(?:'s| of| found| measured| had| showed)|\breviewer(?:'s)?\b", re.I)),
    ("plan", re.compile(r"\bplan/|\bbuild/(?:validation|nightly)\b")),
    ("measured", re.compile("|".join(TIMED + SIZED), re.I)),
    ("history", re.compile(r"\b(?:until now|until then|since then|formerly|previously|used to be|as first built|at the time|these days|was built and|(?:the|a) (?:former|earlier) (?:version|form|release|build)|"
                           r"the build before|as it was before|before this (?:slice|change)|now (?:takes?|costs?))\b", re.I)),
]
MANIFEST = r"|S\d{1,2}"   # in spec/ no name of a slice: S1 to S10 are the selected alternatives of the manifest's section 6
SPEC_RULES = [(rule, re.compile("|".join(TIMED), re.I) if rule == "measured" else re.compile(pattern.pattern.replace(MANIFEST, "")) if rule == "slice" else pattern)
              for rule, pattern in RULES]
REF = re.compile(r"(?<![\w/.-])(doc|spec)/([A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*\.md)")
TITLE = re.compile(r"`?(?:,| under| and)?\s*(?:the )?(?:sections? )?\"([A-Za-z`][^\"]{1,119})\"")
NUMBER = re.compile(r"`?,?\s*(?:sections? |§§? ?)((?:[AO]-)?\d+(?:\.\d+)*(?:[a-z]\b)?)|`?,?\s+(\d+(?:\.\d+)+(?:[a-z]\b)?)(?![\w.]*\d* ?(?:KiB|MiB|GiB))")
CITED = re.compile(r"\b(Foundation(?: Specification)?|[Mm]anifest|[Cc]ompanion (?:document )?([MFVO])|([MFV])(?= §))(?:'s)?,? (?:(?:sections? |(§§?) ?)?)(?=(?:O-)?\d)")
OF = {"F": "spec/foreign_interface.md", "M": "spec/modules.md", "V": "spec/vec.md", "O": "spec/observability.md"}
ONE = re.compile(r"((?:O-)?\d+(?:\.\d+)*(?:[a-z]\b)?)(?![\w]|[.,]\d)")
MORE = re.compile(r"(?: \(\d+[a-z]?\))?(?:,| and| or| to|, and|, or) (?:(§§?) ?)?(?=(?:O-)?\d)")
BARE = re.compile(r"(?<![\w])(§§?) ?(?=\d)|\b(?=O-\d)")
LINK = re.compile(r"\[([^\]\n]*(?:\n[^\]\n]*)?)\]\(([^)\s]+)\)")
END = re.compile(r"[.!?][\")*`]*(?=\s+[\"(*`]*[A-Z]|\s+`|\s*$)")   # the end of a sentence
MARKER = re.compile(r"^ ?(?:[-*]|\d+[.)])\s+")   # what a list item begins with
FENCE = re.compile(r"^([ \t]*)(`{3,}|~{3,})")
LEADER = re.compile(r"\n[ \t]*(?:>+|#+|//+|\*+|--+|\{|;)?[ \t]*")   # what a line of a wrapped comment begins with

def read(path):
    try:
        with open(path, encoding="utf-8") as f: return f.read()
    except (UnicodeDecodeError, OSError): return None

def plain(t):
    """a title as it is compared: without marks of Markdown, blanks made one"""
    return re.sub(r"\s+", " ", re.sub(r"[`*]", "", t)).strip()

def slug(t):
    """the anchor GitHub makes of a heading"""
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", re.sub(r"[`*]", "", t).strip().lower()))

class Doc:
    """a Markdown text: its headings, its paragraphs with their lines, its links; fenced blocks are taken out"""
    def __init__(self, root, name):
        self.name, self.text = name, read(os.path.join(root, name)) or ""
        self.heads, self.leads, self.anchors, self.blocks = [], [], set(), []
        lines = self.text.split("\n"); self.lines = len(lines) - 1; fence = None; seen = collections.Counter(); section = ""; block = []
        def close():
            if block: self.blocks.append((block[0][0], section, "\n".join(l for _, l in block))); block.clear()
        for n, l in enumerate(lines, 1):
            m = FENCE.match(l)
            if fence:
                if m and m.group(2)[0] == fence[0] and len(m.group(2)) >= len(fence): fence = None
                continue
            if m: close(); fence = m.group(2); continue
            h = re.match(r"(#{1,6}) +(.*?) *#*$", l)
            if h:
                close(); t = plain(h.group(2)); self.heads.append(t); section = t; s = slug(h.group(2))
                self.anchors.add(s if not seen[s] else "%s-%d" % (s, seen[s])); seen[s] += 1; self.blocks.append((n, section, l)); continue
            if not l.strip(): close(); continue
            if re.match(r"\s*(?:[-*]|\d+[.)])\s+", l) or l.lstrip().startswith("|"): close()
            block.append((n, l))
            b = re.match(r"\s*(?:[-*]\s+)?\*\*(.+?)\.?\*\*", l)
            if b and len(block) == 1: self.leads.append(plain(b.group(1)).rstrip("."))
        close()
        self.links = [(self.text.count("\n", 0, m.start()) + 1, m.group(1), m.group(2)) for m in LINK.finditer(self.unfenced())]
    def unfenced(self):
        """the text with its fenced blocks blanked, line for line"""
        out, fence = [], None
        for l in self.text.split("\n"):
            m = FENCE.match(l)
            if fence:
                if m and m.group(2)[0] == fence[0] and len(m.group(2)) >= len(fence): fence = None
                out.append(""); continue
            if m: fence = m.group(2); out.append(""); continue
            out.append(l)
        return "\n".join(out)
    def numbers(self):
        out = set()
        for h in self.heads:
            m = re.match(r"((?:[AO]-)?\d+(?:\.\d+)*[a-z]?)\.?(?:\s|$)", h)
            if m: out.add(m.group(1))
        for _, section, block in self.blocks:   # (a numbered paragraph: "3.3 Source files are ..."; "1. ..." under "## 6. ..." is 6.1)
            m = re.match(r"(?:\*\*)?(\d+)\.(\d+(?:\.\d+)*)?[a-z]?\s", block); k = re.match(r"(\d+)\.\s", section)
            if m: out.add(m.group(1) + "." + m.group(2) if m.group(2) else (k.group(1) + "." if k else "") + m.group(1))
        return out

def matches(title, heading):
    """the heading is the title, or goes on behind it in parentheses, behind a colon or a comma"""
    t, h = plain(title), plain(heading)
    return h == t or (h.startswith(t) and re.match(r"\s*[(:,]", h[len(t):]) is not None)

class Tree:
    def __init__(self, root):
        self.root = root; self.docs = {}
        for top in ("doc", "spec"):
            for d, dirs, files in os.walk(os.path.join(root, top)):
                dirs.sort()
                for f in sorted(files):
                    if f.endswith(".md"): n = os.path.relpath(os.path.join(d, f), root); self.docs[n] = Doc(root, n)
    def doc(self, name):
        if name not in self.docs and os.path.isfile(os.path.join(self.root, name)): self.docs[name] = Doc(self.root, name)
        return self.docs.get(name)
    def follow(self, name, target):
        """the document and the anchor that a link of the text name leads to: (path, anchor), None for a link out of the tree"""
        if re.match(r"[a-z][a-z0-9+.-]*:", target): return None
        path, _, anchor = target.partition("#")
        full = name if not path else os.path.normpath(os.path.join(os.path.dirname(name), path))
        return full, anchor
    def has_title(self, name, title):
        d = self.docs[name]
        return any(matches(title, h) for h in d.heads + d.leads)
    def stands_in(self, title):
        """the documents that have a section of the title, as a hint for whoever corrects a reference"""
        return [n for n, d in self.docs.items() if any(matches(title, h) for h in d.heads)]

def texts(root):
    """every text of the repository that may name a document"""
    for top in TOPS:
        p = os.path.join(root, top)
        if os.path.isfile(p): yield top
        for d, dirs, files in os.walk(p):
            dirs[:] = sorted(x for x in dirs if x != "__pycache__")
            for f in sorted(files):
                n = os.path.relpath(os.path.join(d, f), root)
                if n != SELF and os.path.getsize(os.path.join(root, n)) < 4 << 20: yield n

def references(tree, todo):
    """what the references of the repository's texts get wrong: (text, line, what); and the titles that wait for a document
    that is still to do"""
    bad = []; waiting = []; count = collections.Counter()
    for n in texts(tree.root):
        s = read(os.path.join(tree.root, n))
        if s is None or ("doc/" not in s and "spec/" not in s): continue
        for m in REF.finditer(s):
            name = m.group(0); line = s.count("\n", 0, m.start()) + 1; count["document"] += 1
            if name not in tree.docs: bad.append((n, line, "names %s, which is not there" % name)); continue
            rest = LEADER.sub(" ", s[m.end():m.end() + 400]).replace('""', '"').replace("''", "'")
            at = 0
            while True:
                t = TITLE.match(rest, at)
                if not t: break
                count["title"] += 1
                if not tree.has_title(name, t.group(1)):
                    there = tree.stands_in(t.group(1))
                    (waiting if name in todo else bad).append((n, line, "names the section \"%s\" of %s, which has none of that title%s" % (
                        t.group(1), name, there and " (it stands in %s)" % ", ".join(there) or "")))
                at = t.end()
            if name.startswith("spec/") and at == 0:
                k = NUMBER.match(rest)
                if k:
                    count["number"] += 1; number = k.group(1) or k.group(2)
                    if number not in tree.docs[name].numbers(): bad.append((n, line, "names section %s of %s, which has none" % (number, name)))
    for n in list(tree.docs):
        if n == APART[1]: continue
        lines = tree.docs[n].unfenced()
        for at, name, number in cited(tree, n):
            if name not in tree.docs: continue
            count["number"] += 1
            if number not in tree.docs[name].numbers():
                (waiting if n in todo else bad).append((n, lines.count("\n", 0, at) + 1, "names section %s of %s, which has none" % (number, name)))
    for n in list(tree.docs) + ["README.md", "CONTRIBUTING.md", "ROADMAP.md"]:
        d = tree.doc(n)
        if not d: continue
        for line, _, target in d.links:
            to = tree.follow(n, target)
            if to is None: continue
            count["link"] += 1; path, anchor = to
            if not os.path.exists(os.path.join(tree.root, path)): bad.append((n, line, "links to %s, which is not there" % target)); continue
            if anchor and path.endswith(".md") and anchor not in tree.doc(path).anchors: bad.append((n, line, "links to %s, which has no such heading" % target))
    return bad, waiting, count

def cited(tree, name):
    """the sections that a document of doc/ or spec/ names by their numbers without a file's name: (offset, the document named, the number)"""
    text = re.sub(r"\s", " ", tree.docs[name].unfenced()); out = []; taken = -1
    def numbers(at, to, plural):
        """from the first number on, what the list goes on with"""
        while True:
            k = ONE.match(text, at)
            if not k: return at
            out.append((at, OF["O"] if k.group(1).startswith("O-") else to, k.group(1))); at = k.end(); m = MORE.match(text, at)
            if not m or not (m.group(1) or plural or text.startswith("O-", m.end())): return at
            at = m.end()
    marks = sorted([(m.start(), m) for m in CITED.finditer(text)] + [(m.start(), m) for m in BARE.finditer(text)], key=lambda x: x[0])
    for start, m in marks:
        if start < taken: continue
        if m.re is CITED:
            letter = m.group(2) or m.group(3); to = OF[letter] if letter else FOUNDATION if m.group(1).startswith("Foundation") else "spec/manifest.md"; plural = m.group(4) == "§§" or "sections" in m.group(0)
        else:
            if re.search(r"(?:LB|IEEE|RR|C99|Report|\.md`?),?(?: sections?)? $", text[max(0, start - 24):start]): continue   # (another text's, or a file's: seen above)
            if m.group(1) and not name.startswith("spec/"): continue
            to = FOUNDATION if name == OF["O"] else name; plural = m.group(1) == "§§"
        taken = numbers(m.end(), to, plural)
    return out

def expanded(pattern):
    m = re.search(r"\{([^{}]*)\}", pattern)
    if not m: return [pattern]
    return [x for part in m.group(1).split(",") for x in expanded(pattern[:m.start()] + part.strip() + pattern[m.end():])]

def figures(row):
    cells = [plain(c) for c in row.strip().strip("|").split("|")]
    return sum(1 for c in cells if re.fullmatch(r"[-+<>~]?\s*\d[\d\s.,]*\s*(?:ns|µs|us|ms|s|MB|GB|KB|KiB|MiB|GiB|%)?(?:\s*(?:→|/|to)\s*[-+]?\d[\d\s.,]*\s*(?:ns|µs|us|ms|s|MB|GB|%)?)?(?:\s*\([\d.]+\))?", c))

def users(tree):
    """the documents that doc/README.md lists for users"""
    d = tree.docs.get("doc/README.md"); out = set()
    if not d: return out
    section = None
    for l in d.unfenced().split("\n"):
        h = re.match(r"## +(.*)", l)
        if h: section = h.group(1)
        if section and section.startswith("Using"):
            for m in LINK.finditer(l):
                to = tree.follow("doc/README.md", m.group(2))
                if to: out.add(to[0])
    return out

COMMON = set("with that this from what where which there their them these those have into over under each every other same when then than only more most such between behind "
             "before after both many much very well does done made make take given give used uses name names call called said says below above line number rule part text program engine".split())
def stems(t):
    """the words of a title or a row by their first letters, without the common ones"""
    out = set()
    for w in re.findall(r"\w[\w-]*\w|[*+]+", t):
        k = w.lower(); s = re.sub(r"(?:ing|ed|es|er|s|e)$", "", k) if len(k) > 5 else k
        if (len(k) > 2 or w.isupper()) and k not in COMMON and s not in COMMON: out.add(s[:6])
    return out

# an opening that leans on its heading: a pronoun, or a word that may stand before a noun and has a verb behind it, or nothing it could belong to
LEANS = re.compile(r"(?:It|They|Its|Their|Such)\b|(?:That|This|Each)\s+[a-z]*[^su\W]s\b|(?:That|This|These|Those|Each|Both)\s+(?:of|in|one|are|were|have|had|may|"
                   r"shall|must|can|cannot|do|did|hold|stand|go|come|take|give|make|keep|mean|say|lead)\b")
def faults(tree, name, for_users):
    """what a document breaks: (rule, line, the paragraph, what)"""
    d = tree.docs[name]; out = []; spec = name.startswith("spec/")
    if d.lines > LINES and not spec: out.append(("length", d.lines, "", "%d lines, more than %d: split it by its readers' questions" % (d.lines, LINES)))
    last = d.heads[-1] if d.heads else ""
    stretch = [0, 1, d.heads[0] if d.heads else ""]
    def bounded():
        if stretch[0] > STRETCH: out.append(("stretch", stretch[1], stretch[2], "%d words under \"%s\" without a further heading, more than %d" % (stretch[0], stretch[2], STRETCH)))
    behind = False   # (the block before was a heading)
    levels = [(n, len(m.group(1)), m.group(2)) for n, l in enumerate(d.unfenced().split("\n"), 1) for m in [re.match(r"(#{1,6}) +(.*)", l)] if m]; leads = {}
    for line, section, block in d.blocks:
        flat = re.sub(r"\s+", " ", block); row = block.lstrip().startswith("|")
        if re.match(r"#{1,6} ", block): bounded(); stretch[:] = [0, line, section]
        elif not row: flat = MARKER.sub("", flat); stretch[0] += len(flat.split())
        for rule, pattern in SPEC_RULES if spec else RULES:
            m = pattern.search(flat)
            if m: out.append((rule, line, flat, "\"%s\"" % flat[max(0, m.start() - 30):m.end() + 30].strip()))
        if block.lstrip().startswith(">"):
            for k, l in enumerate(block.split("\n")):
                rest = re.sub(r"`[^`]*`", "", l.lstrip())
                if not rest.startswith(">"): out.append(("quote", line + k, flat, "a line of a quotation without its mark"))
                elif re.search(r"\s>(?=\s|$)", rest): out.append(("quote", line + k, flat, "the mark of a quotation inside a line"))
        if spec and behind and LEANS.match(flat): out.append(("subject", line, flat, "\"%s\" behind the heading \"%s\": name the subject" % (" ".join(flat.split()[:6]), section)))
        behind = bool(re.match(r"#{1,6} ", block))
        parts = block.strip().strip("|").split("|") if row else [flat]
        longest = max(len(p.split()) for p in parts)
        if longest > WORDS: out.append(("paragraph", line, flat, "%d words, more than %d" % (longest, WORDS)))
        sentences = max(len(END.findall(p.strip())) for p in parts)
        if sentences > SENTENCES: out.append(("paragraph", line, flat, "%d sentences, more than %d" % (sentences, SENTENCES)))
        if row and not spec and figures(block) >= 3: out.append(("measured", line, flat, "a table row of figures"))
        for m in re.finditer(r"`((?:src|rt|tests|tools|contrib|skills)/[^`\s]*)[^`]*`", flat):
            p = m.group(1).rstrip(".,;:")
            if re.search(r"\b(?:NAME|FILE|DIR|[A-Z]+DIR)\b", p): continue
            for e in expanded(p):
                if not glob.glob(os.path.join(tree.root, e)): out.append(("path", line, flat, "%s is not in the repository" % e))
        if for_users and not (section == last == CHECKED):
            m = re.search(r"\btests/[\w./*{},-]*|\bmake check\b[\w-]*", flat)
            if m: out.append(("tests", line, flat, "names %s outside the last section, \"%s\"" % (m.group(0), CHECKED)))
        for m in re.finditer(r"(?<!\.md`, )(?<!\.md, )(?<!\.md` )\bsection \"([^\"]+)\"|\"([A-Z][^\"]{3,80})\",? (?:above|below)\b|\b(?:above|below),? \(?\"([^\"]{3,80})\"", flat):
            t = m.group(1) or m.group(2) or m.group(3)
            if not tree.has_title(name, t): out.append(("inner", line, flat, "there is no section \"%s\"" % t))
        if row and re.search(r"\((?:see )?below\b|[^|\s] *\| below \|", block):
            over = [h for h in levels if h[0] <= line]; at, deep = over[-1][:2] if over else (0, 1); behind_it = []
            if deep > 3: at, deep = [h[:2] for h in over if h[1] <= 3][-1]
            for h in levels:
                if h[0] <= line: continue
                if h[1] <= deep: break
                behind_it.append(h[2])
            leads.setdefault(at, []).append((line, flat, [t for t in behind_it if stems(t) & stems(block)]))
    for rows in leads.values():
        served = {}   # (a heading: the row it serves)
        def serve(r, seen):
            for t in rows[r][2]:
                if t in seen: continue
                seen.add(t)
                if t not in served or serve(served[t], seen): served[t] = r; return True
            return False
        for r, (line, flat, _) in enumerate(rows):
            if not serve(r, set()): out.append(("inner", line, flat, "a row says \"below\", and no heading of its own behind it has a word of the row"))
    bounded()
    if spec:
        linked = {target[1:] for _, _, target in d.links if target.startswith("#")}
        for m in re.finditer(r"(?m)^##[#]? +((?:[AO]-)?\d.*?) *#*$", d.unfenced()):
            if slug(m.group(1)) not in linked: out.append(("contents", d.unfenced().count("\n", 0, m.start()) + 1, "", "the table of contents does not link to \"%s\"" % plain(m.group(1))))
    elif name != "doc/README.md":
        for over in ["doc/README.md"] + (["doc/%s.md" % name.split("/")[1]] if name.count("/") > 1 else []):
            o = tree.docs.get(over)
            if not o or not any((tree.follow(over, t) or ("", ""))[0] == name for _, _, t in o.links): out.append(("index", 1, "", "%s does not link to it" % over))
    return out

FOUNDATION = "spec/foundation_specification.md"
APART = (FOUNDATION, "spec/assessments.md")   # what is not held by the rules, its references alone

def allowances(path):
    todo, allow, bad = {}, [], []
    for n, l in enumerate((read(path) or "").split("\n"), 1):
        if not l.strip() or l.startswith("#"): continue
        p = [x.strip() for x in l.split(" | ")]
        if p[0] == "todo" and len(p) == 3 and p[2]: todo[p[1]] = n
        elif p[0] == "allow" and len(p) == 5 and p[4]: allow.append([p[1], p[2], p[3], n, 0])
        else: bad.append("%s:%d: an entry is `todo | DOCUMENT | why` or `allow | DOCUMENT | RULE | text | why`" % (path, n))
    return todo, allow, bad

def check(root, allow_file, stock=False):
    """the failures, what is for the owner, and a line of counts"""
    tree = Tree(root); todo, allow, bad = allowances(allow_file); owner = []; stocks = []
    refs, waiting, count = references(tree, todo)
    for n, line, what in refs: (owner if n == FOUNDATION else bad).append("%s:%d: %s" % (n, line, what))
    for_users = users(tree); names = [n for n in tree.docs if n.startswith("doc/") or (n.startswith("spec/") and n not in APART)]
    for n in todo:
        if n not in tree.docs: bad.append("%s: %s is marked todo and is not there" % (allow_file, n))
    for n in names:
        left = []
        for rule, line, para, what in faults(tree, n, n in for_users):
            taken = [a for a in allow if a[0] == n and a[1] == rule and re.sub(r"\s+", " ", a[2]) in para]
            for a in taken: a[4] += 1
            if not taken: left.append((rule, line, what))
        if n in todo:
            if not left: bad.append("%s: it keeps every rule: take its todo out of %s" % (n, os.path.basename(allow_file)))
            c = collections.Counter(r for r, _, _ in left); stocks.append("%-34s %s" % (n, ", ".join("%s %d" % x for x in sorted(c.items()))))
        else: bad += ["%s:%d: %s: %s" % (n, line, rule, what) for rule, line, what in left]
    bad += ["%s:%d: the entry allows nothing any more" % (allow_file, a[3]) for a in allow if a[4] == 0]
    held = [n for n in names if n not in todo]
    stocks += ["%s:%d: %s" % w for w in waiting]
    line = "docs-check: %d references (%d titles, %d numbers, %d links); %d documents held, %d still to do, %d titles waiting for them; %d failures, %d for the owner" % (
        count["document"], count["title"], count["number"], count["link"], len(held), len(names) - len(held), len(waiting), len(bad), len(owner))
    return bad, owner, line, held, stocks

# ---- the self-test: a small tree without a fault, and that tree with one fault at a time ----
GOOD = {
    "doc/README.md": "# Documents\n\n## Using it\n\n| Q | D |\n|---|---|\n| a? | [guide](guide.md) |\n| b? | [part](guide/part.md) |\n\n## Working on it\n\n- [inside](inside.md)\n- [old](old.md)\n",
    "doc/guide.md": "# The guide\n\nSee [the tables](guide/part.md#the-tables-of-names) and `spec/rules.md`, section 2.1.\n\n## How to begin\n\nBegin. The section \"How to begin\" is this one; \"How to begin\" above too.\n\n"
                    "```sh fragment\nX99 took 12 ms on 2026-01-01, see plan/x and D54\n```\n\n**Short leads.** They count.\n\n## How this is checked\n\n`tests/run/one.a68` and `tests/run/{one,two}.a68`, `tests/*/one.a68`, `tests/run/NAME.a68`.\n",
    "doc/guide/part.md": "# A part\n\n## The tables of names (with a remark)\n\nA stack holds as much as the L2 cache.\n",
    "doc/inside.md": "# Inside\n\n`tests/run/one.a68` shows it; `doc/guide/part.md`, \"The tables of names\".\n",
    "doc/old.md": "# Old\n\nX12 (D7) took 3 ms.\n",
    "spec/rules.md": "# Rules\n\n| 2 | [Two](#2-two), [2.1](#21-two-one), [2.1a](#21a-a-letter) |\n\n## 2. Two\n\n### 2.1 Two one\n\n3.1 A paragraph with a number.\n\n1. An item of 2.\n\n`doc/guide.md`, \"How to begin\".\n\n"
                     "### 2.1a A letter\n\nAt most 2^47 bytes, 8 MiB, 100 000 calls (S10): limits, as `tests/run/one.a68` has them.\n\n> Case D: `a > b`\n> is one.\n\n| a | 8 | 16 | 32 |\n|---|---|---|---|\n",
    "spec/modules.md": "# M\n\n| 3 | [Three](#3-three), [3.1](#31-one-thing) |\n\n## 3. Three\n\n### 3.1 One thing\n\nAs Foundation §1.2 and §1.3 have it, §3.1 (LB 3.9) and §§3, 3.1; manifest 2 is of no file here. The rule is below (\"Lost books\").\n\n"
                       "| Thing | What |\n|---|---|\n| the lost book | kept (below) |\n\n#### Lost books\n\nA book is.\n",
    "spec/assessments.md": "# A record of 2026-01-01\n\nX12 took 3 ms, see §9.\n", "spec/foundation_specification.md": "# F\n\n## 1. One\n\n### 1.2 Two\n\n### 1.3 Three\n\nDecision D87.\n",
    "README.md": "# It\n\n`doc/guide.md` and [the rules](spec/rules.md#2-two).\n",
    "src/a.a68": "COMMENT the text of doc/guide.md, \"Short leads\", and of doc/guide/part.md, \"The\n  tables of names\"; spec/rules.md 2.1; spec/rules.md 3.1; doc/old.md, \"A title that waits\" COMMENT\n",
    "src/b.c": "/* doc/guide.md,\n * \"How to\n * begin\" */\n",
    "tests/run/one.a68": "SKIP\n", "tests/run/two.a68": "SKIP\n",
    "allow.txt": "# the list\ntodo | doc/old.md | to be written anew\nallow | doc/inside.md | measured | the one figure | a rule\n",
}
GOOD["doc/inside.md"] += "\nA worker looks for 50 microseconds: the one figure of the rule.\n"
FAULTS = {   # (name -> file, what is replaced, by what, a text the message must have)
    "a document that is not there": ("src/a.a68", "doc/guide.md, \"Short", "doc/guides.md, \"Short", "src/a.a68:1: names doc/guides.md"),
    "a title that is not there": ("src/a.a68", "Short leads", "Long leads", "Long leads"),
    "a title over two lines": ("src/b.c", "begin\"", "end\"", "How to end"),
    "a title that is only the beginning of a word": ("doc/inside.md", "\"The tables of names\"", "\"The tables of\"", "The tables of"),
    "a title of a chapter behind its overview": ("doc/inside.md", "doc/guide/part.md", "doc/guide.md", "of doc/guide.md, which has none of that title (it stands in doc/guide/part.md)"),
    "a title of a chapter behind its overview, in a source": ("src/a.a68", "doc/guide/part.md", "doc/guide.md", "src/a.a68:1: names the section"),
    "a number that is not there": ("doc/guide.md", "section 2.1", "section 2.2", "section 2.2"),
    "a numbered paragraph that is not there": ("src/a.a68", "spec/rules.md 2.1", "spec/rules.md 3.4", "section 3.4"),
    "a number with a letter that is not there": ("src/a.a68", "spec/rules.md 2.1", "spec/rules.md 2.1b", "section 2.1b"),
    "a number without the word": ("src/a.a68", "spec/rules.md 2.1", "spec/rules.md 2.7", "section 2.7"),
    "a link to no file": ("doc/README.md", "(inside.md)", "(outside.md)", "outside.md"),
    "a link to no heading": ("README.md", "#2-two", "#3-three", "#3-three"),
    "the name of a slice": ("doc/guide.md", "Begin.", "Begin (X12a).", "slice"),
    "the number of a decision": ("doc/guide.md", "Begin.", "Begin (D54).", "decision"),
    "a date": ("doc/guide.md", "Begin.", "Begin 2026-12-01.", "date"),
    "a version": ("doc/guide.md", "Begin.", "Begin with 0.5.0.", "version"),
    "a review's finding": ("doc/guide.md", "Begin.", "Begin (the review of it).", "review"),
    "a path of the planning": ("doc/guide.md", "Begin.", "Begin with plan/x_design.md.", "plan"),
    "a time": ("doc/guide.md", "Begin.", "Begin in 12 ms.", "measured"),
    "a ratio": ("doc/guide.md", "Begin.", "Begin 3 times faster.", "measured"),
    "a time in words": ("doc/guide.md", "Begin.", "Begin within sixty nanoseconds.", "measured"),
    "a short time in words": ("doc/guide.md", "Begin.", "Begin after three seconds.", "measured"),
    "a time of a letter": ("doc/guide.md", "Begin.", "Begin within 0.5 s.", "measured"),
    "a percentage": ("doc/guide.md", "Begin.", "Begin 5 % later.", "measured"),
    "a percentage in words": ("doc/guide.md", "Begin.", "Begin some per cent later.", "measured"),
    "an amount of memory": ("doc/guide.md", "Begin.", "Begin with 30 MB held.", "measured"),
    "an amount of memory in powers of two": ("doc/guide.md", "Begin.", "Begin with 16 KiB.", "measured"),
    "an amount of memory in words": ("doc/guide.md", "Begin.", "Begin with some gigabytes.", "measured"),
    "a ratio in words": ("doc/guide.md", "Begin.", "Begin twice as fast.", "measured"),
    "a part": ("doc/guide.md", "Begin.", "Begin a third faster.", "measured"),
    "a part of the time": ("doc/guide.md", "Begin.", "Begin in a quarter of the time.", "measured"),
    "a threshold": ("doc/guide.md", "Begin.", "Begin from 1024 elements on.", "measured"),
    "a threshold in words": ("doc/guide.md", "Begin.", "Begin with sixteen elements or more.", "measured"),
    "a threshold as a power": ("doc/guide.md", "Begin.", "Begin above 2^15 elements.", "measured"),
    "a number of workers": ("doc/guide.md", "Begin.", "Begin at five workers.", "measured"),
    "a size of a frame": ("doc/guide.md", "Begin.", "Begin in frames of more than 512 bytes.", "measured"),
    "a price": ("doc/guide.md", "Begin.", "Begin: a call costs 9 of them.", "measured"),
    "a large count": ("doc/guide.md", "Begin.", "Begin with 40 000 of them.", "measured"),
    "a count of instructions": ("doc/guide.md", "Begin.", "Begin in 14 instructions.", "measured"),
    "a row of figures": ("doc/guide.md", "**Short", "| a | 1.5 | 2 → 3 | 4 ns (0.3) |\n|---|---|---|---|\n\n**Short", "a table row of figures"),
    "a word of history": ("doc/guide.md", "Begin.", "Begin. It used to be otherwise.", "history"),
    "a long paragraph": ("doc/guide.md", "**Short", "word " * 41 + "\n\n**Short", "41 words, more than 40"),
    "a long cell": ("doc/README.md", "| a? |", "| " + "word " * 41 + " |", "41 words, more than 40"),
    "a long item": ("doc/inside.md", "# Inside\n", "# Inside\n\n- one\n- " + "word " * 41 + "\n- three\n", "41 words, more than 40"),
    "a paragraph of four sentences": ("doc/guide.md", "**Short", "One is. Two is (it is.) `Three` is. \"Four\" is.\n\n**Short", "4 sentences, more than 3"),
    "a long stretch": ("doc/guide.md", "**Short", "- item\n" * 121 + "\n**Short", "words under \"How to begin\" without a further heading"),
    "a long stretch at the end": ("doc/inside.md", "# Inside\n", "# Inside\n\n" + "Nine words are in this line as it is.\n\n" * 15, "words under \"Inside\" without a further heading"),
    "a long document": ("doc/guide.md", "**Short", "Line.\n\n" * 301 + "**Short", "length"),
    "a path that is not there": ("doc/guide.md", "{one,two}", "{one,three}", "tests/run/three.a68"),
    "a section of the document that is not there": ("doc/guide.md", "The section \"How to begin\"", "The section \"How to end\"", "inner"),
    "a section above that is not there": ("doc/guide.md", "\"How to begin\" above", "\"How to end it\" above", "inner"),
    "a test in a user's text": ("doc/guide.md", "Begin.", "Begin, as `tests/run/one.a68` has it.", "outside the last section"),
    "a check target in a user's text": ("doc/guide.md", "Begin.", "Begin with make check-run.", "outside the last section"),
    "a section behind the last one": ("doc/guide.md", "NAME.a68`.\n", "NAME.a68`.\n\n## More\n\nMore.\n", "outside the last section"),
    "a section missing in the table of contents": ("spec/rules.md", "[Two](#2-two)", "Two", "spec/rules.md:5: contents"),
    "a section of the second level missing there": ("spec/rules.md", ", [2.1a](#21a-a-letter)", "", "spec/rules.md:15: contents"),
    "a word of history at the head of a sentence": ("doc/guide.md", "Begin.", "Begin. Previously the rule was another.", "history"),
    "a review at the head of a sentence": ("doc/guide.md", "Begin.", "The review found it. Begin.", "review"),
    "a ratio at the head of a sentence": ("spec/rules.md", "At most", "Twice as fast. At most", "measured"),
    "a section of the Foundation that is not there": ("spec/modules.md", "Foundation §1.2", "Foundation §1.7", "spec/modules.md:9: names section 1.7 of spec/foundation"),
    "one behind `and`": ("spec/modules.md", "and §1.3", "and §1.8", "names section 1.8 of spec/foundation"),
    "a section of the document itself": ("spec/modules.md", "it, §3.1", "it, §3.4", "names section 3.4 of spec/modules.md"),
    "one of several": ("spec/modules.md", "§§3, 3.1", "§§3, 3.5", "names section 3.5 of spec/modules.md"),
    "a companion's section in doc/": ("doc/guide.md", "Begin.", "Begin (Companion M, 3.9).", "names section 3.9 of spec/modules.md"),
    "a section behind `below`": ("spec/modules.md", "(\"Lost books\")", "(\"No such thing\")", "there is no section \"No such thing\""),
    "a heading that a row leads to": ("spec/modules.md", "#### Lost books", "#### Something else", "a row says"),
    "two rows that lead to one heading": ("spec/modules.md", "| the lost book | kept (below) |", "| the lost book | kept (below) |\n| the lost page | kept (below) |", "no heading of its own"),
    "a quotation's mark inside a line": ("spec/rules.md", "At most", "> Case D: > one.\n\nAt most", "spec/rules.md:17: quote"),
    "a quotation's line without the mark": ("doc/guide.md", "Begin. The", "> Case D:\none.\n\nBegin. The", "a line of a quotation without its mark"),
    "the name of a slice in spec/": ("spec/rules.md", "limits, as", "limits (X12a), as", "spec/rules.md:17: slice"),
    "the number of a decision in spec/": ("spec/rules.md", "limits, as", "limits (D54), as", "decision"),
    "a date in spec/": ("spec/rules.md", "limits, as", "limits (2026-12-01), as", "date"),
    "a time in spec/": ("spec/rules.md", "limits, as", "limits, 1.5 ns, as", "measured"),
    "a ratio in spec/": ("spec/rules.md", "limits, as", "limits, 3 times faster, as", "measured"),
    "a price in spec/": ("spec/rules.md", "limits, as", "limits (a call costs 9), as", "measured"),
    "a pronoun behind a heading in spec/": ("spec/rules.md", "At most", "It has at most", "spec/rules.md:17: subject"),
    "a rule of `such` behind a heading in spec/": ("spec/rules.md", "At most", "Such a file has at most", "spec/rules.md:17: subject"),
    "a word without its noun behind a heading in spec/": ("spec/rules.md", "At most", "Each of these is at most", "spec/rules.md:17: subject"),
    "a verb behind `this` in spec/": ("spec/rules.md", "At most", "This holds: at most", "spec/rules.md:17: subject"),
    "a long paragraph in spec/": ("spec/rules.md", "At most", "word " * 41 + "\n\nAt most", "41 words, more than 40"),
    "a long stretch in spec/": ("spec/rules.md", "At most", "- item\n" * 121 + "\nAt most", "words under \"2.1a A letter\" without a further heading"),
    "a path that is not there in spec/": ("spec/rules.md", "tests/run/one.a68", "tests/run/three.a68", "tests/run/three.a68"),
    "a document missing in the index": ("doc/README.md", "- [inside](inside.md)\n", "", "doc/inside.md:1: index"),
    "a chapter missing in its overview": ("doc/guide.md", "[the tables](guide/part.md#the-tables-of-names-with-a-remark)", "the tables", "doc/part.md does not"),
    "a todo that is done": ("doc/old.md", "X12 (D7) took 3 ms.", "It is good.", "keeps every rule"),
    "a todo of nothing": ("allow.txt", "todo | doc/old.md", "todo | doc/older.md", "is not there"),
    "an allowance of nothing": ("doc/inside.md", "50 microseconds: the one figure of the rule", "a while", "allows nothing"),
    "an allowance without a reason": ("allow.txt", "| a rule", "|", "an entry is"),
}
GOOD["doc/guide.md"] = GOOD["doc/guide.md"].replace("#the-tables-of-names)", "#the-tables-of-names-with-a-remark)")

def self_test():
    wrong = []
    def run(files):
        with tempfile.TemporaryDirectory(prefix="docs-self-", dir=os.environ.get("TMPDIR")) as d:
            for n, t in files.items():
                os.makedirs(os.path.dirname(os.path.join(d, n)) or d, exist_ok=True)
                with open(os.path.join(d, n), "w", encoding="utf-8") as f: f.write(t)
            return check(d, os.path.join(d, "allow.txt"))
    bad, owner, _, held, _ = run(GOOD)
    if bad or owner or len(held) != 6: wrong.append("the tree without a fault: %s %s, held %s" % (bad, owner, held))
    for what, (name, old, new, told) in FAULTS.items():
        if what == "a chapter missing in its overview": told = "doc/guide.md does not link"
        assert GOOD[name].count(old) == 1, (what, GOOD[name].count(old))
        bad, _, _, _, _ = run(dict(GOOD, **{name: GOOD[name].replace(old, new)}))
        if not any(told in b for b in bad): wrong.append("%s is not told: %s" % (what, bad))
    more = "".join("| 2.%d | [More](#2%d-more) |\n" % (k, k) for k in range(2, 160))
    long = GOOD["spec/rules.md"].replace("| 2 | [Two]", more + "| 2 | [Two]") + "".join("\n### 2.%d More\n\n%s line. It is one.\n" % (k, ("This", "Each", "These `line`")[k % 3]) for k in range(2, 160))
    bad, _, _, _, _ = run(dict(GOOD, **{"spec/rules.md": long}))
    if bad: wrong.append("a long document of spec/ is refused: %s" % bad[:3])
    astray = GOOD["spec/rules.md"].replace("How to begin", "How to end")
    bad, owner, _, _, _ = run(dict(GOOD, **{FOUNDATION: GOOD[FOUNDATION] + astray}))
    if bad or not any("How to end" in o for o in owner): wrong.append("a reference of the Foundation is not told as the owner's: %s %s" % (bad, owner))
    bad, owner, _, _, _ = run(dict(GOOD, **{"spec/rules.md": astray}))
    if owner or not any("How to end" in b for b in bad): wrong.append("a reference of a companion fails nothing: %s %s" % (bad, owner))
    print("docs-check self-test: %d faults and a tree without any, %d wrong" % (len(FAULTS) + 1, len(wrong)))
    for w in wrong: print("DOCS SELF-TEST FAIL " + w)
    return not wrong

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    ap.add_argument("--allow", required=True); ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--stock", action="store_true"); ap.add_argument("--print-held", action="store_true")
    a = ap.parse_args(); ok = True
    if a.self_test: ok = self_test()
    bad, owner, line, held, stocks = check(a.repo, a.allow)
    if a.print_held: print(" ".join(held)); return
    print(line)
    for o in owner: print("for the owner: " + o)
    if a.stock:
        for s in stocks: print("to do: " + s)
    for b in bad: print("DOCS FAIL " + b)
    sys.exit(0 if ok and not bad else 1)

if __name__ == "__main__":
    main()
