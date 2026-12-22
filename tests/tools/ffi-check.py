#!/usr/bin/env python3
"""Where the engines differ by design, so that the run tests, which every engine must pass alike, cannot hold the cases
(WP F).  A code that is no character (--character): the compiled engines hold the bits a C function gives them and
run the program to its end; the reference engine keeps characters as characters and fails the call that brought
the code, in an orderly way.  What only the reference engine refuses (--reference-fails).  No engine may crash.
(X235) A C function that does not exist and a library that does not are no longer such cases: every engine refuses
the program before anything of it runs, with one line (tests/tools/libs-check.py holds them).
Usage: ffi-check.py --build STAGE0 [--flags "..."] (--character | --reference-fails TEXT) FILE"""
import argparse, os, shutil, sys, tempfile
from limited import run_limited

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True, help="the directory of the engines")
    ap.add_argument("--flags", default="--standard rt/prelude/standard.a68")
    ap.add_argument("--character", action="store_true", help="the program's C functions yield and store codes that are no characters")
    ap.add_argument("--reference-fails", default=None, metavar="TEXT",
                    help="the program does what only the reference engine refuses (a failure of class implementation whose message has TEXT)")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("file")
    a = ap.parse_args()
    bad = 0
    def fail(engine, what, p):
        nonlocal bad
        bad += 1
        print(f"FFI FAIL {engine} on {a.file}: {what}\n   status {p.returncode}\n" + "\n".join("   " + l for l in p.stderr.splitlines()[:4]))
    for engine in ("pa68run", "pa68crun", "pa68nrun", "pa68jrun"):
        tmp = tempfile.mkdtemp(prefix="pa68ffi.")   # what a wrapper leaves when it fails goes with the directory
        try:
            p = run_limited([os.path.join(a.build, engine)] + a.flags.split() + [a.file], a.timeout, env=dict(os.environ, TMPDIR=tmp))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if not isinstance(p.returncode, int) or p.returncode < 0 or p.returncode >= 128: fail(engine, "the engine did not end by itself", p); continue
        if a.character or a.reference_fails:
            text = a.reference_fails or "no character"
            if engine == "pa68run":
                if p.returncode != 70 or "F-implementation" not in p.stderr or text not in p.stderr: fail(engine, f"no failure of class implementation that says: {text}", p)
                elif not p.stdout.endswith("before\n") or "after" in p.stdout: fail(engine, f"the output up to the call is {p.stdout!r}", p)
            elif p.returncode != 0 or not (p.stdout.splitlines() or [""])[-1].startswith("after"): fail(engine, "a compiled engine did not run the program to its end", p)
            continue
        fail(engine, "no mode given (--character or --reference-fails)", p)
    print(f"ffi: {a.file} on 4 engines, {bad} unexpected outcomes")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
