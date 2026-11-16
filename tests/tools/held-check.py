#!/usr/bin/env python3
'''What a routine has in hand across a jump into it, in the C text (X67): a routine that a nonlocal jump enters comes
back through setjmp, and every value register of such a routine must be volatile, or what was assigned before the
jump is lost behind the label.  A register that is not shows in a run only when the C compiler happens to keep it
in a machine register, so the text is read: in every routine with `setjmp(fp->jb)` each declaration of a register
`vN` begins with `volatile`.  --need N: at least so many such routines must be met (the path is taken).
Usage: held-check.py --compiler "PA68C [options]" [--need N] FILE...'''
import argparse, os, re, resource, sys, tempfile
from limited import run_limited

def roomy_stack():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

DECL = re.compile(r"^\s+((?:[A-Za-z_]\w*\s+)*?)([A-Za-z_]\w*)\s+\**v\d+\s*(=|;)")
WORDS = {"return", "goto", "case", "else", "do"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--need", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=600, help="seconds for the compiler")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    bad = entered = registers = 0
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
            if not any("setjmp(fp->jb)" in l for l in body): continue
            entered += 1
            for l in body:
                m = DECL.match(l)
                if not m or m.group(2) in WORDS or any(w in WORDS for w in m.group(1).split()): continue
                registers += 1
                if "volatile" not in m.group(1).split():
                    bad += 1
                    if bad <= 10: print(f"held: {f}: {body[0].strip()}: a register that is not volatile: {l.strip()[:100]}")
    if entered < a.need:
        print(f"held: {entered} routines that a jump enters, {a.need} wanted: the texts do not reach the path"); sys.exit(1)
    print(f"held: {entered} routines that a jump enters, {registers} registers, {bad} not volatile")
    sys.exit(1 if bad else 0)

main()
