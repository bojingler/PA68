#!/usr/bin/env python3
"""hand-check.py --build STAGE0: a loop and the routines that it is handed in objects compiled apart (V8g; doc/vec/bodies.md).

A module has two loops that call what they are handed and a routine of its own; a program hands them the module's routine and three
of its own.  Each is compiled for linking, with --vec and without it, and every pair is linked and run on the simulated device by
its OpenCL C text: the output is the reference engine's, and the report says which loops the device did and why the others stayed
(a routine of an object without --vec has no text; a loop of an object without --vec is not offered at all).  A second program
hands the same loops routines of the same names and places in its text: two programs' routines are told apart by their code.

And the checks: a loop compiled with the check for overflow and a routine without it, and the other way round.  What is checked goes with the
text, on a device as on the host: the same executable with a device and without one ends the same way, with the same words.  A second
loop is handed two routines at once, of two objects whose checks are opposite: each keeps its own functions in the one text."""
import argparse, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited

MODULE = """COMMENT the loops, compiled apart COMMENT
MODULE LOOPS =
DEF
  PUB INT size = 1200;
  VEC [1 : size] INT held; FOR i TO size DO held[i] := i * 11 MOD 97 OD;
  PUB PURE PROC own = (INT x) INT: x * 3 + size;
  PUB PROC through = (PURE PROC (INT) INT f) INT:
    BEGIN [] INT r = DPAR FOR i TO size DO f (held[i]) OD; INT s := 0; FOR i TO size DO s := (s * 31 + r[i]) MOD 1000003 OD; s END;
  PUB PROC twice = (PURE PROC (INT) INT f, PURE PROC (INT) INT g) INT:
    BEGIN [] INT r = DPAR FOR i TO size DO f (g (i)) OD; INT s := 0; FOR i TO size DO s := (s * 31 + r[i]) MOD 1000003 OD; s END;
  SKIP
FED
"""
PROGRAM = """COMMENT the routines, compiled apart COMMENT
ACCESS LOOPS
BEGIN
  INT k = %d;
  PURE PROC first = (INT x) INT: x * k;
  PURE PROC second = (INT x) INT: (x > 50 | x - k | x + k);
  print ((whole (through (own), 0), " ", whole (through (first), 0), " ", whole (through (second), 0), " "));
  print ((whole (twice (own, first), 0), " ", whole (twice (second, second), 0), newline))
END
"""
# (both overflow: the routine in its product, in one iteration of twelve hundred, the loop in its sum behind the call, in another)
CHECKED = """COMMENT the loop, compiled apart with checks of its own COMMENT
MODULE ADDING =
DEF
  PUB PROC adding = (PURE PROC (INT) INT f, INT beyond) INT:
    BEGIN [] INT r = DPAR FOR i TO 1200 DO f (i) + (i = beyond | max_int | i) OD; INT s := 0; FOR i TO 1200 DO s := (s * 31 + r[i] MOD 1000003) MOD 1000003 OD; s END;
  PUB PROC both = (PURE PROC (INT) INT f, PURE PROC (INT) INT g) INT:
    BEGIN [] INT r = DPAR FOR i TO 1200 DO f (i) MOD 1000 + g (i) MOD 1000 OD; INT s := 0; FOR i TO 1200 DO s := (s * 31 + r[i]) MOD 1000003 OD; s END;
  SKIP
FED
"""
SIDE = """COMMENT a routine of a third object, whose checks are not the program's COMMENT
MODULE SIDE =
DEF
  PUB PURE PROC side = (INT x) INT: x * 5 + x * x;
  PUB PURE PROC side_beyond = (INT x) INT: x * (x = 500 | max_int | 5) + x * x;
  SKIP
FED
"""
CHECKING = """COMMENT the routine, compiled apart with checks of its own COMMENT
ACCESS ADDING, SIDE
BEGIN
  PURE PROC here = (INT x) INT: x * 7 + x * x;
  print ((whole (adding ((INT x) INT: x * 2, 0), 0), newline));
  print ((whole (both (here, side), 0), " ", whole (both (side, here), 0), newline));
  print ((whole (adding ((INT x) INT: x * (x = 700 | max_int | 3), %s), 0), newline));
  print ((whole (both (here, side_beyond), 0), newline))
END
"""
WITHOUT = "a routine that was compiled without --vec, or that is not pure, is called"
# (module with --vec, program with it): the loops done on the device, and those kept for a routine without an entry
WANT = {(1, 1): (5, 0), (1, 0): (1, 4), (0, 1): (None, 0), (0, 0): (None, 0)}

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--build", required=True); a = ap.parse_args()
    s0 = os.path.abspath(a.build); tree = os.getcwd(); d = tempfile.mkdtemp(prefix="hand.", dir=os.environ.get("TMPDIR")); fails = []
    def run(cmd, **env):
        e = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}; e.update(env)
        return limited.run_limited(cmd, 300, cwd=d, env=e)
    try:
        open(os.path.join(d, "loops.a68"), "w").write(MODULE)
        for n, k in (("one", 7), ("two", 9)):
            open(os.path.join(d, n + ".a68"), "w").write(PROGRAM % k)
            p = run([s0 + "/pa68run", "-I", ".", n + ".a68"])
            if p.returncode: print("hand: the reference engine: status %s: %s" % (p.returncode, p.stderr[-300:])); return 1
            expect = p.stdout
            for (mv, pv), (done, kept) in WANT.items():
                where = "%s, the module %s --vec, the program %s" % (n, "with" if mv else "without", "with it" if pv else "without")
                vec = lambda v: ["--vec=sim:/dev/null"] if v else []
                for cmd in ([s0 + "/pa68nc", "-c"] + vec(mv) + ["loops.a68", "-o", "loops.o"], [s0 + "/pa68nc", "-c", "-I", "."] + vec(pv) + [n + ".a68", "-o", n + ".o"], [s0 + "/pa68nc", n + ".o", "loops.o", "-o", "p"]):
                    p = run(cmd)
                    if p.returncode: fails.append("%s: %s: status %s: %s" % (where, os.path.basename(cmd[0]), p.returncode, (p.stderr or p.stdout)[-300:])); break
                else:
                    p = run([os.path.join(d, "p")], PA68_WORKERS="4", PA68_MEASURE_NS="1", PA68_CHUNK_NS="1", PA68_VEC="sim:" + tree + "/tests/vec/records/body_oclc.rec", PA68_VEC_CACHE="off",
                            PA68_VEC_MEMORY="64M", PA68_VEC_VERBOSE="1", PA68_VEC_TUNE="attach=wait,offload=always,min_shared=0", PA68_DEVICES=s0 + "/pa68devices")
                    if p.returncode or p.stdout != expect: fails.append("%s: status %s, %r and not %r: %s" % (where, p.returncode, p.stdout, expect, p.stderr[-200:])); continue
                    got = re.search(r"^pa68 vec: bodies \d+: (.*)$", p.stderr, re.M); count = re.search(r"; loops the host kept for what they were handed (\d+)$", p.stderr, re.M); why = p.stderr.count(WITHOUT)
                    if (got.group(1) if got else None) != ("%d done on a device;" % done if done else None): fails.append("%s: the loops: %r" % (where, got and got.group(0)))
                    if (int(count.group(1)) if count else 0) != kept or bool(why) != bool(kept): fails.append("%s: %s loops kept, %d wanted, the reason told %d times" % (where, count and count.group(1), kept, why))
        open(os.path.join(d, "adding.a68"), "w").write(CHECKED); open(os.path.join(d, "side.a68"), "w").write(SIDE); on, off = ["--check=bounds,overflow,real"], ["--check=bounds,real"]; ends = set()
        for beyond in ("0", "900", "300"):
            open(os.path.join(d, "c.a68"), "w").write(CHECKING % beyond)
            for mc, pc in ((off, on), (on, off), (off, off), (on, on)):
                where = "the loop %s the check for overflow, the routine %s, beyond at %s" % ("without" if mc is off else "with", "without" if pc is off else "with", beyond)
                for cmd in ([s0 + "/pa68nc", "-c", "--vec=sim:/dev/null"] + mc + ["adding.a68", "-o", "adding.o"], [s0 + "/pa68nc", "-c", "--vec=sim:/dev/null"] + (on if pc is off else off) + ["side.a68", "-o", "side.o"], [s0 + "/pa68nc", "-c", "-I", ".", "--vec=sim:/dev/null"] + pc + ["c.a68", "-o", "c.o"], [s0 + "/pa68nc", "c.o", "adding.o", "side.o", "-o", "c"]):
                    p = run(cmd)
                    if p.returncode: fails.append("%s: %s: status %s: %s" % (where, os.path.basename(cmd[0]), p.returncode, (p.stderr or p.stdout)[-300:])); break
                else:
                    host = run([os.path.join(d, "c")], PA68_WORKERS="4", PA68_VEC="none")
                    p = run([os.path.join(d, "c")], PA68_WORKERS="4", PA68_MEASURE_NS="1", PA68_CHUNK_NS="1", PA68_VEC="sim:" + tree + "/tests/vec/records/body_oclc.rec", PA68_VEC_CACHE="off",
                            PA68_VEC_MEMORY="64M", PA68_VEC_VERBOSE="1", PA68_VEC_TUNE="attach=wait,offload=always,min_shared=0", PA68_DEVICES=s0 + "/pa68devices")
                    words = lambda e: [l for l in e.split("\n") if "error F-" in l]; ends.add((host.returncode, tuple(words(host.stderr))))
                    if (p.returncode, p.stdout, words(p.stderr)) != (host.returncode, host.stdout, words(host.stderr)): fails.append("%s: status %s, %r, %r; without a device status %s, %r, %r" % (where, p.returncode, p.stdout, words(p.stderr), host.returncode, host.stdout, words(host.stderr)))
                    if not re.search(r"^pa68 vec: bodies [45]: [345] done on a device;(?: 1 done but for marked iterations;)?$", p.stderr, re.M): fails.append("%s: the loops: %r" % (where, re.findall(r"^pa68 vec: bodies.*$", p.stderr, re.M)))
        if len(ends) < 3: fails.append("the checks: %d ways to end, and three at least are meant: %s" % (len(ends), sorted(ends)))
    finally: shutil.rmtree(d, ignore_errors=True)
    for f in fails: print("hand: " + f)
    if not fails: print("hand: loops and routines of objects compiled apart, with --vec and without it on either side: the output the reference engine's, the loops done and kept as they should be")
    return 1 if fails else 0

if __name__ == "__main__": sys.exit(main())
