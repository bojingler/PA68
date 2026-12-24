#!/usr/bin/env python3
"""What a program's C libraries can see of PA/68 in the process (doc/foreign.md, "Which definition is taken"): the names in the
dynamic symbol tables, read from the files, because a name that is exported and should not be shows in a program only
where a library happens to have it too.

  engines   an engine that loads a program's libraries (the reference interpreter, the interactive engine) exports the names of
            PA/68's runtime (rt/c/pa68ffinames.h, which check-generated holds to the runtime's own objects; not main) and beside them
            only names the C library's objects have, which it is linked with: its copies of their data, and functions the
            linker exports because they have them.  The interactive engine exports every name of the list: the objects it
            makes of a program's inputs are bound to them;
  runtime   the runtime's archives define no name the C library or libm has, which a program's link would take before them
            (the system layer's language brings such functions: rt/sys/own_names.sh gives them names of their own);
  programs  a program linked with a library exports nothing of its own to it (its routines, its start, the runtime): only
            its copies of the C library's data; natively and through C, with and without the optimiser.

Usage: exports-check.py [--engine FILE]... [--host FILE]... --names rt/c/pa68ffinames.h [--runtime ARCHIVE]...
       [--compile "COMMAND" --program FILE]...
--host is an engine that hosts the interactive engine's objects; --compile gives a compiler's command line, which is run
with -o and FILE."""
import argparse, os, re, shlex, subprocess, sys, tempfile
from limited import run_limited

def lines(*cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    if p.returncode != 0 and not p.stdout: sys.exit("exports-check: %s: %s" % (" ".join(cmd), p.stderr.strip()))
    return p.stdout.splitlines()

def exported(path):
    """the names a file defines for the loader"""
    got = set()
    for l in lines("nm", "-D", "--defined-only", path):
        f = l.split()
        if len(f) >= 3: got.add(f[-1].split("@")[0])
    return got

def shared(path):
    """the shared objects a file is loaded with, by their paths"""
    return sorted({m.group(1) for l in lines("ldd", path) for m in [re.search(r"(/\S+) \(0x", l)] if m})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", required=True); ap.add_argument("--engine", action="append", default=[]); ap.add_argument("--host", action="append", default=[])
    ap.add_argument("--runtime", action="append", default=[]); ap.add_argument("--compile", action="append", default=[]); ap.add_argument("--program")
    a = ap.parse_args()
    names = set(re.findall(r'^  "([A-Za-z_][A-Za-z0-9_]*)",$', open(a.names).read(), re.M))
    bad, looked = [], []
    if len(names) < 100: bad.append("%s: only %d names read" % (a.names, len(names)))
    names.discard("main")   # (the start of a program, among the runtime's names for the link; an engine exports its own to nobody)
    system = {}
    def of_system(path):
        for s in shared(path):
            if s not in system: system[s] = exported(s)
        return set().union(*[system[s] for s in shared(path)]) if shared(path) else set()
    some = lambda s: " ".join(sorted(s)[:8]) + (" ..." if len(s) > 8 else "")
    for path in a.engine + a.host:
        got = exported(path)
        other = got - names - of_system(path)
        if other: bad.append("%s exports %d names that are neither the runtime's nor the C library's: %s" % (path, len(other), some(other)))
        if path in a.host and names - got: bad.append("%s does not export %d names of the runtime: %s" % (path, len(names - got), some(names - got)))
        looked.append("%s %d" % (os.path.relpath(path), len(got)))
    if a.runtime:
        libm = set().union(*[exported(s) for s in shared(sys.executable) if re.search(r"/lib(c|m)\.so", s)])
        if not {"floor", "cbrt", "strlen"} <= libm: sys.exit("exports-check: the C library's names are not where they are looked for")
        for path in a.runtime:
            got = {f[2] for l in lines("nm", "-g", "--defined-only", path) for f in [l.split()] if len(f) == 3}
            if got & libm: bad.append("%s defines %d names the C library has: %s" % (path, len(got & libm), some(got & libm)))
            looked.append("%s %d" % (os.path.relpath(path), len(got)))
    for command in a.compile:
        with tempfile.TemporaryDirectory(prefix="pa68exports.") as tmp:
            out = os.path.join(tmp, "program")
            p = run_limited(shlex.split(command) + ["-o", out, a.program], 300, env=dict(os.environ, TMPDIR=tmp))
            if p.returncode != 0: bad.append("%s: status %d: %s" % (command, p.returncode, p.stderr[:200])); continue
            got = exported(out)
            other = got - set().union(*[exported(s) for s in shared(out) if re.search(r"/lib(c|m)\.so", s)])
            if other: bad.append("a program of `%s` exports %d names of its own to its libraries: %s" % (command, len(other), some(other)))
            looked.append("a program %d" % len(got))
    for l in bad: print("EXPORTS FAIL " + l)
    print("exports: %s; %d findings" % (", ".join(looked), len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
