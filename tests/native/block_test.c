/* block_test.c - a call that may wait, and a collection beside it (rt/c/pa68par.c: pa_x_block_begin, pa_x_block_end; the
   hole mark BLOCKING, spec/foreign_interface.md 5.3).  A PA/68 program cannot show this: a task has no effect that a
   call of the user task could wait for.  Here the task is C.  The body of a future allocates, polling as compiled
   code does, until a collection has run since it began, and then writes the byte that the main thread's read () is
   waiting for; the read stands between the two calls, as the compiled code of a call through NEST BLOCKING C has it.
   A pool in which a collection waits for the main thread never writes the byte, and the caller's time limit is the
   failure: HARNESS_NO_PARK=1 leaves the two calls out and shows it.
   And behind such calls the main thread counts again: while it runs without a poll, a collection that a task wants
   waits for it (a pool that forgot to count it back in would collect under it).
   And inside a callback of such a call (X215) the main thread counts again, and behind it it is parked again.
   And a thread's work is timed without the collections it stood still for (V8b): the task that collects has waited for the main
   thread, and the main thread, arriving at a poll of its own, for the collection; each has counted that time.
   And a call that comes back while a collection runs waits for its end: the heap is made large (a list of blocks
   that are scanned word by word), a task starts a collection over it, a plain thread writes the byte a moment later,
   and the end of the call must not come before the collection's (a thread that went on at once would run compiled
   code under the collector's scan).
   Usage: block_test ROUNDS     environment: PA68_WORKERS (2 or more: one worker runs a future at its await), PA68_GC */
#define _GNU_SOURCE
#define PA_PROGRAM
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <time.h>
#include <stdatomic.h>
#include <pthread.h>
#include "pa68rt.h"
static const char *pa_pos(int64_t node) { static __thread char b[32]; snprintf(b, sizeof b, "b:%lld", (long long)node); return b; }
static const char *hook_pos(int64_t node) { return pa_pos(node); }
extern void pa_x_collect(void);
extern void pa_x_session_begin(void);
extern void pa68_gc_stats(int64_t *out);

static int fds[2];
extern int64_t pa_x_test_stood(void);
static int64_t collections(void) { int64_t s[4]; pa68_gc_stats(s); return s[0]; }
static void die(const char *what) { printf("BLOCK TEST FAIL: %s\n", what); fflush(stdout); _exit(1); }
static inline void poll(void) { if (pa_gc_pending) pa_x_collect(); }   /* what compiled code does at a poll */

/* the body of a future: blocks of 64 KiB until a collection has run, then the byte; its value is the number of blocks */
static void writer(pa_fut *t) {
  int64_t before = collections(), n = 0;
  while (collections() == before) {
    char *p = (char *)pa_heap_raw(1 << 16); p[0] = 1; n++;
    poll();
    if (n > 400000) die("no collection became due in 24 GiB of blocks");
  }
  char b = 'x';
  if (write(fds[1], &b, 1) != 1) die("the byte could not be written");
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = n; t->value = slot;
}

static int64_t now_ns(void);
/* the body of a future: blocks until a collection is wanted, then it says so and takes part at its poll */
static _Atomic int wanted;
static void wanter(pa_fut *t) {
  int64_t n = 0;
  while (!pa_gc_pending) { char *p = (char *)pa_heap_raw(1 << 16); p[0] = 1; if (++n > 400000) die("no collection became due in 24 GiB of blocks"); }
  wanted = 1;
  int64_t from = now_ns(), stood = pa_x_test_stood();
  poll();   /* stops the world: comes back when the main thread has polled too */
  from = now_ns() - from; stood = pa_x_test_stood() - stood;
  if (stood > from || stood < from - from / 10 - 2000000) die("the thread that collected has not counted how long it stood still");
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = n; t->value = slot;
}
static int64_t now_ns(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return (int64_t)ts.tv_sec * 1000000000 + ts.tv_nsec; }

/* the body of a future: waits until a collection is due, says so, and runs it (the heap is large: it takes a while) */
static _Atomic int64_t t_about, t_done;
static void slow_collector(pa_fut *t) {
  int64_t n = 0;
  while (!pa_gc_pending) { char *p = (char *)pa_heap_raw(1 << 16); p[0] = 1; if (++n > 400000) die("no collection became due in 24 GiB of blocks"); }
  atomic_store(&t_about, now_ns());
  poll();
  atomic_store(&t_done, now_ns());
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = n; t->value = slot;
}
/* a plain thread, no worker of the pool: the byte, a moment after the collection was announced */
static void *late_writer(void *arg) {
  struct timespec ms = { 0, 1000000 }, wait = { 0, 40000000 };
  while (!atomic_load(&t_about)) nanosleep(&ms, NULL);
  nanosleep(&wait, NULL);
  char b = 'x'; if (write(fds[1], &b, 1) != 1) die("the byte could not be written");
  return NULL;
}

/* (F6b-3) the body of a future: blocks until a collection has run, then blocks of the sizes a reader of the standard input could
   wrongly hold in the heap while it waits (the cell of its result, its line), every byte marked; then the line; then a
   look whether a mark went (a block freed under the reader and taken here would be written by it).  Its value: the
   bytes that changed */
enum { MARKED = 3000 };
static void line_writer(pa_fut *t) {
  int64_t before = collections(), n = 0;
  while (collections() == before) {
    char *p = (char *)pa_heap_raw(1 << 16); p[0] = 1; n++;
    poll();
    if (n > 400000) die("no collection became due in 24 GiB of blocks");
  }
  unsigned char **marked = (unsigned char **)pa_ds_alloc(2 * MARKED * sizeof *marked);
  for (int i = 0; i < MARKED; i++) {
    marked[i] = (unsigned char *)pa_heap_raw(40); memset(marked[i], 0x5a, 40);
    marked[MARKED + i] = (unsigned char *)pa_heap_raw(256); memset(marked[MARKED + i], 0x5a, 256);
  }
  if (write(fds[1], "ab\n", 3) != 3) die("the line could not be written");
  struct timespec nap = {0, 20000000}; nanosleep(&nap, NULL);   /* the reader stores what it read */
  int64_t wrong = 0;
  for (int i = 0; i < MARKED; i++) {
    for (int j = 0; j < 40; j++) if (marked[i][j] != 0x5a) wrong++;
    for (int j = 0; j < 256; j++) if (marked[MARKED + i][j] != 0x5a) wrong++;
  }
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = wrong; t->value = slot;
}

extern void *pa_x_stub_record(void *stub);
static void block_test_adapter(void) { }   /* (never called: the record's adapter) */
int main(int argc, char **argv) {
  long rounds = argc > 1 ? atol(argv[1]) : 20; int park = getenv("HARNESS_NO_PARK") == NULL;
  if (!getenv("PA68_WORKERS") || atoi(getenv("PA68_WORKERS")) < 2) { puts("block_test: PA68_WORKERS must be 2 or more"); return 2; }
  pa_init(); pa_pos_hook = hook_pos; pa_x_session_begin();
  int64_t beside = 0, blocks = 0;
  for (long r = 0; r < rounds; r++) {
    if (pipe(fds) != 0) die("no pipe");
    pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
    int64_t before = collections();
    *h = pa_x_async(writer, NULL, NULL, 0, 1);
    char b = 0;
    if (park) pa_x_block_begin();
    ssize_t got = read(fds[0], &b, 1);   /* comes back when a collection has run beside it */
    if (park) pa_x_block_end();
    if (got != 1 || b != 'x') die("the read came back without the byte");
    if (collections() == before) die("the byte came and no collection had run");
    beside += collections() - before;
    pa_x_await(*h, 2); blocks += *(int64_t *)(*h)->value;
    close(fds[0]); close(fds[1]); pa_ds_top = (char *)h;
  }
  /* the main thread is counted again: a collection that a task wants does not run while this thread runs without a poll */
  int64_t held = 0;
  for (long r = 0; r < 3; r++) {
    pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
    wanted = 0;
    *h = pa_x_async(wanter, NULL, NULL, 0, 3);
    int64_t t0 = now_ns();
    while (!wanted) { if (now_ns() - t0 > 60000000000LL) die("the task never wanted a collection"); }   /* (no poll here) */
    int64_t before = collections(), t1 = now_ns();
    while (now_ns() - t1 < 100000000LL) { }                    /* a tenth of a second without a poll */
    if (collections() != before) die("a collection ran while the main thread ran without a poll: it was not counted back in behind a call that waited");
    held++;
    poll();                                                     /* now it may run */
    pa_x_await(*h, 4); pa_ds_top = (char *)h;
  }
  /* (X215) a callback of a call that waits, made in place: for the callback the main thread is counted again (it runs PA/68
     code there), and a collection a task wants does not run while it runs without a poll; behind the callback it is parked
     again, and the collection runs without it */
  int64_t inside = 0;
  for (long r = 0; r < 3; r++) {
    pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
    pa_cb_bound bd; memset(&bd, 0, sizeof bd);
    pa_x_block_begin();
    /* (a record made as a call makes it: it names the task, fiber and worker of its call, which alone may call it) */
    pa_proc none; memset(&none, 0, sizeof none);
    void *stub = pa_x_cb_for_call(&none, (void *)block_test_adapter, 0, NULL, 0);
    if (pa_x_cb_enter((pa_cb_record *)pa_x_stub_record(stub), &bd) != 0) die("a callback was refused");
    wanted = 0;
    *h = pa_x_async(wanter, NULL, NULL, 0, 7);
    int64_t t0 = now_ns();
    while (!wanted) { if (now_ns() - t0 > 60000000000LL) die("the task never wanted a collection"); }
    int64_t before = collections(), t1 = now_ns();
    while (now_ns() - t1 < 100000000LL) { }
    if (collections() != before) die("a collection ran while a callback of a call that waits ran without a poll: the main thread was not counted in for it");
    inside++;
    pa_x_cb_leave(&bd);                                         /* parked again: the collection may run now */
    pa_x_cb_end(stub);
    t1 = now_ns();
    while (collections() == before) { if (now_ns() - t1 > 60000000000LL) die("no collection ran behind the callback: the main thread was not parked again"); }
    pa_x_block_end();
    pa_x_await(*h, 8); pa_ds_top = (char *)h;
  }
  /* a call that comes back while a collection runs: a list of blocks scanned as words makes a collection long */
  void ***head = (void ***)pa_ds_alloc(sizeof *head); *head = NULL;
  for (long k = 0; k < 150000; k++) { void **b = (void **)pa_heap(4096); b[0] = (void *)*head; *head = b; }   /* 600 MiB */
  /* (V8b) a poll at which another worker's collection is under way: the time until its end is counted by the thread that waits */
  atomic_store(&t_about, 0); atomic_store(&t_done, 0);
  { pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h); *h = pa_x_async(slow_collector, NULL, NULL, 0, 9);
    while (!atomic_load(&t_about)) { }
    int64_t t1 = now_ns(); while (now_ns() - t1 < 20000000LL) { }   /* (the task has the collection, and waits for this thread) */
    int64_t stood = pa_x_test_stood(); t1 = now_ns(); poll(); t1 = now_ns() - t1; stood = pa_x_test_stood() - stood;
    if (stood > t1 || stood < t1 - t1 / 10 - 2000000) die("the thread that waited for another worker's collection has not counted it");
    if (t1 < 10000000) die("no collection was waited for: the heap of the test is too small for this machine");
    pa_x_await(*h, 10); pa_ds_top = (char *)h; }
  int64_t met = 0;
  for (long r = 0; r < 6 && met < 2; r++) {
    if (pipe(fds) != 0) die("no pipe");
    atomic_store(&t_about, 0); atomic_store(&t_done, 0);
    pthread_t th; if (pthread_create(&th, NULL, late_writer, NULL) != 0) die("no thread");
    pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
    *h = pa_x_async(slow_collector, NULL, NULL, 0, 5);
    char b = 0;
    if (park) pa_x_block_begin();
    ssize_t got = read(fds[0], &b, 1);
    int64_t t_read = now_ns();
    if (park) pa_x_block_end();
    int64_t t_back = now_ns();
    if (got != 1 || b != 'x') die("the read came back without the byte");
    pa_x_await(*h, 6); pthread_join(th, NULL);
    int64_t about = atomic_load(&t_about), done = atomic_load(&t_done);
    if (t_read > about + 10000000 && done > t_read + 50000000) {   /* the read came back well inside the collection */
      met++;
      if (t_back < done - 20000000) die("a call came back while a collection ran and its end did not wait for the collection's");
    }
    close(fds[0]); close(fds[1]); pa_ds_top = (char *)h;
  }
  if (met == 0) die("no call came back inside a collection: the heap of the test is too small for this machine");
  pa_ds_top = (char *)head;
  /* (F6b-3) the runtime's own read of the standard input is such a wait.  The standard input is a pipe of the test's from
     here on, and a line comes only when a collection has run beside the read: without the parking it never comes */
  int64_t lines = 0;
  for (long r = 0; r < 3; r++) {
    if (pipe(fds) != 0 || dup2(fds[0], 0) < 0) die("no pipe for the standard input");
    pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
    int64_t before = collections();
    *h = pa_x_async(line_writer, NULL, NULL, 0, 1);
    pa_ref got = pa_h_fgets(0, 0, 0);
    pa_row1 *line = (pa_row1 *)got.p; pa_char *text = (pa_char *)line->data;
    if (pa_elems(line->lw[0], line->up[0]) != 3 || text[0] != 'a' || text[1] != 'b' || text[2] != 10) die("the line read is not the line written");
    if (collections() == before) die("the line came and no collection had run");
    pa_x_await(*h, 2);
    if (*(int64_t *)(*h)->value != 0) die("the reader wrote into a block of the writer's: it held something of the heap in C alone while it waited");
    lines++; close(fds[0]); close(fds[1]); pa_ds_top = (char *)h;
  }
  printf("block_test: %lld lines of the standard input read beside a collection\n", (long long)lines);
  printf("block_test ok: %ld rounds, %lld collections beside a call that waited, %lld blocks; %lld collections held while the main thread ran; %lld while it ran a callback; %lld calls came back inside a collection and waited for its end\n", rounds, (long long)beside, (long long)blocks, (long long)held, (long long)inside, (long long)met);
  return 0;
}
