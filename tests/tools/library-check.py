#!/usr/bin/env python3
"""library-check.py --tools DIR --standard PRELUDE [--library rt/lib] [--frozen tests/library.frozen] [--self-test] [--write] [--digests]

The names that the modules of the library publicize, held to the frozen list (tests/library.frozen, whose head says what a
name promises).  X283, 2026-12-28.

What a module publicizes is the compiler's answer, not a reading of the sources: every tag of the modules' texts is
applied in a probe program without an access clause and within ACCESS M, and the identification (PA68IDENT) says where
each is declared and with which mode; what is declared otherwise within ACCESS M is M's.  So a name is found also where
the standard environment has one of the same spelling.  A mode indication is asked in the same way, by the mode of what it
declares.  An operator is applied to operands of the modes that its declarations in the text have, and the coercion
pass (PA68COERCE) says which declaration applies; the number of its declarations that ACCESS M adds, which the identification
tells, must be the number found so, or the check stops: it has not understood a text.

  1. every name of the list is publicized with the mode that stands there, and every name publicized has a line;
  2. no name stands in two modules, and one access clause may name all of them (the compiler's E-MOD-3, which knows the
     operators whose operands are related too);
  3. the standard environment has none of the names, and every operator of its own that has the symbol of one is applied
     within ACCESS M to operands of the standard modes as it is outside (an operator that is firmly related to it would hide it);
  4. a module publicizes identifiers, modes and operators only: a priority or a module that it publicized would need a
     rule here;
  5. the documents of the library (doc/libraries.md, doc/libraries/) name every name of the list;
  6. a block of the list that a release has closed keeps its digest, and so does the list's head.

The modules of OUTSIDE serve other modules of the library: they are held to rule 2 alone, and the documents say that nothing is
promised of them.  --write prints the lines that the list wants; --digests the digests.

With --self-test the check is first run on lists and facts with one defect each, and on copies of the library with one
defect each, each of which must be told."""
import argparse, importlib.util, itertools, os, re, shutil, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
_s = importlib.util.spec_from_file_location("codes_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "codes-check.py"))
codes = importlib.util.module_from_spec(_s); _s.loader.exec_module(codes)

OUTSIDE = {"CHARTABLES": "the tables of CHARS", "KERNELS": "the loops of TEXTS and ENCODINGS"}
# the closed blocks of the list and their digests: a release adds its own (as in codes-check.py)
CLOSED = {}
HEAD = "c87ffc1bc7e0932f2d653a21ed3773854173783d6234aafff41428a407568932"
KINDS = ("identifier", "mode", "operator")
TOKEN = re.compile(r"^(\d+):(\d+) (\S+) \|(.*)\|(?: =(.*))?$")

# the modes that the standard environment's operators have as operands
SIZES = {"INT": 3, "BITS": 3, "REAL": 3, "COMPL": 3, "BYTES": 2}
STANDARD = ["BOOL", "CHAR", "STRING"] + ["%s%s" % (l, m) for m, short in SIZES.items() for l in ["SHORT " * k for k in range(short, 0, -1)] + ["", "LONG ", "LONG LONG "]]

class Stop(Exception): pass

class Asker:
    def __init__(self, tools, standard, libdir, scratch):
        self.tools, self.standard, self.libdir, self.scratch, self.n = tools, os.path.abspath(standard), os.path.abspath(libdir), tempfile.mkdtemp(dir=scratch), itertools.count(1)
    def run(self, tool, text, *flags):
        name = "p%d.a68" % next(self.n)
        with open(os.path.join(self.scratch, name), "w") as f: f.write(text)
        r = run_limited([os.path.join(self.tools, tool), "--standard", self.standard, "-I", self.libdir, *flags, name], 120, cwd=self.scratch)
        if r.returncode not in (0, 3): raise Stop("%s ended with the status %d: %s" % (tool, r.returncode, r.stderr.strip()[:300]))
        return r.stdout, r.stderr
    def tokens(self, path):
        r = run_limited([os.path.join(self.tools, "pa68lex"), "--extended", path], 120)
        if r.returncode != 0: raise Stop("pa68lex refused %s: %s" % (path, r.stderr.strip()[:200]))
        return [(m.group(3), m.group(4), m.group(5)) for m in map(TOKEN.match, r.stdout.splitlines()) if m]

FROM = 20000   # (the dumps list what the modules apply too, at their own lines: a probe begins behind the last line of any)
def clause(module, body): return "\n" * (FROM - 1) + ("ACCESS %s (" % module if module else "(") + "\n" + body + "SKIP)\n"
def answers(form, out):   # the matches of the form, which begins with the line's number, in the probe's lines: (its line, counted from 0, the match)
    return [(int(m.group(1)) - FROM - 1, m) for m in re.finditer(r"(?m)^(\d+):" + form, out) if int(m.group(1)) > FROM]
def plans_of(sym, text):
    """what stands in the parentheses of the formal parameters, for every declaration of the operator in the text"""
    for m in re.finditer(r"(?:\bOP\s+|,\s*)%s\s*=\s*\(" % re.escape(sym), text):
        at = m.end(); deep = 1
        while deep > 0 and at < len(text): deep += (text[at] == "(") - (text[at] == ")"); at += 1
        yield text[m.end() : at - 1]
def modes_of(plan):
    """the operand modes of ([] REAL a, b), as they are written"""
    out = []; last = None; parts = [""]; deep = 0
    for c in plan:
        deep += (c in "([") - (c in ")]")
        if c == "," and deep == 0: parts.append("")
        else: parts[-1] += c
    for part in parts:
        m = re.fullmatch(r"\s*(.*?)\s*[a-z][a-z0-9_]*\s*", part, re.S)
        last = m.group(1) or last if m else None
        if not last: raise Stop("the operands (%s) of an operator are not understood" % plan)
        out.append(" ".join(last.split()))
    return out

def publicized(ask, jobs, known=None, changed=None):
    """{module: {(kind, name): mode}} of the library as the compiler has it, and what is wrong with it whatever the list says; known: the facts of
    the library before the module `changed` was, which alone is asked again"""
    bad = []; texts = {}; toks = {}
    for f in sorted(os.listdir(ask.libdir)):
        if not f.endswith(".a68"): continue
        t = ask.tokens(os.path.join(ask.libdir, f))
        if len(t) >= 2 and t[0][0] == "MODULE" and t[1][0] == "boldtag": toks[t[1][2]] = t; texts[t[1][2]] = open(os.path.join(ask.libdir, f)).read()
    if not toks: raise Stop("no module is found in " + ask.libdir)
    if max(t.count("\n") for t in texts.values()) >= FROM: raise Stop("a module has more than %d lines: FROM must be greater" % FROM)
    spelled = {w.replace("_", ""): w for w in sorted({w for t in texts.values() for w in re.findall(r"[a-z][a-z0-9_]*", t)}, key=lambda w: w.count("_"))}   # (a comment may have the name that C gives to it)
    tags = sorted({s for t in toks.values() for k, _, s in t if k == "tag" and s}); bolds = sorted({s for t in toks.values() for k, _, s in t if k == "boldtag" and s})
    values = "".join(x + ";\n" for x in tags); probe = "libraryprobe"
    def named(module):   # tag: (place, mode) #
        got = {}
        for i, m in answers(r"1 (\S+) -> (\S+) (?:value|variable|name) (.*)$", ask.run("pa68ident", clause(module, values))[0]):
            if tags[i] == m.group(2): got[m.group(2)] = (m.group(3), m.group(4))
        return got
    def moded(module):   # bold word: the mode it is an indication of #
        got = {}
        out, err = ask.run("pa68ident", clause(module, "".join("(%s %s = SKIP; %s; SKIP);\n" % (b, probe, probe) for b in bolds)))
        wrong = {int(m.group(1)) - FROM - 1 for m in re.finditer(r"(?m)^p\d+\.a68:(\d+):", err)}
        for i, m in answers(r"\d+ %s -> \S+ value (.*)$" % probe, out):
            if i not in wrong: got[bolds[i]] = m.group(2)
        return got
    def operator(module, sym):   # the number of its declarations, and those that apply to the operands of the texts #
        plans = {tuple(modes_of(p)) for t in texts.values() for p in plans_of(sym, t)}
        lines = [("(%s (SKIP)) %s (%s (SKIP));\n" % (p[0], sym, p[1]) if len(p) == 2 else "%s (%s (SKIP));\n" % (sym, p[0])) for p in sorted(plans)]
        lines.append("%s (SKIP);\n" % sym if sym[0].isalpha() or sym in ("+", "-") else "(SKIP) %s (SKIP);\n" % sym)   # (for the number, whatever form its declarations have)
        body = clause(module, "".join(lines))
        n = max([int(m.group(2)) for _, m in answers(r"\d+ %s candidates (\d+)$" % re.escape(sym), ask.run("pa68ident", body)[0])], default=0)
        found = {(m.group(2), m.group(3)) for _, m in answers(r"\d+ (?:monadic|dyadic) %s: .* \[(\d+:\d+|prelude) (.*)\]$" % re.escape(sym), ask.run("pa68coerce", body)[0])}
        return n, found
    def standard_operators(module, sym):   # which declaration each application to operands of the standard modes means
        left = STANDARD + ["REF " + m for m in STANDARD]
        lines = ["%s (%s (SKIP));\n" % (sym, m) for m in STANDARD] if sym[0].isalpha() or sym in ("+", "-") else []
        lines += ["(%s (SKIP)) %s (%s (SKIP));\n" % (l, sym, r) for l in left for r in STANDARD]
        return {lines[i].strip(): (m.group(2), m.group(3)) for i, m in answers(r"\d+ (?:monadic|dyadic) %s: .* \[(\S+) (.*)\]$" % re.escape(sym), ask.run("pa68coerce", clause(module, "".join(lines)))[0])}
    at_large, modes_at_large = named(None), moded(None)
    def of_module(module):
        t = toks[module]; got = {}; bad = []
        inside, inside_modes = named(module), moded(module)
        for x, (place, mode) in inside.items():
            if at_large.get(x) == (place, mode): continue
            got["identifier", spelled.get(x, x)] = mode
            if x in at_large: bad.append("%s publicizes %s, and the standard environment has that name" % (module, spelled.get(x, x)))
        for b, mode in inside_modes.items():
            if b not in modes_at_large: got["mode", b] = mode
        syms = sorted({s for i, (k, word, s) in enumerate(t[:-1]) if t[i + 1][1] == "=" and s and k in ("operator", "boldtag", "=")} - set(toks) - {b for _, b in got})
        for sym in syms:
            n_in, f_in = operator(module, sym); n_out, f_out = operator(None, sym)
            mine = f_in - f_out
            if len(mine) != n_in - n_out: raise Stop("%s publicizes %d declarations of the operator %s, and %d of them are found by their operands" % (module, n_in - n_out, sym, len(mine)))
            for _, mode in mine:
                got["operator", sym + " " + mode] = mode
            if mine:
                inside_now = standard_operators(module, sym); changed_now = [l for l, d in standard_operators(None, sym).items() if inside_now.get(l) != d]
                if changed_now: bad.append("%s publicizes an operator %s that hides one of the standard environment: within its access clause %s means another, or none" % (module, sym, changed_now[0].rstrip(";")))
        for i, (k, word, s) in enumerate(t):
            if k != "PUB": continue
            behind = [w for _, w, _ in t[i + 1 : i + 3]]
            if behind[0] in ("PRIO", "MODULE") or (k, t[i + 1][0]) == ("PUB", "boldtag") and "DEF" not in [w for _, w, _ in t[:i]]: bad.append("%s publicizes a priority or a module (PUB %s), for which this check has no rule" % (module, " ".join(behind)))
        return got, bad
    asked = [m for m in toks if known is None or m == changed]; facts = {m: known[m] for m in toks if m not in asked}
    with ThreadPoolExecutor(jobs) as ex:
        for m, (got, wrong) in zip(asked, ex.map(of_module, asked)): facts[m] = got; bad += wrong
    out, err = ask.run("pa68coerce", "ACCESS " + ", ".join(sorted(toks)) + " (SKIP)\n")
    for l in err.splitlines(): bad.append("one access clause that names every module of the library is refused: " + l.split(": ", 1)[-1])
    return facts, bad

def line_of(module, kind, name, mode): return "%s %s %s" % (module, kind, name if kind == "operator" else name + " " + mode)

def check(facts, wrong, text, version, documents, closed, head):
    bad = list(wrong); blocks, malformed = codes.frozen_blocks(text); bad += malformed; held = {}
    where = {}
    for m, names in sorted(facts.items()):
        for kind, name in sorted(names):
            if kind != "operator":
                word = name.replace("_", "")   # (a mode indication is spelled in capitals: Draw is not draw)
                if word in where: bad.append("%s and %s publicize one name, %s" % (where[word], m, name))
                where.setdefault(word, m)
    made = version[:-len("-dev")] if version.endswith("-dev") else version; key = codes.version_key; before = None
    if key(made) is None: bad.append("the version %r is none this check reads" % version)
    for nr, (name, lines) in enumerate(blocks):
        if key(name) is None: bad.append("the block %r of the list has the name of no version" % name); continue
        if before and key(name) <= before: bad.append("the block %r of the list does not come behind the one of an earlier version" % name)
        before = key(name)
        for l in lines:
            m = re.fullmatch(r"([A-Z]+) (%s) (\S+) (\S.*)" % "|".join(KINDS), l)
            if not m: bad.append("a line of the list that is none of a name: " + l[:90]); continue
            module, kind, what, mode = m.groups(); k = (module, kind, what + " " + mode if kind == "operator" else what)
            if module in OUTSIDE: bad.append("%s is outside the promise, and the list has a line for %s" % (module, what)); continue
            if k in held: bad.append("%s %s has two lines in the list" % (module, k[2])); continue
            held[k] = mode
        if name in closed:
            if codes.digest_of(lines) != closed[name]: bad.append("the block %r of the list is closed and has changed: what is new goes into the last block" % name)
        elif nr + 1 < len(blocks): bad.append("the block %r of the list is followed by another and is not closed: its digest is wanted in tests/tools/library-check.py" % name)
        elif key(made) and not version.endswith("-dev") and key(name) <= key(made): bad.append("the version is %s, a release, and the block %r of the list is not closed: its digest is wanted in tests/tools/library-check.py" % (version, name))
        elif key(made) and version.endswith("-dev") and key(name) < key(made): bad.append("the version being made is %s, and the open block of the list is %r: a new name goes into a block of its own version" % (made, name))
    for name in closed:
        if name not in [n for n, _ in blocks]: bad.append("the closed block %r is not in the list" % name)
    if codes.digest_of(codes.head_of(text)) != head: bad.append("the head of the list, which says what a name promises, has changed (its digest is not HEAD in tests/tools/library-check.py)")
    is_now = {(m, k, n): mode for m, names in facts.items() if m not in OUTSIDE for (k, n), mode in names.items()}
    for (m, k, n), mode in sorted(held.items()):
        if (m, k, n) not in is_now: bad.append("%s publicizes the %s %s no more: a name of the list stays" % (m, k, n))
        elif is_now[m, k, n] != mode: bad.append("%s in %s has the mode %s, and %s in the list: a name keeps its mode" % (n, m, is_now[m, k, n], mode))
        if n.split()[0] not in documents and k != "operator": bad.append("%s of %s is named in no document of the library" % (n, m))
    for (m, k, n) in sorted(set(is_now) - set(held)): bad.append("%s publicizes the %s %s, which has no line in the list: a new name goes into its last block, as   %s" % (m, k, n, line_of(m, k, n, is_now[m, k, n])))
    return bad, len(held)

def self_test(facts, text, version, documents, closed, head, tools, standard, libdir, scratch, jobs):
    """every defect must be told; the number of those that are not"""
    missed = 0; run = 0
    def told(what, bad, word):
        nonlocal missed, run
        run += 1
        if not any(word in b for b in bad): missed += 1; print("library-check: self-test: NOT TOLD: %s %s" % (what, bad[:2]))
    def with_facts(f): g = {m: dict(n) for m, n in facts.items()}; f(g); return g
    def c(f=facts, t=text, v=version, d=documents, cl=closed, h=head): return check(f, [], t, v, d, cl, h)[0]
    first = next(l for l in text.splitlines() if l.startswith("TEXTS identifier find_char "))
    told("a name gone", c(with_facts(lambda g: g["TEXTS"].pop(("identifier", "split")))), "no more")
    told("a mode changed", c(with_facts(lambda g: g["TEXTS"].update({("identifier", "split"): "PURE PROC ([] CHAR) [] [] CHAR"}))), "keeps its mode")
    told("a routine that is pure no more", c(with_facts(lambda g: g["TEXTS"].update({("identifier", "split"): g["TEXTS"]["identifier", "split"][5:]}))), "keeps its mode")
    told("a new name", c(with_facts(lambda g: g["TEXTS"].update({("identifier", "splits"): "INT"}))), "has no line")
    told("a new operator", c(with_facts(lambda g: g["ROWS"].update({("operator", "+ PURE PROC (INT) INT"): "PURE PROC (INT) INT"}))), "has no line")
    told("an operator gone", c(with_facts(lambda g: g["ROWS"].pop(next(k for k in g["ROWS"] if k[1].startswith("WIDEN "))))), "no more")
    told("one name in two modules", c(with_facts(lambda g: g["KERNELS"].update({("identifier", "split"): "INT"}))), "publicize one name")
    told("a line of a module outside", c(t=text.rstrip("\n")[:-3] + "KERNELS identifier leaf_of PURE PROC (INT) INT\nend\n"), "outside the promise")
    told("two lines of a name", c(t=text.rstrip("\n")[:-3] + first + "\nend\n"), "two lines")
    told("a line that is none", c(t=text.rstrip("\n")[:-3] + "TEXTS find_char\nend\n"), "none of a name")
    told("a document without the name", c(d=documents - {"find_char"}), "no document")
    told("the head changed", c(t=text.replace("#", "# x", 1)), "head of the list")
    name, lines = codes.frozen_blocks(text)[0][-1]
    release = name if name not in closed else version
    if name not in closed: told("a release with an open block", c(v=release), "is not closed")
    told("a closed block changed", c(t=text.replace(first, first.replace("CHAR) INT", "CHAR) BOOL")), cl={**closed, name: codes.digest_of(lines)}), "closed and has changed")
    told("an open block that is followed", c(t=text + "block 99.0.0\nend\n"), "not closed" if name not in closed else "")
    told("a block of a version gone by", c(v="98.0.0-dev"), "of its own version")
    def library(x):   # (a copy with the layout of an installation: a module is the library's by where it lies)
        what, module, old, new, word = x; top = tempfile.mkdtemp(dir=scratch); d = os.path.join(top, "lib"); shutil.copytree(libdir, d); f = os.path.join(d, module)
        os.mkdir(os.path.join(top, "prelude")); own = shutil.copy(standard, os.path.join(top, "prelude"))
        s = open(f).read()
        if s.count(old) != 1: raise Stop("self-test: %s has %d places for %r" % (module, s.count(old), old))
        with open(f, "w") as o: o.write(s.replace(old, new))
        try: got, wrong = publicized(Asker(tools, own, d, scratch), 1, facts, module[:-4].upper()); return what, check(got, wrong, text, version, documents, closed, head)[0], word
        except Stop as e: return what, [str(e)], word
    T = "  PUB PURE PROC split = "
    with ThreadPoolExecutor(jobs) as ex:
        for x in ex.map(library, [
            ("a name of the standard environment", "texts.a68", T, "  PUB REAL pi = 3.0;\n" + T, "the standard environment has that name"),
            ("a mode changed in the text", "random.a68", "PUB MODE Seed = BITS;", "PUB MODE Seed = LONG BITS;", "keeps its mode"),
            ("two operators in one declaration", "texts.a68", T, "  PUB OP QQ = ([] CHAR a) INT: UPB a, RR = ([] CHAR a, INT b) INT: b;\n" + T, "TEXTS publicizes the operator RR"),
            ("an operator declared with a plan", "texts.a68", T, "  PROC qq = (INT a) INT: a; PUB OP (INT) INT QQ = qq;\n" + T, "TEXTS publicizes 1 declarations of the operator QQ"),
            ("a priority", "texts.a68", T, "  PUB PRIO RR = 3;\n" + T, "a priority or a module"),
            ("a module in a module", "texts.a68", T, "  PUB MODULE Inner = DEF PUB INT inner = 1; SKIP FED;\n" + T, "a priority or a module"),
            ("a module handed on", "texts.a68", "ACCESS KERNELS\n", "ACCESS PUB KERNELS\n", "publicize one name"),
            ("an operator the standard environment has", "texts.a68", T, "  PUB OP ABS = (INT a) INT: a;\n" + T, "that hides one of the standard environment"),
            ("an operator that hides a standard one", "texts.a68", T, "  PUB OP ABS = (UNION (INT, [] REAL) a) INT: 1;\n" + T, "that hides one of the standard environment"),
            ("a standard assigning operator hidden", "texts.a68", T, "  PUB OP +:= = (UNION (REF INT, REF [] REAL) a, INT b) INT: 1;\n" + T, "that hides one of the standard environment"),
            ("one name in two texts", "texts.a68", T, "  PUB INT draw = 3;\n" + T, "E-MOD-3"),
            ("nothing changed", "texts.a68", T, T + " ", None)]):
            if x[2] is None:
                run += 1
                if x[1]: missed += 1; print("library-check: self-test: A FAULT IN A COPY AS IT STANDS: " + x[1][0])
            else: told(*x)
    return missed, run

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tools", required=True); ap.add_argument("--standard", required=True); ap.add_argument("--library", default="rt/lib")
    ap.add_argument("--frozen", default="tests/library.frozen"); ap.add_argument("--jobs", type=int, default=4); [ap.add_argument(x, action="store_true") for x in ("--self-test", "--write", "--digests")]; a = ap.parse_args()
    a.tools = os.path.abspath(a.tools); text = open(a.frozen).read() if os.path.exists(a.frozen) else ""
    documents = set()
    for d in ["doc/libraries.md"] + ["doc/libraries/" + f for f in sorted(os.listdir("doc/libraries"))]: documents |= set(re.findall(r"[A-Za-z][A-Za-z0-9_]*", open(d).read()))
    documents |= {w.upper() for w in documents if w[0].isupper()}
    version = re.search(r'pa68_version = "([^"]*)"', open("src/sysio/sysio.a68").read()).group(1)
    if a.digests:
        for name, lines in codes.frozen_blocks(text)[0]: print('    "%s": "%s",' % (name, codes.digest_of(lines)))
        print('HEAD = "%s"' % codes.digest_of(codes.head_of(text))); return 0
    with tempfile.TemporaryDirectory(prefix="library-check.") as scratch:
        try:
            facts, wrong = publicized(Asker(a.tools, a.standard, a.library, scratch), a.jobs)
            if a.write:
                for m, names in sorted(facts.items()):
                    if m not in OUTSIDE:
                        for (k, n), mode in sorted(names.items()): print(line_of(m, k, n, mode))
                return 0
            bad, held = check(facts, wrong, text, version, documents, CLOSED, HEAD); missed = run = 0
            if a.self_test: missed, run = self_test(facts, text, version, documents, CLOSED, HEAD, a.tools, a.standard, a.library, scratch, a.jobs)
        except Stop as e: print("library-check: " + str(e)); return 1
    for b in bad: print("library-check: " + b)
    print("library-check: %d names of %d modules are held, %d faults%s" % (held, len([m for m in facts if m not in OUTSIDE]), len(bad), "; self-test: %d of %d defects told" % (run - missed, run) if a.self_test else ""))
    return 1 if bad or missed else 0

if __name__ == "__main__": sys.exit(main())
