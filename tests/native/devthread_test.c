/* devthread_test.c (V7b) - a body run as a device runs it (pa_x_device_run of rt/c/pa68par.c, the sim's host form) on a
   thread that is no worker, while collections run.  The body polls as compiled code polls (pa_gc_pending, pa_x_collect);
   a future allocates without end meanwhile, so that under PA68_GC=stress a collection is asked for at every allocation.
   The creator waits as the layer waits (pa_x_wait_begin: its roots published as worker 0's), holding a block of the heap
   that only its data stack reaches.  What must hold: the device's thread takes part in no collection (it is no worker:
   taking part would publish its roots as worker 0's, the creator's, and a collection would then pass over the creator's
   data stack); the block keeps its contents; the body ran every iteration once; a failure of an iteration comes back
   with its index.  And (the review of V7b, F1) the ends of the device thread's stacks are its runner's flag, never the
   program's end: a body that takes from its data stack without end (a data stack of 1 MiB) and one that recurses without
   end on a thread with a machine stack of 256 KiB and a guard of a MiB each come back with 1 and the iteration they were
   at; the second end on one thread is seen as the first was (the signal's mask given back by the jump).  (X203b) A body
   that polls as it recurses meets the room the runtime keeps at the end of a stack before the stack's guard: its flag too,
   at the poll.  And the failure of an iteration on the device's thread allocates nothing (a stack that ended inside the
   allocator would leave its lock held): this test's malloc counts the calls made there.
   Usage: devthread_test ROUNDS MILLISECONDS   environment: PA68_WORKERS (4 or more), PA68_GC=stress,poison
   Prints "devthread_test ok: ..." and ends with 0, or names what failed and ends with 99. */
#define _GNU_SOURCE
#define PA_PROGRAM
#include <stdio.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <string.h>
#include <pthread.h>
#include <time.h>
#include <unistd.h>
#include "pa68rt.h"
#include "pa68vec.h"
static const char *pa_pos(int64_t node) { static __thread char b[32]; snprintf(b, sizeof b, "d:%lld", (long long)node); return b; }
static const char *hook_pos(int64_t node) { return pa_pos(node); }
extern void pa_x_collect(void);
extern void pa_x_session_begin(void);
extern void pa_x_pool_collects(void);
extern void pa_x_raise_text(int status, const char *text);

static void die(const char *what) { printf("DEVTHREAD TEST FAIL: %s\n", what); fflush(stdout); _exit(99); }
/* (V7b on X203b) the allocator's calls made while counting is set on a thread: the C library's malloc behind it */
extern void *__libc_malloc(size_t);
static __thread int counting;
static _Atomic long counted;
void *malloc(size_t n) { if (counting) atomic_fetch_add(&counted, 1); return __libc_malloc(n); }
extern void pa_x_test_stack_facts(uintptr_t *end, uintptr_t *ended_at, uintptr_t *room);   /* (X203b: rt/c/pa68par.c) */
static int64_t now_ns(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return (int64_t)ts.tv_sec * 1000000000 + ts.tv_nsec; }
static inline void poll(void) { if (pa_gc_pending) pa_x_collect(); }

static _Atomic int stop_alloc;
static _Atomic long allocations, device_polls;
static void allocator(pa_fut *t) {   /* the future: allocates and polls until told to stop */
  void **keep = (void **)pa_ds_alloc(sizeof(void *));   /* (the newest block stays reachable: some work for the marker) */
  while (!atomic_load(&stop_alloc)) { *keep = pa_heap_raw(256); atomic_fetch_add(&allocations, 1); poll(); }
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = 1; t->value = slot;
}

/* the body: iterations t->index .. t->last, each polling for spin_ns; the value of an iteration is its index times 3;
   fail_at > 0 makes that iteration fail */
static int64_t spin_ns, fail_at;
static void body(void *task) {
  pa_task *t = (pa_task *)task;
  for (int64_t k = t->index; k <= t->last; k++) {
    pa_task_index = k;
    int64_t until = now_ns() + spin_ns;
    while (now_ns() < until) { poll(); atomic_fetch_add(&device_polls, 1); }
    if (k == fail_at) { counting = 1; pa_x_raise_text(1, "devthread_test: an iteration fails\n"); }
    ((int64_t *)t->results)[k - 1] = 3 * k;
  }
}
typedef struct { int64_t first, last, failed; int r; int64_t *results; } device_job;
static void *device_main(void *arg) {   /* the device's thread */
  device_job *j = (device_job *)arg;
  j->r = pa_x_device_run(body, NULL, NULL, j->first, j->last, j->first, 1, (char *)j->results, sizeof(int64_t), &j->failed, 0);
  counting = 0;
  return NULL;
}

/* (the review of V7b, F1) the ends of the stacks of the device's thread */
static void body_data(void *task) {   /* iteration 3 takes from the data stack without end */
  pa_task *t = (pa_task *)task;
  for (int64_t k = t->index; k <= t->last; k++) { pa_task_index = k; if (k == 3) for (;;) { char *p = (char *)pa_ds_alloc((size_t)1 << 16); p[0] = 1; } }
}
static int64_t deep(int64_t d) {   /* a frame of 16 KiB a level, touched at both ends, without end */
  volatile char pad[16384]; pad[0] = (char)d; pad[sizeof pad - 1] = (char)d;
  return d > ((int64_t)1 << 40) ? pad[0] : deep(d + 1) + pad[100];
}
static void body_stack(void *task) {   /* iteration 5 recurses without end */
  pa_task *t = (pa_task *)task;
  for (int64_t k = t->index; k <= t->last; k++) { pa_task_index = k; if (k == 5) ((int64_t *)t->results)[0] = deep(0); }
}
static int64_t deep_poll(int64_t d) {   /* (X203b) a frame of 1 KiB a level, a poll at every level as compiled code polls, without end */
  volatile char pad[1024]; pad[0] = (char)d; pad[sizeof pad - 1] = (char)d;
  pa_x_collect();
  return d > ((int64_t)1 << 40) ? pad[0] : deep_poll(d + 1) + pad[100];
}
static void body_room(void *task) {   /* (X203b) iteration 6 recurses without end and polls */
  pa_task *t = (pa_task *)task;
  for (int64_t k = t->index; k <= t->last; k++) { pa_task_index = k; if (k == 6) ((int64_t *)t->results)[0] = deep_poll(0); }
}
typedef struct { void (*run)(void *task); int64_t failed; int r; int64_t results[8]; int twice; uintptr_t end, ended_at, room; int64_t failed2; int r2; } ends_job;
static void *ends_main(void *arg) {
  ends_job *j = (ends_job *)arg;
  j->r = pa_x_device_run(j->run, NULL, NULL, 1, 8, 1, 1, (char *)j->results, sizeof(int64_t), &j->failed, (int64_t)1 << 20);
  pa_x_test_stack_facts(&j->end, &j->ended_at, &j->room);   /* (this thread's: where its stack ended last, 0 never by the room) */
  if (j->twice) j->r2 = pa_x_device_run(j->run, NULL, NULL, 1, 8, 1, 1, (char *)j->results, sizeof(int64_t), &j->failed2, (int64_t)1 << 20);
  return NULL;
}
static void ends(void) {
  ends_job jd = { body_data, -1, 0, { 0 } }, js = { body_stack, -1, 0, { 0 }, 1 }, jr = { body_room, -1, 0, { 0 } };
  pthread_t th; pthread_attr_t at;
  if (pthread_create(&th, NULL, ends_main, &jd) != 0) die("no thread");
  pthread_join(th, NULL);
  if (jd.r != 1 || jd.failed != 3) die("the end of the device's data stack was not its runner's flag at the iteration it was at");
  pthread_attr_init(&at); pthread_attr_setstacksize(&at, (size_t)256 << 10); pthread_attr_setguardsize(&at, (size_t)1 << 20);
  if (pthread_create(&th, &at, ends_main, &js) != 0) die("no thread");
  pthread_join(th, NULL); pthread_attr_destroy(&at);
  if (js.r != 1 || js.failed != 5) die("the end of the device thread's machine stack was not its runner's flag at the iteration it was at");
  if (js.ended_at != 0) die("the device thread's machine stack ended by the room where no poll was made");
  if (js.r2 != 1 || js.failed2 != 5) die("a second end of the device thread's machine stack was not its runner's flag (the signal held?)");
  pthread_attr_init(&at); pthread_attr_setstacksize(&at, (size_t)256 << 10); pthread_attr_setguardsize(&at, (size_t)1 << 20);
  if (pthread_create(&th, &at, ends_main, &jr) != 0) die("no thread");
  pthread_join(th, NULL); pthread_attr_destroy(&at);
  if (jr.r != 1 || jr.failed != 6) die("a body that polls as it recurses was not its runner's flag at the iteration it was at");
  if (jr.ended_at < jr.end || jr.ended_at >= jr.end + jr.room) die("a body that polls as it recurses did not meet the room the runtime keeps at the end of the device thread's stack");
}

int main(int argc, char **argv) {
  int rounds = argc > 1 ? atoi(argv[1]) : 20; int ms = argc > 2 ? atoi(argv[2]) : 50;
  pa_init(); pa_pos_hook = hook_pos; pa_x_session_begin(); pa_x_pool_collects();
  ends();
  long checked = 0;
  for (int round = 0; round < rounds; round++) {
    char *ds0 = pa_ds_top;
    uint64_t **held = (uint64_t **)pa_ds_alloc(sizeof(uint64_t *));   /* reached by the creator's data stack alone */
    *held = (uint64_t *)pa_heap_raw(4096);
    for (int i = 0; i < 512; i++) (*held)[i] = 0x5eed0000u + (uint64_t)(round * 1000 + i);
    atomic_store(&stop_alloc, 0);
    pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof(pa_fut *)); *f = pa_x_async(allocator, NULL, NULL, 0, 1);
    int64_t n = 8; int64_t results[8]; memset(results, 0, sizeof results);
    device_job j = { 1, n, -1, 0, results };
    spin_ns = (int64_t)ms * 1000000 / n; fail_at = round % 5 == 4 ? 1 + round % (int)n : 0;
    pthread_t th;
    pa_x_wait_begin();   /* the creator waits as the layer waits for a device */
    if (pthread_create(&th, NULL, device_main, &j) != 0) die("no thread");
    pthread_join(th, NULL);
    pa_x_wait_end();
    atomic_store(&stop_alloc, 1);
    pa_x_await(*f, 2);
    for (int i = 0; i < 512; i++) if ((*held)[i] != 0x5eed0000u + (uint64_t)(round * 1000 + i)) die("the creator's block lost its contents: a collection passed over its data stack");
    if (fail_at) {
      if (j.r != 1 || j.failed != fail_at) die("a failed iteration did not come back with its index");
      if (atomic_load(&counted) != 0) die("the failure of an iteration on the device's thread allocated");
      for (int64_t k = 1; k < fail_at; k++) if (results[k - 1] != 3 * k) die("an iteration before the failed one has no value");
    } else {
      if (j.r != 0) die("a body that fails nowhere failed");
      for (int64_t k = 1; k <= n; k++) if (results[k - 1] != 3 * k) die("an iteration has no value");
    }
    checked++;
    pa_ds_top = ds0;
    poll();
  }
  printf("devthread_test ok: %ld rounds, %ld allocations beside, %ld polls of the device's thread; the ends of both its stacks were flags, twice, and the room's;"
         " no failure on it allocated\n", checked, atomic_load(&allocations), atomic_load(&device_polls));
  return 0;
}
