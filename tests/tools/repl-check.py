#!/usr/bin/env python3
"""Transcripts of the interactive engine: for every TESTDIR/*.in, feed it to TOOL on standard input and compare the
merged output (standard output and diagnostics, in order) with FILE.out.  Every transcript runs with a directory of its
own as TMPDIR, removed afterwards (a transcript's scratch file meets no other run's).  FILE.flags holds a transcript's
own options, FILE.env its own environment (NAME=value a line: a number of workers, a mode of the collector).
Usage: repl-check.py --tool BIN [--flags "..."] [--update] TESTDIR"""
import argparse, difflib, glob, os, shutil, subprocess, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True); ap.add_argument("--flags", default=""); ap.add_argument("--update", action="store_true"); ap.add_argument("testdir")
    a = ap.parse_args(); failures = 0
    for src in sorted(glob.glob(os.path.join(a.testdir, "*.in"))):
        base = os.path.splitext(src)[0]
        tmp = tempfile.mkdtemp(prefix="pa68repl.")
        flags = open(base + ".flags").read().split() if os.path.exists(base + ".flags") else []   # (a transcript's own options, as a program's)
        own = dict(l.split("=", 1) for l in open(base + ".env").read().split()) if os.path.exists(base + ".env") else {}
        try: p = subprocess.run([a.tool] + a.flags.split() + flags, stdin=open(src), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600, env=dict(os.environ, TMPDIR=tmp, **own))
        finally: shutil.rmtree(tmp, ignore_errors=True)
        out = p.stdout
        if p.returncode < 0 or p.returncode >= 128:
            print(f"FAIL {os.path.basename(src)}: the tool crashed (status {p.returncode})"); failures += 1; continue
        if a.update:
            open(base + ".out", "w").write(out); print("updated", os.path.basename(src)); continue
        exp = open(base + ".out").read() if os.path.exists(base + ".out") else None
        ok = exp == out
        print(f"{'PASS' if ok else 'FAIL'} {os.path.basename(src)}")
        if not ok:
            failures += 1
            for l in list(difflib.unified_diff((exp or "").splitlines(), out.splitlines(), "expected", "actual", lineterm=""))[:40]: print("   " + l)
    sys.exit(1 if failures else 0)
if __name__ == "__main__": main()
