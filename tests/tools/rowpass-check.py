#!/usr/bin/env python3
"""What the passes before a call of a C function cost that no output shows (X100; spec/foreign_interface.md 3.1).

1. The pass over the row behind an element's name, and its way out.  Where a C function is given the name of a
   row's element written as a subscripted row (`c (row[1], n)`: C's array through its first element), the bytes
   that are no value are zeros in every element of the row: a pass over the row at every such call, 0.27 ns an
   element.  A loop that gives each element of a long row so would pay a pass an element; a name through an
   identity (`REF S e = row[i]; c (e)`) is one element, by the reference engine's own distinction.  So
   tests/ffi/rowpass.a68 counts with C functions that stain the bytes and look around the element they are given,
   and is run with a bound on its time:
   - behind a call with `row[1]` no element of a thousand is stained; behind a call with the identity all but the
     one named still are (999): the pass is over the row in the one case and over ONE element in the other;
   - two hundred thousand calls through an identity over a row of as many elements, and two hundred calls with
     `row[1]` over a row of a million, end within the bound (a pass over the row for every element of the first
     loop would take eleven seconds; the second is 54 ms of passes).
2. The frame of a routine with such a call (tests/ffi/padframe.a68, an element of four kilobytes).  The pass leaves
   no value, so it has no place in the frame: with --text (the compiler that writes a native text) the frames of
   four routines are read from the text, and each is far below an element's size; and the program, whose routine
   calls itself twelve thousand times through such a call, runs under the stack limit of a shell (eight
   megabytes soft, where a place of an element a level is fifty megabytes).
3. Whose the storage is, asked without a lock (tests/ffi/padworkers.a68).  A name of the heap is asked for, a name
   of a local variable is not; the bodies of a parallel loop call a C function with the one and with the other.
   At 1, 4, 16 and 64 workers the loop with the heap's name takes at most FACTOR times the loop with the
   variable's, by the median over five turns of the ratio of the two loops of a turn (X185: the least of either over the
   turns may come from another moment; asked of the loader, which has one lock for every thread, it took three times as
   long with one worker and sixty times from four on).
4. The copies of row values are given back (X139, X153; tests/ffi/rowcopies.a68).  A row value whose elements are not
   the program's own (a string denotation) is handed over as a copy, freed behind the call, and behind the bracket
   of a call marked BLOCKING, whose copies are made before it: two hundred thousand calls with a denotation of 500
   bytes end within a bound on the largest resident set (the copies kept would be a hundred megabytes).

The programs read around the element they name or measure themselves: that has a meaning only in a compiled
program, so the engines are the two compilers.
Usage: rowpass-check.py --compile "COMMAND ..." [--compile "COMMAND ..."]... [--text "COMMAND ..."] [--tree DIR] [--show]
(--compile: the commands that compile a program, pa68nc and pa68cc with the prelude and -L; --text: pa68c --native
with the prelude; the test library is found at run time through LD_LIBRARY_PATH)"""
import argparse, os, re, resource, statistics, sys, tempfile
import cost
from limited import run_limited

FACTOR = 4; ELEMENT = 4048; FRAME = 1024
FRAME_OUTPUT = "617266377 617266377 2331401908 7407196536000"

def shells_stack():
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK); want = 8 << 20
    resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))

def frames(a, tmp, env):
    """the frames of the four routines of padframe.a68 in the native text: a number of failures"""
    text = os.path.join(tmp, "padframe.s")
    r = run_limited(a.text.split() + ["-o", text, "tests/ffi/padframe.a68"], 600, cwd=a.tree, env=env)
    if r.returncode != 0 or not os.path.exists(text): print("ROWPASS FAIL: the native text of padframe.a68 is not written (status %s)\n%s" % (r.returncode, r.stderr[:300])); return 1
    lines = open(text, errors="replace").read().split("\n"); bad = 0
    for name in ("as_a_row", "by_an_identity", "four_times", "down"):
        at = [k for k, l in enumerate(lines) if re.match(r"# routine \d+: routine %s at " % name.replace("_", ""), l)]      # (a tag is kept without its underscores)
        size = None
        if len(at) == 1:
            for l in lines[at[0] + 1:]:
                if l.startswith("# routine "): break
                m = re.match(r"\s+subq \$(\d+), %rsp$", l)
                if m: size = int(m.group(1)); break
        if a.show: print("  the frame of %s: %s bytes" % (name, size))
        if size is None: bad += 1; print("ROWPASS FAIL: the frame of the routine %s is not found in the native text" % name)
        elif size >= FRAME: bad += 1; print("ROWPASS FAIL: the routine %s has a frame of %d bytes (an element has %d: a place of an element for a pass that leaves no value?); the bound is %d" % (name, size, ELEMENT, FRAME))
    return bad

def compiled(a, command, source, tmp, env, name):
    exe = os.path.join(tmp, name)
    r = run_limited(command.split() + [source, "-o", exe], 600, cwd=a.tree, env=env)
    if r.returncode != 0: print("ROWPASS FAIL: %s is not compiled by %s (status %s)\n%s" % (source, command.split()[0], r.returncode, r.stderr[:300])); return None
    return exe

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compile", action="append", required=True); ap.add_argument("--text"); ap.add_argument("--tree", default="."); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    cases = [("the counts and the two loops", "", "0 999 0 999\n200000 200", 5, 256)]
    copies = [("the copies given back", "", "25000000", 30, 32)]
    bad = 0; runs = 0
    for command in a.compile: bad += cost.bounded("rowpass", "tests/ffi/rowpass.a68", command, a.tree, cases, a.show); runs += 1
    for command in a.compile: bad += cost.bounded("rowcopies", "tests/ffi/rowcopies.a68", command, a.tree, copies, a.show); runs += 1
    with tempfile.TemporaryDirectory(prefix="rowpass-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        if a.text: bad += frames(a, tmp, env); runs += 1
        for k, command in enumerate(a.compile):
            exe = compiled(a, command, "tests/ffi/padframe.a68", tmp, env, "padframe%d" % k); runs += 1
            if not exe: bad += 1; continue
            r = run_limited([exe], 120, cwd=a.tree, env=env, preexec_fn=shells_stack)
            if a.show: print("  padframe under a shell's stack, %s: status %s, %s" % (" ".join(command.split()[:2]), r.returncode, r.stdout.strip()[:60]))
            if r.returncode != 0 or r.stdout.strip() != FRAME_OUTPUT:
                bad += 1; print("ROWPASS FAIL: padframe.a68 under the stack limit of a shell: status %s, written %s\n%s" % (r.returncode, r.stdout.strip()[:60], r.stderr[:300]))
        for k, command in enumerate(a.compile):
            exe = compiled(a, command, "tests/ffi/padworkers.a68", tmp, env, "padworkers%d" % k)
            if not exe: bad += 1; runs += 1; continue
            for workers in (1, 4, 16, 64):
                runs += 1
                r = run_limited([exe], 300, cwd=a.tree, env=dict(env, PA68_WORKERS=str(workers)))
                turns = [[int(x) for x in l.split()] for l in r.stdout.splitlines() if re.fullmatch(r"\d+ \d+", l.strip())]
                if r.returncode != 0 or len(turns) != 5:
                    bad += 1; print("ROWPASS FAIL: padworkers.a68 at %d workers: status %s, %d turns\n%s" % (workers, r.returncode, len(turns), r.stderr[:300])); continue
                heap, variable = min(t[0] for t in turns), min(t[1] for t in turns)
                ratio = statistics.median(t[0] / max(t[1], 1) for t in turns)
                if a.show: print("  %s, %d workers: the heap's name %.2f times a variable's, the median of %d turns (at the least %.2f ns a call and %.2f)"
                                 % (" ".join(command.split()[:2]), workers, ratio, len(turns), heap / 4000000, variable / 4000000))
                if ratio > FACTOR:
                    bad += 1; print("ROWPASS FAIL: at %d workers a call with a name of the heap takes %.2f times one with a variable's, the median of %d turns (at the least %.2f ns and %.2f): more than %d times (is a lock taken to ask whose the storage is?)"
                                    % (workers, ratio, len(turns), heap / 4000000, variable / 4000000, FACTOR))
    print("rowpass: %d runs (the pass over a row behind a name and its way out, counted and bounded; the copies given back; the frames of such calls; whose the storage is at 1 to 64 workers), %d wrong or beyond a bound" % (runs, bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
