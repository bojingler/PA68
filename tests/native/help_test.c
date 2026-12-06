/* help_test.c - (X177f) the pool's helped computation (rt/c/pa68par.c: pa_x_help_claim, pa_x_help_run, pa_x_help_drop;
   the long copy is its other client) driven as the layer of devices drives it, from the main thread and from futures:

   1. every slab is done once, whatever the number of helpers asked for and come (0 to the pool's), the slabs' number
      and lengths; the run yields 1 + the helpers that came, never more than asked;
   2. a slab whose work refuses ends the taking: the run says so, no slab is done twice, and the slabs done are fewer than
      all where the refusing slab is the first of many long ones;
   3. one helped computation at a time: two futures that claim and run again and again are never inside a claimed run at
      the same time (a claim meanwhile is refused: -1), and a long copy beside a claim is done by its caller alone;
   4. a collection that is waiting for the caller when the caller calls its helpers: the helpers cannot come (they wait
      out the collection at their wake-up), they are revoked and not waited for, the run ends, and the collection runs
      when the caller's task has ended (with a caller that waits for every helper it called, both wait for ever: the
      time limit of the check);
   5. a collection asked for while helpers work: it runs only after the run has ended (the caller stays active, it never
      parks while a helper works); a collection that ran while a slab was being worked is the failure (the hook at the
      end of every collection, pa_x_vec_after_collection, sees it);
   6. a future that claims and runs again and again beside trees of DPAR groups that the main thread makes: the workers it
      calls are idle or looking for a task between the trees' tasks; every slab once, every leaf once, no wait for ever;
   7. (help_test ROUNDS looking) a worker still looking for a task behind the future it ran (its search made two seconds
      long by PA68_SEARCH_NS, so that it is looking, not asleep, when the main thread claims) is counted at the claim, called
      and comes: a pool that calls only sleeping workers lets the run end with the caller alone (coexec-check saw that only
      in its timing, and not always);
   8. (help_test ROUNDS swallow, five workers) a task pushed while a worker looking for a task is called: the worker that
      serves the helped computation is not counted as searching, so the push wakes an idle worker, which takes the task
      while the run goes on (the review of X177f, F1: a called worker that had seen the task queued served still counted
      as searching, every push meanwhile woke nobody, and the task waited for the run's end in up to 180 rounds of 300
      with two workers idle).  Each round: a kick that a worker runs (it looks for a task behind it), a claim, a run of
      40 slabs of half a millisecond with that worker called, and at the caller's first slab a producer future pushes a
      probe; a probe pushed during the run that begins only after the run's end, though a worker was idle, is counted,
      and the count must be 0;
   9. (help_test ROUNDS bound, five workers) the long copy, which is bound by memory: its caller and the workers that
      come are bound to chiplets while it runs.  A worker looking for a task that is called and finds a task before it
      comes runs that task unbound: it is bound where it comes (the review of X177f, F7: it was bound where it was
      called).  Each round as in 8, with a copy of 64 MiB in slabs of 1 MiB (two participants) where 8 has a run, and the
      probe pushed 8 microseconds behind the sign; a probe that began during the copy, more than 200 microseconds
      before its end, on fewer processors than the program may use, is counted, and the count must be 0 (a helper that
      leaves takes a task before its caller frees it: the end's 200 microseconds).  Not tried on a machine with one
      chiplet (the third-level caches of the processors the program may use).

   Usage: help_test ROUNDS [looking | swallow | bound]      environment: PA68_WORKERS (2 at least: one worker has no helpers to call; 4 and 5
   need 3, since the caller there is a future and the main thread is called by nobody).  Prints "help_test ok" at the
   end; make check-workers runs it at 2, 3, 4, 16 and 128 workers, "looking" at 2 and 4, "swallow" and "bound" at 5. */
#define _GNU_SOURCE
#define PA_PROGRAM
#include <stdio.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <string.h>
#include <time.h>
#include <pthread.h>
#include <sched.h>
#include "pa68rt.h"
#include "pa68vec.h"
static const char *pa_pos(int64_t node) { static __thread char b[32]; snprintf(b, sizeof b, "help:%lld", (long long)node); return b; }
extern void pa_x_collect(void);
static void die(const char *m, long v) { fprintf(stderr, "help_test: %s (%ld)\n", m, v); fflush(stderr); exit(1); }
static int64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }
static void spin_ns(int64_t ns) { int64_t until = now_ns() + ns; while (now_ns() < until) ; }
static void pause_ms(int ms) { struct timespec t = { ms / 1000, (long)(ms % 1000) * 1000000 }; nanosleep(&t, NULL); }
/* a claim with an idle worker to call: the workers of a task just ended look for work a while before they sleep */
static int claim_with_helpers(void) {
  for (int k = 0; k < 400; k++) { int c = pa_x_help_claim(); if (c < 0) die("a claim refused with nothing else under way", c); if (c > 0) return c; pa_x_help_drop(); pause_ms(5); }
  die("no worker idle in two seconds", 0); return 0;
}

/* the hook at the end of every collection: no slab may be in work then (5) */
static _Atomic int in_work, collections;
void pa_x_vec_after_collection(void) { atomic_fetch_add(&collections, 1); if (atomic_load(&in_work) > 0) die("a collection ran while a slab was being worked", atomic_load(&in_work)); }

enum { MAXS = 4096 };
static _Atomic int done[MAXS]; static _Atomic int64_t refuse_at = -1; static int64_t slab_ns = 2000;
static int count_work(void *ctx, int64_t i) {
  (void)ctx; atomic_fetch_add(&in_work, 1);
  if (i < 0 || i >= MAXS) die("a slab beyond the computation", (long)i);
  if (atomic_fetch_add(&done[i], 1) != 0) die("a slab done twice", (long)i);
  spin_ns(slab_ns);
  atomic_fetch_sub(&in_work, 1);
  return i != atomic_load(&refuse_at);
}
static void reset(int64_t n) { for (int64_t i = 0; i < n; i++) atomic_store(&done[i], 0); }
/* 1: every slab once */
static void check_once(int helpers, int64_t n, int64_t ns) {
  reset(n); slab_ns = ns; atomic_store(&refuse_at, -1);
  int c = pa_x_help_claim(), refused = 0;
  if (c < 0) die("a claim refused with nothing else under way", c);
  int took = pa_x_help_run(count_work, NULL, n, helpers < c ? helpers : c, &refused, 1);
  if (refused) die("a run refused with no slab refusing", 0);
  if (took < 1 || took > 1 + helpers) die("more participants than the helpers asked for", took);
  for (int64_t i = 0; i < n; i++) if (atomic_load(&done[i]) != 1) die("a slab not done", (long)i);
}
/* 2: a slab that refuses */
static void check_refuse(int helpers) {
  int64_t n = 2000; reset(n); slab_ns = 200000; atomic_store(&refuse_at, 0);
  int c = pa_x_help_claim(), refused = 0;
  if (c < 0) die("a claim refused with nothing else under way", c);
  (void)pa_x_help_run(count_work, NULL, n, helpers < c ? helpers : c, &refused, 1);
  int64_t k = 0; for (int64_t i = 0; i < n; i++) k += atomic_load(&done[i]);
  if (!refused) die("a refusing slab not reported", 0);
  if (atomic_load(&done[0]) != 1) die("the refusing slab not done", 0);
  if (k >= n) die("every slab done behind a refusal", (long)k);
  atomic_store(&refuse_at, -1);
}
/* 3: one at a time, from two futures */
static _Atomic int claims_refused, next_run = 1; static pthread_mutex_t m3 = PTHREAD_MUTEX_INITIALIZER; static long run_now; static int run_slabs, overlaps;
static int alone_work(void *ctx, int64_t i) { (void)ctx; (void)i; spin_ns(20000); return 1; }
static int claimed_work(void *ctx, int64_t i) {   /* no slab of another claimed run is in work beside this one */
  long id = (long)(intptr_t)ctx; (void)i;
  pthread_mutex_lock(&m3); if (run_slabs > 0 && run_now != id) overlaps++; run_now = id; run_slabs++; pthread_mutex_unlock(&m3);
  spin_ns(20000);
  pthread_mutex_lock(&m3); run_slabs--; pthread_mutex_unlock(&m3);
  return 1;
}
static void claimer(pa_fut *t) {
  for (int k = 0; k < 200; k++) {
    int c = pa_x_help_claim(), refused = 0;
    if (c < 0) { atomic_fetch_add(&claims_refused, 1); (void)pa_x_help_run(alone_work, NULL, 4, 0, &refused, 0); continue; }
    (void)pa_x_help_run(claimed_work, (void *)(intptr_t)atomic_fetch_add(&next_run, 1), 8, c, &refused, 1);
  }
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = 1; t->value = slot;
}
static void check_one_at_a_time(void) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(2 * sizeof *h);
  h[0] = pa_x_async(claimer, NULL, NULL, 0, 31); h[1] = pa_x_async(claimer, NULL, NULL, 0, 32);
  pa_x_await(h[0], 33); pa_x_await(h[1], 34);
  if (overlaps) die("two helped computations at once: slabs of two claimed runs in work together", overlaps);
  /* a long copy while a claim is held: by its caller alone (it must end, and copy) */
  int c = pa_x_help_claim(); if (c < 0) die("a claim refused with nothing else under way", c);
  size_t len = (size_t)32 << 20; char *x = malloc(len), *y = malloc(len);
  if (!x || !y) die("no storage", 0);
  for (size_t i = 0; i < len; i += 4096) x[i] = (char)(i >> 12);
  pa_x_long_copy(y, x, len);
  for (size_t i = 0; i < len; i += 4096) if (y[i] != (char)(i >> 12)) die("the long copy beside a claim did not copy", (long)i);
  pa_x_help_drop(); free(x); free(y);
  pa_ds_top = (char *)h;
}
/* 4: a collection waiting for the caller when it calls its helpers */
static _Atomic int c4_claimed, c4_collecting, c4_came = -1; static _Atomic int64_t c4_run_end;
static void caller4(pa_fut *t) {
  int c = claim_with_helpers();
  atomic_store(&c4_claimed, 1);
  while (!atomic_load(&c4_collecting)) spin_ns(1000);
  pause_ms(30);   /* (the main thread is in its collection's wait by now: it waits for this task's worker) */
  int refused = 0; reset(64); slab_ns = 100000;
  int took = pa_x_help_run(count_work, NULL, 64, c, &refused, 1);
  atomic_store(&c4_came, took - 1); atomic_store(&c4_run_end, now_ns());
  for (int64_t i = 0; i < 64; i++) if (atomic_load(&done[i]) != 1) die("a slab not done beside a collection", (long)i);
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = 4; t->value = slot;
}
static void check_collection_first(int nworkers) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
  int before = atomic_load(&collections);
  *h = pa_x_async(caller4, NULL, NULL, 0, 41);
  while (!atomic_load(&c4_claimed)) spin_ns(1000);
  atomic_store(&c4_collecting, 1);
  pa68_gc_want(); pa_x_collect();
  int64_t collected = now_ns();
  pa_x_await(*h, 42);
  if (atomic_load(&collections) == before) die("no collection ran", 0);
  if (atomic_load(&c4_came) != 0) die("a helper came while a collection waited for the caller", atomic_load(&c4_came));
  if (collected < atomic_load(&c4_run_end)) die("the collection ended before the run did", 0);
  (void)nworkers;
  pa_ds_top = (char *)h;
}
/* 5: a collection asked for while helpers work */
static _Atomic int c5_helpers_here, c5_go; static _Atomic uintptr_t c5_caller;
static int work5(void *ctx, int64_t i) {
  if ((uintptr_t)pthread_self() != atomic_load(&c5_caller)) atomic_store(&c5_helpers_here, 1);
  if (atomic_load(&c5_helpers_here) && !atomic_load(&c5_go)) { atomic_store(&c5_go, 1); }
  return count_work(ctx, i);
}
static _Atomic int64_t c5_run_end;
static void caller5(pa_fut *t) {
  atomic_store(&c5_caller, (uintptr_t)pthread_self());
  int c = claim_with_helpers();
  int refused = 0; reset(400); slab_ns = 500000;
  (void)pa_x_help_run(work5, NULL, 400, c, &refused, 1);
  atomic_store(&c5_run_end, now_ns());
  for (int64_t i = 0; i < 400; i++) if (atomic_load(&done[i]) != 1) die("a slab not done beside a collection asked for", (long)i);
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = 5; t->value = slot;
}
static void check_collection_during(void) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
  int before = atomic_load(&collections);
  *h = pa_x_async(caller5, NULL, NULL, 0, 51);
  int64_t until = now_ns() + 20000000000LL;
  while (!atomic_load(&c5_go) && now_ns() < until) spin_ns(1000);
  if (!atomic_load(&c5_go)) die("no helper came in twenty seconds", 0);
  pa68_gc_want(); pa_x_collect();
  int64_t collected = now_ns();
  pa_x_await(*h, 52);
  if (atomic_load(&collections) == before) die("no collection ran", 0);
  if (collected < atomic_load(&c5_run_end)) die("the collection ended before the run did", 0);
  pa_ds_top = (char *)h;
}
/* 6: helped computations again and again beside trees of DPAR groups: the workers that a helped computation calls are idle
   or looking for a task between the trees' tasks; every slab once, every leaf of every tree once, nothing waits for ever */
static _Atomic int64_t leaves6; static _Atomic int stop6; static _Atomic int done6[64];
static void tree6(int depth);
static void unit6(pa_task *t) { tree6((int)(intptr_t)t->args); *(int64_t *)t->value = 1; }
static void tree6(int depth) {
  if (depth == 0) { spin_ns(30000); atomic_fetch_add(&leaves6, 1); return; }
  int64_t results[2];   /* (in the creating task's frame, which lives until the join) */
  pa_group *g = pa_x_group_begin("DPAR", 61, 2);
  for (int i = 1; i <= 2; i++) pa_x_spawn(g, unit6, NULL, (void *)(intptr_t)(depth - 1), i, &results[i - 1], 61);
  pa_x_group_join(g);
}
static int work6(void *ctx, int64_t i) {
  (void)ctx; if (atomic_fetch_add(&done6[i], 1) != 0) die("a slab of a run beside the trees done twice", (long)i);
  spin_ns(5000); return 1;
}
static void helper6(pa_fut *t) {
  int64_t runs = 0, called = 0;
  while (!atomic_load(&stop6)) {
    for (int i = 0; i < 64; i++) atomic_store(&done6[i], 0);
    int c = pa_x_help_claim(), r = 0;
    (void)pa_x_help_run(work6, NULL, 64, c > 0 ? c : 0, &r, c >= 0);
    for (int i = 0; i < 64; i++) if (atomic_load(&done6[i]) != 1) die("a slab of a run beside the trees not done", i);
    runs++; called += c > 0;
  }
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = runs * 1000000 + called; t->value = slot;
}
static void check_beside_trees(void) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
  *h = pa_x_async(helper6, NULL, NULL, 0, 62);
  for (int k = 0; k < 10; k++) tree6(7);
  atomic_store(&stop6, 1);
  pa_x_await(*h, 63);
  if (atomic_load(&leaves6) != 10 * 128) die("a leaf of a tree lost beside the helped computations", (long)atomic_load(&leaves6));
  int64_t v = *(int64_t *)(*h)->value;
  if (v / 1000000 < 1) die("no helped computation ran beside the trees", 0);
  printf("help_test: beside the trees %lld helped computations, %lld of them with workers to call\n", (long long)(v / 1000000), (long long)(v % 1000000));
  pa_ds_top = (char *)h;
}
/* 7: a worker looking for a task (it ran the future just awaited and searches for PA68_SEARCH_NS) is called and comes */
static pthread_t ran7;
static void body7(pa_fut *t) { ran7 = pthread_self(); int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = 7; t->value = slot; }
static void check_looking(long rounds) {
  pthread_t me = pthread_self(); long on_worker = 0, called = 0, came = 0;
  for (long k = 0; k < rounds; k++) {
    pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
    *h = pa_x_async(body7, NULL, NULL, 0, 71);
    pause_ms(2);   /* (a worker takes it: the awaiter runs a future nobody has begun) */
    pa_x_await(*h, 72);
    pa_ds_top = (char *)h;
    if (pthread_equal(ran7, me)) { pause_ms(1); continue; }   /* (the main thread ran it itself: no worker behind a task of its own) */
    on_worker++;
    pause_ms(2);   /* (the worker has ended the task; its search lasts two seconds) */
    int c = pa_x_help_claim();
    if (c < 1) die("a worker looking for a task is not counted at the claim", c);
    int refused = 0; reset(64); slab_ns = 20000;
    int took = pa_x_help_run(count_work, NULL, 64, 1, &refused, 1);
    for (int64_t i = 0; i < 64; i++) if (atomic_load(&done[i]) != 1) die("a slab of a run with a looking worker not done once", (long)i);
    called++; came += took - 1;
  }
  if (2 * on_worker < rounds) die("the futures were run by the main thread", on_worker);
  if (4 * came < 3 * called) die("workers looking for a task were called and did not come", called - came);
  printf("help_test ok: %ld rounds, a worker looking for a task called %ld times, came %ld\n", rounds, called, came);
}
/* 8: a task pushed while a looking worker is called is taken by an idle worker during the run */
static pthread_t main8;
static _Atomic int go8, stop8, kicked8; static _Atomic int64_t pushed8, began8;
static void probe8(pa_fut *t) { atomic_store(&began8, now_ns()); int64_t *s = (int64_t *)pa_heap_raw(8); *s = 8; t->value = s; }
static void kick8(pa_fut *t) { atomic_store(&kicked8, 1); int64_t *s = (int64_t *)pa_heap_raw(8); *s = 8; t->value = s; }
static pa_fut **probes8; static _Atomic int nprobe8;
static void producer8(pa_fut *t) {
  for (;;) {
    while (!atomic_load(&go8) && !atomic_load(&stop8)) ;
    if (atomic_load(&stop8)) break;
    atomic_store(&go8, 0);
    atomic_store(&pushed8, now_ns());
    probes8[atomic_fetch_add(&nprobe8, 1)] = pa_x_async(probe8, NULL, NULL, 0, 82);
  }
  int64_t *s = (int64_t *)pa_heap_raw(8); *s = 0; t->value = s;
}
static int slab8(void *ctx, int64_t i) {
  (void)ctx;
  if (i == 0 && pthread_equal(pthread_self(), main8)) atomic_store(&go8, 1);
  spin_ns(500000); return 1;
}
static void check_swallow(long rounds, int nworkers) {
  if (nworkers < 4) die("swallow needs four workers at least (the caller, the called, the producer, one idle)", nworkers);
  main8 = pthread_self();
  probes8 = (pa_fut **)malloc((size_t)(rounds + 1) * sizeof *probes8);
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
  *h = pa_x_async(producer8, NULL, NULL, 0, 81);
  pause_ms(20);
  long during = 0, swallowed = 0, looked = 0;
  for (long k = 0; k < rounds; k++) {
    atomic_store(&kicked8, 0); atomic_store(&began8, 0); atomic_store(&pushed8, 0);
    pa_fut **kk = (pa_fut **)pa_ds_alloc(sizeof *kk);
    *kk = pa_x_async(kick8, NULL, NULL, 0, 83);
    int64_t until = now_ns() + 50000000; while (!atomic_load(&kicked8) && now_ns() < until) ;
    if (!atomic_load(&kicked8)) { pa_x_await(*kk, 84); pa_ds_top = (char *)kk; pause_ms(1); continue; }   /* (nobody took it) */
    spin_ns(3000);   /* (the kick's worker has ended it and looks for a task) */
    int c = pa_x_help_claim(), r = 0;
    if (c < 0) die("a claim refused with nothing else under way", c);
    looked += c > 0;
    (void)pa_x_help_run(slab8, NULL, 40, c > 0 ? 1 : 0, &r, 1);
    int64_t end = now_ns();
    pa_x_await(*kk, 84); pa_ds_top = (char *)kk;
    pause_ms(3);
    int64_t p = atomic_load(&pushed8), b = atomic_load(&began8);
    if (p && p < end) { during++; if (b > end) swallowed++; }
  }
  atomic_store(&stop8, 1);
  pa_x_await(*h, 85);
  for (int i = 0; i < atomic_load(&nprobe8); i++) pa_x_await(probes8[i], 86);
  pa_ds_top = (char *)h;
  if (during < rounds / 2) die("the probes were not pushed while the runs went on", during);
  if (swallowed) die("probes pushed during a run, with a worker idle, began only after the run's end", swallowed);
  printf("help_test ok: %ld rounds (%ld with a worker to call), %ld probes pushed during a run, none waited for its end\n", rounds, looked, during);
}
/* 9: a worker called to the long copy that finds a task first runs it unbound */
static _Atomic int go9, stop9, kicked9, cpus9; static _Atomic int64_t pushed9, began9;
static void probe9(pa_fut *t) {
  cpu_set_t c; atomic_store(&cpus9, sched_getaffinity(0, sizeof c, &c) == 0 ? CPU_COUNT(&c) : -1); atomic_store(&began9, now_ns());
  int64_t *s = (int64_t *)pa_heap_raw(8); *s = 9; t->value = s;
}
static void kick9(pa_fut *t) { atomic_store(&kicked9, 1); int64_t *s = (int64_t *)pa_heap_raw(8); *s = 9; t->value = s; }
static pa_fut **probes9; static _Atomic int nprobe9;
static void producer9(pa_fut *t) {
  for (;;) {
    while (!atomic_load(&go9) && !atomic_load(&stop9)) ;
    if (atomic_load(&stop9)) break;
    atomic_store(&go9, 0); spin_ns(8000);
    atomic_store(&pushed9, now_ns());
    probes9[atomic_fetch_add(&nprobe9, 1)] = pa_x_async(probe9, NULL, NULL, 0, 92);
  }
  int64_t *s = (int64_t *)pa_heap_raw(8); *s = 0; t->value = s;
}
static int chiplets_of(cpu_set_t *mask) {   /* the distinct third-level caches of the processors in mask */
  static char seen[64][256]; int n = 0;
  for (int c = 0; c < CPU_SETSIZE && n < 64; c++) {
    if (!CPU_ISSET(c, mask)) continue;
    char f[128], l[256]; snprintf(f, sizeof f, "/sys/devices/system/cpu/cpu%d/cache/index3/shared_cpu_list", c);
    FILE *fp = fopen(f, "r"); if (!fp) continue;
    if (!fgets(l, sizeof l, fp)) l[0] = 0;
    fclose(fp);
    int j = 0; while (j < n && strcmp(seen[j], l)) j++;
    if (j == n) { strcpy(seen[n], l); n++; }
  }
  return n;
}
static void check_bound(long rounds) {
  cpu_set_t all; if (sched_getaffinity(0, sizeof all, &all) != 0) die("no processor mask", 0);
  int ncpus = CPU_COUNT(&all), nchip = chiplets_of(&all);
  if (nchip < 2) { printf("help_test ok: bound not tried: the processors the program may use share one chiplet\n"); return; }
  size_t len = (size_t)64 << 20; char *x = malloc(len), *y = malloc(len);
  if (!x || !y) die("no memory for the copy", 0);
  for (size_t i = 0; i < len; i += 64) x[i] = (char)(i >> 6);
  memset(y, 0, len);
  pa_x_long_copy(y, x, len); pause_ms(100);   /* (the pool's threads) */
  probes9 = (pa_fut **)malloc((size_t)(rounds + 1) * sizeof *probes9);
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
  *h = pa_x_async(producer9, NULL, NULL, 0, 91);
  pause_ms(20);
  long during = 0, narrowed = 0, kicks = 0;
  for (long k = 0; k < rounds; k++) {
    atomic_store(&kicked9, 0); atomic_store(&began9, 0); atomic_store(&pushed9, 0); atomic_store(&cpus9, 0);
    pa_fut **kk = (pa_fut **)pa_ds_alloc(sizeof *kk);
    *kk = pa_x_async(kick9, NULL, NULL, 0, 93);
    int64_t until = now_ns() + 50000000; while (!atomic_load(&kicked9) && now_ns() < until) ;
    if (!atomic_load(&kicked9)) { pa_x_await(*kk, 94); pa_ds_top = (char *)kk; pause_ms(1); continue; }   /* (nobody took it) */
    kicks++;
    spin_ns(3000);   /* (the kick's worker has ended it and looks for a task) */
    atomic_store(&go9, 1);
    pa_x_long_copy(y, x, len);
    int64_t end = now_ns();
    pa_x_await(*kk, 94); pa_ds_top = (char *)kk;
    pause_ms(3);
    int64_t b = atomic_load(&began9); int c = atomic_load(&cpus9);
    if (b && b < end) { during++; if (b < end - 200000 && c > 0 && c < ncpus) narrowed++; }
  }
  atomic_store(&stop9, 1);
  pa_x_await(*h, 95);
  for (int i = 0; i < atomic_load(&nprobe9); i++) pa_x_await(probes9[i], 96);
  pa_ds_top = (char *)h;
  for (size_t i = 0; i < len; i += 64) if (y[i] != (char)(i >> 6)) die("the long copy is wrong at", (long)i);
  if (during < kicks / 2) die("the probes did not begin during the copies", during);
  if (narrowed) die("probes run during a copy on a chiplet's processors only: a worker called and not come was bound", narrowed);
  printf("help_test ok: bound: %ld rounds, %d chiplets, %ld probes began during a copy, none bound\n", kicks, nchip, during);
}
int main(int argc, char **argv) {
  long rounds = argc > 1 ? atol(argv[1]) : 20;
  int looking = argc > 2 && !strcmp(argv[2], "looking");
  int swallow = argc > 2 && !strcmp(argv[2], "swallow");
  int bound = argc > 2 && !strcmp(argv[2], "bound");
  int nworkers = getenv("PA68_WORKERS") ? atoi(getenv("PA68_WORKERS")) : 1;
  if (nworkers < 2) die("PA68_WORKERS must be 2 or more", nworkers);
  if (looking) setenv("PA68_SEARCH_NS", "2000000000", 1);   /* (read when the pool starts) */
  if (bound) { setenv("PA68_MEM_LONG", "1048576", 1); setenv("PA68_MEM_SLAB", "1048576", 1); setenv("PA68_MEM_WORKERS", "2", 1); }
  pa_init();
  if (looking) { pause_ms(100); check_looking(rounds); return 0; }
  if (bound) { if (nworkers < 4) die("bound needs four workers at least (the caller, the called, the producer, one idle)", nworkers); check_bound(rounds); return 0; }
  if (swallow) { { int c = pa_x_help_claim(), r = 0; if (c < 0) die("the first claim refused", c); (void)pa_x_help_run(count_work, NULL, 1, 0, &r, 1); } pause_ms(100); check_swallow(rounds, nworkers); return 0; }
  { int c = pa_x_help_claim(), r = 0; if (c < 0) die("the first claim refused", c); (void)pa_x_help_run(count_work, NULL, 1, 0, &r, 1); }   /* the pool's threads */
  pause_ms(100);
  for (long k = 0; k < rounds; k++) {
    int helpers = (int)(k % 7 == 6 ? nworkers : k % 7 == 5 ? 1 : (k * 37) % nworkers);
    int64_t n = 1 + (k * 131) % 700;
    check_once(helpers, n, k % 3 == 0 ? 0 : 2000);
    if (k % 5 == 0) pause_ms(2);   /* (the workers asleep when they are called, now and then) */
  }
  check_refuse(nworkers - 1);
  check_one_at_a_time();
  if (nworkers >= 3) { check_collection_first(nworkers); check_collection_during(); }   /* (a future's helpers are other workers than its own: the main thread is called by nobody) */
  check_beside_trees();
  printf("help_test ok: %ld rounds at %d workers; claims refused while another ran: %d\n", rounds, nworkers, atomic_load(&claims_refused));
  return 0;
}
