#!/usr/bin/env python3
"""Generic corpus sweep: run TOOL --count [flags] on every ALGOL 68 file of the prerequisite
corpora; a nonzero status or any stderr is a failure unless the basename is allowlisted.
Files without 'fstropping=upper' get --supper; the ga68 corpora get --gnu and --standard
rt/prelude/ga68compat.a68 in addition to the flags given.
The files are independent of each other: --jobs of them run at once (the tool is one process a file and writes nothing);
the failures are reported in the order of the sorted file names, whatever the order of completion.
Usage: corpus-check.py --tool BIN --prereq DIR [--flags "..."] [--allow FILE] [--own FILE...] [--jobs N]"""
import argparse, os, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)
from profiles import corpus_flags   # (X155: corpus programs read in the Report profile)
from concurrent.futures import ThreadPoolExecutor
import threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True); ap.add_argument("--prereq", required=True)
    ap.add_argument("--flags", default=""); ap.add_argument("--allow", default=None)
    ap.add_argument("--gnu-prelude", default=None); ap.add_argument("--own", nargs="*", default=[])
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    allow = set(); prefixes = []
    if a.allow and os.path.exists(a.allow):
        for l in open(a.allow):
            if l.strip() and not l.startswith("#"):
                w = l.split()[0]
                (prefixes.append(w[:-1]) if w.endswith("*") else allow.add(w))
    def allowed(name): return name in allow or any(name.startswith(p) for p in prefixes)
    files = list(a.own)
    for root in (os.path.join(a.prereq, "gcc-testsuite", "algol68"), os.path.join(a.prereq, "a68-mcts")):
        for dirpath, _, names in os.walk(root):
            files += [os.path.join(dirpath, n) for n in names if n.endswith(".a68")]
    def one(path):
        head = open(path, errors="replace").read(400)
        flags = ["--count"] + a.flags.split()
        if path.startswith(a.prereq):
            flags.append("--gnu")
            if a.gnu_prelude: flags += ["--standard", a.gnu_prelude]
            if "fstropping=upper" not in head: flags.append("--supper")
            flags += corpus_flags(path)
        p = subprocess.run([a.tool] + flags + [path], capture_output=True, text=True, timeout=120)
        failed = p.returncode != 0 or any(": warning " not in l for l in p.stderr.splitlines())   # warnings are not failures #
        must_refuse = "dg-error" in open(path, errors="replace").read()
        if must_refuse:
            failed = p.returncode < 0 or p.returncode >= 128   # expected to be rejected; only a crash counts #
        return path, failed, p, must_refuse
    bad = 0; to_refuse = accepted = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for path, failed, p, must_refuse in ex.map(one, sorted(files)):
            to_refuse += must_refuse; accepted += must_refuse and p.returncode == 0
            if failed and not allowed(os.path.basename(path)):
                bad += 1
                print(f"CORPUS FAIL {path}\n" + "\n".join("   " + l for l in p.stderr.splitlines()[:4]) + (f"\n   status {p.returncode}" if p.returncode != 0 else ""))   # (always: a failure without a diagnostic line said nothing, 2026-11-10)
    # (told, not judged: a pass may come before the one that would refuse the program, and many of these are of GNU Algol 68's dialect)
    print(f"corpus: of {to_refuse} programs that must be refused (dg-error) this pass accepts {accepted}")
    print(f"corpus: {len(files)} files, {bad} unexpected failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
