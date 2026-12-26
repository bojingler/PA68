/* scribble - functions of the C library that change errno where they succeed, as POSIX lets them (free excepted): loaded before the C library (LD_PRELOAD) by
   tests/tools/errno-check.py.  Whatever the runtime asks of the system between a call of a C function and the read of errno
   (memory, a wait, a switch of threads, a write) then leaves 4242 there, and a place at which the runtime does not keep the
   program's value shows at every run.  Where PA68_SCRIBBLE names a program, in that program alone: a tool that starts
   others leaves them as they are. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <poll.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
static int here;   /* 1: this program's */
__attribute__((constructor)) static void begins(void) {
  const char *of = getenv("PA68_SCRIBBLE");
  here = !of || strcmp(of, program_invocation_short_name) == 0;
}
void scribble_from_here(void) { here = 1; }   /* (the tool asks whether the functions below are the ones in use) */
#define WELL(TYPE, CALL) { TYPE r = CALL; if (here) errno = 4242; return r; }
extern void *__libc_malloc(size_t), *__libc_calloc(size_t, size_t), *__libc_realloc(void *, size_t);
void *malloc(size_t n) WELL(void *, __libc_malloc(n))
void *calloc(size_t n, size_t s) WELL(void *, __libc_calloc(n, s))
void *realloc(void *p, size_t n) WELL(void *, __libc_realloc(p, n))
/* the calls of the system: a refusal keeps the error it has */
#define SYSTEM(CALL) do { long r_ = (CALL); if (r_ != -1 && here) errno = 4242; return r_; } while (0)
ssize_t write(int fd, const void *p, size_t n) { SYSTEM(syscall(SYS_write, fd, p, n)); }
ssize_t read(int fd, void *p, size_t n) { SYSTEM(syscall(SYS_read, fd, p, n)); }
int madvise(void *p, size_t n, int a) { SYSTEM(syscall(SYS_madvise, p, n, a)); }
int munmap(void *p, size_t n) { SYSTEM(syscall(SYS_munmap, p, n)); }
int mprotect(void *p, size_t n, int f) { SYSTEM(syscall(SYS_mprotect, p, n, f)); }
void *mmap(void *p, size_t n, int f, int g, int fd, off_t o) { void *r = (void *)syscall(SYS_mmap, p, n, f, g, fd, o); if (r != MAP_FAILED && here) errno = 4242; return r; }
int nanosleep(const struct timespec *a, struct timespec *b) { SYSTEM(syscall(SYS_nanosleep, a, b)); }
int sched_yield(void) { SYSTEM(syscall(SYS_sched_yield)); }
int isatty(int fd) { static int (*f)(int); if (!f) f = (int (*)(int))dlsym(RTLD_NEXT, "isatty"); int r = f(fd); if (here && r) errno = 4242; return r; }
/* the waits and the switches of the pool */
#define NEXT(NAME, RESULT, FORMAL, ACTUAL) RESULT NAME FORMAL { static RESULT (*f) FORMAL; if (!f) f = (RESULT (*) FORMAL)dlsym(RTLD_NEXT, #NAME); WELL(RESULT, f ACTUAL) }
NEXT(pthread_mutex_lock, int, (pthread_mutex_t *m), (m))
NEXT(pthread_mutex_unlock, int, (pthread_mutex_t *m), (m))
NEXT(pthread_create, int, (pthread_t *t, const pthread_attr_t *a, void *(*g)(void *), void *x), (t, a, g, x))
static void *versioned(const char *name) { void *p = dlvsym(RTLD_NEXT, name, "GLIBC_2.3.2"); return p ? p : dlsym(RTLD_NEXT, name); }   /* (the condition variables have an older version under the same name) */
#define COND(NAME, FORMAL, ACTUAL) int NAME FORMAL { static int (*f) FORMAL; if (!f) f = (int (*) FORMAL)versioned(#NAME); WELL(int, f ACTUAL) }
COND(pthread_cond_wait, (pthread_cond_t *c, pthread_mutex_t *m), (c, m))
COND(pthread_cond_timedwait, (pthread_cond_t *c, pthread_mutex_t *m, const struct timespec *t), (c, m, t))
COND(pthread_cond_signal, (pthread_cond_t *c), (c))
COND(pthread_cond_broadcast, (pthread_cond_t *c), (c))
