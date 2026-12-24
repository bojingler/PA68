#!/usr/bin/env python3
"""The libraries of link pragmats and the C symbols of holes on every engine (spec/foreign_interface.md 7; X235): the
engines that load a library (the reference interpreter, the interactive engine) and those that link it (pa68nrun,
pa68crun) give one outcome and one line for each case.  A library that needs one named after it, or before it; a library
that needs what no library has; the companions of the C library; a library no function of which the program calls (its
constructor runs); the order of the constructors; a library not found, a C symbol of a hole not found (in a routine that
nothing calls too), each told by every engine before anything of the program runs.  The lines differ only in the tool's
name, which is masked, as are the directory of the libraries (@RT@, the last -L of --flags) and the program's directory.

Every FILE.a68 runs on each engine with --flags, FILE.flags before them (words as a shell splits them) (@RT@ the library directory, @RTREL@ the same
relative to the working directory), FILE.env (NAME=value a line, @RT@ the library directory) in its environment (where that names LIBRARY_PATH, the program is given no -L), PA68_WORKERS for each count of
--workers, each in a TMPDIR of its own; its standard
output is compared with FILE.out (none: empty), its standard error with FILE.err (none: empty), its status with
FILE.status (none: 0), and that directory is empty behind the run.  Engines: pa68run, pa68nrun, pa68crun, pa68jrun, pa68i FILE and pa68i --native FILE of --build;
the first three also with --opt; with --stage1 the stage-1 pa68run and pa68i (both modes) in their place.
Usage: libs-check.py --build STAGE0 [--stage1] [--flags "..."] [--workers 1,4] [--jobs N] FILE..."""
import argparse, os, re, shlex, shutil, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited

threading.stack_size(4 << 20)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True, help="the directory of the engines (stage0, or stage1 with --stage1)")
    ap.add_argument("--stage1", action="store_true", help="the build is a stage-1 directory: pa68run and pa68i only")
    ap.add_argument("--flags", default="--standard rt/prelude/standard.a68")
    ap.add_argument("--workers", default="1")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    b = os.path.abspath(a.build)
    flags = a.flags.split()
    dirs = [flags[i + 1] for i, f in enumerate(flags[:-1]) if f == "-L"] + [f[2:] for f in flags if f.startswith("-L") and len(f) > 2]
    rt = os.path.abspath(dirs[-1]) if dirs else ""
    if a.stage1:
        engines = {"pa68run": [b + "/pa68run"], "pa68run --opt": [b + "/pa68run", "--opt"], "pa68i": [b + "/pa68i"], "pa68i --native": [b + "/pa68i", "--native"]}
    else:
        engines = {"pa68run": [b + "/pa68run"], "pa68nrun": [b + "/pa68nrun"], "pa68crun": [b + "/pa68crun"], "pa68jrun": [b + "/pa68jrun"],
                   "pa68i": [b + "/pa68i"], "pa68i --native": [b + "/pa68i", "--native"],
                   "pa68run --opt": [b + "/pa68run", "--opt"], "pa68nrun --opt": [b + "/pa68nrun", "--opt"], "pa68crun --opt": [b + "/pa68crun", "--opt"]}
    def mask(text, path):
        text = text.replace(path, os.path.basename(path))
        if rt: text = text.replace(rt, "@RT@").replace(os.path.relpath(rt), "@RTREL@")
        return re.sub(r"\b(pa68run|pa68i|pa68c|pa68nc|pa68cc|pa68nrun|pa68crun|pa68jrun)\b", "TOOL", text)
    def read(p, default=""):
        return open(p).read() if os.path.exists(p) else default
    def one(job):
        path, eng, w = job
        stem = os.path.splitext(path)[0]
        own = [x.replace("@RTREL@", os.path.relpath(rt) if rt else "").replace("@RT@", rt) for x in shlex.split(read(stem + ".flags"))]
        tmp = tempfile.mkdtemp(prefix="pa68libs."); left = []
        env = dict(os.environ, TMPDIR=tmp, PA68_WORKERS=w)
        env.update(dict(l.replace("@RT@", rt).split("=", 1) for l in read(stem + ".env").split()))
        given = flags
        if re.search(r"^LIBRARY_PATH=", read(stem + ".env"), re.M): given = [f for i, f in enumerate(flags) if not (f.startswith("-L") or (i > 0 and flags[i - 1] == "-L"))]
        if w != "1": env.update(PA68_MEASURE_NS="0", PA68_CHUNK_NS="0")
        try:
            p = run_limited(engines[eng] + own + given + [path], a.timeout, env=env)
            left = sorted(os.listdir(tmp))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        why = []
        if left: why.append("left in TMPDIR: " + " ".join(left[:5]))
        want_rc = int(read(stem + ".status", "0"))
        if p.returncode != want_rc: why.append(f"status {p.returncode}, not {want_rc}")
        out, err = mask(p.stdout, path), mask(p.stderr, path)
        if out != read(stem + ".out"): why.append("the output differs: " + repr(out[:200]))
        if err != read(stem + ".err"): why.append("the diagnostics differ: " + repr(err[:300]))
        return job, why
    jobs = [(f, e, w) for f in a.files for e in engines for w in a.workers.split(",")]   # (a diagnostic names the program as given)
    bad = 0
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        for (path, eng, w), why in pool.map(one, jobs):
            if why:
                bad += 1
                print(f"LIBS FAIL {eng} (workers {w}) on {path}: " + "; ".join(why))
    print(f"libs: {len(a.files)} programs on {len(engines)} engines at workers {a.workers}, {bad} unexpected outcomes")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
