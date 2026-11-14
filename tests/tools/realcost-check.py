#!/usr/bin/env python3
"""What a conversion between a real and its text costs: bounds on time and on storage.

The digits of a real are made in place and only as far as they are asked for, and a real is read in place (the
runtime core's NUMTEXT and BIGNUM; doc/transput.md, "What a conversion costs").  A result does not show a conversion
that makes every digit of 1.0e-4900 to write six zeros, nor one that makes its number anew at every step: only time
and storage do.  So tests/tools/realcost.a68 is compiled through C, where nothing a program has made is given back
and the largest resident set of a run is what its conversions left, and runs each of these with a limit on its time
and a bound on that set, both well above what it takes and well below what it took before:
- six places of LONG REAL numbers near 1e-4900 (the digits asked for are zeros: 16445 digits each if all are made,
  4900 if the zeros are made until a digit comes);
- 21 digits of LONG REAL numbers near 1e4900 and near 1e-4900, and 17 digits of REAL numbers near 1e290, near
  1e-300 and near one (a megabyte a number, and up to 300 for a LONG REAL, when a number is made anew at each step;
  four kilobytes a number when fixed and float put their text together from a dozen strings);
- LONG REAL numbers read whose exponents go to five thousand either way;
- numbers read whose exponent alone says that they are zero (1e-400000 was 64 GiB and two minutes).
Usage: realcost-check.py --cc "COMMAND ..." [--tree DIR] [--seed N] [--show]
(the command that compiles a program through C: pa68cc with the prelude; --show: what every run took)"""
import argparse, os, random, sys, tempfile
import limited
from limited import run_limited

def measure(out, cmd):
    """the tool as its own helper: runs cmd, writes the kilobytes of its largest resident set, ends as it ended"""
    pid = os.fork()
    if pid == 0: os.execv(cmd[0], cmd)
    _, status, usage = os.wait4(pid, 0)
    with open(out, "w") as f: f.write(str(usage.ru_maxrss))
    sys.exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)

def main():
    if sys.argv[1:2] == ["--measure"]: measure(sys.argv[2], sys.argv[3:])
    ap = argparse.ArgumentParser()
    ap.add_argument("--cc", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    def texts(n, low, high):
        return "".join("%d.%se%d\n" % (rng.randint(1, 9), "".join(rng.choice("0123456789") for _ in range(19)), rng.randint(low, high))
                       for _ in range(n))
    far = texts(2000, -4900, 4900)
    above = sum(1 for t in far.split("\n") if t and int(t.partition("e")[2]) >= 0)
    # (what is run, its input, what it writes, seconds, megabytes)
    cases = [("six places of 100000 LONG REAL near 1e-4900", "100000 1 1.2345678e-4900 1.0001\n", 100000 * 7, 60, 48),
             ("21 digits of 400 LONG REAL near 1e4900", "400 2 1.2345678e4900 1.01\n", 400 * 31, 60, 64),
             ("21 digits of 400 LONG REAL near 1e-4900", "400 2 1.2345678e-4900 1.01\n", 400 * 31, 60, 64),
             ("17 digits of 20000 REAL near 1e290", "20000 3 1.2345678e290 1.001\n", 20000 * 24, 60, 48),
             ("17 digits of 20000 REAL near 1e-300", "20000 3 1.2345678e-300 1.001\n", 20000 * 24, 60, 48),
             ("17 digits of 50000 REAL near one", "50000 3 1.2345678 1.0002\n", 50000 * 24, 60, 64),
             ("2000 LONG REAL read, exponents to 4900 either way", "2000 4\n" + far, above, 60, 64),
             ("2000 numbers read that their exponents make zero", "2000 4\n" + texts(2000, -900000000, -400000), 0, 60, 64)]
    bad = 0
    with tempfile.TemporaryDirectory(prefix="realcost-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        exe, peak = os.path.join(tmp, "realcost"), os.path.join(tmp, "peak")
        r = run_limited(a.cc.split() + ["tests/tools/realcost.a68", "-o", exe], 600, cwd=a.tree, env=env)
        if r.returncode != 0:
            print("REALCOST FAIL: the program is not compiled (status %s)\n%s" % (r.returncode, r.stderr[:400])); sys.exit(1)
        for what, text, want, seconds, megabytes in cases:
            if os.path.exists(peak): os.remove(peak)
            r = run_limited([sys.executable, os.path.abspath(__file__), "--measure", peak, exe], seconds, mem_gib=megabytes / 64, input=text, cwd=a.tree, env=env)
            held = int(open(peak).read()) // 1024 if os.path.exists(peak) else -1
            if a.show: print("  %s: status %s, %d MB at the most" % (what, r.returncode, held))
            if r.returncode == "timeout": bad += 1; print("REALCOST FAIL %s: no end after %d s" % (what, seconds))
            elif r.returncode == "memory": bad += 1; print("REALCOST FAIL %s: ended with more than %d MB in use (the bound is %d MB)" % (what, megabytes * 16, megabytes))
            elif r.returncode != 0 or r.stdout.strip() != str(want):
                bad += 1; print("REALCOST FAIL %s: status %s, written %s where %d is expected\n%s" % (what, r.returncode, r.stdout.strip()[:40], want, r.stderr[:300]))
            elif held > megabytes: bad += 1; print("REALCOST FAIL %s: %d MB held at the end, the bound is %d MB" % (what, held, megabytes))
    print("realcost: %d runs of conversions with bounds on time and storage, %d beyond them or wrong" % (len(cases), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
