#!/usr/bin/env python3
"""cold-check.py --compiler CMD

(X121) A routine that fails on its only path (no branch, and the hole of a failure of the transput) is not copied into
its callers by the optimiser (`body_ok` in src/ir/opt.a68): it is a cold path, and copied, its values join the frame of
the routine that holds it, which clears them at every call.  The prelude's message for a write that the system
refused (`pa68_unwritten`), copied into the routines that write a character, made them 3 % slower.  No output shows
the decision; the native text does.  A program that writes and reads is compiled with CMD (the optimiser on), and:

  pa68_unwritten and pa68_undefined have bodies of their own, and pa68_unwritten holds the hole `transput error`;
  pa68_put_char, pa68_put_run and new_line call pa68_unwritten and hold neither the hole `strerror` nor the hole
  `transput error` (the message and the failure are not in place there);
  pa68_get_good_line calls pa68_undefined and holds no hole `transput error`.

Not shown here, and kept with its reason: a routine with a branch that fails on one path only (pa68_rec, which fails
where a handle is not open) stays a candidate for a copy; no caller copies it today."""
import argparse, os, re, sys, tempfile
from limited import run_limited

PROGRAM = 'BEGIN print (("x", 1, new_line)); INT n; read (n); print ((n, new_line)) END\n'

def routines(text):
    """for every routine of the native text (its identifier without underscores): its lines, whether it has a body"""
    out = {}; cur = None
    for line in text.splitlines():
        m = re.match(r'^pa_r\d+_([a-z0-9_]+):', line)
        if m: cur = m.group(1); out[cur] = []; continue
        if cur is not None: out[cur].append(line)
    return out

def body(lines):
    for line in lines:
        s = line.strip()
        if s.startswith("#") or s.startswith(".") or not s: continue
        return not s.startswith("jmp .Lleft_out") and not s.startswith("movq $")   # a routine left out: its place, then the jump
    return False

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--compiler", required=True); a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory(prefix="cold-") as d:
        src = os.path.join(d, "writes.a68"); out = os.path.join(d, "writes.s")
        with open(src, "w") as f: f.write(PROGRAM)
        p = run_limited(a.compiler.split() + ["-o", out, src], 600)
        if p.returncode != 0 or not os.path.exists(out):
            print("COLD FAIL the compiler failed (status %s): %s" % (p.returncode, p.stderr[-300:])); sys.exit(1)
        rs = routines(open(out).read())
    def holds_hole(name, hole): return any(re.search(r'# %\d+ hole [0-9 ]*' + hole + r' at ', l) for l in rs.get(name, []))
    def calls(name, callee): return any(re.match(r'\s+call pa_r\d+_' + callee + r'\s*$', l) for l in rs.get(name, []))
    for name in ("pa68unwritten", "pa68undefined"):
        if name not in rs or not body(rs[name]): bad.append("%s has no body of its own in the text (copied into its callers, or left out)" % name)
    if not holds_hole("pa68unwritten", "transput error"): bad.append("pa68unwritten does not hold the hole transput error")
    for name in ("pa68putchar", "pa68putrun", "newline"):
        if name not in rs: bad.append("%s is not in the text" % name); continue
        if not calls(name, "pa68unwritten"): bad.append("%s does not call pa68unwritten" % name)
        for hole in ("strerror", "transput error"):
            if holds_hole(name, hole): bad.append("%s holds the hole %s: the routine that fails was copied into it" % (name, hole))
    if "pa68getgoodline" not in rs: bad.append("pa68getgoodline is not in the text")
    else:
        if not calls("pa68getgoodline", "pa68undefined"): bad.append("pa68getgoodline does not call pa68undefined")
        if holds_hole("pa68getgoodline", "transput error"): bad.append("pa68getgoodline holds the hole transput error: pa68undefined was copied into it")
    for b in bad: print("COLD FAIL " + b)
    print("cold: a routine that fails on its only path is %s" % ("copied somewhere: FAILED" if bad else "called where the optimiser copies the routines around it, never copied"))
    sys.exit(1 if bad else 0)

main()
