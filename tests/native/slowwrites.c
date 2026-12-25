/* slowwrites - what tests/tools/ends-check.py puts between a program and the system, and the C functions its programs call.
   Loaded before the C library (LD_PRELOAD): PA68_SLOW_WRITES="MS PART" lets a thread that is not the program's first
   sleep MS milliseconds before each write (not to the standard error), so that the program comes to its end while a
   worker is in one.  PART above 0: such a write takes PART bytes at the most, and every other one is interrupted
   (EINTR).  PA68_COUNT_SLEEPS=1: how often the program's first thread went to sleep, on the standard error at its end.
   PA68_COUNT_WRITES=1: how many writes of the standard output began behind the call of exit that ends_exit_in makes; at
   five thousand the program ends there.
   PA68_TWO_ENDS="HOW FD": a worker's end comes first, and then the program's.  The program prints when both workers are in
   their C functions (ends_ready 2), and says when it has (ends_printed): then ends_writer returns, whose next call writes
   the text out, and ends_deep behind that; ends_waiting is set when an end behind that sleeps, whose sleeps are long; a byte goes
   to FD when the program's first thread sleeps as well: whoever may take the lines is that one.  ends_how is HOW. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <time.h>
#include <ucontext.h>
#include <unistd.h>
static int ms = 0, part = 0, sleeps = 0, writes = 0;
static volatile int leaving = 0, in_write = 0; static int tell = -1;
int32_t ends_waiting = 0, ends_how = -1, ends_ready = 0, ends_printed = 0;
static __thread int turn;
static void nap(int n) { struct timespec t = { n / 1000, n % 1000 * 1000000L }; while (syscall(SYS_nanosleep, &t, &t) != 0 && errno == EINTR) { } }
static void count(void) { fprintf(stderr, "sleeps %d\n", sleeps); }
static void count_writes(void) { dprintf(2, "writes %d\n", writes); }
__attribute__((constructor)) static void asked(void) {
  const char *v = getenv("PA68_SLOW_WRITES"); if (v) sscanf(v, "%d %d", &ms, &part);
  v = getenv("PA68_TWO_ENDS"); if (v) sscanf(v, "%d %d", &ends_how, &tell);
  if (getenv("PA68_COUNT_SLEEPS")) atexit(count);
  if (getenv("PA68_COUNT_WRITES")) atexit(count_writes);
}
static int first(void) { return syscall(SYS_gettid) == getpid(); }
ssize_t write(int fd, const void *p, size_t n) {
  if (fd == 1 && ends_how >= 0 && !first()) in_write = 1;
  if (fd != 2 && ms > 0 && !first()) {
    nap(ms);
    if (part > 0 && ++turn % 2 == 0) { errno = EINTR; return -1; }
    if (part > 0 && n > (size_t)part) n = (size_t)part;
  }
  if (fd == 1 && leaving && __atomic_add_fetch(&writes, 1, __ATOMIC_RELAXED) == 5000) { count_writes(); _exit(98); }
  return syscall(SYS_write, fd, p, n);
}
int clock_nanosleep(clockid_t c, int how, const struct timespec *t, struct timespec *left) {
  if (in_write && !first()) { __atomic_store_n(&ends_waiting, 1, __ATOMIC_RELEASE); nap(50); return 0; }
  if (ends_waiting && first() && tell >= 0) { syscall(SYS_write, tell, "x", 1); tell = -1; }
  if (first()) sleeps++;
  return syscall(SYS_clock_nanosleep, c, how, t, left) == 0 ? 0 : errno; }
int nanosleep(const struct timespec *t, struct timespec *left) { if (first()) sleeps++; return (int)syscall(SYS_nanosleep, t, left); }

/* a logger as programs have one: the standard output becomes a pipe that a thread of the program reads and passes on */
static int in, onto; static pthread_t logger;
static void *passes_on(void *a) { char b[4096]; ssize_t n; while ((n = read(in, b, sizeof b)) > 0) for (ssize_t k = 0; k < n; ) { ssize_t r = syscall(SYS_write, onto, b + k, (size_t)(n - k)); if (r <= 0) return a; k += r; } return a; }
static void log_ends(void) { close(1); pthread_join(logger, NULL); }
int32_t ends_logger(void) { int p[2]; if (pipe(p) != 0) return 1; fcntl(p[1], F_SETPIPE_SZ, 4096); onto = dup(1); dup2(p[1], 1); close(p[1]); in = p[0]; pthread_create(&logger, NULL, passes_on, NULL); atexit(log_ends); return 0; }
/* a stack without an end (deep above 0) once another worker is in its write; the last call is no jump */
static int32_t down(int32_t n) { volatile int32_t here[64]; here[n & 63] = n; return n < 0 ? 0 : down(n + 1) + here[n & 63]; }
static void printed(void) { while (!__atomic_load_n(&ends_printed, __ATOMIC_ACQUIRE)) nap(1); }
double ends_writer(double x) { static int called = 0; if (!called++) { __atomic_add_fetch(&ends_ready, 1, __ATOMIC_RELEASE); printed(); } return x; }
int32_t ends_deep(int32_t deep) { __atomic_add_fetch(&ends_ready, 1, __ATOMIC_RELEASE); printed(); while (!in_write) nap(1); return deep > 0 ? down(1) : 0; }
/* answers after a tenth of a second */
double ends_later(double x) { nap(100); return x; }
/* the C library's exit in a thread of its own, n milliseconds later */
static void *leaves(void *a) { nap((int)((intptr_t)a >> 8)); leaving = 1; exit((int)((intptr_t)a & 255)); }
int32_t ends_exit_in(int32_t n, int32_t code) { pthread_t t; return pthread_create(&t, NULL, leaves, (void *)(((intptr_t)n << 8) + code)); }
/* f called on a stack of so many bytes, behind a page that nobody may touch */
typedef int32_t (*callback)(int32_t);
static ucontext_t here, there; static callback f; static int32_t yield;
static void entry(void) { yield = f(2); }
int32_t ends_on_context(callback g, int32_t bytes) {
  char *m = mmap(NULL, (size_t)bytes + 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); mprotect(m, 4096, PROT_NONE);
  f = g; getcontext(&there); there.uc_stack.ss_sp = m + 4096; there.uc_stack.ss_size = (size_t)bytes; there.uc_link = &here;
  makecontext(&there, entry, 0); swapcontext(&here, &there); return yield;
}
