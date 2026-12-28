/* offer_test.c - (X273) the rest behind an iteration that goes on is begun by others (rt/c/pa68par.c, at offer_rest and
   loops_main): every order of the race between a chunk's worker and the taker, built and held.  The pool's source is
   compiled for this test with points (PA_OFFER_AT) at which the hook here stops a thread until another one has come to
   where the case wants it; the runtime's own object has none.  So no case hangs on how the machine schedules: what is
   waited for comes, or the case says after ten seconds which sign was missing.

   The points: 1 a chunk's first offer stands, its worker has not looked yet whether the taker sleeps; 2 the worker is
   behind a part, the rest still offered; 3 the worker has found the taker looking, and waits; 4 the taker has seen a
   part that goes on; 5 it has said so (HAND_LOOKING) and has read what is offered; 6 it has decided, and has not said
   what; 7 it is about to say that it sleeps; 8 it has said so and has looked once more; 9 the system has refused it
   membarrier, and it has not said yet that it takes nothing; 10 a worker woken at a join for a queued task has not looked
   for it yet; 11 the taker is about to make the workers; 12 the child of a fork has let the locks go, and its pool is as it was;
   13 a collection runs, and has taken nothing of the pool's yet; 14 an idle worker has the lock of a queue, a task just taken;
   15 the program's thread has asked the system what it holds back.

   A case is a process of its own (its environment is read once, when the pool begins), four at a time (OFFER_JOBS), and a
   hang is its alarm.  Usage: offer_test [CASE ...]; without one, all.  Prints a line a case and "offer_test ok" at the end */
#define _GNU_SOURCE
#define PA_PROGRAM
#include <dirent.h>
#include <errno.h>
#include <fenv.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "pa68rt.h"
static const char *pa_pos(int64_t node) { static __thread char b[32]; snprintf(b, sizeof b, "o:%lld", (long long)node); return b; }
static const char *hook_pos(int64_t node) { return pa_pos(node); }
extern void pa_x_collect(void);
extern void pa_x_session_begin(void);
extern void pa_x_test_offers_taken(int64_t *loops, int64_t *rests);   /* (in the pool compiled with points alone) */
static const char *name = "?";
static void die(const char *what, long v) { char b[300]; int n = snprintf(b, sizeof b, "OFFER TEST FAIL %s: %s (%ld)\n", name, what, v); if (write(1, b, (size_t)n)) {} _exit(99); }
static int64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }
static inline void poll(void) { if (pa_gc_pending) pa_x_collect(); }

/* ---- signs and gates ---- */
enum { SIGNS = 80 };
static _Atomic int sign[SIGNS];
static void give(int s) { atomic_store(&sign[s], 1); }
static int given(int s) { return atomic_load(&sign[s]); }
#define LIMIT 10000000000LL
static void until(int s, const char *what, int polls) {   /* the sign, or the case fails */
  for (int64_t e = now_ns(); !given(s); ) { if (polls) poll(); for (int k = 0; k < 50; k++) __builtin_ia32_pause(); sched_yield(); if (now_ns() - e > LIMIT) die(what, s); }
}
enum { OFFERED = 1, BACK, WAITING, LATE, LOOKING, DECIDED, SLEEPY, ASLEEP, REFUSED, WOKEN, MAKING, CHILD, COLLECTS, TAKES, NOTED, POINTS };
enum { AT = 40, HELD = 60 };   /* sign AT + p: a thread has come to point p since the case was laid out; HELD + p: one is stopped there */
static struct { _Atomic int wait; const char *what; } gate[POINTS];   /* the first thread that comes to the point waits for the sign (0: goes on) */
static _Atomic int64_t comes[POINTS];     /* how often a thread has come to the point */
extern int64_t pa_x_test_tables(int workers); extern void pa_x_test_dirty(int workers);
static int dirty;   /* the workers of the pool whose every table a child finds written into */
void offer_at(int p) {
  if (p == CHILD) { if (dirty) pa_x_test_dirty(dirty); return; }
  give(AT + p); atomic_fetch_add(&comes[p], 1);
  int s = atomic_exchange(&gate[p].wait, 0);
  if (s) { give(HELD + p); until(s, gate[p].what, 0); }
}
static void hold(int p, int s, const char *what) { gate[p].what = what; atomic_store(&sign[AT + p], 0); atomic_store(&gate[p].wait, s); }
static void clear(void) { for (int p = 0; p < POINTS; p++) atomic_store(&gate[p].wait, 0); for (int s = 0; s < SIGNS; s++) atomic_store(&sign[s], 0); }
static int64_t before[2];
static int64_t taken(int rests) { int64_t t[2]; pa_x_test_offers_taken(&t[0], &t[1]); return t[rests] - before[rests]; }   /* since the warm loop */

/* ---- loops ---- */
enum { MOST = 1 << 20, MAGIC = 0x5ca1ab1e };
typedef struct loop loop;
struct loop { int magic, n, joined; void (*body)(loop *l, int i, pa_task *t); _Atomic int ran[4100]; pthread_t by[4100]; _Atomic int begun; int64_t v[4100]; };
static loop *new_loop(int n, void (*body)(loop *, int, pa_task *)) { loop *l = (loop *)calloc(1, sizeof *l); l->magic = MAGIC; l->n = n; l->body = body; return l; }
typedef struct { int64_t magic; loop *l; } box;   /* on the collector's heap: the arguments of a loop, kept alive by its creator's data stack and the records */
static void chunk(pa_task *t) {   /* as the compiled chunk routine: it reads the record once */
  int64_t lo = t->index, hi = t->last, control = t->control, by = t->by; char *results = t->results; box *b = (box *)t->args;
  for (int64_t k = lo; k <= hi; k++, control += by) {
    pa_task_index = k;
    if (b->magic != MAGIC || b->l->magic != MAGIC) die("the arguments of a loop are gone", (long)k);
    loop *l = b->l;
    if (k < 1 || k > l->n || control != 7 - 3 * (k - 1)) die("an iteration has a wrong index or control value", (long)k);
    if (l->joined) die("an iteration begins behind its loop's join", (long)k);
    if (atomic_fetch_add(&l->ran[k], 1) != 0) die("an iteration ran twice", (long)k);
    l->by[k] = pthread_self(); atomic_fetch_add(&l->begun, 1);
    l->body(l, (int)k, t);
    *(int64_t *)(results + (k - 1) * 8) = 10 * k;
  }
}
extern uint8_t pa_vec_on, pa_vec_bodies;
extern void pa_x_dpar_for_dev(pa_dpar_for_args *a, const void *dev, void *row, const void *desc);
static const char entry = 1;
static int run_loop_as(loop *l, int device) {   /* 0, or the status it failed with */
  box **held = (box **)pa_ds_alloc(sizeof *held); *held = (box *)pa_heap(sizeof **held); (*held)->magic = MAGIC; (*held)->l = l;
  pa_dpar_for_args a = { chunk, NULL, *held, 7, -3, l->n, (char *)&l->v[1], 8, 1 };
  if (device) pa_x_dpar_for_dev(&a, &entry, NULL, NULL); else pa_x_dpar_for(&a);
  l->joined = 1;
  pa_ds_top = (char *)held;
  return 0;
}
static int run_loop(loop *l) {   /* from the user task: a failure ends here */
  char *ds = pa_ds_top;
  if (setjmp(pa_stop_jb) == 0) return run_loop_as(l, 0);
  pa_ds_top = ds; l->joined = 1; return pa_status;
}
static void whole(const loop *l) { for (int i = 1; i <= l->n; i++) { if (l->ran[i] != 1) die("an iteration did not run once", i); if (l->v[i] != 10 * i) die("an iteration's result is not its own", i); } }
static void alone(const loop *l) { whole(l); for (int i = 1; i <= l->n; i++) if (!pthread_equal(l->by[i], pthread_self())) die("the rest was its worker's, and another thread ran an iteration", i); }
static void beside(const loop *l) { whole(l); for (int i = 2; i <= l->n; i++) if (!pthread_equal(l->by[i], pthread_self())) return; die("the rest was taken, and its worker ran all of it", 0); }

/* the bodies: iteration 1 waits for a sign (go_on) and says that it runs (sign 1); the others say so (sign 2) */
static int go_on, first_fails, others_forever, first_polls;
static void body_first(loop *l, int i, pa_task *t) {
  (void)t;
  if (i == 1) { give(1); if (go_on) until(go_on, "the first iteration waits for a sign", first_polls); if (first_fails) pa_x_raise_text(first_fails, "offer_test: the first iteration fails\n"); }
  else { give(2); if (others_forever) for (int64_t e = now_ns(); ; ) { poll(); if (l->joined) die("an iteration that waits for its cancellation runs behind the join", i); if (now_ns() - e > LIMIT) die("an iteration was never cancelled", i); } }
}
static void body_late(loop *l, int i, pa_task *t) { (void)l; (void)t; for (int64_t b = now_ns(); now_ns() - b < 2000000; ) poll(); (void)i; }   /* each of them long */
/* every iteration waits until as many as `meeting` have begun */
static int meeting;
static void body_meet(loop *l, int i, pa_task *t) { (void)i; (void)t; for (int64_t e = now_ns(); atomic_load(&l->begun) < meeting; ) { poll(); sched_yield(); if (now_ns() - e > LIMIT) die("the iterations do not meet: begun", atomic_load(&l->begun)); } }
static void settle(void) {   /* the taker sleeps: whatever a case has left is over */
  for (int64_t e = now_ns(); ; ) { atomic_store(&sign[AT + ASLEEP], 0); for (int64_t b = now_ns(); now_ns() - b < 2000000; ) sched_yield(); if (given(AT + ASLEEP)) break; if (now_ns() - e > LIMIT) return; }
}
static void warm(void) { loop *l = new_loop(2, body_meet); meeting = 2; if (run_loop(l)) die("the loop failed", pa_status); whole(l); settle(); clear(); before[0] = taken(0); before[1] = taken(1); }   /* the workers are there, and the taker has nothing to do */

/* ---- the cases ---- */
/* all n iterations of a loop meet, each in the middle of its own: the rest is begun while the first goes on, by as many
   workers as there are */
static void c_meet(int w) { for (int n = 2; n <= w; n = n < w && 2 * n > w ? w : 2 * n) for (int k = 0; k < 5; k++) { loop *l = new_loop(n, body_meet); meeting = n; if (run_loop(l)) die("the loop failed", pa_status); whole(l); if (n == w) break; } if (taken(0) < 1) die("no loop was cut beside its first iteration", 0); }
/* the same in the middle of a chunk: the iterations before take six microseconds, so that the loop is cut long before and a
   part is one iteration (what lies in one part stays together: compiled code has read where it ends), and four
   neighbours in a chunk meet */
static void body_mid(loop *l, int i, pa_task *t) {
  if (i < 1002 || i > 1005) { for (int64_t b = now_ns(); now_ns() - b < 6000; ) ; return; }
  if (t->kind != 2) die("the case is not built: the iteration is not in a chunk", t->kind);
  atomic_fetch_add(&sign[3], 1);
  for (int64_t e = now_ns(); atomic_load(&sign[3]) < 4; ) { poll(); sched_yield(); if (now_ns() - e > LIMIT) die("neighbours in a chunk do not meet", atomic_load(&sign[3])); }
  (void)l;
}
static void c_chunk(int w) { (void)w; int64_t r = taken(1); for (int k = 0; k < 5; k++) { clear(); loop *l = new_loop(4000, body_mid); if (run_loop(l)) die("the loop failed", pa_status); whole(l); } if (taken(1) - r < 3) die("the rests of chunks taken", (long)(taken(1) - r)); }
/* a. the worker comes first: the taker has seen the part, and says that it looks only when the loop has ended */
static void c_worker_first(int w) {
  (void)w; warm(); hold(LATE, 9, "the taker, held until the loop has ended"); go_on = AT + LATE;
  loop *l = new_loop(4, body_first); if (run_loop(l)) die("the loop failed", pa_status);
  alone(l); give(9); until(AT + DECIDED, "the taker decides", 0); settle();
  if (taken(0) + taken(1)) die("the taker came too late and took something", 0);
  clear(); go_on = 2; l = new_loop(4, body_first); run_loop(l); beside(l);   /* and the next is taken */
}
/* b. the taker comes first */
static void c_taker_first(int w) { (void)w; warm(); go_on = 2; for (int k = 0; k < 20; k++) { clear(); loop *l = new_loop(2 + k, body_first); if (run_loop(l)) die("the loop failed", pa_status); beside(l); } if (taken(0) != 20) die("loops cut beside their first iterations", (long)taken(0)); }
/* c. the worker comes while the taker looks (5), or has decided and not said so (6): it waits */
static void at_once(int point, int fails) {
  clear(); hold(point, AT + WAITING, "the taker, held until the worker waits for it"); atomic_store(&sign[AT + WAITING], 0); go_on = AT + point; first_fails = fails; others_forever = fails != 0;
  loop *l = new_loop(6, body_first); int st = run_loop(l);
  if (st != fails) die("the loop's status", st);
  if (!fails) whole(l); else { for (int i = 1; i <= l->n; i++) if (l->ran[i] > 1) die("an iteration ran twice", i); }
  if (!given(AT + WAITING)) die("the worker did not wait for the taker", point);
  first_fails = others_forever = 0;
}
static void c_at_once(int w) { (void)w; warm(); at_once(LOOKING, 0); if (taken(0) != 1) die("the rest was not taken", (long)taken(0)); at_once(DECIDED, 0); if (taken(0) != 2) die("the rest was not taken", (long)taken(0)); }
/* d. the taker has seen a part that goes on; when it says that it looks, the worker is in another loop's first part, whose
   offer has the same first iteration: it is young, and stays its worker's.  In the second round the worker comes
   behind that part while the taker looks, and waits until it has the rest back */
static void c_another(int w) {
  (void)w;warm(); 
  for (int round = 0; round < 2; round++) {
    clear(); hold(LATE, 9, "the taker, held until another loop runs"); go_on = AT + LATE;
    loop *l = new_loop(4, body_first); if (run_loop(l)) die("the loop failed", pa_status);
    alone(l);
    if (round == 1) { hold(LOOKING, AT + WAITING, "the taker, held until the worker waits for it"); atomic_store(&sign[AT + WAITING], 0); }
    atomic_store(&sign[AT + DECIDED], 0); go_on = round == 0 ? AT + DECIDED : AT + LOOKING;
    l = new_loop(4, body_first); give(9); if (run_loop(l)) die("the loop failed", pa_status);
    alone(l);
    if (taken(0) + taken(1)) die("the rest of a part that has just begun was taken", 0);
    settle();
  }
}
/* e. the first iteration fails: with the rest offered, while the taker looks, when it has decided, and with the rest under way
   (the others run until they are cancelled); an iteration of the rest fails while the first goes on, which then ends
   well (the other's failure), or fails too (its own: the least index) */
static int wide;   /* enough workers for every iteration: with fewer, those behind the third may have them all until the first one has ended */
static void body_fails(loop *l, int i, pa_task *t) {
  (void)l; (void)t;
  if (i == 1) { if (wide) until(2, "the first iteration waits for the one that fails", 0); for (int64_t b = now_ns(); now_ns() - b < 3000000; ) sched_yield(); if (first_fails) pa_x_raise_text(first_fails, "offer_test: the first iteration fails\n"); return; }
  if (i == 2) return;
  if (i == 3) { give(2); pa_x_raise_text(43, "offer_test: the third iteration fails\n"); }
  for (int64_t e = now_ns(); ; ) { poll(); if (now_ns() - e > LIMIT) die("an iteration behind the one that failed was never cancelled", i); }
}
static void c_fails(int w) {
  (void)w; warm();
  for (int k = 0; k < 3; k++) {
    clear(); hold(LATE, 9, "the taker, held until the loop has failed"); go_on = AT + LATE; first_fails = 41;
    loop *l = new_loop(5, body_first); if (run_loop(l) != 41) die("the loop's status", pa_status);
    for (int i = 2; i <= 5; i++) if (l->ran[i]) die("behind the failure of the first iteration another one ran", i);
    give(9); until(AT + DECIDED, "the taker decides", 0); if (taken(0) != 3 * k) die("a failed loop's rest was taken", (long)taken(0));
    at_once(LOOKING, 41); at_once(DECIDED, 42);
    clear(); go_on = 2; first_fails = 44; others_forever = 1; l = new_loop(9, body_first); if (run_loop(l) != 44) die("the loop's status", pa_status);
    others_forever = 0;
  }
  wide = w > 7;
  for (int k = 0; k < 6; k++) { clear(); first_fails = k & 1 ? 45 : 0; loop *l = new_loop(7, body_fails); int st = run_loop(l); if (st != (k & 1 ? 45 : 43)) die("the failure of the least index is another", st); }
}
/* f. the creator is cancelled in its first iteration: with the rest offered, while the taker looks, with the rest under way */
static loop *cl; static int cancel_when;
static void body_cancelled(loop *l, int i, pa_task *t) { (void)t; if (i == 1) give(1); else give(2); for (int64_t e = now_ns(); ; ) { poll(); if (l->joined) die("an iteration runs behind the join", i); if (now_ns() - e > LIMIT) die("an iteration was never cancelled", i); } }
static void unit(pa_task *t) {
  if (t->index == 1) { until(cancel_when, "the first unit waits for a sign", 1); pa_x_raise_text(46, "offer_test: the first unit fails\n"); }
  run_loop_as(cl, 0); *(int64_t *)t->value = 1;
}
static void c_cancelled(int w) {
  if (w < 3) return;
  warm();
  for (int k = 0; k < 9; k++) {
    clear(); int64_t r[2]; char *ds = pa_ds_top; cl = new_loop(6, body_cancelled);
    if (k % 3 == 0) { hold(LATE, 9, "the taker, held until the clause has failed"); cancel_when = AT + LATE; }
    else if (k % 3 == 1) { hold(LOOKING, AT + WAITING, "the taker, held until the worker waits for it"); cancel_when = AT + LOOKING; }
    else cancel_when = 2;
    if (setjmp(pa_stop_jb) == 0) {
      pa_group *g = pa_x_group_begin("DPAR", 3, 2);
      for (int i = 1; i <= 2; i++) pa_x_spawn(g, unit, NULL, NULL, i, &r[i - 1], 3);
      pa_x_group_join(g); die("the clause did not fail", 0);
    }
    pa_ds_top = ds; cl->joined = 1; give(9);
    if (pa_status != 46) die("the clause's status", pa_status);
    if (k % 3 == 0) settle();
  }
}
/* g. the taker goes to sleep while a loop begins: 0 it has not said so yet, and the worker has looked: it finds the offer
   when it looks once more; 1 it has said so and has looked: the worker calls it; 2 the offer stands and the worker
   has not looked: the taker finds it, or is called */
static void body_nothing(loop *l, int i, pa_task *t) { (void)l; (void)i; (void)t; }   /* (such a loop wakes the taker, so that it goes to sleep again) */
static void c_sleep(int w) {
  (void)w; warm(); meeting = 2;
  for (int k = 0; k < 12; k++) {
    clear(); go_on = 2; loop *l = new_loop(3, body_first);
    if (k % 3 == 0) { hold(SLEEPY, 1, "the taker, held until the first iteration runs"); run_loop(new_loop(2, body_nothing)); until(HELD + SLEEPY, "the taker is about to sleep", 0); }
    else if (k % 3 == 1) { hold(ASLEEP, 1, "the taker, held until the first iteration runs"); run_loop(new_loop(2, body_nothing)); until(HELD + ASLEEP, "the taker has said that it sleeps", 0); }
    else { hold(SLEEPY, HELD + OFFERED, "the taker, held until a loop is offered"); run_loop(new_loop(2, body_nothing)); until(HELD + SLEEPY, "the taker is about to sleep", 0); atomic_store(&sign[AT + ASLEEP], 0); hold(OFFERED, AT + ASLEEP, "the worker, held until the taker has said that it sleeps"); }
    if (run_loop(l)) die("the loop failed", pa_status);
    beside(l);
  }
}
/* and while short loops go on it does not: it would be woken by each of them.  It lies down once in the longest time between two
   looks at the most (sixteen times 50 microseconds), however the machine runs it */
static void c_steady(int w) {
  (void)w; warm(); int64_t was = atomic_load(&comes[SLEEPY]), from = now_ns(); int loops = 0;
  while (now_ns() - from < 60000000) { run_loop(new_loop(3, body_nothing)); loops++; }
  int64_t slept = atomic_load(&comes[SLEEPY]) - was, most = (now_ns() - from) / 800000 + 2;
  if (loops < 100) die("too few loops were run", loops);
  if (slept > most) die("the taker lay down between loops that follow each other: times", (int)slept);
}
/* h. collections.  0: one asked for while the taker decides waits for it, with every worker parked, the first iteration's
   too: a thread of the test, which the pool does not know, sees that it has not run, and lets the taker go on.  1: one that waits for the first
   iteration, which does not poll, holds the taker up, and the iteration comes back to its rest */
extern void pa68_gc_want(void);
static int64_t collections(void) { int64_t st[4]; pa68_gc_stats(st); return st[0]; }
static void polls(pa_fut *t) { give(4); until(5, "a worker waits for its turn to collect", 1); int64_t c = collections(); pa68_gc_want(); __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE); give(6); while (collections() == c) { poll(); sched_yield(); } give(7); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static int64_t collections_before;
static void *lets_go(void *p) {
  (void)p; until(6, "a collection is asked for", 0);
  for (int64_t b = now_ns(); now_ns() - b < 30000000; ) sched_yield();
  if (collections() != collections_before) die("a collection ran while the taker decided", 0);
  give(8); return NULL;
}
static void body_collect(loop *l, int i, pa_task *t) {
  (void)l; (void)t; if (i != 1) { give(2); return; }
  until(AT + LOOKING, "the taker looks", 0); collections_before = collections(); give(5);
  until(8, "the taker goes on", 1);   /* (polls: so the collection waits for the taker alone) */
  until(2, "the rest is begun", 1);
}
static void body_nopoll(loop *l, int i, pa_task *t) {
  (void)l; (void)t; if (i != 1) return;
  give(5); until(6, "a collection is asked for", 0); until(AT + LATE, "the taker sees the part", 0);
  for (int64_t b = now_ns(); now_ns() - b < 20000000; ) { }
}
static void c_collect(int w) {
  if (w < 3) return;
  warm();
  for (int k = 0; k < 6; k++) {
    clear(); char *ds = pa_ds_top; pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f);
    *f = pa_x_async(polls, NULL, NULL, 0, 5); until(4, "a future runs elsewhere", 1);
    pthread_t th; if (k % 2 == 0) { hold(LOOKING, 8, "the taker, held while a collection waits"); pthread_create(&th, NULL, lets_go, NULL); }
    loop *l = new_loop(5, k % 2 == 0 ? body_collect : body_nopoll);
    if (run_loop(l)) die("the loop failed", pa_status);
    if (k % 2 == 0) pthread_join(th, NULL);
    whole(l); pa_x_await(*f, 6); if (!given(7)) die("the collection did not come", 0);
    pa_ds_top = ds; settle();
  }
}
/* i. the queue keeps its order: what the taker queues is as old as the loop: behind a future made before the loop, before the
   units that the first iteration has queued since.  Three workers: one runs H until told, one sleeps in G at the await
   of H (hungry, and it may run nothing of this), the main thread is in the loop.  Then H ends, and its worker takes the
   queue's oldest again and again */
static _Atomic int noted; static int notes[16];
static void note(int what) { int k = atomic_fetch_add(&noted, 1); if (k < 16) notes[k] = what; }
static void h_body(pa_fut *t) { give(10); until(11, "H is told to end", 1); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void g_body(pa_fut *t) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h); *h = pa_x_async(h_body, NULL, NULL, 0, 7); until(10, "H runs elsewhere", 1);
  pa_x_await(*h, 8); until(14, "G stays out of the way", 1); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v;
}
static void f_body(pa_fut *t) { note(1); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void n_unit(pa_task *t) { note(3); *(int64_t *)t->value = 1; }
static void body_order(loop *l, int i, pa_task *t) {
  (void)l; (void)t; if (i != 1) { note(2); return; }
  int64_t r[2]; pa_group *g = pa_x_group_begin("DPAR", 9, 2);
  for (int k = 1; k <= 2; k++) pa_x_spawn(g, n_unit, NULL, NULL, k, &r[k - 1], 9);
  until(AT + DECIDED, "the rest is taken", 1); give(11);
  for (int64_t e = now_ns(); atomic_load(&noted) < 5; ) { poll(); sched_yield(); if (now_ns() - e > LIMIT) die("the queue is not emptied: tasks run", atomic_load(&noted)); }
  give(14); pa_x_group_join(g);
}
extern int pa_x_test_asleep(int w);
static void c_order(int w) {
  if (w != 3) return;
  warm();
  clear(); char *ds = pa_ds_top; pa_fut **f = (pa_fut **)pa_ds_alloc(2 * sizeof *f); f[1] = NULL;
  f[0] = pa_x_async(g_body, NULL, NULL, 0, 10);
  for (int64_t e = now_ns(); !pa_x_test_asleep(1) && !pa_x_test_asleep(2); ) { poll(); sched_yield(); if (now_ns() - e > LIMIT) die("G does not sleep", 0); }
  f[1] = pa_x_async(f_body, NULL, NULL, 0, 11);
  loop *l = new_loop(3, body_order); if (run_loop(l)) die("the loop failed", pa_status);
  whole(l); pa_x_await(f[0], 12); pa_x_await(f[1], 13);
  static const int due[5] = { 1, 2, 2, 3, 3 };
  for (int k = 0; k < 5; k++) if (notes[k] != due[k]) die("an idle worker did not take the oldest first: at its turn", k + 1);
  pa_ds_top = ds;
}
/* and among the chunks of one loop, by the worker that has run one: the oldest again (the last of them), not the least, which is
   for the join; the first iteration goes on until the others have ended */
static void body_turns(loop *l, int i, pa_task *t) {
  (void)l; (void)t; if (i != 1) { note(i); return; }
  for (int64_t e = now_ns(); atomic_load(&noted) < 4; ) { sched_yield(); if (now_ns() - e > LIMIT) die("the chunks are not run: iterations", atomic_load(&noted)); }
}
static void c_turns(int w) {
  if (w != 2) return;
  warm(); for (int k = 0; k < 4; k++) { atomic_store(&noted, 0); loop *l = new_loop(5, body_turns); if (run_loop(l)) die("the loop failed", pa_status); whole(l); for (int j = 0; j < 4; j++) if (notes[j] != 5 - j) die("a worker that has run a chunk did not take the oldest: iteration", notes[j]); }
}
/* the order of a queue, and what a join takes from it, against a model: the groups that a worker has open lie in it one behind the
   other as they were begun, the innermost newest, each one's children side by side; a join takes the least of its own.  The
   model has the worker's groups one inside the other: units, chunks as a loop is cut, and parts that others split from the
   chunks of any open loop, with that chunk's stamp, also between two units of a group further in */
extern void pa_x_test_queue(int64_t (*what)[4], int n, int groups, int64_t *taken, int64_t *out);
static uint64_t rnd = 88172645463325252u;
static int below(int n) { rnd ^= rnd << 13; rnd ^= rnd >> 7; rnd ^= rnd << 17; return (int)((rnd >> 11) % (uint64_t)n); }
static void c_queue(int w) {
  if (w != 1) return;
  enum { N = 80, G = N }; int64_t parts_between = 0;
  static int64_t what[N][4], took[N], out[N][N + 1], due[N];
  for (int round = 0; round < 20000; round++) {
    static struct { int loop, n, next; int64_t cut, index[N]; } g[G]; int open = 0, groups = 0, stack[G]; int64_t stamp = 0;
    for (int k = 0; k < N; k++) {
      int in = open ? stack[open - 1] : -1, how = below(8), p = open ? stack[below(open)] : -1; int64_t *x = what[k]; due[k] = 0;
      if (in >= 0 && how < 3) {   /* a child of the innermost is taken; behind its last one the group is over */
        int at = -1; for (int j = 0; j < g[in].n; j++) if (at < 0 || g[in].index[j] < g[in].index[at]) at = j;
        x[0] = 0; x[1] = in; x[2] = x[3] = 0;
        if (at >= 0) { due[k] = g[in].index[at]; g[in].index[at] = g[in].index[--g[in].n]; }
        if (g[in].n == 0) { open--; g[in].next = 0; }
      } else if (p >= 0 && how < 5 && g[p].loop) {   /* a part of a loop */
        x[0] = 2; x[1] = p; x[2] = 1 + below(1000) * 100 + k; x[3] = g[p].cut; g[p].index[g[p].n++] = x[2]; parts_between += p != in && !g[in].loop && g[in].n > 0;
      } else if (in >= 0 && how < 7 && g[in].next > 0) {   /* another child of the innermost: a unit, or a chunk of the cut */
        x[0] = g[in].loop ? 2 : 1; x[1] = in; x[2] = g[in].loop ? g[in].next-- * 1000 : g[in].next++; x[3] = ++stamp; g[in].index[g[in].n++] = x[2];
      } else {   /* a group is begun inside */
        int b = groups++; stack[open++] = b; g[b].loop = below(2); g[b].n = 0; g[b].next = g[b].loop ? 40 : 1; g[b].cut = ++stamp;
        x[0] = g[b].loop ? 2 : 1; x[1] = b; x[2] = g[b].loop ? g[b].next-- * 1000 : g[b].next++; x[3] = ++stamp; g[b].index[g[b].n++] = x[2];
      }
    }
    pa_x_test_queue(what, N, groups, took, &out[0][0]);
    for (int k = 0; k < N; k++) {
      if (took[k] != due[k]) die("the join took another child than the least: a round", round);
      for (int64_t j = 1; out[k][0] >= 0 && out[k][j] >= 0; j++) if (out[k][j] < out[k][j - 1]) die("a queue's groups do not lie as they were begun: a round", round);
    }
  }
  if (parts_between < 10000) die("hardly a part came between two units", (long)parts_between);
}
/* a worker woken at a join for a queued task hands the search on, also where what is left lies under the tasks of a future that the
   queue's worker runs in place: three workers.  The main thread sleeps at a join, another below it at another, and the third has the
   loop, of three chunks: it runs one, which awaits a future with a loop in it.  The first of the two sleepers is held
   until that loop's chunks are queued; every iteration waits until both others have begun */
extern int pa_x_test_asleep(int w);
static void inner_body(loop *l, int i, pa_task *t) { (void)l; (void)t; if (i == 1) { for (int64_t b = now_ns(); now_ns() - b < 100000; ) ; return; } give(15); until(17, "the last chunk is not taken: who sleeps above the loop was not woken", 1); }
static void inner_future(pa_fut *t) { run_loop_as(new_loop(4, inner_body), 0); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void outer_body(loop *l, int i, pa_task *t) {
  (void)l; (void)t;
  if (i == 1) { for (int64_t b = now_ns(); now_ns() - b < 100000; ) ; return; }
  if (i == 2) { pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f); *f = pa_x_async(inner_future, NULL, NULL, 0, 25); pa_x_await(*f, 26); return; }
  if (atomic_fetch_add(&sign[16], 1) == 1) give(17);
  until(17, "the last chunk is not taken: who sleeps above the loop was not woken", 1);
}
static void pair_unit(pa_task *t);
static void pair(int level) { int64_t r[1]; pa_group *g = pa_x_group_begin("DPAR", 27, 2); for (int i = 1; i <= 2; i++) pa_x_spawn(g, pair_unit, NULL, (void *)(intptr_t)level, i, &r[0], 27); pa_x_group_join(g); }
static void pair_unit(pa_task *t) {
  int level = (int)(intptr_t)t->args;
  if (t->index == 1) { for (int64_t e = now_ns(); atomic_load(&sign[18]) < level; ) { poll(); sched_yield(); if (now_ns() - e > LIMIT) die("nobody takes the second unit of a pair", level); } return; }   /* (short: its worker sleeps at the join then) */
  atomic_store(&sign[18], level); if (level < 2) { pair(level + 1); return; }
  for (int64_t e = now_ns(); now_ns() - e < 2000000 && pa_x_test_asleep(0) + pa_x_test_asleep(1) + pa_x_test_asleep(2) < 2; ) sched_yield();
  if (pa_x_test_asleep(0) + pa_x_test_asleep(1) + pa_x_test_asleep(2) == 2) { give(19); hold(WOKEN, 15, "a worker woken for a chunk, held until others lie over the rest"); }
  run_loop_as(new_loop(3 + 1, outer_body), 0);
}
static void c_under(int w) {
  if (w != 3) return;
  int built = 0;
  for (int k = 0; k < 1000 && built < 5; k++) { clear(); pair(1); built += given(19); poll(); }
  if (built < 1) die("the case was not laid out", built);   /* (it hangs on two workers being asleep in time: seldom so on a busy machine) */
}
/* the parts that were made of a rest at once are run one after the other by the worker of the chunk they were split from, where nobody
   else comes: before the future that this worker has made meanwhile and would find first.  Five workers: one runs H, two sleep
   at its await (hungry, so two parts are made, and neither may take one), the main thread is in the first iteration, the last
   one has the rest as one chunk.  And while a part is queued the rest of another is not taken */
static pa_fut *the_h; static pa_fut **own_f;
static void gw_body(pa_fut *t) { pa_x_await(the_h, 21); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void f9_body(pa_fut *t) { note(9); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void body_parts(loop *l, int i, pa_task *t) {
  (void)l; (void)t; int64_t from = now_ns();
  if (i == 1) { while (atomic_load(&noted) < 7) { sched_yield(); if (now_ns() - from > LIMIT) die("the parts and the future are not run: notes", atomic_load(&noted)); } return; }
  if (i == 2) { *own_f = pa_x_async(f9_body, NULL, NULL, 0, 22); while (taken(1) < 1) { sched_yield(); if (now_ns() - from > LIMIT) die("the rest is not taken", 0); } return; }
  note(i);
  if (i == 3) while (now_ns() - from < 4000000) { sched_yield(); if (taken(1) > 1) die("the rest of a part was taken with another part queued", 0); }
}
static void c_parts(int w) {
  if (w != 5) return;
  warm(); clear(); atomic_store(&noted, 0);
  char *ds = pa_ds_top; pa_fut **f = (pa_fut **)pa_ds_alloc(4 * sizeof *f); f[1] = f[2] = f[3] = NULL; own_f = &f[3];
  f[0] = the_h = pa_x_async(h_body, NULL, NULL, 0, 20); until(10, "H runs elsewhere", 1);
  for (int k = 1; k <= 2; k++) f[k] = pa_x_async(gw_body, NULL, NULL, 0, 23);
  for (int64_t e = now_ns(); pa_x_test_asleep(1) + pa_x_test_asleep(2) + pa_x_test_asleep(3) + pa_x_test_asleep(4) < 2; ) { poll(); sched_yield(); if (now_ns() - e > LIMIT) die("the two do not sleep", 0); }
  loop *l = new_loop(8, body_parts); if (run_loop(l)) die("the loop failed", pa_status);
  static const int due[7] = { 3, 4, 5, 6, 7, 8, 9 };
  for (int k = 0; k < 7; k++) if (notes[k] != due[k]) die("a chunk's worker did not run its parts first: at its turn", k + 1);
  whole(l); give(11); for (int k = 0; k <= 3; k++) pa_x_await(f[k], 24);
  pa_ds_top = ds;
}
/* the entries of the loop's tables are used again when none is left, those of ended chunks only: the second iteration, whose chunk
   has the second entry that is looked at, runs until the first one's failure cancels it, and with its entry given away it would not
   be told.  The rest is one chunk.  With both of these held, two workers are left: an iteration of the lower half waits until the
   one behind it runs, so its rest is taken, an entry for each, and there are 35.  (A worker that wakes may count as two hungry ones for
   a moment, and the rest is halved: then both would wait, so they do for some milliseconds only.)  Three loops that filled the
   tables, of twenty */
static _Atomic uint8_t runs[402];
static void body_reuse(loop *l, int i, pa_task *t) {
  (void)t; atomic_store(&runs[i], 1); int64_t e = now_ns();
  if (i == 1) { until(3, "the last iteration of the lower half runs", 1); pa_x_raise_text(48, "offer_test: the first iteration fails\n"); }
  if (i == 2) for (;;) { poll(); sched_yield(); if (now_ns() - e > LIMIT) die("the second iteration is not cancelled", 0); }
  while (i < l->n / 2 && !atomic_load(&runs[i + 1]) && now_ns() - e < 5000000) sched_yield();
  if (i == l->n / 2) give(3);
}
static void c_reuse(int w) {
  if (w != 4) return;
  warm(); int filled = 0;
  for (int k = 0; k < 20 && filled < 3; k++) {
    clear(); memset((void *)runs, 0, sizeof runs); int64_t was = taken(1); loop *l = new_loop(400, body_reuse);
    int st = run_loop(l); if (st != 48) die("the loop's status", st);
    filled += taken(1) - was > 40;
  }
  if (filled < 3) die("the tables were not filled: loops that did", filled);
}
/* j. nobody hungry: nothing is taken, however long the first iteration takes; it is as soon as a worker has nothing to do */
static void busy(pa_fut *t) { give(12); until(13, "the other worker is told to end", 1); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void body_hungry(loop *l, int i, pa_task *t) {
  (void)l; (void)t; if (i != 1) { give(2); return; }
  for (int64_t b = now_ns(); now_ns() - b < 20000000; ) sched_yield();
  if (taken(0) || given(AT + LOOKING)) die("the rest was taken with every worker at work", 0);
  give(13); until(2, "the other worker has ended, and the rest is not begun", 1);
}
static void c_hungry(int w) {
  if (w != 2) return;
  warm();
  char *ds = pa_ds_top; pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f); *f = pa_x_async(busy, NULL, NULL, 0, 14); until(12, "the other worker is busy", 1);
  loop *l = new_loop(3, body_hungry); if (run_loop(l)) die("the loop failed", pa_status);
  beside(l); pa_x_await(*f, 15); pa_ds_top = ds;
}
/* k. a device is asked first: behind the second iteration, since the dearest of those that say how long one takes is left out (the
   first takes 20 ms), with nothing of the rest begun, though workers were idle; what it leaves to the host is begun beside an iteration that goes on, a chunk of the iterations it marked too */
static loop *dl; static int asked, answer;
int pa_x_vec_body(void *args, const void *dev, int64_t done, double ns_each, void *row, const void *desc, int64_t **marks, int64_t *count) {
  (void)args; (void)row; (void)desc; (void)ns_each;
  if (dev != &entry || done != 2) die("the layer is asked behind another iteration than the second", (long)done);
  if (atomic_load(&dl->begun) != 2) die("the layer is asked with the rest begun: iterations", atomic_load(&dl->begun));
  asked++;
  if (!answer) return 0;
  int64_t *m = (int64_t *)malloc(sizeof *m * (size_t)dl->n), k = 0;
  for (int i = 3; i <= dl->n; i++) if (i % 2 == 0) m[k++] = i; else { atomic_store(&dl->ran[i], 1); dl->v[i] = 10 * i; }
  *marks = m; *count = k; return 2;
}
void pa_x_vec_redone(const void *dev, int64_t count, int64_t ns) { (void)dev; (void)count; (void)ns; }   /* (for a layer that is told, behind the join, how long the marked iterations took) */
static void body_device(loop *l, int i, pa_task *t) {
  (void)t; if (i == 1) { for (int64_t b = now_ns(); now_ns() - b < 20000000; ) sched_yield(); return; }
  int from = answer ? 200 : 60, step = answer ? 2 : 1;   /* four neighbours, or four neighbours among the marks, meet */
  if (i < from || i >= from + 4 * step) { for (int64_t b = now_ns(); now_ns() - b < 6000; ) ; return; }   /* (a part is one iteration) */
  atomic_fetch_add(&sign[3], 1);
  for (int64_t e = now_ns(); atomic_load(&sign[3]) < 4; ) { poll(); sched_yield(); if (now_ns() - e > LIMIT) die("iterations left to the host do not meet", atomic_load(&sign[3])); }
  (void)l;
}
static void c_device(int w) {
  if (w < 4) return;
  warm();
  pa_vec_on = pa_vec_bodies = 1;
  for (int k = 0; k < 6; k++) {
    clear(); answer = k & 1; asked = 0; dl = new_loop(1000, body_device); char *ds = pa_ds_top;
    if (setjmp(pa_stop_jb) == 0) run_loop_as(dl, 1); else die("the loop failed", pa_status);
    pa_ds_top = ds;
    if (asked != 1) die("the layer was asked so often", asked);
    whole(dl);
  }
  if (taken(0)) die("a loop with an entry was cut beside its first iteration", (long)taken(0));
}
/* l. loops one inside the other, each in its first iteration: the rest of all is taken, the outer eight's at least, and the ones
   further in are run by their worker */
static int depth_of; static loop *nest[16];
static void body_nest(loop *l, int i, pa_task *t) {
  (void)t; if (i != 1) { atomic_fetch_add(&sign[20 + depth_of], 1); return; }
  int d = 1; while (nest[d] != l) d++;
  if (d < depth_of) { run_loop_as(nest[d + 1], 0); return; }
  for (int64_t e = now_ns(); ; ) {
    int begun = 0; for (int k = 1; k <= depth_of; k++) begun += atomic_load(&nest[k]->begun) > 1;
    if (begun >= (depth_of < 8 ? depth_of : 8)) break;
    poll(); sched_yield(); if (now_ns() - e > LIMIT) die("the rests of loops one inside the other are not begun: begun are", begun);
  }
}
static void c_nested(int w) {
  if (w < 3) return;
  for (depth_of = 2; depth_of <= 14; depth_of += 4) {
    clear(); for (int k = 1; k <= depth_of; k++) nest[k] = new_loop(3, body_nest);
    if (run_loop(nest[1])) die("the loop failed", pa_status);
    for (int k = 1; k <= depth_of; k++) whole(nest[k]);
  }
}
/* m. as fast as they go: loops whose bodies write into storage that is in no cache, every part late at once: no order is
   held, and each iteration runs once (what the points cannot show: a store and a load that change places) */
static char *far; enum { FAR = 1 << 26 };
static void body_far(loop *l, int i, pa_task *t) { (void)l; (void)t; for (int k = 0; k < 24; k++) far[((unsigned)(i * 7919 + k * 104729 + (int)atomic_load(&l->begun) * 4099) * 64u) & (FAR - 1)]++; }
static void c_fast(int w) {
  (void)w; far = (char *)malloc(FAR); memset(far, 1, FAR);
  for (int64_t e = now_ns(); now_ns() - e < 3000000000LL; ) { loop *l = new_loop(300, body_far); if (run_loop(l)) die("the loop failed", pa_status); whole(l); free(l); }
  printf("  %lld loops cut beside their first iterations, %lld rests of chunks taken\n", (long long)taken(0), (long long)taken(1));
  if (taken(0) < 10) die("hardly a loop was cut beside its first iteration", (long)taken(0));
}
/* n. the system refuses membarrier behind the start, as where the program or a library of its sets up a filter of system calls: too late is
   always a right answer.  The taker takes nothing any more and does not read what is offered; loops go on, the rest their workers'.
   1 before the first loop; 2 between two; 3 while a first iteration goes on, with the taker about to look; 4 the same, and the
   worker waits for its answer; 5 while the taker is about to sleep */
static void refuse_membarrier(int all_threads);
static void after_refusal(int rounds) {   /* (0: it is to be refused; 1: it has been; 2: a moment ago, and the loops go on without a pause) */
  int64_t was[2] = { taken(0), taken(1) }; if (rounds < 2) for (int64_t b = now_ns(); now_ns() - b < 3000000; ) sched_yield(); atomic_store(&sign[AT + LOOKING], 0); atomic_store(&sign[AT + LATE], 0);
  for (int k = 0; k < 6; k++) { go_on = 0; loop *l = new_loop(6, body_late); if (run_loop(l)) die("the loop failed", pa_status); whole(l); }   /* (which worker ran what the creator cut is the machine's affair) */
  if (taken(0) != was[0] || taken(1) != was[1] || given(AT + LOOKING)) die("the taker goes on with membarrier refused", (long)(taken(0) + taken(1)));
  if (rounds && given(AT + LATE)) die("the taker goes on trying with membarrier refused", 0);
}
static void c_refused_first(int w) { (void)w; refuse_membarrier(0); before[0] = before[1] = 0; after_refusal(0); after_refusal(1); }
static void c_refused_between(int w) { (void)w; warm(); go_on = 2; loop *l = new_loop(4, body_first); run_loop(l); beside(l); settle(); clear(); refuse_membarrier(1); after_refusal(0); after_refusal(1); }
static void body_refuses(loop *l, int i, pa_task *t) { (void)l; (void)t; if (i != 1) { give(2); return; } until(HELD + LATE, "the taker sees the part", 0); refuse_membarrier(1); give(9); if (go_on) until(go_on, "the taker is refused", 0); }
static void refused_beside(int waits) {
  warm(); hold(LATE, 9, "the taker, held until its call is refused"); go_on = AT + DECIDED;
  if (waits) { go_on = HELD + REFUSED; hold(REFUSED, AT + WAITING, "the taker, held until the worker waits for it"); }
  loop *l = new_loop(4, body_refuses); if (run_loop(l)) die("the loop failed", pa_status);
  alone(l); if (taken(0) + taken(1)) die("the taker was refused and took something", 0);
  clear(); after_refusal(2);
}
static void c_refused_beside(int w) { (void)w; refused_beside(0); }
static void c_refused_waiting(int w) { (void)w; refused_beside(1); }
static void c_refused_sleep(int w) {
  (void)w; warm(); hold(SLEEPY, 9, "the taker, held until its call is refused"); run_loop(new_loop(2, body_nothing)); until(HELD + SLEEPY, "the taker is about to sleep", 0);
  atomic_store(&sign[AT + ASLEEP], 0); refuse_membarrier(1); give(9); after_refusal(1); if (given(AT + ASLEEP)) die("the taker, refused, went to sleep as if it had been heard", 0);
}
/* o. a fork while the taker decides: it is let decide first, and the child, which has no taker, goes on with the loop and with others.  A thread of
   the test lets the taker go on once the fork waits for it.  (The iteration is another part than the one the taker saw, and young: the rest stays) */
static pid_t child;
static void collect_now(void) { int64_t c = collections(); pa68_gc_want(); __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE); while (collections() == c) poll(); }
static void *lets_it_decide(void *p) { (void)p; until(6, "the program forks", 0); for (int64_t b = now_ns(); now_ns() - b < 30000000; ) sched_yield(); give(8); return NULL; }
static void body_forks(loop *l, int i, pa_task *t) {
  (void)l; (void)t;
  if (i == 1) { until(HELD + LATE, "the taker sees the part", 0); return; }
  if (i == 2) { give(9); until(HELD + LOOKING, "the taker looks", 0); give(6); child = fork(); }
}
static void c_fork(int w) {
  (void)w; warm();
  for (int k = 0; k < 2; k++) {
    clear(); child = -1; hold(LATE, 9, "the taker, held until the second iteration runs"); hold(LOOKING, 8, "the taker, held while the program forks");
    pthread_t th; pthread_create(&th, NULL, lets_it_decide, NULL);
    loop *l = new_loop(6, body_forks); if (run_loop(l)) die("the loop failed", pa_status);
    whole(l);
    if (child == 0) { pid_t next = fork(); if (next == 0) _exit(0); int st = 1; if (next < 0 || waitpid(next, &st, 0) != next || st) _exit(4);   /* (it may fork again) */
      go_on = 0; for (int j = 1; j < 30; j++) { l = new_loop(j, body_first); if (run_loop(l)) _exit(3); whole(l); } _exit(0); }
    pthread_join(th, NULL); if (child < 0) die("no child", errno);
    int st = 0; pid_t p = 0; for (int64_t e = now_ns(); (p = waitpid(child, &st, WNOHANG)) == 0; ) { sched_yield(); if (now_ns() - e > LIMIT) { kill(child, SIGKILL); waitpid(child, &st, 0); die("the child of a fork beside the taker does not end", k); } }
    if (p != child || !WIFEXITED(st) || WEXITSTATUS(st)) die("the child's status", st);
    settle();
  }
  clear(); go_on = 2; loop *l = new_loop(4, body_first); run_loop(l); beside(l);   /* the parent's taker goes on */
}
/* and a fork in the first iteration with the rest under way elsewhere: the threads that have it are not in the child, whose loop computes the rest itself, each
   iteration once.  In turns: one loop; the inner one of two, both with their rests taken; one whose first iteration fails behind
   the fork; and one whose third has failed before it, and fails again in the child.  The child collects then, runs loops and forks again */
static int fork_fails; static loop *fork_outer, *fork_inner;
static void ends_well(const char *what, int k);
static void body_goes_on(loop *l, int i, pa_task *t) {
  if (i != 1) { atomic_fetch_add(&sign[l == fork_inner ? 3 : 2], 1); for (int64_t b = now_ns(); now_ns() - b < 500000; ) { *(int64_t *)pa_heap_raw(24) = i; poll(); } if (i == 3 && fork_fails == 50) { give(4); pa_x_raise_text(50, "offer_test: the third iteration fails\n"); } return; }
  if (l == fork_outer && fork_inner) { until(2, "the outer rest is not begun", 1); run_loop_as(fork_inner, 0); return; }
  until(fork_fails == 50 ? 4 : l == fork_inner ? 3 : 2, "the rest is not begun", 1); (void)t;
  if (!fork_fails) { pa68_gc_want(); __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE); for (int64_t b = now_ns(); now_ns() - b < 3000000; ) ; }   /* (a worker waits for this thread, to collect) */
  child = fork();
  if (child == 0) { name = "fork-taken, the child"; for (int j = 2; j <= l->n; j++) l->ran[j] = 0; if (fork_inner) for (int j = 2; j <= fork_outer->n; j++) fork_outer->ran[j] = 0; }
  if (fork_fails == 49) pa_x_raise_text(49, "offer_test: the first iteration fails behind a fork\n");
}
static void c_fork_taken(int w) {
  for (int k = 0; k < 12; k++) {
    if (k == 0) warm();
    clear(); child = -1; fork_fails = k % 4 == 2 ? 49 : k % 4 == 3 ? 50 : 0; fork_outer = new_loop(40, body_goes_on); fork_inner = k % 4 == 1 && w > 2 ? new_loop(30, body_goes_on) : NULL;
    int st = run_loop(fork_outer); if (st != fork_fails) die("the loop's status", st);
    if (!fork_fails) { whole(fork_outer); if (fork_inner) whole(fork_inner); }
    if (child == 0) {
      collect_now(); go_on = 0; for (int j = 1; j < 30; j++) { loop *l = new_loop(j, body_first); if (run_loop(l)) _exit(3); whole(l); }
      pid_t next = fork(); if (next == 0) _exit(0); if (next < 0 || waitpid(next, &st, 0) != next || st) _exit(4);
      _exit(0);
    }
    ends_well("the child of a fork, whose loop's rest others have, does not end", k);
  }
}
/* and what a worker published as its roots before: at the fork it runs, has stopped last in a task that is over, and has collected since, so
   that this task's record is freed (and written over: PA68_GC=poison).  The child's collections ask nothing of it */
static loop *stops_in;
static void body_over(loop *l, int i, pa_task *t) {
  (void)t;
  if (l == stops_in) { give(3); until(4, "the program's thread collects", 1); return; }
  if (i == 1) {
    until(3, "the worker's own loop is not begun", 1); collect_now(); give(4);
    pa_x_block_begin(); until(5, "the worker collects", 0); pa_x_block_end();
    child = fork(); if (child == 0) { name = "fork-over, the child"; for (int j = 2; j <= l->n; j++) l->ran[j] = 0; }
    give(6); return;
  }
  if (child == 0) return;
  run_loop_as(stops_in, 0); collect_now(); give(5); until(6, "the program forks", 0);
}
static void ends_with(pid_t kid, int due, const char *what, int k) {   /* the child: within the limit, with that status */
  int s = 0; pid_t p; for (int64_t e = now_ns(); (p = waitpid(kid, &s, WNOHANG)) == 0; ) { sched_yield(); if (now_ns() - e > LIMIT) { kill(kid, SIGKILL); waitpid(kid, &s, 0); die(what, k); } }
  if (p != kid || !WIFEXITED(s) || WEXITSTATUS(s) != due) die("the child's status", s);
}
static void ends_well(const char *what, int k) { ends_with(child, 0, what, k); }
static void c_fork_over(int w) {
  (void)w; warm();
  for (int k = 0; k < 6; k++) {
    clear(); child = -1; stops_in = new_loop(1, body_over); loop *l = new_loop(2, body_over); if (run_loop(l)) die("the loop failed", pa_status); whole(l);
    if (child == 0) { for (int j = 0; j < 3; j++) { collect_now(); loop *n = new_loop(20, body_nothing); run_loop(n); whole(n); } _exit(0); }
    ends_well("the child of a fork, which collects, does not end", k);
  }
}
/* and a fork in a call marked BLOCKING, while a future collects without a pause: the thread that forks is not waited for, so it may not hold what a
   collection takes */
static void collects(pa_fut *t) { while (!given(5)) { collect_now(); give(4); } int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void c_fork_call(int w) {
  (void)w; warm(); char *ds = pa_ds_top; pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f); *f = pa_x_async(collects, NULL, NULL, 0, 5); until(4, "a future collects elsewhere", 1);
  for (int k = 0; k < 300; k++) {
    pa_x_block_begin(); pthread_t th; int held = k % 30 == 0;   /* (every thirtieth fork in the middle of a collection, which goes on once the fork waits) */
    if (held) { atomic_store(&sign[HELD + COLLECTS], 0); atomic_store(&sign[8], 0); atomic_store(&sign[6], 0); hold(COLLECTS, 8, "a collection, held until the fork waits"); until(HELD + COLLECTS, "a collection runs", 0); pthread_create(&th, NULL, lets_it_decide, NULL); give(6); }
    child = fork(); if (child != 0 && held) pthread_join(th, NULL); pa_x_block_end();
    if (child == 0) { collect_now(); loop *n = new_loop(20, body_nothing); run_loop(n); whole(n); _exit(0); }   /* (the child goes on: nothing of the worker's is there) */
    ends_well("the child of a fork in a call does not end", k);
  }
  give(5); pa_x_await(*f, 6); pa_ds_top = ds;
}
/* and both at once: the program's thread forks in a call marked BLOCKING while one worker wants to collect and waits for another: 0 that forks in an iteration; 1 that
   waits, in an iteration that does not poll, for what the first does behind its fork.  The first waits for neither */
static int waits_for_it;
static void body_both(loop *l, int i, pa_task *t) {
  (void)l; (void)t;
  if (i != 1) { give(2); until(3, "the first iteration goes on", 0); pa68_gc_want(); __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE); give(4); poll(); return; }
  until(2, "the rest is not begun", 0); give(3); until(5, "the program's thread is about to fork", 0); for (int64_t b = now_ns(); now_ns() - b < 20000000; ) sched_yield();
  if (waits_for_it) { until(6, "the program's thread does not come behind its fork", 0); return; }
  pid_t kid = fork(); if (kid == 0) _exit(0);
  ends_with(kid, 0, "the child that a worker made does not end", 0);
}
static void both(pa_fut *t) { loop *l = new_loop(2, body_both); run_loop_as(l, 0); whole(l); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void c_fork_both(int w) {
  (void)w; warm();
  for (int k = 0; k < 8; k++) {
    clear(); waits_for_it = k % 2; char *ds = pa_ds_top; pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f); *f = pa_x_async(both, NULL, NULL, 0, 5);
    pa_x_block_begin(); until(4, "a worker wants to collect", 0); for (int64_t b = now_ns(); now_ns() - b < 5000000; ) sched_yield();
    give(5); child = fork(); give(6); pa_x_block_end();
    if (child == 0) { collect_now(); loop *n = new_loop(20, body_nothing); run_loop(n); whole(n); _exit(0); }
    ends_well("the child of a fork beside a worker's does not end", k); pa_x_await(*f, 6); pa_ds_top = ds;
  }
}
/* a child ends where it would wait for a thread that it has not (status 70): 0 a worker's, which goes on with its iteration, with a loop inside it and with polls that
   want a collection, and has nothing behind its task; 1 the program's own, in a loop that its creator has cut, with a chunk elsewhere */
static pthread_t programs;
static void body_ends(loop *l, int i, pa_task *t) {
  int mine = pthread_equal(pthread_self(), programs); (void)l; (void)t;
  if (fork_fails == 0 ? !mine && child < 0 : mine && i > 1 && child < 0) {
    if (fork_fails) until(2, "nobody else has a chunk", 1);
    child = fork();
    if (child == 0 && !fork_fails) {
      name = "fork-ends, a worker's child"; pa68_gc_want(); __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE); for (int j = 0; j < 100; j++) { *(int64_t *)pa_heap_raw(24) = j; poll(); }
      loop *n = new_loop(30, body_late); run_loop_as(n, 0); whole(n);
    }
    give(3); return;
  }
  if (fork_fails == 0 ? i == 1 : !mine) { give(2); until(3, "the fork has not come", 1); return; }
  if (fork_fails) for (int64_t b = now_ns(); now_ns() - b < 1000000; ) poll();
}
static void c_fork_ends(int w) {
  (void)w; warm(); programs = pthread_self();
  for (int k = 0; k < 8; k++) {
    clear(); child = -1; fork_fails = k % 2; loop *l = new_loop(fork_fails ? 40 : 4, body_ends); if (run_loop(l)) die("the loop failed", pa_status);
    if (child == 0) die("a child came to the end of a loop that a thread it has not had a part of", k);
    whole(l); ends_with(child, 70, "a child that waits for a thread that is not there does not end", k);
  }
}
/* and beside workers that take what the program's thread queues as fast as they can: its child finds no queue locked, and none in the middle of a change.  It ends with the
   units it has, or where it needs one of theirs */
static void unit_small(pa_task *t) { *(int64_t *)t->value = t->index; }
static void c_fork_queue(int w) {
  enum { UNITS = 400 }; static int64_t v[UNITS + 1]; (void)w; warm();
  for (int k = 0; k < 100; k++) {
    child = -1; pa_group *g = pa_x_group_begin("DPAR", 9, UNITS);
    for (int i = 1; i <= UNITS; i++) {
      if (i == 1 && k % 10 == 0) {   /* beside a worker that has the queue's lock, a unit just taken, and goes on once the fork waits (the queue is empty before) */
        atomic_store(&sign[HELD + TAKES], 0); atomic_store(&sign[8], 0); atomic_store(&sign[6], 0); hold(TAKES, 8, "a worker takes a unit, held until the fork waits");
        pa_x_spawn(g, unit_small, NULL, NULL, i, &v[i], 9); until(HELD + TAKES, "a worker takes the unit", 0);
        pthread_t th; pthread_create(&th, NULL, lets_it_decide, NULL); give(6); child = fork(); if (child != 0) pthread_join(th, NULL);
        continue;
      }
      if (i == 100 + 2 * k && k % 10) child = fork();
      pa_x_spawn(g, unit_small, NULL, NULL, i, &v[i], 9);
    }
    pa_x_group_join(g); if (child == 0) _exit(70);
    for (int i = 1; i <= UNITS; i++) if (v[i] != i) die("a unit's value is not its own", i);
    ends_with(child, 70, "the child of a fork beside busy queues does not end", k);
  }
}
/* and before the program's first loop, with a worker at work in a future that asks for nothing: the child's collections do not wait for it */
static void at_work(pa_fut *t) { give(4); until(5, "the future is told to end", 0); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void c_fork_first(int w) {
  (void)w; char *ds = pa_ds_top; pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f); *f = pa_x_async(at_work, NULL, NULL, 0, 5); until(4, "a future runs elsewhere", 1);
  child = fork();
  if (child == 0) { for (int k = 0; k < 3; k++) { collect_now(); loop *n = new_loop(20, body_nothing); run_loop(n); whole(n); } _exit(0); }
  ends_well("the child of a fork before the first loop does not end", 0); give(5); pa_x_await(*f, 6); pa_ds_top = ds;
}
/* and beside workers that sleep, at an await and at a join, idle ones, and one that has queued futures: the child has none of it in its pool's tables, nor (in turns)
   anything of what is written into every table and count as the child begins.  What the workers slept with is freed there, and used again (blocks full of ones, and
   futures with loops: a push below a future asks who sleeps at an await of it) */
static void at_await(pa_fut *t) { pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h); *h = pa_x_async(at_work, NULL, NULL, 0, 5); until(4, "the awaited future runs elsewhere", 1); give(10); pa_x_await(*h, 6); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void waits_there(pa_task *t) { if (t->index == 1) until(12, "the second unit is not begun", 1); else { give(12); until(5, "the unit is told to end", 1); } }
static void at_join(pa_fut *t) { int64_t r[1]; pa_group *g = pa_x_group_begin("DPAR", 7, 2); for (int i = 1; i <= 2; i++) pa_x_spawn(g, waits_there, NULL, NULL, i, r, 7); pa_x_group_join(g); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void small(pa_fut *t) { int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void has_queued(pa_fut *t) { char *ds = pa_ds_top; pa_fut **h = (pa_fut **)pa_ds_alloc(64 * sizeof *h); for (int k = 0; k < 64; k++) h[k] = pa_x_async(small, NULL, NULL, 0, 8); give(11); until(5, "the future is told to end", 1); for (int k = 0; k < 64; k++) pa_x_await(h[k], 9); pa_ds_top = ds; int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void with_loop(pa_fut *t) { loop *l = new_loop(6, body_late); run_loop_as(l, 0); whole(l); int64_t *v = (int64_t *)pa_heap_raw(8); *v = 1; t->value = v; }
static void c_fork_asleep(int w) {
  int64_t is = 0, asleep = (int64_t)0xf << 8 | (int64_t)3 << 24;   /* (the bits of pa_x_test_tables: waits_on, sleeping, sleeping_on, await_of; nsleepers, nawaiting) */
  for (int k = 0; k < 4; k++) {
    clear(); child = -1; char *ds = pa_ds_top; pa_fut **f = (pa_fut **)pa_ds_alloc(3 * sizeof *f); f[1] = f[2] = NULL;
    f[0] = pa_x_async(at_await, NULL, NULL, 0, 5); until(10, "a future awaits another", 1); f[1] = pa_x_async(at_join, NULL, NULL, 0, 5); until(12, "a future has units", 1); f[2] = pa_x_async(has_queued, NULL, NULL, 0, 5); until(11, "a future has queued others", 1);
    for (int64_t e = now_ns(); ((is = pa_x_test_tables(w)) & asleep) != asleep && now_ns() - e < LIMIT; ) sched_yield();
    if ((is & asleep) != asleep) die("nobody sleeps beside the fork", (long)is);
    dirty = k % 2 ? w : 0; child = fork();
    if (child == 0) {
      name = "fork-asleep, the child"; if ((is = pa_x_test_tables(w))) die("a table of the pool holds something of the parent's workers", (long)is);
      f[0] = f[1] = f[2] = NULL; char *own = pa_ds_top;
      for (int r = 0; r < 6; r++) {
        collect_now(); void **keep = (void **)pa_ds_alloc(64 * sizeof *keep); memset(keep, 0, 64 * sizeof *keep);
        for (int i = 0; i < 64; i++) { if (i % 3) memset(keep[i] = pa_heap_raw(sizeof(pa_task)), 1, sizeof(pa_task)); else pa_x_await((pa_fut *)(keep[i] = pa_x_async(i % 2 ? with_loop : small, NULL, NULL, 0, 9)), 9); }
        for (int i = 0; i < 64; i++) if (i % 3) for (size_t b = 0; b < sizeof(pa_task); b++) if (((char *)keep[i])[b] != 1) die("a block of the program's is written over", (long)b);
        pa_ds_top = own;
      }
      _exit(0);
    }
    ends_well("the child of a fork beside sleeping workers does not end", k); give(5); for (int i = 0; i < 3; i++) pa_x_await(f[i], 6); pa_ds_top = ds;
  }
}
/* and before the workers are there: the child is the program, with a taker and workers of its own */
static void c_fork_early(int w) {
  (void)w; run_loop(new_loop(2, body_nothing)); child = fork();
  if (child == 0) name = "fork-early, the child";
  for (int k = 0; k < 4; k++) { clear(); go_on = 2; loop *l = new_loop(4, body_first); if (run_loop(l)) die("the loop failed", pa_status); beside(l); }
  if (child == 0) _exit(0);
  ends_well("the child of a fork before the workers were there does not end", 0);
}
/* p. signals are the program's: the taker holds all of them back; the workers that it makes hold back what the program's thread does at that
   moment (not when the taker was made), as those that the program's thread makes itself */
static uint64_t held_back(const char *task) {
  char path[80], text[4096]; snprintf(path, sizeof path, "/proc/self/task/%s/status", task); FILE *f = fopen(path, "r"); if (!f) return 0;   /* (the thread is over) */
  size_t n = fread(text, 1, sizeof text - 1, f); fclose(f); text[n] = 0; char *at = strstr(text, "\nSigBlk:"); return !at ? 0 : strtoull(at + 8, NULL, 16);
}
static void *sends(void *p) { sigset_t all; sigfillset(&all); pthread_sigmask(SIG_SETMASK, &all, NULL); (void)p; for (int64_t b = now_ns(); now_ns() - b < 10000000; ) sched_yield(); kill(getpid(), SIGUSR1); return NULL; }
static void comes_to_me(const char *when) { sigset_t s; sigemptyset(&s); sigaddset(&s, SIGUSR1); struct timespec t = { 5, 0 }; pthread_t th; pthread_create(&th, NULL, sends, NULL); if (sigtimedwait(&s, NULL, &t) != SIGUSR1) die(when, errno); pthread_join(th, NULL); }
/* each worker holds back what the program's thread does, and the taker everything (all: so does the program) */
static void masks_are(int w, int everything) {
  int all = 0, same = 0, other = 0, t = everything ? 0 : 1;
  char me[32]; snprintf(me, sizeof me, "%d", (int)getpid()); uint64_t mine = held_back(me);
  for (int64_t e = now_ns(); now_ns() - e < LIMIT && (same != w - t || all != t || other != 0); ) {   /* (a worker sets its mask as it begins; a thread that is over stands in /proc for a moment) */
    all = same = other = 0; DIR *d = opendir("/proc/self/task"); struct dirent *x;
    while ((x = readdir(d))) if (x->d_name[0] != '.' && strcmp(x->d_name, me) != 0) { uint64_t m = held_back(x->d_name); if (m == mine) same++; else if (m & (1u << (SIGUSR2 - 1)) && m & (1u << (SIGTERM - 1))) all++; else other++; }
    closedir(d);
  }
  if (same != w - t || all != t || other != 0) die("the threads' signals: a hundred for each worker that holds back what the program's thread does, ten for each that holds back all", 100 * same + 10 * all + other);
}
static void c_signals(int w) {
  sigset_t s; sigemptyset(&s); sigaddset(&s, SIGUSR2); pthread_sigmask(SIG_BLOCK, &s, NULL);
  run_loop(new_loop(2, body_nothing));   /* (the taker is there, no worker is) */
  pthread_sigmask(SIG_UNBLOCK, &s, NULL); sigemptyset(&s); sigaddset(&s, SIGUSR1); pthread_sigmask(SIG_BLOCK, &s, NULL);
  comes_to_me("a signal held back did not come to the thread that waits, with the taker there");
  go_on = 2; loop *l = new_loop(4, body_first); if (run_loop(l)) die("the loop failed", pa_status); beside(l);   /* (the taker has made the workers) */
  comes_to_me("a signal held back did not come to the thread that waits, with workers there that the taker made");
  masks_are(w, 0);
}
/* and what the program's thread holds back in the middle of an iteration is not the program's choice.  The C library holds everything back, its own two signals too,
   while it starts a program; and a handler what it is for: the workers are made meanwhile, and have the program's */
static uint64_t was_held;
static void body_library(loop *l, int i, pa_task *t) {
  (void)l; (void)t; if (i != 1) { give(2); return; }
  uint64_t all = ~(uint64_t)0; syscall(SYS_rt_sigprocmask, SIG_SETMASK, &all, &was_held, 8); until(2, "the second iteration is not begun beside the library", 0); syscall(SYS_rt_sigprocmask, SIG_SETMASK, &was_held, NULL, 8);
}
static void c_masks_library(int w) { run_loop(new_loop(2, body_nothing)); clear(); loop *l = new_loop(4, body_library); if (run_loop(l)) die("the loop failed", pa_status); beside(l); masks_are(w, 0); }
static void handles(int sig) { (void)sig; for (int64_t e = now_ns(); !given(2); ) if (now_ns() - e > LIMIT) _exit(97); }
static void body_handler(loop *l, int i, pa_task *t) { (void)l; (void)t; if (i != 1) give(2); else raise(SIGUSR1); }
static void c_masks_handler(int w) {
  struct sigaction sa; memset(&sa, 0, sizeof sa); sa.sa_handler = handles; sigemptyset(&sa.sa_mask); sigaddset(&sa.sa_mask, SIGTERM); sigaction(SIGUSR1, &sa, NULL);
  run_loop(new_loop(2, body_nothing)); clear(); loop *l = new_loop(4, body_handler); if (run_loop(l)) die("the loop failed", pa_status); beside(l); masks_are(w, 0);
}
/* a program that changes what it holds back before each of many short loops, and before the long one that follows at once: the workers have the last.  And one of very
   many short loops asks the system seldom: a thousand times at once, and every 20 us from then on */
static void c_masks_changed(int w) {
  enum { SHORT = 200 }; static loop *q[SHORT]; for (int k = 0; k < SHORT; k++) q[k] = new_loop(2, body_nothing);
  sigset_t s[3]; sigemptyset(&s[0]); s[1] = s[0]; sigaddset(&s[1], SIGUSR1); s[2] = s[0]; sigaddset(&s[2], SIGALRM); sigaddset(&s[2], SIGCHLD);
  loop *l = new_loop(4, body_first); clear(); go_on = 2; for (int k = 0; k < SHORT; k++) { pthread_sigmask(SIG_SETMASK, &s[k % 2], NULL); run_loop(q[k]); }
  pthread_sigmask(SIG_SETMASK, &s[2], NULL); if (run_loop(l)) die("the loop failed", pa_status); beside(l); masks_are(w, 0);
}
static void c_masks_seldom(int w) {
  enum { MANY = 20000 }; (void)w; loop *l = new_loop(2, body_nothing); int64_t b = now_ns(); for (int k = 0; k < MANY; k++) { l->joined = 0; l->ran[1] = l->ran[2] = 0; run_loop(l); }
  long most = 1000 + (now_ns() - b) / 20000 + 2; if (atomic_load(&comes[NOTED]) > most) die("the system is asked too often what the program holds back", atomic_load(&comes[NOTED])); if (atomic_load(&comes[NOTED]) < 1000) die("the system is not asked", atomic_load(&comes[NOTED]));
}
/* a program that holds back everything: its workers do */
static void c_masks_all(int w) {
  run_loop(new_loop(2, body_nothing)); clear(); sigset_t all; sigfillset(&all); pthread_sigmask(SIG_SETMASK, &all, NULL);
  go_on = 2; loop *l = new_loop(4, body_first); if (run_loop(l)) die("the loop failed", pa_status); beside(l); masks_are(w, 1);
}
/* and one that holds back the signals of faults, which come while it computes, and asks for them later: they wait for it */
static void c_masks_faults(int w) {
  static const int of[] = { SIGTRAP, SIGFPE, SIGBUS, SIGSEGV, SIGILL, SIGSYS }; sigset_t s; sigemptyset(&s); for (int k = 0; k < 6; k++) sigaddset(&s, of[k]); pthread_sigmask(SIG_BLOCK, &s, NULL); (void)w;
  run_loop(new_loop(2, body_nothing));
  for (int n = 0; n < 2; n++) {
    for (int k = 0; k < 6; k++) kill(getpid(), of[k]);
    for (int64_t b = now_ns(); now_ns() - b < 5000000; ) ;
    struct timespec t = { 5, 0 }; for (int k = 0; k < 6; k++) if (sigtimedwait(&s, NULL, &t) < 0) die("a fault's signal that the program holds back did not wait for it", n);
    if (n == 0) { clear(); go_on = 2; loop *l = new_loop(4, body_first); if (run_loop(l)) die("the loop failed", pa_status); beside(l); }   /* (the taker has made the workers) */
  }
}
/* and the workers have the processors, the way of scheduling and the rounding that the program's thread has where its loop begins: not when the taker was made, and not what an iteration has
   otherwise for its own time, as a C function that pins its thread */
static struct { int cpus, nice, how, upward, csr, slack; } mine_is, is_of[9]; static cpu_set_t few;
static void ask_thread(int k) {
  cpu_set_t c; sched_getaffinity(0, sizeof c, &c); is_of[k].cpus = CPU_COUNT(&c); is_of[k].nice = getpriority(PRIO_PROCESS, 0); is_of[k].how = sched_getscheduler(0); is_of[k].upward = fegetround() == FE_UPWARD; is_of[k].csr = (int)__builtin_ia32_stmxcsr() & ~0x3f; is_of[k].slack = prctl(PR_GET_TIMERSLACK);
}
static void body_otherwise(loop *l, int i, pa_task *t) {
  (void)l; (void)t; if (i != 1) { give(2); return; }
  cpu_set_t one; struct sched_param p = { 0 }; CPU_ZERO(&one); for (int k = 0; k < CPU_SETSIZE && CPU_COUNT(&one) < 1; k++) if (CPU_ISSET(k, &few)) CPU_SET(k, &one);
  sched_setaffinity(0, sizeof one, &one); sched_setscheduler(0, SCHED_BATCH, &p); fesetround(FE_DOWNWARD); until(2, "the second iteration is not begun beside the first", 0);
  sched_setaffinity(0, sizeof few, &few); sched_setscheduler(0, SCHED_OTHER, &p); fesetround(FE_UPWARD);
}
static void body_asks(loop *l, int i, pa_task *t) { body_meet(l, i, t); ask_thread(i); }
static void c_like_program(int w) {
  run_loop(new_loop(2, body_nothing)); clear();
  cpu_set_t c; sched_getaffinity(0, sizeof c, &c); CPU_ZERO(&few); for (int k = 0, n = 0; k < CPU_SETSIZE && n < 3; k++) if (CPU_ISSET(k, &c)) { CPU_SET(k, &few); n++; }
  sched_setaffinity(0, sizeof few, &few); setpriority(PRIO_PROCESS, 0, 3); fesetround(FE_UPWARD); ask_thread(0); mine_is = is_of[0];
  loop *l = new_loop(4, body_otherwise); if (run_loop(l)) die("the loop failed", pa_status); beside(l);   /* (the taker has made the workers) */
  meeting = w; l = new_loop(w, body_asks); if (run_loop(l)) die("the loop failed", pa_status); whole(l); fesetround(FE_TONEAREST);
  for (int k = 1; k <= w; k++) if (is_of[k].cpus != mine_is.cpus || is_of[k].nice != mine_is.nice || is_of[k].how != mine_is.how || is_of[k].upward != 1 || is_of[k].csr != mine_is.csr || is_of[k].slack != mine_is.slack)
    die("a worker is not as the program's thread: how late a sleep may end, way of scheduling, processors, priority, rounding upward", 1000000000L * (is_of[k].slack / 1000) + 10000000L * is_of[k].how + 10000 * is_of[k].cpus + 100 * is_of[k].nice + is_of[k].upward);
}
/* q. a program whose one other thread is the taker allocates as one of one thread again from a collection on that comes with nothing offered, until its next
   loop; not from one inside a loop, and not once there are workers */
extern int pa_x_test_many(void);
static void *lets_it_make(void *p) { (void)p; until(7, "a collection is due", 0); for (int64_t b = now_ns(); now_ns() - b < 20000000; ) sched_yield(); give(9); return NULL; }
static int many_inside;
static void body_many(loop *l, int i, pa_task *t) { (void)t; if (i == 1) collect_now(); many_inside += pa_x_test_many(); (void)l; for (int k = 0; k < 100; k++) *(int64_t *)pa_heap_raw(24) = k; }
static void c_alone(int w) {
  (void)w;
  if (pa_x_test_many()) die("a program that has had no loop is one of many threads", 0);
  for (int k = 0; k < 50; k++) {
    many_inside = 0; if (run_loop(new_loop(3, body_many))) die("the loop failed", pa_status);
    if (many_inside != 3) die("an iteration ran with the allocator in its mode for one thread, and something offered", many_inside);
    if (!pa_x_test_many()) die("a loop's end is no collection", 0);
    collect_now(); if (pa_x_test_many()) die("behind a collection with nothing offered the program is still one of many threads", k);
    for (int j = 0; j < 1000; j++) *(int64_t *)pa_heap_raw(24) = j;
  }
  clear(); hold(MAKING, 9, "the taker, held before it makes the workers"); go_on = HELD + MAKING; loop *l = new_loop(4, body_first); if (run_loop(l)) die("the loop failed", pa_status);
  pthread_t th; pthread_create(&th, NULL, lets_it_make, NULL); give(7);   /* (the collection waits for the taker, which is counted in) */
  collect_now(); if (!pa_x_test_many()) die("a program whose workers are about to be made is one of one thread", 0);
  pthread_join(th, NULL); settle(); clear(); go_on = 2; l = new_loop(4, body_first); if (run_loop(l)) die("the loop failed", pa_status); beside(l);
  collect_now(); if (!pa_x_test_many()) die("a program with workers is one of one thread", 0);
}
static void refuse_membarrier(int all_threads) {
  struct sock_filter f[] = { BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)), BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_membarrier, 0, 1),
                             BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | ENOSYS), BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW) };
  struct sock_fprog p = { 4, f };
  if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0 || syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, all_threads ? SECCOMP_FILTER_FLAG_TSYNC : 0, &p) != 0) die("the filter is refused", errno);
}
static void c_none(int w) { (void)w; go_on = 0; for (int k = 1; k < 40; k++) { loop *l = new_loop(k, body_first); if (run_loop(l)) die("the loop failed", pa_status); whole(l); } }

typedef struct { const char *name; void (*run)(int); int late_us, chunk_us, without; const char *workers; } a_case;   /* without: 1 the system has no membarrier, 2 it gives no thread */
static const a_case cases[] = {   /* late_us: PA68_LATE_NS / 1000; chunk_us 0: as it is; else so long that a creator never cuts its loop itself */
  { "meet", c_meet, 50, 0, 0, "2 3 4 16 128" }, { "meet-without-membarrier", c_meet, 50, 0, 1, "4 16" }, { "chunk", c_chunk, 50, 0, 0, "4" },
  { "worker-first", c_worker_first, 50, 1000000000, 0, "2 4" }, { "taker-first", c_taker_first, 50, 0, 0, "2 4 16" },
  { "at-once", c_at_once, 50, 1000000000, 0, "2 4 128" }, { "at-once-without-membarrier", c_at_once, 50, 1000000000, 1, "4" },
  { "another", c_another, 300000, 1000000000, 0, "2 4" }, { "fails", c_fails, 50, 0, 0, "2 4 16" }, { "cancelled", c_cancelled, 50, 0, 0, "3 4 16" },
  { "sleep", c_sleep, 50, 0, 0, "2 4" }, { "steady", c_steady, 50, 0, 0, "4" }, { "collect", c_collect, 50, 1000000000, 0, "3 4 16" }, { "order", c_order, 50, 0, 0, "3" }, { "turns", c_turns, 50, 0, 0, "2" }, { "queue", c_queue, 50, 0, 0, "1" }, { "under", c_under, 1000000, 0, 0, "3" }, { "reuse", c_reuse, 50, 1000000000, 0, "4" }, { "parts", c_parts, 50, 1000000000, 0, "5" }, { "hungry", c_hungry, 50, 0, 0, "2" },
  { "device", c_device, 50, 0, 0, "4 16" }, { "nested", c_nested, 50, 0, 0, "3 4 16" }, { "fast", c_fast, 0, 0, 0, "2 4 16" }, { "fast-without-membarrier", c_fast, 0, 0, 1, "4" },
  { "no-thread", c_none, 50, 0, 2, "4" },
  { "refused-first", c_refused_first, 50, 0, 0, "4" }, { "refused-between", c_refused_between, 50, 0, 0, "2 4" }, { "refused-beside", c_refused_beside, 50, 1000000000, 0, "2 4" },
  { "refused-waiting", c_refused_waiting, 50, 1000000000, 0, "2 4" }, { "refused-sleep", c_refused_sleep, 50, 0, 0, "4" },
  { "fork", c_fork, 300000, 1000000000, 0, "2 4" }, { "fork-taken", c_fork_taken, 50, 0, 0, "2 3 4 16" }, { "fork-over", c_fork_over, 50, 0, 0, "2" }, { "fork-call", c_fork_call, 50, 0, 0, "2 4" }, { "fork-both", c_fork_both, 50, 1000000000, 0, "3 16" }, { "fork-ends", c_fork_ends, 50, 0, 0, "2 4 16" }, { "fork-queue", c_fork_queue, 50, 0, 0, "4 16" }, { "fork-first", c_fork_first, 50, 0, 0, "2 8" }, { "fork-asleep", c_fork_asleep, 50, 0, 0, "8 16" }, { "fork-early", c_fork_early, 50, 0, 0, "2 4" }, { "signals", c_signals, 50, 0, 0, "4" }, { "masks-library", c_masks_library, 50, 0, 0, "2 4" }, { "masks-handler", c_masks_handler, 50, 0, 0, "2 4" }, { "masks-changed", c_masks_changed, 50, 0, 0, "2 4" }, { "masks-seldom", c_masks_seldom, 1000000, 1000000000, 0, "4" }, { "masks-all", c_masks_all, 50, 0, 0, "2 4" }, { "masks-faults", c_masks_faults, 50, 0, 0, "4" }, { "like-program", c_like_program, 50, 0, 0, "2 4" }, { "alone", c_alone, 100000, 1000000000, 0, "4" },
};
static pid_t start_case(const a_case *c, int w) {
  fflush(stdout); pid_t p = fork();
  if (p != 0) return p;
  char b[64]; name = c->name; alarm(120);
  snprintf(b, sizeof b, "%d", w); setenv("PA68_WORKERS", b, 1);
  if (c->late_us) snprintf(b, sizeof b, "%d000", c->late_us); else strcpy(b, "1"); setenv("PA68_LATE_NS", b, 1);
  if (c->chunk_us) { snprintf(b, sizeof b, "%d000", c->chunk_us); setenv("PA68_CHUNK_NS", b, 1); } else unsetenv("PA68_CHUNK_NS");
  unsetenv("PA68_MEASURE_NS"); unsetenv("PA68_REACH_NS"); setenv("PA68_GC", "poison", 1);
  if (c->without == 1) refuse_membarrier(0);
  if (c->without == 2) { struct rlimit r = { 1, 1 }; setrlimit(RLIMIT_NPROC, &r); }
  pa_init(); pa_pos_hook = hook_pos; pa_x_session_begin();
  if (!freopen("/dev/null", "w", stderr)) _exit(98);   /* the failures' texts */
  c->run(w); fflush(stdout); _exit(0);
}
static int ended(const a_case *c, int w, int st) {
  if (WIFEXITED(st) && WEXITSTATUS(st) == 0) { printf("offer_test: %s, %d workers: held\n", c->name, w); return 0; }
  if (WIFSIGNALED(st)) printf("OFFER TEST FAIL %s, %d workers: ended by signal %d%s\n", c->name, w, WTERMSIG(st), WTERMSIG(st) == SIGALRM ? " (it hung)" : "");
  else printf("OFFER TEST FAIL %s, %d workers: status %d\n", c->name, w, WEXITSTATUS(st));
  return 1;
}
int main(int argc, char **argv) {
  struct { pid_t p; const a_case *c; int w; } run[8]; int running = 0, bad = 0, at_once = getenv("OFFER_JOBS") ? atoi(getenv("OFFER_JOBS")) : 4;   /* (the cases wait more than they compute) */
  if (at_once < 1 || at_once > 8) at_once = 1;
  for (size_t k = 0; k <= sizeof cases / sizeof *cases; k++) {
    int last = k == sizeof cases / sizeof *cases, wanted = !last && argc < 2; for (int i = 1; i < argc; i++) wanted |= !last && strcmp(argv[i], cases[k].name) == 0;
    for (const char *p = wanted ? cases[k].workers : ""; *p || (last && running > 0); ) {
      if (*p && running < at_once) { char *e; int w = (int)strtol(p, &e, 10); p = *e ? e + 1 : e; run[running].p = start_case(&cases[k], w); run[running].c = &cases[k]; run[running++].w = w; continue; }
      int st, j = 0; pid_t p1 = waitpid(-1, &st, 0); while (j < running && run[j].p != p1) j++;
      if (j < running) { bad += ended(run[j].c, run[j].w, st); run[j] = run[--running]; }
    }
  }
  printf(bad ? "offer_test: %d cases failed\n" : "offer_test ok\n", bad);
  return bad != 0;
}
