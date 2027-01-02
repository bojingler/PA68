#!/usr/bin/env python3
"""apart-check.py --build STAGE0 --fakes DIR [--jobs N] [--only TEXT]: a loop whose body has operations of two compilations, each with checks of its own, on devices.

A module compiled for itself keeps the checks of its compilation wherever its code runs, also where the optimiser puts a routine of it into the body of a program's loop.  A device's text has
one set of checks for the whole body: those of all its operations together (src/ir/devsubset.a68).  With too few, an operation that leaves the integers or the reals goes on with another
value, and nobody is told.

The module and the program are compiled apart, the one with every check and the other with none, and the other way round; both plain and both with --opt.  Each loop below has one iteration
whose operand leads out of the integers, the reals or the width of bits, in an operation of the module or in one of the program.  Asked of each, on the host and on every kind of device:
  - the host fails where the operation's own place is checked, and nowhere else;
  - a device's run ends as the host's: the same status, the same output, the same failure at the same place, with the optimiser too, which puts the module's routines into the body;
  - a device has taken the loop (done, or done but for marked iterations)."""
import argparse, concurrent.futures, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

N, LATE = 300, 211
MODULE = """MODULE APARTLY = DEF
  PUB PURE PROC times = (INT a) INT: a * a;
  PUB PURE PROC next = (INT a) INT: a + 1;
  PUB PURE PROC negative = (INT a) INT: - a;
  PUB PURE PROC low = (INT a) SHORT INT: SHORTEN a;
  PUB PURE PROC wide = (INT a) LONG INT: LENG a * LENG a * LENG a;
  PUB PURE PROC cube = (INT a) INT: a ** 3;
  PUB PURE PROC power = (INT a, INT k) LONG INT: LENG a ** k;
  PUB PURE PROC turned = (REAL a) REAL: a ** (- 1);
  PUB PURE PROC inverse = (REAL a) REAL: 1.0 / a;
  PUB PURE PROC tenfold = (REAL a) REAL: a * 10.0;
  PUB PURE PROC bit = (INT a) BOOL: a ELEM 16r8000000000000001;
  PUB PURE PROC small = (INT a) INT: a MOD 1000;
  PUB PURE PROC mapped = ([] INT x, PURE PROC (INT) INT f) [] INT: DPAR FOR i FROM LWB x TO UPB x DO f (x[i]) OD;
  SKIP
FED
"""
# a loop: its name, the operand of its one iteration, of the others, the result's mode, the body, and whose operation leaves the numbers there
LOOPS = [
    ("a product of the module's", "4 000 000 000", "i", "INT", "times (x[i])", "module"),
    ("a sum of the module's", "max int", "i", "INT", "next (x[i])", "module"),
    ("the least integer turned round by the module", "- max int - 1", "i", "INT", "negative (x[i])", "module"),
    ("an integer shortened by the module", "3 000 000 000", "i", "SHORT INT", "low (x[i])", "module"),
    ("a product of 128 bits of the module's", "max int", "i", "LONG INT", "wide (x[i])", "module"),
    ("a quotient of the module's", "0.0", "i", "REAL", "inverse (y[i])", "module"),
    ("a denoted power of the module's", "3 000 000", "i", "INT", "cube (x[i])", "module"),
    ("a power of 128 bits of the module's", "3 000 000", "i", "LONG INT", "power (x[i], i MOD 5 + 5)", "module"),
    ("0 to a negative power by the module", "0.0", "i", "REAL", "turned (y[i])", "module"),
    ("a power of the program's beside the module's", "3 000 000", "i", "INT", "small (x[i]) + x[i] ** 3", "program"),
    ("a real product of the module's", "max real", "i", "REAL", "tenfold (y[i])", "module"),
    ("a bit outside the width by the module", "70", "i MOD 64 + 1", "INT", "ABS bit (x[i])", "module"),
    ("a product of the program's beside the module's", "4 000 000 000", "i", "INT", "small (x[i]) + x[i] * x[i]", "program"),
    ("a real product of the program's beside the module's", "max real", "i", "REAL", "y[i] * 10.0 + small (i)", "program"),
    ("a product of the module's in a program's routine", "4 000 000 000", "i", "INT", "twice (x[i])", "module"),
    ("a product of the program's in a program's routine beside one of the module's", "4 000 000 000", "i", "INT", "mine (x[i])", "program"),
    ("the program's routine handed to the module's loop", "4 000 000 000", "i", "INT", "mapped (x, own)", "program"),
    ("the program's routine with an operation of the module's handed to the module's loop", "4 000 000 000", "i", "INT", "mapped (x, twice)", "module"),
]
def program():
    o = ["ACCESS APARTLY", "BEGIN", "  INT n = %d; INT sel; read (sel); VEC [1 : n] INT x; VEC [1 : n] REAL y;" % N,
         "  PURE PROC twice = (INT a) INT: times (a) - 1; PURE PROC mine = (INT a) INT: a * a - small (a); PURE PROC own = (INT a) INT: a * a - 7;", "  CASE sel IN"]
    for k, (_, far, near, mode, body, _) in enumerate(LOOPS):
        row = "y" if mode == "REAL" else "x"; shown = "r[%d]" % LATE if mode == "REAL" else "whole (r[%d], 0)" % LATE
        loop = body if body.startswith("mapped") else "DPAR FOR i TO n DO %s OD" % body
        o.append("    BEGIN FOR i TO n DO %s[i] := (i = %d | %s | %s) OD; [] %s r = %s; print ((%s, \" \", %s, newline)) END%s" % (row, LATE, far, near, mode, loop, shown, shown.replace("%d" % LATE, "7"), "," if k + 1 < len(LOOPS) else ""))
    return "\n".join(o + ["  ESAC", "END"]) + "\n"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--fakes", required=True); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default=""); a = ap.parse_args()
    s0, fakes, here = os.path.abspath(a.build), os.path.abspath(a.fakes), os.path.dirname(os.path.dirname(os.path.abspath(__file__))); bad = []
    clean = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}; clean.update(CUDA_VISIBLE_DEVICES="-1", LD_LIBRARY_PATH=fakes + "/cuda:" + fakes + "/opencl", PA68_VEC_CACHE="off", PA68_VEC_VERBOSE="1", PA68_VEC_MEMORY="64M",
                 PA68_MEASURE_NS="1", PA68_CHUNK_NS="1", PA68_VEC_TUNE="attach=wait,offload=always,min_shared=0", PA68_DEVICES=s0 + "/pa68devices")
    for lib in ("cuda/libcuda.so.1", "opencl/libOpenCL.so.1"):
        if not os.path.exists(fakes + "/" + lib): sys.exit("apart: %s/%s is missing: nothing is run" % (fakes, lib))
    DEVICES = {"the simulated device": "sim:" + here + "/vec/records/body_strict.rec", "the simulated device, copies": "sim:" + here + "/vec/records/body_oclc_copies.rec", "opencl": "opencl", "cuda": "cuda"}
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as top:
        def built(way):
            (name, of_module, of_program, opt) = way; d = os.path.join(top, name.replace(" ", "_")); os.makedirs(d); w = ["--opt"] * opt + ["--vec=sim:/dev/null"]
            for f, t in (("apartly.a68", MODULE), ("main.a68", program())):
                with open(d + "/" + f, "w") as o: o.write(t)
            for cmd in (["-c", "--check=" + of_module] + w + ["apartly.a68", "-o", "apartly.o"], ["-c", "-I", ".", "--check=" + of_program] + w + ["main.a68", "-o", "main.o"], ["main.o", "apartly.o", "-o", "p"]):
                r = run_limited([s0 + "/pa68nc"] + cmd, 300, env=dict(clean, TMPDIR=d), cwd=d)
                if r.returncode != 0: return name, None, "%s: %s: %s" % (name, " ".join(cmd), (r.stderr or "")[:300])
            return name, d, None
        ways = [("the module checked, the program not%s" % o, "all", "none", k) for k, o in ((0, ""), (1, ", --opt"))] + [("the program checked, the module not%s" % o, "none", "all", k) for k, o in ((0, ""), (1, ", --opt"))]
        pool = concurrent.futures.ThreadPoolExecutor(a.jobs); where = {}
        for name, d, why in pool.map(built, ways):
            if why: bad.append(why)
            else: where[name] = d
        def run(d, k, device):
            r = run_limited([d + "/p"], 120, env=dict(clean, TMPDIR=d, PA68_VEC=device), cwd=d, input="%d\n" % (k + 1)); err = r.stderr or ""
            said = re.sub(r"\S*?(\w+\.a68)", r"\1", "\n".join(l for l in err.split("\n") if l and not l.startswith(("pa68 vec", "pa68: vector kernels")))); m = re.search(r"bodies \d+: [^\n]*", err)
            return (r.returncode, r.stdout, said), m.group(0) if m else "no body"
        runs = 0
        def one(job):
            (name, of_module, of_program, opt), k = job; what, _, _, _, body, whose = LOOPS[k]; d = where[name]; out = []; host, _ = run(d, k, "none")
            checked = (of_module if whose == "module" else of_program) == "all"
            if (host[0] != 0) != checked: out.append("%s, %s: the host ends with %d, and the operation's place is%s checked" % (name, what, host[0], "" if checked else " not"))
            for dev, spec in DEVICES.items():
                got, path = run(d, k, spec)
                if got != host: out.append("%s, %s, %s: status %d, %r, %r; the host: status %d, %r, %r (%s)" % (name, what, dev, got[0], got[1], got[2][:160], host[0], host[1], host[2][:160], path))
                if got[0] == 0 and "done" not in path: out.append("%s, %s, %s: no device took the loop: %s" % (name, what, dev, path))
            return 1 + len(DEVICES), out
        for n, out in pool.map(one, [(w, k) for w in ways if w[0] in where for k in range(len(LOOPS)) if a.only in LOOPS[k][0]]): runs += n; bad += out
    for b in bad: print("APART FAIL " + b)
    print("apart: %d loops whose body has operations of two compilations, %d runs, %d failures" % (len(LOOPS), runs, len(bad))); sys.exit(1 if bad or not runs else 0)

if __name__ == "__main__": main()
