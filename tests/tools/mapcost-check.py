#!/usr/bin/env python3
"""What a map costs against its scalar loop: bounds on the ratio of the instructions they execute.

A map (a FOR loop whose turns are independent, OPT.map_classes) is written by the native emitter with a packed fast
path in front of the scalar loop (AMDMAPS): SSE2, AVX2 or AVX-512 by the level.  No output shows that the path is
taken or what it gains: this check counts the instructions of the map `y[i] := a * x[i] + b` over two local rows of
REAL and those of its scalar twin, the same loop with a WHILE TRUE part (which makes it no map: the body branches),
at a long length and at the shortest (tests/tools/steps.py: the counts are the same in every run, whatever runs
beside it).  Bounded is what the scalar loop executes over what the map does:
- at 1024 elements at least LONG_RATIO: a turn of the packed loop does what 2, 4 or 8 turns of the scalar one do
  (measured 10.2 at SSE2, 24.3 at AVX2, 49.9 at AVX-512; without the packed path 1.0);
- at one element at least SHORT_RATIO: a map with fewer turns than lanes takes the narrow form, one turn a step in
  registers, and must not do more than the scalar loop (measured 1.29).
The text of the program must announce the packed form at the map and not at its twin: otherwise the comparison says
nothing.  Usage: mapcost-check.py --nc "PA68NC ..." --pa68c "PA68C --native ..." [--show]"""
import argparse, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
import steps

LONG_RATIO = 4.0
SHORT_RATIO = 1.1
TURNS = 4096

HEAD = steps.LINK + "BEGIN\n" + steps.PROLOGUE + """  INT n = {n}, reps = {reps};
  [1 : n] REAL x, y;
  FOR i TO n DO x[i] := 0.5; y[i] := 0.0 OD;
  REAL a = 1.5, b = 0.25;
"""
LOOPS = {"map": "  PROC packed = VOID: TO reps DO FOR i TO n DO y[i] := a * x[i] + b OD OD;\n",
         "scalar": "  PROC scalar = VOID: TO reps DO FOR i TO n WHILE TRUE DO y[i] := a * x[i] + b OD OD;\n"}
TAIL = """  TO 2 DO count ("nothing", VOID: SKIP); count ("map", packed); count ("scalar", scalar) OD;
  print (("yields ", fixed (y[n], 0, 2), new_line))
END
"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--pa68c", required=True); ap.add_argument("--show", action="store_true")
    a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="mapcost-") as d:
        s = steps.Steps(d); line_of = {k: HEAD.count("\n") + 1 + i for i, k in enumerate(LOOPS)}
        for n in (1024, 1):
            exe = s.compiled(a.nc, "map%d" % n, HEAD.format(n=n, reps=TURNS // n) + "".join(LOOPS.values()) + TAIL)
            text = exe + ".s"; p = run_limited(a.pa68c.split() + ["-L", d, "-o", text, exe + ".a68"], 600)
            # the program's own maps: the prelude has maps of its own, so a map must stand at the program's loop
            with open(text) as f: lines = f.read().split("\n")
            own = {k: any(l.startswith("# X171 a map, packed") and any("map%d.a68:%d:" % (n, line_of[k]) in x for x in lines[max(0, i - 6) : i]) for i, l in enumerate(lines)) for k in LOOPS}
            if own != {"map": True, "scalar": False}:
                print("MAPCOST FAIL: at %d elements the map is %spacked and its twin is %spacked: the comparison says nothing" % (n, "" if own["map"] else "not ", "" if own["scalar"] else "not ")); bad += 1
            got = s.cases([exe])
            if "yields 1.00" not in s.output: print("MAPCOST FAIL: at %d elements the loops yield %r" % (n, s.output[-60:])); bad += 1
            m, t = got["map"][0], got["scalar"][0]; ratio = t / max(m, 1); bound = LONG_RATIO if n > 1 else SHORT_RATIO
            line = "mapcost: %d elements: the scalar loop %.2f instructions a turn, the map %.2f, the ratio %.2f (at least %s)" % (n, t / TURNS, m / TURNS, ratio, bound)
            if ratio < bound: print("MAPCOST FAIL: " + line); bad += 1
            else: print(line)
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    try: main()
    except steps.NotHad as e: steps.not_had("mapcost", str(e))
    except steps.Failed as e: print("MAPCOST FAIL: %s" % e); sys.exit(1)
