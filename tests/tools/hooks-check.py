#!/usr/bin/env python3
"""hooks-check.py --native CMD --c CMD

(X123, D74) The compiled engines keep a registry of the frames that event routines were set over; a frame leaves it where
its routine returns, if the routine is the home of a routine text (the parent of a routine a closure of non-primal scope
makes: pa_x_frame_ends), and where a jump arrives above it (pa_x_frames_left at a label a jump comes to).  Whether the
programs show a missing hook depends on how the calls behind a returned routine lie on the stack, so the texts are read:
a program with a home (`home`: a routine text over its own variable), a routine that is no home (`plain`), and a label a
jump comes to (`out`, left by `leaves`), compiled natively and through C (both with the program's prelude):

  natively: `home` calls pa_x_frame_ends, `plain` does not, the text calls pa_x_frames_left (at the jump's arrival);
  through C: the function of `home` calls pa_x_frame_ends, that of `plain` does not, pa_x_frames_left stands at the label.
"""
import argparse, os, re, sys, tempfile
from limited import run_limited

PROGRAM = """BEGIN
  PROC home = (INT k) INT: BEGIN INT x := k; PROC (INT) BOOL below = (INT g) BOOL: g < x; (below (1) | x | 0) END;
  PROC plain = (INT k) INT: k + 1;
  PROC leaves = (INT k) VOID: IF k > 0 THEN GOTO out FI;
  print ((home (3), plain (4), new_line));
  leaves (1);
  out: print (("out", new_line))
END
"""

def routines(text, pattern):
    out = {}; cur = None
    for line in text.splitlines():
        m = re.match(pattern, line)
        if m: cur = m.group(1); out.setdefault(cur, []); continue
        if cur is not None: out[cur].append(line)
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--native", required=True); ap.add_argument("--c", required=True); a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory(prefix="hooks-") as d:
        src = os.path.join(d, "hooks.a68")
        with open(src, "w") as f: f.write(PROGRAM)
        texts = {}
        for kind, cmd, out in (("native", a.native, "hooks.s"), ("c", a.c, "hooks.c")):
            dst = os.path.join(d, out)
            p = run_limited(cmd.split() + ["-o", dst, src], 600)
            if p.returncode != 0 or not os.path.exists(dst):
                print("HOOKS FAIL the compiler failed (%s, status %s): %s" % (kind, p.returncode, p.stderr[-300:])); sys.exit(1)
            texts[kind] = open(dst).read()
    nat = routines(texts["native"], r'^pa_r\d+_([a-z0-9_]+):')
    for name, want in (("home", True), ("plain", False)):
        if name not in nat: bad.append("natively, %s is not in the text" % name); continue
        has = any(re.match(r'\s+call pa_x_frame_ends\b', l) for l in nat[name])
        if has != want: bad.append("natively, %s %s pa_x_frame_ends" % (name, "does not call" if want else "calls"))
    if not re.search(r'\n\s+call pa_x_frames_left\b', texts["native"]): bad.append("natively, no label a jump comes to calls pa_x_frames_left")
    # through C a routine is rN; the comment above it names its text's place: home stands on line 2 (the outer text, of
    # the smaller column), plain on line 3
    cfun = routines(texts["c"], r'^static [^(]* (r\d+)\(')
    places = {}
    for m in re.finditer(r'/\* routine (\d+): routine at [^*]*hooks\.a68:(\d+):(\d+) \*/', texts["c"]):
        places.setdefault(int(m.group(2)), []).append((int(m.group(3)), "r" + m.group(1)))
    def body(name):
        line = {"home": 2, "plain": 3}[name]
        if line not in places: return None
        r = min(places[line])[1]
        return "\n".join(cfun.get(r, [])) if r in cfun else None
    for name, want in (("home", True), ("plain", False)):
        b = body(name)
        if b is None: bad.append("through C, %s is not in the text" % name); continue
        if ("pa_x_frame_ends(fp)" in b) != want: bad.append("through C, %s %s pa_x_frame_ends" % (name, "does not call" if want else "calls"))
    if "pa_x_frames_left(" not in texts["c"]: bad.append("through C, no label a jump comes to calls pa_x_frames_left")
    for b in bad: print("HOOKS FAIL " + b)
    print("hooks: %s" % ("FAILED" if bad else "the home of a routine text tells its frame's end, a jump's arrival the frames it left, natively and through C"))
    sys.exit(1 if bad else 0)

main()
