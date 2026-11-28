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
#include <time.h>
#include "pa68rt.h"
static const char *pa_pos(int64_t node) { static __thread char b[32]; snprintf(b, sizeof b, "h:%lld", (long long)node); return b; }
static const char *hook_pos(int64_t node) { return pa_pos(node); }
extern void pa_x_collect(void);
extern void pa_x_session_begin(void);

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
static void die(const char *what, uint64_t key) { char b[200]; int n = snprintf(b, sizeof b, "POOL TEST FAIL: %s (key %llx)\n", what, (unsigned long long)key); if (write(1, b, (size_t)n)) {} if (getenv("HARNESS_ABORT")) abort(); _exit(99); }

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
static void child_run(pa_task *t) {   /* a DPAR unit */
  args_t *a = (args_t *)t->args; check_args(a);
  inst *in = a->in; int i = (int)t->index;
  if (gone(in)) die("a child starts after its group's join returned", a->key);
  if (atomic_fetch_add(&in->ran[i], 1) != 0) die("a child ran twice", a->key);
  int64_t v = run_node(a->key, (int)a->depth, (int)a->mode, in);
  check_args((args_t *)t->args);
  *(int64_t *)t->value = v;
}
typedef struct { uint64_t magic, key; int64_t depth; int fail_at, n; inst *in; pa_fut *handle; int shared; } for_args;
static void for_body(pa_task *t) {   /* a chunk of a DPAR FOR as the compiled chunk routine runs it: the iterations t->index to t->last, the index of each written to pa_task_index, the control stepping by t->by, the value into its element of t->results */
  int64_t lo = t->index, hi = t->last, control = t->control, by = t->by; char *results = t->results;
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
    for (int i = 1; i <= s.n; i++) pa_x_spawn(g, child_run, NULL, new_args(sub(key, (uint64_t)i), depth + 1, child_mode(&s, i), in, NULL), i, &in->results[i], 1);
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
    pa_x_dpar_for(&a);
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

int main(int argc, char **argv) {
  uint64_t seed = argc > 1 ? strtoull(argv[1], NULL, 0) : 1; long rounds = argc > 2 ? atol(argv[2]) : 1000;
  if (argc > 3) max_depth = atoi(argv[3]);
  if (argc > 4) max_spin = atol(argv[4]);
  if (getenv("HARNESS_FOREVER")) forever_limit = atoll(getenv("HARNESS_FOREVER"));
  if (getenv("HARNESS_FINITE")) finite_limit = atoll(getenv("HARNESS_FINITE"));
  if (getenv("HARNESS_NO_LEAVE")) with_leave = 0;
  if (!getenv("PA68_WORKERS") || atoi(getenv("PA68_WORKERS")) == 1) unit_mode_of_left = ANY_FINITE;
  pa_init(); pa_pos_hook = hook_pos; pa_x_session_begin();
  if (getenv("PA68_WORKERS") && atoi(getenv("PA68_WORKERS")) != 1 && !getenv("HARNESS_NO_ORDER")) check_order();   /* (one worker runs a future at its await) */
  int devnull = open("/dev/null", O_WRONLY); int saved_err = dup(2); dup2(devnull, 2);   /* the failures' texts */
  if (getenv("PA68_WORKERS") && !getenv("HARNESS_NO_INPLACE")) for (int mode = 0; mode < 3; mode++) check_inplace(atoi(getenv("PA68_WORKERS")), mode);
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
  printf("pool_test ok: seed %llu rounds %ld: %ld values, %ld failures; groups %lld leaves %lld futures %lld waiting-for-cancellation %lld (gave up %lld)\n", (unsigned long long)seed, rounds, oks, fails,
         (long long)n_groups, (long long)n_leaves, (long long)n_futures, (long long)n_forever, (long long)n_cancel_seen);
  printf("  groups left by a failing task %lld, tasks waiting for cancellation with a group begun %lld\n", (long long)n_left, (long long)n_open_forever);
  fflush(stdout);
  return 0;
}
