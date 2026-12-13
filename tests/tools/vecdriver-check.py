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
                 sched=False, log_want=None, log_never=None, counts=None):
        self.name, self.programs, self.tune, self.fake, self.facts, self.env, self.named = name, programs, tune, fake, facts, env or {}, named
        self.sched, self.log_want, self.log_never = sched, log_want or {}, log_never or {}   # (X176e) the scheduler's log, judged
        self.counts = counts   # ((V7c, the review's F3) a program's whole line of bodies, natively: vec-check's TEXT_BODIES_M0)
        self.want, self.never, self.paths, self.device, self.lst, self.expect = want or {}, never or {}, paths, device, lst, expect or {}

DONE = r"offers \d+:.* [1-9]\d* done on a device"
TASKS = "../../gc/vec_offer"   # (tests/gc/vec_offer.a68: offers from the bodies of a parallel loop and a future at once)
ALL = ["ops", "noreal", "fail_overflow", "fail_division", "fail_sum", "fail_late", "model", "notvec", "rewrite", "par", "home_offer", "tree"]
LOST = (71, r"error F-resource-exhaustion: the device that held these values was lost")
def configs(lib):   # ((V7c, the review's F3) the double's configurations of bodies' texts count every loop, memory of its own)
    cs = configs_listed(lib)
    for c in cs:
        if c.name.startswith("bodies by their text") and c.counts is None: c.counts = vec_check.TEXT_BODIES_M0
    return cs
def configs_listed(lib):
    if lib == "both":
        return [Config("both libraries", ["ops", "tree"], want={"any": [DONE, r"a device reached twice counts once; this view is taken", r"device cuda 0 ", r"facts: from \S*-cuda\.record"]},
                       never={"any": [r"device opencl 0 ", r"set aside: ", r"verified now"]}),
                # (the review of X176b, findings 7, 8) the view that works, in either order of the list
                Config("both libraries, OpenCL's view set aside", ["ops"], fake="no_fp64", want={"any": [DONE, r"device cuda 0 "]}, device=False),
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
        Config("memory refused", ["ops"], fake="alloc:5", lst="cuda:copies", want={"any": [r"1 memory refused;", DONE]}, never={"any": [r"set aside: "]}, device=False),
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
        Config("lost behind a late launch", ["lost_late"], tune="always,launch_limit=0.5,min_shared=0", fake="slow_ecc:1", expect={("lost_late", "native"): LOST}, device=False),
        Config("lost, the program's rows on the host", ["lost_host"], tune="always,min_shared=1M", fake="ecc:1", want={"any": [r"1 a device was lost;"]}, device=False),
        Config("launches refused, then done", ["leak_launch"], fake="launch_first:4096", want={"any": [DONE]}, device=False, paths=("native",)),
        Config("the device's memory full, then free", ["leak_alloc"], fake="alloc_first:4096", want={"any": [DONE]}, device=False, paths=("native",)),
        Config("copies behind a launch that never ends, many offers", ["many_offers"], lst="cuda:copies", tune="always,launch_limit=0.5", fake="late:3",
               env={"PA68_WORKERS": "4"}, want={"any": [r"set aside: a computation of \d+ elements did not end"]}, device=False),
        Config("a driver with the older entries", ["ops"], env={"LD_LIBRARY_PATH": "@FAKE@/cuda_old"}, want={"any": [DONE]}, device=False),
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
        Config("a driver without cuDeviceGetUuid", ["ops"], env={"LD_LIBRARY_PATH": "@FAKE@/cuda_ancient"}, facts=False, named=False,
               want={"any": [r"cuda:: no device \(the driver has neither cuDeviceGetUuid_v2 nor cuDeviceGetUuid"]}, never={"any": [r"done on a device"]}, device=False),
        Config("a given memory.unified", ["ops"], env={"XDG_CACHE_HOME": "@FACTS:unified@"}, want={"any": [DONE, r"unified: no"]}, device=False),
        Config("given memory kinds beyond the device's", ["ops"], fake="no_managed", env={"XDG_CACHE_HOME": "@FACTS:kinds@"}, want={"any": [r"usable M0;"]}, device=False),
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
        Config("a pass of a tree fails alone", ["one_tree"], fake="broken:1", want={"any": [r"1 a device failed;", r"set aside: a computation failed on it"]}, device=False),
        Config("the program ends behind a launch that never ends", ["end_late"], fake="late:1", device=False),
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
               want={"any": [r"bodies \d+:.* [1-9]\d* given back by the flag"]}, never={"any": [r"set aside: "]}, paths=("native",)),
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
        Config("a long build of a text beside collections and a second launch of it", ["../bodies/body_build_beside"], fake="slow_build:1500",
               env={"PA68_GC": "stress", "PA68_WORKERS": "4"}, want={"any": [r"bodies 2: 2 done on a device;", r"collections beside the build of a text [1-9]"]},
               paths=("native",), device=False),
    ]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--library", required=True, choices=("opencl", "cuda", "both"))
    g = ap.add_mutually_exclusive_group(required=True); g.add_argument("--fake"); g.add_argument("--device", action="store_true")
    ap.add_argument("--programs", default="tests/vec/offer")
    ap.add_argument("--flags", default="--standard rt/prelude/standard.a68"); ap.add_argument("--gnu", default="rt/prelude/ga68compat.a68")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default=None)
    ap.add_argument("--sanitizer", default=None)
    a = ap.parse_args()
    if a.sanitizer and not (a.device and a.library == "cuda"): print("vecdriver: --sanitizer goes with --device and cuda"); return 2
    s0 = os.path.abspath(a.build); progs = os.path.abspath(a.programs); lib = a.library
    devices = os.path.join(s0, "pa68devices")
    scratch = tempfile.mkdtemp(prefix="vecdriver-check.", dir=os.environ.get("TMPDIR"))
    base = {k: v for k, v in os.environ.items() if not k.startswith("PA68_") and k != "LD_LIBRARY_PATH"}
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
    v = run_limited([devices, "--verify", vlib], 900, env=base)
    if v.returncode != 0 or "the verification passed: binary64 native" not in v.stdout or re.search(r": [1-9]\d* of \d+ (lengths )?.*differ", v.stdout):
        fail(f"pa68devices --verify {vlib}: status {v.returncode}: {v.stdout[-600:]!r}")
    for key in ("binary64 = native", "binary32.div = correct", "binary32.contract = no", "binary32.denormals = yes", "memory.kinds = M0"):
        if f"{key} [verified]" not in v.stdout: fail(f"pa68devices --verify {vlib}: no {key} [verified]")
    if a.fake:
        v = run_limited([devices, "--verify", vlib], 900, env=dict(base, PA68_FAKE_DRIVER="arith"))
        if v.returncode == 0 or "binary64 = none [verified]" not in v.stdout: fail(f"pa68devices --verify {vlib} under arith: status {v.returncode}: {v.stdout[-400:]!r}")
    # the facts, verified once without injection (with cuda: managed memory verified and measured)
    facts = os.path.join(scratch, "facts")
    for one in (["opencl", "cuda"] if lib == "both" else [lib]):
        q = run_limited([devices, one], 120, env=base); u1 = re.findall(r"^uuid = ([0-9a-f]{32})", q.stdout, re.M)
        m = run_limited([devices, "--measure", one, "--uuid", u1[0] if u1 else "-", "--limit", "60"], 120, env=dict(base, XDG_CACHE_HOME=facts))
        if m.returncode != 0: fail(f"pa68devices --measure {one}: status {m.returncode}: {m.stdout[-300:]!r} {m.stderr[-300:]!r}")
        if one == "cuda" and not re.search(r"^memory.kinds = M0,M2 \[verified\]", m.stdout, re.M): fail(f"pa68devices --measure cuda: managed memory not verified: {m.stdout[-600:]!r}")
        if one == "cuda" and not re.search(r"^shared.move_in_bw = .* \[measured\]", m.stdout, re.M): fail(f"pa68devices --measure cuda: no shared.move_in_bw measured")
    # (the reviews of X176a and X176b, finding 1) facts' directories whose files give what the device never announced; each run
    # of a configuration that names one takes a copy of its own (@FACTS:tag@)
    def facts_variant(tag, pairs):
        if not os.path.isdir(facts): fail(f"facts_{tag}: no facts' directory to copy (its measurement failed)"); return
        dst = os.path.join(scratch, "facts_" + tag); shutil.copytree(facts, dst)
        dev = os.path.join(dst, "pa68", "devices")
        for f in os.listdir(dev):
            if not re.fullmatch(r"[0-9a-f]{32}(-\w+)?\.record", f): continue
            p = os.path.join(dev, f); text = open(p).read()
            for pattern, repl in pairs:
                text, k = re.subn(pattern, repl, text, flags=re.M)
                if k != 1: fail(f"facts_{tag}: no line {pattern!r} in {f}")
            open(p, "w").write(text)
    facts_variant("unified", [(r"^memory\.unified = .*$", "memory.unified = yes [given]")])
    facts_variant("kinds", [(r"^memory\.kinds = .*$", "memory.kinds = M0,M2 [given]")])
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
        extra = open(os.path.join(progs, n + ".flags")).read().split() if os.path.exists(os.path.join(progs, n + ".flags")) else []
        exe = os.path.join(scratch, f"{os.path.basename(n)}.{path}{'.opt' if opt else ''}")
        q = run_limited([os.path.join(s0, "pa68nc" if path == "native" else "pa68cc")] + a.flags.split() + ["--gnu", "--standard", a.gnu] + extra + (["--opt"] if opt else []) + [src, "-o", exe], 900)
        if q.returncode != 0: fail(f"{n} ({path}{' --opt' if opt else ''}): the compilation ended with {q.returncode}: {q.stderr[-300:]!r}")
        else: exes[job] = exe
    cs = [c for c in configs(lib) if (not a.only or a.only in c.name) and (a.fake or c.device)]
    wanted = sorted({n for c in cs for n in c.programs} | ({"ops", "big_host"} if a.fake else set()))   # (X176c: the runs of their own)
    jobs = [(n, path, opt) for n in wanted for path in ("native", "c") for opt in (False, True)]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(compile_one, jobs))
    runs = [(c, n, path, opt) for c in cs for n in c.programs for path in c.paths for opt in (False, True)]
    for c in cs:
        for n in c.programs: assert n in names or "/" in n, n
    def run_one(r):
        c, n, path, opt = r
        exe = exes.get((n, path, opt))
        if not exe: return
        where = f"{c.name}: {n} ({path}{' --opt' if opt else ''})"
        env = dict(base)
        env.update({"PA68_VEC": c.lst or listed, "PA68_VEC_TUNE": "attach=wait,offload=" + c.tune, "PA68_VEC_VERBOSE": "1", "PA68_DEVICES": devices})
        if c.facts: env["XDG_CACHE_HOME"] = facts
        else: env["PA68_VEC_CACHE"] = "off"
        if c.fake: env["PA68_FAKE_DRIVER"] = c.fake
        env.update(c.env)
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
        else: q = run_limited([exe], 300, env=env, cwd=run_dir)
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
            shutil.rmtree(run_dir, ignore_errors=True); return   # (a program that ends by the loss writes no report)
        if q.returncode != status: fail(f"{where}: status {q.returncode}, {status} expected: {said[-300:]!r}")
        if q.stdout != out: fail(f"{where}: the output differs from {n}.out: {q.stdout[:300]!r}")
        if said_cmp != diag: fail(f"{where}: the error stream is not {n}.diag's: {said_cmp[-300:]!r}")
        if c.named and f'"{device_name}"' not in report and not (c.fake == "no_device"): fail(f"{where}: the report names no {device_name!r}:\n{report}")
        for w in c.want.get("any", []) + c.want.get(path, []):
            if n in ("fail_overflow", "fail_division", "fail_sum", "fail_late") and w == DONE: continue
            if not re.search(w, report): fail(f"{where}: the report has no line like {w!r}:\n{report}")
        for w in c.never.get("any", []) + c.never.get(path, []):
            if re.search(w, report): fail(f"{where}: the report has a line like {w!r}:\n{report}")
        if c.counts is not None and path == "native":   # ((V7c, the review's F3) every loop's outcome)
            b = os.path.basename(n); got = [l[len("pa68 vec: bodies "):] for l in report.split("\n") if l.startswith("pa68 vec: bodies ")]
            if b not in c.counts: fail(f"{where}: no line of bodies is expected for {b} (vec-check's TEXT_BODIES_M0)")
            elif c.counts[b] is not None and got != [c.counts[b]]: fail(f"{where}: the report's line of bodies is {got!r}, not {c.counts[b]!r}")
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
    # (X176c, C5, C6, C1) runs of their own, one after the other
    exe = exes.get(("ops", "native", False))
    if exe and a.fake and os.path.isdir(os.path.join(facts, "pa68", "devices")):   # (no facts' directory: its measurement failed, said above)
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
        # C6: a host.record that is a named pipe holds no program
        d6 = os.path.join(scratch, "facts_fifo"); shutil.copytree(facts, d6); h6 = os.path.join(d6, "pa68", "devices", "host.record"); os.remove(h6); os.mkfifo(h6)
        q = run_limited([exe], 60, env=dict(senv, XDG_CACHE_HOME=d6, PA68_VEC_TUNE="attach=wait,probe_limit=2,offload=model"), cwd=tempfile.mkdtemp(dir=scratch))
        if q.returncode != 0 or "the host's rates measured now" not in q.stderr: fail(f"a host.record that is a named pipe: status {q.returncode}: {q.stderr[-400:]!r}")
        if os.path.exists(h6) and not os.path.isfile(h6): os.remove(h6)
        # C6: a device's facts' file that is a named pipe: refused, the device verified now
        d7 = os.path.join(scratch, "facts_fifo_device"); shutil.copytree(facts, d7); dev7 = os.path.join(d7, "pa68", "devices")
        pipes = [f for f in os.listdir(dev7) if re.fullmatch(r"[0-9a-f]{32}(-\w+)?\.record", f)]
        for f in pipes: os.remove(os.path.join(dev7, f)); os.mkfifo(os.path.join(dev7, f))
        q = run_limited([exe], 60, env=dict(senv, XDG_CACHE_HOME=d7, PA68_VEC_TUNE="attach=wait,probe_limit=20,offload=always"), cwd=tempfile.mkdtemp(dir=scratch))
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
    print(f"vecdriver: {listed} {'through the double' if a.fake else 'on ' + repr(device_name)}: verified op by op; {len(wanted)} programs, {len(runs)} runs "
          f"natively and through C, with and without --opt, under {len(cs)} configurations: every output the host's, the work where the driver let it go"
          + (f"; memcheck over {sanitized['runs']} runs ({sanitized['processes']} processes)" if a.sanitizer else ""))
    return 0

if __name__ == "__main__":
    sys.exit(main())
