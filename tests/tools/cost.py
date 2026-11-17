#!/usr/bin/env python3
"""Bounds on what a program costs: its time and the storage it leaves behind.

A result does not show a routine that makes a megabyte of numbers to write six zeros, or a row for every character
it writes: only time and storage do.  A program compiled through C gives nothing back of what it has made, so the
largest resident set of a run is what the run left behind.  `bounded` compiles a program through C and runs it
once for every case, with a limit on its time and a bound on that set (measured exactly: the run is started by
this file as its own helper, which asks the system for the set when the program has ended; the watcher of
limited.py looks five times a second and would miss a short run).  The check tools give the cases:
realcost-check.py (conversions between reals and their texts), putcost-check.py (values written), getcost-check.py
(values read)."""
import os, sys, tempfile
import limited
from limited import run_limited

def measure(out, cmd):
    """the helper: runs cmd, writes the kilobytes of its largest resident set, ends as it ended"""
    pid = os.fork()
    if pid == 0: os.execv(cmd[0], cmd)
    _, status, usage = os.wait4(pid, 0)
    with open(out, "w") as f: f.write(str(usage.ru_maxrss))
    sys.exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)

def bounded(name, source, cc, tree, cases, show):
    """cases: (what is run, its standard input, what its output must be, seconds, megabytes); the output is right when
    it is the text given (blanks around it apart), or when the routine given yields nothing (it yields what is wrong).
    Prints a line for every case beyond its bounds or wrong; yields their number"""
    bad = 0; NAME = name.upper()
    with tempfile.TemporaryDirectory(prefix=name + "-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        exe, peak = os.path.join(tmp, name), os.path.join(tmp, "peak")
        r = run_limited(cc.split() + [source, "-o", exe], 600, cwd=tree, env=env)
        if r.returncode != 0:
            print("%s FAIL: the program is not compiled (status %s)\n%s" % (NAME, r.returncode, r.stderr[:400])); return len(cases)
        for what, text, want, seconds, megabytes in cases:
            if os.path.exists(peak): os.remove(peak)
            r = run_limited([sys.executable, os.path.abspath(__file__), "--measure", peak, exe], seconds, mem_gib=megabytes / 64, input=text, cwd=tree, env=env)
            held = int(open(peak).read()) // 1024 if os.path.exists(peak) else -1
            wrong = want(r.stdout) if callable(want) else (None if r.stdout.strip() == str(want) else "written %s where %s is expected" % (r.stdout.strip()[:40], want))
            if show: print("  %s: status %s, %d MB at the most" % (what, r.returncode, held))
            if r.returncode == "timeout": bad += 1; print("%s FAIL %s: no end after %d s" % (NAME, what, seconds))
            elif r.returncode == "memory": bad += 1; print("%s FAIL %s: ended with more than %d MB in use (the bound is %d MB)" % (NAME, what, megabytes * 16, megabytes))
            elif r.returncode != 0 or wrong:
                bad += 1; print("%s FAIL %s: status %s, %s\n%s" % (NAME, what, r.returncode, wrong or "the output is right", r.stderr[:300]))
            elif held > megabytes: bad += 1; print("%s FAIL %s: %d MB held at the end, the bound is %d MB" % (NAME, what, held, megabytes))
    return bad

if __name__ == "__main__":
    if sys.argv[1:2] == ["--measure"]: measure(sys.argv[2], sys.argv[3:])
    sys.exit("cost.py: the helper of the cost checks (--measure FILE COMMAND...)")
