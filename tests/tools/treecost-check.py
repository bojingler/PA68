#!/usr/bin/env python3
"""What a reduction of the PARALLEL library costs: counts of calls and of tasks, a frame, a depth.

The library elaborates the tree of a reduction (rt/lib/parallel.a68; doc/libraries.md) in three ways by the
number of elements.  A tree of at most sixteen is a recursion with the trees of one to four elements written out,
in a routine that does nothing else.  A longer one is a loop over the nodes of at most sixteen elements.  And
from a number of elements on the halves of a tree are tasks: of a sum from more than 16384 elements on, of a
reduction with a routine from more than parallel_leaf (1024: what the routine costs is not known).  Until X85
every tree was the recursion, a call for every four elements and the nodes above them, with tasks from 1024
elements on: three times the loop that sums at one worker.  No result shows any of this, and a time on a machine
that does other things shows it badly.  So two programs are run and one text is read:

- tests/tools/treecost.a68 on the reference interpreter with its trace (a line for every instruction), over rows
  of 1, 4, 5, 9, 16 and 17 elements and two longer ones below the number from which tasks are made (1000 and 9000
  for a sum, 100 and 1000 for a reduction with a routine).  The calls a row makes more than a row of one element
  are those of the library's structure and no other: none up to four elements, two for every node of the
  recursion from five to sixteen (two for 5, four for 9, six for 16), two from seventeen on whatever the length
  (the routine of a long row and the loop), and with a routine one for every further element, the routine's.
  (The numbers of elements are read with five digits each: reading takes a call a digit.)  And a sum takes at
  most 60 instructions for a further element, the program's loop that fills the rows included (51 now; 69 if the
  nodes that are elaborated in place had at most eight elements and not sixteen, which is the same tree and a
  fifth more time for some rows).
- the same program natively with four workers and the pool's report (PA68_POOL_VERBOSE=1), ten reductions over a
  million elements: the tasks queued say what a task holds.  A sum queues at most a task for every 4096 elements
  and at least one for every 8192 (one for every 7937 now: tasks of 8193 to 16384 elements; one for every 489
  before X85); a reduction with a routine at most one for every 256 and at least one for every 512 (one for
  every 489: tasks of 513 to 1024 elements, as before X85; the sums' size here made a row of 8 000 elements with
  a routine of a microsecond a call seven times as slow at 16 workers as it had been).
- the native text of that program (--text): the routine that a short row enters (the tree's own: tree_real,
  tree_int, sum_tree_real, sum_tree_int) has a frame of at most 816 bytes, what it had before X85, and no string
  store in its prologue.  (With the tasks in that routine the part of the frame that must be cleared passed the
  size from which the native emitter wrote a string store then, and a row of one element took 16 ns where it had
  taken 9.5; with every row sent to the loop, whose routine had a frame of 3200 bytes then, 65 ns.  Since X95 no
  prologue has a string store: a frame is cleared in cells of sixteen bytes where the collector can read it, by
  vector stores written out, by loops of such stores, and a run of one or two cells by the words of its values;
  tests/tools/clears-check.py reads that rule itself.)
  Where the routine of a reduction is known at the call and simple, the optimiser copies the tree's routine for
  it (X90) and a short row enters the copy: the text of this program has no body of tree_real and tree_int then.
  Their copies are read (the routines without a name whose first instruction stands in their text in
  rt/lib/parallel.a68; since X95 also those in the text of tests/tools/reduced.a68, which reduces with the
  larger of two), and the routines themselves in the text of the second program, whose routine has a row
  of its own and gets no copy.  A copy clears in no more cells than its routine does (X95: a cell is cleared, by
  a vector store or by words, where a value lies that may point, and a light routine has none: what stands in
  place in the tree's copy adds nothing to clear; how a cell is cleared may differ, the values of a copy lie
  otherwise), takes an environ of its own only where the routine takes one, and its frame is the
  routine's and eight bytes for every value of a light routine in place at each of the seven calls (at most
  256 bytes more).
- tests/tools/treedeep.a68, a routine that reduces a row of two elements with itself, under a stack of 64 MiB:
  natively (compiled with the optimiser) 40000 levels deep, through C (--c, without it) 45000.  The stack holds
  that with the frames of a short row (48742 and 53747 levels at the most; 43677 and 52404 before X85) and
  not with a frame as large as the loop's on the way (14548 and 32508).
Usage: treecost-check.py --reference "COMMAND ..." --native "COMMAND ..." [--text "COMMAND ..."] [--c "COMMAND ..."]
       [--tree DIR] [--show]
(the commands that run a program on the reference interpreter, natively with the optimiser and through C, and the
one that writes the native text of a program, each with the prelude; --show: the counts)"""
import argparse, concurrent.futures, os, re, resource, sys, tempfile, threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)
import limited
from limited import run_limited

# (the reduction's number in treecost.a68, its name, the calls a further element makes, the two longer numbers of
#  elements of the trace, the elements for which a task is queued: at the most one for so many, at the least one for so many)
KINDS = ((1, "sum_real", 0, 1000, 9000, 4096, 8192), (2, "sum_int", 0, 1000, 9000, 4096, 8192),
         (3, "reduce_real with a routine", 1, 100, 1000, 256, 512), (4, "reduce_int with a routine", 1, 100, 1000, 256, 512))
SHORT = (1, 4, 5, 9, 16, 17)   # (the short rows of the trace: the first is what the others are counted from)
SHORT_TREE = 16                # (a tree of at most so many elements is the recursion)
INSTRUCTIONS = 60              # (the most a sum may take for a further element on the reference interpreter)
FRAME = 816                    # (the most bytes of the frame of a tree's routine: what it had before X85)
TREES = ("treereal", "treeint", "sumtreereal", "sumtreeint")   # (the routines of the trees, as the native text spells them)
LIBRARY = "rt/lib/parallel.a68"   # (the module of the trees, as the native text names its positions)
REDUCED = "tests/tools/reduced.a68"   # (X95: a third text whose copies of the trees are read; given-check.py counts its copies)
COPY_MORE = 256                # (the most bytes a copy's frame has more than its routine's: 224 for mixed, four values at seven calls)
STACK_MIB, DEEP_NATIVE, DEEP_C = 64, 40000, 45000
QUEUED = re.compile(r"pa68: pool: (\d+) workers, (\d+) tasks queued")

def tree_calls(n):
    """the calls of a tree of n elements below its own routine's first: two for every node of the recursion (its
    halves), the routine of a long row and the loop for a longer tree"""
    if n <= 4: return 0
    if n > SHORT_TREE: return 2
    left = (n + 1) // 2
    return 2 + tree_calls(left) + tree_calls(n - left)

def small_stack():
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    resource.setrlimit(resource.RLIMIT_STACK, (STACK_MIB << 20, hard))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True); ap.add_argument("--native", required=True)
    ap.add_argument("--text", default=""); ap.add_argument("--c", default="")
    ap.add_argument("--tree", default="."); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    source, deep = "tests/tools/treecost.a68", "tests/tools/treedeep.a68"
    bad = 0; runs = 0
    def fail(line):
        nonlocal bad
        bad += 1; print("TREECOST FAIL " + line)
    with tempfile.TemporaryDirectory(prefix="treecost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        def run(cmd, limit, **kw):
            """a run; once more where the tool itself died (limited.tool_crashed)"""
            r = run_limited(cmd, limit, **kw)
            if limited.tool_crashed(r.stderr, r.returncode):
                limited.flake(" ".join(cmd[-2:]), r.stderr); r = run_limited(cmd, limit, **kw)
            return r
        # ---- the calls and the instructions, on the reference interpreter's trace ----
        def trace(job):
            kind, n = job
            r = run(a.reference.split() + ["--trace", source], 300, input="%05d %d 1\n" % (n, kind), cwd=a.tree, env=env)
            if r.returncode != 0 or not r.stdout.strip(): return None, "status %s %s" % (r.returncode, r.stderr[-300:] if r.returncode != 0 else "nothing written")
            lines = r.stderr.splitlines()
            return (sum(1 for l in lines if l.endswith(" call")), len(lines)), ""
        jobs = [(kind, n) for kind, _, _, few, many, _, _ in KINDS for n in SHORT + (few, many)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool: traced = dict(zip(jobs, pool.map(trace, jobs)))
        for kind, name, per_element, few, many, _, _ in KINDS:
            lengths = SHORT + (few, many); runs += len(lengths)
            wrong = [traced[(kind, n)][1] for n in lengths if traced[(kind, n)][0] is None]
            if wrong: fail("%s: the run on the reference interpreter: %s" % (name, wrong[0])); continue
            calls = {n: traced[(kind, n)][0][0] for n in lengths}; instructions = {n: traced[(kind, n)][0][1] for n in lengths}
            if a.show: print("  %s: calls over %s elements: %s; instructions over %d and %d: %d and %d" % (name, ", ".join(str(n) for n in lengths),
                             ", ".join(str(calls[n]) for n in lengths), few, many, instructions[few], instructions[many]))
            if calls[1] < 1: fail("%s: no call in the trace: nothing is counted" % name); continue
            for n in lengths[1:]:
                more, expected = calls[n] - calls[1], tree_calls(n) + per_element * (n - 1)
                if more != expected:
                    fail("%s: a row of %d elements makes %d calls more than a row of one, %d expected (%s%s)" % (name, n, more, expected,
                         "the tree's own routine alone" if n <= 4 else "two for every node of the recursion" if n <= SHORT_TREE else "the routine of a long row and the loop, whatever the length",
                         ", and the routine's" if per_element else ""))
                    break
            else:
                if not per_element and instructions[many] - instructions[few] > INSTRUCTIONS * (many - few):
                    fail("%s: %d instructions more for %d further elements, at most %d expected (%d a further element)" % (name, instructions[many] - instructions[few], many - few, INSTRUCTIONS * (many - few), INSTRUCTIONS))
        # ---- the tasks queued, natively with four workers ----
        n, times, workers = 1000000, 10, 4
        for kind, name, _, _, _, a_task_at_most_for, a_task_at_least_for in KINDS:
            runs += 1
            r = run(a.native.split() + [source], 300, input="%d %d %d\n" % (n, kind, times), cwd=a.tree, env=dict(env, PA68_WORKERS=str(workers), PA68_POOL_VERBOSE="1"))
            m = QUEUED.search(r.stderr)
            if r.returncode != 0 or not m:
                fail("%s: the run with %d workers: status %s, %s" % (name, workers, r.returncode, "no report of the pool" if r.returncode == 0 else r.stderr[-300:])); continue
            queued, most, least = int(m.group(2)), n * times // a_task_at_most_for, n * times // a_task_at_least_for
            if a.show: print("  %s: %d tasks queued for %d reductions over %d elements" % (name, queued, times, n))
            if queued < 1: fail("%s: no task queued over %d elements with %d workers: nothing is counted" % (name, n, workers))
            elif queued > most: fail("%s: %d tasks queued for %d reductions over %d elements, at most %d expected (a task for every %d elements)" % (name, queued, times, n, most, a_task_at_most_for))
            elif queued < least: fail("%s: %d tasks queued for %d reductions over %d elements, at least %d expected (a task for every %d elements)" % (name, queued, times, n, least, a_task_at_least_for))
        # ---- the frame of the routine that a short row enters, from the native text ----
        if a.text:
            runs += 1
            out = os.path.join(tmp, "treecost.s")
            r = run(a.text.split() + ["-o", out, source], 600, cwd=a.tree, env=env, preexec_fn=roomy_stack)
            if r.returncode != 0 or not os.path.exists(out): fail("the native text: the compiler failed (status %s) %s" % (r.returncode, r.stderr[-300:]))
            else:
                frames = prologues(out)
                # (X90) the routine of a tree that has no body in this text is read in the text of the second program, its copies here
                out2 = os.path.join(tmp, "treedeep.s")
                r2 = run(a.text.split() + ["-o", out2, deep], 600, cwd=a.tree, env=env, preexec_fn=roomy_stack)
                frames2 = prologues(out2) if r2.returncode == 0 and os.path.exists(out2) else {}
                copies = copied(out, os.path.join(a.tree, LIBRARY))
                # (X95) and the copies in the text of a third program, whose reductions have a routine with a slot (the larger of
                # two: called at the calls of the short tree, in place in its loop) and one with a row of its own
                out3 = os.path.join(tmp, "reduced.s")
                r3 = run(a.text.split() + ["-o", out3, os.path.join(a.tree, REDUCED)], 600, cwd=a.tree, env=env, preexec_fn=roomy_stack)
                if r3.returncode != 0 or not os.path.exists(out3): fail("the native text of %s: the compiler failed (status %s) %s" % (REDUCED, r3.returncode, r3.stderr[-300:]))
                else:
                    more = copied(out3, os.path.join(a.tree, LIBRARY))
                    if not any(more.get(routine) for routine in TREES): fail("the native text of %s has no copy of a tree's routine: nothing is read there" % REDUCED)
                    for routine, found in more.items(): copies.setdefault(routine, []).extend(found)
                for routine in TREES:
                    if routine not in frames: fail("the native text has no routine %s: nothing is read" % routine); continue
                    own = frames[routine]
                    if own[0] is None:
                        own = frames2.get(routine, own)
                        if not copies.get(routine): fail("%s: neither a body nor a copy of it in the text: what a short row enters is not read" % routine)
                    size, string_store = own[0], own[1]
                    if a.show: print("  %s: a frame of %s bytes, cleared in %d cells (%d words by themselves)%s" % (routine, size, len(own[2]), own[3], ", by a string store" if string_store else ""))
                    if size is None: fail("%s: no frame is opened in its prologue: nothing is read" % routine); continue
                    if size > FRAME: fail("%s: a frame of %d bytes, at most %d expected (the routine that a short row enters)" % (routine, size, FRAME))
                    if string_store: fail("%s: its frame is cleared by a string store (rep stosq): a short row pays for it at every call" % routine)
                    if not own[2]: fail("%s: no cell of its frame is cleared in its prologue as this tool reads prologues: nothing is compared" % routine)
                    for label, csize, cstore, ccells, cwords, cenv in copies.get(routine, []):
                        if a.show: print("  %s, the copy %s: a frame of %d bytes, cleared in %d cells (%d words by themselves)%s%s" % (routine, label, csize, len(ccells), cwords,
                                         ", a string store" if cstore else "", ", an environ of its own" if cenv else ""))
                        if cstore: fail("%s, the copy %s: its frame is cleared by a string store (rep stosq): a short row pays for it at every call" % (routine, label))
                        if len(ccells) > len(own[2]):
                            fail("%s, the copy %s: its prologue clears in %d cells of sixteen bytes, the routine's in %d (what stands in place in a copy adds nothing to clear)"
                                 % (routine, label, len(ccells), len(own[2])))
                        if csize > size + COPY_MORE: fail("%s, the copy %s: a frame of %d bytes, at most %d more than the routine's %d expected" % (routine, label, csize, COPY_MORE, size))
                        if cenv and not own[4]: fail("%s, the copy %s: its prologue takes an environ of its own (pa_env_counter), the routine's takes none" % (routine, label))
        # ---- a routine that reduces a short row with itself, under a small stack ----
        for cmd, depth, how in ((a.native, DEEP_NATIVE, "natively"), (a.c, DEEP_C, "through C")):
            if not cmd: continue
            for kind, name in ((1, "reduce_int"), (2, "reduce_real")):
                runs += 1
                r = run(cmd.split() + [deep], 600, input="%d %d\n" % (depth, kind), cwd=a.tree, env=dict(env, PA68_WORKERS="1"), preexec_fn=small_stack)
                if a.show: print("  %s of two elements with itself, %d levels deep %s under a stack of %d MiB: status %s" % (name, depth, how, STACK_MIB, r.returncode))
                if r.returncode != 0 or r.stdout.strip() != "-%d" % depth:
                    fail("%s of two elements with itself, %d levels deep %s under a stack of %d MiB: status %s, %s (the frames of a short row)" % (name, depth, how, STACK_MIB, r.returncode,
                         (r.stderr.strip().split("\n") or [""])[-1][:200] if r.returncode != 0 else "written: " + r.stdout.strip()[:40]))
    limited.report_flakes()
    print("treecost: %d runs and texts of reductions with their calls, tasks, frames and depths, %d beyond the bounds or wrong" % (runs, bad))
    sys.exit(1 if bad else 0)

def roomy_stack():
    """the compiler's stack grows with its input: as much as the limits of the recipe allow (tools/limits.sh), never without a limit"""
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

def prologues(path):
    """for every routine of the native text (the name behind pa_rN_): the bytes of the frame its prologue opens, and
    whether the prologue has a string store; a prologue ends where the text of the first instruction begins"""
    frames = {}; name = None
    for line in open(path, errors="replace"):
        m = re.match(r"pa_r\d+_(\w+):", line)
        if m: name = m.group(1); frames[name] = [None, False, set(), 0, False]; continue
        if name is None: continue
        if line.startswith("# %"): name = None; continue
        read_prologue(line, frames[name])
    return frames

def read_prologue(line, rec):
    """a line of a prologue into the record of its routine: the bytes of the frame, a string store, the cells of sixteen
    bytes in which it clears (X95: a store of %xmm15 at the frame's base written out, the cells between the two
    addresses of a loop of such stores, and the cell of a word cleared by itself), the number of such words, an
    environ of its own"""
    m = re.match(r"\s+subq \$(\d+), %rsp", line)
    if m and rec[0] is None: rec[0] = int(m.group(1))
    if "rep stos" in line: rec[1] = True
    m = re.match(r"\s+v?movups %xmm15, (\d+)\(%r12\)", line)
    if m: rec[2].add(int(m.group(1)) // 16)
    m = re.match(r"\s+leaq (\d+)\(%r12\), %(rax|r11)$", line)
    if m and m.group(2) == "rax": rec.append(int(m.group(1)))            # (the first address of a loop, until its last is read)
    if m and m.group(2) == "r11" and len(rec) > 5: rec[2].update(range(rec.pop() // 16, int(m.group(1)) // 16))
    m = re.match(r"\s+movq \$0, (\d+)\(%r12\)", line)
    if m: rec[3] += 1; rec[2].add(int(m.group(1)) // 16)
    if "pa_env_counter" in line: rec[4] = True

def copied(path, library):
    """(X90) the copies in the native text of the routines of the library: for the name of a routine (as the text spells
    it) the routines without a name whose first instruction stands in its text, each with its label and what its
    prologue says (read_prologue)"""
    starts = []
    for n, line in enumerate(open(library, errors="replace"), 1):
        m = re.match(r"\s*(?:PUB )?(?:PURE )?PROC (\w+) = ", line)
        if m: starts.append((n, m.group(1).replace("_", "")))
    def owner(at):
        name = None
        for n, routine in starts:
            if n <= at: name = routine
        return name
    found = {}; label = None; rec = None
    for line in open(path, errors="replace"):
        m = re.match(r"(pa_r\d+)(_\w+)?:", line)
        if m: label = None if m.group(2) else m.group(1); rec = [None, False, set(), 0, False]; continue
        if label is None: continue
        if line.startswith("# %"):
            m = re.search(r" at (\S+):(\d+):\d+$", line.rstrip())
            if m and m.group(1).endswith(os.path.basename(library)) and rec[0] is not None: found.setdefault(owner(int(m.group(2))), []).append([label] + rec)
            label = None; continue
        read_prologue(line, rec)
    return found

if __name__ == "__main__":
    main()
