#!/usr/bin/env python3
"""Which programs link the layer of devices (X172b).  The layer's object (pa68vec.o in libpa68rt.a) comes into a program
only through the header of a table of sites, which names `pa_vec_layer`: a program with vector generators has the
table, a program without has none.  The flag `pa_vec_on` that every generator's path asks is defined in the pool's
object, which every program links on both paths, and the native helpers name `pa_x_vec_d` weakly.  So a program that
writes no VEC links nothing of the layer, natively and through C; where that slipped (the flag defined beside the layer),
every native program linked the layer and its place moved the runtime's code behind it.  No run shows which objects a
program links: the executables are read with nm.  Each program WITHOUT must define none of the layer's symbols
(`pa_vec_layer`, `pa_x_vec_d`, `pa_x_vec_c`; a weak reference that stays undefined is no definition) and must define
`pa_vec_on`; each program WITH must define all of them.
Usage: veclink-check.py --nc "PA68NC ..." --cc "PA68CC ..." [--nm NM] --without FILE... --with FILE..."""
import argparse, os, sys, tempfile
from limited import run_limited

LAYER = ("pa_vec_layer", "pa_x_vec_d", "pa_x_vec_c", "pa_vec_opencl_backend", "pa_vec_cuda_backend")   # (X176a: the backends come in with the layer only)

def defined(nm, exe):
    """the symbols an executable defines (a weak reference that is not defined has the type w or v and no address)"""
    p = run_limited([nm, exe], 120)
    if p.returncode != 0: return None
    out = set()
    for line in p.stdout.split("\n"):
        f = line.split()
        if len(f) == 3 and f[1] not in ("U", "w", "v"): out.add(f[2])
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--cc", required=True); ap.add_argument("--nm", default="nm")
    ap.add_argument("--without", nargs="+", required=True); ap.add_argument("--with", dest="with_", nargs="+", required=True)
    a = ap.parse_args()
    bad = 0; n = 0
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
        for kind, files in (("without", a.without), ("with", a.with_)):
            for f in files:
                for engine, wrapper in (("native", a.nc), ("C", a.cc)):
                    exe = os.path.join(d, "%s.%s.%s" % (os.path.basename(f), kind, engine))
                    p = run_limited(wrapper.split() + [f, "-o", exe], 600)
                    if p.returncode != 0:
                        print("veclink: %s (%s): the compilation failed: %s" % (f, engine, (p.stderr or "")[-300:])); bad += 1; continue
                    syms = defined(a.nm, exe)
                    if syms is None: print("veclink: %s (%s): nm cannot read %s" % (f, engine, exe)); bad += 1; continue
                    n += 1
                    has = [s for s in LAYER if s in syms]
                    if "pa_vec_on" not in syms: print("veclink: %s (%s): pa_vec_on is not defined" % (f, engine)); bad += 1
                    if kind == "without" and has: print("veclink: %s (%s) writes no VEC and links the layer: %s" % (f, engine, " ".join(has))); bad += 1
                    if kind == "with" and len(has) != len(LAYER): print("veclink: %s (%s) writes VEC and lacks %s" % (f, engine, " ".join(s for s in LAYER if s not in syms))); bad += 1
    print("veclink: %d executables read, natively and through C; %d wrong" % (n, bad))
    return 1 if bad else 0

sys.exit(main())
