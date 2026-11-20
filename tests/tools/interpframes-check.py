#!/usr/bin/env python3
"""The frames of what the reference interpreter enters for every instruction and for every hole (X101).

The interpreter that PA/68 builds is a PA/68 program, and a routine of it pays for its frame at every entry: the
prologue clears it.  The routine `hole` of src/engine/interp.a68 was one case clause over all holes with one frame
for the places of all its alternatives (142 KB, cleared for every operator of the interpreted program).  Its
alternatives are routines of their own now (`hole_op`), and this check reads from the native text of the
interpreter (pa68c --native writes `# routine N: routine NAME at FILE:LINE:COLUMN` before a routine and
`subq $BYTES, %rsp` in its prologue) that it stays so:

  step, op_hole    entered for every instruction, for every hole:   at most 2048 bytes
  hole             entered for every hole (what is common to them): at most 10240 bytes
  a hole handler   every routine that the source gives to hole_op:  at most 16384 bytes

A routine named here that has no body in the text, or a handler of the source that the text lacks, fails the
check too: then the names have moved and the check reads nothing.  Run where a stage 1 is built (check-fp-stage1).

Usage: interpframes-check.py --text STAGE1/pa68run.s [--source src/engine/interp.a68] [--table]"""
import argparse, re, sys

EVERY = 2048; COMMON = 10240; HANDLER = 16384

def frames(path, source):
    """{name: frame} of the routines of `source` that have a body in the native text"""
    label = re.compile(r"^pa_r(\d+)_(\w*):$"); com = re.compile(r"^# routine (\d+): routine (\w+) at (\S+?):\d+:\d+")
    place = {}; out = {}; cur = None
    with open(path, errors="replace") as f:
        for line in f:
            m = com.match(line)
            if m: place[int(m.group(1))] = m.group(3); continue
            m = label.match(line)
            if m: cur = [int(m.group(1)), m.group(2), False]; continue
            if cur is None: continue
            s = line.strip()
            if s == ".cfi_startproc": cur[2] = True; continue   # (a routine the program does not need is a label and a jump)
            if s == ".cfi_endproc": cur = None; continue
            m = re.match(r"subq \$(\d+), %rsp", s)
            if m and cur[2]:
                if place.get(cur[0]) == source: out.setdefault(cur[1], int(m.group(1)))
                cur = None
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--text", required=True); ap.add_argument("--source", default="src/engine/interp.a68")
    ap.add_argument("--table", action="store_true", help="every handler's frame, the largest first")
    a = ap.parse_args()
    src = open(a.source).read()
    handlers = [h.replace("_", "") for h in re.findall(r"^ *hole_op\[\d+\] := (hole_\w+);$", src, re.M)]
    got = frames(a.text, a.source); bad = 0
    def fail(text):
        nonlocal bad
        print("INTERPFRAMES FAIL " + text); bad += 1
    if not handlers: fail(f"{a.source} gives no routine to hole_op: the hole handlers were looked for as lines `hole_op[N] := hole_NAME;`")
    for name, bound, what in (("step", EVERY, "entered for every instruction"), ("ophole", EVERY, "entered for every hole"), ("hole", COMMON, "entered for every hole")):
        if name not in got: fail(f"the routine {name} of {a.source} ({what}) has no body in {a.text}")
        elif got[name] > bound: fail(f"the routine {name} ({what}) has a frame of {got[name]} bytes; at most {bound} are expected")
    absent = [h for h in handlers if h not in got]
    if absent: fail(f"{len(absent)} of {len(handlers)} hole handlers have no body in {a.text}: {', '.join(absent[:6])}")
    for h in handlers:
        if got.get(h, 0) > HANDLER: fail(f"the hole handler {h} has a frame of {got[h]} bytes; at most {HANDLER} are expected")
    sizes = sorted((got[h] for h in handlers if h in got), reverse=True)
    if a.table:
        for h in sorted((h for h in handlers if h in got), key=lambda h: -got[h]): print(f"{got[h]:8d}  {h}")
    print("interpframes: step %s, op_hole %s, hole %s bytes; %d hole handlers, the largest %s, the median %s bytes: %s"
          % (got.get("step", "?"), got.get("ophole", "?"), got.get("hole", "?"), len(sizes), sizes[0] if sizes else "?", sizes[len(sizes) // 2] if sizes else "?",
             "ok" if not bad else f"{bad} failures"))
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
