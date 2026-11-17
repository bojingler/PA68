#!/usr/bin/env python3
"""Which routines of a program have a bare frame in the native text (X21): a routine in which no collection can come is
not linked into the collector's chain, so its text never names pa_gc_frame_top; every other routine does, in its
prologue.  The routines named by --bare must be bare, those named by --framed must not be: a test of the decision
itself, which the values a program prints cannot show (a routine wrongly bare is a fault only when a collection
comes at the wrong moment; a routine wrongly framed is only slower).  The routines named by --absent have no body in
the text at all (X78): the optimiser has put them in place wherever they were called, and nothing needs them.
Usage: frames-check.py --compiler "PA68C --native [options]" [--bare NAME,...] [--framed NAME,...] [--absent NAME,...] FILE"""
import argparse, os, re, resource, subprocess, sys, tempfile
from limited import run_limited

def roomy_stack():
    """the compiler's stack grows with its input: as much as the limits of the recipe allow (tools/limits.sh), never without a limit"""
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--bare", default=""); ap.add_argument("--framed", default=""); ap.add_argument("--absent", default="")
    ap.add_argument("--timeout", type=int, default=600, help="seconds for the compiler")
    ap.add_argument("file")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "text.s")
        p = run_limited(a.compiler.split() + ["-o", out, a.file], a.timeout, preexec_fn=roomy_stack)
        if p.returncode != 0 or not os.path.exists(out):
            print(f"frames: the compiler failed on {a.file} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
        lines = open(out).read().split("\n")
    # the routines of the program itself: "# routine N: routine NAME at FILE:LINE:COL", the text up to the end of the procedure
    linked = {}
    for i, l in enumerate(lines):
        m = re.match(r"# routine \d+: routine (\w+) at (\S+):\d+:\d+", l.strip())
        if not m or m.group(2) != a.file: continue
        j = i + 1
        while j < len(lines) and ".cfi_endproc" not in lines[j] and not lines[j].strip().startswith("# routine "): j += 1
        linked[m.group(1)] = any("pa_gc_frame_top" in t for t in lines[i:j])
    bad = 0
    def want(names, should_link, word):
        nonlocal bad
        for name in [n for n in names.split(",") if n]:
            key = name.replace("_", "")   # the text names a routine without the underscores of its tag
            if key not in linked: print(f"FRAMES FAIL {a.file}: no routine {name} in the native text"); bad += 1
            elif linked[key] != should_link: print(f"FRAMES FAIL {a.file}: the routine {name} is {'framed' if linked[key] else 'bare'}, expected {word}"); bad += 1
    want(a.bare, False, "bare"); want(a.framed, True, "framed")
    gone = [n for n in a.absent.split(",") if n]
    for name in gone:
        if name.replace("_", "") in linked: print(f"FRAMES FAIL {a.file}: the routine {name} has a body, expected none"); bad += 1
    nb = len([n for n in a.bare.split(",") if n]); nf = len([n for n in a.framed.split(",") if n])
    print(f"frames: {a.file}: {nb} routines expected bare, {nf} expected framed, {len(gone)} expected without a body, {bad} failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
