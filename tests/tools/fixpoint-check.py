#!/usr/bin/env python3
"""The stage ladder fixpoint (observability O-5.4): for every source of the toolchain, the IR dump,
the generated C and the generated native text of stage 1 equal those of stage 2. Stage 1 is the compiler built by stage 0
through the C backend; stage 2 is what stage 1 produces from the same sources. Equality is byte
equality. Usage: fixpoint-check.py --stage0 DIR --stage1 DIR --out DIR [--modules M...] [--drivers D...]"""
import argparse, glob, os, subprocess, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage0", required=True); ap.add_argument("--stage1", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--modules", nargs="*", default=[]); ap.add_argument("--drivers", nargs="*", default=[])
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    drivers = a.drivers or sorted(glob.glob("src/driver/*.a68"))
    preludes = [x for m in a.modules for x in ("--prelude", m)]
    bad = 0
    def run(cmd):
        p = subprocess.run(cmd, capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr
    for d in drivers:
        base = os.path.join(a.out, os.path.basename(d)[:-4])
        c1, c2 = base + ".stage1.c", base + ".stage2.c"
        for stale in (c1, c2):   # a compiler that fails must not leave the previous run's text to compare
            if os.path.exists(stale): os.remove(stale)
        r1 = run([os.path.join(a.stage0, "pa68c")] + preludes + ["-o", c1, d])
        r2 = run([os.path.join(a.stage1, "pa68c")] + preludes + ["-o", c2, d])
        ok = r1[0] == 0 and r2[0] == 0 and os.path.exists(c1) and os.path.exists(c2) and open(c1, "rb").read() == open(c2, "rb").read()
        # the native text likewise: the emitter of a stage-1 compiler was run by no check before (a compiler built by the
        # C backend failed in it for days, X23)
        n1, n2 = base + ".stage1.s", base + ".stage2.s"
        for stale in (n1, n2):
            if os.path.exists(stale): os.remove(stale)
        m1 = run([os.path.join(a.stage0, "pa68c"), "--native"] + preludes + ["-o", n1, d])
        m2 = run([os.path.join(a.stage1, "pa68c"), "--native"] + preludes + ["-o", n2, d])
        ok_native = m1[0] == 0 and m2[0] == 0 and os.path.exists(n1) and os.path.exists(n2) and open(n1, "rb").read() == open(n2, "rb").read()
        i1 = run([os.path.join(a.stage0, "pa68ir")] + preludes + ["--all", d])
        i2 = run([os.path.join(a.stage1, "pa68ir")] + preludes + ["--all", d])
        ok_ir = i1[0] == i2[0] and i1[1] == i2[1] and i1[2] == i2[2]
        print(("PASS " if ok and ok_ir and ok_native else "FAIL ") + d + ("" if ok else "   (C differs or a compiler failed: " + (r1[2] + r2[2]).strip()[:200] + ")")
              + ("" if ok_native else "   (native text differs or a compiler failed: " + (m1[2] + m2[2]).strip()[:200] + ")") + ("" if ok_ir else "   (IR dump differs)"))
        if not (ok and ok_ir and ok_native): bad += 1
    print(f"fixpoint: {len(drivers)} sources, {bad} differences")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
