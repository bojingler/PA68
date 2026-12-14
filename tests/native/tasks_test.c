/* tasks_test.c: (X206) the answers of rt/c/pa68tasks.h against the walks they replace, on random trees of task records
   (records made here, not by the pool): every walk is written out below as the pool had it before X206.
   - where a task stands: its depth, the depth of the nearest future at or above it and the ancestor at every depth
     (ancestor_at), also for a task placed again among other parents (split_rest);
   - needed_by against the walk from t up to root;
   - wake_choice against the walk from a task up to the first announced sleeper or future, with workers announced at
     tasks, announcements withdrawn (a negative or zero word while the row still names the task: the moments of
     sleep_at between the two stores) and rows naming tasks no worker sleeps at, at depths below and beyond the sixteen
     steps;
   - task_cancelled against the model (a task is cancelled when a task at or above it was marked by a pass, or was made in
     a run of a future given up), over a sequence of passes as the pool makes them (doom: the children of one creator,
     the log entry the creator's depth + 1; a run given up: the run's depth; the futures nothing reaches: 0) with
     questions between them, and with notes of older counts written where a walk that began before a pass would write
     them (on tasks not cancelled at that count); after every step no mark is on a task the model does not cancel and no
     note claims a count at which the model cancels the task; the log (here eight entries, so that its older half goes
     often) answers marked_after as the list of every pass does, or says it does not know for a count below its floor;
     a second recursion asks while the passes come up the first (the recent passes, here six of them); questions also
     while a pass marks (the count odd), before and after its marks, and no task answered cancelled is answered not
     cancelled by a later question (the concurrent judge of the review asks it by when answers return: a question begun
     before a pass's marks may return 0 after another returned 1, which is no defect); an ask's budget
     here two steps beyond the depth of the task asked, so that it is spent often; the notes a walk gives the parent of
     the task it ended at are held against the model with every other note.
   Usage: tasks_test [SEED [ROUNDS]] */
#define PA_PROGRAM 1
#define PA_MARKS_CAP 8
#define PA_PASSES_CAP 6
#define PA_ASK_STEPS 2
#define PA_PASSES_NEWEST 2   /* (the passes since a note looked at the newest two first, the rest the oldest first) */
static long seen[18];   /* the paths of pa68tasks.h taken (PA_TASKS_SEEN): every one must be */
#define PA_TASKS_SEEN(k) (seen[k]++)
#include "pa68rt.h"
#include "pa68tasks.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint64_t seed = 88172645463325252ull;
static uint64_t rnd(void) { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; return seed; }
static int64_t below(int64_t n) { return n > 0 ? (int64_t)(rnd() % (uint64_t)n) : 0; }
static int chance(int percent) { return below(100) < percent; }
static long checks = 0, failures = 0;
#define CHECK(c, ...) do { checks++; if (!(c)) { failures++; if (failures <= 20) { printf("tasks_test FAIL: "); printf(__VA_ARGS__); printf("\n"); } } } while (0)

#define N 3000
#define CH 400   /* a worker's chain, in the records behind the tree's: rec[N .. N + CH - 1] */
static pa_task *rec;   /* rec[0] is the user task: no parent, depth 0 */
static int64_t ix(const pa_task *t) { return t ? (int64_t)(t - rec) : -1; }

/* ---- the walks as they stood ---- */
static int64_t walk_depth(const pa_task *t) { int64_t d = 0; for (; t->parent; t = t->parent) d++; return d; }
static int64_t walk_futd(const pa_task *t) { for (; t; t = t->parent) if (t->kind == 0 || !t->parent) return walk_depth(t); return 0; }
static const pa_task *walk_ancestor(const pa_task *t, int64_t depth) { int64_t d = walk_depth(t); if (depth > d || depth < 0) return NULL; for (; d > depth; d--) t = t->parent; return t; }
static int walk_needed(const pa_task *t, const pa_task *root) { for (; t != root; t = t->parent) if (!t || t->kind == 0) return 0; return 1; }
static const pa_task *walk_wake(const pa_task *a, int *what) {
  *what = 0;
  for (; a; a = a->parent) {
    if (a->sleeper > 0) { *what = 1; return a; }
    if (a->kind == 0) { *what = 2; return a; }
  }
  return NULL;
}

static const pa_task *computation(const pa_task *t) { return t == &rec[0] ? NULL : t->kind == 0 ? t : (const pa_task *)(t->owner & ~PA_HIDDEN); }   /* (computation_of of pa68par.c) */
/* a tree: mostly long chains (a recursion), with branches, futures (kind 0) at the given rate, the user task's kind 0 or not */
static void build(int future_percent, int root_future, int branch_percent) {
  memset(rec, 0, N * sizeof *rec);
  rec[0].kind = 0;   /* (the user task's record is a future, kind 0; root_future: whether its children are made as its owner names them) */
  (void)root_future;
  for (int64_t i = 1; i < N; i++) {
    pa_task *t = &rec[i];
    t->kind = chance(future_percent) ? 0 : (int)(1 + below(2));
    t->parent = chance(branch_percent) ? &rec[below(i)] : &rec[i - 1];
    place_task(t);
    if (chance(3)) { t->parent = &rec[below(i)]; place_task(t); }   /* placed again among other parents (split_rest) */
    t->owner = (uintptr_t)(t->kind == 0 ? NULL : computation(t->parent)) | PA_HIDDEN;   /* as new_task makes it */
    if (chance(2)) t->flags |= PA_TASK_INCB;   /* (X215) made inside a callback of its creator: a boundary of the cancellation */
  }
}

static void test_places(void) {
  for (int64_t i = 0; i < N; i++) {
    const pa_task *t = &rec[i];
    if (i > 0) { CHECK(t->depth == walk_depth(t), "depth of %ld: %ld, walked %ld", (long)i, (long)t->depth, (long)walk_depth(t));
                 CHECK(task_futd(t) == walk_futd(t), "futd of %ld: %ld, walked %ld", (long)i, (long)task_futd(t), (long)walk_futd(t)); }
    for (int k = 0; k < 8; k++) {
      int64_t d = k == 0 ? 0 : k == 1 ? t->depth : k == 2 ? t->depth + 1 : below(t->depth + 1);
      CHECK(ancestor_at(t, d) == walk_ancestor(t, d), "ancestor of %ld at %ld: %ld, walked %ld", (long)i, (long)d, (long)ix(ancestor_at(t, d)), (long)ix(walk_ancestor(t, d)));
    }
  }
}

static void test_needed(void) {
  for (int k = 0; k < 20000; k++) {
    const pa_task *t = &rec[below(N)], *root;
    switch (below(4)) {
    case 0: root = &rec[below(N)]; break;
    case 1: root = t; break;
    case 2: root = walk_ancestor(t, below(t->depth + 1)); break;
    default: root = walk_ancestor(t, t->depth > 20 ? t->depth - 1 - below(20) : 0); break;
    }
    CHECK(needed_by(t, root) == walk_needed(t, root), "needed_by (%ld, %ld): %d, walked %d", (long)ix(t), (long)ix(root), needed_by(t, root), walk_needed(t, root));
  }
  CHECK(needed_by(NULL, NULL) == walk_needed(NULL, NULL), "needed_by (none, none)");
}

#define W 128
static pa_task *_Atomic sleeping_on[W];
static void test_wake(int nw) {
  for (int round = 0; round < 40; round++) {
    for (int64_t i = 0; i < N; i++) rec[i].sleeper = 0;
    for (int w = 0; w < nw; w++) atomic_store(&sleeping_on[w], (pa_task *)NULL);
    int sleepers = (int)below(nw + 1);
    for (int w = 0; w < sleepers; w++) {
      pa_task *s = &rec[below(N)];
      if (s->sleeper != 0) continue;   /* one worker a task */
      atomic_store(&sleeping_on[w], s);
      int64_t r = below(10);
      s->sleeper = r < 7 ? w + 1 : r < 9 ? -(w + 1) : 0;   /* announced; woken (the word negative); not yet announced or withdrawn */
    }
    for (int w = sleepers; w < nw; w++) if (chance(10)) atomic_store(&sleeping_on[w], &rec[below(N)]);   /* a row that names a task no worker sleeps at */
    for (int k = 0; k < 2000; k++) {
      const pa_task *a = &rec[below(N)];
      int what, wwhat; const pa_task *c = wake_choice(a, nw, sleeping_on, &what), *m = walk_wake(a, &wwhat);
      CHECK(what == wwhat && c == m, "wake from %ld (depth %ld, %d workers): %d %ld, walked %d %ld", (long)ix(a), (long)a->depth, nw, what, (long)ix(c), wwhat, (long)ix(m));
    }
  }
}

/* ---- cancellation ---- */
static uint8_t marked[N + CH];     /* the model's marks */
static int64_t cancel_from[N];     /* the count from which the model cancels the task (INT64_MAX: not yet) */
static int64_t passes_end[100000], passes_depth[100000]; static int npasses = 0;
static int64_t count = 0;          /* dooms */
static int64_t last_creator = 0;   /* the depth of the last doom's creator: half of the dooms go deeper, so that the log fills */
static int model_cancelled(const pa_task *t) {
  for (; t; t = t->parent) {
    if (marked[ix(t)]) return 1;
    if (t->flags & PA_TASK_INCB) return 0;   /* (X215) what cancels its creator does not reach it */
    const pa_task *p = t->parent;
    if (p && p->kind == 0 && t->of_run <= p->given_up) return 1;
  }
  return 0;
}
static void settle(void) {   /* after a pass (count even): the model's cancellation counts, the marks and notes in the records */
  for (int64_t i = 0; i < N; i++) if (cancel_from[i] == INT64_MAX && model_cancelled(&rec[i])) cancel_from[i] = count;
  for (int64_t i = 0; i < N; i++) {
    int64_t v = rec[i].doomed;
    if (v > 0) CHECK(cancel_from[i] != INT64_MAX, "task %ld marked, the model does not cancel it", (long)i);
    if (v < 0) CHECK(-v - 1 < cancel_from[i], "task %ld noted at %ld, the model cancels it from %ld", (long)i, (long)(-v - 1), (long)cancel_from[i]);
  }
}
static void pass_begin(int64_t depth, int exact) { marks_add(count + 2, depth, exact); passes_end[npasses] = count + 2; passes_depth[npasses++] = depth; count++; }
static void pass_end(void) { count++; settle(); }
static void ask_log(void) {
  for (int k = 0; k < 20; k++) {
    int64_t c = 2 * below(count / 2 + 2);
    int64_t want = INT64_MAX;
    for (int p = 0; p < npasses; p++) if (passes_end[p] > c && passes_depth[p] < want) want = passes_depth[p];
    int64_t got = marked_after(c);
    CHECK(got == want || (got == -1 && c < atomic_load(&marks_floor)), "marked_after (%ld): %ld, the passes say %ld (floor %ld)", (long)c, (long)got, (long)want, (long)atomic_load(&marks_floor));
  }
}
static int8_t said[N + CH];   /* a task answered cancelled before: every later question answers it so (monotone) */
static void ask(const pa_task *t) {
  int got = task_cancelled(t, count), want = count == 0 ? 0 : model_cancelled(t);
  CHECK(got == want, "cancelled (%ld) at %ld: %d, the model %d", (long)ix(t), (long)count, got, want);
  if (ix(t) >= 0 && ix(t) < N + CH) {
    CHECK(got || !said[ix(t)], "cancelled (%ld) at %ld: 0 after an answer 1 to an earlier question", (long)ix(t), (long)count);
    if (got) said[ix(t)] = 1;
  }
}
static void ask_below(const pa_task *c) {   /* during a pass (the count odd): tasks below the creator c, and others */
  for (int k = 0; k < 6; k++) {
    const pa_task *t = &rec[below(N)];
    for (int j = 0; j < 40 && walk_ancestor(t, c->depth) != c; j++) t = &rec[below(N)];
    ask(t);
  }
}
static void coming_up(void) {   /* as a failure comes up a recursion: dooms and runs given up along one chain, each shallower than the last */
  const pa_task *x = &rec[below(N)];
  for (int k = 0; k < 10 && x->depth < 200; k++) x = &rec[below(N)];
  const pa_task *y = &rec[below(N)];
  for (int k = 0; k < 10 && y->depth < 200; k++) y = &rec[below(N)];
  for (int64_t d = x->depth - 1; d > 0; d -= 1 + below(3)) {
    pa_task *c = (pa_task *)walk_ancestor(x, d);
    for (int k = 0; k < 3; k++) ask(walk_ancestor(x, d + below(x->depth - d + 1)));   /* below the next pass, and on the way */
    if (c->kind == 0 && c->given_up < c->runs && chance(20)) { pass_begin(d, 0); c->given_up = c->runs; pass_end(); }
    else { pass_begin(d + 1, 1); for (int64_t i = 1; i < N; i++) if (rec[i].parent == c && chance(30)) { rec[i].doomed = 1; marked[i] = 1; } pass_end(); }
    for (int k = 0; k < 3; k++) ask(walk_ancestor(x, below(d + 1)));   /* above it: older notes that still hold */
    ask(y); if (chance(30)) ask(walk_ancestor(y, below(y->depth + 1)));   /* another recursion that keeps asking: the recent passes */
    settle();
    if (chance(5)) break;
  }
}
static void test_cancel(int future_percent) {
  memset(marked, 0, sizeof marked); memset(said, 0, sizeof said); npasses = 0; count = 0;
  atomic_store(&marks_n, 0); atomic_store(&marks_floor, 0);
  for (int64_t i = 0; i < N; i++) { cancel_from[i] = INT64_MAX; rec[i].doomed = 0; rec[i].given_up = 0; rec[i].runs = rec[i].kind == 0 ? 1 + below(3) : 0; }
  for (int64_t i = 1; i < N; i++) rec[i].of_run = rec[i].parent->kind == 0 ? 1 + below(rec[i].parent->runs) : 0;
  (void)future_percent;
  for (int step = 0; step < 400; step++) {
    int64_t before = count;
    int64_t r = below(100);
    if (r < 40) {   /* doom: some children of one creator */
      const pa_task *c = &rec[below(N)];
      for (int k = 0; k < 20 && chance(50) && c->depth <= last_creator; k++) c = &rec[below(N)];
      last_creator = c->depth < N / 2 || chance(10) ? c->depth : 0;
      pass_begin(c->depth + 1, 1);
      if (chance(30)) ask_below(c);   /* (the pass logged, its marks not set: a walk now may answer 0) */
      for (int64_t i = 1; i < N; i++) if (rec[i].parent == c && chance(60)) { rec[i].doomed = 1; marked[i] = 1; }
      if (chance(30)) ask_below(c);   /* (its marks set, the count still odd: a walk finds them) */
      pass_end();
    } else if (r < 55) {   /* a run given up */
      pa_task *f = &rec[below(N)];
      if (f->kind != 0 || f == &rec[0] || f->given_up >= f->runs) continue;
      pass_begin(f->depth, 0); f->given_up = f->runs; pass_end();
    } else if (r < 58) {   /* the futures nothing reaches */
      pass_begin(0, 0);
      for (int k = 0; k < 3; k++) { int64_t i = below(N); if (rec[i].kind == 0 && i > 0) { rec[i].doomed = 1; marked[i] = 1; } }
      pass_end();
    } else if (r < 62) {
      coming_up();
    } else if (r < 70) {   /* notes of an older count, as a walk that began before the passes since and missed them */
      int64_t c = 2 * below(count / 2 + 1);
      for (int k = 0; k < 50; k++) {
        int64_t i = below(N);
        if (rec[i].doomed <= 0 && c < cancel_from[i] && c > 0) rec[i].doomed = -(c + 1);
      }
      settle();
    } else {   /* questions at the present count */
      for (int k = 0; k < 40; k++) ask(&rec[below(N)]);
      settle();
    }
    if (count != before) ask_log();
  }
}

/* ---- the runs a worker gives up ----
   A worker's chain c[0] (its first task) .. c[m] (the task it runs), each below the next: a child of the task below it
   (run at that task's join), or a future the task below runs in place (made anywhere: in the tree, or by a task of the
   chain), with ipnext and ipd as run_task sets them (place_run).  The worker looks (every run of the chain asked: what the passes
   before made it give up) and notes the count; passes mark tasks of the tree or of the chain and give up runs of
   futures of the tree; then give_up_runs from the chain's nearest run, with md the least depth marked since a count
   taken before the passes, against the loop of X160 on the same state: the lowest run to be given up, again and again
   (to be given up: in place, running, its run not given up, its awaiter stops: the model's cancellation or its own run
   given up); a list of runs whose every future was made by its awaiter is chained, and give_up_runs then asks its
   nearest awaiter alone where that does not stop */
static long gave = 0, gave_above = 0, chains = 0;
static pa_task **gu = NULL; static int64_t gucap = 0;
static int64_t gu_begin(int64_t least) { pass_begin(give_up_depth(least), 0); return count; }   /* (give_up_begin of pa68par.c) */
static int model_stops(const pa_task *t) { return model_cancelled(t) || (t->kind == 0 && t->parent && t->given_up >= t->runs && t->runs > 0); }
static int model_to_give_up(const pa_task *t) {
  const pa_task *a = task_below(t);
  return (t->flags & PA_TASK_INPLACE) && a && t->state == PA_FUT_RUNNING && !(t->given_up >= t->runs && t->runs > 0) && model_stops(a);
}
static pa_task *live(int future) {   /* a task of the tree the model does not cancel (a future of it, where asked and one is found) */
  for (int k = 0; k < 200; k++) { pa_task *t = &rec[below(N)]; if (!model_cancelled(t) && (!future || (t->kind == 0 && t != &rec[0] && t->given_up < t->runs))) return t; }
  return &rec[0];
}
static void test_give_up(void) {
  int64_t m = 20 + below(CH - 20);
  pa_task *c = &rec[N], *ip = NULL;
  int nested = chance(40) ? (chance(50) ? 2 : 1) : 0;   /* awaits one inside the other: a future in place, a child of its run, a future in place, ...; 2: every future made by its awaiter (a chained list) */
  memset(c, 0, CH * sizeof *c);
  for (int64_t i = 0; i < m; i++) {
    pa_task *t = &c[i];
    if (i == 0) { t->kind = 1; t->parent = live(0); }
    else if (nested) {
      if (i % 2) { t->kind = 0; t->flags = PA_TASK_INPLACE; t->state = PA_FUT_RUNNING; t->runs = 1 + below(2); t->parent = nested == 2 || chance(50) ? &c[i - 1] : live(0); }
      else { t->kind = 1; t->parent = &c[i - 1]; }
    }
    else if (chance(35)) {   /* a future run in place by the task below it */
      t->kind = 0; t->flags = PA_TASK_INPLACE; t->state = PA_FUT_RUNNING; t->runs = 1 + below(2);
      t->parent = chance(50) ? live(0) : &c[below(i)];
    } else { t->kind = 1; t->parent = chance(10) ? live(1) : chance(95) ? &c[i - 1] : &c[below(i)]; }
    place_task(t);
    t->owner = (uintptr_t)(t->kind == 0 ? NULL : computation(t->parent)) | PA_HIDDEN;
    t->of_run = t->parent->kind == 0 ? (t->parent->runs ? (nested ? t->parent->runs : 1 + below(t->parent->runs)) : 0) : 0;
    t->below = i ? (pa_task *)((uintptr_t)&c[i - 1] | PA_HIDDEN) : NULL;
    if (t->flags & PA_TASK_INPLACE) { place_run(t, i ? &c[i - 1] : NULL, ip); ip = t; }
    marked[N + i] = 0;
  }
  if (!ip) return;
  { int64_t md0 = 0; if (give_up_runs(ip, &md0, count, gu_begin, &gu, &gucap)) pass_end(); }   /* the worker's last look, at the count it has looked at */
  int64_t looked = count;
  for (int k = (int)below(4); k >= 0; k--) {   /* passes: a task of the chain or of the tree marked (one depth), a future of the tree given up */
    int64_t r = below(10);
    if (r < 5) { pa_task *t = &c[below(m)]; if (t->kind == 0) continue; pass_begin(t->depth, 1); t->doomed = 1; marked[ix(t)] = 1; pass_end(); }
    else if (r < 8) { pa_task *t = &rec[below(N)]; if (t->kind == 0) continue; pass_begin(t->depth, 1); t->doomed = 1; marked[ix(t)] = 1; pass_end(); }
    else { pa_task *f = c[below(m)].parent; if (!f || f->kind != 0 || f == &rec[0] || f->given_up >= f->runs) continue; pass_begin(f->depth, 0); f->given_up = f->runs; pass_end(); }   /* (a future that made a task of the chain) */
  }
  /* the model on the state as it is: every run's given_up kept, the loop run, the result noted, the state put back */
  int32_t before[CH], model[CH];
  for (int64_t i = 0; i < m; i++) before[i] = c[i].given_up;
  for (;;) {
    pa_task *lowest = NULL;
    for (pa_task *t = ip; t; t = ip_next(t)) if (model_to_give_up(t)) lowest = t;
    if (!lowest) break;
    lowest->given_up = lowest->runs;
  }
  for (int64_t i = 0; i < m; i++) { model[i] = c[i].given_up; c[i].given_up = before[i]; }
  int64_t md = marked_after(looked); if (md < 0) md = 0;
  int got = 0; chains++;
  if (md != INT64_MAX) { got = give_up_runs(ip, &md, count, gu_begin, &gu, &gucap); if (got) pass_end(); }
  int n = 0;
  for (int64_t i = 0; i < m; i++) {
    CHECK(c[i].given_up == model[i], "chain of %ld: run %ld given up %d, the loop %d (md %ld)", (long)m, (long)i, c[i].given_up, model[i], (long)md);
    if (model[i] != before[i]) n++;
  }
  CHECK(got == n, "chain of %ld: %d runs given up, the loop %d", (long)m, got, n);
  gave += got; if (got > 1) gave_above += got - 1;
}
int main(int argc, char **argv) {
  atomic_store(&cb_tasks_made, 1);   /* (X215) the trees have boundaries */
  if (argc > 1) seed ^= (uint64_t)strtoull(argv[1], NULL, 10) * 0x9e3779b97f4a7c15ull;
  int rounds = argc > 2 ? atoi(argv[2]) : 6;
  rec = (pa_task *)calloc(N + CH, sizeof *rec);
  for (int round = 0; round < rounds; round++) {
    int fp = round % 3 == 0 ? 0 : round % 3 == 1 ? 2 : 25, bp = round % 2 ? 2 : 20;
    build(fp, round % 2, bp);
    test_places(); test_needed();
    test_wake(4); test_wake(16); test_wake(W);
    test_cancel(fp);
    for (int k = 0; k < 60; k++) test_give_up();
  }
  if (failures) { printf("tasks_test: %ld of %ld checks failed\n", failures, checks); return 1; }
  static const char *const path[18] = { "a sleeper beyond sixteen steps", "a future beyond sixteen steps",
    "a log entry dropped", "the log's older half given up", "a mark", "a note of the count", "an older note that holds",
    "a run given up", "marks on the tasks passed", "a mark the recent passes name", "a note the recent passes keep",
    "the lowest run given up", "a run above it given up", "an ask's budget spent", "a note given to the parent",
    "a chained list asked at its nearest awaiter", "a boundary of a callback", "a pass beyond a boundary" };
  int missing = 0;
  for (int k = 0; k < 18; k++) if (seen[k] == 0) { printf("tasks_test: the path never taken: %s\n", path[k]); missing++; }
  if (missing) return 1;
  printf("tasks_test ok: %ld checks (%ld runs given up, %ld of them not the lowest, %ld chains asked); paths:", checks, gave, gave_above, chains);
  for (int k = 0; k < 18; k++) printf(" %s %ld%s", path[k], seen[k], k < 17 ? "," : "\n");
  return 0;
}
