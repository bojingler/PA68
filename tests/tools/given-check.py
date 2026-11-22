#!/usr/bin/env python3
"""The copies a program gets for routines that are known at the call, counted in its optimised dump (X90).

A routine that calls a routine parameter, hands it to a deterministic body or gives it on to such a routine is
copied for a routine that is known at the call, and in the copy the routine stands in place (src/ir/opt.a68,
inline_calls).  For the library's reductions that is a chain of copies; their dump is no golden, because the
library's text moves, so the decision is counted: the routines the dump shows as "copied from", and in them the
calls of a routine value, which is a call whose routine is loaded from a parameter of the copy (the routine given
was not put in place, or was not known there).  A program run does not show either.
Usage: given-check.py --ir "PA68IR --opt --standard ..." --copies N --value-calls M FILE
(exactly N copies and M such calls: the check fails both ways)"""
import argparse, re, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ir", required=True); ap.add_argument("--copies", type=int, required=True); ap.add_argument("--value-calls", type=int, required=True)
    ap.add_argument("file")
    a = ap.parse_args()
    p = limited.run_limited(a.ir.split() + [a.file], 300, mem_gib=8)
    if p.returncode != 0:
        print("FAIL given %s: the tool ended with %s" % (a.file, p.returncode)); sys.exit(1)
    copies = calls = 0; in_copy = False; params = 0; loads = {}
    for l in p.stdout.splitlines():
        m = re.match(r"routine \d+ .*? (at|copied from) \S+: (\d+) parameters", l)
        if m:
            in_copy = m.group(1) == "copied from"; copies += in_copy; params = int(m.group(2)); loads = {}; continue
        m = re.match(r"\s+(\d+): (.*)$", l)
        if not (m and in_copy): continue
        text = m.group(2)
        ld = re.match(r"ld (?:PURE )?PROC .* \[0:(\d+)\]$", text)
        if ld and int(ld.group(1)) <= params: loads[m.group(1)] = True
        c = re.match(r"call .*?%(\d+) \(", text)
        if c and c.group(1) in loads: calls += 1
    ok = copies == a.copies and calls == a.value_calls
    print("%sgiven: %s: %d copies (expected %d), %d calls of a routine value in them (expected %d)" % ("" if ok else "FAIL ", a.file, copies, a.copies, calls, a.value_calls))
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
