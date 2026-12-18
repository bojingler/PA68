#!/usr/bin/env python3
"""Differential run of two or more engines over the execute corpora and the own programs: every
program runs under every engine with the same options, and the exit status, the standard output and
the standard error (file names reduced to their basenames) must agree with the first engine's. The
corpora carry no goldens, so this compares what the goldens leave open (spec 10.7). Allowlisted
programs are skipped (nondeterministic by nature, or known to fail on one engine); --variant adds a
pass with extra options (a check set, say) for every program.
Usage: diff-check.py --engines BIN BIN... --prereq DIR [--flags "..."] [--gnu-prelude F] [--allow FILE...]
       [--own FILE...] [--variant=--opt ...]... [--jobs N] [--timeout S] [--no-corpus]"""
import argparse, os, re, shutil, signal, subprocess, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)
from profiles import corpus_flags   # (X155: corpus programs read in the Report profile)
import threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)

def tool_crashed(err):
    """the stage-0 tool (built by ga68) died on its own runtime check, or gcc on an internal error, or the system's assembler
    refused gcc's text (limited.tool_crashed has the cases): not the program's result"""
    return limited.tool_crashed(err)
from concurrent.futures import ThreadPoolExecutor

def read_allow(files):
    allow, prefixes = set(), []
    for f in files:
        if not os.path.exists(f): continue
        for l in open(f):
            if l.strip() and not l.startswith("#"):
                w = l.split()[0].lstrip("!")   # ('!': a program run-check.py does not run at all; skipped here like the others)
                (prefixes.append(w[:-1]) if w.endswith("*") else allow.add(w))
    return lambda name: name in allow or any(name.startswith(p) for p in prefixes)

def first_difference(a, b):
    """the first differing line of two texts, as a short report"""
    la, lb = a.splitlines(), b.splitlines()
    for k in range(max(len(la), len(lb))):
        x = la[k] if k < len(la) else "<end>"; y = lb[k] if k < len(lb) else "<end>"
        if x != y: return f"line {k + 1}: {x[:70]!r} vs {y[:70]!r}"
    return "trailing newline"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engines", nargs="+", required=True); ap.add_argument("--prereq", required=True)
    ap.add_argument("--flags", default=""); ap.add_argument("--allow", nargs="*", default=[])
    ap.add_argument("--gnu-prelude", default=None); ap.add_argument("--own", nargs="*", default=[])
    ap.add_argument("--variant", action="append", default=[], help="extra options for one more pass over every program")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--no-corpus", action="store_true", help="only the --own programs, not the corpora under --prereq")
    a = ap.parse_args()
    if len(a.engines) < 2: ap.error("two or more engines")
    allowed = read_allow(a.allow)
    files = list(a.own)
    for root in ([] if a.no_corpus else [os.path.join(a.prereq, "gcc-testsuite", "algol68", "execute"), os.path.join(a.prereq, "a68-mcts", "execute")]):
        for dirpath, _, names in os.walk(root):
            files += [os.path.join(dirpath, n) for n in names if n.endswith(".a68")]
    files = sorted(f for f in files if not allowed(os.path.basename(f)))
    variants = [[]] + [v.split() for v in a.variant]
    flakes = []
    def run_once(engine, flags, path):
        tmp = tempfile.mkdtemp(prefix="pa68diff.")   # a TMPDIR of its own for every run, as in run-check.py
        proc = limited.watched(subprocess.Popen([engine] + flags + [path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True,
                                                env=dict(os.environ, TMPDIR=tmp)))
        try:
            out, err = proc.communicate(timeout=a.timeout); rc = proc.returncode
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL); proc.communicate()
            rc, out, err = "timeout", "", ""
        why = limited.verdict(proc)
        if why: rc, out, err = "memory", "", why   # (ended by the watcher for the memory it had in use)
        shutil.rmtree(tmp, ignore_errors=True)
        return rc, out, err
    def run(engine, flags, path):
        rc, out, err = run_once(engine, flags, path)
        if tool_crashed(err):   # the stage-0 tool itself died (journal 2026-11-07): once more, and the flake is counted, not the program
            flakes.append(f"{os.path.basename(engine)} {path}: {err.strip().splitlines()[0][:120]}")
            rc, out, err = run_once(engine, flags, path)
        return rc, out, err.replace(path, os.path.basename(path))
    def one(job):
        path, variant = job
        head = open(path, errors="replace").read(400)
        stem = path[:-7] if path.endswith(".a68.md") else path[:-4]
        flags = a.flags.split() + ["--gnu"]
        if a.gnu_prelude: flags += ["--standard", a.gnu_prelude]
        if path.startswith(a.prereq) and "fstropping=upper" not in head: flags.append("--supper")
        if path.startswith(a.prereq): flags += corpus_flags(path)
        if os.path.exists(stem + ".flags"): flags += open(stem + ".flags").read().split()
        if "--no-gnu" in flags: flags = [f for f in flags if f not in ("--gnu", "--no-gnu")]   # (X223) as run-check.py: a program in PA/68's own dialect #
        flags += variant
        results = [run(e, flags, path) for e in a.engines]
        rc0, out0, err0 = results[0]; lines = []
        for e, (rc, out, err) in zip(a.engines[1:], results[1:]):
            name = os.path.basename(e)
            if rc != rc0: lines.append(f"{name}: status {rc0} vs {rc}")
            if out != out0: lines.append(f"{name}: stdout differs, " + first_difference(out0, out))
            if err != err0: lines.append(f"{name}: stderr differs, " + first_difference(err0, err))
        return path, variant, lines
    jobs = [(f, v) for v in variants for f in files]
    bad = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for path, variant, lines in ex.map(one, jobs):
            if lines:
                bad += 1
                tag = f"  (with {' '.join(variant)})" if variant else ""
                print(f"DIFF {path}{tag}\n" + "\n".join("   " + l for l in lines))
    print(f"diff: {len(files)} programs x {len(variants)} variants over {len(a.engines)} engines, {bad} differences")
    for f in flakes: print("FLAKE (stage-0 tool crashed, rerun clean) " + f)
    if flakes: print(f"flakes: {len(flakes)} stage-0 tool crashes rerun")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
