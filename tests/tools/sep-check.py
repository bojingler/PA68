#!/usr/bin/env python3
"""sep-check.py: the hand tests of separate compilation (M3, plan/m3_design.md 10), each on every engine.

A test is a directory of tests/sep: the module packets and the program as files, `run.sh` (what is compiled, linked and
run, in that order, through the functions below), and `run.diag`, the output it must write (its standard output and
its standard error in one, with the status of every program and of every refused step), the same on every engine.
A test may have `run.ref.diag` for the reference engines (pa68run, pa68i): what a link writes has no meaning there.
`run.sh` runs in a copy of the directory of its own (TMPDIR inside it), under bash with these functions:
  mod FILE         compile a packet for linking (pa68nc -c, pa68cc -c): FILE's object and its interface beside it;
                   for the reference engines the native compiler makes the interfaces (they hold the sources they run)
  prog FILE [OBJ]  compile the program FILE against the interfaces found, and link it (with the objects OBJ...)
  go [ARGS]        run the program prog made; a status other than 0 is written as "status N"; GOFLAGS are given
                   to the reference engines before the program (-L for a library)
  step CMD...      a command whose output and status are part of what is compared (a refused compilation); the
                   name of the wrapper (pa68nc, pa68cc) in what it writes is WRAP
On the reference interpreter (pa68run) and the compiled session (pa68i --native, the program as its file) prog does
nothing and go runs the program's source with the sources the interfaces hold.  Every engine of the build: native,
native --opt, C, C --opt, pa68run, pa68i.  The output's paths of the build are masked.
Usage: sep-check.py BUILD TESTDIR... [--jobs N] [--engines LIST] [--update]"""
import argparse, os, shutil, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
threading.stack_size(16 * 1024 * 1024)

ENGINES = {
    "native":     ("pa68nc", "", False),
    "native-opt": ("pa68nc", "--opt", False),
    "c":          ("pa68cc", "", False),
    "c-opt":      ("pa68cc", "--opt", False),
    "e1":         ("pa68nc", "", "pa68run"),
    "session":    ("pa68nc", "", "pa68i"),
}
PRELUDE = r'''
set -u
mod () { "$NC" $OPT -c "$1" -o "${1%.a68}.o" 2>&1 || echo "status $? (mod $1)"; }
prog () {
  PROGFILE="$1"; shift
  if [ -n "$REF" ]; then return 0; fi
  "$NC" $OPT "$PROGFILE" "$@" -o prog 2>&1 || echo "status $? (prog $PROGFILE)"
}
go () {
  local st=0
  if [ "$REF" = pa68run ]; then "$S0/pa68run" $GOFLAGS "$PROGFILE" "$@" < /dev/null 2>&1 || st=$?
  elif [ "$REF" = pa68i ]; then "$S0/pa68i" --native $GOFLAGS "$PROGFILE" "$@" < /dev/null 2>&1 || st=$?
  elif [ -x prog ]; then ./prog "$@" < /dev/null 2>&1 || st=$?
  else echo "no program"; return 0; fi
  [ $st = 0 ] || echo "status $st"
}
step () { local st=0 out; out=$("$@" 2>&1) || st=$?; [ -z "$out" ] || printf '%s\n' "$out" | sed 's/pa68[nc]c: /WRAP: /'; [ $st = 0 ] || echo "status $st"; }
'''

def run_one(build, test, engine):
    nc, opt, ref = ENGINES[engine]
    s0 = os.path.join(build, "stage0")
    work = tempfile.mkdtemp(prefix="sep-" + os.path.basename(test) + "-" + engine + ".", dir=os.environ.get("SEP_SCRATCH"))
    try:
        for f in os.listdir(test):
            if os.path.isfile(os.path.join(test, f)): shutil.copy(os.path.join(test, f), work)
        os.makedirs(os.path.join(work, "tmp"))
        env = dict(os.environ, NC=os.path.join(s0, nc), OPT=opt, REF=ref or "", S0=s0, GOFLAGS="", TMPDIR=os.path.join(work, "tmp"), PROGFILE="")
        script = PRELUDE + open(os.path.join(test, "run.sh")).read()
        r = limited.run_limited(["bash", "-c", "ulimit -c 0; ulimit -s 8388608; " + script], 600, cwd=work, env=env)
        out = (r.stdout + r.stderr).replace(os.path.abspath(build), "BUILD").replace(work, ".")
        if r.returncode not in (0,): out += f"run.sh: status {r.returncode}\n"
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build"); ap.add_argument("tests", nargs="+")
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--engines", default=",".join(ENGINES)); ap.add_argument("--update", action="store_true")
    a = ap.parse_args()
    engines = a.engines.split(",")
    tests = []
    for t in a.tests:
        if os.path.isfile(os.path.join(t, "run.sh")): tests.append(os.path.abspath(t))
        else: tests += sorted(os.path.abspath(os.path.join(t, d)) for d in os.listdir(t) if os.path.isfile(os.path.join(t, d, "run.sh")))
    jobs = [(t, e) for t in tests for e in engines]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        outs = list(pool.map(lambda te: run_one(a.build, te[0], te[1]), jobs))
    bad = 0
    for (t, e), out in zip(jobs, outs):
        ref = ENGINES[e][2]
        exp_path = os.path.join(t, "run.ref.diag") if ref and os.path.exists(os.path.join(t, "run.ref.diag")) else os.path.join(t, "run.diag")
        if a.update and e == engines[0] and not ref: open(exp_path, "w").write(out)
        expect = open(exp_path).read() if os.path.exists(exp_path) else None
        name = os.path.basename(t)
        if expect == out: print(f"PASS {name} {e}")
        else:
            bad += 1; print(f"FAIL {name} {e}")
            import difflib
            for l in list(difflib.unified_diff((expect or "").splitlines(), out.splitlines(), "run.diag", e, lineterm=""))[:30]: print("  " + l)
    print(f"sep-check: {len(jobs) - bad} of {len(jobs)} passed")
    sys.exit(1 if bad else 0)

main()
