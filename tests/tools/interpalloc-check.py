#!/usr/bin/env python3
"""interpalloc-check.py [--table] INTERPRETER...: what the reference interpreter PA/68 builds allocates for an interpreted
operator and an interpreted call (X179).

The interpreter of stage 1 (D108: what an installation ships) is a PA/68 program, and every block it takes from the heap
costs it the allocation, its clearing and a share of the collections.  Until X179 it took a block for the arguments of
every operator of the interpreted program (`arguments` in `op_hole`) and of every call (`op_call`), and one of sixteen
integers for the environs of every activation, also of a routine that declares nothing.  A run does not show that; the
collector's account does: under PA68_GC=verbose the runtime says at the end how many KiB the program allocated in all,
and that count is the same in every run of a program.  So each program below is run at two sizes (N and 2N turns of
its loop) and the difference, divided by N, is what one turn allocates:

  operators   a subscript of a row, MOD, +:=, a comparison and a real operator a turn: at most  16 bytes (832 before)
  calls       a call of a routine with a parameter a turn:                              at most 480 bytes (960 before)

And what a distinct hole instruction costs for the run, once executed: a program of straight-line code (4000 lines of
`x := - x`, each a hole instruction of its own) run with the lines executed and with them passed over (the same text:
a variable decides), the difference divided by the lines:

  straight    a hole instruction executed once:                                       at most   4 bytes (the first
              form of X179c kept a structure a hole in a row that doubled, about 85 bytes; the build before X179c
              took a block for its arguments, 80)

The interpreters are given with their switches, e.g. "build/stage1/pa68run --standard rt/prelude/standard.a68"; each
must print the expected result.  Run where a stage 1 is built (check-shipped)."""
import argparse, os, re, sys, tempfile
import limited
from limited import run_limited

SHAPES = [
    ("operators", 16, """BEGIN
  [1 : 100] INT a; FOR i TO 100 DO a[i] := i OD;
  INT s := 0; REAL r := 0.0;
  TO %d DO FOR i TO 100 DO s +:= a[i] MOD 7; IF s > 1000000 THEN s := 0 FI; r := r * 0.5 + 1.0 OD OD;
  print ((whole (s, 0), " ", fixed (r, 0, 3), new_line))
END
""", lambda n: expected_operators(n)),
    ("calls", 480, """BEGIN
  PROC next = (INT x) INT: x + 1;
  INT s := 0;
  TO %d DO FOR i TO 100 DO s := next (s) OD OD;
  print ((whole (s, 0), new_line))
END
""", lambda n: "%d" % (100 * n)),
]

def expected_operators(n):
    """the line the operators program prints after n turns of its outer loop, worked out apart (r is 2 exactly long before)"""
    s = 0
    for _ in range(n):
        for i in range(1, 101):
            s += i % 7
            if s > 1000000: s = 0
    return "%d 2.000" % s

STRAIGHT_LINES = 4000
STRAIGHT_BOUND = 4
def straight(go, n):
    """n lines of a negation, executed where go is 1, passed over where it is 0 (the same instructions either way)"""
    return "\n".join(["BEGIN", "  INT go := %d; INT x := 1;" % go, "  IF go > 0 THEN"] + ["    x := - x;"] * n
                     + ["    SKIP", "  FI;", "  print ((whole (x, 0), new_line))", "END"]) + "\n"

def allocated(interp, path, tmp):
    """(KiB allocated in all, the output, the status, the error) of one run under PA68_GC=verbose"""
    env = dict(os.environ, TMPDIR=tmp, PA68_GC="verbose")
    r = run_limited(interp.split() + [path], 600, cwd=tmp, env=env)
    m = re.search(r"(\d+) KiB allocated in all", r.stderr)
    return (int(m.group(1)) if m else None), r.stdout.strip(), r.returncode, r.stderr.strip()[-300:]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--turns", type=int, default=1000, help="N: the outer loop's turns of the smaller run (100 inner turns each)")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("interpreters", nargs="+")
    a = ap.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory(prefix="interpalloc-") as tmp:
        for interp in a.interpreters:
            what = interp.split()[0]
            for name, bound, text, want in SHAPES:
                kib = []
                for n in (a.turns, 2 * a.turns):
                    path = os.path.join(tmp, "%s%d.a68" % (name, n))
                    with open(path, "w") as f: f.write(text % n)
                    k, out, st, err = allocated(interp, path, tmp)
                    if st != 0 or out != want(n) or k is None:
                        print("INTERPALLOC FAIL %s: %s at %d turns: status %s, %r where %r is expected; %s" % (what, name, n, st, out[:40], want(n), err)); bad += 1
                        break
                    kib.append(k)
                if len(kib) < 2: continue
                per = (kib[1] - kib[0]) * 1024.0 / (a.turns * 100)
                print("interpalloc: %s: %s: %d KiB at %d turns, %d KiB at %d: %.1f bytes a turn (at most %d)" % (what, name, kib[0], a.turns * 100, kib[1], 2 * a.turns * 100, per, bound))
                if per > bound:
                    print("INTERPALLOC FAIL %s: %s allocates %.1f bytes a turn of the interpreted loop; at most %d are expected" % (what, name, per, bound)); bad += 1
            # what a hole instruction executed once costs for the run (the review of X179: storage per distinct instruction)
            kib = []
            for go in (0, 1):
                path = os.path.join(tmp, "straight%d.a68" % go)
                with open(path, "w") as f: f.write(straight(go, STRAIGHT_LINES))
                k, out, st, err = allocated(interp, path, tmp)
                if st != 0 or out != "1" or k is None:
                    print("INTERPALLOC FAIL %s: straight (go %d): status %s, %r where '1' is expected; %s" % (what, go, st, out[:40], err)); bad += 1
                    break
                kib.append(k)
            if len(kib) == 2:
                per = (kib[1] - kib[0]) * 1024.0 / STRAIGHT_LINES
                print("interpalloc: %s: straight: %d KiB with %d lines passed over, %d KiB with them executed: %.1f bytes a hole instruction (at most %d)" % (what, kib[0], STRAIGHT_LINES, kib[1], per, STRAIGHT_BOUND))
                if per > STRAIGHT_BOUND:
                    print("INTERPALLOC FAIL %s: a hole instruction executed once costs the run %.1f bytes; at most %d are expected" % (what, per, STRAIGHT_BOUND)); bad += 1
    limited.report_flakes()
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
