#!/usr/bin/env python3
"""Runs a program under a compiled engine with several workers and PA68_POOL_VERBOSE=1 and checks the pool's report
(rt/c/pa68par.c): tasks were queued, and the paths named by --need were taken (by default: tasks run by the worker that
queued them, by idle workers and by workers blocked above them, and a sleep at a join or an await; "left": a group whose
creator ended before its join; "whole" and "cut": a DPAR FOR run to its end by its creator, and one cut into chunks;
"futidle": a future started by an idle worker before its awaiter came for it; "settled": no other worker still runs a
task at the program's end, which is not repeated when it fails; "givenback": a future run in place whose awaiter
stopped, put back pending (X160); "dropped", "stopped": a pending future nothing reached dropped from its queue, a
running one stopped (X158); "asked": a collection the pool asked for while idle workers ran futures (X158); "kept":
no future dropped or stopped, which is not repeated when it fails; "split": a chunk of a loop split again (X159);
"walked": the steps over chains of task records (X206); "beside": a loop whose rest was cut while its creator was in its
first iterations, "rests": the rest of a chunk taken while an iteration of it went on (X273)); --most
bounds counts of the report (parts=N: at most N parts of the pool's roots taken apart by the computation of a future at
the collections, X158; split=N: at most N chunks split, X159), and a run beyond a bound is repeated; the status
and output must be as usual (FILE.out). What the threads do is the system's
to decide, so a run that misses one of the paths is repeated (--attempts); the values must be right in every run, and
the status FILE.status names (0 without one).
Usage: pool-check.py --engine BIN [--flags "..."] --workers N [--need own,idle,...] [--most NAME=N,...] FILE..."""
import argparse, os, re, subprocess, sys
from limited import run_limited

REPORT = re.compile(r"pa68: pool: (\d+) workers, (\d+) tasks queued; run by their own worker (\d+), by an idle one (\d+), "
                    r"by one blocked above them (\d+); sleeps: idle (\d+), at a join or an await (\d+); groups left before their join (\d+); "
                    r"workers at work at the end (\d+); loops (\d+), cut into chunks (\d+); futures started by an idle worker (\d+)")
PATHS = {"own": "run by their own worker", "idle": "run by an idle worker", "below": "run by a worker blocked above them",
         "sleep": "sleeps at a join or an await", "left": "groups left before their join",
         "whole": "loops run to their end by the worker that created them", "cut": "loops cut into chunks",
         "futidle": "futures started by an idle worker", "givenback": "runs given back", "dropped": "futures dropped",
         "stopped": "futures stopped", "asked": "collections asked for", "parts": "parts of futures' computations",
         "split": "chunks split", "ended": "stacks that ended in a task as its failure (X203b)",
         "walked": "steps over chains of task records (X206)", "beside": "loops cut beside their first iterations (X273)", "rests": "rests of chunks taken (X273)"}
# the counts behind the first part of the line, each read where the report has it
COUNTS = {"givenback": re.compile(r"; runs given back (\d+)"),
          "dropped": re.compile(r"; futures nothing reached: dropped (\d+)"), "stopped": re.compile(r"; futures nothing reached: dropped \d+, stopped (\d+)"),
          "asked": re.compile(r"; collections asked for (\d+)"), "parts": re.compile(r"; parts of futures' computations (\d+)"),
          "split": re.compile(r"; chunks split (\d+)"), "ended": re.compile(r"; stacks ended in tasks (\d+)"),
          "walked": re.compile(r"; steps over chains of task records (\d+)"), "beside": re.compile(r"; loops cut beside their first iterations (\d+)"),
          "rests": re.compile(r"; rests of chunks taken (\d+)")}
# "settled" is the other way round: no other worker may still be running a task when the program ends (cancelled work has stopped)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--flags", default="")
    ap.add_argument("--workers", type=int, required=True); ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--need", default="own,idle,below,sleep", help="the paths that must be taken: " + ", ".join(PATHS))
    ap.add_argument("--timeout", type=int, default=600, help="seconds for one run of a program")
    ap.add_argument("--most", default="", help="NAME=N,...: a count of the report (" + ", ".join(COUNTS) + ") at most N")
    ap.add_argument("--per-task", default="", help="NAME=N,...: a count of the report at most N times the tasks queued (X206)")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    bad = 0
    for path in a.files:
        env = dict(os.environ, PA68_WORKERS=str(a.workers), PA68_POOL_VERBOSE="1")
        stem = path[:-4]
        expected = open(stem + ".out").read() if os.path.exists(stem + ".out") else None
        want_rc = int(open(stem + ".status").read()) if os.path.exists(stem + ".status") else 0   # (X206) a program that fails
        problems, line = [], ""
        for attempt in range(1, a.attempts + 1):
            proc = run_limited([a.engine] + a.flags.split() + [path], a.timeout, env=env)
            problems, missed = [], []
            if proc.returncode != want_rc: problems.append(f"status {proc.returncode}")
            if expected is not None and proc.stdout != expected: problems.append("output differs from the .out file")
            m = REPORT.search(proc.stderr)
            if not m: problems.append("no pool report on stderr")
            else:
                workers, queued, own, idle, below, sleeps_idle, sleeps_blocked, left, at_work, loops, cut, futidle = (int(x) for x in m.groups())
                line = m.group(0)
                if workers != a.workers: problems.append(f"{workers} workers, not {a.workers}")
                seen = {"own": own, "idle": idle, "below": below, "sleep": sleeps_blocked, "left": left, "whole": loops - cut, "cut": cut, "futidle": futidle}
                for k, rx in COUNTS.items():
                    c = rx.search(proc.stderr)
                    if c: seen[k] = int(c.group(1))
                if queued == 0 and a.workers > 1: missed.append("tasks queued")   # (one worker runs a future at its await, a child at its spawn: it queues nothing)
                needs = [k for k in a.need.split(",") if k and k != "none"]   # (X206) none: no path asked, a bound alone
                problems += [f"the report has no count for {k}" for k in needs if k in COUNTS and k not in seen]
                if "settled" in needs and at_work > 0: problems.append(f"{at_work} workers still at work at the end")
                if "kept" in needs and (seen.get("dropped", 1) or seen.get("stopped", 1)): problems.append(f"{seen.get('dropped')} futures dropped and {seen.get('stopped')} stopped where something reached every one")
                missed += [PATHS[k] for k in needs if k not in ("settled", "kept") and seen.get(k, 0) == 0]
                for k, n in (x.split("=") for x in a.per_task.split(",") if x):   # (X206) a bound that grows with the program's tasks
                    if k not in seen: problems.append(f"the report has no count for {k}")
                    elif seen[k] > int(n) * max(queued, 1): missed.append(f"{PATHS[k]}: at most {n} a task queued (there were {seen[k]} for {queued})")
                for k, n in (x.split("=") for x in a.most.split(",") if x):
                    if k not in seen: problems.append(f"the report has no count for {k}")
                    elif seen[k] > int(n): missed.append(f"{PATHS[k]}: at most {n} (there were {seen[k]})")
            if problems or not missed: break   # wrong values are not retried; a path not taken is
        if problems or missed:
            bad += 1; print(f"POOL FAIL {path}: " + "; ".join(problems + [f"never in {a.attempts} runs: {x}" for x in missed]))
        else:
            print(f"pool: {path}: {line[len('pa68: pool: '):]}" + (f" (run {attempt})" if attempt > 1 else ""))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
