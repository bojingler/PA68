#!/usr/bin/env python3
"""glibc-check.py --most 2.39 [--self-test] [--cc CC] PROGRAM... [--archives FILE...]: what an installation asks of the
GNU C Library (X315).  A program is linked against the newest version of every symbol that the system here has, so a
new call in our C may shut a package out of every system with an older library: sqrtf got a version of its own in
glibc 2.43, and two tools with it, where the release before had asked for 2.39.
- Every PROGRAM is read (objdump -T): a symbol whose version is newer than --most is a failure that names it.
- Every name that an archive or an object of the runtime leaves open is looked up in the system's C library: one that
  the library has in versions newer than --most alone is a failure, for a program is linked with these files where the
  installation stands.
A build for the system it is made on alone may raise the bound (make PA68_GLIBC=2.43).  --self-test first links a
program that calls a function of a newer version, where the library here has one, and asks that it is told."""
import argparse, glob, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
from limited import run_limited

def number(v): return tuple(int(x) for x in v.split("."))

def read(tool, *args):
    r = run_limited([tool, *args], 120)
    if r.returncode != 0: sys.exit("glibc-check: %s %s: status %s: %s" % (tool, " ".join(args), r.returncode, r.stderr.strip()[:300]))
    return r.stdout

def asked(path):
    """{name: version} of what a program takes from the C library"""
    return {m.group(2): m.group(1) for m in re.finditer(r"\*UND\*\s+\S+\s+\(?GLIBC_([0-9.]+)\)?\s+(\S+)$", read("objdump", "-T", path), re.M)}

def library():
    """{name: [versions]} of what the system's C library has"""
    have = {}
    for lib in ("libc.so.6", "libm.so.6"):
        found = [p for d in ("/lib/x86_64-linux-gnu", "/usr/lib/x86_64-linux-gnu", "/lib64", "/usr/lib64", "/lib", "/usr/lib") for p in glob.glob(os.path.join(d, lib))]
        if not found: sys.exit("glibc-check: no %s here" % lib)
        for m in re.finditer(r"^[0-9a-f]+\s.*?\s\(?GLIBC_([0-9.]+)\)?\s+(\S+)$", read("objdump", "-T", found[0]), re.M):
            if "*UND*" not in m.group(0): have.setdefault(m.group(2), []).append(m.group(1))
    if len(have) < 1000: sys.exit("glibc-check: %d names of the C library: objdump's lines are not understood" % len(have))
    return have

def open_names(path):
    """the names that an archive or an object leaves open"""
    defined, wanted = set(), {}
    member = os.path.basename(path)
    for line in read("nm", "-g", path).splitlines():
        if line.endswith(":"): member = line[:-1]; continue
        f = line.split()
        if len(f) == 2 and f[0] in "Uw": wanted.setdefault(f[1], member)
        elif len(f) == 3: defined.add(f[2])
    return {n: m for n, m in wanted.items() if n not in defined}

def self_test(cc, most, have):
    only_new = sorted(n for n, vs in have.items() if re.fullmatch(r"[a-z]+f?", n) and max(map(number, vs)) > most)
    if "sqrtf" not in only_new: return ["the self-test: NOT HAD (the C library here has no sqrtf newer than the bound)"], 0
    d = tempfile.mkdtemp(prefix="glibc-self-")
    try:
        src, exe = os.path.join(d, "f.c"), os.path.join(d, "f")
        open(src, "w").write("#include <math.h>\nint main(int n, char **v) { (void)v; volatile float x = (float)n; return sqrtf(x) > 2.0f; }\n")
        read(cc, "-O2", src, "-o", exe, "-lm")
        told = [n for n, v in asked(exe).items() if number(v) > most]
        return (["the self-test: a call of sqrtf is told"], 0) if told == ["sqrtf"] else (["the self-test: a call of sqrtf is NOT told (%s)" % asked(exe)], 1)
    finally: shutil.rmtree(d, ignore_errors=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--most", required=True); p.add_argument("--self-test", action="store_true"); p.add_argument("--cc", default="cc")
    p.add_argument("--archives", nargs="*", default=[]); p.add_argument("programs", nargs="+")
    a = p.parse_args(); most, bad, newest = number(a.most), 0, (0,)
    have = library()
    if a.self_test:
        lines, st = self_test(a.cc, most, have); bad += st; print("\n".join(lines))
    for f in a.programs:
        got = asked(f)
        if not got: print("%s: asks nothing of the C library: no program of ours" % f); bad += 1; continue
        newest = max([newest] + [number(v) for v in got.values()])
        for n, v in sorted(got.items()):
            if number(v) > most: print("%s: %s asks for GLIBC_%s, the bound is %s" % (os.path.basename(f), n, v, a.most)); bad += 1
    for f in a.archives:
        for n, m in sorted(open_names(f).items()):
            vs = have.get(n)
            if vs and min(map(number, vs)) > most: print("%s (%s): %s is there from GLIBC_%s on, the bound is %s" % (os.path.basename(f), m, n, min(vs, key=number), a.most)); bad += 1
    print("glibc: %d programs, %d archives and objects, the newest version asked for is %s, the bound %s: %d failed" % (len(a.programs), len(a.archives), ".".join(map(str, newest)), a.most, bad))
    return 1 if bad else 0
if __name__ == "__main__": sys.exit(main())
