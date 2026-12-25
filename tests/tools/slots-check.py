#!/usr/bin/env python3
"""slots-check.py - no routine of an IR dump reads a slot of its own frame that nothing has stored.

A frame's slots are cleared where the routine is entered, and there only: a clause that is elaborated again (a turn of a loop, a
backward jump, a routine put in place in either) finds in them what the turn before has left.  So whatever reads a slot must stand behind
a store of it on every way from the routine's first instruction, and what a declaration without a value gives its variable is such a store
(doc/ir/optimiser.md, "Local generators").  This is the rule read a second time, from the text of `pa68ir --opt`: which slots are stored on
every way is worked out over the branches of the dump, a routine at a time.  Not judged: a slot that a routine inside stores (the way there is
no branch), what a nonlocal jump brings to a label (its slots are what they were), and a load directly behind the test that its declaration
has been elaborated (`fail class 2`, then the label the test goes on at): that test is the proof, at run time.
usage: slots-check.py --tool PA68IR [--flags FLAGS] [--jobs N] [--list] FILE...   (or --dump FILE... for dumps already made)
       slots-check.py --tool PA68IR [--flags FLAGS] --long-way      (the walk that is given up: what it stores)
       slots-check.py --self-test"""
import argparse, concurrent.futures, os, re, shlex, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
threading.stack_size(64 << 20)
HEAD = re.compile(r"routine (\d+) (.*?): (\d+) parameters, (\d+) slots, parent (\d+)")
LINE = re.compile(r"\s+(\d+): (\S+)(.*)")
def routines(text):
    head, code = None, []
    for l in text.split("\n"):
        m = HEAD.match(l)
        if m:
            if head: yield head, code
            head, code = m, []; continue
        m = LINE.match(l)
        if m and head: code.append((int(m.group(1)), m.group(2), m.group(3)))
    if head: yield head, code
def exposed(head, code):
    """(line, slot) of every load of a slot of the frame's own that some way reaches with nothing stored"""
    params = int(head.group(3)); lab = {}; n = len(code)
    for k, (_, op, rest) in enumerate(code):
        if op == "label": lab[re.search(r"L\d+", rest).group(0)] = k
    loads = {}; stores = {}
    for k, (_, op, rest) in enumerate(code):
        if op in ("ld", "st"):
            m = re.search(r"\[(\d+):(\d+)\]", rest)
            if m and m.group(1) == "0": (loads if op == "ld" else stores)[k] = int(m.group(2))
    wanted = {s for s in loads.values() if s > params}
    if not wanted: return []
    bit = {s: 1 << i for i, s in enumerate(sorted(wanted))}; full = (1 << len(bit)) - 1
    starts = sorted({0} | set(lab.values()) | {k + 1 for k, c in enumerate(code) if c[1] in ("br", "brfalse", "brcase", "ret", "stop", "jump", "fail") and k + 1 < n})
    ends = {s: (starts[i + 1] if i + 1 < len(starts) else n) for i, s in enumerate(starts)}
    came = {0: full}; work = [0]      # the slots that may be without a store where a block begins
    while work:
        b = work.pop(); left = came[b]; e = ends[b]
        for k in range(b, e):
            if k in stores and stores[k] in bit: left &= ~bit[stores[k]]
        op, rest = code[e - 1][1], code[e - 1][2]; to = [lab[x] for x in re.findall(r"\bL\d+", rest) if x in lab] if op in ("br", "brfalse", "brcase") or (op == "jump" and re.match(r"\s*(\[?0|L)", rest)) else []
        if op not in ("br", "ret", "stop", "jump", "fail") and e < n: to.append(e)
        for t in to:
            new = came.get(t, 0) | left
            if t not in came or new != came[t]: came[t] = new; work.append(t)
    out = []
    for b, left in came.items():
        for k in range(b, ends[b]):
            if k in loads and loads[k] in bit and left & bit[loads[k]] and not (k > 1 and code[k - 1][1] == "label" and code[k - 2][1] == "fail" and "class 2" in code[k - 2][2]): out.append((code[k][0], loads[k]))
            if k in stores and stores[k] in bit: left &= ~bit[stores[k]]
    return sorted(out)
def judge(text):
    all_ = list(routines(text)); parent = {int(h.group(1)): int(h.group(5)) for h, _ in all_}; inner = set(); found = []; loads = 0
    for h, code in all_:      # the slots a routine inside stores
        for _, op, rest in code:
            m = re.search(r"\[(\d+):(\d+)\]", rest) if op == "st" else None
            if m and m.group(1) != "0":
                r = int(h.group(1))
                for _ in range(int(m.group(1))): r = parent.get(r, 0)
                inner.add((r, int(m.group(2))))
    for h, code in all_:
        loads += sum(1 for c in code if c[1] == "ld")
        for at, slot in exposed(h, code):
            if (int(h.group(1)), slot) not in inner: found.append((h.group(1) + " " + h.group(2), at, slot))
    return found, loads
TURN = """routine 7 program at 1:1: 0 parameters, 3 slots, parent 1
  1: const INT 3
  2: st [0:2] %1
  3: label L1
  4: ld INT [0:2]
  5: brfalse %4 L2
{fresh}  8: ld BOOL [0:2]
  9: brfalse %8 L3
  10: st [0:3] %4
  11: label L3
  12: ld INT [0:3]
  13: br L1
  14: label L2
  15: ret
"""
TESTED = """routine 7 program at 1:1: 0 parameters, 2 slots, parent 1
  1: br L1
  2: label L1
  3: fail class {n} identifier x
  4: label L2
  5: ld INT [0:2]
  6: ret
"""
def self_test():
    """a turn of a loop with and without the store where the declaration stands, and a load behind the test of its declaration"""
    want = [(TURN.replace("{fresh}", "  6: skip INT\n  7: st [0:3] %6\n"), 0), (TURN.replace("{fresh}", ""), 1), (TURN.replace("{fresh}", "  6: skip INT\n  7: st [1:3] %6\n"), 1),
            (TESTED.replace("{n}", "2"), 0), (TESTED.replace("{n}", "1"), 0), (TESTED.replace("  3: fail class {n} identifier x\n", ""), 1)]
    for text, n in want:
        found = judge(text)[0]
        if len(found) != n: print(f"FAIL slots-check's self-test: {len(found)} loads told, not {n}, of\n{text}"); sys.exit(1)
    print("slots: the self-test's six texts are judged as they should be")
def long_way(tool, flags):
    """a way to the first assignation longer than the optimiser looks is given up, with the store; one it can look through has none (behind a
    choice: on a straight line the store would be seen to be dead, and gone)"""
    def text(turns): return "BEGIN\n  REF INT u = HEAP INT := 0;\n  FOR i TO 2 DO\n    INT far;\n" + "    u +:= i; u +:= i; u +:= i; u +:= i;\n" * turns + "    (i = 1 | far := 3 | far := i); u +:= far\n  OD;\n  print (whole (u, 0))\nEND\n"
    for turns, want in ((250, 0), (3000, 1)):
        with tempfile.TemporaryDirectory() as d:
            f = d + "/long.a68"; open(f, "w").write(text(turns)); r = limited.run_limited([tool] + shlex.split(flags) + [f], 300)
        got = sum(1 for _, code in routines(r.stdout) for c in code if c[1] == "skip")
        if r.returncode != 0 or got != want: print(f"FAIL a way of {4 * turns} assignations before the variable's own: {got} patterns stored, not {want} (status {r.returncode})"); return 1
    print("slots: a way longer than the optimiser looks is given up with the pattern stored"); return 0
def main():
    if sys.argv[1:] == ["--self-test"]: self_test(); return
    ap = argparse.ArgumentParser(); ap.add_argument("--tool"); ap.add_argument("--flags", default="--opt"); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--dump", action="store_true"); ap.add_argument("--list", action="store_true"); ap.add_argument("--long-way", action="store_true"); ap.add_argument("files", nargs="*")
    a = ap.parse_args(); bad = 0; total = 0; refused = 0
    if a.long_way: sys.exit(long_way(a.tool, a.flags))
    def one(f):
        if a.dump: return f, open(f, errors="replace").read(), 0
        # (a dump is made for no device: pa68ir takes no --vec)
        extra = shlex.split(open(f[:-4] + ".flags").read()) if os.path.exists(f[:-4] + ".flags") else []
        r = limited.run_limited([a.tool] + shlex.split(a.flags) + [x for x in extra if x not in ("--no-gnu", "--opt") and not x.startswith("--vec")] + [f], 300); return f, r.stdout, r.returncode
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for f, text, st in pool.map(one, a.files):
            found, loads = judge(text); total += loads; refused += st == 3
            if st not in (0, 3) or (st == 0 and not HEAD.search(text)): bad += 1; print(f"FAIL {f}: no dump to judge (status {st})"); continue
            if found:
                bad += 1; print(f"FAIL {f}: {len(found)} loads of a slot that nothing may have stored: " + "; ".join(f"{r}, instruction {i}, slot {s}" for r, i, s in (found if a.list else found[:3])))
    print(f"slots: {len(a.files)} programs, {total} loads, {bad} programs read a slot that nothing may have stored, {refused} refused by the compiler")
    sys.exit(1 if bad else 0)
main()
