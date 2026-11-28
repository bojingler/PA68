#!/usr/bin/env python3
"""Lexer checks.

1. Golden tests: for every tests/lex/*.a68 with a sibling .tokens file, the dump of
   `pa68lex FILE` must equal the .tokens file (diagnostics go to .diag if expected).
2. Corpus sweep: every ALGOL 68 file found under the prerequisite cache (GCC's algol68
   testsuite, MCTS) must lex without diagnostics and survive the roundtrip check,
   unless listed in tests/lex/corpus-allow.txt (one basename per line: files that contain
   deliberate lexical errors).

Usage: lex-check.py --lexer BIN [--prereq DIR] [--update] TESTDIR
"""
import argparse, glob, os, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)
from profiles import corpus_flags   # (X155: corpus programs read in the Report profile)

def run_lexer(lexer, args, path, timeout=60):
    p = subprocess.run([lexer] + args + [path], capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr

def golden(lexer, testdir, update):
    failures = 0
    for src in sorted(glob.glob(os.path.join(testdir, "*.a68")) + glob.glob(os.path.join(testdir, "*.a68.md"))):
        base = src[:-7] if src.endswith(".a68.md") else os.path.splitext(src)[0]
        flags = []
        flagfile = base + ".flags"
        if os.path.exists(flagfile):
            flags = open(flagfile).read().split()
        rc, out, err = run_lexer(lexer, flags, src)
        err = err.replace(src, os.path.basename(src))
        want_out = base + ".tokens"
        want_err = base + ".diag"
        if update:
            open(want_out, "w").write(out)
            if err:
                open(want_err, "w").write(err)
            elif os.path.exists(want_err):
                os.remove(want_err)
            print(f"updated {os.path.basename(src)}")
            continue
        exp_out = open(want_out).read() if os.path.exists(want_out) else None
        exp_err = open(want_err).read() if os.path.exists(want_err) else ""
        ok = (exp_out == out) and (exp_err == err)
        print(f"{'PASS' if ok else 'FAIL'} {os.path.basename(src)}")
        if not ok:
            failures += 1
            if exp_out != out:
                import difflib
                for l in list(difflib.unified_diff((exp_out or "").splitlines(), out.splitlines(), "expected", "actual", lineterm=""))[:40]:
                    print("   " + l)
            if exp_err != err:
                print("   expected diagnostics:\n" + exp_err + "   actual diagnostics:\n" + err)
    return failures

def corpus(lexer, prereq, testdir):
    allow = set()
    allowfile = os.path.join(testdir, "corpus-allow.txt")
    if os.path.exists(allowfile):
        allow = {l.strip() for l in open(allowfile) if l.strip() and not l.startswith("#")}
    roots = [os.path.join(prereq, "gcc-testsuite", "algol68"), os.path.join(prereq, "a68-mcts")]
    files = []
    for r in roots:
        if os.path.isdir(r):
            for dirpath, _, names in os.walk(r):
                files += [os.path.join(dirpath, f) for f in names if f.endswith(".a68")]
    if not files:
        print("corpus: no files found under", prereq)
        return 0
    bad = 0
    for f in sorted(files):
        head = open(f, errors="replace").read(400)
        flags = ["--count", "--roundtrip", "--gnu"]
        if "fstropping=upper" not in head:
            flags.append("--supper")      # ga68's default regime
        flags += corpus_flags(f)
        rc, out, err = run_lexer(lexer, flags, f)
        if (rc != 0 or err) and os.path.basename(f) not in allow:
            bad += 1
            print(f"CORPUS FAIL {f}\n" + "\n".join("   " + l for l in err.splitlines()[:5]))
    print(f"corpus: {len(files)} files, {bad} unexpected failures")
    return bad

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lexer", required=True)
    ap.add_argument("--prereq", default=None)
    ap.add_argument("--update", action="store_true")
    ap.add_argument("testdir")
    a = ap.parse_args()
    failures = golden(a.lexer, a.testdir, a.update)
    if a.prereq and not a.update:
        failures += corpus(a.lexer, a.prereq, a.testdir)
    sys.exit(1 if failures else 0)

if __name__ == "__main__":
    main()
