#!/usr/bin/env python3
"""options-check.py --build BUILD --doc doc/options.md

The overview of the switches (doc/options.md, X92) against the drivers, both ways:

  1. which tool takes which switch: the two tables of the document whose first column is headed "Switch" against the
     option tables of src/driver (an entry `("--name", opt_flag | opt_value | opt_prefix, ...)` of a tool that reads
     its arguments through parse_options, which also gives it -I, -L and --version; a comparison `= "--name"` or
     `= "-o"` in a tool of the bootstrap base, which answers --version through answer_version);
  2. the names of the checks (parse_checks in src/syntax/compilation.a68) against the table headed "Check";
  3. the tuning items (tune_cpu in src/backend/targets.a68) against the table headed "Item", and the processors and
     targets the compiler knows (known_cpu_names, known_target_names) against the document's text;
  4. the command lines of the document's last block, run as they stand in a directory of their own, in their order
     (the build and the prelude put in the place of `../build/` and `rt/`): each must end with status 0, and a line
     that runs a program must write something.

A switch a driver takes and the document lacks, or the other way round, is a failure that names both."""
import argparse, os, re, shutil, sys, tempfile
from limited import run_limited, tool_crashed, flake, report_flakes

def tables(text):
    """the tables of a Markdown text: for each the cells of its head and its rows"""
    out = []; rows = None
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if rows is None: rows = [cells]
            elif not all(re.fullmatch(r":?-+:?", c) for c in cells): rows.append(cells)
        elif rows is not None: out.append(rows); rows = None
    return out

def names_in(cell):
    """the switches a cell of the first column names: `--cpu=NAME` is --cpu=, `-I DIR`, `-L DIR` are -I and -L"""
    return [re.match(r"-{1,2}[A-Za-z][a-z-]*=?", c).group(0) for c in re.findall(r"`([^`]+)`", cell) if re.match(r"-{1,2}[A-Za-z]", c)]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--doc", required=True)
    a = ap.parse_args()
    repo = os.path.dirname(os.path.dirname(os.path.abspath(a.doc))); text = open(a.doc).read(); bad = []
    def read(p): return open(os.path.join(repo, p)).read()

    # ---- 1. the switches of the tools ----
    takes = {}
    for f in sorted(os.listdir(os.path.join(repo, "src/driver"))):
        if not f.startswith("pa68") or not f.endswith(".a68"): continue
        s = read("src/driver/" + f); tool = f[:-4]
        if "parse_options (" in s:
            takes[tool] = set(re.findall(r'\("(-{1,2}[a-z-]+=?)", opt_(?:flag|value|prefix)', s)) | {"-I", "-L", "--version"}
        else:
            takes[tool] = set(re.findall(r'= "(-{1,2}[a-z-]+)"', s)) | ({"--version"} if "answer_version (" in s else set())
    said = {}
    for t in tables(text):
        if t[0][0] != "Switch": continue
        for tool in t[0][1:]: said.setdefault(tool, set())
        for row in t[1:]:
            if len(row) != len(t[0]): bad.append("the table of switches: the row of %s has %d cells, its head %d" % (row[0], len(row), len(t[0])))
            for tool, mark in zip(t[0][1:], row[1:]):
                if mark == "x": said[tool].update(names_in(row[0]))
                elif mark != "": bad.append("the table of switches: a cell of %s for %s holds %r (x or nothing)" % (row[0], tool, mark))
    for tool in sorted(set(takes) | set(said)):
        have, doc = takes.get(tool), said.get(tool)
        if have is None: bad.append("the document has a column for %s, which is no driver of src/driver" % tool); continue
        if doc is None: bad.append("the driver %s has no column in the document's tables of switches" % tool); continue
        for n in sorted(have - doc): bad.append("%s takes %s, and the document does not say so" % (tool, n))
        for n in sorted(doc - have): bad.append("the document gives %s the switch %s, which its driver does not take" % (tool, n))

    # ---- 2., 3. the names behind --check and --tune, the processors and targets ----
    def listed(head):
        got = set()
        for t in tables(text):
            if t[0][0] == head:
                for row in t[1:]: got.update(re.sub(r"=.*", "", c) for c in re.findall(r"`([^`]+)`", row[0]))
        return got
    comp = read("src/syntax/compilation.a68"); checks = set(re.findall(r'name = "([a-z]+)"', comp[comp.index("PUB PROC parse_checks"):comp.index("PUB PROC apply_pragmats")]))
    targ = read("src/backend/targets.a68"); items = set(re.findall(r'key = "([a-z-]+)"', targ[targ.index("PUB PROC tune_cpu"):]))
    for what, have, doc in (("check", checks, listed("Check")), ("tuning item", items, listed("Item"))):
        if not have: bad.append("no %s is found in the source: this tool reads it the wrong way" % what)
        for n in sorted(have - doc): bad.append("the %s %s is taken, and the document's table does not name it" % (what, n))
        for n in sorted(doc - have): bad.append("the document's table names the %s %s, which is not taken" % (what, n))
    for routine in ("known_cpu_names", "known_target_names"):
        m = re.search(r'PUB PROC %s = STRING: "([^"]+)"' % routine, targ)
        if not m: bad.append("%s is not found in src/backend/targets.a68" % routine); continue
        for n in m.group(1).split():
            if "`%s`" % n not in text: bad.append("the compiler knows %s (%s), and the document does not name it" % (n, routine))

    # ---- 4. the document's command lines ----
    block = re.search(r"The lines of this block are run by `make check-options`[^`]*```\n(.*?)```", text, re.S)
    lines = [l for l in (block.group(1).splitlines() if block else []) if l.strip()]
    if len(lines) < 5: bad.append("the document's block of command lines is not found (behind \"The lines of this block are run by `make check-options`\")")
    scratch = tempfile.mkdtemp(prefix="options-"); ran = 0
    try:
        for line in lines:
            typed = line.replace("../build/", os.path.abspath(a.build) + "/").replace(" rt/", " " + repo + "/rt/")
            cmd = ["bash", "-c", typed]; kw = dict(cwd=scratch, env=dict(os.environ, TMPDIR=scratch))
            p = run_limited(cmd, 600, **kw)
            if tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None): flake(line[:60], p.stderr); p = run_limited(cmd, 600, **kw)
            ran += 1
            runs = re.search(r"pa68[a-z]*run |(?:^|\s)\./|--version|--count", line)   # (a line that runs a program or asks a tool for a line)
            if p.returncode != 0 or (runs and not (p.stdout + p.stderr).strip()):
                bad.append("the line `%s`: status %s, output %r %s" % (line, p.returncode, p.stdout[:80], p.stderr.strip()[:200]))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    report_flakes()
    for b in bad: print("OPTIONS FAIL " + b)
    print("options: %d tools with %d switches, %d checks, %d tuning items, %d command lines of %s: %d failures"
          % (len(takes), sum(len(v) for v in takes.values()), len(checks), len(items), ran, os.path.basename(a.doc), len(bad)))
    return 1 if bad else 0

sys.exit(main())
