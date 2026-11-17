#!/usr/bin/env python3
"""Which routines a program's text has a body for (X78).

The emitters write a body only for the routines a program needs (needed_routines in src/ir/ir.a68): those a needed
routine spawns, uses as a value, or loads from the slot their declaration stored them into.  A routine left out
wrongly fails loudly when it is called; one kept without need shows in nothing but the size of the text and the
time of every compilation.  So the decision is read from the texts:
- FILE is compiled natively (--compiler): every routine named with --with has a body, every one named with
  --without has none (its name stands before the two instructions that report the failure);
- a program of one line (`print`) is compiled natively and through C (--cc): each text has at most --max
  bodies of routines (they were 1809 and 205 for the standard prelude's 1800 routines) and at least --min;
- with --ratio R, the most storage the compiler holds while it writes the native text of that program is at
  most R times what it holds for the C text (X79: the names of the modes put together a character at a time
  and the symbols copied for every mode made it 2.4 times; it is 1.4).
Usage: needs-check.py --compiler "PA68C --native [options]" --cc "PA68C [options]" [--with a,b] [--without c,d] [--max N] [--min N] [--ratio R] FILE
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
    ap.add_argument("--ratio", type=float, default=0.0)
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
        held = {}
        if a.ratio:   # the largest resident set of each compilation, asked of the system by the helper of the cost checks
            for what, cmd in (("native", a.compiler), ("c", a.cc)):
                peak = os.path.join(d, what + ".peak")
                p = run_limited([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "cost.py"), "--measure", peak] + cmd.split() + [line, "-o", os.path.join(d, "again." + what)], 600, env=env)
                held[what] = int(open(peak).read()) // 1024 if os.path.exists(peak) else 0
            if not held["native"] or not held["c"]: bad.append("the storage of the compilations is not measured")
            elif held["native"] > a.ratio * held["c"]:
                bad.append(f"the compiler holds {held['native']} MB for the native text of a program of one line and {held['c']} MB for the C text (at most {a.ratio} times as much)")
    for b in bad: print("NEEDS FAIL " + b)
    storage = f", {held['native']} MB and {held['c']} MB held by the compiler" if held else ""
    print(f"needs: {a.file}: {sum(rs.values())} of {len(rs)} routines with a body; a program of one line: {native} natively, {through_c} through C{storage}; {len(bad)} failures")
    sys.exit(1 if bad else 0)

main()
