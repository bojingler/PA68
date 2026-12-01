#!/usr/bin/env python3
"""devices-check.py: the layer of devices and the simulated device (X172c; plan/x172_design.md 3, 5.5, 6).

Usage: devices-check.py --build S0 [--records DIR] [--program FILE] [--nolayer FILE] [--update] [--jobs N]

1. pa68devices: --help, --version, refusals (status 2), --show of every record in DIR against its NAME.show golden
   (--update writes the goldens), --set into a facts' file.
2. The program (tests/vec/place.a68), compiled natively and through C, run with each case below: the list (PA68_VEC),
   the amount (PA68_VEC_MEMORY), the tuning items, the facts' files (a cache of the check's own), the tool found or
   not.  Every run's output must be the program's .out (VEC changes time only); the layer's report (PA68_VEC_VERBOSE=1)
   must have the lines each case names and not the lines it forbids.  Nothing but a record with sim.resident = device
   may leave a granule on a device: every other run's report says 0 moves, 0 host faults and 0 granules on the device.
3. No process is left behind: every run carries a mark in its environment, and no process with the mark may live
   after it (a verification that does not end is ended at its limit).
4. No library of a driver is opened for the words cuda and opencl (strace, where it can trace its child), and a
   program that writes no VEC (--nolayer) attaches nothing whatever PA68_VEC says: no report, no pa68devices started.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile, threading, uuid
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

threading.stack_size(1 << 20)
failures = []
lock = threading.Lock()

def fail(what):
    with lock: failures.append(what)

def tool(args, s0, env=None, timeout=60):
    return run_limited([os.path.join(s0, "pa68devices")] + args, timeout, env=env)

def check_tool(s0, records, update, scratch):
    p = tool(["--help"], s0)
    if p.returncode != 0 or "Switches:" not in p.stdout or "probe_limit" not in p.stdout: fail(f"pa68devices --help: status {p.returncode}")
    p = tool(["--version"], s0)
    if p.returncode != 0 or not p.stdout.startswith("pa68devices (PA/68) "): fail(f"pa68devices --version: {p.stdout!r}")
    for args, why in ((["--bogus"], "a switch it does not take"), (["--measure", "sim:x.rec"], "--measure without --uuid"),
                      (["--uuid", "00"], "--uuid without --measure"), (["--show"], "a value switch last"),
                      (["nonsense"], "a list that is none"), (["--show", os.path.join(records, "..", "place.a68")], "a file that is no record"),
                      (["--measure", "sim:a,sim:b", "--uuid", "00"], "two items for --measure")):
        p = tool(args, s0)
        if p.returncode != 2: fail(f"pa68devices {' '.join(args)} ({why}): status {p.returncode}, 2 expected")
    p = tool(["--", "none"], s0)
    if p.returncode != 0 or "no devices" not in p.stdout: fail(f"pa68devices -- none: status {p.returncode}: {p.stdout!r}")
    shown = 0
    for name in sorted(os.listdir(records)):
        if not name.endswith(".rec"): continue
        path = os.path.join(records, name); golden = path[:-4] + ".show"
        p = tool(["--show", path], s0)
        if p.returncode != 0: fail(f"pa68devices --show {name}: status {p.returncode}"); continue
        if update: open(golden, "w").write(p.stdout)
        elif not os.path.exists(golden) or open(golden).read() != p.stdout: fail(f"pa68devices --show {name} differs from {os.path.basename(golden)}")
        shown += 1
    # --set into a facts' file: a value given, a key of the sim refused, a value not of its key refused
    cache = os.path.join(scratch, "setcache"); env = dict(os.environ, XDG_CACHE_HOME=cache)
    m2 = os.path.join(records, "m2.rec")
    p = tool(["--measure", "sim:" + m2, "--uuid", "5049a000000200000000000000000001"], s0, env)
    facts = os.path.join(cache, "pa68", "devices", "5049a000000200000000000000000001.record")
    if p.returncode != 0 or not os.path.exists(facts): fail(f"pa68devices --measure m2: status {p.returncode}, facts' file {'there' if os.path.exists(facts) else 'missing'}")
    else:
        p = tool(["--set", "5049a000000200000000000000000001", "shared.min_shared=1M", "rate.binary64=2e11"], s0, env)
        text = open(facts).read()
        if p.returncode != 0 or "shared.min_shared = 1048576 [given]" not in text or "rate.binary64 = 2e+11 [given]" not in text:
            fail(f"pa68devices --set: status {p.returncode}: {text!r}")
        for bad in (["--set", "5049a000000200000000000000000001", "sim.zero=no"], ["--set", "5049a000000200000000000000000001", "memory.total=lots"],
                    ["--set", "5049a000000200000000000000000001"]):
            if tool(bad, s0, env).returncode != 2: fail(f"pa68devices {' '.join(bad[2:]) or '--set without values'}: status 2 expected")
    return shown

class Case:
    def __init__(self, name, record=None, env=None, path="native", want=(), never=(), lst=None, program=None, cache=None, before=None, resident=False):
        self.name, self.record, self.env, self.path = name, record, env or {}, path
        self.want, self.never, self.lst, self.program, self.cache, self.before, self.resident = want, never, lst, program, cache, before, resident

def cases(records):
    r = lambda n: os.path.join(records, n + ".rec")
    sim = lambda n, sel="": "sim:" + r(n) + sel
    on_device_never = (r"granules on the device [1-9]", r"host faults [1-9]", r"moves to the device [1-9]")
    return [
        Case("unset", lst="", want=(r"nothing attached",), never=(r"device sim",)),
        Case("none", lst="none", want=(r"nothing attached",), never=(r"device sim",)),
        Case("m2", lst=sim("m2"), env={"PA68_VEC_MEMORY": "32M"},
             want=(r"device sim 0 \"sim m2\".*attached", r"facts: verified now, not kept \(PA68_VEC_CACHE=off\)", r"usable M0,M2; fresh shared memory zero: yes",
                   r"budget 33554432 \(32M, from PA68_VEC_MEMORY\), shared domain 2, takes VEC storage", r": 1 blocks, 80 bytes in domain 1",
                   r": 1 blocks, 8 bytes in domain 1", r": 1 blocks, 1048576 bytes in shared", r": 1 blocks, 16384 bytes in shared", r": 16 blocks, 1114112 bytes in shared")),
        Case("m2 through C", record="m2", lst=sim("m2"), path="c", env={"PA68_VEC_MEMORY": "32M"},
             want=(r"no shared memory: the program does not collect \(compiled through C\)", r": 1 blocks, 104857[67] bytes in domain 1"), never=(r"in shared",)),
        Case("min_shared", lst=sim("m2"), env={"PA68_VEC_MEMORY": "32M", "PA68_VEC_TUNE": "attach=wait,min_shared=2M"},
             want=(r"1048576 bytes in domain 1",), never=(r"in shared",)),
        Case("sites off", lst=sim("m2"), env={"PA68_VEC_MEMORY": "32M", "PA68_VEC_SITES": "off"}, want=(r"sites not counted: \d+ blocks, \d+ bytes in shared",), never=(r"site \d+ at",)),
        Case("budget share", lst=sim("m2"), env={"PA68_VEC_MEMORY": "50%"}, want=(r"budget 33554432 \(50%, from PA68_VEC_MEMORY\)",)),
        Case("budget share of the free", lst=sim("c12"), env={"PA68_VEC_MEMORY": "50%"}, want=(r"budget 1572864 \(50%, from PA68_VEC_MEMORY\)",)),
        Case("budget default", lst=sim("m2"), env={"PA68_VEC_MEMORY": "default"}, want=(r"budget 0 \(default, from PA68_VEC_MEMORY\), no shared memory: its budget is 0",), never=(r"in shared",)),
        Case("budget unset", lst=sim("m2"), want=(r"budget 0 \(default, from the default\)",)),
        Case("budget beyond", lst=sim("m2"), env={"PA68_VEC_MEMORY": "100G"}, want=(r"budget 67108864 \(100G, from PA68_VEC_MEMORY\)",)),
        Case("budget bad", lst=sim("m2"), env={"PA68_VEC_MEMORY": "lots"}, want=(r"the amount lots is not understood: every budget is the default", r"budget 0 \(default, from the default\)")),
        Case("budget large default", lst=sim("large"), want=(r"budget 19327352832 \(default, from the default\), shared domain 2",)),
        Case("budget by selectors", lst=sim("four"), env={"PA68_VEC_MEMORY": "8M,sim:1=4M,sim:accelerator=2M"},
             want=(r"budget 8388608 \(8M, from PA68_VEC_MEMORY\), shared domain 2, takes VEC", r"budget 4194304 \(4M, from PA68_VEC_MEMORY\), shared domain 3",
                   r"budget 8388608 \(8M, from PA68_VEC_MEMORY\), no shared memory verified", r"budget 2097152 \(2M, from PA68_VEC_MEMORY\), shared domain 4")),
        Case("select ordinal", lst=sim("four", ":1"), env={"PA68_VEC_MEMORY": "8M"},
             want=(r"device sim 1 \"second card\".*attached", r"sim 0 \"first card\": not selected", r"sim 2 \"processor\": not selected"), never=(r"device sim 0",)),
        Case("select kind", lst=sim("four", ":cpu"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"device sim 2 \"processor\" \(cpu", r"no shared memory verified"), never=(r"device sim [013] ",)),
        Case("select name", lst=sim("four", ":First Card"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"device sim 0 \"first card\".*attached",), never=(r"device sim [123] ",)),
        Case("select uuid", lst=sim("four", ":6049A000-40"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"device sim 3 \"accelerator\".*attached",), never=(r"device sim [012] ",)),
        Case("select two", lst=sim("four", ":gpu:1"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"device sim 1 \"second card\"",), never=(r"device sim [023] ",)),
        Case("copies", lst=sim("four", ":copies"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"no shared memory: the list asks for copies",), never=(r"in shared", r"shared domain \d")),
        Case("hmm", lst=sim("m2", ":hmm"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"the selector hmm is recognised",)),
        Case("twice", lst=sim("m2") + "," + sim("m2"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"a device reached twice counts once",), never=(r"device sim 0 [^\n]*\n(.*\n)*pa68 vec: device sim 0 ",)),
        Case("c0b", lst=sim("c0b"), want=(r"no device \(the record cannot be read, or its library does not load\)",), never=(r"device sim",)),
        Case("c0c", lst=sim("c0c"), want=(r"set aside: its verification failed \(failed: the device gave wrong results\)",), never=(r"in shared",)),
        Case("c0c hang", lst=sim("c0c_hang"), env={"PA68_VEC_TUNE": "attach=wait,probe_limit=1"}, want=(r"set aside: its verification did not end within 1 s",), never=(r"in shared",)),
        Case("c2", lst=sim("c2"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"kinds announced M0, usable M0", r"no shared memory verified"), never=(r"in shared",)),
        Case("c5", lst=sim("c5"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"no shared memory: it works on the host's memory \(unified\)",), never=(r"in shared",)),
        Case("c7", lst=sim("c7"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"shared domain 2, takes VEC storage", r"device sim 1 \"sim c7 b\".*attached", r"shared domain 3\n")),
        Case("c8", lst=sim("c8"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"device sim 1 \"sim c8 accelerator\" \(accelerator", r"no shared memory verified", r"shared domain 2, takes VEC storage")),
        Case("zero no", lst=sim("zero_no"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"fresh shared memory zero: not known \(filled\)", r"in shared")),
        Case("lie zero", lst=sim("lie_zero"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"fresh shared memory zero: not known \(filled\)", r"in shared")),
        Case("lie zero without the tool", record="lie_zero", lst=sim("lie_zero"), env={"PA68_VEC_MEMORY": "8M", "PA68_DEVICES": "/nonexistent/pa68devices", "PATH": "/usr/bin:/bin"},
             want=(r"facts: none \(no pa68devices", r"usable none", r"no shared memory verified"), never=(r"in shared",)),
        Case("lie m2", lst=sim("lie_m2"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"kinds announced M0,M2, usable M0", r"no shared memory verified"), never=(r"in shared",)),
        Case("refused", lst=sim("limit"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"bytes in domain 1 \(refused by the shared domain\)", r"in shared")),
        Case("map fail", lst=sim("map_fail"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"in shared",)),
        Case("attach fail", lst=sim("attach_fail"), want=(r"set aside: the attach failed",), never=(r"in shared",)),
        Case("async", lst=sim("delay"), env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_TUNE": "attach=async"},
             want=(r"not adopted: no vector generator ran while the devices were attached",), never=(r"site \d+ at", r"in shared")),
        Case("wait", lst=sim("delay"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"1048576 bytes in shared",)),
        Case("resident", lst=sim("resident"), env={"PA68_VEC_MEMORY": "16M"}, want=(r"host faults [1-9]", r"in shared", r"granules on the device [1-9]"), resident=True),
        Case("collections", lst=sim("m2"), env={"PA68_VEC_MEMORY": "8M", "PA68_GC": "stress,verbose"},
             want=(r"discards [1-9]", r"pa68 gc: domain 2: .*, 0 collections found its list not taken")),
        Case("cuda", lst="cuda", want=(r"cuda: not built in this release; nothing of it is loaded",), never=(r"device sim",)),
        Case("opencl and more", lst="cuda,opencl:gpu," + sim("m2"), env={"PA68_VEC_MEMORY": "8M"},
             want=(r"opencl: not built in this release", r"cuda: not built in this release", r"device sim 0 \"sim m2\"")),
        Case("any and verify", lst="any,verify", want=(r"any: recognised; it does nothing in this release", r"verify: recognised")),
        Case("bad list", lst="frobnicate", want=(r"the list frobnicate is not understood: nothing is attached",), never=(r"device sim",)),
        Case("bad tune", lst=sim("m2"), env={"PA68_VEC_TUNE": "attach=wait,frobnicate=1"}, want=(r"PA68_VEC_TUNE: frobnicate=1 is no item of this release",)),
        Case("facts written", lst=sim("m2"), cache="facts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""},
             want=(r"facts: verified now, kept in .*/pa68/devices/5049a000000200000000000000000001\.record",)),
        Case("facts read", lst=sim("m2"), cache="facts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""},
             want=(r"facts: from .*/5049a000000200000000000000000001\.record",)),
        Case("facts of another version", lst=sim("m2"), cache="facts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""}, before="another version",
             want=(r"facts: .*5049a000000200000000000000000001\.record refused \(another version\); verified now, kept in",)),
        Case("facts of another format", lst=sim("m2"), cache="facts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""}, before="another format",
             want=(r"refused \(no record of this format\); verified now, kept in",)),
        Case("facts not kept", lst=sim("m2"), cache="nocache", env={"PA68_VEC_MEMORY": "8M"}, before="no file wanted",
             want=(r"facts: verified now, not kept \(PA68_VEC_CACHE=off\)",)),
    ]

def processes_marked(mark):
    found = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit(): continue
        try:
            if mark.encode() in open(f"/proc/{pid}/environ", "rb").read(): found.append(pid)
        except OSError: pass
    return found

def run_case(c, exe, expected, s0, scratch):
    mark = "PA68_VEC_CHECK_MARK=" + uuid.uuid4().hex
    env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC")}
    env.update({"PA68_DEVICES": os.path.join(s0, "pa68devices"), "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "1", "PA68_VEC_TUNE": "attach=wait",
                "XDG_CACHE_HOME": os.path.join(scratch, "cache-" + (c.cache or "none")), "PA68_VEC_CHECK_MARK": mark.split("=")[1]})
    if c.lst is not None and c.lst != "": env["PA68_VEC"] = c.lst
    env.update(c.env)
    if env.get("PA68_VEC_CACHE") == "": del env["PA68_VEC_CACHE"]
    facts = os.path.join(env["XDG_CACHE_HOME"], "pa68", "devices", "5049a000000200000000000000000001.record")
    if c.before == "another version":
        text = open(facts).read() if os.path.exists(facts) else ""
        if "pa68.version = " not in text: fail(f"{c.name}: no facts' file from the cases before"); return
        open(facts, "w").write(re.sub(r"pa68\.version = [^\[]*\[", "pa68.version = 0.0.0 [", text))
    if c.before == "another format": open(facts, "w").write("pa68 device record 0\n[device]\nname = old\n")
    run_dir = tempfile.mkdtemp(dir=scratch)
    p = run_limited([exe], 120, env=env, cwd=run_dir)
    report = "\n".join(l for l in p.stderr.splitlines() if l.startswith("pa68 vec:") or l.startswith("pa68 gc: domain"))
    where = f"{c.name} ({c.path})"
    if p.returncode != 0: fail(f"{where}: status {p.returncode}: {p.stderr[-400:]!r}")
    if p.stdout != expected: fail(f"{where}: the output differs from the .out file: {p.stdout!r}")
    for w in c.want:
        if not re.search(w, report): fail(f"{where}: the report has no line like {w!r}:\n{report}")
    never = tuple(c.never) + (() if c.resident else (r"granules on the device [1-9]", r"host faults [1-9]", r"moves to the device [1-9]"))
    for w in never:
        if re.search(w, report): fail(f"{where}: the report has a line like {w!r}:\n{report}")
    if c.before == "no file wanted" and os.path.exists(facts): fail(f"{where}: a facts' file was written under PA68_VEC_CACHE=off")
    left = processes_marked(mark)
    if left: fail(f"{where}: processes left behind: {left}")

def strace_judge(exe, records, s0, scratch):
    strace = shutil.which("strace")
    if not strace: return "not tried (no strace)"
    probe = subprocess.run([strace, "-f", "-o", os.devnull, "true"], capture_output=True)
    if probe.returncode != 0: return "not tried (strace cannot trace its child here)"
    out = os.path.join(scratch, "strace.txt")
    for lst in ("cuda", "opencl", "cuda:0,opencl:gpu,sim:" + os.path.join(records, "m2.rec")):
        env = dict(os.environ, PA68_VEC=lst, PA68_DEVICES=os.path.join(s0, "pa68devices"), PA68_VEC_CACHE="off", PA68_VEC_TUNE="attach=wait")
        p = run_limited([strace, "-f", "-e", "trace=open,openat,execve", "-o", out, exe], 120, env=env, cwd=scratch)
        trace = open(out).read() if os.path.exists(out) else ""
        if p.returncode != 0 or not trace: fail(f"strace with PA68_VEC={lst}: status {p.returncode}")
        for lib in ("libcuda", "libOpenCL", "libnvidia", "/dev/nvidia"):
            if lib in trace: fail(f"PA68_VEC={lst}: {lib} was opened")
    return "no library of a driver opened"

def nolayer_judge(nolayer_exe, records, s0, scratch):
    strace = shutil.which("strace")
    env = dict(os.environ, PA68_VEC="sim:" + os.path.join(records, "m2.rec"), PA68_VEC_VERBOSE="1", PA68_DEVICES=os.path.join(s0, "pa68devices"), PA68_VEC_CACHE="off")
    out = os.path.join(scratch, "nolayer.txt")
    cmd = ([strace, "-f", "-e", "trace=execve", "-o", out] if strace else []) + [nolayer_exe]
    p = run_limited(cmd, 120, env=env, cwd=scratch)
    if p.returncode != 0: fail(f"a program without VEC under PA68_VEC: status {p.returncode}")
    if "pa68 vec" in p.stderr: fail(f"a program without VEC reports devices: {p.stderr!r}")
    if strace and os.path.exists(out) and "pa68devices" in open(out).read(): fail("a program without VEC started pa68devices")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True, help="the stage-0 directory (pa68nc, pa68cc, pa68devices)")
    ap.add_argument("--records", default="tests/vec/records"); ap.add_argument("--program", default="tests/vec/place.a68")
    ap.add_argument("--nolayer", default="tests/vec/nolayer.a68"); ap.add_argument("--flags", default="--standard rt/prelude/standard.a68")
    ap.add_argument("--update", action="store_true"); ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    s0 = os.path.abspath(a.build); records = os.path.abspath(a.records)
    scratch = tempfile.mkdtemp(prefix="devices-check.", dir=os.environ.get("TMPDIR"))
    shown = check_tool(s0, records, a.update, scratch)
    exes = {}
    for path, wrapper in (("native", "pa68nc"), ("c", "pa68cc")):
        exe = os.path.join(scratch, "place." + path)
        p = run_limited([os.path.join(s0, wrapper)] + a.flags.split() + [a.program, "-o", exe], 600)
        if p.returncode != 0: fail(f"{wrapper} {a.program}: status {p.returncode}: {p.stderr[-400:]!r}")
        exes[path] = exe
    nolayer = os.path.join(scratch, "nolayer")
    p = run_limited([os.path.join(s0, "pa68nc")] + a.flags.split() + [a.nolayer, "-o", nolayer], 600)
    if p.returncode != 0: fail(f"pa68nc {a.nolayer}: status {p.returncode}")
    if failures: print("\n".join(failures)); return 1
    expected = open(a.program[:-4] + ".out").read()
    all_cases = cases(records)
    plain = [c for c in all_cases if not c.cache]
    ordered = [c for c in all_cases if c.cache]   # (the facts' cases run in their order: each reads what the one before wrote)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        list(pool.map(lambda c: run_case(c, exes[c.path], expected, s0, scratch), plain))
    for c in ordered: run_case(c, exes[c.path], expected, s0, scratch)
    strace_said = strace_judge(exes["native"], records, s0, scratch)
    nolayer_judge(nolayer, records, s0, scratch)
    shutil.rmtree(scratch, ignore_errors=True)
    if failures:
        print("\n".join(failures)); print(f"devices: {len(failures)} failures"); return 1
    print(f"devices: pa68devices answers and refuses, {shown} records shown as their goldens; {len(all_cases)} runs of a program natively and "
          f"through C read from the report (attaching, selectors, facts' files, budgets, placement, refusals, lies); no granule left on a device "
          f"but by sim.resident; no process left; {strace_said}; a program without VEC attaches nothing")
    return 0

if __name__ == "__main__":
    sys.exit(main())
