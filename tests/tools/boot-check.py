#!/usr/bin/env python3
"""Neutralizer checks.

1. Identity: files that contain no extension constructs and no pragmats must come out of the
   neutralizer byte for byte unchanged (the bootstrap base sources are such files).
2. Boot tests: every tests/boot/*.a68 is neutralized (with the switches of FILE.flags beside it), compiled with
   ga68, run, and its output compared with the sibling .out file.  Line numbers must be preserved: the neutralized text
   has exactly as many lines as the source.

Usage: boot-check.py --neutralizer BIN --identity FILE... -- TESTDIR
"""
import argparse, glob, os, subprocess, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)

def neutralize(binary, src, dst, flags=()):
    p = subprocess.run([binary] + list(flags) + [src, "-o", dst], capture_output=True, text=True)
    return p.returncode, p.stderr

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--neutralizer", required=True)
    ap.add_argument("--identity", nargs="*", default=[])
    ap.add_argument("testdir")
    a = ap.parse_args()
    failures = 0
    with tempfile.TemporaryDirectory() as wd:
        for f in a.identity:
            out = os.path.join(wd, "id.a68")
            rc, err = neutralize(a.neutralizer, f, out)
            same = rc == 0 and open(f).read() == open(out).read()
            print(f"{'PASS' if same else 'FAIL'} identity {os.path.relpath(f)}")
            if not same:
                failures += 1
                print(err)
        for src in sorted(glob.glob(os.path.join(a.testdir, "*.a68")) + glob.glob(os.path.join(a.testdir, "*.a68.md"))):
            base = src[:-7] if src.endswith(".a68.md") else os.path.splitext(src)[0]
            gen = os.path.join(wd, os.path.basename(base) + ".a68")
            exe = os.path.join(wd, "prog")
            flags = open(base + ".flags").read().split() if os.path.exists(base + ".flags") else []   # (X155: --report) #
            rc, err = neutralize(a.neutralizer, src, gen, flags)
            ok = rc == 0
            why = err
            if ok and open(src).read().count("\n") != open(gen).read().count("\n"):
                ok, why = False, "line count changed"
            if ok:
                p = subprocess.run(["ga68", "-fstropping=upper", "-fcheck=all", gen, "-o", exe], capture_output=True, text=True)
                if p.returncode != 0:
                    ok, why = False, "ga68: " + p.stderr
            if ok:
                p = subprocess.run([exe], capture_output=True, text=True, timeout=60)
                expected = open(base + ".out").read() if os.path.exists(base + ".out") else ""
                if p.returncode != 0 or p.stdout != expected:
                    ok, why = False, f"exit {p.returncode}\n--- got ---\n{p.stdout}--- expected ---\n{expected}"
            print(f"{'PASS' if ok else 'FAIL'} boot {os.path.basename(src)}")
            if not ok:
                failures += 1
                print("\n".join("   " + l for l in why.splitlines()[:30]))
                if os.path.exists(gen):
                    print("   --- neutralized ---")
                    print("\n".join("   " + l for l in open(gen).read().splitlines()[:40]))
    sys.exit(1 if failures else 0)

if __name__ == "__main__":
    main()
