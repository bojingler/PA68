#!/usr/bin/env python3
"""listing-check.py --build BUILD [--flags "..."] [--gnu-prelude F] [--modules M... --compiler SOURCE...] [--jobs N]
                   [--sample N] [--self-test] FILE...

The IR listing (X175, decision D109; doc/ir/listing.md, "The listing") held against a reading of its rule written apart
from the code that makes it.  For every program FILE, as the lowering made its IR and after the optimiser, the compiler
is run as a user runs it (pa68c --native [--opt] --ir-listing=L -o S FILE) and the dump tool beside it (pa68ir [--opt]
FILE, pa68ir [--opt] --source FILE).  The places of the instructions are taken from what the native emitter writes
(the comment "# %I op ... at FILE:LINE:COLUMN" before every instruction it compiles, under "# routine N:"), not from
the listing's code.  Then:

  R0. A compilation that is refused writes no listing; one that succeeds writes one, and that is what pa68ir --source
      prints for the same program.
  R1. The listing without its source lines, comments and empty lines is the dump: the same routines and instructions,
      the same text, in the same order (so every instruction stands in it once).
  R2. A source line shown for the second time or later is marked "again", the first time not.
  R3. An instruction the emitter gives a place stands under the line of that place: the last source line shown before
      it in its routine is that file's line.
  R4. No line of a forward run is missing: a line shown in a routine behind the furthest line of its file and of its
      text (its own, or "from routine N") shown in that routine before is the next code line behind that one; a line
      that is not behind it is shown alone, before an instruction, and never again inside a run; a
      Markdown document's prose lines (outside its fenced code blocks: D25) are never shown.  The text of a shown
      line is the file's line, the line numbers of a file are padded to one width, so that the texts stand in a column.
  R5. A line is marked "from routine N" where the optimiser put there what routine N's text made: N is a routine of the
      compilation before the optimiser and neither the routine listed nor, for a copy of a routine (X84, X90,
      "copied from"), the routine it copies; and an instruction under the mark has its place (file, line and column of
      its token) where routine N had an instruction before the optimiser (the native text of the plain compilation;
      judged where N was compiled there).  An instruction under an unmarked line has its place where the routine listed
      (or the routine it copies) had one before the optimiser, or none did, or two routines or more did (a unit
      lowered in several routines).
  R6. Every routine the emitter compiles (the compilation needs it, X78) that the dump does not show has a summary
      line "# routine N ...: K instructions", K the number of its instructions, and no other routine has one.  (The
      programs here are compiled whole: where a unit is another object's, a module compiled separately or the
      standard environment of a packet compiled for linking, the emitter does not compile its routines and the
      listing still has their lines.)
Every --sample-th case also: the native text is the same with and without the switch, and so is the text through C,
whose listing is the native compilation's.

--compiler SOURCE... adds sources of the compiler, each with the modules of --modules M... (the Makefile's ALL_MODULES)
as its units, or those before it where it is one of them (as the fixpoints give them).

--self-test first plants twelve defects into right listings (tests/ir/listing/loop.a68 as the lowering made its IR,
tests/ir/listing/inline.a68 after the optimiser): a line dropped from a run, a mark "again" taken off or put on, a line
moved below the instruction behind it, a line alone shown twice, an instruction dropped or two swapped, a summary
line dropped, a text changed,
a mark "from routine N" taken off, changed or put on; it fails unless the right listings pass and every planted one
fails by the rule it breaks; and the rules hold for two texts it writes itself, one whose last line has no line end
and one whose lines end in a carriage return and a line end."""
import argparse, os, re, shutil, subprocess, sys, tempfile
import limited
from limited import run_limited, tool_crashed, flake, report_flakes
from concurrent.futures import ThreadPoolExecutor

# ---- the files: their lines, and which of them are code (D25) ----
FILES = {}
def file_lines(name):
    if name not in FILES:
        try: raw = open(name, "rb").read().decode("utf-8", errors="replace")
        except OSError: raw = None
        if raw is None: FILES[name] = None
        else:
            lines = raw.split("\n")
            if raw.endswith("\n"): lines = lines[:-1]
            FILES[name] = (lines, code_lines(name, raw, lines))
    return FILES[name]

FENCE = re.compile(r"^ {0,3}```")
def info_word(line):
    m = re.match(r"^ {0,3}```[ \t\r]*([A-Za-z0-9]*)", line)
    return m.group(1) if m else None
def code_lines(name, raw, lines):
    """1-based truth values: a line of program text.  A Markdown document (its name ends .a68.md, or its first line is
    three backquotes and markdown) has program text only inside the fenced blocks whose first word is none, a68,
    algol68 or pa68; a fence of another word opens a block that is no program up to the next fence; a fence ends
    program text"""
    n = len(lines)
    md = name.endswith(".a68.md") or (n >= 1 and lines[0].rstrip("\r") == "```markdown")
    if not md: return [None] + [True] * n
    code = [None] + [False] * n
    k = 1
    if n >= 1 and info_word(lines[0]) == "markdown": k = 2
    inside = False
    while k <= n:
        fence = FENCE.match(lines[k - 1]) is not None
        if inside:
            if fence: inside = False
            else: code[k] = True
            k += 1
        elif not fence: k += 1
        elif info_word(lines[k - 1]) in ("", "a68", "algol68", "pa68"): inside = True; k += 1
        else:
            k += 1
            while k <= n and not FENCE.match(lines[k - 1]): k += 1
            k += 1
    return code

# ---- the native text: the units, the routines, the place of every instruction ----
def unquote(s):
    out = []; i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            d = s[i + 1]
            if d == "n": out.append("\n"); i += 2; continue
            if d in "01234567":
                m = re.match(r"[0-7]{1,3}", s[i + 1:]); out.append(chr(int(m.group(0), 8))); i += 1 + len(m.group(0)); continue
            out.append(d); i += 2; continue
        out.append(c); i += 1
    return "".join(out)

def read_native(path):
    """{'names': [unit names], 'routine_of': {I: R}, 'place': {I: (name, line)}, 'column': {I: column}, 'heads': {R: text},
    'count': {R: n}}"""
    names = []; routine_of = {}; place = {}; column = {}; heads = {}; count = {}; r = None
    for line in open(path, errors="replace"):
        if line.startswith("        .file "):
            m = re.match(r'        \.file (\d+) "(.*)"\s*$', line)
            if m: names.append(unquote(m.group(2)))
        elif line.startswith("# routine "):
            m = re.match(r"# routine (\d+): (.*)$", line.rstrip("\n"))
            r = int(m.group(1)); heads[r] = m.group(2); count[r] = 0
        elif line.startswith("# %"):
            m = re.match(r"# %(\d+) ", line); i = int(m.group(1))
            routine_of[i] = r; count[r] = count.get(r, 0) + 1
            body = line.rstrip("\n")
            for nm in sorted(names, key=len, reverse=True):   # (the place: " at NAME:LINE:COLUMN", NAME one of the units)
                m2 = re.search(r" at " + re.escape(nm.replace("\n", " ")) + r":(\d+):(\d+)$", body)
                if m2: place[i] = (nm, int(m2.group(1))); column[i] = int(m2.group(2)); break
    return {"names": names, "routine_of": routine_of, "place": place, "column": column, "heads": heads, "count": count}

# ---- the listing read ----
INSTR = re.compile(r"^  (\d+): ")
def parse_listing(text, names):
    """[(kind, value)]: ('head', line, R, copy), ('instr', line, I), ('show', name, line, again, origin, text, raw),
    ('summary', R, count), ('comment',), or ('bad', line)"""
    out = []
    for line in text.split("\n")[:-1] if text.endswith("\n") else text.split("\n"):
        if line == "": continue
        if line.startswith("# routine "):
            m = re.match(r"# routine (\d+) .*: (\d+) instructions$", line)
            out.append(("summary", int(m.group(1)), int(m.group(2))) if m else ("bad", line)); continue
        if line.startswith("#"): out.append(("comment",)); continue
        if line.startswith("routine "):
            m = re.match(r"routine (\d+) ", line); out.append(("head", line, int(m.group(1)), " copied from " in line.split(":")[0] + ":")); continue
        m = INSTR.match(line)
        if m: out.append(("instr", line, int(m.group(1)))); continue
        got = None
        for nm in sorted(names, key=len, reverse=True):
            shown = nm.replace("\n", " ").replace("\r", " ")
            if line.startswith(shown + ":"):
                m = re.match(r"^:(\d+)( +)(again )?(from routine (\d+) )?\|(?: (.*))?$", line[len(shown):])
                if m:
                    got = ("show", nm, int(m.group(1)), m.group(3) is not None, int(m.group(5)) if m.group(5) else 0, m.group(6) or "", len(m.group(1)) + len(m.group(2)))
                    break
        out.append(got or ("bad", line))
    return out

def check_listing(listing, dump, native, plain_native, optimised):
    """the rules R1 to R6 over one listing; yields the list of what is wrong and counts"""
    bad = []; names = native["names"]
    items = parse_listing(listing, names)
    for it in items:
        if it[0] == "bad": bad.append("R1 a line of no kind: %r" % it[1][:120])
    # R1
    kept = [it[1] for it in items if it[0] in ("head", "instr")]
    want = [l for l in dump.split("\n") if l != ""]
    if kept != want:
        k = next((j for j in range(min(len(kept), len(want))) if kept[j] != want[j]), min(len(kept), len(want)))
        bad.append("R1 the listing without its source is not the dump: line %d of %d / %d: %r against %r"
                   % (k + 1, len(kept), len(want), kept[k][:100] if k < len(kept) else None, want[k][:100] if k < len(want) else None))
    # the copies: the routine a copy copies, by the place of its head in the native text of the plain compilation
    def text_routine(r, copy):
        if not copy: return r
        h = native["heads"].get(r)
        if h is None or plain_native is None: return None
        found = [q for q, hq in plain_native["heads"].items() if hq == h]
        return found[0] if len(found) == 1 else None
    routines_at = {}   # (file, line, column) -> the routines that had an instruction made there before the optimiser
    if plain_native is not None:
        for i, (nm, ln) in plain_native["place"].items():
            routines_at.setdefault((nm, ln, plain_native["column"][i]), set()).add(plain_native["routine_of"].get(i))
    compiled0 = set(plain_native["heads"]) if plain_native is not None else set()
    seen = set(); last = None; far = {}; own = None; copy = False; placed = shown = marked = 0; runs_known = False; alone = None
    summaries = {}
    for it in items:
        if it[0] == "head":
            if alone is not None: bad.append("R4 %s:%d, a line alone, is followed by no instruction" % alone)
            last = None; far = {}; copy = it[3]; own = text_routine(it[2], copy); alone = None
            # the head of the routine's text counts as shown up to the line before it: the first line of its own text
            # shown behind the head is reached by a run from the head's line.  Where the routine is not compiled (the
            # compilation does not need it) the native text does not say in which file its head lies: no run is judged
            runs_known = it[2] in native["heads"]
            if runs_known:
                h = native["heads"][it[2]]
                for nm in sorted(names, key=len, reverse=True):
                    m = re.search(r" at " + re.escape(nm.replace("\n", " ")) + r":(\d+):(\d+)$", h)
                    if m: far[(nm, 0)] = int(m.group(1)) - 1; break
        elif it[0] == "show":
            _, nm, ln, again, origin, text, width = it; shown += 1
            fl = file_lines(nm)
            # R4: a line shown alone (not behind the furthest line of its file and text) stands before an instruction,
            # never inside a run: a run does not show again what the routine has shown (a loop's body behind its head)
            if alone is not None: bad.append("R4 %s:%d, not behind the furthest line shown, is followed by another line" % alone)
            alone = None
            # R2
            if again != ((nm, ln) in seen): bad.append("R2 %s:%d is %smarked again and was %sshown before" % (nm, ln, "" if again else "not ", "" if (nm, ln) in seen else "not "))
            seen.add((nm, ln))
            # R4: the text, the column, the run
            if fl is None: bad.append("R4 %s cannot be read" % nm)
            else:
                lines, code = fl
                if not 1 <= ln <= len(lines): bad.append("R4 %s:%d: the file has %d lines" % (nm, ln, len(lines)))
                else:
                    if text != lines[ln - 1].rstrip("\r"): bad.append("R4 %s:%d: the text %r is not the line %r" % (nm, ln, text[:60], lines[ln - 1][:60]))
                    if not code[ln]: bad.append("R4 %s:%d: a line that is no code is shown" % (nm, ln))
                    if width != len(str(len(lines))) + 1: bad.append("R4 %s:%d: the line number is not padded to the file's width" % (nm, ln))
                    key = (nm, origin)
                    if runs_known and key in far and ln > far[key]:
                        nxt = next((k for k in range(far[key] + 1, len(lines) + 1) if code[k]), None)
                        if ln != nxt: bad.append("R4 %s:%d shown behind %d: the code line %s between is missing" % (nm, ln, far[key], nxt))
                    elif runs_known: alone = (nm, ln)   # (not behind the furthest line: a line alone, which an instruction follows)
                    far[key] = max(far.get(key, 0), ln)
            # R5 (a mark): N had an instruction on the line before the optimiser, and is not the routine listed
            if origin:
                marked += 1
                if not optimised: bad.append("R5 %s:%d is marked from routine %d without the optimiser" % (nm, ln, origin))
                elif own is not None and origin == own: bad.append("R5 %s:%d is marked from routine %d, the routine listed" % (nm, ln, origin))
                elif plain_native is not None and origin not in plain_native["known"]: bad.append("R5 %s:%d is marked from routine %d, which is no routine of the compilation before the optimiser" % (nm, ln, origin))
            last = (nm, ln, origin)
        elif it[0] == "instr":
            alone = None
            i = it[2]; p = native["place"].get(i)
            if p is not None:
                placed += 1
                # R3
                if last is None or (last[0], last[1]) != p: bad.append("R3 instruction %d of %s:%d stands under %s" % (i, p[0], p[1], "no line" if last is None else "%s:%d" % (last[0], last[1])))
                # R5 (no mark): the routine listed had an instruction there, or none did, or two or more
                elif optimised:
                    # R5 by the instruction's place (file, line, column: its node's token): under a mark of routine N, N had
                    # an instruction there before the optimiser (where N was compiled then); unmarked, the routine listed
                    # had one there, or none did, or two routines or more did
                    there = routines_at.get((p[0], p[1], native["column"][i]), set())
                    if last[2] and last[2] in compiled0 and last[2] not in there:
                        bad.append("R5 instruction %d of %s:%d:%d stands under a line marked from routine %d, which had no instruction there before the optimiser" % (i, p[0], p[1], native["column"][i], last[2]))
                    elif not last[2] and own is not None and own in compiled0 and there and own not in there and len(there) == 1:
                        bad.append("R5 instruction %d of %s:%d:%d stands unmarked, and routine %d alone had an instruction there before the optimiser" % (i, p[0], p[1], native["column"][i], next(iter(there))))
        elif it[0] == "summary":
            summaries[it[1]] = it[2]
    if alone is not None: bad.append("R4 %s:%d, a line alone, is followed by no instruction" % alone)
    # R6
    in_dump = set(it[2] for it in items if it[0] == "head")
    want_summary = {r: n for r, n in native["count"].items() if r not in in_dump}
    for r in sorted(set(want_summary) | set(summaries)):
        if r not in summaries: bad.append("R6 routine %d is compiled and neither dumped nor summarised" % r)
        elif r not in want_summary: bad.append("R6 routine %d is summarised and not compiled, or dumped" % r)
        elif summaries[r] != want_summary[r]: bad.append("R6 routine %d is summarised with %d instructions, %d are compiled" % (r, summaries[r], want_summary[r]))
    return bad, placed, shown, marked

# ---- one program, plain and optimised ----
def tools(build):
    s0 = os.path.join(build, "stage0"); return os.path.join(s0, "pa68c"), os.path.join(s0, "pa68ir")

def run(cmd, cwd):
    p = run_limited(cmd, 900, mem_gib=MEM_GIB, cwd=cwd)
    if tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
        flake(" ".join(os.path.basename(c) for c in cmd[:1]) + " " + cmd[-1], p.stderr); p = run_limited(cmd, 900, mem_gib=MEM_GIB, cwd=cwd)
    return p
MEM_GIB = 32   # (a run of a test; the compiler on itself, --compiler, is given more: main)

def one_case(a, src, flags, scratch, index):
    pa68c, pa68ir = tools(a.build)
    ir_flags = [f for f in flags if not f.startswith("--check=")]   # (pa68ir takes no --check: the checks change no IR)
    work = tempfile.mkdtemp(prefix="case", dir=scratch)
    out = []; counts = [0, 0, 0]; plain_native = None; skipped = []
    for optimised in (False, True):
        opt = ["--opt"] if optimised else []
        tag = "%s%s" % (src, " --opt" if optimised else "")
        lst = os.path.join(work, "l%d.lst" % optimised); s = os.path.join(work, "t%d.s" % optimised)
        c = run([pa68c, "--native"] + opt + flags + ["--ir-listing=" + lst, "-o", s, src], a.tree)
        if not isinstance(c.returncode, int) or c.returncode not in (0, 3):
            out.append("FAIL %s: pa68c ended with %s: %s" % (tag, c.returncode, c.stderr.strip()[:200])); continue
        if c.returncode == 3:   # (a refused program: no listing; its dump is not asked for, some spell modes of gigabytes)
            if os.path.exists(lst): out.append("FAIL %s: R0 a refused compilation wrote a listing" % tag)
            continue
        if not os.path.exists(lst): out.append("FAIL %s: R0 no listing was written" % tag); continue
        d = run([pa68ir] + opt + ir_flags + [src], a.tree)
        if d.returncode in ("memory", "timeout"):   # (the dump itself is beyond a run's limits: nothing to hold the listing against)
            skipped.append("SKIP %s: the dump of pa68ir ends with %s" % (tag, d.returncode)); continue
        g = run([pa68ir] + opt + ["--source"] + ir_flags + [src], a.tree)
        listing = open(lst, encoding="utf-8", errors="replace", newline="").read()   # (as written: a carriage return is no line end here)
        if g.stdout != listing: out.append("FAIL %s: R0 pa68ir --source prints another listing" % tag)
        if d.returncode != 0: out.append("FAIL %s: pa68ir ended with %s: %s" % (tag, d.returncode, d.stderr.strip()[:200])); continue
        native = read_native(s)
        if not optimised:
            # the routines of the compilation before the optimiser: compiled, dumped or summarised (a routine that is not
            # compiled, the compilation does not need it, has no places: a mark of it is judged by its being there)
            plain_native = dict(native)
            plain_native["known"] = set(native["heads"]) | set(int(m) for m in re.findall(r"(?m)^routine (\d+) ", d.stdout)) \
                                    | set(int(m) for m in re.findall(r"(?m)^# routine (\d+) ", listing))
        bad, placed, shown, marked = check_listing(listing, d.stdout, native, plain_native, optimised)
        counts[0] += placed; counts[1] += shown; counts[2] += marked
        for b in bad[:6]: out.append("FAIL %s: %s" % (tag, b))
        if len(bad) > 6: out.append("FAIL %s: and %d more" % (tag, len(bad) - 6))
        if a.sample and index % a.sample == 0:
            # the switch changes no text: natively, and through C (whose listing is the same)
            s2 = os.path.join(work, "u%d.s" % optimised); cc = os.path.join(work, "v%d.c" % optimised); cc2 = os.path.join(work, "w%d.c" % optimised)
            lst2 = os.path.join(work, "m%d.lst" % optimised)
            r1 = run([pa68c, "--native"] + opt + flags + ["-o", s2, src], a.tree)
            r2 = run([pa68c] + opt + flags + ["--ir-listing=" + lst2, "-o", cc, src], a.tree)
            r3 = run([pa68c] + opt + flags + ["-o", cc2, src], a.tree)
            def same(x, y): return os.path.exists(x) and os.path.exists(y) and open(x, "rb").read() == open(y, "rb").read()
            if r1.returncode != 0 or not same(s, s2): out.append("FAIL %s: the native text differs with --ir-listing" % tag)
            if r2.returncode != 0 or r3.returncode != 0 or not same(cc, cc2): out.append("FAIL %s: the C text differs with --ir-listing" % tag)
            if not same(lst, lst2): out.append("FAIL %s: the listing through C is not the native compilation's" % tag)
    shutil.rmtree(work, ignore_errors=True)
    return out, counts, skipped

# ---- planted defects (--self-test) ----
def self_test(a, scratch):
    """planted defects: the plain listing of tests/ir/listing/loop.a68 (runs of lines) and the listing of
    tests/ir/listing/inline.a68 after the optimiser (a routine put in place: a mark)"""
    pa68c, pa68ir = tools(a.build); flags = a.flags.split()
    def prepare(src):
        got = {}
        for optimised in (False, True):
            opt = ["--opt"] if optimised else []
            stem = os.path.join(scratch, "self%d%s" % (optimised, os.path.basename(src)))
            c = run([pa68c, "--native"] + opt + flags + ["--ir-listing=" + stem + ".lst", "-o", stem + ".s", src], a.tree)
            d = run([pa68ir] + opt + flags + [src], a.tree)
            if c.returncode != 0 or d.returncode != 0: return None
            native = read_native(stem + ".s"); listing = open(stem + ".lst", newline="").read()
            native["known"] = set(native["heads"]) | set(int(m) for m in re.findall(r"(?m)^routine (\d+) ", d.stdout)) \
                              | set(int(m) for m in re.findall(r"(?m)^# routine (\d+) ", listing))
            got[optimised] = (native, listing, d.stdout)
        return got
    loop, inline = prepare("tests/ir/listing/loop.a68"), prepare("tests/ir/listing/inline.a68")
    if loop is None or inline is None: print("SELF-TEST FAIL: tests/ir/listing/loop.a68 or inline.a68 does not compile"); return 1
    def verdict(prog, listing, optimised):
        native, _, dump = prog[optimised]
        return check_listing(listing, dump, native, prog[False][0], optimised)[0]
    failures = 0
    for prog in (loop, inline):
        for optimised in (False, True):
            b = verdict(prog, prog[optimised][1], optimised)
            if b: print("SELF-TEST FAIL: a right listing (%s) fails: %s" % ("--opt" if optimised else "plain", b[0])); failures += 1
    def show_rows(lines): return [k for k, l in enumerate(lines) if re.match(r"^\S.*:\d+ +(again )?(from routine \d+ )?\|", l) and not l.startswith(("routine ", "#"))]
    plants = []
    L = loop[False][1].split("\n"); S = show_rows(L)
    run_mid = next(k for k in S if k + 1 in S and k - 1 in S)   # (a line in the middle of a forward run)
    plants.append(("R4", loop, False, L[:run_mid] + L[run_mid + 1:]))
    again_row = next(k for k in S if " again " in L[k])
    plants.append(("R2", loop, False, L[:again_row] + [L[again_row].replace(" again ", " ", 1)] + L[again_row + 1:]))
    first_row = next(k for k in S if " again " not in L[k])
    plants.append(("R2", loop, False, L[:first_row] + [re.sub(r"^(\S.*?:\d+ +)", r"\1again ", L[first_row], count=1)] + L[first_row + 1:]))
    # a shown line moved below the instruction behind it, which then stands under the line before
    k = next(k for k in S if k + 1 < len(L) and INSTR.match(L[k + 1]) and k - 1 in S)
    plants.append(("R3", loop, False, L[:k] + [L[k + 1], L[k]] + L[k + 2:]))
    instr_rows = [k for k, l in enumerate(L) if INSTR.match(l)]
    plants.append(("R1", loop, False, L[:instr_rows[3]] + L[instr_rows[3] + 1:]))
    i1, i2 = instr_rows[5], instr_rows[6]
    plants.append(("R1", loop, False, L[:i1] + [L[i2], L[i1]] + L[i2 + 1:]))
    summ = next(k for k, l in enumerate(L) if l.startswith("# routine "))
    plants.append(("R6", loop, False, L[:summ] + L[summ + 1:]))
    plants.append(("R4", loop, False, L[:S[2]] + [L[S[2]] + "x"] + L[S[2] + 1:]))
    alone_row = next(k for k in S if " again " in L[k] and k + 1 < len(L) and INSTR.match(L[k + 1]) and k - 1 not in S)
    plants.append(("R4", loop, False, L[:alone_row + 1] + [L[alone_row]] + L[alone_row + 1:]))   # (a line alone shown twice: inside a run)
    LO = inline[True][1].split("\n")
    mark = next(k for k, l in enumerate(LO) if " from routine " in l and not l.startswith("#"))
    plants.append(("R5", inline, True, LO[:mark] + [re.sub(r" from routine \d+ ", " ", LO[mark], count=1)] + LO[mark + 1:]))
    plants.append(("R5", inline, True, LO[:mark] + [re.sub(r" from routine (\d+) ", lambda m: " from routine %d " % (int(m.group(1)) + 1), LO[mark], count=1)] + LO[mark + 1:]))
    own_row = next(k for k in show_rows(LO) if " from routine " not in LO[k] and k + 1 < len(LO) and INSTR.match(LO[k + 1]))
    plants.append(("R5", inline, True, LO[:own_row] + [re.sub(r"^(\S.*?:\d+ +(again )?)", r"\1from routine 1 ", LO[own_row], count=1)] + LO[own_row + 1:]))
    for rule, prog, optimised, lines in plants:
        b = verdict(prog, "\n".join(lines), optimised)
        if not any(x.startswith(rule) for x in b):
            print("SELF-TEST FAIL: a listing with a planted defect of %s (plant %d) passes it (%s)" % (rule, plants.index((rule, prog, optimised, lines)) + 1, b[0] if b else "nothing found")); failures += 1
    # two texts no test of the tree has: a last line without its line end, and lines that end in a carriage return too
    for name, text in (("noeol.a68", "BEGIN INT k := 3;\n  print ((whole (k, 0), new_line)) END"),
                       ("crlf.a68", "BEGIN\r\n  INT k := 4;\r\n  print ((whole (k, 0), new_line))\r\nEND\r\n")):
        path = os.path.join(scratch, name)
        with open(path, "w", newline="") as f: f.write(text)
        lines, counts, skipped = one_case(a, path, flags, scratch, 1)
        if lines or skipped or counts[1] == 0:
            print("SELF-TEST FAIL: the listing of %s: %s" % (name, (lines + skipped + ["no line shown"])[0])); failures += 1
    print("listing-check self-test: %d planted defects, %d failures" % (len(plants), failures))
    return failures

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--flags", default=""); ap.add_argument("--gnu-prelude", default=None)
    ap.add_argument("--modules", nargs="*", default=[]); ap.add_argument("--compiler", nargs="*", default=[]); ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--sample", type=int, default=8); ap.add_argument("--self-test", action="store_true"); ap.add_argument("files", nargs="*")
    a = ap.parse_args(); a.build = os.path.abspath(a.build); a.tree = os.getcwd()
    scratch = tempfile.mkdtemp(prefix="listing-check-", dir=os.environ.get("TMPDIR"))
    try:
        if a.self_test:
            n = self_test(a, scratch)
            if n: sys.exit(1)
        cases = []
        for f in a.files:
            stem = f[:-7] if f.endswith(".a68.md") else f[:-4]
            flags = a.flags.split() + ["--gnu"] + (["--standard", a.gnu_prelude] if a.gnu_prelude else [])
            if os.path.exists(stem + ".flags"): flags += open(stem + ".flags").read().split()
            if "--no-gnu" in flags:   # (X215c) a program in PA/68's own dialect (NEST PA68), as run-check.py reads it
                flags = [g for g in a.flags.split() + open(stem + ".flags").read().split() if g != "--no-gnu"]
            cases.append((f, flags))
        if a.compiler:   # (as the fixpoints give a source its units: the modules, or those before it where it is one)
            p = subprocess.run(["make", "-s", "print-standard"], capture_output=True, text=True, cwd=a.tree)
            standard = p.stdout.split() if p.returncode == 0 else []
            def switch(m): return "--standard" if m in standard else "--prelude"
            for c in a.compiler:
                given = a.modules if c not in a.modules else a.modules[:a.modules.index(c)]
                cases.append((c, [x for m in given for x in (switch(m), m)]))
        failures = 0; totals = [0, 0, 0]; skips = 0
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:
            for (f, _), (lines, counts, skipped) in zip(cases, pool.map(lambda x: one_case(a, x[1][0], x[1][1], scratch, x[0]), enumerate(cases))):
                for l in lines + skipped: print(l)
                if lines: failures += 1
                skips += len(skipped)
                totals = [t + n for t, n in zip(totals, counts)]
        report_flakes()
        print("listing-check: %d programs, %d failed, %d compilations skipped; %d instructions under their lines, %d source lines shown, %d marked from another routine"
              % (len(cases), failures, skips, totals[0], totals[1], totals[2]))
        if cases and (totals[0] == 0 or totals[2] == 0): print("listing-check: nothing was checked (no placed instruction, or no mark)"); failures += 1
        sys.exit(1 if failures else 0)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

if __name__ == "__main__": main()
