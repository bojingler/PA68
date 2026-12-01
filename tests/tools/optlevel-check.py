#!/usr/bin/env python3
"""optlevel-check.py --level N [--cc "PA68CC ..."] [--self-test] FILE...: the C that the build compiles is optimised at
-ON (X170d: -O2 since the cost hunt of 2026-11-29, which found the runtime at -O1 costing a native print loop 8 % and
one through C 17 to 21 %).  The C compiler writes its options into the debugging information of every unit it
compiles (DW_AT_producer, "GNU C11 15.2.0 ... -O1 -O2 ..."); the last -O option is the level in force.  Every unit of
the objects and archives given that the C compiler made is read (readelf --debug-dump=info; the Rust units of the
system layer and the assembler's units of native programs are not the C compiler's and are passed over); --cc compiles
a one-line program through the C path and reads its object as well.  A unit at another level, or a file without a
unit of the C compiler, is a failure that names it.  --self-test first compiles a function at -O1 with -g and asks
that it is refused, and one at -ON that it is taken."""
import argparse, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
from limited import run_limited

def units(path):
    """(member, producer) for every compilation unit of the C compiler in an object or an archive"""
    r = run_limited(["readelf", "--debug-dump=info", path], 300)
    out, member = [], os.path.basename(path)
    for line in r.stdout.splitlines():
        m = re.match(r"File: .*\((.*)\)$", line)
        if m: member = m.group(1); continue
        m = re.search(r"DW_AT_producer\s*:\s*(?:\(indirect string, offset: (?:0x)?[0-9a-f]+\): )?(.*)$", line)
        if m and m.group(1).startswith("GNU C"): out.append((member, m.group(1)))
    return out

def level_of(producer):
    opts = re.findall(r"(?:^|\s)-O(\S*)", producer)
    return opts[-1] if opts else "0"

def check(path, want):
    us = units(path)
    if not us: return ["%s: no unit of the C compiler (built without -g?)" % path]
    return ["%s: %s at -O%s, not -O%s" % (path, member, level_of(p), want) for member, p in us if level_of(p) != want]

def self_test(want):
    d = tempfile.mkdtemp(prefix="optlevel-self-")
    try:
        src = os.path.join(d, "f.c"); open(src, "w").write("int f(int x) { return x + 1; }\n")
        bad = 0
        for level, refused in (("1", True), (want, False)):
            obj = os.path.join(d, "f%s.o" % level)
            r = run_limited(["cc", "-g", "-O1", "-O" + level, "-c", src, "-o", obj], 120)
            if r.returncode != 0: print("OPTLEVEL FAIL the self-test cannot compile: " + r.stderr[-300:]); return 1
            if bool(check(obj, want)) != refused:
                bad += 1; print("OPTLEVEL FAIL the self-test: an object at -O%s was %s" % (level, "taken" if refused else "refused"))
        return bad
    finally:
        shutil.rmtree(d, ignore_errors=True)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--level", default="2"); ap.add_argument("--cc")
    ap.add_argument("--self-test", action="store_true"); ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    bad = self_test(a.level) if a.self_test else 0
    files = list(a.files); d = None
    try:
        if a.cc:
            d = tempfile.mkdtemp(prefix="optlevel-")
            src = os.path.join(d, "one.a68"); open(src, "w").write('BEGIN print (("one", newline)) END\n')
            r = run_limited(a.cc.split() + [src, "-o", os.path.join(d, "one")], 600)   # from the working directory: --cc may name files relatively
            if r.returncode != 0 or not os.path.exists(os.path.join(d, "one.o")):
                print("OPTLEVEL FAIL the C path made no object of a one-line program: %s %s" % (r.returncode, r.stderr[-300:])); return 1
            files.append(os.path.join(d, "one.o"))
        n = 0
        for f in files:
            n += len(units(f))
            for msg in check(f, a.level): bad += 1; print("OPTLEVEL FAIL " + msg)
        print("optlevel: %d files, %d units of the C compiler, %d not at -O%s" % (len(files), n, bad, a.level))
        return 1 if bad else 0
    finally:
        if d: shutil.rmtree(d, ignore_errors=True)

if __name__ == "__main__":
    sys.exit(main())
