#!/usr/bin/env python3
"""No long double lies in a union of the C text (doc/cabi.md, "A long real inside a union").

A C compiler may copy a part of a local structure through the type of the one member of a union that the routine reads by
name.  Through a long double it carries ten bytes of sixteen, and whatever else the union holds at that moment loses the
rest.  Whether a compiler does so depends on its version, its options and the routine, so a run that is right proves
little: this check reads the text.  Every union of the texts, the runtime header's among them, is taken apart: a member
that is a long double, or a structure that holds one in place, is a failure.  One union has a long double by intent: the
shape through which a single one is taken apart (EXEMPT), which holds nothing else.
--need N: so many members of unions at least must hold a long real as integers (a type NAME_boxed): the texts reach the
rule.  --text FILE: a C text as it stands (the runtime core's), beside the programs that are compiled.  --self-test: made
texts, right and wrong, judged first.
Usage: unions-check.py [--self-test] [--compiler "PA68C [options]"] [--need N] [--text FILE]... [PROGRAM...]"""
import argparse, os, re, resource, sys, tempfile
from limited import run_limited

EXEMPT = "pa_lreal_shape"
BODY = re.compile(r"\b(struct|union)\s*(\w*)\s*\{")


def roomy_stack():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK); want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass


def closing(text, i):
    """the place of the brace that closes the one at i"""
    depth = 0
    for k in range(i, len(text)):
        depth += (text[k] == "{") - (text[k] == "}")
        if depth == 0: return k
    raise ValueError("a brace is not closed")


def members(body):
    """the members of a body, each at the outer level of its braces"""
    out = []; depth = start = 0
    for k, c in enumerate(body):
        depth += (c == "{") - (c == "}")
        if c == ";" and depth == 0: out.append(body[start:k].strip()); start = k + 1
    return [m for m in out if m]


def judge(text):
    """the failures of a text, the number of its unions and of their members that are boxed long reals"""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', text)
    types = []   # (kind, the names the type goes by, its members)
    for m in BODY.finditer(text):
        end = closing(text, m.end() - 1); names = [m.group(2)] if m.group(2) else []
        behind = re.match(r"\s*(\w+)\s*;", text[end + 1:end + 200])
        if behind and re.search(r"\btypedef\s*$", text[:m.start()][-40:]): names.append(behind.group(1))
        types.append((m.group(1), names, members(text[m.end():end])))
    long = {"pa_lreal"}
    def holds(member):
        head = re.sub(r"\{.*\}", " ", member, flags=re.S)
        if "*" in head or "(" in re.sub(r"_Alignas\s*\([^)]*\)", " ", head): return False   # a pointer, a routine #
        inner = member[member.index("{") + 1:member.rindex("}")] if "{" in member else ""
        words = re.findall(r"[A-Za-z_]\w*", re.sub(r"\[.*?\]", " ", head))
        return "long double" in head or any(w in long for w in words[:-1]) or any(holds(x) for x in members(inner))   # (the last word is the member's own name) #
    grown = True
    while grown:
        grown = False
        for kind, names, ms in types:
            if any(n not in long for n in names) and any(holds(x) for x in ms): long.update(names); grown = True
    bad = []; unions = boxed = 0
    for kind, names, ms in types:
        if kind != "union": continue
        unions += 1; boxed += sum(1 for x in ms if re.match(r"\w+_boxed\b", x))
        if EXEMPT in names and len(ms) == 2: continue
        bad += [x for x in ms if holds(x)]
    return bad, unions, boxed


RIGHT = """typedef long double pa_lreal; typedef struct { _Alignas(16) uint64_t low; uint64_t high; } pa_lreal_boxed;
typedef union { pa_lreal x; struct { uint64_t low; uint16_t high; } parts; } pa_lreal_shape;
typedef struct s7 { pa_lreal f1; int f2; } s7; typedef struct s7_boxed { pa_lreal_boxed f1; int f2; } s7_boxed;
typedef struct u9 { int tag; union { pa_lreal_boxed a1; s7_boxed a2; pa_lreal *a3; pa_lreal (*a4)(pa_lreal); int none; } u; } u9;
typedef struct s8 { u9 f1; int pa_lreal_count; } s8; typedef struct u10 { int tag; union { s8 a1; int none; } u; } u10;"""
WRONG = [("pa_lreal_boxed a1; s7", "pa_lreal a1; s7", "a long real"), ("s7_boxed a2", "s7 a2", "a structure with one"), ("s7_boxed a2", "struct { int k; pa_lreal x; } a2", "a structure made there"),
         ("union { s8 a1", "union { long double a0; s8 a1", "a long double by its C name"), ("union { s8 a1", "union { pa_lreal a0[2]; s8 a1", "an array of them"),
         ("u9 f1; int pa_lreal_count", "s7 f0; u9 f1; int pa_lreal_count", "a structure in a structure"), ("uint16_t high; } parts;", "uint16_t high; } parts; int64_t other[2];", "the shape with more than its parts")]


def self_test():
    bad, unions, boxed = judge(RIGHT); n = 0
    if bad or unions != 3 or boxed != 2: print(f"UNIONS FAIL self-test: a right text: {bad}, {unions} unions, {boxed} boxed"); n += 1
    for old, new, what in WRONG:
        assert RIGHT.count(old) == 1, old
        if not judge(RIGHT.replace(old, new))[0]: print(f"UNIONS FAIL self-test: {what} is not told"); n += 1
    print(f"unions: self-test, {len(WRONG)} wrong texts told" if n == 0 else f"unions: self-test, {n} FAILURES"); return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true"); ap.add_argument("--compiler"); ap.add_argument("--need", type=int, default=1); ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--timeout", type=int, default=600, help="seconds for the compiler"); ap.add_argument("programs", nargs="*")
    a = ap.parse_args()
    if a.self_test and self_test(): sys.exit(1)
    texts = [(f, open(f, newline="").read()) for f in a.text]
    for f in a.programs:
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "text.c")
            p = run_limited(a.compiler.split() + ["-o", out, f], a.timeout, preexec_fn=roomy_stack)
            if p.returncode != 0 or not os.path.exists(out): print(f"unions: the compiler failed on {f} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
            texts.append((f, open(out, newline="").read()))
    failures = boxed = unions = 0
    for f, text in texts:
        bad, u, b = judge(text); unions += u; boxed += b
        for x in bad: print(f"UNIONS FAIL {f}: {x}: a long double inside a union"); failures += 1
    if boxed < a.need: print(f"UNIONS FAIL: {boxed} members of unions hold a long real as integers, {a.need} at least expected"); failures += 1
    print(f"unions: {len(texts)} texts, {unions} unions, {boxed} members a long real as integers" + (f", {failures} FAILURES" if failures else ""))
    sys.exit(1 if failures else 0)


if __name__ == "__main__": main()
