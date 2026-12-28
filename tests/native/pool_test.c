/* pool_test.c - the pool (rt/c/pa68par.c) driven as compiled code drives it: random trees of DPAR groups, DPAR FOR
   loops and futures through the pool's entry points, with failures (selection by the least index, spec 5.11.2),
   children that run until they are cancelled, tasks that fail or are cancelled with a group begun and not joined,
   futures nobody awaits, tasks that allocate, and a poll (pa_gc_pending -> pa_x_collect) in every loop.  Every outcome, value or failure status, is computed apart from the pool by the same
   pure functions of a node's key, and every run checks that each child of a joined group ran exactly once, that none
   runs after its join (or one above it) returned, and that a child waiting for its cancellation is cancelled.  The user task survives
   failures through the session path (pa_x_session_begin: a failure there returns to pa_stop_jb).
   Written for the two reviews of the queues (X16), where it found what the test programs had not.
   Usage: pool_test SEED ROUNDS [MAXDEPTH [MAXSPIN]]     environment: PA68_WORKERS, PA68_GC, PA68_SEARCH_NS;
   HARNESS_FINITE=n lets a child that waits for its cancellation give up after n steps (for a pool that is known not to
   cancel), HARNESS_NO_LEAVE=1 leaves out the tasks that end with a group begun, HARNESS_ABORT=1 aborts at a failed
   check (for a debugger), HARNESS_NO_ORDER=1 leaves out the check of the idle workers' order (below): that check
   needs the first worker to arrive while the main thread is in the first half of its tree, which a pool built with
   a sanitizer or a refused thread does not give (the fifth review: 6 of 6 runs failed at 16 workers under
   ThreadSanitizer, none on the plain pool, also on one processor beside busy loops).
   make check-workers runs it over seeds and worker
   counts; a hang is its timeout. */
#define _GNU_SOURCE
#define PA_PROGRAM
#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
#include <stdatomic.h>
#include <signal.h>
#include <unistd.h>
#include <pthread.h>
#include <string.h>
#include <time.h>
#include "pa68rt.h"
static const char *pa_pos(int64_t node) { static __thread char b[32]; snprintf(b, sizeof b, "h:%lld", (long long)node); return b; }
static const char *hook_pos(int64_t node) { return pa_pos(node); }
extern void pa_x_collect(void);
extern void pa_x_cancel_poll(void);   /* (the C backend's cancellation point: a look, no collection) */
extern int32_t pa68_gc_due(void);
extern void pa_x_session_begin(void);
extern int pa_x_test_asleep(int w);   /* (X206) rt/c/pa68par.c: worker w sleeps at a join or an await */

enum { SUCCEED = 0, FAIL = 1, ANY = 2, ANY_FINITE = 3 };   /* ANY_FINITE: succeeds or fails, never waits for cancellation (the units of a group left open under one worker, where they run at the spawn) */
static int unit_mode_of_left = ANY;
enum { K_LEAF, K_DPAR, K_FOR, K_FUT, K_SHARED, K_FOREVER, K_LEAVE, K_FOREVER_OPEN };   /* K_LEAVE fails with a group begun and not joined, K_FOREVER_OPEN is cancelled with one */
#define P 1000003
static int max_depth = 4; static int64_t max_spin = 200; static int64_t forever_limit = 20000000000LL, finite_limit = 0;
static _Atomic int64_t n_groups, n_leaves, n_forever, n_futures, n_fail_joins, n_cancel_seen, n_allocs, n_left, n_open_forever; static int with_leave = 1;

static uint64_t mix(uint64_t x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return x; }
static uint64_t sub(uint64_t key, uint64_t i) { return mix(key * 0x9e3779b97f4a7c15ULL + i + 1); }

typedef struct { int kind, eff, n, fail_at, lost; int64_t spin; } shape;
static shape shape_of(uint64_t key, int depth, int mode) {
  shape s; memset(&s, 0, sizeof s);
  uint64_t r = mix(key ^ 0x1234);
  s.spin = (int64_t)(mix(key ^ 0x77) % (uint64_t)max_spin);
  s.eff = mode;
  if (mode == ANY_FINITE) { uint64_t c = r % 100; r = mix(r); s.eff = c < 55 ? SUCCEED : FAIL; }
  if (mode == ANY) { uint64_t c = r % 100; r = mix(r); if (c < 30) { s.kind = (with_leave && depth < max_depth && c < 12) ? K_FOREVER_OPEN : K_FOREVER; if (s.kind == K_FOREVER_OPEN) { s.n = 2 + (int)(mix(r) % 6); s.fail_at = (int)(mix(r ^ 9) % (uint64_t)(s.n + 1)); } return s; } s.eff = c < 65 ? SUCCEED : FAIL; }
  uint64_t c = r % 100; r = mix(r);
  if (with_leave && s.eff == FAIL && depth < max_depth && c >= 88) { s.kind = K_LEAVE; s.n = 2 + (int)(r % 6); r = mix(r); s.fail_at = (int)(r % (uint64_t)(s.n + 1)); return s; }   /* fail_at: the units spawned before the task fails, 0 .. n */
  if (depth >= max_depth || c < 35) s.kind = K_LEAF;
  else if (c < 60) s.kind = K_DPAR;
  else if (c < 80) s.kind = K_FOR;
  else if (c < 92 || s.eff == FAIL) s.kind = K_FUT;
  else s.kind = K_SHARED;
  if (s.kind == K_DPAR) s.n = 2 + (int)(r % 6);
  if (s.kind == K_FOR) s.n = 1 + (int)(r % 40);
  if (s.kind == K_SHARED) s.n = 2 + (int)(r % 10);
  r = mix(r);
  if (s.eff == FAIL && (s.kind == K_DPAR || s.kind == K_FOR)) s.fail_at = 1 + (int)(r % (uint64_t)s.n);
  r = mix(r);
  s.lost = (int)(r % 4);   /* a future node also leaves one future nobody awaits: 0 none, 1 succeeding, 2 failing, 3 none */
  return s;
}
static int child_mode(const shape *s, int i) { return s->fail_at == 0 ? SUCCEED : i < s->fail_at ? SUCCEED : i == s->fail_at ? FAIL : ANY; }
static int64_t leaf_value(uint64_t key) { return (int64_t)(mix(key ^ 0xabc) % P); }
static int leaf_status(uint64_t key) { return 100 + (int)(mix(key ^ 0xdef) % 1000000); }

/* the outcome of a node, computed apart: the value, or *status != 0 */
static int64_t eval(uint64_t key, int depth, int mode, int *status) {
  shape s = shape_of(key, depth, mode);
  *status = 0;
  switch (s.kind) {
  case K_LEAVE: *status = leaf_status(key); return 0;
  case K_LEAF: if (s.eff == FAIL) { *status = leaf_status(key); return 0; } return leaf_value(key);
  case K_DPAR: case K_FOR: {
    if (s.fail_at) { eval(sub(key, (uint64_t)s.fail_at), depth + 1, FAIL, status); return 0; }
    int64_t v = 0; for (int i = 1; i <= s.n; i++) { int st; v = (v * 7 + eval(sub(key, (uint64_t)i), depth + 1, SUCCEED, &st)) % P; }
    return v; }
  case K_FUT: {
    int st; int64_t v = eval(sub(key, 1), depth + 1, s.eff, &st);
    if (s.eff == FAIL) { *status = st; return 0; }
    return (v + leaf_value(key)) % P; }
  case K_SHARED: {
    int st; int64_t f = eval(sub(key, 0), depth + 1, SUCCEED, &st), v = 0;
    for (int i = 1; i <= s.n; i++) v = (v * 7 + f + leaf_value(sub(key, (uint64_t)i))) % P;
    return v; }
  }
  return 0;
}

/* ---- what compiled code does at a poll ---- */
static inline void poll(void) { if (pa_gc_pending) pa_x_collect(); }
static void die(const char *what, uint64_t key) { char b[200]; int n = snprintf(b, sizeof b, "POOL TEST FAIL: %s (key %llx)\n", what, (unsigned long long)key); if (n > (int)sizeof b - 1) n = (int)sizeof b - 1; if (write(1, b, (size_t)n)) {}   /* (X206: a longer text was written past the buffer) */ if (getenv("HARNESS_ABORT")) abort(); _exit(99); }

/* a group instance, for the checks: never freed */
typedef struct inst { _Atomic int joined; int n; _Atomic int *ran; int64_t *results; struct inst *up; } inst;
static int gone(const inst *in) { for (; in; in = in->up) if (atomic_load(&((inst *)in)->joined)) return 1; return 0; }   /* the join of the group, or of one above it, has returned */
static inst *new_inst_up(int n, inst *up);
static inst *new_inst(int n) { return new_inst_up(n, NULL); }
static inst *new_inst_up(int n, inst *up) { inst *x = (inst *)calloc(1, sizeof *x); x->up = up; x->n = n; x->ran = (_Atomic int *)calloc((size_t)n + 1, sizeof(int)); x->results = (int64_t *)calloc((size_t)n + 1, sizeof(int64_t)); return x; }

#define MAGIC 0x5ca1ab1e0ddba11ULL
typedef struct { uint64_t magic, key; int64_t depth, mode; inst *in; pa_fut *handle; uint64_t check; } args_t;   /* a heap block the task record keeps alive */
static args_t *new_args(uint64_t key, int depth, int mode, inst *in, pa_fut *handle) {
  args_t *a = (args_t *)pa_heap(sizeof *a); atomic_fetch_add(&n_allocs, 1);
  a->magic = MAGIC; a->key = key; a->depth = depth; a->mode = mode; a->in = in; a->handle = handle; a->check = MAGIC ^ key ^ (uint64_t)depth;
  return a;
}
static void check_args(const args_t *a) { if (a->magic != MAGIC || a->check != (MAGIC ^ a->key ^ (uint64_t)a->depth)) die("a task's argument record was overwritten (collected while reachable?)", a ? a->key : 0); }

static int64_t run_node(uint64_t key, int depth, int mode, inst *owner);
static void spin(uint64_t key, int64_t n, inst *owner) {   /* some work with polls; a little garbage for the collector */
  volatile uint64_t x = key;
  for (int64_t i = 0; i < n; i++) {
    x = x * 31 + (uint64_t)i;
    if ((i & 15) == 7) { char *g = (char *)pa_heap_raw(48); g[0] = (char)x; }
    poll();
    if (gone(owner)) die("a child still runs after its group's join returned", key);
  }
}
/* (X206) a task's place among its parents, as place_task of rt/c/pa68tasks.h gives it: one deeper than its parent, its
   jump pointer one of its ancestors (a chunk split from another has the parents of the one it was split from: the
   review of X206, P9, where a split chunk kept the place of a child of that chunk) */
static int placed_right(const pa_task *t) {
  if (!t->parent) return t->depth == 0;
  if (t->depth != t->parent->depth + 1) return 0;
  const pa_task *j = (const pa_task *)(t->jump & ~((uintptr_t)1 << 63)), *a = t->parent;
  while (a && a != j) a = a->parent;
  return a && a == j;
}
static void child_run(pa_task *t) {   /* a DPAR unit */
  args_t *a = (args_t *)t->args; check_args(a);
  if (!placed_right(t)) die("a unit runs with the wrong depth or jump pointer", a->key);
  inst *in = a->in; int i = (int)t->index;
  if (gone(in)) die("a child starts after its group's join returned", a->key);
  if (atomic_fetch_add(&in->ran[i], 1) != 0) die("a child ran twice", a->key);
  int64_t v = run_node(a->key, (int)a->depth, (int)a->mode, in);
  check_args((args_t *)t->args);
  *(int64_t *)t->value = v;
}
typedef struct { uint64_t magic, key; int64_t depth; int fail_at, n; inst *in; pa_fut *handle; int shared; } for_args;
/* (V7b) HARNESS_DEVICE=1: every loop goes through pa_x_dpar_for_dev with an entry and a device attached (pa_vec_on), whose
   layer (this double) is asked for the rest behind the measured first chunk and declines: it holds that it is asked only
   with the first chunk ended and nothing of the rest begun (every iteration up to done ran once, none behind it ran), with
   no failure in the group, and counts the asks; the host then runs the rest (with one worker as one chunk in place).
   (V8a) HARNESS_DEVICE=3: the double computes iterations itself, each answer of the layer in turn: nothing; all of the rest; all
   but the marked ones, which the pool then runs alone (the one that must fail and all behind it, whose bodies may never end, are
   always marked, others at random); the iterations up to one, the pool the rest from there; or everything lost, and the pool the
   whole loop again.  An iteration the device computed counts as run once, so a marked one left out, or another run by the pool, ends
   the harness, and so does a failure that is not the least one's */
static int with_device; static _Atomic int64_t n_device_asked, n_device_answer[5], n_device_marks; static const char device_entry = 1;   /* HARNESS_DEVICE=2: the entry, no device attached (pa_vec_on 0): the layer is never asked */
extern uint8_t pa_vec_on, pa_vec_bodies;
extern void pa_x_dpar_for_dev(pa_dpar_for_args *a, const void *dev, void *row, const void *desc);
static void mc_body(pa_task *t); static void ms_body(pa_task *t); static int mc_answer(const pa_dpar_for_args *a, int64_t done, int64_t **marks, int64_t *count);   /* check_marked_cancelled's, check_marked_split's */
static int64_t device_value(const for_args *fa, int i) {   /* what the body of iteration i yields, worked out apart */
  int st; if (!fa->shared) return eval(sub(fa->key, (uint64_t)i), (int)fa->depth + 1, SUCCEED, &st);
  return (eval(sub(fa->key, 0), (int)fa->depth + 1, SUCCEED, &st) + leaf_value(sub(fa->key, (uint64_t)i))) % P;
}
static int device_answer(const pa_dpar_for_args *a, const for_args *fa, int64_t done, int64_t **marks, int64_t *count) {
  uint64_t r = mix(fa->key ^ 0xdef1ce); int how = (int)(r % 5), n = fa->n, last = fa->fail_at ? fa->fail_at - 1 : n;   /* (last: the last the device can compute) */
  if (how == 1 && fa->fail_at) how = 2;
  if (how == 3 && last <= done) how = 0;
  atomic_fetch_add(&n_device_answer[how], 1);
  int64_t *m = (int64_t *)malloc((size_t)n * sizeof *m), k = 0, to = how == 3 ? done + 1 + (int64_t)(mix(r) % (uint64_t)(last - done)) : how == 1 || how == 2 ? n : done;
  if (!m) abort();
  if (how == 4) { for (int i = 1; i <= done; i++) atomic_store(&fa->in->ran[i], 0); free(m); return -1; }   /* (the first chunk's results are lost with the row) */
  for (int64_t i = done + 1; i <= to; i++)
    if (i > last || (how == 2 && mix(r + (uint64_t)i) % 3 == 0)) m[k++] = i;
    else { atomic_store(&fa->in->ran[i], 1); *(int64_t *)(a->results + (i - 1) * (int64_t)sizeof(int64_t)) = device_value(fa, (int)i); }
  if (how == 2 && k > 0) { *marks = m; *count = k; atomic_fetch_add(&n_device_marks, k); return 2; }
  free(m); if (how == 3) *count = to;
  return how == 1 || how == 2;
}
static _Atomic int64_t n_offered, n_turns, n_turns_failed, n_turns_stood;
extern int64_t pa_x_test_stood(void); static int64_t mono(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }
/* what the layer keeps of a turn: whether it wants to hear of its end (1 a device's, or one that gave everything back; 2 the host's), the loop, the clock of the offer,
   and the thread's halts for collections when it was asked and when it had answered */
typedef struct { int64_t on; const void *args; int64_t offered, stood, stood_then; } turn_told;
static int body_answer(void *args, const void *dev, int64_t done, double ns_each, int64_t **marks, int64_t *count);
int pa_x_vec_body(void *args, const void *dev, int64_t done, double ns_each, void *row, const void *desc, int64_t **marks, int64_t *count, void *turn) {
  (void)row; (void)desc;
  turn_told *told = (turn_told *)turn; if (told->on) die("the layer's turn begins as something else than nothing", 0);
  const int64_t offered = ((const int64_t *)turn)[1], at = mono(); if (offered > at || at - offered > 1000000000) die("the layer is asked without the clock of the offer", 0);   /* (a second: the thread may lose its processor) */
  *told = (turn_told){ 1, args, offered, pa_x_test_stood(), 0 }; const int64_t k = atomic_fetch_add(&n_offered, 1);
  const int r = body_answer(args, dev, done, ns_each, marks, count); if (r == 0 && *count == done && k % 2) told->on = 2;   /* (declined; every other time as a launch that gave everything back) */
  told->stood_then = pa_x_test_stood(); return r;
}
static int body_answer(void *args, const void *dev, int64_t done, double ns_each, int64_t **marks, int64_t *count) {
  const pa_dpar_for_args *a = (const pa_dpar_for_args *)args;
  if (a->run == mc_body || a->run == ms_body) return mc_answer(a, done, marks, count);
  const for_args *fa = (const for_args *)a->args;
  if (dev != &device_entry) die("the layer was asked with another entry", fa->key);
  if (!pa_vec_on) die("the layer was asked with no device attached (the default path must not reach it)", fa->key);
  if (done < 1 || done >= a->count || !(ns_each >= 0)) die("the layer was asked with a first chunk that is no first part of the loop", fa->key);
  for (int i = 1; i <= fa->n; i++) {
    int r = atomic_load(&fa->in->ran[i]);
    if (i <= done ? r != 1 : r != 0) die("the layer was asked before the first chunk ended or after the rest began", fa->key);
  }
  atomic_fetch_add(&n_device_asked, 1);
  if (*count != done || *marks) die("the layer's answer begins as something else than nothing", fa->key);
  return with_device == 3 ? device_answer(a, fa, done, marks, count) : 0;
}
/* (V8h) told behind the join of every loop that it was asked about, once: every iteration has run where the loop did not fail */
void pa_x_vec_turn(void *turn, int64_t from, int64_t to, int64_t stood, int ok) {
  turn_told *told = (turn_told *)turn; const pa_dpar_for_args *a = (const pa_dpar_for_args *)told->args; const int64_t now = mono(), halts = pa_x_test_stood();
  if ((told->on != 1 && told->on != 2) || stood < 0 || to - from < stood || to > now) die("the layer is told of a turn that was none", (uint64_t)told->on);
  if (from != told->offered) die("the layer is told of a turn that began at another moment than the offer", (uint64_t)told->on);
  if (stood != halts - (told->on == 1 ? told->stood : told->stood_then)) die("the layer is told of a turn with other halts than its thread's", (uint64_t)stood);
  if (stood > 0) atomic_fetch_add(&n_turns_stood, 1);
  told->on = 0; atomic_fetch_add(&n_turns, 1); if (!ok) { atomic_fetch_add(&n_turns_failed, 1); return; }
  if (a->run == mc_body || a->run == ms_body) return;
  const for_args *fa = (const for_args *)a->args;
  for (int i = 1; i <= fa->n; i++) if (atomic_load(&fa->in->ran[i]) != 1) die("the layer is told of the end of a loop that has not ended", fa->key);
}
static void for_body(pa_task *t) {   /* a chunk of a DPAR FOR as the compiled chunk routine runs it: the iterations t->index to t->last, the index of each written to pa_task_index, the control stepping by t->by, the value into its element of t->results */
  int64_t lo = t->index, hi = t->last, control = t->control, by = t->by; char *results = t->results;
  if (!placed_right(t)) die("a chunk runs with the wrong depth or jump pointer", 0);
  for (int64_t k = lo; k <= hi; k++, control += by) {
    pa_task_index = k;
    for_args *a = (for_args *)t->args; if (a->magic != MAGIC) die("a loop's argument record was overwritten", 0);
    inst *in = a->in; int i = (int)k;
    if (i < 1 || i > a->n || control != 1000 + 3 * (int64_t)i) die("a loop body got a wrong index or control value", a->key);
    if (gone(in)) die("an iteration starts after its loop's join returned", a->key);
    if (atomic_fetch_add(&in->ran[i], 1) != 0) die("an iteration ran twice", a->key);
    int64_t v;
    if (a->shared) {   /* every iteration awaits the one future */
      spin(a->key + (uint64_t)i, (int64_t)(mix(a->key + (uint64_t)i) % 20), in);
      pa_x_await(a->handle, 3); a = (for_args *)t->args;
      v = (*(int64_t *)a->handle->value + leaf_value(sub(a->key, (uint64_t)i))) % P;
    } else {
      shape s; memset(&s, 0, sizeof s); s.fail_at = a->fail_at;
      v = run_node(sub(a->key, (uint64_t)i), (int)a->depth + 1, child_mode(&s, i), in);
    }
    *(int64_t *)(results + (k - 1) * (int64_t)sizeof(int64_t)) = v;
  }
}
static void fut_run(pa_fut *t) {
  args_t *a = (args_t *)t->args; check_args(a);
  if (!placed_right(t)) die("a future runs with the wrong depth or jump pointer", a->key);
  atomic_fetch_add(&n_futures, 1);
  int64_t v = run_node(a->key, (int)a->depth, (int)a->mode, NULL);
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = v;
  t->value = slot;
}

/* runs the node in the current task: yields its value, or raises its failure, or (a child after the failing one) never yields */
static int64_t run_node(uint64_t key, int depth, int mode, inst *owner) {
  shape s = shape_of(key, depth, mode);
  char *ds_mark = pa_ds_top;
  switch (s.kind) {
  case K_FOREVER: {
    atomic_fetch_add(&n_forever, 1);
    volatile uint64_t x = key;
    for (int64_t i = 0; ; i++) {
      x = x * 31 + (uint64_t)i; poll();
      if (gone(owner)) die("a child that waits for its cancellation still runs after the join returned", key);
      if (finite_limit && i > finite_limit) { atomic_fetch_add(&n_cancel_seen, 1); return 0; }   /* HARNESS_FINITE: it gives up, its value is never used */
      if (i > forever_limit) die("a child that waits for its cancellation was never cancelled", key);
    } }
  case K_LEAVE: case K_FOREVER_OPEN: {   /* a group begun, some units spawned, and the task ends without the join */
    inst *in = new_inst_up(s.n, owner);
    pa_group *g = pa_x_group_begin("DPAR", 9, s.n);
    for (int i = 1; i <= s.fail_at; i++) { pa_x_spawn(g, child_run, NULL, new_args(sub(key, (uint64_t)i), depth + 1, unit_mode_of_left, in, NULL), i, &in->results[i], 9); if ((mix(key + (uint64_t)i) & 3) == 0) poll(); }
    if (s.kind == K_LEAVE) { atomic_fetch_add(&n_left, 1); spin(key, s.spin % 40, owner); pa_x_raise_text(leaf_status(key), "pool_test: a task fails between its spawns\n"); }
    atomic_fetch_add(&n_open_forever, 1);
    volatile uint64_t x = key;
    for (int64_t i = 0; ; i++) {
      x = x * 31 + (uint64_t)i; poll();
      if (gone(owner)) die("a child with a group begun still runs after the join above it returned", key);
      if (finite_limit && i > finite_limit) die("HARNESS_FINITE cannot be used with groups left open", key);
      if (i > forever_limit) die("a child that waits for its cancellation with a group begun was never cancelled", key);
    } }
  case K_LEAF: {
    atomic_fetch_add(&n_leaves, 1);
    spin(key, s.spin, owner);
    if (s.eff == FAIL) pa_x_raise_text(leaf_status(key), "pool_test: a leaf fails\n");
    return leaf_value(key); }
  case K_DPAR: {
    atomic_fetch_add(&n_groups, 1);
    inst *in = new_inst_up(s.n, owner);
    pa_group *g = pa_x_group_begin("DPAR", 1, s.n);
    for (int i = 1; i <= s.n; i++) {   /* (X273: now and then the values of a unit take their time: others queue parts of loops here meanwhile) */
      if (i > 1 && (mix(key + 77 * (uint64_t)i) & 15) == 0) spin(key, s.spin * 4, owner);
      pa_x_spawn(g, child_run, NULL, new_args(sub(key, (uint64_t)i), depth + 1, child_mode(&s, i), in, NULL), i, &in->results[i], 1);
    }
    pa_x_group_join(g);   /* raises the selected failure */
    atomic_store(&in->joined, 1);
    if (s.fail_at) die("a group that must fail was joined without a failure", key);
    int64_t v = 0;
    for (int i = 1; i <= s.n; i++) { if (atomic_load(&in->ran[i]) != 1) die("a child of a joined group did not run exactly once", key); v = (v * 7 + in->results[i]) % P; }
    poll();
    return v; }
  case K_FOR: case K_SHARED: {
    atomic_fetch_add(&n_groups, 1);
    inst *in = new_inst_up(s.n, owner);
    pa_fut **hslot = (pa_fut **)pa_ds_alloc(sizeof *hslot); *hslot = NULL;   /* the handle lives on the data stack, where the collector looks */
    if (s.kind == K_SHARED) { *hslot = pa_x_async(fut_run, NULL, new_args(sub(key, 0), depth + 1, SUCCEED, NULL, NULL), 0, 2); spin(key, s.spin % 30, owner); }
    for_args *fa = (for_args *)pa_heap(sizeof *fa);
    fa->magic = MAGIC; fa->key = key; fa->depth = depth; fa->fail_at = s.fail_at; fa->n = s.n; fa->in = in; fa->handle = *hslot; fa->shared = s.kind == K_SHARED;
    pa_dpar_for_args a = { for_body, NULL, fa, 1003, 3, s.n, (char *)&in->results[1], sizeof(int64_t), 4 };
    if (with_device) pa_x_dpar_for_dev(&a, &device_entry, NULL, NULL); else pa_x_dpar_for(&a);
    atomic_store(&in->joined, 1);
    if (s.fail_at) die("a loop that must fail was joined without a failure", key);
    int64_t v = 0;
    for (int i = 1; i <= s.n; i++) { if (atomic_load(&in->ran[i]) != 1) die("an iteration of a joined loop did not run exactly once", key); v = (v * 7 + in->results[i]) % P; }
    pa_ds_top = ds_mark; poll();
    return v; }
  case K_FUT: {
    pa_fut **hslot = (pa_fut **)pa_ds_alloc(2 * sizeof *hslot);
    hslot[0] = pa_x_async(fut_run, NULL, new_args(sub(key, 1), depth + 1, s.eff, NULL, NULL), 0, 5);
    hslot[1] = NULL;
    if (s.lost == 1 || s.lost == 2) hslot[1] = pa_x_async(fut_run, NULL, new_args(sub(key, 2), depth + 1, s.lost == 1 ? SUCCEED : FAIL, NULL, NULL), 0, 6);   /* nobody awaits it */
    spin(key, s.spin, owner);
    pa_x_await(hslot[0], 7);   /* raises the future's failure with a note */
    if (s.eff == FAIL) die("the await of a failed future returned", key);
    int64_t v = (*(int64_t *)hslot[0]->value + leaf_value(key)) % P;
    if ((key & 3) == 0) { pa_x_await(hslot[0], 8); if ((*(int64_t *)hslot[0]->value + leaf_value(key)) % P != v) die("a second await saw another value", key); }
    pa_ds_top = ds_mark;
    return v; }
  }
  return 0;
}

/* ---- the order in which idle workers take tasks (X16, the fourth review): a future created first, then a tree of
   pairs, the await last.  An idle worker takes the oldest task a worker has queued, child or future, so the future
   starts beside the first leaves of the tree.  A pool that hands out the children of every group before any future
   starts it when the tree is over, or leaves it to its awaiter, with the other workers idle meanwhile.  The future's
   body notes how many leaves had ended when it began: more than half of them is that defect (nothing else in the
   harness or in a PA/68 program can see when a task starts) */
#define ORDER_DEPTH 11
static _Atomic int64_t order_leaves = 0, order_started_after = -1;
static void order_work(int64_t n) { volatile uint64_t x = 1; for (int64_t i = 0; i < n; i++) { x = x * 31 + (uint64_t)i; poll(); } }
static void order_future(pa_fut *t) {
  atomic_store(&order_started_after, atomic_load(&order_leaves));
  order_work(1000000);
  int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = 7; t->value = slot;
}
static void order_tree(int depth);
static void order_unit(pa_task *t) { order_tree((int)(intptr_t)t->args); *(int64_t *)t->value = 1; }
static void order_tree(int depth) {
  if (depth == 0) { order_work(100000); atomic_fetch_add(&order_leaves, 1); return; }   /* (the tree lasts a tenth of a second or more: half of it is time enough for a thread to come, also on a busy machine) */
  int64_t results[2];   /* in the creating task's frame, which lives until the join */
  pa_group *g = pa_x_group_begin("DPAR", 11, 2);
  for (int i = 1; i <= 2; i++) pa_x_spawn(g, order_unit, NULL, (void *)(intptr_t)(depth - 1), i, &results[i - 1], 11);
  pa_x_group_join(g);
}
static void check_order(void) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
  *h = pa_x_async(order_future, NULL, NULL, 0, 12);
  order_tree(ORDER_DEPTH);
  pa_x_await(*h, 13);
  int64_t after = atomic_load(&order_started_after), leaves = (int64_t)1 << ORDER_DEPTH;
  if (*(int64_t *)(*h)->value != 7 || atomic_load(&order_leaves) != leaves) die("the tree beside a future lost a leaf or the future its value", 0);
  if (after > leaves / 2) die("a future created before a tree of pairs was started only when most of the tree was done: idle workers must take the oldest task", (uint64_t)after);
  pa_ds_top = (char *)h;
}

/* ---- (X160) a task that is cancelled while it runs, in place, a future created outside the cancelled part: the task
   cannot end before the future does, and the future must not end with it, since others may await it.  The run of the
   future is given up and the future put back; whoever awaits it next runs it again.  Built here: a DPAR of two units,
   every worker but one kept busy by a future R and by blockers; the first unit (run by the main thread at its join)
   releases one blocker, whose worker can only take the second unit; that unit says it is about to await, R makes the
   future P then (on R's worker, which stays busy: nobody can start P), and the unit awaits P, which is pending, and runs
   it in place.  The first unit fails a moment after P has started, which cancels the second.  P's run in place is
   long; in mode 0 it is a loop, in mode 1 a DPAR of two long units (what the run made must be cancelled with it), in
   mode 2 an await of a long future Q that R makes then and a second released blocker runs, started before P awaits it
   (P sleeps there: a run asleep is given up by whoever fixes the outcome).  The failure must reach the main thread within a second of the first
   unit's failure, before the run in place has ended (with the pool before X160 it came only after it), P's body must
   have started again since (a short run), and the main thread's await must then yield P's value.  Nothing in a PA/68
   program can see where P ran */
#define IP_LONG 3000000000LL
static _Atomic int ip_release, ip_started, ip_u2_waiting, ip_inplace, ip_long_done, ip_p_starts, ip_r_go, ip_r_started, ip_mode, ip_want_q, ip_awaiting_q, ip_q_started;
static _Atomic uintptr_t ip_u2_thread;
static _Atomic(pa_fut *) ip_p, ip_q;
static _Atomic int64_t ip_failed_at;
static int64_t ip_now(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return (int64_t)ts.tv_sec * 1000000000 + ts.tv_nsec; }
static void ip_spin(int64_t n) { volatile uint64_t x = 1; for (int64_t i = 0; i < n; i++) { x = x * 31 + (uint64_t)i; poll(); } }
static void ip_value(pa_fut *t, int64_t v) { int64_t *slot = (int64_t *)pa_heap_raw(sizeof(int64_t)); *slot = v; t->value = slot; }
static void ip_blocker(pa_fut *t) {
  int k = (int)(intptr_t)t->args; atomic_fetch_add(&ip_started, 1);
  while (atomic_load(&ip_release) < k) ip_spin(1000);
  ip_value(t, 1);
}
static void ip_half(pa_task *t) { ip_spin(IP_LONG / 2); *(int64_t *)t->value = 1; }
static void ip_qbody(pa_fut *t) { atomic_store(&ip_q_started, 1); while (!atomic_load(&ip_r_go)) ip_spin(1000); ip_value(t, 5); }
static void ip_pbody(pa_fut *t) {
  atomic_fetch_add(&ip_p_starts, 1);
  int inplace = atomic_load(&ip_u2_waiting) && (uintptr_t)pthread_self() == atomic_load(&ip_u2_thread) && atomic_load(&ip_p_starts) == 1;
  if (inplace) atomic_store(&ip_inplace, 1);
  if (!inplace) ip_spin(1000);   /* (elsewhere, and once given up, short) */
  else if (ip_mode == 0) ip_spin(IP_LONG);
  else if (ip_mode == 1) {
    int64_t r[2]; pa_group *g = pa_x_group_begin("DPAR", 28, 2);
    pa_x_spawn(g, ip_half, NULL, NULL, 1, &r[0], 28); pa_x_spawn(g, ip_half, NULL, NULL, 2, &r[1], 28);
    pa_x_group_join(g);
  } else {
    atomic_store(&ip_want_q, 1);
    for (int64_t k = 0; !atomic_load(&ip_q_started); k++) { if (k > 4000000) die("check_inplace: nobody started Q", 0); ip_spin(100); }   /* (Q runs elsewhere: P sleeps at its await) */
    atomic_store(&ip_awaiting_q, 1);
    pa_x_await(atomic_load(&ip_q), 29);
  }
  if (inplace) atomic_store(&ip_long_done, 1);   /* (the run in place came to its end: it was not given up) */
  ip_value(t, 42);
}
static void ip_rbody(pa_fut *t) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(2 * sizeof *h); h[0] = h[1] = NULL;   /* (on R's data stack: R holds P and Q while it runs) */
  atomic_store(&ip_r_started, 1);
  while (!atomic_load(&ip_r_go)) {
    if (!h[0] && atomic_load(&ip_u2_waiting)) { h[0] = pa_x_async(ip_pbody, NULL, NULL, 0, 21); atomic_store(&ip_p, h[0]); }
    if (!h[1] && atomic_load(&ip_want_q)) { h[1] = pa_x_async(ip_qbody, NULL, NULL, 0, 21); atomic_store(&ip_q, h[1]); atomic_store(&ip_release, 2); }
    ip_spin(1000);
  }
  ip_value(t, 2);
}
static void ip_u1(pa_task *t) {
  atomic_store(&ip_release, 1);
  for (int64_t k = 0; k < 4000000 && !atomic_load(&ip_inplace) && atomic_load(&ip_p_starts) == 0; k++) ip_spin(100);
  if (ip_mode == 2) for (int64_t k = 0; k < 4000000 && !atomic_load(&ip_awaiting_q); k++) ip_spin(100);
  ip_spin(2000000);
  atomic_store(&ip_failed_at, ip_now());
  pa_x_raise_text(77, "pool_test: the first unit fails\n");
}
static void ip_u2(pa_task *t) {
  atomic_store(&ip_u2_thread, (uintptr_t)pthread_self()); atomic_store(&ip_u2_waiting, 1);
  for (int64_t k = 0; atomic_load(&ip_p) == NULL; k++) { if (k > 4000000) die("check_inplace: R did not make P", 0); ip_spin(100); }
  pa_x_await(atomic_load(&ip_p), 22);
  *(int64_t *)t->value = 3;
}
static void check_inplace(int workers, int mode) {
  if (workers < (mode == 2 ? 4 : 3)) return;
  int reached = 0; char *ds0 = pa_ds_top;
  for (int attempt = 0; attempt < 20 && !reached; attempt++) {   /* (on a loaded machine at 128 workers the case is missed now and then: one run in some hundred missed it five times) */
    ip_release = ip_started = ip_u2_waiting = ip_inplace = ip_long_done = ip_p_starts = ip_r_go = ip_r_started = ip_want_q = ip_awaiting_q = ip_q_started = 0;
    ip_mode = mode; ip_u2_thread = 0; ip_p = ip_q = NULL; ip_failed_at = 0;
    pa_fut **h = (pa_fut **)pa_ds_alloc((size_t)(workers + 1) * sizeof *h);   /* R, P, the blockers: held where the collector looks */
    for (int i = 0; i <= workers; i++) h[i] = NULL;
    h[0] = pa_x_async(ip_rbody, NULL, NULL, 0, 20);
    for (int64_t k = 0; !atomic_load(&ip_r_started); k++) { if (k > 400000000) die("check_inplace: R never ran", 0); poll(); }
    for (int b = 0; b < workers - 2; b++) h[2 + b] = pa_x_async(ip_blocker, NULL, (void *)(intptr_t)(b == 0 ? 1 : b == 1 && mode == 2 ? 2 : 3), 0, 23);   /* (the first is released by the first unit, the second, in mode 2, by R for Q) */
    int64_t k = 0; while (atomic_load(&ip_started) < workers - 2 && k++ < 400000000) poll();
    int all_busy = atomic_load(&ip_started) == workers - 2;
    int64_t results[2]; volatile int failed = 0, done_at_failure = -1; volatile int64_t delay = 0;
    if (all_busy) {
      if (setjmp(pa_stop_jb) == 0) {
        pa_group *g = pa_x_group_begin("DPAR", 24, 2);
        pa_x_spawn(g, ip_u1, NULL, NULL, 1, &results[0], 24); pa_x_spawn(g, ip_u2, NULL, NULL, 2, &results[1], 24);
        pa_x_group_join(g);
      } else { failed = 1; done_at_failure = atomic_load(&ip_long_done); delay = ip_now() - atomic_load(&ip_failed_at); }
      if (!failed) die("check_inplace: the DPAR whose first unit fails did not fail", 0);
    }
    h[1] = atomic_load(&ip_p);
    atomic_store(&ip_release, 3); atomic_store(&ip_r_go, 1);
    if (h[1]) { pa_x_await(h[1], 25); if (*(int64_t *)h[1]->value != 42) die("check_inplace: the future given up yielded a wrong value", 0); }
    for (int b = 0; b < workers - 2; b++) pa_x_await(h[2 + b], 26);
    pa_x_await(h[0], 27);
    if (all_busy && atomic_load(&ip_inplace)) {
      reached = 1;
      if (done_at_failure != 0 || delay > 1000000000) die("check_inplace: a cancelled task that ran a future in place ended only when the future did", (uint64_t)mode);
      if (atomic_load(&ip_p_starts) < 2) die("check_inplace: the future whose run was given up was not run again", (uint64_t)mode);
    }
    pa_ds_top = ds0;
  }
  if (!reached) die("check_inplace: the case was not built in 20 attempts", (uint64_t)mode);
  printf("check_inplace %d: reached\n", mode);
}

/* ---- (X158) futures that nothing reaches any more are stopped (Foundation 8.6 b), and those that something reaches
   are not.  Futures that run until they are stopped beat a heartbeat each (a count in C storage, which keeps nothing
   alive); the lost ones' handles are dropped from the data stack, one held there.  The main thread polls meanwhile
   (the pool asks for collections while idle workers run futures): every lost heartbeat must stop within seconds
   (with the pool before X158 they never stop), the held one must go on beating, and once released it must end with
   its value.  Nothing in a PA/68 program can see that a future it dropped was stopped */
#define UR_MAX 128
static _Atomic int64_t ur_beat[UR_MAX + 1]; static _Atomic int ur_release;
static void ur_body(pa_fut *t) {
  int k = (int)(intptr_t)t->args;
  for (int64_t i = 0; ; i++) {
    if ((i & 1023) == 0) atomic_fetch_add(&ur_beat[k], 1);
    poll();
    if (k == 0 && atomic_load(&ur_release)) break;   /* (only the held one may end) */
  }
  ip_value(t, 9);
}
static int64_t ur_sum(int from, int to) { int64_t s = 0; for (int k = from; k <= to; k++) s += atomic_load(&ur_beat[k]); return s; }
static void ur_wait(int64_t ns) { struct timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a); do { ip_spin(1000); clock_gettime(CLOCK_MONOTONIC, &b); } while ((b.tv_sec - a.tv_sec) * 1000000000LL + (b.tv_nsec - a.tv_nsec) < ns); }
static int reach_off(void) { return (getenv("PA68_GC") && strstr(getenv("PA68_GC"), "off")) || (getenv("PA68_REACH_NS") && atoi(getenv("PA68_REACH_NS")) == 0); }   /* (no collection is asked for) */
static void check_unreached(int workers) {
  if (workers < 3 || reach_off()) return;
  int lost = workers - 2 > UR_MAX ? UR_MAX : workers - 2;
  char *ds0 = pa_ds_top;
  for (int k = 0; k <= UR_MAX; k++) ur_beat[k] = 0;
  ur_release = 0;
  pa_fut **held = (pa_fut **)pa_ds_alloc(sizeof *held);
  *held = pa_x_async(ur_body, NULL, (void *)(intptr_t)0, 0, 30);
  char *mark = pa_ds_top;
  pa_fut **h = (pa_fut **)pa_ds_alloc((size_t)lost * sizeof *h);
  for (int k = 1; k <= lost; k++) h[k - 1] = pa_x_async(ur_body, NULL, (void *)(intptr_t)k, 0, 31);
  for (int64_t n = 0; ur_sum(1, lost) < lost && n < 4000; n++) ur_wait(1000000);   /* (each lost one has beaten once: it was started) */
  memset(h, 0, (size_t)lost * sizeof *h); pa_ds_top = mark;   /* dropped: nothing reaches them now */
  int64_t before = ur_sum(1, lost); int stopped = 0;
  for (int n = 0; n < 100 && !stopped; n++) { ur_wait(50000000); int64_t now = ur_sum(1, lost); stopped = now == before; before = now; }
  if (!stopped) die("check_unreached: futures nothing reaches were never stopped", 0);
  int64_t held_before = atomic_load(&ur_beat[0]); ur_wait(100000000);
  if (atomic_load(&ur_beat[0]) == held_before) die("check_unreached: a future the data stack holds was stopped", 0);
  atomic_store(&ur_release, 1);
  pa_x_await(*held, 32);
  if (*(int64_t *)(*held)->value != 9) die("check_unreached: the held future yielded a wrong value", 0);
  pa_ds_top = ds0;
  printf("check_unreached: %d futures stopped, the held one kept\n", lost);
}

/* ---- (X158 with X160) a future L that nothing reaches runs, in place, a future H that something reaches (the main
   thread's data stack holds it): L is stopped, and H's run is given up and run again.  The pool's links between task
   records are no references: H's record names L as the task below it, and were that a reference, L would be kept
   by H and run on until H ends.  Built as in check_inplace: every worker but one busy with a future R2 and blockers;
   L is started by the free worker, says it is about to await, R2 makes H then (nobody else can start it), and L runs H
   in place; the main thread then holds H and drops L.  H's second start must come within two seconds (H's run in
   place is long) */
static _Atomic int ul_waiting, ul_inplace, ul_h_starts, ul_go, ul_r_started;
static _Atomic uintptr_t ul_thread;
static _Atomic(pa_fut *) ul_h;
static void ul_hbody(pa_fut *t) {
  int first = atomic_fetch_add(&ul_h_starts, 1) == 0;
  int inplace = first && (uintptr_t)pthread_self() == atomic_load(&ul_thread);
  if (inplace) atomic_store(&ul_inplace, 1);
  ip_spin(inplace ? IP_LONG : 1000);
  ip_value(t, 43);
}
static void ul_lbody(pa_fut *t) {
  atomic_store(&ul_thread, (uintptr_t)pthread_self()); atomic_store(&ul_waiting, 1);
  for (int64_t k = 0; atomic_load(&ul_h) == NULL; k++) { if (k > 4000000) die("check_unreached: R2 did not make H", 0); ip_spin(100); }
  pa_x_await(atomic_load(&ul_h), 33);
  ip_value(t, 44);
}
static void ul_rbody(pa_fut *t) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h); *h = NULL;
  atomic_store(&ul_r_started, 1);
  while (!atomic_load(&ul_go)) {
    if (!*h && atomic_load(&ul_waiting)) { *h = pa_x_async(ul_hbody, NULL, NULL, 0, 34); atomic_store(&ul_h, *h); }
    ip_spin(1000);
  }
  ip_value(t, 45);
}
static void check_unreached_inplace(int workers) {
  if (workers < 3 || reach_off()) return;
  char *ds0 = pa_ds_top;
  ul_waiting = ul_inplace = ul_h_starts = ul_go = ul_r_started = 0; ul_thread = 0; ul_h = NULL; ip_release = ip_started = 0;
  pa_fut **h = (pa_fut **)pa_ds_alloc((size_t)(workers + 1) * sizeof *h);   /* R2, H, the blockers */
  for (int i = 0; i <= workers; i++) h[i] = NULL;
  h[0] = pa_x_async(ul_rbody, NULL, NULL, 0, 35);
  for (int64_t k = 0; !atomic_load(&ul_r_started); k++) { if (k > 400000000) die("check_unreached: R2 never ran", 0); poll(); }
  for (int b = 0; b < workers - 3; b++) h[2 + b] = pa_x_async(ip_blocker, NULL, (void *)(intptr_t)3, 0, 36);
  for (int64_t e = ip_now(); atomic_load(&ip_started) < workers - 3 && ip_now() - e < 20000000000; ) poll();
  char *mark = pa_ds_top;
  pa_fut **l = (pa_fut **)pa_ds_alloc(sizeof *l);
  *l = pa_x_async(ul_lbody, NULL, NULL, 0, 37);
  for (int64_t n = 0; !atomic_load(&ul_inplace) && n < 4000; n++) ur_wait(1000000);
  if (!atomic_load(&ul_inplace)) die("check_unreached: L did not run H in place", 0);
  h[1] = atomic_load(&ul_h);   /* held from here on */
  *l = NULL; pa_ds_top = mark;   /* L dropped */
  for (int n = 0; n < 2000 && atomic_load(&ul_h_starts) < 2; n++) ur_wait(1000000);
  if (atomic_load(&ul_h_starts) < 2) die("check_unreached: a future nothing reaches kept the run of a held future in place", 0);
  atomic_store(&ip_release, 3); atomic_store(&ul_go, 1);
  pa_x_await(h[1], 38);
  if (*(int64_t *)h[1]->value != 43) die("check_unreached: the held future yielded a wrong value", 0);
  for (int b = 0; b < workers - 3; b++) pa_x_await(h[2 + b], 39);
  pa_x_await(h[0], 40);
  pa_ds_top = ds0;
  printf("check_unreached_inplace: the held future's run under L given up\n");
}

/* ---- (X158) a future that nothing reaches, run by the worker that collects: the main thread waits as for a call of
   a C function that may wait (no active worker), so the future's worker is the only one that polls, and the one that
   makes the collection.  It must owe itself a look, or the flag goes down at the collection's end and the future runs
   on for good.  With the watcher the next collection asked for stops it (an interval later); with PA68_REACH_NS=0
   the future allocates once to make a collection due and nothing asks for another: the look it owes is all */
static _Atomic int64_t ua_beat; static _Atomic int ua_dropped;
static void ua_body(pa_fut *t) {
  int burst = getenv("PA68_REACH_NS") && atoi(getenv("PA68_REACH_NS")) == 0;
  for (int64_t i = 0; ; i++) {
    if ((i & 1023) == 0) atomic_fetch_add(&ua_beat, 1);
    if (burst && atomic_load(&ua_dropped) == 1) { for (int k = 0; k < 100000; k++) { char *g = (char *)pa_heap_raw(240); g[0] = 0; } atomic_store(&ua_dropped, 2); }
    poll();
  }
  ip_value(t, 0);
}
static void check_unreached_alone(int workers) {
  if (workers < 2 || (getenv("PA68_GC") && strstr(getenv("PA68_GC"), "off"))) return;
  char *ds0 = pa_ds_top; ua_beat = 0; ua_dropped = 0;
  pa_fut **l = (pa_fut **)pa_ds_alloc(sizeof *l);
  *l = pa_x_async(ua_body, NULL, NULL, 0, 41);
  for (int64_t n = 0; atomic_load(&ua_beat) == 0 && n < 4000; n++) ur_wait(1000000);
  *l = NULL; pa_ds_top = ds0;   /* dropped */
  int stopped = 0;
  atomic_store(&ua_dropped, 1);
  pa_x_block_begin();
  int64_t before = atomic_load(&ua_beat);
  for (int n = 0; n < 100 && !stopped; n++) {
    struct timespec ts = { 0, 50000000 }; nanosleep(&ts, NULL);
    int64_t now = atomic_load(&ua_beat); stopped = now == before; before = now;
  }
  pa_x_block_end();
  if (!stopped) die("check_unreached_alone: a future nothing reaches, run by the worker that collected, was never stopped", 0);
  printf("check_unreached_alone: stopped\n");
}

/* ---- (X158) a queue holds no record the collector frees.  The entry of a future its awaiter ran in place may stay
   in a queue (it is not among the newest of the awaiter's queue); once nothing reaches the future, a collection frees
   its record, and the entry must be gone with it: the block is handed out again (here: zeros, as for any new block),
   and an idle worker that takes the entry would claim it as a pending future and run garbage.  Every worker is kept
   busy while the entry is made, the record freed and its block taken again (after one collection and before the next:
   a later one would take the zeros for a pending future nothing reaches and drop the entry); then the workers are let
   go.  Under the collector's stress mode the second collection comes, and the check proves nothing there */
static int64_t pa_gc_collections_so_far(void) { int64_t st[4]; pa68_gc_stats(st); return st[0]; }
static void ip_short(pa_fut *t) { ip_spin(1000); ip_value(t, 6); }
static void check_stale(int workers) {
  if (workers < 2 || (getenv("PA68_GC") && strstr(getenv("PA68_GC"), "off"))) return;
  char *ds0 = pa_ds_top; ip_release = ip_started = 0;
  pa_fut **h = (pa_fut **)pa_ds_alloc((size_t)(workers + 6) * sizeof *h);
  for (int i = 0; i < workers + 6; i++) h[i] = NULL;
  for (int b = 0; b < workers - 1; b++) h[6 + b] = pa_x_async(ip_blocker, NULL, (void *)(intptr_t)1, 0, 42);
  for (int64_t e = ip_now(); atomic_load(&ip_started) < workers - 1 && ip_now() - e < 20000000000; ) poll();
  if (atomic_load(&ip_started) < workers - 1) die("check_stale: the blockers did not start", 0);
  h[0] = pa_x_async(ip_short, NULL, NULL, 0, 43);   /* the oldest of the main thread's queue */
  for (int i = 1; i < 6; i++) h[i] = pa_x_async(ip_short, NULL, NULL, 0, 44);   /* five newer ones: the await leaves the first one's entry behind */
  pa_x_await(h[0], 45);
  if (*(int64_t *)h[0]->value != 6) die("check_stale: the future yielded a wrong value", 0);
  h[0] = NULL;   /* nothing reaches it now; its entry stays in the queue */
  int64_t c0 = pa_gc_collections_so_far();
  for (int i = 0; i < 100000 && pa_gc_collections_so_far() == c0; i++) { char *g = (char *)pa_heap_raw(240); g[0] = 0; poll(); }   /* a collection, which frees the record */
  for (int i = 0; i < 20000; i++) { char *g = (char *)pa_heap_raw(240); g[0] = 0; }   /* its block handed out again, with no collection between (five megabytes) */
  atomic_store(&ip_release, 1);
  ur_wait(200000000);   /* the workers look through the queues */
  for (int i = 1; i < 6; i++) { pa_x_await(h[i], 46); if (*(int64_t *)h[i]->value != 6) die("check_stale: a future yielded a wrong value", 0); }
  for (int b = 0; b < workers - 1; b++) pa_x_await(h[6 + b], 47);
  pa_ds_top = ds0;
  printf("check_stale: no entry of a freed record was taken\n");
}

/* ---- (X158, the review's hang) a collection that waits for the world to stop keeps the poll flag up.  X runs a future
   (so the pool asks for collections) and is for a while in code that does not poll (C, as it were: it passes only the
   cancellation points of the C backend, so the looks it owes are paid); W runs a future and holds a look it owes (an
   outcome was fixed while it ran) until it is told to poll.  The main thread polls until it collects, which waits for X
   and W; X sees the main thread still and tells W to poll; W pays its look while the collection waits, and that was the
   last owed look: the poll flag went down (the watcher's request had been taken back, nothing was due), X came back to
   compiled code that polls by the flag and never came to the runtime again, and the collection and W waited for good.
   X tells a hang from a run: the main thread has not moved and W has not come back for three seconds */
static _Atomic int sf_x_started, sf_w_started, sf_x_mode, sf_x_in, sf_w_mode, sf_w_in, sf_w_poll, sf_w_polled, sf_w_back, sf_release;
static _Atomic int64_t sf_main_count, sf_w_poll_at, sf_w_back_at, sf_block_from, sf_block_to;
static void sf_still(int64_t ns) { int64_t t = ip_now(); volatile uint64_t x = 1; while (ip_now() - t < ns) x = x * 31 + 1; }   /* no poll */
static void sf_xbody(pa_fut *t) {
  atomic_store(&sf_x_started, 1);
  while (atomic_load(&sf_x_mode) == 0) ip_spin(1000);
  atomic_store(&sf_x_in, 1);
  int64_t last = atomic_load(&sf_main_count), since = ip_now(), told = 0, entered = ip_now();
  for (;;) {   /* no poll */
    pa_x_cancel_poll(); sf_still(20000);
    int64_t c = atomic_load(&sf_main_count), now = ip_now();
    if (atomic_load(&sf_x_mode) == 2 || now - entered > 2000000000) break;
    if (c != last) { last = c; since = now; }
    else if (!told && atomic_load(&sf_x_mode) == 3 && now - since > 5000000) { told = now; atomic_store(&sf_w_poll, 1); }   /* (the main thread is still: it collects) */
    if (told && atomic_load(&sf_w_polled) && now - told > 20000000) break;
  }
  int64_t still_since = ip_now(), seen = atomic_load(&sf_main_count);
  while (!atomic_load(&sf_release)) {   /* polls by the flag, as compiled code does */
    poll(); ip_spin(100);
    int64_t c = atomic_load(&sf_main_count), now = ip_now();
    if (c != seen || atomic_load(&sf_w_back)) { seen = c; still_since = now; }
    else if (now - still_since > 3000000000LL) die("check_settle: the poll flag went down while a collection waited for the world to stop (a last owed look paid then): the collection waited for good", 0);
  }
  ip_value(t, 1);
}
static void sf_wbody(pa_fut *t) {
  atomic_store(&sf_w_started, 1);
  while (!atomic_load(&sf_release)) {
    if (atomic_load(&sf_w_mode) == 1) {
      atomic_store(&sf_w_in, 1);   /* holds: no poll, no look, until told */
      for (int64_t e = ip_now(); !atomic_load(&sf_w_poll) && !atomic_load(&sf_release) && ip_now() - e < 1000000000; ) sf_still(100000);   /* (a collection asked for meanwhile, by the watcher, waits for it, and nobody can tell it: another attempt) */
      if (atomic_load(&sf_w_poll)) { atomic_store(&sf_w_poll_at, ip_now()); atomic_store(&sf_w_polled, 1); poll(); atomic_store(&sf_w_back_at, ip_now()); atomic_store(&sf_w_back, 1); }
      atomic_store(&sf_w_mode, 2);
    } else { ip_spin(1000); poll(); }   /* (a collection may begin before the hold or behind it) */
  }
  ip_value(t, 2);
}
static void sf_fails(pa_task *t) { pa_x_raise_text(78, "pool_test: an outcome is fixed\n"); }
static void sf_short(pa_task *t) { ip_spin(1000); *(int64_t *)t->value = 1; }
static int stressed(void) { return getenv("PA68_GC") && strstr(getenv("PA68_GC"), "stress"); }
static void check_settle(int workers) {
  if (workers < 3 || reach_off() || stressed()) return;   /* (under the stress mode a collection is always due, and the flag stays up for that) */
  int built = 0; char *ds0 = pa_ds_top;
  for (int attempt = 0; attempt < 40 && !built; attempt++) {
    sf_x_started = sf_w_started = sf_x_mode = sf_x_in = sf_w_mode = sf_w_in = sf_w_poll = sf_w_polled = sf_w_back = sf_release = 0;
    sf_main_count = sf_w_poll_at = sf_w_back_at = sf_block_from = sf_block_to = 0;
    pa_fut **h = (pa_fut **)pa_ds_alloc(2 * sizeof *h);
    h[0] = pa_x_async(sf_xbody, NULL, NULL, 0, 50); h[1] = pa_x_async(sf_wbody, NULL, NULL, 0, 51);
    for (int64_t e = ip_now(); !(atomic_load(&sf_x_started) && atomic_load(&sf_w_started)) && ip_now() - e < 20000000000; ) poll();
    atomic_store(&sf_x_mode, 1); while (!atomic_load(&sf_x_in)) poll();
    atomic_store(&sf_w_mode, 1); while (!atomic_load(&sf_w_in)) poll();
    if (setjmp(pa_stop_jb) == 0) {   /* an outcome fixed while W runs: W owes a look, which it holds */
      int64_t r[2]; pa_group *g = pa_x_group_begin("DPAR", 52, 2);
      pa_x_spawn(g, sf_fails, NULL, NULL, 1, &r[0], 52); pa_x_spawn(g, sf_short, NULL, NULL, 2, &r[1], 52);
      pa_x_group_join(g);
      die("check_settle: the DPAR whose first unit fails did not fail", 0);
    }
    for (int i = 0; i < 100 && pa68_gc_due(); i++) { char *g = (char *)pa_heap_raw(16); g[0] = 0; poll(); }   /* (a collection that is due keeps the flag up anyway: not the case) */
    int64_t c0 = pa_gc_collections_so_far(), until = ip_now() + 5000000000LL;
    atomic_store(&sf_x_mode, 3);
    while (ip_now() < until && !(atomic_load(&sf_w_back) && pa_gc_collections_so_far() > c0)) {   /* polls until it has collected, W included */
      int64_t a = ip_now(); poll(); int64_t b = ip_now();
      atomic_fetch_add(&sf_main_count, 1);
      if (b - a > 2000000) { sf_block_from = a; sf_block_to = b; }
    }
    atomic_store(&sf_x_mode, 2); atomic_store(&sf_release, 1);
    pa_x_await(h[0], 53); pa_x_await(h[1], 54);
    built = atomic_load(&sf_w_back) && sf_block_from > 0 && sf_w_poll_at > sf_block_from && sf_w_poll_at < sf_block_to && sf_w_back_at >= sf_block_to - 1000000;
    pa_ds_top = ds0;
  }
  if (!built) die("check_settle: the case was not built in 40 attempts", 0);
  printf("check_settle: the flag stayed up\n");
}
/* ---- (X158, the review) the watcher's interval comes from the collection's own time, not from its wait for the world
   to stop: a collection that waited 300 ms for a worker in code that does not poll made the next request 15 s away, and
   a future nothing reaches, dropped behind it, ran on for that long.  Here it must be stopped within two seconds */
static _Atomic int wc_mode, wc_started; static _Atomic int64_t wc_beat;
static void wc_xbody(pa_fut *t) {
  atomic_store(&wc_started, 1);
  while (atomic_load(&wc_mode) == 0) ip_spin(1000);
  for (int64_t e = ip_now(); ip_now() - e < 300000000; ) { pa_x_cancel_poll(); sf_still(100000); }   /* 300 ms without a poll */
  while (atomic_load(&wc_mode) != 2) ip_spin(1000);
  ip_value(t, 3);
}
static void wc_ubody(pa_fut *t) { for (int64_t i = 0; ; i++) { if ((i & 1023) == 0) atomic_fetch_add(&wc_beat, 1); poll(); } ip_value(t, 0); }
static void check_waitcost(int workers) {
  if (workers < 2 || reach_off() || stressed()) return;
  int built = 0; char *ds0 = pa_ds_top;
  for (int attempt = 0; attempt < 5 && !built; attempt++) {
    wc_mode = wc_started = 0; wc_beat = 0;
    pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h);
    *h = pa_x_async(wc_xbody, NULL, NULL, 0, 55);
    for (int64_t e = ip_now(); !atomic_load(&wc_started) && ip_now() - e < 20000000000; ) poll();
    for (int i = 0; i < 100 && pa68_gc_due(); i++) { char *g = (char *)pa_heap_raw(16); g[0] = 0; poll(); }
    int64_t c0 = pa_gc_collections_so_far(), until = ip_now() + 5000000000LL, longest = 0;
    atomic_store(&wc_mode, 1);
    while (ip_now() < until && pa_gc_collections_so_far() == c0) { int64_t a = ip_now(); poll(); int64_t b = ip_now(); if (b - a > longest) longest = b - a; }
    atomic_store(&wc_mode, 2); pa_x_await(*h, 56);
    built = longest > 200000000;   /* (the collection waited for X: the case) */
    pa_ds_top = ds0;
  }
  if (!built) die("check_waitcost: the case was not built in 5 attempts", 0);
  pa_fut **l = (pa_fut **)pa_ds_alloc(sizeof *l);
  *l = pa_x_async(wc_ubody, NULL, NULL, 0, 57);
  for (int64_t n = 0; atomic_load(&wc_beat) == 0 && n < 4000; n++) ur_wait(1000000);
  *l = NULL; pa_ds_top = ds0;   /* dropped */
  int stopped = 0;
  pa_x_block_begin();
  int64_t before = atomic_load(&wc_beat);
  for (int n = 0; n < 40 && !stopped; n++) { struct timespec ts = { 0, 50000000 }; nanosleep(&ts, NULL); int64_t now = atomic_load(&wc_beat); stopped = now == before; before = now; }
  pa_x_block_end();
  if (!stopped) die("check_waitcost: a future nothing reaches ran on for two seconds behind a collection that waited for the world: its wait counted as its time", 0);
  printf("check_waitcost: stopped\n");
}

/* ---- (X159) a part split from a chunk has its first index published before it can run: where an iteration below that
   index fails, the outcome is fixed without the part (5.11.2) and the part is cancelled.  With the index unpublished
   (0) the part counted as lying below every failure, so the outcome waited for it, and a part whose iterations run
   until they are cancelled ran for good.  The case is built so: the loop has 1 + 16 x workers iterations; the
   creator's first chunk measures one (dearer than chunk_ns), so the rest is cut into 4 x workers chunks of four
   (chunk_ns over the time of one, plus one, is 1); the first iteration of the first chunk to begin (D) waits until
   every other chunk has run, so that workers are hungry when it ends, and is dearer than chunk_ns: the chunk is split
   behind it (D + 2 and D + 3 go); D + 1 waits until the part has begun and fails; the part runs until it is
   cancelled.  Two seconds of it are the failure of the check; an attempt in which nothing was split is repeated */
static _Atomic int64_t sp_first, sp_others; static _Atomic int sp_part_started;
static int64_t sp_n_others, sp_measure, sp_dear;
static void sp_body(pa_task *t) {
  for (int64_t k = t->index; k <= t->last; k++) {
    pa_task_index = k;
    if (t->kind == 3) { sf_still(sp_measure); continue; }   /* the creator's first chunk: the one iteration it measures */
    int64_t zero = 0; atomic_compare_exchange_strong(&sp_first, &zero, k);   /* (the first to get here is a chunk's first iteration) */
    int64_t d = atomic_load(&sp_first);
    if (k == d) {   /* dear, and the other chunks run meanwhile */
      for (int64_t e = ip_now(); atomic_load(&sp_others) < sp_n_others && ip_now() - e < 2000000000; ) ip_spin(100);
      for (int64_t e = ip_now(); ip_now() - e < sp_dear; ) ip_spin(100);
    } else if (k == d + 1) {   /* below the part's first index */
      for (int64_t e = ip_now(); !atomic_load(&sp_part_started) && ip_now() - e < 1000000000; ) ip_spin(100);
      pa_x_raise_text(79, "pool_test: an iteration below a split part fails\n");
    } else if (k == d + 2 || k == d + 3) {   /* the part, split from D: runs until it is cancelled */
      atomic_store(&sp_part_started, 1);
      if (!placed_right(t)) die("check_split_published: a part split from a chunk has the wrong depth or jump pointer", 0);   /* (X206) */
      for (int64_t e = ip_now(); ; ) {
        poll(); sf_still(10000);
        if (ip_now() - e > 2000000000) die("check_split_published: a part split from a chunk ran on for two seconds behind a failure below its first index: the outcome waited for it", 0);
      }
    } else { sf_still(1000); atomic_fetch_add(&sp_others, 1); }
  }
}
static void check_split_published(int workers) {
  if (workers < 2) return;   /* (one worker runs a loop in one call) */
  int64_t chunk = getenv("PA68_CHUNK_NS") ? atoll(getenv("PA68_CHUNK_NS")) : 20000, measure = getenv("PA68_MEASURE_NS") ? atoll(getenv("PA68_MEASURE_NS")) : 5000;
  sp_measure = 2 * (chunk > measure ? chunk : measure) + 20000; sp_dear = 2 * chunk > 1000000 ? 2 * chunk : 1000000;
  int64_t n = 1 + 16 * (int64_t)workers; sp_n_others = n - 5;
  int64_t *results = (int64_t *)calloc((size_t)n, sizeof *results);
  int built = 0, attempt = 0; char *ds0 = pa_ds_top;
  for (; attempt < 10 && !built; attempt++) {
    sp_first = sp_others = 0; sp_part_started = 0;
    if (setjmp(pa_stop_jb) == 0) {
      pa_dpar_for_args a = { sp_body, NULL, NULL, 1, 1, n, (char *)results, sizeof(int64_t), 57 };
      pa_x_dpar_for(&a);
      die("check_split_published: a loop whose iteration fails did not fail", 0);
    }
    pa_ds_top = ds0;
    if (pa_status != 79) die("check_split_published: the loop failed otherwise", 0);
    built = atomic_load(&sp_part_started);
  }
  free(results);
  if (!built) die("check_split_published: the case was not built in 10 attempts", 0);
  printf("check_split_published: the part was cancelled (attempts %d)\n", attempt);
}

/* ---- (X273) the join of a loop runs the least of its queued chunks first, also where parts split from others have been
   queued since.  A part went on top of the queue: with two of them there, the later one's index the lesser, the join
   took that one for the least, with the chunks before both still queued; where the failing iteration lies in
   those and the part runs until it is cancelled, nobody ever ran the failing one.  (Since then no chunk is split while others of its loop are queued either, so what is laid out here cannot come so:
   offer_test has the join's take against a model.)  Built with five workers: H runs until the
   end, G sleeps at the await of H (so workers are hungry, and none can take anything), A and B run the last two chunks of
   three iterations each.  Each splits its last iteration off behind its first one, A before B, and waits in its second
   to be cancelled; then the main thread, which has waited in the loop's first chunk, takes the next: iteration 5, which
   fails, must run (a part that has waited seven seconds for its cancellation is the failure of the check) */
enum { LF_N = 1 + 4 * 5 * 3 };
static _Atomic int lf_h, lf_a, lf_b, lf_both, lf_end; static int lf_late;
static void lf_hbody(pa_fut *t) { atomic_store(&lf_h, 1); while (!atomic_load(&lf_end)) ip_spin(1000); ip_value(t, 1); }
static void lf_gbody(pa_fut *t) {
  pa_fut **h = (pa_fut **)pa_ds_alloc(sizeof *h); *h = pa_x_async(lf_hbody, NULL, NULL, 0, 61);
  while (!atomic_load(&lf_h)) ip_spin(1000);
  pa_x_await(*h, 62); ip_value(t, 2);
}
static void lf_until(_Atomic int *f, const char *what) { for (int64_t e = ip_now(); !atomic_load(f); ) { ip_spin(100); if (ip_now() - e > 5000000000LL) die(what, 0); } }
static void lf_body(pa_task *t) {
  for (int64_t k = t->index; k <= t->last; k++) {
    pa_task_index = k;
    if (k == 1 && !lf_late) { sf_still(30000); continue; }                    /* dear enough for chunks of three */
    if (k == 1) { lf_until(&lf_a, "check_least_first: nobody has the last chunk"); lf_until(&lf_b, "check_least_first: nobody has the last chunk but one"); sf_still(5000000); continue; }   /* (cut beside this one: chunks of one age.  Then the rests of A and B are queued) */
    if (k == 5) pa_x_raise_text(80, "pool_test: an iteration of the second chunk fails\n");
    if (k == LF_N - 2) { lf_until(&lf_both, "check_least_first: nobody runs the last chunk but one"); sf_still(30000); continue; }   /* A's first: long enough for a split */
    if (k == LF_N - 5) { atomic_store(&lf_both, 1); lf_until(&lf_a, "check_least_first: the last chunk was not split"); sf_still(30000); continue; }   /* B's first */
    if (k == 2) { lf_until(&lf_b, "check_least_first: the last chunk but one was not split"); continue; }
    if (k <= 4) continue;
    if (k == LF_N - 1) atomic_store(&lf_a, 1);   /* (A goes on: its part is queued) */
    if (k == LF_N - 4) atomic_store(&lf_b, 1);
    for (int64_t e = ip_now(); ; ) { poll(); if (ip_now() - e > 7000000000LL) die("check_least_first: the join ran a part of a later chunk before the second one, whose failure would have ended it", (uint64_t)k); }
  }
}
static void check_least_first(int workers, int late) {   /* five */
  lf_late = late;
  char *ds0 = pa_ds_top; lf_h = lf_a = lf_b = lf_both = lf_end = 0;
  pa_fut **g = (pa_fut **)pa_ds_alloc(sizeof *g); *g = pa_x_async(lf_gbody, NULL, NULL, 0, 63);
  for (int64_t e = ip_now(); ; ) { int asleep = 0; for (int w = 1; w < workers; w++) asleep |= pa_x_test_asleep(w); if (asleep) break; poll(); if (ip_now() - e > 5000000000LL) die("check_least_first: G does not sleep", 0); }
  int64_t *results = (int64_t *)calloc(LF_N, sizeof *results);
  if (setjmp(pa_stop_jb) == 0) {
    pa_dpar_for_args a = { lf_body, NULL, NULL, 1, 1, LF_N, (char *)results, sizeof(int64_t), 64 };
    pa_x_dpar_for(&a); die("check_least_first: a loop whose iteration fails did not fail", 0);
  }
  if (pa_status != 80) die("check_least_first: the loop failed otherwise", (uint64_t)pa_status);
  atomic_store(&lf_end, 1); pa_x_await(*g, 65); free(results); pa_ds_top = ds0;
  printf("check_least_first: the failing iteration ran\n");
}
/* and what is split from a chunk is run whatever the other workers do: a part of a chunk that runs is a child again that waits,
   and with every other worker in a task that waits for its cancellation nobody came for it, where its iteration is the
   one whose failure would cancel them.  Six workers, G and H as above, and chunks of three iterations: the last one waits
   for its cancellation, on C.  A runs the one before it: its first iteration begins two units, which wait for theirs; it runs
   one, and the main thread, at the loop's join with no child of the loop queued, the other.  B runs 5 to 7: it splits 7 off,
   and 6 makes a future that never ends, which B would find first.  B must run 7, which fails, before it looks for
   anything else.  PA68_CHUNK_NS is two milliseconds, so that the chunks are of three on a busy machine too */
static _Atomic int pr_main, pr_seven, pr_begun; static pthread_t pr_thread;
static void pr_wait(uint64_t k) { for (int64_t e = ip_now(); ; ) { poll(); if (ip_now() - e > 7000000000LL) die("check_part_run: an iteration split from a chunk, whose failure would have ended this one, was never run", k); } }
static void pr_forever(pa_fut *t) { while (!atomic_load(&lf_end)) ip_spin(1000); ip_value(t, 3); }
static void pr_unit(pa_task *t) { if (pthread_equal(pthread_self(), pr_thread)) atomic_store(&pr_main, 1); pr_wait((uint64_t)t->index); }
static void pr_body(pa_task *t) {
  for (int64_t k = t->index; k <= t->last; k++) {
    pa_task_index = k;
    if (k == 1) sf_still(800000);                  /* the creator's first chunk: dear enough for a cut into chunks of three */
    else if (k == 2) { for (int64_t e = ip_now(); atomic_load(&pr_begun) < 3 && ip_now() - e < 200000000; ) ip_spin(100); }   /* (A, B and C have theirs) */
    else if (k == 7) { atomic_store(&pr_seven, 1); pa_x_raise_text(81, "pool_test: an iteration split from its chunk fails\n"); }
    else if (k == 5) { atomic_fetch_add(&pr_begun, 1); if (pthread_equal(pthread_self(), pr_thread)) continue; lf_until(&pr_main, "check_part_run: the main thread did not take the unit"); sf_still(3000000); }
    else if (k == 6) { pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f); *f = pa_x_async(pr_forever, NULL, NULL, 0, 67); *(pa_fut **)t->args = *f; }
    else if (k == 8) {
      atomic_fetch_add(&pr_begun, 1);
      int64_t r[2]; pa_group *g = pa_x_group_begin("DPAR", 68, 2);
      for (int i = 1; i <= 2; i++) pa_x_spawn(g, pr_unit, NULL, NULL, i, &r[i - 1], 68);
      pa_x_group_join(g);
    } else if (k > 8) { if (k == 11) atomic_fetch_add(&pr_begun, 1); pr_wait((uint64_t)k); }
  }
}
static void check_part_run(int workers) {   /* six */
  char *ds0 = pa_ds_top; int built = 0, attempt = 0;
  for (; attempt < 20 && !built; attempt++) {
    lf_h = lf_end = pr_main = pr_seven = pr_begun = 0; pr_thread = pthread_self();
    pa_fut **g = (pa_fut **)pa_ds_alloc(2 * sizeof *g); g[1] = NULL; g[0] = pa_x_async(lf_gbody, NULL, NULL, 0, 63);
    for (int64_t e = ip_now(); ; ) { int asleep = 0; for (int w = 1; w < workers; w++) asleep |= pa_x_test_asleep(w); if (asleep) break; poll(); if (ip_now() - e > 5000000000LL) die("check_part_run: G does not sleep", 0); }
    int64_t results[14];
    if (setjmp(pa_stop_jb) == 0) {
      pa_dpar_for_args a = { pr_body, NULL, g + 1, 1, 1, 13, (char *)results, sizeof(int64_t), 66 };
      pa_x_dpar_for(&a); die("check_part_run: a loop whose iteration fails did not fail", 0);
    }
    if (pa_status != 81 || !atomic_load(&pr_seven)) die("check_part_run: the loop failed otherwise", (uint64_t)pa_status);
    built = atomic_load(&pr_main);
    atomic_store(&lf_end, 1); pa_x_await(g[0], 65); pa_ds_top = ds0;
  }
  if (!built) die("check_part_run: the case was not built in 20 attempts", 0);
  printf("check_part_run: the iteration split from its chunk ran (attempts %d)\n", attempt);
}

/* the same for the units of a DPAR begun in an iteration of the loop: a part that is split from a chunk between two spawns has
   the same home, the main thread, and lay between the two units, so that the join took the second one for the least; it
   waits here until the first one's failure cancels it.  Five workers, H and G as above.  The main thread has the chunk [53 .. 55],
   Y and X the last two, so none is queued: X splits its own between the two spawns, or (late) its rest is taken meanwhile */
enum { UN = 61 };
static _Atomic int un_y, un_x, un_first, un_second, un_part; static int un_late;
static void un_unit(pa_task *t) {
  if (t->index == 1) pa_x_raise_text(82, "pool_test: the first unit fails\n");
  for (int64_t e = ip_now(); ; ) { poll(); if (ip_now() - e > 7000000000LL) die("check_least_unit: the join ran the second unit before the first one, whose failure would have ended it", 2); }
}
static void un_body(pa_task *t) {
  for (int64_t k = t->index; k <= t->last; k++) {
    pa_task_index = k;
    if (k == 1) sf_still(30000);
    else if (k == 52) { lf_until(&un_x, "check_least_unit: nobody has the last chunk"); lf_until(&un_y, "check_least_unit: nobody has the last chunk but one"); }
    else if (k == 53) {
      int64_t r[2]; pa_group *g = pa_x_group_begin("DPAR", 69, 2);
      pa_x_spawn(g, un_unit, NULL, NULL, 1, &r[0], 69); atomic_store(&un_first, 1);
      if (un_late) sf_still(3000000); else lf_until(&un_part, "check_least_unit: the last chunk was not split");   /* (long enough for a look of that thread) */
      pa_x_spawn(g, un_unit, NULL, NULL, 2, &r[1], 69); atomic_store(&un_second, 1); pa_x_group_join(g);
    } else if (k == UN - 2) { atomic_store(&un_x, 1); lf_until(&un_first, "check_least_unit: no unit is queued"); if (un_late) lf_until(&un_second, "check_least_unit: one unit is queued"); else sf_still(30000); }
    else if (k > 53) {
      if (k == UN - 5) atomic_store(&un_y, 1);
      if (k == UN - 1) atomic_store(&un_part, 1);
      for (int64_t e = ip_now(); ; ) { poll(); if (ip_now() - e > 9000000000LL) die("check_least_unit: an iteration was never cancelled", (uint64_t)k); }
    }
  }
}
static void check_least_unit(int workers, int late) {   /* five */
  char *ds0 = pa_ds_top; lf_h = lf_end = un_y = un_x = un_first = un_second = un_part = 0; un_late = late;
  pa_fut **g = (pa_fut **)pa_ds_alloc(sizeof *g); *g = pa_x_async(lf_gbody, NULL, NULL, 0, 63);
  for (int64_t e = ip_now(); ; ) { int asleep = 0; for (int w = 1; w < workers; w++) asleep |= pa_x_test_asleep(w); if (asleep) break; poll(); if (ip_now() - e > 5000000000LL) die("check_least_unit: G does not sleep", 0); }
  int64_t *results = (int64_t *)calloc(UN, sizeof *results);
  if (setjmp(pa_stop_jb) == 0) {
    pa_dpar_for_args a = { un_body, NULL, NULL, 1, 1, UN, (char *)results, sizeof(int64_t), 64 };
    pa_x_dpar_for(&a); die("check_least_unit: a loop whose iteration fails did not fail", 0);
  }
  if (pa_status != 82) die("check_least_unit: the loop failed otherwise", (uint64_t)pa_status);
  atomic_store(&lf_end, 1); pa_x_await(*g, 65); free(results); pa_ds_top = ds0;
  printf("check_least_unit: the unit that fails ran\n");
}
/* ---- (X273) a worker asleep at a wait above a loop takes part in the loop: while a task is queued that a sleeping worker's wait needs,
   and nobody who is awake is on his way to it, that worker is woken.  A loop of one iteration, for the cut, and of as many as
   there are workers, which meet: each waits until all have begun, so every worker must have come, the sleeping ones too.
   They were left asleep where some workers were idle when the chunks were queued: the last idle one woke nobody.
   Above the loop: a chain of pairs, at each of whose joins a worker sleeps that has run the short unit; or the main
   thread's await of the future the loop is in */
enum { SL_DEEP = 12 };
static _Atomic int sl_come, sl_begun[SL_DEEP + 1], sl_apart, sl_slept; static int sl_due, sl_workers;
static void sl_until(_Atomic int *f, int n, const char *what) { for (int64_t e = ip_now(); atomic_load(f) < n; ) { poll(); sched_yield(); if (ip_now() - e > 10000000000LL) die(what, (uint64_t)atomic_load(f)); } }
static void sl_body(pa_task *t) {
  for (int64_t k = t->index; k <= t->last; k++) { pa_task_index = k; if (k == 1) sf_still(100000); else { atomic_fetch_add(&sl_come, 1); sl_until(&sl_come, sl_due, "check_sleepers: iterations are queued, and a worker that may take one sleeps: begun are"); } }
}
static void sl_loop(int workers) {   /* once those above it sleep (all of them mostly: one woken for a unit further down may have it) */
  int n = 0; for (int64_t e = ip_now(); n < atomic_load(&sl_apart) && ip_now() - e < 50000000; ) { n = 0; for (int w = 0; w < workers; w++) n += pa_x_test_asleep(w); poll(); }
  atomic_fetch_add(&sl_slept, n);
  int64_t r[1]; pa_dpar_for_args a = { sl_body, NULL, NULL, 1, 1, workers + 1, (char *)r, 0, 71 }; pa_x_dpar_for(&a);
}
typedef struct { int depth, workers; pthread_t creator; } sl_level;
static void sl_pairs(int depth, int workers);
static void sl_unit(pa_task *t) {
  sl_level l = *(sl_level *)t->args;
  if (t->index == 1) { sl_until(&sl_begun[l.depth], 1, "check_sleepers: nobody takes the second unit"); return; }
  if (!pthread_equal(pthread_self(), l.creator)) atomic_fetch_add(&sl_apart, 1);   /* (then its creator runs the short one, and sleeps) */
  atomic_store(&sl_begun[l.depth], 1); sl_pairs(l.depth - 1, l.workers);
}
static void sl_pairs(int depth, int workers) {
  if (depth == 0) { sl_loop(workers); return; }
  int64_t r[1]; pa_group *g = pa_x_group_begin("DPAR", 72, 2);
  for (int i = 1; i <= 2; i++) { sl_level *l = (sl_level *)pa_heap_raw(sizeof *l); *l = (sl_level){ depth, workers, pthread_self() }; pa_x_spawn(g, sl_unit, NULL, l, i, &r[0], 72); }
  pa_x_group_join(g);
}
static void sl_future(pa_fut *t) { atomic_store(&sl_begun[0], 1); atomic_store(&sl_apart, 1); sl_loop(sl_workers); ip_value(t, 1); }
/* what the main thread's wait needs lies in the queue of another worker under the tasks of a future that this one runs in place: three
   workers beside those that are kept busy.  V has the loop's second iteration, which awaits a future of its own with a loop
   in it, whose iterations wait for the third one of the outer loop; the main thread comes to its join behind that */
static _Atomic int hd_under, hd_third, hd_apart; static pthread_t hd_main;
static void hd_inner(pa_task *t) { for (int64_t k = t->index; k <= t->last; k++) { pa_task_index = k; if (k == 1) sf_still(100000); else { atomic_store(&hd_under, 1); sl_until(&hd_third, 1, "check_sleepers: a task the main thread's wait needs is queued under those of a future, and it sleeps"); } } }
static void hd_future(pa_fut *t) { int64_t r[1]; pa_dpar_for_args a = { hd_inner, NULL, NULL, 1, 1, 4, (char *)r, 0, 73 }; pa_x_dpar_for(&a); ip_value(t, 1); }
static void hd_body(pa_task *t) {
  for (int64_t k = t->index; k <= t->last; k++) {
    pa_task_index = k;
    if (k == 1) sf_still(100000);
    else if (k == 2) { pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f); *f = pa_x_async(hd_future, NULL, NULL, 0, 74); pa_x_await(*f, 75); }
    else atomic_store(&hd_third, 1);
  }
}
static void hd_unit(pa_task *t) {
  if (t->index == 1) { sl_until(&hd_under, 1, "check_sleepers: the future's loop is not cut"); return; }
  if (!pthread_equal(pthread_self(), hd_main)) atomic_store(&hd_apart, 1);
  int64_t r[1]; pa_dpar_for_args a = { hd_body, NULL, NULL, 1, 1, 3, (char *)r, 0, 76 }; pa_x_dpar_for(&a);
}
static void check_sleepers(int workers) {
  if (workers < 2 || (getenv("PA68_CHUNK_NS") && atoll(getenv("PA68_CHUNK_NS")) > 20000)) return;
  sl_slept = 0;
  for (int k = 0; k < 12; k++) {
    int deep = 1 + k % SL_DEEP; if (deep > workers - 1) deep = workers - 1;
    sl_due = workers; sl_come = sl_apart = 0; for (int d = 0; d <= SL_DEEP; d++) sl_begun[d] = 0;
    sl_pairs(deep, workers); poll();
    sl_come = sl_apart = sl_begun[0] = 0; sl_workers = workers; char *ds0 = pa_ds_top;
    pa_fut **f = (pa_fut **)pa_ds_alloc(sizeof *f); *f = pa_x_async(sl_future, NULL, NULL, 0, 77); sl_until(&sl_begun[0], 1, "check_sleepers: nobody takes the future"); pa_x_await(*f, 78); pa_ds_top = ds0;
  }
  if (atomic_load(&sl_slept) < 12) die("check_sleepers: hardly a worker slept above a loop in 24 attempts", (uint64_t)atomic_load(&sl_slept));
  int built = 0, attempt = 0;
  for (; workers >= 3 && workers <= 16 && attempt < 20 && !built; attempt++) {
    char *ds0 = pa_ds_top; lf_end = hd_under = hd_third = hd_apart = 0; hd_main = pthread_self();
    pa_fut **h = (pa_fut **)pa_ds_alloc((size_t)workers * sizeof *h); for (int k = 0; k < workers; k++) h[k] = NULL;
    for (int k = 0; k < workers - 2; k++) { lf_h = 0; h[k] = pa_x_async(lf_hbody, NULL, NULL, 0, 79); lf_until(&lf_h, "check_sleepers: a worker is not kept busy"); }
    int64_t r[1]; pa_group *g = pa_x_group_begin("DPAR", 80, 2);
    for (int i = 1; i <= 2; i++) pa_x_spawn(g, hd_unit, NULL, NULL, i, &r[0], 80);
    pa_x_group_join(g); built = atomic_load(&hd_apart);
    atomic_store(&lf_end, 1); for (int k = 0; k < workers - 2; k++) pa_x_await(h[k], 81);
    pa_ds_top = ds0;
  }
  if (attempt > 0 && !built) die("check_sleepers: the task under a future's was not laid out in 20 attempts", 0);
  printf("check_sleepers: whoever slept above a loop took part in it (%d times; under a future's tasks: attempts %d)\n", atomic_load(&sl_slept), attempt);
}

/* ---- (V8a's review) a loop cancelled among its marked iterations begins none of them any more: each chunk of marks looks
   between two of them, as a chunk of a loop does between two parts, and a chunk not begun is dropped.  No program can tell
   the look from its absence but by the time.  Two units of a DPAR: the second's loop has 200 marks, no two neighbours;
   those begun wait until the first unit has failed, and 20 ms more, in which its failure cancels the second.  Behind that
   none may begin; an attempt in which one did (the failing worker lost its processor meanwhile) is repeated */
enum { MC_N = 401, MC_MARKS = 200 };
static _Atomic int mc_begun; static _Atomic int64_t mc_over, mc_late; static int64_t mc_measure;
static void mc_body(pa_task *t) {
  if (t->kind != 4) { sf_still(mc_measure); return; }   /* the creator's first chunk: the one iteration it measures */
  for (int64_t k = t->index; k <= t->last; k++) {
    pa_task_index = k;
    if (atomic_load(&mc_over) && ip_now() >= atomic_load(&mc_over)) atomic_fetch_add(&mc_late, 1);
    atomic_store(&mc_begun, 1);
    for (int64_t e = ip_now(); (!atomic_load(&mc_over) || ip_now() < atomic_load(&mc_over)) && ip_now() - e < 4000000000; ) sf_still(1000);   /* (no poll: a body need not have one) */
  }
}
static int mc_answer(const pa_dpar_for_args *a, int64_t done, int64_t **marks, int64_t *count) {
  int64_t *m = (int64_t *)malloc(MC_MARKS * sizeof *m), k = 0; if (!m) abort();
  for (int64_t i = a->count + 1 - 2 * MC_MARKS + (a->count & 1 ? 0 : 1); i <= a->count; i += 2) if (i > done) m[k++] = i;   /* (the last MC_MARKS even ones) */
  if (k < 2) { free(m); return 0; }
  *marks = m; *count = k; return 2;
}
static void mc_unit(pa_task *t) {
  if (t->index == 1) {   /* fails when the other's marked iterations have begun */
    /* (no poll here either: a collection begun at one waits for the other's iterations, and those for this unit) */
    for (int64_t e = ip_now(); !atomic_load(&mc_begun) && ip_now() - e < 4000000000; ) sf_still(1000);
    atomic_store(&mc_over, ip_now() + 20000000);
    pa_x_raise_text(78, "pool_test: a unit beside a loop's marked iterations fails\n");
  }
  int64_t *results = (int64_t *)t->args;
  pa_dpar_for_args a = { mc_body, NULL, NULL, 1, 1, MC_N, (char *)results, sizeof(int64_t), 58 };
  pa_x_dpar_for_dev(&a, &device_entry, NULL, NULL);
}
static void check_marked_cancelled(int workers) {
  if (workers < 2) return;   /* (one worker runs the first unit before the second) */
  int64_t chunk = getenv("PA68_CHUNK_NS") ? atoll(getenv("PA68_CHUNK_NS")) : 20000, measure = getenv("PA68_MEASURE_NS") ? atoll(getenv("PA68_MEASURE_NS")) : 5000;
  mc_measure = 2 * (chunk > measure ? chunk : measure) + 20000;
  uint8_t on = pa_vec_on, bodies = pa_vec_bodies; pa_vec_on = pa_vec_bodies = 1;
  int64_t *results = (int64_t *)calloc(MC_N, sizeof *results), units[2]; int right = 0, built = 0, attempt = 0; char *ds0 = pa_ds_top;
  for (; attempt < 10 && !right; attempt++) {
    mc_begun = 0; mc_over = mc_late = 0;
    if (setjmp(pa_stop_jb) == 0) {
      pa_group *g = pa_x_group_begin("DPAR", 59, 2);
      for (int i = 1; i <= 2; i++) pa_x_spawn(g, mc_unit, NULL, results, i, &units[i - 1], 59);
      pa_x_group_join(g);
      die("check_marked_cancelled: a clause whose unit fails did not fail", 0);
    }
    pa_ds_top = ds0;
    if (pa_status != 78) die("check_marked_cancelled: the clause failed otherwise", 0);
    if (!atomic_load(&mc_begun)) continue;   /* (the second unit had not begun its marks: no case) */
    built = 1; right = atomic_load(&mc_late) == 0;
  }
  free(results); pa_vec_on = on; pa_vec_bodies = bodies;
  if (!built) die("check_marked_cancelled: the case was not built in 10 attempts", 0);
  if (!right) die("check_marked_cancelled: marked iterations began in a loop cancelled long before, in each of 10 attempts", 0);
  printf("check_marked_cancelled: none began behind the cancellation (attempts %d)\n", attempt);
}
/* a chunk of marks is split where its iterations turn out dear, by the rule of the loop's other chunks: each marked iteration
   runs once, with its own control value, and none without a mark does (it has the device's result).  A program has the same
   values where an iteration runs twice, or an unmarked one too.  The creator's first chunk is cheap, so the marks are its
   alone; each then takes 100 microseconds, and the workers have nothing else to do */
enum { MS_N = 100000 };
static _Atomic int ms_ran[MS_N + 1], ms_parts; static _Atomic(pa_task *) ms_first;
static void ms_body(pa_task *t) {
  int64_t control = t->control;
  for (int64_t k = t->index; k <= t->last; k++, control += t->by) {
    pa_task_index = k; atomic_fetch_add(&ms_ran[k], 1);
    if (control != 7 - 3 * (k - 1)) die("check_marked_split: an iteration has another's control value", (uint64_t)k);
    if (t->kind == 3) continue;
    pa_task *none = NULL; if (!atomic_compare_exchange_strong(&ms_first, &none, t) && none != t) atomic_store(&ms_parts, 1);
    sf_still(100000);
  }
}
static void check_marked_split(int workers) {
  if (workers < 2) return;
  uint8_t on = pa_vec_on, bodies = pa_vec_bodies; pa_vec_on = pa_vec_bodies = 1;
  int64_t *results = (int64_t *)calloc(MS_N, sizeof *results); int attempt = 0; atomic_store(&ms_parts, 0);
  for (; attempt < 10 && !atomic_load(&ms_parts); attempt++) {
    for (int k = 0; k <= MS_N; k++) atomic_store(&ms_ran[k], 0);
    atomic_store(&ms_first, NULL);
    pa_dpar_for_args a = { ms_body, NULL, NULL, 7, -3, MS_N, (char *)results, sizeof(int64_t), 60 };
    pa_x_dpar_for_dev(&a, &device_entry, NULL, NULL);
    int done = 1; while (done <= MS_N && atomic_load(&ms_ran[done])) done++;   /* (the first chunk's end) */
    for (int k = done; k <= MS_N; k++) {
      int ran = atomic_load(&ms_ran[k]), marked = k % 2 == 0 && k > MS_N - 2 * MC_MARKS;
      if (ran != marked) die(marked ? "check_marked_split: a marked iteration ran not once" : "check_marked_split: an iteration ran that the device had computed", (uint64_t)k);
    }
  }
  free(results); pa_vec_on = on; pa_vec_bodies = bodies;
  if (!atomic_load(&ms_parts)) die("check_marked_split: no other task took a part of twenty milliseconds of marks in 10 attempts", 0);
  printf("check_marked_split: each ran once, in parts (attempts %d)\n", attempt);
}

/* ---- (X206) a sleeper more than sixteen levels above the task queued (the review of X206, P8): the main thread sleeps
   at the join of a group whose other unit goes down a chain of groups of one unit on the other worker; forty levels
   below, two units are queued, and the creator runs the first, which waits for the second: the main thread alone can
   run it.  Beyond sixteen steps the push asks the sleepers' row (wake_choice, sleeping_on); a sleeper missing from it
   sleeps to the join's end, and the creator runs the second unit after the first has given up waiting (two seconds).
   (Woken by the first unit's push it may take that one, and the creator the second: X273.)
   Two workers; each unit of the outer group takes its part by the thread it runs on, and the chain waits until the
   main thread is asleep (pa_x_test_asleep) before the push */
#define FS_LEVELS 40
static _Atomic int fs_bottom, fs_u2_done; static _Atomic uintptr_t fs_u1_thread, fs_u2_thread; static uintptr_t fs_main;
static void fs_u1(pa_task *t) { atomic_store(&fs_u1_thread, (uintptr_t)pthread_self()); for (int64_t e = ip_now(); !atomic_load(&fs_u2_done) && ip_now() - e < 2000000000LL; ) ip_spin(1000); *(int64_t *)t->value = 1; }
static void fs_u2(pa_task *t) { atomic_store(&fs_u2_thread, (uintptr_t)pthread_self()); atomic_store(&fs_u2_done, 1); *(int64_t *)t->value = 2; }
static void fs_level(pa_task *t) {
  int level = (int)(intptr_t)t->args; int64_t results[2];
  if (level < FS_LEVELS) {
    pa_group *g = pa_x_group_begin("DPAR", 31, 1);
    pa_x_spawn(g, fs_level, NULL, (void *)(intptr_t)(level + 1), 1, &results[0], 31);
    pa_x_group_join(g);
  } else {
    atomic_store(&fs_bottom, 1);
    for (int64_t e = ip_now(); !pa_x_test_asleep(0) && ip_now() - e < 5000000000LL; ) ip_spin(1000);
    pa_group *g = pa_x_group_begin("DPAR", 32, 2);
    pa_x_spawn(g, fs_u1, NULL, NULL, 1, &results[0], 32);
    pa_x_spawn(g, fs_u2, NULL, NULL, 2, &results[1], 32);
    pa_x_group_join(g);
  }
  *(int64_t *)t->value = 1;
}
static void fs_top(pa_task *t) {   /* on the main thread: wait for the chain's bottom, then to the join; elsewhere: the chain */
  if ((uintptr_t)pthread_self() == fs_main) { for (int64_t e = ip_now(); !atomic_load(&fs_bottom) && ip_now() - e < 5000000000LL; ) ip_spin(100); *(int64_t *)t->value = 1; }
  else fs_level(t);
}
static void check_far_sleeper(int workers) {
  if (workers != 2) return;
  fs_main = (uintptr_t)pthread_self(); fs_bottom = 0; fs_u2_done = 0; fs_u2_thread = 0;
  int64_t results[2];
  pa_group *g = pa_x_group_begin("DPAR", 30, 2);
  for (int i = 1; i <= 2; i++) pa_x_spawn(g, fs_top, NULL, (void *)(intptr_t)1, i, &results[i - 1], 30);
  pa_x_group_join(g);
  if (!atomic_load(&fs_bottom)) die("check_far_sleeper: the chain was not built (both units on one thread)", 0);
  if (atomic_load(&fs_u2_thread) != fs_main && atomic_load(&fs_u1_thread) != fs_main) die("check_far_sleeper: the main thread, asleep forty levels above a unit only it could run, was not woken (wake_choice: sleeping_on)", 0);
  printf("check_far_sleeper: the main thread was woken forty levels up\n");
}

int main(int argc, char **argv) {
  uint64_t seed = argc > 1 ? strtoull(argv[1], NULL, 0) : 1; long rounds = argc > 2 ? atol(argv[2]) : 1000;
  if (argc > 3) max_depth = atoi(argv[3]);
  if (argc > 4) max_spin = atol(argv[4]);
  if (getenv("HARNESS_FOREVER")) forever_limit = atoll(getenv("HARNESS_FOREVER"));
  if (getenv("HARNESS_FINITE")) finite_limit = atoll(getenv("HARNESS_FINITE"));
  if (getenv("HARNESS_NO_LEAVE")) with_leave = 0;
  if (getenv("HARNESS_DEVICE")) { with_device = atoi(getenv("HARNESS_DEVICE")); pa_vec_on = pa_vec_bodies = with_device != 2; if (!with_device) die("HARNESS_DEVICE is 1, 2 or 3", 0); }   /* (V7b) */
  if (!getenv("PA68_WORKERS") || atoi(getenv("PA68_WORKERS")) == 1) unit_mode_of_left = ANY_FINITE;
  pa_init(); pa_pos_hook = hook_pos; pa_x_session_begin(); pa_x_pool_collects();   /* (X158: the harness collects at its polls, so the pool may ask for collections) */
  if (getenv("HARNESS_LEAST")) { int k = atoi(getenv("HARNESS_LEAST")); if (k == 2) check_part_run(6); else if (k > 3) check_least_unit(5, k == 5); else check_least_first(5, k == 3); fflush(stdout); return 0; }   /* (X273) alone: 1 and 4 with PA68_WORKERS=5, 2 with PA68_WORKERS=6 PA68_CHUNK_NS=2000000; PA68_LATE_NS a second, so that nobody but the chunks' own workers splits them; 3 as 1 and 5 as 4, the loop cut, the chunk's rest taken by the thread that takes what is late (PA68_LATE_NS as it is) */
  if (getenv("PA68_WORKERS") && atoi(getenv("PA68_WORKERS")) != 1 && !getenv("HARNESS_NO_ORDER")) check_order();   /* (one worker runs a future at its await) */
  int devnull = open("/dev/null", O_WRONLY); int saved_err = dup(2); dup2(devnull, 2);   /* the failures' texts */
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_INPLACE")) for (int mode = 0; mode < 3; mode++) check_inplace(atoi(getenv("PA68_WORKERS")), mode);
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_REACH")) check_unreached(atoi(getenv("PA68_WORKERS")));
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_REACH")) check_unreached_inplace(atoi(getenv("PA68_WORKERS")));
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_REACH")) check_unreached_alone(atoi(getenv("PA68_WORKERS")));
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_REACH")) check_stale(atoi(getenv("PA68_WORKERS")));
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_REACH")) check_settle(atoi(getenv("PA68_WORKERS")));
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_REACH")) check_waitcost(atoi(getenv("PA68_WORKERS")));
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_SPLIT")) check_split_published(atoi(getenv("PA68_WORKERS")));
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_SPLIT")) { check_marked_cancelled(atoi(getenv("PA68_WORKERS"))); check_marked_split(atoi(getenv("PA68_WORKERS"))); }   /* (V8a) */
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_SLEEPER")) { check_far_sleeper(atoi(getenv("PA68_WORKERS"))); check_sleepers(atoi(getenv("PA68_WORKERS"))); }   /* (X206, X273) */
  static volatile long round; static volatile int expected; static volatile int64_t value; static inst *volatile round_inst;
  long fails = 0, oks = 0;
  char *ds0 = pa_ds_top;
  for (round = 0; round < rounds; round++) {
    uint64_t key = mix(seed * 1000003ULL + (uint64_t)round);
    int mode = (mix(key ^ 0x5555) % 100) < 45 ? FAIL : SUCCEED, st;
    value = eval(key, 0, mode, &st); expected = st;
    round_inst = new_inst(0);
    if (setjmp(pa_stop_jb) == 0) {
      int64_t v = run_node(key, 0, mode, round_inst);
      if (expected != 0) die("the user task got a value where a failure was to be raised", key);
      if (v != value) die("the user task got a wrong value", key);
      oks++;
    } else {
      pa_ds_top = ds0;
      if (expected == 0) die("a failure was raised in the user task where a value was expected", key);
      if (pa_status != expected) { char b[120]; snprintf(b, sizeof b, "the failure selected is not the least one's (status %d, expected %d)", pa_status, expected); die(b, key); }
      fails++; atomic_fetch_add(&n_fail_joins, 1);
    }
    atomic_store(&round_inst->joined, 1);
    poll();
  }
  dup2(saved_err, 2);
  if (with_device == 3) printf("pool_test: the device answered: nothing %lld, all %lld, marked %lld (%lld iterations), a part %lld, lost %lld\n", (long long)n_device_answer[0], (long long)n_device_answer[1],
                                (long long)n_device_answer[2], (long long)n_device_marks, (long long)n_device_answer[3], (long long)n_device_answer[4]);
  int waited = 0; while (waited < 1000 && atomic_load(&n_turns) != atomic_load(&n_offered)) usleep(10000), waited++, poll();   /* (a loop of a future that nobody awaits ends beside this; the poll, for a collection that one of the others begins waits for this thread) */
  if (atomic_load(&n_turns) != atomic_load(&n_offered)) die("the layer was not told of the end of every loop that it was asked about", (uint64_t)atomic_load(&n_turns));
  if (with_device) printf("pool_test: the layer was told of %lld turns, %lld with a halt for a collection in them\n", (long long)atomic_load(&n_turns), (long long)atomic_load(&n_turns_stood));
  printf("pool_test ok: seed %llu rounds %ld: %ld values, %ld failures; groups %lld leaves %lld futures %lld waiting-for-cancellation %lld (gave up %lld) device-asked %lld\n", (unsigned long long)seed, rounds, oks, fails,
         (long long)n_groups, (long long)n_leaves, (long long)n_futures, (long long)n_forever, (long long)n_cancel_seen, (long long)atomic_load(&n_device_asked));
  printf("  groups left by a failing task %lld, tasks waiting for cancellation with a group begun %lld\n", (long long)n_left, (long long)n_open_forever);
  fflush(stdout);
  return 0;
}
