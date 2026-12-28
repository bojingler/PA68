#!/usr/bin/env python3
"""losses-check.py --build STAGE0 --cuda DIR --opencl DIR [--jobs N] [--most K] PROGRAM.a68: a device lost at every moment, and a kernel that ends the context at every moment.

PROGRAM (tests/vec/losses/losses.a68) gives a device its work in each way there is; the drivers' stand-ins in DIR lose the device behind
the N-th call of the driver (lost_after:N), for every N up to the number of the calls that the work makes (of a way that makes more than K,
for K of them, one as far from the next as another, and the last ones).  Whatever the moment:
  a run that ends with 0 has the host's output;
  another ends with 71 and says that a device was lost;
  none ends otherwise, and none hangs;
  and where a call of the driver has told of the loss, whichever call it was, the device is set aside, or the run has ended: the question that the
  end of a program asks is the net beneath, and no computation leaves to it a loss that it was told of.
OpenCL's devices compute in memory of their own alone, and so does a program compiled through C: nothing of the program's lies there, and every run
ends with 0.
The same with a kernel that has ended the context (failed_after:N): every later call says so and nothing in shared memory is lost, so every run ends with 0 and
the host's output, and the device is set aside at whichever call told it.
And each word by which a driver tells the one or the other (WORDS, by the class that rt/c/pa68vec_cuda.c gives it), at a moment that tells the two apart."""
import argparse, os, re, shutil, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

ALWAYS, CHOSEN = "attach=wait,offload=always,min_shared=0,return=0", "attach=wait,min_shared=0,return=0"
# name, WORK, the library, the tuning, the budget, workers, the stand-in's words, whether anything of the program's may lie with the device alone, how it is compiled
WAYS = [("operations where the rows lie", "rows", "cuda", ALWAYS, "64M", 1, "", True, "native"), ("operations in pieces", "rows", "cuda", ALWAYS, "700K", 1, "", True, "native"),
        ("operations divided with the host", "rows", "cuda", ALWAYS + ",split=0.5", "64M", 4, "", True, "native"), ("results sent home at once", "rows", "cuda", ALWAYS + ",return=1G", "64M", 1, "", True, "native"),
        ("sums", "sum", "cuda", ALWAYS, "64M", 1, "", True, "native"), ("loops where the rows lie", "loop", "cuda", ALWAYS, "64M", 1, "", True, "native"), ("iterations given back", "marks", "cuda", ALWAYS, "64M", 1, "", True, "native"),
        ("loops by copies", "heap", "cuda", ALWAYS, "64M", 1, "", True, "native"), ("tasks beside", "tasks", "cuda", ALWAYS, "64M", 4, "", True, "native"),
        ("loops divided between two devices", "loop", "cuda", ALWAYS + ",loops=divided", "64M", 1, "two_devices", True, "native"), ("the second of two devices", "loop", "cuda", ALWAYS + ",loops=divided", "64M", 1, "two_devices,lost_device:1", True, "native"),
        ("operations by the model's choice", "rows", "cuda", CHOSEN, "64M", 4, "", True, "native"), ("loops by the model's choice", "loop", "cuda", CHOSEN, "64M", 4, "", True, "native"),
        ("operations, optimised", "rows", "cuda", ALWAYS, "64M", 1, "", True, "opt"), ("loops, optimised", "loop", "cuda", ALWAYS, "64M", 1, "", True, "opt"), ("tasks beside, optimised", "tasks", "cuda", ALWAYS, "64M", 4, "", True, "opt"),
        ("operations looked at again", "rows", "cuda,verify", ALWAYS, "64M", 1, "", True, "native"), ("loops looked at again", "marks", "cuda,verify", ALWAYS, "64M", 1, "", True, "native"),
        ("tasks beside, looked at again", "tasks", "cuda,verify", ALWAYS, "64M", 4, "", True, "native"),
        ("operations by copies", "rows", "opencl", ALWAYS, "64M", 1, "", False, "native"), ("sums by copies", "sum", "opencl", ALWAYS, "64M", 1, "", False, "native"), ("loops of OpenCL C", "loop", "opencl", ALWAYS, "64M", 1, "", False, "native"),
        ("operations through C", "rows", "cuda", ALWAYS, "64M", 1, "", False, "c"), ("sums through C", "sum", "opencl", ALWAYS, "64M", 1, "", False, "c")]
TELLS = {"cuda": ({46, 214, 220, 226, 709, 710, 810, 911}, {700, 702, 714, 715, 716, 717, 718, 719, 721}, {4, 201, 304, 806, 807, 999}), "opencl": ({-2, -1121}, set(), set())}   # a loss; a kernel's doing; a failure of the call

def main():
    p = argparse.ArgumentParser(); p.add_argument("--build", required=True); p.add_argument("--cuda", required=True); p.add_argument("--opencl", required=True); p.add_argument("--jobs", type=int, default=8)
    p.add_argument("--most", type=int, default=120); p.add_argument("--only"); p.add_argument("program"); a = p.parse_args()
    s0 = os.path.abspath(a.build); libs = {"cuda": os.path.abspath(a.cuda), "opencl": os.path.abspath(a.opencl)}; failures = []
    for lib, name in (("cuda", "libcuda.so.1"), ("opencl", "libOpenCL.so.1")):   # (no run without the stand-ins, and a real driver would show no device: a loss is no test for one)
        if not os.path.exists(os.path.join(libs[lib], name)): print("losses: there is no stand-in %s" % os.path.join(libs[lib], name)); return 1
    d = tempfile.mkdtemp(prefix="losses-check.", dir=os.environ.get("TMPDIR"))
    base = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}; fast = os.path.join(d, "fast")
    base.update(CUDA_VISIBLE_DEVICES="-1", LD_LIBRARY_PATH=libs["cuda"] + ":" + libs["opencl"],  PA68_DEVICES=os.path.join(s0, "pa68devices"), PA68_MEASURE_NS="1", PA68_CHUNK_NS="1", PA68_VEC_VERBOSE="1", TMPDIR=d, XDG_CACHE_HOME=os.path.join(d, "kept"))
    ways = [w for w in WAYS if not a.only or re.search(a.only, w[0])]
    if not ways: p.error("--only: no way's name matches %r" % a.only)
    def make(how):
        c = run_limited([os.path.join(s0, "pa68cc" if how == "c" else "pa68nc"), "--gnu", "--vec=cuda"] + (["--opt"] if how == "opt" else []) + [a.program, "-o", os.path.join(d, "losses." + how)], 600)
        return "%s, %s: status %d: %s" % (a.program, how, c.returncode, c.stderr[-500:]) if c.returncode else ""
    with ThreadPoolExecutor(3) as pool:
        bad = [x for x in pool.map(make, sorted({"native"} | {w[8] for w in ways})) if x]
    if bad: print("losses: " + "\n".join(bad)); return 1
    def run(way, **more):
        _, work, lib, tune, budget, workers, words, _, how = way
        env = dict(base, WORK=work, PA68_VEC=lib, PA68_VEC_TUNE=tune, PA68_VEC_MEMORY=budget, PA68_WORKERS=str(workers), PA68_FAKE_DRIVER=words); env.update(more)
        if "offload=" not in tune: env["XDG_CACHE_HOME"] = fast
        return run_limited([os.path.join(d, "losses." + how)], 60, env=env, cwd=d)
    host = {}; tasks = []
    for lib in ("cuda", "opencl"): run(("", "none", lib, ALWAYS, "64M", 1, "two_devices" if lib == "cuda" else "", False, "native"))   # (the facts of every device kept, so that no run verifies one)
    shutil.copytree(os.path.join(d, "kept"), fast)   # (devices whose rates let the model choose them: a stand-in computes as slowly as the host)
    for at, _, files in os.walk(fast):
        for f in files:
            if f == "host.record": continue
            t = open(os.path.join(at, f)).read(); t = re.sub(r"^(rate\.\w+_lat|shared\.\w+_lat) = \S+", r"\1 = 1e-7", t, flags=re.M)
            open(os.path.join(at, f), "w").write(re.sub(r"^(rate\.(?!\w+_lat)\S+|shared\.\w+_bw) = \S+", r"\1 = 1e13", t, flags=re.M))
    worked = r"(offers|bodies) \d+:.* [1-9]\d* (done on a device|done but for marked iterations|divided between)"
    for w in ways:
        if w[1] not in host: host[w[1]] = run(w, PA68_VEC="none").stdout
        calls = os.path.join(d, "calls"); open(calls, "w").close(); r = run(w, PA68_FAKE_CALLS=calls); n = os.path.getsize(calls)
        if r.returncode != 0 or r.stdout != host[w[1]] or n < 30: failures.append("%s, without a loss: status %s, %d calls of the driver, output %r" % (w[0], r.returncode, n, r.stdout[:200]))
        if not re.search(worked, r.stderr): failures.append("%s, without a loss: no device did anything: %s" % (w[0], re.findall(r"(?:offers|bodies) \d+:.*", r.stderr)))
        some = lambda most: sorted(set(range(1, n + 1, max(1, (n + most - 1) // most))) | set(range(max(1, n - 12), n + 1)))
        tasks += [(w, "lost_after", k, 0) for k in some(a.most)] + [(w, "failed_after", k, 0) for k in some(a.most // 4) if w[2] != "opencl"]
    def one(t):
        w, how, k, word = t; calls = os.path.join(d, "calls.%d.%s.%d.%d" % (WAYS.index(w), how, k, word))
        r = run(w, PA68_FAKE_CALLS=calls, PA68_FAKE_DRIVER=",".join(x for x in (w[6], "%s:%d" % (how, k), "%s:%d" % (how.replace("after", "word"), word) if word else "") if x))
        told = open(calls).read().count("!") if os.path.exists(calls) else 0
        if os.path.exists(calls): os.remove(calls)
        return t, told, r
    tally = {}; lost_at = {}; ends = {}
    def judge(t, told, r):
        w, how, k, word = t; at = "%s, %s behind call %d%s" % (w[0], "lost" if how == "lost_after" else "the context ended by a kernel", k, ", told as %d" % word if word else "")
        met = "the device that held these values was lost" in r.stderr; end = "a device on which this program computed was lost" in r.stderr; aside = re.search(r"set aside: ", r.stderr) is not None; bad = None
        may = w[7] and how == "lost_after"
        if r.returncode == 0 and r.stdout != host[w[1]]: bad = "status 0, and not the host's output: %r" % r.stdout[:120]
        elif r.returncode == 71 and not (met or end): bad = "status 71 without a word of the loss: %r" % r.stderr[-200:]
        elif r.returncode not in (0, 71): bad = "status %s: %r" % (r.returncode, r.stderr[-300:])
        elif r.returncode == 71 and not may: bad = "status 71, and nothing of the program's was lost: %r" % r.stderr[-200:]
        elif not met and not aside and told > (end if how == "lost_after" else 1): bad = "%d calls of the driver told it, and the device was not set aside (status %d)" % (told, r.returncode)   # (the question at the end is one)
        if bad: failures.append("%s: %s" % (at, bad))
        return r.returncode, met
    with ThreadPoolExecutor(a.jobs) as pool:
        for t, told, r in pool.map(one, tasks):
            st, met = judge(t, told, r); v = tally.setdefault(t[0][0], [0, 0, 0, 0]); v[3 if t[1] == "failed_after" else 0 if st == 0 else 1 if met else 2] += 1
            if met and t[1] == "lost_after": lost_at.setdefault(t[0], []).append(t[2])
        # the words: at a moment where a loss is met, a word of the first class ends the run with 71, and each of the others leaves it the host's output
        words = []; way = next((w for w in ways if w in lost_at and w[5] == 1), None)   # (with one worker the calls come in one order)
        if way:
            k = lost_at[way][len(lost_at[way]) // 2]; lost, failed, other = TELLS["cuda"]
            words = [(way, "lost_after", k, c) for c in sorted(lost)] + [(way, "failed_after", k, c) for c in sorted(failed | other)]
        for w in ways:
            if w[2] == "opencl" and w[8] == "native": words += [(w, "lost_after", 60, c) for c in sorted(TELLS["opencl"][0])]
        for t, told, r in pool.map(one, words):
            st, met = judge(t, told, r)
            if t[1] == "lost_after" and t[0][7] and st != 71: failures.append("%s: a loss told as %d ends with %d" % (t[0][0], t[3], st))
            if t[1] == "lost_after" and not t[0][7] and "a device was lost" not in r.stderr and "it was lost" not in r.stderr: failures.append("%s: a loss told as %d is taken for none" % (t[0][0], t[3]))
    shutil.rmtree(d, ignore_errors=True)
    if failures: print("\n".join(failures[:40])); print("losses: %d failures in %d runs" % (len(failures), len(tasks) + len(words))); return 1
    for w in ways: print("losses: %s: %d runs ended as without a device, %d where the loss was met, %d at the end; the context ended by a kernel: %d as without a device" % ((w[0],) + tuple(tally[w[0]])))
    print("losses: %d ways, a device lost behind each of their calls of a driver, %d runs, and %d words: none ended well with a value that was lost" % (len(ways), len(tasks), len(words))); return 0
if __name__ == "__main__": sys.exit(main())
