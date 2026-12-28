#!/usr/bin/env python3
"""shown-check.py --tool "PA68EFFECTS [ARG...]" [--self-test] PROGRAM...

A text that a message shows is right where it is put (X280).  Some messages say what to write instead, with the modes
and the names of the place:

    this jump is taken at once, not when the routine is called; to jump at the call, write (REF FILE f) BOOL: GOTO done
    the source of operator Z is no routine text: ...; a text that calls the routine serves:
      PURE PROC (INT) INT f = ...; PURE OP Z = (INT a) INT: f (a)

Whoever follows one must get a program.  So every program is compiled as it stands; then each text shown is put where
the message says, all of them at once and those of each line by themselves, and the program is compiled again.  A jump's text takes the
place of the jump, a declaration's the place of the declaration, with the source as it was written for its dots.  The
line it stands in has then no error and no such warning, and every other line has what it had.

So a program for this check has one faulty declaration a line.  A mode that cannot be written as it is spelled, a jump
out of a pure routine, a call of one that is not pure, a source that applies the name the message chose for it: each
would be an error there.  (That no parameter has the name of the label is held by the golden of the test.)

A message that shows nothing is counted, no more.  The self-test hands the judge texts that are wrong."""
import argparse, os, re, sys, tempfile
import limited
from limited import run_limited

TOLD = re.compile(r"\.a68:(\d+):(\d+): (error|warning) ([A-Z]-\S+): (.*)$")
JUMP = re.compile(r"(?:GO\s*TO\s+)?[a-z][a-z0-9_]*")
JUMPS = "this jump is taken at once"
SHOWN = [re.compile(x) for x in (r"; to jump at the call, write (.*)$", r"; a text that calls the routine serves: (.*)$", r" takes any routine of its mode \((.*)\)$",
                                 r"is taken with the declarer \((.*)\)$", r" is qualified by its position where the declarer is written: (.*)$")]
HEAD = re.compile(r"\b(?:PURE\s+)?(?:OP|PROC)\b(?:\s*\([^()]*\))?[^=;()]*=\s*")
WORD = re.compile(r'"(?:[^"]|"")*"|[A-Z][A-Z0-9]*|.', re.S)
OPENS, CLOSES = {"(", "[", "BEGIN", "IF", "CASE", "DO"}, {")", "]", "END", "FI", "ESAC", "OD"}

def source_end(line, at):
    """the end of the source that begins at at: before the semicolon or the bracket that ends its declaration"""
    depth = 0
    for m in WORD.finditer(line, at):
        w = m.group(0)
        if depth == 0 and (w in ";," or w in CLOSES): return m.start()
        depth += (w in OPENS) - (w in CLOSES)
    return len(line)

def replaced(text, places):
    """text with every (line, column, new, a jump or not) of places put where it belongs"""
    lines = text.split("\n")
    for line, column, new, jump in sorted(places, reverse=True):
        l = lines[line - 1]; at = column - 1
        if jump:
            m = JUMP.match(l, at)
            if not m: raise ValueError(f"no jump at {line}:{column}: {l[at:at + 20]!r}")
            start, end = m.start(), m.end()
        else:
            # (the position told is that of the source's node, which for an element of a row is its bracket)
            heads = [m for m in HEAD.finditer(l) if m.end() <= at and ";" not in l[m.end():at]]
            if not heads: raise ValueError(f"no declaration before {line}:{column}: {l[:at]!r}")
            start = heads[-1].start(); end = source_end(l, heads[-1].end()); new = new.replace("...", l[heads[-1].end():end].strip())
        lines[line - 1] = l[:start] + new + l[end:]
    return "\n".join(lines)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tool", required=True); ap.add_argument("--self-test", action="store_true"); ap.add_argument("programs", nargs="+")
    a = ap.parse_args(); tool = a.tool.split(); bad = []; shown = silent = 0
    with tempfile.TemporaryDirectory(prefix="shown-") as tmp:
        env = dict(os.environ, TMPDIR=tmp); probe = os.path.join(tmp, "probe.a68")
        def judged(text):
            """what is told of a text: (line, column, whether it counts here, the message)"""
            with open(probe, "w") as f: f.write(text)
            p = run_limited(tool + [probe], 300, env=env)
            if limited.tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
                limited.flake(os.path.basename(tool[0]), p.stderr); p = run_limited(tool + [probe], 300, env=env)
            told = [(int(m.group(1)), int(m.group(2)), m.group(3) == "error" or m.group(5).startswith(JUMPS), m.group(5)) for m in map(TOLD.search, p.stderr.splitlines()) if m]
            if p.returncode not in (0, 1, 2, 3): bad.append(f"the tool ended with status {p.returncode}: {p.stderr[-200:]}")
            return told
        def followed(name, text, places, before):
            """with places followed, their lines are clean and the others say what they said"""
            told = judged(replaced(text, places)); lines = {p[0] for p in places}
            for l, c, counts, what in told:
                if counts and l in lines: bad.append(f"{name}: line {l} with the text shown: {what[:300]}")
            others = lambda t: sorted((l, what) for l, _, counts, what in t if counts and l not in lines)
            if others(told) != others(before): bad.append(f"{name}: other lines say something else with the texts in their places")
        for name in a.programs:
            text = open(name).read(); told = judged(text); places = []
            for l, c, counts, what in told:
                new = next((m.group(1) for m in (r.search(what) for r in SHOWN) if m), None)
                if new: places.append((l, c, new, what.startswith(JUMPS)))
                elif counts: silent += 1
            if not places: bad.append(f"{name}: no message shows a text here"); continue
            shown += len(places); followed(name, text, places, told)
            for l in sorted({p[0] for p in places}): followed(f"{name}:{l}", text, [p for p in places if p[0] == l], told)
        if a.self_test:
            jump = "BEGIN PROC (INT) INT p = GOTO a; SKIP; a: SKIP END\n"
            op = "BEGIN PURE PROC one = (INT a) INT: a; PURE OP (INT) INT WITH = (one); SKIP END\n"
            for text, place, right, why in ((jump, (1, 26, "(INT b) INT: GOTO a", True), True, "the right text"), (jump, (1, 26, "(REAL b) INT: GOTO a", True), False, "another mode"),
                                            (jump, (1, 26, "(#17 b) INT: GOTO a", True), False, "a mode that no declarer writes"), (jump, (1, 26, "GOTO a", True), False, "the jump itself"),
                                            (op, (1, 64, "PURE PROC (INT) INT f = ...; PURE OP WITH = (INT a) INT: f (a)", False), True, "the right declarations"),
                                            (op, (1, 64, "PROC (INT) INT f = ...; PURE OP WITH = (INT a) INT: f (a)", False), False, "a call of a routine that is not pure"),
                                            (op, (1, 64, "PURE OP WITH = ...", False), False, "the declaration as it was")):
                n = len(bad); followed("self-test", text, [place], judged(text)); wrong = len(bad) > n; del bad[n:]
                if wrong == right: print(f"shown-check: the self-test is wrong about {why}: {place[2]}"); return 1
    for b in bad: print("SHOWN FAIL", b)
    print(f"shown-check: {shown} texts shown and put in their places, {silent} messages without one, {len(bad)} wrong")
    return 1 if bad or not shown else 0

sys.exit(main())
