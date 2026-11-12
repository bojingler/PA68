#!/usr/bin/env python3
"""Run programs through Algol 68 Genie and a PA/68 engine and show where their standard
output differs: a development aid for transput work, not a check target (Genie's int width
is 32 bits and doc/transput.md lists its deliberate differences from the Report).
Usage: a68g-diff.py --engine BIN [--flags "..."] [--a68g PATH] FILE..."""
import argparse, difflib, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)

def run(cmd, timeout):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout + ("" if p.returncode == 0 else "\n[exit %d] %s" % (p.returncode, p.stderr.strip()[-300:]))
    except subprocess.TimeoutExpired:
        return "[timeout]"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--flags", default="")
    ap.add_argument("--a68g", default="../tmp/a68g/bin/a68g"); ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    same = 0
    for f in a.files:
        g = run([a.a68g, f], a.timeout)
        p = run([a.engine] + a.flags.split() + [f], a.timeout)
        if g == p:
            same += 1; print("SAME", f)
        else:
            print("DIFF", f)
            for line in difflib.unified_diff(g.splitlines(), p.splitlines(), "a68g", "pa68", lineterm="", n=0):
                print("   ", line)
    print("a68g-diff: %d files, %d same" % (len(a.files), same))

if __name__ == "__main__":
    main()
