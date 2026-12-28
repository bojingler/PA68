#!/usr/bin/env python3
"""What a scan or a sort of the PARALLEL library costs, and where a long scan fails: counts and a line.

The serial part of scan_real, prefix_sums_real, sort_real and sort_int (a tree of at most parallel_leaf = 1024 elements;
rt/lib/parallel.a68, doc/libraries.md) works in rows of its own since X89: a scan makes its prefixes in one row,
a sort merges between two.  Until then the scan was a recursion that made a row at every node of its tree and for
every element, the sort one that made a row at every merge and a descriptor for every element: 116 to 236 bytes
of the heap an element, a call for every node, 150 to 200 ns an element.  No result shows any of this, and a
time on a machine that does other things shows it badly.  So tests/tools/scancost.a68 is run three ways:

- on the reference interpreter with its trace (a line for every instruction), over rows of 1, 2, 3, 4, 5, 9, 100
  and 1000 elements.  The calls a row makes more than a row of one element are those of the library's structure
  and no other.  A row of one element is answered by one routine.  A scan of two to four elements makes one
  call more (the routine of the short rows and the one that gives the result its bounds), a longer one two
  whatever its length (the tree's routine, the block's and the bounds'); a scan with a routine also the
  routine's calls, one for every element of every right half of the tree (1 for two elements, 13 for nine,
  4932 for a thousand); a sort two (the tree's routine, the block's and the bounds') and one for every pass
  of merges above the trees of two to four elements that are written out (none to three elements, 1 from
  four, 2 from eight, 8 for a thousand).  (The numbers of elements are read with five digits each: reading
  takes a call a digit.)
- natively with one worker and the collector's report (PA68_GC=verbose): what 200 calls over a thousand elements
  allocate more than no call is at most 12 bytes an element a call (8 now: the row of the result; 212 for a
  scan and 116 for a sort before X89), and 40 calls over five thousand elements, whose halves and quarters are
  tasks that each yield a row, at most 60 (39 now; 236 and 140).  A row variable given to a scan or a sort is
  read where it stands: a copy for the call would be 8 bytes more, 16 in all.
- natively with four workers and the pool's report (PA68_POOL_VERBOSE=1), ten calls over a million elements: at
  most a task for every 256 elements and at least one for every 512 (one for every 489, as before X89: tasks
  of 513 to 1024 elements).

The effects pass says for the four calls of tests/tools/scancost.a68 that the row variable is lent to the call
(--effects; "a row lent to the call", X83): no routine of the four yields or trims the row it is given.  Before
X89 it said so for none of them.

tests/tools/scandeep.a68 is a routine that scans a row of two elements with itself, under a stack of 64 MiB:
natively 32000 levels deep, through C (--c) 40000.  The stack holds that with the frames a short row stands on
(the routine of the short rows: 37391 and 46545 levels at the most) and not with the frame of a block on the way
(17615 and 22772): the shape that the review of X85 found for the reductions.  The library before X89 goes 34339
levels deep through C; natively with the optimiser it went 32996 and goes 38062 since X90 (its tree is copied for
the routine with the routine in place: one frame a level), so of the two depths it is the one through C that
tells the libraries apart.

tests/tools/scannest.a68 is the same with rows of n elements (n and the levels are read; the first call of the scan
goes down).  A level stands on the frame of a block and holds two rows of the data stack, the row it scans and
the row of the block's prefixes (until X89 the prefixes were rows of the heap: one row a level).  Two bounds:
- rows of 16 elements under a stack of 64 MiB: 14000 levels natively and 18000 through C.  The machine stack is
  the limit there, and the block's one frame holds 16688 and 21151 levels where the recursion before X89, a
  frame for every depth of the tree, held 10943 and 11699.
- rows of 1024 elements under a stack of 1 GiB, natively: 56000 levels.  The data stack (1 GiB for the program's
  thread) is the limit there: 63585 levels with two rows of 8 KiB a level, which is half of what the library
  before X89 reached where the machine stack let it (128220 under 2 GiB), and 42000 with a third row.  The
  bound says that a level holds two rows and no more.  (Where the system allows no stack of 1 GiB the case is
  not tried, and the tool says so.)

And two programs fail on purpose, because a failure is the one thing through which a program sees the order of
a scan's calls and the tasks they are made in:

- tests/tools/scanorder.a68 scans 1, 2, ... n with a routine that fails in one way for the operands of one call of
  the tree and in another way for those of a second call.  The calls of a scan come in the order of the
  recursion over its tree (the left half, the right half, then the right half's prefixes from left to right),
  which this tool writes down for itself (`calls_in_order`); for rows of 2 to 100 elements it names two calls,
  each way round, and the failure reported on the reference interpreter must be the one of the earlier call.
  The calls named are, above all, every two that follow each other: another order has two of them the other
  way round.
- tests/tools/scanfail.a68 fails in a scan over 5000 elements in three ways (its first comment has them); the line
  that is reported names the failure that the order of the recursion meets first and the tasks it is met in, on
  the reference interpreter, natively at one and at four workers and through C at 128 (--c).  A place in the
  library's text is compared as the file alone, a task as its kind and its number: the lines of the library
  move with every change to it.  The paths of the tasks were worked out from the tree before any engine ran.
Both are what the library before X89 reports too.
Usage: scancost-check.py --reference "COMMAND ..." --native "COMMAND ..." [--c "COMMAND ..."] [--effects "COMMAND ..."]
       [--tree DIR] [--jobs N] [--show]
(the commands that run a program on the reference interpreter, natively and through C and the one that writes the
effects of a program, each with the prelude; --jobs: so many programs at a time, 8 unless given; --show: the counts)"""
import argparse, concurrent.futures, os, re, resource, sys, tempfile, threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)
import limited
from limited import run_limited

KINDS = ((1, "prefix_sums_real"), (2, "scan_real with a routine"), (3, "sort_real"), (4, "sort_int"))
LENGTHS = (1, 2, 3, 4, 5, 9, 100, 1000)   # (the rows of the trace: the first is what the others are counted from)
# (elements, calls, the most bytes an element a call)
STORAGE = ((1000, 200, 12), (5000, 40, 60))
A_TASK_AT_MOST_FOR, A_TASK_AT_LEAST_FOR = 256, 512
FEW = 4                                   # (a scan of at most so many elements is written out in a routine of its own)
LENT = (("prefix_sums_real (a)", "a"), ("scan_real (a, plus)", "a"), ("sort_real (a)", "a"), ("sort_int (k)", "k"))   # (the calls of scancost.a68 and their rows)
STACK_MIB, DEEP_NATIVE, DEEP_C = 64, 32000, 40000
# (elements, the machine stack in MiB, the levels natively, the levels through C or 0: not tried there)
NESTS = ((16, 64, 14000, 18000), (1024, 1024, 56000, 0))
QUEUED = re.compile(r"pa68: pool: (\d+) workers, (\d+) tasks queued")
ALLOCATED = re.compile(r"pa68 gc: \d+ collections in \d+ ms, peak heap \d+ KiB, (\d+) KiB allocated in all")
# (the kind of scanfail.a68, where the failure is positioned, what is reported)
FAILURES = ((1, "scanfail.a68", "error F-division-by-zero: integral division by zero in task main/DPAR[1]/DPAR[1]/DPAR[2]"),
            (2, "scanfail.a68", "error F-division-by-zero: modulo by zero in task main/DPAR[1]/DPAR[1]"),
            (3, "parallel.a68", "error F-real-exception: real overflow in task main/DPAR[2]/DPAR[1]/DPAR[1]"))

def routine_calls(n):
    """the calls of its routine that a scan over n elements makes: one for every element of every right half"""
    if n == 1: return 0
    left = (n + 1) // 2
    return routine_calls(left) + routine_calls(n - left) + (n - left)

def passes(n):
    """the passes of merges of a sort over n elements, two at the least: the depths above the trees of two to four elements"""
    width, depth = 1, 0
    while 4 * width <= n: width += width; depth += 1
    return depth

def expected_calls(kind, n):
    """the calls a row of n elements makes more than a row of one (which has the one routine that answers it)"""
    if kind >= 3: return 2 + passes(n)
    return (1 if n <= FEW else 2) + (routine_calls(n) if kind == 2 else 0)

def calls_in_order(values, calls):
    """the scan of tests/tools/scanorder.a68 as the recursion over its tree: the prefixes; the operands of every
    call are appended to `calls` in the order in which the calls are made"""
    n = len(values)
    if n == 1: return [values[0]]
    left_size = (n + 1) // 2
    left, right = calls_in_order(values[:left_size], calls), calls_in_order(values[left_size:], calls)
    prefixes = list(left)
    for y in right:
        calls.append((left[-1], y)); prefixes.append(2 * left[-1] + y)
    return prefixes

ORDER_LENGTHS = (2, 3, 4, 5, 6, 7, 8, 9, 12, 16, 25, 100)
DIVISION, REMAINDER = "error F-division-by-zero: integral division by zero in task main", "error F-division-by-zero: modulo by zero in task main"
def order_cases():
    """(n, the two pairs of operands, what is reported): for every length two calls each way round.  Every two
    calls that follow each other (an order that is not the recursion's has two such calls the other way round),
    up to sixty calls all of them and beyond that every sixteenth pair; all pairs of calls where there are at
    most five; and two calls far apart"""
    cases = []
    for n in ORDER_LENGTHS:
        calls = []; calls_in_order(list(range(1, n + 1)), calls); last = len(calls) - 1
        if last == 0: cases.append((n, calls[0], (0, 0), DIVISION)); cases.append((n, (0, 0), calls[0], REMAINDER)); continue
        pairs = [(i, j) for i in range(last + 1) for j in range(i + 1, last + 1)] if last < 5 else \
                sorted({(i, i + 1) for i in range(0, last, 1 if last < 60 else 16)} | {(last - 1, last), (last // 3, 2 * last // 3), (0, last)})
        for i, j in pairs:
            for first, second in ((calls[i], calls[j]), (calls[j], calls[i])):
                if first == second: continue
                met = next(c for c in calls if c == first or c == second)   # (the call that is made first)
                cases.append((n, first, second, DIVISION if met == first else REMAINDER))
    return cases

def small_stack():
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    resource.setrlimit(resource.RLIMIT_STACK, (STACK_MIB << 20, hard))

def stack_allowed(mib):
    hard = resource.getrlimit(resource.RLIMIT_STACK)[1]
    return hard == resource.RLIM_INFINITY or hard >= mib << 20

def stack_of(mib):
    def set_it():
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        resource.setrlimit(resource.RLIMIT_STACK, (mib << 20, hard))
    return set_it

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True); ap.add_argument("--native", required=True); ap.add_argument("--c", default="")
    ap.add_argument("--effects", default="")
    ap.add_argument("--tree", default="."); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    source, failing, ordering, deep = "tests/tools/scancost.a68", "tests/tools/scanfail.a68", "tests/tools/scanorder.a68", "tests/tools/scandeep.a68"
    nest = "tests/tools/scannest.a68"
    bad = 0; runs = 0
    def fail(line):
        nonlocal bad
        bad += 1; print("SCANCOST FAIL " + line)
    with tempfile.TemporaryDirectory(prefix="scancost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        def run(cmd, limit, **kw):
            """a run; once more where the tool itself died (limited.tool_crashed)"""
            r = run_limited(cmd, limit, **kw)
            if limited.tool_crashed(r.stderr, r.returncode):
                limited.flake(" ".join(cmd[-2:]), r.stderr); r = run_limited(cmd, limit, **kw)
            return r
        # ---- the calls, on the reference interpreter's trace ----
        def trace(job):
            kind, n = job
            r = run(a.reference.split() + ["--trace", source], 300, input="%05d %d 1\n" % (n, kind), cwd=a.tree, env=env)
            if r.returncode != 0 or not r.stdout.strip(): return None, "status %s %s" % (r.returncode, r.stderr[-300:] if r.returncode != 0 else "nothing written")
            return sum(1 for l in r.stderr.splitlines() if l.endswith(" call")), ""
        jobs = [(kind, n) for kind, _ in KINDS for n in LENGTHS]
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool: traced = dict(zip(jobs, pool.map(trace, jobs)))
        for kind, name in KINDS:
            runs += len(LENGTHS)
            wrong = [traced[(kind, n)][1] for n in LENGTHS if traced[(kind, n)][0] is None]
            if wrong: fail("%s: the run on the reference interpreter: %s" % (name, wrong[0])); continue
            calls = {n: traced[(kind, n)][0] for n in LENGTHS}
            if a.show: print("  %s: calls over %s elements: %s" % (name, ", ".join(str(n) for n in LENGTHS), ", ".join(str(calls[n]) for n in LENGTHS)))
            if calls[1] < 1: fail("%s: no call in the trace: nothing is counted" % name); continue
            for n in LENGTHS[1:]:
                more, expected = calls[n] - calls[1], expected_calls(kind, n)
                if more != expected:
                    fail("%s: a row of %d elements makes %d calls more than a row of one, %d expected (%s%s)" % (name, n, more, expected,
                         "the routine of the short rows and the one of the bounds, where a row of one has the one that answers it" if kind <= 2 and n <= FEW else "the tree's routine, the block's and the one of the bounds, where a row of one has the one that answers it",
                         ", and the routine's" if kind == 2 else ", and a pass of merges for every depth above the trees written out" if kind >= 3 else ""))
                    break
        # ---- the storage, natively with one worker ----
        def allocated(kind, n, times):
            r = run(a.native.split() + [source], 300, input="%05d %d %d\n" % (n, kind, times), cwd=a.tree, env=dict(env, PA68_WORKERS="1", PA68_GC="verbose"))
            m = ALLOCATED.search(r.stderr)
            if r.returncode != 0 or not m: return None, "status %s, %s" % (r.returncode, "no report of the collector" if r.returncode == 0 else r.stderr[-300:])
            return int(m.group(1)), ""
        jobs = [(kind, n, times) for kind, _ in KINDS for n, calls, _ in STORAGE for times in (0, calls)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool: measured = dict(zip(jobs, pool.map(lambda job: allocated(*job), jobs)))
        for kind, name in KINDS:
            for n, times, most in STORAGE:
                runs += 2
                (none, why), (some, why2) = measured[(kind, n, 0)], measured[(kind, n, times)]
                if none is None or some is None: fail("%s: the run with the collector's report: %s" % (name, why or why2)); continue
                kib = some - none; an_element = kib * 1024 / (n * times)
                if a.show: print("  %s: %d calls over %d elements allocate %d KiB, %.1f bytes an element a call" % (name, times, n, kib, an_element))
                if kib < n * times * 4 // 1024: fail("%s: %d calls over %d elements allocate %d KiB more than none: less than a result: nothing is counted" % (name, times, n, kib))
                elif an_element > most: fail("%s: %d calls over %d elements allocate %d KiB, %.0f bytes an element a call, at most %d expected (a row of the result%s)" % (name, times, n, kib, an_element, most,
                                                  "" if n <= 1024 else ", and a row for every task and every node above"))
        # ---- the tasks queued, natively with four workers ----
        n, times, workers = 1000000, 10, 4
        def queued_by(kind): return run(a.native.split() + [source], 300, input="%d %d %d\n" % (n, kind, times), cwd=a.tree, env=dict(env, PA68_WORKERS=str(workers), PA68_POOL_VERBOSE="1"))
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, a.jobs)) as pool: reports = dict(zip([kind for kind, _ in KINDS], pool.map(queued_by, [kind for kind, _ in KINDS])))
        for kind, name in KINDS:
            runs += 1
            r = reports[kind]
            m = QUEUED.search(r.stderr)
            if r.returncode != 0 or not m:
                fail("%s: the run with %d workers: status %s, %s" % (name, workers, r.returncode, "no report of the pool" if r.returncode == 0 else r.stderr[-300:])); continue
            queued, most, least = int(m.group(2)), n * times // A_TASK_AT_MOST_FOR, n * times // A_TASK_AT_LEAST_FOR
            if a.show: print("  %s: %d tasks queued for %d calls over %d elements" % (name, queued, times, n))
            if queued > most: fail("%s: %d tasks queued for %d calls over %d elements, at most %d expected (a task for every %d elements)" % (name, queued, times, n, most, A_TASK_AT_MOST_FOR))
            elif queued < least: fail("%s: %d tasks queued for %d calls over %d elements, at least %d expected (a task for every %d elements)" % (name, queued, times, n, least, A_TASK_AT_LEAST_FOR))
        # ---- the rows are lent to the calls: what the effects pass says of the four calls ----
        if a.effects:
            runs += 1
            text = open(os.path.join(a.tree, source)).read().splitlines()
            want = []
            for call, name in LENT:
                (line, column), = [(i + 1, l.index(call) + call.index("(") + 2) for i, l in enumerate(text) if call in l]   # (where the row stands in the call)
                want.append("%d:%d a row lent to the call: %s" % (line, column, name))
            r = run(a.effects.split() + [source], 600, cwd=a.tree, env=env)
            said = set((r.stdout + r.stderr).replace(" (its own)", "").splitlines())
            if a.show: print("  the effects pass: %d of the %d calls have their row lent" % (sum(1 for w in want if w in said), len(want)))
            if r.returncode != 0: fail("the effects of %s: status %s %s" % (source, r.returncode, r.stderr[-300:]))
            for w in want:
                if w not in said: fail("the effects pass does not say \"%s\": the row is copied for the call (a routine yields or trims the row it is given?)" % w)
        # ---- a routine that scans a short row with itself, under a small stack ----
        for cmd, depth, how in ((a.native, DEEP_NATIVE, "natively"), (a.c, DEEP_C, "through C")):
            if not cmd: continue
            runs += 1
            r = run(cmd.split() + [deep], 600, input="%d\n" % depth, cwd=a.tree, env=dict(env, PA68_WORKERS="1"), preexec_fn=small_stack)
            if a.show: print("  a scan of two elements with itself, %d levels deep %s under a stack of %d MiB: status %s" % (depth, how, STACK_MIB, r.returncode))
            if r.returncode != 0 or r.stdout.strip() != "-%d" % depth:
                fail("a scan of two elements with itself, %d levels deep %s under a stack of %d MiB: status %s, %s (the frames of a short row)" % (depth, how, STACK_MIB, r.returncode,
                     (r.stderr.strip().split("\n") or [""])[-1][:200] if r.returncode != 0 else "written: " + r.stdout.strip()[:40]))
        # ---- a routine that scans a longer row with itself: the block's frame, and its two rows of the data stack ----
        def nested(case):
            n, mib, cmd, depth, how = case
            r = run(cmd.split() + [nest], 600, input="%d %d\n" % (n, depth), cwd=a.tree, env=dict(env, PA68_WORKERS="1"), preexec_fn=stack_of(mib))
            return case, r
        cases = []
        for n, mib, native_levels, c_levels in NESTS:
            if not stack_allowed(mib): print("scancost: a scan of %d elements with itself is not tried: the system allows no stack of %d MiB" % (n, mib)); continue
            cases += [(n, mib, cmd, depth, how) for cmd, depth, how in ((a.native, native_levels, "natively"), (a.c, c_levels, "through C")) if cmd and depth]
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
            for (n, mib, cmd, depth, how), r in pool.map(nested, cases):
                runs += 1
                if a.show: print("  a scan of %d elements with itself, %d levels deep %s under a stack of %d MiB: status %s" % (n, depth, how, mib, r.returncode))
                if r.returncode != 0 or r.stdout.strip() != "0":
                    fail("a scan of %d elements with itself, %d levels deep %s under a stack of %d MiB: status %s, %s (%s)" % (n, depth, how, mib, r.returncode,
                         (r.stderr.strip().split("\n") or [""])[-1][:200] if r.returncode != 0 else "written: " + r.stdout.strip()[:40],
                         "the frame of a block" if n <= 100 else "a level holds more than the row it scans and the row of the prefixes"))
        # ---- the order of a scan's calls, on the reference interpreter ----
        def ordered(case):
            n, first, second, want = case
            r = run(a.reference.split() + [ordering], 300, input="%d %d %d %d %d\n" % ((n,) + first + second), cwd=a.tree, env=env)
            lines = [l for l in r.stderr.splitlines() if ": error " in l]
            if r.returncode != 1 or not lines: return "status %s, %s" % (r.returncode, (r.stderr.strip().splitlines() or [r.stdout.strip() or "nothing reported"])[-1][:200])
            said = "error " + lines[0].partition(": error ")[2]
            return "" if said == want else said
        cases = order_cases()
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool: verdicts = list(zip(cases, pool.map(ordered, cases)))
        runs += len(cases); wrong = [(c, got) for c, got in verdicts if got]
        if a.show: print("  the order of the calls: %d pairs of calls over rows of %s elements, %d not in the order of the recursion" % (len(cases), ", ".join(str(n) for n in ORDER_LENGTHS), len(wrong)))
        for (n, first, second, want), got in wrong[:5]:
            fail("the order of the calls of a scan over %d elements: with the calls for %s and %s marked, reported %s; expected %s" % (n, first, second, got, want))
        if len(wrong) > 5: fail("the order of the calls: %d more pairs of calls" % (len(wrong) - 5))
        # ---- which failure a long scan reports, and in which task ----
        engines = [("the reference interpreter", a.reference, "1"), ("natively, one worker", a.native, "1"), ("natively, four workers", a.native, "4")]
        if a.c: engines.append(("through C, 128 workers", a.c, "128"))
        def failure(job):
            (kind, where, want), (how, cmd, workers) = job
            r = run(cmd.split() + [failing], 300, input="%d\n" % kind, cwd=a.tree, env=dict(env, PA68_WORKERS=workers))
            lines = [l for l in r.stderr.splitlines() if ": error " in l]
            if r.returncode != 1 or not lines: return "status %s, %s" % (r.returncode, (r.stderr.strip().splitlines() or ["nothing reported"])[-1][:200])
            line = re.sub(r"(DPAR(?: FOR)?)@[^\s\[]*(\[\d+\])", r"\1\2", lines[0])   # (a task: its kind and its number)
            place, _, said = line.partition(": error ")
            place = re.sub(r":\d+:\d+$", "", place).rsplit("/", 1)[-1]                # (the place: the file)
            if place != where or "error " + said != want: return "%s: error %s" % (place, said)
            return ""
        jobs = [(f, e) for f in FAILURES for e in engines]
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool: verdicts = list(zip(jobs, pool.map(failure, jobs)))
        for ((kind, where, want), (how, _, _)), got in verdicts:
            runs += 1
            if a.show: print("  the failing scan %d, %s: %s" % (kind, how, "as expected" if not got else got))
            if got: fail("the failing scan %d, %s: reported %s; expected %s: %s" % (kind, how, got, where, want))
    limited.report_flakes()
    print("scancost: %d runs of scans and sorts with their calls, storage, tasks, depth, the order of their calls and their failures, %d beyond the bounds or wrong" % (runs, bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
