#!/usr/bin/env python3
"""piccost-check.py [--runs N] --nc "COMMAND ...": what reading the text of a picture costs a value (X127).

Until X127 every value under a picture read the picture's text again (RR 10.3.5.b staticizes a picture whenever it is
taken, since its replicators may be routines): two fifths of a value under $ 6d l $.  Since X127 a picture without a
routine is staticized once for the text of its format and shared where it is met again; the texts are found by their
characters, the one a file's format had before first, then through the chains of a table.  A program does not show
that; only its time does.  So pairs of programs are run that write the same N integers.  In the first two pairs the
first program writes them under $ 6d l $, the second under the same picture behind a literal of 240 characters
written no times (0"...": a text 250 characters longer).  In the first pair the format is given once; in the second
each value is written by a call that gives its format, and a call with another format follows it (the texts take
turns in one state of the file, so each is found in the table).  In the third pair the first program writes every
value under the first of two hundred formats, the second under each of them in turn (more texts than the table has
heads, all of one length, so that texts are found behind others in their chains; a literal written no times makes
the texts differ).  The time of the second program of a pair is at most so many times that of the first: 1.3 for the
format given once (the build before X127 took 3.5 times, X127 1.03), 1.8 for the formats in turn (2.4 and 1.3: a text
is compared where it is begun, and hashed where it is not the one the state had), 1.6 for the two hundred in turn
(X127 1.14; a text not found behind others in its chain is kept again and read again at every turn, 2.4 times; the
build before X127 took 1.01, as it read every picture again in both programs).  Both are compiled natively (--nc:
pa68nc with its prelude) and run in N (3) rounds, one after the other in a round (the order turned every round); the
ratio of the processor times of a round is formed and its median over the rounds is bounded (X185: the least time of
either program, taken at other moments, moves with the load beside the check where the ratio of a round does not)."""
import argparse, os, statistics, sys, tempfile
import limited
from limited import run_limited

COUNT = 200000
LITERAL = "".join("abcdefghij"[k % 10] for k in range(240))
FORMATS = 200
def many(turns):   # two hundred formats, each with a literal of its own written no times: the first of them always, or all in turn
    fs = ", ".join('$ 0"a%03d" 6d l $' % k for k in range(1, FORMATS + 1))
    which = "(i - 1) MOD %d + 1" % FORMATS if turns else "1"
    return "BEGIN [] FORMAT fs = (%s);\n  FOR i TO %d DO printf ((fs[%s], i)) OD\nEND\n" % (fs, COUNT, which)
PAIRS = [
    ("the format given once", 1.3,
     """BEGIN printf ($ 6d l $); FOR i TO %d DO printf (i) OD END\n""" % COUNT,
     """BEGIN printf ($ 0"%s" 6d l $); FOR i TO %d DO printf (i) OD END\n""" % (LITERAL, COUNT),
     "".join("%06d\n" % i for i in range(1, COUNT + 1))),
    ("two formats in turn", 1.8,
     """BEGIN FOR i TO %d DO printf (($ 6d l $, i)); printf (($ "+" l $)) OD END\n""" % COUNT,
     """BEGIN FOR i TO %d DO printf (($ 0"%s" 6d l $, i)); printf (($ "+" l $)) OD END\n""" % (COUNT, LITERAL),
     "".join("%06d\n+\n" % i for i in range(1, COUNT + 1))),
    ("two hundred formats in turn", 1.6, many(False), many(True),
     "".join("%06d\n" % i for i in range(1, COUNT + 1))),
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
    with tempfile.TemporaryDirectory(prefix="piccost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        for k, (what, bound, short, long_, want) in enumerate(PAIRS):
            exes = {}
            for name, text in (("short", short), ("long", long_)):
                src = os.path.join(tmp, "%s%d.a68" % (name, k)); exe = os.path.join(tmp, "%s%d" % (name, k))
                with open(src, "w") as f: f.write(text)
                r = run_limited(a.nc.split() + [src, "-o", exe], 600, env=env)
                if r.returncode != 0:
                    print("PICCOST FAIL %s: the %s program is not compiled (status %s)\n%s" % (what, name, r.returncode, r.stderr[-400:])); bad += 1; break
                exes[name] = exe
            if len(exes) < 2: continue
            least = {}; wrong = None; rounds = []
            for j in range(a.runs):
                took = {}
                for name in (("short", "long") if j % 2 == 0 else ("long", "short")):
                    spent = os.path.join(tmp, "spent")
                    r = run_limited([sys.executable, os.path.abspath(__file__), "--time", spent, exes[name]], 120, env=env, cwd=tmp)
                    if r.returncode != 0 or r.stdout != want:
                        wrong = "the %s program: status %s, the output is %s" % (name, r.returncode, "right" if r.stdout == want else "wrong")
                    else: took[name] = float(open(spent).read()); least[name] = min(least.get(name, 1e9), took[name])
                if len(took) == 2: rounds.append(took["long"] / max(took["short"], 1e-6))
            if wrong: print("PICCOST FAIL %s: %s" % (what, wrong)); bad += 1; continue
            ratio = statistics.median(rounds)
            print("piccost: %s: %.2f times, the median of %d rounds (%s; the least times %.3f s under the short picture, %.3f s under the long one), at most %.2f"
                  % (what, ratio, len(rounds), " ".join("%.2f" % x for x in rounds), least["short"], least["long"], bound))
            if ratio > bound:
                print("PICCOST FAIL %s: the text of a picture is read again for every value (%.2f times, at most %.2f)" % (what, ratio, bound)); bad += 1
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
