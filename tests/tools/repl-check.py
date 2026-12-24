#!/usr/bin/env python3
"""Transcripts of the interactive engine: for every TESTDIR/*.in, feed it to TOOL on standard input and compare the
merged output (standard output and diagnostics, in order) with FILE.out.  Every transcript runs with a directory of its
own as TMPDIR, removed afterwards (a transcript's scratch file meets no other run's).  FILE.flags holds a transcript's
own options (--no-gnu among them takes --gnu off: a transcript in PA/68's own dialect, NEST PA68; --pipe gives the session its standard input through a pipe), FILE.env its own environment (NAME=value a line: a number of workers, a mode of the collector, a TMPDIR of its own; $TMPDIR in a value of it or a word of FILE.flags is the run's own directory, and a directory below it that they name is made before the session starts), FILE.status the status the session must end with (X222: posix_exit ends it with the status it gives, n modulo 256; without the file any status below 128 is taken), FILE.left what the session leaves in its TMPDIR (a line '== NAME' for every file and its text, as beside a program: run-check.py).  With --jobs N the transcripts run
N at a time (a session compiles everything again for every input: a transcript of twenty inputs takes ten seconds
and, at the first stage, up to 18 GiB); the verdicts come in the order of the file names whatever the order
in which the transcripts end.  The directory of the last -L of --flags is @RT@ in a transcript's lines.
--drop-env NAME (again for more) leaves a variable of FILE.env out: the stage-1 session (D108) is itself a program the
collector serves, and a transcript's PA68_GC=stress made it collect at every allocation of its own.
Usage: repl-check.py --tool BIN [--flags "..."] [--jobs N] [--drop-env NAME]... [--update] TESTDIR"""
import argparse, difflib, glob, os, re, shutil, subprocess, sys, tempfile, threading
import limited   # (the watcher on the memory in use of the programs this tool starts)
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)
from concurrent.futures import ThreadPoolExecutor

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True); ap.add_argument("--flags", default=""); ap.add_argument("--update", action="store_true"); ap.add_argument("testdir")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--drop-env", action="append", default=[], help="a variable of FILE.env not given to the tool")
    a = ap.parse_args()
    def one(src):
        """a transcript run: the lines to print for it, and whether it failed"""
        base = os.path.splitext(src)[0]
        tmp = tempfile.mkdtemp(prefix="pa68repl.")
        flags = [w.replace("$TMPDIR", tmp) for w in open(base + ".flags").read().split()] if os.path.exists(base + ".flags") else []   # (a transcript's own options, as a program's)
        own = dict(l.split("=", 1) for l in open(base + ".env").read().split()) if os.path.exists(base + ".env") else {}
        own = {k: v.replace("$TMPDIR", tmp) for k, v in own.items() if k not in a.drop_env}
        for p in [x for v in own.values() for x in v.split(":")] + flags:
            if p.startswith(tmp + "/"): os.makedirs(p, exist_ok=True)
        given = a.flags.split() + flags
        if "--no-gnu" in given: given = [f for f in given if f not in ("--gnu", "--no-gnu")]   # (X215c) a transcript in PA/68's own dialect #
        source = {"input": open(src).read()} if "--pipe" in given else {"stdin": open(src)}
        given = [f for f in given if f != "--pipe"]
        want_left = open(base + ".left").read() if os.path.exists(base + ".left") else None
        def text_left(name):
            try: t = open(os.path.join(tmp, name), errors="replace").read()
            except OSError: return "(no such file)\n"
            return t if t == "" or t.endswith("\n") else t + "\n(the last line has no end)\n"
        try:
            p = subprocess.run([a.tool] + given, **source, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600, env={**os.environ, "TMPDIR": tmp, **own})
            left = "".join("== %s\n%s" % (n, text_left(n)) for n in re.findall(r"^== (\S+)$", want_left or "", re.M))
        except subprocess.TimeoutExpired: return [f"FAIL {os.path.basename(src)}: no end after 600 s"], True
        finally: shutil.rmtree(tmp, ignore_errors=True)
        where = [d for f, d in zip(a.flags.split(), a.flags.split()[1:]) if f == "-L"]   # (X256) the directory of the test libraries
        out = p.stdout.replace(os.path.abspath(where[-1]), "@RT@") if where else p.stdout
        want = int(open(base + ".status").read().split()[0]) if os.path.exists(base + ".status") else None
        if want is not None and p.returncode != want and not a.update:
            return [f"FAIL {os.path.basename(src)}: the session ended with status {p.returncode}, not {want}"], True
        if (p.returncode < 0 or p.returncode >= 128) and p.returncode != want:
            return [f"FAIL {os.path.basename(src)}: the tool crashed (status {p.returncode})"], True
        if a.update:
            open(base + ".native.out" if "--native" in given and os.path.exists(base + ".native.out") else base + ".out", "w").write(out); return ["updated " + os.path.basename(src)], False
        # (X215) a transcript whose two session engines differ in a line the specification documents has the compiled one's as
        # NAME.native.out, compared where the tool runs with --native (tests/ffi/sessions/callbacks_left_inside.in)
        golden = base + ".native.out" if "--native" in given and os.path.exists(base + ".native.out") else base + ".out"
        exp = open(golden).read() if os.path.exists(golden) else None
        ok = exp == out and (want_left is None or left == want_left)
        lines = [f"{'PASS' if ok else 'FAIL'} {os.path.basename(src)}"]
        if exp != out: lines += ["   " + l for l in list(difflib.unified_diff((exp or "").splitlines(), out.splitlines(), "expected", "actual", lineterm=""))[:40]]
        elif not ok: lines += ["   " + l for l in list(difflib.unified_diff(want_left.splitlines(), left.splitlines(), "expected in its files", "left there", lineterm=""))[:40]]
        return lines, not ok
    failures = 0
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        for lines, failed in pool.map(one, sorted(glob.glob(os.path.join(a.testdir, "*.in")))):   # (in the order of the names)
            print("\n".join(lines), flush=True); failures += failed
    sys.exit(1 if failures else 0)
if __name__ == "__main__": main()
