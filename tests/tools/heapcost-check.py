#!/usr/bin/env python3
"""What the heap's memory costs a program: bounds on its page faults and on its largest resident set (X97).

The collector takes its memory from the system as zero pages and leaves a page alone until the program uses a
block on it; a block is cleared when it is handed out only where it has been used before, and what a collection
frees is kept for the blocks that follow (rt/sys/src/gc.rs; doc/native.md, "Where the heap's memory comes from").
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
- many workers that allocate a little each (512 bodies at 128 workers, forty small rows each: the resident set
  is what they touched; with huge pages in the collector's arenas it was 153 MB, since a huge page is resident
  whole at its first touch);
- rows of names that are made first and filled later (the first review of X97: a collection in between marks
  them, which reads every element; a page of zero from the system that is read before it is written costs
  two page faults, so a large block whose layout holds pointers is touched when it is handed out, once a
  collection has run: left as the system gave them, these rows took 37 800 page faults; the rows made before
  the first collection, 16 MiB, are still met twice: 29 100 where the build before, which cleared every row by
  hand, took 25 800).
Each is compiled and run once; the sums they print are worked out here.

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
Usage: heapcost-check.py --nc "COMMAND ..." --cc "COMMAND ..." --pieces "COMMAND ..." [--show]
(the commands that compile a program natively and through C: pa68nc and pa68cc with the prelude; and the command
that compiles and links tests/native/pieces.c with the system layer, to which `-o FILE` is added)"""
import argparse, os, sys, tempfile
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
# (name, text, how it is compiled, workers, the sum, page faults at the most, KiB resident at the most)
# as measured (and before X97): rows natively 4 800 page faults, 19 MB (531 000, 23 MB); rows through C 1 150, 10 MB
# (67 000, 271 MB); tasks 8 000 to 19 000, 29 to 32 MB (2.4 million, 30 to 32 MB); many workers 13 000, 11 to 17 MB
# (19 000, 40 to 53 MB; 153 MB with huge pages in the arenas).  The build before is beyond five of the eight bounds.
PROGRAMS = (("rows of 1 MiB, two elements used", ROWS % 2048, "natively", 1, sum(2 * r for r in range(1, 2049)), 40000, 32000),
            ("rows of 1 MiB, two elements used", ROWS % 256, "through C", 1, sum(2 * r for r in range(1, 257)), 8000, 32000),
            ("tasks that make rows", TASKS, "natively", 4, sum(sum(k + w for k in range(1, 2001)) + sum(k + w for k in range(1, 201)) for w in range(1, 65)), 400000, 64000),
            ("many workers, a little each", SPARSE, "natively", 128, sum(2 * (w + k) for w in range(1, 513) for k in range(1, 41)), 60000, 30000),
            ("rows of names made first and filled later", NAMES, "natively", 1, 48 * 6, 33000, 115000))

# (the shape: FIRST SECOND COUNT EVERY ROUNDS; the largest resident set in KiB at the most)
PIECES = (("200000 400000 500 2 6", 120000), ("1000000 3000000 150 3 6", 163000), ("500000 600000 250 2 6", 157000),
          ("2000000 2100000 75 2 6", 170000), ("40000 700000 2500 2 6", 137000), ("3000000 1000000 50 2 6", 163000))

def measure(out, exe):
    """the helper: runs the program, writes its page faults and the kilobytes of its largest resident set, ends as it ended"""
    pid = os.fork()
    if pid == 0: os.execv(exe, [exe])
    _, status, usage = os.wait4(pid, 0)
    with open(out, "w") as f: f.write("%d %d" % (usage.ru_minflt + usage.ru_majflt, usage.ru_maxrss))
    sys.exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--cc", required=True); ap.add_argument("--pieces", required=True); ap.add_argument("--show", action="store_true")
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="heapcost-") as tmp:
        base = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}; base["TMPDIR"] = tmp
        for k, (name, text, how, workers, want, max_faults, max_kib) in enumerate(PROGRAMS):
            what = "%s, %s, %d worker%s" % (name, how, workers, "" if workers == 1 else "s")
            src = os.path.join(tmp, "p%d.a68" % k); open(src, "w").write(text); exe = os.path.join(tmp, "p%d" % k); out = os.path.join(tmp, "measured%d" % k)
            r = run_limited((a.nc if how == "natively" else a.cc).split() + [src, "-o", exe], 600, env=dict(os.environ, TMPDIR=tmp))
            if r.returncode != 0: bad += 1; print("HEAPCOST FAIL %s: not compiled (status %s) %s" % (what, r.returncode, r.stderr[:300])); continue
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
    print("heapcost: %d programs with bounds on their page faults and their resident set, %d shapes of free storage in pieces with bounds on their resident set, %d beyond them or wrong" % (len(PROGRAMS), len(PIECES), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--measure"]: measure(sys.argv[2], sys.argv[3])
    main()
