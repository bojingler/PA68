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
import argparse, contextlib, importlib.util, io, os, re, shutil, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
_spec = importlib.util.spec_from_file_location("sched_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "sched-check.py"))
sched = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(sched)   # (X177c) the judge of the scheduler's log

threading.stack_size(1 << 20)
failures = []; lock = threading.Lock(); self_test_lock = threading.Lock()
def fail(what):
    with lock: failures.append(what)

class Config:
    def __init__(self, name, record, programs, tune="always", env=None, want=None, never=None, expect=None, tool=True, paths=("native", "c"),
                 log_want=None, log_never=None, self_test=False, log_count=None, limit=300, quiet=False, counts=None, times=None, says=None):
        self.says = says   # (V8h) a device for each: what its record says otherwise than the configuration's record
        self.times = times   # (V8f) why its loops keep the times that programs have (times_of)
        self.name, self.record, self.programs, self.tune, self.env = name, record, programs, tune, env or {}
        self.want, self.never, self.expect, self.tool, self.paths = want or {}, never or {}, expect or {}, tool, paths
        self.log_want, self.log_never, self.self_test, self.log_count = log_want or {}, log_never or {}, self_test, log_count or {}
        self.limit = limit   # (the review of X177d, G1: seconds a run may take; a program that may hang gets a short one)
        self.quiet = quiet   # ((V7c) no report and no log: the whole error stream is the program's .diag, a line of the layer's included)
        self.counts = counts   # ((V7c, the review's F3) a program's whole line of bodies, natively: TEXT_BODIES)

# (V8f) a loop is offered where its first chunk, which the host measures, leaves enough of it.  That hangs on how fast the host is at the
# moment: what waits for an offer passes on a busy machine and fails on an idle one.  So the rule: a program with loops of its own
# has the times of QUICK, in every configuration of both tools, unless the configuration says why not (times=).  --sweep holds what
# has no fixed times: every such run twice, once with loops that look ten times as cheap as they do and once with loops that look dear
QUICK = {"PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "1"}   # (the review of V7b: a first chunk that ends at once, so that every loop offers its rest)
AS_PROGRAMS = "its loops are long enough for any host: the first chunk and the offer as programs have them"
MEASURED = "the model needs what an iteration costs, which a first chunk of one does not tell"
TIMES = (("loops look cheap", {"PA68_MEASURE_NS": "50000", "PA68_CHUNK_NS": "200000"}), ("loops look dear", QUICK))
COUNTED = {"PA68_WORKERS": "1", "PA68_MEASURE_NS": "100000", "PA68_CHUNK_NS": "200000"}   # (V9a: the model counts what a device does, and measures what the host takes: a tenth of a millisecond
# of each loop, for in less the first pages of the result are most of it; such a test's loops are twice and more on their side)
def has_loops(src, seen={}):
    if src not in seen: seen[src] = re.search(r"\bDPAR\s+FOR\b", open(src, encoding="utf-8").read()) is not None
    return seen[src]
def record_of(records, name, run_dir):   # (V9b) NAME+dear: NAME with devices that do a million operations a second, so that the count says that short and simple loops pay to be divided
    path = os.path.join(records, name.removesuffix("+dear") + ".rec")
    if not name.endswith("+dear"): return path
    devices, host = open(path).read().split("[host]"); devices, k = re.subn(r"^(rate\.(?:binary64|binary32|int64|conversion)) = .*$", r"\1 = 1e6", devices, flags=re.M); assert k >= 8, name
    out = os.path.join(run_dir, name + ".rec")
    with open(out, "w") as f: f.write(devices + "[host]" + host)
    return out
def times_of(c, src, sweep):   # the runs of a program under a configuration: what is said of each, and its times
    fixed = "PA68_MEASURE_NS" in c.env or has_loops(src) and not c.times
    if not sweep: return [("", QUICK if fixed else {})]   # (the configuration's own environment comes behind these)
    return [] if fixed else [(" [%s]" % n, e) for n, e in (TIMES[:1] if c.times == MEASURED else TIMES)]

def told_records(path, says, where):   # (V8h) records written for a run: the lines of the one at path, those of the keys told replaced or added (the host's part stays)
    made = []
    for k, told in enumerate(says):
        lines = open(path, encoding="utf-8").read().split("\n"); at = lines.index("[host]"); mine = [l for l in lines[:at] if l.split(" = ")[0] not in told and not l.startswith("uuid = ")]
        made.append(os.path.join(where, "told%d.rec" % k))
        open(made[-1], "w", encoding="utf-8").write("\n".join(mine + ["uuid = 5049a000-0070-0000-0001-%012d" % k] + ["%s = %s" % (q, told[q]) for q in told] + lines[at:]))
    return made
# (V8h) turns by a modelled clock: 1001 iterations, one of them the host's first, 100 given back, four workers.  A device is foreseen at ten microseconds and what
# one iteration takes the host; the host takes 250, or what is said.  A device's launch and iterations take 20 and the marked ones 25 on the host; DEAR marks take the device a millisecond more.
# The counts are worked out from the rules: the loop's account grows by what its turns take, and a side is tried when 32 times its loss has been spent
SURE = {"sim.body_each": "1e-8", "sim.mark_each": "0", "sim.host_each": "1e-6", "sim.host_mark": "1e-6", "sim.first_each": "1e-6"}; DEAR = dict(SURE, **{"sim.mark_each": "1e-5"})
COMES_BACK = {"sim.body_each": "1e-10", "sim.host_each": "1e-7", "sim.first_each": "1e-7", "sim.host_mark": "2e-7"}
WAY = dict(SURE, **{"sim.body_each": "1e-10", "sim.host_each": "5e-8", "sim.first_each": "5e-8", "rate.launch_lat": "1e-6", "shared.move_lat": "7e-5"})
SHARED_OUT = {"rate.device_bw": "1.6e7", "sim.body_each": "1e-6", "sim.mark_each": "0", "sim.host_each": "1e-5", "sim.host_mark": "0", "sim.first_each": "1e-5"}
IN_PLACE = dict(SHARED_OUT, **{"sim.host_each": "2e-5", "sim.first_each": "2e-5", "shared.move_lat": "5e-4", "rate.copy_in_bw": "2.7e7", "rate.copy_out_bw": "1e18"})
COUNTED_OPS = {"rate.device_bw": "1e12", "rate.int64": "7.5e7"}
HOST_BETWEEN = {"sim.host_each": "4.8e-6", "sim.first_each": "4.8e-6", "sim.mark_each": "5e-5"}

DONE = r"offers \d+:.* [1-9]\d* done on a device"
DIVIDED = r"offers \d+:.* [1-9]\d* divided between a device and the host"   # (X177f)
SPLIT_OK = ["split_maps", "split_sums", "split_tasks", "split_history"]; SPLIT_FAIL = ["fail_split_head", "fail_split_tail", "fail_split_both", "fail_split_sum"]
ELEMENT = r"offers \d+:.* [1-9]\d* an element the device would not give"   # (X177f)
ALL = ["ops", "noreal", "fail_overflow", "fail_division", "fail_sum", "fail_late", "model", "notvec", "rewrite", "par", "home_offer", "tree"]
# (V7b) the bodies of DPAR FOR loops (tests/vec/bodies): taken by a device that runs them (sim.bodies = host), given back by the flag
BODIES_OK = ["body_map", "body_rows", "body_short", "body_int", "body_nest", "body_short_mixed"]
MARKS = ["body_marks", "body_marks_lie", "body_marks_fail", "body_marks_dear", "body_marks_beside", "body_marks_lost", "body_marks_home", "body_marks_slow", "body_powers_marks"]   # (V8a)
COPIES = ["body_copies", "body_copies_beside", "body_two_tasks"]   # (V9a)
BODIES_FLAG = ["body_fail_last", "body_fail_mid", "body_fail_on", "body_nan", "body_overflow"]
# (V7c, the review of V7c: F3) what becomes of every loop of a program run by its text: the report's line "bodies N: ...", whole.
# A row named otherwise than by subscripts (a bound, a trim held by an identity) is the body's copy on the heap, which no shared
# domain holds (X82): (V9a) a device with shared memory takes those loops by copies, as one with memory of its own does
TEXT_BODIES = dict({p: "1: 1 done on a device;" for p in ["body_map", "body_short", "body_int", "body_round32"]}, body_short_mixed="2: 2 done on a device;",
                   # (V8a) the iterations a text would not give: the host computes these alone where a launch has room for them all
                   **{p: "1: 1 given back by the flag;" for p in ["body_fail_on", "body_nan", "body_leng_bits"]},
                   **{p: "1: 1 done but for marked iterations;" for p in ["body_fail_last", "body_fail_mid", "body_overflow", "body_bounds", "body_short_overflow",
                                                                          "body_short_product", "body_leng_inf", "body_marks_fail", "body_marks_dear", "body_marks_lost",
                                                                          "body_marks_home", "body_marks_slow", "body_marks_lie"]},
                   body_marks="12: 1 done on a device; 8 done but for marked iterations; 3 given back by the flag;",
                   body_marks_beside="24: 12 done on a device; 12 done but for marked iterations;",
                   body_rows="2: 2 done on a device;", body_rows_empty="2: 2 done on a device;", body_nest="4: 4 done on a device;",
                   body_over_min="3: 3 done on a device;", body_short_wrap="3: 3 done on a device;",
                   body_over_checked="3: 2 done on a device; 1 done but for marked iterations;", body_entries="70: 70 done on a device;",
                   body_rows2d="3: 3 done on a device;", body_rows3d="3: 3 done on a device;",
                   body_copies="5: 5 done on a device;", body_copies_beside="12: 12 done on a device;", body_two_tasks="20: 20 done on a device;",   # (V9a)
                   # (V7d) every operation, size and mode a body may have, a loop each (gen_forms.py's; the second program with every check on)
                   body_forms="39: 39 done on a device;", body_forms_checked="8: 8 done on a device;",
                   # (V8b) the operations of 128 bits, the shifts and places of bits of every size (a trim is asked for its bounds)
                   body_forms_wide="12: 12 done on a device;", body_forms_wide_checked="1: 1 done on a device;",
                   body_wide_mixed="5: 5 done on a device;",
                   # (V8c) powers with an integral exponent: denoted, computed, in a routine the loop is handed; and under every check
                   body_powers="15: 15 done on a device;", body_powers_checked="5: 5 done on a device;", body_powers_marks="2: 2 done but for marked iterations;",
                   body_names="7: 7 done on a device;", body_cancel=None,
                   body_blank="6: 6 done on a device;",   # (X259d) values nobody gave: the zero pattern, a blank for a character
                   # (X259b) without the optimiser and with it: a variable declared without a value has its pattern stored by the
                   # optimiser alone, and a device takes a body only where every path writes what it reads
                   body_afresh=("1: 1 done on a device;", "8: 8 done on a device;"))
# (V8g) loops that are handed routines: which of them the launch finds a text for, whole, and why the others stay.  A row
# that a routine reads, or that a parameter names, is a copy on the heap: (V9a) a device with shared memory takes such a loop by copies
HANDED = ["body_handed", "body_handed_env", "body_handed_many", "body_handed_tasks", "body_handed_fail", "body_handed_none", "body_handed_formats", "body_handed_ones", "body_handed_twelve", "body_handed_ends", "body_handed_wide", "handed", "handed_calls"]
TEXT_BODIES.update(body_handed="28: 28 done on a device;", body_handed_env="19: 19 done on a device;", body_handed_many="104: 104 done on a device;", body_handed_tasks="96: 96 done on a device;",
                      body_handed_fail="3: 1 done on a device; 2 done but for marked iterations;", body_handed_none="2: 2 done on a device;", body_handed_formats="4: 4 done on a device;", body_handed_ones="72: 72 done on a device;", body_handed_twelve="2: 2 done on a device;", body_handed_ends="5: 5 done on a device;", body_handed_wide="4: 4 done on a device;", handed=("10: 10 done on a device;", "11: 11 done on a device;"),
                      handed_calls=("9: 9 done on a device;", "11: 11 done on a device;"))
# (the review of V8g, F1) the host form runs the loop's own code, which reaches what the routines read through a frame: it takes no such loop.
# With the optimiser some loops have their routines in place, and are bodies like any other
UNTAKEN = dict({"body_handed" + p: "%d: %d no device takes its text;" % (n, n) for p, n in (("_env", 19), ("_tasks", 96), ("_none", 2), ("_ones", 72), ("_twelve", 2), ("_ends", 5))},
               body_handed=("28: 28 no device takes its text;", "28: 9 done on a device; 3 a row no device reaches; 16 no device takes its text;"),
               body_handed_many=("104: 104 no device takes its text;", "104: 27 a row no device reaches; 77 no device takes its text;"),
               body_handed_fail=("3: 3 no device takes its text;", "3: 1 a row no device reaches; 2 no device takes its text;"),
               body_handed_formats=("4: 4 no device takes its text;", "4: 4 done on a device;"), body_handed_wide="4: 1 done on a device; 3 no device takes its text;")
def handed_line(texts, kept): return r"loops with routines: texts put together %d; loops the host kept for what they were handed %d$" % (texts, kept)
def handed_why(line, col, what, times=1): return r"the loop at \S*:%d:%d%s \(%d\)$" % (line, col, what, times)
HANDED_SAID = {   # what the report says besides: without the optimiser, with it (its copies of a routine have the routines in place)
    "body_handed": ([handed_line(23, 0)], [handed_line(11, 0)]), "body_handed_env": ([handed_line(5, 0)], [handed_line(5, 0)]), "body_handed_fail": ([handed_line(3, 0)], [handed_line(2, 0)]),
    "body_handed_many": ([handed_line(104, 80), r"it has been handed more lists of routines than it may have texts for \(80\)$"], [handed_line(77, 80), r"it has been handed more lists of routines than it may have texts for \(80\)$"]),
    "body_handed_tasks": ([handed_line(2, 1)], [handed_line(2, 1)]),
    "body_handed_ones": ([handed_line(72, 0)],) * 2,
    "body_handed_none": ([handed_line(2, 1), r"the loop at \S*:4:66: a routine that has no value yet is called \(1\)$"],) * 2,
    "handed": ([handed_line(7, 5), handed_why(7, 70, r" calls the routine rows at \S*:30:20: a name made in the body that is no variable of a plain value"), handed_why(7, 70, r" calls the routine fact at \S*:31:20: it calls itself"),
                handed_why(7, 70, r" calls the routine wave at \S*:32:20: an operation of the standard environment no device does \(sin\)"), handed_why(7, 70, r" calls the routine at \S*:33:33: a call of C"),
                handed_why(7, 70, r" calls the routine longer at \S*:35:22: a value of a mode no device holds \(real leng\)")], [handed_line(6, 1), handed_why(7, 70, r" calls the routine fact at \S*:31:20: it calls itself")]),
    "handed_calls": ([handed_line(9, 4), handed_why(6, 70, r" calls the routine d1 at \S*:14:18: it is called by routines that call each other, more than 4 deep"),
                      handed_why(6, 70, r": it and the routines it was handed make more than 8 calls"), handed_why(6, 70, r" calls the routine down at \S*:25:20: it calls itself"),
                      handed_why(6, 70, r" calls the routine at \S*:30:16: an operation of the standard environment no device does \(sin\)")],
                     [handed_line(8, 2), handed_why(6, 70, r" calls the routine down at \S*:25:20: it calls itself"),
                      handed_why(6, 70, r" calls the routine at \S*:30:16: an operation of the standard environment no device does \(sin\)")])}
TEXT_BODIES_M0 = TEXT_BODIES
class Some:   # (X273)
    """What a program's line of bodies must say where several tasks are in a launch when their device is lost, fails or is set aside: how many are is chance.
    Of `loops` loops all are counted; all but `most` at the most are done on a device (each task has one launch at a time, and the device is not asked again: one a
    task); at least one is told for `reason`, and none for a reason that is neither this nor one of `others`."""
    def __init__(self, loops, most, reason, *others): self.loops, self.most, self.reason, self.others = loops, most, reason, others
    def __repr__(self): return "%d loops, 1 to %d of them not done on a device, for %r%s" % (self.loops, self.most, self.reason, "".join(" or %r" % o for o in self.others))
    def holds(self, line):
        m = re.fullmatch(r"(\d+):((?: \d+ [^;]+;)+)", line)
        if not m or int(m.group(1)) != self.loops: return False
        by = {}
        for n, why in re.findall(r" (\d+) ([^;]+);", m.group(2)): by[why] = by.get(why, 0) + int(n)
        done = by.pop("done on a device", 0)
        return done + sum(by.values()) == self.loops and 1 <= sum(by.values()) <= self.most and by.get(self.reason, 0) >= 1 and all(w == self.reason or w in self.others for w in by)
_some = Some(96, 8, "a device was lost", "its device was set aside while it waited")
assert all(_some.holds(l) for l in ("96: 95 done on a device; 1 a device was lost;", "96: 88 done on a device; 1 a device was lost; 7 its device was set aside while it waited;"))
assert not any(_some.holds(l) for l in ("96: 96 done on a device;", "96: 87 done on a device; 9 a device was lost;", "96: 94 done on a device; 1 a device was lost;", "95: 94 done on a device; 1 a device was lost;",
                                        "96: 95 done on a device; 1 its device was set aside while it waited;", "96: 94 done on a device; 1 a device was lost; 1 a device failed;", ""))
HANDED_LOST = {"body_handed_tasks": Some(96, 8, "a device was lost", "its device was set aside while it waited"), "body_handed_env": "19: 18 done on a device; 1 a device was lost;"}   # (V9a)
TWO_AND_MORE = r"done on device sim 0: ([2-9]|[1-3]\d)\n"   # (X273) by a device that fails at its third launch: the two before it, and one for each other task that was in a launch then; (V8h) more
                                                                   # where the task whose launch failed loses its processor before it sets the device aside: 14 of 96 at a load of 400
HANDED_LATE = {"body_handed_tasks": Some(96, 8, "a device did not end in time", "its device was set aside while it waited"), "body_handed_env": "19: 18 done on a device; 1 a device did not end in time;"}
def line_of_bodies(entry, opt): return entry[bool(opt)] if isinstance(entry, tuple) else entry   # (a pair: without the optimiser, with it)
FORMS = ["body_forms", "body_forms_checked", "body_forms_wide", "body_forms_wide_checked", "body_wide_mixed", "body_names", "body_blank", "body_afresh", "body_powers", "body_powers_checked"]
def configs():   # ((V7c, the review's F3) the configurations of the text forms count every loop of their programs)
    cs = configs_listed()
    for c in cs:
        if c.name.startswith("bodies by their text") and c.counts is None and "refused" not in c.name and "model gives" not in c.name: c.counts = TEXT_BODIES
        if c.name.startswith("two devices"): c.tune += ",loops=whole"   # (V9a's: which device a loop goes to; V9b's, where it is divided, are "divided: ...")
    return cs
# (V9b) loops divided among devices: as TEXT_BODIES, but that each part has room for a launch's marks of its own (fewer are given back by the flag)
PARTED = [p for p in TEXT_BODIES if p not in ("body_cancel", "body_marks_lost", "body_marks_home", "body_entries")]
PARTED_COUNTS = dict({p: c for p, c in TEXT_BODIES.items() if "flag" not in str(c)}, **{p: None for p, c in TEXT_BODIES.items() if "flag" in str(c)}, body_tiny="16: 16 done on a device;")
BODY_DONE = r"bodies \d+:.* [1-9]\d* done on a device"; BODY_FLAG = r"bodies \d+:.* [1-9]\d* (?:given back by the flag|done but for marked iterations)"; BODIES = r"pa68 vec: bodies \d+:"
LOST = (71, r"error F-resource-exhaustion: the device that held these values was lost")
def configs_listed():
    return [
        # (V7b) the bodies of DPAR FOR loops: run on the device that runs them (its host form) behind the host's measured first
        # chunk, at 1, 4 and 128 workers and under the collector's stress; given back by the flag where an iteration fails (the
        # failure and which one is the host's) or a result is no number; a heap row no device reaches, a device without the
        # formats, one that runs no bodies, offload=never, the model on a slow device: the host; through C never a body (no entry)
        Config("bodies on the device", "body", BODIES_OK, tune="always", want={"native": [BODY_DONE, r"launches' faults 0;"]}, never={"c": [BODIES]},
               log_want={"native": [r"^pa68 sched: body k=[1-9]"]}, self_test="a body's"),
        Config("bodies on the device, one worker", "body", BODIES_OK, tune="always", env={"PA68_WORKERS": "1"}, want={"native": [BODY_DONE]}, never={"c": [BODIES]}),
        # (the review of X226, F1) a body that reads no row, beyond the budget: the host does the work, whose working set has no range
        Config("a body that reads no row, beyond the budget", "body", ["body_none"], tune="always", env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               want={"native": [r"bodies 1: 1 beyond the budget;"]}, log_want={"native": [r"^pa68 sched: host k=\d+ w=$"]}),
        # (V7c) by their OpenCL C text compiled as C (the sim's openclc form): in shared memory, checked (strict: every element
        # access held to the launch's places, a signed overflow trapping), and with memory of its own (the layer packs and copies)
        Config("bodies by their text", "body_oclc", BODIES_OK + ["body_over_min", "body_short_wrap", "body_round32", "body_rows2d", "body_rows3d", "body_rows_empty"], tune="always", want={"native": [BODY_DONE, r"launches' faults 0;"]}, never={"c": [BODIES]},
               log_want={"native": [r"^pa68 sched: body k=[1-9]"]}),
        # (V8g) loops that are handed routines, the text of each put together at the launch: every form, few and many workers, the stress
        *[Config("bodies by their text, handed routines, %s, %s workers%s" % (r, w, ", the collector's stress" if g else ""), r, HANDED[:11] if r == "body" else HANDED, tune="always",
                 counts=UNTAKEN if r == "body" else TEXT_BODIES,
                 env=dict(QUICK, PA68_WORKERS=w, **({"PA68_GC": "stress,poison"} if g else {})), paths=("native",), limit=600)
          for r, w, g in (("body_oclc", "4", 0), ("body_oclc", "128", 0), ("body_oclc", "4", 1), ("body_oclc_copies", "1", 0), ("body_oclc_copies", "4", 0), ("body_oclc_copies", "128", 0), ("body_oclc_copies", "4", 1), ("body_strict", "4", 0), ("body", "4", 0))],
        # (V8g) the work of the routines counts with the loop's own where the model decides
        Config("the model and the work of a routine that is handed to a loop", "body_integers", ["body_handed_model"], tune="model", env=dict(COUNTED), paths=("native",),
               counts={"body_handed_model": "2: 1 done on a device; 1 the model chose the host;"}),
        # (V8g) the formats that the routines need count with the loop's own, whichever of them is handed to it
        Config("bodies: a device without the formats of a routine", "body_oclc_b32", ["body_handed_formats"], tune="always", counts={"body_handed_formats": "4: 2 done on a device; 2 no device does it exactly;"}, env=QUICK, paths=("native",)),
        Config("bodies: a device with shared memory without the formats of a routine", "body_shared_b32", ["body_handed_formats"], tune="always,min_shared=0", counts={"body_handed_formats": "4: 2 done on a device; 2 no device does it exactly;"},
               env=QUICK, paths=("native",), want={"native": [r"results made in shared memory 2,"]}),   # (V9a: asked again for what is put together)
        # (V8g) what a routine reads is kept with a launch that was given up, and nothing of a frame is read behind the launch
        # (the review, F1: on the forms that run a text; body_handed_gone gives the storage of the frames that ended other contents, by four
        # million blocks: too many for a collection at each)
        *[Config("bodies: a launch given up keeps what a routine reads%s%s" % (f, w), r, ["body_handed_late"] + ["body_handed_gone"] * ("stress" not in w), tune="always,min_shared=0,launch_limit=0.05", env=dict(QUICK, PA68_WORKERS="16", **g),
                 want={"native": [r"bodies 1: 1 a device did not end in time;", r"launches kept with their storage after the offer stopped waiting: 1, given back: 1"]}, never={"native": [r"FREED BEFORE"]}, paths=("native",), limit=600)
          for f, r in (("", "body_lag_text"), (", copies", "body_lag_copies")) for w, g in (("", {}), (", poison", {"PA68_GC": "poison"}), (", the collector's stress", {"PA68_GC": "stress,poison"}))],
        Config("bodies: a loop with routines is not run by the program's code", "body_lag", ["body_handed_late", "body_handed_gone"], tune="always,min_shared=0,launch_limit=0.05", env=dict(QUICK, PA68_WORKERS="16"),
               want={"native": [r"bodies 1: 1 no device takes its text;"]}, never={"native": [r"launches kept with their storage"]}, paths=("native",)),
        # (the review, F2) ten long pieces of a kernel of the library are the host's at eight workers, a thousand short ones are not: an iteration
        # takes no device less than it takes a processor
        Config("the model and a loop of few and long iterations", "body_cores", ["body_kernels"], tune="model", env={"PA68_WORKERS": "8"}, paths=("native",),
               want={"native": [r"bodies 2: 1 done on a device; 1 the model chose the host;"]}),
        Config("bodies by their text, given back by the flag", "body_oclc", BODIES_FLAG + ["body_bounds", "body_short_overflow", "body_short_product", "body_leng_inf", "body_leng_bits"], tune="always",
               want={"native": [BODY_FLAG]}, never={"native": [BODY_DONE]}),
        # (V8h) a device that is slower than its rates say: a thousand iterations of a microsecond, a hundred of them marked at ten more, and the launch
        # (the host form gives an integer beyond its range the host's bits, and marks none)
        *[Config("bodies: the time an iteration takes in truth, %s" % r, r, ["body_true_time"], tune="always,min_shared=0", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), want={"native": w}) for r, w in (
            ("body_true_time", [r"bodies 1: 1 done but for marked iterations;", r"iterations of bodies on a device 900, given back by it to the host 100;", r"modelled time 0\.00201 s"]),
            ("body_true_time_host", [r"bodies 1: 1 done on a device;", r"modelled time 0\.00101 s"]))],
        # (V8h) the choice from what the turns took, by a modelled clock (above): dear marks two turns, and one in a hundred of the host's (the 105th and the 208th:
        # 32 losses of 0.795 ms are 102 turns); the good device has the loop, and the host two turns (the 147th and the 294th: 32 times 205 microseconds in turns of 45); a host
        # 5000 times slower none; of two devices the good one is found though it stands second (the 97th turn: it begins with the first one's factor), and the first and
        # the host are asked once more; what the device takes in place has its result there when it is its turn, and else on the heap
        *[Config("bodies: turns by a modelled clock, %s" % name, "body_true_time" if says != "in place" else "body_true_time_host", ["body_turns"], tune="model," + more, says=says if says != "in place" else [dict(SURE, **{"sim.body_each": "1e-6", "sim.host_mark": "0"})], env=dict(QUICK, PA68_WORKERS="4", **({"PA68_VEC_SITES": "off"} if says == "in place" else {})), paths=("native",), want={"native": w}) for name, more, says, w in (
            ("dear marks", "clock=sim", [DEAR], [r"bodies 300: 4 done but for marked iterations; 296 the model chose the host;", r"sides tried again 2[,;]"]),
            ("dear marks, and a try that is refused its memory", "clock=sim", [dict(DEAR, **{"sim.alloc_fail": "7"})], [r"bodies 300: 3 done but for marked iterations; 296 the model chose the host; 1 memory refused;", r"sides tried again 2[,;]"]),
            ("a device that is worth it", "clock=sim", [SURE], [r"bodies 300: 298 done but for marked iterations; 2 the model chose the host;", r"sides tried again 2[,;]"]),
            ("a host 5000 times slower", "clock=sim", [dict(SURE, **{"sim.host_each": "5e-3", "sim.first_each": "5e-3", "sim.host_mark": "0"})], [r"bodies 300: 300 done but for marked iterations;", r"sides tried again 0[,;]"]),
            ("the second of two devices", "clock=sim", [DEAR, SURE], [r"bodies 300: 206 done but for marked iterations; 94 the model chose the host;", r"sides tried again 3[,;]", r"done on device sim 0: 3\n", r"done on device sim 0: 203\n"]),
            ("two devices with dear marks", "clock=sim", [DEAR, dict(DEAR, **{"sim.mark_each": "2e-5"})], [r"bodies 300: 7 done but for marked iterations; 293 the model chose the host;", r"sides tried again 5[,;]"]),
            ("a slow device in place", "clock=sim,min_shared=0", "in place", [r"bodies 300: 4 done on a device; 295 a row no device reaches; 1 the model chose the host;", r"results made in shared memory 5,", r"sides tried again 2[,;]"]),
            ("a margin that keeps every loop", "clock=sim,margin=1e9", [SURE], [r"bodies 300: 300 the model chose the host;", r"sides tried again 0[,;]"]),
            ("a margin that sends every loop", "clock=sim,margin=1e-9", [DEAR], [r"bodies 300: 300 done but for marked iterations;", r"sides tried again 0[,;]"]))],
        # and by the clock, where the counts are nobody's to say and the judge makes every choice again: tasks beside each other in one loop, on the host, on the device and
        # where the turns take them; loops that fail on either side, whose turns teach nothing
        *[Config("bodies: turns by the clock, %s, %s" % (what, more or "the margin as it is"), "body_oclc_copies", programs, tune="model" + more, env=dict(QUICK, PA68_WORKERS="8"), paths=("native",), counts={p: None for p in programs}, log_want={"native": [w]})
          for what, programs, w in (("tasks", ["body_two_tasks", "body_copies_beside"], r"^pa68 sched: turn .* ok=1 told=1 "), ("failures", ["body_fail_mid", "body_fail_last", "body_fail_on"], r"^pa68 sched: turn .* ok=0 told=0 ")) for more in ("", ",margin=1e9", ",margin=1e-9")],
        # (V8h2b) two loops that differ in one thing alone: the row of the second is read by the program too, so it would come home behind every turn of the device's.  A move takes
        # 70 microseconds whatever its size, the device two, the host 250: the first loop is at the device every time, the second never; a third, short one, over the first row has the device where that lies there: the host would bring it home first
        Config("bodies: turns by a modelled clock, a row that the program reads", "body_true_time_host", ["body_way"], tune="model,clock=sim,min_shared=0", says=[WAY], env=dict(QUICK, PA68_WORKERS="4"), paths=("native",),
               want={"native": [r"bodies 150: 98 done on a device; 50 a row no device reaches; 2 the model chose the host;"]}),
        # (V8h3) a build of ten milliseconds a kilobyte is thought, one is had: the first text is built behind some thirty turns that lose a millisecond and a half each, the
        # second, of another loop, behind three
        Config("bodies: turns by a modelled clock, a build ten times as fast as was thought", "body_true_time", ["body_two_texts"], tune="model,clock=sim", says=[dict(SHARED_OUT, **{"rate.build": "1e-2", "sim.build": "1e-3"})], env=dict(QUICK, PA68_WORKERS="4"),
               paths=("native",), want={"native": [r"bodies 200: 1[67]\d done on a device; 3\d the model chose the host;"]}, log_count={"native": [(r"^pa68 sched: built ", 2)]}),
        # (X298) every loop divided, whatever the model says, and nothing left of the division where fewer than two devices take the text: the texts were made ready, or refused, before the model
        # chooses, and the judge knows it from their lines
        *[Config("bodies: every loop divided, and the model chooses behind it, %s" % w, "body_true_time", ["body_two_texts", "body_copies"], tune="model,clock=sim,loops=divided", says=[dict(SHARED_OUT, **{"rate.build": "1e-3", "sim.build": "1e-3"})] * 2,
                 env=dict(QUICK, PA68_WORKERS="4", **e), paths=("native",), counts={"body_two_texts": None, "body_copies": None}, log_want={"native": [r"^pa68 sched: ready tag=\d+ dev=1$", r"^pa68 sched: %s tag=" % l]}, self_test="a text made ready" if e else None)
          for w, e, l in (("texts that are taken", {}, "divide"), ("texts that are refused", {"PA68_SIM_CC": "false"}, "undivided"))],
        # (V8h's review) What the first iterations say behind a device's turn is nearly twice what they take, and the device is slower by a third in truth: it has its tries and no more, as
        # where they say the truth.  A list of routines behind one that lost begins with the factor of that, and is tried when 32 times the loss and the build have been spent.  Of two devices the first
        # is ten times slower than it says, so the second is thought so too: it has the loop from its first try on, whose loss has the build in it.  A turn that is dear every third time has the average:
        # above the host's the device has a few turns of every try, below it the loop.  Where a device gives every iteration back, the whole of its time counts: two turns.  A text that the
        # driver refuses says nothing of what one costs
        *[Config("bodies: turns by a modelled clock, %s" % name, "body_true_time", [prog], tune="model,clock=sim" + more, says=says, env=dict(QUICK, PA68_WORKERS="4", **e), paths=("native",), counts={prog: None}, want={"native": w}, log_count={"native": c})
          for name, prog, more, says, e, w, c in (
            ("a device slower by a third", "body_turns_even", "", [dict(SHARED_OUT, **{"sim.body_each": "3.24e-6"})], {}, [r"bodies 300: 29 done on a device; 271 the model chose the host;", r"sides tried again 27[,;]"], []),
            ("the same, and a host that looks dear behind it", "body_turns_even", "", [dict(SHARED_OUT, **{"sim.body_each": "3.24e-6", "sim.first_behind": "1.9e-5"})], {}, [r"bodies 300: 29 done on a device; 271 the model chose the host;", r"sides tried again 27[,;]"], []),
            ("a list behind one that lost", "body_turns_lists", "", [dict(SURE, **{"rate.build": "1e-4", "sim.mark_each": "1e-5"})], {}, [r"bodies 520: 27\d done on a device; 2 done but for marked iterations; 24\d the model chose the host;", r"sides tried again 1[,;]", r"for want of a text 3;"], [(r"^pa68 sched: build .* -> tried$", 1), (r"^pa68 sched: built ", 2)]),
            ("two devices, the first slower than it says", "body_turns_even", ",loops=whole", [dict(SHARED_OUT, **{"sim.body_each": "1e-5", "rate.build": "1e-4"}), dict(SHARED_OUT, **{"rate.build": "1e-4"})], {}, [r"bodies 300: 20\d done on a device; 9\d the model chose the host;", r"done on device sim 0: 2\n", r"done on device sim 0: (199|20\d)\n"], [(r"^pa68 sched: build .* dev=1 .* -> tried$", 1), (r"^pa68 sched: built ", 2)]),
            ("every third turn dear, the host better", "body_turns_third", "", [dict(SURE, **{"sim.mark_each": "1.2e-5"})], {}, [r"bodies 600: 32 done on a device; 24 done but for marked iterations; 544 the model chose the host;", r"sides tried again 15[,;]"], []),
            ("every third turn dear, the device better", "body_turns_third", "", [dict(SURE, **{"sim.mark_each": "5e-6"})], {}, [r"bodies 600: 350 done on a device; 200 done but for marked iterations; 50 the model chose the host;", r"sides tried again 49[,;]"], []),
            ("everything comes back", "body_turns_back", "", [dict(SURE, **{"sim.host_each": "1e-7", "sim.body_each": "2e-7", "sim.first_each": "1e-7", "sim.host_mark": "1e-7"})], {}, [r"bodies 100: 2 given back by the flag; 98 the model chose the host;"], []),
            ("texts that are refused", "body_two_texts", "", [dict(SHARED_OUT, **{"rate.build": "1e-3", "sim.build": "1e-5"})], {"PA68_SIM_CC": "false"}, [r"bodies 200: 4 the model chose the host; 196 a text the driver did not take;"], [(r"^pa68 sched: built .* taken=0 ", 2)]))],
        # by the clock: everything comes back, at each of a hundred turns, by a margin that leaves the device every one (who has the loop hangs on the load otherwise; above it is the modelled clock's), and
        # the judge has where each begins and ends; tasks that wait for one build, which is noted once; and a program that ends while a future
        # that nobody awaits has a loop on the pool: the log's end says how many tasks run, and the judge holds the loops to it (a worker that came to the future too late leaves nothing to hold)
        Config("bodies: turns by the clock, everything comes back", "body_fast", ["body_turns_back"], tune="model,margin=1e-9", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), counts={"body_turns_back": "100: 100 given back by the flag;"}, self_test="a turn's"),
        Config("bodies: turns by the clock, tasks that wait for one build", "body_true_time", ["body_two_tasks"], tune="model,margin=1e-9", says=[dict(SHARED_OUT, **{"rate.build": "1e-9"})], env=dict(QUICK, PA68_WORKERS="8"), paths=("native",), counts={"body_two_tasks": None}, log_count={"native": [(r"^pa68 sched: built ", 1)]}),
        Config("bodies: turns by the clock, a program that ends beside its loop", "body_true_time", ["body_left"], tune="model,margin=1e9", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), counts={"body_left": None}),
        # (V8h3) a build of a millisecond a kilobyte: six and more in all, against a gain of 0.239 ms a turn, so it is made behind some twenty-six turns of the host's (the judge has
        # the exact one), once, and for one device of two; a build of a second a kilobyte never; and the result of a loop that waits for its text lies where the device would have it
        *[Config("bodies: turns by a modelled clock, %s" % name, r, ["body_turns"], tune="model,clock=sim" + more, says=says, env=dict(QUICK, PA68_WORKERS="4", **e), paths=("native",), want={"native": w}, log_count={"native": [(r"^pa68 sched: built ", many)]})
          for name, r, more, says, e, w, many in (
            ("a text that is built when it pays", "body_true_time", "", [dict(SURE, **{"rate.build": "1e-3"})], {}, [r"bodies 300: 27\d done but for marked iterations; 2\d the model chose the host;", r"for want of a text 2\d;"], 1),
            ("two devices, and one text", "body_true_time", "", [dict(SURE, **{"rate.build": "1e-3"})] * 2, {}, [r"bodies 300: 27\d done but for marked iterations; 2\d the model chose the host;", r"done on device sim 0: 27\d\n"], 1),
            ("a text that is too dear", "body_true_time", "", [dict(SURE, **{"rate.build": "1"})], {}, [r"bodies 300: 300 the model chose the host;", r"for want of a text 29\d;"], 0),
            ("a text that is too dear, in place", "body_oclc", ",min_shared=0", [dict(SURE, **{"rate.build": "1"})], {"PA68_VEC_SITES": "off"}, [r"bodies 300: 300 the model chose the host;", r"results made in shared memory 300,"], 0))],
        # (V8h4) two devices by the modelled clock.  An iteration is foreseen at a microsecond, the host at ten and four workers, the launch at ten: 2.5 ms on the host, 1.01 on one
        # device, 0.51 on two.  Where that is so in truth the loop is divided every time but two, the host's (the 126th turn and the 251st: 32 times two milliseconds in turns of half a one);
        # where the second device takes twenty times as long, two divisions teach that, and the first has the loop alone, but for six turns of the host's; marked iterations are the host's in either; dear ones have two divisions lose, then
        # two turns of the first device, and after two hundred turns each device is asked again.  Where the host is
        # faster than one device and slower than two, marks make the division lose by its own factor alone: it is tried every fiftieth turn (32 times the 1.8 ms it loses, in turns of 1.2);
        # a text is
        # built for one device first, weighed against the host, and for the second when what a division gains over the first has paid for that
        *[Config("divided: turns by a modelled clock, %s" % name, "body_true_time", [prog], tune="model,clock=sim", says=[dict(SHARED_OUT, **a), dict(SHARED_OUT, **b)], env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), counts={prog: None}, want={"native": w}, log_count={"native": c})
          for name, prog, a, b, w, c in (
            ("shared", "body_turns_even", {}, {}, [r"bodies 300: 298 done on a device; 2 the model chose the host;", r"loops divided among devices 298, into 596 parts"], []),
            ("the second slower than foreseen", "body_turns_even", {}, {"sim.body_each": "2e-5"}, [r"bodies 300: 294 done on a device; 6 the model chose the host;", r"loops divided among devices 2, into 4 parts", r"done on device sim 0: 294\n", r"done on device sim 0: 2\n"], []),
            ("marked iterations", "body_turns", COUNTED_OPS, COUNTED_OPS, [r"bodies 300: 298 done but for marked iterations; 2 the model chose the host;", r"loops divided among devices 298, into 596 parts"], []),
            ("dear marks", "body_turns", dict(COUNTED_OPS, **{"sim.mark_each": "1e-4", "sim.host_mark": "1e-5"}), dict(COUNTED_OPS, **{"sim.mark_each": "1e-4", "sim.host_mark": "1e-5"}), [r"bodies 300: 8 done but for marked iterations; 292 the model chose the host;", r"loops divided among devices 2, into 4 parts", r"sides tried again 4[,;]"], []),
            ("tried again", "body_turns", dict(COUNTED_OPS, **HOST_BETWEEN), dict(COUNTED_OPS, **HOST_BETWEEN), [r"bodies 300: 7 done but for marked iterations; 293 the model chose the host;", r"loops divided among devices 7, into 14 parts", r"sides tried again 5[,;]"], []),
            ("the second text later", "body_turns_even", {"rate.build": "1e-2"}, {"rate.build": "1e-2"}, [r"bodies 300: 26\d done on a device; 3\d the model chose the host;", r"loops divided among devices 1[78]\d,"], [(r"^pa68 sched: built ", 2), (r"^pa68 sched: build .* -> now$", 2)]),
            ("a part without memory", "body_turns_even", {}, {"sim.alloc_fail": "1"}, [r"bodies 300: 298 done on a device; 2 the model chose the host;", r"loops divided among devices 297, into 594 parts", r"done on device sim 0: 298\n", r"done on device sim 0: 297\n"], []))],
        # a budget that the result's bytes would leave room in and its granule does not.  The first device is fifty times as fast as the others, so it is asked alone; behind it the two others would divide the
        # loop, from the second turn on, when both have its text, and the plan refuses the first part: a division may follow a device that was asked in the same turn
        Config("divided: turns by a modelled clock, behind a device that was asked", "body_true_time", ["body_turns_even"], tune="model,clock=sim", says=[dict(SHARED_OUT, **dict({"memory.kinds": "M0,M2", "sim.host_each": "1e-3", "sim.first_each": "1e-3", "rate.build": "1e-9"}, **q))
               for q in ({}, {"rate.device_bw": "3.2e5", "sim.body_each": "5e-5"}, {"rate.device_bw": "3.2e5", "sim.body_each": "5e-5"})], env=dict(QUICK, PA68_WORKERS="4", PA68_VEC_MEMORY="60K"), paths=("native",), counts={"body_turns_even": None},
               want={"native": [r"bodies 300: 300 beyond the budget;"]}, log_count={"native": [(r"^pa68 sched: refuse tag=\d+ dev=1 why=budget by=plan ", 299)]}),
        # rows that the first device reads in place, a millisecond away; by copies they take 0.3.  Divided, the loop would take 1.1 ms with copies at every turn, in place 1.0 and once the way in:
        # counted with the way, the division would have it at every turn
        Config("divided: turns by a modelled clock, rows in place", "body_oclc", ["body_turns_even"], tune="model,clock=sim,min_shared=0", says=[dict(IN_PLACE), dict(IN_PLACE, **{"rate.device_bw": "5.3e6", "sim.body_each": "3e-6"})], env=dict(QUICK, PA68_WORKERS="4", PA68_VEC_SITES="off"),
               paths=("native",), counts={"body_turns_even": None}, want={"native": [r"bodies 300: 298 done on a device; 2 the model chose the host;", r"done on device sim 0: 298\n"]}, never={"native": [r"loops divided among devices"]}),
        # rows that the first device could read in place, but the first two turns were the host's (its first iterations flatter it by a half: one turn is not believed) and left the result on the heap.  A
        # division has the third; that the first device alone, in place, is as short once the rows are there says where the next result is made, and the loop stays with it, but for five more turns of the
        # host's: 32 times a millisecond and a half in turns of one
        Config("divided: turns by a modelled clock, rows in place from the fourth turn", "body_oclc", ["body_turns_even"], tune="model,clock=sim,min_shared=0", says=[dict(IN_PLACE, **{"shared.move_lat": "1e-4", "sim.first_each": "5e-6", "sim.host_each": "1e-5", "rate.copy_in_bw": "1.6e7"}),
               dict(IN_PLACE, **{"rate.device_bw": "1.07e7", "sim.body_each": "1.5e-6", "sim.first_each": "5e-6", "sim.host_each": "1e-5", "rate.copy_in_bw": "8e7"})], env=dict(QUICK, PA68_WORKERS="4", PA68_VEC_SITES="off"),
               paths=("native",), counts={"body_turns_even": None}, want={"native": [r"bodies 300: 293 done on a device; 7 the model chose the host;", r"loops divided among devices 1, into 2 parts", r"done on device sim 0: 293\n"]}),
        # by the clock a margin of nothing has every loop divided: what its parts waited is taken off as it was
        Config("divided: turns by the clock, every loop", "body_true_time", ["body_turns_even", "body_two_tasks", "body_copies_beside", "body_fail_last"], tune="model,margin=1e-9", says=[dict(SHARED_OUT), dict(SHARED_OUT)], env=dict(QUICK, PA68_WORKERS="8"), paths=("native",),
               counts={p: None for p in ("body_turns_even", "body_two_tasks", "body_copies_beside", "body_fail_last")}, want={"native": [r"loops divided among devices [1-9]"]}, log_want={"native": [r"^pa68 sched: stood "]}),
        *[Config("divided: turns by the clock, tasks, %s" % (more or "the margin as it is"), "body_two_copies", ["body_two_tasks", "body_copies_beside"], tune="model" + more, env=dict(QUICK, PA68_WORKERS="8"), paths=("native",), counts={"body_two_tasks": None, "body_copies_beside": None},
                 log_want={"native": [r"^pa68 sched: shares "]}) for more in ("", ",margin=1e-9")],
        # (V8a) the marks: one, none, the last, as many as there is room for and one more, near each other and scattered over the
        # result's granules, the counts of what the device did and the host whatever the grid, the workers and the chunks (QUICK: a
        # first chunk of one iteration, the marked ones in as many chunks as there may be); the host finds what it writes at home
        *[Config("bodies by their text%s, marked iterations%s" % (", copies" if r != "body_oclc" else "", ", %s workers" % w if w else ""), r, MARKS, tune="always",
                 env=dict(QUICK, PA68_WORKERS=w) if w else None, want={"native": [BODY_FLAG]}, paths=("native",), limit=600,
                 log_want={"native": [r"^pa68 sched: redo k=[1-9]"]} if r == "body_oclc" else None)
          for r in ("body_oclc", "body_oclc_copies") for w in (None, "1", "4", "128")],
        Config("bodies by their text, marked iterations counted", "body_oclc", ["body_marks"], tune="always", env=QUICK, paths=("native",),
               want={"native": [r"iterations of bodies on a device 2083726, given back by it to the host 316262;"]}, self_test="marks: "),
        # (what the host writes of a result comes home by prefetches: none of its writes meets a page on the device)
        Config("bodies by their text, the marked parts of a result come home", "body_oclc", ["body_marks_home"], tune="always", paths=("native",),
               want={"native": [r"offers 1: 1 done on a device;", r"host faults 0 ", r"prefetches [1-9]\d* in, [1-9]\d* home", r"given back by it to the host 25;"]}),
        Config("bodies by their text, the marked parts of a result come home, slow moves", "body_slowmove", ["body_marks_home"], tune="always", paths=("native",),
               want={"native": [r"offers 1: 1 done on a device;", r"host faults 0 ", r"given back by it to the host 25;"]}, counts=TEXT_BODIES),
        Config("bodies by their text, strict, marked iterations", "body_strict", MARKS, tune="always", env={"PA68_WORKERS": "4"}, paths=("native",), limit=600),
        Config("marked iterations in the host's code", "body", ["body_marks", "body_marks_fail", "body_marks_beside"], tune="always", want={"native": [BODY_FLAG]},
               counts=dict(TEXT_BODIES, body_marks="12: 3 done on a device; 6 done but for marked iterations; 3 given back by the flag;"), paths=("native",), limit=600),
        Config("bodies by their text, marked iterations, the collector's stress", "body_oclc", ["body_marks_beside", "body_marks_fail"], tune="always",
               env=dict(QUICK, PA68_WORKERS="4", PA68_GC="stress,poison"), paths=("native",), limit=600),   # (V8b: QUICK, for a collection makes no loop look dear)
        # (a unit's loop cancelled in the middle of its marked chunks, by another unit's failure)
        *[Config("a loop cancelled in its marked iterations, %s workers%s" % (w, ", the collector's stress" if g else ""), "body_oclc", ["body_marks_stop"], tune="always",
                 env=dict(QUICK, PA68_WORKERS=w, **({"PA68_GC": "stress,poison"} if g else {})), paths=("native",), limit=600) for w, g in (("4", 0), ("128", 0), ("4", 1))],
        # (V8h) sixteen turns of a loop come back from the least mark on, sixteen do not (what comes back takes the host twice the time): the device has two, loses the loop, is tried at the
        # 22nd turn or the 23rd, when nothing comes back any more, and has it from there on.  In shared memory a turn sooner: the device loses the loop in place, with that factor by copies too, and the copies, which nobody has asked, are due first
        Config("the model and a loop that comes back", "body_fast", ["body_marks_model"], tune="model,clock=sim", env=dict(QUICK, PA68_WORKERS="1"), says=[COMES_BACK], paths=("native",),
               want={"native": [r"bodies 32: 1[01] done on a device; 2 given back by the flag; (19|20) the model chose the host;", r"sides tried again 1[,;]"]}),
        # (in shared memory too: a loop kept for that reason alone still has its result made where the device reaches it)
        Config("the model and a loop that comes back, shared memory", "body_oclc", ["body_marks_model"], tune="model,clock=sim", env=dict(QUICK, PA68_WORKERS="1"), says=[COMES_BACK], paths=("native",),
               want={"native": [r"bodies 32: 12 done on a device; 2 given back by the flag; 18 the model chose the host;", r"sides tried again 1[,;]"]}),
        # (V8b) what a device has to do more of than the host for a value of 128 bits, and (V8g0) for a quotient of any size, counts at the device's rates: the quotients stay
        Config("the model and integers of 128 bits", "body_integers", ["body_wide_model"], tune="model", env=dict(COUNTED), paths=("native",),
               want={"native": [r"bodies 4: 2 done on a device; 2 the model chose the host;"]}),
        # (lost while the first of the three moves is under way, the next refused; and while the last is, which its wait alone tells)
        *[Config("a device lost when the marked parts of a result come home%s" % w, r, ["body_marks_lost"], tune="always", paths=("native",),
               want={"native": [r"bodies 1: 1 a device was lost;", r"iterations of bodies on a device 0, given back by it to the host 0;", r"rows of the host's given for a launch given up or lost 1\b"]}) for r, w in (("body_lost_home", ""), ("body_lost_home3", ", the last"))],
        # (V7c) OVER and MOD at the ends under the overflow check: the two loops of MOD done on the device, the loop of OVER
        # given back by its flag late in the loop (the host fails at the same iteration as every engine)
        Config("bodies by their text, the overflow late", "body_oclc", ["body_over_checked"], tune="always", want={"native": [BODY_DONE, BODY_FLAG]}, paths=("native",)),
        Config("bodies by their text, copies, the overflow late", "body_oclc_copies", ["body_over_checked"], tune="always", want={"native": [BODY_DONE, BODY_FLAG]},
               paths=("native",)),
        # (V7d) every operation in every size (its loops are short: QUICK, so that each offers its rest)
        Config("bodies by their text, every operation", "body_oclc", FORMS, tune="always", env=QUICK, want={"native": [BODY_DONE]}, paths=("native",)),
        Config("bodies by their text, copies, every operation", "body_oclc_copies", FORMS, tune="always", env=QUICK, want={"native": [BODY_DONE]}, paths=("native",)),
        Config("bodies by their text, strict", "body_strict", BODIES_OK + BODIES_FLAG + ["body_cancel", "body_bounds", "body_over_min", "body_over_checked", "body_short_wrap", "body_short_overflow",
                                                         "body_short_product", "body_round32", "body_rows2d", "body_rows3d", "body_rows_empty",
                                                         "body_leng_inf", "body_leng_bits"], tune="always", env={"PA68_WORKERS": "4"}, paths=("native",)),
        Config("bodies by their text, copies", "body_oclc_copies", BODIES_OK + ["body_over_min", "body_short_wrap", "body_round32", "body_rows2d", "body_rows3d", "body_rows_empty"], tune="always", want={"native": [BODY_DONE]},
               paths=("native",)),
        Config("bodies by their text, copies, given back by the flag", "body_oclc_copies", BODIES_FLAG + ["body_bounds", "body_short_overflow", "body_short_product", "body_leng_inf", "body_leng_bits"],
               tune="always", want={"native": [BODY_FLAG]},
               never={"native": [BODY_DONE]}, paths=("native",)),
        Config("bodies by their text, one worker", "body_oclc", BODIES_OK + BODIES_FLAG, tune="always", env={"PA68_WORKERS": "1"}, paths=("native",)),
        # (V7c) texts the C compiler refuses (PA68_SIM_CC=false): the host computes them, the report counts and names the refusal,
        # and without the report nothing of it reaches the program's error stream
        # (V7c, the review's F4) the model gives the host every loop: no text is compiled (with memory of its own: in shared memory
        # the model places the VEC rows with the host, and the loop is "a row no device reaches" before the model is asked of the
        # body); (F5) seventy entries: the sim's table of texts grows by doubling, every text compiled once, every loop on a device
        Config("bodies by their text, copies, the model gives the host every loop", "body_oclc_copies", ["body_map"], tune="model,margin=1e9",
               want={"native": [r"\d+ the model chose the host", r"sim: bodies' texts compiled 0, refused 0,"]}, never={"native": [BODY_DONE]}, paths=("native",)),
        Config("bodies by their text, seventy entries", "body_oclc", ["body_entries"], tune="always", env={"PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "1"},
               want={"native": [r"bodies 70: 70 done on a device;", r"sim: bodies' texts compiled 70, refused 0,"]}, paths=("native",)),
        Config("bodies by their text, refused", "body_oclc", ["body_map", "body_over_min"], tune="always", env={"PA68_SIM_CC": "false"},
               want={"native": [r"sim: bodies' texts compiled 0, refused [1-9]\d*: node \d+: "]}, never={"native": [BODY_DONE]}, paths=("native",)),
        Config("bodies by their text, refused, without the report", "body_oclc", ["body_map", "body_over_min"], tune="always", env={"PA68_SIM_CC": "false"},
               paths=("native",), quiet=True),
        Config("bodies by their text, copies, 128 workers", "body_oclc_copies", BODIES_OK + BODIES_FLAG, tune="always", env={"PA68_WORKERS": "128"}, paths=("native",)),
        Config("bodies by their text, the collector's stress", "body_oclc", ["body_map", "body_rows", "body_fail_mid"], tune="always",
               env={"PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, paths=("native",), limit=600),
        Config("bodies by their text, copies, the collector's stress", "body_oclc_copies", ["body_map", "body_rows", "body_fail_mid"], tune="always",
               env={"PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, paths=("native",), limit=600),
        # (V9a) a device with shared memory by copies: rows of the heap, rows too short for it, rows that lie on the device and come
        # home first, by moves (the host's own first iterations meet two granules there, the copies none); a device with memory of
        # its own; other tasks that allocate while the rows are read; more than one worker, and one
        *[Config("bodies by their text, by copies%s" % w, r, COPIES, tune="always", env=dict(e, **QUICK), paths=("native",), limit=600, want={"native": [BODY_DONE] + h},
                 log_want={"native": [r"^pa68 sched: on tag=\d+ dev=0 copies=1 "]}, self_test="a loop's" if r == "body_oclc" and not e else None)
          for r, w, e, h in (("body_oclc", "", {}, []), ("body_strict", ", strict", {}, []), ("body_oclc_copies", ", memory of its own", {}, []),
                             ("body_oclc", ", 1 worker", {"PA68_WORKERS": "1"}, []), ("body_oclc", ", 128 workers", {"PA68_WORKERS": "128"}, []),
                             ("body_oclc", ", the collector's stress", {"PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, []),
                             ("body_oclc_copies", ", memory of its own, the collector's stress", {"PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, []))],
        Config("bodies by their text, by copies, what lies on the device comes home first", "body_oclc", ["body_copies"], tune="always", env=QUICK, paths=("native",),
               want={"native": [r"host faults 2 ", r"results made in shared memory 1,"]}, log_want={"native": [r"^pa68 sched: rows-home tag=\d+ dev=0 k=[1-9]", r"^pa68 sched: home-part ", r"^pa68 sched: prefetch .* why=host_part"]}),
        # (the buffers of a launch count: granules go home for them; and a row that lies on a device whose moves take longer than launch_limit:
        # the host does the loop)
        Config("bodies by their text, by copies, granules make room for buffers", "body_oclc", ["body_copies"], tune="always", env=dict(QUICK, PA68_VEC_MEMORY="1M"), paths=("native",),
               log_want={"native": [r"^pa68 sched: plan k=\d+ dev=0 w= .* own=\d+$", r"^pa68 sched: case k=\d+ evict "]}),
        Config("bodies by their text, by copies, marked iterations", "body_oclc", ["body_marks", "body_marks_fail", "body_marks_beside"], tune="always,min_shared=100000000", env=QUICK, paths=("native",), limit=600,
               want={"native": [BODY_FLAG, r"results made in shared memory 0,"]}),
        Config("bodies by their text, by copies, buffers beyond the budget", "body_oclc", ["body_copies"], tune="always", env=dict(QUICK, PA68_VEC_MEMORY="400K"), paths=("native",),
               want={"native": [r"bodies 5: 1 done on a device; 4 beyond the budget;"]}, counts={"body_copies": "5: 1 done on a device; 4 beyond the budget;"}),
        # (a move home of a second: longer than the limit and the two looks that a device may stand still.  The fourth loop's row is the first that has to come home; the device is set
        # aside then, and the fifth loop is not offered)
        Config("bodies by their text, by copies, rows that come home too late", "body_slowmove", ["body_copies"], tune="always,launch_limit=0.1", says=[{"shared.move_lat": "1e-6", "shared.move_out_bw": "3.2e5"}], env=QUICK, paths=("native",),
               want={"native": [r"set aside: moves home did not end within 0.1 s, and nothing else went on there"]}, counts={"body_copies": "4: 3 done on a device; 1 a device did not end in time;"}),
        # (a row on a data stack is not copied: nothing would keep it for a launch that is given up)
        *[Config("bodies by their text, by copies, a local row%s" % w, r, ["body_local"], tune="always,min_shared=0", env=QUICK, paths=("native",),
                 want={"native": [r"bodies \d+:.* [1-9]\d* a row no device reaches"]}, never={"native": [BODY_DONE]}, counts={"body_local": "8: 8 a row no device reaches;"}) for w, r in (("", "body_oclc"), (", memory of its own", "body_oclc_copies"), (", two devices", "body_two"))],
        # (a device without memory of its own has no copies; a loop that the model keeps from a device by copies says nothing of the same loop
        # over rows that lie there, whose next result is then made in shared memory: none is noted)
        Config("bodies by their text, by copies, no memory of its own", "body_noown", ["body_copies"], tune="always", env=QUICK, paths=("native",),
               want={"native": [r"bodies 5: 1 done on a device; 4 a row no device reaches;"]}, counts={"body_copies": "5: 1 done on a device; 4 a row no device reaches;"}),
        Config("bodies by their text, by copies, the model gives the host every loop", "body_oclc", ["body_copies"], tune="model,margin=1e9", env=QUICK, paths=("native",),
               want={"native": [r"bodies 5: 5 the model chose the host;", r"loops noted 5 \(one a size\), their next results on the heap 5, sides tried again 0[,;]"]}),
        # (V9a) a system that ends long launches (here, by the record, those beyond 0.03 ms): the loops that the model puts beyond it are not
        # launched there, whatever offload says; another device without such a bound takes them
        *[Config("bodies by their text, a bound on a launch's time%s" % w, "body_watch", ["body_copies"], tune=t, env=QUICK, paths=("native",),
                 want={"native": [r"bodies 5: 1 done on a device; 4 longer than a launch may take there;"]}, counts={"body_copies": "5: 1 done on a device; 4 longer than a launch may take there;"})
          for w, t in (("", "always"), (", by the model", "model,margin=1e-9"))],
        Config("two devices: the first with a bound on a launch's time", "body_two_watch", ["body_copies"], tune="always", env=QUICK, paths=("native",),
               want={"native": [r"bodies 5: 5 done on a device;", r"done on device sim 0: 1\n", r"done on device sim 1: 4\n"]}, counts={"body_copies": "5: 5 done on a device;"}),
        # (the runs on two cards) a body with a loop of its own: the profile counts that once, so the host's measured time and its rates say how long it takes
        *[Config("bodies by their text, a loop of its own, %s" % w, r, ["body_steps"], tune=t, env=QUICK, paths=("native",), want={"native": [c]}, counts={"body_steps": None})
          for w, r, t, c in (("longer than a launch may take", "body_watch_steps", "always", r"bodies 1: 1 longer than a launch may take there;"),
                             ("short enough", "body_watch_long", "always", r"bodies 1: 1 done on a device;"), ("short enough, by the model", "body_watch_long", "model", r"bodies 1: 1 done on a device;"),
                             ("the host's rates not known", "body_watch_unknown", "always", r"bodies 1: 1 longer than a launch may take there;"),
                             ("the host slower than its rates", "body_watch_plain", "always", r"bodies 1: 1 longer than a launch may take there;"))],
        # (the second look at V9a) a body without one: the count says how long it takes, however slow the host is at it
        Config("bodies by their text, no loop of their own, the host slower than its rates", "body_watch_plain", ["body_refused"], tune="always", env=QUICK, paths=("native",),
               want={"native": [r"bodies \d+: \d+ done on a device;"]}, never={"any": [r"longer than a launch may take"]}, counts={"body_refused": "1: 1 done on a device;"}),
        # (the review of V9a) what the library leaves to the host is no sign of life of a device; what the layer alone keeps is no value of the program's; what a
        # lost device held and nobody lost lies at home; a move home whose rate is not known does not keep the others from being asked
        Config("two devices: a launch on the first never ends, and the library's sums stay on the host", "body_two_quiet", ["body_alive"], tune="model,clock=sim,launch_limit=1000", env=dict(QUICK, PA68_WORKERS="4"),
               paths=("native",), limit=60, want={"native": [r"done on device sim 1: 4\n"]}, never={"native": [r"set aside: ", r"done on device sim 0: "]}, counts={"body_alive": None},
               log_want={"native": [r"^pa68 sched: off tag=\d+ dev=0 at=\d+ ended=0$"]}),
        # (V9a) a device that is lost behind what was queued before: the launch given up as late runs still, and copies its result home into its own row
        Config("a launch given up as late, on a device that another task finds lost before it has run", "body_late_lost", ["body_late_reused"], tune="always,launch_limit=0.3", env=dict(QUICK, PA68_WORKERS="4", PA68_VEC_MEMORY="64M"),
               paths=("native",), limit=60, want={"native": [r"bodies 2: 1 a device did not end in time; 1 a device was lost;", r"offer stopped waiting: 2, "]}, counts={"body_late_reused": None}),
        Config("two devices: the second is lost with a row that the layer alone keeps", "body_two_kept", ["body_kept_lost"], tune="always,launch_limit=0.3", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), limit=60,
               want={"native": [r"bodies 3: 1 done on a device; 1 a device did not end in time; 1 a device was lost;"]}, counts={"body_kept_lost": None}, log_want={"native": [r"^pa68 sched: lost-home dev=1$"]}),
        Config("two devices: loops behind the loss of the first, over what it held", "body_two_lost_next", ["body_lost_next"], tune="always", env=QUICK, paths=("native",),
               want={"native": [r"bodies 6: 5 done on a device; 1 a device was lost;", r"done on device sim 1: 4\n"]}, counts={"body_lost_next": None}, log_want={"native": [r"^pa68 sched: lost-home dev=0$"]}),
        Config("two devices: a row on each, a rate not known", "body_two_unknown", ["body_two_domains"], tune="always", env=QUICK, paths=("native",),
               want={"native": [r"bodies 1: 1 done on a device;"]}, counts={"body_two_domains": None}, log_want={"native": [r"^pa68 sched: rows-home tag=\d+ dev=0 ", r"^pa68 sched: rows-home tag=\d+ dev=1 ", r"^pa68 sched: on tag=\d+ dev=0 copies=1 "]}),
        Config("two devices: tasks whose loops need buffers all the while", "body_two", ["body_buffers"], tune="always", env=dict(QUICK, PA68_WORKERS="16", PA68_VEC_MEMORY="1M"), paths=("native",),
               counts={"body_buffers": None}, never={"native": [r"set aside: "]}, log_want={"native": [r"^pa68 sched: own dev=\d bytes=\d+ held=\d+ -> ok$"]}),
        # (V9a) two devices.  One task has the first of two equal ones, always; four tasks have both; a buffer the first refuses, a
        # launch it fails (VEC storage goes to the second from there on), a launch it is lost at: the second goes on
        Config("two devices: one task", "body_two", BODIES_OK + BODIES_FLAG + ["body_copies", "body_rows2d", "body_rows3d"], tune="always", env=QUICK, paths=("native",),
               counts=dict(TEXT_BODIES), log_want={"native": [r"^pa68 sched: choose tag=\d+ asked=0 at=\d+ loops=0 of=0:[pc]:\S+,1:c:\S+ k=- tried=0 -> dev=0$"]}, log_never={"native": [r"^pa68 sched: choose .* -> dev=1$"]}),
        *[Config("two devices: four tasks%s" % w, r, ["body_two_tasks", "body_copies_beside"], tune="always", env=dict(QUICK, **e), paths=("native",), limit=600, counts=TEXT_BODIES,
                 want={"native": [r"done on device sim 0: [1-9]", r"done on device sim 1: [1-9]"]}, self_test="a loop's" if w == "" else None)
          for r, w, e in (("body_two_busy", "", {"PA68_WORKERS": "8"}), ("body_two_busy", ", 128 workers", {"PA68_WORKERS": "128"}), ("body_two_copies", ", memory of their own", {"PA68_WORKERS": "8"}),
                          ("body_two_busy", ", the collector's stress", {"PA68_WORKERS": "8", "PA68_GC": "stress,poison"}))],
        *[Config("two devices: four tasks, each device's budget holds one loop's buffers%s" % w, r, ["body_two_tasks"], tune="always", env=dict(QUICK, PA68_WORKERS="8", PA68_VEC_MEMORY=m),
                 paths=("native",), counts={"body_two_tasks": None}, want={"native": [r"done on device sim 0: [1-9]", r"done on device sim 1: [1-9]"]}, never={"native": [r"memory refused", r"set aside: "]},
                 log_want={"native": [l]})
          for r, w, m, l in (("body_two_copies", ", memory of their own", "500K", r"^pa68 sched: room tag=\d+ dev=\d own=\d+ held=\d+ -> none$"), ("body_two_busy", "", "512K", r"^pa68 sched: case k=\d+ beyond"))],
        Config("two devices: the first refuses a buffer", "body_two_refuse", ["body_copies", "body_two_tasks"], tune="always", env=QUICK, paths=("native",), counts=TEXT_BODIES,
               never={"native": [r"set aside: "]}, log_want={"native": [r"^pa68 sched: choose tag=\d+ asked=0x1 at=\d+ loops=0 of=\S+ k=- tried=0 -> dev=1$"]}),
        Config("two devices: the first fails", "body_two_fail", ["body_copies", "body_two_tasks", "body_copies_beside"], tune="always", env=QUICK, paths=("native",), counts=TEXT_BODIES,
               want={"native": [r"set aside: a computation failed on it", TWO_AND_MORE, r"done on device sim 1: [1-9]"]}, log_want={"native": [r"^pa68 sched: placing dev=1$"]}),
        Config("two devices and a third: the first fails, and VEC storage goes to the faster of the rest", "body_three_fail", ["body_copies", "body_two_tasks"], tune="always", env=QUICK, paths=("native",), counts=TEXT_BODIES,
               want={"native": [r"set aside: a computation failed on it", TWO_AND_MORE]}, log_want={"native": [r"^pa68 sched: placing dev=1$"]}, log_never={"native": [r"^pa68 sched: placing dev=[02]$"]}),
        Config("two devices: the first is lost", "body_two_lost", ["body_two_tasks", "body_copies_beside"], tune="always", env=QUICK, paths=("native",),
               counts={"body_two_tasks": None, "body_copies_beside": None}, want={"native": [r"bodies \d+: \d+ done on a device; 1 a device was lost;", r"done on device sim 1: [1-9]"]}),
        Config("two devices: the first is lost with the program's rows", "body_two_lost", ["body_copies"], tune="always", env=QUICK, paths=("native",), expect={("body_copies", "native"): LOST}),
        # (loops that are handed routines, V8g: what is put together for a launch goes to any device that takes texts, and to another where one refuses,
        # fails or is lost; the captured values of a launch that was given up live as long as it does)
        *[Config("two devices: loops with routines, %s" % w, r, ["body_handed_tasks", "body_handed_env"], tune="always,launch_limit=%s" % ("2" if r == "body_two_hang" else "1000"), env=dict(QUICK, PA68_WORKERS="8", **e), paths=("native",), limit=600, counts=c, want={"native": n}, never={"native": [r"FREED BEFORE"]})
          for r, w, e, c, n in (("body_two_busy", "both at work", {}, TEXT_BODIES, [r"done on device sim [01]: [1-9]"]),
                                ("body_two_busy", "the collector's stress", {"PA68_GC": "stress,poison"}, TEXT_BODIES, [r"done on device sim [01]: [1-9]"]),
                                ("body_two_refuse", "the first refuses a buffer", {}, TEXT_BODIES, [r"done on device sim [01]: [1-9]"]),
                                ("body_two_fail", "the first fails", {}, TEXT_BODIES, [r"set aside: a computation failed on it", TWO_AND_MORE, r"done on device sim 1: [1-9]"]),
                                ("body_two_lost", "the first is lost", {}, HANDED_LOST, [r"; [1-8] a device was lost;", r"done on device sim 1: [1-9]"]),
                                ("body_two_hang", "a launch on the first never ends", {}, HANDED_LATE, [r" [1-8] a device did not end in time;", r"done on device sim 1: [1-9]"]))],
        # (a device that runs the program's code takes none of them, as the first of two as little as alone; the loops without routines it does)
        Config("two devices: loops with routines, the first runs the program's code", "body_two_forms", ["body_handed_tasks", "body_handed_env", "body_handed_many"], tune="always", env=dict(QUICK, PA68_WORKERS="8"), paths=("native",), limit=600,
               counts=TEXT_BODIES, want={"native": [r"done on device sim 1: [1-9]"]}),
        # (VEC storage, and what is computed where it lies, goes to the device that does binary64 exactly, and to the faster one)
        *[Config("two devices: %s" % w, r, ["body_copies", "body_map", "body_rows"], tune="always", env=QUICK, paths=("native",), counts=TEXT_BODIES,
                 want={"native": [r"done on device sim 1: [1-9]"]}, never={"native": [r"done on device sim 0: "]}, log_want={"native": [r"^pa68 sched: adopt dev=1 .* places=1 "]})
          for r, w in (("body_two_b32", "the first has no binary64"), ("body_two_slow", "the first is slower"))],
        # (a launch that never ends: what the model foresaw of it is little, how long the device has been quiet counts)
        Config("two devices: a launch on the first never ends", "body_two_hang", ["body_beside_hanging"], tune="always,launch_limit=1000", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), limit=60,
               want={"native": [r"bodies 7: 7 done on a device;", r"done on device sim 1: 6"]}, never={"native": [r"set aside: "]},
               log_want={"native": [r"^pa68 sched: prefetch .* to=host why=host_part"]}),
        Config("two devices: a launch on the first never ends, and is given up", "body_two_hang", ["body_two_tasks"], tune="always,launch_limit=0.3", env=dict(QUICK, PA68_WORKERS="8"), paths=("native",),
               limit=60, want={"native": [r"1 a device did not end in time;", r"done on device sim 1: [1-9]", r"set aside: the body of a loop"]}, counts={"body_two_tasks": None}),
        # (the model: a loop goes where it pays, and nowhere where none does; the library's operations count in the loads)
        Config("two devices: the model", "body_two_slow", ["body_copies", "body_map", "body_marks_model"], tune="model,clock=sim", env={"PA68_WORKERS": "1"}, paths=("native",), counts={"body_copies": None, "body_map": None, "body_marks_model": None},
               log_want={"native": [r"^pa68 sched: choose tag=\d+ asked=0 at=\d+ loops=\d+ of=0:c:\S+,1:\S+ k=\S+ tried=0 -> dev=(1|-1)$"]}, log_never={"native": [r"^pa68 sched: choose .* -> dev=0$"]}),
        Config("two devices: the library's operations", "body_two_busy", ["ops", "par", "tree", "rewrite", "fail_overflow"], tune="always", env={"PA68_WORKERS": "8"}, paths=("native",), limit=600,
               want={"native": [DONE]}, log_want={"native": [r"^pa68 sched: busy tag=\d+ dev=0 ns=\d+ at=", r"^pa68 sched: off tag=\d+ dev=0 at="]}),
        Config("bodies on the device, 128 workers", "body", BODIES_OK + BODIES_FLAG + ["body_cancel"], tune="always", env={"PA68_WORKERS": "128"}, paths=("native",)),
        Config("bodies on the device, a loop in a unit beside a failing one", "body", ["body_cancel"], tune="always", env={"PA68_WORKERS": "4"}),
        Config("bodies on the device, a loop in a unit beside a failing one, one worker", "body", ["body_cancel"], tune="always", env={"PA68_WORKERS": "1"}),
        Config("bodies on the device, the collector's stress", "body", ["body_map", "body_rows", "body_fail_mid"], tune="always",
               env={"PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, paths=("native",), limit=600),
        Config("bodies on the device beside a future that allocates, the collector's stress, 4 workers", "body", ["body_collect"], tune="always",
               env={"PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, want={"native": [BODY_DONE]}, paths=("native",), limit=600),
        Config("bodies on the device beside a future that allocates, the collector's stress, 128 workers", "body", ["body_collect"], tune="always",
               env={"PA68_WORKERS": "128", "PA68_GC": "stress,poison"}, want={"native": [BODY_DONE]}, paths=("native",), limit=600),
        Config("bodies given back by the flag", "body", BODIES_FLAG, tune="always", want={"native": [BODY_FLAG]}, never={"native": [BODY_DONE], "c": [BODIES]}),
        Config("bodies given back by the flag, one worker", "body", BODIES_FLAG, tune="always", env={"PA68_WORKERS": "1"}, want={"native": [BODY_FLAG]}),
        Config("bodies: a row no device reaches", "body", ["body_heap"], tune="always", want={"native": [r"bodies \d+:.* [1-9]\d* a row no device reaches"]},
               never={"native": [BODY_DONE]}),
        Config("bodies: no binary64 on the device", "body_b32", ["body_map", "body_short"], tune="always",
               want={"native": [r"bodies \d+:.* [1-9]\d* no device does it exactly"]}, never={"native": [BODY_DONE]}),
        Config("bodies: binary32 alone on a device without binary64", "body_b32", ["body_int"], tune="always", want={"native": [BODY_DONE]}),
        Config("bodies: a device that runs none (the layer is not asked)", "body_none", BODIES_OK, tune="always", never={"any": [BODIES]}),
        Config("bodies: a device that runs none, one worker", "body_none", BODIES_OK + BODIES_FLAG, tune="always", env={"PA68_WORKERS": "1"},
               never={"any": [BODIES]}),
        Config("bodies: a C function that may wait beside", "body", ["body_beside"], tune="always",
               want={"native": [r"bodies \d+:.* [1-9]\d* a row no device reaches"]}, never={"native": [BODY_DONE], "c": [BODIES]}),
        Config("bodies: the result on the heap", "body", ["body_result_heap"], tune="always", env={"PA68_VEC_MEMORY": "1M"},
               want={"native": [r"bodies \d+:.* [1-9]\d* a row no device reaches"]}, never={"native": [BODY_DONE]}),
        Config("bodies: no entry", "body", ["body_ineligible", "body_vecnone", "body_novec"], tune="always", never={"any": [BODIES]}),
        Config("bodies: a launch that does not end", "body_late", ["body_map"], tune="always,launch_limit=1",
               want={"native": [r"bodies \d+:.* 1 a device did not end in time;", r"set aside: the body of a loop of \d+ iterations did not end within 1 s"]},
               never={"native": [BODY_DONE]}),
        # (V8a's review, F2) the marked iterations of a loop beside another's launch, queued meanwhile, that never ends: its own
        # moves home alone are waited for (a wait for the device would last the launch's limit)
        Config("bodies: marked iterations beside a launch that never ends", "body_busy_late", ["body_marks_wait"], tune="always,launch_limit=1000", env=dict(QUICK, PA68_WORKERS="4"),
               want={"native": [r"bodies 1: 1 done but for marked iterations;"]}, never={"native": [r"set aside: "]}, paths=("native",), limit=60, log_want={"native": [r"^pa68 sched: prefetch .* why=host_part"]}),
        # (the same for a row that the program writes again, which goes home as soon as a loop's launch has ended; and it is waited
        # for: under slow moves the host faults the one element of the result it reads, and nothing of that row)
        Config("bodies: a row that goes home beside a launch that never ends", "body_busy_late", ["body_return_wait"], tune="always,launch_limit=1000", env=dict(QUICK, PA68_WORKERS="4"),
               want={"native": [r"bodies 1: 1 done on a device;"]}, never={"native": [r"set aside: "]}, paths=("native",), limit=60, log_want={"native": [r"^pa68 sched: prefetch .* why=return"]}),
        # (V8e) and for an operation of the library whose result goes home, and a loop beyond the budget, whose rows do
        Config("an operation's result and a loop's rows go home beside a launch that never ends", "body_busy_late3", ["offer_home_wait"], tune="always,launch_limit=1000",
               env=dict(QUICK, PA68_WORKERS="4", PA68_VEC_MEMORY="1100K"), want={"native": [r"offers 1: 1 done on a device;", r"bodies 2: 1 done on a device; 1 beyond the budget;"]}, never={"native": [r"set aside: "]}, paths=("native",), limit=60,
               log_want={"native": [r"^pa68 sched: prefetch .* why=result", r"^pa68 sched: prefetch .* why=host_work"]}),
        # (V8e) what a loop beyond the budget reads is waited for (a host that did not would meet four granules more on the device), and
        # a loss that this wait alone tells is known at once: the device set aside, the row the host's
        Config("a loop's rows go home for the host, slow moves", "body_slowmove", ["offer_home_host"], tune="always", env=dict(QUICK, PA68_WORKERS="4", PA68_VEC_MEMORY="1100K"),
               want={"native": [r"bodies 1: 1 beyond the budget;", r"host faults 1 "]}, paths=("native",), limit=60, log_want={"native": [r"^pa68 sched: prefetch .* why=host_work"]}),
        Config("a device lost when a loop's rows go home for the host", "body_lost_home2", ["offer_home_host"], tune="always", env=dict(QUICK, PA68_WORKERS="4", PA68_VEC_MEMORY="1100K"),
               want={"native": [r"bodies 1: 1 beyond the budget;", r"set aside: it was lost during a computation", r"rows of the host's given for a launch given up or lost 1\b"]}, paths=("native",), limit=60),
        # (V8h: by the model, and a second device that is too slow: the choice made again has the host, whose turn has begun: it ends with the loss, by the clock)
        Config("a device lost when a loop's rows go home for the host, by the model", "body_lost_home2", ["offer_home_host"], tune="model", says=[{}, {"rate.launch_lat": "10"}], env=dict(QUICK, PA68_WORKERS="4", PA68_VEC_MEMORY="1100K"), counts={"offer_home_host": None},
               want={"native": [r"rows of the host's given for a launch given up or lost 1\b", r"set aside: it was lost during a computation"]}, paths=("native",), limit=60, log_want={"native": [r"^pa68 sched: turn .* side=0 ok=0 "]}),
        # (V9b) a loop divided: between two equal devices by the model, among three unlike ones whatever the model says (one lacks binary64), both with memory of
        # their own, under stress and with many workers; the first refuses a buffer, fails, is lost, never ends: what is not settled is the host's
        *[Config("divided: %s" % w, r, ps, tune=t, env=dict(QUICK, **e), paths=("native",), limit=600, counts=PARTED_COUNTS, want={"native": [r"loops divided among devices [1-9]\d*, into [1-9]"]}, self_test="a divided loop's" if w == "memory of their own" else None)
          for w, r, ps, t, e in (("two equal devices, by the model", "body_two+dear", PARTED, "always", {}), ("three unlike devices, every loop", "body_three", PARTED + ["body_tiny"], "always,loops=divided", {}),
                                 ("memory of their own", "body_two_copies", COPIES + ["body_forms"], "always,loops=divided", {"PA68_WORKERS": "4"}),
                                 ("128 workers", "body_three", COPIES + ["body_marks_beside"], "always,loops=divided", {"PA68_WORKERS": "128"}),
                                 ("loops with routines", "body_three", ["body_handed_tasks", "body_handed_env", "body_handed_many"], "always,loops=divided", {"PA68_WORKERS": "8"}),
                                 ("the collector's stress", "body_three", COPIES + ["body_marks_beside", "body_marks", "body_rows2d"], "always,loops=divided", {"PA68_WORKERS": "4", "PA68_GC": "stress,poison"}))],
        # (an inner loop: the iteration's time on a device is scaled from the host's)
        Config("divided: the model and the host's time", "body_two", ["body_two_steps"], tune="model", env={"PA68_WORKERS": "1"}, paths=("native",), times=MEASURED, counts={"body_two_steps": "1: 1 done on a device;"},
               want={"native": [r"loops divided among devices 1, into 2 parts"]}),
        # (a budget that holds a part and not the loop; a system that ends launches as long as half of it: the loop goes to one device)
        Config("divided: a budget for a part", "body_two_copies+dear", ["body_copies"], tune="always", env=dict(QUICK, PA68_VEC_MEMORY="520K"), paths=("native",), counts={"body_copies": None},
               want={"native": [r"bodies 5: 4 done on a device; 1 beyond the budget;", r"loops divided among devices 4, into 8 parts"]}, log_want={"native": [r"^pa68 sched: divide .* single=-1 .* -> divided$"]}),
        # (two devices would do it sooner than one, and the host sooner than both: it stays there)
        Config("divided: what the host does sooner is not", "body_two+dear", ["body_copies"], tune="model,margin=1e9", env=QUICK, paths=("native",), counts={"body_copies": None}, never={"native": [r"loops divided among devices", BODY_DONE]},
               log_want={"native": [r"^pa68 sched: choose .* k=\S*,27:\S+ tried=0 -> dev=-1$"]}),
        # (a device reads the row where it lies in the time that its copies to two would take)
        Config("divided: a row that lies in shared memory is read there", "body_two_even", ["body_two_place"], tune="always", env=QUICK, paths=("native",), counts={"body_two_place": "1: 1 done on a device;"},
               never={"native": [r"loops divided among devices"]}, log_want={"native": [r"^pa68 sched: divide .* -> whole$"]}),
        # (the second part of a loop never ends: the first's values stand in the row that the program gets instead)
        Config("divided: the second part never ends", "body_two_hang2", ["body_two_tasks", "body_copies"], tune="always,loops=divided,launch_limit=0.5", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), limit=100,
               counts={"body_two_tasks": None, "body_copies": None}, want={"native": [r"set aside: .*launch_limit", r"loops divided among devices [1-9]"]}),
        # (the ends of a loop's parts are seen when they come, and each launch has its own limit, whatever the part before it does)
        Config("divided: the first part never ends, the second is done meanwhile", "body_two_hang", ["body_copies"], tune="always,loops=divided,launch_limit=2", env=QUICK, paths=("native",), limit=100, counts={"body_copies": None},
               want={"native": [r"device sim 0 .*set aside: .*launch_limit"]}, never={"native": [r"device sim 1 .*set aside: "]}, log_want={"native": [r"^pa68 sched: part tag=\d+ dev=\d off=[1-9]\d* n=\d+ k=\d+ code=0 .* seen=1 took=[01]\.", r"^pa68 sched: part tag=\d+ dev=\d off=0 n=\d+ k=\d+ code=4 .* seen=2 "]}),
        Config("divided: neither part ends", "body_two_hang_both", ["body_copies"], tune="always,loops=divided,launch_limit=2", env=QUICK, paths=("native",), limit=100, counts={"body_copies": None},
               want={"native": [r"device sim 0 .*set aside: .*launch_limit", r"device sim 1 .*set aside: .*launch_limit"]}, log_want={"native": [r"^pa68 sched: part tag=\d+ dev=\d off=0 n=\d+ k=\d+ code=4 .* took=[23]\.", r"^pa68 sched: part tag=\d+ dev=\d off=[1-9]\d* n=\d+ k=\d+ code=4 .* took=[23]\."]}),
        # (a part begins when it has been given up, and writes into the row it was launched with: the program goes on in another)
        *[Config("divided: the %s part writes behind its time" % w, r, ["body_late_marks"], tune="always,loops=divided,launch_limit=0.3", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), limit=100, counts={"body_late_marks": None},
                 want={"native": [r"1 a device did not end in time;", r"loops divided among devices 1, into 2 parts"]}) for w, r in (("first", "body_two_lag1"), ("second", "body_two_lag2"))],
        # (V10) the row that a part given up was launched with is kept until the late part has written: rows of its size are made meanwhile, and the device writes when they are all there
        *[Config("divided: the %s part writes into no row made since%s" % (w, ", poison" if "poison" in g else ""), "body_two_hold%d" % k, ["part_late_row"], tune="always,loops=divided,launch_limit=1", env=dict(QUICK, PA68_WORKERS="4", PA68_GC=g), paths=("native",), limit=100, counts={"part_late_row": None},
                 want={"native": [r"1 a device did not end in time;", r"loops divided among devices 1, into 2 parts", r"offer stopped waiting: 1, "]}) for w, k in (("first", 1), ("second", 2)) for g in ("stress", "stress,poison")],
        # (what a part had of its device is the device's when that part ends, whatever the others do: loops of another task go to the device that has nothing to do)
        Config("divided: loops beside a part that never ends", "body_two_idle", ["body_two_idle"], tune="always,launch_limit=1000", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), limit=60, counts={"body_two_idle": None},
               want={"native": [r"done on device sim 1: 6\n"]}, never={"native": [r"set aside: ", r"done on device sim 0"]}, log_want={"native": [r"^pa68 sched: divide .* -> divided$", r"^pa68 sched: part tag=\d+ dev=1 .* over=1 seen=1 "]}),
        Config("divided: loops beside a part that never ends and one that was lost", "body_three_idle", ["body_two_idle"], tune="always,launch_limit=1000", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), limit=60, counts={"body_two_idle": None},
               want={"native": [r"done on device sim 2: 6\n", r"device sim 0 .*set aside: it was lost"]}, never={"native": [r"done on device sim [01]", r"a device was lost;"]}, log_want={"native": [r"^pa68 sched: divide .*parts=0:0:\d+,1:\d+:\d+,2:\d+:\d+ -> divided$"]}),
        # (the first of three refuses its first buffer: the other two have the loop between them)
        # (parts of several loops behind each other on a device: each is given its time from its beginning; behind one that never ends none begins, and none is waited for)
        Config("divided: parts queued behind each other, each in its time", "body_two_queue", ["body_two_queue"], tune="always,loops=divided,launch_limit=1.2", env=dict(QUICK, PA68_WORKERS="8"), paths=("native",), limit=100,
               counts={"body_two_queue": "8: 8 done on a device;"}, want={"native": [r"loops divided among devices 8, into 16 parts"]}, never={"native": [r"set aside: "]}, log_want={"native": [r"^pa68 sched: divide tag=\d+ .* of=0:[1-9]\d*:.* -> divided$"]}),
        Config("divided: parts queued behind one that never ends", "body_two_queue_late", ["body_two_queue"], tune="always,loops=divided,launch_limit=1.2", env=dict(QUICK, PA68_WORKERS="8"), paths=("native",), limit=30,
               counts={"body_two_queue": None}, want={"native": [r" 1 a device did not end in time;", r"[1-9] its device was set aside while it waited;", r"device sim 0 .*set aside: .*launch_limit"]}, never={"native": [r"device sim 1 .*set aside: "]}),
        Config("divided: the first of three refuses a buffer", "body_three_refuse", ["body_copies"], tune="always,loops=divided", env=QUICK, paths=("native",), counts={"body_copies": "5: 5 done on a device;"},
               want={"native": [r"loops divided among devices 5, into 14 parts"]}, log_want={"native": [r"^pa68 sched: divided tag=\d+ least=0 -> again$"]}, self_test="a divided loop's part"),
        # (V8g's floor: what a part of few and long iterations takes)
        Config("divided: few and long iterations are not", "body_two_copies", ["body_two_long"], tune="model", env={"PA68_WORKERS": "8"}, paths=("native",), times=AS_PROGRAMS, counts={"body_two_long": "1: 1 done on a device;"},
               never={"native": [r"loops divided among devices"]}, log_want={"native": [r"^pa68 sched: shares .* parts=-$"]}),
        Config("divided: the first with a bound on a launch's time", "body_two_watch", ["body_copies"], tune="always", env=QUICK, paths=("native",), want={"native": [r"loops divided among devices 2, into 4 parts", r"done on device sim 0: 3\n"]}, counts=TEXT_BODIES,
               log_want={"native": [r"^pa68 sched: divide .* -> whole$"]}),
        *[Config("divided: %s" % w, r, ps, tune=t, env=dict(QUICK, PA68_WORKERS="4"), paths=("native",), limit=100, counts={p: None for p in ps}, want={"native": want}, expect=x)
          for w, r, ps, t, want, x in (("the first refuses a buffer", "body_two_refuse+dear", ["body_copies", "body_two_tasks", "body_handed_env"], "always", [r"bodies \d+: \d+ done on a device;\n", r"loops divided among devices [1-9]"], None),
                                       ("the first fails", "body_two_fail+dear", ["body_copies"], "always", [r"set aside: a computation failed on it", r"[1-9]\d* a device failed;", r"loops divided among devices [1-9]"], None),
                                       # (with four tasks the launch that fails may be a whole loop's: nothing of it is queued, so that loop is done on the other device, and no loop is told as failed)
                                       ("the first fails, four tasks", "body_two_fail+dear", ["body_two_tasks"], "always", [r"set aside: a computation failed on it", r"bodies 20: ", r"done on device sim 1: [1-9]", r"loops divided among devices [1-9]"], None),
                                       ("the first is lost", "body_two_lost+dear", ["body_two_tasks", "body_handed_tasks"], "always", [r"[1-9]\d* a device was lost;", r"loops divided among devices [1-9]"], None),
                                       ("a part never ends", "body_two_hang", ["body_two_tasks", "body_handed_tasks"], "always,loops=divided,launch_limit=0.3", [r"set aside: .*launch_limit", r"loops divided among devices [1-9]"], None))],
        # (the review of V8e, 1) two devices: what lies on the first goes home for an operation that the second was asked, and is waited for where
        # it lies, by a mark of that device (at the other the wait lasts launch_limit); a loss on the way is the first device's; and an operand
        # from each device, both slow (without the wait the host meets nine granules more)
        *[Config("two devices: a row goes home from the one that was not asked, %s workers" % w, "two_home", ["two_home"], tune="model,clock=sim,min_shared=0,launch_limit=1000", env={"PA68_WORKERS": w},
                 want={"native": [r"offers 4: 4 the model chose the host;", r"bodies 4: 4 done on a device;", r"host faults 4 "]}, never={"native": [r"set aside: "]}, paths=("native",), limit=60,
                 log_want={"native": [r"^pa68 sched: prefetch .* why=host_work"]}) for w in ("1", "4")],
        Config("two devices: the one that was not asked is lost on the way", "two_lost", ["two_home"], tune="model,clock=sim,min_shared=0,launch_limit=1000", env={"PA68_WORKERS": "4"},
               want={"native": [r'device sim 0 "sim two, the first lost" .*: set aside: it was lost during a computation', r"device sim 1 .*: attached", r"offers 4: 4 the model chose the host;"]},
               paths=("native",), limit=60, log_want={"native": [r"^pa68 sched: prefetch .* why=host_work"]}),
        Config("two devices: an operand goes home from each", "two_broken", ["two_beyond"], tune="always,piece=768K,launch_limit=1000", env={"PA68_WORKERS": "4", "PA68_VEC_MEMORY": "1M"},
               want={"native": [r"offers 4: 2 done on a device; 1 beyond the budget; 1 a device failed;", r"host faults [01] "]}, never={"native": [r"host faults (?:[2-9]|\d\d)"]}, paths=("native",), limit=60,
               log_count={"native": [(r"^pa68 sched: prefetch .* why=host_work", 2)]}),
        Config("bodies: a row that goes home, slow moves", "body_slowmove", ["body_return_home"], tune="always", env={"PA68_WORKERS": "4"},
               want={"native": [r"bodies 1: 1 done on a device;", r"host faults 1 "]}, paths=("native",), limit=60),
        # (F3) dear marked iterations that the first chunk did not foresee: their chunk is split among the workers
        Config("bodies: dear marked iterations behind a cheap first chunk", "body_oclc_copies", ["body_marks_unseen"], tune="always", times=AS_PROGRAMS, env={"PA68_WORKERS": "4", "PA68_POOL_VERBOSE": "1"},
               want={"native": [r"bodies 4: 4 done but for marked iterations;", r"chunks split [1-9]"]}, paths=("native",)),
        # (V8b) and the model knows from then on what the host's part takes: beside it the device saves too little to be asked at every turn
        # (V8i) The model compares times.  In a first chunk of five microseconds, as programs have it, a fresh page of the result or a
        # processor lost is most of the time, and a cheap loop looks up to a thousand times as dear.  So these loops have a longer first chunk,
        # and where a turn on the device and one on the host were near each other a margin that parts them: ten where the model must know
        # the time of the host's part (it counts nine times against the device), one where the device's own time decides.  A model that does
        # not know the time asks the device at every turn, and that alone is refused
        *[Config("bodies: the model and dear marked iterations, %s workers" % w, "body_fast", ["body_marks_unseen"], tune="model", times=MEASURED, env={"PA68_WORKERS": w, "PA68_MEASURE_NS": "20000", "PA68_CHUNK_NS": "1000"},
                 want={"native": [r"bodies 4: [1-3] done but for marked iterations; [1-3] the model chose the host;"]}, paths=("native",)) for w in ("1", "4")],
        Config("bodies: the model and dear iterations marked at once", "body_fast", ["body_marks_early"], tune="model,margin=10", times=MEASURED, env={"PA68_WORKERS": "1", "PA68_MEASURE_NS": "1000000"},
               want={"native": [r"bodies 4: [1-3] done but for marked iterations; [1-3] the model chose the host;"]}, paths=("native",)),
        # (the second review of V8b) one dear iteration among more than a million counts too; and a collection that falls into the first iteration
        # of a loop is no part of what its iterations cost: the loops are the host's, as without it
        *[Config("bodies: the model and one dear marked iteration in a million, %s workers" % w, "body_fast", ["body_marks_rare"], tune="model,margin=10", times=MEASURED, env={"PA68_WORKERS": w, "PA68_MEASURE_NS": "100000"},
                 want={"native": [r"bodies 4: [1-3] done but for marked iterations; [1-3] the model chose the host;"]}, paths=("native",)) for w in ("1", "4")],
        # (V8f: a first chunk of one iteration, into which the collection falls, and an offer from 0.3 s of work on: these loops have microseconds,
        # and with a collection in that iteration a second or two.  A creator that loses its processor in that iteration has a cheap loop look
        # dear, (V8i) one loop of the four and not each)
        *[Config("bodies: the model and a collection in the first iteration, %s workers" % w, "body_fast", ["body_collected"], tune="model",
                 env={"PA68_WORKERS": w, "PA68_GC": "stress", "PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "75000000"},
                 never={"native": [r"[2-4] done on a device"]}, paths=("native",)) for w in ("1", "4")],
        # (V8b) nor is what the device took for iterations it computed and then marked forgotten: here it is more than all the loop saves
        *[Config("bodies: the model and what marked iterations cost the device, %s workers" % w, "body_fast", ["body_marks_device"], tune="model,margin=1", times=MEASURED, env={"PA68_WORKERS": w, "PA68_MEASURE_NS": "500000"},
                 want={"native": [r"bodies 4: [1-3] done but for marked iterations; [1-3] the model chose the host;"]}, paths=("native",)) for w in ("1", "4")],
        Config("bodies: the pool cuts nothing the device took", "body", ["body_map"], tune="always", env={"PA68_WORKERS": "4", "PA68_POOL_VERBOSE": "1"},
               want={"native": [BODY_DONE, r"; loops 1, cut into chunks 0;"]}, paths=("native",)),
        Config("bodies: a loop the model gave the host has its next results on the heap", "body_slow", ["body_twice"], tune="model",
               want={"native": [r"bodies 3: 2 a row no device reaches; 1 the model chose the host;"]}),
        Config("bodies: a loop a device takes every time", "body", ["body_twice"], tune="always", want={"native": [r"bodies 3: 3 done on a device;"]}),
        Config("bodies: a loop three times as long is offered again", "body_slow", ["body_grow"], tune="model", want={"native": [r"bodies 2: 2 the model chose the host;"]}),
        Config("bodies: a result smaller than min_shared", "body", ["body_small"], tune="always",
               want={"native": [r"bodies \d+:.* [1-9]\d* a row no device reaches"]}, never={"native": [BODY_DONE]}),
        Config("bodies: offload=never", "body", ["body_map"], tune="never", want={"native": [r"bodies \d+:.* [1-9]\d* offload=never"]}, never={"native": [BODY_DONE]}),
        Config("bodies: the model on a slow device", "body_slow", BODIES_OK, tune="model", want={"native": [r"bodies \d+:.* [1-9]\d* the model chose the host"]},
               never={"native": [BODY_DONE]}),
        # (the review of V7b) every program of these runs its first chunk briefly (QUICK), so that every loop offers its rest
        # F1: the end of the data stack of the device's thread is the flag, never the program's end (a body that keeps a variable
        # an iteration; a device with a data stack of 256 KiB), also with the report; a worker's data stack holds it, also 80 MB
        Config("bodies: the device's data stack ends: the flag", "body_smallds", ["body_locs"], tune="always", env=QUICK, want={"native": [BODY_FLAG]}, paths=("native",)),
        Config("bodies: the device's data stack ends: the flag, one worker", "body_smallds", ["body_locs"], tune="always", env=dict(QUICK, PA68_WORKERS="1"),
               want={"native": [BODY_FLAG]}, paths=("native",)),
        Config("bodies: a worker's data stack on the device", "body", ["body_locs"], tune="always", env=QUICK, want={"native": [BODY_DONE]}, never={"native": [BODY_FLAG]},
               paths=("native",)),
        Config("bodies: a worker's data stack on the device holds 80 MB", "body", ["body_locs_large"], tune="always", env=dict(QUICK, PA68_VEC_MEMORY="256M"),
               want={"native": [r"bodies 1: 1 done on a device;"]}, paths=("native",), limit=120),
        # F2: a launch the layer gives up (it begins 0.3 s after the device's thread took it, a launch_limit of 0.05 s) writes into no
        # row the program holds (the program writes the lent row it read meanwhile), and keeps every row it reads until it has run
        # (collections meanwhile and behind it; the report would say a row was freed before), also queued behind another
        Config("bodies: a launch given up writes into no row the program holds", "body_lag", ["body_late_lent"], tune="always,launch_limit=0.05", env=QUICK,
               want={"native": [r"bodies 1: 1 a device did not end in time;", r"rows of the host's given for a launch given up or lost 1\b"]}, paths=("native",), limit=120),
        Config("bodies: a launch given up keeps the rows it reads", "body_lag", ["body_late_freed"], tune="always,launch_limit=0.05", env=dict(QUICK, PA68_WORKERS="16"),
               want={"native": [r"bodies 1: 1 a device did not end in time;", r"launches kept with their storage after the offer stopped waiting: 1, given back: 1"]},
               never={"native": [r"FREED BEFORE"]}, paths=("native",), limit=300),
        Config("bodies: a launch given up keeps the rows it reads, poison", "body_lag", ["body_late_freed"], tune="always,launch_limit=0.05",
               env=dict(QUICK, PA68_WORKERS="16", PA68_GC="poison"), want={"native": [r"launches kept with their storage after the offer stopped waiting: 1, given back: 1"]},
               never={"native": [r"FREED BEFORE"]}, paths=("native",), limit=300),
        Config("bodies: a launch given up keeps the rows it reads, the collector's stress", "body_lag", ["body_late_freed"], tune="always,launch_limit=0.05",
               env=dict(QUICK, PA68_WORKERS="16", PA68_GC="stress,poison"), want={"native": [r"launches kept with their storage after the offer stopped waiting: 1, given back: 1"]},
               never={"native": [r"FREED BEFORE"]}, paths=("native",), limit=600),
        Config("bodies: two launches given up, one queued behind the other", "body_lag", ["body_late_queued"], tune="always,launch_limit=0.05", env=dict(QUICK, PA68_WORKERS="16"),
               want={"native": [r"bodies 2: 1 a device did not end in time; 1 its device was set aside while it waited;", r"rows of the host's given for a launch given up or lost 2\b",
                                r"launches kept with their storage after the offer stopped waiting: 2, given back: 2"]}, never={"native": [r"FREED BEFORE"]}, paths=("native",), limit=300),
        # F3: a device lost at its first launch, when only the loop's own result lay on it: the host computes the whole loop again
        Config("bodies: a device lost with the loop's own result alone, four workers", "body_lost", ["body_lost"], tune="always", env=dict(QUICK, PA68_WORKERS="4"),
               want={"native": [r"bodies 1: 1 a device was lost;", r"rows of the host's given for a launch given up or lost 1\b"]}, paths=("native",)),
        Config("bodies: a device lost with the loop's own result alone, one worker", "body_lost", ["body_lost"], tune="always", env=dict(QUICK, PA68_WORKERS="1"),
               want={"native": [r"bodies 1: 1 a device was lost;"]}, paths=("native",)),
        # F4: 64 loops of one shape that the model gives the host, side by side: one result each in shared memory, the next ones on
        # the heap (a table by the low bits of their entries' product once held 16 of them); a loop over a local row (no device reaches it): no result in shared memory at all
        Config("bodies: 64 loops declined side by side", "body_slow", ["body_many"], tune="model", env=QUICK,
               want={"native": [r"results made in shared memory 64,", r"bodies 192: 128 a row no device reaches; 64 the model chose the host;",
                                r"loops noted 64 \(one a size\), their next results on the heap 64,"]}, paths=("native",)),
        Config("bodies: a loop over a local row makes no result in shared memory", "body", ["body_local"], tune="always", env=QUICK,
               want={"native": [r"results made in shared memory 0,", r"bodies 8: 8 a row no device reaches;"]}, paths=("native",)),
        # F5: the end of a run waits for no launch nobody waits for: one given up, one of a future nobody awaits (each begins 60 s
        # after the device's thread took it), one queued behind a launch that never ends; the report says a body ran still
        Config("bodies: the end waits for no launch given up", "body_lag_long", ["body_end_late"], tune="always,launch_limit=0.05", env=QUICK,
               want={"native": [r"a launch of a body was still running at the report"]}, log_count={"native": [(r"^pa68 sched: body k=", 1)]}, paths=("native",), limit=30),
        Config("bodies: the end waits for no launch of a future nobody awaits", "body_lag_long", ["body_end_orphan"], tune="always,launch_limit=30",
               env=dict(QUICK, PA68_WORKERS="16"), want={"native": [r"a launch of a body was still running at the report"]}, log_count={"native": [(r"^pa68 sched: body k=", 1)]},
               paths=("native",), limit=25),
        Config("bodies: the end runs no body queued behind a launch that never ends", "body_late_lag", ["body_end_queued"], tune="always,launch_limit=30",
               env=dict(QUICK, PA68_WORKERS="16"), log_count={"native": [(r"^pa68 sched: body k=", 2)]}, paths=("native",), limit=25),
        # (X177f) co-execution: the programs of tests/vec/split divided at the share given (split=SHARE) and by the model of
        # the records (split.rec: the scheduler's shared memory; split_unified.rec: the host's memory, also through C), at 1,
        # 4 and 128 workers and under the collector's stress; never with split=never, nor where the division's own cost is
        # dear (split_dear.rec); the values, failures and messages are the reference engine's, every division's line in the
        # scheduler's log is judged from the model (sched-check), and the log of one is altered and must be refused
        Config("split, the share given", "split", SPLIT_OK + ["ops"], tune="always,split=0.5", want={"native": [DIVIDED, r"computations divided between a device and the host: [1-9]"]},
               never={"c": [DIVIDED]}, log_want={"native": [r"^pa68 sched: split-run ", r"^pa68 sched: moves tag="]}, self_test="a division's"),
        Config("split, failures, the share given", "split", SPLIT_FAIL, tune="always,split=0.5", want={"any": [ELEMENT]}, never={"any": [DIVIDED]},
               log_want={"native": [r"^pa68 sched: split-end .* ok=0 "]}),
        Config("split, the share given, the host's memory", "split_unified", SPLIT_OK + ["ops"], tune="always,split=0.5", want={"any": [DIVIDED]}),
        Config("split, failures, the host's memory", "split_unified", SPLIT_FAIL, tune="always,split=0.5", want={"any": [ELEMENT]}, never={"any": [DIVIDED]}),
        Config("split, the model, one worker", "split", SPLIT_OK, tune="model", env={"PA68_WORKERS": "1"}, want={"native": [DIVIDED]},
               log_want={"native": [r"^pa68 sched: split-end .* history=1 "]}, self_test="a correction"),
        Config("split, failures, the model", "split", SPLIT_FAIL, tune="model", env={"PA68_WORKERS": "1"}, want={"any": [ELEMENT]}),
        # (every claim of the pool's helped computation ends: at two workers, with no other helped computation or long copy,
        # the pool is free at every decision of split_history, whole and divided; a claim kept would show as one busy;
        # the claim itself is taken behind the moves home and the plan, which sched-check holds)
        Config("split, the model, two workers: every claim ended", "split", ["split_history"], tune="model", env={"PA68_WORKERS": "2"}, paths=("native",),
               log_want={"native": [r"^pa68 sched: split .* -> whole$", r"^pa68 sched: split .* -> divide$", r"^pa68 sched: split-claim "]},
               log_never={"native": [r"^pa68 sched: split .* free=0 "]}),
        # (the review of X177f, F3) a map is cut where the granules of both operands and the result begin, or not divided:
        # trims of rows (an operand beginning 1, 3 or 5 elements into its block) are done whole and fault nothing; rows
        # alike in their granules are divided and fault nothing either
        Config("split, trims whole, no fault", "split", ["split_trim_1_1", "split_trim_1_0", "split_trim_0_1", "split_trim_3_5"], tune="always,split=0.5",
               paths=("native",), want={"native": [r"host faults 0 ", r"launches' faults 0;"]}, never={"native": [DIVIDED, r"host faults [1-9]", r"launches' faults [1-9]"]}),
        Config("split, rows alike in their granules divided, no fault", "split", ["split_trim_0_0"], tune="always,split=0.5", paths=("native",),
               want={"native": [DIVIDED, r"host faults 0 ", r"launches' faults 0;"]}, never={"native": [r"host faults [1-9]", r"launches' faults [1-9]"]}),
        Config("split, the model, the host's memory, four workers", "split_unified", SPLIT_OK, tune="model", env={"PA68_WORKERS": "4"}, want={"any": [DIVIDED]}),
        Config("split, the share given, 4 workers, stress", "split", SPLIT_OK, tune="always,split=0.3", env={"PA68_WORKERS": "4", "PA68_GC": "stress,poison"},
               want={"native": [DIVIDED]}, paths=("native",), limit=600),
        Config("split, the share given, 128 workers", "split", SPLIT_OK + SPLIT_FAIL, tune="always,split=0.7", env={"PA68_WORKERS": "128"}, paths=("native",)),
        # (the host's part that lies on the device comes home by the scheduler's moves before the host computes, not by its
        # faults: split_home's map is divided behind a sum that left its operand on the device whole)
        Config("split, the host's part home first", "split", ["split_home"], tune="always,split=0.5", paths=("native",),
               want={"native": [DIVIDED, r"host faults 0 "]}, never={"native": [r"host faults [1-9]"]}),
        # (V8e) and it waits for them, and for the result's head, which it reads
        Config("split, the host's part home first, slow moves", "split_slowmove", ["split_home"], tune="always,split=0.5", paths=("native",), want={"native": [DIVIDED, r"host faults 0 "]}),
        # (contract 1 and 3 where the device fails, is late or is lost during a division: as a whole computation's)
        Config("split, a device lost, shared memory", "split_lost", ["split_maps"], tune="always,split=0.5", want={"c": [r"1 a device was lost;"]},
               expect={("split_maps", "native"): LOST}),
        Config("split, a device lost, the host's memory", "split_lost_unified", SPLIT_OK, tune="always,split=0.5", want={"any": [r"1 a device was lost;"]}),
        Config("split, a device lost, the host's memory, 4 workers", "split_lost_unified", SPLIT_OK, tune="always,split=0.5", env={"PA68_WORKERS": "4"},
               want={"any": [r" [1-9]\d* a device was lost;"]}),   # (offers of two tasks may meet the loss at once)
        Config("split, a launch does not end", "split_late", ["split_maps"], tune="always,split=0.5,launch_limit=1", want={"any": [r"1 a device did not end in time;"]}),
        Config("split, a launch fails", "split_broken", ["split_maps", "split_sums"], tune="always,split=0.5", want={"any": [r"1 a device failed;"]}),
        Config("split=never", "split", SPLIT_OK + SPLIT_FAIL, tune="always,split=never", never={"any": [DIVIDED]}, log_never={"any": [r"^pa68 sched: split "]}),
        Config("split, its own cost too dear", "split_dear", SPLIT_OK, tune="model", env={"PA68_WORKERS": "1"}, never={"any": [DIVIDED]},
               log_want={"native": [r"^pa68 sched: split .* -> whole$"]}),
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
        Config("a lie of binary64, the rest verified", "lie64_rest", ["ops"], tool=False, want={"any": [r"\d+ no device does it exactly", DONE]}),
        Config("what is given alone, nothing verified", "lie64_given", ["ops"], tool=False,
               want={"any": [r"sim 0: memory\.kinds = M0 is given and not used: nothing found it", r"sim 0: binary32\.div = correct is given and not used: nothing found it"]}, never={"any": [DONE]}),
        Config("square roots of binary64 rounded otherwise", "body_roots64", ["body_roots"], env=QUICK, want={"any": [r"bodies 6: 3 done on a device; 3 no device does it exactly;"]}, paths=("native",)),
        Config("square roots of binary32 rounded otherwise", "body_roots32", ["body_roots"], env=QUICK, want={"any": [r"bodies 6: 5 done on a device; 1 no device does it exactly;"]}, paths=("native",)),
        Config("the signs of values that are no numbers", "body_strict", ["body_nansigns"], env=QUICK, want={"any": [r"offers 18: 4 done on a device; 14 an element the device would not give;", r"bodies 13: 13 done but for marked iterations;"]}, paths=("native",)),
        Config("a program without the texts of its loops", "body_strict", ["untexted"], env=QUICK, want={"any": [r"offers 1: 1 done on a device;"]}, never={"any": [r"^pa68 vec: bodies \d"]}, paths=("native",)),
        Config("what is rounded to binary32", "body_strict", ["body_narrow"], env=QUICK, want={"any": [r"bodies 4: 4 done on a device;"]}, paths=("native",)),
        Config("a product and a sum of binary32 rounded once", "body_fused32", ["body_narrow"], env=QUICK, want={"any": [r"bodies 4: 1 done on a device; 3 no device does it exactly;"]}, paths=("native",)),
        Config("what is rounded to binary32, cut off", "body_narrow", ["body_narrow"], env=QUICK, want={"any": [r"bodies 4: 1 done on a device; 3 no device does it exactly;"]}, paths=("native",)),
        Config("square roots", "body_strict", ["body_roots"], env=QUICK, want={"any": [r"bodies 6: 6 done on a device;"]}, paths=("native",)),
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
               expect={("lost", "native"): LOST, ("lost_kept", "native"): LOST, ("lost_dead", "native"): LOST}),   # (a program that ends by the loss writes no report)
        # (X177c) a loss met by the third move to the device, behind what was queued before it: lost.a68's first row came home
        # behind its sum by the return rule (the host reads it afterwards), so nothing live lay only there; without the table
        # (PA68_VEC_SITES=off: no history yet) it stays and the loss ends the program; lost_kept's row stays (no host access
        # behind its sum); what lost_dead left there is dead
        Config("lost at a move", "lost_move", ["lost"], want={"native": [r"1 a device was lost;"]},
               log_want={"native": [r"^pa68 sched: return k=\d+ u=1 why=site$"]}),
        Config("lost at a move, the rest", "lost_move", ["lost_dead", "lost_kept"], want={"native": [r"1 a device was lost;"]},
               expect={("lost_kept", "native"): LOST}, log_never={"native": [r"^pa68 sched: return k=\d+ u=1 "]}),
        Config("lost at a move, no table", "lost_move", ["lost"], env={"PA68_VEC_SITES": "off"}, expect={("lost", "native"): LOST}),
        # (the scheduler's belief decides where the backend cannot tell what the lost device held: CUDA's path, on the sim)
        Config("lost at a move, by the belief", "lost_belief", ["lost", "lost_dead", "lost_kept"], want={"native": [r"1 a device was lost;"]},
               expect={("lost_kept", "native"): LOST}),
        Config("a copy fails", "copy_fail", ["ops"], want={"any": [r"1 a device failed;"]}),
        Config("a buffer refused", "alloc_fail", ["ops"], want={"any": [r"1 memory refused;", DONE]}, never={"any": [r"set aside: "]}),
        # (V10) a constituent that waits for a device holds the others: a launch of a loop begins 0.3 s late here, and the other constituent has its turn behind it
        Config("a constituent that waits holds the others", "body_lag", ["par_order"], tune="always", env=dict(QUICK, PA68_WORKERS="4"), paths=("native",),
               want={"any": [r"offers 1: 1 done on a device;", r"bodies 1: 1 done on a device;"]}),
        Config("the wait", "busy", ["waits"], env={"PA68_WORKERS": "4", "PA68_GC": "poison"}, paths=("native",),
               want={"native": [DONE, r"collections while an offer waited: [1-9]"]}),
        Config("beyond the budget", "exact", ["model"], env={"PA68_VEC_MEMORY": "64K"}, want={"any": [r"\d+ beyond the budget;"]}),
        Config("over the budgets, a row the program holds", "exact", ["overbudget"], env={"PA68_VEC_MEMORY": "256K", "PA68_VEC_SITES": "off"},
               never={"native": [r"asked for by a domain over its budgets: [1-9]"]}),   # (taken since the last collection: less than the excess)
        Config("over the budgets, rows made since the last collection", "exact", ["overbudget_asks"], env={"PA68_VEC_MEMORY": "256K", "PA68_VEC_SITES": "off"},
               paths=("native",), want={"native": [r"asked for by a domain over its budgets: [1-9]"]}),
        Config("over the budgets, the table", "exact", ["overbudget"], env={"PA68_VEC_MEMORY": "256K"}, paths=("native",),
               log_want={"native": [r"bytes=320000 -> host why=host only$"]}, never={"native": [r"asked for by a domain over its budgets: [1-9]"]}),
        Config("storage home", "exact", ["home_offer"], want={"native": [DONE, r"host faults 0 ", r"prefetches [1-9]\d* in, [1-9]\d* home"]}),
        Config("storage home, the driver alone", "exact", ["home_offer"], tune="always,plan=driver", want={"native": [DONE, r"host faults [1-9]", r", home [1-9]"]}),
        Config("not in VEC storage", "exact", ["notvec"], want={"any": [r"offers \d+: 1 done on a device; 2 no operand in VEC storage;"]}),
        Config("beside a call that may wait", "exact", ["beside"], want={"any": [r"1 a call that may wait ran beside;"]}),
        Config("while a durable callback lives", "exact", ["callback_lives"], want={"any": [r"offers 2: 2 done on a device;"]}, never={"any": [r"no operand in VEC storage"]}),   # (X302)
        # (plan/x172_design.md 4.9) the collector's stress mode collects at every moment of an offer (before it decides,
        # between the result's allocation and the launch, behind the wait, behind the outcome): a reference the layer
        # holds in no root is lost there, and the poison shows it
        Config("exact, always, under stress", "exact", ["ops", "par", "rewrite", "home_offer", "notvec", "fail_division", "model"],
               env={"PA68_GC": "stress,poison"}, want={"native": [DONE, r"moves to the device [1-9]"], "c": [DONE]}),
        Config("copies, under stress", "copies", ["ops", "rewrite"], env={"PA68_GC": "stress,poison"}, want={"any": [DONE, r"copies [1-9]"]}),
        Config("a launch fails, under stress", "launch_fail", ["ops"], env={"PA68_GC": "stress,poison"}, want={"any": [r"1 a device failed;"]}),
        Config("lost, under stress", "lost", ["lost", "lost_dead", "lost_kept"], env={"PA68_GC": "stress,poison"}, want={"any": [r"1 a device was lost;"]},
               expect={("lost", "native"): LOST, ("lost_kept", "native"): LOST, ("lost_dead", "native"): LOST}),
        Config("lost at a move, under stress", "lost_move", ["lost", "lost_dead", "lost_kept"], env={"PA68_GC": "stress,poison"},
               want={"native": [r"1 a device was lost;"]}, expect={("lost_kept", "native"): LOST}),
        # ---- (X177c) the scheduler of shared memory (plan/x177_design.md 4): placement, the plan, behind it; the log judged
        # by sched-check.py in every run, and the lines that show each rule at work here
        Config("sched: a row only host code uses", "sched", ["hostonly"], env={"PA68_VEC_MEMORY": "4M"}, paths=("native",),
               log_want={"any": [r"place .* -> host why=host only$"]}, log_never={"any": [r"-> shared"]},
               want={"any": [r"524288 bytes in the host's memory"]}, never={"any": [r"bytes in shared"]}),
        Config("sched: three rows on a device that holds two", "sched", ["evict"], env={"PA68_VEC_MEMORY": "768K"}, paths=("native",), self_test=True,
               log_want={"any": [r"^pa68 sched: case k=3 evict shortfall=262144 taken=\d+$", r"^pa68 sched: evict k=3 u=1 ", r"^pa68 sched: evict k=4 u=2 ", r"^pa68 sched: evict k=6 u=1 "]},
               log_never={"any": [r"^pa68 sched: case k=\d+ collect "]},   # (the domain took a few bytes since the last collection: less than any plan lacks)
               want={"any": [r"offers 6: 6 done on a device;", r"host faults 0 ", r"prefetches [1-9]\d* in, [1-9]\d* home"]}),
        Config("sched: a full device, and what an operation takes of its own", "sched", ["full_own"], tune="always,min_shared=0", env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),   # (V9a)
               want={"native": [r"offers 30: 30 done on a device;"]}, log_want={"native": [r"^pa68 sched: plan-begin k=\d+ dev=0 w=0x\S+ own=\d+$", r"^pa68 sched: evict k="]}),
        # (V9e) a result's pages go to the device without their contents: a pattern stands there until the launch has written them
        *[Config("sched: a result's pages without their contents%s" % w, "sched_renew", ["renew_back"], tune="always", env=dict(QUICK, PA68_VEC_MEMORY="4M", **e), paths=("native",),
                 want={"native": [r"offers 60: 60 done on a device;", r"bodies 30: 30 done on a device;"]}, counts={"renew_back": None}, log_want={"native": [r"^pa68 sched: renew k=\d+ base=0x\S+ bytes=\d+ status=0 "]})
          for w, e in (("", {}), (", the collector's poison", {"PA68_GC": "poison"}), (", 8 workers, the collector's stress", {"PA68_GC": "stress,poison", "PA68_WORKERS": "8"}))],
        Config("sched: a result's pages without their contents, and the loop's launch is refused", "sched_renew_busy", ["renew_refused_loop"], tune="always", paths=("native",),
               env=dict(QUICK, PA68_VEC_MEMORY="4M", PA68_WORKERS="4", PA68_GC="stress"), want={"native": [r"bodies 5: 4 done on a device; 1 a device failed;"]}, counts={"renew_refused_loop": None},
               log_want={"native": [r"^pa68 sched: renew k=5 "]}),
        Config("sched: a result's pages on a device that does not say it can take them so", "body_oclc", ["renew_back"], tune="always", env=dict(QUICK, PA68_VEC_MEMORY="4M"), paths=("native",),
               want={"native": [r"offers 60: 60 done on a device;"]}, counts={"renew_back": None}, log_count={"native": [(r"^pa68 sched: renew ", 0)]}),
        # (blocks that come round again as they lie, on a device that does not tell where: what is believed of them is right, so that a launch meets no page at
        # home but the granule of x that the host has just read for a loop's first iteration; a generator that has such a block has it cleared, and nobody else
        # has: x, y and the twelve generators' rows, less those in memory never used before)
        *[Config("sched: a result's pages where they lie%s" % w, "sched_unsure", ["lies_generator"], tune="always", env=dict(QUICK, PA68_VEC_MEMORY="4M", **e), paths=("native",), counts={"lies_generator": "12: 12 done on a device;"},
                 want={"native": [r"offers 36: 36 done on a device;", r"launches' faults 12;"] + ([r"fills 1\d "] if not e else [])})
          for w, e in (("", {}), (", the collector's poison", {"PA68_GC": "poison"}), (", the collector's stress", {"PA68_GC": "stress,poison", "PA68_WORKERS": "4"}))],
        # (a loop's row on a block that lies on the device: the host writes its first element there, and the granule is asked for again; the other 15 are x's first, which the host reads for it)
        Config("sched: a result's pages where they lie, a loop's", "sched_unsure", ["lies_loop"], tune="always,return=0", env=dict(QUICK, PA68_VEC_MEMORY="4M"), paths=("native",), counts={"lies_loop": "16: 16 done on a device;"},
               want={"native": [r"launches' faults 15;"]}, log_want={"native": [r"^pa68 sched: unit .* kind=name how=lies dev=0 map=1"]}),
        # (what the model charges for a result, by where the collector would put it next: asked where a computation may be divided)
        Config("sched: a result's pages and the model's charge for them", "sched_renew", ["lies_generator"], tune="always,split=0.5", env=dict(QUICK, PA68_VEC_MEMORY="4M"), paths=("native",), counts={"lies_generator": None},
               log_want={"native": [r"^pa68 sched: result tag=\d+ dev=0 p=0x\S+ n=\d+ used=1 "]}),
        Config("two devices: a result's pages lie on the one that the loop does not go to", "body_two_apart", ["lies_apart"], tune="always,return=0", env=dict(QUICK, PA68_VEC_MEMORY="4M"), paths=("native",), counts={"lies_apart": "12: 12 done on a device;"},
               want={"native": [r"done on device sim 1: 12\n"]}, log_want={"native": [r"^pa68 sched: host-part k=\d+ w=\S+:192000:0,\S+:191992:1$"]}),
        Config("sched: a result's pages without their contents: the call fails", "sched_renew_fail", ["renew_back"], tune="always", env=dict(QUICK, PA68_VEC_MEMORY="4M"), paths=("native",),
               want={"native": [r"set aside: a computation failed on it"]}, counts={"renew_back": None}),
        Config("sched: a value goes home before names", "sched", ["values"], tune="always,return=0", env={"PA68_VEC_MEMORY": "768K"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: case k=2 evict [^\n]*\n(?:pa68 sim: [^\n]*\n|pa68 sched: refresh [^\n]*\n)*pa68 sched: evict k=2 u=\d+ last=1 kind=value$"]}),
        # (the review of X177b+c) F4: a late launch and a loss: no wait under the scheduler's lock, no hang; F5: tasks at once on
        # granules they share (sched-check judges every move by the pins per granule); F6: dead storage goes home first
        Config("sched: a late launch and a loss at a move (F4)", "late_move", ["late_twofut"], tune="always,launch_limit=2",
               env={"PA68_VEC_MEMORY": "64M", "PA68_WORKERS": "4"}, paths=("native",), expect={("late_twofut", "native"): LOST}),
        Config("sched: a late launch and a loss at a launch (F4)", "late_launch", ["late_twofut"], tune="always,launch_limit=2",
               env={"PA68_VEC_MEMORY": "64M", "PA68_WORKERS": "4"}, paths=("native",), expect={("late_twofut", "native"): LOST}),
        Config("sched: tasks on granules they share, launches that take long (F5)", "sched_busy", ["granshare"],
               env={"PA68_VEC_MEMORY": "256K", "PA68_WORKERS": "4"}, paths=("native",)),
        Config("sched: eight tasks on granules they share, sixteen workers (F5)", "sched_big", ["granshare8"],
               env={"PA68_VEC_MEMORY": "4M", "PA68_WORKERS": "16"}, paths=("native",)),
        Config("sched: dead storage of small blocks goes home first (F6)", "sched", ["deadsmall"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: case k=\d+ dead$", r" why=dead status=0 "]}, want={"any": [r"offers 42: 42 done on a device;"]}),
        # (the repairs' own) a read copy evicted is dropped by withdrawing its advice; the return rule sends home what the host
        # took where the unit is large (nothing the first time); a learned site under offload=never stays on the host
        Config("sched: a read copy evicted", "sched_big", ["readcopy_evicted"], env={"PA68_VEC_MEMORY": "8M"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: advise k=2 u=\d+ advice=read-mostly$", r"^pa68 sched: unadvise u=\d+ base=\S+ bytes=\d+ why=evict$"]}),
        Config("sched: sparse returns of a large row", "sched_big", ["sparse_returns"], env={"PA68_VEC_MEMORY": "64M"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: return-none k=1 u=1 granules=129$", r"^pa68 sched: return-none k=3 u=1 granules=129$",
                                 r"^pa68 sched: return-part k=5 u=1 granules=1 of=129$"]},
               log_never={"any": [r"^pa68 sched: prefetch k=\d+ base=\S+ bytes=(?!65536 )\d+ to=host why=return "]}),   # (a granule at a time, never the row)
        Config("sched: learning under offload=never", "sched", ["learn"], tune="never", env={"PA68_VEC_MEMORY": "4M", "PA68_VEC_SITES": "off", "PA68_GC": "stress"},
               paths=("native",), log_want={"any": [r" -> host why=history offered on the host, nothing offloaded$"]},
               log_never={"any": [r" -> shared why=history offered on the host$"]}),
        # (the second review of X177b+c) N1: a result below `return` stays a unit and comes back by prefetches, not by the
        # launches' faults; N3: a neighbour's granules taken along by a move make it a candidate (every offer on the device,
        # the beyond-check of sched-check holds the belief against the truth wherever a plan finds no room)
        Config("sched: a result summed again and again (N1)", "sched_big", ["dropread"], env={"PA68_VEC_MEMORY": "64M", "PA68_VEC_SITES": "off"}, paths=("native",),
               want={"any": [r"offers 51: 51 done on a device;", r"launches' faults 0[,;]"]}),
        Config("sched: neighbours taken along to the device (N3)", "sched_big", ["neighbours2"], env={"PA68_VEC_MEMORY": "1M", "PA68_VEC_SITES": "off"}, paths=("native",),
               want={"any": [r"offers 42: 42 done on a device;"]}),
        Config("sched: neighbours taken along, four workers under stress (N3)", "sched_big", ["neighbours2"],
               env={"PA68_VEC_MEMORY": "1M", "PA68_VEC_SITES": "off", "PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, paths=("native",),
               want={"any": [r"offers 42: 42 done on a device;"]}),
        # (N2) two advised values on a granule they share, one freed: the granule keeps the other's advice; (N3) a unit taken
        # along by its neighbour's move goes into its list by its last use, and the next eviction takes it first
        Config("sched: two advised values share a granule (N2)", "sched_big", ["advshare"], env={"PA68_VEC_MEMORY": "64M", "PA68_VEC_SITES": "off"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: advise k=\d+ u=3 advice=read-mostly$", r"^pa68 sched: advise k=\d+ u=9 advice=read-mostly$",
                                 r"^pa68 sched: unadvise u=9 base=\S+ bytes=65536 why=freed$"]},
               self_test="the sim's line of "),   # (the third review's M1 and X177d: the scheduler's withdrawal and advice need the sim's)
        # (the third review of X177b+c, E1) a candidate of the eviction walk whose refresh finds a granule at home: the room is
        # there behind its answer, and nothing is evicted at that plan; at 1, 4 (under stress) and 128 workers
        Config("sched: a refresh that makes the room evicts nothing (E1)", "sched_big", ["evictroom"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: case k=3 evict shortfall=65536 taken=\d+$", r"^pa68 sched: refresh u=2 was=2 now=1 kept=0 took=1 map=01$"]},
               log_never={"any": [r"^pa68 sched: evict k=3 "]}, self_test=True),
        Config("sched: a refresh that makes the room, four workers under stress (E1)", "sched_big", ["evictroom"],
               env={"PA68_VEC_MEMORY": "1M", "PA68_WORKERS": "4", "PA68_GC": "stress,poison"}, paths=("native",)),
        Config("sched: a refresh that makes the room, 128 workers (E1)", "sched_big", ["evictroom"], env={"PA68_VEC_MEMORY": "1M", "PA68_WORKERS": "128"}, paths=("native",)),
        # (X177d) computations whose working set the device cannot hold whole, cut into pieces: maps by ranges, sums by nodes of
        # PARALLEL's tree; every value the host's, bit for bit (the sums' rows have values of unlike magnitude), every offer done
        # on the device, two pieces in flight (the report counts a piece launched while the one before ran); sched-check judges
        # on every log which piece stays (the kept part's rule, Q2) and that no piece is larger than the piece
        Config("pieces: maps beyond the budget", "sched_big", ["pieces_map"], env={"PA68_VEC_MEMORY": "2M"},
               want={"any": [r"offers (\d+): \1 done on a device;", r"computations cut into pieces: 12, in 154 pieces, 142 of them launched while the one before ran"]}),
        Config("pieces: sums beyond the budget, bit for bit", "sched_big", ["pieces_sum"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               want={"any": [r"offers (\d+): \1 done on a device;", r"computations cut into pieces: 18, in 274 pieces, 256 of them launched while the one before ran"]}, self_test=True),
        Config("pieces: the library's checks at the nodes", "sched_big", ["pieces_overflow", "pieces_infinite"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               want={"any": [r"computations cut into pieces: 1, in \d+ pieces"]}),
        Config("pieces: maps, four workers under stress", "sched_big", ["pieces_map"], env={"PA68_VEC_MEMORY": "2M", "PA68_WORKERS": "4", "PA68_GC": "stress,poison"},
               paths=("native",), want={"any": [r"offers (\d+): \1 done on a device;"]}),
        Config("pieces: sums, 128 workers", "sched_big", ["pieces_sum"], env={"PA68_VEC_MEMORY": "1M", "PA68_WORKERS": "128"}, paths=("native",), want={"any": [r"offers (\d+): \1 done on a device;"]}),
        Config("pieces: a piece too large for two beside each other", "sched_big", ["pieces_sum"], tune="always,piece=768K", env={"PA68_VEC_MEMORY": "1M"},
               paths=("native",), want={"any": [r"beyond the budget"]}, never={"any": [r"cut into pieces"]}),
        # a piece of half the budget: two fit beside each other and the kept part is empty, every piece streams
        Config("pieces: a piece of half the budget keeps nothing", "sched_big", ["pieces_sum"], tune="always,piece=512K", env={"PA68_VEC_MEMORY": "1M"},
               paths=("native",), log_count={"native": [(r"^pa68 sched: after k=\d+ ok=1 mode=keep ", 0), (r"^pa68 sched: after k=\d+ ok=1 mode=edge ", 0),
                                                         (r"^pa68 sched: after k=\d+ ok=1 mode=stream ", 96)]},
               want={"any": [r"offers (\d+): \1 done on a device;"]}, self_test=True),
        # computations cut into pieces side by side: each one's kept part is room the others' plans, and its own pieces beside
        # the others' pins, need (the walk by granules; sched-check's invariant 3 refuses a plan beyond the room beside a kept part)
        # one task, no timing: a row on the device whole, then a map of it and another row cut into pieces; behind two pieces the
        # only room is the first row's granules no piece needs (a unit W's in part: the walk by granules, deterministically)
        Config("pieces: a unit W's in part gives its other granules", "sched_big", ["pieces_inw"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               want={"any": [r"offers (\d+): \1 done on a device;", r"computations cut into pieces: 1, in 12 pieces"]}, never={"any": [r"beyond the budget"]},
               log_want={"any": [r"^pa68 sched: evict k=3 u=1 last=1 kind=name$"]}),
        Config("pieces: two side by side, four workers", "sched_big", ["pieces_beside"], env={"PA68_VEC_MEMORY": "1M", "PA68_WORKERS": "4"},
               paths=("native",), want={"any": [r"offers (\d+): \1 done on a device;"]}),
        Config("pieces: three side by side, four workers", "sched_big", ["pieces_beside3"], env={"PA68_VEC_MEMORY": "4M", "PA68_WORKERS": "4"},
               paths=("native",), want={"any": [r"offers (\d+): \1 done on a device;"]}),
        Config("pieces: three side by side, 128 workers under stress", "sched_big", ["pieces_beside3"],
               env={"PA68_VEC_MEMORY": "4M", "PA68_WORKERS": "128", "PA68_GC": "stress,poison"}, paths=("native",), want={"any": [r"offers (\d+): \1 done on a device;"]}),
        Config("pieces: a device with memory of its own", "pieces_m0", ["pieces_map", "pieces_sum"], env={"PA68_VEC_MEMORY": "2M"}, paths=("native",),
               want={"any": [r"offers (\d+): \1 done on a device;", r"computations cut into pieces: [1-9]"]}),
        # (Q2) the kept part at the default piece, three passes: nine nodes of the sum's twenty-granule nodes stay, the tenth
        # crosses the edge and keeps the granule it shares
        Config("pieces: three passes keep a part", "sched_pieces", ["pieces_passes"], env={"PA68_VEC_MEMORY": "16M"}, paths=("native",),
               log_count={"native": [(r"^pa68 sched: after k=\d+ ok=1 mode=keep ", 27), (r"^pa68 sched: after k=\d+ ok=1 mode=edge ", 3),
                                     (r"^pa68 sched: after k=\d+ ok=1 mode=stream ", 18)]}),
        Config("pieces: three maps keep a part", "sched_pieces", ["pieces_passes_map"], env={"PA68_VEC_MEMORY": "16M"}, paths=("native",), want={"any": [r"offers (\d+): \1 done on a device;"]},
               self_test="the result's range"),
        # (C1) the return rule's probe: the host writes the row behind the first three maps only; the granule it took in two
        # maps in a row goes home once, then a probe finds that the host stopped taking it, and nothing more goes home
        # (X177d) the return rule weighs a return against the host's faults it spares, by the device's facts: where a host's fault
        # costs next to nothing, nothing is returned and the host takes the granule it writes by a fault
        Config("sched: a return dearer than the host's faults", "sched_cheapfault", ["sparse_returns"], env={"PA68_VEC_MEMORY": "64M"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: return-dear k=5 u=1 granules=1 of=129$"]}, log_never={"any": [r" to=host why=return "]}),
        Config("sched: the return rule learns that the host stopped (C1)", "sched_big", ["retstop"], env={"PA68_VEC_MEMORY": "64M"}, paths=("native",),
               log_count={"native": [(r"^pa68 sched: return-probe ", 1), (r" to=host why=return ", 1)]}),
        # (the review of X177d, G1) a piece that does not end (the record's first or second launch): the device is set aside
        # where the late piece is waited for, the piece in flight behind it (queued, never begun) gives up, and the host does
        # the whole; another task's work queued behind the late piece gives up there too.  It hung for good: a short limit
        # (X196) the program ends while an offer computes (a launch that never ends): the log's last line says one offer
        # was in flight, and sched-check accepts the computation left unfinished behind it
        Config("sched: the program ends while an offer computes (X196)", "sched_late1", ["ends_computing"], env={"PA68_VEC_MEMORY": "64M", "PA68_WORKERS": "4"},
               paths=("native",), log_want={"native": [r"^pa68 sched: log-end why=exit offers=1( running=[1-9]\d*)?$"]}),
        Config("pieces: a piece that does not end (G1)", "sched_late1", ["pieces_late_sum", "pieces_late_map"], tune="always,launch_limit=1",
               env={"PA68_VEC_MEMORY": "1M"}, limit=60,
               want={"any": [r"offers 1: 1 a device did not end in time;", r"set aside: a piece of \d+ elements of a computation did not end within 1 s of its beginning"]}),
        Config("pieces: the piece behind a late one never begins (G1)", "sched_late2", ["pieces_late_sum", "pieces_late_map"], tune="always,launch_limit=1",
               env={"PA68_VEC_MEMORY": "1M"}, limit=60, paths=("native",),
               want={"any": [r"offers 1: 1 a device did not end in time;", r"launches kept with their storage after the offer stopped waiting: 2,"]}),
        Config("pieces: another task's work behind a late piece (G1)", "sched_late2", ["pieces_late_two"], tune="always,launch_limit=1",
               env={"PA68_VEC_MEMORY": "1M", "PA68_WORKERS": "4"}, limit=60, paths=("native",),
               want={"any": [r"offers 2: 1 a device did not end in time; 1 its device was set aside while it waited;"]}),
        # (the review of X177d, G2) memory of its own: a piece refused at an allocation or a copy gives its buffers back once
        # what it queued has run, and nothing is in use at the report; four tasks at once on 1 MiB, where the pieces in flight
        # of several computations need more than the device holds: the refused ones leave it whole for the maps behind them
        Config("pieces: memory of its own, the fifth allocation refused (G2)", "pieces_m0_af5", ["pieces_m0_leak"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               want={"any": [r"offers 12: 11 done on a device; 1 memory refused;", r"sim: memory of its own in use at the report: 0 bytes"]}),
        Config("pieces: memory of its own, the sixth allocation refused (G2)", "pieces_m0_af6", ["pieces_m0_leak"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               want={"any": [r"offers 12: 11 done on a device; 1 memory refused;", r"sim: memory of its own in use at the report: 0 bytes"]}),
        Config("pieces: memory of its own, the third copy failed (G2)", "pieces_m0_cf3", ["pieces_m0_leak"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               want={"any": [r"offers 1: 1 a device failed;", r"sim: memory of its own in use at the report: 0 bytes"]}),
        Config("pieces: memory of its own, four tasks at once (G2)", "pieces_m0_1m", ["pieces_m0_conc"], env={"PA68_VEC_MEMORY": "1M", "PA68_WORKERS": "4"},
               paths=("native",), want={"any": [r"offers 140: \d+ done on a device;", r"sim: memory of its own in use at the report: 0 bytes"]}),
        # (the review of X177d, S1) the rules behind a computation cut into pieces run at its finish, which every one has (sched-check
        # asks for it at the end of the log): forty sums of a row cut into nodes hand every sum's value over (no unit is left but
        # the row's) and the return rule learns the granule the host writes between them
        Config("pieces: the rules behind each of forty cut sums (S1)", "sched_big", ["pieces_cutret"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               want={"any": [r"scheduler: units 1 \(at most 2\)", r"offers 40: 40 done on a device;"]}, log_count={"native": [(r"^pa68 sched: handed ", 40)]},
               log_want={"any": [r" to=host why=return "]}, self_test=True),
        # (S1) a piece that ends with an element the device would not give stops the computation: its finish is not ok, the
        # reason is in the log (sched-check refuses a finish that ends well behind such a piece), and the host fails
        # (pieces_fail_last: the last piece fails, so the pieces cover the whole and only that piece says why the computation stops)
        Config("pieces: a piece with an element the device would not give (S1)", "sched_big", ["pieces_fail_map", "pieces_fail_last"], env={"PA68_VEC_MEMORY": "1M"},
               paths=("native",), want={"any": [r"1 an element the device would not give;", r"computations cut into pieces: 1,"]},
               log_want={"any": [r"^pa68 sched: after k=\d+ ok=0 mode=finish "]}, self_test="the finish of a stopped"),
        Config("sched: a neighbour by its last use (N3)", "sched_big", ["neighbour_order"], env={"PA68_VEC_MEMORY": "192K", "PA68_VEC_SITES": "off"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: evict k=6 u=1 last=1 kind=name$"]}),
        # the layer waits for the moves home behind a computation before the host reads a result or writes a returned row:
        # with moves that take their time (sched_slowmove.rec) a host that did not wait would fault
        Config("sched: results behind slow moves", "sched_slowmove", ["results"], env={"PA68_VEC_MEMORY": "4M"}, paths=("native",), want={"any": [r"host faults 0 "]}),
        Config("sched: returns behind slow moves", "sched_slowmove", ["returns"], env={"PA68_VEC_MEMORY": "4M"}, paths=("native",), want={"any": [r"host faults 2 "]}),
        # a launch behind its own moves, each of which takes less than launch_limit, and all of them more
        Config("sched: a launch behind its own moves, each in its time", "sched_slowmove", ["launch_behind_moves"], tune="always,min_shared=0,launch_limit=0.6", says=[{"shared.move_lat": "0.5"}],
               env={"PA68_VEC_MEMORY": "4M"}, paths=("native",), want={"any": [r"offers 2: 2 done on a device;"]}, never={"any": [r"set aside"]}),
        # the judge reads a block without a byte, and knows a device that has shared memory alone and got none
        Config("sched: rows without elements", "sched", ["row_of_none"], tune="always,min_shared=0", paths=("native",), log_want={"any": [r"^pa68 sched: unit .* bytes=0 .* map=$"]}),
        Config("bodies: a device with shared memory alone that got none beside one by copies", "body_two", ["body_map"], tune="model,margin=1e-9", says=[{"memory.kinds": "M2"}, {}], env=dict(QUICK, PA68_VEC_MEMORY="0"),
               paths=("native",), log_want={"any": [r"^pa68 sched: choose "]}),
        # (V8e) and what a computation cut into pieces kept on the device goes home at its end (a host that did not wait meets twelve granules
        # there; what streamed home behind the last piece nobody waits for: at most five)
        Config("pieces: a row returned at the end, slow moves", "sched_slowmove", ["pieces_return"], env={"PA68_VEC_MEMORY": "900K"}, paths=("native",),
               want={"any": [r"host faults [0-6] ", r"computations cut into pieces: 2,"]}, log_want={"native": [r"^pa68 sched: prefetch .* why=return"]}),
        Config("sched: the history of more than 1024 sites", "sched", ["manysites"], tune="always,min_shared=512", env={"PA68_VEC_SITES": "off"}, paths=("native",),
               log_count={"native": [(r" -> host why=history unoffered$", 1100)]}),
        Config("sched: rows that died on a full device, a collection that gives the room back", "sched", ["collect"], env={"PA68_VEC_MEMORY": "1M"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: case k=\d+ collect shortfall=\d+ taken=\d+$", r"^pa68 sched: release base=\S+ bytes=\d+ storage=\S+:262144 there=2$"]},
               log_never={"any": [r"^pa68 sched: evict k=", r"^pa68 sched: case k=\d+ beyond"]},
               want={"any": [r"offers 10: 10 done on a device;"]}),
        Config("sched: a row that comes round goes home last", "sched", ["evict_loop"], env={"PA68_VEC_MEMORY": "768K"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: evict k=4 u=2 "]}, log_never={"any": [r"^pa68 sched: evict k=4 u=1 "]}),
        # (V7c) the rest of every piece goes home behind its launch (streamed, X177d) and nothing waits for those moves behind
        # the computation (X195): the host may read the granule of d[n] before its move and fault it home (under load, a third
        # of runs 48 at a time).  So the line asks what the rule promises: four pieces stream their two ranges home (8 lines),
        # nothing is left on the device at the report, the host faults at most the granule it reads
        Config("sched: beyond the budget in granules, in pieces (X177d)", "sched", ["beyond"], env={"PA68_VEC_MEMORY": "512K"}, paths=("native",),
               want={"any": [r"host faults [01] ", r"granules on the device 0;", r"offers (\d+): \1 done on a device;", r"computations cut into pieces: 1, in 4 pieces"]},
               log_count={"any": [(r"^pa68 sched: prefetch k=\d+ base=\S+ bytes=\d+ to=host why=stream ", 8)]}),
        # where no two pieces fit (a piece too large for two), the plan of the whole finds no room: the row comes home first by
        # a prefetch and the host does the work, not by the host's faults (X177c's test of the plan's beyond)
        Config("sched: beyond the budget where no two pieces fit, the host's work", "sched", ["beyond"], tune="always,piece=384K",
               env={"PA68_VEC_MEMORY": "512K"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: case k=2 beyond$", r"^pa68 sched: home k=2 u=1$"]}, want={"any": [r"host faults 0 ", r"1 beyond the budget;"]}),
        # (the history and the advice: without the table the first pass's host faults are seen by the refresh, the site's
        # history sends the row home behind the later passes, and the advice is given to values only)
        Config("sched: rows written between, without the table", "sched", ["returns"], env={"PA68_VEC_MEMORY": "4M", "PA68_VEC_SITES": "off"},
               paths=("native",), log_want={"any": [r"^pa68 sched: refresh u=1 ", r"^pa68 sched: return k=\d+ u=1 why=history$"]}),
        Config("sched: three rows that fit", "sched", ["evict"], env={"PA68_VEC_MEMORY": "64M"}, paths=("native",),
               log_never={"any": [r"^pa68 sched: evict ", r"case k=\d+ (collect|beyond)"]}, want={"any": [r"host faults 0 "]}),
        # (the second review: N5; X177d) the table's first return sends the small row home whole, a guess made once; the next
        # returns send nothing while the host's writes fault in two passes in a row and teach the granule (three passes here:
        # taught behind the last); from then on that granule alone, every pass but the probes'
        Config("sched: rows the host writes between device uses", "sched", ["returns"], env={"PA68_VEC_MEMORY": "4M"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: return k=\d+ u=1 why=site$", r"^pa68 sched: return-none k=3 u=1 granules=5$",
                                 r"^pa68 sched: return-none k=5 u=1 granules=5$"]}, log_never={"any": [r"return k=\d+ u=2 "]},
               want={"any": [r"host faults 2 "]}),
        Config("sched: results", "sched", ["results"], env={"PA68_VEC_MEMORY": "4M"}, paths=("native",),
               log_want={"any": [r"^pa68 sched: return k=\d+ u=\d+ why=result$"]}, want={"any": [r"host faults 0 "]}),
        Config("sched: under stress", "sched", ["evict", "returns", "results"], env={"PA68_VEC_MEMORY": "768K", "PA68_GC": "stress,poison"}, paths=("native",)),
        # (4.5) tasks plan one after the other; a plan never evicts what another computation in flight holds (sched-check
        # refuses a log that evicts a pinned unit), and a working set beyond what the pins leave is the host's
        # (4.3, decision 3 of the design) a site without data placed by its history
        Config("sched: learning", "sched", ["learn"], env={"PA68_VEC_MEMORY": "4M", "PA68_VEC_SITES": "off", "PA68_GC": "stress"}, paths=("native",),
               log_want={"native": [r"blocks=1 .* -> shared why=default$", r" -> host why=history unoffered$", r"^pa68 sched: offered-on-host ",
                                    r" -> shared why=history offered on the host$"]}),
        Config("sched: tasks at once", "sched", ["twotasks"], env={"PA68_VEC_MEMORY": "768K", "PA68_WORKERS": "4"}, paths=("native",),
               want={"native": [r"offers 9: [1-9]"]}),
        Config("sched: tasks at once, 128 workers, under stress", "sched", ["twotasks"],
               env={"PA68_VEC_MEMORY": "768K", "PA68_WORKERS": "128", "PA68_GC": "stress,poison"}, paths=("native",)),
        Config("sched: the table scrambled", "exact", ALL + ["evict", "returns", "results", "hostonly"], env={"PA68_VEC_SITES": "scramble"}, paths=("native",)),
        Config("sched: no table", "exact", ALL + ["evict", "returns", "results", "hostonly"], env={"PA68_VEC_SITES": "off"}, paths=("native",)),
    ]

# (the review of X177b+c) the losses swept: (program, record, k up to, environment, offload and tuning, also without the
# sim's answers to `where`); the programs and what they show are in tests/vec/plans and tests/vec/offer
SWEEPS = [("lost_big", "sched_big", 3, {"PA68_VEC_SITES": "off"}, "always", False),
          ("lost_fresh", "sched_resident", 2, {"PA68_VEC_SITES": "off"}, "always", False),
          ("lost_advice", "sched_big", 10, {"PA68_VEC_SITES": "off", "PA68_GC": "stress"}, "always", True),
          ("lost_written", "sched_big", 9, {}, "always,return=0", True),
          ("lost_written_read", "sched_big", 9, {}, "always,return=0", True),
          ("lost", "sched", 4, {}, "always", True), ("lost_kept", "sched", 4, {}, "always", True),
          ("dropres", "sched_big", 8, {"PA68_VEC_SITES": "off"}, "always", True),                    # (the second review: N1)
          ("advkeep", "sched_big", 14, {"PA68_GC": "stress", "PA68_VEC_MEMORY": "3456K"}, "always", True),   # (N2)
          ("pieces_lost", "sched_big", 16, {"PA68_VEC_MEMORY": "1M"}, "always", True),   # (X177d: losses while pieces are in flight)
          ("pieces_lost", "pieces_m0", 8, {"PA68_VEC_MEMORY": "1M"}, "always", True),    # (the review of X177d, O1: memory of its own)
          ("pieces_beside", "sched_big", 10, {"PA68_VEC_MEMORY": "1M", "PA68_WORKERS": "4"}, "always", True),   # (O2: two tasks meet the loss)
          ("place_loss", "sched_big", 10, {"PA68_WORKERS": "4"}, "always,place_wait=200", False)]   # (X226: a row made as the loss sets the device aside)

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
    ap.add_argument("--build", required=True); ap.add_argument("--programs", default="tests/vec/offer,tests/vec/sched,tests/vec/plans,tests/vec/split,tests/vec/bodies,tests/vec/late"); ap.add_argument("--records", default="tests/vec/records")
    ap.add_argument("--flags", default="--standard rt/prelude/standard.a68"); ap.add_argument("--gnu", default="rt/prelude/ga68compat.a68")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--only", default=None, help="the configurations whose name has this text")
    ap.add_argument("--sweep", action="store_true", help="what has no fixed times twice, with loops that look cheap and with loops that look dear, and nothing else")
    a = ap.parse_args()
    if a.only and not any(a.only in c.name for c in configs()) and not any(a.only in "sweep " + s[0] for s in SWEEPS): ap.error("--only: no configuration has %r in its name (a text, no expression)" % a.only)
    s0 = os.path.abspath(a.build); records = os.path.abspath(a.records)
    where_of = {}   # (X177c) a program's directory, by its name: the names of all directories are one set
    for d in a.programs.split(","):
        for f in os.listdir(os.path.abspath(d)):
            if f.endswith(".a68"): assert f[:-4] not in where_of, "two programs named " + f; where_of[f[:-4]] = os.path.abspath(d)
    for n in ("handed", "handed_calls"): where_of[n] = os.path.abspath("tests/vec")   # (V8g: programs that every engine runs too)
    scratch = tempfile.mkdtemp(prefix="vec-check.", dir=os.environ.get("TMPDIR"))
    os.environ["XDG_CACHE_HOME"] = os.path.join(scratch, "cache")   # (whatever this tool starts writes its facts of devices there, not into the user's cache)
    check_verified(s0, records)
    names = sorted(where_of)
    exes = {}
    def compile_one(job):
        name, path, opt = job
        progs = where_of[name]; src = os.path.join(progs, name + ".a68")
        extra = open(os.path.join(progs, name + ".flags")).read().split() if os.path.exists(os.path.join(progs, name + ".flags")) else ["--vec=sim:/dev/null"] if name.startswith("handed") else []
        exe = os.path.join(scratch, f"{name}.{path}{'.opt' if opt else ''}")
        p = run_limited([os.path.join(s0, "pa68nc" if path == "native" else "pa68cc")] + a.flags.split() + ([] if "--no-gnu" in extra else ["--gnu", "--standard", a.gnu]) + [x for x in extra if x != "--no-gnu"] + (["--opt"] if opt else []) + [src, "-o", exe], 900)
        if p.returncode != 0: fail(f"{name} ({path}{' --opt' if opt else ''}): the compilation ended with {p.returncode}: {p.stderr[-300:]!r}")
        else: exes[job] = exe
    jobs = [(n, path, opt) for n in names for path in ("native", "c") for opt in (False, True)]
    if a.only:   # (what the configurations named run, no other program)
        need = {(n, path) for c in configs() if a.only in c.name for n in c.programs for path in c.paths}
        jobs = [j for j in jobs if (j[0], j[1]) in need or a.only in "sweep " + j[0]]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(compile_one, jobs))
    runs = []
    for c in configs():
        if a.only and a.only not in c.name: continue
        for n in c.programs:
            assert n in names, n
            for path in c.paths:
                for opt in (False, True): runs += [(c, n, path, opt, t) for t in times_of(c, os.path.join(where_of[n], n + ".a68"), a.sweep)]
    def run_one(r):
        c, n, path, opt, (said_of, times) = r
        exe = exes.get((n, path, opt))
        if not exe: return
        where = f"{c.name}: {n} ({path}{' --opt' if opt else ''}){said_of}"
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        run_dir = tempfile.mkdtemp(dir=scratch); log = os.path.join(run_dir, "sched.log")
        env.update({"PA68_VEC": "sim:" + record_of(records, c.record, run_dir), "PA68_VEC_TUNE": "attach=wait,offload=" + c.tune,
                    "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "2", "PA68_VEC_LOG": log, "PA68_VEC_MEMORY": "64M",
                    "PA68_DEVICES": os.path.join(s0, "pa68devices") if c.tool else "/nonexistent/pa68devices"})
        env.update(times); env.update(c.env)
        if c.says: env["PA68_VEC"] = ",".join("sim:" + p for p in told_records(os.path.join(records, c.record + ".rec"), c.says, run_dir))
        if c.quiet:
            for k in ("PA68_VEC_VERBOSE", "PA68_VEC_LOG"): env.pop(k, None)
        p = run_limited([exe], c.limit, env=env, cwd=run_dir)
        progs = where_of[n]; out = open(os.path.join(progs, n + ".out")).read()
        # (X177c) the scheduler's log, made again by the rules of tests/tools/sched-check.py; the lines a configuration names
        text = open(log, errors="replace").read() if os.path.exists(log) else ""
        try:
            if not c.quiet: sched.check_lines(text.split("\n"))
        except sched.Fail as e: fail(f"{where}: sched-check: {e}")
        for w in c.log_want.get("any", []) + c.log_want.get(path, []):
            if not re.search(w, text, re.M): fail(f"{where}: the scheduler's log has no line like {w!r}")
        for w in c.log_never.get("any", []) + c.log_never.get(path, []):
            if re.search(w, text, re.M): fail(f"{where}: the scheduler's log has a line like {w!r}")
        for w, many in c.log_count.get("any", []) + c.log_count.get(path, []):
            got = len(re.findall(w, text, re.M))
            if got != many: fail(f"{where}: the scheduler's log has {got} lines like {w!r}, not {many}")
        if c.self_test and path == "native" and not opt:
            st = io.StringIO()
            try:
                with self_test_lock, contextlib.redirect_stdout(st): bad = sched.self_test(log, c.self_test if isinstance(c.self_test, str) else None)   # (one at a time: the redirection is the process's)
            except sched.Fail: bad = 0   # (the log itself is refused: said above)
            if bad: fail(f"{where}: sched-check --self-test on its log: {st.getvalue()[-300:]!r}")
        status = int(open(os.path.join(progs, n + ".status")).read()) if os.path.exists(os.path.join(progs, n + ".status")) else 0
        diag = open(os.path.join(progs, n + ".diag")).read() if os.path.exists(os.path.join(progs, n + ".diag")) else ""
        report = "\n".join(l for l in p.stderr.splitlines() if l.startswith("pa68 vec:") or l.startswith("pa68: pool:"))   # ((V7b) and the pool's, PA68_POOL_VERBOSE)
        said = "".join(l + "\n" for l in p.stderr.splitlines() if c.quiet or (not l.startswith("pa68 vec:") and not l.startswith("pa68: vector kernels") and not l.startswith("pa68: pool:")))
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
        if c.counts is not None and path == "native":   # ((V7c, the review's F3) every loop's outcome)
            got = [l[len("pa68 vec: bodies "):] for l in report.split("\n") if l.startswith("pa68 vec: bodies ")]
            if n not in c.counts: fail(f"{where}: no line of bodies is expected for {n} (TEXT_BODIES)")
            else:
                line = line_of_bodies(c.counts[n], opt)
                if isinstance(line, Some): line = got[0] if len(got) == 1 and line.holds(got[0]) else line
                if line is not None and got != [line]: fail(f"{where}: the report's line of bodies is {got!r}, not {line!r}")
            for w in HANDED_SAID.get(n, ([], []))[bool(opt)]:
                if not re.search(w, report, re.M): fail(f"{where}: the report has no line like {w!r}:\n{report}")
        for m in re.findall(r"modelled time ([0-9.e+-]+) s", report):   # (a launch run from a record that is no launch: F1)
            if float(m) > 100: fail(f"{where}: the device's modelled time is {m} s")
        on = [int(x) for x in re.findall(r"granules on the device (\d+)", report)]
        away = re.search(r"granules that lie on a device \(the word asked before a C function\): (-?\d+)", report)
        if away and int(away.group(1)) != sum(on) and "a launch of a body was still running at the report" not in report:
            fail(f"{where}: {away.group(1)} granules away by the word, {sum(on)} by the devices")
        shutil.rmtree(run_dir, ignore_errors=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(run_one, runs))
    # (the review of X177b+c, F1 to F3: 4.9) a loss at the k-th move and at the k-th launch, the sim exact (sim.lost_exact =
    # yes: the truth) against the scheduler's belief (= no), with the sim's answers to `where` (the same status and output)
    # and, where the case asks it, without them (sim.where = no: the belief alone, which never goes on where the truth
    # ends the run); every log through sched-check, which judges the belief by what the loss took where the sim answered
    sweep_runs = []
    for prog, rec, kmax, env_s, tune, bare in SWEEPS:
        if a.sweep or a.only and a.only not in "sweep " + prog: continue
        for kind in ("lost_at_move", "lost_at"):
            for k in range(1, kmax + 1):
                for where in ((1, 0) if bare else (1,)): sweep_runs.append((prog, rec, kind, k, env_s, tune, where))
    def sweep_one(r):
        prog, rec, kind, k, env_s, tune, where = r
        exe = exes.get((prog, "native", False))
        if not exe: return
        got = {}
        for exact in ("yes", "no"):
            run_dir = tempfile.mkdtemp(dir=scratch); log = os.path.join(run_dir, "sched.log")
            text = open(os.path.join(records, rec + ".rec")).read()
            text = text.replace("[host]", "sim.%s = %d\nsim.lost_exact = %s\n%s[host]" % (kind, k, exact, "" if where else "sim.where = no\n"), 1)
            rp = os.path.join(run_dir, "sweep.rec"); open(rp, "w").write(text)
            env = {k2: v for k2, v in os.environ.items() if not k2.startswith("PA68_")}
            env.update({"PA68_VEC": "sim:" + rp, "PA68_VEC_TUNE": "attach=wait,offload=" + tune, "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "2",
                        "PA68_VEC_LOG": log, "PA68_VEC_MEMORY": "64M", "PA68_DEVICES": os.path.join(s0, "pa68devices")})
            env.update(env_s)
            p = run_limited([exe], 300, env=env, cwd=run_dir)
            got[exact] = (p.returncode, p.stdout)
            where_s = "sweep %s %s=%d exact=%s%s" % (prog, kind, k, exact, "" if where else " sim.where=no")
            ltext = open(log, errors="replace").read() if os.path.exists(log) else ""
            try: sched.check_lines(ltext.split("\n"))
            except sched.Fail as e: fail("%s: sched-check: %s" % (where_s, e))
            shutil.rmtree(run_dir, ignore_errors=True)
        # with the sim's answers the belief is the truth; without them (the host's faults unseen) it may end a run the truth lets
        # go on (it is conservative), never the other way: a run that goes on where the truth ends it would have lost values
        ok = got["yes"] == got["no"] if where else (got["no"] == got["yes"] or (got["no"][0] == LOST[0] and got["yes"][0] != LOST[0]))
        if not ok:
            fail("sweep %s %s=%d%s: the exact sim %s %r, the belief %s %r" % (prog, kind, k, "" if where else " sim.where=no", got["yes"][0], got["yes"][1][:80], got["no"][0], got["no"][1][:80]))
    with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(sweep_one, sweep_runs))
    shutil.rmtree(scratch, ignore_errors=True)
    if failures:
        print("\n".join(sorted(failures))); print(f"vec: {len(failures)} failures"); return 1
    if a.sweep: print(f"vec: --sweep: {len(runs)} runs of what has no fixed times: every verdict the same"); return 0
    print(f"vec: the formats of {len(VERIFIED)} records verified as they behave; {len(names)} programs, {len(runs)} runs natively and through C, "
          f"with and without --opt, under {len(configs())} configurations: every output the host's, the work where the records and the tuning say")
    return 0

if __name__ == "__main__":
    sys.exit(main())
