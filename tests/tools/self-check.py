#!/usr/bin/env python3
"""Self-application: the compiler's own sources through its own front end, and the compiler
interpreted by the reference engine against the compiled tools.
Fast (default): every driver, linked with all modules as preludes, lowers to verified IR with no
diagnostics; no module, driver or library applies an identifier before its declaration is elaborated
(forward-use.py); the interpreted parser reproduces the compiled parser's output.
--run: the interpreted lowering and the interpreted engine reproduce the compiled tools' output on
the own test programs (minutes; the jobs run in parallel).
Usage: self-check.py --build STAGE0_DIR [--run] [--jobs N]"""
import argparse, glob, os, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)
from concurrent.futures import ThreadPoolExecutor
import threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)

# the modules in dependency order (ACCESS lines) come from the Makefile's ALL_MODULES (--modules, or `make print-modules`):
# a list copied here by hand had lost rt/core/realmathl.a68 (2026-11-11); the first two are the standard prelude and
# the GNU names SYSIO is built on
STD = ["--standard", "rt/prelude/standard.a68"]
GNU = STD + ["--gnu", "--standard", "rt/prelude/ga68compat.a68"]
# (X134) the units of the standard environment among the modules (`make print-standard`) are given with --standard
def standard_units():
    p = subprocess.run(["make", "-s", "print-standard"], capture_output=True, text=True)
    return p.stdout.split() if p.returncode == 0 else []

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--run", action="store_true")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--modules", nargs="*", default=[])
    a = ap.parse_args()
    MODULES = a.modules or subprocess.run(["make", "-s", "print-modules"], capture_output=True, text=True, check=True).stdout.split()
    if len(MODULES) < 2 or not all(os.path.exists(m) for m in MODULES): sys.exit("self-check: no module list (--modules, or make print-modules)")
    STANDARD = standard_units()
    def switch(m): return "--standard" if m in STANDARD else "--prelude"
    preludes = [x for m in MODULES for x in (switch (m), m)]
    ir, run = os.path.join(a.build, "pa68ir"), os.path.join(a.build, "pa68run")
    def sh(cmd):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=a.timeout)
            return p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            return "timeout", "", ""
    bad = []
    # (a source of src/driver that is a module itself, DRIVER, is given the modules before it: a module indication is
    #  declared by one packet, E-MOD-12; it used to be given all of them, itself included)
    def given(source): return preludes if source not in MODULES else [x for m in MODULES[:MODULES.index(source)] for x in (switch (m), m)]
    def lower(driver):
        rc, out, err = sh([ir] + given(driver) + ["--count", driver])
        ok = rc == 0 and out.strip().endswith("0 faults, 0 diagnostics") and not err.strip()
        return f"lower {driver}", ok, (out + err).strip()
    def same(label, compiled, interpreted):
        rc1, out1, err1 = sh(compiled); rc2, out2, err2 = sh(interpreted)
        ok = (rc1, out1, err1) == (rc2, out2, err2)
        detail = "" if ok else f"compiled rc={rc1} interpreted rc={rc2}\n" + (err2 or out2)[:600]
        return label, ok, detail
    jobs = [lambda d=d: lower(d) for d in sorted(glob.glob("src/driver/*.a68"))]
    # no application is elaborated before the declaration it identifies (tests/tools/forward-use.py): every module with the
    # modules before it, every driver with all of them, the libraries with the standard prelude
    def forward(source, before):
        rc, out, err = sh([sys.executable, "tests/tools/forward-use.py", a.build, source] + [x for m in before for x in (switch (m), m)])
        return f"forward {source}", rc == 0 and out.strip().endswith(": 0"), (out + err).strip()[:1200]
    # (a unit of the standard environment is no program: X134, E-MOD-16; the first two are the standard prelude and the GNU names)
    jobs += [lambda k=k: forward(MODULES[k], MODULES[:k]) for k in range(2, len(MODULES)) if MODULES[k] not in STANDARD]
    jobs += [lambda d=d: forward(d, MODULES) for d in sorted(glob.glob("src/driver/*.a68")) if d not in MODULES]
    jobs += [lambda l=l: forward(l, MODULES[:1]) for l in sorted(glob.glob("rt/lib/*.a68"))]
    jobs.append(lambda: same("interpreted pa68parse tests/run/files.a68",
                             [os.path.join(a.build, "pa68parse"), "tests/run/files.a68"],
                             [run] + preludes + ["src/driver/pa68parse.a68", "tests/run/files.a68"]))
    if a.run:
        jobs.append(lambda: same("interpreted pa68ir --count tests/ir/basics.a68",
                                 [ir] + STD + ["--count", "tests/ir/basics.a68"],
                                 [run] + preludes + ["src/driver/pa68ir.a68"] + STD + ["--count", "tests/ir/basics.a68"]))
        for prog in sorted(glob.glob("tests/run/*.a68")):
            jobs.append(lambda prog=prog: same(f"interpreted pa68run {prog}",
                                               [run] + GNU + [prog], [run] + preludes + ["src/driver/pa68run.a68"] + GNU + [prog]))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for label, ok, detail in ex.map(lambda j: j(), jobs):
            print(("PASS " if ok else "FAIL ") + label + ("" if ok else "\n   " + detail.replace("\n", "\n   ")))
            if not ok: bad.append(label)
    print(f"self: {len(jobs)} checks, {len(bad)} failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
