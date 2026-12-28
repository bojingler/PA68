/* told_test.c - (V11) what a program tells at its end of the word `verify` (rt/c/pa68vec_told.h), with the runtime alone: no program and no device.  A child process each,
   whose standard error the parent reads:

     table    eight threads give 1000 differences at once: the 64 lines that are kept are whole and each another, the rest are counted, and the last line has all counts
     exit     the C library's exit, begun by four threads at once, tells once
     now      the immediate end (pa68_sys_exit_now, status 71) in the handler of a signal, on an alternate stack of 24 KiB, with 256 of the table's bytes written by a thread that was
              stopped in the middle of giving a line: that line is not told, everything else is.  From the signal on, the test's own versions of what may wait, allocate or format
              (malloc and its kin, the mutexes and conditions, stdio) end the process with status 99: the thread that was interrupted has the allocator's lock and the layer's, and
              waits for nobody
     both     one thread exits while another ends at once: the lines are told once, and whole, for the later one waits
     fork     the child of a fork that ends tells nothing, its parent once
     not      a computation that could not be compared: the last line begins with INCOMPLETE, so that `0 different' is not read as all being well

   Built with the runtime's archives; run with PA68_VEC=verify.  Usage: told_test */
#define _GNU_SOURCE
#define PA_PROGRAM   /* (the runtime's state is this program's) */
#include <dlfcn.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <sys/syscall.h>
#include <unistd.h>
#include "pa68rt.h"
#include "pa68vec.h"
static const char *pa_pos(int64_t node) { (void)node; return "told_test"; }
extern void pa68_sys_exit_now(int32_t code, const uint8_t *message, size_t length) __attribute__((noreturn));

/* what the handler must not call.  (The C library's own names for the allocator's work) */
static _Atomic int inside; static pthread_t interrupted;
static void refuse(const char *what) {
  if (!atomic_load(&inside) || !pthread_equal(pthread_self(), interrupted)) return;
  const char m[] = "told_test: called in the handler: "; if (write(2, m, sizeof m - 1) < 0 || write(2, what, strlen(what)) < 0 || write(2, "\n", 1) < 0) {}
  _exit(99);
}
extern void *__libc_malloc(size_t), *__libc_calloc(size_t, size_t), *__libc_realloc(void *, size_t); extern void __libc_free(void *);
void *malloc(size_t n) { refuse("malloc"); return __libc_malloc(n); }
void *calloc(size_t k, size_t n) { refuse("calloc"); return __libc_calloc(k, n); }
void *realloc(void *p, size_t n) { refuse("realloc"); return __libc_realloc(p, n); }
void free(void *p) { if (p) refuse("free"); __libc_free(p); }
#define REAL(name) static __typeof__(&name) real; if (!real) real = (__typeof__(&name))dlsym(RTLD_NEXT, #name)
int pthread_mutex_lock(pthread_mutex_t *m) { refuse("pthread_mutex_lock"); REAL(pthread_mutex_lock); return real(m); }
int pthread_cond_wait(pthread_cond_t *c, pthread_mutex_t *m) { refuse("pthread_cond_wait"); REAL(pthread_cond_wait); return real(c, m); }
int vsnprintf(char *b, size_t n, const char *f, va_list a) { refuse("vsnprintf"); REAL(vsnprintf); return real(b, n, f, a); }
size_t fwrite(const void *p, size_t s, size_t n, FILE *f) { refuse("fwrite"); REAL(fwrite); return real(p, s, n, f); }
int fflush(FILE *f) { refuse("fflush"); REAL(fflush); return real(f); }
/* (two ends at once: every line takes its time, so that the other end comes while the first is telling) */
static int slow;
ssize_t write(int fd, const void *p, size_t n) { if (slow && fd == 2 && n > 100) usleep(2000); return syscall(SYS_write, fd, p, n); }

static void give(int from, int n) {
  for (int i = from; i < from + n; i++) { char b[300]; int k = snprintf(b, sizeof b, "pa68 vec: verify: DIFFERENT: number %d ", i); while (k < 250) b[k++] = (char)('a' + i % 26); b[k] = 0; pa_x_vec_told_line(b); }
}
static void *giver(void *a) { give((int)(intptr_t)a * 125, 125); for (int i = 0; i < 10; i++) pa_x_vec_told_count(PA_VEC_TOLD_COMPARED); pa_x_vec_told_count(PA_VEC_TOLD_DIFFERENT); return NULL; }
static void table(void) { pthread_t t[8]; for (int i = 0; i < 8; i++) pthread_create(&t[i], NULL, giver, (void *)(intptr_t)i); for (int i = 0; i < 8; i++) pthread_join(t[i], NULL); }
static pthread_barrier_t bar;
static void *exiter(void *a) { (void)a; pthread_barrier_wait(&bar); exit(0); }
static void *at_once(void *a) { (void)a; static const char m[] = "the end\n"; pthread_barrier_wait(&bar); pa68_sys_exit_now(0, (const uint8_t *)m, sizeof m - 1); }
static void handler(int s) { (void)s; static const char m[] = "the end\n"; atomic_store(&inside, 1); pa68_sys_exit_now(71, (const uint8_t *)m, sizeof m - 1); }
static pthread_mutex_t layers = PTHREAD_MUTEX_INITIALIZER;
static char *guard;   /* a line whose second half lies where nothing can be read: the thread that gives it is stopped in the middle, by the signal of that very read */
static int child(const char *mode) {
  if (!strcmp(mode, "table")) { table(); exit(0); }
  if (!strcmp(mode, "not")) { pa_x_vec_told_count(PA_VEC_TOLD_COMPARED); pa_x_vec_told_count(PA_VEC_TOLD_NOT); exit(0); }
  if (!strcmp(mode, "exit") || !strcmp(mode, "both")) {
    int now = mode[0] == 'b'; slow = 1; pthread_t t[4]; pthread_barrier_init(&bar, NULL, 4); give(0, 3);
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, now && i == 0 ? at_once : exiter, NULL);
    for (;;) pause();
  }
  if (!strcmp(mode, "fork")) { give(0, 1); pid_t p = fork(); if (p == 0) exit(0); int st; waitpid(p, &st, 0); exit(0); }
  /* now */
  long page = sysconf(_SC_PAGESIZE); guard = mmap(NULL, (size_t)(2 * page), PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); mprotect(guard + page, (size_t)page, PROT_NONE);
  memset(guard, 'x', (size_t)page); stack_t ss = { .ss_sp = __libc_malloc(24576), .ss_size = 24576 }; sigaltstack(&ss, NULL);
  struct sigaction sa = { .sa_handler = handler, .sa_flags = SA_ONSTACK }; sigaction(SIGSEGV, &sa, NULL);
  give(0, 2); for (int i = 0; i < 1234567; i++) pa_x_vec_told_count(PA_VEC_TOLD_COMPARED);
  interrupted = pthread_self(); pthread_mutex_lock(&layers); pa_x_vec_told_line(guard + page - 256); return 98;
}
static int bad;
static void judge(const char *mode, int status, const char *wants, const char *or, const char *still) {   /* wants (or, still: others that are right too): the lines that the end tells, the differences counted */
  static char b[1 << 20]; int fd[2], n = 0, st; if (pipe(fd)) exit(2);
  pid_t p = fork(); if (p == 0) { dup2(fd[1], 2); close(fd[0]); close(fd[1]); execl("/proc/self/exe", "told_test", mode, (char *)NULL); _exit(97); }
  close(fd[1]); for (ssize_t r; (r = read(fd[0], b + n, sizeof b - 1 - (size_t)n)) > 0;) n += (int)r;
  close(fd[0]); b[n] = 0; waitpid(p, &st, 0);
  if (!WIFEXITED(st) || WEXITSTATUS(st) != status) { printf("told: %s: status %d (signal %d), %d expected: %.300s\n", mode, WEXITSTATUS(st), WTERMSIG(st), status, b); bad++; return; }
  int lines = 0, seen[1000] = { 0 }; char rest[4000]; int k = 0;
  for (char *l = strtok(b, "\n"); l; l = strtok(NULL, "\n")) {
    int i = -1; if (sscanf(l, "pa68 vec: verify: DIFFERENT: number %d ", &i) == 1) {
      if (i < 0 || i > 999 || seen[i]++ || strlen(l) != 250 || strspn(l + strlen(l) - 200, (char[]){ (char)('a' + i % 26), 0 }) != 200) { printf("told: %s: a line that is cut, or there twice: %.80s\n", mode, l); bad++; }
      lines++; continue;
    }
    k += snprintf(rest + k, sizeof rest - (size_t)k, "%s|", l); if (k > 3000) break;
  }
  k += snprintf(rest + k, sizeof rest - (size_t)k, "%d lines", lines);
  if (strcmp(rest, wants) != 0 && (!or || (strcmp(rest, or) != 0 && strcmp(rest, still) != 0))) { printf("told: %s: %s\n   expected: %s\n", mode, rest, wants); bad++; }
}
int main(int argc, char **argv) {
  if (argc > 1) return child(argv[1]);
  if (!pa_vec_verify) { printf("told: PA68_VEC=verify was not read\n"); return 1; }
  pa_vec_verify = 0; setenv("PA68_VEC", "verify", 1);
  judge("table", 0, "pa68 vec: verify: and 936 differences more|pa68 vec: verify: 80 computations compared, 8 different|64 lines", NULL, NULL);
  for (int i = 0; i < 40; i++) judge("exit", 0, "pa68 vec: verify: 0 computations compared, 0 different|3 lines", NULL, NULL);
  judge("now", 71, "the end|pa68 vec: verify: 1234567 computations compared, 0 different|2 lines", NULL, NULL);
  judge("fork", 0, "pa68 vec: verify: 0 computations compared, 0 different|1 lines", NULL, NULL);
  judge("not", 0, "pa68 vec: verify: INCOMPLETE: 1 computation was NOT compared (no memory), and nothing is known of it; 1 computation compared, 0 different|0 lines", NULL, NULL);
  for (int i = 0; i < 40; i++)   /* (the immediate end's message stands before the lines, behind them, or not at all: whoever is first) */
    judge("both", 0, "the end|pa68 vec: verify: 0 computations compared, 0 different|3 lines", "pa68 vec: verify: 0 computations compared, 0 different|3 lines", "pa68 vec: verify: 0 computations compared, 0 different|the end|3 lines");
  if (bad) { printf("told: %d failures\n", bad); fflush(stdout); _exit(1); }
  printf("told: 64 differences are kept and the rest counted; the end tells once, whichever way it comes, also where its thread was stopped with every lock\n"); fflush(stdout); _exit(0);
}
