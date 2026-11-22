#!/usr/bin/env python3
"""A hole onto a C function that does not exist, and a link pragmat for a library that does not (spec/foreign_interface.md
7; WP F): the engines differ here by design, so the run tests, which every engine must pass alike, cannot hold the
cases.  A function: a compiled program does not link, and the linker names the function; the interactive engine
cannot load the object of the input; the reference engine, which finds a function when it is called, runs up to the
call and fails there.  A library (--library): no engine runs anything of the program, each says which library it
lacks.  A code that is no character (--character): the compiled engines hold the bits a C function gives them and
run the program to its end; the reference engine keeps characters as characters and fails the call that brought
the code, in an orderly way.  No engine may crash.
Usage: ffi-check.py --build STAGE0 [--flags "..."] [--symbol NAME | --library NAME | --character] FILE"""
import argparse, os, shutil, sys, tempfile
from limited import run_limited

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True, help="the directory of the engines")
    ap.add_argument("--flags", default="--standard rt/prelude/standard.a68")
    ap.add_argument("--symbol", default="pa68_no_such_function")
    ap.add_argument("--library", default="", help="the library of a link pragmat that does not exist (in the place of a function)")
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
        named = a.library or a.symbol
        if named not in p.stderr: fail(engine, f"the diagnostic does not name {named}", p); continue
        if a.library:
            # nothing links: the reference engine and the interactive one say so themselves (status 3), the wrappers after the linker
            if p.returncode != 3: fail(engine, "a program whose library is missing must end with status 3", p)
            elif p.stdout != "": fail(engine, f"the program printed {p.stdout!r} although its library is missing", p)
        elif engine == "pa68run":
            # the reference engine: the program runs up to the call, the failure is the call's
            if p.returncode != 70 or "F-implementation" not in p.stderr: fail(engine, "no failure of class implementation at the call", p)
            elif p.stdout != "before\n": fail(engine, f"the output before the call is {p.stdout!r}", p)
        else:
            # compiled: the program is never run
            if p.returncode == 0: fail(engine, "a program without its C function was built and run", p)
            elif p.stdout != "": fail(engine, f"the program printed {p.stdout!r} although it cannot be linked", p)
    print(f"ffi: {a.file} on 4 engines, {bad} unexpected outcomes")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
