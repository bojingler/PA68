#!/usr/bin/env python3
"""beside-check.py --compile NAME=CMD ... [--session CMD] [--only WORD] [--jobs N]

(X273) What lies behind an iteration that goes on is begun by others meanwhile.  The creator of a DPAR FOR runs the first
iterations itself and looks at the clock between them, and a chunk of a loop is run in parts likewise: while one
iteration takes long, whoever runs it looks at nothing.  So a loop of two iterations of a second each took two seconds
on any number of processors.

No time is measured here.  The iterations of these programs meet: each calls a C function that waits until as many
as are to meet have come, and yields 1; where they have not come in thirty seconds it yields 0, and the program prints
another sum.  An iteration that waits for the one behind it is one that goes on, so a rest that is not begun beside it
shows on any machine, however busy.  (An iteration inside that C function does not poll, so a collection would wait for it, and
the one it waits for for the collection: where a program allocates, or has futures, for which the pool asks for collections, its
iterations wait in a loop of their own, which polls.)  Each program runs compiled by every command given, at the workers it is due for,
and with its output, its status and the place of its failure as they are due:

  first      all n iterations of a loop meet: n is the number of workers
  middle     neighbours far inside a loop whose other iterations are short: what lies behind one of them in its chunk
  last       the last iterations of such a loop
  nested     a loop in each iteration of a loop: the first iterations of all are open at once
  task       a loop in a unit of a DPAR, beside another unit that meets it
  future     a loop in a future, which the main task awaits
  above      a loop of as many iterations as workers in a unit of a DPAR in a future: whoever waits at the join and at the
             AWAIT above it must come too
  callback   a loop in a routine that a C function calls
  rows       iterations that make rows and strings, and collect them while they meet (also under the collector's stress mode)
  fails1     the first iteration fails when it has met the second, which then runs until it is cancelled
  fails2     the second fails, and the first goes on for a while: the second's failure
  both       both fail, the second long before the first: the first's
  deep       the first iteration meets the second and comes to the end of its stack
  forks      the main task, in calls marked BLOCKING, and the iterations of loops in a future start programs all the time, and rows are made
             and collected: a fork waits for nothing that waits for it
  spawns     iterations start programs through the C library, which holds back all signals for a while then
  commands   iterations run commands through the shell, and the C library holds one signal back for as long as they run: in both the
             workers made beside the first iteration hold back none, nor do the programs that they start
  pins       the first iteration calls a C function that binds its thread to one processor for a while: behind it the workers may use all
  holds      behind many short loops a C function holds a signal back while it calls the program back, which runs a short loop, and a long
             loop follows at once: the workers do not hold it back
  begins     the program's first loop lies in a routine that a C function calls, and the workers are made beside it: they compute as any
  child      a program forks between two loops and goes on in the child: loops, and a parallel clause with calls marked BLOCKING.  And it forks
             in a constituent while another is in such a call: that one's thread is not in the child, which ends, at the clause or at a jump
             out of it
and with --session a compiled session: loops in inputs, one of them failing, and an input behind it."""
import argparse, concurrent.futures, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

LIBRARY = r"""#define _GNU_SOURCE
#include <sched.h>
#include <signal.h>
#include <spawn.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
static _Atomic int64_t came[64];
static int64_t now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }
int64_t beside_meet(int64_t place, int64_t n) {   /* 1 when n have come to the place, 0 behind thirty seconds */
  atomic_fetch_add(&came[place], 1);
  for (int64_t until = now() + 30000000000; atomic_load(&came[place]) < n; ) { struct timespec t = { 0, 50000 }; nanosleep(&t, 0); if (now() > until) return 0; }
  return 1;
}
/* the same for a loop of the program that asks again and again (turn: how often it has), so that it polls between: at the first
   turn it comes to the place; 1 they are there, 0 not yet, 2 behind thirty seconds */
int64_t beside_there(int64_t place, int64_t n, int64_t turn) {
  static _Atomic int64_t since; int64_t t = 0; atomic_compare_exchange_strong(&since, &t, now());
  if (turn == 1) atomic_fetch_add(&came[place], 1);
  return atomic_load(&came[place]) >= n ? 1 : now() > atomic_load(&since) + 30000000000 ? 2 : 0;
}
int64_t beside_apply(int64_t (*f)(int64_t), int64_t x) { return f(x); }
int64_t beside_spend(int64_t us) { for (int64_t until = now() + us * 1000; now() < until; ) ; return us; }
int64_t beside_start(int64_t x) { pid_t p = fork(); if (p == 0) _exit(0); int st = 1; waitpid(p, &st, 0); return st == 0 ? x : -1000000; }   /* a library that starts a program */
extern char **environ;
int64_t beside_spawn(int64_t x) {   /* x when a program is started that holds back what this thread does, and it is nothing */
  sigset_t s; pthread_sigmask(SIG_SETMASK, NULL, &s); for (int k = 1; k < 32; k++) if (sigismember(&s, k) == 1) return -1000 * k;
  char *av[] = { "true", 0 }; pid_t p; int st = 1; return posix_spawnp(&p, "true", 0, 0, av, environ) == 0 && waitpid(p, &st, 0) == p && st == 0 ? x : -1000000;
}
int64_t beside_command(int64_t x) { sigset_t s; pthread_sigmask(SIG_SETMASK, NULL, &s); return sigismember(&s, SIGCHLD) == 0 && system("sleep 0.05") == 0 ? x : -1000000; }
static cpu_set_t at_start; static __attribute__((constructor)) void begin(void) { sched_getaffinity(0, sizeof at_start, &at_start); }
int64_t beside_pin(int64_t us) {   /* a library that looks at each processor in turn, and puts its thread back */
  cpu_set_t was, one; sched_getaffinity(0, sizeof was, &was); int64_t end = now() + us * 1000;
  for (int c = 0; now() < end; c = (c + 1) % CPU_SETSIZE) if (CPU_ISSET(c, &was)) { CPU_ZERO(&one); CPU_SET(c, &one); sched_setaffinity(0, sizeof one, &one); for (int64_t e = now() + 200000; now() < e; ) ; }
  sched_setaffinity(0, sizeof was, &was); return us;
}
int64_t beside_free(int64_t x) { cpu_set_t s; sched_getaffinity(0, sizeof s, &s); return CPU_EQUAL(&s, &at_start) ? x : -1000000; }   /* x on a thread that may use what the program could */
int64_t beside_hold(int64_t (*f)(int64_t), int64_t x) {   /* a library that holds a signal back while it calls back */
  sigset_t s, was; sigemptyset(&s); sigaddset(&s, SIGTERM); pthread_sigmask(SIG_BLOCK, &s, &was); int64_t y = f(x); pthread_sigmask(SIG_SETMASK, &was, 0); return y;
}
int64_t beside_clear(int64_t x) { sigset_t s; pthread_sigmask(SIG_SETMASK, 0, &s); return sigismember(&s, SIGTERM) == 0 ? x : -1000000; }   /* x on a thread that does not hold it back */
int64_t beside_fork(int64_t x) { return fork() == 0 ? 0 : x; }
int64_t beside_leave(int64_t x) { _exit(x == 0 ? 0 : 1); }
int64_t beside_ended(int64_t x) {   /* x when the one child has ended well, within thirty seconds */
  int st = 1; for (int64_t until = now() + 30000000000; waitpid(-1, &st, WNOHANG) == 0; ) { struct timespec t = { 0, 1000000 }; nanosleep(&t, 0); if (now() > until) return -1; }
  return st == 0 ? x : -2;
}
int64_t beside_failed(int64_t x) { return beside_ended(x) == -2 ? x : -3; }   /* x when it has ended, and not well */
"""
HEAD = '''PR link "pa68beside" PR
BEGIN
  PURE PROC (INT, INT) INT meet = NEST PURE C "beside_meet"; PURE PROC (INT) INT spend = NEST PURE C "beside_spend";
  PURE PROC (INT, INT, INT) INT there = NEST PURE C "beside_there";
  PURE PROC meet polling = (INT place, n) INT: BEGIN INT t := 0; FOR i WHILE t = 0 DO t := there (place, n, i) OD; t END;
  PURE PROC forever = INT: BEGIN INT s := 1; WHILE s > 0 DO s := s MOD 1000 + 1 OD; s END;
  PROC sum = ([] INT a) INT: BEGIN INT s := 0; FOR i TO UPB a DO s +:= a[i] OD; s END;
'''
def loop(text): return HEAD + "  print ((whole (sum (%s), 0), newline))\nEND\n" % text
# name: (the text for w workers, what is due on standard output, the status, what the error stream must say, the workers)
P = {
    "first": (lambda w: loop("DPAR FOR k TO %d DO meet (1, %d) * k OD" % (w, w)), lambda w: w * (w + 1) // 2, 0, "", (2, 3, 4, 16, 128)),
    "middle": (lambda w: loop("DPAR FOR k TO 3000 DO IF k > 1700 AND k <= 1700 + %d THEN meet (1, %d) ELSE spend (8) FI OD" % (min(w, 6), min(w, 6))),
               lambda w: 8 * (3000 - min(w, 6)) + min(w, 6), 0, "", (2, 4, 16)),
    "last": (lambda w: loop("DPAR FOR k TO 2000 DO IF k > 2000 - %d THEN meet (1, %d) ELSE spend (8) FI OD" % (min(w, 6), min(w, 6))),
             lambda w: 8 * (2000 - min(w, 6)) + min(w, 6), 0, "", (2, 4, 16)),
    "nested": (lambda w: loop("DPAR FOR k TO 2 DO [] INT r = DPAR FOR j TO 2 DO meet (1, 4) * j OD; r[1] + r[2] OD"), lambda w: 6, 0, "", (4, 16)),
    "task": (lambda w: HEAD + "  STRUCT (INT a, b) t = DPAR (BEGIN [] INT r = DPAR FOR k TO 2 DO meet (1, 3) * k OD; r[1] + r[2] END, 10 * meet (1, 3));\n"
             "  print ((whole (a OF t + b OF t, 0), newline))\nEND\n", lambda w: 13, 0, "", (3, 4, 16)),
    "future": (lambda w: HEAD + "  FUT INT f = ASYNC BEGIN [] INT r = DPAR FOR k TO 2 DO meet polling (1, 2) * k OD; r[1] + r[2] END;\n"
               "  INT s = AWAIT f;\n  print ((whole (s, 0), newline))\nEND\n", lambda w: 3, 0, "", (2, 4, 16)),
    "above": (lambda w: HEAD + "  FUT INT f = ASYNC BEGIN STRUCT (INT a, b) t = DPAR (1, BEGIN [] INT r = DPAR FOR k TO %d DO meet polling (1, %d) OD; INT s := 0; FOR k TO UPB r DO s +:= r[k] OD; s END);\n"
              "    a OF t + b OF t END;\n  INT s = AWAIT f;\n  print ((whole (s, 0), newline))\nEND\n" % (w, w), lambda w: 1 + w, 0, "", (2, 3, 4, 16)),
    "callback": (lambda w: HEAD + "  PROC (PROC (INT) INT, INT) INT apply = NEST C \"beside_apply\";\n"
                 "  PROC through = (INT n) INT: BEGIN [] INT r = DPAR FOR k TO 2 DO meet (1, n) * k OD; r[1] + r[2] END;\n"
                 "  print ((whole (apply (through, 2), 0), newline))\nEND\n", lambda w: 3, 0, "", (2, 4, 16)),
    "rows": (lambda w: HEAD + "  PURE PROC make = (INT k) INT: BEGIN INT s := 0; FOR i TO 300 DO [1 : 40] INT a; a[k] := i; STRING t := \"\"; TO 5 DO t +:= whole (i, 0) OD; s +:= a[k] + UPB t MOD 1 OD; s END;\n"
             "  [] INT r = DPAR FOR k TO %d DO INT a = make (k); INT b = meet polling (1, %d); INT c = make (k); a * b + c OD;\n  print ((whole (sum (r), 0), newline))\nEND\n" % (min(w, 4), min(w, 4)),
             lambda w: 2 * 45150 * min(w, 4), 0, "", (2, 4)),
    "fails1": (lambda w: loop("DPAR FOR k TO 2 DO INT m = meet (1, 2); (m = 0 | 7 |: k = 1 | m OVER (k - 1) | forever) OD"),
               lambda w: "", 1, r"DPAR FOR@[^ ]*:\d+:\d+\[1\]", (2, 4, 16)),
    "fails2": (lambda w: loop("DPAR FOR k TO 2 DO INT m = meet (1, 2); (m = 0 | 7 |: k = 2 | m OVER (k - 2) | spend (20000)) OD"), lambda w: "", 1, r"DPAR FOR@[^ ]*:\d+:\d+\[2\]", (2, 4, 16)),
    "both": (lambda w: loop("DPAR FOR k TO 2 DO INT m = meet (1, 2); (k = 1 | spend (20000) | m) OVER (m - 1) OD"), lambda w: "", 1, r"DPAR FOR@[^ ]*:\d+:\d+\[1\]", (2, 4, 16)),
    "deep": (lambda w: HEAD + "  PURE PROC down = (INT k) INT: 1 + down (k + 1);\n"
             "  print ((whole (sum (DPAR FOR k TO 2 DO INT m = meet (1, 2); (m = 0 | 7 |: k = 1 | down (m) | m) OD), 0), newline))\nEND\n", lambda w: "", 71, r"exhausted in task main/DPAR FOR@[^ ]*\[1\]", (2, 4)),
    "forks": (lambda w: HEAD + "  PROC (INT) INT start = NEST BLOCKING C \"beside_start\"; PURE PROC (INT) INT start here = NEST PURE C \"beside_start\";\n"
              "  PURE PROC work = (INT k) INT: BEGIN [1 : 20000] INT a; FOR i TO UPB a DO a[i] := i + k OD; [] INT b = a; (k MOD 8 = 0 | start here (k) | k) + b[1] - 1 END;\n"
              "  FUT INT f = ASYNC BEGIN INT s := 0; TO 20 DO [] INT r = DPAR FOR k TO 64 DO work (k) OD; FOR k TO UPB r DO s +:= r[k] OD OD; s END;\n"
              "  INT t := 0; TO 400 DO t +:= start (1) OD;\n  print ((whole (t + AWAIT f, 0), newline))\nEND\n", lambda w: 20 * 64 * 65 + 400, 0, "", (2, 8, 16)),
    "spawns": (lambda w: HEAD + "  PURE PROC (INT) INT spawn = NEST PURE C \"beside_spawn\";\n"
               "  print ((whole (sum (DPAR FOR k TO 8 DO INT s := 0; TO (k = 1 | 40 | 4) DO s +:= spawn (k) OD; s OD), 0), newline))\nEND\n", lambda w: 40 + 4 * 35, 0, "", (2, 4, 16)),
    "commands": (lambda w: HEAD + "  PURE PROC (INT) INT command = NEST PURE C \"beside_command\";\n  print ((whole (sum (DPAR FOR k TO 8 DO command (k) OD), 0), newline))\nEND\n", lambda w: 36, 0, "", (2, 4, 16)),
    "pins": (lambda w: HEAD + "  PURE PROC (INT) INT pin = NEST PURE C \"beside_pin\", free = NEST PURE C \"beside_free\";\n  INT a = sum (DPAR FOR k TO 8 DO (k = 1 | pin (10000) | spend (2000)) OD);\n"
             "  print ((whole (a + sum (DPAR FOR k TO 64 DO spend (300) - 300 + free (k) OD), 0), newline))\nEND\n", lambda w: 24000 + 2080, 0, "", (2, 4, 16)),
    "holds": (lambda w: HEAD + "  PURE PROC (PURE PROC (INT) INT, INT) INT hold = NEST PURE C \"beside_hold\"; PURE PROC (INT) INT clear = NEST PURE C \"beside_clear\";\n"
              "  PURE PROC brief = (INT x) INT: BEGIN [] INT r = DPAR FOR k TO 3 DO k + x OD; r[1] END;\n  INT s := 0; TO 3000 DO s +:= brief (1) OD; s +:= hold (brief, 1);\n"
              "  s +:= sum (DPAR FOR k TO 8 DO spend (3000) OD);\n  print ((whole (s + sum (DPAR FOR k TO 64 DO spend (300) - 300 + clear (k) OD), 0), newline))\nEND\n", lambda w: 6002 + 24000 + 2080, 0, "", (2, 4, 16)),
    "begins": (lambda w: HEAD + "  PURE PROC (PURE PROC (INT) INT, INT) INT hold = NEST PURE C \"beside_hold\";\n"
               "  PURE PROC long = (INT x) INT: BEGIN [] INT r = DPAR FOR k TO 8 DO REAL y := k; INT us = spend (2000); y := y * us / 6000; ENTIER (y * 3 + 0.5) OD; INT s := x; FOR k TO 8 DO s +:= r[k] OD; s END;\n"
               "  print ((whole (hold (long, 1), 0), newline))\nEND\n", lambda w: 37, 0, "", (2, 4, 16)),
    "child": (lambda w: HEAD + "  PROC (INT) INT fork now = NEST BLOCKING C \"beside_fork\", fork here = NEST C \"beside_fork\", ended = NEST BLOCKING C \"beside_ended\", failed = NEST BLOCKING C \"beside_failed\", rest = NEST BLOCKING C \"beside_spend\", leave = NEST C \"beside_leave\";\n"
              "  PROC both = INT: BEGIN SEMA s = LEVEL 0; INT a := 0, b := 0; PAR ((a := rest (2000); UP s), (DOWN s; b := rest (1000))); a + b END;\n"
              "  PROC all = INT: sum (DPAR FOR k TO 40 DO spend (300) * k OD) + both;\n"
              "  INT before = all; INT kid = fork now (1); INT behind = all;\n  IF kid = 0 THEN VOID (leave (behind - before)) FI;\n"
              "  INT well = ended (1); INT other := 1; PAR (VOID (rest (100000)), other := fork here (1)); IF other = 0 THEN VOID (leave (0)) FI;\n"
              "  INT ill = failed (1); INT third := 1; PAR (VOID (rest (100000)), (third := fork here (1); (third = 0 | GOTO out)));\n"
              "  print ((whole (behind + well + ill + failed (1), 0), newline));\n  out: IF third = 0 THEN VOID (leave (0)) FI\nEND\n",
              lambda w: 300 * 820 + 3000 + 3, 0, "", (2, 4, 16)),
}
SESSION = ('PURE PROC (INT, INT) INT meet = NEST PURE C "beside_meet"\n[] INT a = DPAR FOR k TO 2 DO meet (1, 2) * k OD\na[1] + a[2]\n'
           '[] INT b = DPAR FOR k TO 2 DO INT m = meet (2, 2); m OVER (k - 1) OD\n[] INT c = DPAR FOR k TO 2 DO meet (3, 2) * k * 10 OD\nc[1] + c[2]\n')

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--compile", action="append", default=[]); ap.add_argument("--session"); ap.add_argument("--only"); ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args(); bad = []; runs = 0
    with tempfile.TemporaryDirectory(prefix="beside-") as d:
        with open(d + "/beside.c", "w") as f: f.write(LIBRARY)
        p = subprocess.run((os.environ.get("CC") or "cc").split() + ["-O1", "-shared", "-fPIC", d + "/beside.c", "-o", d + "/libpa68beside.so"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        if p.returncode: print("BESIDE FAIL the library does not compile: " + p.stderr[-300:]); return 1
        base = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}; base["LD_LIBRARY_PATH"] = ":".join([d] + [x for x in [base.get("LD_LIBRARY_PATH")] if x])
        def one(job):
            how, cmd, name, w = job; text, out, status, err, _ = P[name]; what = "%s, %s, %d workers" % (name, how, w)
            src = "%s/%s_%s_%d.a68" % (d, name, re.sub(r"\W", "", how), w); exe = src[:-4]
            with open(src, "w") as f: f.write(text(w))
            c = run_limited(cmd.split() + ["-L", d, src, "-o", exe], 600)
            if c.returncode: return ["%s: the program does not compile: %s" % (what, c.stderr[-300:])], 0
            got = []; n = 0
            for more in ({}, {"PA68_GC": "stress,poison"}) if name == "rows" else ({}, {"PA68_LATE_NS": "1"}):
                env = dict(base, PA68_WORKERS=str(w), PA68_TASK_STACK="1M", **more)
                r = run_limited([exe], 120, env=env, cwd=d); n += 1
                due = "" if out(w) == "" else "%d\n" % out(w)
                if r.returncode != status or r.stdout != due or not re.search(err, r.stderr): got.append("%s%s: status %s, output %r, error %r; due %s, %r, %s" % (what, "".join(", %s=%s" % x for x in more.items()), r.returncode, r.stdout[:80], r.stderr[-200:], status, due, err))
            return got, n
        jobs = [(h.split("=", 1)[0], h.split("=", 1)[1], name, w) for h in a.compile for name in P if not a.only or a.only in name for w in P[name][4]]
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            for got, n in pool.map(one, jobs): bad += got; runs += n
        if a.session and not a.only:
            for w in (2, 4):
                r = run_limited(a.session.split() + ["-L", d], 300, input='PR link "pa68beside" PR ' + SESSION, env=dict(base, PA68_WORKERS=str(w))); runs += 1
                if r.returncode or not re.search(r"\b3\b[\s\S]*\b30\b", r.stdout) or not re.search(r"\[1\]", r.stderr + r.stdout): bad.append("session, %d workers: status %s, output %r, error %r" % (w, r.returncode, r.stdout[-200:], r.stderr[-300:]))
    for b in bad: print("BESIDE FAIL " + b)
    print("beside: %d runs of loops whose iterations wait for one another: %s" % (runs, "%d failures" % len(bad) if bad else "all as due"))
    return 1 if bad else 0

if __name__ == "__main__": sys.exit(main())
