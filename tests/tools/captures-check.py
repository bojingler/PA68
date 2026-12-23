#!/usr/bin/env python3
"""Which pure routine texts of a program have a frozen environment, read from the IR dump: a routine made from a
declared text is frozen when a `capture` instruction makes its value, and a closure over frames when `closure`
instructions do (doc/ir/captures.md, "The frozen environment of a pure routine text"; not "its parent is a capture
routine": a text that is only called inside a frozen text is a child of that text's capture routine and no value). The rule that decides it decides what a future may hold, and a program's
values do not show a mistake in it: a future left behind is unobservable, and a routine over a frame that has ended
reads what happens to lie there. So the decision itself is asserted, as tests/tools/frames-check.py does for bare frames.
Usage: captures-check.py --tool PA68IR [--flags "..."] --frozen NAME,... --plain NAME,... FILE"""
import argparse, re, sys
from limited import run_limited

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True); ap.add_argument("--flags", default="")
    ap.add_argument("--frozen", default=""); ap.add_argument("--plain", default="")
    ap.add_argument("--timeout", type=int, default=300); ap.add_argument("file")
    a = ap.parse_args()
    p = run_limited([a.tool] + a.flags.split() + [a.file], a.timeout)
    if p.returncode != 0:
        print(f"captures: the tool failed on {a.file} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
    named, captured, closed = {}, set(), set()
    for line in p.stdout.split("\n"):
        m = re.match(r"routine (\d+) routine (\S+) at ", line)
        if m: named.setdefault(m.group(2), []).append(int(m.group(1)))
        m = re.match(r"\s+\d+: (capture|closure) .*? routine (\d+)\b", line)
        if m: (captured if m.group(1) == "capture" else closed).add(int(m.group(2)))
    bad = 0
    def state(name):
        rs = named.get(name.replace("_", ""), [])   # (the dump spells a tag without its underscores)
        if len(rs) != 1: return f"{len(rs)} routines of that name"
        r = rs[0]   # (a member of a frozen group is also a closure where a sibling applies it: the capture decides)
        return "frozen" if r in captured else "plain" if r in closed else "never made"
    for want, names in (("frozen", a.frozen), ("plain", a.plain)):
        for name in [n for n in names.split(",") if n]:
            got = state(name)
            if got != want:
                bad += 1; print(f"CAPTURES FAIL {a.file}: {name} is {got}, expected {want}")
    nf, npl = len([n for n in a.frozen.split(",") if n]), len([n for n in a.plain.split(",") if n])
    print(f"captures: {a.file}: {nf} texts expected frozen, {npl} expected plain, {bad} failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
