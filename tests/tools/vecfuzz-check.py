#!/usr/bin/env python3
"""vecfuzz-check.py: generated programs whose DPAR FOR bodies run on devices (a68gen.py --profile vec), every configuration
held to the reference interpreter, and the path of every body shown.

Each program (vecgen.py; seed * 1000 + k) runs on the reference interpreter, which is the authority; compiled natively,
with and without --opt, it runs without a device and on simulated devices, on the stand-ins for the drivers of CUDA (memory
shared with the driver, and copies) and OpenCL, with 1, 4 and more workers, with offload=always and by the model's own
choice; some go through C.  What is compared: the status, the standard output (every element of every result counts in it by
its bits, a value that is no number too) and every line of the standard error.

What a run says.  PA68_VEC_VERBOSE=1 makes it write a report; every line of it must be one of EXPECTED, with the counts of
what was refused or failed at nought.  (Late counts the looks at a launch that found it running still, one every twentieth of
a second: a busy machine moves it, and a launch that is given up has its outcome and a line of its own.)  Any other line on the
standard error is compared with the interpreter's, so a line nobody expects is a disagreement, whichever part wrote it; the
compilers write none.

The path.  The report says what became of every body that asked for a device: done on it, done but for the iterations it marked,
given back by the flag (more of them than a launch has room for), kept on the host and why.  It is held to four rules.
  - The names: a configuration has a list of what may become of a body there (MAY); any other name is told.
  - The program's text (NOTE): which loops the compiler must call eligible, which not and why not (pa68ir --vec-bodies, with
    and without --opt, held to the checks and to the formats a body computes in); how often a loop runs that must ask for a
    device; where the rows lie that its body reads.  Every such loop without a row on the stack must be done, marked or flagged
    by a device that takes a text, in place or by copies; by one that runs the host's code, every such loop whose rows are VEC storage.
  - The marks and the flag: without a failing iteration only a loop in which a value may arise that is no number is marked; and on the
    simulated device that enters the host's code a loop is whose result holds one behind the first element (the line of the
    result that begins with ~ says how many; a device's text raises the flag where it makes one, not where it copies one).
  - The configurations that offer every body to a device that takes a text count the same outcomes in a run of the same executable,
    whether its memory is shared or its own.  One that runs the host's code leaves no fewer rows unreached, and has the same outcomes otherwise.
A driver counts a launch for every body that reached it, and where every operation is offered the library's are all done on
the device.
A body goes to no device without a format it needs, nor by the model's choice to one that is slower than the host, nor under
offload=never, nor to a device that runs no bodies.

The batch.  The classes of shapes that occurred are counted (--shapes prints them); a class or an outcome that a batch of
this size has with certainty and that did not occur fails the run, as a disagreement does (programs of size 12 and more:
smaller ones are too short for the counts, and the run says so).  With --every-check the batch must have a failure of every
check found on a device, a bound of a dimension that a row lacks among them, whatever its count: its seed was chosen so (make
check-vecfuzz).  Found is a failure alone in its
program, under the real check: nothing else can have raised the flag there.

A disagreement is kept in --out with every configuration's output and the command line that repeats it.  --reduce makes the
first three of them smaller while the same configuration differs in the same way and, where the bodies reached the device,
at least one of them still does (else it says that the difference had no device's path from the start).

The stand-ins.  No program computes on a device of the machine: every environment is made for the stand-ins, whose files are
looked at and loaded before the batch, and hides the machine's devices from its drivers; every configuration is asked once
which device it has; and a run that attached another device than its own, or none, ends the whole batch.  (Where a stand-in's
file is lost while the batch runs, the programs then at work load the machine's library, which shows them no device.)

--device cuda,cuda:copies,opencl runs programs on the machine's own devices, and that is the one exception.  It begins when the whole
batch is done and nothing in it disagreed; a program goes on only where the interpreter, the host and all three stand-ins
agreed on its text, and only one that ends: what keeps a failing program inside its buffers there is the kernels' own test
and nothing else.  (--failing-on-device lets those on whose stand-in raised the flag.)  The programs go one at a time; the first
disagreement, or a new line of the graphics driver in the kernel's log, ends it.  A disagreement there is told as the
device's, its program is kept, and it is never reduced: a cut text has been seen by no stand-in.

--also runs every program of the batch on the configurations it names besides its own.

--targets reads what make would run for a check and a nightly: none of it may name a device of the machine.

--first ends the run at the first disagreement and says how many programs it took.

Usage: vecfuzz-check.py --build DIR [--seed N] [--count N] [--size N] [--jobs N] [--timeout S] [--out DIR] [--reduce]
         [--configs NAME,...] [--also NAME,...] [--all-configs] [--device KIND,...] [--failing-on-device] [--shapes] [--every-check] [--first]
         [--only K] [--file FILE...] [--list] [--targets]"""
import argparse, collections, os, re, shutil, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
import limited   # (the watcher on the memory in use of the programs this tool starts)
threading.stack_size(16 << 20)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vecgen

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RECORDS = os.path.join(HERE, "tests", "vec", "records")
NOW = "attach=wait,offload=always"
ALL = NOW + ",min_shared=0"
# the configurations: the executable (plain, opt: a letter chosen by the seed where it is None), the device, the settings
CONFIGS = {
    "host": ("plain", "none", {}), "host opt": ("opt", "none", {}),
    "sim": (None, "sim:body", {"PA68_VEC_TUNE": ALL}),
    "sim strict": (None, "sim:body_strict", {"PA68_VEC_TUNE": ALL, "PA68_VEC_SITES": "off"}), "sim strict copies": (None, "sim:body_strict:M0", {"PA68_VEC_TUNE": NOW}),
    "sim openclc": (None, "sim:body_oclc", {"PA68_VEC_TUNE": ALL}), "sim openclc copies": (None, "sim:body_oclc_copies", {"PA68_VEC_TUNE": NOW}),
    "cuda": (None, "cuda", {"PA68_VEC_TUNE": ALL}), "cuda copies": (None, "cuda:copies", {"PA68_VEC_TUNE": NOW}), "opencl": (None, "opencl", {"PA68_VEC_TUNE": NOW}),
    "sim small on the heap": (None, "sim:body_strict", {"PA68_VEC_TUNE": NOW}), "cuda small on the heap": (None, "cuda", {"PA68_VEC_TUNE": NOW}),
    "sim by the model": (None, "sim:body", {"PA68_VEC_TUNE": "attach=wait,offload=model,margin=1e-9,min_shared=0"}),
    "sim slow by the model": (None, "sim:body_slow", {"PA68_VEC_TUNE": "attach=wait,offload=model,min_shared=0"}),
    "sim never": (None, "sim:body", {"PA68_VEC_TUNE": "attach=wait,offload=never,min_shared=0"}),
    "cuda by the model": (None, "cuda:copies", {"PA68_VEC_TUNE": "attach=wait,offload=model"}),
    "sim collecting": (None, "sim:body_strict", {"PA68_VEC_TUNE": ALL, "PA68_GC": "stress,poison"}),
    "sim's host entry collecting": (None, "sim:body", {"PA68_VEC_TUNE": ALL, "PA68_GC": "stress,poison"}),
    "cuda collecting": (None, "cuda:copies", {"PA68_VEC_TUNE": NOW, "PA68_GC": "stress,poison"}),
    "sim many workers": (None, "sim:body_strict:M0", {"PA68_VEC_TUNE": NOW, "PA68_WORKERS": "128"}),
    "cuda many workers": (None, "cuda", {"PA68_VEC_TUNE": ALL, "PA68_WORKERS": "128", "PA68_VEC_SITES": "off"}),
    "sim without binary64": (None, "sim:body_b32", {"PA68_VEC_TUNE": ALL}),
    "sim without bodies": (None, "sim:body_none", {"PA68_VEC_TUNE": ALL}),
    # (V9a) two devices of CUDA's driver, a context each, as on Windows: memory of their own alone
    "cuda two": (None, "cuda", {"PA68_VEC_TUNE": NOW, "PA68_FAKE_DRIVER": "windows,two_devices", "PA68_WORKERS": "16"}),
    # (V9a) two devices: of one speed, with memory of their own; the second faster and by the model; many workers beside each other on both
    "sim two": (None, "sim:body_two", {"PA68_VEC_TUNE": ALL}), "sim two copies": (None, "sim:body_two:M0", {"PA68_VEC_TUNE": NOW, "PA68_WORKERS": "16"}),
    # (V9b) every loop divided among all that take it: three unlike devices, the third without binary64; two of CUDA's
    "sim three divided": (None, "sim:body_three", {"PA68_VEC_TUNE": NOW + ",loops=divided", "PA68_WORKERS": "4"}),
    "cuda two divided": (None, "cuda:copies", {"PA68_VEC_TUNE": NOW + ",loops=divided", "PA68_FAKE_DRIVER": "two_devices", "PA68_WORKERS": "4"}),
    "sim two by the model": (None, "sim:body_two_slow", {"PA68_VEC_TUNE": "attach=wait,offload=model,margin=1e-9,min_shared=0"}),
    "sim two collecting": (None, "sim:body_two", {"PA68_VEC_TUNE": NOW, "PA68_GC": "stress,poison", "PA68_WORKERS": "16"}),
    "C": ("C", None, {}),
}
# (V11) the word `verify': with right devices no run finds a difference, and one that does is a finding of its own; loops in shared memory and by copies, divided, collecting, on many workers
VERIFIED = ("cuda verified", "sim three verified", "opencl verified", "sim collecting verified", "cuda copies verified", "sim many workers verified")
CONFIGS.update({n: CONFIGS[of] for n, of in zip(VERIFIED, ("cuda", "sim three divided", "opencl", "sim collecting", "cuda copies", "sim many workers"))})
LAST = re.compile(r"^pa68 vec: verify: (\d+) computations? compared, (\d+) different$", re.M)
OWN = ("cuda copies", "opencl", "sim strict copies", "sim openclc copies", "cuda collecting", "sim many workers", "sim two copies", "cuda two")   # the device's own memory, every loop offered
SHARED = ("sim strict", "cuda many workers")   # the host's memory shared, every loop offered, and every row of a vector generator in it (no table of sites that says otherwise)
TABLED = ("cuda", "sim openclc", "sim collecting", "sim two", "sim", "sim's host entry collecting")   # as these, with the table of sites: where it sees every reader of every row
GROUPS = (OWN, SHARED, TABLED)   # (of a program the members of a group run the same executable)
COPYING = ("cuda", "sim openclc", "sim collecting", "sim strict", "cuda many workers", "sim two", "sim small on the heap", "cuda small on the heap", "sim two collecting")   # (V9a) shared memory, and copies of what does not lie there
PARTED = ("sim three divided", "cuda two divided")   # (V9b) every loop divided: it reaches the devices all the same; more marks have room, a launch's in every part, so that fewer loops are given back whole
HOSTED = ("sim", "sim's host entry collecting")   # whose device runs the loop's code of the host: a value that is no number comes out with the host's bits and raises no flag
HOST_FORM = HOSTED + ("sim by the model", "sim slow by the model", "sim without binary64")   # (V8g) such a device takes no loop whose text is put together for a launch: `parts' in a body's needs, or `a part' where one of the optimiser's copies is such
EXTRA = ["sim by the model", "sim many workers", "cuda small on the heap", "sim's host entry collecting", "C", "cuda by the model", "sim without bodies", "cuda many workers",
         "sim small on the heap", "cuda collecting", "sim slow by the model", "sim collecting", "C", "sim without binary64", "sim never", "sim many workers",
         "sim two", "sim two copies", "cuda two", "sim two collecting", "sim two by the model", "sim two", "sim three divided", "cuda two divided"]
WORKERS = ["1", "4", "16"]
REPORT = re.compile(r"^pa68 vec: bodies (\d+): (.*)$", re.M)
DIVIDED = re.compile(r"^pa68 vec:   loops divided among devices (\d+), into (\d+) parts$", re.M)
ATTACHED = re.compile(r'^pa68 vec: device (\S+) \d+ "(.*)" \([^()]*\): (attached|set aside)', re.M)
VERDICT = re.compile(r"^body routine \d+ at (\d+):(\d+): (eligible|not eligible: (.*?))(?: \(instruction \d+\))?$", re.M)
# { loop K: eligible, or kept for what it calls, how often it runs, the storage of its rows } or { loop K: no, why }: the groups k, what, most, runs, rows, free
NOTE = re.compile(r"\{ loop (?P<k>\d+): (?P<what>eligible|kept|no(?:, [^}]*?)?)(?:, (?P<most>at most )?(?P<runs>\d+) runs; rows: (?P<rows>VEC|HEAP|LOC)(?P<free>; may leave the numbers)?(?P<fails>; fails)?)? \}")
HANDED = re.compile(r"^pa68 vec: loops with routines: texts put together (\d+); loops the host kept for what they were handed (\d+)$", re.M); LOCK = threading.Lock()   # (V8g)
OFFERS = re.compile(r"^pa68 vec: offers \d+: (.*)$", re.M)
LAUNCHES = re.compile(r"^pa68 vec:   (?:cuda|opencl): bodies' programs built .*; body launches (\d+)$", re.M)
FORMATS = re.compile(r"^  (?:needs (?P<needs>.*?); checks (?P<checks>.*)|profile: .*?binary64 (?P<b64>\d+), binary32 (?P<b32>\d+),)", re.M)
DONE, MARK, FLAG, UNREACHED, INEXACT = "done on a device", "done but for marked iterations", "given back by the flag", "a row no device reaches", "no device does it exactly"
NOTEXT = "no device takes its text"
MORE, MODEL, NEVER = "more captures than a launch takes", "the model chose the host", "offload=never"
BUSY, UNKNOWN = "a text not loaded on a busy device", "a rate not known"
# what may become of a body: under offload=always it stays on the host for a row on the stack or too many captures alone.  The model of a
# device that is measured when the program starts can lack a rate, and waits for a text's load no longer than the host would take: both on a busy machine
STAYS = (DONE, MARK, FLAG, UNREACHED, MORE)
MAY = {"sim without binary64": STAYS + (INEXACT,), "sim slow by the model": (UNREACHED, MORE, MODEL), "sim two by the model": STAYS + (MODEL,), "cuda by the model": STAYS + (MODEL, BUSY, UNKNOWN), "sim never": (NEVER,), "sim without bodies": ()}
LACKS = {"sim without binary64": "binary64"}
# what the optimiser may take out of a body: a routine put in place, a slot replaced by its value, a variable's first value written where it is declared
CLEARED = ("a call of a routine", "a load of a frame further out", "a value kept in a slot that a device does not hold", "a value of a mode no device holds",
           "a variable or a slot of the body read where a path has not written it")
SEEN, KEPT = collections.Counter(), collections.Counter()


def expected(templates):
    """one expression for the lines of a report: # a number, @ a word, * a list of ESCAPES, {a|b} one of the texts, {a} it or nothing"""
    def one(t):
        out = []
        for part in re.findall(r"\{[^}]*\}|[#@*]|[^{#@*]+", t):
            if part == "#": out.append(r"-?\d[\d.e+-]*")
            elif part == "@": out.append(r"\S+")
            elif part == "*": out.append("(?:%s)(?:, (?:%s))*" % (ESCAPES, ESCAPES))
            elif part[0] == "{": alts = part[1:-1].split("|"); out.append("(?:%s)%s" % ("|".join(one(z) for z in alts), "" if len(alts) > 1 else "?"))
            else: out.append(re.escape(part))
        return "".join(out)
    return re.compile("(?:%s)$" % "|".join(one(t) for t in templates.strip().split("\n")))


ESCAPES = "stored|an unknown routine|C|yielded|an unknown use|code compiled apart"
EXPECTED = expected("""
pa68: vector kernels (form @): # taken, # declined
pa68 vec: nothing attached (no list, or the list none)
pa68 vec: verify: # computation{s} compared, # different
pa68 vec: the list @ (from PA68_VEC)
pa68 vec: device {sim|cuda|opencl} # "{sim body|sim body strict|sim body openclc|sim body openclc copies|sim body, slow integers|sim body without binary64|sim no bodies|sim two, the first|sim two, the second|sim three, the first|sim three, the second|sim three, the third|a fake CUDA device|a fake OpenCL device}" (gpu, uuid @, by @): attached
pa68 vec:   facts: verified now, not kept (PA68_VEC_CACHE=off)
pa68 vec:   memory: # bytes, # free; kinds announced @, usable @; fresh shared memory zero: {yes|not known (filled)}; unified: no
pa68 vec:   budget # (64M, from PA68_VEC_MEMORY), {shared domain #|shared domain #, takes VEC storage|no shared memory verified|no shared memory: the list asks for copies}
pa68 vec:   cuda: PTX loaded in # ms; launches # (# with an element it would not give), copies #, refused 0, failed 0, late #; managed arenas #, given back #
pa68 vec:   {cuda|opencl}: bodies' programs built # in # ms, refused 0, refused for want of memory 0, not loaded on a busy device #; body launches #
pa68 vec:   opencl: program built in # ms; launches # (# with an element it would not give), copies #, refused 0, failed 0, late #
pa68 vec:   sim: shared arenas mapped #, given back #, # bytes mapped; fills # (# granules home for them), discards #
pa68 vec:   sim: moves to the device # (# bytes), home #, host faults # (# bytes home); granules on the device #; buffers #, copies #
pa68 vec:   sim: launches # (# with an element it would not give), modelled time # s
pa68 vec:   sim: bodies' texts compiled #, refused 0, refused for want of memory 0
pa68 vec:   sim: memory of its own in use at the report: 0 bytes
pa68 vec:   sim: prefetches # in, # home; launches' faults #; its own evictions # (# bytes); read copies #, dropped by host writes #; mapped reads # bytes; engines # s moving, # s computing; the host's faults # s
pa68 vec: granules that lie on a device (the word asked before a C function): #
pa68 vec: not adopted: no vector generator ran while the devices were attached
pa68 vec: offers #:{ # done on a device;}{ # no operand in VEC storage;}{ # offload=never;}{ # no device does it exactly;}{ # a rate not known;}{ # the model chose the host;}{ # an element the device would not give;}
pa68 vec:   done on device {sim|cuda|opencl} #: #
pa68 vec:   iterations of bodies on a device #, given back by it to the host #; results made in shared memory #, rows of the host's given for a launch given up or lost 0; loops noted # (one a size), their next results on the heap #, sides tried again #, turns elsewhere for want of a text #; collections beside the build of a text #
pa68 vec:   loops divided among devices #, into # parts
pa68 vec: loops with routines: texts put together #; loops the host kept for what they were handed #
pa68 vec:   the loop at @ calls the routine {@ }at @: it calls itself (#)
pa68 vec: scheduler: units # (at most #), listed at most #, steps # (the treap #, the lists #, granules #, the dead #)
pa68 vec: collections while an offer waited: #; asked for by a domain over its budgets: #
pa68 vec: the offer's settings: offload={model|always|never}, margin #, launch_limit # s, the host's rates not known
pa68 vec: the offer's settings: offload={model|always|never}, margin #, launch_limit # s, the host's rates from the record's [host] section
pa68 vec: site # at @: # blocks, # bytes in {the host's memory|shared memory}
pa68 vec: sites not counted: # blocks, # bytes in {the host's memory|shared memory}
pa68 vec: site # at @: consumers #, host writes {KNOWN}, host reads {KNOWN}, escapes {none|unknown|*}
pa68 vec:   consumer {body|offer real op #|offer int op #|offer widen op #|offer entier op #} at @: loop depth #, in loops with the generator #
""".replace("KNOWN", "unknown|none|only before the first consumer|after a consumer"))
MEASURED = re.compile(r"pa68 vec: the offer's settings: offload=(?:model|always), margin \S+, launch_limit \S+ s, the host's rates measured now \(.*\)$")   # (the processor's name; V9a: always, too, where a device's system ends long kernels)


def configurations(seed):
    """the configurations a program runs on: every kind of device text and memory, the executables and the others in turn"""
    names = ["host", "host opt", ("sim", "sim openclc")[seed // 2 % 2], ("sim strict", "sim strict copies", "sim openclc copies")[seed % 3], "cuda", "cuda copies", "opencl", EXTRA[seed % len(EXTRA)]]
    if names[-1] == "cuda many workers" and "sim strict" not in names: names.append("sim strict")   # (another of its group, to be compared with)
    names.append(VERIFIED[seed // 3 % len(VERIFIED)])   # (V11)
    return names


def executable(name, seed):
    """plain or opt, where the configuration leaves it open: a group's members run the same one, the groups take turns"""
    if CONFIGS[name][0]: return CONFIGS[name][0]
    k = next((q for q, g in enumerate(GROUPS) if name in g), len(GROUPS) + sorted(CONFIGS).index(name))
    return "opt" if (seed + seed // 7 + k) % 2 else "plain"


# the machine's own drivers show no device to a program under these (and an empty directory of OpenCL's vendors): without them a
# run that did not find a stand-in would load the machine's driver and compute on its card, unseen
AWAY = {"CUDA_VISIBLE_DEVICES": "-1"}
STANDS = {"cuda": ("libcuda.so.1", "a fake CUDA device"), "opencl": ("libOpenCL.so.1", "a fake OpenCL device")}
REAL_CHECKED = re.compile(r"^PR check [a-z,]*real", re.M)


class Strayed(Exception): pass


class Judge:
    def __init__(self, a, work):
        self.a, self.work = a, work; self.build = os.path.abspath(a.build); self.s0 = os.path.join(self.build, "stage0"); self.flakes = []; self.lock = threading.Lock()
        self.records = {}; self.known = {}; self.needs = {}   # (the name of each configuration's device; of a program, by its directory, plain and optimised: the formats a body needs, by its line)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_") or k in ("PA68_PREREQ", "PA68_STACK_KB", "PA68_CHECK_MEM_GIB", "PA68_CHECK_RESERVE_GIB")}
        env.pop("LD_LIBRARY_PATH", None); env.pop("LD_PRELOAD", None)
        env.update({"PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "1", "PA68_VEC_CACHE": "off", "PA68_VEC_MEMORY": "64M", "PA68_DEVICES": os.path.join(self.s0, "pa68devices"),
                    "PA68_VEC_VERBOSE": "1", "XDG_CACHE_HOME": os.path.join(work, "cache"),
                    "PA68_HOST_QUIET": "1000000"})   # (X272: the host's rates are kept whatever runs beside the check, and the measuring child has nothing to say)
        env.update(AWAY); os.makedirs(os.path.join(work, "no_vendors")); env["OCL_ICD_VENDORS"] = os.path.join(work, "no_vendors"); self.env = env

    def record(self, name):
        """the path of a record of a simulated device; NAME:M0 is that device with memory of its own alone"""
        with self.lock:
            if name not in self.records:
                base, _, kinds = name.partition(":"); path = os.path.join(RECORDS, base + ".rec")
                if kinds:
                    with open(path) as f: text = f.read()
                    changed = re.sub(r"^memory\.kinds = .*$", "memory.kinds = " + kinds, text, flags=re.M)
                    if changed == text: sys.exit("vecfuzz: no memory.kinds to change in " + path)
                    path = os.path.join(self.work, base + "_" + kinds + ".rec")
                    with open(path, "w") as f: f.write(changed)
                self.records[name] = path
            return self.records[name]

    def run(self, cmd, cwd, env, limit=None):
        """(status, stdout, stderr); a tool that crashed on itself is run once more, and counted"""
        for turn in (0, 1):
            p = limited.run_limited(cmd, limit or self.a.timeout, cwd=cwd, env=env)
            if turn or not limited.tool_crashed(p.stderr, p.returncode): break
            with self.lock: self.flakes.append("%s: %s" % (" ".join(cmd)[:160], (p.stderr.strip().split("\n") or [""])[0][:120]))
        return p.returncode, p.stdout, p.stderr

    def compile(self, src, how, flags, cwd, env, beside=None):
        """the executable, or none and why; what a compiler says beside one.  beside: the checks of the module compiled apart (X310), whose text lies in a directory of its own, so that its interface is found"""
        exe = os.path.join(cwd, "p_" + how); cmd = [os.path.join(self.s0, "pa68cc" if how == "C" else "pa68nc")] + (["--vec=sim:/dev/null"] if how != "C" else []) + (["--opt"] if how == "opt" else []) + flags; said = ""
        for x in [[src, "-o", exe]] if beside is None else [["-c", "--check=" + beside, os.path.join(cwd, "apart", "apartly.a68"), "-o", os.path.join(cwd, "apartly.o")], ["-c", "-I", cwd, src, "-o", exe + ".o"], [exe + ".o", os.path.join(cwd, "apartly.o"), "-o", exe]]:
            st, out, err = self.run(cmd + x, cwd, env, 600); said = (said + err + out).strip()[:300]
            if st != 0: return None, "status %s: %s" % (st, said)
        return exe, said

    def written(self, text, src, flags, cwd, env):
        """the program's text in its file, and where it has one the module's in its own, compiled so that the interpreter finds the interface: the module's checks or None, and what is wrong"""
        own, module, checks = vecgen.parts(text)
        with open(src, "w") as f: f.write(own)
        if module is None: return None, None
        os.makedirs(os.path.join(cwd, "apart"), exist_ok=True)
        with open(os.path.join(cwd, "apart", "apartly.a68"), "w") as f: f.write(module)
        st, out, err = self.run([os.path.join(self.s0, "pa68nc"), "--vec=sim:/dev/null"] + flags + ["-c", "--check=" + checks, os.path.join(cwd, "apart", "apartly.a68"), "-o", os.path.join(cwd, "apartly.o")], cwd, env, 600)
        return checks, None if st == 0 and not (err + out).strip() else "the module: status %s: %s" % (st, (err + out).strip()[:300])

    def settings(self, name, seed):
        _, device, extra = CONFIGS[name]; e = {"PA68_WORKERS": WORKERS[(seed + len(name)) % 3]}
        if device: e["PA68_VEC"] = "sim:" + self.record(device[4:]) if device.startswith("sim:") else device
        kind = (device or "").split(":")[0]
        if kind in STANDS: e["LD_LIBRARY_PATH"] = self.stand(kind)
        e.update(extra)
        if name in VERIFIED: e["PA68_VEC"] += ",verify"   # (V11)
        return e

    # ---- the stand-ins ----
    def stand(self, kind): return os.path.join(self.build, "rt", "fake", kind)

    def stand_ins(self):
        """what is wrong with the files that stand for the drivers: one that the loader passes over leaves the way to the machine's own"""
        with open(os.path.join(self.s0, "pa68devices"), "rb") as f: own = f.read(20)
        for kind, (name, _) in STANDS.items():
            path = os.path.join(self.stand(kind), name)
            if not os.path.exists(path): return "no stand-in for the driver of %s in %s (make check-vec makes it)" % (kind, self.stand(kind))
            try:
                with open(path, "rb") as f: head = f.read(20)
            except OSError as x: return "the stand-in for the driver of %s cannot be read: %s" % (kind, x)
            if len(head) < 20 or head[:6] != own[:6] or head[16:18] != b"\x03\x00" or head[18:20] != own[18:20]: return "the stand-in for the driver of %s is no library of this build's machine: %s" % (kind, path)
            st, out, err = self.run([sys.executable, "-I", "-c", "import ctypes, sys; ctypes.CDLL(sys.argv[1])", path], self.work, self.env, 60)
            if st != 0: return "the stand-in for the driver of %s does not load: %s" % (kind, (err.strip().split("\n") or [""])[-1][:200])
        return None

    def held(self, name, env):
        """the environment of a configuration, once it is seen that it can lead to no driver of the machine"""
        kind = env.get("PA68_VEC", "none").split(",")[0].split(":")[0]; vendors = env.get("OCL_ICD_VENDORS")
        if any(env.get(k) != v for k, v in AWAY.items()) or vendors != self.env["OCL_ICD_VENDORS"] or os.listdir(vendors): raise Strayed("%s: the machine's own devices are not hidden from it" % name)
        if kind not in ("none", "sim") and (kind not in STANDS or env.get("LD_LIBRARY_PATH") != self.stand(kind)): raise Strayed("%s: no path to the stand-in for its driver" % name)
        return env

    def ask(self, names):
        """every configuration is asked once which device it has"""
        def one(n):
            e = self.held(n, {**self.env, **self.settings(n, 0)}); spec = e.get("PA68_VEC", "none").split(",")[0]
            if spec == "none": return n, None, None
            if spec.startswith("sim:"):
                with open(spec[4:]) as f: want = [x.strip() for x in re.findall(r"^name = (.*)$", f.read(), re.M)]
            else: want = [STANDS[spec.split(":")[0]][1]] * (2 if "two_devices" in CONFIGS[n][2].get("PA68_FAKE_DRIVER", "") else 1)
            st, out, err = self.run([os.path.join(self.s0, "pa68devices"), spec], self.work, e, 120)
            return n, want, re.findall(r"^name = (.*?) \[asked\]$", out, re.M) or (err.strip().split("\n") or [""])[-1][:160] or "status %s" % st
        with ThreadPoolExecutor(8) as pool: answers = list(pool.map(one, names))
        for n, want, found in answers:
            if want is not None and found != want: raise Strayed("%s has not its device `%s': %s" % (n, want, found))
            self.known[n] = want

    def on_a_device(self, n, exe, cwd, env):
        """a run of a configuration; one that attached another device than its own, or none, ends the batch"""
        r = self.run([exe], cwd, self.held(n, env)); want = self.known.get(n)
        if want and "pa68 vec: the list " in r[2]:   # (without a report the run died or was ended: its status is compared)
            found = [name for _, name, _ in ATTACHED.findall(r[2])]
            if found != want: raise Strayed("%s ran without its device `%s': %s" % (n, want, found or "none was attached"))
        return r

    # ---- a program ----
    def program(self, text, seed, names, cwd, bodies=True):
        """one program on its configurations: {name: (status, stdout, stderr)}, what is wrong, the outcomes of the bodies, the executables.
        Every run made here is on the host or on a stand-in."""
        os.makedirs(cwd, exist_ok=True); src = os.path.join(cwd, "p.a68")
        first = text.split("\n", 1)[0]; m = re.search(r"flags:([^;]*);", first); flags = m.group(1).split() if m else []
        env = dict(self.env); env["TMPDIR"] = cwd; wrong, results, paths = [], {}, {}
        beside, why = self.written(text, src, flags, cwd, env)
        if why: wrong.append(("compile plain", "compile", why))
        results["interpreter"] = self.run([os.path.join(self.s0, "pa68run")] + flags + [src], cwd, env, 600)
        exes = {}
        for how in sorted({executable(n, seed) for n in names} | ({"plain"} if any(executable(n, seed) != "C" for n in names) else set())):
            exe, said = self.compile(src, how, flags, cwd, env, beside)
            if exe: exes[how] = exe
            if said: wrong.append(("compile " + how, "says" if exe else "compile", said))
        for n in names:
            how = executable(n, seed)
            if how not in exes: continue
            r = results[n] = self.on_a_device(n, exes[how], cwd, {**env, **self.settings(n, seed)})
            if self.known.get(n):
                m = REPORT.search(r[2]); paths[n] = (int(m.group(1)), outcomes(m.group(2))) if m else (0, {})   # (a report without the line: no loop asked for a device)
                if "pa68 vec: the list " not in r[2] and r[0] == results["interpreter"][0]: wrong.append((n, "path", "the run wrote no report"))
                wrong += [(n, "path", words) for words in launched(n, r[2], results["interpreter"][1], paths[n]) if r[0] == results["interpreter"][0]]
                if n in VERIFIED: wrong += [(n, "verify", words) for words in verified(r[2], r[0], paths[n])]   # (V11)
                if UNKNOWN not in MAY.get(n, ()) and re.search("^pa68 vec: offers .* a rate not known;", r[2], re.M): wrong.append((n, "path", "an operation for which a rate is not known"))
        wrong += self.compared(results) + promised(text, *results["interpreter"][::2]) + apart(text, *results["interpreter"][:2], paths, seed)
        if bodies: wrong += self.notes(text, src, flags, cwd, env); wrong += asked(text, results, paths, {n: self.needs[cwd].get(executable(n, seed) == "opt", {}) for n in paths}); del self.needs[cwd]
        return results, wrong, paths, exes

    def compared(self, results):
        """what differs from the interpreter: (configuration, kind, words)"""
        wrong = []; ref = results["interpreter"]; says = told(ref[2])
        if ref[0] not in (0, 1): wrong.append(("interpreter", "status", "status %s: %s" % (ref[0], " | ".join(says)[:200])))
        elif ref[0] == 0 and says or ref[0] == 1 and not (says and re.match(r"\S*(p|apartly)\.a68:\d+:\d+: error F-", says[0])): wrong.append(("interpreter", "says", "%r with status %d" % (says[:2], ref[0])))
        for n, (st, out, err) in results.items():
            if n == "interpreter": continue
            for l in err.split("\n"):
                if "STRICT" in l or "runtime error" in l: wrong.append((n, "strict", l[:200])); break
            if st != ref[0]: wrong.append((n, "status", "status %s, the interpreter's %s: %s" % (st, ref[0], " | ".join(told(err))[:200])))
            elif out != ref[1]: wrong.append((n, "output", first_difference(out.split("\n"), ref[1].split("\n"), "the interpreter's")))
            elif told(err) != says: wrong.append((n, "says", first_difference(told(err), says, "the interpreter")))
        return wrong

    def notes(self, text, src, flags, cwd, env):
        """the compiler's verdict on every body against the note behind the loop's head"""
        wrong = []; want = {}; self.needs[cwd] = {}; m = re.match(r".*\nPR check none,?(.*) PR\n", text); checks = m and ", ".join(m.group(1).split(",")) or "nothing"; beside = vecgen.parts(text)[2]; mixed = 0   # (X310) mixed: the line of the body that has operations of the module, once they are put in place: the last one
        for k, l in enumerate(text.split("\n"), 1):
            for m in NOTE.finditer(l): want[k + 1] = m["what"]; mixed = k + 1 if beside else 0   # (a body stands at its first unit, on the line behind the head)
        seen = {}
        for opt in ([], ["--opt"]):
            st, out, err = self.run([os.path.join(self.s0, "pa68ir"), "--vec-bodies"] + opt + flags + [src], cwd, env, 120)
            at = {}; found = list(VERDICT.finditer(out)); needs = self.needs[cwd][bool(opt)] = {}; copies = {}
            for q, m in enumerate(found):   # (of the bodies on one line the one that begins first)
                k, c = int(m.group(1)), int(m.group(2)); block = re.split(r"^function routine ", out[m.end():found[q + 1].start() if q + 1 < len(found) else len(out)], maxsplit=1, flags=re.M)[0]; named, held = set(), set()
                for f in FORMATS.finditer(block):
                    if opt and k == mixed:   # (X310: what an operation of the module has to have checked is among them)
                        if f.group("checks") is not None and not re.search(r"^  call \d+: ", block, re.M) and not set(beside.split(",")) - {"none", "bounds"} <= set(f.group("checks").split(", ")): wrong.append(("bodies", "checks", "line %d is listed with the checks %s, and its module has %s" % (k, f.group("checks"), beside)))
                    elif f.group("checks") not in (None, checks): wrong.append(("bodies", "checks", "line %d is listed with the checks %s, and the program has %s" % (k, f.group("checks"), checks)))
                    named |= set((f.group("needs") or "").split(", ")) & {"binary32", "binary64"}; held |= {x for x, g in (("binary64", "b64"), ("binary32", "b32")) if int(f.group(g) or 0)}
                if held - named: wrong.append(("bodies", "formats", "line %d computes in %s, and is listed as needing %s" % (k, ", ".join(sorted(held)) or "no real", ", ".join(sorted(named)) or "none")))
                parts = re.search(r"^  (?:call|outer) \d+: ", block, re.M) is not None; copies.setdefault(k, set()).add(parts)   # (V8g)
                if k not in at or c < at[k][0]: needs[k] = named
                if k not in at or c < at[k][0]: at[k] = (c, m.group(4) or "eligible")
            for k, c in copies.items(): needs[k] |= ({"a part"} if True in c else set()) | ({"parts"} if c == {True} else set())
            seen[bool(opt)] = {k: v for k, (c, v) in at.items()}
            if st != 0: return [("bodies", "verdict", "pa68ir --vec-bodies: status %s: %s" % (st, err.strip()[:200]))]
            if err.strip(): wrong.append(("bodies", "says", err.strip()[:200]))
        for k, w in want.items():
            plain, opt = seen[False].get(k), seen[True].get(k)
            if w in ("eligible", "kept") and (plain != "eligible" or opt not in (None, "eligible")): wrong.append(("bodies", "verdict", "line %d is noted eligible: %s, with --opt %s" % (k, plain, opt)))
            if w == "no" and plain == "eligible" or w.startswith("no, ") and plain != w[4:]: wrong.append(("bodies", "verdict", "line %d is noted `%s': %s" % (k, w, plain)))
            if w.startswith("no, ") and opt == "eligible" and w[4:] not in CLEARED: wrong.append(("bodies", "verdict", "line %d is noted `%s', and is eligible with --opt" % (k, w)))
            with self.lock: SEEN["%s: %s" % (w.split(",")[0], "eligible with --opt" if opt == "eligible" else "not eligible with --opt")] += 1
        return wrong


def outcomes(s):
    """the outcomes of the report's line: {name: count}"""
    d = {}
    for part in s.rstrip("; ").split("; "):
        m = re.match(r"(\d+) (.*)$", part.strip())
        if m: d[m.group(2)] = d.get(m.group(2), 0) + int(m.group(1))
    return d


def verified(err, status, path):   # (V11) what is wrong with the word's lines; path: the loops that devices did
    m = LAST.search(err); wrong = [l[:300] for l in err.split("\n") if l.startswith("pa68 vec: verify: DIFFERENT")]
    if not m: return wrong + ["no last line of the word verify"]
    if int(m.group(2)) and not wrong: wrong.append(m.group(0))
    if status == 0 and int(m.group(1)) < path[1].get(DONE, 0) + path[1].get(MARK, 0): wrong.append("%s; devices did %d loops" % (m.group(0), path[1].get(DONE, 0) + path[1].get(MARK, 0)))
    with LOCK: SEEN["computations compared (verify)"] += int(m.group(1))
    return wrong


def launched(n, err, ran, path):
    """what the report's other counts say against its line of the bodies: a driver counts a launch for every body that reached it; and
    where every operation is offered, all those of the library are done on the device, one at the least for every result they gave"""
    m = HANDED.search(err)
    if m:   # (V8g) the loops that called a routine which calls itself are kept, and no other
        with LOCK: SEEN["texts put together"] += int(m.group(1))
    wrong = []; m = [int(x) for x in LAUNCHES.findall(err)]; reached = sum(path[1].get(k, 0) for k in (DONE, MARK, FLAG))
    cut = [(int(a), int(b)) for a, b in DIVIDED.findall(err)]; reached += sum(b - a for a, b in cut)   # (V9b: a loop divided is a launch a part)
    if m and sum(m) != reached: wrong.append("%d launches of bodies, and %d bodies reached a device" % (sum(m), reached))
    if n in OWN + SHARED + TABLED:
        d = outcomes(OFFERS.search(err).group(1)) if OFFERS.search(err) else {}; least = len(re.findall(r"^library ", ran, re.M)); other = [k for k in d if k not in (DONE, "an element the device would not give")]
        if other: wrong.append("operations of the library that no device did: %s" % "; ".join("%d %s" % (d[k], k) for k in other))
        if sum(d.values()) < least: wrong.append("%d operations of the library were offered where %d must be" % (sum(d.values()), least))
    return wrong


def told(err):
    """what a run says on its standard error beside the lines of the layer's report that are expected"""
    return [l for l in err.split("\n") if l.strip() and not EXPECTED.match(l) and not MEASURED.match(l) and not REPORT.match(l)]


def first_difference(a, b, whose):
    k = next((q for q in range(min(len(a), len(b))) if a[q] != b[q]), min(len(a), len(b)))
    return "`%s', %s `%s'" % (a[k][:300] if k < len(a) else "(ends)", whose, b[k][:300] if k < len(b) else "(ends)")


def noted(text):
    """the notes of the loops that say how often they run: (the line of the body, the note, the runs); the runs in which the flag may be raised without a failure"""
    notes = [(k + 1, m, int(m["runs"])) for k, l in enumerate(text.split("\n"), 1) for m in NOTE.finditer(l) if m["runs"] and m["what"] == "eligible"]
    return notes, sum(runs for _, m, runs in notes if m["free"])


def failing(notes):
    """how often the loop that is meant to fail runs"""
    return sum(runs for _, m, runs in notes if m["fails"])


def printed(ran):
    """the loops whose results the program has told"""
    return {int(m) for m in re.findall(r"^~?loop (\d+)", ran, re.M)}


def apart(text, status, ran, paths, seed):
    """configurations that offer every body alike and run the same executable count the same outcomes; and every configuration
    is asked for a device as often as the others that run its executable.  Held are the counts of a run, not each body by itself: the report has no more.  (A failure among loops that run beside each other
    leaves some of them undone, which ones no rule says: such a program is not compared here.)"""
    wrong = []; words = lambda n: "%d bodies: %s" % (paths[n][0], "; ".join("%d %s" % (c, k) for k, c in paths[n][1].items()) or "none"); notes, free = noted(text)
    if status and (failing(notes) != 1 or {int(m["k"]) for _, m, _ in notes if not m["fails"]} - printed(ran)): return []
    plain = " rows: VEC, plainly read;" in text.split("\n", 1)[0]
    def said(n, merged):   # (merged: the forms of a device that runs the host's code and of one that takes a text: the first raises no flag and has no copies)
        d = dict(paths[n][1])
        if merged and (free > 0 or not plain): d[DONE] = d.get(DONE, 0) + d.pop(MARK, 0) + d.pop(FLAG, 0)
        if merged and not plain: d[DONE] = d.get(DONE, 0) + d.pop(UNREACHED, 0)
        return repr(sorted((k, c) for k, c in d.items() if c))
    texted = [[n for n in OWN + SHARED + TABLED if n in paths and n not in HOSTED and executable(n, seed) == how] for how in ("plain", "opt")]   # (V9a: a row that a device's memory does not hold is copied there: they reach the same loops)
    for g, merged in [(g, False) for g in (*texted, HOSTED)] + [([n for n in TABLED if n in paths and NOTEXT not in paths[n][1]], True)]:
        here = [n for n in g if n in paths]; usual = collections.Counter(said(n, merged) for n in here).most_common(1)
        for n in here:
            if said(n, merged) != usual[0][0] and not any(w[0] == n for w in wrong): m = next(q for q in here if said(q, merged) == usual[0][0]); wrong.append((n, "apart", "%s, and under %s %s" % (words(n), m, words(m))))
    far = [paths[n][1].get(UNREACHED, 0) for n in TABLED if n in paths and n not in HOSTED]
    wrong += [(n, "apart", "%d bodies had a row no device reaches, and %d where a device takes a text" % (paths[n][1].get(UNREACHED, 0), max(far))) for n in HOSTED if n in paths and far and paths[n][1].get(UNREACHED, 0) + paths[n][1].get(NOTEXT, 0) < max(far)]   # (V8g: a loop with routines is refused there for its text, before its rows are looked at)
    for how in ("plain", "opt"):
        here = [n for n in paths if executable(n, seed) == how and n != "sim without bodies"]; usual = collections.Counter(paths[n][0] for n in here).most_common(1)
        wrong += [(n, "apart", "%d bodies asked for a device, and in the other runs of the executable %d" % (paths[n][0], usual[0][0])) for n in here if paths[n][0] != usual[0][0]]
    return wrong


def asked(text, results, paths, needs):
    """what became of the bodies, held to the names a configuration may give and to the notes behind the loops' heads"""
    wrong = []; status, ran = results["interpreter"][:2]; first = text.split("\n", 1)[0]; done = printed(ran)
    vector, plain = " rows: VEC" in first, " rows: VEC, plainly read;" in first
    notes, free = noted(text); free += failing(notes) if status else 0   # (where a value that is no number may be made in a body and nothing checks, it raises the flag: the host makes its bits)
    must = [(k, m, runs) for k, m, runs in notes if not m["most"] and int(m["k"]) in done]   # (a loop whose result was printed has run)
    none = collections.Counter(int(k) for k, c in re.findall(r"^~loop (\d+)\w* (\d+) of them", ran, re.M) if int(c) > 1)   # (results with values that are no numbers, one of them behind the first element, which the host computes)
    raised = sum(min(none[int(m["k"])], runs) for _, m, runs in must)
    kept = sum(int(m["runs"]) for m in NOTE.finditer(text) if m["what"] == "kept" and int(m["k"]) in done); handed = {n: int(m.group(2)) for n in paths if n in results for m in [HANDED.search(results[n][2])] if m} if not status else {}
    want = sum(runs for _, _, runs in must); own = sum(runs for _, m, runs in must if m["rows"] != "LOC"); shared = sum(runs for _, m, runs in must if m["rows"] == "VEC")
    for n, (count, d) in paths.items():
        bad = lambda words: wrong.append((n, "path", words)); back = d.get(MARK, 0) + d.get(FLAG, 0); reached = d.get(DONE, 0) + back
        split = n in HOST_FORM and any("a part" in f for f in needs[n].values()); other = [k for k in d if k not in MAY.get(n, STAYS) and not (split and k == NOTEXT)]
        if other: bad("what may not become of a body here: %s" % "; ".join("%d %s" % (d[k], k) for k in other))
        if sum(d.values()) != count: bad("%d bodies asked for the device, and the outcomes are of %d" % (count, sum(d.values())))
        if n == "sim without bodies": continue
        if n in HOST_FORM:   # (V8g; a body is asked for its captures first)
            runs = sum(runs for k, _, runs in must if "parts" in needs[n].get(k, ()))
            if d.get(NOTEXT, 0) + d.get(MORE, 0) < runs: bad("%d bodies left by a device that runs the program's code where %d loops are handed routines or read further out" % (d.get(NOTEXT, 0), runs))
        if n in handed and handed[n] != kept: bad("%d loops kept for what they were handed, where %d are" % (handed[n], kept))
        if count < want: bad("%d bodies asked for the device where %d loops must" % (count, want))
        if n in LACKS:   # (a body that needs the format stays on the host for it, or for its captures, which are counted before)
            runs = sum(runs for k, _, runs in must if LACKS[n] in needs[n].get(k, ()))
            if d.get(INEXACT, 0) + d.get(MORE, 0) + d.get(NOTEXT, 0) < runs: bad("%d bodies kept from a device without %s where %d loops need it" % (d.get(INEXACT, 0), LACKS[n], runs))
        if n in OWN + COPYING + PARTED and reached < own: bad("%d bodies reached the device where %d loops must, whose rows are not on the stack" % (reached, own))
        less = sum(runs for k, m, runs in must if m["rows"] == "VEC" and split and "a part" in needs[n].get(k, ()))
        if (n in SHARED or n in TABLED and plain) and reached < shared - less: bad("%d bodies reached the device where %d loops must, whose rows are VEC storage" % (reached, shared - less))
        if (n in SHARED and vector or n in TABLED and plain) and d.get(UNREACHED): bad("%d bodies had a row no device reaches in a program whose rows are all of VEC storage" % d[UNREACHED])
        if n in HOSTED and d.get(DONE, 0) > count - raised: bad("%d of %d bodies done on the device where %d results hold a value that is no number" % (d.get(DONE, 0), count, raised))
        if back > free: bad("%d bodies with iterations given back where %d may be" % (back, free))
    return wrong


def promised(text, status, err):
    """(V8b) a program fails where its head says, in a loop, and no other program does: one that failed while its rows were filled had tried none of its loops"""
    said = re.search(r"fails: (.*) COMMENT", text.split("\n", 1)[0])
    if not said or status not in (0, 1): return []
    if said.group(1) == "nothing": return [("interpreter", "promise", "the program fails, and its head says that nothing does")] if status else []
    if status and "/DPAR FOR@" in (told(err) or [""])[0] or not status and said.group(1) == "perhaps": return []   # (X310)
    return [("interpreter", "promise", "the head says that it fails (%s), and it %s" % (said.group(1), "fails outside its loops" if status else "does not"))]


class Reducer:
    """makes a program smaller while a configuration differs in the same way: lines and blocks first, then the formulas.  Every text
    runs through Judge.program, which knows the stand-ins alone"""

    def __init__(self, judge, seed, names, wrong, paths, work, most=600, seconds=600):
        self.j, self.seed, self.work, self.left, self.until = judge, seed, work, most, time.time() + seconds
        self.name, self.kind, _ = next((w for w in wrong if w[0] in CONFIGS), wrong[0]); self.count = 0
        # the configurations a text is tried on: the one that differs, and those it is compared with
        self.names = ([self.name] + (["host", "host opt"] if self.kind == "no numbers" else [n for n in names if n != self.name and CONFIGS[n][1] not in (None, "none")] if self.kind == "apart" else [])
                      if self.name in CONFIGS else {"compile opt": ["host opt"], "compile C": ["C"]}.get(self.name, ["host"]))
        self.path = sum(paths.get(self.name, (0, {}))[1].get(k, 0) for k in (DONE, MARK, FLAG)) > 0

    def holds(self, text):
        """the same configuration differs in the same way, no subscript leaves its row unseen, and a body still reaches the device"""
        with self.j.lock: self.count += 1; k = self.count
        cwd = os.path.join(self.work, "r%d" % k); os.makedirs(cwd, exist_ok=True)
        try:
            first = text.split("\n", 1)[0]; m = re.search(r"flags:([^;]*);", first); flags = m.group(1).split() if m else []; env = dict(self.j.env); env["TMPDIR"] = cwd
            src = os.path.join(cwd, "p.a68")
            if self.j.written(re.sub(r"PR check none(?!,bounds)", "PR check none,bounds", text, count=1), src, flags, cwd, env)[1]: return False
            st, out, err = self.j.run([os.path.join(self.j.s0, "pa68run")] + flags + [src], cwd, env, 120)
            if self.name == "bodies" or self.name.startswith("compile"): pass
            elif st not in (0, 1) or "F-bounds" in err and "none,bounds" not in text.split("\n", 2)[1]: return False
            results, wrong, paths, _ = self.j.program(text, self.seed, self.names, cwd, self.name == "bodies" or self.kind == "path")
            if not any(w[0] == self.name and w[1] == self.kind for w in wrong): return False
            return not self.path or sum(paths.get(self.name, (0, {}))[1].get(q, 0) for q in (DONE, MARK, FLAG)) > 0
        finally: shutil.rmtree(cwd, ignore_errors=True)

    def first(self, texts):
        """the first of the texts that still shows it; some are tried side by side"""
        jobs = max(1, self.j.a.jobs)
        for q in range(0, len(texts), jobs):
            if self.left <= 0 or time.time() > self.until: return None
            part = texts[q:q + jobs]; self.left -= len(part)
            with ThreadPoolExecutor(jobs) as pool: ok = list(pool.map(self.holds, [t for t in part]))
            for t, o in zip(part, ok):
                if o: return t
        return None

    @staticmethod
    def families(lines):
        """texts without one of the program's own units and everything that names what it declares, the largest family first"""
        starts = [k for k in range(3, len(lines) - 1) if re.match(r"  [^ )]", lines[k]) and not re.match(r"  (?:END|OD|FI|ESAC|FED)\b", lines[k])] + [len(lines) - 1]
        units = [(a, b) for a, b in zip(starts, starts[1:]) if not lines[a].startswith('  print (("end"')]
        names = [set(re.findall(r"\b(?:[a-z]+\d+x*|Kept\d+|tell\w*|bits_of\w+|(?:short_)?reals_of\w+|c_floor|factorial|pairs?_of)\b", " ".join(lines[a:b]))) for a, b in units]
        found = []; home = {}
        for k in range(len(units)):
            for x in names[k]: home.setdefault(x, k)
        for k in range(len(units)):
            gone = {k}
            for q in range(k + 1, len(units)):
                if any(home[x] in gone for x in names[q]): gone.add(q)
            found.append(gone)
        out = []
        for gone in sorted(found, key=lambda z: -sum(units[q][1] - units[q][0] for q in z)):
            away = {l for q in gone for l in range(*units[q])}; out.append("\n".join(l for k, l in enumerate(lines) if k not in away))
        return out

    @staticmethod
    def blocks(lines):
        """the line ranges that may go: a line with everything indented below it and its closer, the longest first; then runs of lines"""
        depth = [len(l) - len(l.lstrip()) for l in lines]; found = set()
        for a in range(3, len(lines) - 2):
            b = a + 1
            while b < len(lines) - 2 and (depth[b] > depth[a] or lines[b].lstrip().startswith(("OD", "FI", "END", ")", "ELSE", "ELIF", "ESAC", "FED"))): b += 1
            if b > a + 1: found.add((a, b))
        for n in (8, 4, 2, 1):
            for a in range(3, len(lines) - 1 - n, max(1, n // 2)): found.add((a, a + n))
        found = {(a, b) for a, b in found if not any(l.startswith('  print (("end"') for l in lines[a:b])}   # (the last unit stays: a declaration does not end a program)
        return sorted(found, key=lambda z: (z[0] - z[1], -z[0]))

    @staticmethod
    def smaller(line):
        """the line with a parenthesised part replaced by something inside it"""
        out = []; stack = []; pairs = []
        for k, c in enumerate(line):
            if c == "(": stack.append(k)
            if c == ")" and stack: pairs.append((stack.pop(), k))
        for a, b in sorted(pairs, key=lambda z: z[0] - z[1]):
            for x, y in sorted((p for p in pairs if a < p[0] and p[1] < b), key=lambda z: z[0] - z[1])[:6]: out.append(line[:a] + line[x:y + 1] + line[b + 1:])
            for word in re.findall(r"[a-z][a-z0-9_]*(?:\[[^][]*\])?", line[a:b])[:4]: out.append(line[:a] + word + line[b + 1:])
        return [z for z in dict.fromkeys(out) if len(z) < len(line)]

    def reduce(self, text):
        if not self.holds(text): return None
        moved = True
        while moved and self.left > 0 and time.time() < self.until:
            moved = False
            while True:   # units of the program, each with what depends on it
                t = self.first(self.families(text.split("\n")))
                if t is None: break
                text = t; moved = True
            while True:   # lines
                lines = text.split("\n"); t = self.first([vecgen.settled("\n".join(lines[:a] + lines[b:])) for a, b in self.blocks(lines)])
                if t is None: break
                text = t; moved = True
            k = 3
            while k < len(text.split("\n")) - 1 and self.left > 0:   # formulas
                lines = text.split("\n"); t = self.first(["\n".join(lines[:k] + [z] + lines[k + 1:]) for z in self.smaller(lines[k])[:40]])
                if t is None: k += 1
                else: text = t; moved = True
        return text


def kernel_lines(j):
    """the graphics driver's lines in the kernel's log since the machine's start, or None where it cannot be read"""
    st, out, err = j.run(["journalctl", "-k", "-b", "0", "-q", "--no-pager"], j.work, dict(os.environ), 60)
    return [l for l in out.split("\n") if re.search(r"uvm|xid|nvrm", l, re.I)] if st == 0 and out.strip() else None


def on_the_card(j, a, agreed, kinds, before):
    """the machine's own devices: the only place that makes an environment without the stand-ins.  It is given the programs of a
    batch in which nothing disagreed, runs them one at a time, and ends at the first disagreement or new line of the driver.
    (disagreements, whether it was ended by the kernel's log)"""
    own = {k: v for k, v in j.env.items() if k not in ("OCL_ICD_VENDORS", *AWAY)}; ran = collections.Counter(); bad = 0; stopped = None

    def quiet():
        now = kernel_lines(j); return None if now == before else "the kernel's log cannot be read" if now is None else "the kernel's log has a new line of the driver: %s" % (now[-1][:200] if now else "")
    stopped = quiet(); there = []
    for k in kinds if not stopped else []:   # (a kind of which this machine attaches none is told, not passed over)
        st, out, _ = j.run([os.path.join(j.s0, "pa68devices"), k], j.work, own, 120)
        if re.search(r"^uuid = ", out, re.M): there.append(k)
        else: print("not tried on the machine's own devices: %s (no such device attaches)" % k)
        stopped = stopped or quiet()
    for name, seed, text, results, paths, exes, cwd in agreed:
        for k in there:
            n = {"cuda": "cuda", "cuda:copies": "cuda copies", "opencl": "opencl"}[k]; mine = n + " (the machine's)"
            if bad or stopped: break
            if results["interpreter"][0] != 0 and not (a.failing_on_device and (paths[n][1].get(MARK) or paths[n][1].get(FLAG))): KEPT[n] += 1; continue
            r = j.run([exes[executable(n, seed)]], cwd, {**own, "TMPDIR": cwd, **{q: v for q, v in j.settings(n, seed).items() if q != "LD_LIBRARY_PATH"}})
            stopped = quiet(); ran[n] += 1; m = REPORT.search(r[2]); there_too = (int(m.group(1)), outcomes(m.group(2))) if m else (0, {}); found = ATTACHED.findall(r[2])
            wrong = [] if len(found) == 1 and found[0][0] == k.split(":")[0] and found[0][2] == "attached" else [(mine, "path", "no device attached: %s" % (found or "none"))]
            wrong += j.compared({**results, mine: (r[0], r[1], ATTACHED.sub(lambda q: q.group(0).replace(q.group(2), STANDS[k.split(":")[0]][1]), r[2]))})
            if there_too != paths[n]: wrong.append((mine, "path", "%d bodies: %s; on the stand-in %d: %s" % (*there_too, *paths[n])))
            if wrong:
                bad += 1; out = a.out or tempfile.mkdtemp(prefix="pa68vecfuzz-device."); keep(out, name, text, {**results, mine: r}, wrong, seed, a.size)
                print("DISAGREE %s (seed %d, size %d) on the machine's own device; kept in %s, not reduced (a cut text has been seen by no stand-in)" % (name, seed, a.size, out))
                for q, kind, words in wrong: print("  %s: %s: %s" % (q, kind, words))
    print("on the machine's own devices: %s%s" % ("; ".join("%d programs, %s" % (v, k) for k, v in ran.items()) or "nothing", "; ended there: " + (stopped or "the first disagreement") if stopped or bad else ""))
    if KEPT: print("kept from them (failing programs): %s" % "; ".join("%d %s" % (v, k) for k, v in KEPT.items()))
    return bad, stopped is not None


def targets(build):
    """no target that a check or a nightly runs takes a generated program to a device of the machine, whatever the environment and
    the command line of make hold: what make would run is read (make -n), and the names of the targets they run"""
    def runs(target, env=(), words=()):
        p = limited.run_limited(["make", "-n", "--no-print-directory", "O=" + build, *words, *target], 300, cwd=HERE, env={**{k: v for k, v in os.environ.items() if k not in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "VEC_DEVICE")}, **dict(env)})
        lines = [l for l in p.stdout.replace("\\\n", " ").split("\n") if "vecfuzz-check.py" in l and "--seed" in l]
        return "no judge in what make %s would run (status %s)" % (" ".join(target), p.returncode) if p.returncode or len(lines) != 1 else "--device" in lines[0]
    wrong = []; given = "VEC_DEVICE=cuda,cuda:copies,opencl"; name, _, value = given.partition("=")
    for target in (["fuzz", "PROFILE=vec"], ["check-vecfuzz"]):
        for how, kw in (("alone", {}), ("with %s exported" % given, {"env": {name: value}}), ("with it in MAKEFLAGS", {"env": {"MAKEFLAGS": given}}), ("with it on the command line", {"words": (given,)})):
            r = runs(target, **kw)
            if r is not False: wrong.append("make %s %s: %s" % (" ".join(target), how, r if r is not True else "would run a generated program on the machine's own devices"))
    r = runs(["fuzz-vec-device"])
    if r is not True: wrong.append("make fuzz-vec-device: %s" % (r or "names no device"))
    with open(os.path.join(HERE, "Makefile")) as f: lists = dict(re.findall(r"^(CHECKS_(?:ONE|TWO)) := (.*)", f.read(), re.M))
    if len(lists) != 2: wrong.append("the Makefile's lists of the checks are not found")
    with open(os.path.join(HERE, "tests", "tools", "matrix.py")) as f: lists["the steps of matrix.py"] = f.read()
    wrong += ["fuzz-vec-device stands in %s" % k for k, l in lists.items() if "fuzz-vec-device" in l]
    for w in wrong: print("TARGETS " + w)
    print("vecfuzz: what a check or a nightly runs takes no generated program to the machine's own devices: %s" % ("FAIL" if wrong else "ok")); return 1 if wrong else 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=32)
    ap.add_argument("--size", type=int, default=12); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=float, default=120.0); ap.add_argument("--out")
    ap.add_argument("--reduce", action="store_true"); ap.add_argument("--configs"); ap.add_argument("--also", default=""); ap.add_argument("--all-configs", action="store_true"); ap.add_argument("--device"); ap.add_argument("--shapes", action="store_true")
    ap.add_argument("--failing-on-device", action="store_true"); ap.add_argument("--every-check", action="store_true"); ap.add_argument("--first", action="store_true"); ap.add_argument("--only", type=int)
    ap.add_argument("--file", nargs="*"); ap.add_argument("--list", action="store_true"); ap.add_argument("--quiet", action="store_true"); ap.add_argument("--targets", action="store_true")
    a = ap.parse_args(); sys.stdout.reconfigure(line_buffering=True)
    if a.list: print("\n".join(CONFIGS)); return 0
    if a.targets: return targets(os.path.abspath(a.build))
    given = a.configs.split(",") if a.configs else []; also = [n for n in a.also.split(",") if n]; kinds = [k for k in (a.device or "").split(",") if k]
    for n in given + also:
        if n not in CONFIGS: sys.exit("vecfuzz: no configuration `%s' (--list names them)" % n)
    for k in kinds:
        if k not in ("cuda", "cuda:copies", "opencl"): sys.exit("vecfuzz: no device `%s' (cuda, cuda:copies, opencl)" % k)
    whole = not (a.file or a.only is not None or a.configs)   # (a batch whose classes can be judged)
    if a.every_check and not (whole and a.size >= 12): sys.exit("vecfuzz: --every-check judges a whole batch of programs of size 12 and more")
    # (what a program must have passed before it may go to a device of the machine)
    if kinds and given: given += [n for n in ("host", "host opt", "cuda", "cuda copies", "opencl") if n not in given]
    todo = []; again = []; agreed = []
    if a.file:
        for f in a.file:
            with open(f) as g: todo.append((os.path.basename(f), 0, g.read(), [], []))
    else:
        for k in ([a.only] if a.only is not None else range(a.count)):
            text, classes, ops = vecgen.described(a.seed * 1000 + k, a.size); todo.append(("vec-%d-%d" % (a.seed, k), a.seed * 1000 + k, text, classes, ops))
    chosen = lambda seed: given or (list(CONFIGS) if a.all_configs else list(dict.fromkeys(configurations(seed) + also)))
    work = tempfile.mkdtemp(prefix="pa68vecfuzz."); j = Judge(a, work); began = time.time()
    try:
        why = j.stand_ins(); before = kernel_lines(j) if kinds else None
        if why: sys.exit("vecfuzz: " + why)
        if kinds and before is None: sys.exit("vecfuzz: the kernel's log cannot be read: nothing runs on the machine's own devices without it")
        j.ask([n for n in CONFIGS if any(n in chosen(x[1]) for x in todo)])
    except (SystemExit, Strayed): shutil.rmtree(work, ignore_errors=True); raise

    ended_early = threading.Event()

    def one(x):
        if ended_early.is_set(): return None
        name, seed, text, classes, ops = x; names = chosen(seed); cwd = os.path.join(work, name)
        try: results, wrong, paths, exes = j.program(text, seed, names, cwd)
        except Strayed: ended_early.set(); raise
        if wrong and a.first: ended_early.set()
        if kinds and not wrong: agreed.append((name, seed, text, {n: results[n] for n in ("interpreter", "host", "host opt")}, paths, exes, cwd))
        else: shutil.rmtree(cwd, ignore_errors=True)
        return x, names, results, wrong, paths

    try: return judged(a, j, work, todo, one, whole, kinds, agreed, again, before, began)
    finally: shutil.rmtree(work, ignore_errors=True)


def judged(a, j, work, todo, one, whole, kinds, agreed, again, before, began):
    """the programs run, what they said told, and the batch as a whole judged: main's status"""
    bad = 0; count = 0; found = None; ended = collections.Counter(); total = {}; shapes = collections.Counter(); ops_seen = collections.Counter(); flagged = collections.Counter()
    with ThreadPoolExecutor(a.jobs) as pool:
        for r in pool.map(one, todo):
            if r is None: continue
            (name, seed, text, classes, ops), names, results, wrong, paths = r; count += 1
            ended["status %s" % results["interpreter"][0]] += 1; shapes.update(set(classes)); ops_seen.update(set(ops))
            for n in paths: t = total.setdefault(n, collections.Counter()); t["programs"] += 1; t.update(paths[n][1])
            first = text.split("\n", 1)[0]; f = re.findall(r"([a-z]+)([a-z0-9 ]*) at \d+", first.partition("fails: ")[2])
            # (of two failures either may have raised the flag; without the real check a value that is no number may have, in any loop)
            if len(f) == 1 and REAL_CHECKED.search(text) and any(d.get(MARK) or d.get(FLAG) for _, d in paths.values()): flagged.update([f[0][0]] + ["dimension"] * ("dimension" in f[0][1]))
            if wrong:
                if found is None: found = todo.index(r[0]) + 1
                bad += 1; print("DISAGREE %s (seed %d, size %d)" % (name, seed, a.size))
                for n, kind, words in wrong: print("  %s: %s: %s" % (n, kind, words))
                if a.out: keep(a.out, name, text, results, wrong, seed, a.size)
                if a.reduce and bad <= 3: again.append((name, seed, names, text, wrong, paths))
    for n in total if not a.quiet else []:
        print("bodies, %s: %d programs; %s" % (n, total[n]["programs"], "; ".join("%d %s" % (c, w) for w, c in total[n].most_common() if w != "programs")))
    if a.shapes:
        for title, c in (("shapes", shapes), ("operations", ops_seen), ("verdicts", SEEN)): print("%s: %s" % (title, "; ".join("%d %s" % (v, w) for w, v in sorted(c.items(), key=lambda z: (-z[1], z[0])))))
    if flagged and not a.quiet: print("failures alone in their program under the real check, found on a device: %s" % "; ".join("%d %s" % (v, k) for k, v in flagged.most_common()))
    print("ended: %s" % "; ".join("%d %s" % (v, k) for k, v in sorted(ended.items())))
    for name, seed, names, text, wrong, paths in again:
        z = Reducer(j, seed, names, wrong, paths, work); t = z.reduce(text)
        if t is None: print("%s: the difference (%s, %s) did not repeat when it was reduced" % (name, z.name, z.kind)); continue
        print("%s reduced from %d lines to %d (%s, %s; %s):" % (name, text.count("\n"), t.count("\n"), z.name, z.kind, "a body of it still reaches the device" if z.path else "no body had reached a device from the start")); print(t)
        if a.out:
            with open(os.path.join(a.out, name + ".small.a68"), "w") as f: f.write(t)
    lacking = []
    if not whole or a.first and found: print("the classes of shapes are not judged: %s" % ("the run ended at its first disagreement" if whole else "this is no batch of consecutive programs on their own configurations"))
    elif a.size < 12: print("the classes of shapes are not judged: programs of size %d are too short for the counts" % a.size)
    else: lacking = missing(count, shapes, ops_seen, total, flagged, a.every_check)
    for l in lacking: print("MISSING " + l)
    alarmed = False
    if kinds and bad: print("on the machine's own devices: nothing, for the batch disagreed on the stand-ins")
    elif kinds: more, alarmed = on_the_card(j, a, sorted(agreed, key=lambda z: z[1]), kinds, before); bad += more
    for f in j.flakes: print("FLAKE (the tool crashed, rerun) " + f)
    if a.first: print("first: %s" % ("program %d" % found if found else "none in %d programs" % count))
    print("vecfuzz: %d programs, %d disagreements, %d classes missing (seed %d, size %d, %.0f s)" % (count, bad, len(lacking), a.seed, a.size, time.time() - began))
    return 1 if bad or lacking or alarmed else 0


def missing(count, shapes, ops, total, flagged, every_check):
    """the classes and outcomes a batch of so many programs has with certainty and this one had not"""
    lack = ["class: " + c for c in dict.fromkeys(vecgen.certain(count) + CHOSEN * every_check) if not shapes[c] and not ops[c]]
    for n, t in total.items():
        if n in SURE and t["programs"] >= SURE[n] and not t[DONE]: lack.append("path: no body done on a device in %d programs under %s" % (t["programs"], n))
        if n in LACKS and t["programs"] >= 4 and not t[INEXACT]: lack.append("path: no body kept from a device without a format in %d programs under %s" % (t["programs"], n))
    if (every_check or count >= 30) and not SEEN["texts put together"]: lack.append("path: no text of a loop and its routines was put together in %d programs" % count)
    if count >= 30 and not sum(t[MARK] for n, t in total.items()): lack.append("path: no body done but for marked iterations in %d programs" % count)
    return lack + ["path: no failure of the kind `%s' found on a device in %d programs" % (k, count) for k, every in FAILS.items() if (every_check or count >= every) and not flagged[k]]


# in how many programs a check finds its failure on a device with certainty
FAILS = {"overflow": 150, "real": 250, "bounds": 700, "zero": 800, "repr": 1200, "assert": 1800, "dimension": 2500}
# what a small batch has only because its seed was chosen for it (--every-check)
CHOSEN = ["a record beyond a kilobyte", "a flag beside none"]
# the configurations under which a body is done on a device with certainty, and in how many programs
SURE = {"sim": 4, "sim strict": 4, "sim strict copies": 3, "sim openclc": 4, "sim openclc copies": 3, "cuda": 4, "cuda copies": 3, "opencl": 3, "sim collecting": 6, "sim's host entry collecting": 6, "cuda collecting": 4,
        "sim many workers": 4, "cuda many workers": 6}


def keep(out, name, text, results, wrong, seed, size):
    os.makedirs(out, exist_ok=True); base = os.path.join(out, name)
    with open(base + ".a68", "w") as f: f.write(text)
    with open(base + ".txt", "w") as f:
        f.write("seed %d, size %d: vecgen.py %d %d\n" % (seed, size, seed, size))
        for n, kind, words in wrong: f.write("%s: %s: %s\n" % (n, kind, words))
        for n, r in results.items(): f.write("--- %s: status %s\n%s%s" % (n, r[0], r[1], r[2]))


if __name__ == "__main__":
    try: sys.exit(main())
    except Strayed as e: print("vecfuzz: STOPPED: %s" % e); sys.exit(2)
