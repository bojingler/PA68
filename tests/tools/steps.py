#!/usr/bin/env python3
"""steps.py: costs as counts, for the check tools that bound what a call or an element costs.

A bound on a time holds the program and the machine at once, and beside other work the machine moves it.  Most of what
the cost checks ask is a property of the code alone (a copy more at every call, a kernel not taken, a park at every
callback), and shows in the number of instructions the code executes.  tests/native/steps.c counts them: a program names
the library it makes (PR link "pa68steps" PR), brackets a stretch by its calls and prints the counts.  The same program
gives the same counts in every run, whatever runs beside it.

What a count does not show: an instruction that has become slower (a stall, a cache missed, a lock that is waited for;
the lock itself is counted).

  with Steps (scratch) as s:            compiles the library into the scratch directory
    cases = s.cases (command, exe, env) runs a program made of PROLOGUE and `count (name, routine)`, and yields for every
                                        name the instructions, the locked ones among them and the calls of the system
    n, locked, calls = s.whole (command) counts a whole run of any program

A program counts every case twice and the second count is kept: the first call of a routine in a library finds its
address.  The case "nothing" is an empty routine, and is taken off the others.

Where the count cannot be had, `cases` raises NotHad, and the tool says so in a line `NOT HAD name: why` (not_had) and
ends well: it is neither a pass nor a failure of the code."""
import os, re, subprocess, sys
from limited import run_limited

SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "native", "steps.c")
PROLOGUE = '''  PROC VOID steps_begin = NEST C "pa68_steps_begin";
  PROC INT steps_end = NEST C "pa68_steps_end", steps_locked = NEST C "pa68_steps_locked", steps_calls = NEST C "pa68_steps_calls";
  PROC count = (STRING name, PROC VOID f) VOID:
    BEGIN steps_begin; f; INT n = steps_end;
      print (("case ", name, " ", whole (n, 0), " ", whole (steps_locked, 0), " ", whole (steps_calls, 0), newline))
    END;
'''
LINK = 'PR link "pa68steps" PR\n'

class NotHad (Exception): pass
class Failed (Exception): pass

def not_had(name, why):
    """the one form of the line by which a tool says that a figure cannot be had here (a summary counts it)"""
    print("NOT HAD %s: %s" % (name, why), flush=True)

class Steps:
    def __init__(self, scratch, cc=None):
        self.dir = scratch; self.cc = (cc or os.environ.get("CC") or "cc").split()
        lib = os.path.join(scratch, "libpa68steps.so")
        p = subprocess.run(self.cc + ["-std=gnu11", "-O1", "-shared", "-fPIC", SOURCE, "-o", lib], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        if p.returncode != 0: raise Failed("tests/native/steps.c does not compile: " + p.stderr[-300:])
    def compiled(self, compiler, name, text, flags=()):
        """the program compiled by the given command, which finds the library"""
        src = os.path.join(self.dir, name + ".a68"); exe = os.path.join(self.dir, name)
        with open(src, "w") as f: f.write(text)
        p = run_limited(compiler.split() + list(flags) + ["-L", self.dir, src, "-o", exe], 600)
        if p.returncode != 0: raise Failed("the program %s does not compile: %s" % (name, p.stderr[-400:]))
        return exe
    def cases(self, command, env=None, limit=300):
        """the counts of a run: a name's (instructions, locked, calls of the system) with those of the case "nothing" taken off"""
        e = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        e.update(env or {}); e["LD_LIBRARY_PATH"] = ":".join ([self.dir] + [x for x in [e.get ("LD_LIBRARY_PATH")] if x])
        p = run_limited(command, limit, env=e)
        found = {m.group(1): tuple(int(x) for x in m.groups()[1:]) for m in re.finditer(r"^case (.+) (-?\d+) (-?\d+) (-?\d+)$", p.stdout, re.M)}
        if p.returncode != 0 or not found: raise Failed("status %s: %s" % (p.returncode, (p.stdout + p.stderr)[-300:]))
        if any(v[0] < 0 for v in found.values()): raise NotHad("the processor's single step gives no count on this machine")
        base = found.pop("nothing", (0, 0, 0))
        self.output, self.report = p.stdout, p.stderr
        return {k: tuple(x - y for x, y in zip(v, base)) for k, v in found.items()}
    def whole(self, command, cwd=None, limit=120):
        """the counts of a whole run (instructions, locked, calls of the system), from the first constructor of the program to its end"""
        e = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}; out = os.path.join(self.dir, "whole")
        e.update(LD_PRELOAD=os.path.join(self.dir, "libpa68steps.so"), PA68_STEPS_WHOLE=out)
        if os.path.exists(out): os.remove(out)
        p = run_limited(command, limit, env=e, cwd=cwd)
        if p.returncode != 0: raise Failed("status %s: %s" % (p.returncode, (p.stdout + p.stderr)[-300:]))
        if not os.path.exists(out): raise NotHad("the library that counts is not loaded before the program")
        with open(out) as f: got = tuple(int(x) for x in f.read().split())
        if got[0] < 0: raise NotHad("the processor's single step gives no count on this machine")
        return got

TEST = r"""#include <stdio.h>
extern void pa68_steps_begin(void); extern long pa68_steps_end(void), pa68_steps_locked(void), pa68_steps_calls(void);
static long word;
static void nothing(void) { __asm__ volatile(""); }
static void turns(long n) { __asm__ volatile("1: decq %0; jnz 1b" : "+r"(n) :: "cc"); }
static void one(void) { turns(1000); }
static void two(void) { turns(2000); }
static void locks(void) { for (int i = 0; i < 70; i++) __asm__ volatile("lock incq %0" : "+m"(word)); }
static void calls(void) { for (int i = 0; i < 30; i++) { long r; __asm__ volatile("syscall" : "=a"(r) : "0"(39L) : "rcx", "r11", "memory"); } }
static void count(const char *name, void (*f)(void)) {
  pa68_steps_begin(); f(); long n = pa68_steps_end(); printf("case %s %ld %ld %ld\n", name, n, pa68_steps_locked(), pa68_steps_calls());
}
int main(void) {
  for (int i = 0; i < 2; i++) { count("nothing", nothing); count("one", one); count("two", two); count("locks", locks); count("calls", calls); }
  return 0;
}
"""
WHOLE = 'int main(int n, char **a) { long t = 1000L * n; __asm__ volatile("1: decq %0; jnz 1b" : "+r"(t) :: "cc"); return 0; }\n'

def self_test():
    """the counter against stretches whose instructions are known: a thousand turns of two instructions more, seventy locked ones, thirty calls"""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="steps-") as d:
        s = Steps(d); exe = os.path.join(d, "test"); run = os.path.join(d, "whole_run")
        for to, text, link in ((exe, TEST, ["-L" + d, "-lpa68steps"]), (run, WHOLE, [])):
            with open(to + ".c", "w") as f: f.write(text)
            p = subprocess.run(s.cc + ["-O1", to + ".c"] + link + ["-o", to], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
            if p.returncode != 0: print("STEPS FAIL the test does not compile: " + p.stderr[-300:]); return 1
        try: got = s.cases([exe]); again = s.cases([exe]); n = s.whole([run])[0]; m = s.whole([run, "x"])[0]
        except NotHad as e: not_had("steps", e); return 0
        bad = [what for what, ok in (("a thousand turns are %d instructions, not 2000" % (got["two"][0] - got["one"][0]), got["two"][0] - got["one"][0] == 2000),
                                     ("seventy locked instructions are counted as %d" % got["locks"][1], got["locks"][1] == 70), ("thirty calls are counted as %d" % got["calls"][2], got["calls"][2] == 30),
                                     ("two runs differ: %s, %s" % (got, again), got == again), ("a thousand turns more of a whole run are %d instructions" % (m - n), n > 2000 and abs(m - n - 2000) < 100)) if not ok]
        for what in bad: print("STEPS FAIL " + what)
        print("steps: the counter on stretches of known length: %s" % ("%d wrong" % len(bad) if bad else "ok"))
        return 1 if bad else 0

if __name__ == "__main__": sys.exit(self_test() if sys.argv[1:] == ["--self-test"] else "usage: steps.py --self-test (a module of the cost checks)")
