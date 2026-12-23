#!/usr/bin/env python3
"""What the start of a program costs: bounds on its page faults and on its time (X96).

A program that does nothing still starts: the runtime is set up, the runtime core and the program's own copy of
the standard prelude are elaborated, the output is written out.  No result shows what that costs, and it is paid
by every run of every program (a check of this repository starts tens of thousands).  Until X96 it was more than
two milliseconds and 1700 page faults above a C program that does nothing: the runtime core summed series in numbers
of 1400 bits for constants it could have had written out, elaborated a copy of the standard prelude of its own,
and the platform record was read from seventeen files through read buffers of 64 KiB (doc/native/frames.md, "What a
start costs").  Until X97 the collector wrote every span of 256 KiB from end to end when it took one for the first
block of a size: 650 to 700 of the 800 page faults that were left (doc/native/heap.md, "Where the heap's memory comes
from").

Four programs (one that does nothing, one that prints a line, one that asks a library module for something, one of
nine modules compiled apart) are compiled natively and through C and started many times, in turns with a C program that
does nothing, by a helper of this file that waits for each and asks the system what it took.  The first of the nine modules
is compiled under other checks than the rest, and `--opt` puts its routine in place in the others: from the first of their
objects on every object was noted in the table of a session's checks, a byte a node, whose nodes begin at the key of a
module times 2^21: a gigabyte and a third of a second at every start (X252).  Bounded are, for every program:
- the page faults of a start above those of the C program: the least of all starts (which says what the start
  needs) and the largest (a start that needs more now and then);
- the storage a start holds, the largest of all starts (the system counts the helper's own in, about ten megabytes);
- the time of a start, as a multiple of the C program's start in the same turn, the median over the turns (X185:
  the least time of either, taken at other moments, moves with the load beside the check where the ratio of a turn
  does not): a wide margin, since time depends on what else the machine does, and the faults are the tight bound.
Page faults are counted exactly by the system and scatter by seven to ten between a thousand starts of one
executable (where the stack and the mappings lie decides how many pages their first use touches).

Usage: startcost-check.py --nc "COMMAND ..." --cc "COMMAND ..." [--trivial-cc CC] [--runs N] [--show]
(the commands that compile a program natively and through C: pa68nc and pa68cc with the prelude)"""
import argparse, os, statistics, sys, tempfile, time
import limited
from limited import run_limited

FAULTS_LEAST = 220     # page faults of a start above the C program's, the least of the starts (as measured: 98 to 160; before X97: 792 to 813; before X96: 1632 to 1701)
FAULTS_SPREAD = 30     # the largest above the least (as measured over a thousand starts: 7 to 10)
STORAGE = 32 * 1024     # the storage held by a start, KiB, the largest of the starts (as measured: 15 532 for every program, the helper's own; before X252 the modules apart: 1 051 964)
TIMES = 3.0            # the time of a start in times of the C program's start of the same turn, the median over the turns (as measured 2026-12-05 beside a validation and two whole checks: 2.0 to 2.4, where the least times gave 2.1 to 2.6; a start 0.3 ms longer, as before X97: 3.6 to 3.8, where the least times gave 3.9 to 4.0 against their bound of 3.5; 2 ms longer, as before X96: 10.4 to 10.6)

PROGRAMS = (("nothing", "BEGIN SKIP END\n", ""),
            ("a line", 'BEGIN print (("a line of a program", new_line)) END\n', "a line of a program\n"),
            ("a module", 'ACCESS TEXTS BEGIN print ((whole (find_char ("a line of a program", "p"), 0), new_line)) END\n', "13\n"))
MODULES = [("lib", "MODULE LIB = DEF PUB PROC twice = (INT i) INT: i * 2; SKIP FED\n", ["--check=no-bounds"])] \
        + [("m" + c, "MODULE M%s = ACCESS LIB DEF PUB INT v%s = twice (%d); SKIP FED\n" % (c.upper(), c, i), []) for i, c in enumerate("abcdefgh", 1)]
APART = ("modules apart", "ACCESS MA, MB, MC, MD, ME, MF, MG, MH BEGIN print ((whole (va + vh, 0), new_line)) END\n", "18\n")
TRIVIAL = "int main(void) { return 0; }\n"

def measure(out, runs, exes):
    """the helper: starts every executable `runs` times, in turns; a line each: the times in ns, the faults, the statuses"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
    null = os.open(os.devnull, os.O_WRONLY); rows = [([], [], [], []) for _ in exes]
    actions = [(os.POSIX_SPAWN_DUP2, null, 1)]
    for _ in range(runs):
        for i, exe in enumerate(exes):
            t0 = time.perf_counter_ns(); pid = os.posix_spawn(exe, [exe], env, file_actions=actions); _, status, usage = os.wait4(pid, 0); t1 = time.perf_counter_ns()
            rows[i][0].append(t1 - t0); rows[i][1].append(usage.ru_minflt + usage.ru_majflt); rows[i][2].append(os.waitstatus_to_exitcode(status)); rows[i][3].append(usage.ru_maxrss)
    with open(out, "w") as f:
        for row in rows: f.write(";".join(" ".join(map(str, part)) for part in row) + "\n")
    sys.exit(0)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--cc", required=True); ap.add_argument("--trivial-cc", default="cc"); ap.add_argument("--runs", type=int, default=300)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="startcost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp); exes = []; names = []
        src = os.path.join(tmp, "trivial.c"); open(src, "w").write(TRIVIAL); trivial = os.path.join(tmp, "trivial")
        r = run_limited(a.trivial_cc.split() + ["-O1", src, "-o", trivial], 120, env=env)
        if r.returncode != 0: print("STARTCOST FAIL: the C program is not compiled %s" % r.stderr[:300]); sys.exit(1)
        for k, (name, text, want) in enumerate(PROGRAMS + (APART,)):
            for how, cmd in (("natively", a.nc), ("through C", a.cc)):
                at = os.path.join(tmp, "p%d.%s" % (k, how[0])); exe = os.path.join(at, "p"); src = exe + ".a68"; what = "%s, %s" % (name, how); os.mkdir(at); open(src, "w").write(text)
                cmd = cmd.split() + (["--opt"] if name == APART[0] else [])
                for mod, body, flags in (MODULES if name == APART[0] else []):   # (each compiled for itself, its interface and object beside the program)
                    m = os.path.join(at, mod); open(m + ".a68", "w").write(body); r = run_limited(cmd + flags + ["-c", m + ".a68", "-o", m + ".o"], 600, env=env)
                    if r.returncode != 0: print("STARTCOST FAIL %s: module %s is not compiled (status %s) %s" % (what, mod, r.returncode, r.stderr[:300]))
                r = run_limited(cmd + [src, "-o", exe], 600, env=env)
                if r.returncode != 0: bad += 1; print("STARTCOST FAIL %s: not compiled (status %s) %s" % (what, r.returncode, r.stderr[:300])); continue
                r = run_limited([exe], 60, env=env, cwd=tmp)
                if r.returncode != 0 or r.stdout != want: bad += 1; print("STARTCOST FAIL %s: status %s, written %r" % (what, r.returncode, r.stdout[:60])); continue
                exes.append(exe); names.append(what)
        out = os.path.join(tmp, "measured")
        r = run_limited([sys.executable, os.path.abspath(__file__), "--measure", out, str(a.runs), trivial] + exes, 600, env=env, cwd=tmp)
        if r.returncode != 0 or not os.path.exists(out): print("STARTCOST FAIL: the starts are not measured (status %s) %s" % (r.returncode, r.stderr[:300])); sys.exit(1)
        rows = [[list(map(int, part.split())) for part in line.split(";")] for line in open(out).read().splitlines()]
    base_t, base_f = min(rows[0][0]), min(rows[0][1]); worst_f = worst_t = 0
    if a.show: print("  the C program that does nothing: %d us at the least, %d page faults" % (base_t // 1000, base_f))
    for what, (t, faults, statuses, held) in zip(names, rows[1:]):
        least, most, tl = min(faults) - base_f, max(faults), min(t)
        ratio = statistics.median(x / max(b, 1) for x, b in zip(t, rows[0][0]))   # (a start against the C program's of its turn)
        worst_f = max(worst_f, least); worst_t = max(worst_t, ratio)
        if a.show: print("  %-22s %.2f times the C program's start of a turn, the median of %d turns; %5d us at the least (%.1f times its least), median %5d us; page faults above the C program's %d, of all starts %d to %d"
                         % (what + ":", ratio, len(t), tl // 1000, tl / base_t, statistics.median(t) // 1000, least, min(faults), most))
        if any(statuses): bad += 1; print("STARTCOST FAIL %s: %d of %d starts did not end with status 0" % (what, sum(1 for s in statuses if s), len(statuses)))
        if least > FAULTS_LEAST: bad += 1; print("STARTCOST FAIL %s: a start takes %d page faults above the C program's %d, the bound is %d" % (what, least, base_f, FAULTS_LEAST))
        if most - min(faults) > FAULTS_SPREAD: bad += 1; print("STARTCOST FAIL %s: the page faults of %d starts go from %d to %d, the bound on the spread is %d" % (what, len(faults), min(faults), most, FAULTS_SPREAD))
        if a.show: print("  %-22s %d KiB held at the most" % ("", max(held)))
        if max(held) > STORAGE: bad += 1; print("STARTCOST FAIL %s: a start holds %d KiB, the bound is %d" % (what, max(held), STORAGE))
        if ratio > TIMES: bad += 1; print("STARTCOST FAIL %s: a start takes %.2f times the C program's start of its turn, the median of %d turns; the bound is %.1f times" % (what, ratio, len(t), TIMES))
    print("startcost: %d programs started %d times each beside a C program that does nothing (at the most %d page faults above its, %.1f times its start of a turn), %d beyond the bounds or wrong" % (len(names), a.runs, worst_f, worst_t, bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--measure"]: measure(sys.argv[2], int(sys.argv[3]), sys.argv[4:])
    main()
