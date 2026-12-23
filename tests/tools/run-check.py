#!/usr/bin/env python3
"""Run the reference engine over the execute corpora: every program must exit 0 with nothing
on stderr unless allowlisted; a FILE.out beside a program fixes its standard output.
Files without 'fstropping=upper' get --supper; corpus files get --gnu and the ga68 prelude.  Own programs get --gnu too, unless
their FILE.flags says --no-gnu (a program in PA/68's own dialect, where a bold word may carry digits: NEST PA68).
An allowlist line that begins with '!' names a program that is not run at all: one that does not end on this
implementation (its verdict was ignored anyway, and it held a job until the timeout); the summary counts them.
--no-gnu gives no own program --gnu (the browser's examples, web/examples: as a user runs them).
--slowest N lists the N programs that took longest, so that the timeout's margin can be seen.
Every run has a directory of its own as TMPDIR, removed afterwards: the files a program or a wrapper leaves there
(the executable of a run that timed out, a test's scratch file) meet no other run's and do not pile up.
A FILE.left beside a program fixes what it leaves behind there: a line '== NAME' for every file and the file's text
behind it (what a program wrote into a file it never closed is seen nowhere else); a text whose last line has no
end is followed by the line '(the last line has no end)'.
(W1) --refused FILE names programs that an engine refuses by its configuration (the browser's: tests/web/refused.txt),
a line 'NAME KIND' each: such a program passes where it fails as its kind says (long-real: status 70 and the refusal of
LONG REAL; foreign: 70 and a C function not among the engine's symbols; memory: 71 and the memory exhausted; nesting:
71 and the stack exhausted; machine-file: a file or device of the machine, any failure), and one that runs is said, so
that the list is held to the engine.
Usage: run-check.py --engine BIN --prereq DIR [--flags "..."] [--gnu-prelude F] [--allow FILE] [--refused FILE] [--own FILE...] [--jobs N] [--no-corpus] [--no-gnu] [--slowest N]"""
import argparse, os, re, shutil, signal, subprocess, sys, tempfile, time
import limited   # (the watcher on the memory in use of the programs this tool starts)
from profiles import corpus_flags   # (X155: corpus programs read in the Report profile)
import threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)

def tool_crashed(err):
    """the stage-0 tool (built by ga68) died on its own runtime check, or gcc on an internal error, or the system's assembler
    refused gcc's text (limited.tool_crashed has the cases): not the program's result"""
    return limited.tool_crashed(err)
from concurrent.futures import ThreadPoolExecutor

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--prereq", required=True)
    ap.add_argument("--flags", default=""); ap.add_argument("--allow", default=None)
    ap.add_argument("--gnu-prelude", default=None); ap.add_argument("--own", nargs="*", default=[])
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--no-corpus", action="store_true", help="only the --own programs, not the corpora under --prereq")
    ap.add_argument("--no-gnu", action="store_true", help="the --own programs without --gnu")
    ap.add_argument("--slowest", type=int, default=0, help="list the N programs that took longest")
    ap.add_argument("--refused", default=None, help="programs the engine refuses by its configuration: NAME KIND lines")
    a = ap.parse_args()
    allow = set(); prefixes = []; endless = set()
    if a.allow and os.path.exists(a.allow):
        for l in open(a.allow):
            if l.strip() and not l.startswith("#"):
                w = l.split()[0]
                if w.startswith("!"): w = w[1:]; endless.add(w)   # allowed, and not run
                (prefixes.append(w[:-1]) if w.endswith("*") else allow.add(w))
    def allowed(name): return name in allow or any(name.startswith(p) for p in prefixes)
    kinds = {"long-real": (70, "LONG REAL is not available here"), "foreign": (70, "is not among the symbols of the reference engine"),
             "memory": (71, "out of memory"), "nesting": (71, "the stack is exhausted"), "machine-file": (None, None)}
    refused = {}
    for l in (open(a.refused) if a.refused else []):
        w = l.split("#")[0].split()
        if len(w) >= 2:
            if w[1] not in kinds: sys.exit("run-check: %s: the kind %s of %s is none of %s" % (a.refused, w[1], w[0], " ".join(kinds)))
            refused[w[0]] = w[1]
    def as_refused(name, failed, rc, err):   # None: not refused; else the line that says what is wrong, or ""
        if name not in refused: return None
        status, line = kinds[refused[name]]
        if not failed: return "RUN REFUSED BUT RAN %s (listed as %s: no longer refused)" % (name, refused[name])
        if status is not None and (rc != status or line not in err): return "RUN FAIL %s (refused as %s, but status %s)" % (name, refused[name], rc)
        return ""
    files = list(a.own)
    for root in ([] if a.no_corpus else [os.path.join(a.prereq, "gcc-testsuite", "algol68", "execute"), os.path.join(a.prereq, "a68-mcts", "execute")]):
        for dirpath, _, names in os.walk(root):
            files += [os.path.join(dirpath, n) for n in names if n.endswith(".a68")]
    skipped = sorted(f for f in files if os.path.basename(f) in endless)
    files = sorted(f for f in files if os.path.basename(f) not in endless)
    def one(path):
        head = open(path, errors="replace").read(400)
        stem = path[:-7] if path.endswith(".a68.md") else path[:-4]
        flags = a.flags.split() + ([] if a.no_gnu else ["--gnu"])   # own programs may use the GNU prelude too #
        if a.gnu_prelude: flags += ["--standard", a.gnu_prelude]
        if path.startswith(a.prereq) and "fstropping=upper" not in head: flags.append("--supper")
        if path.startswith(a.prereq): flags += corpus_flags(path)
        if os.path.exists(stem + ".flags"): flags += open(stem + ".flags").read().split()   # own programs: tool options #
        if "--no-gnu" in flags: flags = [f for f in flags if f not in ("--gnu", "--no-gnu")]   # (X215c) a program in PA/68's own dialect: NEST PA68 #
        want_left = open(stem + ".left").read() if os.path.exists(stem + ".left") else None
        left_names = re.findall(r"^== (\S+)$", want_left, re.M) if want_left is not None else []
        def left_in(tmp):
            def text(n):   # a text that does not end its last line is given the end and a line that says so
                try: t = open(os.path.join(tmp, n), errors="replace").read()
                except OSError: return "(no such file)\n"
                return t if t == "" or t.endswith("\n") else t + "\n(the last line has no end)\n"
            return "".join(f"== {n}\n{text(n)}" for n in left_names)
        # the engine runs in its own process group so that a timeout also ends the program a wrapper script started
        def run_once():
            stdin_path = os.path.splitext(path)[0] + ".in"   # a FILE.in beside a program is its standard input
            stdin = open(stdin_path) if os.path.exists(stdin_path) else subprocess.DEVNULL
            tmp = tempfile.mkdtemp(prefix="pa68run.")
            proc = limited.watched(subprocess.Popen([a.engine] + flags + [path], stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True,
                                                    env=dict(os.environ, TMPDIR=tmp)))
            try:
                out, err = proc.communicate(timeout=a.timeout); rc = proc.returncode
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL); proc.communicate()
                rc, out, err = "timeout", "", ""
            why = limited.verdict(proc)
            if why: rc, out, err = "memory", "", why   # (ended by the watcher for the memory it had in use)
            left = left_in(tmp)
            shutil.rmtree(tmp, ignore_errors=True)
            return rc, out, err, left
        t0 = time.time(); rc, out, err, left = run_once(); took[path] = time.time() - t0
        if tool_crashed(err):   # the stage-0 tool itself died (journal 2026-11-07): once more, and the flake is counted, not the program
            flakes.append(f"{path}: {err.strip().splitlines()[0][:120]}")
            rc, out, err, left = run_once()
        expected = None
        if os.path.exists(stem + ".out"): expected = open(stem + ".out").read()
        # a failing program fixes its status in .status and its diagnostics in .diag (positions relative to the file name)
        want_rc = int(open(stem + ".status").read()) if os.path.exists(stem + ".status") else 0
        want_err = open(stem + ".diag").read() if os.path.exists(stem + ".diag") else None
        err_cmp = err.replace(path, os.path.basename(path))
        # a position inside a prelude is compared by the file alone: the generated prelude's lines move with every change to it
        err_cmp = re.sub(r"\S*/prelude/(\w+\.a68):\d+:\d+", r"\1", err_cmp)
        # (X170c) and one inside a module of the library likewise (a failure the library's loop raises where a kernel declined)
        err_cmp = re.sub(r"[^\s@]*/lib/(\w+\.a68):\d+:\d+", r"\1", err_cmp)
        bad_err = (err_cmp != want_err) if want_err is not None else any(": warning " not in l for l in err.splitlines())
        bad_left = want_left is not None and left != want_left
        failed = rc != want_rc or bad_err or (expected is not None and out != expected) or bad_left
        return path, failed, rc, err, out, expected, bad_left
    bad = 0; flakes = []; took = {}; nrefused = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for path, failed, rc, err, out, expected, bad_left in ex.map(one, files):
            why = as_refused(os.path.basename(path), failed, rc, err)
            if why is not None:
                if why: bad += 1; print(why + "\n" + "\n".join("   " + l for l in err.splitlines()[:2]))
                else: nrefused += 1
                continue
            if failed and not allowed(os.path.basename(path)):
                bad += 1
                lines = [l for l in err.splitlines() if ": warning " not in l][:3]
                extra = f"   status {rc}" if rc != 0 else ""
                if expected is not None and out != expected: lines.append("   output differs from the .out file")
                if bad_left: lines.append("   the files left behind differ from the .left file")
                print(f"RUN FAIL {path}\n" + "\n".join("   " + l for l in lines) + ("\n" + extra if extra else ""))
    for f in flakes: print("FLAKE (stage-0 tool crashed, rerun clean) " + f)
    if flakes: print(f"flakes: {len(flakes)} stage-0 tool crashes rerun")
    for path in sorted(took, key=took.get, reverse=True)[:a.slowest]: print(f"slow: {took[path]:6.1f} s  {path}")
    print(f"run: {len(files)} programs, {bad} unexpected failures" + (f" ({len(skipped)} not run: endless by the allowlist)" if skipped else "")
          + (f", {nrefused} refused by the engine as listed" if a.refused else ""))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
