#!/usr/bin/env python3
"""watchcost-check.py [--runs N] --nc "COMMAND ...": what the registry of watched frames costs a deep recursion (X132).

Since X132 a file asks whether the environ of a format's routines lives where it calls one (D76, X123's witnesses), and
the witness of a format over a frame on a stack puts the frame into the registry of the compiled engines
(rt/c/pa68par.c) until it ends.  A recursion that writes under a format over its own frame at every level has every
level in the registry.  X132's first form scanned the registry whole at every witness, every question and every
return: 16000 levels took 0.40 s for 0.05, 64000 levels 4.5 s.  A program does not show that; only its time does.  So
pairs of programs are run.  In the first pair a recursion writes a value under a format over its parameter at every
level, 8000 levels deep in the first program and 32000 in the second: the second may take at most 6 times as long
(the build before X132, which watched no format, 3.8 to 4.2; X132's first form 10 to 12; X132 4.0).  In the second
pair 300000 values are written under the format of the deepest level of a recursion, 20 levels deep in the first
program and 20000 in the second (every value asks whether the routine's environ lives): at most 1.6 times as long
(the build before 1.1, the first form 9 to 11, X132 1.1).  Both are compiled natively (--nc: pa68nc with its prelude),
each runs in N (3) rounds, one after the other in a round (the order turned every round); the ratio of the processor
times of a round is formed and its median over the rounds is bounded (X185: the least time of either program, taken at
other moments, moves with the load beside the check where the ratio of a round does not)."""
import argparse, os, statistics, sys, tempfile
import limited
from limited import run_limited

def recursion(depth):
    return """BEGIN
  FILE g; STRING s; associate (g, s);
  PROC r = (INT d) VOID: IF d > 0 THEN putf (g, ($ n (1 + d MOD 3) d $, d MOD 10)); r (d - 1) FI;
  r (%d);
  close (g); print ((whole (UPB s, 0), new_line))
END
""" % depth
def bottom(depth, values):
    return """BEGIN
  FILE g; STRING s; associate (g, s);
  PROC r = (INT d) VOID:
    IF d > 0 THEN putf (g, ($ n (1 + d MOD 3) d $, d MOD 10)); r (d - 1)
    ELSE INT w := 2; putf (g, $ n (w) d $); FOR i TO %d DO putf (g, i MOD 100) OD
    FI;
  r (%d);
  close (g); print ((whole (UPB s, 0), new_line))
END
""" % (values, depth)
def written(depth):   # the characters a level writes: 1 + d MOD 3 digits
    return sum(1 + d % 3 for d in range(1, depth + 1))
VALUES = 300000
PAIRS = [
    ("a recursion that writes under a format at every level, 8000 and 32000 deep", 6.0,
     recursion(8000), recursion(32000), "%d\n" % written(8000), "%d\n" % written(32000)),
    ("300000 values under the format of the deepest level, 20 and 20000 deep", 1.6,
     bottom(20, VALUES), bottom(20000, VALUES), "%d\n" % (written(20) + 2 * VALUES), "%d\n" % (written(20000) + 2 * VALUES)),
]

def spend(out, cmd):
    """the helper: runs cmd, writes the processor time it took (user and system), ends as it ended"""
    pid = os.fork()
    if pid == 0: os.execv(cmd[0], cmd)
    _, status, usage = os.wait4(pid, 0)
    with open(out, "w") as f: f.write(str(usage.ru_utime + usage.ru_stime))
    sys.exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)

def main():
    if sys.argv[1:2] == ["--time"]: spend(sys.argv[2], sys.argv[3:])
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3); ap.add_argument("--nc", required=True)
    a = ap.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory(prefix="watchcost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        for k, (what, bound, short, long_, want_short, want_long) in enumerate(PAIRS):
            exes = {}
            for name, text in (("short", short), ("long", long_)):
                src = os.path.join(tmp, "%s%d.a68" % (name, k)); exe = os.path.join(tmp, "%s%d" % (name, k))
                with open(src, "w") as f: f.write(text)
                r = run_limited(a.nc.split() + [src, "-o", exe], 600, env=env)
                if r.returncode != 0:
                    print("WATCHCOST FAIL %s: the %s program is not compiled (status %s)\n%s" % (what, name, r.returncode, r.stderr[-400:])); bad += 1; break
                exes[name] = exe
            if len(exes) < 2: continue
            least = {}; wrong = None; rounds = []
            want = {"short": want_short, "long": want_long}
            for j in range(a.runs):
                took = {}
                for name in (("short", "long") if j % 2 == 0 else ("long", "short")):
                    spent = os.path.join(tmp, "spent")
                    r = run_limited([sys.executable, os.path.abspath(__file__), "--time", spent, exes[name]], 300, env=env, cwd=tmp)
                    if r.returncode != 0 or r.stdout != want[name]:
                        wrong = "the %s program: status %s, the output is %s" % (name, r.returncode, "right" if r.stdout == want[name] else "wrong: %r" % r.stdout[:80])
                    else: took[name] = float(open(spent).read()); least[name] = min(least.get(name, 1e9), took[name])
                if len(took) == 2: rounds.append(took["long"] / max(took["short"], 1e-6))
            if wrong: print("WATCHCOST FAIL %s: %s" % (what, wrong)); bad += 1; continue
            ratio = statistics.median(rounds)
            print("watchcost: %s: %.2f times, the median of %d rounds (%s; the least times %.3f s and %.3f s), at most %.2f"
                  % (what, ratio, len(rounds), " ".join("%.2f" % x for x in rounds), least["short"], least["long"], bound))
            if ratio > bound:
                print("WATCHCOST FAIL %s: the registry of watched frames is scanned whole (%.2f times, at most %.2f)" % (what, ratio, bound)); bad += 1
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
