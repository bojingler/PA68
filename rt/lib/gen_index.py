#!/usr/bin/env python3
"""gen_index.py --lex PA68LEX --ident PA68IDENT [--out FILE] DIR: writes the index of the modules of DIR
(rt/lib/modules.index for the library of the installation: make libindex), what each module publicizes, which the
tools read for the hint of E-ID-1 and E-ID-2 (an identifier or a mode indication that is not declared: the modules
whose access would declare it).

What a module publicizes is the compiler's answer, asked through its identification: every tag and every bold tag of
the modules' texts (as the lexer reads them, PA68LEX --extended) is applied in a probe program, once with no access
clause around it and once within ACCESS M for every module M, and PA68IDENT (link, modes, identification) says what is
not declared there.  M publicizes an identifier x when the line `x;` is refused as not declared without the access
clause (E-ID-2) and not within it; a mode indication X when the line `(X probe; SKIP);` (a declaration of a variable)
is refused without it (E-ID-1: X is no mode there; an operator X makes it a formula with an undeclared operand, E-ID-2)
and not within it.
Only the diagnostics are read, each by the file it names: the dump of the tool lists also what the modules found
apply, at their own line numbers.  So what M reveals is what the compiler
reveals: its own PUB declarations and what PUB MODULE and the PUB calls of its head bring, and nothing that the
standard environment declares already (where that is seen, nothing is undeclared).  Operators are not indexed: no
message of an operator asks for a module (E-MODE-127 is told of operands).  A file of DIR is a module where its text
begins with MODULE and an indication; only `.a68` files are read.  A diagnostic of a kind the probes do not make, or
one in a module's own text, stops the generator: the probe did not ask what it was meant to.

The index has a line a declaration, sorted: the module, the kind (identifier or mode), the tag as the compiler spells
it (an identifier without its underscores and blanks, a bold word in capitals: the spelling of the messages)."""
import argparse, os, re, subprocess, sys, tempfile

TOKEN = re.compile(r"^(\d+):(\d+) (\S+) \|(.*)\|(?: =(.*))?$")
DIAG = re.compile(r"^(.*):(\d+):(\d+): (error|warning) (E-[A-Z]+-\d+|W-[a-z]+): (.*)$")

def stop(why):
    sys.stderr.write("gen_index: " + why + "\n"); sys.exit(1)

def tokens(lex, path):
    r = subprocess.run([lex, "--extended", path], capture_output=True, text=True, timeout=120)
    if r.returncode != 0: stop("%s refused %s: %s" % (lex, path, r.stderr.strip()[:300]))
    out = []
    for line in r.stdout.splitlines():
        m = TOKEN.match(line)
        if m: out.append((m.group(3), m.group(5)))
    return out

def probe(ident, libdir, access, lines, scratch, name):
    """the lines (1-based) of the probe that the compiler refuses as not declared (an error of the family E-ID); any
    other diagnostic stops"""
    text = ("ACCESS %s (\n" % access if access else "(\n") + "".join(l + "\n" for l in lines) + "SKIP)\n"
    path = os.path.join(scratch, name)
    with open(path, "w") as f: f.write(text)
    r = subprocess.run([ident, "-I", libdir, name], cwd=scratch, capture_output=True, text=True, timeout=300)
    errors = {}
    for line in r.stderr.splitlines():
        m = DIAG.match(line)
        if not m: stop("%s: a line that is no diagnostic: %s" % (name, line))
        f, ln, code = m.group(1), int(m.group(2)) - 1, m.group(5)
        if f != name: stop("%s: a diagnostic of %s, not of the probe: %s" % (name, f, line))
        if not code.startswith("E-ID-") or not 1 <= ln <= len(lines): stop("%s: a diagnostic the probe does not make: %s" % (name, line))
        errors[ln] = code
    if r.returncode not in (0, 3): stop("%s: %s ended with the status %d" % (name, ident, r.returncode))
    return errors

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--lex", required=True); ap.add_argument("--ident", required=True)
    ap.add_argument("--out"); ap.add_argument("dir")
    a = ap.parse_args()
    libdir = os.path.abspath(a.dir)
    modules, tags, bolds = [], set(), set()
    for name in sorted(os.listdir(libdir)):
        if not name.endswith(".a68"): continue
        toks = tokens(a.lex, os.path.join(libdir, name))
        if len(toks) >= 2 and toks[0][0] == "MODULE" and toks[1][0] == "boldtag": modules.append(toks[1][1])
        for kind, sym in toks:
            if kind == "tag" and sym: tags.add(sym)
            elif kind == "boldtag" and sym: bolds.add(sym)
    tags, bolds = sorted(tags), sorted(bolds)
    local = "genindexprobe"
    while local in tags: local += "x"   # (an identifier that no module declares)
    lines = [t + ";" for t in tags] + ["(%s %s; SKIP);" % (b, local) for b in bolds]
    kind_of = {i + 1: ("identifier", t) for i, t in enumerate(tags)}
    kind_of.update({len(tags) + i + 1: ("mode", b) for i, b in enumerate(bolds)})
    entries = []
    with tempfile.TemporaryDirectory(prefix="gen_index.") as scratch:
        e0 = probe(a.ident, libdir, None, lines, scratch, "probe.a68")
        for m in modules:
            em = probe(a.ident, libdir, m, lines, scratch, "probe.a68")
            entries += [(m, kind, tag) for ln, (kind, tag) in sorted(kind_of.items()) if ln in e0 and ln not in em]   # (refused without, declared within)
    head = ["# the modules of this directory and what each publicizes, a line a declaration: the module, the kind",
            "# (identifier or mode), the tag as the compiler spells it.  Written from the compiler's identification by",
            "# gen_index.py of PA/68 (rt/lib/gen_index.py; make libindex for the library of the installation): the tools",
            "# read it for the hint of E-ID-1 and E-ID-2"]
    text = "\n".join(head + ["%s %s %s" % e for e in sorted(entries)]) + "\n"
    if a.out:
        with open(a.out, "w") as f: f.write(text)
    else: sys.stdout.write(text)

main()
