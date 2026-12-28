#!/usr/bin/env python3
"""devices-check.py: the layer of devices and the simulated device (X172c; plan/x172_design.md 3, 5.5, 6).

Usage: devices-check.py --build S0 [--records DIR] [--program FILE] [--nolayer FILE] [--update] [--jobs N]

1. pa68devices: --help, --version, refusals (status 2), --show of every record in DIR against its NAME.show golden
   (--update writes the goldens), --set into a facts' file.
2. The program (tests/vec/place.a68), compiled natively and through C, run with each case below: the list (PA68_VEC),
   the amount (PA68_VEC_MEMORY), the tuning items, the facts' files (a cache of the check's own), the tool found or
   not.  Every run's output must be the program's .out (VEC changes time only); the layer's report (PA68_VEC_VERBOSE=1)
   must have the lines each case names and not the lines it forbids.  (X177c) Under the driver alone (plan=driver: the
   layer's placement by min_shared): the scheduler of shared memory places by the table of sites, which here says that
   host code alone uses the rows, so it would put them on the host; its placement is tests/tools/vec-check.py's.  Nothing but a record with sim.resident = device
   may leave a granule on a device: every other run's report says 0 moves, 0 host faults and 0 granules on the device.
3. No process is left behind: every run carries a mark in its environment, and no process with the mark may live
   after it (a verification that does not end is ended at its limit).
4. No library of a driver is opened where the list does not name its word, and the one it names is opened (strace,
   where it can trace its child; X176a: the check runs with the drivers' doubles first on LD_LIBRARY_PATH, --fake, so
   that no check of the repository opens a real driver), and a program that writes no VEC (--nolayer) attaches nothing
   whatever PA68_VEC says: no report, no pa68devices started.  A list that names no device starts no thread (spec/vec.md 6.2).
5. The switches (the second part of X172c): pa68c --vec and --vec-memory refuse what the layer does not understand,
   by one table of lists (against pa68devices) and one of amounts (against the layer's report); recorded in the
   program's text, natively and through C, and only where given; the recorded default and the environment over it; the
   session's switches (pa68i) and the reference interpreter's (pa68run takes them and attaches nothing); the run
   wrappers give a program the pa68devices beside them.
6. What the review of X172c found (F1 to F10): a verification that does not end, or writes its record and does not end,
   or outlives a program that ends at once or through _exit, is ended (no process left, no wait beyond probe_limit);
   pa68devices --measure ends itself at its --limit and where its parent has gone; the report waits for an attach no
   longer than probe_limit; a recorded list beyond ASCII; one judgement of lists and amounts by the drivers and the
   layer over a generated table (the review's), nothing cut; rows the compiler never places are not placed; the sim's
   arenas taken again after they were given back; a record's long line read whole; the report when no device is used.
"""
import argparse, os, random, re, shlex, shutil, subprocess, sys, tempfile, threading, time, uuid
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
                      (["--measure", "sim:a,sim:b", "--uuid", "00"], "two items for --measure"),
                      (["--verify", "verify"], "no item that names devices"), (["--measure", "verify", "--uuid", "00"], "no item that names devices"),   # (V11a)
                      (["--verify", "any"], "no word"), (["--verify", "sim:x.rec:hmm"], "the reserved selector")):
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
    # a line longer than any buffer is read whole: a comment's tail is no key (F7)
    longline = os.path.join(scratch, "longline.rec")
    open(longline, "w").write("pa68 device record 1\n[device]\nname = long\n# " + "x" * 700 + " memory.kinds = M0,M2 [given]\nmemory.total" + " " * 700 + "= 8M\n")   # (and a key's line is not cut)
    p = tool(["--show", longline], s0)
    if p.returncode != 0 or "[given]" in p.stdout or "memory.total = 8388608" not in p.stdout: fail(f"pa68devices --show of a record with a long line: {p.stdout!r}")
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
        # a capability, and the device's memory: what is given stands beside what was found, and where it would add the tool says that it is not used
        p = tool(["--set", "5049a000000200000000000000000001", "memory.total=1T", "shared.zero=no", "memory.kinds=M0,M2,M3", "memory.kinds=M0"], s0, env); text = open(facts).read()
        if p.returncode != 0 or "memory.total = 67108864 [asked]\nmemory.total = 1099511627776 [given]\n" not in text or "shared.zero = yes [verified]\nshared.zero = no [given]\n" not in text \
           or "memory.kinds = M0,M2 [verified]\nmemory.kinds = M0 [given]\n" not in text \
           or p.stderr != "pa68devices: memory.total = 1099511627776 is noted and not used: the driver says 67108864, and a value given by hand only takes away\n" \
                          "pa68devices: memory.kinds = M0,M2,M3 is noted and not used: the verification found M0,M2, and a value given by hand only takes away\n":
            fail(f"pa68devices --set of capabilities: status {p.returncode}: {p.stderr!r} {text!r}")
        for bad in (["--set", "5049a000000200000000000000000001", "sim.zero=no"], ["--set", "5049a000000200000000000000000001", "memory.total=lots"],
                    *[["--set", "5049a000000200000000000000000001", w] for w in ("driver.version=sim 1 record 0", "backend.version=sim 3", "pa68.version=1", "uuid=5049a000000200000000000000000002", "state.verification=passed",
                                                                               "state.set_aside=no", "memory.largest=1M", "fp8=no", "limits.work_group=1")],   # (what is found, or there to be read alone)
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
                   r"budget 33554432 \(32M, from PA68_VEC_MEMORY\), shared domain 2, takes VEC storage", r": 1 blocks, 80 bytes in the host's memory",
                   r": 1 blocks, 8 bytes in the host's memory", r": 1 blocks, 1048576 bytes in shared", r": 1 blocks, 16384 bytes in shared", r": 16 blocks, 1114112 bytes in shared")),
        Case("m2 through C", record="m2", lst=sim("m2"), path="c", env={"PA68_VEC_MEMORY": "32M"},
             want=(r"no shared memory: the program does not collect \(compiled through C\)", r": 1 blocks, 104857[67] bytes in the host's memory"), never=(r"in shared",)),
        Case("min_shared", lst=sim("m2"), env={"PA68_VEC_MEMORY": "32M", "PA68_VEC_TUNE": "attach=wait,min_shared=2M"},
             want=(r"1048576 bytes in the host's memory",), never=(r"in shared",)),
        Case("sites off", lst=sim("m2"), env={"PA68_VEC_MEMORY": "32M", "PA68_VEC_SITES": "off"}, want=(r"sites not counted: \d+ blocks, \d+ bytes in shared",), never=(r"site \d+ at",)),
        Case("budget share", lst=sim("m2"), env={"PA68_VEC_MEMORY": "50%"}, want=(r"budget 33554432 \(50%, from PA68_VEC_MEMORY\)",)),
        Case("budget share of the free", lst=sim("c12"), env={"PA68_VEC_MEMORY": "50%"}, want=(r"budget 1572864 \(50%, from PA68_VEC_MEMORY\)",)),
        Case("budget default", lst=sim("m2"), env={"PA68_VEC_MEMORY": "default"}, want=(r"budget 0 \(default, from PA68_VEC_MEMORY\), no shared memory: its budget is 0",), never=(r"in shared",)),
        Case("budget unset", lst=sim("m2"), want=(r"budget 0 \(default, from the default\)",)),
        Case("budget beyond", lst=sim("m2"), env={"PA68_VEC_MEMORY": "100G"}, want=(r"budget 67108864 \(100G, from PA68_VEC_MEMORY\)",)),
        Case("budget bad", lst=sim("m2"), env={"PA68_VEC_MEMORY": "lots"}, want=(r"the amount is not understood: every budget is the default \(lots\)", r"budget 0 \(default, from the default\)")),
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
        Case("more than eight devices", lst=",".join(sim(r) for r in ("four", "c8", "c7", "m2")), env={"PA68_VEC_MEMORY": "8M"},
             want=(r"passed over \(a program uses eight devices at the most\)",), never=(r"(device sim [^\n]*\n(.*\n)*?){9}",)),
        # (V11a) the reserved selector is no name of a device, wherever it stands, and a list that has it attaches nothing
        Case("hmm", lst=sim("m2", ":hmm"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"the list sim:\S*m2\.rec:hmm \(from", r"the list is not understood: nothing is attached"), never=(r"device sim",)),
        Case("hmm behind another selector", lst=sim("m2", ":0:hmm") + ",cuda", env={"PA68_VEC_MEMORY": "8M"}, want=(r"the list is not understood: nothing is attached",), never=(r"device (sim|cuda)",)),
        Case("hmm in an amount", lst=sim("m2"), env={"PA68_VEC_MEMORY": "4M,sim:hmm=8M"}, want=(r"the amount is not understood: every budget is the default \(4M,sim:hmm=8M\)", r"device sim 0 \"sim m2\".*attached")),
        Case("twice", lst=sim("m2") + "," + sim("m2"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"a device reached twice counts once",), never=(r"device sim 0 [^\n]*\n(.*\n)*pa68 vec: device sim 0 ",)),
        # (V10) four, two, two and one: the ninth is passed over, and the report says so
        Case("more devices than a program uses", lst=",".join(sim(n) for n in ("four", "c7", "c8", "m2")), env={"PA68_VEC_MEMORY": "8M"},
             want=(r"sim 0 \"sim m2\": passed over \(a program uses eight devices at the most\)", r"device sim 1 \"sim c8 accelerator\""), never=(r"device sim 0 \"sim m2\"",)),
        Case("c0b", lst=sim("c0b"), want=(r"no device \(the record cannot be read, or its library does not load\)", r"no device is used"), never=(r"device sim", r"not adopted")),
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
        Case("refused", lst=sim("limit"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"bytes in the host's memory \(shared memory was refused\)", r"in shared")),
        Case("map fail", lst=sim("map_fail"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"in shared",)),
        Case("attach fail", lst=sim("attach_fail"), want=(r"set aside: the attach failed", r"no device is used \(none was attached, or every one was set aside\): VEC is HEAP"), never=(r"in shared", r"not adopted")),
        # (X177a) the report describes each site counted from its table (format 2: what VECSITES found)
        Case("sites described", lst=sim("m2"), env={"PA68_VEC_MEMORY": "32M"}, program="used",
             want=(r"site 1 at \S*sites_used\.a68:9:20: consumers 4, host writes only before the first consumer, host reads none, escapes none",
                   r"consumer offer real op -1 at \S*sites_used\.a68:12:17: loop depth 0, in loops with the generator 0",
                   r"consumer offer real op 21 at \S*sites_used\.a68:14:26: loop depth 1, in loops with the generator 0",
                   r"consumer offer entier op -1 at \S*sites_used\.a68:16:14", r"consumer body at \S*sites_used\.a68:18:20",
                   r"site 2 at \S*sites_used\.a68:9:23: consumers 1, host writes after a consumer, host reads none, escapes none",
                   r"site 3 at \S*sites_used\.a68:10:19: consumers 2, host writes only before the first consumer",
                   r"consumer offer widen op 0 at \S*sites_used\.a68:15:15", r"consumer offer int op 21 at \S*sites_used\.a68:17:19")),
        Case("rows never placed", lst=sim("m2"), env={"PA68_VEC_MEMORY": "8M"}, program="files",
             want=(r": 1 blocks, 32000 bytes in shared", r": 1 blocks, 9600 bytes in the host's memory"), never=(r"9600 bytes in shared",)),
        Case("arenas taken again", lst=sim("m2"), env={"PA68_VEC_MEMORY": "64M"}, program="large",
             want=(r"bytes in shared",), never=(r"shared memory was refused",)),
        Case("async", lst=sim("delay"), env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_TUNE": "attach=async"},
             want=(r"set aside: the program ended before its verification", r"no device is used"), never=(r"site \d+ at", r"in shared")),
        Case("wait", lst=sim("delay"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"1048576 bytes in shared",)),
        Case("resident", lst=sim("resident"), env={"PA68_VEC_MEMORY": "16M"}, want=(r"host faults [1-9]", r"in shared", r"granules on the device [1-9]"), resident=True),
        # (X172d) what lies on a device comes home before a C function is called (a system call given it would fail)
        Case("home before a C function", lst=sim("resident"), env={"PA68_VEC_MEMORY": "16M"}, program="home", want=(r"home [1-9]", r"4096 bytes in shared"), resident=True),
        Case("home before a C function that may wait", lst=sim("resident"), env={"PA68_VEC_MEMORY": "16M"}, program="home_waits",
             want=(r"home [1-9]", r"4096 bytes in shared"), resident=True),
        Case("arenas given back on the device", lst=sim("resident"), env={"PA68_VEC_MEMORY": "64M"}, program="large",
             want=(r"given back [1-9]", r"granules on the device [1-9]", r"granules that lie on a device"), resident=True),
        Case("collections", lst=sim("m2"), env={"PA68_VEC_MEMORY": "8M", "PA68_GC": "stress,verbose"},
             want=(r"discards [1-9]", r"pa68 gc: domain 2: .*, 0 collections found its list not taken")),
        Case("cuda", lst="cuda", want=(r"device cuda 0 \"a fake CUDA device\" \(gpu, uuid fafbfcfdfeff00010203040506070809, by cuda\): attached",),
             never=(r"device sim",)),
        Case("opencl, then cuda: one device", lst="opencl,cuda", want=(r"a device reached twice counts once; this view is taken \(\"a fake CUDA device\"\)",
             r"device cuda 0 \"a fake CUDA device\""), never=(r"device opencl 0 ",)),
        Case("opencl and more", lst="cuda,opencl:gpu," + sim("m2"), env={"PA68_VEC_MEMORY": "8M"},
             want=(r"device cuda 0 \"a fake CUDA device\" \(gpu, uuid fafbfcfdfeff00010203040506070809, by cuda\): attached",
                   r"opencl: a device reached twice counts once; the view already attached is kept \(\"a fake OpenCL device\"\)", r"device sim 0 \"sim m2\""), never=(r"device opencl 0 ",)),
        Case("opencl, not selected", lst="opencl:cpu", want=(r"opencl 0 \"a fake OpenCL device\": not selected by the list's selectors",),
             never=(r"device opencl",)),
        Case("any", lst=sim("m2") + ",any", want=(r"the list sim:\S*m2\.rec,any \(from", r"the list is not understood: nothing is attached"), never=(r"device sim",)),
        Case("verify alone", lst="verify", want=(r"the list verify \(from PA68_VEC\)", r"no device is used"), never=(r"not understood", r"device sim")),
        Case("verify beside a library", lst="verify," + sim("m2"), env={"PA68_VEC_MEMORY": "8M"}, want=(r"device sim 0 \"sim m2\".*attached", r"in shared"), never=(r"not understood",)),
        Case("bad list", lst="frobnicate", want=(r"the list frobnicate \(from PA68_VEC\)", r"the list is not understood: nothing is attached"), never=(r"device sim",)),
        Case("bad tune", lst=sim("m2"), env={"PA68_VEC_TUNE": "attach=wait,frobnicate=1"}, want=(r"PA68_VEC_TUNE: frobnicate=1 is no item of this release",)),
        Case("facts written", lst=sim("m2"), cache="facts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""},
             want=(r"facts: verified now, kept in .*/pa68/devices/5049a000000200000000000000000001\.record",)),
        Case("facts read", lst=sim("m2"), cache="facts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""},
             want=(r"facts: from .*/5049a000000200000000000000000001\.record",)),
        Case("facts of another version", lst=sim("m2"), cache="facts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""}, before="another version",
             want=(r"facts: .*5049a000000200000000000000000001\.record refused \(another version\); verified now, kept in",)),
        Case("facts of another format", lst=sim("m2"), cache="facts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""}, before="another format",
             want=(r"refused \(no record of this format; what was given there by hand is lost\); verified now, kept in",)),
        # a facts' file in which the shared memory is verified and its being zero is not: only what is verified is leaned on
        Case("facts without zero", lst=sim("lie_zero"), cache="handfacts", env={"PA68_VEC_MEMORY": "8M", "PA68_VEC_CACHE": ""}, before="hand facts",
             want=(r"facts: from .*5049a000000400000000000000000001\.record", r"usable M0,M2; fresh shared memory zero: not known \(filled\)", r"in shared")),
        Case("facts not kept", lst=sim("m2"), cache="nocache", env={"PA68_VEC_MEMORY": "8M"}, before="no file wanted",
             want=(r"facts: verified now, not kept \(PA68_VEC_CACHE=off\)",)),
        Case("recorded", path="rec-native", want=(r"the list sim:.*m2\.rec \(from --vec\)", r"budget 8388608 \(8M, from --vec-memory\), shared domain 2", r"in shared")),
        Case("recorded, none over it", path="rec-native", lst="none", want=(r"nothing attached",), never=(r"device sim",)),
        Case("recorded, another list over it", path="rec-native", lst=sim("c2"), want=(r"\(from PA68_VEC\)", r"device sim 0 \"sim c2 copies\"")),
        Case("recorded, another amount over it", path="rec-native", env={"PA68_VEC_MEMORY": "16M"}, want=(r"budget 16777216 \(16M, from PA68_VEC_MEMORY\)",)),
        Case("recorded through C", path="rec-c", want=(r"\(from --vec\)", r"budget 8388608 \(8M, from --vec-memory\), no shared memory: the program does not collect")),
    ]

LISTS = (("", 0), ("none", 0), ("sim:x.rec", 0), ("sim", 2), ("sim:", 2), ("cuda", 0), ("cuda:0:gpu", 0), ("any", 2), ("any:0", 2), ("frob", 2),
         ("sim:a,,cuda", 2), ("cuda:", 2), ("cuda:1:2:3:4:5:6", 0), ("cuda:1:2:3:4:5:6:7", 2), ("none,cuda", 2), ("opencl:" + "n" * 63, 0),
         ("opencl:" + "n" * 64, 2), ("sim:" + "f" * 255, 0), ("sim:" + "f" * 256, 2), ("cuda,", 2), (",cuda", 2),
         # (V11a) verify has no selector and no FILE, and stands with library words or alone; any is no word; hmm is no selector and no name, but a file may be called so
         ("verify", 0), ("verify,cuda", 0), ("cuda,verify", 0), ("verify,verify", 0), ("verify:", 2), ("verify:0", 2), ("verify:x.rec", 2), ("verify:copies", 2),
         ("Verify", 2), ("verify,none", 2), ("none,verify", 2), ("cuda,any", 2), ("verify,any,opencl", 2), ("cuda,any:0", 2),
         ("opencl:hmm", 2), ("cuda:hmm", 2), ("cuda:0:hmm", 2), ("cuda:hmm:0", 2), ("cuda:copies:hmm", 2), ("opencl,cuda:hmm", 2), ("sim:x.rec:hmm", 2),
         ("sim:hmm", 0), ("sim:hmm:hmm", 2), ("opencl:hmm2", 0), ("opencl:HMM", 0), ("cuda," * 7 + "verify", 0), ("cuda," * 8 + "verify", 2))
AMOUNTS = (("8M", 1), ("1.5G", 1), ("50%", 1), ("100%", 1), ("100.0%", 1), ("100.5%", 0), ("default", 1), ("1.", 0), (".5M", 0), ("-1M", 0),
           ("1e3", 0), ("inf", 0), ("8M,sim:1=4M", 1), ("sim:1=", 0), ("=4M", 0), ("any=4M", 0), ("8X", 0), (" 8M", 0), ("8m", 1), ("0x10", 0),
           ("4096", 1), ("cuda:gpu=2G,default", 1), ("", 0), ("2T", 1), ("8M,", 0),
           ("verify=4M", 0), ("8M,verify=4M", 0), ("verify", 0), ("cuda:hmm=4M", 0), ("8M,cuda:gpu:hmm=4M", 0), ("sim:hmm=4M", 0), ("cuda:HMM=4M", 1))

def check_refused(s0, jobs):
    """(V8a0) memory refused at every early call of a verification: the device has a record that says so, and the tool ends by itself (what it had was
    given back twice, and the C library ended it on the program's standard error).
    (V9a) One refusal alone is no reason to say no: what lies free goes back to the driver, which is asked again; it must refuse from that call on"""
    def one(job):
        library, word, k = job
        p = run_limited([os.path.join(s0, "pa68devices"), "--verify", library], 120, env=dict(os.environ, PA68_VEC_CACHE="off", PA68_FAKE_DRIVER="%s:%d" % (word, k))); said = p.stdout + p.stderr
        if p.returncode not in (0, 1) or "free()" in said: fail(f"pa68devices --verify {library}, {word}:{k}: status {p.returncode}: {said[-200:]!r}")
        if word == "alloc_from" and 2 <= k <= 4 and "failed: buffers of 8388608 bytes refused" not in said: fail(f"pa68devices --verify {library}, a buffer refused at call {k}: {said[-200:]!r}")
    with ThreadPoolExecutor(max_workers=jobs) as pool: list(pool.map(one, [(l, w, k) for l in ("opencl", "cuda") for w in ("alloc", "alloc_from") for k in range(1, 9)]))
def check_long(exe, expected, s0, scratch):
    """a record file whose name has the most bytes that a list may give (255): its device is verified and does its work, for the item is handed on whole; and of
    more notes than the report keeps it says how many it left out"""
    d = os.path.join(scratch, "long"); os.makedirs(d); path = "x" * 120 + "/" + "r" * 134; os.mkdir(os.path.join(d, "x" * 120))
    shutil.copy("tests/vec/records/m2.rec", os.path.join(d, path)); base = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC")}
    base.update(PA68_VEC_VERBOSE="1", PA68_VEC_CACHE="off", PA68_DEVICES=os.path.join(s0, "pa68devices"), PA68_VEC_TUNE="attach=wait")
    p = run_limited([exe], 120, env=dict(base, PA68_VEC="sim:" + path), cwd=d)
    if p.returncode != 0 or p.stdout != expected or "attached" not in p.stderr or "set aside" in p.stderr or "facts: verified now" not in p.stderr: fail(f"a record file whose name has 255 bytes: status {p.returncode}: {p.stderr[-500:]!r}")
    text = open("tests/vec/records/m2.rec").read(); one = text[text.index("[device]"):]; four = os.path.join(d, "four.rec")
    open(four, "w").write("pa68 device record 1\n" + "".join(re.sub(r"(?m)^uuid = .*$", "uuid = 5049a000-0999-0000-0000-%012d" % k, one).split("[host]")[0] for k in range(4)))
    p = run_limited([exe], 120, env=dict(base, PA68_VEC=",".join(["sim:" + four + ":nosuch"] * 8))); n = p.stderr.count("not selected by the list's selectors")
    if p.returncode != 0 or n != 24 or "pa68 vec: 8 notes like these are left out\n" not in p.stderr: fail(f"32 notes in a report that keeps 24: status {p.returncode}, {n} told: {p.stderr[-400:]!r}")

def check_renew(s0, jobs):
    """(V9e) CUDA's one call that takes pages to the device without their contents: proven by values for this driver before anything uses it.  A driver whose call
    takes effect late, or refuses it, has a record that says no, and every other measurement of shared memory; the right one says yes, with its two times"""
    def one(word):
        p = run_limited([os.path.join(s0, "pa68devices"), "--measure", "cuda", "--uuid", "fafbfcfdfeff00010203040506070809"], 120, env=dict(os.environ, PA68_VEC_CACHE="off", **({"PA68_FAKE_DRIVER": word} if word else {}))); said = p.stdout + p.stderr
        want = "yes" if not word else "no"
        if p.returncode != 0 or f"shared.renew = {want} [verified]" not in said or "shared.move_in_bw = " not in said or ("shared.renew_bw = " in said) != (not word):
            fail(f"pa68devices --measure cuda, {word or 'the call as it is'}: status {p.returncode}, shared.renew = {want} expected with the moves' rates: {said[-400:]!r}")
    with ThreadPoolExecutor(max_workers=jobs) as pool: list(pool.map(one, ["", "renew_late", "renew_wide", "renew:1", "renew:9"]))


def check_session(session_tool, s0, records, program, flags):
    """the session: its switches, checked and handed to the layer (SESSION_TOOL: the stage-0 pa68i, or the stage-1 one
    that an installation ships, D108, whose switches reach the layer through src/sysio/vecsession.c as stage 0's do)"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC")}
    env.update({"PA68_VEC_VERBOSE": "1", "PA68_VEC_TUNE": "attach=wait,plan=driver", "PA68_VEC_CACHE": "off", "PA68_DEVICES": os.path.join(s0, "pa68devices")})
    session = flags.split() + ["--vec=sim:" + os.path.join(records, "m2.rec"), "--vec-memory=8M"]
    p = run_limited([session_tool, "--native"] + session, 300, env=env, input="REF [] INT v = VEC [1 : 20000] INT\nv[20000] := 5\nv[20000] + 1\n")
    if p.returncode != 0 or "+6" not in p.stdout or not re.search(r"\(from --vec\)", p.stderr) or not re.search(r"budget 8388608 \(8M, from --vec-memory\)", p.stderr) \
       or not re.search(r"160000 bytes in shared", p.stderr) or not re.search(r"consumers 0, host writes none, host reads none, escapes code compiled apart", p.stderr):
        fail(f"pa68i --native --vec: status {p.returncode}: {p.stdout[-200:]!r} {p.stderr[-600:]!r}")
    # the session's --vec without --vec-memory: the default budget (an empty amount of its own is none)
    p = run_limited([session_tool, "--native"] + flags.split() + ["--vec=sim:" + os.path.join(records, "m2.rec")], 300, env=env,
                    input="REF [] INT v = VEC [1 : 20000] INT\nv[1] := 1\n")
    if p.returncode != 0 or "is not understood" in p.stderr or not re.search(r"budget 0 \(default, from the default\)", p.stderr):
        fail(f"pa68i --native --vec without --vec-memory: status {p.returncode}: {p.stderr[-400:]!r}")
    # a --vec behind the program's file is the program's own argument, not the session's switch
    p = run_limited([session_tool, "--native"] + flags.split() + [program, "--vec=sim:" + os.path.join(records, "m2.rec")], 300, env=env)
    if p.returncode != 0 or "nothing attached" not in p.stderr: fail(f"pa68i FILE --vec=...: status {p.returncode}, the program's argument taken for the session's switch: {p.stderr[-300:]!r}")
    # only --native attaches: an interpreting session and a tool that answers --help or --version leave the devices that PA68_VEC names alone.
    # --native counts where it is the session's switch: not as the value of another switch, behind the program's file or behind --
    # (there it is a program's file, which nobody has: status 2)
    named = dict(env, PA68_VEC="sim:" + os.path.join(records, "m2.rec")); vec = "REF [] INT v = VEC [1 : 20000] INT\nv[20000] := 5\nv[20000] + 1\n"
    for args, attaches, says in ((["--native"], True, "+6"), ([], False, "+6"), (["--help"], False, "Switches:"), (["--native", "--help"], False, "Switches:"),
                                 (["--version"], False, "Foundation"), (["--native", "--version"], False, "Foundation"), (["-I", "--native"], False, "+6"),
                                 (["-I", "--help", "--native"], True, "+6"), (["-L", "--native"], False, "+6"),
                                 ([program, "--native"], False, ""), (["--native", program, "--help"], True, ""), (["--", "--native"], False, "")):
        p = run_limited([session_tool] + flags.split() + args, 300, env=named, input=vec)
        if p.returncode != (2 if args[:1] == ["--"] else 0) or says not in p.stdout or ("pa68 vec: device sim" in p.stderr) != attaches:
            fail(f"pa68i {' '.join(args)} with PA68_VEC: status {p.returncode}, devices {'expected' if attaches else 'attached though it uses none'}: {p.stdout[-120:]!r} {p.stderr[-300:]!r}")

def check_switches(s0, records, program, flags, exes, scratch, jobs):
    """the values the drivers take, against the layer's rule; the texts with and without the switches; the session and the
    reference interpreter; the wrapper's tool"""
    tiny = os.path.join(scratch, "tiny.a68"); open(tiny, "w").write("BEGIN VEC [1 : 4] INT v; v[1] := 1; print (v[1]) END\n")
    def one_list(item):
        value, want = item
        c = run_limited([os.path.join(s0, "pa68c")] + flags.split() + ["--vec=" + value, tiny, "-o", os.path.join(scratch, "tiny.c")], 300)
        d = tool([value], s0, dict(os.environ, PA68_VEC_CACHE="off"))
        if c.returncode != want or d.returncode != want:
            fail(f"--vec={value!r}: pa68c ends with {c.returncode}, pa68devices with {d.returncode}, {want} expected of both")
        # (V11a) the same list by PA68_VEC: a program attaches nothing of one that the tools refuse, and says so
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC")}
        env.update({"PA68_VEC": value, "PA68_VEC_VERBOSE": "1", "PA68_VEC_TUNE": "attach=wait,plan=driver", "PA68_VEC_CACHE": "off", "PA68_DEVICES": os.path.join(s0, "pa68devices")})
        p = run_limited([exes["native"]], 120, env=env, cwd=scratch); refused = "is not understood: nothing is attached" in p.stderr
        if p.returncode != 0 or refused != (want == 2) or (refused and re.search(r"pa68 vec: device ", p.stderr)):
            fail(f"PA68_VEC={value!r}: status {p.returncode}, the layer {'refuses' if refused else 'takes'} it, {'refused' if want else 'taken'} expected: {p.stderr[-300:]!r}")
    def one_amount(item):
        value, ok = item
        c = run_limited([os.path.join(s0, "pa68c")] + flags.split() + ["--vec-memory=" + value, tiny, "-o", os.path.join(scratch, "tiny.c")], 300)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC")}
        env.update({"PA68_VEC": "sim:" + os.path.join(records, "m2.rec"), "PA68_VEC_MEMORY": value, "PA68_VEC_VERBOSE": "1", "PA68_VEC_TUNE": "attach=wait,plan=driver",
                    "PA68_VEC_CACHE": "off", "PA68_DEVICES": os.path.join(s0, "pa68devices")})
        p = run_limited([exes["native"]], 120, env=env, cwd=scratch)
        refused = "is not understood" in p.stderr
        if (c.returncode == 0) != bool(ok) or refused == bool(ok):
            fail(f"--vec-memory={value!r}: pa68c ends with {c.returncode}, the layer {'refuses' if refused else 'takes'} it; {'taken' if ok else 'refused'} expected of both")
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(one_list, LISTS)); list(pool.map(one_amount, AMOUNTS))
    # the texts: the defaults only where given, natively and through C
    for native, ext in ((True, ".s"), (False, ".c")):
        for given, args in ((False, []), (True, ["--vec=cuda", "--vec-memory=50%"])):
            out = os.path.join(scratch, "text" + ("given" if given else "plain") + ext)
            p = run_limited([os.path.join(s0, "pa68c")] + flags.split() + (["--native"] if native else []) + args + [program, "-o", out], 600)
            text = open(out).read() if p.returncode == 0 and os.path.exists(out) else ""
            has = "pa_vec_default" in text and "pa_vec_memory_default" in text and '"cuda"' in text and '"50%"' in text
            if p.returncode != 0 or has != given:
                fail(f"pa68c {'--native ' if native else ''}{' '.join(args)}: status {p.returncode}, the recorded defaults {'there' if has else 'not there'}")
            if not given and ("pa_vec_default" in text or "pa_vec_memory_default" in text): fail(f"a text compiled without --vec names the defaults ({ext})")
    check_session(os.path.join(s0, "pa68i"), s0, records, program, flags)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC")}   # (the environment of the session's runs, which those below take too)
    env.update({"PA68_VEC_VERBOSE": "1", "PA68_VEC_TUNE": "attach=wait,plan=driver", "PA68_VEC_CACHE": "off", "PA68_DEVICES": os.path.join(s0, "pa68devices")})
    # a list whose file has a blank, a quote and a backslash in its name, recorded in the text and read back exactly
    odd = os.path.join(scratch, 'm 2"q\\\u00e9\u20ac.rec'); shutil.copyfile(os.path.join(records, "m2.rec"), odd)   # (F4: beyond ASCII too)
    for wrapper, tag in (("pa68nc", "n"), ("pa68cc", "c")):
        exe = os.path.join(scratch, "odd." + tag)
        q = run_limited([os.path.join(s0, wrapper)] + flags.split() + ["--vec=sim:" + odd, program, "-o", exe], 600)
        r = run_limited([exe], 120, env=env, cwd=scratch) if q.returncode == 0 else q
        if r.returncode != 0 or 'device sim 0 "sim m2"' not in r.stderr: fail(f"{wrapper} --vec with an odd file name: status {r.returncode}: {r.stderr[-300:]!r}")
    for tool_name, extra in (("pa68i", []), ("pa68run", [program])):
        for bad in ("--vec=frob", "--vec-memory=lots", "--vec=any", "--vec=cuda:hmm", "--vec-memory=cuda:hmm=1M"):   # (V11a: the last three)
            p = run_limited([os.path.join(s0, tool_name)] + flags.split() + [bad] + extra, 120)
            if p.returncode != 2: fail(f"{tool_name} {bad}: status {p.returncode}, 2 expected")
    p = run_limited([os.path.join(s0, "pa68run")] + flags.split() + ["--vec=cuda", "--vec-memory=8M", program], 600, env=env)
    if p.returncode != 0 or p.stdout != open(program[:-4] + ".out").read() or "pa68 vec" in p.stderr: fail(f"pa68run --vec: status {p.returncode}: {p.stderr[-300:]!r}")
    # the run wrappers: the pa68devices beside them, where PA68_DEVICES names none
    env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC") and k != "PA68_DEVICES"}
    env.update({"PA68_VEC": "sim:" + os.path.join(records, "m2.rec"), "PA68_VEC_MEMORY": "8M", "PA68_VEC_VERBOSE": "1", "PA68_VEC_TUNE": "attach=wait,plan=driver",
                "PA68_VEC_CACHE": "off", "PATH": "/usr/bin:/bin"})
    for wrapper in ("pa68nrun", "pa68crun", "pa68jrun"):
        p = run_limited([os.path.join(s0, wrapper)] + flags.split() + [program], 600, env=env)
        if p.returncode != 0 or "facts: verified now" not in p.stderr: fail(f"{wrapper} without PA68_DEVICES: status {p.returncode}: {p.stderr[-400:]!r}")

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
    env.update({"PA68_DEVICES": os.path.join(s0, "pa68devices"), "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "1", "PA68_VEC_TUNE": "attach=wait,plan=driver",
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
    if c.before == "hand facts":   # the versions the sim announces: its record's text by FNV-1a, PA/68's from the tool
        h = 1469598103934665603
        for byte in open(c.lst[4:], "rb").read(): h = ((h ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
        version = tool(["--version"], s0).stdout.split()[2].rstrip(",")
        hand = os.path.join(env["XDG_CACHE_HOME"], "pa68", "devices", "5049a000000400000000000000000001.record")
        os.makedirs(os.path.dirname(hand), exist_ok=True)
        open(hand, "w").write("pa68 device record 1\n[device]\nuuid = 5049a000000400000000000000000001 [asked]\n"
                              "driver.version = sim 1 record %016x [asked]\nbackend.version = sim 3 [asked]\npa68.version = %s [verified]\n"
                              "memory.kinds = M0,M2 [verified]\nstate.verification = passed [verified]\nstate.measured_with = a hand [measured]\n" % (h, version))
    run_dir = tempfile.mkdtemp(dir=scratch)
    if c.program: exe, expected = PROGRAMS[c.program]
    p = run_limited([exe], 120, env=env, cwd=run_dir)
    report = "\n".join(l for l in p.stderr.splitlines() if l.startswith("pa68 vec:") or l.startswith("pa68 gc: domain"))
    where = f"{c.name} ({c.path})"
    if p.returncode != 0: fail(f"{where}: status {p.returncode}: {p.stderr[-400:]!r}")
    if p.stdout != expected: fail(f"{where}: the output differs from the .out file: {p.stdout!r}")
    for w in c.want:
        if not re.search(w, report): fail(f"{where}: the report has no line like {w!r}:\n{report}")
    # (X172d) the word native code asks before a C function counts what the backends say lies on their devices
    on = [int(x) for x in re.findall(r"granules on the device (\d+)", report)]
    away = re.search(r"granules that lie on a device \(the word asked before a C function\): (-?\d+)", report)
    if away and int(away.group(1)) != sum(on): fail(f"{where}: {away.group(1)} granules away by the word, {sum(on)} by the devices:\n{report}")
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
    # (X176a) the list names a library: its library (the double's, found first) is opened and no other; else none is
    fakes = os.environ.get("LD_LIBRARY_PATH", "")
    for lst, opened in (("cuda", ("libcuda",)), ("opencl", ("libOpenCL",)), ("sim:" + os.path.join(records, "m2.rec"), ()), ("none", ()),
                        ("cuda:0,opencl:gpu,sim:" + os.path.join(records, "m2.rec"), ("libOpenCL", "libcuda"))):
        env = dict(os.environ, PA68_VEC=lst, PA68_DEVICES=os.path.join(s0, "pa68devices"), PA68_VEC_CACHE="off", PA68_VEC_TUNE="attach=wait,plan=driver")
        p = run_limited([strace, "-f", "-e", "trace=open,openat,execve", "-o", out, exe], 120, env=env, cwd=scratch)
        trace = open(out).read() if os.path.exists(out) else ""
        if p.returncode != 0 or not trace: fail(f"strace with PA68_VEC={lst}: status {p.returncode}")
        for lib in ("libcuda", "libOpenCL", "libnvidia", "/dev/nvidia"):
            lines = [l for l in trace.split("\n") if lib in l and "ENOENT" not in l]
            if lib not in opened and lines: fail(f"PA68_VEC={lst}: {lib} was opened: {lines[0][:200]!r}")
            if lib in opened and not any(d and d in l for l in lines for d in fakes.split(":")): fail(f"PA68_VEC={lst}: the double's {lib} was not opened")
    for lst, threads in (("none", 0), ("", 0), ("verify", 0), ("junk", 0), ("cuda:hmm", 0), ("sim:" + os.path.join(records, "m2.rec"), 1)):   # (the last: that a thread is seen at all)
        env = dict(os.environ, PA68_VEC=lst, PA68_DEVICES=os.path.join(s0, "pa68devices"), PA68_VEC_CACHE="off", PA68_WORKERS="1"); env.pop("PA68_VEC_TUNE", None)
        if os.path.exists(out): os.remove(out)
        p = run_limited([strace, "-f", "-e", "trace=clone,clone3,fork,vfork", "-o", out, exe], 120, env=env, cwd=scratch)
        made = len(re.findall(r"(?:clone3?|v?fork)\(", open(out).read())) if os.path.exists(out) else -1
        if p.returncode != 0 or made < threads or made > 0 and not threads: fail(f"PA68_VEC={lst!r}: {made} threads or processes begun, {'some' if threads else 'none'} expected (status {p.returncode})")
    return "a driver's library opened (the double's) where the list names its word and only there; no thread for a list without a device"

def check_carried(exe, expected, records, s0, scratch):
    """what a person took away from a device goes on counting when the facts' file is written anew: a program's run that refuses it (another version, cut off, another format), twice in a row,
    and pa68devices --measure; the report and the tool name it, --verify too.  A rate that was given goes: it is measured anew"""
    uuid, m2 = "5049a000000200000000000000000001", "sim:" + os.path.join(records, "m2.rec"); cache = os.path.join(scratch, "carried"); path = os.path.join(cache, "pa68", "devices", uuid + ".record")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC")}; env["XDG_CACHE_HOME"] = cache
    def dev(*args):
        p = tool(list(args), s0, env)
        if p.returncode != 0: fail(f"carried over: pa68devices {' '.join(args)}: status {p.returncode}: {p.stderr[-300:]!r}")
        return p
    def program(where, want, never=()):
        p = run_limited([exe], 120, env=dict(env, PA68_VEC=m2, PA68_VEC_MEMORY="8M", PA68_DEVICES=os.path.join(s0, "pa68devices"), PA68_VEC_VERBOSE="1", PA68_VEC_TUNE="attach=wait,plan=driver"), cwd=scratch)
        if p.returncode != 0 or p.stdout != expected: fail(f"carried over, {where}: status {p.returncode}, {p.stdout[-100:]!r} {p.stderr[-300:]!r}")
        for w in want:
            if not re.search(w, p.stderr): fail(f"carried over, {where}: the report has no line like {w!r}: {p.stderr[:1500]!r}")
        for w in never:
            if re.search(w, p.stderr): fail(f"carried over, {where}: the report has a line like {w!r}")
    def file_has(where, lines, never=()):
        text = open(path).read()
        for l in lines:
            if l + "\n" not in text: fail(f"carried over, {where}: the file has no line {l!r}: {text!r}")
        for l in never:
            if l in text: fail(f"carried over, {where}: the file has {l!r}")
    GIVEN = ["memory.kinds = M0,M2 [verified]\nmemory.kinds = M0 [given]", "memory.total = 67108864 [asked]\nmemory.total = 1048576 [given]"]
    def counts(over): return [rf"sim 0: memory\.kinds = M0 is given{over} and counts: the verification found M0,M2; to take it back: pa68devices --set {uuid} memory\.kinds=M0,M2",
                              rf"sim 0: memory\.total = 1048576 is given{over} and counts: the driver says 67108864; to take it back: pa68devices --set {uuid} memory\.total=67108864", r"usable M0; "]
    OVER = ", carried over from the refused facts,"
    dev("--measure", m2, "--uuid", uuid); dev("--set", uuid, "memory.kinds=M0", "memory.total=1M", "rate.binary64=2e11"); file_has("given", GIVEN + ["rate.binary64 = 2e+11 [given]"])
    program("the file as it is", counts("") + [r"facts: from "], [OVER])
    for turn, version in (("once", "0.0.0"), ("twice", "0.0.1")):
        open(path, "a").write("" if turn == "once" else "fp99 = no [given]\ndriver.version = 7 [given]\n"); s = open(path).read(); open(path, "w").write(re.sub(r"pa68\.version = [^\[]*\[", "pa68.version = %s [" % version, s))
        program("another version, " + turn, counts(OVER) + [r"facts: \S+ refused \(another version\); verified now, kept in "] + ([] if turn == "once" else
                [r"sim 0: fp99 = no, given by hand, is passed over: this version knows no such key", r"sim 0: driver\.version = 7, given by hand, is passed over: that is found, and never given"]), [r"is lost"])
        file_has("another version, " + turn, GIVEN, ["rate.binary64 = 2e+11", "fp99", "[given]\ndriver.version", version])
        program("behind another version, " + turn, counts("") + [r"facts: from "], [OVER])
    whole = open(path).read(); open(path, "w").write(whole[:whole.index("memory.kinds = M0 [given]")])   # (cut off between the two)
    program("a file cut off", [r"facts: \S+ refused \(it is cut off; what else was given there by hand is lost\); verified now", r"memory\.total = 1048576 is given" + OVER + " and counts", r"usable M0,M2; "], [r"memory\.kinds = \S+ is given"])
    file_has("a file cut off", GIVEN[1:], ["memory.kinds = M0 [given]"])
    dev("--set", uuid, "memory.kinds=M0"); s = open(path).read(); open(path, "w").write(s.replace("pa68 device record 1", "pa68 device record 0"))
    program("another format", counts(OVER) + [r"refused \(no record of this format; what else was given there by hand is lost\)"]); file_has("another format", GIVEN)
    p = dev("--measure", m2, "--uuid", uuid); file_has("measured again by hand", GIVEN)
    if "memory.kinds = M0 [given]" not in p.stdout or p.stderr: fail(f"carried over: pa68devices --measure: {p.stdout[-600:]!r} {p.stderr!r}")
    p = tool(["--verify", m2], s0, env)
    for l in (f"given by hand: memory.kinds = M0 (the verification found M0,M2); to take it back: pa68devices --set {uuid} memory.kinds=M0,M2\n", f"given by hand: memory.total = 1048576 (the driver says 67108864); to take it back: "):
        if l not in p.stdout: fail(f"pa68devices --verify names no {l!r}: {p.stdout[-900:]!r}")
    dev("--set", uuid, "memory.kinds=M0,M2", "memory.total=64M"); program("taken back", [r"usable M0,M2; ", r"facts: from "], [r"is given"])

PROGRAMS = {}   # name: (executable, expected output), the programs of tests/vec/devices and the recursion of tests/limits

def left_behind(mark, grace=3.0):
    """the processes that carry the mark a while after a run (a child that its parent's end kills is gone in a moment)"""
    end = time.time() + grace
    while True:
        left = processes_marked(mark)
        if not left or time.time() > end: return left
        time.sleep(0.1)

def check_hangs(s0, records, scratch):
    """F1 to F3: a verification never outlives the program, nothing waits beyond probe_limit"""
    fake = os.path.join(scratch, "stuck_devices.sh")   # a tool that writes its record and then does not end (a process stuck at its exit)
    open(fake, "w").write("#!/bin/sh\nprintf 'pa68 device record 1\\n[device]\\nmemory.kinds = M0,M2 [verified]\\n'\nexec sleep 40\n")
    os.chmod(fake, 0o755)
    slow = os.path.join(scratch, "slow.rec"); open(slow, "w").write("pa68 device record 1\n[device]\nname = slow\nmemory.kinds = M0,M2\nsim.attach_delay = 30\n")
    def run(name, exe, env_extra, at_most, want=(), status=0, stack_kib=None):
        mark = uuid.uuid4().hex
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_VEC")}
        env.update({"PA68_DEVICES": os.path.join(s0, "pa68devices"), "PA68_VEC_CACHE": "off", "PA68_VEC_CHECK_MARK": mark})
        env.update(env_extra)
        cmd = [exe] if stack_kib is None else ["bash", "-c", "ulimit -s %d; exec %s" % (stack_kib, shlex.quote(exe))]   # (a small stack: the recursion ends soon)
        t0 = time.time(); p = run_limited(cmd, 120, env=env, cwd=scratch); took = time.time() - t0
        if p.returncode != status: fail(f"{name}: status {p.returncode}, {status} expected: {p.stderr[-300:]!r}")
        if took > at_most: fail(f"{name}: it took {took:.1f} s, at most {at_most} s expected")
        for w in want:
            if not re.search(w, p.stderr): fail(f"{name}: the report has no line like {w!r}: {p.stderr[-600:]!r}")
        left = left_behind("PA68_VEC_CHECK_MARK=" + mark)
        if left: fail(f"{name}: processes left behind: {left}")
    m2, hang = "sim:" + os.path.join(records, "m2.rec"), "sim:" + os.path.join(records, "c0c_hang.rec")
    soon, deep = PROGRAMS["soon"][0], PROGRAMS["recursion"][0]
    run("a tool stuck at its exit, attach=wait", soon, {"PA68_VEC": m2, "PA68_DEVICES": fake, "PA68_VEC_TUNE": "attach=wait,probe_limit=1", "PA68_VEC_VERBOSE": "1"}, 15,
        want=(r"set aside: its verification did not end within 1 s",))
    run("a tool stuck at its exit, the report", soon, {"PA68_VEC": m2, "PA68_DEVICES": fake, "PA68_VEC_TUNE": "probe_limit=1", "PA68_VEC_VERBOSE": "1"}, 15)
    closed = os.path.join(scratch, "closed_devices.sh")   # a tool that writes its record, closes its output, and does not end (F2: its end is waited for until the limit)
    open(closed, "w").write("#!/bin/sh\nprintf 'pa68 device record 1\\n[device]\\nmemory.kinds = M0,M2 [verified]\\n'\nexec >/dev/null\nexec sleep 40\n")
    os.chmod(closed, 0o755)
    run("a tool that closes its output and does not end, attach=wait", soon, {"PA68_VEC": m2, "PA68_DEVICES": closed, "PA68_VEC_TUNE": "attach=wait,probe_limit=1", "PA68_VEC_VERBOSE": "1"}, 15,
        want=(r"set aside: its verification did not end within 1 s",))
    run("an attach of 30 s, the report", soon, {"PA68_VEC": "sim:" + slow, "PA68_VEC_TUNE": "probe_limit=1", "PA68_VEC_VERBOSE": "1"}, 15,
        want=(r"the devices were not attached when the program ended",))
    for k in range(5):
        run(f"a program that ends at once, a verification that does not end ({k + 1})", soon, {"PA68_VEC": hang}, 15)
    run("a verification that does not end, the report", soon, {"PA68_VEC": hang, "PA68_VEC_VERBOSE": "1"}, 15)
    for k in range(3):
        run(f"a program that ends by status 71, a verification that does not end ({k + 1})", deep, {"PA68_VEC": hang}, 60, status=71, stack_kib=65536)
    # pa68devices --measure by itself: it ends at its --limit, and at once where the process named as its parent is not
    hang_file = os.path.join(records, "c0c_hang.rec")
    t0 = time.time(); p = run_limited([os.path.join(s0, "pa68devices"), "--measure", "sim:" + hang_file, "--uuid", "5049a000c0c100000000000000000001", "--limit", "1"], 60)
    if time.time() - t0 > 10 or p.returncode == 0: fail(f"pa68devices --measure --limit 1 on a hanging device: status {p.returncode} after {time.time() - t0:.1f} s")
    t0 = time.time(); p = run_limited([os.path.join(s0, "pa68devices"), "--measure", "sim:" + hang_file, "--uuid", "5049a000c0c100000000000000000001"], 60,
                                      env=dict(os.environ, PA68_VEC_PARENT="1"))
    if time.time() - t0 > 10 or p.returncode == 0: fail(f"pa68devices --measure whose parent is not the one named: status {p.returncode} after {time.time() - t0:.1f} s")

JUDGE_C = r'''#include <stdio.h>
#include <string.h>
#include "pa68vec.h"
int main(void) {
  static char line[1 << 16];
  while (fgets(line, sizeof line, stdin)) {
    size_t n = strlen(line); if (n && line[n - 1] == '\n') line[--n] = 0;
    pa_vec_item items[PA_VEC_ITEMS];
    int r = line[0] == 'L' ? pa_vec_parse_list(line + 1, items, PA_VEC_ITEMS) : pa_vec_parse_amounts(line + 1, items, PA_VEC_ITEMS);
    printf(r < 0 ? "refused\n" : "taken\n");
  }
  return 0;
}
'''

def check_parse_table(s0, tree_rt, rt, scratch, jobs):
    """F5: one judgement of lists and amounts by the drivers (pa68run --vec, its refusal) and the layer (its parser, by a judge
    linked with the build's object), over the review's table: limits in bytes, characters beyond ASCII, many items, long
    lists, shares at the edge of 100, and 600 values drawn from the words of the two"""
    judge = os.path.join(scratch, "judge"); src = os.path.join(scratch, "judge.c")
    open(src, "w").write(JUDGE_C)
    p = subprocess.run(["cc", "-O1", "-I", tree_rt, src, os.path.join(rt, "pa68vecrec.o"), "-o", judge], capture_output=True, text=True)
    if p.returncode != 0: fail(f"the judge does not build: {p.stderr[-300:]}"); return 0
    lists, amounts = [], []
    for n in (62, 63, 64, 65): lists.append("cuda:" + "n" * n)
    for n in (254, 255, 256): lists.append("sim:" + "f" * n)
    for n in (5, 6, 7): lists.append("cuda" + ":g" * n)
    for n in (31, 32, 40, 63): lists.append("cuda:" + "é" * n)
    for n in (85, 100, 127, 128, 200): lists.append("sim:" + "é" * n)
    for n in (21, 30): lists.append("cuda:" + "€" * n)
    for f in (250, 255): lists.append("sim:" + "f" * f + "".join(":" + "s" * 40 for _ in range(6)))
    lists.append("sim:" + "f" * 200 + "".join(":" + "é" * 25 for _ in range(6)))
    for k in (8, 9, 20): lists.append(",".join("cuda:%d" % i for i in range(k)))
    lists.append(",".join("sim:" + "f" * 255 for _ in range(17)))
    lists.append(",".join("sim:" + "f" * 255 for _ in range(15)) + ",cuda")
    for n in (30, 31, 32): amounts.append("1" * n)
    for n in (30, 31, 32): amounts.append("1" * (n - 1) + "M")
    amounts.append("sim" + "".join(":" + "s" * 63 for _ in range(6)) + "=10M")
    amounts.append("sim" + "".join(":" + "s" * 40 for _ in range(6)) + "=10M")
    amounts.append("sim" + "".join(":" + "s" * 39 for _ in range(6)) + "=10M")
    amounts.append("cuda:" + "é" * 40 + "=1M")
    amounts.append(",".join("cuda:%d=1M" % i for i in range(8))); amounts.append(",".join("cuda:%d=1M" % i for i in range(9)))
    amounts.append(",".join("cuda:%d=1M" % i for i in range(30)))
    amounts += ["100.0000000000000001%", "99.99999999999999999%", "0%", "0", "0.0M", "00001K", "1." + "0" * 40 + "%", "0100%", "100.000%", "1000%", "99%"]
    rng = random.Random(172)
    alphabet = ["sim", "cuda", "opencl", "any", "verify", "hmm", ":", ":", ",", ",", "=", "0", "1", "gpu", "x.rec", "M", "%", ".", "5", "é", "default", ""]
    for _ in range(300):
        lists.append("".join(rng.choice(alphabet) for _ in range(rng.randint(1, 8))))
        amounts.append("".join(rng.choice(alphabet) for _ in range(rng.randint(1, 6))))
    inp = "".join("L" + v + "\n" for v in lists) + "".join("A" + v + "\n" for v in amounts)
    layer = subprocess.run([judge], input=inp.encode(), capture_output=True).stdout.decode().splitlines()
    vals = [("--vec", v) for v in lists] + [("--vec-memory", v) for v in amounts]
    def twin(item):
        sw, v = item
        p = run_limited([os.path.join(s0, "pa68run"), sw + "=" + v, os.path.join(scratch, "no-such-program.a68")], 60)
        return "refused" if " is not " in p.stderr else ("taken" if "cannot open" in p.stderr else "other: " + p.stderr[:80])
    with ThreadPoolExecutor(max_workers=jobs) as pool: drivers = list(pool.map(twin, vals))
    if len(layer) != len(vals): fail(f"the judge answered {len(layer)} of {len(vals)} values"); return len(vals)
    for (sw, v), d, l in zip(vals, drivers, layer):
        if d != l:
            show = v if len(v) < 90 else v[:40] + "...(%d characters, %d bytes)" % (len(v), len(v.encode()))
            fail(f"{sw}={show!r}: the drivers {d}, the layer {l}")
    return len(vals)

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
    ap.add_argument("--recursion", default="tests/limits/recursion_vec.a68")
    ap.add_argument("--session", default=None, help="the session whose switches are judged (the stage-0 pa68i of --build by default)")
    ap.add_argument("--session-only", action="store_true", help="judge the session's switches alone (D108: the stage-1 session)")
    ap.add_argument("--fake", default=None, help="the drivers' doubles (LD_LIBRARY_PATH): no check opens a real driver's library")
    a = ap.parse_args()
    if not a.fake and not a.session_only: ap.error("--fake is needed (the session's switches alone attach the sim only)")
    if a.fake: os.environ["LD_LIBRARY_PATH"] = ":".join(os.path.abspath(d) for d in a.fake.split(":"))
    s0 = os.path.abspath(a.build); records = os.path.abspath(a.records)
    if a.session_only:
        check_session(os.path.abspath(a.session or os.path.join(s0, "pa68i")), s0, records, a.program, a.flags)
        if failures: print("\n".join(failures)); print(f"devices: {len(failures)} failures"); return 1
        print(f"devices: the switches of the session {a.session or 'pa68i'} reach the layer"); return 0
    scratch = tempfile.mkdtemp(prefix="devices-check.", dir=os.environ.get("TMPDIR"))
    shown = check_tool(s0, records, a.update, scratch)
    exes = {}
    recorded = ["--vec=sim:" + os.path.join(records, "m2.rec"), "--vec-memory=8M"]
    for path, wrapper, extra in (("native", "pa68nc", []), ("c", "pa68cc", []), ("rec-native", "pa68nc", recorded), ("rec-c", "pa68cc", recorded)):
        exe = os.path.join(scratch, "place." + path)
        p = run_limited([os.path.join(s0, wrapper)] + a.flags.split() + extra + [a.program, "-o", exe], 600)
        if p.returncode != 0: fail(f"{wrapper} {a.program}: status {p.returncode}: {p.stderr[-400:]!r}")
        exes[path] = exe
    devices_dir = os.path.join(os.path.dirname(os.path.abspath(a.program)), "devices")
    for name, src in (("files", os.path.join(devices_dir, "files.a68")), ("large", os.path.join(devices_dir, "large.a68")),
                      ("soon", os.path.join(devices_dir, "soon.a68")), ("recursion", a.recursion),
                      ("home", os.path.join(devices_dir, "home.a68")), ("home_waits", os.path.join(devices_dir, "home_waits.a68")),
                      ("used", os.path.join(os.path.dirname(devices_dir), "sites_used.a68"))):
        exe = os.path.join(scratch, name)
        p = run_limited([os.path.join(s0, "pa68nc")] + a.flags.split() + [src, "-o", exe], 600)
        if p.returncode != 0: fail(f"pa68nc {src}: status {p.returncode}: {p.stderr[-300:]!r}")
        PROGRAMS[name] = (exe, open(src[:-4] + ".out").read())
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
    check_switches(s0, records, a.program, a.flags, exes, scratch, a.jobs)
    check_hangs(s0, records, scratch)
    check_refused(s0, a.jobs)
    check_carried(exes["native"], expected, records, s0, scratch)
    check_renew(s0, a.jobs)
    check_long(exes["native"], expected, s0, scratch)
    judged = check_parse_table(s0, os.path.abspath("rt/c"), os.path.join(os.path.dirname(s0), "rt"), scratch, a.jobs)
    shutil.rmtree(scratch, ignore_errors=True)
    if failures:
        print("\n".join(failures)); print(f"devices: {len(failures)} failures"); return 1
    print(f"devices: pa68devices answers and refuses, {shown} records shown as their goldens; {len(all_cases)} runs of a program natively and "
          f"through C read from the report (attaching, selectors, facts' files, budgets, placement, refusals, lies); no granule left on a device "
          f"but by sim.resident; no process left; {strace_said}; a program without VEC attaches nothing; the switches: {len(LISTS)} lists and "
          f"{len(AMOUNTS)} amounts judged alike by the drivers and the layer, recorded where given, the session's, the interpreter's, the wrappers' tool; "
          f"no verification outlives its program or waits beyond its limit; {judged} values of the review's table judged alike")
    return 0

if __name__ == "__main__":
    sys.exit(main())
