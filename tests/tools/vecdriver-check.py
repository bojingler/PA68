#!/usr/bin/env python3
"""vecdriver-check.py: the layer's real backends (X176; plan/x176_design.md 7), through a driver double or on a device.

Usage: vecdriver-check.py --build S0 --library opencl|cuda|both (--fake DIR | --device) [--programs DIR] [--jobs N] [--only TEXT]
                         [--sanitizer COMPUTE-SANITIZER]

Every program of DIR (tests/vec/offer) is compiled natively and through C, each with and without --opt, and run with
PA68_VEC=LIBRARY under the configurations below, attached before the program runs (attach=wait); every run must give
the program's .out (and .diag and .status where it has them): a device gives what the host gives, bit for bit, or the
host does the work.  The layer's report (PA68_VEC_VERBOSE=1) must say where the work went (the lines a configuration
names, not the lines it forbids), and name the device the configuration means.

--fake DIRS: the driver doubles (tests/native/fakeocl.c built as a libOpenCL.so.1, fakecuda.c as a libcuda.so.1; DIRS
their directories, separated by colons), found first through LD_LIBRARY_PATH; the configurations inject what a real driver does now and then (PA68_FAKE_DRIVER: no device, no
binary64, a program that does not build, refused memory, the -4 at a first kernel, a broken launch, a launch that never
ends, wrong arithmetic that the verification must find).  A configuration whose injection is meant for the program's
calls reads the device's facts from a facts' directory verified before without it (as a program reads them after its
first run), so that the verification in the child does not meet the injection; one whose injection is meant for the
verification has no facts' file (PA68_VEC_CACHE=off).  Also: pa68devices --verify through the double passes, and under
`arith` finds binary64 = none.
--device: the library on the machine's devices (check-vec-device, on demand and in the nightly); "not tried" where
pa68devices finds none.  Only the configurations without injection run there.
`both` (X176b) attaches `opencl,cuda`: one device reached through both libraries counts once, and CUDA's record is kept
(C10).  With cuda, the offers natively lie in the device's managed memory (M2, where verified) and through C in copies.
The configurations named `sched:` (X176e) run the scheduler's programs (tests/vec/sched, tests/vec/plans) with cuda through
the double and its log written (PA68_VEC_VERBOSE=2), judged by sched-check's rules; CUDA gives the scheduler no `where`
and no `advise`, so it decides from its own belief.  Their wants and nevers are lines of that log.
--sanitizer PATH (X199, D113; with --device and cuda): every program runs under the CUDA Toolkit's compute-sanitizer
(memcheck, the processes it starts too: the verification in a child), a log a process in its run's directory; a log
that counts an error, or a process with no summary, fails the run (the logs are kept), and every other judgement of the
run stands.  The planted proof of memcheck is sanitizer-check.py's.
"""
import argparse, glob, importlib.util, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
_spec = importlib.util.spec_from_file_location("sched_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "sched-check.py"))
sched = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(sched)   # (X176e) the judge of the scheduler's log
_vspec = importlib.util.spec_from_file_location("vec_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "vec-check.py"))
vec_check = importlib.util.module_from_spec(_vspec); _vspec.loader.exec_module(vec_check)   # ((V7c) its table of every loop's outcome, TEXT_BODIES_M0)

threading.stack_size(1 << 20)
failures = []; lock = threading.Lock()
sanitized = {"runs": 0, "processes": 0}   # (X199) what memcheck looked at
def fail(what):
    with lock: failures.append(what)

class Config:
    def __init__(self, name, programs, tune="always", fake=None, facts=True, env=None, want=None, never=None, paths=("native", "c"), device=True, lst=None, expect=None, named=True,
                 sched=False, log_want=None, log_never=None, counts=None, limit=300, times=None, kth=None):
        self.times = times   # (V8f) vec-check's
        self.kth = kth   # (V10) the kind of fault
        self.name, self.programs, self.tune, self.fake, self.facts, self.env, self.named = name, programs, tune, fake, facts, env or {}, named
        self.limit = limit   # (seconds a run may take)
        self.sched, self.log_want, self.log_never = sched, log_want or {}, log_never or {}   # (X176e) the scheduler's log, judged
        self.counts = counts   # ((V7c, the review's F3) a program's whole line of bodies, natively: vec-check's TEXT_BODIES_M0)
        self.want, self.never, self.paths, self.device, self.lst, self.expect = want or {}, never or {}, paths, device, lst, expect or {}

DONE = r"offers \d+:.* [1-9]\d* done on a device"
TASKS = "../../gc/vec_offer"   # (tests/gc/vec_offer.a68: offers from the bodies of a parallel loop and a future at once)
ALL = ["ops", "noreal", "fail_overflow", "fail_division", "fail_sum", "fail_late", "model", "notvec", "rewrite", "par", "home_offer", "tree"]
LOST = (71, r"error F-resource-exhaustion: the device that held these values was lost")
LOST_END = (71, r"error F-resource-exhaustion: a device on which this program computed was lost: what it has written may be wrong")
LOST_END_RIGHT = LOST_END + (True,)   # (the same, and what the program has written is right: the host did the work of a launch that had not ended)
# (V7d) the bodies of DPAR FOR loops by their PTX: the programs whose every loop a device does, those it gives back by the flag
B = "../bodies/"
# (X291) of two equal devices one fails and is set aside, and the other has loops.  Which of them fails is the machine's affair: the stand-in's K-th kernel is the K-th launched on either,
# and a task that chose the second device may launch before the one that chose the first
ONE_FAILS = r"device cuda ([01]) [^\n]*: set aside: a computation failed on it\n(?:.*\n)*pa68 vec:   done on device cuda (?!\1)[01]: [1-9]"
BODIES_BUDGET = ["body_marks_beside", "body_copies_beside"]   # (V9a)
BODIES_DONE = [B + p for p in vec_check.BODIES_OK + ["body_over_min", "body_short_wrap", "body_round32", "body_rows2d", "body_rows3d", "body_rows_empty"]]
BODIES_MARKS = [B + p for p in vec_check.MARKS]   # (V8a)
BODIES_BACK = [B + p for p in vec_check.BODIES_FLAG + ["body_over_checked", "body_short_overflow", "body_short_product", "body_leng_inf", "body_leng_bits"]]
BODIES_BESIDE = [B + p for p in ["body_map", "body_cancel", "body_beside", "body_collect", "body_grow", "body_twice", "body_locs", "body_fail_mid"]]   # (beside other tasks)
BODIES_HANDED = [("../" if p.startswith("handed") else B) + p for p in vec_check.HANDED]   # (V8g)
BODY_BACK = vec_check.BODY_FLAG; BODY_ONE = r"bodies 1: 1 done but for marked iterations;"
BODY_DONE = r"bodies \d+:.* [1-9]\d* done on a device"; BODY_BUILT = r"  cuda: bodies' programs built [1-9]"; QUIET = [r"set aside: ", r"a device failed", r"a text the driver did not take"]
AT_WORK = r"bodies 2: 1 a device did not end in time; 1 (its device was set aside while it waited|a text not loaded on a busy device);"
def configs(lib):   # ((V7c, the review's F3) the double's configurations of bodies' texts count every loop, memory of its own)
    cs = configs_listed(lib)
    for c in cs:
        if c.name.startswith("two devices of"): c.tune += ",loops=whole"   # (V9a's; V9b's, a loop divided among them, are "divided: ...")
    for c in cs:
        if c.name.startswith("bodies by their text") and c.counts is None: c.counts = vec_check.TEXT_BODIES
    return cs
# (V10) --kth N: the k-th call of a kind goes wrong, for every k up to N, over loops on two devices with memory of their own: two of CUDA's, which count their calls together, so
# that either has the k-th; or one of CUDA's and one of OpenCL's, which count each its own.  The words are the stand-ins'.  Whatever goes wrong, the host has every row: the output is
# the host's, no call is STRICT, and the judge of the log accepts every decision.  Of every kind some run must show in its report that a call was refused or a device set aside, else nothing went wrong at all; but for `record`: the
# launch asks for that event again, and nothing is to be seen
KTH = {"cuda": ("two_devices", "cuda:copies", ("launch", "launch_nomem", "alloc", "record", "end", "sticky", "ecc", "late", "late,end")),
       "both": ("other_device", "cuda:copies,opencl", ("alloc", "write", "fill", "first_kernel", "read", "flush", "broken", "late"))}
KTH_SEEN = r"\brefused [1-9]|: set aside: "
KTH_ASIDE = r"[1-9]\d* (a device failed|a device was lost|a device did not end in time);"   # (what the report says of a loop so says that a device is set aside as well)
KTH_PROGRAMS = [B + p for p in ("body_copies", "body_copies_beside", "body_two_tasks", "body_marks")]
kth_seen = {}   # a kind: in how many runs the report showed it
def kth(lib, most):
    which, lst, words = KTH[lib]
    return [Config("the %s of call %d, loops=%s" % (w, k, how), KTH_PROGRAMS, tune="always,loops=%s%s" % (how, ",launch_limit=0.5" if "late" in w else ""), fake=",".join([which] + ["%s:%d" % (x, k) for x in w.split(",")]), lst=lst,
                   env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@"), paths=("native",), device=False, sched=True, limit=30, kth=w)   # (a run takes a second or two: one that waits for good is told within the half minute)
            for w in words for k in range(1, most + 1) for how in ("divided", "whole")]
def configs_listed(lib):
    if lib == "both":
        return [Config("both libraries", ["ops", "tree"], want={"any": [DONE, r"a device reached twice counts once; this view is taken", r"device cuda 0 ", r"facts: from \S*-cuda\.record"]},
                       never={"any": [r"device opencl 0 ", r"set aside: ", r"verified now"]}),
                # (the review of X176b, findings 7, 8) the view that works, in either order of the list
                Config("both libraries, OpenCL's view set aside", ["ops"], fake="no_fp64", want={"any": [DONE, r"device cuda 0 "]}, device=False),
                # (V9a) two devices, a library each: loops by PTX on one and by OpenCL C on the other
                *[Config("two devices of two libraries, four tasks%s" % w, [B + "body_two_tasks", B + "body_copies_beside"], fake="other_device", lst=l, tune=t, env=dict(vec_check.QUICK, PA68_WORKERS="16", XDG_CACHE_HOME="@FACTS:even@", **e),
                         want={"any": [r"done on device cuda 0: [1-9]", r"done on device opencl 0: [1-9]"] if not e else [BODY_DONE]}, never={"any": [r"counts once", r"set aside: "]},
                         paths=("native",), device=False, sched=True, counts=vec_check.TEXT_BODIES)   # (under stress the tasks seldom meet)
                  for l, w, t, e in (("cuda,opencl", "", "always,min_shared=0", {}), ("opencl,cuda:copies", ", memory of their own", "always", {}),
                                     ("cuda,opencl", ", the collector's stress", "always,min_shared=0", {"PA68_GC": "stress,poison"}))],
                Config("two devices of two libraries, one task", [B + "body_copies"] + BODIES_DONE, fake="other_device", lst="cuda,opencl", tune="always,min_shared=100000", env=dict(vec_check.QUICK, XDG_CACHE_HOME="@FACTS:even@"),
                       want={"any": [r"done on device cuda 0: [1-9]"]}, never={"any": [r"counts once", r"set aside: ", r"done on device opencl 0: "]}, paths=("native",), device=False, sched=True, counts=vec_check.TEXT_BODIES),
                # (V9b) a loop divided between them, a part by PTX and one by OpenCL C; the first breaks at a part, the other's is settled or the host's
                *[Config("divided: two devices of two libraries%s" % w, [B + "body_two_tasks", B + "body_copies"] + BODIES_DONE + BODIES_MARKS, fake="other_device" + x, lst=l, tune="always,loops=divided", env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@", **e),
                         want={"any": [r"loops divided among devices [1-9]"] + ([r"set aside: a computation failed on it"] if x else [r"done on device cuda 0: [1-9]", r"done on device opencl 0: [1-9]"])}, never={} if x else {"any": [r"set aside: "]},
                         paths=("native",), device=False, sched=True) for w, l, x, e in (("", "cuda,opencl", "", {}), (", the collector's stress", "opencl,cuda:copies", "", {"PA68_GC": "stress,poison"}), (", the first breaks", "cuda:copies,opencl", ",sticky:1", {}))],
                # (the first breaks while a launch runs: the host does what is left of that loop, the other device the loops that follow)
                Config("two devices of two libraries, the first breaks", [B + "body_two_tasks"], fake="other_device,sticky:1", lst="cuda:copies,opencl", env=dict(vec_check.QUICK, PA68_WORKERS="16", XDG_CACHE_HOME="@FACTS:even@"),
                       want={"any": [r"set aside: a computation failed on it", r"done on device opencl 0: [1-9]", r"[1-9]\d* a device failed;"]}, paths=("native",), device=False, sched=True),
                # (the first cannot take a body's program for want of memory: nothing was queued there, and every loop is the other's)
                # (V9b) a device set aside by another task, its text ready, while the other's is built has no part: the other has the loop
                Config("divided: the first fails under another task while the texts are built", [B + "body_two_aside"], fake="other_device,slow_build:1500,sticky:1", lst="cuda,opencl", tune="always,min_shared=100000,loops=divided",
                       env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@"), want={"any": [r"device cuda 0 .*set aside: a computation failed on it", r"bodies 1: 1 done on a device;", r"done on device opencl 0: 1\n"]}, never={"any": [r"loops divided"]}, paths=("native",), device=False, sched=True),
                Config("divided: neither part ends", [B + "body_copies"], fake="other_device,late:1", lst="cuda,opencl", tune="always,min_shared=100000,loops=divided,launch_limit=2",
                       env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@"), want={"any": [r"cuda 0 .*set aside: .*launch_limit", r"opencl 0 .*set aside: .*launch_limit"]}, paths=("native",), device=False, sched=True,
                       log_want={"any": [r"^pa68 sched: part tag=\d+ dev=\d off=0 n=\d+ k=\d+ code=4 .* took=[23]\.", r"^pa68 sched: part tag=\d+ dev=\d off=[1-9]\d* n=\d+ k=\d+ code=4 .* took=[23]\."]}),
                *[Config("divided: no memory for a launch's %s" % w, [B + "body_copies"], fake="other_device,alloc:%d" % k, lst="opencl,cuda", tune="always,min_shared=100000,loops=divided",
                         env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@"), want={"any": [r"loops divided among devices [1-9]", r"bodies 5: 5 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",),
                         device=False, sched=True, log_want={"any": [r"^pa68 sched: refuse tag=\d+ dev=0 why=memory by=driver "]}, log_never={"any": [r" launched=0 queued=1 "]}) for w, k in (("flag word", 4), ("marks", 5))],
                # (what a part took, its launch's own memory too, goes back when another is refused: no more is ever out at a time than the largest loop's half takes, and less than
                #  a block of marks beyond it; CUDA's below)
                Config("divided: what a part had goes back", [B + "body_copies"], fake="other_device,alloc_first:1,held:2003000", lst="opencl,cuda", tune="always,min_shared=100000000,loops=divided",
                       env=dict(vec_check.QUICK, PA68_WORKERS="1", XDG_CACHE_HOME="@FACTS:even@"), want={"any": [r"loops divided among devices 4, into 8 parts", r"bodies 5: 5 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False, sched=True),
                # (V9b) no memory for the texts on one of the two: the other has the loops whole, and the log says why they are not divided
                Config("divided: the first has no memory for a text", [B + "body_copies"], fake="other_device,body_load_nomem", lst="cuda,opencl", tune="always,min_shared=100000,loops=divided",
                       env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@"), want={"any": [r"bodies 5: 5 done on a device;", r"done on device opencl 0: 5\n"]}, never={"any": [r"loops divided"]},
                       paths=("native",), device=False, sched=True, log_want={"any": [r"^pa68 sched: undivided tag=\d+ unready=0x1$"]}),
                Config("two devices of two libraries, the first has no memory for a text", [B + "body_copies"], fake="other_device,body_load_nomem", lst="cuda,opencl", tune="always,min_shared=100000",
                       env=dict(vec_check.QUICK, XDG_CACHE_HOME="@FACTS:even@"), want={"any": [r"done on device opencl 0: [1-9]"]}, never={"any": [r"set aside: ", r"done on device cuda 0: ", r"memory refused;"]},
                       paths=("native",), device=False, sched=True, counts=vec_check.TEXT_BODIES),
                Config("both libraries, CUDA's view set aside", ["ops"], fake="ptx_fail", want={"any": [DONE, r"device opencl 0 "]}, device=False),
                Config("CUDA's view first and set aside", ["ops"], lst="cuda,opencl", fake="ptx_fail", want={"any": [DONE, r"device opencl 0 "]}, device=False, named=False),
                Config("CUDA's view first", ["ops"], lst="cuda,opencl", want={"any": [DONE, r"device cuda 0 ", r"the view already attached is kept"]}, never={"any": [r"verified now"]})]
    used = rf"pa68 vec:   {lib}: (program built|PTX loaded) in [0-9.]+ ms; launches [1-9]"
    if lib == "cuda":
        return [
        Config("always", ALL, want={"any": [DONE, used], "native": [r"shared domain \d+, takes VEC storage"]}, never={"any": [r"a device failed", r"set aside: ", r"memory refused"]}),
        Config("never", ["ops", "model"], tune="never", want={"any": [r"\d+ offload=never"]}, never={"any": [r"done on a device"]}),
        Config("the model, the host's rates kept", ["ops", "model"], tune="model", want={"any": [r"the host's rates from \S*/host\.record"]}),
        Config("the model, the host's rates measured", ["ops"], tune="model", facts=False, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, another processor's host.record", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:brand@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, another version's host.record", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:version@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, a key of host.record twice", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:twice@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, two sections in host.record", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:sections@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, a rate of host.record given", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:given@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, a rate of host.record missing", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:cut@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, a rate of host.record out of range", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:range@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, host.record without the cost of calling helpers", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:helpcut@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, host.record without the rates of one thread", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:onecut@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, host.record with a division's cost out of range", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:splitrange@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("copies", ["ops", "rewrite", "tree"], lst="cuda:copies", want={"any": [DONE], "native": [r"no shared memory: the list asks for copies"]},
               never={"any": [r"set aside: "]}),
        Config("always, under stress, 4 workers", ["ops", "par", "rewrite", "fail_division", "tree", "home_offer"], env={"PA68_GC": "stress,poison", "PA68_WORKERS": "4"},
               want={"any": [DONE]}, never={"any": [r"set aside: ", r"a device failed"]}),
        Config("always, 128 workers", ["par", "tree"], env={"PA68_WORKERS": "128"}, want={"any": [DONE]}, paths=("native",)),
        Config("offers from many tasks, 4 workers", [TASKS], env={"PA68_GC": "stress,poison", "PA68_WORKERS": "4"}, want={"any": [DONE]}, paths=("native",)),
        Config("offers from many tasks, 128 workers", [TASKS], env={"PA68_GC": "stress,poison", "PA68_WORKERS": "128"}, want={"any": [DONE]}, paths=("native",)),
        Config("no device", ["ops"], fake="no_device", facts=False, want={"any": [rf"{lib}:: no device"]}, never={"any": [r"done on a device"]}, device=False),
        Config("no managed memory", ["ops"], fake="no_managed", facts=False, want={"any": [DONE], "native": [r"no shared memory verified"]}, device=False),
        Config("its PTX is not taken", ["ops"], fake="ptx_fail", facts=False, want={"any": [r"set aside: its PTX was not taken"]},
               never={"any": [r"done on a device"]}, device=False),
        Config("wrong arithmetic, verified", ["ops"], fake="arith", facts=False, want={"any": [r"\d+ no device does it exactly", DONE]}, device=False),
        # what a person gives only takes away (pa68devices --set, under the same wrong quotients): the report names it once, and the values are the host's
        Config("wrong arithmetic, binary64 given by hand", ["ops"], fake="arith", env={"XDG_CACHE_HOME": "@FACTS:gave@"},
               want={"any": [r"\d+ no device does it exactly", DONE, rf"{lib} 0: binary64 = native is given and not used: the verification found none, and a value given by hand only takes away",
                             rf"{lib} 0: memory\.total = 68719476736 is given and not used: the driver says 8589934592,"]},
               never={"any": [r"(?s)binary64 = native is given.*binary64 = native is given"]}, device=False),
        Config("binary64 taken away by hand", ["ops"], env={"XDG_CACHE_HOME": "@FACTS:took@"}, want={"any": [r"\d+ no device does it exactly", DONE]}, never={"any": [r"given and not used"]}, device=False),
        # square roots, which only the bodies of loops compute: six loops, three with roots of binary64, one with one of binary32
        Config("the signs of values that are no numbers", [B + "body_nansigns"], env=vec_check.QUICK, want={"any": [r"offers 18: 4 done on a device; 14 an element the device would not give;", r"bodies 13: 13 done but for marked iterations;"]}, paths=("native",)),
        Config("what is rounded to binary32", [B + "body_narrow"], env=vec_check.QUICK, want={"any": [r"bodies 4: 4 done on a device;"]}, paths=("native",)),
        Config("operations by way of binary64", [B + "body_detour"], env=vec_check.QUICK, want={"any": [r"bodies 6: 6 done on a device;"]}, paths=("native",)),
        Config("operations by way of binary64, which the device does wrongly", [B + "body_detour"], fake="arith", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 6: 1 done on a device; 5 no device does it exactly;"]}, paths=("native",), device=False),
        Config("a device that nothing has verified", [B + "body_int", B + "body_detour"] + (["ops"] if lib == "opencl" else []), facts=False, env=dict(vec_check.QUICK, PA68_DEVICES="/nonexistent"),
               want={"any": [r"facts: none \(no pa68devices", r"usable none"]}, never={"any": [r"[1-9]\d* done on a device", r"launches [1-9]"]}, paths=("native",), device=False),
        Config("every kind of memory taken away by hand", [B + "body_int", B + "body_detour"], env=dict(vec_check.QUICK, XDG_CACHE_HOME="@FACTS:nokinds@"),
               want={"any": [rf"{lib} 0: memory\.kinds = \S* ?is given and counts: the verification found M0", r"usable none"]}, never={"any": [r"[1-9]\d* done on a device", r"launches [1-9]"]}, paths=("native",), device=False),
        Config("a product and a sum of binary32 rounded once, verified", [B + "body_narrow"], fake="roots:8", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 4: 1 done on a device; 3 no device does it exactly;"]}, paths=("native",), device=False),
        Config("the rounding of a product and a sum taken away by hand", [B + "body_narrow"], env=dict(vec_check.QUICK, XDG_CACHE_HOME="@FACTS:fused@"), want={"any": [r"bodies 4: 1 done on a device; 3 no device does it exactly;",
               rf"{lib} 0: binary32\.contract = yes is given and counts: the verification found no; to take it back: pa68devices --set [0-9a-f]{{32}} binary32\.contract=no"]}, paths=("native",), device=False),
        Config("what is rounded to binary32, cut off, verified", [B + "body_narrow"], fake="roots:4", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 4: 1 done on a device; 3 no device does it exactly;"]}, paths=("native",), device=False),
        Config("square roots", [B + "body_roots"], env=vec_check.QUICK, want={"any": [r"bodies 6: 6 done on a device;"]}, paths=("native",)),
        Config("wrong square roots of binary64, verified", [B + "body_roots"], fake="roots:1", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 6: 3 done on a device; 3 no device does it exactly;"]}, paths=("native",), device=False),
        Config("wrong square roots of binary32, verified", [B + "body_roots"], fake="roots:2", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 6: 5 done on a device; 1 no device does it exactly;"]}, paths=("native",), device=False),
        Config("nine devices", ["ops"], fake="devices:9", want={"any": [rf"{lib}: 9 devices are there; the first 8 are looked at, and the others passed over \(.*CUDA_VISIBLE_DEVICES", DONE]}, device=False),
        Config("memory refused", ["ops"], fake="alloc:1", lst="cuda:copies", want={"any": [r"1 memory refused;", DONE]}, never={"any": [r"set aside: "]}, device=False),
        Config("a launch refused (memory)", ["ops"], fake="launch_first:1", want={"any": [r"1 memory refused;", DONE]}, never={"any": [r"set aside: "]}, device=False),
        Config("a launch without resources", ["ops"], fake="launch:2", want={"any": [r"1 a device failed;", r"set aside: a computation failed on it"]}, device=False),
        Config("a launch broken", ["ops"], fake="sticky:2", want={"any": [r"1 a device failed;", r"set aside: a computation failed on it"]}, device=False),
        Config("a launch that never ends", ["ops", "par"], tune="always,launch_limit=0.5", fake="late:2", env={"PA68_WORKERS": "4"},
               want={"any": [r"1 a device did not end in time;", r"set aside: a computation of \d+ elements did not end within 0.5 s"]}, device=False),
        Config("a verification that never ends", ["ops"], tune="always,probe_limit=2", fake="late:1", facts=False,
               want={"any": [r"set aside: its verification did not end within 2 s"]}, never={"any": [r"done on a device"]}, device=False),
        Config("the device's memory wrong (lost)", ["lost", "lost_dead"], tune="always,min_shared=0", fake="ecc:2", want={"any": [r"1 a device was lost;", r"set aside: it was lost during a computation"]},
               expect={("lost", "native"): LOST, ("lost_dead", "native"): LOST}, device=False),
        # (the review of X176b) nothing waits for the device where the layer must not wait (findings 2, 3): an arena given back
        # behind a launch that never ends, the program's end behind one; the loss met behind a late launch and counted by what
        # the program holds (4, 5); refused launches and allocations give their flag slots back (6); copies behind a launch
        # that never ends (the copies' own stream); the older entries of a driver (9); facts given beyond the device's (1)
        Config("late, an arena given back", ["late_unmap"], tune="always,launch_limit=0.5,min_shared=0", fake="late:1",
               want={"any": [r"set aside: a computation of \d+ elements did not end"]}, device=False),
        Config("late, the program's end", ["exit_offer"], tune="always,min_shared=0", fake="late:2", device=False),
        # (V9a: the operands came home for the computation that the host did itself, beside the late launch: the moves were seen to end, and nothing of the program's is lost)
        Config("lost behind a late launch", ["lost_late"], tune="always,launch_limit=0.5,min_shared=0", fake="slow_ecc:1", expect={("lost_late", "native"): LOST_END_RIGHT}, want={"any": [r"set aside: a computation of \d+ elements did not end"]}, device=False),
        # (V9a, the second look) a copy that the driver took stands in its stream also where the event behind it was refused: its block serves nothing else before
        *[Config("a call refused behind a copy, its event, copied:%d" % k, ["../late/refused_scratch"], fake="slow_copy:3000,copied:%d" % k, tune="always,min_shared=100000", env=dict(vec_check.QUICK, PA68_WORKERS="1", PA68_VEC_MEMORY="4M"),
                 want={"any": [r"bodies 8: 8 done on a device;"]}, never={"any": [r"set aside: ", r"memory refused"]}, paths=("native",), device=False) for k in (1, 2, 5, 9)],
        *[Config("a call of a launch by copies refused behind what it had queued, %s:%d" % (w, k), ["../late/refused_early"], fake="slow_copy:300,%s:%d" % (w, k), lst="cuda:copies", limit=60,
                 env=dict(vec_check.QUICK, PA68_WORKERS="1", PA68_VEC_MEMORY="420K"), want={"any": [r"bodies 18: 1[5-8] done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False)
          for w, ks in (("record", (2, 4, 5, 9)), ("end", (1, 8))) for k in ks],
        # (V9a, the second look) what the program reads between the loss and the moment when somebody is told: the page is mapped, and holds what the loss left.  The
        # scheduler believed the row on the device, or its move home had not been seen to end; the driver alone believes nothing and counts everything
        *[Config("lost, and a result read before anybody is told, %s" % w, [p], fake=f, tune="always,%sreturn=0,min_shared=4096" % t, env=vec_check.QUICK, expect={(p, "native"): LOST}, paths=("native",), device=False,
                 sched=not t, log_want={} if t else {"any": [l]})
          for w, p, f, t, l in (("under a kernel", "lost_touched", "untold_ecc:2", "", r"^pa68 sched: lost-check u=\d+ live=1$"),
                                ("under a kernel, the driver alone", "lost_touched", "untold_ecc:2", "plan=driver,", ""),
                                ("under its move home", "lost_moving", "slow_move_lost:1", "", r"^pa68 sched: prefetch .* to=host .* own=1$"))],
        Config("a result read while a loop runs, nothing lost", ["lost_touched", "lost_moving"], tune="always,return=0,min_shared=4096", env=vec_check.QUICK, want={"any": [r"bodies 1: 1 done on a device;"]}, paths=("native",),
               device=False, sched=True),
        *[Config("lost behind a late launch, %s" % w, ["lost_late"], tune="always,launch_limit=0.5,min_shared=0", fake=f, expect={("lost_late", "native"): LOST}, paths=("native",), device=False, sched=True, log_want={"any": [l]})
          for w, f, l in (("before anybody is told", "untold_ecc:1", r"^pa68 sched: lost-check u=\d+ live=1$"),   # (and its operands with it, on their way home)
                          ("which had taken its operands again", "taking_ecc:1", r"^pa68 sched: lost-answer dev=0 dead=1$"))],   # (they had come home: the page table alone says that they are there no more)
        Config("lost under loops by copies, the driver alone", ["../late/refused_early"], tune="always,plan=driver", fake="ecc:5", lst="cuda:copies", env=vec_check.QUICK, want={"any": [r"bodies 5: 4 done on a device; 1 a device was lost;"]},
               paths=("native",), device=False),   # (nothing in use lies in its shared memory, for there is none: the program goes on)
        # (what the layer itself reads of the device's memory, which the program never holds, so that no rule of a loss counts it: a sum's value; and the first
        # iterations of a loop that was given up, which it does not read but computes again)
        *[Config("lost behind the end of a sum, before its value is read, ended_ecc:%d" % k, ["lost_sum"], tune="always,plan=driver,min_shared=100000000", fake="ended_ecc:%d" % k, want={"any": [r"1 a device was lost;"]}, paths=("native",), device=False)
          for k in (1, 2, 3)],
        Config("lost behind a late loop whose first iterations lie there, before anybody is told", ["../late/late_first"], tune="always,launch_limit=0.5,min_shared=4096", fake="untold_ecc:1", env=vec_check.QUICK, sched=True, expect={("../late/late_first", "native"): LOST_END_RIGHT},
               want={"any": [r"bodies 1: 1 a device did not end in time;"]}, log_want={"any": [r"^pa68 sched: lost-answer dev=0 dead=0$"]}, paths=("native",), device=False),
        # (the belief does not see that the host has read a row since: it counts as lost, at home though it is)
        # the loss behind the last work in managed memory that the program goes on from: told at the end of the run alone, or before it, where the program holds nothing of the device's any more
        *[Config("lost behind a loop's end, %s, ended_ecc:%d" % (p, k), [p], fake="ended_ecc:%d" % k, tune="always,min_shared=0", env=vec_check.QUICK, expect={(p, "native"): LOST_END}, paths=("native",), device=False)
          for p, k in (("lost_end", 1), ("lost_end_dropped", 1), ("lost_end_dropped", 2))],
        # the same behind an operation of the library, done whole, in pieces (25 launches), and divided with the host; ecc: the loop behind it meets the loss
        *[Config("lost behind an operation's end, %s, %s" % (w, f), ["lost_end_rows"], fake=f, tune="always,min_shared=0" + t, env=e, expect={("lost_end_rows", "native"): x}, paths=("native",), device=False)
          for w, f, x, t, e in (("whole", "ended_ecc:1", LOST_END, "", {}), ("whole", "ecc:2", LOST_END_RIGHT, "", {}),
                                ("in pieces", "ecc:26", LOST_END_RIGHT, "", {"PA68_VEC_MEMORY": "1M"}), ("divided", "ecc:2", LOST_END_RIGHT, ",split=0.5", {}))],
        *[Config("no loss behind an operation's end, %s" % w, ["lost_end_rows"], tune="always,min_shared=0" + t, env=e, want={"any": [s]}, paths=("native",), device=False)
          for w, s, t, e in (("in pieces", r"computations cut into pieces: 1, ", "", {"PA68_VEC_MEMORY": "1M"}), ("divided", r"offers 1: 1 divided", ",split=0.5", {}))],
        Config("lost behind a loop by copies, beside shared memory", ["lost_end_copied"], fake="ecc:2", tune="always,min_shared=0", env=vec_check.QUICK, want={"any": [r"bodies 2: 1 done on a device; 1 a device was lost;"]},
               paths=("native",), device=False),   # (every value was at home before: the loss is none of the run's)
        *[Config("no loss behind a loop's end, %s" % p, [p], tune="always,min_shared=0", env=vec_check.QUICK, want={"any": [BODY_DONE]}, paths=("native",)) for p in ("lost_end", "lost_end_dropped")],
        *[Config("lost behind a loop's end, by copies, %s, ended_ecc:%d" % (p, k), [p], fake="ended_ecc:%d" % k, lst="cuda:copies", env=vec_check.QUICK, want={"any": [r"bodies \d+:.* 1 a device was lost;"]}, paths=("native",), device=False)
          for p, k in (("lost_end", 1), ("lost_end_dropped", 1), ("lost_end_dropped", 2))],
        Config("lost, a result that the program had read before", ["lost_touched"], tune="always,return=0,min_shared=4096", fake="slow_ecc:2", env=vec_check.QUICK, expect={("lost_touched", "native"): LOST}, paths=("native",), device=False, sched=True),
        # (the review of V9a) what a lost device held of the program were copies; what the driver has given is no more than the budget, whatever runs beside each other
        Config("lost under a loop by copies, a row of VEC storage at home", [B + "body_lost_beside"], fake="ecc:1", tune="always,min_shared=4096", env=vec_check.QUICK, want={"any": [r"bodies 1: 1 a device was lost;"]},
               paths=("native",), device=False, sched=True, log_want={"any": [r"^pa68 sched: lost-home dev=0$", r"^pa68 sched: place \S+ .* bytes=96000 -> shared "]}),
        Config("lost under a loop by copies, the host's page table no source", [B + "body_lost_beside"], fake="coherent,ecc:1", tune="always,min_shared=4096", env=vec_check.QUICK, expect={(B + "body_lost_beside", "native"): LOST},
               paths=("native",), device=False),
        Config("a launch's memory serves the next", [B + "body_buffers"], lst="cuda:copies", fake="made:8", tune="always", env=dict(vec_check.QUICK, PA68_WORKERS="1", PA68_VEC_MEMORY="1M", XDG_CACHE_HOME="@FACTS:even@"),
               want={"any": [r"bodies 480: 480 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False),
        *[Config("device memory within the budget%s" % w, [B + "body_buffers", B + "body_buffers_grow", B + "body_two_tasks"] + [B + p for p in BODIES_BUDGET], lst=l, fake=f + "held:1048576", tune="always,min_shared=%s" % m,
                 env=dict(vec_check.QUICK, PA68_WORKERS="16", PA68_VEC_MEMORY="1M", XDG_CACHE_HOME="@FACTS:even@"), want={"any": [r"bodies \d+:.* [1-9]\d* done (on a device|but for marked iterations);"]}, never={"any": [r"set aside: "]},
                 paths=("native",), device=False, sched=True, limit=600)
          for w, l, f, m in ((", copies", "cuda:copies", "", "0"), (", two devices", "cuda:copies", "two_devices,", "0"), (", beside shared memory", None, "two_devices,", "100000000"), (", in shared memory", None, "two_devices,", "0"))],
        Config("lost, the program's rows on the host", ["lost_host"], tune="always,min_shared=1M", fake="ecc:1", want={"any": [r"1 a device was lost;"]}, device=False),
        Config("launches refused, then done", ["leak_launch"], fake="launch_first:4096", want={"any": [r"offers 5000: 904 done on a device; 4096 memory refused;"]}, device=False, paths=("native",)),
        Config("the device's memory full, then free", ["leak_alloc"], fake="alloc_first:4096", want={"any": [DONE]}, device=False, paths=("native",)),
        Config("copies behind a launch that never ends, many offers", ["many_offers"], lst="cuda:copies", tune="always,launch_limit=0.5", fake="late:3",
               env={"PA68_WORKERS": "4"}, want={"any": [r"set aside: a computation of \d+ elements did not end"]}, device=False),
        Config("a driver with the older entries", ["ops"], env={"LD_LIBRARY_PATH": "@FAKE@/cuda_old", "XDG_CACHE_HOME": "@FACTS:other@"},   # (V9a: another file, so another version: it writes the facts anew)
               want={"any": [DONE]}, device=False),
        # (X176e) the scheduler of shared memory on the double: its programs with the scheduler's log judged by sched-check; the
        # backend gives no `where` and no `advise`, and the scheduler decides from its own belief
        Config("sched: three rows on a device that holds two", ["../sched/evict"], env={"PA68_VEC_MEMORY": "768K"}, tune="always,min_shared=0",
               paths=("native",), sched=True, log_want={"any": [r"^pa68 sched: adopt dev=0 backend=cuda [^\n]* where=0 advise=0 ", r"^pa68 sched: evict k=\d+ u=\d+ ",
                                                                r"^pa68 sched: prefetch k=\d+ [^\n]* to=host why=evict "]}, device=False),
        # (no advice: the result the host reads between the sums gets none, and is evicted by a move home)
        Config("sched: a read copy evicted", ["../plans/readcopy_evicted"], env={"PA68_VEC_MEMORY": "8M"}, tune="always,min_shared=0", paths=("native",), sched=True,
               log_want={"any": [r"^pa68 sched: evict k=\d+ u=\d+ last=\d+ kind=value$"]}, log_never={"any": [r"^pa68 sched: (un)?advise "]}, device=False),
        # (no `where`: the return rule never learns which granule the host takes, and sends nothing home where nothing is known)
        Config("sched: sparse returns of a large row", ["../plans/sparse_returns"], env={"PA68_VEC_MEMORY": "64M"}, tune="always,min_shared=0", paths=("native",),
               sched=True, log_want={"any": [r"^pa68 sched: return-none k=\d+ u=\d+ "]}, log_never={"any": [r"^pa68 sched: refresh "]}, device=False),
        Config("sched: values, names and returns", ["../sched/values", "../sched/returns", "../plans/advkeep", "../plans/advshare", "../plans/dropread",
                                                    "../plans/neighbours2", "../plans/granshare"],
               env={"PA68_VEC_MEMORY": "1M", "PA68_WORKERS": "4"}, tune="always,min_shared=0", paths=("native",), sched=True, device=False),
        Config("the program fails while a future's first loop is offered", ["../late/fail_first"], fake="slow_alloc:600", tune="always", env=dict(vec_check.QUICK, PA68_WORKERS="4"),   # (V9a)
               paths=("native",), device=False),
        # (X298) the third kernel never ends, and its launch was refused behind it, so that nobody waits for it: a loop finds that out by itself, and an operation, which goes on at once, leaves it
        # to the next one, whose launch does not begin
        *[Config("loops behind a launch refused behind its kernel, which never ends%s" % w, ["../late/refused_early"], fake="late:3,end:3", lst=l, tune="always,launch_limit=0.5", limit=30, env=dict(vec_check.QUICK, PA68_WORKERS="1"),
                 want={"any": [r"bodies 3: 2 done on a device; 1 memory refused;", r"set aside: what a refused launch had queued did not end within 0.5 s"]}, paths=("native",), device=False, sched=True)
          for l, w in (("cuda", ""), ("cuda:copies", ", copies"))],
        *[Config("operations behind a launch refused behind its kernel, which never ends%s" % w, ["../late/offers_refused"], fake="late:3,end:3", lst=l, tune="always,launch_limit=0.5,min_shared=0", limit=30,
                 want={"any": [r"offers 4: 2 done on a device; 1 memory refused; 1 a device did not end in time;", r"set aside: a computation of 1000 elements did not begin within 0.5 s"]}, device=False, sched=True)
          for l, w in (("cuda", ""), ("cuda:copies", ", copies"))],
        *[Config("a loop behind an operation refused behind its kernel, which never ends%s" % w, ["../late/offer_then_loop"], fake=f, lst="cuda:copies", tune="always,launch_limit=0.5" + m, limit=30, env=dict(vec_check.QUICK, PA68_WORKERS="4"),
                 want={"any": [r"offers 1: 1 memory refused;", n, r"set aside: the body of a loop of \d+ iterations did not begin within 0.5 s"]}, paths=("native",), device=False, sched=True)
          for w, f, m, n in (("", "late:2,end:2", "", r"bodies 2: 1 done on a device; 1 a device did not end in time;"),
                             (", divided", "two_devices,late:3,end:3", ",loops=divided", r"bodies 3: 2 done on a device; 1 a device did not end in time;"))],
        Config("a loop's text behind an operation refused behind its kernel, which never ends", ["../late/offer_then_text"], fake="late:1,end:1", lst="cuda:copies", tune="always,launch_limit=0.5", limit=30, env=dict(vec_check.QUICK, PA68_WORKERS="4"),
               want={"any": [r"offers 1: 1 memory refused;", r"set aside: something queued there did not end within 0.5 s"]}, paths=("native",), device=False, sched=True),
        Config("pieces behind one refused behind its kernel, which never ends", ["../sched/pieces_map"], fake="late:3,end:3", env={"PA68_VEC_MEMORY": "600K"}, tune="always,launch_limit=0.5,min_shared=0", limit=30, paths=("native",),
               want={"any": [r"1 memory refused; 1 a device did not end in time;", r"set aside: a piece of \d+ elements of a computation did not begin within 0.5 s"]}, device=False, sched=True),
        # what the driver has taken goes on, each piece of it in less than launch_limit: the moves of a launch, one behind the other
        Config("a launch behind its own moves, each in its time", ["../late/launch_behind_moves"], fake="move_takes:700", tune="always,min_shared=0,launch_limit=1", limit=60, paths=("native",),
               want={"any": [r"offers 2: 2 done on a device;"]}, never={"any": [r"set aside"]}, device=False, sched=True),
        # moves home that never end: launch_limit is waited for once, and the device set aside
        Config("moves home that never end", ["../late/homes_many"], fake="home_takes:100000000", tune="always,min_shared=0,launch_limit=0.5,split=never", limit=30, paths=("native",),
               want={"any": [r"set aside: moves home did not end within 0.5 s, and nothing else went on there"]}, device=False, sched=True),
        # (a second device is there for the work: what it needs of the first comes through the host's memory, and is not waited for there again.  Both have the same rates, so that the rows are made on the first)
        Config("moves home that never end, on one of two devices", ["../late/homes_apart"], fake="two_devices,home_first,home_takes:100000000", tune="always,min_shared=0,launch_limit=2,split=never,return=200000", limit=12, env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@"), paths=("native",),
               want={"any": [r"set aside: moves home did not end within 2 s", r"offers 9: 9 done on a device;", r"bodies 8: 8 a device did not end in time;"]}, device=False, sched=True),
        Config("moves home, each in its time", ["../late/homes_many"], fake="home_takes:70", tune="always,min_shared=0,launch_limit=0.5,split=never", limit=60, paths=("native",),
               want={"any": [r"offers 40: 40 done on a device;"]}, never={"any": [r"set aside"]}, device=False, sched=True),
        Config("five moves home together, each in its time", ["../late/homes_together"], fake="home_takes:500", tune="always,min_shared=0,launch_limit=1.2,split=never", limit=60, env={"PA68_WORKERS": "8"}, paths=("native",),
               want={"any": [r"offers 5: 5 done on a device;"]}, never={"any": [r"set aside"]}, device=False, sched=True),
        # two looks for a loop's text more than launch_limit apart, the device not idle at either and idle in between: they say nothing together.  (A text waits for the
        # device as long as the host would take for the loop: measured by many of its iterations, for one alone may have met anything.  The model needs every
        # rate of the device: prepared ones)
        Config("two looks for a text, an idle device between them", ["../late/text_twice"], fake="home_takes:1500,slow_copy:1500000", tune="model,margin=1e-9,min_shared=0,launch_limit=3,split=never", limit=60,
               env={"PA68_WORKERS": "4", "PA68_MEASURE_NS": "50000", "PA68_CHUNK_NS": "200000", "XDG_CACHE_HOME": "@FACTS:known@"}, paths=("native",),
               want={"any": [r"offers 2: 2 done on a device;", r"bodies 2: 2 a text not loaded on a busy device;"]}, never={"any": [r"set aside"]}, device=False, sched=True),
        # what was given up on a device that does not go on is found where the next computation is offered; and a device that ends nothing takes no launch without end
        Config("operations refused behind a kernel that never ends, each launch_limit later", ["../late/offer_after_refused"], fake="late:1,end", tune="always,launch_limit=0.5,min_shared=0", limit=30, paths=("native",),
               want={"any": [r"offers 3: 2 memory refused; 1 its device was set aside while it waited;", r"set aside: what a refused launch had queued did not end within 0.5 s, and nothing else went on there"]}, device=False, sched=True),
        Config("a loop offered behind operations refused behind a kernel that never ends", ["../late/loop_after_refused"], fake="late:1,end", tune="always,launch_limit=0.5,min_shared=0", limit=30, env=dict(vec_check.QUICK, PA68_WORKERS="4"), paths=("native",),
               want={"any": [r"offers 2: 2 memory refused;", r"bodies 1: 1 its device was set aside while it waited;"]}, device=False, sched=True),
        Config("operations refused behind a kernel that never ends, beside moves home", ["../late/rows_refused"], fake="late:1,end", tune="always,launch_limit=0.5,min_shared=0", limit=60, paths=("native",),
               want={"any": [r"set aside: what a refused launch had queued did not end within 0.5 s"]}, device=False, sched=True),
        Config("more operations refused behind a kernel that never ends than a device may have", ["../late/offers_refused"], fake="late:1,end", tune="always,launch_limit=5,min_shared=0", limit=60, paths=("native",),
               want={"any": [r"offers 1025: 1024 memory refused; 1 its device was set aside while it waited;", r"offer stopped waiting: 1024, given back: 0, at most 1024 at a time", r"waits for a place among them: 1,"]}, never={"any": [r"FREED BEFORE"]}, device=False, sched=True),
        Config("the same, each divided with the host", ["../late/offers_divided"], fake="late:1,end", tune="always,launch_limit=5,min_shared=0,split=0.5", limit=60, paths=("native",),
               want={"any": [r"offers 1025: 1024 memory refused; 1 its device was set aside while it waited;", r"offer stopped waiting: 1024, given back: 0, at most 1024 at a time", r"waits for a place among them: 1,"]}, never={"any": [r"FREED BEFORE"]}, device=False, sched=True),
        # where the model chooses nobody waits for a place: the same kernel, and a limit that no run reaches
        Config("the same by the model, where nobody waits", ["../late/offers_refused"], fake="late:1,end", tune="model,margin=1e-9,launch_limit=1000,min_shared=0", limit=30, env={"XDG_CACHE_HOME": "@FACTS:known@"}, paths=("native",),
               want={"any": [r"offers 1100: 1100 memory refused;", r"offer stopped waiting: 1024, given back: 0, at most 1024 at a time"]}, never={"any": [r"FREED BEFORE", r"set aside", r"waits for a place"]}, device=False, sched=True),
        *[Config("four tasks wait for a place, and collections go on%s" % w, ["../late/room_tasks"], fake="late:1,end", tune="always,launch_limit=3,min_shared=0", limit=60, env=dict({"PA68_WORKERS": "8"}, **e), paths=("native",),
                 want={"any": [r"at most 102[4-7] at a time", r"waits for a place among them: [1-4],", r"collections while an offer waited: [1-9]"]}, never={"any": [r"FREED BEFORE"]}, device=False) for w, e in (("", {}), (", stress", {"PA68_GC": "stress"}))],
        Config("a task fails while another waits for a place", ["../late/fail_room"], fake="late:1,end", tune="always,launch_limit=3,min_shared=0", limit=30, env={"PA68_WORKERS": "4"}, paths=("native",),
               want={"any": [r"waits for a place among them: 1,"]}, device=False),
        # a program that runs ahead of the device's copies: it waits where the device has so many of them, and the device computes again once its driver refuses no more
        Config("more launches refused than a device may have, faster than it copies, then done", ["leak_launch"], fake="launch_first:4096,slow_copy:400", want={"any": [r"offers 5000: 904 done on a device; 4096 memory refused;", r"offer stopped waiting: 4096, given back: 4096, at most [0-9]+ at a time"]}, never={"any": [r"set aside"]}, device=False, paths=("native",)),
        Config("a loop behind as many refused launches as a device may have", ["../late/loop_behind_many"], fake="late:1,end", tune="always,launch_limit=5,min_shared=0", limit=60, env=dict(vec_check.QUICK, PA68_WORKERS="4"), paths=("native",),
               want={"any": [r"offers 1024: 1024 memory refused;", r"bodies 1: 1 its device was set aside while it waited;", r"at most 1024 at a time", r"waits for a place among them: 1,"]}, never={"any": [r"FREED BEFORE"]}, device=False, sched=True),
        # (moves to the device that never end, and no launch behind them: the driver refused it.  Nobody waits, and nothing was given up; the text of a loop finds it)
        Config("a loop's text behind moves that never end", ["../late/offer_then_text"], fake="move_takes:100000000,launch_nomem:1", tune="always,launch_limit=0.5,min_shared=0", limit=30, env=dict(vec_check.QUICK, PA68_WORKERS="4"), paths=("native",),
               want={"any": [r"offers 1: 1 memory refused;", r"set aside: something queued there did not end within 0.5 s"]}, device=False, sched=True),
        # the host's part of a divided sum takes longer than launch_limit: nobody looks at the device's meanwhile
        Config("a sum divided, the host's part longer than launch_limit", ["../late/divided_long"], tune="always,min_shared=0,launch_limit=0.02,split=0.01", limit=60, env={"PA68_WORKERS": "1"}, paths=("native",),
               want={"any": [r"offers 1: 1 divided"]}, never={"any": [r"set aside"]}, device=False),
        # (and the time that a launch's own copy takes is not counted against the one behind it, which has none: the first begins behind a copy of two seconds and takes three, and the second waits
        # for four and a half)
        Config("operations behind a slow copy, each in its time", ["../late/shared_behind_copies"], fake="slow_copy:2000000,slow:1", tune="always,min_shared=0,launch_limit=3.7", env={"PA68_WORKERS": "4"}, limit=60, paths=("native",),
               want={"any": [r"offers 2: 2 done on a device;"]}, never={"any": [r"set aside"]}, device=False),
        # (V9a) a call refused behind a kernel of the launch that the driver had taken: what the kernel writes is kept until it has run
        Config("a launch refused behind its kernel, which runs still", ["late_refused"], fake="end:1,slow:1", tune="always,min_shared=0,launch_limit=1", env={"PA68_GC": "stress"}, paths=("native",),
               want={"any": [r"offers 1: 1 memory refused;", r"offer stopped waiting: 1, "]}, device=False),
        Config("sched: a full device, and what an operation takes of its own", ["../sched/full_own"], fake="held:1048576", env={"PA68_VEC_MEMORY": "1M"}, tune="always,min_shared=0", paths=("native",), sched=True,   # (V9a)
               want={"any": [r"offers 30: 30 done on a device;"]}, log_want={"any": [r"^pa68 sched: evict k="]}, device=False),
        Config("sched: a full device, and the marks of a loop", ["../sched/full_loops"], fake="held:1048576", env=dict(vec_check.QUICK, PA68_VEC_MEMORY="1M"), tune="always,min_shared=0", paths=("native",), sched=True,   # (V9a)
               want={"any": [r"bodies 10: 10 done on a device;"]}, log_want={"any": [r"^pa68 sched: evict k="]}, device=False),
        Config("sched: a full device, and the scratch of a sum", ["../sched/full_sums"], fake="held:1048576", env={"PA68_VEC_MEMORY": "1M"}, tune="always,min_shared=0", paths=("native",), sched=True,   # (V9a)
               want={"any": [r"offers 15: 15 done on a device;"]}, log_want={"any": [r"^pa68 sched: evict k="]}, device=False),
        Config("sched: a full device, sums in pieces and the scratch of each", ["../sched/pieces_sum"], fake="held:1048576", env={"PA68_VEC_MEMORY": "1M"}, tune="always,min_shared=0", paths=("native",), sched=True,   # (V9a)
               want={"any": [r"offers 18: 18 done on a device;", r"computations cut into pieces: 18, "]}, log_want={"any": [r"^pa68 sched: after k=\d+ ok=1 mode=keep "]}, device=False),
        # (V9e) the pages of a result go to the device without their contents, by the driver's one call, and where it refuses that the device is set aside
        *[Config("sched: a result's pages without their contents%s" % w, ["../sched/renew_back"], env=dict(vec_check.QUICK, PA68_VEC_MEMORY="4M", **e), tune="always,min_shared=0", paths=("native",), sched=True,
                 want={"any": [r"offers 60: 60 done on a device;", r"bodies 30: 30 done on a device;"]}, log_want={"any": [r"^pa68 sched: renew k=\d+ base=0x\S+ bytes=\d+ status=0 "]}, device=False)
          for w, e in (("", {}), (", the collector's poison", {"PA68_GC": "poison"}), (", 8 workers, the collector's stress", {"PA68_GC": "stress,poison", "PA68_WORKERS": "8"}))],
        Config("a result's pages, with a driver whose call is not proven", ["../sched/renew_back"], fake="renew_late", env=dict(vec_check.QUICK, PA68_VEC_MEMORY="4M", XDG_CACHE_HOME="@FACTS:unproven@"), tune="always,min_shared=0",
               paths=("native",), sched=True, want={"any": [r"offers 60: 60 done on a device;"]}, device=False),
        Config("a result's pages without their contents, and the launch behind is refused", ["../sched/renew_refused"], fake="slow:4,launch_nomem:5", env=dict(vec_check.QUICK, PA68_VEC_MEMORY="64M", PA68_GC="stress", PA68_WORKERS="4"),
               tune="always,min_shared=0,launch_limit=10", paths=("native",), want={"any": [r"1 memory refused;", r"offer stopped waiting: 1, "]}, device=False),
        Config("a result's pages without their contents, and the launch behind is refused, a division", ["../sched/renew_refused"], fake="slow:4,launch_nomem:5", env=dict(vec_check.QUICK, PA68_VEC_MEMORY="64M", PA68_GC="stress", PA68_WORKERS="4"),
               tune="always,min_shared=0,launch_limit=10,split=0.5", paths=("native",), want={"any": [r"offer stopped waiting: 1, "]}, device=False),
        Config("a result's pages without their contents: the driver refuses the call", ["../sched/renew_back"], fake="renew:5", env=dict(vec_check.QUICK, PA68_VEC_MEMORY="4M"), tune="always,min_shared=0", paths=("native",),
               want={"any": [r"set aside: a computation failed on it"]}, device=False),
        Config("a driver without cuDeviceGetUuid", ["ops"], env={"LD_LIBRARY_PATH": "@FAKE@/cuda_ancient"}, facts=False, named=False,
               want={"any": [r"cuda:: no device \(the driver has neither cuDeviceGetUuid_v2 nor cuDeviceGetUuid"]}, never={"any": [r"done on a device"]}, device=False),
        Config("a given memory.unified", ["ops"], env={"XDG_CACHE_HOME": "@FACTS:unified@"}, want={"any": [DONE, r"unified: no"]}, device=False),
        Config("given memory kinds beyond the device's", ["ops"], fake="no_managed", env={"XDG_CACHE_HOME": "@FACTS:kinds@"}, want={"any": [r"usable M0;"]}, device=False),
        # (V7d) the bodies of DPAR FOR loops by their PTX: the module built at the entry's first launch; in shared memory the rows and
        # the result where they lie, the record in a buffer of the launch's; with copies all three in the launch's buffers.  The
        # double computes a body from its text and holds every access to the record, the rows it describes, the launch's part of
        # the result and the flag word (another place is STRICT: and the end of the run).  On the device as well
        Config("bodies by their text", BODIES_DONE, tune="always,min_shared=0", want={"any": [BODY_DONE, BODY_BUILT]}, never={"any": QUIET}, paths=("native",), sched=True,
               log_want={"native": [r"^pa68 sched: body k=[1-9]"]}),
        # (V9a) the driver as on Windows and under WSL: managed memory that the host may not touch while a kernel runs, so a device with memory of
        # its own alone, and a system that ends a kernel after two seconds and its context with it: the host has what the launch was given
        Config("the driver as on Windows", BODIES_DONE + [B + p for p in vec_check.COPIES], fake="windows", env=dict(vec_check.QUICK, XDG_CACHE_HOME="@FACTS:even@"), want={"any": [BODY_DONE, r"usable M0;"]},   # (even: the double computes as slowly as the host)
              
               never={"any": [r"managed arenas [1-9]", r"usable M0,M2", r"set aside: "]}, paths=("native",), device=False, sched=True),
        Config("the driver as on Windows, the system ends a kernel", [B + p for p in vec_check.COPIES], fake="windows,slow:1", env=vec_check.QUICK,
               want={"any": [r"set aside: a computation failed on it", r"[1-9]\d* a device failed;"]}, never={"any": [BODY_DONE]}, paths=("native",), device=False, sched=True),
        # two devices of one driver, a context each: tasks beside each other use both, one task the first; where the first breaks the second goes on
        *[Config("two devices of one driver%s, four tasks" % w, [B + "body_two_tasks", B + "body_copies_beside"], fake=f, env=dict(vec_check.QUICK, PA68_WORKERS="16", XDG_CACHE_HOME="@FACTS:even@"),
                 want={"any": [r"done on device cuda 0: [1-9]", r"done on device cuda 1: [1-9]"]}, never={"any": [r"counts once", r"set aside: "]}, paths=("native",), device=False, sched=True, counts=vec_check.TEXT_BODIES)
          for w, f in (("", "two_devices"), (" as on Windows", "windows,two_devices"))],
        *[Config("divided: two devices of one driver%s" % w, [B + "body_two_tasks", B + "body_copies"] + BODIES_DONE + BODIES_MARKS, fake=f, env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@", **e), tune="always,loops=divided",
                 want={"any": [r"loops divided among devices [1-9]", r"done on device cuda 1: [1-9]"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False, sched=True)
          for w, f, e in (("", "two_devices", {}), (" as on Windows", "windows,two_devices", {}), (", the collector's stress", "two_devices", {"PA68_GC": "stress,poison"}))],
        Config("divided: the first part never ends, the second is done meanwhile", [B + "body_copies"], fake="two_devices,late:1", env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@"), tune="always,loops=divided,launch_limit=2",
               want={"any": [r"set aside: .*launch_limit"]}, paths=("native",), device=False, sched=True, log_want={"any": [r"^pa68 sched: part tag=\d+ dev=\d off=[1-9]\d* n=\d+ k=\d+ code=0 .* seen=1 took=[01]\.", r"^pa68 sched: part tag=\d+ dev=\d off=0 n=\d+ k=\d+ code=4 .* seen=2 "]}),
        # (the memory that a launch itself takes, the marks', is asked for with the part's: refused, and nothing of the loop is queued anywhere)
        *[Config("divided: no memory for the marks of the %s part" % w, [B + "body_copies"], fake="two_devices,alloc:%d" % k, env=dict(vec_check.QUICK, PA68_WORKERS="4", XDG_CACHE_HOME="@FACTS:even@"), tune="always,loops=divided",
                 want={"any": [r"loops divided among devices [1-9]", r"bodies 5: 5 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False, sched=True,
                 log_want={"any": [r"^pa68 sched: refuse tag=\d+ dev=%d why=memory by=driver " % (k > 4)]}, log_never={"any": [r" launched=0 queued=1 "]}) for w, k in (("first", 4), ("second", 8))],
        Config("divided: what a part had goes back, one driver", [B + "body_copies"], fake="two_devices,alloc:8,held:1994000", env=dict(vec_check.QUICK, PA68_WORKERS="1", XDG_CACHE_HOME="@FACTS:even@"), tune="always,min_shared=100000000,loops=divided",
               want={"any": [r"loops divided among devices 4, into 8 parts", r"bodies 5: 5 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False, sched=True),
        Config("two devices of one driver, one task", [B + "body_copies"] + BODIES_DONE, fake="two_devices", env=dict(vec_check.QUICK, XDG_CACHE_HOME="@FACTS:even@"),
               want={"any": [r"done on device cuda 0: [1-9]"]}, never={"any": [r"counts once", r"set aside: ", r"done on device cuda 1: "]}, paths=("native",), device=False, sched=True, counts=vec_check.TEXT_BODIES),
        Config("two devices of one driver, the library", ["ops", "tree", "rewrite"], fake="two_devices", env={"PA68_WORKERS": "4"}, want={"any": [r"offers \d+: [1-9]\d* done on a device"]}, never={"any": [r"set aside: "]}, device=False),
        Config("two devices of one driver as on Windows, the system ends a kernel of one", [B + "body_two_tasks"], fake="windows,two_devices,slow:1", env=dict(vec_check.QUICK, PA68_WORKERS="16", XDG_CACHE_HOME="@FACTS:even@"),
               want={"any": [ONE_FAILS, r"bodies 20: [1-9]\d* done on a device; [1-9]\d* a device failed;\n"]}, paths=("native",), device=False, sched=True),   # (X291: and every loop but the failed ones, behind the failure too)
        # (V9a) shared memory, and rows too short for it: by copies; on the one side and the other of a device's own launch
        Config("bodies by their text, rows below min_shared", BODIES_DONE + [B + p for p in vec_check.COPIES], tune="always,min_shared=100000000", env=vec_check.QUICK, want={"any": [BODY_DONE, BODY_BUILT]},
               never={"any": QUIET}, paths=("native",), sched=True, log_want={"any": [r"^pa68 sched: on tag=\d+ dev=0 copies=1 "]}, log_never={"any": [r"^pa68 sched: on tag=\d+ dev=0 copies=0 "]}),
        Config("bodies by their text, rows in shared memory and beside it", [B + p for p in vec_check.COPIES], tune="always,min_shared=100000", env=vec_check.QUICK, want={"any": [BODY_DONE, BODY_BUILT]},
               never={"any": QUIET}, paths=("native",), sched=True, log_want={"any": [r"^pa68 sched: on tag=\d+ dev=0 copies=1 "]}),
        Config("bodies by their text, rows in shared memory and beside it, 4 workers, stress", [B + p for p in vec_check.COPIES], tune="always,min_shared=100000",
               env=dict(vec_check.QUICK, PA68_GC="stress,poison", PA68_WORKERS="4"), want={"any": [BODY_DONE, BODY_BUILT]}, never={"any": QUIET}, paths=("native",), sched=True),
        Config("bodies by their text, copies", BODIES_DONE, lst="cuda:copies", want={"any": [BODY_DONE, BODY_BUILT]}, never={"any": QUIET}, paths=("native",)),
        Config("bodies by their text, every operation", [B + f for f in vec_check.FORMS], tune="always,min_shared=0", env=vec_check.QUICK, want={"any": [BODY_DONE]},
               never={"any": QUIET}, paths=("native",)),
        Config("bodies by their text, copies, every operation", [B + f for f in vec_check.FORMS], lst="cuda:copies", env=vec_check.QUICK, want={"any": [BODY_DONE]},
               never={"any": QUIET}, paths=("native",)),
        # (V8g) loops that are handed routines: the text put together at the launch is read by the double, which refuses a name twice
        Config("bodies by their text, handed routines", BODIES_HANDED[:11], tune="always,min_shared=0", env=dict(vec_check.QUICK, PA68_WORKERS="4"), never={"any": QUIET}, paths=("native",), sched=True),
        *[Config("bodies by their text, copies, handed routines, %s workers%s" % (w, ", stress" if g else ""), BODIES_HANDED, lst="cuda:copies", env=dict(vec_check.QUICK, PA68_WORKERS=w, **({"PA68_GC": "stress,poison"} if g else {})),
                 never={"any": QUIET}, paths=("native",)) for w, g in (("4", 0), ("128", 0), ("4", 1))],
        Config("bodies by their text, given back by the flag", BODIES_BACK, tune="always,min_shared=0", want={"any": [BODY_BACK]},
               never={"any": QUIET}, paths=("native",)),
        Config("bodies by their text, copies, given back by the flag", BODIES_BACK, lst="cuda:copies", want={"any": [BODY_BACK]},
               never={"any": QUIET}, paths=("native",)),
        # (V8a) the marks of the launches: their buffer taken again by the next one, clean or written over, beside other tasks too
        Config("bodies by their text, marked iterations", BODIES_MARKS, tune="always,min_shared=0", want={"any": [BODY_BACK]}, never={"any": QUIET}, paths=("native",), sched=True,
               log_want={"native": [r"^pa68 sched: redo k=[1-9]"]}),
        Config("bodies by their text, copies, marked iterations", BODIES_MARKS, lst="cuda:copies", want={"any": [BODY_BACK]}, never={"any": QUIET + [r", refused [1-9]"]}, paths=("native",)),
        Config("bodies by their text, marked iterations, 128 workers", BODIES_MARKS, tune="always,min_shared=0", env=dict(vec_check.QUICK, PA68_WORKERS="128"),
               want={"any": [BODY_BACK]}, never={"any": QUIET}, paths=("native",)),
        Config("bodies by their text, marked iterations, 4 workers, stress", [B + "body_marks_beside", B + "body_marks_fail"], tune="always,min_shared=0",
               env=dict(vec_check.QUICK, PA68_GC="stress,poison", PA68_WORKERS="4"), want={"any": [BODY_BACK]}, never={"any": QUIET}, paths=("native",)),
        # (work-items that have many iterations each: one goes on behind its mark)
        *[Config("bodies by their text, marked iterations, a grid of %d blocks%s" % (g, ", copies" if v else ""), BODIES_MARKS, fake="grid:%d" % g, tune="always,min_shared=0", lst=v, want={"any": [BODY_BACK]},
                 never={"any": QUIET}, paths=("native",), device=False) for g, v in ((1, None), (3, "cuda:copies"))],
        # (the review, F1) answers about the marks that contradict themselves, each way on its own: the host computes the loop
        *[Config("nonsense about more marks than there is room for%s" % w, [B + "body_marks_lie_many"], fake="marks:9", tune="always,min_shared=0", lst=v, env=vec_check.QUICK,
                 want={"any": [r"bodies 1: 1 given back by the flag;"]}, never={"any": QUIET}, paths=("native",), device=False) for w, v in (("", None), (", copies", "cuda:copies"))],
        *[Config("nonsense about the marks of a body's launch, %d%s" % (k, ", copies" if v else ""), [B + "body_marks_lie"], fake="marks:%d" % k, tune="always,min_shared=0", lst=v, env=vec_check.QUICK,
                 want={"any": [r"bodies 1: 1 given back by the flag;"]}, never={"any": QUIET}, paths=("native",), device=False) for k in range(1, 13) for v in (None, "cuda:copies")],
        # (the review, F2) the loop's own moves home alone are waited for: another launch, queued meanwhile, never ends
        Config("marked iterations beside a launch that never ends", ["../late/body_marks_wait"], fake="slow:1,late:2", tune="always,min_shared=0,launch_limit=1000", env=dict(vec_check.QUICK, PA68_WORKERS="4"),
               want={"any": [r"bodies 1: 1 done but for marked iterations;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False, limit=60,
               sched=True, log_want={"any": [r"^pa68 sched: prefetch .* why=host_part", r"^pa68 sched: log-end why=exit offers=1( running=[1-9]\d*)?$"]}),   # (F5: the end says that a loop is in the layer)
        Config("an operation's result and a loop's rows go home beside a launch that never ends", ["../late/offer_home_wait"], fake="slow:2,late:3", tune="always,min_shared=0,launch_limit=1000",
               env=dict(vec_check.QUICK, PA68_WORKERS="4", PA68_VEC_MEMORY="1100K"), want={"any": [r"offers 1: 1 done on a device;", r"bodies 2: 1 done on a device; 1 beyond the budget;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False, limit=60,
               sched=True, log_want={"any": [r"^pa68 sched: prefetch .* why=result", r"^pa68 sched: prefetch .* why=host_work"]}),   # (V8e)
        Config("a row that goes home beside a launch that never ends", ["../late/body_return_wait"], fake="slow:1,late:2", tune="always,min_shared=0,launch_limit=1000", env=dict(vec_check.QUICK, PA68_WORKERS="4"),
               want={"any": [r"bodies 1: 1 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False, limit=60, sched=True, log_want={"any": [r"^pa68 sched: prefetch .* why=return"]}),
        # (no memory for a launch's marks, the last it asks for; and the device lost while their head, and their numbers, are read)
        Config("no memory for the marks of a body's launch", [B + "body_marks_lost"], fake="alloc:3", tune="always,min_shared=0", want={"any": [r"bodies 1: 1 memory refused;"]},
               never={"any": [r"set aside: "]}, paths=("native",), device=False),
        Config("no memory for the marks of a body's launch, copies", [B + "body_marks_fail"], fake="alloc:4", lst="cuda:copies", want={"any": [r"bodies 1: 1 memory refused;"]},
               never={"any": [r"set aside: "]}, paths=("native",), device=False),
        *[Config("the device lost while the marks of a body's launch are read, copy %d home" % k, [B + "body_marks_lost"], fake="home:%d" % k, tune="always,min_shared=0",
                 want={"any": [r"bodies 1: 1 a device was lost;"]}, paths=("native",), device=False) for k in (1, 2)],
        *[Config("the device lost while the marks of a body's launch are read, copies, copy %d home" % k, [B + "body_marks_fail"], fake="home:%d" % k, lst="cuda:copies",
                 want={"any": [r"bodies 1: 1 a device was lost;"]}, paths=("native",), device=False) for k in (2, 3)],
        *[Config("the device lost while a loop's marked parts come home, move %d" % k, [B + "body_marks_lost"], fake="move_lost:%d" % k, tune="always,min_shared=0",
                 want={"any": [r"bodies 1: 1 a device was lost;"]}, paths=("native",), device=False) for k in (1, 3)],
        # (a subscript of the program's beyond its row: tested before a place is formed; never on a card all the same, where an
        # address beyond a buffer lies in the host's range)
        Config("bodies by their text, a subscript beyond the row", [B + "body_bounds"], tune="always,min_shared=0", want={"any": [BODY_ONE]},
               never={"any": QUIET}, paths=("native",), device=False),
        Config("bodies by their text, copies, a subscript beyond the row", [B + "body_bounds"], lst="cuda:copies", want={"any": [BODY_ONE]},
               never={"any": QUIET}, paths=("native",), device=False),
        Config("bodies by their text, seventy entries", [B + "body_entries"], tune="always,min_shared=0", env={"PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "1"},
               want={"any": [r"bodies' programs built 70 in "]}, never={"any": QUIET}, paths=("native",)),
        Config("bodies by their text, copies, seventy entries", [B + "body_entries"], lst="cuda:copies", env={"PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "1"},
               want={"any": [r"bodies' programs built 70 in "]}, never={"any": QUIET}, paths=("native",)),
        Config("bodies' texts beside other tasks, 4 workers, stress", BODIES_BESIDE, tune="always,min_shared=0", env={"PA68_GC": "stress,poison", "PA68_WORKERS": "4"},
               never={"any": QUIET}, paths=("native",)),
        Config("bodies' texts beside other tasks, copies, 128 workers, stress", BODIES_BESIDE, lst="cuda:copies", env={"PA68_GC": "stress,poison", "PA68_WORKERS": "128"},
               never={"any": QUIET}, paths=("native",)),
        Config("bodies' texts, 64 loops side by side", [B + "body_many"], tune="always,min_shared=0", env=dict(vec_check.QUICK, PA68_WORKERS="128"),
               want={"any": [BODY_DONE, r"bodies' programs built 64 in "]}, never={"any": QUIET}, paths=("native",)),
        Config("bodies' texts, copies, 64 loops side by side", [B + "body_many"], lst="cuda:copies", env=dict(vec_check.QUICK, PA68_WORKERS="128"),
               want={"any": [BODY_DONE, r"bodies' programs built 64 in "]}, never={"any": QUIET}, paths=("native",)),
        Config("bodies' texts: the model gives the host every loop", [B + "body_map"], tune="model,margin=1e9",
               want={"any": [r"\d+ the model chose the host"]}, never={"any": [r"bodies' programs built", r"set aside: "]}, paths=("native",)),
        Config("bodies' texts: beyond the budget", [B + "body_map"], env={"PA68_VEC_MEMORY": "1M"}, tune="always,min_shared=0",
               want={"any": [r"bodies \d+:.* [1-9]\d* beyond the budget;"]}, never={"any": [BODY_DONE] + QUIET}, paths=("native",)),
        # (facts that a user gave: neither widens what a launch reaches; the older entries of a driver; no managed memory)
        Config("bodies' texts, a given memory.unified", [B + "body_map", B + "body_heap", B + "body_local"], env={"XDG_CACHE_HOME": "@FACTS:unified@"}, tune="always,min_shared=0",
               want={"any": [r"unified: no"]}, never={"any": QUIET}, paths=("native",), device=False),
        Config("bodies' texts, given memory kinds beyond the device's", [B + "body_map", B + "body_forms"], fake="no_managed", env={"XDG_CACHE_HOME": "@FACTS:kinds@"},
               want={"any": [r"usable M0;", BODY_DONE]}, never={"any": QUIET}, paths=("native",), device=False),
        Config("bodies' texts, a driver with the older entries", [B + "body_map", B + "body_rows"], env={"LD_LIBRARY_PATH": "@FAKE@/cuda_old", "XDG_CACHE_HOME": "@FACTS:other@"}, want={"any": [BODY_DONE]},
               never={"any": QUIET}, paths=("native",), device=False),
        # (what a driver does now and then: a build refused, without memory, lost, long; a launch refused, broken, lost, without an end)
        Config("a body's text built without memory", [B + "body_map"], fake="body_build_nomem", want={"any": [r"bodies \d+:.* [1-9]\d* memory refused;", r"refused for want of memory [1-9]"]},
               never={"any": [r"a text the driver did not take", r"set aside: "]}, paths=("native",), device=False),
        Config("a body's module loaded without memory", [B + "body_map"], fake="body_load_nomem", want={"any": [r"bodies \d+:.* [1-9]\d* memory refused;", r"refused for want of memory [1-9]"]},
               never={"any": [r"a text the driver did not take", r"set aside: "]}, paths=("native",), device=False),
        # (the load of a module waits for every kernel of the context, and other threads' cuMemAlloc with it: begun only where nothing
        # runs, waited for within a limit: a kernel that never ends, one that ends, one the model does not wait for)
        Config("a body's text to be loaded beside a launch that never ends", [B + "body_busy"], fake="late:1", tune="always,launch_limit=2,min_shared=0", env={"PA68_WORKERS": "4"},
               want={"any": [AT_WORK, r"not loaded on a busy device 1;"]}, paths=("native",), device=False),
        Config("a body's text to be loaded beside a launch that never ends, copies", [B + "body_busy"], fake="late:1", lst="cuda:copies", tune="always,launch_limit=2",
               env={"PA68_WORKERS": "4"}, want={"any": [AT_WORK, r"not loaded on a busy device 1;"]}, paths=("native",), device=False),
        # (X281) the layer waits in slices of 50 ms, and a slice goes on where the one before stood: a wait of three seconds asks some three thousand times, and 40 000 where
        # every slice begins with looks that follow each other
        Config("a long wait asks seldom", [B + "body_map"], fake="slow:1,queries:8000", tune="always,min_shared=0", env=vec_check.QUICK, want={"any": [r"bodies 1: 1 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False),
        Config("a body's text to be loaded beside a long launch", [B + "body_busy"], fake="slow:1", tune="always,min_shared=0", env={"PA68_WORKERS": "4"},
               want={"any": [r"bodies 2: 2 done on a device;", r"not loaded on a busy device 0;"]}, paths=("native",), device=False),
        Config("a body's text to be loaded beside a long launch, by the model", [B + "body_busy"], fake="slow:1", tune="model,margin=1e-9,min_shared=0", env={"PA68_WORKERS": "4"},
               want={"any": [r"bodies 2: 1 done on a device; 1 a text not loaded on a busy device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False),
        Config("a body's text the driver does not take", [B + "body_map", B + "body_grow"], fake="body_build_fail",
               want={"any": [r"bodies \d+:.* [12] a text the driver did not take;", r"refused 1", r"the fake driver refuses a body's text"]}, never={"any": [r"set aside: "]},
               paths=("native",), device=False),
        Config("a driver that does not take the verification's texts, the library's operations", ["ops"], fake="body_build_fail", facts=False, want={"any": [DONE, r"no loop is given to it"]}, paths=("native",), device=False),
        Config("a driver that does not take the verification's texts of loops", [B + "body_map"], fake="body_build_fail", facts=False, env=vec_check.QUICK,
               want={"any": [lib + r" 0: no loop is given to it: its driver does not take the text of the loop `[a-z 0-9]+': the driver .*the fake driver refuses a body's text"]},
               never={"any": [r"a text the driver did not take", r"set aside: ", r"bodies \d+: .*done on a device"]}, paths=("native",), device=False),
        # (its quotients of REAL are wrong, so it has no binary64: the texts that need it are not asked of the driver, which would not take them, and the loops of integers are its own still)
        Config("a device without binary64 whose driver takes no text with it", [B + "body_int"], fake="arith,body_build_fail64", facts=False, env=vec_check.QUICK,
               want={"any": [r"bodies (\d+): \1 done on a device;"]}, never={"any": [r"no loop is given to it", r"a text the driver did not take", r"set aside: "]}, paths=("native",), device=False),
        Config("a driver that takes no text with binary64, which the device has", [B + "body_int"], fake="body_build_fail64", facts=False, env=vec_check.QUICK,
               want={"any": [r"no loop is given to it: its driver does not take the text of the loop `[a-z ]*reals"]}, never={"any": [r"set aside: ", r"bodies \d+: .*done on a device"]}, paths=("native",), device=False),
        Config("a device lost at a body's build", [B + "body_lost"], fake="body_build_lost", want={"any": [r"bodies 1: 1 a device was lost;"]}, paths=("native",), device=False),
        Config("a long build of a text beside collections and a second launch of it", [B + "body_build_beside"], fake="slow_build:1500", tune="always,min_shared=0",
               env={"PA68_GC": "stress", "PA68_WORKERS": "4"}, want={"any": [r"bodies 2: 2 done on a device;", r"collections beside the build of a text [1-9]"]},
               paths=("native",), device=False),
        # (the build lasts three seconds, a loop is worth five milliseconds of waiting: the second unit leaves each of its twelve
        # hundred loops to the host; one that waited for the build would leave none, one that waited anew at every loop six hundred)
        Config("short loops beside the long build of their text", [B + "body_build_many"], fake="slow_build:3000", tune="model,margin=1e-9,min_shared=0",
               env=dict(vec_check.QUICK, PA68_WORKERS="4"), want={"any": [r"bodies 2400: 1[234]\d\d done on a device; 1[012]\d\d a text not loaded on a busy device;", r"bodies' programs built 1 in .* not loaded on a busy device 1[012]\d\d;"]}, paths=("native",), device=False),
        Config("short loops beside the long build of their text, copies", [B + "body_build_many"], fake="slow_build:3000", lst="cuda:copies", tune="model,margin=1e-9",
               env=dict(vec_check.QUICK, PA68_WORKERS="4"), want={"any": [r"bodies 2400: 1[234]\d\d done on a device; 1[012]\d\d a text not loaded on a busy device;", r"bodies' programs built 1 in .* not loaded on a busy device 1[012]\d\d;"]}, paths=("native",), device=False),
        Config("a long build of a text, and a limit without an end", [B + "body_build_beside"], fake="slow_build:500", tune="always,min_shared=0,launch_limit=1e300",
               env={"PA68_WORKERS": "4"}, want={"any": [r"bodies 2: 2 done on a device;"]}, paths=("native",), device=False),
        Config("a body's record refused its buffer", [B + "body_map"], fake="alloc_first:1", tune="always,min_shared=0", want={"any": [r"bodies \d+:.* 1 memory refused;"]},
               never={"any": [r"set aside: "]}, paths=("native",), device=False),
        Config("a body's launch refused (memory)", [B + "body_map"], fake="launch_first:1", tune="always,min_shared=0", want={"any": [r"bodies \d+:.* 1 memory refused;"]},
               never={"any": [r"set aside: "]}, paths=("native",), device=False),
        Config("a body's launch refused (memory), copies", [B + "body_map"], fake="launch_first:1", lst="cuda:copies", want={"any": [r"bodies \d+:.* 1 memory refused;"]},
               never={"any": [r"set aside: "]}, paths=("native",), device=False),
        Config("a body's launch broken", [B + "body_map"], fake="sticky:1", lst="cuda:copies", want={"any": [r"bodies \d+:.* 1 a device failed;", r"set aside: "]}, paths=("native",), device=False),
        Config("the device lost at a body's launch, its own result alone there", [B + "body_lost"], fake="ecc:1", tune="always,min_shared=0", want={"any": [r"bodies 1: 1 a device was lost;"]},
               paths=("native",), device=False),
        Config("the device lost at a body's launch, the program's rows there", [B + "body_map"], fake="ecc:1", tune="always,min_shared=0", paths=("native",), expect={(B + "body_map", "native"): LOST},
               device=False),
        Config("a body's launch that never ends", [B + "body_map", B + "body_twice"], fake="late:1", tune="always,launch_limit=0.5,min_shared=0", env={"PA68_WORKERS": "4"},
               want={"any": [r"bodies \d+: 1 a device did not end in time;", r"set aside: "]}, paths=("native",), device=False),
        Config("a body's launch that never ends, copies, stress", [B + "body_map", B + "body_twice"], fake="late:1", lst="cuda:copies", tune="always,launch_limit=0.5",
               env={"PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, want={"any": [r"bodies \d+: 1 a device did not end in time;", r"set aside: "]},
               never={"any": [r"FREED BEFORE"]}, paths=("native",), device=False),
        ]
    return [
        Config("always", ALL, want={"any": [DONE, used]}, never={"any": [r"a device failed", r"set aside: ", r"memory refused"]}),
        Config("never", ["ops", "model"], tune="never", want={"any": [r"\d+ offload=never"]}, never={"any": [r"done on a device"]}),
        Config("the model, the host's rates kept", ["ops", "model"], tune="model", want={"any": [r"the host's rates from \S*/host\.record"]}),
        Config("the model, the host's rates measured", ["ops"], tune="model", facts=False, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, another processor's host.record", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:brand@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, another version's host.record", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:version@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, a key of host.record twice", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:twice@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, two sections in host.record", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:sections@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, a rate of host.record given", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:given@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, a rate of host.record missing", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:cut@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, a rate of host.record out of range", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:range@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, host.record without the cost of calling helpers", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:helpcut@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, host.record without the rates of one thread", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:onecut@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("the model, host.record with a division's cost out of range", ["ops"], tune="model", env={"XDG_CACHE_HOME": "@FACTS:splitrange@"}, want={"any": [r"the host's rates measured now \("]}, paths=("native",)),
        Config("always, under stress, 4 workers", ["ops", "par", "rewrite", "fail_division", "tree"], env={"PA68_GC": "stress,poison", "PA68_WORKERS": "4"},
               want={"any": [DONE]}, never={"any": [r"set aside: ", r"a device failed"]}),
        Config("always, 128 workers", ["par", "tree"], env={"PA68_WORKERS": "128"}, want={"any": [DONE]}, paths=("native",)),
        Config("offers from many tasks, 4 workers", [TASKS], env={"PA68_GC": "stress,poison", "PA68_WORKERS": "4"}, want={"any": [DONE]}, paths=("native",)),
        Config("offers from many tasks, 128 workers", [TASKS], env={"PA68_GC": "stress,poison", "PA68_WORKERS": "128"}, want={"any": [DONE]}, paths=("native",)),
        # (the driver double's injections: what a real driver does now and then)
        Config("no device", ["ops"], fake="no_device", facts=False, want={"any": [rf"{lib}:: no device"]}, never={"any": [r"done on a device"]}, device=False),
        Config("no binary64", ["ops"], fake="no_fp64", facts=False, want={"any": [r"set aside: it has no binary64"]}, never={"any": [r"done on a device"]}, device=False),
        Config("its program does not build", ["ops"], fake="build_fail", facts=False, want={"any": [r"set aside: its program did not build"]},
               never={"any": [r"done on a device"]}, device=False),
        Config("wrong arithmetic, verified", ["ops"], fake="arith", facts=False, want={"any": [r"\d+ no device does it exactly", DONE]}, device=False),
        # what a person gives only takes away (pa68devices --set, under the same wrong quotients): the report names it once, and the values are the host's
        Config("wrong arithmetic, binary64 given by hand", ["ops"], fake="arith", env={"XDG_CACHE_HOME": "@FACTS:gave@"},
               want={"any": [r"\d+ no device does it exactly", DONE, rf"{lib} 0: binary64 = native is given and not used: the verification found none, and a value given by hand only takes away",
                             rf"{lib} 0: memory\.total = 68719476736 is given and not used: the driver says 8589934592,"]},
               never={"any": [r"(?s)binary64 = native is given.*binary64 = native is given"]}, device=False),
        Config("binary64 taken away by hand", ["ops"], env={"XDG_CACHE_HOME": "@FACTS:took@"}, want={"any": [r"\d+ no device does it exactly", DONE]}, never={"any": [r"given and not used"]}, device=False),
        # square roots, which only the bodies of loops compute: six loops, three with roots of binary64, one with one of binary32
        Config("the signs of values that are no numbers", [B + "body_nansigns"], env=vec_check.QUICK, want={"any": [r"offers 18: 4 done on a device; 14 an element the device would not give;", r"bodies 13: 13 done but for marked iterations;"]}, paths=("native",)),
        Config("what is rounded to binary32", [B + "body_narrow"], env=vec_check.QUICK, want={"any": [r"bodies 4: 4 done on a device;"]}, paths=("native",)),
        Config("operations by way of binary64", [B + "body_detour"], env=vec_check.QUICK, want={"any": [r"bodies 6: 6 done on a device;"]}, paths=("native",)),
        Config("operations by way of binary64, which the device does wrongly", [B + "body_detour"], fake="arith", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 6: 1 done on a device; 5 no device does it exactly;"]}, paths=("native",), device=False),
        Config("a device that nothing has verified", [B + "body_int", B + "body_detour"] + (["ops"] if lib == "opencl" else []), facts=False, env=dict(vec_check.QUICK, PA68_DEVICES="/nonexistent"),
               want={"any": [r"facts: none \(no pa68devices", r"usable none"]}, never={"any": [r"[1-9]\d* done on a device", r"launches [1-9]"]}, paths=("native",), device=False),
        Config("every kind of memory taken away by hand", [B + "body_int", B + "body_detour"], env=dict(vec_check.QUICK, XDG_CACHE_HOME="@FACTS:nokinds@"),
               want={"any": [rf"{lib} 0: memory\.kinds = \S* ?is given and counts: the verification found M0", r"usable none"]}, never={"any": [r"[1-9]\d* done on a device", r"launches [1-9]"]}, paths=("native",), device=False),
        Config("a product and a sum of binary32 rounded once, verified", [B + "body_narrow"], fake="roots:8", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 4: 1 done on a device; 3 no device does it exactly;"]}, paths=("native",), device=False),
        Config("the rounding of a product and a sum taken away by hand", [B + "body_narrow"], env=dict(vec_check.QUICK, XDG_CACHE_HOME="@FACTS:fused@"), want={"any": [r"bodies 4: 1 done on a device; 3 no device does it exactly;",
               rf"{lib} 0: binary32\.contract = yes is given and counts: the verification found no; to take it back: pa68devices --set [0-9a-f]{{32}} binary32\.contract=no"]}, paths=("native",), device=False),
        Config("what is rounded to binary32, cut off, verified", [B + "body_narrow"], fake="roots:4", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 4: 1 done on a device; 3 no device does it exactly;"]}, paths=("native",), device=False),
        Config("square roots", [B + "body_roots"], env=vec_check.QUICK, want={"any": [r"bodies 6: 6 done on a device;"]}, paths=("native",)),
        Config("wrong square roots of binary64, verified", [B + "body_roots"], fake="roots:1", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 6: 3 done on a device; 3 no device does it exactly;"]}, paths=("native",), device=False),
        Config("wrong square roots of binary32, verified", [B + "body_roots"], fake="roots:2", facts=False, env=vec_check.QUICK, want={"any": [r"bodies 6: 5 done on a device; 1 no device does it exactly;"]}, paths=("native",), device=False),
        Config("nine devices", ["ops"], fake="devices:9", want={"any": [rf"{lib}: 9 devices are there; the first 8 are looked at, and the others passed over \(.*CUDA_VISIBLE_DEVICES", DONE]}, device=False),
        Config("memory refused", ["ops"], fake="alloc:3", want={"any": [r"1 memory refused;", DONE]}, never={"any": [r"set aside: "]}, device=False),
        Config("the first kernel refused", ["ops"], fake="first_kernel:2", want={"any": [r"1 memory refused;", DONE]}, never={"any": [r"set aside: "]}, device=False),
        Config("a launch broken", ["ops"], fake="broken:2", want={"any": [r"1 a device failed;", r"set aside: a computation failed on it"]}, device=False),
        Config("a launch that never ends", ["ops", "par"], tune="always,launch_limit=0.5", fake="late:2", env={"PA68_WORKERS": "4"},
               want={"any": [r"1 a device did not end in time;", r"set aside: a computation of \d+ elements did not end within 0.5 s"]}, device=False),
        Config("a verification that never ends", ["ops"], tune="always,probe_limit=2", fake="late:1", facts=False,
               want={"any": [r"set aside: its verification did not end within 2 s"]}, never={"any": [r"done on a device"]}, device=False),
        # (the review of X176a) concurrent offers behind a launch that never ends (F1), a pass of a tree that fails alone (F2), the
        # program's end behind a busy device (F3), events seen ended late (F5); (of X176b, finding 1) facts given beyond the device's
        Config("many offers behind a launch that never ends, 4 workers", ["many_offers"], tune="always,launch_limit=0.5", fake="late:3", env={"PA68_WORKERS": "4"},
               want={"any": [r"set aside: a computation of \d+ elements did not end"]}, device=False),
        Config("many offers behind a launch that never ends, 128 workers", ["many_offers"], tune="always,launch_limit=0.5", fake="late:3", env={"PA68_WORKERS": "128"},
               want={"any": [r"set aside: a computation of \d+ elements did not end"]}, device=False, paths=("native",)),
        Config("a launch refused behind its kernel, which never ends", ["late_refused"], fake="read:1,late:1", tune="always,min_shared=0,launch_limit=1", env={"PA68_GC": "stress"},
               paths=("native",), want={"any": [r"offers 1: 1 memory refused;", r"offer stopped waiting: 1, given back: 0"]}, device=False),
        Config("a loop's launch refused behind its kernel, which never ends", [B + "body_refused"], fake="read:1,late:1", tune="always,launch_limit=0.5", env=vec_check.QUICK,
               paths=("native",), want={"any": [r"bodies 1: 1 memory refused;", r"offer stopped waiting: 1, given back: 0"]}, device=False),
        # (X298) and what stands behind it: as with CUDA's above, but every kernel takes a tenth of a second here, so that the launches before it were seen at work.  Then every launch is
        # refused so: what eleven hundred of them had is kept, more than the layer's table takes, and nobody waits for the device to give a place in it back
        Config("loops behind a launch refused behind its kernel, which never ends", ["../late/refused_early"], fake="slow:100000,late:3,read:5", tune="always,launch_limit=0.5", limit=30, env=dict(vec_check.QUICK, PA68_WORKERS="1"),
               want={"any": [r"bodies 3: 2 done on a device; 1 memory refused;", r"set aside: what a refused launch had queued did not end within 0.5 s"]}, paths=("native",), device=False, sched=True),
        Config("operations behind a launch refused behind its kernel, which never ends", ["../late/offers_refused"], fake="slow:100000,late:3,read:5", tune="always,launch_limit=0.5", limit=30,
               want={"any": [r"offers 4: 2 done on a device; 1 memory refused; 1 a device did not end in time;", r"set aside: a computation of 1000 elements did not begin within 0.5 s"]}, device=False, sched=True),
        # (and nothing of that where the device is busy for longer, with launches that end each in its time)
        Config("operations one behind the other, and loops' texts beside them", ["../late/text_beside_offers"], fake="slow:300000", tune="always,launch_limit=0.5", limit=60, env=dict(vec_check.QUICK, PA68_WORKERS="8"),
               want={"any": [r"offers 13: 13 done on a device;", r"bodies 2: .*(a text not loaded on a busy device|done on a device);"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False),
        *[Config("more launches refused behind a kernel that never ends than a device may have%s" % (", stress" if e else ""), ["../late/offers_refused"], fake="late:1,read", tune="always,launch_limit=5", limit=60, env=e,
                 want={"any": [r"offers 1025: 1024 memory refused; 1 its device was set aside while it waited;", r"offer stopped waiting: 1024, given back: 0, at most 1024 at a time"]}, never={"any": [r"FREED BEFORE"]}, paths=("native",), device=False) for e in ({}, {"PA68_GC": "stress"})],
        # (V9a, the second look) whatever a refused launch had queued runs when the queue is flushed next, and its blocks serve no other launch before; the refusal at
        # each step of a launch: a copy, the fills, the kernel, the reads, the flush.  (A read refused behind the kernel made the program wait launch_limit for an
        # event that nobody had flushed: here it would not end within the run's time)
        Config("a long wait asks seldom", [B + "body_map"], fake="slow:1000000,queries:4000", tune="always", env=vec_check.QUICK, want={"any": [r"bodies 1: 1 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False),   # (X281)
        *[Config("a call of a launch refused behind what it had queued, %s:%d" % (w, k), ["../late/refused_early"], fake="slow:300,%s:%d" % (w, k), tune="always,launch_limit=1000", limit=60,
                 env=dict(vec_check.QUICK, PA68_WORKERS="1", PA68_VEC_MEMORY="420K"), want={"any": [r"bodies 18: 17 done on a device; 1 memory refused;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False)
          for w, ks in (("write", (3, 8)), ("fill", (3, 10, 17)), ("first_kernel", (2, 9, 16)), ("read", (3, 6, 17, 18)), ("flush", (3, 10, 20))) for k in ks],
        # (a flush refused is made again: a copy's before the launch that needs it, and by whoever waits, as often as it takes; so a launch whose copies' flush was
        # refused is done, and one refused with its own flush keeps nobody waiting)
        *[Config("a flush of a launch refused behind what it had queued, %s" % f, ["../late/refused_early"], fake="slow:300,%s" % f, tune="always,launch_limit=1000", limit=60, env=dict(vec_check.QUICK, PA68_WORKERS="1", PA68_VEC_MEMORY="420K"),
                 want={"any": [r"bodies 18: %s;" % w]}, never={"any": [r"set aside: "]}, paths=("native",), device=False)
          for w, fs in (("18 done on a device", ("flush:1", "flush:6", "flush:7", "no_pinned,flush:5")), ("17 done on a device; 1 memory refused", ("flush:7,flushes:3", "flush:8,flushes:3", "flush:3,flushes:40"))) for f in fs],
        # (the head of the marks has not ended when the next loop needs the memory: whether that loop finds room is the clock's affair, that nothing is given back is not)
        Config("a call of a launch refused behind the write of its marks' head", ["../late/refused_head"], fake="first_kernel:1,slow_fill:300000", tune="always,launch_limit=1000", limit=60, env=dict(vec_check.QUICK, PA68_WORKERS="1", PA68_VEC_MEMORY="128K"),
               want={"any": [r"bodies 2: .*[12] memory refused;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False),
        # (a driver may leave a write or a read standing in its queue until the queue is flushed, and touch the program's memory only then: the specification's rule, NVIDIA's does
        # it at once.  Without pinned memory a launch's results are read so)
        *[Config("transfers that stand in their queue, a flush of theirs refused, %s" % k, ["../late/refused_early"], fake="late_transfers,%s" % k, tune="always,launch_limit=1000", limit=60, env=dict(vec_check.QUICK, PA68_WORKERS="1", PA68_VEC_MEMORY="420K"),
                 want={"any": [r"bodies 18: 18 done on a device;"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False) for k in ("flush:2", "flush:4", "flush:7", "no_pinned,flush:4", "no_pinned,flush:7")],
        *[Config("bodies by their text, transfers that stand in their queue%s" % w, [B + "body_rows2d", B + "body_copies", B + "body_copies_beside", B + "body_forms_checked"], fake=f, tune="always", env=vec_check.QUICK,
                 want={"any": [r"bodies \d+:.* [1-9]\d* done on a device"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False)
          for w, f in (("", "late_transfers"), (", no pinned memory", "late_transfers,no_pinned"))],
        Config("a pass of a tree fails alone", ["one_tree"], fake="broken:1", want={"any": [r"1 a device failed;", r"set aside: a computation failed on it"]}, device=False),
        Config("the program ends behind a launch that never ends", ["end_late"], fake="late:1", device=False),
        # (X308) a command before one that has ended is told as submitted still, as NVIDIA's driver does now and then: it is waited for, and nothing failed
        *[Config("earlier commands %s seen ended late, %s" % (w, f), ps, fake=f, tune="always", env=vec_check.QUICK, want={"any": [r"[1-9]\d* done on a device"]},
                 never={"any": [r"set aside: ", r"a device failed"]}, device=False, paths=how)
          for w, ps, how in (("of operations", ["ops", "one_tree", "many_offers"], ("native", "c")), ("of loops", [B + "body_rows2d", B + "body_forms_checked"], ("native",)))
          for f in ("behind:1", "behind:40", "behind:40,no_pinned", "behind:3,late_transfers")],
        # (longer than one look of the layer's lasts: nothing is late, for the launch has begun, and the next look goes on)
        Config("earlier commands seen ended much later", ["one_tree"], fake="behind:600", tune="always", env=vec_check.QUICK, want={"any": [r"[1-9]\d* done on a device"]}, never={"any": [r"set aside: ", r"a device failed"]}, device=False),
        # NVIDIA's build of a text waits for every kernel of its context: none is queued between the look that found the device idle and the build
        Config("a loop's text built beside sums whose kernel never ends", ["../late/text_beside_kernel"], fake="slow_source:600,late:1", tune="always,launch_limit=1", limit=30, env=dict(vec_check.QUICK, PA68_WORKERS="4"), paths=("native",),
               want={"any": [r"set aside: "]}, device=False),
        Config("a launch behind its own copies, each in its time", ["../late/launch_behind_moves"], fake="late_transfers,slow_copy:700000", tune="always,launch_limit=1", limit=60, paths=("native",),
               want={"any": [r"offers 2: 2 done on a device;"]}, never={"any": [r"set aside"]}, device=False),
        # a third of the launches refused behind their kernels, on a device that is never idle: what they had is given back behind the launches that end
        Config("launches refused on a device that is never idle", ["../late/never_idle"], fake="slow:3000,read_each:3", tune="always", limit=60, env=dict(vec_check.QUICK, PA68_WORKERS="4"), paths=("native",),
               want={"any": [r"offers 320: \d+ done on a device; 1\d\d memory refused;", r"at most \d at a time"]}, never={"any": [r"set aside", r"FREED BEFORE"]}, device=False),
        # (and one at a time: each has gone when the next is kept)
        Config("every second launch refused, one behind the other", ["../late/never_idle"], fake="read_each:4", tune="always", limit=60, env={"PA68_WORKERS": "1"}, paths=("native",),
               want={"any": [r"offers 320: 160 done on a device; 160 memory refused;", r"stopped waiting: 160, given back: 1(?:59|60), at most [12] at a time"]}, never={"any": [r"set aside", r"FREED BEFORE"]}, device=False),
        Config("events seen ended late", ["reap_late"], fake="lazy,first_kernel:1", want={"any": [r"launches kept with their storage after the offer stopped waiting: 1, given back: 1\b"]}, device=False),
        # (the rerun of the review of X176a, F1) a buffer released while a command of the context is not seen ended, and a
        # transfer of the program's memory on a queue whose kernel is not (the double's lazy events: NVIDIA's release and such
        # a transfer wait for the kernels), are violations of the double
        Config("releases behind commands seen ended late, 4 workers", ["many_offers", "one_tree", "par", "tree"], fake="lazy", env={"PA68_WORKERS": "4"},
               want={"any": [DONE]}, never={"any": [r"set aside: ", r"a device failed"]}, device=False),
        Config("offers from many tasks behind commands seen ended late, 4 workers", [TASKS], fake="lazy", env={"PA68_WORKERS": "4"},
               want={"any": [DONE]}, never={"any": [r"set aside: ", r"a device failed"]}, device=False, paths=("native",)),
        Config("a given memory.unified", ["ops"], env={"XDG_CACHE_HOME": "@FACTS:unified@"}, want={"any": [DONE, r"unified: no"]}, device=False),
        Config("given memory kinds beyond the device's", ["ops"], env={"XDG_CACHE_HOME": "@FACTS:kinds@"}, want={"any": [r"usable M0;"]}, device=False),
        # (V7c) the bodies of DPAR FOR loops by their OpenCL C text: the program built at the entry's first launch, the rows packed
        # into the launch's buffer and the record rewritten, the result copied home; the double reads the text as C and holds every
        # element access to the launch's buffers (an access beyond is STRICT: and the end of the run).  On the device as well
        Config("bodies by their text", ["../bodies/body_map", "../bodies/body_rows", "../bodies/body_short", "../bodies/body_int", "../bodies/body_nest",
                                        "../bodies/body_over_min", "../bodies/body_short_wrap", "../bodies/body_round32", "../bodies/body_rows2d",
                                        "../bodies/body_rows3d", "../bodies/body_rows_empty"],
               want={"any": [r"bodies \d+:.* [1-9]\d* done on a device", r"bodies' programs built [1-9]"]}, never={"any": [r"set aside: ", r"a device failed"]}, paths=("native",)),
        Config("bodies by their text, given back by the flag", ["../bodies/body_fail_last", "../bodies/body_fail_mid", "../bodies/body_fail_on", "../bodies/body_nan",
                                                               "../bodies/body_overflow", "../bodies/body_bounds", "../bodies/body_over_checked",
                                                               "../bodies/body_short_overflow", "../bodies/body_short_product",
                                                               "../bodies/body_leng_inf", "../bodies/body_leng_bits"],
               want={"any": [BODY_BACK]}, never={"any": [r"set aside: "]}, paths=("native",)),
        *[Config("bodies by their text, handed routines, %s workers%s" % (w, ", stress" if g else ""), BODIES_HANDED, env=dict(vec_check.QUICK, PA68_WORKERS=w, **({"PA68_GC": "stress,poison"} if g else {})),
                 never={"any": [r"set aside: ", r"a device failed"]}, paths=("native",)) for w, g in (("4", 0), ("128", 0), ("4", 1))],   # (V8g)
        Config("bodies by their text, marked iterations", BODIES_MARKS, want={"any": [BODY_BACK]}, never={"any": [r"set aside: ", r"a device failed", r", refused [1-9]"]}, paths=("native",)),   # (V8a)
        Config("bodies by their text, marked iterations, 128 workers", BODIES_MARKS, env=dict(vec_check.QUICK, PA68_WORKERS="128"), want={"any": [BODY_BACK]},
               never={"any": [r"set aside: ", r"a device failed"]}, paths=("native",)),
        Config("bodies by their text, marked iterations, a grid of 7 work-items", BODIES_MARKS, fake="grid:7", want={"any": [BODY_BACK]}, never={"any": [r"set aside: ", r"a device failed"]},
               paths=("native",), device=False),
        Config("no memory for the marks of a body's launch", [B + "body_marks_fail"], fake="alloc:5", want={"any": [r"bodies 1: 1 memory refused;"]},
               never={"any": [r"set aside: "]}, paths=("native",), device=False),
        Config("bodies by their text, every operation", [B + f for f in vec_check.FORMS], env=vec_check.QUICK, want={"any": [r"bodies \d+:.* [1-9]\d* done on a device"]},
               never={"any": [r"set aside: ", r"a device failed"]}, paths=("native",)),   # (V7d)
        # (V7d) NVIDIA's build of a program waits for every kernel of the context: begun only where nothing runs, within a limit
        Config("a body's text to be built beside a launch that never ends", [B + "body_busy"], fake="late:1", tune="always,launch_limit=2", env={"PA68_WORKERS": "4"},
               want={"any": [AT_WORK, r"not loaded on a busy device 1;"]}, paths=("native",), device=False),
        Config("bodies by their text, 4 workers", ["../bodies/body_map", "../bodies/body_cancel"], env={"PA68_WORKERS": "4"}, never={"any": [r"set aside: "]}, paths=("native",)),
        # (V7c, the review's F4) no program is built for a loop the model gives the host; (F5) seventy entries, a program each (the
        # table grows by doubling); a build without memory is its own outcome, never a text the driver did not take
        Config("bodies' texts: the model gives the host every loop", ["../bodies/body_map"], tune="model,margin=1e9",
               want={"any": [r"\d+ the model chose the host"]}, never={"any": [r"bodies' programs built", r"set aside: "]}, paths=("native",)),
        Config("bodies' texts: seventy entries", ["../bodies/body_entries"], env={"PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "1"},
               want={"any": [r"bodies 70: 70 done on a device;", r"bodies' programs built 70 in "]}, never={"any": [r"set aside: "]}, paths=("native",)),
        Config("a body's text built without memory", ["../bodies/body_map"], fake="body_build_nomem",
               want={"any": [r"bodies \d+:.* [1-9]\d* memory refused;", r"refused for want of memory [1-9]"]},
               never={"any": [r"a text the driver did not take", r"set aside: "]}, paths=("native",), device=False),
        Config("a body's text the driver does not take", ["../bodies/body_map"], fake="body_build_fail",
               want={"any": [r"bodies \d+:.* 1 a text the driver did not take;", r"refused 1: the driver did not build it \(-11\)"]}, never={"any": [r"set aside: "]},
               paths=("native",), device=False),
        Config("a driver that does not take the verification's texts, the library's operations", ["ops"], fake="body_build_fail", facts=False, want={"any": [DONE, r"no loop is given to it"]}, paths=("native",), device=False),
        Config("a driver that does not take the verification's texts of loops", ["../bodies/body_map"], fake="body_build_fail", facts=False, env=vec_check.QUICK,
               want={"any": [lib + r" 0: no loop is given to it: its driver does not take the text of the loop `[a-z 0-9]+': the driver .*the fake driver refuses a body's text"]},
               never={"any": [r"a text the driver did not take", r"set aside: ", r"bodies \d+: .*done on a device"]}, paths=("native",), device=False),
        # (its quotients of REAL are wrong, so it has no binary64: the texts that need it are not asked of the driver, which would not take them, and the loops of integers are its own still)
        Config("a device without binary64 whose driver takes no text with it", ["../bodies/body_int"], fake="arith,body_build_fail64", facts=False, env=vec_check.QUICK,
               want={"any": [r"bodies (\d+): \1 done on a device;"]}, never={"any": [r"no loop is given to it", r"a text the driver did not take", r"set aside: "]}, paths=("native",), device=False),
        Config("a driver that takes no text with binary64, which the device has", ["../bodies/body_int"], fake="body_build_fail64", facts=False, env=vec_check.QUICK,
               want={"any": [r"no loop is given to it: its driver does not take the text of the loop `[a-z ]*reals"]}, never={"any": [r"set aside: ", r"bodies \d+: .*done on a device"]}, paths=("native",), device=False),
        # (480 loops one behind the other: what a launch used serves the next)
        Config("a launch's memory serves the next", [B + "body_buffers"], fake="made:8", tune="always", env=dict(vec_check.QUICK, PA68_WORKERS="1", PA68_VEC_MEMORY="1M"), want={"any": [r"bodies 480: 480 done on a device;"]}, never={"any": [r"set aside: "]},
               paths=("native",), device=False),
        Config("device memory within the budget", [B + "body_buffers", B + "body_buffers_grow", B + "body_two_tasks"] + [B + p for p in BODIES_BUDGET], fake="held:1048576", tune="always",
               env=dict(vec_check.QUICK, PA68_WORKERS="16", PA68_VEC_MEMORY="1M"), want={"any": [r"bodies \d+:.* [1-9]\d* done (on a device|but for marked iterations);"]}, never={"any": [r"set aside: "]}, paths=("native",), device=False, limit=600),
        Config("a long build of a text beside collections and a second launch of it", ["../bodies/body_build_beside"], fake="slow_build:1500",
               env={"PA68_GC": "stress", "PA68_WORKERS": "4"}, want={"any": [r"bodies 2: 2 done on a device;", r"collections beside the build of a text [1-9]"]},
               paths=("native",), device=False),
        Config("short loops beside the long build of their text", [B + "body_build_many"], fake="slow_build:3000", tune="model,margin=1e-9",
               env=dict(vec_check.QUICK, PA68_WORKERS="4"), want={"any": [r"bodies 2400: 1[234]\d\d done on a device; 1[012]\d\d a text not loaded on a busy device;", r"bodies' programs built 1 in .* not loaded on a busy device 1[012]\d\d;"]}, paths=("native",), device=False),   # (V7d)
    ]

def check_ends(s0, a, base, facts, scratch, fail):
    """the ways a run ends behind a loss that nobody has told (ended_ecc:1): a run that says it ended well ends with the failure instead, one that has failed or that
    names a status of its own keeps it; natively, on the interactive engine, and a session at its end.  Through C every value is at home when an
    operation is done, and the loss is none of the run's.  The same without the loss ends as it says"""
    here = os.path.join(scratch, "ends"); shutil.copytree(facts, here); flags = a.flags.split() + ["--gnu"] + (["--standard", a.gnu] if a.gnu else [])
    env = {k: v for k, v in base.items() if not k.startswith("PA68_VEC")}
    env.update({"XDG_CACHE_HOME": here, "PA68_VEC": "cuda", "PA68_VEC_MEMORY": "64M", "PA68_VEC_TUNE": "attach=wait,offload=always,min_shared=0", "PA68_DEVICES": os.path.join(s0, "pa68devices"), "PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "1"})
    text = "BEGIN INT n = 40000; VEC [1 : n] REAL r; r := DPAR FOR i TO n DO i * 2.0 OD; print ((r[n] > 1.0, newline)); %s END\n"
    rows = "ACCESS ROWS BEGIN INT n = 200000; REF [] REAL x = VEC [1 : n] REAL; FOR i TO n DO x[i] := i OD; [] REAL z = x + x; print ((z[n] > 1.0, newline)); %s END\n"
    for name, tail, plain, lost in (("its end", "SKIP", 0, 71), ("its end through C", "SKIP", 0, 0), ("stop", "GOTO stop", 0, 71), ("an exit with 0", "posix_exit (0)", 0, 71), ("an exit with 3", "posix_exit (3)", 3, 3), ("a failure", "print (r[n + 1])", 1, 1)):
        src = os.path.join(scratch, "end_%s.a68" % name.replace(" ", "_")); c_path = name.endswith("C"); open(src, "w").write((rows if c_path else text) % tail); exe = src[:-4] + ".n"
        c = run_limited([os.path.join(s0, "pa68cc" if c_path else "pa68nc")] + flags + ["--vec=sim:/dev/null", src, "-o", exe], 300, env=base)
        if c.returncode != 0: fail(f"a run's end, {name}: does not compile: {c.stderr[-300:]!r}"); continue
        for how, cmd in (("compiled", [exe]),) if c_path else (("compiled", [exe]), ("pa68jrun", [os.path.join(s0, "pa68jrun")] + flags + ["--vec=cuda", src])):
            for word, due in ((None, plain), ("ended_ecc:1", lost)):
                q = run_limited(cmd, 300, env=dict(env, **({"PA68_FAKE_DRIVER": word} if word else {}))); says = re.search(LOST_END[1], q.stderr) is not None
                if q.returncode != due or says != (word is not None and lost == 71): fail(f"a run's end, {name}, {how}, {word or 'no loss'}: status {q.returncode}, {due} expected: {q.stdout[-60:]!r} {q.stderr[-300:]!r}")
    lines = "INT n = 40000\nVEC [1 : n] REAL r\nr := DPAR FOR i TO n DO i * 2.0 OD\nr[n] > 1.0\n1 + 1\n"
    for word, due in ((None, 0), ("ended_ecc:1", 71)):
        q = run_limited([os.path.join(s0, "pa68i"), "--native", "--vec=cuda"] + flags, 300, env=dict(env, **({"PA68_FAKE_DRIVER": word} if word else {})), input=lines)
        if q.returncode != due or "+2" not in q.stdout or (re.search(LOST_END[1], q.stderr) is not None) != (due == 71): fail(f"a session's end, {word or 'no loss'}: status {q.returncode}, {due} expected: {q.stdout[-100:]!r} {q.stderr[-300:]!r}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--library", required=True, choices=("opencl", "cuda", "both"))
    g = ap.add_mutually_exclusive_group(required=True); g.add_argument("--fake"); g.add_argument("--device", action="store_true")
    ap.add_argument("--programs", default="tests/vec/offer")
    ap.add_argument("--flags", default="--standard rt/prelude/standard.a68"); ap.add_argument("--gnu", default="rt/prelude/ga68compat.a68")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default=None)
    ap.add_argument("--sweep", action="store_true", help="what has no fixed times twice, with loops that look cheap and with loops that look dear, and nothing else")   # (V8f)
    ap.add_argument("--sanitizer", default=None)
    ap.add_argument("--kth", type=int, default=0, metavar="N", help="loops on two devices of which the k-th call of a kind goes wrong, for k up to N, and nothing else")   # (V10)
    a = ap.parse_args()
    if a.kth and (not a.fake or a.library not in KTH or a.kth < 3): print("vecdriver: --kth N goes with --fake, cuda or both, and N from 3 on (the first flushes are copies', made again unseen)"); return 2
    if a.sanitizer and not (a.device and a.library == "cuda"): print("vecdriver: --sanitizer goes with --device and cuda"); return 2
    s0 = os.path.abspath(a.build); progs = os.path.abspath(a.programs); lib = a.library
    devices = os.path.join(s0, "pa68devices")
    scratch = tempfile.mkdtemp(prefix="vecdriver-check.", dir=os.environ.get("TMPDIR"))
    base = {k: v for k, v in os.environ.items() if not k.startswith("PA68_") and k != "LD_LIBRARY_PATH"}
    base["PA68_HOST_QUIET"] = "1000000"   # (X272: the host's record is kept whatever runs beside the check)
    want_lib = {"opencl": ["libOpenCL.so.1"], "cuda": ["libcuda.so.1"], "both": ["libOpenCL.so.1", "libcuda.so.1"]}[lib]
    if a.fake:
        fakes = [os.path.abspath(d) for d in a.fake.split(":")]
        base["LD_LIBRARY_PATH"] = ":".join(fakes)
        for w in want_lib:
            if not any(os.path.exists(os.path.join(d, w)) for d in fakes):
                print(f"vecdriver: no double {w} in {a.fake}"); shutil.rmtree(scratch, ignore_errors=True); return 1
    listed = "opencl,cuda" if lib == "both" else lib
    # the devices: their names and UUIDs (none on a machine without them: not tried)
    p = run_limited([devices, "cuda" if lib == "both" else lib], 120, env=base)
    uuids = re.findall(r"^uuid = ([0-9a-f]{32})", p.stdout, re.M); name = re.search(r"^name = (.*) \[", p.stdout, re.M)
    if a.device and not uuids:
        print(f"vecdriver: {lib}: not tried (no device attaches here: {p.stdout.strip()[:200]!r})"); shutil.rmtree(scratch, ignore_errors=True); return 0
    if not uuids: print(f"vecdriver: the double finds no device: {p.stdout[-300:]!r} {p.stderr[-300:]!r}"); return 1
    device_name = name.group(1) if name else "?"
    if a.fake and device_name not in ("a fake OpenCL device", "a fake CUDA device"): fail(f"the device is {device_name!r}, not the double's")
    # the verification op by op: passes; under `arith` it finds binary64 = none
    vlib = "cuda" if lib == "both" else lib
    # (side by side: each tries every loop of the verification by both texts)
    injected = [None] + (["arith"] + ["roots:%d" % k for k in (1, 2, 4, 8)] if a.fake else [])
    with ThreadPoolExecutor(max_workers=min(6, a.jobs)) as pool: verdicts = dict(zip(injected, pool.map(lambda w: run_limited([devices, "--verify", vlib], 900, env=dict(base, PA68_FAKE_DRIVER=w) if w else base), injected)))
    v = verdicts[None]
    if v.returncode != 0 or "the verification passed: binary64 native" not in v.stdout or re.search(r": [1-9]\d* of \d+ (lengths )?.*differ", v.stdout):
        fail(f"pa68devices --verify {vlib}: status {v.returncode}: {v.stdout[-600:]!r}")
    for key in ("binary64 = native", "binary32.div = correct", "binary32.contract = no", "binary32.denormals = yes", "memory.kinds = M0", "binary64.sqrt = correct", "binary32.sqrt = correct", "binary32.round = nearest"):
        if f"{key} [verified]" not in v.stdout: fail(f"pa68devices --verify {vlib}: no {key} [verified]")
    if a.fake:
        v = verdicts["arith"]
        if v.returncode == 0 or "binary64 = none [verified]" not in v.stdout: fail(f"pa68devices --verify {vlib} under arith: status {v.returncode}: {v.stdout[-400:]!r}")
        for k, words in ((1, ("approximate", "correct", "nearest")), (2, ("correct", "approximate", "nearest")), (4, ("correct", "correct", "other")), (8, ("correct", "correct", "nearest"))):   # (a root a unit in the last place off, a value cut off to binary32: its verification finds it, and nothing else)
            v = verdicts[f"roots:{k}"]
            if v.returncode == 0 or not all(f"{key} = {w} [verified]" in v.stdout for key, w in zip(("binary64.sqrt", "binary32.sqrt", "binary32.round", "binary64", "binary32.div"), words + ("native", "correct"))):
                fail(f"pa68devices --verify {vlib} under roots:{k}: status {v.returncode}: {v.stdout[-600:]!r}")
        for one in (["opencl", "cuda"] if lib == "both" else [lib]):   # (more devices than a program looks at: the tool says so too)
            q = run_limited([devices, one], 120, env=dict(base, PA68_FAKE_DRIVER="devices:9"))
            if q.returncode != 0 or f"pa68devices: {one}: 9 devices are there; the first 8 are looked at" not in q.stderr or q.stdout.count("[device]") != 8: fail(f"pa68devices {one} with nine devices: status {q.returncode}: {q.stdout.count('[device]')} listed, {q.stderr[-300:]!r}")
    if a.fake:   # (V9a) whether the system ends long kernels, as the driver says it
        for one in (["opencl", "cuda"] if lib == "both" else [lib]):
            for word, due in (("windows", True), ("", False)):
                q = run_limited([devices, one], 120, env=dict(base, PA68_FAKE_DRIVER=word) if word else base)
                if q.returncode != 0 or ("limits.launch_time = 1 [asked]" in q.stdout) != due: fail(f"pa68devices {one}, {word or 'no word'}: status {q.returncode}, limits.launch_time {'missing' if due else 'there'}: {q.stdout[-400:]!r}")
    # the facts, verified once without injection (with cuda: managed memory verified and measured)
    facts = os.path.join(scratch, "facts")
    for one in (["opencl", "cuda"] if lib == "both" else [lib]):
        q = run_limited([devices, one], 120, env=base); u1 = re.findall(r"^uuid = ([0-9a-f]{32})", q.stdout, re.M)
        m = run_limited([devices, "--measure", one, "--uuid", u1[0] if u1 else "-", "--limit", "60"], 120, env=dict(base, XDG_CACHE_HOME=facts))
        if m.returncode != 0: fail(f"pa68devices --measure {one}: status {m.returncode}: {m.stdout[-300:]!r} {m.stderr[-300:]!r}")
        if one == "cuda" and not re.search(r"^memory.kinds = M0,M2 \[verified\]", m.stdout, re.M): fail(f"pa68devices --measure cuda: managed memory not verified: {m.stdout[-600:]!r}")
        for key in ("shared.move_in_bw", "shared.fresh_bw"):   # (V9e: a move of what the host has written, and of memory nobody has used)
            if one == "cuda" and not re.search(rf"^{re.escape(key)} = .* \[measured\]", m.stdout, re.M): fail(f"pa68devices --measure cuda: no {key} measured")
    if lib == "both" and a.fake:   # (V9a) OpenCL's double as a device of its own; below both get the same rates, whatever else ran while they were measured
        other = dict(base, PA68_FAKE_DRIVER="other_device"); q = run_limited([devices, "opencl"], 120, env=other); u1 = re.findall(r"^uuid = ([0-9a-f]{32})", q.stdout, re.M)
        m = run_limited([devices, "--measure", "opencl", "--uuid", u1[0] if u1 else "-", "--limit", "60"], 120, env=dict(other, XDG_CACHE_HOME=facts))
        if m.returncode != 0 or u1 == uuids[:1]: fail(f"pa68devices --measure opencl, another device: status {m.returncode}, uuid {u1}: {m.stdout[-300:]!r} {m.stderr[-300:]!r}")
    if lib == "cuda" and a.fake:   # (V9a) the second device of the double: below both get the same rates
        two = dict(base, PA68_FAKE_DRIVER="two_devices"); q = run_limited([devices, "cuda"], 120, env=two); u2 = re.findall(r"^uuid = ([0-9a-f]{32})", q.stdout, re.M)
        m = run_limited([devices, "--measure", "cuda", "--uuid", u2[-1] if u2 else "-", "--limit", "60"], 120, env=dict(two, XDG_CACHE_HOME=facts))
        if m.returncode != 0 or len(set(u2)) != 2: fail(f"pa68devices --measure cuda, the second of two devices: status {m.returncode}, uuids {u2}: {m.stdout[-300:]!r} {m.stderr[-300:]!r}")
    # (the reviews of X176a and X176b, finding 1) facts' directories whose files give what the device never announced; each run
    # of a configuration that names one takes a copy of its own (@FACTS:tag@)
    def facts_variant(tag, pairs, moves=(), rates=()):   # (moves: where the record has the line; a measurement may leave one out; rates: whatever it had)
        if not os.path.isdir(facts): fail(f"facts_{tag}: no facts' directory to copy (its measurement failed)"); return
        dst = os.path.join(scratch, "facts_" + tag); shutil.copytree(facts, dst)
        dev = os.path.join(dst, "pa68", "devices")
        for f in os.listdir(dev):
            if not re.fullmatch(r"[0-9a-f]{32}(-\w+)?\.record", f): continue
            p = os.path.join(dev, f); text = open(p).read()
            for pattern, repl in moves: text = re.sub(pattern, repl, text, flags=re.M)
            for k, v in rates: text = re.sub(r"^rate\.%s = .*\n" % k, "", text, flags=re.M).rstrip("\n") + "\nrate.%s = %s [measured]\n" % (k, v)
            for pattern, repl in pairs:
                text, k = re.subn(pattern, repl, text, flags=re.M)
                if k != 1: fail(f"facts_{tag}: no line {pattern!r} in {f}")
            open(p, "w").write(text)
    if a.fake:   # what a person gives, by the tool itself: a capability that the verification did not find, and one taken away
        for tag, inject, words, told in (("gave", "arith", ["binary64=native", "memory.total=64G"], True), ("took", None, ["binary64=none"], False)):
            env = dict(base, XDG_CACHE_HOME=os.path.join(scratch, "facts_" + tag))
            if inject: env["PA68_FAKE_DRIVER"] = inject
            for one in (["opencl", "cuda"] if lib == "both" else [lib]):
                m = run_limited([devices, "--measure", one, "--uuid", uuids[0], "--limit", "60"], 120, env=env)
                if m.returncode != 0: fail(f"pa68devices --measure {one}, facts_{tag}: status {m.returncode}: {m.stderr[-300:]!r}")
            m = run_limited([devices, "--set", uuids[0]] + words, 60, env=env)
            says = [f"pa68devices: {one}: binary64 = native is noted and not used: the verification found none, and a value given by hand only takes away" for one in (["opencl", "cuda"] if lib == "both" else [lib])]
            if m.returncode != 0 or (told and not all(w in m.stderr for w in says)) or (not told and m.stderr): fail(f"pa68devices --set {words}: status {m.returncode}: {m.stderr[-500:]!r}")
            q = run_limited([devices, "cuda" if lib == "both" else lib], 60, env=env); both = ("binary64 = none [verified]\nbinary64 = native [given]\n" if told else "binary64 = native [verified]\nbinary64 = none [given]\n")
            if both not in q.stdout: fail(f"pa68devices {lib}, facts_{tag}: what was found and what was given do not stand together: {q.stdout[-900:]!r}")
    facts_variant("unified", [(r"^memory\.unified = .*$", r"\g<0>\nmemory.unified = yes [given]")])
    if lib == "cuda" and a.fake: facts_variant("unproven", [(r"^shared\.renew = yes .*$", "shared.renew = no [verified]"), (r"^shared\.renew_lat = .*\n", ""), (r"^shared\.renew_bw = .*\n", "")])   # (V9e)
    if lib in ("both", "cuda") and a.fake: facts_variant("even", [], rates=[(k, v) for k, v in
                                                        (("launch_lat", "1e-5"), ("copy_in_bw", "1e10"), ("copy_out_bw", "1e10"), ("device_bw", "1e11"), ("binary64", "1e11"), ("binary32", "1e11"), ("int64", "1e11"), ("conversion", "1e11"))],
                                                         moves=[(r"^shared\.move_%s = .*$" % k, "shared.move_%s = %s [measured]" % (k, v)) for k, v in (("lat", "1e-7"), ("in_bw", "1e12"), ("out_bw", "1e12"))])
    # every figure that the model needs of a device with shared memory: a measurement beside other programs may leave some out (a launch's latency that holds a slice of another program's
    # time leaves no time for the kernels, and a fault's comes out below zero), and then no device is chosen for a rate not known
    if lib == "cuda" and a.fake: facts_variant("known", [], rates=[(k, v) for k, v in
                                                        (("launch_lat", "1e-5"), ("copy_in_bw", "1e10"), ("copy_out_bw", "1e10"), ("device_bw", "1e11"), ("binary64", "1e11"), ("binary32", "1e11"), ("int64", "1e11"), ("conversion", "1e11"))],
                                               moves=[(r"^shared\.(?:move|fault)_\w+ = .*\n", ""), (r"\A([\s\S]*?)\n*\Z", r"\1\n" + "".join("shared.%s = %s [measured]\n" % f for f in
                                                      (("move_lat", "1e-5"), ("move_in_bw", "1e10"), ("move_out_bw", "1e10"), ("fault_lat", "1e-5"), ("fault_in_bw", "1e10"), ("fault_out_bw", "1e10"))))])
    if lib == "cuda" and a.fake:   # (V9a) the driver's release where libcuda's file names none: from the management library beside it (as under WSL), else the file stands for it
        wsl = os.path.join(scratch, "wsl"); os.makedirs(wsl); shutil.copy(os.path.join(fakes[0], "libcuda.so.1"), os.path.join(wsl, "libcuda.so.1.1")); os.symlink("libcuda.so.1.1", os.path.join(wsl, "libcuda.so.1"))
        q = run_limited([devices, "cuda"], 120, env=dict(base, LD_LIBRARY_PATH=wsl))
        if not re.search(r"^driver\.version = 1\.1 \(a file of \d+ bytes, \d+\) api \d+ \[asked\]$", q.stdout, re.M): fail(f"pa68devices cuda, a library whose name tells no release: {q.stdout[:500]!r}")
        shutil.copy(os.path.join(fakes[0], "..", "nvml", "libnvidia-ml.so.1"), wsl); q = run_limited([devices, "cuda"], 120, env=dict(base, LD_LIBRARY_PATH=wsl))
        if not re.search(r"^driver\.version = 620\.99\.01 api \d+ \[asked\]$", q.stdout, re.M): fail(f"pa68devices cuda, the management library beside it: {q.stdout[:500]!r}")
    facts_variant("other", [])
    if lib == "cuda" and a.fake: check_ends(s0, a, base, facts, scratch, fail)
    facts_variant("nokinds", [(r"^memory\.kinds = (\S+) \[verified\]$", r"\g<0>\nmemory.kinds =  [given]")])
    facts_variant("fused", [(r"^binary32\.contract = no \[verified\]$", r"\g<0>\nbinary32.contract = yes [given]")])
    facts_variant("kinds", [(r"^memory\.kinds = .*$", r"\g<0>\nmemory.kinds = M0,M2 [given]")])
    # (X176c) the host's rates: a [host] section with its four rates at the counts of threads measured, kept as host.record
    # beside the devices' facts; copies of the facts' directory whose host.record is wrong in one way each (C2)
    h = run_limited([devices, "--measure", "host"], 300, env=dict(base, XDG_CACHE_HOME=facts))
    if h.returncode != 0 or not h.stdout.startswith("pa68 device record 1\n[host]\n"): fail(f"pa68devices --measure host: status {h.returncode}: {h.stdout[:300]!r} {h.stderr[-300:]!r}")
    m = re.search(r"^limits\.compute_units = (\d+) ", h.stdout, re.M); units = int(m.group(1)) if m else 0
    counts = [1]
    while counts[-1] < units: counts.append(min(units, counts[-1] * 2))
    for key in ("rate.binary64_at", "rate.int64_at", "rate.conversion_at", "rate.tree_at"):
        m = re.search(rf"^{re.escape(key)} = ([0-9 ]+) \[measured\]$", h.stdout, re.M)
        if not m: fail(f"pa68devices --measure host: no {key} measured: {h.stdout[-600:]!r}"); continue
        rates = [int(x) for x in m.group(1).split()]
        if len(rates) != len(counts) or not all(1 <= r <= 10000 for r in rates): fail(f"pa68devices --measure host: {key} = {m.group(1)}: not a rate at each of {counts} threads (tens of millions of elements a second)")
    # (X177f) the two terms of co-execution: microseconds of calling helpers at each count of threads (0 at one), the division's own cost
    m = re.search(r"^rate\.help_at = ([0-9 ]+) \[measured\]$", h.stdout, re.M)
    if not m or len(m.group(1).split()) != len(counts) or m.group(1).split()[0] != "0" or not all(0 <= int(x) <= 1000000 for x in m.group(1).split()):
        fail(f"pa68devices --measure host: no rate.help_at in microseconds at each of {counts} threads: {h.stdout[-600:]!r}")
    m = re.search(r"^rate\.split_lat = (\S+) \[measured\]$", h.stdout, re.M)
    if not m or not (0 <= float(m.group(1)) < 1): fail(f"pa68devices --measure host: no rate.split_lat in seconds: {h.stdout[-600:]!r}")
    for key in ("rate.binary64", "rate.binary32", "rate.int64", "rate.conversion", "rate.device_bw"):   # (V9a) what one thread does, for the time of a loop's iterations
        m = re.search(rf"^{re.escape(key)} = (\S+) \[measured\]$", h.stdout, re.M)
        if not m or not 1e7 <= float(m.group(1)) <= 1e12: fail(f"pa68devices --measure host: no {key} of one thread: {h.stdout[-600:]!r}")
    kept = os.path.join(facts, "pa68", "devices", "host.record")
    if not os.path.exists(kept): fail("pa68devices --measure host: no host.record in the facts' directory")
    else:
        text = open(kept).read()
        for tag, edited in (("brand", re.sub(r"^name = .*$", "name = another processor [asked]", text, flags=re.M)),
                            ("version", re.sub(r"^pa68\.version = .*$", "pa68.version = 0.0.1 [verified]", text, flags=re.M)),
                            # (a key twice with the same value, a second section with nothing in it: each refused for that alone)
                            ("twice", re.sub(r"^(rate\.tree_at = .*\n)", r"\1\1", text, count=1, flags=re.M)),
                            ("sections", text + ("" if text.endswith("\n") else "\n") + "[host]\n"),
                            ("given", re.sub(r"^(rate\.tree_at = [0-9 ]+) \[measured\]$", r"\1 [given]", text, flags=re.M)),
                            ("cut", re.sub(r"^rate\.tree_at = .*\n", "", text, flags=re.M)),
                            ("range", re.sub(r"^rate\.tree_at = [0-9 ]+ ", "rate.tree_at = " + " ".join(["0"] * len(counts)) + " ", text, flags=re.M)),
                            # (X177f) a record of an older release (without the cost of calling helpers), a division's cost out of range
                            ("helpcut", re.sub(r"^rate\.help_at = .*\n", "", text, flags=re.M)),
                            ("onecut", re.sub(r"^rate\.binary64 = .*\n", "", text, flags=re.M)),   # (V9a) a record of before without the rates of one thread
                            ("splitrange", re.sub(r"^rate\.split_lat = \S+ ", "rate.split_lat = 2 ", text, flags=re.M))):
            if edited == text: fail(f"host.record: the edit {tag} changes nothing"); continue
            d = os.path.join(scratch, "facts_" + tag); shutil.copytree(facts, d)
            open(os.path.join(d, "pa68", "devices", "host.record"), "w").write(edited)
    # (C4) the processors of the affinity mask: two
    t = run_limited(["taskset", "-c", "0,1", devices, "--measure", "host"], 300, env=dict(base, PA68_VEC_CACHE="off"))
    if t.returncode != 0 or not re.search(r"^limits\.compute_units = 2 ", t.stdout, re.M) or not re.search(r"^rate\.tree_at = \d+ \d+ \[measured\]$", t.stdout, re.M):
        fail(f"pa68devices --measure host under two processors: status {t.returncode}: {t.stdout[-400:]!r}")
    names = sorted(f[:-4] for f in os.listdir(progs) if f.endswith(".a68"))
    exes = {}
    def compile_one(job):
        n, path, opt = job
        src = os.path.join(progs, n + ".a68")
        extra = open(os.path.join(progs, n + ".flags")).read().split() if os.path.exists(os.path.join(progs, n + ".flags")) else ["--vec=sim:/dev/null"] if os.path.basename(n).startswith("handed") else []
        exe = os.path.join(scratch, f"{os.path.basename(n)}.{path}{'.opt' if opt else ''}")
        q = run_limited([os.path.join(s0, "pa68nc" if path == "native" else "pa68cc")] + a.flags.split() + ([] if "--no-gnu" in extra else ["--gnu", "--standard", a.gnu]) + [x for x in extra if x != "--no-gnu"] + (["--opt"] if opt else []) + [src, "-o", exe], 900)
        if q.returncode != 0: fail(f"{n} ({path}{' --opt' if opt else ''}): the compilation ended with {q.returncode}: {q.stderr[-300:]!r}")
        else: exes[job] = exe
    cs = [c for c in (kth(lib, a.kth) if a.kth else configs(lib)) if (not a.only or a.only in c.name) and (a.fake or c.device)]
    if a.only and not cs: ap.error("--only: no configuration has %r in its name (a text, no expression)" % a.only)
    wanted = sorted({n for c in cs for n in c.programs} | ({"ops", "big_host"} if a.fake else set()))   # (X176c: the runs of their own)
    jobs = [(n, path, opt) for n in wanted for path in ("native", "c") for opt in (False, True)]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(compile_one, jobs))
    runs = [(c, n, path, opt, t) for c in cs for n in c.programs for path in c.paths for opt in (False, True) for t in vec_check.times_of(c, os.path.join(progs, n + ".a68"), a.sweep)]
    for c in cs:
        for n in c.programs: assert n in names or "/" in n, n
    def run_one(r):
        c, n, path, opt, (said_of, times) = r
        exe = exes.get((n, path, opt))
        if not exe: return
        where = f"{c.name}: {n} ({path}{' --opt' if opt else ''}){said_of}"
        env = dict(base)
        env.update({"PA68_VEC": c.lst or listed, "PA68_VEC_TUNE": "attach=wait,offload=" + c.tune, "PA68_VEC_VERBOSE": "1", "PA68_DEVICES": devices})
        if c.facts: env["XDG_CACHE_HOME"] = facts
        else: env["PA68_VEC_CACHE"] = "off"
        if c.fake: env["PA68_FAKE_DRIVER"] = c.fake
        env.update(times); env.update(c.env)
        run_dir = tempfile.mkdtemp(dir=scratch)
        if c.sched: env.update({"PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": os.path.join(run_dir, "sched.log")})
        for k, v in c.env.items():   # (a facts' directory of the run's own, copied from a prepared one; another double beside --fake's)
            m = re.fullmatch(r"@FACTS:(\w+)@", v)
            if m: shutil.copytree(os.path.join(scratch, "facts_" + m.group(1)), os.path.join(run_dir, "facts")); env[k] = os.path.join(run_dir, "facts")
            elif "@FAKE@" in v:
                env[k] = v.replace("@FAKE@", os.path.dirname(os.path.abspath(a.fake.split(":")[0])))
                if k == "LD_LIBRARY_PATH" and not any(os.path.exists(os.path.join(d, w)) for d in env[k].split(":") for w in ("libcuda.so.1", "libOpenCL.so.1")):
                    # (X199: without its double the loader takes the machine's own driver, and the device ran the configuration)
                    fail(f"{where}: no double in {env[k]} (make it first): not run"); return
        if a.sanitizer:   # (X199) memcheck over the program and the processes it starts, a log each
            q = run_limited([a.sanitizer, "--tool", "memcheck", "--target-processes", "all", "--log-file", os.path.join(run_dir, "memcheck.%p.log"), exe], 1800, env=env, cwd=run_dir)
            logs = sorted(glob.glob(os.path.join(run_dir, "memcheck.*.log")))
            texts = [open(l, errors="replace").read() for l in logs]
            counts = [re.findall(r"ERROR SUMMARY: (\d+) errors?", t) for t in texts]
            with lock: sanitized["runs"] += 1; sanitized["processes"] += len(logs)
            if not logs or any(not c for c in counts) or any(int(x) for c in counts for x in c):
                first = [l for t in texts for l in t.splitlines() if re.match(r"=========\s+\S", l) and "COMPUTE-SANITIZER" not in l and "SUMMARY" not in l][:4]
                fail(f"{where}: memcheck: {len(logs)} logs, errors {[c for c in counts]}: {' | '.join(first)} (kept in {run_dir})"); return
        else: q = run_limited([exe], c.limit, env=env, cwd=run_dir)
        out = open(os.path.join(progs, n + ".out")).read()
        status = int(open(os.path.join(progs, n + ".status")).read()) if os.path.exists(os.path.join(progs, n + ".status")) else 0
        diag = open(os.path.join(progs, n + ".diag")).read() if os.path.exists(os.path.join(progs, n + ".diag")) else ""
        report = "\n".join(l for l in q.stderr.splitlines() if l.startswith("pa68 vec:"))
        said = "".join(l + "\n" for l in q.stderr.splitlines() if not l.startswith("pa68 vec:") and not l.startswith("pa68: vector kernels"))
        said_cmp = said.replace(os.path.join(progs, n + ".a68"), os.path.basename(n) + ".a68")   # (V7c: a program of another directory, ../bodies/X, is named X there)
        said_cmp = re.sub(r"\S*/prelude/(\w+\.a68):\d+:\d+", r"\1", said_cmp)
        said_cmp = re.sub(r"[^\s@]*/lib/(\w+\.a68):\d+:\d+", r"\1", said_cmp)
        special = c.expect.get((n, path))
        if special:
            if q.returncode != special[0] or not re.search(special[1], said): fail(f"{where}: status {q.returncode}, {special[0]} expected with {special[1]!r}: {said[-300:]!r}")
            if len(special) < 3: shutil.rmtree(run_dir, ignore_errors=True); return   # (a program that ends by the loss writes no report)
            status, diag = special[0], said_cmp
        if q.returncode != status: fail(f"{where}: status {q.returncode}, {status} expected: {said[-300:]!r}")
        if q.stdout != out: fail(f"{where}: the output differs from {n}.out: {q.stdout[:300]!r}")
        if said_cmp != diag: fail(f"{where}: the error stream is not {n}.diag's: {said_cmp[-300:]!r}")
        if c.kth and re.search(KTH_SEEN, report):
            with lock: kth_seen[c.kth] = kth_seen.get(c.kth, 0) + 1
        if c.kth and re.search(KTH_ASIDE, report) and ": set aside: " not in report: fail(f"{where}: no device is set aside, though a loop says why one is:\n{report}")
        if c.named and f'"{device_name}"' not in report and not (c.fake == "no_device"): fail(f"{where}: the report names no {device_name!r}:\n{report}")
        for w in c.want.get("any", []) + c.want.get(path, []):
            if n in ("fail_overflow", "fail_division", "fail_sum", "fail_late") and w == DONE: continue
            if not re.search(w, report): fail(f"{where}: the report has no line like {w!r}:\n{report}")
        for w in c.never.get("any", []) + c.never.get(path, []):
            if re.search(w, report): fail(f"{where}: the report has a line like {w!r}:\n{report}")
        if c.counts is not None and path == "native":   # ((V7c, the review's F3) every loop's outcome)
            b = os.path.basename(n); got = [l[len("pa68 vec: bodies "):] for l in report.split("\n") if l.startswith("pa68 vec: bodies ")]
            if b not in c.counts: fail(f"{where}: no line of bodies is expected for {b} (vec-check's TEXT_BODIES_M0)")
            else:
                line = vec_check.line_of_bodies(c.counts[b], opt)
                if line is not None and got != [line]: fail(f"{where}: the report's line of bodies is {got!r}, not {line!r}")
            for w in vec_check.HANDED_SAID.get(b, ([], []))[bool(opt)]:
                if not re.search(w, report, re.M): fail(f"{where}: the report has no line like {w!r}:\n{report}")
        if c.sched:   # (X176e) the scheduler's log made again by sched-check's rules
            log = os.path.join(run_dir, "sched.log"); text = open(log, errors="replace").read() if os.path.exists(log) else ""
            if not text: fail(f"{where}: the scheduler wrote no log")
            try: sched.check_lines(text.split("\n"))
            except sched.Fail as e: fail(f"{where}: sched-check: {e}")
            for w in c.log_want.get("any", []) + c.log_want.get(path, []):
                if not re.search(w, text, re.M): fail(f"{where}: the scheduler's log has no line like {w!r}")
            for w in c.log_never.get("any", []) + c.log_never.get(path, []):
                if re.search(w, text, re.M): fail(f"{where}: the scheduler's log has a line like {w!r}")
        shutil.rmtree(run_dir, ignore_errors=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(run_one, runs))
    if a.kth and not a.only:
        for w in KTH[lib][2]:
            if w != "record" and not kth_seen.get(w): fail(f"the k-th {w}: no run's report says that anything went wrong")
        print("vecdriver: --kth %d: runs in which a call went wrong, by its kind: %s" % (a.kth, ", ".join("%s %d" % (w, kth_seen.get(w, 0)) for w in KTH[lib][2])))
    # (X176c, C5, C6, C1) runs of their own, one after the other
    exe = exes.get(("ops", "native", False))
    if exe and a.fake and not a.sweep and not a.kth and os.path.isdir(os.path.join(facts, "pa68", "devices")):   # (no facts' directory: its measurement failed, said above)
        senv = dict(base); senv.update({"PA68_VEC": listed, "PA68_VEC_VERBOSE": "1", "PA68_DEVICES": devices})
        # C5: a program that ends while its measurement of the host runs (ended here by a signal once the measuring child
        # has begun: a program of its own ends before or after the measurement by the machine's speed): the child writes
        # host.record all the same, and the next run takes it
        d5 = os.path.join(scratch, "facts_short"); shutil.copytree(facts, d5); os.remove(os.path.join(d5, "pa68", "devices", "host.record"))
        e5 = dict(senv, XDG_CACHE_HOME=d5, PA68_VEC_TUNE="attach=wait,probe_limit=0.05,offload=model")
        p5 = subprocess.Popen([exe], env=dict(e5, PA68_VEC_TUNE="attach=wait,probe_limit=10,offload=model"), cwd=tempfile.mkdtemp(dir=scratch),
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        def measuring(pid):   # the program's child that measures the host, if one runs
            for c in os.listdir("/proc"):
                try:
                    if c.isdigit() and int(open(f"/proc/{c}/stat").read().rsplit(")", 1)[1].split()[1]) == pid and b"--measure\0host" in open(f"/proc/{c}/cmdline", "rb").read(): return int(c)
                except (OSError, ValueError, IndexError): pass
            return 0
        child = 0
        for _ in range(1000):
            child = measuring(p5.pid)
            if child or p5.poll() is not None: break
            time.sleep(0.01)
        p5.kill(); p5.wait()
        if not child: fail("the host's measurement beyond its program: no measuring child was seen while the program ran")
        hr = os.path.join(d5, "pa68", "devices", "host.record")
        for _ in range(300):
            if os.path.exists(hr): break
            time.sleep(0.1)
        q = run_limited([exe], 120, env=e5, cwd=tempfile.mkdtemp(dir=scratch))
        if q.returncode != 0 or not re.search(r"the host's rates from \S*/host\.record", q.stderr): fail(f"the host's measurement beyond a short program: the second run: status {q.returncode}: {q.stderr[-400:]!r}")
        # (X272) a machine that is never quiet: the record goes to host.preliminary, and the next program takes that one
        os.remove(hr); early = hr.replace("host.record", "host.preliminary"); wrote = []
        for k in range(2):
            q = run_limited([exe], 300, env=dict(e5, PA68_HOST_QUIET="-1000", PA68_VEC_TUNE="attach=wait,probe_limit=120,offload=model"), cwd=tempfile.mkdtemp(dir=scratch))
            if q.returncode != 0 or "the host's rates measured now" not in q.stderr or os.path.exists(hr) or not os.path.exists(early): fail(f"a machine that is never quiet, run {k + 1}: status {q.returncode}, host.record {os.path.exists(hr)}, host.preliminary {os.path.exists(early)}: {q.stderr[-400:]!r}"); break
            wrote.append(os.stat(early).st_mtime_ns)
        if len(wrote) == 2 and wrote[0] != wrote[1] and wrote[1] - wrote[0] < 55e9: fail("a machine that is never quiet: the second program measured the host again within a minute")
        # C6: a host.record that is a named pipe holds no program (X279: the measurement of the host took longer than 20 s beside two whole checks,
        # and the program went on without it, as it may; the limits here are for a program that a pipe holds for good)
        d6 = os.path.join(scratch, "facts_fifo"); shutil.copytree(facts, d6); h6 = os.path.join(d6, "pa68", "devices", "host.record"); os.remove(h6); os.mkfifo(h6)
        q = run_limited([exe], 300, env=dict(senv, XDG_CACHE_HOME=d6, PA68_VEC_TUNE="attach=wait,probe_limit=120,offload=model"), cwd=tempfile.mkdtemp(dir=scratch))
        if q.returncode != 0 or "the host's rates measured now" not in q.stderr: fail(f"a host.record that is a named pipe: status {q.returncode}: {q.stderr[-400:]!r}")
        if os.path.exists(h6) and not os.path.isfile(h6): os.remove(h6)
        # C6: a device's facts' file that is a named pipe: refused, the device verified now
        d7 = os.path.join(scratch, "facts_fifo_device"); shutil.copytree(facts, d7); dev7 = os.path.join(d7, "pa68", "devices")
        pipes = [f for f in os.listdir(dev7) if re.fullmatch(r"[0-9a-f]{32}(-\w+)?\.record", f)]
        for f in pipes: os.remove(os.path.join(dev7, f)); os.mkfifo(os.path.join(dev7, f))
        q = run_limited([exe], 300, env=dict(senv, XDG_CACHE_HOME=d7, PA68_VEC_TUNE="attach=wait,probe_limit=120,offload=always"), cwd=tempfile.mkdtemp(dir=scratch))
        if q.returncode != 0 or "refused (no regular file)" not in q.stderr: fail(f"a device's facts' file that is a named pipe: status {q.returncode}: {q.stderr[-400:]!r}")
        for f in pipes:
            if os.path.exists(os.path.join(dev7, f)) and not os.path.isfile(os.path.join(dev7, f)): os.remove(os.path.join(dev7, f))
        # C1: a program of 700 MB under a memory limit of 1 GiB, offload=model, no host.record
        big = exes.get(("big_host", "native", False))
        probe = subprocess.run(["systemd-run", "--user", "--scope", "--quiet", "-p", "MemoryMax=1G", "true"], capture_output=True, timeout=60) if shutil.which("systemd-run") else None
        if big and probe is not None and probe.returncode == 0:
            d1 = os.path.join(scratch, "facts_mem"); shutil.copytree(facts, d1); os.remove(os.path.join(d1, "pa68", "devices", "host.record"))
            q = run_limited(["systemd-run", "--user", "--scope", "--quiet", "-p", "MemoryMax=1G", "-p", "MemorySwapMax=0", big], 600,
                            env=dict(senv, XDG_CACHE_HOME=d1, PA68_VEC_TUNE="offload=model"), cwd=tempfile.mkdtemp(dir=scratch))
            if q.returncode != 0 or q.stdout != open(os.path.join(progs, "big_host.out")).read(): fail(f"a program of 700 MB in 1 GiB with offload=model: status {q.returncode}: {q.stderr[-300:]!r}")
        else: print("vecdriver: a program of 700 MB in 1 GiB: not tried (no scope with a memory limit can be made here)")
    shutil.rmtree(scratch, ignore_errors=True)
    if failures:
        print("\n".join(sorted(failures))); print(f"vecdriver: {len(failures)} failures"); return 1
    if a.sweep: print(f"vecdriver: --sweep: {listed}: {len(runs)} runs of what has no fixed times: every verdict the same"); return 0
    print(f"vecdriver: {listed} {'through the double' if a.fake else 'on ' + repr(device_name)}: verified op by op; {len(wanted)} programs, {len(runs)} runs "
          f"natively and through C, with and without --opt, under {len(cs)} configurations: every output the host's, the work where the driver let it go"
          + (f"; memcheck over {sanitized['runs']} runs ({sanitized['processes']} processes)" if a.sanitizer else ""))
    return 0

if __name__ == "__main__":
    sys.exit(main())
