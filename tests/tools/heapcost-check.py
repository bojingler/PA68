#!/usr/bin/env python3
"""What the heap's memory costs a program: bounds on its page faults and on its largest resident set (X97).

The collector takes its memory from the system as zero pages and leaves a page alone until the program uses a
block on it; a block is cleared when it is handed out only where it has been used before, and what a collection
frees is kept for the blocks that follow (rt/sys/src/gc.rs; doc/native/heap.md, "Where the heap's memory comes from").
Until X97 every span of 256 KiB and every large block was written from end to end when it was taken, under the
allocator's lock once there were workers, and taken and written again after every collection that had found it
empty.  No output shows the difference: the page faults of a run and its largest resident set do, and the system
counts both exactly.  The programs, each with what its bounds are there for:
- rows of 1 MiB of which two elements are used, natively (the collector keeps what a collection frees and hands
  it out again: before, every row was mapped and cleared anew, 259 page faults a row);
- the same rows through C, where nothing is collected (a row that nobody touches costs its two pages: before, the
  resident set was every row whole);
- tasks at four workers that make rows of 8 KiB and of 800 KiB (blocks of a thread's cache and large blocks
  under the lock: before, 2 million page faults at one worker and 9 million at sixteen);
- many workers that allocate a little each (512 bodies at 128 workers, forty small rows each), judged by the
  collector's own count of its arenas' resident pages (PA68_GC=resident, X240: rt/sys/src/gc.rs counts them page by
  page with `mincore`), not by the system's count of the process's resident set, which is kept per processor and
  read without what has not been carried over yet (at 128 threads megabytes short, the more the quieter the machine:
  11 to 45 MB read where the process had 55 to 67 MB).  The count follows the program's schedule all the same: how many
  bodies are in flight at a collection decides what is live, and the collector allows two live heaps beside it
  (medians of five runs 43 to 46 MB where the program has its processors, 45 to 55 MB beside 128 spinning processes, 26 to 35
  where it is confined to few).  So it is bounded only by what no schedule can bring a correct build to: the program
  holds at most 30 MiB at a collection (128 bodies with all forty rows; measured 15 to 18 MiB at the most), and the
  collector allows two live heaps beside it, so no more than about 90 MiB are handed out at once (measured at most
  60 MB in single runs under every load the reviews and I tried); the median of five runs within 100000 KiB, which
  what the program writes when nothing is collected lies beyond (121 to 122 MB under every condition measured; an
  allowance fifty times too large reads 119 MB where the program has its processors and goes over too, but 86 to 105
  MB confined to one processor, where the rows and the pieces below, whose figures follow no schedule, catch it), and
  at least half of the most the collector found live at a collection in every run (the program's blocks are of the
  classes and written whole: a count below that is wrong).  With huge pages in the arenas,
  or every span written when it is taken as before X97, it holds 160 to 176 MB where it has its processors and goes
  over; what it cannot see where it has few is the threads' test's (below);
- rows of names that are made first and filled later (the first review of X97: a collection in between marks
  them, which reads every element; a page of zero from the system that is read before it is written costs
  two page faults, so a large block whose layout holds pointers is touched when it is handed out, once a
  collection has run: left as the system gave them, these rows took 37 800 page faults; the rows made before
  the first collection, 16 MiB, are still met twice: 29 100 where the build before, which cleared every row by
  hand, took 25 800).
Each is compiled and run once, the many-workers program five times; the sums they print are worked out here.  The
four other programs have one thread or four, whose readings of the system's count move by a megabyte or two under the
loads measured (the tasks at four workers by six, 26 to 32 MB): they keep their bounds.  (A program that the check's
Python helper starts inherits the helper's own resident set as the least of its reading, about 11 MB: the rows
through C hold 6.6 to 6.9 MB and read 9.5 to 11.7.)

Many threads that allocate a little each, at the collector's interface (tests/native/workers.c, 128 threads), in five
steps with a barrier between them: every thread makes blocks of twenty classes (all but the one of 2048 bytes: the
smallest, the largest and those that do not divide a page among them), twice a refill's worth and one more each, and a
large block of which it writes a byte; drops every second block, and a collection runs with every thread waiting;
makes as many again (the class's free list holds exactly that many, in whole refills: not a page may be added); drops
two classes whole, and a collection empties their spans; makes a refill's worth and one more of the class nobody had
(new spans on the used granules) and of a class whose list is empty (ranges of spans carved before).  The program
counts the pages under every block it made from their addresses, and the collector's count must be that, page for
page, at every step.  How many processors the threads get and in which order they run decides which blocks a thread
gets, never how many pages lie under them: huge pages in the arenas, a span or a thread's range written when it is
taken (fresh, on a used granule, or the rest of a carved span), what a thread pays for written when it pays (the
first payment or a later one), a large block written on every page, a cache that keeps more of its class's free list
at a refill than a refill takes or a list cut wrong: each is pages beyond what was made, alone, confined to one
processor or beside a full machine (the review of X240, round two: build/validation/x240/review2).

The collector's count is proven before it is read (tests/native/resident.c, four runs at the collector's interface,
every count worked out from the pages written): "owe" fills four arenas, 136 MiB into the fourth, drops every second
granule and makes large blocks until the collector gives granules back for the zero pages taken (the owe rule; the
most holds the headers made before, which only the look before the giving back sees); "collect" fills three with no
look after it and runs collections until one gives back what was idle (the most is what was written, seen only before
that giving back); "fall" goes on from there with two collections more and then blocks made again until the count has
risen by a quarter of what was given back (the most stays what was written at every look); "threads" has sixteen
threads make blocks, counts by the C entry under the lock, makes more and lets the report's own last look, taken under
the lock where threads exist, say them.  In each the report's line on the standard error must say what the program
worked out.

And free storage in pieces (the first review of X97), at the collector's own interface, where a collection can be
called for (tests/native/pieces.c: blocks of one size are made and written, most are dropped, blocks of another
size that do not go where they lay are made until the program holds as much as before, six times).  What the
program holds is resident anyway; the bound is on what is resident beside it.  The collector as first built kept
the pieces of a round (its rule keeps what the program may take again, and the program took fresh memory
instead): up to 1.44 times of what the build before X97 had resident.  Now it gives back as much of what it keeps
as the program takes of zero pages meanwhile, 4 MiB at a time, and takes used runs before runs of zero pages.
As measured, in KiB (the build before X97; the collector as first built):
  200 000 / 400 000 bytes, every second kept     112 000  (132 700; 154 200)   the program holds 97 700
  1 000 000 / 3 000 000, every third             153 000  (184 100; 243 700)   146 500
  500 000 / 600 000, every second                146 900  (142 700; 196 100)   122 100   <- the build before is lower by 4 MiB
  2 000 000 / 2 100 000, every second            159 800  (158 100; 219 100)   146 500   <- the build before is lower by 2 MiB
  40 000 / 700 000, every second                 127 000  (175 600; 149 400)    97 700
  3 000 000 / 1 000 000, every second            153 100  (217 400; 202 800)   146 500
(4 MiB are what the collector owes before it gives back.)
Usage: heapcost-check.py --nc "COMMAND ..." --cc "COMMAND ..." --pieces "COMMAND ..." --look "COMMAND ..."
                          --workers "COMMAND ..." [--show]
(the commands that compile a program natively and through C: pa68nc and pa68cc with the prelude; and the commands
that compile and link tests/native/pieces.c, resident.c and workers.c with the system layer, to which `-o FILE` is
added)"""
import argparse, os, re, statistics, sys, tempfile
import limited
from limited import run_limited

ROWS = """BEGIN
  INT n = 131072; INT s := 0;
  FOR round TO %d DO REF [] INT b = HEAP [1 : n] INT; b[1] := round; b[n] := round; s +:= b[1] + b[n] + b[n OVER 2] OD;
  print ((whole (s, 0), new_line))
END
"""
TASKS = """BEGIN
  [] INT sums = DPAR FOR w TO 64 DO
    BEGIN INT s := 0;
          FOR k TO 2000 DO REF [] INT b = HEAP [1 : 1000] INT; b[1] := k; b[1000] := w; s +:= b[1] + b[1000] + b[500] OD;
          FOR k TO 200 DO REF [] INT b = HEAP [1 : 100000] INT; b[1] := k; b[100000] := w; s +:= b[1] + b[100000] + b[50000] OD;
          s
    END
  OD;
  INT s := 0; FOR w TO 64 DO s +:= sums[w] OD;
  print ((whole (s, 0), new_line))
END
"""
SPARSE = """BEGIN
  INT bodies = 512;
  [] INT sums = DPAR FOR w TO bodies DO
    BEGIN
      INT s := 0;
      [1 : 40] REF [] INT held;
      FOR k TO 40 DO
        INT n = (k MOD 5 + 1 | 3, 20, 100, 500, 3000);
        held[k] := HEAP [1 : n] INT;
        FOR i TO n DO held[k][i] := w + k OD
      OD;
      FOR k TO 40 DO s +:= held[k][1] + held[k][UPB held[k]] OD;
      s
    END OD;
  INT all := 0;
  FOR w TO bodies DO all +:= sums[w] OD;
  print ((whole (all, 0), new_line))
END
"""
NAMES = """BEGIN
  INT rows = 48, n = 131072;
  [1 : rows] REF [] REF INT table;
  FOR k TO rows DO table[k] := HEAP [1 : n] REF INT OD;
  REF INT one = HEAP INT := 3;
  FOR k TO rows DO FOR i TO n DO table[k][i] := one OD OD;
  INT s := 0; FOR k TO rows DO s +:= table[k][1] + table[k][n] OD;
  print ((whole (s, 0), new_line))
END
"""
# (name, text, how it is compiled, workers, the sum, page faults at the most, KiB resident at the most, what is
# resident: "process" the system's largest resident set of a run, "arenas" the median over ARENA_RUNS runs of the
# collector's count of its arenas' resident pages at the most, with the median of the page faults)
# as measured (and before X97): rows natively 4 800 page faults, 19 MB (531 000, 23 MB); rows through C 1 150, 10 MB,
# the helper's own (67 000, 271 MB); tasks 8 000 to 19 000, 26 to 32 MB (2.4 million, 30 to 32 MB); many workers 13 000
# to 16 000 page faults, the arenas' count 43 to 46 MB (medians of five) where the program has its processors,
# 45 to 55 beside 128 spinning processes, 26 to 35 where it has few; with huge pages in the arenas 160 to 176 MB, with
# every span written when it is taken (as before X97) 161 to 167, every thread's range 164 to 171.
ARENA_RUNS = 5         # the runs of the many-workers program; its figures are their medians
ARENA_BOUND = 100000   # KiB: above what any schedule gives a correct build (about 90 MiB), below no collection (121 MB)
WORKERS = 128          # the threads of tests/native/workers.c
PROGRAMS = (("rows of 1 MiB, two elements used", ROWS % 2048, "natively", 1, sum(2 * r for r in range(1, 2049)), 40000, 32000, "process"),
            ("rows of 1 MiB, two elements used", ROWS % 256, "through C", 1, sum(2 * r for r in range(1, 257)), 8000, 32000, "process"),
            ("tasks that make rows", TASKS, "natively", 4, sum(sum(k + w for k in range(1, 2001)) + sum(k + w for k in range(1, 201)) for w in range(1, 65)), 400000, 64000, "process"),
            ("many workers, a little each", SPARSE, "natively", 128, sum(2 * (w + k) for w in range(1, 513) for k in range(1, 41)), 60000, ARENA_BOUND, "arenas"),
            ("rows of names made first and filled later", NAMES, "natively", 1, 48 * 6, 33000, 115000, "process"))

# (the shape: FIRST SECOND COUNT EVERY ROUNDS; the largest resident set in KiB at the most)
PIECES = (("200000 400000 500 2 6", 120000), ("1000000 3000000 150 3 6", 163000), ("500000 600000 250 2 6", 157000),
          ("2000000 2100000 75 2 6", 170000), ("40000 700000 2500 2 6", 137000), ("3000000 1000000 50 2 6", 163000))

def resident_report(err):
    """(KiB at the most, KiB at the end, looks, looks refused, KiB live at a collection at the most) from the collector's
    report under PA68_GC=resident, or None"""
    m = re.search(r"pa68 gc: the arenas' resident pages: (\d+) KiB at the most, (\d+) KiB at the end, \d+ KiB of arenas mapped, (\d+) looks, (\d+) refused; (\d+) KiB live at a collection at the most", err)
    return tuple(int(x) for x in m.groups()) if m else None

def as_worked_out(r, word):
    """whether a run of a test at the collector's interface (resident.c, workers.c) ended well, its last line saying that
    every count was as the test worked it out, and the collector's report saying what that line says; and the line"""
    last = (r.stdout.strip().splitlines() or [""])[-1]
    wanted = re.match(word + r": .*every count as (?:written|made); the report: (\d+) KiB at the most, (\d+) KiB at the end$", last)
    said = resident_report(r.stderr)
    return bool(r.returncode == 0 and wanted and said and said[2] > 0 and said[3] == 0 and said[:2] == (int(wanted.group(1)), int(wanted.group(2))) and said[0] > 0), last

def measure(out, exe):
    """the helper: runs the program, writes its page faults and the kilobytes of its largest resident set, ends as it ended"""
    pid = os.fork()
    if pid == 0: os.execv(exe, [exe])
    _, status, usage = os.wait4(pid, 0)
    with open(out, "w") as f: f.write("%d %d" % (usage.ru_minflt + usage.ru_majflt, usage.ru_maxrss))
    sys.exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--cc", required=True); ap.add_argument("--pieces", required=True)
    ap.add_argument("--look", required=True); ap.add_argument("--workers", required=True); ap.add_argument("--show", action="store_true")
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="heapcost-") as tmp:
        base = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}; base["TMPDIR"] = tmp
        # the collector's count of its arenas' resident pages is proven before it is read, then 128 threads at the
        # collector's interface are judged by it page for page
        for test, command, runs in (("resident", a.look, (["owe"], ["collect"], ["fall"], ["threads"])), ("workers", a.workers, ([str(WORKERS)],))):
            exe = os.path.join(tmp, test)
            r = run_limited(command.split() + ["-o", exe], 120, env=dict(os.environ, TMPDIR=tmp))
            if r.returncode != 0: bad += 1; print("HEAPCOST FAIL %s: tests/native/%s.c is not compiled (status %s) %s" % (test, test, r.returncode, r.stderr[:300])); continue
            for args in runs:
                r = run_limited([exe] + args, 300, env=dict(base, PA68_GC="resident"), cwd=tmp)
                ok, last = as_worked_out(r, test)
                if not ok: bad += 1; print("HEAPCOST FAIL %s %s: the collector's count is not what the test worked out (status %s): %s %s" % (test, args[0], r.returncode, r.stdout[-900:], r.stderr[-300:]))
                elif a.show: print("  %-58s %s" % ("%s %s:" % (test, args[0]), last))
        for k, (name, text, how, workers, want, max_faults, max_kib, judged) in enumerate(PROGRAMS):
            what = "%s, %s, %d worker%s" % (name, how, workers, "" if workers == 1 else "s")
            src = os.path.join(tmp, "p%d.a68" % k); open(src, "w").write(text); exe = os.path.join(tmp, "p%d" % k); out = os.path.join(tmp, "measured%d" % k)
            r = run_limited((a.nc if how == "natively" else a.cc).split() + [src, "-o", exe], 600, env=dict(os.environ, TMPDIR=tmp))
            if r.returncode != 0: bad += 1; print("HEAPCOST FAIL %s: not compiled (status %s) %s" % (what, r.returncode, r.stderr[:300])); continue
            if judged == "arenas":
                runs = []
                for n in range(ARENA_RUNS):
                    r = run_limited([sys.executable, os.path.abspath(__file__), "--measure", out, exe], 300, env=dict(base, PA68_WORKERS=str(workers), PA68_GC="resident"), cwd=tmp)
                    seen = resident_report(r.stderr)
                    if r.returncode != 0 or r.stdout.strip() != str(want) or not os.path.exists(out) or seen is None or seen[2] == 0 or seen[3] != 0 or seen[0] < seen[4] // 2:
                        runs = None; bad += 1; print("HEAPCOST FAIL %s, run %d: status %s, written %r where %d is expected, the collector's count (most, end, looks, refused, live) %s: no look, a look refused or less than half of what was live is wrong %s" % (what, n + 1, r.returncode, r.stdout[:40], want, seen, r.stderr[-300:])); break
                    faults, rss = map(int, open(out).read().split()); runs.append((faults, seen[0], rss))
                if runs is None: continue
                faults, kib = statistics.median(f for f, _, _ in runs), statistics.median(k for _, k, _ in runs)
                if a.show: print("  %-58s %8d page faults, %7d KiB of the arenas resident at the most (medians of %d runs: %s; the system's reading %s KiB)" % (what + ":", faults, kib, ARENA_RUNS, " ".join(str(k) for _, k, _ in runs), " ".join(str(s) for _, _, s in runs)))
                if faults > max_faults: bad += 1; print("HEAPCOST FAIL %s: %d page faults (the median of %d runs), the bound is %d" % (what, faults, ARENA_RUNS, max_faults))
                if kib > max_kib: bad += 1; print("HEAPCOST FAIL %s: %d KiB of the collector's arenas resident at the most (the median of %d runs), the bound is %d" % (what, kib, ARENA_RUNS, max_kib))
                continue
            r = run_limited([sys.executable, os.path.abspath(__file__), "--measure", out, exe], 300, env=dict(base, PA68_WORKERS=str(workers)), cwd=tmp)
            if r.returncode != 0 or r.stdout.strip() != str(want) or not os.path.exists(out):
                bad += 1; print("HEAPCOST FAIL %s: status %s, written %r where %d is expected %s" % (what, r.returncode, r.stdout[:40], want, r.stderr[:300])); continue
            faults, kib = map(int, open(out).read().split())
            if a.show: print("  %-58s %8d page faults, %7d KiB resident at the most" % (what + ":", faults, kib))
            if faults > max_faults: bad += 1; print("HEAPCOST FAIL %s: %d page faults, the bound is %d" % (what, faults, max_faults))
            if kib > max_kib: bad += 1; print("HEAPCOST FAIL %s: %d KiB resident at the most, the bound is %d" % (what, kib, max_kib))
        exe = os.path.join(tmp, "pieces")
        r = run_limited(a.pieces.split() + ["-o", exe], 120, env=dict(os.environ, TMPDIR=tmp))
        if r.returncode != 0: bad += 1; print("HEAPCOST FAIL free storage in pieces: tests/native/pieces.c is not compiled (status %s) %s" % (r.returncode, r.stderr[:300]))
        else:
            for shape, max_kib in PIECES:
                r = run_limited([exe] + shape.split(), 120, env=base, cwd=tmp); out = r.stdout.split()
                if r.returncode != 0 or len(out) != 2: bad += 1; print("HEAPCOST FAIL free storage in pieces, %s: status %s, written %r %s" % (shape, r.returncode, r.stdout[:60], r.stderr[:300])); continue
                kib, held = int(out[0]), int(out[1])
                if a.show: print("  %-58s %7d KiB resident at the most, the program held %d" % ("free storage in pieces, " + shape + ":", kib, held))
                if kib > max_kib: bad += 1; print("HEAPCOST FAIL free storage in pieces, %s: %d KiB resident at the most, the bound is %d (the program held %d)" % (shape, kib, max_kib, held))
    print("heapcost: the collector's count proven (four runs), %d threads at its interface page for page, %d programs with bounds on their page faults and their resident set (one of them by the collector's count, the medians of %d runs), %d shapes of free storage in pieces with bounds on their resident set, %d beyond them or wrong" % (WORKERS, len(PROGRAMS), ARENA_RUNS, len(PIECES), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--measure"]: measure(sys.argv[2], sys.argv[3])
    main()
