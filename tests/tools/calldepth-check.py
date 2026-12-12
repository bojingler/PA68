#!/usr/bin/env python3
"""calldepth-check.py --interp TOOL [--interp TOOL ...] [--session TOOL] --standard FILE

The reference interpreter's depth of calls (X188): its activations lie on the heap, and a call that would make a
task's activations deeper than the limit fails as the compiled engines fail at the end of their stack, with their
line (no position), status 71.  PA68_CALL_DEPTH sets the limit (a number above 0; anything else is the default).
For every interpreter given (both stages):
  tests/limits/depth.a68 (a recursion 200 calls deep) runs with the default, with PA68_CALL_DEPTH=300, with a value
  that is no number, with 0 and with a number beyond the host's integers (the largest integer), and fails with
  PA68_CALL_DEPTH=150: "the stack is exhausted";
  tests/limits/depth_par.a68 (the recursion in a constituent of PAR) fails with PA68_CALL_DEPTH=150: "the stack of a
  parallel constituent is exhausted", the compiled engines' line for a constituent.
  (the repair round of the review) The depth is that of the chain of calls and creations: a task starts at its
  creator's depth.  A recursion through each of the four constructs that make tasks (a unit of DPAR, an ASYNC clause
  and its AWAIT, the body of a DPAR FOR, a constituent of PAR), a hundred levels deep, runs with the default and fails
  with PA68_CALL_DEPTH=150, and the same recursion without an end fails with the default, within 300 s and 16 GiB.  The
  line is the constituent's where the task is a constituent of a PAR or was made inside one (a unit of a DPAR in a
  constituent), else the plain one; it does not depend on the names of the directories the program lies in (depth.a68
  in a directory named PAR@x, depth_par.a68 in one named DPAR@y).
For the interpreting session given (pa68i): an input that recurses too deep fails, and the session goes on with the
next input.  (The plain endless recursions are limits-check.py's, with the default.)
(X203b, Q2) The line names the task path ("in task main", "in task main/PAR@..." and deeper), and the AWAITs the
failure passed are notes behind it, as for any failure: the judge takes the line by its beginning and the rest as
notes."""
import argparse, os, sys, tempfile
import limited
from limited import run_limited

LINE = "pa68: error F-resource-exhaustion: the stack is exhausted"
# (the recursions through tasks: N levels, each a task of the construct; the program prints N where it ends)
DOWN = "PURE PROC down = (INT n) INT: (n = 0 | 0 | 1 + down (n - 1));"
TASKS = {
  "dpar":    ("PURE PROC f = (INT n) INT: (n = 0 | 0 | [] INT r = DPAR (f (n - 1), 1); r[1] + 1);", "f (N)", False),
  "async":   ("PURE PROC f = (INT n) INT: (n = 0 | 0 | FUT INT x = ASYNC (f (n - 1)); AWAIT x + 1);", "f (N)", False),
  "dparfor": ("PURE PROC f = (INT n) INT: (n = 0 | 0 | [] INT r = DPAR FOR i TO 2 DO (i = 1 | f (n - 1) | 0) OD; r[1] + 1);", "f (N)", False),
  "par":     ("PROC f = (INT n) INT: (n = 0 | 0 | INT x := 0; PAR (x := f (n - 1), SKIP); x + 1);", "f (N)", True),
  # (one task in a constituent, and in it a recursion twice as deep: 200 calls with N = 100)
  "dpar in a constituent": (DOWN + " INT a := 0, b := 0; PAR (([] INT r = DPAR (down (N + N), 1); a := r[1] OVER 2), b := 0);", "a + b", True)}
def task_program(name, levels):
    decl, value, _ = TASKS[name]
    return ("BEGIN\n  " + decl.replace("(N)", "(%d)" % levels).replace("(N + N)", "(%d)" % (2 * levels))
            + "\n  print ((whole (" + value.replace("(N)", "(%d)" % levels) + ", 0), newline))\nEND\n")
PAR_LINE = "pa68: error F-resource-exhaustion: the stack of a parallel constituent is exhausted"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interp", action="append", default=[]); ap.add_argument("--session", default=None)
    ap.add_argument("--standard", required=True)
    a = ap.parse_args()
    bad, n = 0, 0
    def run(cmd, depth, stdin=None, text=None, where=None, mem_gib=None):
        env = dict(os.environ); env.pop("PA68_CALL_DEPTH", None)
        if depth is not None: env["PA68_CALL_DEPTH"] = depth
        with tempfile.TemporaryDirectory(prefix="calldepth.") as d:
            env["TMPDIR"] = d
            if text is not None:   # (a program written here, in a directory of the given name if any)
                place = os.path.join(d, where) if where else d; os.makedirs(place, exist_ok=True)
                path = os.path.join(place, "prog.a68"); open(path, "w").write(text); cmd = cmd + [path]
            return run_limited(cmd, 300, env=env, cwd=d, **({"input": stdin} if stdin is not None else {}),
                               **({"mem_gib": mem_gib} if mem_gib is not None else {}))
    def judge(what, p, status, out, err_line):
        nonlocal bad, n
        n += 1
        errs = p.stderr.strip().splitlines()
        ok = p.returncode == status and p.stdout == out and ((err_line is None and not errs) or
                                                             (err_line is not None and errs != [] and errs[0].startswith(err_line + " in task main")
                                                              and all(": note: propagated through AWAIT" in l for l in errs[1:])))
        if not ok:
            bad += 1
            print(f"CALL DEPTH FAIL {what}: status {p.returncode} (want {status}), out {p.stdout!r} (want {out!r}), err {errs[:3]!r}")
    here = os.getcwd()
    prog, par = os.path.join(here, "tests/limits/depth.a68"), os.path.join(here, "tests/limits/depth_par.a68")
    std = os.path.abspath(a.standard)
    for tool in a.interp:
        base = [tool, "--standard", std]
        judge(f"{tool}: the default", run(base + [prog], None), 0, "200\n", None)
        judge(f"{tool}: PA68_CALL_DEPTH=300", run(base + [prog], "300"), 0, "200\n", None)
        judge(f"{tool}: PA68_CALL_DEPTH=many (no number: the default)", run(base + [prog], "many"), 0, "200\n", None)
        judge(f"{tool}: PA68_CALL_DEPTH=0 (not above 0: the default)", run(base + [prog], "0"), 0, "200\n", None)
        # (more digits than any host's integer holds: the largest integer, not what is left of the number in a word
        #  of the host, 2 ** 64 + 100 being 100 in a word of 32 bits and of 64)
        judge(f"{tool}: PA68_CALL_DEPTH=18446744073709551716 (the largest integer)", run(base + [prog], "18446744073709551716"), 0, "200\n", None)
        judge(f"{tool}: PA68_CALL_DEPTH=150", run(base + [prog], "150"), 71, "", LINE)
        judge(f"{tool}: PA68_CALL_DEPTH=150 in a constituent", run(base + [par], "150"), 71, "", PAR_LINE)
        # (the line by the chain of tasks, not by the names in the path: the directories are named like the kinds)
        judge(f"{tool}: PA68_CALL_DEPTH=150 in a directory PAR@x", run(base, "150", text=open(prog).read(), where="PAR@x"), 71, "", LINE)
        judge(f"{tool}: PA68_CALL_DEPTH=150 in a constituent in a directory DPAR@y", run(base, "150", text=open(par).read(), where="DPAR@y"), 71, "", PAR_LINE)
        for name, (_, _, in_par) in TASKS.items():
            want = PAR_LINE if in_par else LINE
            judge(f"{tool}: through {name}, 100 levels, the default", run(base, None, text=task_program(name, 100)), 0, "100\n", None)
            judge(f"{tool}: through {name}, 100 levels, PA68_CALL_DEPTH=150", run(base, "150", text=task_program(name, 100)), 71, "", want)
            judge(f"{tool}: through {name} without an end, the default", run(base, None, text=task_program(name, 1000000000), mem_gib=16), 71, "", want)
    if a.session:
        text = "PROC down = (INT n) INT: (n = 0 | 0 | 1 + down (n - 1))\nprint ((whole (down (200), 0), newline))\nprint ((\"after\", newline))\n"
        p = run([a.session, "--standard", std], "150", text)
        n += 1
        if not (LINE in p.stderr and "after" in p.stdout and "200" not in p.stdout):
            bad += 1
            print(f"CALL DEPTH FAIL {a.session}: the input that recurses too deep fails and the session goes on: status {p.returncode}, "
                  f"out {p.stdout[-200:]!r}, err {p.stderr[-300:]!r}")
    print(f"calldepth: {n} runs of the reference interpreter's depth of calls, {bad} failures")
    sys.exit(1 if bad else 0)

main()
