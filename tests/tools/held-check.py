#!/usr/bin/env python3
"""What a routine has in hand across a jump into it, in the C text (X67, X68).  A routine that a nonlocal jump enters
comes back through setjmp (`switch (setjmp(fp->jb)) { ... case N: goto LN; ... }`); a value register `vK` that is
declared before a label `LN:` of that switch and used behind it must be volatile, or what was assigned before the
jump is lost behind the label, and no other register should be (a volatile register is read from and written to
memory at every use).  A register wrongly plain shows in a run only when the C compiler keeps it in a machine
register, and one wrongly volatile shows in no run at all: so the text is read, and the rule is worked out from it
apart from the compiler: the declarations, the labels the switch names, the lines that name a register.
--need N: at least so many registers must be in hand across a jump (the texts reach the path).
Usage: held-check.py --compiler "PA68C [options]" [--need N] FILE..."""
import argparse, os, re, resource, sys, tempfile
from limited import run_limited

def roomy_stack():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

DECL = re.compile(r"^\s+((?:[A-Za-z_]\w*\s+)*?)([A-Za-z_]\w*)\s+\**(v\d+)\s*(=|;)")
WORDS = {"return", "goto", "case", "else", "do"}
NAMED = re.compile(r"\bv\d+\b")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--need", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=600, help="seconds for the compiler")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    plain = needless = entered = registers = held = 0
    for f in a.files:
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "text.c")
            p = run_limited(a.compiler.split() + ["-o", out, f], a.timeout, preexec_fn=roomy_stack)
            if p.returncode != 0 or not os.path.exists(out):
                print(f"held: the compiler failed on {f} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
            lines = open(out).read().split("\n")
        starts = [i for i, l in enumerate(lines) if l.startswith("/* routine ")] + [len(lines)]
        for k in range(len(starts) - 1):
            body = lines[starts[k]:starts[k + 1]]
            switch = [l for l in body if "setjmp(fp->jb)" in l]
            if not switch: continue
            entered += 1
            targets = set(re.findall(r"case \d+: goto (L\d+);", switch[0]))
            at = sorted(i for i, l in enumerate(body) if re.match(r"(L\d+):", l) and re.match(r"(L\d+):", l).group(1) in targets)
            if len(at) != len(targets):
                print(f"held: {f}: {body[0].strip()}: {len(targets)} labels in the switch, {len(at)} found in the text"); sys.exit(1)
            declared = {}; last_use = {}
            for i, l in enumerate(body):
                m = DECL.match(l)
                if m and m.group(2) not in WORDS and not any(w in WORDS for w in m.group(1).split()):
                    declared[m.group(3)] = (i, "volatile" in m.group(1).split(), l.strip()[:90])
                for name in NAMED.findall(l):
                    if name in declared and declared[name][0] < i: last_use[name] = i
            for name, (where, volatile, text) in declared.items():
                registers += 1
                in_hand = any(where < label < last_use.get(name, -1) for label in at)
                held += in_hand
                if in_hand and not volatile:
                    plain += 1
                    if plain <= 10: print(f"held: {f}: {body[0].strip()}: in hand across a jump and not volatile: {text}")
                if volatile and not in_hand:
                    needless += 1
                    if needless <= 10: print(f"held: {f}: {body[0].strip()}: volatile, and not in hand across a jump: {text}")
    if held < a.need:
        print(f"held: {held} registers in hand across a jump, {a.need} wanted: the texts do not reach the path"); sys.exit(1)
    print(f"held: {entered} routines that a jump enters, {registers} registers, {held} in hand across a jump; {plain} of them not volatile, {needless} others volatile")
    sys.exit(1 if plain or needless else 0)

main()
