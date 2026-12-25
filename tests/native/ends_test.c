/* ends_test.c - the end of a program while another thread holds its lines (rt/sys/src/lib.rs, `lines_at_end`).

   The finished lines of a program are held under one lock, and any thread writes them out before it calls a C function.
   So a program may end while another thread is inside that write.  Every case runs in a process of its own; its standard
   output is a pipe of one page that this process reads, so a thread that writes more is inside the write for as long as
   nobody reads, and no case depends on who is faster.  What is asked is what a program with one thread does: the lines
   are out, once, in their order, however long the write takes; a refusal is told; and an end never waits for itself.
   No case is judged by a clock: where an end must not wait, the layer's sleeps of a millisecond are counted (`naps`).
     ends_test [NAME...]      all cases, or those named; status 1 and a line for each that fails */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern int64_t pa68_sys_write(int32_t fd, const uint8_t *p, size_t n);
extern void pa68_sys_flush(int32_t fd);
extern void pa68_sys_flush_done(void);
extern int32_t pa68_sys_flush_end(int32_t *code);
extern void pa68_sys_exit(int32_t code);
extern void pa68_sys_exit_now(int32_t code, const uint8_t *p, size_t n);
extern uint8_t *pa68_sys_alloc_zeroed(size_t size), *pa68_gc_alloc(size_t size, size_t layout, size_t count);
extern int64_t pa68_sys_get(int32_t fd, int64_t n, uint8_t *buf, size_t cap, int32_t may_wait);

#define LINES_HELD 1000                         /* of six characters: more than the pipe takes, less than a block */
#define TEXT (LINES_HELD * 6)
#define PAGE 4096

/* the C library's allocator, refused or stopped where a case asks for it, in the thread that asks */
extern void *__libc_calloc(size_t, size_t); extern void *__libc_malloc(size_t); extern void *__libc_realloc(void *, size_t);
static __thread int storage;                    /* 0 as ever, 1 refused, 2 never answers, 3 answers after two seconds, 4 when the end has given up, 5 refused when an end sleeps */
static volatile int first_sleeps;
static volatile int stopped, given_up, written, held_up, let_go;
static void ms(int n);
static int ask(void) { if (storage == 2) { stopped = 1; for (;;) pause(); } if (storage == 3) { storage = 0; stopped = 1; ms(2000); } if (storage == 4) { storage = 0; stopped = 1; while (!given_up) ms(1); } if (storage == 5) { stopped = 1; while (!first_sleeps) ms(1); storage = 1; } return storage == 1; }
void *malloc(size_t n) { return ask() ? NULL : __libc_malloc(n); }
void *calloc(size_t n, size_t m) { return ask() ? NULL : __libc_calloc(n, m); }
void *mmap(void *at, size_t n, int prot, int how, int fd, off_t from) {
  if (ask()) { errno = ENOMEM; return MAP_FAILED; }
  return (void *)syscall(SYS_mmap, at, n, prot, how, fd, from);
}
void *realloc(void *p, size_t n) { return ask() ? NULL : __libc_realloc(p, n); }

/* the layer's sleeps while a case watches (its own are nanosleep's), shared by the processes of a case */
static int *naps; static volatile int watching;
/* two ends: in the first sleep of the one that comes first the other one comes (`later`), and the first one's sleeps are long:
   whoever may take the lines is the later one.  Nobody reads until that has slept, too (naps[1]) */
static __thread int comes_first; static void *(*later)(void *);
static void start(void *(*f)(void *)); static void ms(int n);
int clock_nanosleep(clockid_t c, int how, const struct timespec *t, struct timespec *left) {
  if (watching) __atomic_fetch_add(naps, 1, __ATOMIC_RELAXED);
  if (comes_first) { if (comes_first++ == 1) { int s = storage; storage = 0; start(later); storage = s; } do ms(50); while (held_up && !let_go); return 0; }
  if (later) __atomic_store_n(&naps[1], 1, __ATOMIC_RELAXED);
  return syscall(SYS_clock_nanosleep, c, how, t, left) == 0 ? 0 : errno;
}

static int beside;                              /* a file, for a second descriptor */
static void ms(int n) { struct timespec t = { n / 1000, (n % 1000) * 1000000L }; while (nanosleep(&t, &t) != 0 && errno == EINTR) { } }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec / 1e9; }
static void put(int fd, const char *s) { pa68_sys_write(fd, (const uint8_t *)s, strlen(s)); }
static void print_lines(int fd) { char line[16]; for (int i = 1; i <= LINES_HELD; i++) { snprintf(line, sizeof line, "%05d\n", i); put(fd, line); } }
static int unread(int fd) { int n = 0; ioctl(fd, FIONREAD, &n); return n; }
static void until_full(int fd) { while (unread(fd) < PAGE - 5) ms(1); }   /* (a line that has no room waits whole) */

static void *writes_out(void *a) { (void)a; pa68_sys_flush_done(); written = 1; return NULL; }
static void *second_end(void *a) { (void)a; until_full(1); pa68_sys_exit_now(71, (const uint8_t *)"ended\n", 6); return NULL; }
static void *second_writer(void *a) { (void)a; until_full(1); pa68_sys_flush_done(); return NULL; }
static void grows(int fd, int n, int s) { char *b = malloc((size_t)n); memset(b, 'x', (size_t)n); storage = s; pa68_sys_write(fd, (const uint8_t *)b, (size_t)n); }   /* (the line's buffer asks for more) */
static void *stops(void *a) { (void)a; grows(1, 9000, 2); return NULL; }
static void *halts(void *a) { grows(beside, (int)(intptr_t)a, 3); return NULL; }
static void start_with(void *(*f)(void *), int n) { pthread_t t; if (pthread_create(&t, NULL, f, (void *)(intptr_t)n) != 0) _exit(99); }
static void start(void *(*f)(void *)) { start_with(f, 0); }
/* the lines printed, and another thread inside the write of them */
static void one_writes(void) { print_lines(1); start(writes_out); until_full(1); }
static int told(void) {                         /* the end of a run as rt/c/pa68par.c makes it (pa_x_end_output) */
  int32_t code = 0, fd = pa68_sys_flush_end(&code);
  if (fd < 0) return 0;
  char line[64]; snprintf(line, sizeof line, "descriptor %d: error %d\n", (int)fd, (int)code); put(2, line);
  return 1;
}
static void ignored(int s) { (void)s; }
static void c_return(void) { put(beside, "unfinished"); one_writes(); exit(told()); }
static volatile int asked;
static void *prints_on(void *a) {               /* a block, and at once the next one: the lock is free for an instant between them */
  char *b = malloc(TEXT + 1); for (int k = 0; k < LINES_HELD; k++) snprintf(b + 6 * k, 7, "%05d\n", k + 1);
  for (;;) { if (asked && ++*naps > 500) _exit(97); pa68_sys_write(1, (const uint8_t *)b, TEXT); }   /* (the blocks behind the call of the end; five hundred fit into `out`) */
  return a;
}
static void c_prints_on(void) { setenv("PA68_OUT_LINES", "1", 1); start(prints_on); until_full(1); asked = 1; exit(told()); }
/* what another thread prints behind an end that has waited, or has given up, does not sleep for it any more */
static void *prints(void *a) { watching = 1; print_lines(beside); watching = 0; return a; }
static void prints_behind(void) { pthread_t t; pthread_create(&t, NULL, prints, NULL); pthread_join(t, NULL); }
static void c_goes_on(void) { one_writes(); int s = told(); prints_behind(); exit(s); }
static void *halts_longer(void *a) { grows(beside, (int)(intptr_t)a, 4); return NULL; }
static void c_gave_up(void) { put(1, "a line\n"); start_with(halts_longer, 9000); while (!stopped) ms(1); int s = told(); given_up = 1; prints_behind(); exit(s); }
static void c_slow(void) { one_writes(); put(2, "said\n"); exit(told()); }   /* (what goes to the standard error is not under the lock) */
static void c_exit(void) { put(beside, "unfinished"); one_writes(); pa68_sys_exit(5); }
static void c_now(void) { put(beside, "unfinished"); one_writes(); pa68_sys_exit_now(71, (const uint8_t *)"ended\n", 6); }
static void c_foreign(void) { put(beside, "unfinished"); one_writes(); exit(3); }
static void c_refused(void) { signal(SIGPIPE, SIG_IGN); one_writes(); exit(told()); }
static void c_two_ends(void) { print_lines(1); start(second_end); exit(told()); }   /* (the first end is itself in the write) */
/* every kind of end: a handler's, a failure's on a worker, the run's, the C library's */
static void *by_handler(void *a) { (void)a; pa68_sys_exit_now(71, (const uint8_t *)"ended\n", 6); return NULL; }
static void *by_worker(void *a) { (void)a; pa68_sys_exit(5); return NULL; }
static void *by_run(void *a) { (void)a; exit(told()); return NULL; }
static void *by_exit(void *a) { (void)a; exit(3); return NULL; }
static void two(void *(*first)(void *), void *(*second)(void *)) { one_writes(); later = second; comes_first = 1; first(NULL); }
static void c_now_run(void) { two(by_handler, by_run); }
static void c_now_worker(void) { two(by_handler, by_worker); }
static void c_now_exit(void) { two(by_handler, by_exit); }
static void c_worker_run(void) { two(by_worker, by_run); }
static void c_worker_now(void) { two(by_worker, by_handler); }
static void c_run_now(void) { two(by_run, by_handler); }
static void c_run_worker(void) { two(by_run, by_worker); }
static void c_exit_now(void) { two(by_exit, by_handler); }
static void c_exit_run(void) { two(by_exit, by_run); }
/* a failure of the run while a handler's end waits: its message does not come in between */
static void *by_failure(void *a) { (void)a; pa68_sys_flush(1); put(2, "a failure\n"); pa68_sys_exit(1); return NULL; }
static void c_now_failure(void) { two(by_handler, by_failure); }
/* a child forked while an end waits, its lines written meanwhile: what it prints does not give way to its parent's end */
static void *forks_later(void *a) {
  naps[1] = 1; while (!written) ms(1);
  pid_t child = fork(); if (child == 0) { prints(a); _exit(7); }
  int st; waitpid(child, &st, 0); put(2, WIFEXITED(st) && WEXITSTATUS(st) == 7 ? "the child has ended\n" : "the child: no\n"); let_go = 1; return NULL;
}
static void c_flag_fork(void) { held_up = 1; two(by_run, forks_later); }
/* the later one holds what the first one needs behind its lines */
static pthread_mutex_t needed = PTHREAD_MUTEX_INITIALIZER;
static void needs(void) { pthread_mutex_lock(&needed); }
static void *by_holder(void *a) { pthread_mutex_lock(&needed); return by_handler(a); }
static void c_run_holder(void) { atexit(needs); two(by_run, by_holder); }
/* the later one is the thread that the first one waits for: with the lines in its hand, and in the write */
static pthread_t writer;
static void *nothing(void *a) { first_sleeps = 1; naps[1] = 1; return a; }
static void *refuses(void *a) { grows(beside, (int)(intptr_t)a, 5); return NULL; }
static void c_run_lines(void) { put(1, "a line\n"); start_with(refuses, 9000); while (!stopped) ms(1); watching = 1; later = nothing; comes_first = 1; exit(told()); }
static void caught(int s) { (void)s; by_handler(NULL); }
static void *writes(void *a) { writer = pthread_self(); return writes_out(a); }
static void *kills(void *a) { signal(SIGUSR1, caught); pthread_kill(writer, SIGUSR1); return a; }
static void c_run_write(void) { print_lines(1); start(writes); until_full(1); later = kills; comes_first = 1; exit(told()); }
static void c_twice(void) { put(1, "a line\n"); watching = 1; (void)told(); pa68_sys_exit(5); }   /* (the POSIX layer's exit, a stop with functions out) */
static void c_run_exit(void) { watching = 1; two(by_run, by_exit); }
/* a child that a third thread forks while an end waits is not that end's process */
static void *forks(void *a) {
  (void)a; pid_t child = fork(); if (child == 0) { watching = 1; pa68_sys_exit(7); }
  int st; waitpid(child, &st, 0); put(2, WIFEXITED(st) && WEXITSTATUS(st) == 7 ? "the child has ended\n" : "the child: no\n"); naps[1] = 1; return NULL;
}
static void c_run_fork(void) { two(by_run, forks); }
static void full_error(void) { int size = fcntl(2, F_GETPIPE_SZ); char *full = calloc(1, (size_t)size); if (write(2, full, (size_t)size) != size) _exit(98); }
static void *message(void *a) { (void)a; stopped = 1; pa68_sys_exit_now(71, (const uint8_t *)"ended\n", 6); return NULL; }
static void c_two_message(void) {               /* the other end's message waits for its reader, with nothing left to print */
  full_error(); start(message); while (!stopped) ms(1); ms(100); exit(told());
}
static void c_two_now(void) { print_lines(1); start(second_end); pa68_sys_exit_now(72, (const uint8_t *)"first\n", 6); }
static void c_once(void) {                      /* the message waits for its reader, and a thread for the lock */
  full_error(); print_lines(1); start(second_writer); pa68_sys_exit_now(71, (const uint8_t *)"ended\n", 6);
}
static void c_signals(void) {                   /* a signal every ten milliseconds, whose handler lets no call go on */
  struct sigaction a; memset(&a, 0, sizeof a); a.sa_handler = ignored; sigaction(SIGALRM, &a, NULL);
  struct itimerval t = { { 0, 10000 }, { 0, 10000 } }; setitimer(ITIMER_REAL, &t, NULL);
  print_lines(1); pa68_sys_exit_now(71, (const uint8_t *)"ended\n", 6);
}
static int own[2];                              /* a pipe that a thread of the program reads, 4.5 seconds later, and passes on */
static void *passes_on(void *a) { char b[512]; ssize_t n; ms(4500); while ((n = read(own[0], b, sizeof b)) > 0) if (write(own[1], b, (size_t)n) != n) _exit(94); return a; }
static void c_own_reader(void) {
  int p[2]; if (pipe(p) != 0) _exit(97);
  own[0] = p[0]; own[1] = dup(1); fcntl(p[1], F_SETPIPE_SZ, PAGE); dup2(p[1], 1); close(p[1]);
  pthread_t t; print_lines(1); start(writes_out); until_full(1); pthread_create(&t, NULL, passes_on, NULL);
  int s = told(); close(1); pthread_join(t, NULL); exit(s);
}
static void c_halted(void) { put(1, "a line\n"); start_with(halts, 9000); while (!stopped) ms(1); exit(told()); }
static void c_stopped(void) { put(1, "a line\n"); pa68_sys_flush(1); start(stops); while (!stopped) ms(1); exit(told()); }
static void c_fork(void) {
  one_writes();
  pid_t child = fork();
  if (child == 0) { watching = 1; exit(7); }    /* the handlers of the C library's exit, in a process without the writer */
  int st; waitpid(child, &st, 0);
  put(2, WIFEXITED(st) && WEXITSTATUS(st) == 7 ? "the child has ended\n" : "the child: no\n");
  exit(told());
}
static void c_no_storage(void) { put(1, "a line\n"); watching = 1; storage = 1; char big[9000]; memset(big, 'x', sizeof big); pa68_sys_write(1, (const uint8_t *)big, sizeof big); _exit(96); }
/* refused as the later of two ends, and as the first */
static void *by_refusal(void *a) { (void)a; storage = 1; pa68_sys_alloc_zeroed(64); return NULL; }
static void c_run_refused(void) { two(by_run, by_refusal); }
static void c_refused_run(void) { two(by_refusal, by_run); }
/* refused to the collector, and from then on to everybody: before std has ever written, and behind a write */
static void heap_ends(void) { (void)pa68_gc_alloc(64, 1, 0); watching = 1; storage = 1; (void)pa68_gc_alloc((size_t)1 << 36, 1, 0); _exit(96); }
static void c_no_heap(void) { put(1, "a line\n"); put(beside, "unfinished"); heap_ends(); }
static void c_no_heap_later(void) { put(1, "a line\n"); pa68_sys_flush(1); put(beside, "unfinished"); heap_ends(); }
static void c_no_reader(void) {                 /* storage refused while the thread holds the readers' lock, with a line held */
  uint8_t b[64]; int z = open("/dev/zero", O_RDONLY), n = open("/dev/null", O_RDONLY); pa68_sys_get(z, 1, b, sizeof b, 1);
  put(1, "a line\n"); put(beside, "unfinished"); watching = 1; storage = 1; pa68_sys_get(n, 1, b, sizeof b, 1); _exit(96);
}

/* delay: how long nobody reads the standard output, in milliseconds (-1: until the later of two ends sleeps); file: what the file beside holds; most: naps
   while the case watches (an end that is patient takes three thousand); text:
   what comes on the standard output (FULL: the whole text, with a standard error that nobody reads until then; LATE: such an error alone; AGAIN: the text
   again and again, cut where the program ended, taken a page at a time) */
struct ending { const char *name; void (*run)(void); int delay, status; const char *err, *file; int most, text; };
enum { WHOLE, ANY, SHORT, REFUSED, FULL, LATE, AGAIN };
static const struct ending ends[] = {
  { "return", c_return, 300, 0, "", "unfinished", 0, WHOLE },
  { "exit", c_exit, 300, 5, "", "unfinished", 0, WHOLE },
  { "exit_now", c_now, 300, 71, "ended\n", "unfinished", 0, WHOLE },
  { "foreign_exit", c_foreign, 300, 3, "", "unfinished", 0, WHOLE },
  { "slow_reader", c_slow, 4500, 0, "said\n", "", 0, WHOLE },            /* longer than an end waits for a thread in no write */
  { "own_reader", c_own_reader, 0, 0, "", "", 0, WHOLE },
  { "prints_on", c_prints_on, 100, 0, "", "", 100, AGAIN },               /* (its blocks behind the call of the end) */
  { "goes_on", c_goes_on, 300, 0, "", NULL, 100, WHOLE },                 /* (a thousand lines) */
  { "gave_up", c_gave_up, 0, 0, "", NULL, 100, SHORT },
  { "now_failure", c_now_failure, 500, 71, "ended\n", "", 0, WHOLE },
  { "flag_fork", c_flag_fork, -1, 0, "the child has ended\n", NULL, 100, WHOLE },
  { "refused", c_refused, 300, 1, "descriptor 1: error 32\n", "", 0, REFUSED },
  { "two_ends", c_two_ends, 300, 0, "", "", 0, WHOLE },
  { "now_run", c_now_run, -1, 71, "ended\n", "", 0, WHOLE },
  { "now_worker", c_now_worker, -1, 71, "ended\n", "", 0, WHOLE },
  { "now_exit", c_now_exit, -1, 71, "ended\n", "", 0, WHOLE },
  { "worker_run", c_worker_run, -1, 5, "", "", 0, WHOLE },
  { "worker_now", c_worker_now, -1, 5, "", "", 0, WHOLE },
  { "run_now", c_run_now, -1, 0, "", "", 0, WHOLE },
  { "run_worker", c_run_worker, -1, 0, "", "", 0, WHOLE },
  { "exit_first_now", c_exit_now, -1, 3, "", "", 0, WHOLE },
  { "exit_first_run", c_exit_run, -1, 3, "", "", 0, WHOLE },
  { "run_holder", c_run_holder, -1, 71, "ended\n", "", 0, WHOLE },       /* (nothing hangs: the later one ends the program) */
  { "run_now_slowly", c_run_now, 5000, 0, "", "", 0, WHOLE },             /* (longer than a later end sleeps where nobody writes) */
  { "run_lines", c_run_lines, 0, 71, "pa68: error F-resource-exhaustion: out of memory\n", "", 100, ANY },
  { "run_write", c_run_write, 300, 71, "ended\n", "", 0, ANY },
  { "twice", c_twice, 0, 5, "", "", 100, SHORT },
  { "run_exit", c_run_exit, -1, 3, "", "", 1000, WHOLE },                 /* (the C library's exit decides: one thread gets through it) */
  { "run_fork", c_run_fork, -1, 0, "the child has ended\n", "", 100, WHOLE },
  { "two_message", c_two_message, 7500, 71, "ended\n", "", 0, LATE },     /* (longer than a later end sleeps, and then waits for the lock) */
  { "two_now", c_two_now, 4500, 72, "first\n", "", 0, WHOLE },
  { "once", c_once, 300, 71, "ended\n", "", 0, FULL },
  { "signals", c_signals, 300, 71, "ended\n", "", 0, WHOLE },
  { "halted", c_halted, 0, 0, "", NULL, 0, SHORT },                       /* the holder is in no write for two seconds */
  { "stopped", c_stopped, 0, 0, "", "", 0, ANY },                         /* and for ever: the lines are not to be had */
  { "fork", c_fork, 300, 0, "the child has ended\n", "", 100, WHOLE },    /* the child has not waited for its parent's thread */
  { "refused_run", c_refused_run, -1, 71, "pa68: error F-resource-exhaustion: out of memory\n", "", 0, WHOLE },
  { "run_refused", c_run_refused, -1, 0, "", "", 0, WHOLE },
  { "no_storage", c_no_storage, 0, 71, "pa68: error F-resource-exhaustion: out of memory\n", "", 100, ANY },
  { "no_heap", c_no_heap, 0, 71, "pa68: error F-resource-exhaustion: out of memory\n", "unfinished", 100, SHORT },
  { "no_heap_later", c_no_heap_later, 0, 71, "pa68: error F-resource-exhaustion: out of memory\n", "unfinished", 100, SHORT },
  { "no_storage_reader", c_no_reader, 0, 71, "pa68: error F-resource-exhaustion: out of memory\n", "unfinished", 100, SHORT },
};

static char out[1 << 22], err[1 << 18], file[4096];
static size_t take(int fd, char *b, size_t n, size_t cap) { ssize_t r = read(fd, b + n, cap - n); return r > 0 ? n + (size_t)r : n; }
static int in_order(const char *b, size_t n) {
  for (size_t k = 0; k < n; k++) { char line[16]; snprintf(line, sizeof line, "%05d\n", (int)(k / 6 % LINES_HELD) + 1); if (b[k] != line[k % 6]) return 0; }
  return 1;
}
static int run(const struct ending *e, char *why, size_t room) {
  int o[2], r[2]; char name[] = "ends_test.XXXXXX", path[512]; const char *tmp = getenv("TMPDIR");
  snprintf(path, sizeof path, "%s/%s", tmp && *tmp ? tmp : "/tmp", name); int f = mkstemp(path);
  if (f < 0 || pipe(o) != 0 || pipe(r) != 0) { snprintf(why, room, "no pipe or file"); return 0; }
  fcntl(o[1], F_SETPIPE_SZ, PAGE); naps = mmap(NULL, PAGE, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
  double began = now(); fflush(stdout);
  pid_t child = fork();
  if (child == 0) {
    setpgid(0, 0);                               /* what a case forks goes with it */
    dup2(o[1], 1); dup2(r[1], 2); dup2(f, 3); for (int k = 4; k < 64; k++) close(k);
    beside = 3; open("/dev/null", O_RDONLY);     /* (4: so that a pipe made by a case is 5 and 6) */
    e->run(); _exit(95);
  }
  close(o[1]); close(r[1]);
  size_t no = 0, ne = 0; int closed = 0, st = 0, over = 0; double end = -1;
  if (e->delay >= 0) ms(e->delay); else while (__atomic_load_n(&naps[1], __ATOMIC_RELAXED) == 0 && now() - began < 50) ms(1);
  if (e->text == REFUSED) { close(o[0]); closed = 1; }
  if (e->text == FULL) { while (no < TEXT && now() - began < 50) no = take(o[0], out, no, sizeof out); ms(500); }
  fcntl(o[0], F_SETFL, O_NONBLOCK); fcntl(r[0], F_SETFL, O_NONBLOCK);
  while (!over) {
    if (end < 0 && waitpid(child, &st, WNOHANG) == child) end = now() - began;
    int last = end >= 0;
    if (!closed) { size_t before; do { before = no; no = take(o[0], out, no, e->text == AGAIN ? (no + PAGE < sizeof out ? no + PAGE : sizeof out) : sizeof out); } while (no > before && e->text != AGAIN); }
    ne = take(r[0], err, ne, sizeof err);
    if (last) { size_t b; do { b = no + ne; if (!closed) no = take(o[0], out, no, sizeof out); ne = take(r[0], err, ne, sizeof err); } while (no + ne > b); over = 1; }
    else if (now() - began > 60) { kill(-child, SIGKILL); waitpid(child, &st, 0); snprintf(why, room, "it did not end in 60 s"); over = 2; }
    else ms(1);
  }
  if (!closed) close(o[0]);
  close(r[0]);
  lseek(f, 0, SEEK_SET); ssize_t nf = read(f, file, sizeof file - 1); file[nf < 0 ? 0 : nf] = 0; close(f); unlink(path);
  if (over == 2) return 0;
  const char *said = err; if (e->text == FULL || e->text == LATE) { while (ne > 0 && *said == 0) { said++; ne--; } }
  int status = WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
  if (status != e->status) { snprintf(why, room, "status %d for %d, the standard error \"%.*s\"", status, e->status, (int)(ne < 80 ? ne : 80), said); return 0; }
  if (ne != strlen(e->err) || memcmp(said, e->err, ne) != 0) { snprintf(why, room, "the standard error is \"%.*s\"", (int)(ne < 80 ? ne : 80), said); return 0; }
  int right = e->text == ANY || e->text == REFUSED ? 1 : e->text == LATE ? no == 0 : e->text == AGAIN ? no >= PAGE && in_order(out, no) : e->text == SHORT ? no == 7 && memcmp(out, "a line\n", 7) == 0 : no == TEXT && in_order(out, no);
  if (!right) { snprintf(why, room, "%zu bytes of the lines came for %d", no, TEXT); return 0; }
  if (e->file && strcmp(file, e->file) != 0) { snprintf(why, room, "the file beside holds \"%.80s\" for \"%s\"", file, e->file); return 0; }
  if (*naps > e->most) { snprintf(why, room, "%d naps for %d at the most", *naps, e->most); return 0; }
  return 1;
}
int main(int argc, char **argv) {               /* every case in a process of its own, side by side: most of them wait */
  int bad = 0, n = 0;
  signal(SIGPIPE, SIG_IGN);
  for (size_t k = 0; k < sizeof ends / sizeof *ends; k++) {
    int asked = argc < 2; for (int i = 1; i < argc; i++) if (strcmp(argv[i], ends[k].name) == 0) asked = 1;
    if (!asked) continue;
    n++; fflush(stdout);
    pid_t judge = fork();
    if (judge < 0) { printf("ENDS FAIL %s: no process\n", ends[k].name); bad++; }
    if (judge == 0) { char why[512]; int right = run(&ends[k], why, sizeof why); if (!right) printf("ENDS FAIL %s: %s\n", ends[k].name, why); fflush(stdout); _exit(!right); }
  }
  for (int st; wait(&st) > 0; ) if (st != 0) bad++;
  printf("ends_test: %d ends of a program beside a thread that holds its lines, %d failed\n", n, bad);
  return bad != 0;
}
