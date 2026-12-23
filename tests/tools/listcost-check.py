#!/usr/bin/env python3
"""listcost-check.py --build BUILD [--tree DIR] [--rounds N] [--show]

What the IR listing (X175, D109; doc/ir/listing.md, "The listing") costs a compilation of the bootstrap stage, held
against the same compilation without it.  The listing is made in one pass behind the code: the dump's text of the
routines it shows (whose modes are spelt in full, as the dump spells them), the texts of the units read again with an
index of their lines, and a line for every routine the compilation needs.  Three cases, each run without the switch and
with it, ROUNDS times each (3) in turn: the least of the page faults and of the resident set over the rounds, and for
the time the ratio of the two runs of a round, its median over the rounds (X182: the least time of either kind, taken at
other moments, read 1.63 under a validation's lanes against a bound of 1.5, and passed alone three times of three):

  native      the compiler on itself natively (src/driver/pa68c.a68 with every module, as the fixpoints give it):
              pa68c --native against pa68c --native --ir-listing=FILE (the driver's routines and a line for each of
              the compiler's routines it needs: some thousand lines)
  native-opt  the same with the optimiser
  module      the dump of one module of the compiler with the modules before it (src/ir/opt.a68): pa68ir against
              pa68ir --source, the listing of every routine of the module

The figures of a run are its page faults and its largest resident set as the system counts them for the process
(asked with wait4, as tests/tools/toolcost-check.py does: a tool of the bootstrap stage gives nothing back, so its page
faults are the storage it asked for) and its processor time (user and system).  A case fails where the run with the
listing takes more than its bound times what the run without it takes (BOUNDS: page faults, resident set, processor
time).  The page faults of a run repeat within a part in two thousand; the time scatters by some per cent, and by
more under load: its bound is the loosest.  --show prints the figures."""
import statistics, argparse, ctypes, os, resource, subprocess, sys, tempfile
import limited
from limited import run_limited

# the bounds, from build/validation/x175/m1 (measure1.sh, three rounds, 2026-12-04): the listing added 1.8 % page faults and resident set natively, 1.6 % with the optimiser, 3.6 % to the dump of opt.a68, and 1 to 3 % time
BOUNDS = {
    "native":     (1.04, 1.05, 1.5),
    "native-opt": (1.04, 1.05, 1.5),
    "module":     (1.07, 1.08, 1.5),
}

def measure(out, cmd):
    """the helper: runs cmd without the system's huge pages, its standard output to /dev/null, and writes its page faults,
    largest resident set (KB) and processor time (s)"""
    pid = os.fork()
    if pid == 0:
        try: ctypes.CDLL(None, use_errno=True).prctl(41, 1, 0, 0, 0)   # (PR_SET_THP_DISABLE)
        except Exception: pass
        try:   # (the stack a tool of the stage asks for itself, so that it does not begin a second time)
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK); want = int(os.environ.get("PA68_STACK_KB", "8388608")) * 1024
            if hard == resource.RLIM_INFINITY or hard >= want: resource.setrlimit(resource.RLIMIT_STACK, (want, hard))
        except Exception: pass
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
        os.execv(cmd[0], cmd)
    _, status, usage = os.wait4(pid, 0)
    with open(out, "w") as f: f.write("%d %d %.3f" % (usage.ru_minflt + usage.ru_majflt, usage.ru_maxrss, usage.ru_utime + usage.ru_stime))
    sys.exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)

def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--measure":
        measure(sys.argv[2], sys.argv[3:]); return
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); s0 = os.path.join(os.path.abspath(a.build), "stage0")
    std = subprocess.run(["make", "-s", "print-standard"], cwd=tree, capture_output=True, text=True).stdout.split()
    mods = subprocess.run(["make", "-s", "print-modules"], cwd=tree, capture_output=True, text=True).stdout.split()
    if not mods: print("listcost-check: make print-modules yields no module list"); sys.exit(1)
    def given(ms): return [x for m in ms for x in ("--standard" if m in std else "--prelude", m)]
    all_units = given(mods); before_opt = given(mods[:mods.index("src/ir/opt.a68")])
    bad = 0
    with tempfile.TemporaryDirectory(prefix="listcost-", dir=os.environ.get("TMPDIR")) as tmp:
        cases = [("native", [s0 + "/pa68c", "--native"] + all_units + ["-o", tmp + "/a.s", "src/driver/pa68c.a68"], ["--ir-listing=" + tmp + "/a.lst"]),
                 ("native-opt", [s0 + "/pa68c", "--native", "--opt"] + all_units + ["-o", tmp + "/b.s", "src/driver/pa68c.a68"], ["--ir-listing=" + tmp + "/b.lst"]),
                 ("module", [s0 + "/pa68ir"] + before_opt + ["src/ir/opt.a68"], ["--source"])]
        for key, cmd, switch in cases:
            figures = {False: [], True: []}
            for k in range(a.rounds):
                for listed in (False, True):
                    c = cmd[:1] + (switch if listed else []) + cmd[1:]
                    out = os.path.join(tmp, "m")
                    p = run_limited([sys.executable, os.path.abspath(__file__), "--measure", out] + c, 900, cwd=tree)
                    if p.returncode != 0 or not os.path.exists(out):
                        print("listcost FAIL %s%s: status %s, %s" % (key, " with the listing" if listed else "", p.returncode, p.stderr.strip()[:200])); bad += 1; break
                    figures[listed].append([float(x) for x in open(out).read().split()]); os.remove(out)
            if not figures[False] or not figures[True] or len(figures[True]) < a.rounds: continue
            plain = [min(f[i] for f in figures[False]) for i in range(3)]; listed = [min(f[i] for f in figures[True]) for i in range(3)]
            ratio = [l / p if p else 0 for l, p in zip(listed, plain)]
            # (X182) the time: the ratio of the two runs of a round, side by side under one load, its median over the rounds
            ratio[2] = statistics.median(t / q if q else 0 for t, q in zip((f[2] for f in figures[True]), (f[2] for f in figures[False])))
            line = "%s: %d page faults against %d (%.3f), %d KB against %d (%.3f), %.2f s against %.2f (%.3f)" % (
                key, listed[0], plain[0], ratio[0], listed[1], plain[1], ratio[1], listed[2], plain[2], ratio[2])   # (the times the least, their ratio the median of a round's)
            over = [n for n, r, b in zip(("page faults", "resident set", "time"), ratio, BOUNDS[key]) if r > b]
            if over: print("listcost FAIL " + line + ": beyond the bound of " + ", ".join(over) + " " + str(BOUNDS[key])); bad += 1
            elif a.show: print("listcost " + line)
    print("listcost-check: %d cases, %d beyond their bounds" % (len(cases), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
