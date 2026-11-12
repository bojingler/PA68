#!/usr/bin/env python3
"""The limits of the checks, checked: every engine runs programs that recurse or allocate without an end under a
small stack limit and a small data limit, and each must end by itself with a failure well inside the time limit.
The stack limit is what the recipes of the Makefile set for every program (tools/limits.sh), with a roomier value:
without it a recursion in a tool takes the machine's memory (120 GiB in half a minute, and the kernel then ends
whatever it chooses). The data limit is not a default there (it counts address space, of which the parallel runtime
reserves 1.25 GiB a worker); here it shows that an engine whose memory is refused fails and does not go on, and the
programs run with one worker.
What does limit an allocation without an end in the checks is the watcher of the check tools (limited.py), which
adds up the memory a program has in use: the programs given with --watch run on every engine with four workers and
no limit of the system on their data, and each must come back as ended by the watcher at a small limit.
Usage: limits-check.py --engine NAME=COMMAND ... [--stack-mib N] [--data-gib N] [--watch FILE ... --watch-gib N]
       [--timeout S] [--jobs N] FILE..."""
import argparse, os, resource, sys, time
from concurrent.futures import ThreadPoolExecutor
import limited
from limited import run_limited
import threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", action="append", required=True, help="NAME=COMMAND (the program's file is appended)")
    ap.add_argument("--stack-mib", type=int, default=256); ap.add_argument("--data-gib", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=300, help="seconds for one program; reaching it is a failure of the check")
    ap.add_argument("--jobs", type=int, default=5, help="programs at once (each may take its data limit)")
    ap.add_argument("--watch", action="append", default=[], help="a program that allocates without an end, for the watcher")
    ap.add_argument("--watch-gib", type=float, default=2, help="the watcher's limit for those programs")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    limited.WATCH.quiet = True   # (the programs the watcher ends here are the ones that must be ended: the lines below say so)
    def small_limits():
        for what, size in ((resource.RLIMIT_STACK, a.stack_mib << 20), (resource.RLIMIT_DATA, a.data_gib << 30)):
            soft, hard = resource.getrlimit(what)
            if hard != resource.RLIM_INFINITY and hard < size: size = hard
            resource.setrlimit(what, (size, size))
    def one(job):
        path, spec, watched = job
        name, _, cmd = spec.partition("=")
        start = time.time()
        if watched:
            p = run_limited(cmd.split() + [path], a.timeout, mem_gib=a.watch_gib, env=dict(os.environ, PA68_WORKERS="4"))
            took = time.time() - start
            if p.returncode != "memory":
                return False, f"LIMITS FAIL {path} on {name}: not ended by the watcher at {a.watch_gib:g} GiB in use: {p.returncode!r} after {took:.1f} s"
            if "the limit for one program" not in p.stderr:   # (the watcher's other rule: the machine was short of memory)
                return False, f"LIMITS FAIL {path} on {name}: {p.stderr.strip().splitlines()[-1]}"
            return True, f"limits: {path} on {name}: ended by the watcher at {a.watch_gib:g} GiB in use, {took:.1f} s"
        p = run_limited(cmd.split() + [path], a.timeout, preexec_fn=small_limits, env=dict(os.environ, PA68_WORKERS="1"))
        took = time.time() - start
        if p.returncode == "timeout":
            return False, f"LIMITS FAIL {path} on {name}: no end after {a.timeout} s under a stack of {a.stack_mib} MiB and {a.data_gib} GiB of data"
        if p.returncode == "memory": return False, f"LIMITS FAIL {path} on {name}: ended by the watcher, not by itself: {p.stderr.strip().splitlines()[-1]}"
        if p.returncode == 0: return False, f"LIMITS FAIL {path} on {name}: ended with status 0"
        return True, f"limits: {path} on {name}: ended by itself, status {p.returncode}, {took:.1f} s"
    jobs = [(path, spec, False) for path in a.files for spec in a.engine] + [(path, spec, True) for path in a.watch for spec in a.engine]
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool: results = list(pool.map(one, jobs))   # (in the order of the jobs)
    bad = 0
    for ok, line in results:
        print(line); bad += 0 if ok else 1
    print(f"limits: {len(a.files)} programs under the system's limits, {len(a.watch)} under the watcher, on {len(a.engine)} engines, {bad} failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
