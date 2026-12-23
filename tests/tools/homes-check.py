#!/usr/bin/env python3
"""The REAL homes of the native text (X171c): a binary64 slot that lives in a vector register for its routine's whole text
(%xmm16 to %xmm31 at x86-64-v4, %xmm8 to %xmm14 below) is stored to its slot before every call and taken again behind
it, and lives in its slot while a packed map runs.  Read from the native text of every PROGRAM compiled with --compiler,
for every routine whose text says "# X171c homes: OFF:REG ...":
- every call outside a packed map is preceded directly by the stores of all the routine's homes to their slots and
  followed directly by their loads, but a call of a routine of the runtime that never returns (NEVER: the real check's
  failure and the failures, which leave the routine for good) has neither (the review of X171c, F3);
- a packed map (the text from a block of stores not followed by a call to the end of its slow path) has the loads behind
  its done and slow labels; a call inside it needs nothing (the homes are in their slots);
- outside those blocks and maps no instruction names a homed slot in the frame (the slot is stale while the home holds
  the value), behind the prologue's loads;
- a task's thunk (pa_thN, a frame of its own) names no register a home may live in;
- with --expect FILE (lines "PROGRAM ROUTINE N": the routine of that header text has N homes at least; "PROGRAM ROUTINE
  <=N": at most), that the programs have the homes their tests are about, and none where they would cost.
A program's FILE.flags are given to the compiler; --no-gnu among them takes --gnu away, as in run-check.py (a program in
PA/68's own dialect).  A program the compiler refuses fails the check unless its FILE.status says 3 (a
test that the compiler is to refuse), and the refusals are counted in the last line (the review of X171c, F4).
Usage: homes-check.py --compiler "PA68C --native ..." [--expect FILE] [--jobs N] PROGRAM...  This is a second
implementation of the rule (patch: amdsysv.a68's line, xh_moves, emit_map_loop), not a reading of the emitter: a call is
any instruction whose mnemonic is call (with or without a size letter), wherever the emitter put it."""
import argparse, concurrent.futures, os, re, resource, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
threading.stack_size(4 << 20)

CALL = re.compile(r"\s*call[lq]?\s+(\S+)")
NEVER = {"pa_x_rchk", "pa_x_fail", "pa_x_fail_string"}   # rt/c/pa68entry.c: they call pa_fail, which leaves for good

def store(l):
    m = re.fullmatch(r"\s+v?movsd (%xmm\d+), (\d+)\(%r12\)", l); return (int(m.group(2)), m.group(1)) if m else None
def load(l):
    m = re.fullmatch(r"\s+v?movsd (\d+)\(%r12\), (%xmm\d+)", l); return (int(m.group(1)), m.group(2)) if m else None

def check_routine(name, lines, homes):
    """the offences of one routine's text (lines from its homes line on)"""
    bad = []; n = len(homes); want = set(homes.items())
    def block(at, kind):   # the n lines from at are kind's lines of every home
        got = set(filter(None, (kind(l) for l in lines[at:at + n])))
        return at >= 0 and at + n <= len(lines) and len([l for l in lines[at:at + n] if kind(l)]) == n and got == want
    k = 1   # lines[0] is the homes line; the prologue's loads follow
    if not block(1, load): bad.append(f"{name}: the homes are not taken from their slots behind the prologue")
    k = 1 + n
    in_map = False; map_from = 0; covered = set(range(1, 1 + n))
    while k < len(lines):
        l = lines[k]
        c = CALL.match(l)
        if c:
            if not in_map and c.group(1) in NEVER:
                if block(k - n, store) or block(k + 1, load): bad.append(f"{name}: line {k}: moves around a call that never returns: {l.strip()}")
                k += 1; continue
            if not in_map:
                if not block(k - n, store): bad.append(f"{name}: line {k}: a call without the stores before it: {l.strip()}")
                if not block(k + 1, load): bad.append(f"{name}: line {k}: a call without the loads behind it: {l.strip()}")
                covered.update(range(k - n, k)); covered.update(range(k + 1, k + 1 + n)); k += 1 + n; continue
        elif not in_map and block(k, store) and not CALL.match(lines[k + n] if k + n < len(lines) else ""):
            in_map = True; map_from = k; k += n; continue   # a packed map begins
        elif in_map and re.match(r"\.LM\d+_\d+_(donev|slow):$", l):
            j = k + 1
            if j < len(lines) and lines[j].strip() == "vzeroupper": j += 1
            if not block(j, load): bad.append(f"{name}: line {k}: {l} without the loads of the homes behind it")
            covered.update(range(j, j + n))
            if l.endswith("_slow:"): in_map = False; covered.update(range(map_from, j + n))
            k = j + n; continue
        k += 1
    if in_map: bad.append(f"{name}: a packed map that is not left through its slow path")
    for k, l in enumerate(lines):
        if k in covered: continue
        for off in homes:
            if re.search(r"(?<![\d+])(0\+)?%d\(%%r12\)" % off, l): bad.append(f"{name}: line {k}: the slot of a home named outside the stores and loads: {l.strip()}")
    return bad

HOME_REG = re.compile(r"%xmm(8|9|1[0-4]|1[6-9]|2[0-9]|3[01])\b")

def thunk_offences(lines):
    """the lines of a task's thunk that name a register a home may live in"""
    bad = []; inside = None
    for k, l in enumerate(lines):
        m = re.match(r"(pa_th\d+):$", l)
        if m: inside = m.group(1)
        elif inside and l.strip() == ".cfi_endproc": inside = None
        elif inside and HOME_REG.search(l) and not l.lstrip().startswith("#"): bad.append(f"{inside}: line {k}: a home's register in a thunk: {l.strip()}")
    return bad

def check_text(text):
    """yields (routine header, homes, offences) for every routine with homes, and the thunks' offences as a routine of their own"""
    lines = text.split("\n"); out = []; head = None
    tb = thunk_offences(lines)
    if tb: out.append(("the thunks", {}, tb))
    for k, l in enumerate(lines):
        if l.startswith("# routine "): head = l
        if l.startswith("# X171c homes:"):
            homes = {int(p.split(":")[0]): p.split(":")[1] for p in l.split(":", 1)[1].split()}
            end = next((j for j in range(k, len(lines)) if lines[j].strip() == ".cfi_endproc"), len(lines))
            out.append((head or "?", homes, check_routine(head or "?", lines[k:end], homes)))
    return out

def roomy_stack():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK); want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--expect"); ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=900); ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    expect = []
    if a.expect:
        for l in open(a.expect):
            if l.strip() and not l.startswith("#"):
                prog, rest = l.split(None, 1); routine, n = rest.rsplit(None, 1)
                expect.append((prog, routine, int(n[2:]), True) if n.startswith("<=") else (prog, routine, int(n), False))
    def one(f):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "text.s")
            fl = f[:-4] + ".flags"
            extra = open(fl).read().split() if os.path.exists(fl) else []
            command = a.compiler.split() + extra
            if "--no-gnu" in extra: command = [w for w in command if w not in ("--gnu", "--no-gnu")]
            p = run_limited(command + ["-o", out, f], a.timeout, preexec_fn=roomy_stack)
            if p.returncode == 2: return f, "the compiler refused the command line: " + p.stderr.strip()[:200]
            if p.returncode != 0 or not os.path.exists(out): return f, None
            return f, check_text(open(out).read())
    failed = 0; homed = 0; routines = 0; refused = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for f, res in pool.map(one, a.files):
            if isinstance(res, str): print(f"HOMES FAIL {f}: {res}"); failed += 1; continue
            if res is None:   # a program the compiler refuses writes no text: its test must say so
                st = f[:-4] + ".status"
                if os.path.exists(st) and open(st).read().strip() == "3": refused += 1
                else: print(f"HOMES FAIL {f}: the compiler refused it and its test does not say so"); failed += 1
                continue
            for head, homes, bad in res:
                routines += 1; homed += len(homes)
                for b in bad[:5]: print(f"HOMES FAIL {f}: {b}")
                if bad: failed += 1
            for prog, routine, n, at_most in expect:
                if os.path.basename(f) == prog:
                    got = max([len(h) for head, h, _ in res if routine in head] or [0])
                    if not at_most and got < n: print(f"HOMES FAIL {f}: {routine} has {got} homes, the test is about {n} at least"); failed += 1
                    if at_most and got > n: print(f"HOMES FAIL {f}: {routine} has {got} homes, {n} at most (they would cost more than they gain)"); failed += 1
    print(f"homes: {len(a.files)} programs ({refused} refused as their tests say), {routines} routines with {homed} homes, {failed} failures")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
