#!/usr/bin/env python3
"""errno-check.py: C's errno read behind a call (c_errno of CTEXTS, spec/foreign_interface.md 5.5): the program tests/ffi/errno/errno.a68, whose
output is errno.out, on every engine given, plain and with tests/native/scribble.c loaded before the C library: functions
of the C library that succeed leave 4242 in errno then, as POSIX lets them, so every place at which the runtime works
between a call and the read and does not keep the program's value shows, at every run.

--compile NAME=BIN compiles the program once, with and without the optimiser, and runs the executable at one worker, four and 128, with long rows
copied by several, with collections as they come and after every allocation of the program's (PA68_GC=stress); --engine NAME=BIN runs BIN on the program, once
with the library loaded into that tool alone (PA68_SCRIBBLE: what it starts is left as it is).  With --records the program devices.a68 beside it runs with a simulated device.  --session NAME="BIN
ARGS" reads the number in the input behind the call's.  That the library is at work is asked first."""
import argparse, os, re, shutil, subprocess, sys, tempfile, threading
import limited
from concurrent.futures import ThreadPoolExecutor
threading.stack_size(4 << 20)
HERE = os.path.dirname(os.path.abspath(__file__)); PROGRAM = os.path.join(HERE, "..", "ffi", "errno", "errno.a68"); DEVICES = os.path.join(HERE, "..", "ffi", "errno", "devices.a68")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", required=True, help="the directory of the test libraries"); ap.add_argument("--scribble", required=True); ap.add_argument("--flags", default="")
    for o in ("engine", "compile", "session"): ap.add_argument("--" + o, action="append", default=[])
    ap.add_argument("--records", help="the directory of the simulated device's records: devices.a68 is run too"); ap.add_argument("--devices", default="", help="pa68devices")
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--rounds", type=int, default=1)
    a = ap.parse_args(); lib, scribble = os.path.abspath(a.lib), os.path.abspath(a.scribble); flags = a.flags.split(); want = open(PROGRAM[:-4] + ".out").read()
    bad = []; scratch = tempfile.mkdtemp(prefix="errno-check."); jobs = []
    base = dict(os.environ, LD_LIBRARY_PATH=":".join([lib] + [x for x in [os.environ.get("LD_LIBRARY_PATH")] if x]))
    def one(job):
        name, cmd, env, text = job
        tmp = tempfile.mkdtemp(dir=scratch)
        p = limited.run_limited(cmd, 300, env=dict(base, TMPDIR=tmp, **env), **({"input": text} if text is not None else {}))
        out = p.stdout if text is None else "".join(re.findall(r"^(?:> )*(got .*\n)", p.stdout, re.M))
        due = want if text is None else "got 5\ngot 7\ngot 9\n"
        if " devices " in name:   # the device has been at work: launches, and in shared memory rows that came home by a fault and before a call
            due = open(DEVICES[:-4] + ".out").read(); did = [int(x) for x in re.findall(r"launches (\d+)", p.stderr)]
            shared = name.endswith("split") and "no shared memory" not in p.stderr   # (a program through C has none)
            if shared: did += [int(x) for x in re.findall(r"host faults (\d+)", p.stderr)]
            if len(did) != (2 if shared else 1) or min(did) < 1: return "errno-check: %s: the device did not do its part: %s\n   %s" % (name, did, p.stderr[-300:])
        errors = p.stderr.count(": error "); failed = p.stderr.count("error F-bounds")   # (the session's input that fails behind its call)
        if p.returncode != 0 or out != due or errors != (0 if text is None else 1) or failed != errors:
            d = [x + "   (due: " + y + ")" for x, y in zip(out.splitlines() + ["(nothing)"] * 40, due.splitlines()) if x != y]
            return "errno-check: %s%s: status %s; %s\n   %s" % (name, "".join(" %s=%s" % kv for kv in env.items() if kv[0].startswith("PA68_") and kv[0] != "PA68_SCRIBBLE") + (" (scribbled)" if "LD_PRELOAD" in env else ""), p.returncode, "; ".join(d[:4]), p.stderr[-300:])
    p = subprocess.run([sys.executable, "-c", "import ctypes; l = ctypes.CDLL(None, use_errno=True); l.scribble_from_here(); l.sched_yield(); print(ctypes.get_errno())"],
                       env=dict(os.environ, LD_PRELOAD=scribble, PA68_SCRIBBLE="(none)"), capture_output=True, text=True, timeout=60)
    if p.stdout != "4242\n": print("errno-check: %s changes nothing: %r %s" % (scribble, p.stdout, p.stderr[-300:])); sys.exit(1)
    try:
        for c in a.compile:
            name, tool = c.split("=", 1)
            for o in ([], ["--opt"]):
                exe = os.path.join(scratch, name + "".join(o)); p = limited.run_limited([tool] + flags + o + [PROGRAM, "-o", exe], 600)
                if p.returncode != 0: bad.append("errno-check: %s does not compile the program: %s" % (tool, p.stderr[-500:])); continue
                if a.records:   # rows on a simulated device: in shared memory, and in the host's
                    exe2 = os.path.join(scratch, name + "".join(o) + "-devices"); p = limited.run_limited([tool] + flags + o + [DEVICES, "-o", exe2], 600)
                    if p.returncode != 0: bad.append("errno-check: %s does not compile %s: %s" % (tool, DEVICES, p.stderr[-500:])); continue
                    for w, rec in (("1", "split"), ("4", "split"), ("4", "unified")):
                        jobs.append((name + "".join(o) + " devices " + rec, [exe2], {"LD_PRELOAD": scribble, "PA68_WORKERS": w, "PA68_VEC": "sim:" + os.path.join(os.path.abspath(a.records), rec + ".rec"), "PA68_VEC_MEMORY": "128M",
                                     "PA68_VEC_TUNE": "attach=wait,offload=always", "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "1", "PA68_DEVICES": os.path.abspath(a.devices), "PA68_MEM_LONG": "65536", "PA68_MEM_SLAB": "8192"}, None))
                for w in ("1", "4", "128"):
                    for gc in ("", "stress"):
                        for s in (False, True):
                            jobs.append((name + "".join(o), [exe], dict({"PA68_WORKERS": w, "PA68_MEM_LONG": "65536", "PA68_MEM_SLAB": "8192"}, **({"PA68_GC": gc} if gc else {}), **({"LD_PRELOAD": scribble} if s else {})), None))
        for e in a.engine:
            name, tool = e.split("=", 1)
            for s in (False, True): jobs.append((name, [tool] + flags + [PROGRAM], {"LD_PRELOAD": scribble, "PA68_SCRIBBLE": os.path.basename(tool)[:15]} if s else {}, None))
        for e in a.session:
            name, tool = e.split("=", 1); tool = tool.split()
            text = ('PR link "pa68ffierrno" PR PROC (INT) INT fail = NEST C "errno_fail"\nPROC (INT, INT) INT late = NEST BLOCKING C "errno_late"\n'
                    'VOID (fail (5))\nACCESS CTEXTS (print (("got ", whole (c_errno, 0), newline)))\nVOID (late (7, 1))\nACCESS CTEXTS (print (("got ", whole (c_errno, 0), newline)))\n'
                    'BEGIN [1 : 3] INT r; r[fail (9)] := 1 END\nACCESS CTEXTS (print (("got ", whole (c_errno, 0), newline)))\n')
            for s in (False, True): jobs.append((name, tool + flags, {"LD_PRELOAD": scribble, "PA68_SCRIBBLE": os.path.basename(tool[0])[:15]} if s else {}, text))
        jobs = jobs * a.rounds
        with ThreadPoolExecutor(max_workers=a.jobs) as pool: bad += [r for r in pool.map(one, jobs) if r]
    finally: shutil.rmtree(scratch, ignore_errors=True)
    for b in bad[:12]: print(b)
    if len(bad) > 12: print("errno-check: ... and %d others" % (len(bad) - 12))
    print("errno-check: %d of %d runs as they should be" % (len(jobs) - len(bad), len(jobs)))
    sys.exit(1 if bad or not jobs else 0)
main()
