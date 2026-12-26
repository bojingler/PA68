#!/usr/bin/env python3
"""Checks the debug information of natively compiled programs (pa68nc -g; doc/native/debugging.md) with gdb: what gdb shows is
the value, or that there is none.

Usage: debug-check.py --nc PA68NC [--flags "..."] [--opt] [--jobs N] [--env NAME=VALUE]... [--generate SEED COUNT] [FILE...]

A test is a program with comments that say what gdb shows at their line, before the line runs:

    count := 3;   # gdb count => 8 #   # gdb row[2] => 9 #
    # gdb @3 i => 3 #         where the line is reached for the third time
    # gdb ^1 n => 4 #         one frame up (the caller)
    # gdb break work => 12 #  the line, or lines, where `break work` stops
    # gdb each work n => 5 #  at every instruction of the routine work from its first to its last, the first time it is called:
    #                         5 or none, and 5 once at least; ^1: of the caller; {DPAR FOR body}: a name of several words
    # gdb each work at 7 n => 5 #  the same, at the instructions of line 7
    # gdb $ whatis count => type = INT #   the output of a command, its lines joined by "; ", every # as @

`none` as the text stands for every way in which gdb says that it has no value: <optimized out>, no symbol of the name in the
current context, no frame of the routine around, a place that cannot be read, <incomplete type>.  Of several texts with ` | ` between them any is right.  With --opt `none` is right for any value, and nothing else is; the
questions one frame up are left out, since a caller may hold the routine in its own text, and so is a line of which no code is
left: gdb stops at the next one.

The flags of a test stand in FILE.flags beside it (@DIR: its directory), its input in FILE.in.  For every program the tool also
asserts that
- the sections that are loaded are, byte for byte, those of the program compiled without -g;
- readelf, and llvm-dwarfdump --verify where it is installed, find nothing wrong with the description, its ranges lie one in the
  other or beside each other, and every place in its range (ranges_wrong);
- gdb says nothing about the description while it reads all of it (complaints)."""
import argparse, concurrent.futures, json, os, re, shutil, subprocess, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts; stack sizes for the threads)

MARK = re.compile(r"#\s*gdb\s+(?:@(\d+)\s+)?(?:\^(\d+)\s+)?(\$\s*)?(.*?)\s*=>\s*(.*?)\s*#")
NONE = ("<optimized out>", "<incomplete type>", "No symbol ", "value has been optimized out", "No frame is currently executing in block", "Location address is not set", "Attempt to take address of value not located in memory", "Invalid data type for function to be called")
NO_PLACE = re.compile(r"Cannot access memory at address 0xa68[0-9a-f]{13}\b")   # (the place that the description gives to a row or a structure with a row that has none)
IN_GDB = r'''
import gdb, json, os
plan = json.load(open(os.environ["PA68_DEBUG_PLAN"])); found = []
def tell(what, *rest): found.append([what, *rest])
def ask(kind, text):
    if kind == "break":
        try: b = gdb.Breakpoint(text, internal=True); lines = sorted(l.source[1] for l in b.locations); b.delete(); return ", ".join(map(str, lines)) or "nowhere"
        except gdb.error as e: return "error: " + str(e)
    try:
        out = gdb.execute(("print " if kind == "value" else "") + text, to_string=True)
        return "; ".join(l.strip() for l in out.strip().splitlines())
    except gdb.error as e: return "error: " + str(e)
for c in ("set pagination off", "set confirm off", "set width 0", "set height 0", "set debuginfod enabled off", "set print elements 0", "set max-value-size unlimited",
          "set print repeats unlimited"): gdb.execute(c)
class Stop(gdb.Breakpoint):
    def __init__(self, line): super().__init__(f"{plan['file']}:{line}", internal=False); self.at = line; self.n = 0
    def stop(self):
        frame = gdb.selected_frame()
        if frame.find_sal().line != self.at: return False   # (a line without code of its own: gdb takes the next one)
        self.n += 1
        if self.n == 1:   # (whatever is seen here is read once: gdb says so where it cannot, and does not end)
            for c in ("info locals", "info args", "backtrace -full 2"):
                got = ask("command", c)
                if got.startswith("error: "): tell("trouble", f"{self.at}: {c}: {got}")
        for q in plan["asks"].get(str(self.at), []):
            if q["hit"] == self.n or q["hit"] == 0:
                for _ in range(q["up"]): gdb.execute("up", to_string=True)
                tell("answer", q["id"], self.n, ask(q["kind"], q["text"].replace("; ", ";")))
                gdb.Frame.select(frame)
        return False
stops = [Stop(int(l)) for l in plan["asks"]]
for s in stops:
    if s.pending: tell("trouble", f"no place for a stop at line {s.at}")
try:
    gdb.execute("run < " + plan["input"] + " > " + plan["output"])
except gdb.error as e: tell("trouble", "run: " + str(e))
try: status = int(gdb.parse_and_eval("$_exitcode"))
except (gdb.error, ValueError): status = None
for s in stops:
    if s.n == 0: tell("elsewhere", s.at)
tell("status", status)
json.dump(found, open(plan["result"], "w"))
'''

IN_STEPS = IN_GDB[:IN_GDB.index("class Stop")] + r'''
starts = {}   # (made before the program runs: in a frame the name would be that of the variable)
for name in plan["each"]:
    if gdb.lookup_global_symbol(name) is None: tell("no routine", name)
    else: starts[name] = gdb.Breakpoint(f"*&'{name}'", internal=True); starts[name].enabled = False
for name, start in starts.items():
    asks = plan["each"][name]; start.enabled = True; gdb.execute("run < " + plan["input"] + " > " + plan["output"], to_string=True); start.delete(); first = gdb.selected_frame().pc()
    seen = {q["id"]: {} for q in asks}; steps = 0
    while steps < 4000:
        frame = gdb.selected_frame()
        if frame.name() != name: break
        for q in asks:
            if q["at"] and frame.find_sal().line != q["at"]: continue
            for _ in range(q["up"]): gdb.execute("up", to_string=True)
            seen[q["id"]].setdefault(ask("value", q["text"]), hex(frame.pc() - first))
            frame.select()
        gdb.execute("nexti", to_string=True); steps += 1
    tell("steps", name, steps)
    for i, values in seen.items(): tell("values", i, values)
    gdb.execute("kill", to_string=True)
json.dump(found, open(plan["result"], "w"))
'''

def run(cmd, **kw):
    kw.setdefault("timeout", 300); kw.setdefault("stdin", subprocess.DEVNULL)
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", **kw)

def loaded_sections(obj):
    """the contents of the sections of an object that are loaded, by name"""
    out = {}
    for l in run(["objdump", "-h", "-w", obj]).stdout.splitlines():
        m = re.match(r"\s*\d+\s+(\S+)\s+([0-9a-f]+)\s+[0-9a-f]+\s+[0-9a-f]+\s+[0-9a-f]+\s+\S+\s+(.*)", l)
        if m and "ALLOC" in m.group(3): out[m.group(1)] = (int(m.group(2), 16), "CONTENTS" in m.group(3))
    with tempfile.TemporaryDirectory() as d:
        for name, (size, has) in list(out.items()):
            if not has: out[name] = size; continue
            f = os.path.join(d, "s"); run(["objcopy", "-O", "binary", "--set-section-flags", f"{name}=alloc,contents,load", "-j", name, obj, f])
            out[name] = open(f, "rb").read() if os.path.exists(f) else size
            if os.path.exists(f): os.remove(f)
    return out

def ranges_wrong(obj):
    """what is wrong with the ranges of the entries of an object: a block lies in what holds it, two blocks beside each other share no
    instruction (else gdb takes one of them), and a variable has its places in the range that declares it"""
    def lists(what):   # by offset: the pairs of addresses
        out, at = {}, None
        for l in run(["readelf", "-W", "--debug-dump=" + what, obj]).stdout.splitlines():
            m = re.match(r"\s*([0-9a-f]{8}) ([0-9a-f]{16}) ([0-9a-f]{16})", l)
            if m and "DW_OP_const8u" in l: continue   # (no place: said for the whole routine)
            if m: at = int(m.group(1), 16) if at is None else at; out.setdefault(at, []).append((int(m.group(2), 16), int(m.group(3), 16)))
            elif "End of list" in l: at = None
        return out
    ranges, places, wrong, up, last, e = lists("Ranges"), lists("loc"), [], [], {}, None
    number = lambda text: int(re.sub(r"\(\w+\) *", "", text).split()[0], 16)
    entries = []
    for l in run(["readelf", "-W", "--debug-dump=info", obj]).stdout.splitlines():
        m = re.match(r"\s*<([0-9a-f]+)><([0-9a-f]+)>: Abbrev Number: \d+ \((\w+)\)", l)
        if m: e = dict(depth=int(m.group(1), 16), at=m.group(2), tag=m.group(3)); del up[e["depth"]:]; e["up"] = up[-1] if up else None; up.append(e); entries.append(e); continue
        m = re.match(r"\s*<[0-9a-f]+>\s+(DW_AT_\w+)\s*:\s*(.*)", l)
        if m and e is not None: e[m.group(1)] = m.group(2)
        elif "Abbrev Number: 0" in l: e = None
    held = lambda inner, outer: all(lo == hi or any(a <= lo and hi <= b for a, b in outer) for lo, hi in inner)
    def merged(rs):
        out = []
        for lo, hi in sorted(rs):
            if out and lo <= out[-1][1]: out[-1] = (out[-1][0], max(hi, out[-1][1]))
            else: out.append((lo, hi))
        return out
    kids, blocks = {}, 0
    for e in entries:
        if e["tag"] in ("DW_TAG_subprogram", "DW_TAG_lexical_block"):
            if "DW_AT_low_pc" in e: lo = number(e["DW_AT_low_pc"]); e["r"] = [(lo, lo + number(e["DW_AT_high_pc"]))]
            else: e["r"] = merged(ranges.get(number(e["DW_AT_ranges"]), [])) if "DW_AT_ranges" in e else []
        if e["tag"] == "DW_TAG_lexical_block":
            blocks += 1; kids.setdefault(e["up"]["at"], []).append(e)
            if not held(e["r"], e["up"]["r"]): wrong.append(f"block <{e['at']}> goes beyond what holds it")
        if "DW_AT_location" in e and e["up"] is not None and "r" in e["up"]:
            if not held(places.get(number(e["DW_AT_location"]), []), e["up"]["r"]) and e["up"]["tag"] == "DW_TAG_lexical_block": e["out"] = True; wrong.append(f"{e.get('DW_AT_name', '?').split(') ')[-1]} <{e['at']}> has a place outside its block")
    for ks in kids.values():
        spans = sorted((lo, hi, k["at"]) for k in ks for lo, hi in k["r"] if lo < hi)
        for (_, hi, a), (lo, _, b) in zip(spans, spans[1:]):
            if lo < hi: wrong.append(f"blocks <{a}> and <{b}>, one beside the other, share instructions")
    return blocks, wrong

def asks_of(path):
    asks, each, n = {}, {}, 0
    for k, l in enumerate(open(path, encoding="utf-8"), 1):
        for m in MARK.finditer(l):
            n += 1
            if m.group(4).startswith("each "):
                name, text = re.match(r"each\s+(?:\{(.*?)\}|(\S+))\s+(.*)", m.group(4)).group(1, 2, 3)[0] or m.group(4).split()[1], re.sub(r"^each\s+(\{.*?\}|\S+)\s+", "", m.group(4)); at = re.match(r"at (\d+) ", text); text = text[at.end():] if at else text; each.setdefault(name, []).append(dict(id=n, line=k, at=int(at.group(1)) if at else 0, up=int(m.group(2) or 0), text=text, want=m.group(5))); continue
            asks.setdefault(str(k), []).append(dict(id=n, hit=int(m.group(1) or 1), up=int(m.group(2) or 0), kind="command" if m.group(3) else "break" if m.group(4).startswith("break ") else "value", text=m.group(4).removeprefix("break "), want=m.group(5)))
    return asks, each, n

def says_none(got): return any(s in got for s in NONE) or NO_PLACE.search(got) is not None
def told(got): return re.sub(r"0x[0-9a-f]+ in ", "", re.sub(r"^\$\d+ = ", "", got)).replace("#", "@").replace("; (More stack frames follow...)", "")   # (a comment of the program cannot hold its mark)

def check(a, path, env):
    problems = []; base = os.path.basename(path); d = tempfile.mkdtemp(prefix="pa68debug.")
    try:
        flags = a.flags.split() + (["--opt"] if a.opt else [])
        if os.path.exists(path[:-4] + ".flags"): flags += open(path[:-4] + ".flags").read().replace("@DIR", os.path.dirname(os.path.abspath(path))).split()
        shutil.copy(path, os.path.join(d, base))
        for f in ("plain", "debug"):
            r = run([a.nc] + (["-g"] if f == "debug" else []) + flags + [base, "-o", f], cwd=d, env=env)
            if r.returncode != 0: return path, [f"compilation of the {f} program: {r.stderr.strip()[:300]}"], 0, 0
        one, two = loaded_sections(os.path.join(d, "plain.o")), loaded_sections(os.path.join(d, "debug.o"))
        for s in sorted(set(one) | set(two)):
            if one.get(s) != two.get(s): problems.append(f"section {s} differs with -g")
        r = run(["readelf", "--debug-dump=info,abbrev,loc,Ranges,decodedline,frames", "-W", os.path.join(d, "debug")])
        bad = [l for l in (r.stderr + r.stdout).splitlines() if re.search(r"^readelf: |<corrupt|^\s*<[0-9a-f]+>\s+DW_AT_(?!name|language)\w+\s*:.*(\(Unknown|Unknown AT|User defined)|Unrecognized|unknown DW", l)]
        if bad: problems.append(f"readelf: {bad[0][:200]} ({len(bad)} lines)")
        r = run(["readelf", "--debug-dump=info", os.path.join(d, "debug.o")]); lang = [l.split(":", 1)[1].split()[0] for l in r.stdout.splitlines() if "DW_AT_language" in l]
        if lang != ["68"]: problems.append(f"the language of the units is {lang}, not that of ALGOL 68 (0x44)")
        blocks, wrong = ranges_wrong(os.path.join(d, "debug.o"))
        if wrong or blocks < 10: problems.append(f"the ranges, {blocks} blocks: " + "; ".join(wrong[:3] or ["too few"]))
        dump = shutil.which("llvm-dwarfdump")
        if dump:
            r = run([dump, "--verify", os.path.join(d, "debug.o")])
            if r.returncode != 0: problems.append("llvm-dwarfdump: " + (r.stdout + r.stderr).strip()[-300:])
        asks, each, n = asks_of(path)
        if n == 0: problems.append("the program asks nothing")
        given = path[:-4] + ".in"
        plan = dict(file=base, asks=asks, input=os.path.abspath(given) if os.path.exists(given) else "/dev/null", output=os.path.join(d, "out"), result=os.path.join(d, "result"))
        json.dump(plan, open(os.path.join(d, "plan"), "w")); open(os.path.join(d, "in_gdb.py"), "w").write(IN_GDB)
        # (the object alone, every unit read whole: what gdb complains of is ours, not a library's)
        r = run(["gdb", "-nx", "-batch", "-iex", "set debuginfod enabled off", "-iex", "set complaints 1000", "-readnow", os.path.join(d, "debug.o")], cwd=d, env=env)
        bad = [l for l in (r.stdout + r.stderr).splitlines() if l.strip() and ".debug_line address at offset" not in l]   # (the object is not linked: its text begins at 0)
        if bad: problems.append(f"gdb reads the object: {bad[0][:300]} ({len(bad)} lines)")
        r = run(["gdb", "-nx", "-batch", "-x", os.path.join(d, "in_gdb.py"), os.path.join(d, "debug")], cwd=d, env=dict(env, PA68_DEBUG_PLAN=os.path.join(d, "plan")))
        for l in (r.stdout + r.stderr).splitlines():
            if re.search(r"internal-error|Traceback", l, re.I): problems.append("gdb: " + l.strip()[:200])
        if not os.path.exists(plan["result"]): return path, problems + ["gdb: " + (r.stdout + r.stderr).strip()[-400:]], n, 0
        answers, shown, elsewhere = {}, 0, set()
        for x in json.load(open(plan["result"])):
            if x[0] == "trouble": problems.append(x[1])
            elif x[0] == "elsewhere": elsewhere.add(str(x[1]))
            elif x[0] == "answer": answers[x[1]] = x[3]
            elif x[0] == "status": status = x[1]
        r = run([os.path.join(d, "plain")], cwd=d, env=env, stdin=open(plan["input"]))
        if status != r.returncode: problems.append(f"status {status} under gdb with -g, {r.returncode} without")
        out = open(plan["output"], errors="replace").read()
        if out != r.stdout: problems.append("the output under gdb with -g is not that of the program without")
        if not a.opt: problems += [f"{l}: gdb does not stop there" for l in sorted(elsewhere, key=int)]
        for line, qs in asks.items():
            if line in elsewhere: continue
            for q in qs:
                if a.opt and (q["up"] or q["text"].startswith("bt")): continue   # (a caller may have the routine in place: the frames are others)
                got = answers.get(q["id"])
                if got is None and a.opt: continue   # (the turns of a routine in one place)
                if got is None: problems.append(f"{line}: {q['text']}: the line is not reached {q['hit']} times"); continue
                got = told(got); shown += not says_none(got)
                due = q["want"].split(" | ")
                good = got in due or (says_none(got) and ("none" in due or a.opt)) or (a.opt and q["kind"] == "break")   # (a routine that stands in its callers alone has no text)
                if not good: problems.append(f"{line}: {q['text']}: gdb shows {got}, due is {q['want']}")
        if each:
            os.remove(plan["result"]); json.dump(dict(plan, each=each), open(os.path.join(d, "plan"), "w")); open(os.path.join(d, "in_gdb.py"), "w").write(IN_STEPS)
            r = run(["gdb", "-nx", "-batch", "-x", os.path.join(d, "in_gdb.py"), os.path.join(d, "debug")], cwd=d, env=dict(env, PA68_DEBUG_PLAN=os.path.join(d, "plan")))
            if not os.path.exists(plan["result"]): return path, problems + ["gdb, an instruction at a time: " + (r.stdout + r.stderr).strip()[-400:]], n, shown
            told_of = {q["id"]: (name, q) for name, qs in each.items() for q in qs}
            for x in json.load(open(plan["result"])):
                if x[0] == "no routine" and not a.opt: problems.append(f"gdb knows no routine {x[1]}")
                elif x[0] == "steps" and x[2] < 5: problems.append(f"{x[1]}: {x[2]} instructions only")
                elif x[0] == "values":
                    name, q = told_of[x[1]]; due = q["want"].split(" | "); right = 0
                    for got, at in x[2].items():
                        got = told(got)
                        if got in due: right += 1
                        elif not says_none(got): problems.append(f"{q['line']}: at {name}+{at}: {q['text']}: gdb shows {got}, due is {q['want']} or none")
                    shown += right > 0
                    if right == 0 and not a.opt: problems.append(f"{q['line']}: {q['text']} is shown at no instruction of {name}")
        return path, problems, n, shown
    except subprocess.TimeoutExpired as e: return path, problems + [f"no end within {e.timeout} s: {' '.join(e.cmd)[:100]}"], 0, 0
    finally: shutil.rmtree(d, ignore_errors=True)

# ---- the program through C: its lines are those of the source ----
C_LINES = r'''
import gdb, json, os
plan = json.load(open(os.environ["PA68_DEBUG_PLAN"])); hits = {}
for c in ("set pagination off", "set confirm off", "set debuginfod enabled off"): gdb.execute(c)
class Stop(gdb.Breakpoint):
    def __init__(self, line):
        super().__init__(f"{plan['file']}:{line}", internal=False); self.at = line; hits[line] = 0
        self.mine = any(l.source and l.source[1] == line for l in self.locations)   # (else gdb takes the next line that has code)
    def stop(self): hits[self.at] += self.mine; return False
for l in plan["asks"]: Stop(int(l))
gdb.execute("run < " + plan["input"] + " > " + plan["output"])
json.dump(hits, open(plan["result"], "w"))
'''
def check_c(a, path, env):
    """the lines of the test at which gdb stops in the program made through C; its loaded sections are those without -g"""
    problems = []; base = os.path.basename(path); d = tempfile.mkdtemp(prefix="pa68debug.")
    try:
        flags = a.flags.split()
        if os.path.exists(path[:-4] + ".flags"): flags += open(path[:-4] + ".flags").read().replace("@DIR", os.path.dirname(os.path.abspath(path))).split()
        shutil.copy(path, os.path.join(d, base))
        for f in ("plain", "debug"):
            r = run([a.cc] + (["-g"] if f == "debug" else []) + flags + [base, "-o", f], cwd=d, env=env)
            if r.returncode != 0: return path, [f"compilation of the {f} program through C: {r.stderr.strip()[:300]}"], 0, 0
        one, two = loaded_sections(os.path.join(d, "plain.o")), loaded_sections(os.path.join(d, "debug.o"))
        for s in sorted(set(one) | set(two)):
            if one.get(s) != two.get(s): problems.append(f"through C: section {s} differs with -g")
        asks, _, _ = asks_of(path); given = path[:-4] + ".in"
        plan = dict(file=base, asks=list(asks), input=os.path.abspath(given) if os.path.exists(given) else "/dev/null", output=os.path.join(d, "out"), result=os.path.join(d, "result"))
        json.dump(plan, open(os.path.join(d, "plan"), "w")); open(os.path.join(d, "in_gdb.py"), "w").write(C_LINES)
        r = run(["gdb", "-nx", "-batch", "-x", os.path.join(d, "in_gdb.py"), os.path.join(d, "debug")], cwd=d, env=dict(env, PA68_DEBUG_PLAN=os.path.join(d, "plan")))
        if not os.path.exists(plan["result"]): return path, problems + ["gdb, through C: " + (r.stdout + r.stderr).strip()[-300:]], 0, 0
        hits = json.load(open(plan["result"])); return path, problems, sum(n > 0 for n in hits.values()), len(hits)
    except subprocess.TimeoutExpired as e: return path, problems + [f"through C: no end within {e.timeout} s"], 0, 0
    finally: shutil.rmtree(d, ignore_errors=True)

# ---- generated programs: what gdb shows against what the program prints at the same line ----
class Gen:
    """A program of nested ranges, loops, choices, jumps and routines over few names, so that they hide one another.  At a stop, a
    line of its own, it prints every name that is seen and elaborated there; the names seen but not elaborated must have
    no value in gdb.  At a call it does so before the call, so that the callee can be asked one frame up."""
    NAMES = ["a", "b", "c", "n", "count", "max_value", "text", "x"]
    MODES = ["INT", "REAL", "BOOL", "CHAR", "STRING", "[] INT", "Pair", "LONG INT", "BITS", "REF INT"]
    def __init__(self, rnd): self.r = rnd; self.lines = []; self.stops = {}; self.depth = 0; self.routines = []; self.size = 0; self.loops = 0; self.labels = 0
    def put(self, t): self.lines.append("  " * (self.depth + 1) + t); return len(self.lines)
    def value(self, m, scope):
        r = self.r; ints = [n for n, (k, var) in self.known(scope).items() if k == "INT"]
        if m == "INT": return r.choice([str(r.randrange(0, 1000)), f"- {r.randrange(1, 99)}"] + ([f"{r.choice(ints)} + {r.randrange(9)}"] * 2 if ints else []))
        if m == "REAL": return r.choice(["0.1", "2.5", "1.0e10", f"{r.randrange(99)}.25", "- 0.75"])
        if m == "BOOL": return r.choice(["TRUE", "FALSE"])
        if m == "CHAR": return '"' + r.choice("qwertz") + '"'
        if m == "STRING": return '"' + "".join(r.choice("abcXYZ") for _ in range(r.randrange(0, 7))) + '"'
        if m == "[] INT": return "(" + ", ".join(str(r.randrange(100)) for _ in range(r.randrange(2, 5))) + ")"
        if m == "Pair": return f"({r.randrange(50)}, {r.randrange(9)}.5)"
        if m == "LONG INT": return r.choice(["long max int", "- long max int - LONG 1", f"LONG {r.randrange(10**12)}"])
        if m == "BITS": return f"16r{r.randrange(1 << 32):x}"
        if m == "REF INT": return f"HEAP INT := {r.randrange(1000)}"
    def shown(self, n, m, var):   # the text the program prints of a value
        if m == "INT": return f"whole ({n}, 0)"
        if m == "LONG INT": return f"whole ({n}, 0)"
        if m == "REAL": return f"float ({n}, 26, 17, 4)"
        if m == "BOOL": return f'({n} | "true" | "false")'
        if m == "CHAR": return f"whole (ABS {n}, 0)"
        if m == "STRING": return f"{n}"
        if m == "[] INT": return f"row ({n})"
        if m == "Pair": return f'whole (left OF {n}, 0) + "/" + float (right OF {n}, 26, 17, 4)'
        if m == "BITS": return f"whole (ABS ({n} SHR 1), 0) + ({n} = (({n} SHR 1) SHL 1) | \"e\" | \"o\")"
        if m == "REF INT": return f"whole ({n}, 0)"
    def known(self, scope):   # the names seen here that are elaborated: scope is a list of ranges, each {name: [mode, variable, elaborated, routine]}
        out = {}; hidden = set()
        for rng in reversed(scope):
            for n, d in rng.items():
                if n not in hidden and d[2]: out[n] = (d[0], d[1])
            hidden |= set(rng)
        return out
    def record(self, scope, routine):
        seen, items, absent = {}, [], []
        for rng in reversed(scope):
            for n, d in rng.items():
                if n in seen: continue
                seen[n] = d
                if d[2]: items.append((n, d[0], d[1], d[3] == routine, d[1] and any(d is o for o in self.outer.values())))
                else: absent.append(n)
        line = len(self.lines) + 1
        text = f'print (("@{line}"' + "".join(f', "|{n}=", {self.shown(n, m, v)}' for n, m, v, o, c in items) + ", newline))"
        self.stops[line] = dict(items=[(n, m, o, c) for n, m, v, o, c in items], absent=absent)
        return text
    def clause(self, scope, routine):
        """a serial clause: declarations and statements mixed; its names are known from its beginning"""
        r = self.r; rng = {}; plan = []
        for _ in range(r.randrange(1, 5)):
            n = r.choice(self.NAMES)
            if n in rng: continue
            m = r.choice(self.MODES); var = r.random() < 0.6 and m not in ("REF INT",)
            rng[n] = [m, var, False, routine]; plan.append(("decl", n))
        for _ in range(r.randrange(1, 4)): plan.append(("stat", None))
        r.shuffle(plan); scope = scope + [rng]
        for k, n in plan:
            self.size += 1
            if k == "decl":
                m, var, _, _ = rng[n]; v = self.value(m, scope)
                if var and m == "[] INT": k2 = v.count(",") + 1; self.put(f"[1 : {k2}] INT {n} := {v};")
                elif var: self.put(f"{m} {n} := {v};")
                else: self.put(f"{m} {n} = {v};")
                rng[n][2] = True
                if r.random() < 0.6: self.put(self.record(scope, routine) + ";")
            else: self.statement(scope, routine)
        self.put(self.record(scope, routine))
    def statement(self, scope, routine):
        r = self.r; kn = self.known(scope); vars_ = [n for n, (m, v) in kn.items() if v and m == "INT"]
        k = r.randrange(8) if self.size < 60 and self.depth < 6 else 7
        if k == 0:
            self.loops += 1; i = r.choice(self.NAMES); self.put(f"FOR {i} TO {r.randrange(1, 4)} DO"); self.depth += 1
            self.clause(scope + [{i: ["INT", False, True, routine]}], routine); self.depth -= 1; self.put("OD;")
        elif k == 1:
            self.put("BEGIN"); self.depth += 1; self.clause(scope, routine); self.depth -= 1; self.put("END;")
        elif k == 2:
            self.put(f"IF {r.choice(['TRUE', 'zero = 0', 'zero = 1'])} THEN"); self.depth += 1; self.clause(scope, routine); self.depth -= 1
            self.put("ELSE"); self.depth += 1; self.clause(scope, routine); self.depth -= 1; self.put("FI;")
        elif k == 3:
            n1, n2 = r.sample(self.NAMES, 2); self.put(f"CASE UNION (INT, STRING) (({'zero = ' + str(r.randrange(2))} | {r.randrange(99)} | \"uv\")) IN")
            self.put(f"(INT {n1}): ("); self.depth += 1; self.clause(scope + [{n1: ["INT", False, True, routine]}], routine); self.depth -= 1; self.put("),")
            self.put(f"(STRING {n2}): ("); self.depth += 1; self.clause(scope + [{n2: ["STRING", False, True, routine]}], routine); self.depth -= 1; self.put(") ESAC;")
        elif k == 4 and self.routines:
            self.call(scope, routine, *r.choice(self.routines))
        elif k == 5:   # a jump over what a clause declares, and one back
            self.labels += 1; l = f"l{self.labels}"; self.put("BEGIN INT turn := 0;"); self.depth += 1; self.put(f"{l}: turn := turn + 1;")
            self.put("BEGIN"); self.depth += 1; self.clause(scope, routine); self.depth -= 1; self.put("END;"); self.put(f"IF turn < 2 THEN {l} FI"); self.depth -= 1; self.put("END;")
        elif vars_: n = r.choice(vars_); self.put(f"{n} := {n} + {r.randrange(1, 9)};")
        else: self.put("zero := 0;")
    def call(self, scope, routine, f, modes):   # the names are printed on the line of the call, for the stops one frame further down
        line = self.record(scope, routine); self.put(f"{line}; {f} ({', '.join(['deep - 1'] + [self.value(m, scope) for m in modes])});")
    def routine(self, scope, outer):
        r = self.r; f = f"p{len(self.routines) + 1}"; names = r.sample(self.NAMES, r.randrange(1, 5)); modes = [r.choice([m for m in self.MODES if m != "REF INT"]) for _ in names]
        params = {n: [m, False, True, f] for n, m in zip(names, modes)}
        self.put(f"PROC {f} = (INT deep{''.join(f', {m} {n}' for n, m in zip(names, modes))}) VOID:"); self.depth += 1
        self.routines.append((f, modes)); self.put("IF deep > 0 THEN"); self.depth += 1; self.clause(scope + [params], f); self.depth -= 2; self.put("FI;")
    def program(self):
        self.lines += ["BEGIN", "  MODE Pair = STRUCT (INT left, REAL right); INT zero := 0; INT deep = 3;",
                       '  PROC row = ([] INT r) STRING: (STRING s := ""; FOR k FROM LWB r TO UPB r DO s := s + whole (r[k], 0) + "," OD; s);']
        outer = {n: [m, True, False, "main"] for n, m in zip(self.r.sample(self.NAMES, 3), self.r.sample([m for m in self.MODES if m not in ("REF INT", "[] INT")], 3))}
        self.outer = outer
        for n, d in outer.items(): self.put(f"{d[0]} {n} := {self.value(d[0], [])};"); d[2] = True
        for _ in range(self.r.randrange(1, 4)): self.size = 0; self.routine([outer], "main")
        self.put("BEGIN"); self.depth += 1; scope = [outer]
        for f, modes in self.routines:
            self.size = 0; self.put("BEGIN"); self.depth += 1; self.clause(scope, "main"); self.depth -= 1; self.put("END;"); self.call(scope, "main", f, modes)
        self.size = 0; self.put("BEGIN"); self.depth += 1; self.clause(scope, "main"); self.depth -= 1; self.put("END"); self.depth -= 1; self.put("END"); self.lines.append("END")
        return "\n".join(self.lines) + "\n"

GEN_GDB = IN_GDB[:IN_GDB.index("class Stop")] + r'''
class Stop(gdb.Breakpoint):
    def __init__(self, line): super().__init__(f"{plan['file']}:{line}", internal=False); self.at = line; self.enabled = True
    def stop(self):
        q = plan["stops"][str(self.at)]; frame = gdb.selected_frame()
        if frame.find_sal().line != self.at: return False   # (a line without code: gdb takes the next one)
        mine = {n: ask("value", n) for n in q["names"]}; up_line, up = 0, {}
        if q["in_routine"]:
            gdb.execute("up", to_string=True); up_line = gdb.selected_frame().find_sal().line
            for n in plan["stops"].get(str(up_line), {}).get("names", []): up[n] = ask("value", n)
            gdb.Frame.select(frame)
        depth = 0; f = frame
        while f is not None and f.name() != "program": depth += 1; f = f.older()
        found.append(["stop", self.at, mine, up_line, up, depth]); return False
for l in plan["stops"]: Stop(int(l))
try: gdb.execute("run < /dev/null > " + plan["output"])
except gdb.error as e: tell("trouble", "run: " + str(e))
json.dump(found, open(plan["result"], "w"))
'''

def same(mode, printed, got):
    """whether gdb's text got is the value that the program printed"""
    try:
        if mode in ("INT", "LONG INT"): return int(got) == int(printed)
        if mode == "REAL": return float(got) == float(printed.replace(" ", ""))
        if mode == "BOOL": return got == printed
        if mode == "CHAR": return got.split()[0] == printed
        if mode == "STRING": return got == (f'U"{printed}"' if printed else "<not allocated>")
        if mode == "[] INT": return [int(x) for x in got.strip("{}").split(",")] == [int(x) for x in printed.split(",") if x]
        if mode == "Pair": m = re.fullmatch(r"\{left = (\S+), right = (\S+)\}", got); a, b = printed.split("/"); return int(m.group(1)) == int(a) and float(m.group(2)) == float(b.replace(" ", ""))
        if mode == "BITS": return int(got) == int(printed[:-1]) * 2 + (printed[-1] == "o")
        if mode == "REF INT": return re.fullmatch(r"\((const )?REF INT\) 0x[0-9a-f]+", got) is not None
    except (ValueError, AttributeError, IndexError): return False

def generated(a, seed, env):
    """one generated program: problems, values asked, values shown, values that had to be shown and were not"""
    import random
    g = Gen(random.Random(seed)); text = g.program(); d = tempfile.mkdtemp(prefix="pa68debug."); path = f"generated program {seed}"; keep = a.keep
    try:
        f = os.path.join(d, "g.a68"); open(f, "w").write(text)
        r = run([a.nc, "-g"] + a.flags.split() + (["--opt"] if a.opt else []) + ["g.a68", "-o", "g"], cwd=d, env=env)
        if r.returncode != 0: return path, [f"compilation: {r.stderr.strip()[:400]}"], 0, 0, 0
        begin = next(k for k, l in enumerate(g.lines, 1) if l == "  BEGIN")
        stops = {str(l): dict(names=[n for n, *_ in q["items"]] + q["absent"], in_routine=l < begin) for l, q in g.stops.items()}
        plan = dict(file="g.a68", stops=stops, output=os.path.join(d, "out"), result=os.path.join(d, "result")); json.dump(plan, open(os.path.join(d, "plan"), "w"))
        open(os.path.join(d, "in_gdb.py"), "w").write(GEN_GDB)
        r = run(["gdb", "-nx", "-batch", "-x", os.path.join(d, "in_gdb.py"), os.path.join(d, "g")], cwd=d, env=dict(env, PA68_DEBUG_PLAN=os.path.join(d, "plan")))
        if not os.path.exists(plan["result"]) or "internal-error" in r.stderr: return path, ["gdb: " + (r.stdout + r.stderr).strip()[-400:]], 0, 0, 0
        found = json.load(open(plan["result"])); problems = [x[1] for x in found if x[0] == "trouble"]; found = [x for x in found if x[0] == "stop"]
        printed = []
        for l in open(plan["output"], errors="replace"):
            m = re.match(r"@(\d+)(.*)", l.rstrip("\n"))
            if m: printed.append((int(m.group(1)), dict(p.split("=", 1) for p in m.group(2).split("|")[1:])))
        if [x[1] for x in found] != [l for l, _ in printed]: problems.append(f"{len(found)} stops in gdb, {len(printed)} records of the program, or another order")
        asked = shown = missing = 0; last = {}
        for (_, line, mine, up_line, up, depth), (l2, values) in zip(found, printed):
            last[depth] = (line, values)   # (a caller has printed on the line of its call, last of all it printed)
            for where, names, vals in ((line, mine, values), (up_line, up, last[depth - 1][1] if depth > 0 and last.get(depth - 1, (0,))[0] == up_line else {})):
                q = g.stops.get(where)
                if q is None: continue
                for n, m, own, changes in q["items"]:
                    if changes and where != line: continue   # (a variable of the program that the callee may have changed since)
                    got = told(names.get(n, "")); asked += 1
                    if n not in vals: continue
                    if same(m, vals[n].strip() if m != "STRING" else vals[n], got): shown += 1
                    elif says_none(got): missing += own
                    else: problems.append(f"{where}{' (one frame up)' if where != line else ''}: {n}, {m}: gdb shows {got[:100]}, the program {vals[n][:100]}")
                for n in q["absent"]:
                    got = told(names.get(n, "")); asked += 1
                    if not says_none(got): problems.append(f"{where}: {n} is not elaborated: gdb shows {got[:100]}")
        if problems and keep: os.makedirs(keep, exist_ok=True); open(os.path.join(keep, f"g{seed}.a68"), "w").write(text)
        return path, problems, asked, shown, missing
    except subprocess.TimeoutExpired: return path, ["no end"], 0, 0, 0
    finally: shutil.rmtree(d, ignore_errors=True)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nc", required=True); ap.add_argument("--flags", default=""); ap.add_argument("--opt", action="store_true")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--env", action="append", default=[]); ap.add_argument("--verbose", action="store_true"); ap.add_argument("files", nargs="*")
    ap.add_argument("--generate", type=int, nargs=2, metavar=("SEED", "COUNT"), help="so many generated programs from that seed on"); ap.add_argument("--keep", help="a directory for the generated programs that fail")
    ap.add_argument("--missing", type=int, default=-1, metavar="N", help="at most so many values of a routine's own that the program prints and gdb has none of")
    ap.add_argument("--cc", help="pa68cc: the tests are compiled through C too, and gdb stops at their lines")
    a = ap.parse_args(); a.nc = os.path.abspath(a.nc); a.cc = a.cc and os.path.abspath(a.cc); env = dict(os.environ, **dict(e.split("=", 1) for e in a.env)); failed = asked = shown = 0
    if not shutil.which("gdb"): print("NOT HAD check-debug: gdb is not installed"); return
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for path, problems, n, s in pool.map(lambda f: check(a, f, env), a.files):
            asked += n; shown += s
            if problems: failed += 1; print(f"DEBUG FAIL {path}:\n  " + "\n  ".join(problems[:40]))
            elif a.verbose: print(f"ok {path}: {n} asked, {s} values shown")
    if a.files: print(f"debug{' --opt' if a.opt else ''}: {len(a.files)} programs, {asked} questions to gdb, {shown} values shown, {failed} programs failed")
    if a.cc:
        bad = lines = due = 0
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            for path, problems, n, m in pool.map(lambda f: check_c(a, f, env), a.files):
                lines += n; due += m
                if problems: bad += 1; print(f"DEBUG FAIL {path}:\n  " + "\n  ".join(problems[:12]))
        if lines * 4 < due * 3: bad += 1; print(f"DEBUG FAIL through C: gdb stops at {lines} lines of {due}")   # (the C compiler moves, merges and removes some)
        print(f"debug through C: {len(a.files)} programs, gdb stops at {lines} lines of {due}, {bad} failed"); failed += bad
    if a.generate:
        first, count = a.generate; bad = asked = shown = missing = 0
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            for path, problems, n, s, m in pool.map(lambda k: generated(a, k, env), range(first, first + count)):
                asked += n; shown += s; missing += m
                if problems: bad += 1; print(f"DEBUG FAIL {path}:\n  " + "\n  ".join(problems[:12]))
        if 0 <= a.missing < missing: bad += 1; print(f"DEBUG FAIL: {missing} values of a routine's own are not shown, {a.missing} at the most are expected")
        print(f"debug{' --opt' if a.opt else ''}: {count} generated programs from seed {first}, {asked} questions, {shown} values shown and right, {missing} of a routine's own not shown, {bad} failed")
        failed += bad
    sys.exit(1 if failed else 0)

if __name__ == "__main__": main()
