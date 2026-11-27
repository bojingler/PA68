#!/usr/bin/env python3
"""flake-check.py --build STAGE0 --prereq DIR: a harness runs a tool once more where the tool died on itself, and the
second run's verdict stands (limited.tool_crashed; V5, V12).  Shown with a C compiler of this tool's own, first on the
PATH, in front of the system's: tests/tools/run-check.py runs one small test (tests/run/round.a68) through an engine,
and the wrappers (pa68cc, pa68nc) call `cc` by its name.
  once    through C, the assembler refuses at the first call the text the C compiler wrote (a temporary file
          ccXXXXXX.s), as the system's did once for the MC Test Set's numr10 beside a defects run (2026-11-16), then
          the system's compiler compiles: the harness passes and says FLAKE once;
  always  through C, refused at every call: the harness fails (the second refusal is a result) and says FLAKE once;
  own     natively, the assembler refuses at the first call the native engine's own text (named after the program): a
          defect of our emitter, never a flake: the harness fails and says no FLAKE.
A validation's scan counts the FLAKE lines (plan/scripts/summary.sh): this tool prints that word only where it fails."""
import argparse, os, shutil, stat, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)
from limited import run_limited

FAKE = """#!/bin/sh
# a C compiler that refuses (flake-check.py): MODE once or always through C, own for the native engine's text
for a in "$@"; do last="$a"; case "$a" in *.s) s="$a";; esac; done
refuse=no
case "$FLAKE_MODE" in
  once) [ -e "$FLAKE_MARK" ] || { : > "$FLAKE_MARK"; refuse=c; };;
  always) refuse=c;;
  own) [ -n "$s" ] && [ ! -e "$FLAKE_MARK" ] && { : > "$FLAKE_MARK"; refuse=own; };;
esac
case "$refuse" in
  c) echo "${TMPDIR:-/tmp}/ccQ7x2Lb.s: Assembler messages:" >&2; echo "${TMPDIR:-/tmp}/ccQ7x2Lb.s:12: Error: no such instruction" >&2; exit 1;;
  own) echo "$s: Assembler messages:" >&2; echo "$s:12: Error: no such instruction" >&2; exit 1;;
esac
exec %s "$@"
"""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--prereq", required=True)
    ap.add_argument("--test", default="tests/run/round.a68")
    a = ap.parse_args()
    real = shutil.which("cc")
    if real is None: sys.exit("flake-check: no cc on the PATH")
    here = os.path.dirname(os.path.abspath(__file__)); build = os.path.abspath(a.build)
    fails = 0
    with tempfile.TemporaryDirectory(prefix="pa68flake.") as tmp:
        fake = os.path.join(tmp, "bin"); os.makedirs(fake)
        open(os.path.join(fake, "cc"), "w").write(FAKE % real)
        os.chmod(os.path.join(fake, "cc"), stat.S_IRWXU)
        for mode, engine, want_status, want_flakes in (("once", "pa68crun", 0, 1), ("always", "pa68crun", 1, 1), ("own", "pa68nrun", 1, 0)):
            mark = os.path.join(tmp, "mark." + mode)
            env = dict(os.environ, PATH=fake + os.pathsep + os.environ.get("PATH", ""), FLAKE_MODE=mode, FLAKE_MARK=mark, TMPDIR=tmp)
            cmd = [sys.executable, os.path.join(here, "run-check.py"), "--engine", os.path.join(build, engine), "--prereq", a.prereq, "--no-corpus",
                   "--flags", "--standard rt/prelude/standard.a68", "--own", a.test, "--jobs", "1", "--timeout", "300"]
            p = run_limited(cmd, 900, env=env)
            flakes = sum(1 for l in p.stdout.splitlines() if l.startswith("FLAKE"))
            status = 0 if p.returncode == 0 else 1
            ok = status == want_status and flakes == want_flakes and os.path.exists(mark if mode != "always" else os.devnull)
            # (the word the validation's scan counts is printed only where this check fails)
            print(f"rerun: {mode} ({engine}): status {p.returncode}, run again {flakes} time(s)" + ("" if ok else f": RERUN FAIL wanted status {want_status}, run again {want_flakes} time(s); FLAKE lines and the end of the harness's output:"))
            if not ok:
                fails += 1; print("   " + "\n   ".join((p.stdout + p.stderr).strip().splitlines()[-12:]))
    print(f"rerun: 3 cases, {fails} failed")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
