#!/usr/bin/env python3
"""skill-check.py --tools DIR --standard FILE [--gnu-prelude FILE] [--every-engine FILE]... [--jobs N] [--timeout S] [--self-test] PATH...

The published skill for writing ALGOL 68 with PA/68 (`skills/pa68`, decision D84) says what programs do and how the
tools are run; this tool holds it to what PA/68 does. It reads the Markdown files given (a directory: its `*.md`
files, recursively), takes their fenced blocks, and judges every block whose info string begins with `algol68` or
`sh`, and every `output` block; a block of another language than these and `text` and `c`, or of none, is a
failure (it could be ALGOL 68 or commands passed over unseen). The words behind the language are the block's
marks:

  algol68 program [FILE] [gnu] [--switch]... a complete program, run on every engine (the reference interpreter and
                                             the native engine): status 0, no warning, and the standard output of the
                                             `output` block that must follow it, exactly; `gnu`: the GNU compatibility
                                             prelude is given after the standard one
  algol68 warns CODE [FILE] [--switch]...    the same, and the standard error has a line `warning CODE:`
  algol68 fails CODE [FILE] [--switch]...    run on every engine: a status that is neither 0 nor 3 and a line
                                             `error CODE:`; an `output` block behind it, if any, is the output
                                             written before the failure
  algol68 refused CODE [FILE] [--switch]...  compiled on every engine: status 3 and a line `error CODE:`
  algol68 module FILE                        the text of a module, the file FILE beside every later program and
                                             command of the same Markdown file (a module is found by its name)
  algol68 fragment                           a piece of a program: not run, but in the house style
  sh run                                     command lines, run by bash in a directory of their own that holds every
                                             file the blocks before them named, with $PA68 (the directory of the
                                             tools), $PRELUDE (the standard prelude) and $GNU_PRELUDE (the GNU
                                             compatibility prelude) set, under `set -e -o pipefail` (a command that
                                             fails ends them, also inside a pipe): status 0, and the standard output of
                                             an `output` block behind them, if any
  sh fragment                                shown, not run
  output                                     what the block before it writes on its standard output

A switch (`--opt`, `--check=overflow`) is given to every engine before the program. A program is the file
`example.a68` unless the block names a file. An `algol68` or `sh` block without a mark, a mark this tool does not
know, an `output` block behind no block it can belong to, a block that needs an output and has none: each is a
failure. Every ALGOL 68 block but a refused one is given to `pa68restyle --check` too (`make check-style`'s rule,
without the repository's spellings of its own types): the examples are in the house style. A failure names the
Markdown file and the line of the block.

--every-engine FILE: the programs of this Markdown file, one of the paths, run on every engine there is: the reference
interpreter and the compilers with and without the optimiser, the interactive engine and the session program (a chapter
that promises the same of each).

--self-test first runs the tool on texts made to fail, one fault each (a program that does not compile, an output
that differs, a fragment marked as a program, a refusal that is accepted, a failure that does not happen, a
warning that is not given, a program that draws a warning, an unmarked block, ALGOL 68 under another language's name, a block that names no
language, an output behind nothing, a program
without its output, a style fault in a program and in a fragment, a command that fails, alone and inside a pipe, a module that is not beside the program, and a program that only one of the two
engines gets wrong each way: so neither engine can be left out unnoticed), and on one text that must pass; it fails
unless each comes out so. It needs --gnu-prelude."""
import argparse, os, re, shutil, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited, tool_crashed, flake, report_flakes

KINDS = ("program", "warns", "fails", "refused", "module", "fragment")
FENCE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")
LANGUAGES = ("algol68", "sh", "output", "text", "c")   # (any other, or none, is a failure: a block of ALGOL 68 or of commands written under another name would be passed over unseen)

class Block:
    def __init__(self, md, line, lang, marks, text):
        self.md, self.line, self.lang, self.marks, self.text = md, line, lang, marks, text
        self.kind = None; self.code = None; self.file = None; self.switches = []; self.output = None; self.gnu = False
        self.files = {}   # the files of the blocks before it (name -> text)
    def where(self): return "%s:%d" % (self.md, self.line)

def blocks_of(md, text):
    """the fenced blocks of a Markdown text: (line of the fence, info string, the lines inside without the fence's
    indentation)"""
    out = []; lines = text.split("\n"); i = 0
    while i < len(lines):
        m = FENCE.match(lines[i])
        if not m: i += 1; continue
        indent, ticks, info = len(m.group(1)), m.group(2), m.group(3).strip()
        body = []; j = i + 1
        while j < len(lines):
            c = FENCE.match(lines[j])
            if c and c.group(2)[0] == ticks[0] and len(c.group(2)) >= len(ticks) and c.group(3).strip() == "": break
            l = lines[j]; k = 0
            while k < indent and k < len(l) and l[k] in " \t": k += 1
            body.append(l[k:]); j += 1
        out.append((i + 1, info, body))
        i = j + 1
    return out

def classify(md, text, bad):
    """the blocks this tool judges, with their marks read; what is wrong with the marks goes into bad"""
    judged = []; files = {}; last = None
    for line, info, body in blocks_of(md, text):
        words = info.split(); lang = words[0] if words else ""
        if lang not in LANGUAGES:
            bad.append("%s:%d: a fenced block names what it holds, one of %s, not %r" % (md, line, ", ".join(LANGUAGES), info)); last = None; continue
        if lang == "output":
            if last is None or last.kind not in ("program", "warns", "fails", "run") or last.output is not None:
                bad.append("%s:%d: an output block behind no program or command it can belong to" % (md, line))
            else: last.output = "".join(l + "\n" for l in body)
            last = None; continue
        if lang not in ("algol68", "sh"): last = None; continue
        b = Block(md, line, lang, words[1:], "".join(l + "\n" for l in body))
        marks = list(b.marks)
        if lang == "sh":
            if marks == ["run"]: b.kind = "run"
            elif marks == ["fragment"]: b.kind = "fragment"
            else: bad.append("%s: a shell block is marked run or fragment, not %r" % (b.where(), info)); last = None; continue
        else:
            if not marks or marks[0] not in KINDS:
                bad.append("%s: an ALGOL 68 block is marked program, warns, fails, refused, module or fragment, not %r" % (b.where(), info))
                last = None; continue
            b.kind = marks.pop(0)
            if b.kind in ("warns", "fails", "refused"):
                if not marks or not re.fullmatch(r"[EWF]-[A-Za-z0-9-]+", marks[0]):
                    bad.append("%s: a %s block names its code (E-..., W-..., F-...) first" % (b.where(), b.kind)); last = None; continue
                b.code = marks.pop(0)
            b.switches = [m for m in marks if m.startswith("--")]
            rest = [m for m in marks if not m.startswith("--")]
            if "gnu" in rest and b.kind not in ("module", "fragment"):
                rest.remove("gnu"); b.gnu = True
            if b.kind == "fragment" and marks:
                bad.append("%s: a fragment has no further marks" % b.where()); last = None; continue
            if b.kind == "module" and (len(rest) != 1 or b.switches):
                bad.append("%s: a module block names its file and nothing else" % b.where()); last = None; continue
            if len(rest) > 1 or any(not re.fullmatch(r"[A-Za-z0-9_.-]+\.a68(\.md)?", r) for r in rest):
                bad.append("%s: the marks %r are no file name of a program" % (b.where(), rest)); last = None; continue
            b.file = rest[0] if rest else ("example.a68" if b.kind != "fragment" else None)
        b.files = dict(files)
        if b.kind in ("module", "program", "warns", "fails", "refused") and b.file and (b.kind == "module" or b.file != "example.a68"):
            if b.file in files and files[b.file] != b.text:
                bad.append("%s: the file %s is named by an earlier block with another text" % (b.where(), b.file))
            files[b.file] = b.text
        judged.append(b); last = b
    for b in judged:
        if b.kind in ("program", "warns") and b.output is None:
            bad.append("%s: a %s block is followed by an output block with what it writes" % (b.where(), b.kind))
    return judged

class Judge:
    def __init__(self, a, work):
        self.a, self.work = a, work
        self.explained = []
        self.engines = [("the reference interpreter", os.path.join(a.tools, "pa68run")), ("the native engine", os.path.join(a.tools, "pa68nrun"))]
        self.engines = [(name, tool, []) for name, tool in self.engines]
        self.all_engines = self.engines + [(name, os.path.join(a.tools, tool), more) for name, tool, more in (
            ("the reference interpreter with --opt", "pa68run", ["--opt"]), ("the native engine with --opt", "pa68nrun", ["--opt"]),
            ("the engine through C", "pa68crun", []), ("the engine through C with --opt", "pa68crun", ["--opt"]),
            ("the interactive engine", "pa68jrun", []), ("the session program", "pa68i", []))]
    def engines_of(self, b): return self.all_engines if b.md in self.a.every_engine else self.engines
    def place(self, b):
        """a fresh directory with the block's own file and every file of the blocks before it"""
        d = os.path.join(self.work, "b%d" % b.index); os.makedirs(d)
        for name, text in b.files.items():
            with open(os.path.join(d, name), "w") as f: f.write(text)
        if b.file:
            with open(os.path.join(d, b.file), "w") as f: f.write(b.text)
        return d
    def run(self, cmd, d, what):
        env = dict(os.environ, TMPDIR=d, PA68=self.a.tools, PRELUDE=self.a.standard, GNU_PRELUDE=self.a.gnu_prelude or "")
        p = run_limited(cmd, self.a.timeout, cwd=d, env=env)
        if tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
            flake(what, p.stderr); p = run_limited(cmd, self.a.timeout, cwd=d, env=env)
        return p
    def judge(self, b):
        """the failures of one block, as lines"""
        if b.kind in ("fragment", "module"): return []
        d = self.place(b); bad = []
        def shown(s): return "\n      " + "\n      ".join((s or "").rstrip("\n").split("\n")[-8:])
        if b.kind == "run":
            with open(os.path.join(d, "commands.sh"), "w") as f: f.write("set -e -o pipefail\n" + b.text)
            p = self.run(["bash", "commands.sh"], d, b.where())
            if p.returncode != 0:
                bad.append("%s: the commands end with status %s:%s" % (b.where(), p.returncode, shown(p.stderr or p.stdout)))
            elif b.output is not None and p.stdout != b.output:
                bad.append("%s: the commands write another output:%s\n    where the block says:%s" % (b.where(), shown(p.stdout), shown(b.output)))
            return bad
        for name, tool, more in self.engines_of(b):
            cmd = [tool] + more + ["--standard", self.a.standard] + (["--standard", self.a.gnu_prelude] if b.gnu else []) + b.switches + [b.file]
            p = self.run(cmd, d, "%s on %s" % (b.where(), name))
            st, out, err = p.returncode, p.stdout, p.stderr
            lines = err.split("\n")
            if self.a.explain:
                said = [l for l in lines if re.search(r"\b(error|warning) [EWF]-", l)][:3]
                self.explained.append("%s %s on %s: status %s%s" % (b.where(), b.kind, name, st, "".join("\n      " + l for l in said)))
            def has(sev): return any(re.search(r"\b%s %s:" % (sev, re.escape(b.code)), l) for l in lines)
            if b.kind == "refused":   # (status 3 is what "refused" means: no program is made; every engine gives an E- line with it alone)
                if st != 3 or not has("error"):
                    bad.append("%s: on %s the text is not refused with %s (status %s):%s" % (b.where(), name, b.code, st, shown(err or out)))
                continue
            if b.kind == "fails":   # (a failure ends the run with status 1, 70, 71 or 72, with its F- line)
                if st in (0, 3) or not isinstance(st, int) or not has("error"):
                    bad.append("%s: on %s the program does not fail with %s (status %s):%s" % (b.where(), name, b.code, st, shown(err or out)))
                elif b.output is not None and out != b.output:
                    bad.append("%s: on %s the program writes another output before it fails:%s\n    where the block says:%s" % (b.where(), name, shown(out), shown(b.output)))
                continue
            if st != 0:
                bad.append("%s: on %s the program ends with status %s:%s" % (b.where(), name, st, shown(err or out))); continue
            warned = [l for l in lines if re.search(r"\bwarning [A-Z]-", l)]
            if b.kind == "program" and warned:
                bad.append("%s: on %s the program draws a warning (mark it warns):%s" % (b.where(), name, shown("\n".join(warned))))
            if b.kind == "warns" and not has("warning"):
                bad.append("%s: on %s the program draws no warning %s:%s" % (b.where(), name, b.code, shown(err)))
            if b.output is not None and out != b.output:
                bad.append("%s: on %s the program writes another output:%s\n    where the block says:%s" % (b.where(), name, shown(out), shown(b.output)))
        return bad
    def style(self, blocks):
        """pa68restyle --check on every ALGOL 68 block but the refused ones"""
        d = os.path.join(self.work, "style"); os.makedirs(d); names = {}
        for k, b in enumerate(x for x in blocks if x.lang == "algol68" and x.kind != "refused"):
            n = os.path.join(d, "block%d.a68" % (k + 1)); names[n] = b
            with open(n, "w") as f: f.write(b.text)
        if not names: return []
        p = run_limited([os.path.join(self.a.tools, "pa68restyle"), "--check"] + sorted(names), self.a.timeout)
        bad = []
        for n, b in names.items():
            if n in p.stdout or n in p.stderr: bad.append("%s: the block is not in the house style (pa68restyle --check)" % b.where())
        if p.returncode not in (0, 1) or (p.returncode == 1 and not bad):
            bad.append("pa68restyle --check ended with status %s:%s" % (p.returncode, (p.stderr or p.stdout)[-400:]))
        return bad

def markdown_files(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs.sort(); out += [os.path.join(root, f) for f in sorted(files) if f.endswith(".md")]
        else: out.append(p)
    return out

def check(a, paths, quiet=False):
    """the failures of the Markdown files given, and the counts of what was judged"""
    bad = []; blocks = []
    for md in markdown_files(paths):
        with open(md) as f: blocks += classify(md, f.read(), bad)
    with tempfile.TemporaryDirectory(prefix="skill-", dir=os.environ.get("TMPDIR")) as work:
        j = Judge(a, work)
        for k, b in enumerate(blocks): b.index = k + 1
        with ThreadPoolExecutor(max_workers=a.jobs) as ex:
            for r in ex.map(j.judge, blocks): bad += r
        bad += j.style(blocks)
        for e in sorted(j.explained, key=lambda e: (e.split(":")[0], int(e.split(":")[1].split()[0]))): print(e)
    counts = {}
    for b in blocks: counts[b.kind] = counts.get(b.kind, 0) + 1
    return bad, counts

SELF = {
    "a program that does not compile": "```algol68 program\nBEGIN print ((undeclared, newline)) END\n```\n```output\n\n```\n",
    "an output that differs": "```algol68 program\nBEGIN print ((\"one\", newline)) END\n```\n```output\ntwo\n```\n",
    "a fragment marked as a program": "```algol68 program\n(x > 0 | positives | negatives) +:= 1\n```\n```output\n\n```\n",
    "a refusal that is accepted": "```algol68 refused E-SYN-35\nBEGIN print ((\"fine\", newline)) END\n```\n",
    "a failure that does not happen": "```algol68 fails F-bounds\nBEGIN [1 : 2] INT a := (1, 2); print ((whole (a[2], 0), newline)) END\n```\n",
    "a warning that is not given": "```algol68 warns W-separator\nBEGIN print ((\"fine\", newline)) END\n```\n```output\nfine\n```\n",
    "an unmarked block": "```algol68\nBEGIN SKIP END\n```\n",
    "an output behind nothing": "Text.\n\n```output\nfine\n```\n",
    "a program without its output": "```algol68 program\nBEGIN print ((\"fine\", newline)) END\n```\n",
    "a style fault": "```algol68 program\nBEGIN INT max value = 3; print ((whole (max value, 0), newline)) END\n```\n```output\n3\n```\n",
    "a style fault in a fragment": "```algol68 fragment\nINT max value = 3\n```\n",
    "ALGOL 68 under another name": "```a68 program\nBEGIN prnt ((\"fine\", newline)) END\n```\n```output\nfine\n```\n",
    "a block that names no language": "~~~\nBEGIN prnt ((\"fine\", newline)) END\n~~~\n",
    "a program that draws a warning": "```algol68 program\nBEGIN print ((\"fine\", newline)); END\n```\n```output\nfine\n```\n",
    "a command that fails": "```sh run\n\"$PA68\"/pa68nc missing.a68 -o missing\n```\n",
    "a command that fails inside a pipe": "```sh run\n\"$PA68\"/pa68run missing.a68 | cat\n```\n",
    "a module that is not beside the program": "```algol68 program\nACCESS Absent BEGIN print ((\"fine\", newline)) END\n```\n```output\nfine\n```\n",
    "a program that the reference interpreter alone ends": "```algol68 program\nBEGIN INT k := max_int; k +:= 1; print ((k < 0, newline)) END\n```\n```output\nT\n```\n",
    "a program whose output the native engine alone changes": "```algol68 program gnu\nBEGIN print ((argv (1), newline)) END\n```\n```output\nexample.a68\n```\n",
}
GOOD = ("A module and a program that finds it by its name, a refusal, a failure, a warning, a fragment, commands.\n\n"
        "  ```algol68 module counter.a68\n  MODULE Counter = DEF INT n := 0; PUB PROC bump = INT: n +:= 1 FED\n  ```\n\n"
        "  ```algol68 program twice.a68\n  ACCESS Counter BEGIN bump; print ((whole (bump, 0), newline)) END\n  ```\n  ```output\n  2\n  ```\n\n"
        "```algol68 refused E-LEX-105\nBEGIN print (\"it's\") END\n```\n\n"
        "```algol68 fails F-integral-overflow --check=overflow\nBEGIN INT k := max_int; print ((\"before\", newline)); k +:= 1 END\n```\n```output\nbefore\n```\n\n"
        "```algol68 warns W-separator\nBEGIN print ((\"fine\", newline)); END\n```\n```output\nfine\n```\n\n"
        "```algol68 fragment\nCASE k IN first, second OUT other ESAC\n```\n\n"
        "```sh run\n\"$PA68\"/pa68nc twice.a68 -o twice && ./twice\n```\n```output\n2\n```\n\n"
        "```sh fragment\npa68nc FILE -o PROGRAM\n```\n")

def self_test(a):
    """the tool on texts made to fail and on one that must pass"""
    wrong = []; explain, a.explain = a.explain, False
    with tempfile.TemporaryDirectory(prefix="skill-self-", dir=os.environ.get("TMPDIR")) as d:
        for name, text in sorted(SELF.items()):
            md = os.path.join(d, re.sub(r"\W+", "_", name) + ".md")
            with open(md, "w") as f: f.write(text)
            bad, _ = check(a, [md])
            if not bad: wrong.append("the tool finds nothing wrong with " + name)
        md = os.path.join(d, "good.md")
        with open(md, "w") as f: f.write(GOOD)
        bad, counts = check(a, [md])
        if bad: wrong.append("the tool finds faults in a text without any:\n  " + "\n  ".join(bad))
        if counts != {"module": 1, "program": 1, "refused": 1, "fails": 1, "warns": 1, "fragment": 2, "run": 1}:
            wrong.append("the tool counts the blocks of the good text as %s" % counts)
        # --every-engine: a text that every engine writes is taken, and each engine beyond the two is told when it alone is made to write another
        every = os.path.join(d, "every.md"); made_wrong = 0
        with open(every, "w") as f: f.write("```algol68 program every.a68\nBEGIN print ((\"fine\", newline)) END\n```\n```output\nfine\n```\n")
        b = argparse.Namespace(**dict(vars(a), every_engine=[every])); bad, _ = check(b, [every])
        if bad: wrong.append("the tool finds faults with every engine in a text without any:\n  " + "\n  ".join(bad))
        for name, tool, more in Judge(a, d).all_engines[2:]:
            b.tools = os.path.join(d, re.sub(r"\W+", "_", name)); os.mkdir(b.tools); made_wrong += 1
            for f in ("pa68run", "pa68nrun", "pa68crun", "pa68jrun", "pa68i", "pa68restyle"): os.symlink(os.path.join(a.tools, f), os.path.join(b.tools, f))
            own = os.path.join(b.tools, os.path.basename(tool)); os.remove(own)
            with open(own, "w") as f:
                f.write("#!/bin/bash\nopt=0; for w; do [ \"$w\" = --opt ] && opt=1; done\n[ $opt = %d ] && { echo wrong; exit 0; }\nexec '%s' \"$@\"\n" % (more == ["--opt"], tool))
            os.chmod(own, 0o755); bad, _ = check(b, [every])
            if len(bad) != 1 or "on %s the program writes another output" % name not in bad[0]: wrong.append("%s writes another text, and the tool says %s" % (name, bad))
    a.explain = explain
    print("skill-check self-test: %d texts made to fail and one that passes, %d engines made wrong, %d wrong" % (len(SELF), made_wrong, len(wrong)))
    for w in wrong: print("SKILL SELF-TEST FAIL " + w)
    return not wrong

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tools", required=True, help="the directory of pa68run, pa68nrun, pa68restyle and the wrappers")
    ap.add_argument("--standard", required=True, help="the standard prelude")
    ap.add_argument("--gnu-prelude", default=None, help="the GNU compatibility prelude, for $GNU_PRELUDE")
    ap.add_argument("--every-engine", action="append", default=[], metavar="FILE", help="a Markdown file among the paths whose programs run on every engine")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--explain", action="store_true", help="the status and the diagnostics of every block run, as each engine gave them")
    ap.add_argument("paths", nargs="*")
    a = ap.parse_args()
    a.tools, a.standard = os.path.abspath(a.tools), os.path.abspath(a.standard)
    if a.gnu_prelude: a.gnu_prelude = os.path.abspath(a.gnu_prelude)
    ok = True
    missing = [f for f in a.every_engine if f not in markdown_files(a.paths)]
    if missing: ap.error("--every-engine names %s, which is not among the files to check" % ", ".join(missing))
    if a.self_test and not a.gnu_prelude: ap.error("--self-test needs --gnu-prelude")
    if a.self_test: ok = self_test(a)
    if a.paths:
        bad, counts = check(a, a.paths)
        print("skill-check: %s; %d failures" % (", ".join("%d %s" % (n, k) for k, n in sorted(counts.items())), len(bad)))
        for b in bad: print("SKILL FAIL " + b)
        ok = ok and not bad
    report_flakes()
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
