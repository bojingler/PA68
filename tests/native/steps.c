/* steps.c: the instructions a stretch of a program executes, counted by the processor's own single step (tests/tools/steps.py
   compiles it into a library that the programs of the cost checks name: PR link "pa68steps" PR).

   A time says what a stretch cost and what else the machine did meanwhile; the count of its instructions says the first
   alone, and is the same in every run.  pa68_steps_begin sets the trap flag of the calling thread: from then on the
   processor traps behind every instruction, and the handler here counts (a microsecond an instruction, so a stretch has
   some ten thousand of them and not a hundred million).  pa68_steps_end ends the count and yields it.  Counted apart are
   the instructions that lock the bus (a lock prefix, an exchange with storage: what a mutex, a park or a shared counter
   is made of) and the calls of the system.  Only the calling thread is counted.  A string instruction traps at every
   element, so a copy made by one counts by its length.

   A whole run is counted where the library is loaded before a program's own (LD_PRELOAD) and PA68_STEPS_WHOLE names a
   file: from the program's first constructor to its end, into the file (tests/tools/startcost-check.py).

   -1: this processor or this system does not let the count be had (no x86-64, or the traps do not come). */
#define _GNU_SOURCE
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#if defined(__x86_64__) && defined(__linux__)
#include <ucontext.h>

static __thread int64_t steps, locked, calls;
static __thread volatile int counting;

enum { OTHER, LOCKED, CALL };

static int kind(const unsigned char *p) {   /* of the instruction that comes next */
  int i = 0;
  for (; i < 14; i++) {   /* (the prefixes: an operand's size, a repetition, a segment) */
    unsigned char c = p[i];
    if (c == 0xf0) return LOCKED;
    if (c != 0x66 && c != 0x67 && c != 0xf2 && c != 0xf3 && c != 0x2e && c != 0x36 && c != 0x3e && c != 0x26 && c != 0x64 && c != 0x65) break;
  }
  if ((p[i] & 0xf0) == 0x40) i++;   /* (REX) */
  if ((p[i] == 0x86 || p[i] == 0x87) && (p[i + 1] & 0xc0) != 0xc0) return LOCKED;   /* (xchg with storage locks without a prefix) */
  if (p[i] == 0x0f && p[i + 1] == 0x05) return CALL;
  return OTHER;
}

static void trap(int sig, siginfo_t *info, void *context) {
  ucontext_t *u = context; (void)sig; (void)info;
  if (!counting) { u->uc_mcontext.gregs[REG_EFL] &= ~0x100LL; return; }   /* (behind the end: the flag goes with the frame) */
  int k = kind((const unsigned char *)u->uc_mcontext.gregs[REG_RIP]);
  steps++; locked += k == LOCKED; calls += k == CALL;
}

void pa68_steps_begin(void) {
  struct sigaction a; memset(&a, 0, sizeof a);
  a.sa_sigaction = trap; a.sa_flags = SA_SIGINFO;
  sigaction(SIGTRAP, &a, 0);
  steps = locked = calls = 0; counting = 1;
  __asm__ volatile("pushfq; orq $0x100, (%%rsp); popfq" ::: "cc", "memory");
}
int64_t pa68_steps_end(void) { counting = 0; return steps > 0 ? steps : -1; }
int64_t pa68_steps_locked(void) { return locked; }
int64_t pa68_steps_calls(void) { return calls; }

static const char *whole;
static __attribute__((constructor)) void whole_begin(void) { whole = getenv("PA68_STEPS_WHOLE"); if (whole) pa68_steps_begin(); }
static __attribute__((destructor)) void whole_end(void) {
  if (!whole) return;
  long long n = pa68_steps_end(); FILE *f = fopen(whole, "w");
  if (f) { fprintf(f, "%lld %lld %lld\n", n, (long long)locked, (long long)calls); fclose(f); }
}
#else
void pa68_steps_begin(void) { }
int64_t pa68_steps_end(void) { return -1; }
int64_t pa68_steps_locked(void) { return -1; }
int64_t pa68_steps_calls(void) { return -1; }
#endif
