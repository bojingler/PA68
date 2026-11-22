#!/usr/bin/env python3
"""The stage ladder fixpoint (observability O-5.4): for every source of the toolchain, the IR dump,
the generated C and the generated native text of stage 1 equal those of stage 2. Stage 1 is the compiler built by stage 0
through the C backend; stage 2 is what stage 1 produces from the same sources. Equality is byte
equality, and every one of the six compiles of a source must have succeeded: two dumps that fail alike are no fixpoint
(until 2026-11-11 they passed: the dumps were compared for equality only).
The sources are independent of each other: --jobs of them are compiled at once (the largest compile is the native
text under stage 0, about 30 GiB for the compiler); the lines come in the order of the sources whatever the order of
completion. A compile that runs longer than --timeout seconds is a failure.
Usage: fixpoint-check.py --stage0 DIR --stage1 DIR --out DIR [--modules M...] [--drivers D...] [--jobs N] [--timeout S]"""
import argparse, glob, os, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)
from concurrent.futures import ThreadPoolExecutor
import threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage0", required=True); ap.add_argument("--stage1", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--modules", nargs="*", default=[]); ap.add_argument("--drivers", nargs="*", default=[])
    ap.add_argument("--jobs", type=int, default=1); ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    drivers = a.drivers or sorted(glob.glob("src/driver/*.a68"))
    # (X134) the units of the standard environment among the modules (`make print-standard`) are given with --standard
    p = subprocess.run(["make", "-s", "print-standard"], capture_output=True, text=True)
    standard = p.stdout.split() if p.returncode == 0 else []
    def switch(m): return "--standard" if m in standard else "--prelude"
    preludes = [x for m in a.modules for x in (switch (m), m)]
    # (a source that is one of the modules, DRIVER, is compiled with the modules before it: a module indication is
    #  declared by one packet, E-MOD-12; it used to be given all of them, itself included)
    def given(d): return preludes if d not in a.modules else [x for m in a.modules[:a.modules.index(d)] for x in (switch (m), m)]
    def run(cmd):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=a.timeout)
            return p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            return "timeout", "", f"no end after {a.timeout} s: {' '.join(cmd[:1])}"
    def said(*results): return " ".join("".join(r[2] for r in results).split())[:200]   # what the compilers wrote, on one line
    def same_text(r1, r2, t1, t2):
        return r1[0] == 0 and r2[0] == 0 and os.path.exists(t1) and os.path.exists(t2) and open(t1, "rb").read() == open(t2, "rb").read()
    def one(d):
        base = os.path.join(a.out, os.path.basename(d)[:-4])
        c1, c2 = base + ".stage1.c", base + ".stage2.c"
        n1, n2 = base + ".stage1.s", base + ".stage2.s"
        for stale in (c1, c2, n1, n2):   # a compiler that fails must not leave the previous run's text to compare
            if os.path.exists(stale): os.remove(stale)
        r1 = run([os.path.join(a.stage0, "pa68c")] + given(d) + ["-o", c1, d])
        r2 = run([os.path.join(a.stage1, "pa68c")] + given(d) + ["-o", c2, d])
        ok = same_text(r1, r2, c1, c2)
        # the native text likewise: the emitter of a stage-1 compiler was run by no check before (a compiler built by the
        # C backend failed in it for days, X23)
        m1 = run([os.path.join(a.stage0, "pa68c"), "--native"] + given(d) + ["-o", n1, d])
        m2 = run([os.path.join(a.stage1, "pa68c"), "--native"] + given(d) + ["-o", n2, d])
        ok_native = same_text(m1, m2, n1, n2)
        i1 = run([os.path.join(a.stage0, "pa68ir")] + given(d) + ["--all", d])
        i2 = run([os.path.join(a.stage1, "pa68ir")] + given(d) + ["--all", d])
        dumped = i1[0] == 0 and i2[0] == 0 and i1[1] != "" and i2[1] != ""
        ok_ir = dumped and i1[1] == i2[1] and i1[2] == i2[2]
        line = (("PASS " if ok and ok_ir and ok_native else "FAIL ") + d
                + ("" if ok else "   (C differs or a compiler failed: " + said(r1, r2) + ")")
                + ("" if ok_native else "   (native text differs or a compiler failed: " + said(m1, m2) + ")")
                + ("" if ok_ir else ("   (IR dump differs)" if dumped else f"   (an IR dump failed: status {i1[0]} and {i2[0]}: " + said(i1, i2) + ")")))
        return line, ok and ok_ir and ok_native
    bad = 0
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        for line, good in ex.map(one, drivers):
            print(line, flush=True)
            if not good: bad += 1
    print(f"fixpoint: {len(drivers)} sources, {bad} differences")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
