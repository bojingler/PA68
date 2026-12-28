/* vec_log_test.c - (X196) the scheduler's log is whole (rt/c/pa68vec_sched.c, the paragraph before log_write): an end of the
   run that the layer or the runtime makes on purpose waits for the line that another thread is writing (a second at most),
   writes the log's last line (log-end why=... offers=...) and nothing is written behind it.  The system ends a process
   inside a write where it stands (at a page of a file), so before X196 a run that ended while a task wrote a line left the
   log cut mid-line, about once in two thousand runs under load.  Here the cut is made certain: the test's own write() (it
   stands in for the C library's for everything the test links: it writes through the system call) writes the first half
   of the line to be held and then waits, mid-line, until the main thread waits in the end (its system call a
   clock_nanosleep: the end's wait for the log's lock, read from /proc; the main thread itself waits for the hold by
   sched_yield) or ten seconds have passed, and writes the rest only then.  Every write to the log is also held to being one
   whole line (a count in memory shared with the parent).  For each end and each writer a child process opens the log
   (pa_sched_adopt with a device whose backend is the test's, verbose 2 and PA68_VEC_LOG), writes a line whole, starts a
   thread that writes the line to be held, and once that line is held half written ends the run.  The writers, one each of
   the log's three:
     layer   a line of the layer's (pa_sched_note: `held` and 1500 characters), under the scheduler's lock;
     sched   a line of the scheduler's own (say, through pa_sched_arena: `arena dev=0 ...`), under the scheduler's lock;
     sim     a line of the simulated device's (pa_vec_sim_say: `held` and 1500 characters), under none.
   The ends:
     exit    the runtime's exit (pa68_sys_exit: the C library's exit and its handlers, the layer's at_end last), status 0;
     lost    the layer's end by a lost device's values (pa_x_vec_die_lost: an immediate exit), status 71;
     abort   the collector's abort at a fault of its own (a library's entry that calls the collector), status 134 (the
             test's handler of SIGABRT ends the process without a core);
     sched   the scheduler's own abort at a broken lock order: the test's backend answers `where` (asked under the
             scheduler's lock in a plan) by asking for a plan itself, which asks the collector under that lock (a sim line
             held, which takes no lock of the scheduler's), status 134.
   The parent reads the log: it ends with the held line, whole, behind whole lines only, and then the end's line
   (log-end why=exit, lost or abort, offers=0); the end said what it says.  Where an end does not wait for the writer, the
   process is gone while the line is held and the log ends in its first half, in every run.  And:
     behind  the log is ended (pa_sched_log_end), then a line of each writer: none is written behind the end's line;
     order   the test runs itself again with PA68_VEC_VERBOSE=1, so that the layer's end works (its report flushes the
             standard output first: the test's fflush() writes a line of the layer's there), and exits: that line stands
             before the end's line (an end that ends the log before its work drops it);
     stuck   a line held for five seconds whatever the end does: the end goes on after its second, without its line (the
             line in progress is cut: the log could not be written), and the run ends in less than four seconds;
     fifo    the log a named pipe of one page that the parent does not read, filled to ten bytes short of its page by
             whole lines: the end's line does not fit, the end does not write it, and the run ends at once (a write would
             wait for ever).
   Linked with the runtime; no program.  Usage: vec_log_test DIR (its logs are written in DIR). */
#define _GNU_SOURCE
#define PA_PROGRAM   /* (the runtime's state is this program's) */
#include <dlfcn.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <fcntl.h>
#include "pa68rt.h"
#include "pa68vec.h"

static const char *pa_pos(int64_t node) { (void)node; return "vec_log_test"; }
extern void pa_x_vec_die_lost(void);
static _Atomic int held, armed, stuck, note_at_flush;
static _Atomic long *torn;   /* (shared with the parent) writes to the log that are not one whole line */
static _Atomic long written; /* the bytes written to the log (the case fifo) */
static void pause_ms(long ms) { struct timespec t = { ms / 1000, (ms % 1000) * 1000000L }; nanosleep(&t, NULL); }
static double now_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
static int main_waits(void) {   /* the main thread's system call is a clock_nanosleep (230 on x86-64): the end's wait */
  char path[64], b[64]; snprintf(path, sizeof path, "/proc/self/task/%d/syscall", (int)getpid());
  int fd = open(path, O_RDONLY); if (fd < 0) return 0;
  ssize_t n = read(fd, b, sizeof b - 1); close(fd);
  return n > 4 && !strncmp(b, "230 ", 4);
}
static int to_hold(const void *buf, size_t n) {
  return n > 18 && (!memcmp(buf, "pa68 sched: held ", 17) || !memcmp(buf, "pa68 sim: held ", 15) || !memcmp(buf, "pa68 sched: arena ", 18));
}
static int is_log(int fd) {   /* a write to the log: a descriptor beyond the standard ones, a file or a named pipe */
  struct stat st; return fd > 2 && fstat(fd, &st) == 0 && (S_ISREG(st.st_mode) || S_ISFIFO(st.st_mode));
}
ssize_t write(int fd, const void *buf, size_t n) {   /* the test's: the line to be held is held half written */
  int log = is_log(fd);
  if (torn && log && (n < 10 || (memcmp(buf, "pa68 sched: ", 12) && memcmp(buf, "pa68 sim: ", 10)) || ((const char *)buf)[n - 1] != '\n'
                      || memchr(buf, '\n', n - 1)))
    atomic_fetch_add(torn, 1);
  if (atomic_load(&armed) && to_hold(buf, n) && !atomic_exchange(&held, 1)) {
    size_t half = n / 2; ssize_t w = syscall(SYS_write, fd, buf, half);
    if (w != (ssize_t)half) return w;
    if (atomic_load(&stuck)) pause_ms(5000);
    else { for (int i = 0; i < 10000 && !main_waits(); i++) pause_ms(1); pause_ms(20); }
    w = syscall(SYS_write, fd, (const char *)buf + half, n - half);
    return w < 0 ? w : (ssize_t)half + w;
  }
  ssize_t w = syscall(SYS_write, fd, buf, n);
  if (log && w > 0) atomic_fetch_add(&written, w);
  return w;
}
int fflush(FILE *f) {   /* the test's: in the case order, a line of the layer's where the layer's end flushes the standard output */
  static int (*real)(FILE *);
  if (!real) real = (int (*)(FILE *))dlsym(RTLD_NEXT, "fflush");
  if (f == stdout && atomic_exchange(&note_at_flush, 0)) pa_sched_note("written while the layer's end works");
  return real(f);
}
static char body[1501], held_line[3][1600];   /* the line each writer writes */
static pa_vec_device devices[1];
static char arena[1 << 20] __attribute__((aligned(65536)));
static void *writer(void *x) {
  switch ((int)(intptr_t)x) {
  case 0: pa_sched_note("held %s", body); break;
  case 1: pa_sched_arena(&devices[0], arena, sizeof arena, 1); break;
  default: pa_vec_sim_say(held_line[2]); break;
  }
  return NULL;
}
static void hold_one(int w) {   /* a thread writes writer w's line, held half written */
  atomic_store(&armed, 1);
  pthread_t t; pthread_create(&t, NULL, writer, (void *)(intptr_t)w);
  double t0 = now_s();
  while (!atomic_load(&held)) { if (now_s() - t0 > 10) _exit(5); sched_yield(); }
}
static void *map_plain(void *ctx, size_t bytes) { (void)ctx; void *p = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); return p == MAP_FAILED ? NULL : p; }
static void *map_and_ask(void *ctx, size_t bytes) { pa68_gc_want(); return map_plain(ctx, bytes); }   /* a library's entry that calls the collector */
static int unmap_it(void *ctx, void *p, size_t bytes) { (void)ctx; return munmap(p, bytes); }
static void fill_it(void *ctx, void *p, int byte, size_t n) { (void)ctx; memset(p, byte, n); }
static int sched_case;   /* the test's backend's `where`: in the case sched, a plan asked for under the scheduler's lock */
static int test_where(pa_vec_device *d, const void *p, size_t n, unsigned char *map) {
  (void)p; memset(map, 0, n / 65536);
  if (sched_case) {
    hold_one(2);
    pa_sched_range w = { arena + 64, 4096, 0 }; long comp = 0;
    pa_sched_plan(d, &w, 1, 0, &comp);   /* (asks the collector under the scheduler's lock: the scheduler's abort) */
    _exit(3);
  }
  return PA_VEC_OK;
}
static void open_log(const char *log) {   /* the log opened by the scheduler's adoption, a device of the test's, a first line */
  setenv("PA68_VEC_LOG", log, 1);
  static const pa_gc_domain_ops plain = { map_plain, unmap_it, fill_it };
  static pa_vec_backend be = { .word = "test" }; be.where = test_where;
  const pa_vec_backend *bes[1] = { &be }; int32_t domain[1] = { pa68_gc_domain_new(&plain, NULL, (size_t)1 << 20, 1, 0) };
  devices[0].budget = 1 << 20; devices[0].granule = 65536; snprintf(devices[0].library, sizeof devices[0].library, "test");
  pa_sched_adopt(1, devices, bes, domain, 0, 1, 1, 1.5, NULL, 0, 2, 1 << 20, 0);
  pa_sched_note("first, whole");
}
static void child(const char *log, const char *how, int w) {
  open_log(log);
  if (!strcmp(how, "behind")) {   /* the log ends; the three writers' lines behind it are not written */
    pa_sched_log_end("exit");
    for (int k = 0; k < 3; k++) writer((void *)(intptr_t)k);
    _exit(0);
  }
  if (!strcmp(how, "sched")) {   /* a unit in an arena, and a plan that asks where it lies */
    pa_sched_arena(&devices[0], arena, sizeof arena, 1);
    pa_sched_block(arena + 64, 4096, NULL, &devices[0], 2, PA_BLOCK_NEW);
    sched_case = 1;
    pa_sched_range r = { arena + 64, 4096, 0 }; long comp = 0;
    pa_sched_plan(&devices[0], &r, 1, 0, &comp);
    _exit(6);   /* (the backend's `where` was not asked) */
  }
  if (!strcmp(how, "fifo")) {   /* whole lines up to ten bytes short of the pipe's page, then the end */
    static char fill[1600]; memset(fill, 'y', 1000); fill[1000] = 0;
    while (4096 - 10 - atomic_load(&written) - 18 > 1599) pa_sched_note("fill %s", fill);   /* (lines of 1018 bytes) */
    long room = 4096 - 10 - atomic_load(&written) - 18;   /* ("pa68 sched: fill " and the newline) */
    if (room < 1) _exit(7);
    memset(fill, 'y', (size_t)room); fill[room] = 0;
    pa_sched_note("fill %s", fill);
    if (atomic_load(&written) != 4096 - 10) _exit(8);
    pa68_sys_exit(0);
  }
  if (!strcmp(how, "stuck")) atomic_store(&stuck, 1);
  hold_one(w);
  if (!strcmp(how, "exit") || !strcmp(how, "stuck")) pa68_sys_exit(0);
  if (!strcmp(how, "lost")) pa_x_vec_die_lost();
  static const pa_gc_domain_ops ops = { map_and_ask, unmap_it, fill_it };
  int32_t d = pa68_gc_domain_new(&ops, NULL, (size_t)1 << 20, 1, 0);
  pa68_gc_alloc_in(d, 1000, 1, 0);
  _exit(3);
}
static void aborted(int sig) { _exit(128 + sig); }
static int failures;
static const char *writers[] = { "layer", "sched", "sim" };
static size_t read_file(const char *path, char *text, size_t cap) {
  FILE *f = fopen(path, "r"); size_t n = f ? fread(text, 1, cap - 1, f) : 0; if (f) fclose(f); text[n] = 0; return n;
}
static int lines_whole(const char *text, const char *end) {   /* every line begins as the log's lines do and ends in a newline */
  for (const char *p = text; p < end; ) {
    if (strncmp(p, "pa68 sched: ", 12) && strncmp(p, "pa68 sim: ", 10)) return 0;
    const char *e = memchr(p, '\n', (size_t)(end - p)); if (!e) return 0; p = e + 1;
  }
  return 1;
}
static double took;   /* the last child's time */
static int wait_child(pid_t p, double limit) {   /* its status, 128 + the signal; 999 where it ran beyond the limit (killed) */
  double t0 = now_s(); int st = 0;
  for (;;) {
    pid_t r = waitpid(p, &st, WNOHANG);
    if (r == p) break;
    if (now_s() - t0 > limit) { kill(p, SIGKILL); waitpid(p, &st, 0); took = now_s() - t0; return 999; }
    pause_ms(5);
  }
  took = now_s() - t0;
  return WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
}
static int run_child(const char *dir, const char *how, int w, char *log, char *err) {
  sprintf(log, "%s/%s_%s.log", dir, how, writers[w]); sprintf(err, "%s/%s_%s.err", dir, how, writers[w]);
  if (strcmp(how, "fifo")) unlink(log);
  fflush(stdout);
  pid_t p = fork();
  if (p == 0) {
    int e = open(err, O_WRONLY | O_CREAT | O_TRUNC, 0644); if (e >= 0) { dup2(e, 2); close(e); }
    signal(SIGABRT, aborted);   /* (the abort ends without a core: the system's handler of cores takes a second) */
    child(log, how, w); _exit(4);
  }
  return wait_child(p, 30);
}
static void judge(const char *log, const char *err, const char *how, int w, int status, int want) {
  static char text[16384], said[4096], tail[2000];
  size_t n = read_file(log, text, sizeof text); read_file(err, said, sizeof said);
  const char *why = !strcmp(how, "exit") ? "exit" : !strcmp(how, "lost") ? "lost" : "abort";
  snprintf(tail, sizeof tail, "%spa68 sched: log-end why=%s offers=0\n", held_line[w], why);
  size_t tn = strlen(tail);
  if (status != want) { printf("vec_log_test: FAIL %s, a line of the %s: status %d, %d wanted\n", how, writers[w], status, want); failures++; return; }
  if (n < tn || strcmp(text + n - tn, tail) || !lines_whole(text, text + n) || !strstr(text, "pa68 sched: first, whole\n")) {
    printf("vec_log_test: FAIL %s, a line of the %s (status %d): the log is %zu bytes and does not end with the held line whole and the end's line (why=%s); it ends %s: %.60s\n",
           how, writers[w], status, n, why, n && text[n - 1] == '\n' ? "in a newline" : "inside a line", n > 60 ? text + n - 60 : text);
    failures++; return;
  }
  const char *message = !strcmp(how, "lost") ? "the device that held these values was lost" : !strcmp(how, "abort") ? "called the collector (pa68_gc_want)"
                        : !strcmp(how, "sched") ? "while it held its own lock (the lock order)" : NULL;
  if (message && !strstr(said, message)) { printf("vec_log_test: FAIL %s, a line of the %s: the end's message is missing; the standard error has: %s\n", how, writers[w], said); failures++; return; }
  printf("vec_log_test: %s, a line of the %s (status %d): the line held half written when the run ended is whole in the log, the end's line behind it\n", how, writers[w], status);
}
static void judge_tail(const char *what, const char *log, int status, const char *last) {
  static char text[16384];
  size_t n = read_file(log, text, sizeof text), ln = strlen(last);
  if (status != 0 || n < ln || strcmp(text + n - ln, last) || !lines_whole(text, text + n)) {
    printf("vec_log_test: FAIL %s: status %d; the log (%zu bytes) does not end as wanted: %.80s\n", what, status, n, n > 80 ? text + n - 80 : text); failures++; return;
  }
  printf("vec_log_test: %s (status %d)\n", what, status);
}
int main(int argc, char **argv) {
  if (argc == 3 && !strcmp(argv[1], "--order")) {   /* (the case order, run again with PA68_VEC_VERBOSE=1: the layer's end works) */
    open_log(argv[2]); atomic_store(&note_at_flush, 1); pa68_sys_exit(0);
  }
  if (argc != 2) { fprintf(stderr, "usage: vec_log_test DIR\n"); return 2; }
  torn = mmap(NULL, sizeof *torn, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
  if (torn == MAP_FAILED) { perror("mmap"); return 2; }
  memset(body, 'x', 1500); body[1500] = 0;
  snprintf(held_line[0], sizeof held_line[0], "pa68 sched: held %s\n", body);
  snprintf(held_line[1], sizeof held_line[1], "pa68 sched: arena dev=0 base=%#lx bytes=%zu\n", (unsigned long)(uintptr_t)arena, sizeof arena);
  snprintf(held_line[2], sizeof held_line[2], "pa68 sim: held %s\n", body);
  char log[600], err[600];
  const char *hows[] = { "exit", "lost", "abort" }; int want[] = { 0, 71, 128 + SIGABRT };
  for (int r = 0; r < 9; r++) {
    int i = r % 3, w = r / 3, st = run_child(argv[1], hows[i], w, log, err);
    judge(log, err, hows[i], w, st, want[i]);
  }
  { int st = run_child(argv[1], "sched", 2, log, err); judge(log, err, "sched", 2, st, 128 + SIGABRT); }
  { int st = run_child(argv[1], "behind", 0, log, err);
    judge_tail("behind: no line is written behind the end's line", log, st, "pa68 sched: first, whole\npa68 sched: log-end why=exit offers=0\n"); }
  { sprintf(log, "%s/order.log", argv[1]); sprintf(err, "%s/order.err", argv[1]); unlink(log);
    fflush(stdout);
    pid_t p = fork();
    if (p == 0) {
      int e = open(err, O_WRONLY | O_CREAT | O_TRUNC, 0644); if (e >= 0) { dup2(e, 2); close(e); }
      setenv("PA68_VEC_VERBOSE", "1", 1); unsetenv("PA68_VEC");
      execl("/proc/self/exe", argv[0], "--order", log, (char *)NULL); _exit(4);
    }
    judge_tail("order: a line written while the layer's end works stands before the end's line", log, wait_child(p, 30),
               "pa68 sched: written while the layer's end works\npa68 sched: log-end why=exit offers=0\n"); }
  { int st = run_child(argv[1], "stuck", 0, log, err); static char text[16384]; read_file(log, text, sizeof text);
    if (st != 0 || took > 4.0 || strstr(text, "log-end")) { printf("vec_log_test: FAIL stuck: status %d after %.1f s; the end's line %s\n", st, took, strstr(text, "log-end") ? "is there" : "is not there"); failures++; }
    else printf("vec_log_test: stuck (status %d after %.1f s): the end went on without its line behind a line that did not end\n", st, took); }
  { sprintf(log, "%s/fifo_layer.log", argv[1]); unlink(log);
    int rd = -1;
    if (mkfifo(log, 0600) != 0 || (rd = open(log, O_RDONLY | O_NONBLOCK)) < 0 || fcntl(rd, F_SETPIPE_SZ, 4096) != 4096) { printf("vec_log_test: FAIL fifo: no pipe of one page\n"); failures++; }
    else {
      int st = run_child(argv[1], "fifo", 0, log, err);
      static char text[8192]; ssize_t n = read(rd, text, sizeof text - 1); text[n > 0 ? n : 0] = 0;
      if (st != 0 || took > 4.0 || n != 4096 - 10 || strstr(text, "log-end")) { printf("vec_log_test: FAIL fifo: status %d after %.1f s, %zd bytes in the pipe\n", st, took, n); failures++; }
      else printf("vec_log_test: fifo (status %d after %.1f s): the end's line, which the pipe could not take, was not written\n", st, took);
    }
    if (rd >= 0) close(rd);
    unlink(log); }   /* (no named pipe left behind: a copy of the directory would stop at it) */
  long t = atomic_load(torn);
  if (t) { printf("vec_log_test: FAIL %ld writes to the log were not one whole line each\n", t); failures++; }
  else printf("vec_log_test: every write to the log was one whole line\n");
  if (failures) { printf("vec_log_test: %d FAILURES\n", failures); return 1; }
  printf("vec_log_test ok\n");
  return 0;
}
