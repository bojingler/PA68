/* ownstack.c - a tool of the bootstrap stage gives itself the stack it needs (X91).

   The tools that GNU Algol 68 compiles keep the local rows and strings of a routine on the machine stack until the
   routine returns, so their stack grows with their input: the compiler needs 16 MiB for a program of one line
   natively, the compiled session 64 MiB before its first input, the compiler on itself 0.36 GiB.  A shell gives a
   program 8 MiB.  The recipes of the Makefile (tools/limits.sh) and the wrappers (pa68nc, pa68cc, pa68jrun) ask for
   more before they start a tool; a tool started by hand had what the shell gave it, and `pa68i --native` ended
   with "the stack is exhausted" before its first input, `pa68c --native` with a fault.

   The rule, the one of tools/limits.sh: the soft limit of the stack becomes PA68_STACK_KB kilobytes (8 GiB unless
   set), or the hard limit where that is lower.  A limit that has to grow is good for certain at the next exec
   only: the system lays the address space out from the limit it finds then, and whatever the limit becomes later,
   the stack meets the mappings below it after 128 MiB and a distance drawn at random (none where the address
   space is not randomised: 200 MiB of stack ended there with the limit raised in place, and a gigabyte passed
   eight times of eight with the random distance).  So the tool executes itself once more with the limit set;
   the second time the limit does not grow and the tool goes on.  A limit that has to shrink (none at all: a
   recursion without an end would take the machine's memory, doc/validation.md) is set in place.  Nothing here
   fails: where the system refuses, the tool runs with what it has.

   This object is linked into every program of the bootstrap stage (the Makefile's PROGRAMS), and into the tools that
   PA/68 builds of the compiler's sources (stage 1, D108).  Their local rows lie on the data stack of the runtime, but
   their parser recurses on the machine stack: brackets nested a thousand deep took the interpreter of stage 1 past
   the 8 MiB of a shell (E-SYN-1's test, tests/run/fail_nesting.a68).  A user's program that PA/68 compiles has none.  The C library hands a constructor the
   arguments of the program (the GNU C library does; the target is x86_64-linux-gnu). */
#define _GNU_SOURCE
#include <stdlib.h>
#include <sys/resource.h>
#include <unistd.h>

/* (X210) a tool's runtime reads neither PA68_MAIN_STACK nor PA68_TASK_STACK for itself (rt/c/pa68par.c): they are the
   stacks of the program the tool hosts, which the interactive engine hands on (pa_x_jit_stacks) and the interpreter
   takes for its depth of calls */
const int pa_stacks_hosted = 1;

static void __attribute__ ((constructor)) pa68_own_stack (int argc, char **argv, char **envp)
{
  struct rlimit now; int grows;
  rlim_t want = (rlim_t) 8388608 * 1024;
  const char *given = getenv ("PA68_STACK_KB");
  (void) argc; (void) envp;
  if (given != NULL) {   /* (a number of kilobytes, above 0, that bytes can say; anything else is the default) */
    char *end; unsigned long long kb = strtoull (given, &end, 10);
    if (*end == 0 && kb > 0 && kb <= 0x3fffffffffffffULL) want = (rlim_t) kb * 1024;
  }
  if (getrlimit (RLIMIT_STACK, &now) != 0) return;
  if (want > now.rlim_max) want = now.rlim_max;   /* (no limit is the largest number of its type) */
  grows = want > now.rlim_cur;   /* (the second time it does not: the limit is what is wanted) */
  now.rlim_cur = want;
  if (setrlimit (RLIMIT_STACK, &now) != 0) return;
  if (grows) execv ("/proc/self/exe", argv);   /* (it returns only where it failed: on, with the limit as set) */
}
