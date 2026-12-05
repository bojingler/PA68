#!/usr/bin/env python3
"""constcost-check.py [--bound R] [--runs N] INTERPRETER...: what a denotation costs the reference interpreter (X104).

Until X104 the reference interpreter converted the text of a denotation every time its instruction was executed
(a real by the exact reader of NUMTEXT, an integer digit by digit), and asked the mode table for the canonical mode
of the instruction's mode on the way.  A program does not show that; only its time does.  So two programs are run,
alike but in one thing: the first adds three real and two integer denotations a turn of a loop, the second the same
values through identities declared before the loop.  The time of the first is at most R (1.25) times that of the
second: a denotation costs what an identity costs, once its instruction has been executed.  The build before X104
takes 1.3 to 1.6 times.  Each interpreter runs both programs in N (3) rounds, one after the other in a round (the order
turned every round), and the ratio of the two times of a round is formed, its median over the rounds bounded (X185: the
least time of either program, taken at other moments, read 1.43 under a validation's lanes and 0.99 to 1.09 alone; the
two runs of a round see one load; a failure under a very heavy load is read before it is believed).  The interpreters are given with their switches, the standard prelude
among them, e.g. "build/stage0/pa68run --standard rt/prelude/standard.a68"."""
import argparse, os, statistics, sys, tempfile, time
import limited
from limited import run_limited

TURNS = 200000
WITH_DENOTATIONS = """BEGIN
  REAL s := 0.0; INT k := 0;
  FOR i TO %d DO s := s + 0.125 - 0.0625 + 1.5; k := k + 3 - 1 OD;
  print ((fixed (s, 0, 1), " ", whole (k, 0), new_line))
END
""" % TURNS
WITH_IDENTITIES = """BEGIN
  REAL s := 0.0; INT k := 0; REAL eighth = 0.125, sixteenth = 0.0625, one_and_a_half = 1.5; INT three = 3, one = 1;
  FOR i TO %d DO s := s + eighth - sixteenth + one_and_a_half; k := k + three - one OD;
  print ((fixed (s, 0, 1), " ", whole (k, 0), new_line))
END
""" % TURNS
WANT = "%s %d" % ("%.1f" % (TURNS * 1.5625), TURNS * 2)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bound", type=float, default=1.25); ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("interpreters", nargs="+")
    a = ap.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory(prefix="constcost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        progs = []
        for name, text in (("denotations", WITH_DENOTATIONS), ("identities", WITH_IDENTITIES)):
            path = os.path.join(tmp, name + ".a68")
            with open(path, "w") as f: f.write(text)
            progs.append((name, path))
        for interp in a.interpreters:
            least = {}; wrong = None; rounds = []
            for k in range(a.runs):
                spent = {}
                for name, path in (progs if k % 2 == 0 else progs[::-1]):
                    t = time.perf_counter()
                    r = run_limited(interp.split() + [path], 600, cwd=tmp, env=env)
                    dt = time.perf_counter() - t
                    if r.returncode != 0 or r.stdout.strip() != WANT:
                        wrong = "%s: status %s, %r where %r is expected %s" % (name, r.returncode, r.stdout.strip()[:40], WANT, r.stderr.strip()[-200:])
                    least[name] = min(least.get(name, dt), dt); spent[name] = dt
                rounds.append(spent["denotations"] / spent["identities"])
            what = interp.split()[0]
            if wrong:
                print("CONSTCOST FAIL %s: %s" % (what, wrong)); bad += 1; continue
            ratio = statistics.median(rounds)
            print("constcost: %s: %.2f times, the median of %d rounds (%s; the least times %.3f s with denotations, %.3f s with identities), at most %.2f"
                  % (what, ratio, len(rounds), " ".join("%.2f" % x for x in rounds), least["denotations"], least["identities"], a.bound))
            if ratio > a.bound:
                print("CONSTCOST FAIL %s: a denotation costs %.2f times what an identity costs (at most %.2f)" % (what, ratio, a.bound)); bad += 1
    limited.report_flakes()
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
