#!/usr/bin/env python3
"""Generated programs of parallel clauses: the reference interpreter against the compiled engines.

A program is a parallel clause whose constituents print, raise and lower three semaphores, count, loop, jump to labels
of the clauses around them, stop the program, and start parallel clauses of their own, to three levels.  It has no
input, no unbounded loop and jumps forward only, so it ends or comes to the deadlock failure.  The Report leaves the
interleaving open; PA/68's engines have one discipline (plan/r1_design.md: one list of the constituents of every
nesting level in the order of their creation, the next one able to run behind the one that ran, each until it halts
at a DOWN, starts a clause or ends), written twice: in the reference interpreter (src/engine/interp.a68) and in the
runtime of the compiled engines (rt/c/pa68par.c).  So what a program prints, its failure with the halted
constituents by path and position, and its status must be the same on every engine; no oracle is asked.

Usage: par-gen.py --build STAGE0 [--seed N] [--count N] [--engines e2,e3,e3opt] [--jobs N] [--out DIR]
A disagreement leaves its program in DIR (a temporary directory unless given, removed when nothing disagreed)."""
import argparse, os, random, shutil, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited
import limited

threading.stack_size(1 << 20)   # (a finite stack limit gives every thread the whole of it otherwise)
ENGINES = {"e2": ("pa68crun", []), "e3": ("pa68nrun", []), "e2opt": ("pa68crun", ["--opt"]), "e3opt": ("pa68nrun", ["--opt"]), "e4": ("pa68jrun", [])}

def program(rng):
    letters = iter("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ" * 4); labels_made = [0]
    def unit(depth, labels, budget):
        k = rng.random()
        if budget <= 0 or k < 0.22: return f'print ("{next(letters)}")'
        if k < 0.36: return f"UP s{rng.randint(1, 3)}"
        if k < 0.52: return f"DOWN s{rng.randint(1, 3)}"
        if k < 0.57: return f"n +:= {rng.randint(1, 9)}"
        if k < 0.61 and labels: return f"GOTO {rng.choice(labels)}"
        if k < 0.62: return "stop"
        if k < 0.74: return "(" + "; ".join(unit(depth, labels, budget - 1) for _ in range(rng.randint(2, 3))) + ")"
        if k < 0.80: return f"TO {rng.randint(1, 2)} DO {unit(depth, labels, budget - 1)} OD"
        if k < 0.88:   # a clause with a label behind its first unit, which may jump there from any depth
            labels_made[0] += 1; lab = f"lab{labels_made[0]}"
            return f"({unit(depth, labels + [lab], budget - 1)}; {lab}: {unit(depth, labels, budget - 1)})"
        if depth < 3: return "PAR (" + ", ".join(unit(depth + 1, labels, budget - 1) for _ in range(rng.randint(2, 3))) + ")"
        return f'print ("{next(letters)}")'
    body = "PAR (" + ", ".join(unit(1, ["out"], 5) for _ in range(rng.randint(2, 4))) + ")"
    levels = [rng.choice((0, 0, 1)) for _ in range(3)]
    return (f"BEGIN\n  SEMA s1 = LEVEL {levels[0]}, s2 = LEVEL {levels[1]}, s3 = LEVEL {levels[2]};\n  INT n := 0;\n  {body};\n"
            f'  out: print ((" end ", whole (n, 0), newline))\nEND\n')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--engines", default="e2,e3,e3opt"); ap.add_argument("--jobs", type=int, default=16); ap.add_argument("--out", default=None)
    ap.add_argument("--prelude", default="rt/prelude/standard.a68"); ap.add_argument("--timeout", type=int, default=120)
    a = ap.parse_args()
    out = a.out or tempfile.mkdtemp(prefix="pa68par."); os.makedirs(out, exist_ok=True)
    build = os.path.abspath(a.build); prelude = os.path.abspath(a.prelude); engines = [e for e in a.engines.split(",") if e]

    def one(k):
        text = program(random.Random(a.seed * 100003 + k))
        d = os.path.join(out, f"s{a.seed}p{k}"); os.makedirs(d, exist_ok=True); open(os.path.join(d, "prog.a68"), "w").write(text)
        res = []
        for tool, more in [("pa68run", [])] + [ENGINES[e] for e in engines]:
            cmd = [os.path.join(build, tool), "--gnu", "--standard", prelude] + more + ["prog.a68"]
            p = run_limited(cmd, a.timeout, mem_gib=8, cwd=d, env=dict(os.environ, TMPDIR=d))
            if p.returncode != 0 and limited.tool_crashed(p.stderr, p.returncode):   # (the tool on itself, not the program: once more)
                limited.flake(f"par-gen s{a.seed}p{k}, {tool} {' '.join(more)}", p.stderr)
                p = run_limited(cmd, a.timeout, mem_gib=8, cwd=d, env=dict(os.environ, TMPDIR=d))
            res.append((p.returncode, p.stdout, p.stderr))
        same = all(r == res[0] for r in res)
        if same: shutil.rmtree(d, ignore_errors=True)
        return k, same, res, (text.count("PAR (") > 1, "GOTO" in text, res[0][0])

    bad = 0; nested = jumps = deadlocks = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for k, same, res, (is_nested, has_jump, status) in ex.map(one, range(a.count)):
            nested += is_nested; jumps += has_jump; deadlocks += status == 72
            if not same:
                bad += 1
                print(f"PAR FAIL seed {a.seed} program {k} ({out}/s{a.seed}p{k}/prog.a68):\n" +
                      "\n".join(f"   {name}: status {r[0]}: {(r[1] + r[2])[:160]!r}" for name, r in zip(["e1"] + engines, res)), flush=True)
    if not bad and not a.out: shutil.rmtree(out, ignore_errors=True)
    limited.report_flakes()
    print(f"par-gen: {a.count} programs from seed {a.seed} on e1, {', '.join(engines)}: {bad} with a disagreement "
          f"({nested} with a clause inside a clause, {jumps} with a jump, {deadlocks} deadlocks)")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
