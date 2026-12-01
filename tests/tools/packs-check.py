#!/usr/bin/env python3
"""Which loops of a program the native emitter writes packed (X171): a map (a FOR loop whose turns are independent,
OPT.map_classes) gets a fast path in front of its head label, which the native text announces with
"# X171 a map, packed: FORM, N lanes" or "# X171 a map, not packed: WHY" behind the head label's own comment.  The
source marks every loop it means: `{ map }` on the line of a loop that must be packed, `{ no map }` on the line of one
that must not be (neither packed nor declined: the analysis must not mark it), `{ declined }` on one the analysis marks
and the writer declines.  A test of the decision itself, which the values a program prints cannot show: a loop wrongly
taken for a map gives the scalar values in most programs, and a map wrongly refused is only slower (frames-check.py is
the pattern).  --form FORM: every packed loop of the file must have that form (SSE2, AVX2, AVX-512).  --list: print every
map of the text, any file, with its position and what was written (the compiler's own maps, contract 2).
Every packed form is also read for what no value shows: each of its loops polls the collector first, and code of 256
or 512 bits clears the upper halves of the vector registers before the collector's call and at both ways out (X87).
Usage: packs-check.py --compiler "PA68C --native [options]" [--form FORM] [--list] FILE"""
import argparse, os, re, resource, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

def roomy_stack():
    """the compiler's stack grows with its input: as much as the limits of the recipe allow (tools/limits.sh), never without a limit"""
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

def block_faults(lines, i, form):
    """what the packed form that begins at line i breaks of the rules no value shows: every loop of it polls the collector
    first (a loop that never polls holds every other worker at its poll), and code of 256 or 512 bits clears the upper
    halves before the collector's call and at both ways out (X87: legacy SSE behind it would wait for them)"""
    j = i + 1
    while j < len(lines) and not re.match(r"^\.LM\d+_\d+_slow:$", lines[j]): j += 1
    block = lines[i:j + 2]; faults = []
    def instr(k):   # the instruction before line k of the block
        k -= 1
        while k >= 0 and (not block[k].startswith((" ", "\t")) or block[k].strip().startswith((".", "#"))): k -= 1
        return block[k].strip() if k >= 0 else ""
    for k, l in enumerate(block):
        if re.match(r"^\.LM\d+_\d+_(wide|one):$", l):
            if not any("pa_gc_pending" in block[q] for q in range(k + 1, min(k + 3, len(block)))): faults.append(f"the loop {l} does not poll first")
        if form != "SSE2":
            if l.strip() == "call pa_x_collect" and instr(k) != "vzeroupper": faults.append("the collector is called with the upper halves in use")
            if re.match(r"^\.LM\d+_\d+_(donev|slow):$", l) and (k + 1 >= len(block) or block[k + 1].strip() != "vzeroupper"): faults.append(f"{l} leaves without clearing the upper halves")
        elif "vzeroupper" in l: faults.append("SSE2 code clears upper halves it never used")
    # (the review of X171a) the wide forms from the lanes, and AVX-512 from four turns (its first chunk one of 256 bits)
    lanes = {"SSE2": 2, "AVX2": 4, "AVX-512": 4}.get(form, 0)
    if lanes and not any(re.match(r"\s+cmpq \$%d, %%rcx$" % lanes, block[q]) and re.match(r"\s+jl \.LM\d+_\d+_narrow$", block[q + 1])
                         for q in range(len(block) - 1)):
        faults.append(f"the wide forms are not taken from {lanes} turns")
    return faults

faults = []   # what the packed forms of a text break (block_faults), filled by maps_of
def maps_of(lines):
    """(file, line, column, packed form or None, reason or None) for every map head in a native text"""
    found = []
    for i, l in enumerate(lines):
        if not (l.startswith("# X171 a map, packed: ") or l.startswith("# X171 a map, not packed: ")): continue
        # the head label's comment stands a few lines above: "# %N label L B C at FILE:LINE:COL"
        pos = None
        for j in range(i - 1, max(i - 6, -1), -1):
            m = re.match(r"# %\d+ label \d+ -?\d+ -?\d+ at (\S+):(\d+):(\d+)$", lines[j])
            if m: pos = (m.group(1), int(m.group(2)), int(m.group(3))); break
        if pos is None: pos = ("?", 0, 0)
        if l.startswith("# X171 a map, packed: "):
            form = l[len("# X171 a map, packed: "):].split(",")[0].strip(); found.append(pos + (form, None))
            for f in block_faults(lines, i, form): faults.append(f"{pos[0]}:{pos[1]}: {f}")
        else: found.append(pos + (None, l[len("# X171 a map, not packed: "):].strip()))
    return found

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--form", default=""); ap.add_argument("--list", action="store_true")
    ap.add_argument("--timeout", type=int, default=900, help="seconds for the compiler")
    ap.add_argument("file")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "text.s")
        p = run_limited(a.compiler.split() + ["-o", out, a.file], a.timeout, preexec_fn=roomy_stack)
        if p.returncode != 0 or not os.path.exists(out):
            print(f"packs: the compiler failed on {a.file} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
        lines = open(out).read().split("\n")
    maps = maps_of(lines)
    if a.list:
        for f, ln, col, form, why in maps: print(f"{f}:{ln}:{col}: " + (f"packed, {form}" if form else f"not packed: {why}"))
        for f in faults: print("PACKS FAIL " + f)
        print(f"packs: {len(maps)} maps, {sum(1 for m in maps if m[3])} packed, {sum(1 for m in maps if not m[3])} declined, {len(faults)} faults")
        sys.exit(1 if faults else 0)
    src = open(a.file).read().split("\n")
    want = {}
    for k, l in enumerate(src, 1):
        for mark in ("{ map }", "{ no map }", "{ declined }"):
            if mark in l: want[k] = mark
    mine = {m[1]: m for m in maps if m[0] == a.file}
    bad = 0
    for f in faults: print("PACKS FAIL " + f); bad += 1
    for ln, mark in sorted(want.items()):
        got = mine.get(ln)
        if mark == "{ map }":
            if got is None or got[3] is None: print(f"PACKS FAIL {a.file}:{ln}: a map, not packed" + (f" ({got[4]})" if got else " (not marked)")); bad += 1
            elif a.form and got[3] != a.form: print(f"PACKS FAIL {a.file}:{ln}: packed as {got[3]}, expected {a.form}"); bad += 1
        elif mark == "{ no map }":
            if got is not None: print(f"PACKS FAIL {a.file}:{ln}: no map, but " + (f"packed as {got[3]}" if got[3] else "marked and declined")); bad += 1
        else:
            if got is None or got[3] is not None: print(f"PACKS FAIL {a.file}:{ln}: a declined map, but " + ("packed" if got else "not marked")); bad += 1
    for ln, got in sorted(mine.items()):
        if ln not in want: print(f"PACKS FAIL {a.file}:{ln}: a map the source does not mark (" + (f"packed, {got[3]}" if got[3] else "declined") + ")"); bad += 1
    print(f"packs: {a.file}: {sum(1 for v in want.values() if v == '{ map }')} maps, {sum(1 for v in want.values() if v == '{ no map }')} loops that are none, "
          f"{sum(1 for v in want.values() if v == '{ declined }')} declined, {bad} failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
