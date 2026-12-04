#!/usr/bin/env python3
"""vec-check.py: the offer of whole-row work to the layer's devices (X172d; plan/x172_design.md 7).

Usage: vec-check.py --build S0 [--programs DIR] [--records DIR] [--jobs N]

Every program of DIR (tests/vec/offer) is compiled natively and through C, each with and without --opt, and run under
the configurations below: a record of tests/vec/records (PA68_VEC=sim:FILE, attached before the program runs), the
tuning items (offload=model|always|never, launch_limit), a budget, workers, the collector's modes.  Every run must
give the program's .out (and .diag and .status where it has them): a device gives what the host gives, bit for bit,
or the host does the work; a configuration may say otherwise for a program on one path (the lost device: status 71 on
the native path, which keeps rows on the device; the C path keeps none).  And the layer's report (PA68_VEC_VERBOSE=1)
must say where the work went: the lines a configuration names for a path, and not the lines it forbids.  The outputs
are what the reference engine gives (check-vec runs the programs on every engine with nothing attached).
"""
import argparse, os, re, shutil, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

threading.stack_size(1 << 20)
failures = []; lock = threading.Lock()
def fail(what):
    with lock: failures.append(what)

class Config:
    def __init__(self, name, record, programs, tune="always", env=None, want=None, never=None, expect=None, tool=True, paths=("native", "c")):
        self.name, self.record, self.programs, self.tune, self.env = name, record, programs, tune, env or {}
        self.want, self.never, self.expect, self.tool, self.paths = want or {}, never or {}, expect or {}, tool, paths

DONE = r"offers \d+:.* [1-9]\d* done on a device"
ALL = ["ops", "noreal", "fail_overflow", "fail_division", "fail_sum", "fail_late", "model", "notvec", "rewrite", "par", "home_offer", "tree"]
LOST = (71, r"error F-resource-exhaustion: the device that held these values was lost")
def configs():
    return [
        Config("exact, always", "exact", ALL, want={"native": [DONE, r"moves to the device [1-9]"], "c": [DONE, r"copies [1-9]"]},
               never={"any": [r"a device failed", r"set aside: "]}),
        Config("exact, never", "exact", ["ops", "model"], tune="never", want={"any": [r"\d+ offload=never"]}, never={"any": [r"done on a device"]}),
        Config("exact, model", "exact", ["model"], tune="model",
               want={"native": [r"offers 2: 1 done on a device; 1 the model chose the host;"], "c": [r"offers 2: 2 the model chose the host;"]}),
        Config("slow, model", "slow", ["model"], tune="model", want={"any": [r"offers 2: 2 the model chose the host;"]}),
        # (X176c) the host's rates at counts of threads: the pool's workers count (as the pool reads PA68_WORKERS: "2x" is one,
        # C3), a count between two measured takes the rate between them, the bytes an element scale the rate (the records'
        # comments work the decisions out)
        Config("the host's rates, one worker", "hostrates", ["model"], tune="model", env={"PA68_WORKERS": "1"},
               want={"native": [r"offers 2: 1 done on a device; 1 the model chose the host;"], "c": [r"offers 2: 2 the model chose the host;"]}),
        Config("the host's rates, four workers", "hostrates", ["model"], tune="model", env={"PA68_WORKERS": "4"}, want={"any": [r"offers 2: 2 the model chose the host;"]}),
        Config("the host's rates, the pool's own count", "hostrates", ["model"], tune="model", env={"PA68_WORKERS": "2x"},
               want={"native": [r"offers 2: 1 done on a device; 1 the model chose the host;"], "c": [r"offers 2: 2 the model chose the host;"]}),
        Config("the host's rates between two counts", "hostcount", ["model"], tune="model", env={"PA68_WORKERS": "3"}, want={"any": [r"offers 2: 2 the model chose the host;"]}),
        Config("the host's rate by the bytes an element", "hostscale", ["model_scale"], tune="model", want={"any": [r"offers 1: 1 the model chose the host;"]}),
        Config("no rates, model", "m2", ["model"], tune="model", env={"PA68_VEC_MEMORY": "32M"}, want={"any": [r"offers 2: 2 a rate not known;"]}),
        Config("binary32", "binary32", ["ops"], want={"any": [r"\d+ no device does it exactly", DONE]}),
        Config("binary32, reals only", "binary32", ["noreal"], want={"any": [r"\d+ no device does it exactly"]}, never={"any": [r"done on a device"]}),
        Config("a lie of binary64, verified", "lie64", ["ops"], want={"any": [r"\d+ no device does it exactly"]}),
        Config("a lie of binary64, not verified", "lie64", ["ops"], tool=False, want={"any": [r"\d+ no device"]}, never={"any": [r"done on a device"]}),
        # (the defects of X172d) the other formats and the memory given, nothing verified: the announcement of binary64
        # alone stands between the device and the computations of reals (a layer that leans on what is asked computes
        # them in binary32)
        Config("a lie of binary64, the rest given", "lie64_given", ["ops"], tool=False, want={"any": [r"\d+ no device does it exactly", DONE]}),
        Config("flush", "flush", ["ops"], want={"any": [r"\d+ no device does it exactly", DONE]}),
        Config("division by a reciprocal", "divapprox", ["ops"], want={"any": [r"\d+ no device does it exactly", DONE]}),
        Config("copies", "copies", ["ops", "rewrite"], want={"any": [DONE, r"copies [1-9]"]}, never={"any": [r"moves to the device [1-9]"]}),
        Config("unified", "unified", ["ops"], want={"any": [DONE]}, never={"any": [r"moves to the device [1-9]", r"copies [1-9]"]}),
        Config("a launch fails", "launch_fail", ["ops"], want={"any": [r"1 a device failed;", r"set aside: a computation failed on it"]}, never={"any": [r"done on a device"]}),
        Config("a launch does not end", "late", ["ops"], tune="always,launch_limit=1", want={"any": [r"1 a device did not end in time;", r"set aside: a computation of \d+ elements did not end within 1 s"]},
               never={"any": [r"done on a device"]}),
        # (the review of X172d, F1 to F3) a launch that ends late, with another task's launch behind it in the device's
        # queue, and one whose copy home comes late (memory of its own): what the device still reads and writes is kept
        # for it, in a root, until it has ended them; and a launch queued behind another counts only its own work
        Config("late, with work behind it", "busy", ["late_two"], tune="always,launch_limit=0.5", env={"PA68_WORKERS": "4", "PA68_GC": "stress,poison"},
               want={"any": [r"1 a device did not end in time;", r"1 its device was set aside while it waited;", r"launches kept with their storage after the offer stopped waiting: 2"]},
               never={"any": [r"A RESULT FREED"]}),
        Config("late, its copy home behind it", "busy_copies", ["late_copy"], tune="always,launch_limit=0.5", env={"PA68_WORKERS": "4", "PA68_GC": "stress,poison"},
               want={"any": [r"1 a device did not end in time;", r"launches kept with their storage after the offer stopped waiting: 1"]}, never={"any": [r"A RESULT FREED"]}),
        Config("queued, each in its time", "short_busy", ["queued"], tune="always,launch_limit=0.6", env={"PA68_WORKERS": "4"},
               want={"any": [r"offers 2: 2 done on a device;"]}, never={"any": [r"did not end in time", r"set aside while it waited"]}),
        # (lost_kept: the program holds a row the device held and never reads it again: the layer's judgement at the loss
        # ends it, not a fault of the host's read)
        Config("lost", "lost", ["lost", "lost_dead", "lost_kept"], want={"any": [r"1 a device was lost;", r"set aside: it was lost during a computation"]},
               expect={("lost", "native"): LOST, ("lost_kept", "native"): LOST}),   # (a program that ends by the loss writes no report)
        Config("a copy fails", "copy_fail", ["ops"], want={"any": [r"1 a device failed;"]}),
        Config("a buffer refused", "alloc_fail", ["ops"], want={"any": [r"1 memory refused;", DONE]}, never={"any": [r"set aside: "]}),
        Config("the wait", "busy", ["waits"], env={"PA68_WORKERS": "4", "PA68_GC": "poison"}, paths=("native",),
               want={"native": [DONE, r"collections while an offer waited: [1-9]"]}),
        Config("beyond the budget", "exact", ["model"], env={"PA68_VEC_MEMORY": "64K"}, want={"any": [r"\d+ beyond the budget;"]}),
        Config("over the budgets", "exact", ["overbudget"], env={"PA68_VEC_MEMORY": "256K"}, want={"native": [r"asked for by a domain over its budgets: [1-9]"]}),
        Config("storage home", "exact", ["home_offer"], want={"native": [DONE, r"host faults [1-9]", r", home [1-9]"]}),
        Config("not in VEC storage", "exact", ["notvec"], want={"any": [r"offers \d+: 1 done on a device; 2 no operand in VEC storage;"]}),
        Config("beside a call that may wait", "exact", ["beside"], want={"any": [r"1 a call that may wait ran beside;"]}),
        # (plan/x172_design.md 4.9) the collector's stress mode collects at every moment of an offer (before it decides,
        # between the result's allocation and the launch, behind the wait, behind the outcome): a reference the layer
        # holds in no root is lost there, and the poison shows it
        Config("exact, always, under stress", "exact", ["ops", "par", "rewrite", "home_offer", "notvec", "fail_division", "model"],
               env={"PA68_GC": "stress,poison"}, want={"native": [DONE, r"moves to the device [1-9]"], "c": [DONE]}),
        Config("copies, under stress", "copies", ["ops", "rewrite"], env={"PA68_GC": "stress,poison"}, want={"any": [DONE, r"copies [1-9]"]}),
        Config("a launch fails, under stress", "launch_fail", ["ops"], env={"PA68_GC": "stress,poison"}, want={"any": [r"1 a device failed;"]}),
        Config("lost, under stress", "lost", ["lost", "lost_dead", "lost_kept"], env={"PA68_GC": "stress,poison"}, want={"any": [r"1 a device was lost;"]},
               expect={("lost", "native"): LOST, ("lost_kept", "native"): LOST}),
    ]

# what the sim's verification finds of each record's formats (pa68devices --measure): the facts the layer leans on
VERIFIED = {"exact": ("native", "yes", "correct"), "binary32": ("none", "yes", "correct"), "lie64": ("none", "yes", "correct"),
            "flush": ("native", "no", "correct"), "divapprox": ("native", "yes", "approximate")}
def check_verified(s0, records):
    for name, (b64, den, div) in VERIFIED.items():
        path = os.path.join(records, name + ".rec")
        uuid = re.search(r"^uuid = ([0-9a-f-]+)", open(path).read(), re.M).group(1).replace("-", "")
        p = run_limited([os.path.join(s0, "pa68devices"), "--measure", "sim:" + path, "--uuid", uuid, "--limit", "20"], 60)
        for key, want in (("binary64", b64), ("binary32.denormals", den), ("binary32.div", div)):
            if f"{key} = {want} [verified]" not in p.stdout: fail(f"pa68devices --measure {name}: no {key} = {want} [verified]: {p.stdout[-400:]!r}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--programs", default="tests/vec/offer"); ap.add_argument("--records", default="tests/vec/records")
    ap.add_argument("--flags", default="--standard rt/prelude/standard.a68"); ap.add_argument("--gnu", default="rt/prelude/ga68compat.a68")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--only", default=None, help="the configurations whose name has this text")
    a = ap.parse_args()
    s0 = os.path.abspath(a.build); progs = os.path.abspath(a.programs); records = os.path.abspath(a.records)
    scratch = tempfile.mkdtemp(prefix="vec-check.", dir=os.environ.get("TMPDIR"))
    check_verified(s0, records)
    names = sorted(f[:-4] for f in os.listdir(progs) if f.endswith(".a68"))
    exes = {}
    def compile_one(job):
        name, path, opt = job
        src = os.path.join(progs, name + ".a68")
        extra = open(os.path.join(progs, name + ".flags")).read().split() if os.path.exists(os.path.join(progs, name + ".flags")) else []
        exe = os.path.join(scratch, f"{name}.{path}{'.opt' if opt else ''}")
        p = run_limited([os.path.join(s0, "pa68nc" if path == "native" else "pa68cc")] + a.flags.split() + ["--gnu", "--standard", a.gnu] + extra + (["--opt"] if opt else []) + [src, "-o", exe], 900)
        if p.returncode != 0: fail(f"{name} ({path}{' --opt' if opt else ''}): the compilation ended with {p.returncode}: {p.stderr[-300:]!r}")
        else: exes[job] = exe
    jobs = [(n, path, opt) for n in names for path in ("native", "c") for opt in (False, True)]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(compile_one, jobs))
    runs = []
    for c in configs():
        if a.only and a.only not in c.name: continue
        for n in c.programs:
            assert n in names, n
            for path in c.paths:
                for opt in (False, True): runs.append((c, n, path, opt))
    def run_one(r):
        c, n, path, opt = r
        exe = exes.get((n, path, opt))
        if not exe: return
        where = f"{c.name}: {n} ({path}{' --opt' if opt else ''})"
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        env.update({"PA68_VEC": "sim:" + os.path.join(records, c.record + ".rec"), "PA68_VEC_TUNE": "attach=wait,offload=" + c.tune,
                    "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "1", "PA68_VEC_MEMORY": "64M",
                    "PA68_DEVICES": os.path.join(s0, "pa68devices") if c.tool else "/nonexistent/pa68devices"})
        env.update(c.env)
        run_dir = tempfile.mkdtemp(dir=scratch)
        p = run_limited([exe], 300, env=env, cwd=run_dir)
        out = open(os.path.join(progs, n + ".out")).read()
        status = int(open(os.path.join(progs, n + ".status")).read()) if os.path.exists(os.path.join(progs, n + ".status")) else 0
        diag = open(os.path.join(progs, n + ".diag")).read() if os.path.exists(os.path.join(progs, n + ".diag")) else ""
        report = "\n".join(l for l in p.stderr.splitlines() if l.startswith("pa68 vec:"))
        said = "".join(l + "\n" for l in p.stderr.splitlines() if not l.startswith("pa68 vec:") and not l.startswith("pa68: vector kernels"))
        # (as run-check.py compares: the program's path by its name, a place in the prelude or the library by the file)
        said_cmp = said.replace(os.path.join(progs, n + ".a68"), n + ".a68")
        said_cmp = re.sub(r"\S*/prelude/(\w+\.a68):\d+:\d+", r"\1", said_cmp)
        said_cmp = re.sub(r"[^\s@]*/lib/(\w+\.a68):\d+:\d+", r"\1", said_cmp)
        special = c.expect.get((n, path))
        if special:
            if p.returncode != special[0] or not re.search(special[1], said): fail(f"{where}: status {p.returncode}, {special[0]} expected with {special[1]!r}: {said[-300:]!r}")
        else:
            if p.returncode != status: fail(f"{where}: status {p.returncode}, {status} expected: {said[-300:]!r}")
            if p.stdout != out: fail(f"{where}: the output differs from {n}.out: {p.stdout[:300]!r}")
            if said_cmp != diag: fail(f"{where}: the error stream is not {n}.diag's: {said_cmp[-300:]!r}")
        if special and special[0] == 71: return   # (the program ended at once: no report)
        for w in c.want.get("any", []) + c.want.get(path, []):
            if n in ("fail_overflow", "fail_division", "fail_sum", "fail_late") and w == DONE: continue
            if not re.search(w, report): fail(f"{where}: the report has no line like {w!r}:\n{report}")
        for w in c.never.get("any", []) + c.never.get(path, []):
            if re.search(w, report): fail(f"{where}: the report has a line like {w!r}:\n{report}")
        for m in re.findall(r"modelled time ([0-9.e+-]+) s", report):   # (a launch run from a record that is no launch: F1)
            if float(m) > 100: fail(f"{where}: the device's modelled time is {m} s")
        on = [int(x) for x in re.findall(r"granules on the device (\d+)", report)]
        away = re.search(r"granules that lie on a device \(the word asked before a C function\): (-?\d+)", report)
        if away and int(away.group(1)) != sum(on): fail(f"{where}: {away.group(1)} granules away by the word, {sum(on)} by the devices")
        shutil.rmtree(run_dir, ignore_errors=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(run_one, runs))
    shutil.rmtree(scratch, ignore_errors=True)
    if failures:
        print("\n".join(sorted(failures))); print(f"vec: {len(failures)} failures"); return 1
    print(f"vec: the formats of {len(VERIFIED)} records verified as they behave; {len(names)} programs, {len(runs)} runs natively and through C, "
          f"with and without --opt, under {len(configs())} configurations: every output the host's, the work where the records and the tuning say")
    return 0

if __name__ == "__main__":
    sys.exit(main())
