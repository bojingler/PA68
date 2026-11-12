#!/usr/bin/env python3
"""Run ALGOL 68 programs on every available oracle and compare the results.

Oracles: ga68 (GNU Algol 68), a68g (Algol 68 Genie), pa68 (this project, once it exists).
Each program is compiled/interpreted, run with no input unless a `.in` file sits beside it,
and its stdout + exit status are compared across oracles and against a `.out` file if present.

Usage: run-oracles.py [--oracles ga68,a68g,pa68] [--prereq DIR] [--timeout S] FILE.a68 ...
"""
import argparse, os, shutil, subprocess, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)

def find_a68g(prereq):
    for cand in (shutil.which("a68g"), os.path.join(prereq, "a68g", "bin", "a68g")):
        if cand and os.access(cand, os.X_OK):
            return cand
    return None

def run(cmd, cwd, stdin_text, timeout):
    try:
        p = subprocess.run(cmd, cwd=cwd, input=stdin_text, capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return "timeout", "", ""

def oracle_ga68(src, workdir, stdin_text, timeout):
    exe = os.path.join(workdir, "prog_ga68")
    rc, out, err = run(["ga68", "-fstropping=upper", "-fcheck=all", src, "-o", exe], workdir, None, timeout)
    if rc != 0:
        return ("compile-error", rc, out + err)
    rc, out, err = run([exe], workdir, stdin_text, timeout)
    return ("ran", rc, out)

def oracle_a68g(a68g, src, workdir, stdin_text, timeout):
    rc, out, err = run([a68g, "--strict", "--quiet", src], workdir, stdin_text, timeout)
    return ("ran", rc, out if rc == 0 else out + err)

def oracle_pa68(src, workdir, stdin_text, timeout):
    pa68 = shutil.which("pa68")
    if not pa68:
        return None
    rc, out, err = run([pa68, "run", src], workdir, stdin_text, timeout)
    return ("ran", rc, out if rc == 0 else out + err)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oracles", default="ga68,a68g,pa68")
    ap.add_argument("--prereq", default=os.path.join(os.path.dirname(__file__), "..", "..", "..", "tmp"))
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    wanted = a.oracles.split(",")
    a68g = find_a68g(os.path.abspath(a.prereq))
    have = {"ga68": shutil.which("ga68") is not None, "a68g": a68g is not None, "pa68": shutil.which("pa68") is not None}
    oracles = [o for o in wanted if have.get(o)]
    print("oracles:", ", ".join(oracles) or "none")
    disagreements = 0
    for f in a.files:
        src = os.path.abspath(f)
        base = os.path.splitext(src)[0]
        stdin_text = open(base + ".in").read() if os.path.exists(base + ".in") else ""
        expected = open(base + ".out").read() if os.path.exists(base + ".out") else None
        results = {}
        with tempfile.TemporaryDirectory() as wd:
            for o in oracles:
                if o == "ga68":
                    results[o] = oracle_ga68(src, wd, stdin_text, a.timeout)
                elif o == "a68g":
                    results[o] = oracle_a68g(a68g, src, wd, stdin_text, a.timeout)
                elif o == "pa68":
                    results[o] = oracle_pa68(src, wd, stdin_text, a.timeout)
        outs = {o: r[2] for o, r in results.items() if r and r[0] == "ran"}
        distinct = set(outs.values())
        verdict = "agree" if len(distinct) <= 1 else "DISAGREE"
        if expected is not None and any(v != expected for v in outs.values()):
            verdict = "MISMATCH"
        if verdict != "agree":
            disagreements += 1
        print(f"{os.path.relpath(f)}: {verdict}  " + "  ".join(f"{o}={r[0]}/{r[1]}" for o, r in results.items() if r))
        if verdict != "agree":
            for o, r in results.items():
                if r:
                    print(f"  --- {o} ---\n" + "\n".join("  " + l for l in r[2].splitlines()[:20]))
            if expected is not None:
                print("  --- expected ---\n" + "\n".join("  " + l for l in expected.splitlines()[:20]))
    sys.exit(1 if disagreements else 0)

if __name__ == "__main__":
    main()
