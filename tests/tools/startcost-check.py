#!/usr/bin/env python3
"""What the start of a program costs: bounds on its page faults, its instructions, its calls of the system and its time.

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
- the instructions of a start and its calls of the system, from the program's first constructor to its end
  (tests/tools/steps.py: counts, the same in every start but for some hundred instructions);
- the time of a start beyond that of a C program in the same turn that does what a start asks of the system and
  nothing else (it writes to as many pages, goes over them, and makes as many calls).  A start takes 1.5 times (natively)
  or 1.3 times (through C) as long as the C program and something that moves little with the load, although both take
  up to three times as long there as alone: that something is what is bounded, the median over all turns, and the mean of
  the programs of a way (what is wrong with a start is wrong with every program's; a single program's work is
  counted).  Its unit is a step of a loop, the least time of one (the processor's own speed).  The time in which
  a start stood ready and had no processor is taken off, by the system's account of its thread.  Where a round is
  beyond the bound more turns are made and all judged together (tests/tools/timed.py).  What the C program itself took
  says how much the machine's memory was wanted by others: where its median start is more than one and a half times its
  least, a miss by up to two fifths of the bound is told as a figure that cannot be had (NOT HAD), a larger one is a
  failure as ever.
Page faults are counted exactly by the system and scatter by seven to ten between a thousand starts of one
executable (where the stack and the mappings lie decides how many pages their first use touches).

Usage: startcost-check.py --nc "COMMAND ..." --cc "COMMAND ..." [--trivial-cc CC] [--show]
(the commands that compile a program natively and through C: pa68nc and pa68cc with the prelude)"""
import argparse, os, statistics, sys, tempfile, time
import limited, steps, timed
from limited import run_limited

FAULTS_LEAST = 220     # page faults of a start above the C program's, the least of the starts (as measured: 98 to 160; before X97: 792 to 813; before X96: 1632 to 1701)
FAULTS_SPREAD = 30     # the largest above the least (as measured over a thousand starts: 7 to 10)
STORAGE = 32 * 1024     # the storage held by a start, KiB, the largest of the starts (as measured: 15 532 for every program, the helper's own; before X252 the modules apart: 1 051 964)
STEPS = 600000         # the instructions of a start (as measured: 409 000 to 459 000; the constants of the mathematical routines summed at every start: some millions)
CALLS = 100            # the calls of the system of a start (as measured: 67 to 73)
TIMES = {"natively": 1.5, "through C": 1.3}   # what is taken off a start: so many times the start of the C program of its kind in the same turn
BEYOND = {"natively": 390000, "through C": 320000}   # and what may be left, in steps of a loop (as measured, alone 0 to 200 000 and to 130 000, beside loads up to 160 mostly up to 300 000 and 220 000, where many programs want the memory at once up to 470 000 and 260 000; a start 0.3 ms longer: from 480 000 and 420 000 on, most times 600 000 to 700 000)
SURE, SLOW = 1.4, 1.5  # a miss of up to SURE times the bound is no figure where the C program's own median start took more than SLOW times its least
def left(what, t, kind): return statistics.median(x - TIMES[what.rsplit(", ", 1)[1]] * b for x, b in zip(t, kind))
def ways(names, rows, step):
    """what is left of the starts of the programs of each way, the mean of the programs, in steps of a loop"""
    return {how: statistics.mean(left(what, row[0], rows[1][0]) for what, row in zip(names, rows[2:]) if what.endswith(", " + how)) / step for how in TIMES if any(what.endswith(", " + how) for what in names)}
TURNS, ROUNDS, MORE = 100, 3, 6   # the turns of a round, the rounds, and those made behind a miss

PROGRAMS = (("nothing", "BEGIN SKIP END\n", ""),
            ("a line", 'BEGIN print (("a line of a program", new_line)) END\n', "a line of a program\n"),
            ("a module", 'ACCESS TEXTS BEGIN print ((whole (find_char ("a line of a program", "p"), 0), new_line)) END\n', "13\n"))
MODULES = [("lib", "MODULE LIB = DEF PUB PROC twice = (INT i) INT: i * 2; SKIP FED\n", ["--check=no-bounds"])] \
        + [("m" + c, "MODULE M%s = ACCESS LIB DEF PUB INT v%s = twice (%d); SKIP FED\n" % (c.upper(), c, i), []) for i, c in enumerate("abcdefgh", 1)]
APART = ("modules apart", "ACCESS MA, MB, MC, MD, ME, MF, MG, MH BEGIN print ((whole (va + vh, 0), new_line)) END\n", "18\n")
TRIVIAL = "int main(void) { return 0; }\n"
KIND = """#include <sys/mman.h>
int main(void) {   /* what a start asks of the system: 150 pages written to for the first time, 60 calls; and it goes over them */
  char *p = mmap(0, 1 << 25, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if (p == MAP_FAILED || madvise(p, 1 << 25, MADV_NOHUGEPAGE)) return 1;
  for (int i = 0; i < 150; i++) p[i * 28672] = 1;
  for (int i = 0; i < 58; i++) if (mmap(0, 1 << 16, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0) == MAP_FAILED) return 1;
  volatile unsigned sum; unsigned h = 1;
  for (int j = 0; j < 4; j++) for (int i = 0; i < 150; i++) for (int k = 0; k < 4096; k += 64) { h = h * 31 + (unsigned char)p[i * 28672 + k]; if (h & 64) h ^= h >> 7; p[i * 28672 + k] = h; }
  sum = h; return 0;
}
"""
STEP = """#include <stdio.h>
#include <time.h>
int main(void) {   /* the least time of a step of a loop, in ns */
  volatile unsigned s = 1; double least = 1e9;
  for (int k = 0; k < 400; k++) {
    struct timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a);
    for (int i = 0; i < 10000; i++) s = s * 31 + 7;
    clock_gettime(CLOCK_MONOTONIC, &b); double t = (b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec); if (t < least) least = t;
  }
  printf("%.4f\\n", least / 10000); return 0;
}
"""

def measure(out, runs, exes):
    """the helper: starts every executable `runs` times, in turns; a line each: the times in ns, the faults, the statuses"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
    null = os.open(os.devnull, os.O_WRONLY); rows = [([], [], [], []) for _ in exes]
    actions = [(os.POSIX_SPAWN_DUP2, null, 1)]
    for _ in range(runs):
        for i, exe in enumerate(exes):
            t0 = time.perf_counter_ns(); pid = os.posix_spawn(exe, [exe], env, file_actions=actions); os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT); t1 = time.perf_counter_ns(); stood = timed.account(pid); _, status, usage = os.wait4(pid, 0)   # (the account of a thread that has ended, before it is taken away)
            rows[i][0].append(t1 - t0 - (int(stood[1] * 1e9) if stood else 0)); rows[i][1].append(usage.ru_minflt + usage.ru_majflt); rows[i][2].append(os.waitstatus_to_exitcode(status)); rows[i][3].append(usage.ru_maxrss)
    with open(out, "w") as f:
        for row in rows: f.write(";".join(" ".join(map(str, part)) for part in row) + "\n")
    sys.exit(0)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--cc", required=True); ap.add_argument("--trivial-cc", default="cc")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="startcost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp); exes = []; names = []
        ours = []
        for name, text in (("trivial", TRIVIAL), ("kind", KIND), ("step", STEP)):
            src = os.path.join(tmp, name + ".c"); open(src, "w").write(text); ours.append(os.path.join(tmp, name))
            r = run_limited(a.trivial_cc.split() + ["-O1", src, "-o", ours[-1]], 120, env=env)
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
        step_exe = ours.pop(); unit = []; counted = {}
        try:
            count = steps.Steps(tmp, a.trivial_cc)
            for what, exe in zip(names, exes): counted[what] = count.whole([exe], cwd=tmp)
        except steps.NotHad as e: steps.not_had("startcost, the instructions of a start", str(e))
        except steps.Failed as e: bad += 1; print("STARTCOST FAIL: the instructions of a start are not counted: %s" % e)
        def a_round(k):
            out = os.path.join(tmp, "measured"); unit.append(float(run_limited([step_exe], 60, env=env, cwd=tmp).stdout))
            r = run_limited([sys.executable, os.path.abspath(__file__), "--measure", out, str(TURNS)] + ours + exes, 600, env=env, cwd=tmp)
            if r.returncode != 0 or not os.path.exists(out): print("STARTCOST FAIL: the starts are not measured (status %s) %s" % (r.returncode, r.stderr[:300])); sys.exit(1)
            with open(out) as f: rows = [[list(map(int, part.split())) for part in line.split(";")] for line in f]
            os.remove(out); return rows
        def together(rounds): return [[sum((one[i][j] for one in rounds), []) for j in range(len(rounds[0][i]))] for i in range(len(rounds[0]))]
        def missed(rounds):
            return any(x > BEYOND[how] for how, x in ways(names, together(rounds), min(unit)).items())
        rounds, _ = timed.judged(a_round, missed, ROUNDS, MORE)
        rows = together(rounds)
    base_t, base_f = min(rows[1][0]), min(rows[0][1]); worst_f = worst_t = worst_i = 0; step = min(unit)
    if a.show: print("  a start of the C program of a start's kind takes %d us at the least; the C program that does nothing %d page faults" % (base_t // 1000, base_f))
    for what, (t, faults, statuses, held) in zip(names, rows[2:]):
        least, most, tl = min(faults) - base_f, max(faults), min(t)
        ratio = statistics.median(x / max(b, 1) for x, b in zip(t, rows[1][0])); more = left(what, t, rows[1][0]) / step
        worst_f = max(worst_f, least)
        if a.show: print("  %-22s %.2f times the start of the C program of its turn, and %d steps of a loop beyond, the medians of %d turns; %5d us at the least (%.1f times its least), median %5d us; page faults above the C program's %d, of all starts %d to %d"
                         % (what + ":", ratio, more, len(t), tl // 1000, tl / base_t, statistics.median(t) // 1000, least, min(faults), most))
        if any(statuses): bad += 1; print("STARTCOST FAIL %s: %d of %d starts did not end with status 0" % (what, sum(1 for s in statuses if s), len(statuses)))
        if least > FAULTS_LEAST: bad += 1; print("STARTCOST FAIL %s: a start takes %d page faults above the C program's %d, the bound is %d" % (what, least, base_f, FAULTS_LEAST))
        if most - min(faults) > FAULTS_SPREAD: bad += 1; print("STARTCOST FAIL %s: the page faults of %d starts go from %d to %d, the bound on the spread is %d" % (what, len(faults), min(faults), most, FAULTS_SPREAD))
        if a.show: print("  %-22s %d KiB held at the most" % ("", max(held)))
        if max(held) > STORAGE: bad += 1; print("STARTCOST FAIL %s: a start holds %d KiB, the bound is %d" % (what, max(held), STORAGE))
        if what in counted:
            n, _, calls = counted[what]; worst_i = max(worst_i, n)
            if a.show: print("  %-22s %d instructions, %d calls of the system" % ("", n, calls))
            if n > STEPS: bad += 1; print("STARTCOST FAIL %s: a start executes %d instructions, the bound is %d" % (what, n, STEPS))
            if calls > CALLS: bad += 1; print("STARTCOST FAIL %s: a start calls the system %d times, the bound is %d" % (what, calls, CALLS))
    slow = statistics.median(rows[1][0]) / base_t
    for how, more in ways(names, rows, step).items():
        worst_t = max(worst_t, more)
        if a.show: print("  the programs %s: %d steps of a loop beyond %.1f times the start of the C program of their turn" % (how, more, TIMES[how]))
        if more > SURE * BEYOND[how] or more > BEYOND[how] and slow <= SLOW: bad += 1; print("STARTCOST FAIL %s: a start takes %d steps of a loop beyond %.1f times the start of the C program of its kind in the same turn (the medians of %d turns, the mean of the programs), the bound is %d" % (how, more, TIMES[how], len(rounds) * TURNS, BEYOND[how]))
        elif more > BEYOND[how]: steps.not_had("startcost", "a start %s takes %d steps of a loop beyond %.1f times the start of the C program of its kind (the bound is %d); the median start of that program itself took %.1f times its least" % (how, more, TIMES[how], BEYOND[how], slow))
    print("startcost: %d programs started %d times each (at the most %d page faults above a C program that does nothing, %d instructions, %d steps of a loop beyond the start of a C program of their kind), %d beyond the bounds or wrong"
          % (len(names), len(rounds) * TURNS, worst_f, worst_i, worst_t, bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--measure"]: measure(sys.argv[2], int(sys.argv[3]), sys.argv[4:])
    main()
