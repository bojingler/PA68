"""Programs run with limits, for the check tools.

Time. `run_limited` runs a program in a process group of its own and ends the group at a time limit: a program that
does not end is a failure the check reports, not a check that hangs (2026-11-11: five tools had no limit, and a
hung pool would have hung `make check` silently).

Memory in use. Importing this module starts a watcher (a thread of the tool) that looks, five times a second, at
every program the tool has started: a child of the tool with everything below it, however it was started. It adds
up the memory each program has in use (the resident sets of its processes) and ends a program
- that holds more than the limit for one program (`PA68_CHECK_MEM_GIB`, 64 unless set, 0 for none; a tool may give
  a program a limit of its own, which holds whatever the environment says), or
- that is the largest one running when the memory left falls below the reserve (`PA68_CHECK_RESERVE_GIB`, a
  sixteenth of the memory unless set, 0 for none), and then the next largest, until the reserve is whole again.
  "The memory" is the machine's, or that of the tightest control group around the tool when one has a limit.
The stack limit of the recipes (tools/limits.sh) ends a recursion without an end; this ends an allocation without
one, which no limit of the system does: its data limit counts address space, of which a program of the parallel
runtime reserves 1.25 GiB a worker. A program the watcher ended comes back from `run_limited` with the return
code "memory"; a tool that started it some other way sees it killed, and the tool then ends with a failure
whatever it concluded. Every such program is named on the standard error when it is ended.
`PA68_CHECK_MEM_VERBOSE=1` lists the largest programs seen when the tool ends (for choosing limits).

The tool's own end. (X288) The programs run in sessions of their own, so a signal that ends the tool, as the time limit
around a check sends it, does not reach them: they ran on alone, one of them for twelve hours, and loaded whatever was
measured beside them. A tool that gets SIGTERM, SIGHUP or SIGINT ends its programs first and then itself, by the same
signal. (SIGKILL leaves it no time: whoever ends a tool sends SIGTERM first, as `timeout -k` does.)

A tool that starts programs imports this module; a tool that starts whole checks (`matrix.py`) does not: to its
watcher a check with everything below it would be one program. `limited.py --self-test` (in `make check-limits`)
checks the watcher with programs that hold memory, and that no tool has forgotten the import."""
import atexit, os, re, signal, subprocess, sys, threading, time

# ---- a tool that died on itself (not the program's result): the caller runs it once more and says so ----
flakes = []   # (what was run once more: a line FLAKE each in the caller's report; a validation's scan counts them)
def tool_crashed(err, status=None):
    """whether the lines a tool wrote on standard error show that the tool itself died: the stage-0 tool (built by ga68)
    on its own runtime check, or the C compiler on an internal error.  The system's cc1 ended twice on 2026-11-13 with
    '*** stack smashing detected ***' ('during RTL pass: cmpelim') on texts it compiled without it before and after
    (six and twelve reruns); the wrappers give status 3 where the compilation failed.  (V12) And the system's assembler on
    the text the C compiler wrote, which lies in a temporary file ccXXXXXX.s: it refused that text once for the MC Test
    Set's numr10 through C in a whole check beside a defects run (2026-11-16), and the same check alone passed; the native
    engine's own assembly text is named after the program, so a refusal of what our emitter wrote is not taken for this"""
    if isinstance(err, bytes): err = err.decode(errors="replace")
    err = err or ""
    if re.search(r"/gen/[a-z0-9_]+\.a68:\d+: runtime error:|internal compiler error|during RTL pass:", err): return True
    if re.search(r"(^|/)cc[A-Za-z0-9]{6}\.s: Assembler messages:", err, re.M): return True
    return status == 3 and "stack smashing detected" in err
def flake(what, err):
    if isinstance(err, bytes): err = err.decode(errors="replace")
    flakes.append("%s: %s" % (what, ((err or "").strip().split("\n") or [""])[0][:120]))
def report_flakes():
    for f in flakes: print("FLAKE (the tool crashed, rerun) " + f)

GIB = 1 << 30
PAGE = os.sysconf("SC_PAGE_SIZE")
threading.stack_size(4 << 20)   # (under a stack limit the system gives a thread that names no size the whole limit as its stack: the watcher and the pools of the tools name one)

def env_gib(name, default):
    try: return max(0.0, float(os.environ[name]))
    except (KeyError, ValueError): return default

def meminfo(key):
    """bytes of one line of /proc/meminfo, 0 when it cannot be read"""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith(key + ":"): return int(line.split()[1]) << 10
    except (OSError, ValueError, IndexError): pass
    return 0

def limited_groups():
    """the control groups around this process that have a memory limit: (directory, limit in bytes), innermost first"""
    found = []
    try:
        with open("/proc/self/cgroup") as f:
            path = next((line.split("::", 1)[1].strip() for line in f if line.startswith("0::")), None)
    except OSError: path = None
    while path and path != "/":
        d = "/sys/fs/cgroup" + path
        try:
            with open(d + "/memory.max") as f: text = f.read().strip()
            if text != "max": found.append((d, int(text)))
        except (OSError, ValueError): pass
        path = path.rsplit("/", 1)[0]
    return found

def group_left(d, limit):
    """bytes a control group may still take: its limit less what it holds, the file cache it could give back not counted"""
    try:
        with open(d + "/memory.current") as f: used = int(f.read())
        with open(d + "/memory.stat") as f:
            for line in f:
                k, _, v = line.partition(" ")
                if k in ("inactive_file", "active_file"): used -= int(v)
    except (OSError, ValueError): return None
    return limit - used

class Watch:
    def __init__(self):
        self.me = os.getpid()
        self.groups = limited_groups()
        self.total = min([meminfo("MemTotal")] + [limit for _, limit in self.groups])
        self.where = "the control group" if self.groups and self.total < meminfo("MemTotal") else "the machine"
        self.limit = int(env_gib("PA68_CHECK_MEM_GIB", 64.0) * GIB)
        self.reserve = int(env_gib("PA68_CHECK_RESERVE_GIB", self.total / 16 / GIB) * GIB)
        self.floor = 256 << 20          # a program smaller than this is never ended for the reserve: it would give nothing back
        self.verbose = os.environ.get("PA68_CHECK_MEM_VERBOSE", "") not in ("", "0")
        self.period, self.hurry = 0.2, 0.05
        self.lock = threading.Lock()
        self.own = {}                   # a program run_limited started -> its own limit in bytes, or None for the default
        self.ended = {}                 # a program the watcher ended -> why
        self.dying = set()              # programs ended whose processes are still there (their memory is on its way back)
        self.roots = set()              # the programs seen: children of the tool
        self.foreign, self.foreign_at = set(), 0.0   # processes known not to be the tool's, looked at again every 20 s
        self.unreported = 0             # programs ended that no caller of run_limited is told about
        self.count = 0                  # programs ended
        self.peaks = {}                 # (verbose) a program -> (bytes, command)
        self.warned = 0.0
        self.fake_left = None           # (the self-test) a routine in the place of memory_left
        self.quiet = False              # a tool that expects programs to be ended (the checks of the limits) says so: those of run_limited are then not named
        self.thread = None
        self.leaving = False            # (X288) a signal ends the tool: nothing more is started

    def leave(self, sig, frame):
        """(X288) a signal that ends the tool: every program it has started ends first, whatever session it is in"""
        self.leaving = True
        for _ in range(4):   # (another thread may have been starting one)
            programs = self.scan()
            if not programs: break
            for root, (size, pids, leads) in programs.items():
                for kill, p in [(os.killpg, root)] * leads + [(os.kill, pid) for pid in pids]:
                    try: kill(p, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError): pass
            time.sleep(0.05)
        signal.signal(sig, signal.SIG_DFL)
        os.kill(self.me, sig)

    def leaves_nothing(self):
        """for the signals that would end the tool as they are; one that is ignored, or that the tool answers itself, stays so"""
        if threading.current_thread() is not threading.main_thread(): return
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            if signal.getsignal(sig) in (signal.SIG_DFL, signal.default_int_handler): signal.signal(sig, self.leave)

    def start(self, asked=False):
        """the watcher's thread, once: when a rule or the list is wanted, or a program has a limit of its own (asked)"""
        with self.lock:
            if self.thread is None and (self.limit or self.reserve or self.verbose or asked):
                self.thread = threading.Thread(target=self.run, name="memory watch", daemon=True)
                self.thread.start()

    def memory_left(self):
        """bytes still to be had: what the machine has available, or less when a control group around the tool allows less"""
        if self.fake_left: return self.fake_left()
        left = meminfo("MemAvailable")
        for d, limit in self.groups:
            g = group_left(d, limit)
            if g is not None and g < left: left = g
        return left

    def scan(self):
        """the programs running: program -> (bytes in use, its processes, whether a process group has its number).
        A process belongs to the program whose first process is its ancestor and a child of the tool; one left behind
        by its parents belongs to the program whose session it is in (the tools start programs in sessions of their own)"""
        now = time.monotonic()
        if now - self.foreign_at > 20: self.foreign, self.foreign_at = set(), now
        procs = {}
        for name in os.listdir("/proc"):
            if not name.isdigit(): continue
            pid = int(name)
            if pid in self.foreign: continue
            try:
                with open(f"/proc/{pid}/stat", "rb") as f: text = f.read()
                rest = text[text.rindex(b")") + 2:].split()
                procs[pid] = (int(rest[1]), int(rest[2]), int(rest[3]), int(rest[21]))   # parent, process group, session, resident pages
            except (OSError, ValueError, IndexError): continue
        home = {}   # process -> its program, 0: not the tool's, -1: cannot be said now (an ancestor went away between two reads)
        def program_of(pid):
            chain, p = [], pid
            while True:
                if p in home: r = home[p]; break
                if p not in procs: r = 0 if p in self.foreign or p <= 1 else -1; break
                if procs[p][0] == self.me: r = p; break
                chain.append(p); p = procs[p][0]
            if r > 0: home[r] = r
            for q in chain: home[q] = r
            return r
        programs = {}
        for pid, (parent, pgrp, session, pages) in procs.items():
            r = program_of(pid)
            if r > 0: self.roots.add(r)
        for pid, (parent, pgrp, session, pages) in procs.items():
            r = home.get(pid, 0)
            if r <= 0 and session in self.roots: r = session   # (left behind by a program that began a session: still that program's; its first process stays to be seen, ended or not, until the tool has waited for it)
            if r > 0:
                size, pids, leads = programs.get(r, (0, [], False))
                pids.append(pid)
                programs[r] = (size + pages * PAGE, pids, leads or pgrp == r)
            elif r == 0 and pid != self.me: self.foreign.add(pid)
        self.roots &= set(programs)
        self.dying &= set(programs)
        return programs

    def command(self, pid):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f: words = f.read().split(b"\0")
            text = " ".join(w.decode(errors="replace") for w in words if w)
            if not text: return f"process {pid} (ended, with processes left behind)"
            return text if len(text) <= 300 else text[:150] + " ... " + text[-140:]
        except OSError: return f"process {pid}"

    def end(self, root, programs, why):
        size, pids, leads = programs[root]
        name = self.command(root if root in pids else pids[0])
        if leads:
            try: os.killpg(root, signal.SIGKILL)
            except (ProcessLookupError, PermissionError): pass
        for pid in pids:
            try: os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError): pass
        with self.lock:
            self.ended[root] = why
            self.dying.add(root)
            self.count += 1
            if root not in self.own: self.unreported += 1
        if not (self.quiet and root in self.own): print(f"MEMORY: {name}: {why}", file=sys.stderr, flush=True)

    def tick(self):
        """one look; yields whether memory is short enough to look again soon"""
        programs = self.scan()
        if self.verbose:
            for root, (size, pids, leads) in programs.items():
                if size > self.peaks.get(root, (0, ""))[0] and size >= 64 << 20: self.peaks[root] = (size, self.command(root))
        for root, (size, pids, leads) in programs.items():
            limit = self.own.get(root) or self.limit
            if limit and size > limit and root not in self.dying:
                self.end(root, programs, f"ended by the check at {size / GIB:.1f} GiB in use: the limit for one program is {limit / GIB:g} GiB (PA68_CHECK_MEM_GIB)")
        if not self.reserve: return False
        left = self.memory_left()
        coming = sum(programs[r][0] for r in self.dying if r in programs)
        short = self.reserve - left - coming
        if short > 0:
            for root in sorted((r for r in programs if r not in self.dying), key=lambda r: -programs[r][0]):
                size = programs[root][0]
                if short <= 0 or size < self.floor: break
                self.end(root, programs, f"ended by the check at {size / GIB:.1f} GiB in use, the largest program running: {left / GIB:.1f} GiB were left of "
                                         f"{self.where}'s {self.total / GIB:.0f} and the reserve is {self.reserve / GIB:g} GiB (PA68_CHECK_RESERVE_GIB)")
                short -= size
            if short > 0 and time.monotonic() - self.warned > 30:
                self.warned = time.monotonic()
                print(f"MEMORY: {left / GIB:.1f} GiB are left of {self.where}'s {self.total / GIB:.0f} (the reserve is {self.reserve / GIB:g} GiB) "
                      f"and no program of this check holds {self.floor >> 20} MiB: something else has the memory", file=sys.stderr, flush=True)
        return left + coming < 2 * self.reserve

    def run(self):
        while True:
            try: soon = self.tick()
            except Exception as e:   # (a watcher that dies must not take the check with it, and must not die silently)
                print(f"MEMORY: the watcher met {type(e).__name__}: {e}", file=sys.stderr, flush=True); soon = False
            time.sleep(self.hurry if soon else self.period)

    def taken(self, pid):
        """forgets a program of run_limited; yields why the watcher ended it, or None"""
        with self.lock:
            self.own.pop(pid, None)
            return self.ended.pop(pid, None)

    def report(self):
        if self.verbose and self.peaks:
            for size, name in sorted(self.peaks.values(), reverse=True)[:8]: print(f"memory: {size / GIB:7.2f} GiB  {name}", file=sys.stderr)
        if self.unreported:
            print(f"MEMORY: {self.unreported} program{'s' if self.unreported > 1 else ''} ended for the memory in use: this check has failed", file=sys.stderr)
            sys.stdout.flush(); sys.stderr.flush()
            os._exit(1)

WATCH = Watch()
WATCH.leaves_nothing()
WATCH.start()
atexit.register(WATCH.report)

def watched(proc, mem_gib=None):
    """for a tool that starts a program in a session of its own and waits for it itself: the program is made known to the
    watcher (with a limit of its own, if any), and `verdict` is asked when it has ended"""
    WATCH.own[proc.pid] = int(mem_gib * GIB) if mem_gib else None
    if mem_gib: WATCH.start(asked=True)   # (a limit given for one program holds also where the environment has switched the rules off)
    return proc

def verdict(proc):
    """why the watcher ended the program, or None; the tool reports it as the outcome "memory" (a program made known
    with `watched` and ended is the tool's to report: it does not fail the tool by itself)"""
    return WATCH.taken(proc.pid)

def run_limited(cmd, limit, mem_gib=None, started=None, **kw):
    """as subprocess.run (cmd, capture_output=True, text=True, **kw); at the limit (seconds) the process group is killed and
    the result has returncode "timeout" and says so on stderr; a program the watcher ended for its memory in use has
    returncode "memory" (mem_gib: a limit for this program in the place of the default); started is called with the
    process as soon as it runs"""
    while WATCH.leaving: time.sleep(1)   # (X288: the tool is about to end)
    proc = watched(subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True,
                                    stdin=subprocess.PIPE if "input" in kw else subprocess.DEVNULL,
                                    **{k: v for k, v in kw.items() if k != "input"}), mem_gib)
    if started: started(proc)
    try:
        try:
            out, err = proc.communicate(kw.get("input"), timeout=limit)
            code = proc.returncode
        except subprocess.TimeoutExpired:
            try: os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            out, err = proc.communicate()
            code, err = "timeout", (err or "") + f"\nno end after {limit} s: {cmd[0]}\n"
    finally:
        why = verdict(proc)
    if why: code, err = "memory", (err or "") + f"\n{why}\n"
    return subprocess.CompletedProcess(cmd, code, out or "", err or "")

def self_test():
    """the watcher on programs that hold memory, and the tools on the import"""
    import tempfile
    holder = ("import os, sys, time\n"
              "open(sys.argv[3], 'w').write(str(os.getpid()))\n"
              "b = bytearray(int(sys.argv[1]) << 20)\n"
              "for i in range(0, len(b), 4096): b[i] = 1\n"
              "open(sys.argv[3] + '.held', 'w').write('held')\n"
              "print('held', flush=True)\n"
              "time.sleep(float(sys.argv[2]))\n")
    bad = []
    if not WATCH.reserve: WATCH.reserve = WATCH.total // 16   # (switched off by the environment: the test is of the watcher, not of the settings)
    WATCH.start(asked=True)
    WATCH.quiet = True
    def gone(pid):
        for _ in range(50):
            try:
                with open(f"/proc/{pid}/stat") as f:
                    if f.read().rsplit(")", 1)[1].split()[0] == "Z": return True
            except OSError: return True
            time.sleep(0.1)
        return False
    def waited(path, seconds=20):
        for _ in range(int(seconds * 20)):
            if os.path.exists(path) and os.path.getsize(path) > 0: return True
            time.sleep(0.05)
        return False
    with tempfile.TemporaryDirectory() as tmp:
        hold = os.path.join(tmp, "hold.py")
        with open(hold, "w") as f: f.write(holder)
        def held(mib, seconds, mark): return [sys.executable, hold, str(mib), str(seconds), os.path.join(tmp, mark)]
        # 1: a program over its limit is ended with everything below it; the memory is held two processes down
        start = time.time()
        p = run_limited(["/bin/sh", "-c", " ".join(held(400, 60, "one")) + " & wait"], 60, mem_gib=0.2)
        took = time.time() - start
        if p.returncode != "memory": bad.append(f"a program holding 400 MiB under a limit of 0.2 GiB came back with {p.returncode!r}")
        elif took > 20: bad.append(f"a program over its limit was ended after {took:.0f} s")
        elif not waited(os.path.join(tmp, "one"), 1) or not gone(int(open(os.path.join(tmp, "one")).read())): bad.append("the process that held the memory is still there")
        # 2: a program under its limit ends by itself
        p = run_limited(held(50, 0.6, "two"), 60, mem_gib=0.5)
        if p.returncode != 0 or "held" not in p.stdout: bad.append(f"a program holding 50 MiB under a limit of 0.5 GiB came back with {p.returncode!r}")
        # 3: memory short of the reserve: the largest program goes, the others stay
        results = {}
        def one(mib): results[mib] = run_limited(held(mib, 4, f"three{mib}"), 60).returncode
        threads = [threading.Thread(target=one, args=(mib,)) for mib in (100, 300, 200)]
        for t in threads: t.start()
        if not all(waited(os.path.join(tmp, f"three{mib}.held")) for mib in (100, 300, 200)): bad.append("the three programs of the reserve test did not start")
        else:
            before, floor, reserve = WATCH.count, WATCH.floor, WATCH.reserve
            WATCH.floor, WATCH.reserve = 64 << 20, max(reserve, GIB)
            WATCH.fake_left = lambda: WATCH.reserve - (250 << 20) if WATCH.count == before else 1 << 60
            for t in threads: t.join()
            WATCH.fake_left, WATCH.floor, WATCH.reserve = None, floor, reserve
            if results != {100: 0, 300: "memory", 200: 0}: bad.append(f"250 MiB short of the reserve with programs of 100, 300 and 200 MiB: {results}")
        # 4: a program the tool started in its own way, in no session of its own, the memory held below a shell (found
        #    as a descendant only): it is ended, and the tool fails whatever it concluded
        tool = (f"import sys; sys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r})\n"
                "import limited, subprocess\n"
                f"subprocess.run(['/bin/sh', '-c', {' '.join(held(400, 60, 'four'))!r} + ' & wait'])\n"
                "print('concluded')\n")
        start = time.time()
        p = subprocess.run([sys.executable, "-c", tool], capture_output=True, text=True, timeout=120,
                           env=dict(os.environ, PA68_CHECK_MEM_GIB="0.2", PA68_CHECK_MEM_VERBOSE=""))
        if p.returncode == 0 or "concluded" not in p.stdout or "MEMORY:" not in p.stderr or time.time() - start > 30:
            bad.append(f"a tool whose program was ended ended with status {p.returncode} after {time.time() - start:.0f} s: {p.stdout.strip()!r} {p.stderr.strip()[-200:]!r}")
        # 5: a program whose first process ends at once and leaves the one that holds the memory behind (found by its
        #    session only, and the first process may never have been seen)
        start = time.time()
        p = run_limited(["/bin/sh", "-c", " ".join(held(400, 30, "five")) + " &"], 60, mem_gib=0.2)
        if p.returncode != "memory" or time.time() - start > 20:
            bad.append(f"a program that left the process holding 400 MiB behind came back with {p.returncode!r} after {time.time() - start:.0f} s")
        # 6: (X288) a tool that is ended by a signal while two threads of it wait for programs: neither these nor what they
        #    have started below them, one of it in a session of its own, runs on, and the tool ends by the signal
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            marks = [os.path.join(tmp, f"six{sig.name}{k}") for k in range(3)]
            below = f"import subprocess, sys; subprocess.Popen({held(1, 60, os.path.basename(marks[1]))!r}, start_new_session=True).wait()"
            tool = (f"import sys; sys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r})\n"
                    "import limited, threading\n"
                    f"for c in ({held(1, 60, os.path.basename(marks[0]))!r}, [sys.executable, '-c', {below!r}], ['/bin/sh', '-c', {' '.join(held(1, 60, os.path.basename(marks[2])))!r} + ' & wait']):\n"
                    "    t = threading.Thread(target=limited.run_limited, args=(c, 60)); t.start()\n"
                    "t.join()\n")
            t = subprocess.Popen([sys.executable, "-c", tool], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                 preexec_fn=lambda: [signal.signal(x, signal.SIG_DFL) for x in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)])   # (a check that runs in the background has them ignored)
            if not all(waited(m + ".held") for m in marks): bad.append(f"the programs of the tool ended by {sig.name} did not start")
            t.send_signal(sig)
            try: said = t.communicate(timeout=20)[1]
            except subprocess.TimeoutExpired: t.kill(); said = t.communicate()[1] + " (it did not end)"
            left = [m for m in marks if os.path.exists(m) and not gone(int(open(m).read()))]
            if t.returncode != -sig or left: bad.append(f"a tool ended by {sig.name} came back with {t.returncode} and left {len(left)} of 3 programs running: {said.strip()[-200:]!r}")
            for m in left: os.kill(int(open(m).read()), signal.SIGKILL)
    # 7: every tool that starts programs has the watcher
    here = os.path.dirname(os.path.abspath(__file__))
    for name in sorted(os.listdir(here)):
        if name.endswith(".py") and name != "limited.py":
            with open(os.path.join(here, name)) as f: text = f.read()
            if "subprocess" in text and "import limited" not in text and "from limited import" not in text and "no memory watch:" not in text:
                bad.append(f"{name} starts programs and does not import limited (or say `no memory watch:` and why)")
    for line in bad: print("LIMITED FAIL " + line)
    print(f"limited: the watcher on 5 kinds of program, the end of a tool by 3 signals, the tools' imports: {len(bad)} failures")
    return 1 if bad else 0

if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        sys.exit(self_test())
    print(__doc__); sys.exit(2)
