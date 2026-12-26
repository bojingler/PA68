#!/usr/bin/env python3
"""faults-check.py: a fault inside a C function that a program calls (spec/foreign_interface.md 5.5): the line that names the
call, behind what the program has written, and the signal's own end.

The program is tests/ffi/faults/faults.a68, whose first argument names a case and whose second the kind of the fault
(tests/ffi/libs/faults.c).  For every case the table below has the function, the text of the call in the program's source (its
position is looked up there, so that a line more in the program moves no expectation), the task's path, and what the
standard output holds; or how the process ends where the fault is nobody's C function (the program's own code, a signal
that was sent, the end of a stack), and then no line of ours is written.

The engines: --engine NAME=BIN runs BIN on the program (an interpreter, a run wrapper); --compile NAME=BIN compiles it once and runs
the executable, whose end is then seen as the system tells it: ended by the signal, not by a status.  --sessions BIN... feeds
the inputs below to a session: the input that fails ends it.  --apart BIN compiles a module with the hole for
itself (pa68nc, pa68cc) and links it with a program that calls it.  --stores BIN reads the object that BIN (pa68cc, pa68nc)
makes, with and without the optimiser: before every call of a C function the thread's word (pa_c_call) gets the
call's node, behind it 0, each by one instruction that addresses the word through the thread's register."""
import argparse, os, random, re, shutil, subprocess, sys, tempfile, threading
import limited
from concurrent.futures import ThreadPoolExecutor
threading.stack_size(4 << 20)
HERE = os.path.dirname(os.path.abspath(__file__)); PROGRAM = os.path.join(HERE, "..", "ffi", "faults", "faults.a68")
SEGV, BUS, ILL, FPE, ABRT = 11, 7, 4, 8, 6
KINDS = {0: (SEGV, "a segmentation fault (SIGSEGV)"), 1: (BUS, "a bus error (SIGBUS)"), 2: (ILL, "an illegal instruction (SIGILL)"),
         3: (FPE, "an integral division by zero (SIGFPE)"), 4: (ABRT, "an abort (SIGABRT)"), 5: (SEGV, "a segmentation fault (SIGSEGV)"),
         **{k: (SEGV, "a segmentation fault (SIGSEGV)") for k in range(6, 10)}}
HEAD = "one line\nand "

def position(text, place, nth=1):
    """line:column of the nth occurrence of place in the program's text"""
    at = -1
    for _ in range(nth): at = text.index(place, at + 1)
    return "%d:%d" % (text.count("\n", 0, at) + 1, at - (text.rfind("\n", 0, at) + 1) + 1)

def cases(text):
    """(case, kind, the start of the call or None, the function, the path's construct and its end, standard output, signal or status)"""
    p = lambda s, n=1: position(text, s, n)
    fail = "(kind, 3)"
    for k in range(10): yield 1, k, p(fail), "faults_fail", "main", HEAD
    for k in (0, 4): yield 2, k, p('NEST C "faults_fail"'), "faults_fail", "main", HEAD
    for k in (0, 3, 5, 7): yield 3, k, p("(kind, v)"), "faults_fail", "main", HEAD
    for k in (0, 4, 5): yield 4, k, p("((INT v) INT: c_plain"), "faults_after", "main", HEAD
    for k in (0, 1, 5, 6): yield 5, k, p("(kind, 1)", 2), "faults_fail", "main/DPAR FOR@faults.a68:%s[7]" % p("FOR i TO 20"), HEAD
    for k in (0, 2, 5, 7): yield 6, k, p("(kind, 2)"), "faults_fail", "main/ASYNC@faults.a68:%s" % p("ASYNC"), HEAD
    for k in (0, 4, 5, 7): yield 7, k, p("(kind, 300)"), "faults_late", "main/PAR@faults.a68:%s[1]" % p('shown ("late"'), HEAD + "beside\nhalf "
    for k in (0, 4): yield 15, k, p("(kind, 0)"), "faults_fail", "main", HEAD
    for k in (7, 8): yield 17, k, p("(kind, first + 1)"), "faults_fail", "main", HEAD   # (the stack has the address of the call before this one where it looks like the way back)
    for k in (0, 5): yield 18, k, p("(kind + ready)"), "faults_tail", "main", HEAD   # (the kind is the address it goes to)
    for k in (0,): yield 16, k, p("(kind, 1)", 3), "faults_fail", "main/DPAR FOR@faults.a68:%s[%%d]" % p("FOR i TO 64"), HEAD
    for k in (0, 5): yield 20, k, p("(kind, which)", 1 if k == 0 else 2), "faults_fail", "main", HEAD   # (the C compiler makes one call of the two where it can)
    for k in (0, 4): yield 21, k, p("(kind, 1)", 4), "faults_fail", "main", HEAD + "then; "
    for k in (0, 4): yield 22, k, p("(kind, n)"), "faults_fail", "main", HEAD
    for k in (0, 4): yield 32, k, p("(kind, n + m - 1)"), "faults_fail", "main", HEAD
    for k in (0, 5): yield 33, k, p("((INT v) INT:\n"), "faults_after", "main", HEAD
    for k in (0, 5): yield 23, k, p("((INT v) INT: BEGIN print"), "faults_after", "main", HEAD + "from it\nand there "
    for k in (0, 7): yield 24, k, p("(kind, 300)", 2), "faults_late", "main/PAR@faults.a68:%s[1]" % p('shown ("late"', 2), HEAD + "computing "
    for k in (0, 4, 5): yield 25, k, p("(kind, 1)", 5), "faults_small", "main", HEAD
    for k in (0, 4): yield 26, k, "%d:%d", "faults_together", "main/PAR@faults.a68:%s[%%d]" % p('shown ("a"'), HEAD   # (one line, whichever is told)
    for k in (0, 7): yield 29, k, p("((INT v) INT: BEGIN print (\"at home"), "faults_after", "main/PAR@faults.a68:%s[1]" % p('shown ("home"'), HEAD + "at home "
    for k in (0, 5): yield 30, k, p("(kind, v)", 2), "faults_fail", "main/PAR@faults.a68:%s[1]" % p('shown ("at home"'), HEAD
    yield 27, 0, p("(kind)", 5), "pa68_faults_user", "main", HEAD
    yield 27, 5, p("(kind)", 6), "pa_x_faults_user", "main", HEAD

class Checker:
    def __init__(self, a): self.a = a; self.bad = []; self.n = self.made = 0
    def run(self, cmd, env=None, text=None, limit=120):
        tmp = tempfile.mkdtemp(prefix="faults.")
        try:
            e = dict(os.environ, TMPDIR=tmp, LD_LIBRARY_PATH=":".join([self.a.lib] + [x for x in [os.environ.get("LD_LIBRARY_PATH")] if x])); e.update(env or {})
            p = limited.run_limited(cmd, limit, env=e, **({"input": text} if text is not None else {}))
            files = [os.path.join(tmp, n) for n in ("held.txt", "closed.txt")]
            return p.returncode, p.stdout, p.stderr, tuple(open(f).read() if os.path.exists(f) else None for f in files)
        finally: shutil.rmtree(tmp, ignore_errors=True)
    def say(self, what, why, out, err): self.bad.append("faults-check: %s: %s\n   %s" % (what, why, "\n   ".join((out[-300:] + "|" + err[-400:]).splitlines())))
    def ends(self, name, compiled, rc, sig, shell_line):
        """whether the process ended by the signal: as such where it was started here, as 128 and its number where a shell stood between"""
        return rc == -sig or (not compiled and rc == 128 + sig)
    def one(self, job):
        name, cmd, compiled, env, case, kind, want = job
        rc, out, err, held = self.run(cmd + [str(case), str(kind)], env)
        what = "%s, case %d, kind %d%s" % (name, case, kind, "".join(" %s=%s" % x for x in (env or {}).items()))
        lines = [l for l in err.splitlines() if re.search(r": error |: warning |^pa68i?: ", l)]
        lines = [re.sub(r"[^\s@]*/faults\.a68:", "faults.a68:", l) for l in lines]
        if out != want["out"]: self.say(what, "the standard output is not what the program wrote before: %r" % out, "", err); return
        if (rc != want["status"]) if "status" in want else not self.ends(name, compiled, rc, want["signal"], err): self.say(what, "it ended with %s" % rc, out, err); return
        if not (len(lines) == len(want["lines"]) and all(re.fullmatch(w, l) for w, l in zip(want["lines"], lines))):
            self.say(what, "the lines are not %r" % (want["lines"],), "", err); return
        due = {15: ("a finished line\nan open one", None), 21: ("the first\nabcdef\ngXYZ." + ("\n" if kind == 0 else ""), None), 22: ("", "whole once"), 32: ("abc\ndef\ngh" + 300 * "x", None)}.get(case)
        if due and held != due: self.say(what, "the files have %r for %r" % (held, due), out, err)
    def jobs(self, name, cmd, compiled, text, env=None, few=False):
        interpreter = not compiled and name.startswith(("run", "session"))
        for case, kind, at, function, path, out in cases(text):
            if few and kind not in (0, 4, 5, 7, 8, 9): continue
            sig, words = KINDS[kind]
            line = "faults.a68:%s: error E-RT-2: %s while the C function %s ran in task %s" % (at, words, function, path)
            line = re.escape(line).replace("%d", r"\d+")
            yield name, cmd, compiled, env, case, kind, {"signal": sig, "out": out, "lines": [line]}
        thread = "pa68: error E-RT-2: a segmentation fault (SIGSEGV) in a thread that a C library began"
        for case, kind, want in ((8, 0, {"signal": SEGV, "out": HEAD, "lines": [re.escape(thread)]}),
                                 (9, 0, {"status": 0, "out": HEAD + "handled1 again1 the end\n", "lines": []}), (9, 3, {"status": 0, "out": HEAD + "handled1 again4 the end\n", "lines": []}),
                                 (10, 0, {"signal": SEGV, "out": HEAD, "lines": [re.escape("faults.a68:%s: error E-RT-2: a segmentation fault (SIGSEGV) while the C function faults_raise ran in task main" % position(text, "((kind = 0 | 11 | 6))"))]}),
                                 (10, 1, {"signal": ABRT, "out": HEAD, "lines": [re.escape("faults.a68:%s: error E-RT-2: an abort (SIGABRT) while the C function faults_raise ran in task main" % position(text, "((kind = 0 | 11 | 6))"))]}),
                                 (11, 0, {"signal": SEGV, "out": "one line\n", "lines": []}), (11, 1, {"signal": ABRT, "out": "one line\n", "lines": []}),
                                 (12, 0, {"status": 0, "out": HEAD + "child1 the end\n", "lines": []}), (12, 4, {"status": 0, "out": HEAD + "child1 the end\n", "lines": []}),
                                 (13, 0, {"signal": SEGV, "out": "one line\n", "lines": []}), (19, 0, {"signal": SEGV, "out": "one line\n", "lines": []})):
            yield name, cmd, compiled, env, case, kind, want
        if not (few and interpreter): yield name, cmd, compiled, env, 31, 0, {"signal": SEGV, "out": "one line\n", "lines": []}   # (the interpreter that PA/68 has built finds no function of its own by its name)
        yield name, cmd, compiled, env, 28, 0, {"status": 71, "out": HEAD + "beside ", "lines": [r"pa68: error F-resource-exhaustion: the stack of a parallel constituent is exhausted( in task .*)?"]}
        if not interpreter:
            yield name, cmd, compiled, dict(env or {}, PA68_MAIN_STACK="64M"), 14, 0, {   # (a stack of its own: the recipes' limit is 8 GiB, and every byte of it would be written)
                "status": 71, "out": HEAD, "lines": [re.escape("pa68: error F-resource-exhaustion: the stack is exhausted in task main")]}
    def session(self, name, tool, flags):
        text = ('PR link "pa68ffifaults" PR PROC (INT, INT) INT fail = NEST C "faults_fail"\nINT n = 5\nprint (("kept", newline, "open"))\n'
                'print ("half"); n + fail (0, 2)\nprint ("never")\n')
        rc, out, err, _ = self.run([tool] + flags, text=text)
        self.n += 1
        lines = [l for l in err.splitlines() if ": error " in l or l.startswith("pa68i: ")]
        want = [r"input 4:1:\d+: error E-RT-2: a segmentation fault \(SIGSEGV\) while the C function faults_fail ran in task main", r"pa68i: the session ends: a C function has failed in its process"]
        if rc != -SEGV: self.say(name, "the session ended with %s" % rc, out, err)
        elif "never" in out or "kept\nopen" not in out or not out.endswith("half"): self.say(name, "the output", out, err)
        elif not (len(lines) == 2 and all(re.fullmatch(w, l) for w, l in zip(want, lines))): self.say(name, "the lines are not %r" % want, "", err)
    def session_thread(self, name, tool, flags):
        """a thread of the library's fails while an input runs: the session ends with its second line, whichever of the two it is"""
        self.n += 1; rc, out, err, _ = self.run([tool] + flags, text='PR link "pa68ffifaults" PR PROC (INT) INT thread = NEST C "faults_thread"\nthread (0)\nprint ("never")\n')
        lines = [l for l in err.splitlines() if ": error " in l or l.startswith("pa68i: ")]
        want = ["pa68: error E-RT-2: a segmentation fault (SIGSEGV) in a thread that a C library began", "pa68i: the session ends: a C function has failed in its process"]
        if rc != -SEGV or "never" in out or lines != want: self.say(name + ", a thread of the library's", "the session ended with %s" % rc, out, err)
    def again(self, name, tool, flags, scratch):
        """an input that is thrown away, because a module it accesses fails, leaves its nodes to the next one: the name told is the next one's, whichever of its nodes the call has"""
        d = tempfile.mkdtemp(dir=scratch)
        open(os.path.join(d, "turns.a68"), "w").write('MODULE TURNS = DEF PR link "pa68ffifaults" PR PROC (INT) INT turn = NEST C "faults_turn"; [1 : 1] INT r; r[turn (1)] := 1 FED\n')
        for k in range(5):
            self.n += 1
            rc, out, err, _ = self.run([tool] + flags + ["-I", d], text='PR link "pa68ffifaults" PR PROC (INT, INT) INT fail = NEST C "faults_fail", late = NEST C "faults_late"\nACCESS TURNS (VOID (late (0, 1)))\n' + "SKIP; " * k + "VOID (fail (0, 1))\n")
            if rc != -SEGV or not re.search(r"error F-bounds", err) or not re.search(r"input \d+:1:\d+: error E-RT-2: a segmentation fault \(SIGSEGV\) while the C function faults_fail ran in task main", err):
                self.say("%s, nodes given again (%d)" % (name, k), "the session ended with %s" % rc, out, err)
    def compiled(self, tool, flags, source, scratch, more=()):
        self.made += 1; out = os.path.join(scratch, "p%d-%s-%s" % (self.made, os.path.basename(tool), os.path.basename(source)[:-4]))   # (a name of its own, however long the paths are)
        p = limited.run_limited([tool] + flags + list(more) + [source, "-o", out], 600)
        if p.returncode != 0: self.say(" ".join([tool] + flags), "%s does not compile" % source, p.stdout, p.stderr); return None
        return out
    def apart(self, tool, flags, scratch):
        """a hole in a module compiled for itself: the object registers its own marks and positions"""
        flags = [f for f in flags if f != "--gnu"]   # (a module's interface is read in PA/68's own dialect)
        self.n += 1; d = tempfile.mkdtemp(dir=scratch); mod, prog = os.path.join(d, "apartfaults.a68"), os.path.join(d, "apart.a68")
        open(mod, "w").write('MODULE APARTFAULTS = DEF PR link "pa68ffifaults" PR\n  PROC (INT, INT) INT c = NEST C "faults_fail";\n  PUB PROC work = (INT k) INT: 1 + c (k, 2);\n  SKIP\nFED\n')
        open(prog, "w").write('ACCESS APARTFAULTS BEGIN print ("before"); print (whole (work (0), 0)) END\n')
        for cmd in ([tool] + flags + ["-c", mod, "-o", os.path.join(d, "apartfaults.o")], [tool] + flags + ["-L", d, prog, "-o", os.path.join(d, "apart")]):
            p = limited.run_limited(cmd, 600, cwd=d)
            if p.returncode != 0: self.say("apart " + tool, "%s fails" % cmd, p.stdout, p.stderr); return
        rc, out, err, _ = self.run([os.path.join(d, "apart")])
        if rc != -SEGV or out != "before" or not re.search(r"apartfaults\.a68:3:\d+: error E-RT-2: a segmentation fault \(SIGSEGV\) while the C function faults_fail ran in task main$", err.strip()):
            self.say("apart " + tool, "it ended with %s" % rc, out, err)
    def own(self, name, tool, flags, scratch):
        """libraries that have set handlers in their constructors: they are called as they have asked, whichever engine loads them, and what is not theirs is told"""
        ours = "error E-RT-2: an abort (SIGABRT) while the C function faults_fail ran in task main"
        for lib, table in (("own", ((0, 9, "the library has handled it\n"), (3, 9, "the library has handled it\n"), (4, -ABRT, ours))),
                           ("once", ((0, -SEGV, "the library looks at it\n"), (3, -FPE, "the library looks at it\n"), (4, -ABRT, ours)))):
            prog = os.path.join(scratch, lib + ".a68")
            open(prog, "w").write('PR link "pa68ffifaults%s" PR\nBEGIN PROC (INT, INT) INT c = NEST C "faults_fail"; INT k = ABS (argv (argc))[1] - ABS "0"; print (("before", newline)); print (whole (c (k, 1), 0)) END\n' % lib)
            cmd = [tool] + flags + [prog]
            if os.path.basename(tool) in ("pa68nc", "pa68cc"):
                exe = self.compiled(tool, flags, prog, scratch)
                if exe is None: continue
                cmd = [exe]
            for kind, status, say in table:
                self.n += 1; rc, out, err, _ = self.run(cmd + [str(kind)], limit=30)
                if rc != status and rc != 128 - status or err.count(say) != 1 or ("E-RT-2" in err) != (kind == 4): self.say("handlers of a library, %s, %s, kind %d" % (lib, name, kind), "it ended with %s" % rc, out, err)
    def beside(self, name, tool, flags, scratch, runs):
        """a thread of the library's fails at some moment while the program writes to two descriptors: what has been written is a beginning of what the program writes, on both, nothing twice and nothing missing"""
        prog = os.path.join(scratch, "beside.a68"); compiled = os.path.basename(tool) in ("pa68nc", "pa68cc")
        open(prog, "w").write('''BEGIN PR link "pa68ffifaults" PR
  PROC (INT) INT later = NEST C "faults_later"; STRING s = argv (argc); INT us := 0; FOR i TO UPB s DO us := 10 * us + ABS s[i] - ABS "0" OD;
  INT fd = fcreate (getenv ("TMPDIR") + "/held.txt", file_o_wronly); VOID (later (us));
  FOR i TO 2000000 DO print (whole (i, 0)); VOID (fputs (fd, whole (i, 0))); print ((i MOD 7 = 0 | REPR 10 | ",")); VOID (fputs (fd, (i MOD 11 = 0 | REPR 10 + "x" | ","))) OD
END
''')
        cmd = [tool] + flags + [prog]
        if compiled:
            exe = self.compiled(tool, flags, prog, scratch)
            if exe is None: return
            cmd = [exe]
        def one(k):
            rc, out, err, files = self.run(cmd + [str(random.Random(k).randrange(0, 60000 if compiled or name.startswith("jit") else 400000))], limit=120); said = []
            for what, text, every, mark in (("the standard output", out, 7, "\n"), ("the file", files[0] or "", 11, "\nx")):
                n = text.count(",") + text.count("\n") + 1; due = "".join("%d%s" % (i, mark if i % every == 0 else ",") for i in range(1, n + 1))
                if not due.startswith(text): said.append(what + " is broken")
                said.append(n)
            numbers = [x for x in said if isinstance(x, int)]; said = [x for x in said if isinstance(x, str)]
            if not self.ends(name, compiled, rc, SEGV, err) or err.count("E-RT-2") != 1: said.append("it ended with %s and %d lines" % (rc, err.count("E-RT-2")))
            if abs(numbers[0] - numbers[1]) > 1: said.append("the output is at %d, the file at %d" % tuple(numbers))
            return said
        self.n += 1
        with ThreadPoolExecutor(max_workers=self.a.jobs) as pool: bad = [s for s in pool.map(one, range(runs)) if s]
        if bad: self.say("%s, a thread fails while the program writes" % name, "%d of %d runs: %s" % (len(bad), runs, bad[0]), "", "")
    def gone(self, name, tool, flags, scratch):
        """nobody reads the standard output any more, and the program holds an open line of it: the message comes all the same, and the end is the fault's"""
        prog = os.path.join(scratch, "gone.a68")
        open(prog, "w").write('PR link "pa68ffifaults" PR\nBEGIN PROC (INT, INT) INT c = NEST C "faults_fail"; print ("an open line"); print (whole (c (0, 1), 0)) END\n')
        cmd = [tool] + flags + [prog]; compiled = os.path.basename(tool) in ("pa68nc", "pa68cc")
        if compiled:
            exe = self.compiled(tool, flags, prog, scratch)
            if exe is None: return
            cmd = [exe]
        self.n += 1; r, w = os.pipe(); os.close(r); tmp = tempfile.mkdtemp(prefix="faults.")
        try:
            p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=w, stderr=subprocess.PIPE, text=True, timeout=120, env=dict(os.environ, TMPDIR=tmp, LD_LIBRARY_PATH=self.a.lib))
            if not self.ends(name, compiled, p.returncode, SEGV, p.stderr) or p.stderr.count("E-RT-2") != 1: self.say("%s, nobody reads the output" % name, "it ended with %s" % p.returncode, "", p.stderr)
        except subprocess.TimeoutExpired: self.say("%s, nobody reads the output" % name, "it does not end", "", "")
        finally: os.close(w); shutil.rmtree(tmp, ignore_errors=True)
    def stores(self, tool, flags, scratch):
        """from the object: what stands around the calls, in the order of the code.  The C compiler may make one call of several that are alike: then a store is followed by a jump to the call"""
        self.n += 1; exe = self.compiled(tool, flags, PROGRAM, scratch); what = "stores " + " ".join([os.path.basename(tool)] + flags[-1:])
        if exe is None: return
        dis = subprocess.run(["objdump", "-dr", "--no-show-raw-insn", exe + ".o"], capture_output=True, text=True, timeout=300).stdout
        code = []   # (kind, text): a store of a node, of 0, a call, a jump, another touch of the word
        for m in re.finditer(r"^\s*[0-9a-f]+:\s+(\S+)[ ]*([^\n]*)((?:\n\s+[0-9a-f]+: R_X86_64_\S+\s+\S+)*)", dis, re.M):
            op, args, rel = m.groups(); names = re.findall(r"R_X86_64_\S+\s+(\S+?)(?:[+-]0x[0-9a-f]+)?$", rel, re.M)
            if "pa_c_call" in names:
                v = re.match(r"\$0x([0-9a-f]+),%fs:0x0$", args)
                code.append(("touch" if op != "movl" or not v else "node" if int(v.group(1), 16) else "none", op + " " + args))
            elif op.startswith("call"): code.append(("call", names[0] if names else args))
            elif op == "jmp": code.append(("jump", ""))
        seen = 0
        for k, (kind, text) in enumerate(code):
            before, behind = (code[k - 1] if k else ("", "")), (code[k + 1] if k + 1 < len(code) else ("", ""))
            if kind == "touch": self.say(what, "the word is touched otherwise: " + text, "", ""); return
            if kind == "node" and behind[0] not in ("call", "jump"): self.say(what, "a node is stored before no call", "", ""); return
            if kind == "none" and before[0] != "call": self.say(what, "the word is cleared behind no call", "", ""); return
            if kind == "call":
                foreign = re.match(r"(faults_|pa68_faults|pa_x_faults|pa_x_ffi_put_int)", text)
                if foreign and (before[0] != "node" or behind[0] != "none"): self.say(what, "a call of %s stands between %s and %s" % (text, before, behind), "", ""); return
                if not foreign and before[0] == "node": self.say(what, "a node is stored before a call of " + text, "", ""); return
                seen += bool(foreign)
        if seen < 25: self.say(what, "%d calls of C functions" % seen, "", "")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", required=True, help="the directory of the test libraries"); ap.add_argument("--flags", default="")
    for o in ("engine", "compile", "session", "apart", "stores"): ap.add_argument("--" + o, action="append", default=[])
    ap.add_argument("--beside", type=int, default=48, help="runs of an interpreter that writes while a thread fails")
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--quick", action="store_true", help="without the kinds 1, 2, 3 and 6")
    a = ap.parse_args(); a.lib = os.path.abspath(a.lib); c = Checker(a); text = open(PROGRAM).read(); flags = a.flags.split() + ["--gnu"]
    scratch = tempfile.mkdtemp(prefix="faults-check.")
    try:
        jobs = []
        for e in a.engine: name, tool = e.split("=", 1); jobs += list(c.jobs(name, [tool] + flags + [PROGRAM], False, text, few=a.quick))
        for e in a.compile:
            name, tool = e.split("=", 1)
            for o in ([], ["--opt"]):
                exe = c.compiled(tool, flags + o, PROGRAM, scratch)
                if exe:
                    for w in ("1", "4", "128"): jobs += list(c.jobs(name + "".join(o), [exe], True, text, {"PA68_WORKERS": w}, few=a.quick or w != "4"))
        c.n += len(jobs)
        with ThreadPoolExecutor(max_workers=a.jobs) as pool: list(pool.map(c.one, jobs))
        for e in a.session: name, tool = e.split("=", 1); c.session(name, tool.split()[0], tool.split()[1:] + flags); c.again(name, tool.split()[0], tool.split()[1:] + flags, scratch); c.session_thread(name, tool.split()[0], tool.split()[1:] + flags)
        for e in a.engine + a.compile: name, tool = e.split("=", 1); c.own(name, tool, flags, scratch); c.gone(name, tool, flags, scratch); c.beside(name, tool, flags, scratch, a.beside if name.startswith("run") else 16)
        for t in a.apart: c.apart(t, flags, scratch)
        for t in a.stores:
            for o in ([], ["--opt"]): c.stores(t, flags + o, scratch)
    finally: shutil.rmtree(scratch, ignore_errors=True)
    for b in c.bad[:12]: print(b)
    if len(c.bad) > 12: print("faults-check: ... and %d others" % (len(c.bad) - 12))
    print("faults-check: %d of %d as they should be" % (c.n - len(c.bad), c.n))
    sys.exit(1 if c.bad else 0)
main()
