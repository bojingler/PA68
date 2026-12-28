#!/usr/bin/env python3
"""options-check.py --build BUILD --doc doc/options.md

The overview of the switches (doc/options.md, X92) against the drivers, both ways:

  1. which tool takes which switch: the two tables of the document whose first column is headed "Switch" against the
     option tables of src/driver (an entry `("--name", opt_flag | opt_value | opt_prefix, ...)` of a tool that reads
     its arguments through parse_options, which also gives it -I, -L, --report, --point, --fold-sizes, --version and --help; a comparison
     `= "--name"` or `= "-o"` in a tool of the bootstrap base, which answers --version and --help through
     answer_version and answer_help; a lone -- ends the switches everywhere and is none);
  2. the names of the checks (parse_checks in src/syntax/compilation.a68) against the table headed "Check";
  3. the tuning items (tune_cpu in src/backend/targets.a68) against the table headed "Item", and the processors and
     targets the compiler knows (known_cpu_names, known_target_names) against the document's text;
  4. the command lines of the document's last block, run as they stand in a directory of their own, in their order
     (the build and the prelude put in the place of `../build/` and `rt/`): each must end with status 0, and a line
     that runs a program must write something;
  5. what every tool answers and refuses (X93), on the programs of the build and the wrappers: --help (status 0, the
     standard output begins "Usage: TOOL " and names every switch the tool takes), an argument written as a switch
     that is none (status 2, one line on the standard error that names it), a value switch without its value,
     the same argument behind a lone -- (a file), two programs for the compiler, no file for a tool that dumps,
     such arguments behind an engine's program (the program's own), --version behind another switch; and of
     the wrappers' own switches (X94): -o and -L without a value, -o given to a wrapper that runs the program, a
     wrapper given nothing, the program's file behind a lone -- (the program is made, and runs).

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
            takes[tool] = set(re.findall(r'\("(-{1,2}[a-z-]+=?)", opt_(?:flag|value|prefix)', s)) | {"-I", "-L", "--report", "--point", "--fold-sizes", "--version", "--help"}
        else:
            takes[tool] = (set(re.findall(r'= "(-{1,2}[a-z-]+)"', s)) - {"--"}) | ({"--version"} if "answer_version (" in s else set()) \
                          | ({"--help"} if "answer_help (" in s else set())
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
    block = re.search(r"Each line of this block runs as it stands[^`]*```[a-z ]*\n(.*?)```", text, re.S)
    lines = [l for l in (block.group(1).splitlines() if block else []) if l.strip()]
    if len(lines) < 5: bad.append("the document's block of command lines is not found (behind \"Each line of this block runs as it stands\")")
    scratch = tempfile.mkdtemp(prefix="options-"); ran = 0
    try:
        for line in lines:
            typed = line.replace("../build/", os.path.abspath(a.build) + "/").replace(" rt/", " " + repo + "/rt/")
            cmd = ["bash", "-c", typed]; kw = dict(cwd=scratch, env=dict(os.environ, TMPDIR=scratch))
            p = run_limited(cmd, 600, **kw)
            if tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None): flake(line[:60], p.stderr); p = run_limited(cmd, 600, **kw)
            ran += 1
            runs = re.search(r"pa68[a-z]*run |(?:^|\s)\./|--version|--count|--help", line)   # (a line that runs a program or asks a tool for a line)
            if p.returncode != 0 or (runs and not (p.stdout + p.stderr).strip()):
                bad.append("the line `%s`: status %s, output %r %s" % (line, p.returncode, p.stdout[:80], p.stderr.strip()[:200]))

        # ---- 5. what every tool answers and refuses ----
        s0 = os.path.join(os.path.abspath(a.build), "stage0"); prelude = os.path.join(repo, "rt/prelude/standard.a68"); asked = 0
        open(os.path.join(scratch, "probe.a68"), "w").write("BEGIN print ((whole (6 * 7, 0), newline)) END\n")
        def ask(tool, *args):
            nonlocal asked
            asked += 1
            return run_limited([os.path.join(s0, tool)] + list(args), 300, cwd=scratch, env=dict(os.environ, TMPDIR=scratch))
        def refused(p, word): return p.returncode == 2 and p.stdout == "" and len(p.stderr.strip().splitlines()) == 1 and word in p.stderr
        behind = {"pa68nc": "pa68c", "pa68cc": "pa68c", "pa68nrun": "pa68c", "pa68crun": "pa68c", "pa68jrun": "pa68i"}
        valued = {"pa68c": "-o", "pa68run": "--prelude", "pa68i": "--prelude", "pa68ir": "--prelude", "pa68effects": "--prelude", "pa68scope": "--prelude",
                  "pa68coerce": "--prelude", "pa68ident": "--prelude", "pa68modes": "--prelude", "pa68parse": "-I", "pa68skel": "-L",
                  "pa68restyle": "--modes", "pa68neutralize": "-o"}
        for tool in sorted(takes) + sorted(behind):
            p = ask(tool, "--help")
            listed = p.stdout.split("Switches:", 1)[-1] if "Switches:" in p.stdout else ""   # (the list: the usage line above it names no switch)
            lacks = [n for n in sorted(takes[behind.get(tool, tool)]) if n not in listed]
            if p.returncode != 0 or p.stderr != "" or not p.stdout.startswith("Usage: %s " % tool) or lacks:
                bad.append("%s --help: status %s, %r ...%s%s" % (tool, p.returncode, p.stdout[:50], "; it does not name " + ", ".join(lacks) if lacks else "", "; on the standard error: " + p.stderr[:80] if p.stderr else ""))
            for word in ("--frobnicate", "-x"):
                p = ask(tool, word)
                if not refused(p, "unknown switch " + word): bad.append("%s %s: status %s, %r %r (status 2 and one line that names it are expected)" % (tool, word, p.returncode, p.stdout[:40], p.stderr[:120]))
            p = ask(tool, "--", "--frobnicate") if tool != "pa68c" else ask(tool, "-o", "probe.c", "--", "--frobnicate")
            if "cannot open --frobnicate" not in p.stderr or p.returncode == 0: bad.append("%s -- --frobnicate: status %s, %r (a file that cannot be opened is expected)" % (tool, p.returncode, p.stderr[:120]))
            p = ask(tool, "-")
            if "unknown switch" in p.stderr or p.returncode == 0: bad.append("%s -: status %s, %r (a lone dash is a name, no switch)" % (tool, p.returncode, p.stderr[:120]))
        for tool, switch in sorted(valued.items()):
            p = ask(tool, switch)
            if not refused(p, "the switch %s needs a value" % switch): bad.append("%s %s: status %s, %r (status 2 and \"needs a value\" are expected)" % (tool, switch, p.returncode, p.stderr[:120]))
        # (X175) a switch that carries its value behind = (--ir-listing=FILE, --cpu=NAME) needs a value where it stands without
        # the =, in every tool that reads its arguments through parse_options; the listing's switch needs one behind the = too
        for tool in sorted(takes):
            s = read("src/driver/%s.a68" % tool)
            if "parse_options (" not in s: continue
            for name in re.findall(r'\("(-{1,2}[a-z-]+)=", opt_prefix', s):
                p = ask(tool, name)
                if not refused(p, "the switch %s needs a value" % name): bad.append("%s %s: status %s, %r (status 2 and \"needs a value\" are expected)" % (tool, name, p.returncode, p.stderr[:120]))
        # (X280g) so do a processor and a list of tuning items, and no item is empty; an empty list of devices is none, as an empty PA68_VEC is
        for tool in ("pa68c", "pa68run", "pa68ir"):
            tail = ["-o", "probe.c"] if tool == "pa68c" else []
            for word, want in (("--cpu=", "the switch --cpu= needs a value"), ("--tune=", "the switch --tune= needs a value"), ("--tune=,", "unknown tuning item"),
                               ("--tune=inline-budget=40,", "unknown tuning item"), ("--tune=,inline-budget=40", "unknown tuning item"), ("--vec=", "")):
                if word == "--vec=" and tool == "pa68ir": continue
                p = ask(tool, word, "--standard", prelude, "probe.a68", *tail)
                if (not refused(p, want)) if want else p.returncode != 0:
                    bad.append("%s %s: status %s, %r (%s expected)" % (tool, word, p.returncode, p.stderr[:120], "status 2 and %r are" % want if want else "status 0 is"))
        p = ask("pa68c", "--standard", prelude, "--ir-listing=", "-o", "probe.s", "probe.a68")
        if not refused(p, "the switch --ir-listing= needs a value") or os.path.exists(os.path.join(scratch, "probe.s")):
            bad.append("pa68c --ir-listing= with no file: status %s, %r (status 2, \"needs a value\" and no text are expected)" % (p.returncode, p.stderr[:120]))
        p = ask("pa68c", "--standard", prelude, "--ir-listing=probe.s", "-o", "probe.s", "probe.a68")
        if not refused(p, "--ir-listing and -o name one file") or os.path.exists(os.path.join(scratch, "probe.s")):
            bad.append("pa68c --ir-listing=probe.s -o probe.s: status %s, %r (status 2, one line and no text are expected)" % (p.returncode, p.stderr[:120]))
        # (X172c) pa68devices, a C tool beside the drivers: its help names its switches, and it refuses as they do
        p = ask("pa68devices", "--help")
        listed = p.stdout.split("Switches:", 1)[-1] if "Switches:" in p.stdout else ""
        lacks = [n for n in ("--measure", "--uuid", "--limit", "--show", "--verify", "--set", "--help", "--version", "--") if n not in listed]
        if p.returncode != 0 or p.stderr != "" or not p.stdout.startswith("Usage: pa68devices ") or lacks:
            bad.append("pa68devices --help: status %s, %r%s" % (p.returncode, p.stdout[:50], "; it does not name " + ", ".join(lacks) if lacks else ""))
        for word in ("--frobnicate", "-x"):
            p = ask("pa68devices", word)
            if not refused(p, "unknown switch " + word): bad.append("pa68devices %s: status %s, %r %r (status 2 and one line that names it are expected)" % (word, p.returncode, p.stdout[:40], p.stderr[:120]))
        p = ask("pa68devices", "--show")
        if not refused(p, "the switch --show needs a value"): bad.append("pa68devices --show: status %s, %r (status 2 and \"needs a value\" are expected)" % (p.returncode, p.stderr[:120]))
        p = ask("pa68devices", "--measure", "x", "--version")
        if p.returncode != 0 or not p.stdout.startswith("pa68devices (PA/68) "): bad.append("pa68devices --version behind a switch: status %s, %r" % (p.returncode, p.stdout[:60]))
        for tool in ("pa68nc", "pa68crun"):
            p = ask(tool, "--opt", "--help")
            if p.returncode != 0 or not p.stdout.startswith("Usage: %s " % tool): bad.append("%s --opt --help: status %s, %r" % (tool, p.returncode, p.stdout[:50]))
        # the wrappers' own switches (X94); behind the program's file a run wrapper's words are the program's (X143)
        for tool in ("pa68nc", "pa68cc", "pa68nrun", "pa68crun"):
            p = ask(tool)
            if not refused(p, "usage: %s " % tool): bad.append("%s without an argument: status %s, %r (its own usage line and status 2 are expected)" % (tool, p.returncode, p.stderr[:160]))
            for switch in (("-o", "-L") if tool in ("pa68nc", "pa68cc") else ("-L",)):
                p = ask(tool, "--standard", prelude, "probe.a68", switch) if tool in ("pa68nc", "pa68cc") else ask(tool, "--standard", prelude, switch)
                if not refused(p, "the switch %s needs a value" % switch): bad.append("%s %s last: status %s, %r (status 2 and \"needs a value\" are expected)" % (tool, switch, p.returncode, p.stderr[:160]))
        # (X268) the record of a file: a switch of the wrappers that make one, their first word, with one file; no other tool has it
        for tool in sorted(takes) + sorted(behind):
            p = ask(tool, "--pa68-record") if tool in ("pa68nc", "pa68cc") else ask(tool, "--pa68-record", "probe.a68")
            want = "the switch --pa68-record takes one object, interface or program" if tool in ("pa68nc", "pa68cc") else "unknown switch --pa68-record"
            if not refused(p, want): bad.append("%s --pa68-record: status %s, %r %r (status 2 and one line, %s, are expected)" % (tool, p.returncode, p.stdout[:40], p.stderr[:160], want))
        # (X143) every engine that runs a program hands it the words behind its file, switches of its own among them
        gnu = os.path.join(repo, "rt/prelude/ga68compat.a68")
        open(os.path.join(scratch, "words.a68"), "w").write('BEGIN FOR i FROM 2 TO argc DO puts ("[" + argv (i) + "]" + REPR 10) OD;\n'
                                                           '  puts ("library path " + getenv ("LD_LIBRARY_PATH") + REPR 10) END\n')
        for tool in ("pa68run", "pa68jrun", "pa68nrun", "pa68crun"):
            p = ask(tool, "--gnu", "--standard", prelude, "--standard", gnu, "words.a68", "one", "-o", "--help", "-L", "two words")
            lines = p.stdout.splitlines()
            if p.returncode != 0 or lines[:-1] != ["[one]", "[-o]", "[--help]", "[-L]", "[two words]"] or not lines[-1:] or "two words" in lines[-1]:
                bad.append("%s words.a68 one -o --help -L 'two words': status %s, %r %r (the program prints its five arguments, and no -L of them is a library directory)" % (tool, p.returncode, p.stdout[:80], p.stderr[:160]))
        for tool in ("pa68nrun", "pa68crun"):   # (a lone dash is a name, the file, as the compiler takes it: X93)
            p = ask(tool, "-", "words.a68")
            if p.returncode != 2 or "cannot open -" not in p.stderr: bad.append("%s - words.a68: status %s, %r (the dash is the file, which cannot be opened)" % (tool, p.returncode, p.stderr[:160]))
        for tool in ("pa68nrun", "pa68crun"):
            p = ask(tool, "--gnu", "--standard", prelude, "--standard", gnu, "--", "words.a68", "--", "-")
            if p.returncode != 0 or p.stdout.splitlines()[:-1] != ["[--]", "[-]"]:
                bad.append("%s -- words.a68 -- -: status %s, %r %r (behind the file a lone -- and a dash are the program's)" % (tool, p.returncode, p.stdout[:80], p.stderr[:160]))
        # the run wrappers' list of the switches that take a value is the compiler's (its opt_value switches, -I, -L)
        values = set(re.findall(r'\("(-{1,2}[a-z-]+)", opt_value', read("src/driver/pa68c.a68"))) | {"-I", "-L"}
        for w in ("pa68nrun", "pa68crun"):
            m = re.search(r"^ +([-a-zA-Z|]+)\) i=\$\(\(i \+ 2\)\);;", read("tools/%s.in" % w), re.M)
            if not m or set(m.group(1).split("|")) != values:
                bad.append("tools/%s.in takes %s as the switches with a value, the compiler %s" % (w, m.group(1) if m else "nothing", "|".join(sorted(values))))
            p = ask(tool, "--", "-o")
            if "cannot open -o" not in p.stderr or p.returncode != 2: bad.append("%s -- -o: status %s, %r (behind a lone -- it is a file that cannot be opened: status 2)" % (tool, p.returncode, p.stderr[:160]))
        for tool in ("pa68nrun", "pa68crun"):
            p = ask(tool, "-o", "probe.kept", "--standard", prelude, "probe.a68")
            if not refused(p, "the switch -o is not taken") or os.path.exists(os.path.join(scratch, "probe.kept")):
                bad.append("%s -o probe.kept probe.a68: status %s, %r %r (the wrapper runs and removes the program: -o is refused)" % (tool, p.returncode, p.stdout[:40], p.stderr[:160]))
            p = ask(tool, "--standard", prelude, "--", "probe.a68")
            if p.returncode != 0 or p.stdout != "42\n": bad.append("%s -- probe.a68: status %s, %r %r (the program runs)" % (tool, p.returncode, p.stdout[:40], p.stderr[:160]))
        # (X193) a run wrapper leaves nothing in its TMPDIR: a program that runs, one refused, one that fails, a refused
        # command line, each with a TMPDIR of its own (pa68crun left the program's object, 2 MB a run, since M3c)
        open(os.path.join(scratch, "refused.a68"), "w").write("BEGIN INT x := ; SKIP END\n")
        open(os.path.join(scratch, "fails.a68"), "w").write("BEGIN [1 : 2] INT a := (1, 2); INT i := 3; print (a[i]) END\n")
        for tool in ("pa68nrun", "pa68crun", "pa68jrun"):
            for prog, want in (("probe.a68", 0), ("refused.a68", 3), ("fails.a68", 1), ("-q", 2)):
                own = tempfile.mkdtemp(prefix="tmpdir-", dir=scratch)
                args = ["--standard", prelude, prog] if prog != "-q" else ["-q", "probe.a68"]
                asked += 1
                p = run_limited([os.path.join(s0, tool)] + args, 300, cwd=scratch, env=dict(os.environ, TMPDIR=own))
                left = sorted(os.listdir(own))
                if p.returncode != want or left:
                    bad.append("%s %s: status %s (%s expected), left in its TMPDIR: %s" % (tool, prog, p.returncode, want, ", ".join(left) or "nothing"))
                shutil.rmtree(own, ignore_errors=True)
        for tool in ("pa68nc", "pa68cc"):
            made = os.path.join(scratch, "probe." + tool)
            p = ask(tool, "-o", made, "--standard", prelude, "--", "probe.a68")
            q = run_limited([made], 60, cwd=scratch, env=dict(os.environ, TMPDIR=scratch)) if p.returncode == 0 and os.path.exists(made) else None
            if q is None or q.returncode != 0 or q.stdout != "42\n":
                bad.append("%s -o PROGRAM -- probe.a68: status %s, %r (the program is made and runs)" % (tool, p.returncode, p.stderr[:160]))
        p = ask("pa68c", "--standard", prelude, "probe.a68", "probe.a68", "-o", "probe.c")
        if not refused(p, "one program a compilation"): bad.append("pa68c with two programs: status %s, %r" % (p.returncode, p.stderr[:120]))
        for tool in ("pa68ir", "pa68effects", "pa68scope", "pa68coerce", "pa68ident", "pa68modes", "pa68parse", "pa68skel", "pa68lex", "pa68restyle", "pa68neutralize"):
            p = ask(tool)
            if p.returncode != 2 or not p.stderr.startswith("usage: %s" % tool): bad.append("%s without a file: status %s, %r (its usage line and status 2 are expected)" % (tool, p.returncode, p.stderr[:80]))
        for tool in ("pa68run", "pa68i", "pa68jrun"):
            p = ask(tool, "--standard", prelude, "probe.a68", "--frobnicate", "-x", "--help")
            if p.returncode != 0 or p.stdout != "42\n": bad.append("%s with arguments of the program: status %s, %r %r (they are the program's own)" % (tool, p.returncode, p.stdout[:40], p.stderr[:120]))
        # (D78) the names that switched nothing are refused as any name a tool does not know; (X280g) so is a list without a name, or with a comma that has none beside it
        for tool in ("pa68c", "pa68run", "pa68i"):
            for names in ("nil", "scope", "undefined", "isolation", "assert", "no-assert", "bounds,nil", "", ",", "bounds,", ",bounds"):
                tail = ["-o", "probe.c"] if tool == "pa68c" else []
                p = ask(tool, "--check=" + names, "--standard", prelude, "probe.a68", *tail)
                if not refused(p, "unknown check in --check=" + names):
                    bad.append("%s --check=%s: status %s, %r %r (status 2 and one line, the unknown check, are expected)" % (tool, names, p.returncode, p.stdout[:40], p.stderr[:120]))
        # (X155) the profile: the compiler records the Report profile behind the link lines, and only where it is asked;
        # a session, which reads its inputs as modules, refuses it, a program FILE is read in it
        for native, made, mark in ((False, "probe_r.c", "/* pa68 profile: report */"), (True, "probe_r.s", "# pa68 profile: report")):
            for report in (True, False):
                p = ask("pa68c", *(["--report"] if report else []), "--standard", prelude, "--native" if native else "--opt", "probe.a68", "-o", made)
                head = open(os.path.join(scratch, made)).read().splitlines()[:1] if p.returncode == 0 and os.path.exists(os.path.join(scratch, made)) else None
                if head is None or (head == [mark]) != report:
                    bad.append("pa68c %s%s: status %s, the head %r (%s)" % ("--report " if report else "", "--native" if native else "", p.returncode, head,
                               "the profile is recorded as its first line" if report else "no profile is recorded"))
        open(os.path.join(scratch, "pure.a68"), "w").write("BEGIN MODE PURE = INT; SKIP END\n"); open(os.path.join(scratch, "pure.map"), "w").write("PURE Pure\n")
        p = ask("pa68restyle", "--report", "--modes", "pure.map", "--stdout", "pure.a68"); q = ask("pa68restyle", "--modes", "pure.map", "--stdout", "pure.a68")
        if "MODE Pure = INT" not in p.stdout or "MODE PURE = INT" not in q.stdout:
            bad.append("pa68restyle with and without --report: %r, %r (in the Report profile PURE is a bold tag, which the map spells Pure)" % (p.stdout[:60], q.stdout[:60]))
        p = ask("pa68i", "--report", "--standard", prelude)
        if not refused(p, "--report reads a program FILE"): bad.append("pa68i --report without a FILE: status %s, %r (refused, status 2)" % (p.returncode, p.stderr[:160]))
        p = ask("pa68i", "--report", "--standard", prelude, "probe.a68")
        if p.returncode != 0 or p.stdout != "42\n": bad.append("pa68i --report probe.a68: status %s, %r %r" % (p.returncode, p.stdout[:40], p.stderr[:120]))
        # (X163) POINT stropping: a session refuses it, a program FILE is read in it; --point with --supper is refused
        open(os.path.join(scratch, "point.a68"), "w").write(".BEGIN print ((whole (6 * 7, 0), newline)) .END\n")
        p = ask("pa68i", "--point", "--standard", prelude)
        if not refused(p, "--point reads a program FILE"): bad.append("pa68i --point without a FILE: status %s, %r (refused, status 2)" % (p.returncode, p.stderr[:160]))
        for tool in ("pa68run", "pa68i"):
            p = ask(tool, "--point", "--standard", prelude, "point.a68")
            if p.returncode != 0 or p.stdout != "42\n": bad.append("%s --point point.a68: status %s, %r %r" % (tool, p.returncode, p.stdout[:40], p.stderr[:120]))
        p = ask("pa68c", "--point", "--supper", "--standard", prelude, "point.a68", "-o", "point.c")
        if not refused(p, "--point and --supper are two stroppings"): bad.append("pa68c --point --supper: status %s, %r (refused, status 2)" % (p.returncode, p.stderr[:160]))
        # (X157; spec/observability.md O-3.4) a text that is refused ends every tool with 3, the dumping tools and the
        # neutralizer too, and a file that cannot be read with 2
        open(os.path.join(scratch, "refused.a68"), "w").write('BEGIN print (("not closed)) END\n')
        for tool in ("pa68c", "pa68run", "pa68ir", "pa68effects", "pa68scope", "pa68coerce", "pa68ident", "pa68modes", "pa68parse", "pa68skel", "pa68lex", "pa68neutralize"):
            std = [] if tool in ("pa68parse", "pa68skel", "pa68lex", "pa68neutralize") else ["--standard", prelude]
            tail = ["-o", "refused.out"] if tool in ("pa68c", "pa68neutralize") else []
            for text, want in (("refused.a68", 3), ("no_such_file.a68", 2)):
                p = ask(tool, *std, text, *tail)
                if p.returncode != want: bad.append("%s %s: status %s (%d is expected) %r" % (tool, text, p.returncode, want, p.stderr[:120]))
        p = ask("pa68lex", "--count", "--version")
        if p.returncode != 0 or not p.stdout.startswith("pa68lex (PA/68) "): bad.append("pa68lex --count --version: status %s, %r" % (p.returncode, p.stdout[:60]))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    report_flakes()
    for b in bad: print("OPTIONS FAIL " + b)
    print("options: %d tools with %d switches, %d checks, %d tuning items, %d command lines of %s, %d questions to the tools: %d failures"
          % (len(takes), sum(len(v) for v in takes.values()), len(checks), len(items), ran, os.path.basename(a.doc), asked, len(bad)))
    return 1 if bad else 0

sys.exit(main())
