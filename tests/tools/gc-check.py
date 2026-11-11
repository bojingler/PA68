#!/usr/bin/env python3
"""Runs a program under the native engine with PA68_GC=verbose and checks the collector's report: at least
one collection happened and the peak heap stayed under the bound; the program's status and output must be
as usual (FILE.out). Usage: gc-check.py --engine BIN [--flags "..."] [--max-peak-kib N] FILE..."""
import argparse, os, re, subprocess, sys
from limited import run_limited

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--flags", default="")
    ap.add_argument("--max-peak-kib", type=int, default=65536); ap.add_argument("files", nargs="+")
    ap.add_argument("--timeout", type=int, default=600, help="seconds for one program")
    a = ap.parse_args()
    bad = 0
    for path in a.files:
        env = dict(os.environ, PA68_GC="verbose")
        proc = run_limited([a.engine] + a.flags.split() + [path], a.timeout, env=env)
        stem = path[:-4]
        expected = open(stem + ".out").read() if os.path.exists(stem + ".out") else None
        m = re.search(r"pa68 gc: (\d+) collections in (\d+) ms, peak heap (\d+) KiB, (\d+) KiB allocated in all", proc.stderr)
        problems = []
        if proc.returncode != 0: problems.append(f"status {proc.returncode}")
        if expected is not None and proc.stdout != expected: problems.append("output differs from the .out file")
        if not m: problems.append("no collector report on stderr")
        else:
            collections, ms, peak, total = (int(x) for x in m.groups())
            if collections == 0: problems.append("no collection happened")
            if peak > a.max_peak_kib: problems.append(f"peak heap {peak} KiB exceeds {a.max_peak_kib} KiB")
        if problems:
            bad += 1; print(f"GC FAIL {path}: " + "; ".join(problems))
        else:
            print(f"gc: {path}: {collections} collections in {ms} ms, peak heap {peak} KiB of {total} KiB allocated")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
