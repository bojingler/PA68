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
from concurrent.futures import ThreadPoolExecutor

# the modules in dependency order (ACCESS lines); the last two preludes of every program are the
# standard prelude and the GNU names SYSIO is built on
MODULES = ["rt/prelude/standard.a68", "rt/prelude/ga68compat.a68", "src/sysio/sysio.a68", "src/lex/lexer.a68",
           "src/boot/neutralize.a68", "src/syntax/skeleton.a68", "src/syntax/parser.a68", "src/syntax/compilation.a68",
           "src/sema/modes.a68", "src/sema/ident.a68", "src/sema/coerce.a68", "src/sema/scope.a68", "src/sema/primitives.a68", "src/sema/effects.a68",
           "src/ir/ir.a68", "src/ir/lower.a68", "src/ir/opt.a68", "src/sysio/platform_pa68.a68", "rt/prelude/jit_pa68.a68", "rt/core/bignum.a68", "rt/core/realmath.a68", "rt/core/numtext.a68", "src/engine/widenum.a68", "src/engine/values.a68", "src/engine/interp.a68",
           "src/backend/cheader.a68", "src/backend/cgen.a68", "src/backend/targets.a68", "src/backend/amdsysv.a68", "src/backend/native.a68", "src/driver/driver.a68"]
STD = ["--prelude", "rt/prelude/standard.a68"]
GNU = STD + ["--gnu", "--prelude", "rt/prelude/ga68compat.a68"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--run", action="store_true")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args()
    preludes = [x for m in MODULES for x in ("--prelude", m)]
    ir, run = os.path.join(a.build, "pa68ir"), os.path.join(a.build, "pa68run")
    def sh(cmd):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=a.timeout)
            return p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            return "timeout", "", ""
    bad = []
    def lower(driver):
        rc, out, err = sh([ir] + preludes + ["--count", driver])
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
        rc, out, err = sh([sys.executable, "tests/tools/forward-use.py", a.build, source] + [x for m in before for x in ("--prelude", m)])
        return f"forward {source}", rc == 0 and out.strip().endswith(": 0"), (out + err).strip()[:1200]
    jobs += [lambda k=k: forward(MODULES[k], MODULES[:k]) for k in range(2, len(MODULES))]
    jobs += [lambda d=d: forward(d, MODULES) for d in sorted(glob.glob("src/driver/*.a68"))]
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
