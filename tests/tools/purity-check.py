#!/usr/bin/env python3
"""Checks the purity classification (Foundation 9.3, plan/d_design.md D2): the committed artifact doc/purity.md and
the module src/sema/primitives.a68 are what the generator produces from the prelude texts, every eligible routine
and operator is accepted inside ASYNC by the effects pass, and every ineligible one is rejected.
Usage: purity-check.py --tool PA68EFFECTS --flags "..." """
import argparse, os, re, subprocess, sys, tempfile, filecmp, shutil
import limited   # (the watcher on the memory in use of the programs this tool starts)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True); ap.add_argument("--flags", default="")
    a = ap.parse_args()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    gen = os.path.join(root, "rt", "prelude", "gen_classification.py")
    problems = []
    with tempfile.TemporaryDirectory(prefix="pa68purity.") as tmp:
        # a fresh generation beside the tests, compared with the committed files: the check writes nothing into the tree
        # (it used to regenerate in place and write the old text back: the module's new time stamp made the next make
        # rebuild the compiler, the runtime and stage 1 in the middle of a validation, 2026-11-11)
        r = subprocess.run([sys.executable, gen, "--tests", tmp, "--out", tmp], capture_output=True, text=True, cwd=root)
        if r.returncode != 0: problems.append("generator failed: " + r.stderr.strip()[:300])
        for f in ("doc/purity.md", "src/sema/primitives.a68"):
            new = open(os.path.join(tmp, f)).read() if os.path.exists(os.path.join(tmp, f)) else None
            if new != open(os.path.join(root, f)).read(): problems.append(f"{f} is out of date (run make classification)")
        def run(path):
            p = subprocess.run([a.tool] + a.flags.split() + [path], capture_output=True, text=True, timeout=300)
            return [l for l in p.stderr.splitlines() if ": error " in l]
        good = run(os.path.join(tmp, "eligible_calls.a68"))
        if good: problems.append(f"{len(good)} diagnostics for eligible calls, first: {good[0][-160:]}")
        bad = run(os.path.join(tmp, "ineligible_calls.a68"))
        n = int(open(os.path.join(tmp, "ineligible_count.txt")).read())
        codes = {re.search(r"error (E-[A-Z]+-\d+)", l).group(1) for l in bad if re.search(r"error (E-[A-Z]+-\d+)", l)}
        if len(bad) < n: problems.append(f"{len(bad)} diagnostics for {n} ineligible calls")
        if not codes <= {"E-EFF-2", "E-EFF-3", "E-EFF-4"}: problems.append(f"unexpected codes {sorted(codes)}")
        summary = f"purity: {n} ineligible calls rejected ({', '.join(sorted(codes))}), eligible calls accepted"
    if problems: print("PURITY FAIL: " + "; ".join(problems)); sys.exit(1)
    print(summary)

if __name__ == "__main__":
    main()
