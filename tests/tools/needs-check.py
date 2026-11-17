#!/usr/bin/env python3
"""Which routines a program's text has a body for (X78).

The emitters write a body only for the routines a program needs (needed_routines in src/ir/ir.a68): those a needed
routine spawns, uses as a value, or loads from the slot their declaration stored them into.  A routine left out
wrongly fails loudly when it is called; one kept without need shows in nothing but the size of the text and the
time of every compilation.  So the decision is read from the texts:
- FILE is compiled natively (--compiler): every routine named with --with has a body, every one named with
  --without has none (its name stands before the two instructions that report the failure);
- a program of one line (`print`) is compiled natively and through C (--cc): each text has at most --max
  bodies of routines (they were 1809 and 205 for the standard prelude's 1800 routines) and at least --min.
Usage: needs-check.py --compiler "PA68C --native [options]" --cc "PA68C [options]" [--with a,b] [--without c,d] [--max N] [--min N] FILE
(the names as the native text spells them: without underscores)"""
import argparse, os, re, sys, tempfile
from limited import run_limited

def native_routines(text):
    """the routines of a native text: name -> True when it has a body"""
    lines = text.split("\n"); found = {}
    for k, l in enumerate(lines):
        m = re.match(r"^pa_r(\d+)(?:_(\S+))?:$", l)
        if m: found[m.group(2) or "r" + m.group(1)] = not (k + 2 < len(lines) and "jmp .Lleft_out" in lines[k + 2])
    return found

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--cc", required=True)
    ap.add_argument("--with", dest="with_", default=""); ap.add_argument("--without", default="")
    ap.add_argument("--max", type=int, default=120); ap.add_argument("--min", type=int, default=10)
    ap.add_argument("file")
    a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory(prefix="pa68needs.") as d:
        env = dict(os.environ, TMPDIR=d)
        def compiled(cmd, src, out):
            p = run_limited(cmd.split() + [src, "-o", out], 600, env=env)
            if p.returncode != 0 or not os.path.exists(out):
                print(f"needs: the compiler failed on {src} (status {p.returncode})\n{p.stderr[:600]}"); sys.exit(1)
            return open(out, errors="replace").read()
        rs = native_routines(compiled(a.compiler, a.file, os.path.join(d, "prog.s")))
        for name in filter(None, a.with_.split(",")):
            if name not in rs: bad.append(f"{name}: no such routine in the native text of {a.file}")
            elif not rs[name]: bad.append(f"{name} is needed and has no body")
        for name in filter(None, a.without.split(",")):
            if name not in rs: bad.append(f"{name}: no such routine in the native text of {a.file}")
            elif rs[name]: bad.append(f"{name} is not needed and has a body")
        line = os.path.join(d, "line.a68"); open(line, "w").write('BEGIN\n  print (("one line", new_line))\nEND\n')
        native = sum(native_routines(compiled(a.compiler, line, os.path.join(d, "line.s"))).values())
        through_c = len(re.findall(r"^static [^\n]*\(pa_frame \*link[^\n]*\) \{$", compiled(a.cc, line, os.path.join(d, "line.c")), re.M))
        for what, n in (("the native text", native), ("the C text", through_c)):
            if not a.min <= n <= a.max: bad.append(f"{what} of a program of one line has {n} bodies of routines ({a.min} to {a.max})")
    for b in bad: print("NEEDS FAIL " + b)
    print(f"needs: {a.file}: {sum(rs.values())} of {len(rs)} routines with a body; a program of one line: {native} natively, {through_c} through C; {len(bad)} failures")
    sys.exit(1 if bad else 0)

main()
