#!/usr/bin/env python3
"""listcost-check.py --counted DIR [--tree DIR] [--show]

What the IR listing (doc/ir/listing.md, "The listing") costs a compilation of the bootstrap stage, held against the
same compilation without it.  The listing is made in one pass behind the code: the dump's text of the
routines it shows (whose modes are spelt in full, as the dump spells them), the texts of the units read again with an
index of their lines, and a line for every routine the compilation needs.  Three cases, each run without the switch and
with it:

  native      the compiler on itself natively (src/driver/pa68c.a68 with every module, as the fixpoints give it):
              pa68c --native against pa68c --native --ir-listing=FILE (the driver's routines and a line for each of
              the compiler's routines it needs: some thousand lines)
  native-opt  the same with the optimiser
  module      the dump of one module of the compiler with the modules before it (src/ir/opt.a68): pa68ir against
              pa68ir --source, the listing of every routine of the module

The figures of a run are its page faults and its largest resident set as the system counts them for the process
(asked with wait4, as tests/tools/toolcost-check.py does: a tool of the bootstrap stage gives nothing back, so its page
faults are the storage it asked for) and its work.  The work is counted, not timed: DIR holds the tools compiled so that
they count the basic blocks of their text they pass, with what they copy or clear through the C library, a block for
every 64 bytes (the Makefile's `counted`, tests/native/blocks.c).  None of the three moves with what runs
beside the check, so each case is run once either way.  A case fails where the run with the listing takes more than its
bound times what the run without it takes (BOUNDS: page faults, resident set, work).  --show prints the figures."""
import argparse, ctypes, os, resource, subprocess, sys, tempfile
import limited
from limited import run_limited

# the bounds (measured: the listing adds 1.7 % of page faults and resident set natively, 1.6 % with the optimiser and 3.3 % to
# the dump of a module; and 0.3 %, 0.4 % and 2.0 % of the work)
BOUNDS = {
    "native":     (1.04, 1.05, 1.10),
    "native-opt": (1.04, 1.05, 1.10),
    "module":     (1.07, 1.08, 1.10),
}

def measure(out, cmd):
    """the helper: runs cmd without the system's huge pages, its standard output to /dev/null, and writes its page faults,
    largest resident set (KB)"""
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
    with open(out, "w") as f: f.write("%d %d" % (usage.ru_minflt + usage.ru_majflt, usage.ru_maxrss))
    sys.exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)

def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--measure":
        measure(sys.argv[2], sys.argv[3:]); return
    ap = argparse.ArgumentParser()
    ap.add_argument("--counted", required=True, help="the directory of the tools of the counted build"); ap.add_argument("--tree", default=".")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); s0 = os.path.abspath(a.counted)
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
            figures = {}
            for listed in (False, True):
                c = cmd[:1] + (switch if listed else []) + cmd[1:]
                out = os.path.join(tmp, "m"); blocks = os.path.join(tmp, "n")
                p = run_limited([sys.executable, os.path.abspath(__file__), "--measure", out] + c, 900, cwd=tree, env=dict(os.environ, PA68_BLOCKS=blocks))
                if p.returncode != 0 or not os.path.exists(out) or not os.path.exists(blocks):
                    print("listcost FAIL %s%s: status %s, %s" % (key, " with the listing" if listed else "", p.returncode, p.stderr.strip()[:200] or "no count was written (are the tools of the counted build?)")); bad += 1; break
                passed, copied = (int(x) for x in open(blocks).read().split())
                figures[listed] = [float(x) for x in open(out).read().split()] + [(passed + copied / 64) / 1e6]; os.remove(out); os.remove(blocks)
            if len(figures) < 2: continue
            plain, listed = figures[False], figures[True]; ratio = [l / p for l, p in zip(listed, plain)]
            line = "%s: %d page faults against %d (%.3f), %d KB against %d (%.3f), %.0f million blocks against %.0f (%.3f)" % (
                key, listed[0], plain[0], ratio[0], listed[1], plain[1], ratio[1], listed[2], plain[2], ratio[2])
            over = [n for n, r, b in zip(("page faults", "resident set", "work"), ratio, BOUNDS[key]) if r > b]
            if over: print("listcost FAIL " + line + ": beyond the bound of " + ", ".join(over) + " " + str(BOUNDS[key])); bad += 1
            elif a.show: print("listcost " + line)
    print("listcost-check: %d cases, %d beyond their bounds" % (len(cases), bad))
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
