#!/usr/bin/env python3
"""matrix.py: the validation matrix in one run, with a report (WP V, plan/v_design.md, doc/validation.md).

Runs the steps of the matrix one after another (each step is parallel inside): the check suites of `make check` (read
from the Makefile's check target so that the list stays in step), the longer differentials over the corpora, the worker
matrix, the MPFR comparison, both fixpoints (which build the stage-1 compilers), the determinism suite on the stage-1
interpreter, the timing judge of separate compilation (check-septime), the configurations of the builds for the lower
levels (X170b, D105: x86-64-v3 and the x86-64 baseline, each into BUILD/<level> with PA68_MARCH, its scan for
instructions beyond its level and its start check by check-level, its whole check with the halves side by side), and the
generated programs of the three profiles
with a seed taken from the date across every engine, the optimiser, the worker counts and the oracles. Every step's
output goes to OUT/<date>/<step>.log; the report
OUT/<date>.md holds one table (step, status, summary, time), the versions involved and the tail of every failing log,
and `latest.md` points at the newest report. Exit status 1 when a step failed.
Usage: matrix.py [--out DIR] [--date YYYY-MM-DD] [--only STEP,...] [--skip STEP,...] [--count N] [--seed N] [--timeout S]
The steps' names are those of the make targets, plus fuzz-report, fuzz-pa68, fuzz-ga68 and fuzz-vec (fuzz-ffi, fuzz-mod and fuzz-modlife are targets
themselves)."""
import argparse, datetime, os, re, shutil, signal, subprocess, sys, time
# no memory watch: this tool starts whole checks, and the tools of a check watch the programs they start (limited.py)

SUMMARY = [re.compile(p) for p in (r"^run: .*", r"^corpus: .*", r"^fixpoint: .*", r"^fuzz: .*", r"^math: .*", r"^golden.*", r"^opt: .*",
                                    r"^\d+ programs.*", r"^PASS .*fixpoint.*", r"^style: .*", r"^purity: .*", r"^dispatch: .*", r"^gc: .*", r"^dwarf: .*", r"^repl: .*", r"^jit: .*", r"^ffi-gen: .*", r"^ffi: .*",
                                    r"^mod-gen: .*", r"^mod-life: .*", r"^rerun: .*", r"^septime-check: .*", r"^floor: .*", r"^vecdriver: .*", r"^vecfuzz: .*", r"^qualify: .*")]   # (V12: the generators of module programs and the rerun check)
EXTRA = ["check-math", "check-workers", "check-diff-engines", "check-diff-native", "check-opt-corpus", "check-native-corpus",
         "check-jit-corpus", "check-fixpoint", "check-fixpoint-c", "check-fp-stage1",
         "check-septime",   # (M3, D99: the timing judge of separate compilation, about an hour)
         "check-vec-device",   # (X176: the layer's backends on the machine's devices; "not tried" where none attaches)
         "check-vec-sweep", "check-vec-kth"]   # (V10: the simulated devices and the stand-ins beyond check-vec)

def check_targets(makefile):
    """the sub-targets of the Makefile's check target; a prerequisite written $(NAME) stands for the list `NAME := ...` gives"""
    lines = open(makefile).read().split("\n"); lists = {}
    for line in lines:
        m = re.match(r"^([A-Z_]+) *:= *(.*)$", line)
        if m: lists[m.group(1)] = m.group(2).split()
    for line in lines:
        if line.startswith("check:"):
            found = []
            for word in line.split(":", 1)[1].split():
                m = re.match(r"^\$\(([A-Z_]+)\)$", word)
                found += lists.get(m.group(1), []) if m else [word]
            return found
    return []

def summarise(text):
    """the last line of each summary kind found in a log"""
    found = {}
    for line in text.split("\n"):
        line = line.strip()
        for i, p in enumerate(SUMMARY):
            if p.match(line): found[i] = line
    told = not_had(text)
    return "; ".join([found[i] for i in sorted(found)] + (["%d figures not had" % len(told)] if told else [])) or "-"

def not_had(text):
    """(X253) the lines of the checks for figures that could not be had on the machine as it was: neither passes nor failures of
    the code, so the report counts and shows them (tests/tools/steps.py, timed.py)"""
    return [line.strip() for line in text.split("\n") if line.startswith("NOT HAD ")]

last_group = [0]   # (X137) the process group of the last step: the self-test asks after it

def run_step(name, cmd, logdir, timeout):
    """(status, summary, seconds) of one step, its output in logdir/name.log.  (X137) The step runs in a session of its
    own, and at its time limit the whole group is ended, not only the step's first process: the nightly of 2026-11-22
    ended make at its limit, and the checker below it ran on with its programs"""
    log = os.path.join(logdir, name + ".log"); t0 = time.time()
    with open(log, "w") as f:
        f.write("$ " + " ".join(cmd) + "\n"); f.flush()
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        last_group[0] = p.pid
        try:
            p.wait(timeout=timeout)
            status = "ok" if p.returncode == 0 else "FAIL (exit %d)" % p.returncode
        except subprocess.TimeoutExpired:
            end_group(p)
            status = "FAIL (timeout)"
    text = open(log, errors="replace").read()
    return status, summarise(text), time.time() - t0, log

def end_group(p):
    """the process group of p ended: TERM, then KILL behind ten seconds, and p waited for"""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, sig)
        except ProcessLookupError: return
        try: p.wait(timeout=10)
        except subprocess.TimeoutExpired: pass
        time.sleep(0.2)
        try: os.killpg(p.pid, 0)
        except ProcessLookupError: return

def self_test():
    """(X137) a step that leaves children behind is ended whole at its limit: no process of its group lives after it"""
    import tempfile
    d = tempfile.mkdtemp(prefix="matrix-self-")
    status, _, secs, log = run_step("group", ["bash", "-c", "sleep 300 & sleep 300 & wait"], d, 2)
    try: os.killpg(last_group[0], 0); alive = True
    except ProcessLookupError: alive = False
    shutil.rmtree(d, ignore_errors=True)
    ok = status == "FAIL (timeout)" and secs < 30 and not alive
    print("matrix: a step that leaves children behind, ended at its limit: %s (%s, %.1f s%s)" % ("ok" if ok else "FAIL", status, secs, "; its group lives on" if alive else ""))
    said = summarise("run: 3 programs\nNOT HAD startcost: no single step\nrun: 4 programs\n") == "run: 4 programs; 1 figures not had" and summarise("run: 4 programs") == "run: 4 programs"
    print("matrix: a figure that could not be had is counted in a step's summary: %s" % ("ok" if said else "FAIL"))
    return 0 if ok and said else 1

def versions(repo):
    def out(cmd):
        try: return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip().split("\n")[0]
        except Exception: return "-"
    a68g = os.path.join(repo, "..", "tmp", "a68g", "bin", "a68g")
    return [("commit", out(["git", "-C", repo, "rev-parse", "--short", "HEAD"]) + (" (modified)" if out(["git", "-C", repo, "status", "--short"]) else "")),
            ("ga68", out(["ga68", "--version"])), ("a68g", out([a68g, "--version"]) if os.path.exists(a68g) else "absent"),
            ("machine", out(["uname", "-m"]) + ", " + out(["nproc"]) + " processors")]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="the report directory (default: ../build/nightly next to the repository)")
    ap.add_argument("--date", default=datetime.date.today().isoformat()); ap.add_argument("--only"); ap.add_argument("--skip", default="")
    ap.add_argument("--count", type=int, default=300, help="generated programs per profile"); ap.add_argument("--seed", type=int)
    ap.add_argument("--timeout", type=float, default=7200.0, help="seconds per step")
    ap.add_argument("--self-test", action="store_true", help="only show that a step is ended with its whole group at its limit (X137)")
    ap.add_argument("--build", default=None, help="the build directory (make's O; default: the Makefile's, ../build)")
    a = ap.parse_args()
    if a.self_test: sys.exit(self_test())
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    out = os.path.abspath(a.out or os.path.join(repo, "..", "build", "nightly")); logdir = os.path.join(out, a.date); os.makedirs(logdir, exist_ok=True)
    seed = a.seed if a.seed is not None else int(a.date.replace("-", "")) % 100000
    make = ["make", "-C", repo] + (["O=" + os.path.abspath(a.build)] if a.build else [])   # (a worktree's matrix into its own build)
    steps = [("stage0", make + ["-j8", "stage0", "runtime"])]
    targets = check_targets(os.path.join(repo, "Makefile"))
    if not targets: sys.exit("matrix: the Makefile's check target names no targets")   # (a matrix without the check's suites would pass as one)
    steps += [(t, make + [t]) for t in targets]
    steps += [(t, make + [t]) for t in EXTRA]
    fuzz_out = lambda prof: os.path.join(logdir, "fuzz-" + prof)
    steps += [("fuzz-" + prof, make + ["fuzz", "SEED=%d" % (seed + k), "COUNT=%d" % a.count, "PROFILE=" + prof, "FUZZ_OUT=" + fuzz_out(prof)])
              for k, prof in enumerate(["report", "pa68", "ga68"])]
    # generated calls of C functions (tests/tools/ffi-gen.py): as many seeds as generated programs of a profile
    steps += [("fuzz-ffi", make + ["fuzz-ffi", "SEED=%d" % (seed + 3), "COUNT=%d" % a.count, "FUZZ_OUT=" + os.path.join(logdir, "fuzz-ffi")])]
    # generated programs with modules against their model (tests/tools/mod-gen.py)
    steps += [("fuzz-mod", make + ["fuzz-mod", "SEED=%d" % (seed + 4), "COUNT=%d" % a.count, "FUZZ_OUT=" + os.path.join(logdir, "fuzz-mod")])]
    # (X252) what modules publicize, whole and apart, against the generator's model (tests/tools/publics-gen.py)
    steps += [("fuzz-publics", make + ["fuzz-publics", "SEED=%d" % (seed + 6), "COUNT=%d" % a.count, "FUZZ_OUT=" + os.path.join(logdir, "fuzz-publics")])]
    # (X275) units where a PURE PROC is required, against the generator's model (tests/tools/qualify-gen.py): a case is a line, not a program
    steps += [("fuzz-qualify", make + ["fuzz-qualify", "SEED=%d" % (seed + 8), "COUNT=%d" % (20 * a.count)])]
    # (V7e) programs whose DPAR FOR bodies run on devices, against the reference interpreter (tests/tools/vecfuzz-check.py): on the
    # simulated devices and the stand-ins for the drivers alone.  Nothing generated runs on the machine's own devices unattended
    steps += [("fuzz-vec", make + ["fuzz", "SEED=%d" % (seed + 7), "COUNT=%d" % a.count, "PROFILE=vec", "VECFUZZ_ALL=1", "FUZZ_OUT=" + fuzz_out("vec")])]
    # (V12) every lifetime program of modules (tests/tools/mod-life.py: a set of 1484, not drawn) on six engines
    steps += [("fuzz-modlife", make + ["fuzz-modlife", "SEED=%d" % (seed + 5), "COUNT=0", "FUZZ_OUT=" + os.path.join(logdir, "fuzz-modlife")])]
    # (X170b, D105) the builds for the lower levels, x86-64-v3 and the x86-64 baseline, each in BUILD/<level>: made, scanned
    # (check-level at its level: no instruction beyond it, the start check passing it), and checked whole with the two
    # halves side by side as plan/scripts/check.sh runs them (logs <level>-check-one.log, <level>-check-two.log); about
    # sixteen minutes each (a whole check of the baseline build took 826 s).  Programs run here say nothing of an older
    # processor: the scan is the judge of the level
    for level in ("x86-64-v3", "x86-64"):
        base = os.path.join(os.path.abspath(a.build) if a.build else os.path.join(repo, "..", "build"), level)
        bmake = ["make", "-C", repo, "O=" + base, "PA68_MARCH=" + level]
        halflogs = [os.path.join(logdir, "%s-%s.log" % (level, h)) for h in ("check-one", "check-two")]
        halves = "".join("(%s -k %s > %s 2>&1; echo '%s: status '$?) & " % (" ".join(bmake), h, log, h)
                         for h, log in zip(("check-one", "check-two"), halflogs))
        steps += [(level + "-build", bmake + ["-j8", "stage0", "runtime"]), (level + "-scan", bmake + ["check-level"]),
                  (level + "-check", ["bash", "-c", halves + "wait; grep -h -E '^(run|golden|gc|style|corpus|fuzz): |^NOT HAD ' %s %s | tail -n 20; "
                                      "! grep -h -F 'make: ***' %s %s" % tuple(halflogs * 2)])]
    only = set(a.only.split(",")) if a.only else None; skip = set(a.skip.split(",")) if a.skip else set()
    steps = [(n, c) for n, c in steps if (only is None or n in only) and n not in skip]
    rows = []; failed = []; untold = []
    print("matrix %s: %d steps, logs in %s" % (a.date, len(steps), logdir), flush=True)
    for name, cmd in steps:
        status, summary, secs, log = run_step(name, cmd, logdir, a.timeout)
        rows.append((name, status, summary, secs)); print("%-22s %-16s %7.0f s  %s" % (name, status, secs, summary), flush=True)
        if status != "ok": failed.append((name, log))
        with open(log, errors="replace") as f: untold += [(name, line) for line in not_had(f.read())]
    report = os.path.join(out, a.date + ".md")
    with open(report, "w") as f:
        f.write("# PA/68 validation matrix, %s\n\n" % a.date)
        f.write("%d steps, %d failed, %.0f minutes.\n\n" % (len(rows), len(failed), sum(r[3] for r in rows) / 60))
        f.write("| Step | Status | Summary | Time |\n|---|---|---|---|\n")
        for name, status, summary, secs in rows: f.write("| %s | %s | %s | %.0f s |\n" % (name, status, summary.replace("|", "/"), secs))
        f.write("\n## Versions\n\n" + "".join("- %s: %s\n" % v for v in versions(repo)))
        f.write("\nGenerated programs: seed %d (report), %d (pa68), %d (ga68), %d (calls of C functions), %d (bodies on devices), %d each; disagreements, if any, under `%s/fuzz-<profile>/`.\n" % (seed, seed + 1, seed + 2, seed + 3, seed + 7, a.count, logdir))
        if untold: f.write("\n## Figures not had\n\n" + "".join("- %s: %s\n" % x for x in untold))
        if failed:
            f.write("\n## Failures\n")
            for name, log in failed:
                tail = open(log, errors="replace").read().split("\n")[-40:]
                f.write("\n### %s\n\n```\n%s\n```\n" % (name, "\n".join(tail)))
    shutil.copyfile(report, os.path.join(out, "latest.md"))
    print("report: %s (%d failed, %d figures not had)" % (report, len(failed), len(untold)))
    sys.exit(1 if failed else 0)

if __name__ == "__main__": main()
