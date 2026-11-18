#!/usr/bin/env python3
"""Whether the runtime's objects leave the upper halves of the vector registers in use (X87).  The text the native
emitter writes is legacy SSE.  A function of the runtime that uses a wide register (ymm, zmm) and does not clear the
upper halves on its way out (vzeroupper) makes every SSE instruction behind it wait for the old value of its
register until something clears them: a floating-point loop behind such a call runs by its latencies (measured: 4.5
times its time behind the end of a task, whose jump buffer the pool had copied through a wide register).  A C
compiler whose default is AVX writes wide registers wherever it copies or clears a structure; the Makefile compiles
the runtime's objects with -mvzeroupper where the compiler has the option.  Nothing a program prints shows the
difference, so the objects are read: every function that names a wide register has a vzeroupper (or a vzeroall).
An object without wide registers passes (another target, a compiler without AVX).
--self-test: the rule is tried on a function compiled both ways with --cc (it copies a structure: with AVX and
without -mvzeroupper its object must be refused, with -mvzeroupper taken); a compiler that has not the options, or
writes no wide register for the copy, is said and passes.
Usage: upper-check.py [--objdump OBJDUMP] [--cc CC --self-test] FILE..."""
import argparse, os, re, sys, tempfile
from limited import run_limited

WIDE = re.compile(r"%[yz]mm\d+")
CLEARS = re.compile(r"\s*(vzeroupper|vzeroall)\b")

def read(objdump, path):
    """(functions, wide, clears, named) of an object or an archive: the names (member, function), the number of
    instructions on a wide register by function, the functions that clear the upper halves, and how often the text
    names such a register at all (counted apart from the rule, for the self-test); None where the object cannot be
    read"""
    p = run_limited([objdump, "-d", "--no-show-raw-insn", path], 300)
    if p.returncode != 0: return None
    functions = set(); wide = {}; clears = set(); member = ""; name = None; archive = False
    for line in p.stdout.split("\n"):
        if line.startswith("In archive "): archive = True; continue
        m = re.match(r"(\S+):\s+file format", line)
        if m: member = os.path.basename(m.group(1)) if archive else ""; name = None; continue
        m = re.match(r"[0-9a-f]+ <(.+)>:$", line)
        if m: name = (member, m.group(1)); functions.add(name); continue
        if name is None or "\t" not in line: continue
        ins = line.split("\t", 1)[1]
        if WIDE.search(ins): wide[name] = wide.get(name, 0) + 1
        if CLEARS.match(ins): clears.add(name)
    return functions, wide, clears, p.stdout.count("%ymm") + p.stdout.count("%zmm")

def left_in_use(wide, clears):
    return sorted(n for n in wide if n not in clears)

def self_test(objdump, cc):
    """0 the rule tells the two objects apart (or the compiler gives nothing to tell), 1 it does not"""
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "copy.c")
        open(src, "w").write("struct s { long a[12]; };\nvoid copy(struct s *d, const struct s *e) { *d = *e; }\n")
        verdicts = []
        for flag in ("-mno-vzeroupper", "-mvzeroupper"):
            obj = os.path.join(d, "copy" + flag + ".o")
            p = run_limited(cc.split() + ["-O1", "-mavx2", flag, "-c", src, "-o", obj], 120)
            if p.returncode != 0:
                print(f"upper: the self-test: {cc} has not -mavx2 {flag}: nothing to try"); return 0
            r = read(objdump, obj)
            if r is None: print(f"upper: the self-test: {objdump} cannot read {obj}"); return 1
            if r[3] > 0 and not r[1]: print("upper: the self-test: the text names wide registers and the rule sees none"); return 1
            verdicts.append((len(r[1]), len(left_in_use(r[1], r[2]))))
        if read(objdump, os.path.join(d, "nothing.o")) is not None: print("upper: the self-test: a file that is not there was read"); return 1
        (wide_left, bad_left), (wide_cleared, bad_cleared) = verdicts
        if wide_left == 0 and wide_cleared == 0:
            print(f"upper: the self-test: {cc} writes no wide register for the copy of a structure: nothing to try"); return 0
        if bad_left == 0: print("upper: the self-test: an object that leaves the upper halves in use was taken"); return 1
        if bad_cleared != 0: print("upper: the self-test: an object that clears the upper halves was refused"); return 1
        # an archive is read member by member: the object that clears first, the one that does not behind it
        two = os.path.join(d, "two.a")
        p = run_limited(["ar", "rcs", two, os.path.join(d, "copy-mvzeroupper.o"), os.path.join(d, "copy-mno-vzeroupper.o")], 120)
        r = read(objdump, two) if p.returncode == 0 else None
        if r is None: print("upper: the self-test: no archive of the two objects could be made and read"); return 1
        if [member for member, name in left_in_use(r[1], r[2])] != ["copy-mno-vzeroupper.o"]:
            print("upper: the self-test: in an archive of the two objects the one that leaves the upper halves in use was not named"); return 1
        print("upper: the self-test: an object that leaves the upper halves in use is refused, one that clears them is taken")
        return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--objdump", default="objdump"); ap.add_argument("--cc", default="cc"); ap.add_argument("--self-test", action="store_true")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    bad = 0
    if a.self_test: bad += self_test(a.objdump, a.cc)
    for path in a.files:
        r = read(a.objdump, path)
        if r is None: print(f"upper: {a.objdump} cannot read {path}"); bad += 1; continue
        functions, wide, clears, named = r
        left = left_in_use(wide, clears)
        for member, name in left:
            print(f"upper: {path}{'(' + member + ')' if member else ''}: {name} uses a wide vector register ({wide[(member, name)]} instructions) and has no vzeroupper")
        bad += len(left)
        if not left: print(f"upper: {path}: {len(functions)} functions, {len(wide)} with wide vector registers, each clears the upper halves")
    if bad: print(f"upper: {bad} FAILED"); sys.exit(1)

if __name__ == "__main__":
    main()
