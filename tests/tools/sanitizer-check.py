#!/usr/bin/env python3
"""sanitizer-check.py --build S0 --tool PTXKERNELS [--cuda DIR] [--self-test]: compute-sanitizer over the CUDA backend's kernels on the
device (X199, D113; in check-vec-device: on demand and in the nightly, never in a validation).

PTXKERNELS (tests/native/ptxkernels.c) launches every kernel of the runtime's PTX as the backend launches it, over buffers
of exactly the elements each launch may touch (an operand's and the result's [from, to) as an allocation of to - from
elements, the tree's input, scratch and root likewise), on shapes from one element to more than one grid.  Here it runs
under the CUDA Toolkit's compute-sanitizer (--cuda DIR: DIR/bin alone; else $CUDA_HOME/bin, /usr/local/cuda/bin, the PATH):

  - memcheck over every kernel and shape: every access of a kernel lies within its buffers (no error);
  - racecheck and synccheck over the trees (their nodes' levels in shared memory, a bar.sync between each level's reads
    and writes), on shapes up to 64 Ki elements: no hazard, no barrier out of step;
  - its own proof: the tree with the barrier between a level's reads and its writes taken out must give racecheck its
    hazards (every run); and with --self-test, a read one element beyond (pa_real_1's first operand read at the next
    element over [0, 1000), whose 8000 bytes leave 192 of slack behind the allocation, so the read lies in the slack)
    must be refused by memcheck as out of bounds in pa_real_1.  The planted texts are run only under the sanitizer
    (PTXKERNELS refuses a text of a file elsewhere).

memcheck ends a kernel it finds out of bounds with a trap, which the kernel's log records as an Xid 43 naming the process
(so the read beyond is planted on request only: the nightly's log stays clean): every new line of the UVM driver or of
Xid in the kernel's log (journalctl -k) is read before and after, and the only new lines allowed are Xid 43 of the
planted run's process; any other is "STOP": no GPU use until it is read (the GPU rules).  A UVM line in the log before the run refuses the run.  "not tried" where the toolkit or a device is absent.
The layer's own programs under memcheck are vecdriver-check.py's (--sanitizer)."""
import argparse, glob, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

def sanitizer(given):
    for d in [given] if given else ([os.environ["CUDA_HOME"]] if os.environ.get("CUDA_HOME") else []) + ["/usr/local/cuda"]:
        p = os.path.join(d, "bin", "compute-sanitizer")
        if os.access(p, os.X_OK): return p
    return None if given else shutil.which("compute-sanitizer")

def kernel_lines():
    p = subprocess.run(["journalctl", "-k", "-b", "0", "--no-pager"], capture_output=True, text=True)
    return [l for l in p.stdout.splitlines() if re.search(r"uvm|xid", l, re.I)]

def summary(logs):   # the errors a sanitizer's logs count, and its first lines of an error
    text = "".join(open(l, errors="replace").read() for l in logs)
    m = re.findall(r"(?:ERROR|RACECHECK) SUMMARY: (\d+) (?:errors|hazards)", text)
    first = [l for l in text.splitlines() if re.match(r"=========\s+\S", l) and "COMPUTE-SANITIZER" not in l and "SUMMARY" not in l][:4]
    return (sum(int(x) for x in m) if m else None), first, text

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--tool", required=True); ap.add_argument("--cuda", default="")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    cs = sanitizer(a.cuda)
    if not cs: print("sanitizer-check: not tried (no CUDA Toolkit: compute-sanitizer)"); return 0
    q = run_limited([os.path.join(os.path.abspath(a.build), "pa68devices"), "cuda"], 120)
    if not re.search(r"^uuid = ", q.stdout, re.M): print("sanitizer-check: not tried (no CUDA device)"); return 0
    before = kernel_lines()
    if any(re.search(r"uvm", l, re.I) for l in before): print("SANITIZER FAIL: lines of the UVM driver in the kernel's log before the run: not run (the GPU rules)"); return 1
    work = tempfile.mkdtemp(prefix="sanitizer-check.", dir=os.environ.get("TMPDIR"))
    bad, planted_pids = [], []
    def run(tag, tool, args, limit=1800):   # (a log a process; PTXKERNELS says its number, which the kernel's log names)
        p = run_limited([cs, "--tool", tool, "--log-file", os.path.join(work, tag + ".%p.log")] + ([] if tool == "racecheck" else ["--error-exitcode", "9"])
                        + [a.tool, "bounds"] + args, limit)
        logs = sorted(glob.glob(os.path.join(work, tag + ".*.log")))
        n, first, text = summary(logs)
        return p, n, first, text, re.findall(r"ptxkernels: process (\d+)", p.stdout)
    try:
        dump = subprocess.run([a.tool, "dump"], capture_output=True, text=True, timeout=60).stdout
        for tag, tool, args in (("memcheck", "memcheck", []), ("racecheck", "racecheck", ["--only", "pa_tree_", "--small"]),
                                ("synccheck", "synccheck", ["--only", "pa_tree_", "--small"])):
            p, n, first, _, _ = run(tag, tool, args)
            launches = re.search(r"(\d+) launches", p.stdout)
            if p.returncode != 0 or n != 0:
                bad.append("%s: status %s, %s errors: %s %s" % (tag, p.returncode, n, " | ".join(first), p.stderr.strip()[-200:]))
            print("sanitizer-check: %s over %s: %s launches, %s errors" % (tag, "every kernel" if not args else "the trees", launches.group(1) if launches else "?", n))
        # its own proof: a read one element beyond (memcheck), a barrier taken out (racecheck)
        beyond = os.path.join(work, "beyond.ptx"); race = os.path.join(work, "race.ptx")
        old = "add.u64 %rd11, %rd1, %rd10; ld.global.f64 %fd2, [%rd11];"
        k1, k2 = dump.index(".entry pa_real_1("), dump.index(".entry pa_real_2(")
        i = dump.index(old, k1)
        if not i < k2: bad.append("the self-test: pa_real_1's first operand's read is not where it was")
        open(beyond, "w").write(dump[:i] + "add.u64 %rd11, %rd1, %rd10; ld.global.f64 %fd2, [%rd11+8];" + dump[i + len(old):])
        t1, t2 = dump.index(".entry pa_tree_real("), dump.index(".entry pa_tree_int(")
        mid = " @%p5 ld.shared.f64 %fd2, [%rd16]; @%p5 ld.shared.f64 %fd4, [%rd16+8];\n bar.sync 0;\n"
        j = dump.find(mid, t1)
        if not (0 <= j < t2): bad.append("the self-test: the tree's barrier between a level's reads and writes is not where it was")
        else: open(race, "w").write(dump[:j] + mid.replace(" bar.sync 0;\n", "") + dump[j + len(mid):])
        if a.self_test:
            p, n, first, text, pids = run("planted-memcheck", "memcheck", ["--only", "pa_real_1", "--range", "0,1000", beyond], 600)
            planted_pids += pids
            if not (n and re.search(r"Invalid __global__ read of size 8 bytes", text) and re.search(r"at pa_real_1\+", text) and re.search(r"out of bounds", text)):
                bad.append("the self-test: memcheck did not refuse a read one element beyond in pa_real_1 (status %s, %s errors)" % (p.returncode, n))
            else: print("sanitizer-check: the self-test: memcheck refuses a read one element beyond in pa_real_1 (%s)" % " ".join(l.strip("= ") for l in first[:3]))
        if os.path.exists(race):
            p, n, first, text, _ = run("planted-racecheck", "racecheck", ["--only", "pa_tree_real", "--small", race], 900)
            if not n: bad.append("the self-test: racecheck found no hazard with the tree's barrier taken out (status %s)" % p.returncode)
            else: print("sanitizer-check: the self-test: racecheck finds %d hazards with the tree's barrier taken out" % n)
    finally:
        after = kernel_lines()
        new = [l for l in after if l not in before]
        stray = [l for l in new if not any(re.search(r"Xid \(PCI:[^)]*\): 43, pid=%s, " % pid, l) for pid in planted_pids)]
        if stray: bad.append("STOP: new lines in the kernel's log that no planted run explains (no GPU use until they are read): " + " | ".join(stray))
        elif new: print("sanitizer-check: the kernel's log: %d new line(s), Xid 43 of the planted run (memcheck's trap)" % len(new))
        if not bad: shutil.rmtree(work, ignore_errors=True)
        else: print("sanitizer-check: the logs are kept in %s" % work)
    for b in bad: print("SANITIZER FAIL: " + b)
    return 1 if bad else 0

sys.exit(main())
