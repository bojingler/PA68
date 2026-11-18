#!/usr/bin/env python3
"""The calls of routine values that stand in the deterministic bodies of a program's native text (X84).  A body (the
body of a DPAR FOR, a unit of a DPAR) holds a routine that is named outside it as a value; where the optimiser knows
which routine that is, the routine's instructions stand in the body and no call is left, and a routine that hands a
routine parameter on to a body is copied for the routine a call gives it.  What that saves no output shows (a body
of two operations took twice the time through the call), and what it must leave alone (a routine variable, a
routine too long to copy, a routine with a frozen environment) computes the same either way: so the native text is
read.  In the routines whose heading says "DPAR FOR body" or "DPAR unit", and that have a text at all, the calls
through a register (call *) are counted; the count must be the one expected, no more (the cost is back) and no
less (a call that must stay a call of the value was resolved).
Usage: inbody-check.py --compiler "PA68C --native --opt [options]" --bodies N --calls N FILE"""
import argparse, os, re, resource, subprocess, sys, tempfile
from limited import run_limited

def roomy_stack():
    """the compiler's stack grows with its input: as much as the limits of the recipe allow (tools/limits.sh), never without a limit"""
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True)
    ap.add_argument("--bodies", type=int, required=True, help="the bodies that have a text")
    ap.add_argument("--calls", type=int, required=True, help="the calls of routine values in them")
    ap.add_argument("--timeout", type=int, default=600, help="seconds for the compiler")
    ap.add_argument("file")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "text.s")
        p = run_limited(a.compiler.split() + ["-o", out, a.file], a.timeout, preexec_fn=roomy_stack)
        if p.returncode != 0 or not os.path.exists(out):
            print(f"inbody: the compiler failed on {a.file} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
        lines = open(out).read().split("\n")
    # "# routine N: DPAR FOR body at FILE:LINE:COL" (or "DPAR unit"), then the routine's text up to the next heading
    bodies = calls = 0; where = []
    i = 0
    while i < len(lines):
        m = re.match(r"# routine (\d+): (DPAR FOR body|DPAR unit) at (\S+)", lines[i].strip())
        j = i + 1
        if m:
            while j < len(lines) and not lines[j].strip().startswith("# routine "): j += 1
            text = lines[i:j]
            if any(".cfi_startproc" in t for t in text):
                n = sum(1 for t in text if re.match(r"\s+call\s+\*", t))
                bodies += 1; calls += n
                if n: where.append(f"{m.group(2)} at {m.group(3)}: {n}")
        i = j
    ok = bodies == a.bodies and calls == a.calls
    print(f"inbody: {a.file}: {bodies} bodies with a text (expected {a.bodies}), {calls} calls of routine values in them (expected {a.calls})" + ("" if ok else "  INBODY FAIL"))
    if not ok:
        for w in where: print("   " + w)
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
