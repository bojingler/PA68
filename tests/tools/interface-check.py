#!/usr/bin/env python3
"""interface-check.py: what a program's compilation does against the interfaces of its modules is what it does against
their sources (M3, plan/m3_design.md 10: declarations against sources, and the optimiser across objects).

For every directory given (the module packets and main.a68, or a directory of such directories): the program is compiled
natively with --opt --explain-opt twice, once with the modules' sources beside it (whole) and once against their
interfaces (each module compiled first with --module, retried until every one compiles: a module waits for the interfaces
of the modules it accesses).  What must be the same: the optimiser's account of the program's own routines (every note
whose position lies in main.a68: the calls put in place and the copies made, by the names of the routines) and every
diagnostic of the program.  Positions of other units are masked (the modules' sources are the interfaces' units).
A test whose program is refused against interfaces by design names it otherwise (tests/sep/keys: both.a68).
Usage: interface-check.py BUILD DIR... [--jobs N]"""
import argparse, os, re, shutil, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
threading.stack_size(16 * 1024 * 1024)

def sh(cmd, cwd, limit=900):
    r = limited.run_limited(["bash", "-c", "ulimit -c 0; ulimit -s 8388608; " + cmd], limit, cwd=cwd)
    return r.returncode, r.stdout, r.stderr

def account(err):
    notes, diags = [], []
    for l in err.splitlines():
        if l.startswith("explain-opt: main.a68:"):
            # (an anonymous routine text is named by its number, which the routines of the modules' sources move)
            notes.append(re.sub(r"routine \d+", "routine N", re.sub(r"\(\d+ instructions[^)]*\)", "(N instructions)", l)))
        elif l.startswith("explain-opt:"): pass
        elif "main.a68:" in l: diags.append(l)
    return sorted(notes), diags

def one(build, d, scratch):
    s0 = os.path.join(build, "stage0")
    name = os.path.basename(d.rstrip("/"))
    w = tempfile.mkdtemp(prefix=name + ".whole.", dir=scratch); s = tempfile.mkdtemp(prefix=name + ".sep.", dir=scratch)
    try:
        for f in os.listdir(d):
            if f.endswith(".a68"):
                shutil.copy(os.path.join(d, f), w); shutil.copy(os.path.join(d, f), s)
        st, o, ew = sh(f'"{s0}/pa68c" --native --opt --explain-opt -o w.s main.a68', w)
        mods = [f for f in sorted(os.listdir(s)) if f.endswith(".a68") and f != "main.a68"]
        left = list(mods)
        for _ in range(len(mods) + 1):
            nxt = []
            for m in left:
                st2, o2, e2 = sh(f'"{s0}/pa68c" --native --opt --module -o {m[:-4]}.s {m}', s)
                if st2 != 0: nxt.append(m)
            if len(nxt) == len(left): break
            left = nxt
        if left: return name, f"FAIL {name}: modules do not compile for linking: {left}"
        st3, o3, es = sh(f'"{s0}/pa68c" --native --opt --explain-opt -o s.s main.a68', s)
        if st != st3: return name, f"FAIL {name}: status whole {st}, against interfaces {st3}"
        nw, dw = account(ew); ns, ds = account(es)
        if nw != ns or dw != ds:
            import difflib
            diff = "\n".join("  " + l for l in difflib.unified_diff(nw + dw, ns + ds, "whole", "interfaces", lineterm=""))
            return name, f"FAIL {name}\n{diff}"
        return name, f"PASS {name} ({len(nw)} notes)"
    finally:
        shutil.rmtree(w, ignore_errors=True); shutil.rmtree(s, ignore_errors=True)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("build"); ap.add_argument("dirs", nargs="+"); ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    dirs = []
    for d in a.dirs:
        if os.path.isfile(os.path.join(d, "main.a68")): dirs.append(os.path.abspath(d))
        else: dirs += sorted(os.path.abspath(os.path.join(d, x)) for x in os.listdir(d) if os.path.isfile(os.path.join(d, x, "main.a68")))
    scratch = tempfile.mkdtemp(prefix="ifcheck.", dir=os.environ.get("SEP_SCRATCH"))
    try:
        with ThreadPoolExecutor(max_workers=a.jobs) as pool: res = list(pool.map(lambda d: one(a.build, d, scratch), dirs))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    bad = 0
    for name, line in res:
        print(line); bad += line.startswith("FAIL")
    print(f"interface-check: {len(res) - bad} of {len(res)} the same")
    sys.exit(1 if bad else 0)

main()
