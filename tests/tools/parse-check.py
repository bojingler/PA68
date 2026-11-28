#!/usr/bin/env python3
"""Parser checks: golden dumps for tests/syntax/*.a68 and a corpus sweep.

Every corpus file (GCC testsuite, MCTS, our own sources) must parse without diagnostics
unless its basename is listed in tests/syntax/corpus-allow.txt (deliberate syntax errors).

Usage: parse-check.py --parser BIN [--prereq DIR] [--update] TESTDIR
"""
import argparse, glob, os, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)
from profiles import corpus_flags   # (X155: corpus programs read in the Report profile)

def run(binary, args, path):
    p = subprocess.run([binary] + args + [path], capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout, p.stderr

def golden(binary, testdir, update):
    failures = 0
    for src in sorted(glob.glob(os.path.join(testdir, "*.a68"))):
        base = os.path.splitext(src)[0]
        flags = open(base + ".flags").read().split() if os.path.exists(base + ".flags") else []
        rc, out, err = run(binary, flags, src)
        err = err.replace(src, os.path.basename(src))
        if update:
            open(base + ".tree", "w").write(out)
            if err: open(base + ".diag", "w").write(err)
            elif os.path.exists(base + ".diag"): os.remove(base + ".diag")
            print("updated", os.path.basename(src)); continue
        exp = open(base + ".tree").read() if os.path.exists(base + ".tree") else None
        expd = open(base + ".diag").read() if os.path.exists(base + ".diag") else ""
        ok = exp == out and expd == err
        print(f"{'PASS' if ok else 'FAIL'} {os.path.basename(src)}")
        if not ok:
            failures += 1
            import difflib
            for l in list(difflib.unified_diff((exp or "").splitlines(), out.splitlines(), "expected", "actual", lineterm=""))[:40]:
                print("   " + l)
            if expd != err: print("   diagnostics:\n" + err)
    return failures

def corpus(binary, prereq, testdir, own):
    allow = set()
    f = os.path.join(testdir, "corpus-allow.txt")
    if os.path.exists(f):
        allow = {l.split()[0] for l in open(f) if l.strip() and not l.startswith("#")}
    files = list(own)
    for root in (os.path.join(prereq, "gcc-testsuite", "algol68"), os.path.join(prereq, "a68-mcts")):
        for dirpath, _, names in os.walk(root):
            files += [os.path.join(dirpath, n) for n in names if n.endswith(".a68")]
    bad = 0; total = 0
    for path in sorted(files):
        total += 1
        head = open(path, errors="replace").read(400)
        flags = ["--count", "--gnu"]
        if "fstropping=upper" not in head and path.startswith(prereq):
            flags.append("--supper")
        if path.startswith(prereq): flags += corpus_flags(path)
        elif os.path.exists(os.path.splitext(path)[0] + ".flags"): flags += open(os.path.splitext(path)[0] + ".flags").read().split()   # (an own file: its switches, X155's --report)
        rc, out, err = run(binary, flags, path)
        err = "".join(l + "\n" for l in err.splitlines() if ": warning " not in l)   # (a warning is no failure: W-separator)
        if (rc != 0 or err) and os.path.basename(path) not in allow:
            bad += 1
            print(f"CORPUS FAIL {path}\n" + "\n".join("   " + l for l in err.splitlines()[:4]))
    print(f"corpus: {total} files, {bad} unexpected failures")
    return bad

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parser", required=True)
    ap.add_argument("--prereq")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--own", nargs="*", default=[])
    ap.add_argument("testdir")
    a = ap.parse_args()
    failures = golden(a.parser, a.testdir, a.update)
    if a.prereq and not a.update:
        failures += corpus(a.parser, a.prereq, a.testdir, a.own)
    sys.exit(1 if failures else 0)

if __name__ == "__main__":
    main()
