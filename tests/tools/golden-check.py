#!/usr/bin/env python3
"""Generic golden test runner: for every TESTDIR/*.a68 (with --markdown also every TESTDIR/*.a68.md, a program in
Markdown form: FILE is then its name without .a68.md), run TOOL [flags from .flags] FILE and compare stdout with
FILE<ext> and stderr with FILE.diag (absent means no diagnostics).
Usage: golden-check.py --tool BIN --ext .modes [--update] [--markdown] TESTDIR"""
import argparse, difflib, glob, os, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True); ap.add_argument("--ext", required=True)
    ap.add_argument("--update", action="store_true"); ap.add_argument("--flags", default=""); ap.add_argument("testdir")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args(); failures = 0
    for src in sorted(glob.glob(os.path.join(a.testdir, "*.a68")) + (glob.glob(os.path.join(a.testdir, "*.a68.md")) if a.markdown else [])):
        base = src[:-7] if src.endswith(".a68.md") else os.path.splitext(src)[0]
        flags = open(base + ".flags").read().split() if os.path.exists(base + ".flags") else []
        p = subprocess.run([a.tool] + a.flags.split() + flags + [src], capture_output=True, text=True, timeout=120)
        out, err = p.stdout, p.stderr.replace(src, os.path.basename(src))
        if p.returncode < 0 or p.returncode >= 128:
            print(f"FAIL {os.path.basename(src)}: the tool crashed (status {p.returncode})"); failures += 1; continue
        if a.update:
            open(base + a.ext, "w").write(out)
            if err: open(base + ".diag", "w").write(err)
            elif os.path.exists(base + ".diag"): os.remove(base + ".diag")
            print("updated", os.path.basename(src)); continue
        exp = open(base + a.ext).read() if os.path.exists(base + a.ext) else None
        expd = open(base + ".diag").read() if os.path.exists(base + ".diag") else ""
        ok = exp == out and expd == err
        print(f"{'PASS' if ok else 'FAIL'} {os.path.basename(src)}")
        if not ok:
            failures += 1
            for l in list(difflib.unified_diff((exp or "").splitlines(), out.splitlines(), "expected", "actual", lineterm=""))[:40]: print("   " + l)
            if expd != err: print("   diagnostics expected:\n" + expd + "   actual:\n" + err)
    sys.exit(1 if failures else 0)
if __name__ == "__main__": main()
