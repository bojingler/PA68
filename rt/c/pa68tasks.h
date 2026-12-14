/* pa68tasks.h - (X206) the questions the pool (rt/c/pa68par.c) asks of the tree of task records, each answered without a
   walk as long as the tree is deep: where a task stands among its parents (place_task, ancestor_at), whether a task lies
   below another through children only (needed_by), which sleeper a task queued below a chain wakes (wake_choice), and
   whether a task is cancelled (task_cancelled, with the marks log), and which of the futures a worker runs in place it
   gives up (give_up_runs).  A failure that comes up a recursion of depth n
   through DPAR clauses, DPAR FOR bodies or awaited futures asked each of them at every level, and each walked the chain
   to the root: n squared steps (the review of X203b: 9e9 steps of the cancellation test in a run of 79 s; 2.2e9 of the
   wake-ups and 1.2e10 of needed_by at sixteen workers).  Included by pa68par.c alone in the runtime, and by
   tests/native/tasks_test.c, which holds every answer against the walk it replaces on random trees (the walks are
   written out there as they stood before X206). */
#ifndef PA68TASKS_H
#define PA68TASKS_H
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
/* (pa68rt.h, which has no guard of its own, is included before this) */

#ifndef PA_HIDDEN
#define PA_HIDDEN ((uintptr_t)1 << 63)
#endif
#ifndef PA_TASKS_STEP
#define PA_TASKS_STEP() ((void)0)   /* a step up or down a chain of task records: pa68par.c counts them for the pool's report */
#endif
#ifndef PA_TASKS_SEEN
#define PA_TASKS_SEEN(k) ((void)0)   /* a path taken: tasks_test counts them (every path must be taken there) */
#endif

/* ---- where a task stands ----
   A record keeps its depth (the parents above it, the user task's 0) and a jump pointer: the parent, or the jump of the
   parent's jump where the parent's two jumps span equal depths (skew binary), so that the ancestor at a depth is found
   in a logarithm of steps.  The nearest future at or above a task is the task itself or its owner (X158: the future
   whose computation it is part of; none, for the user task's computation, whose record is a future at depth 0) */
static pa_task *jump_of(const pa_task *t) { return t ? (pa_task *)(t->jump & ~PA_HIDDEN) : NULL; }
static void place_task(pa_task *t) {   /* t->parent is set */
  const pa_task *p = t->parent; pa_task *j = jump_of(p), *jj = jump_of(j);
  t->depth = p->depth + 1;
  t->jump = (uintptr_t)((j && jj && p->depth - j->depth == j->depth - jj->depth) ? jj : (pa_task *)p) | PA_HIDDEN;
}
static int64_t task_futd(const pa_task *t) {   /* the depth of the nearest future at or above t */
  if (t->kind == 0) return t->depth;
  const pa_task *o = (const pa_task *)(t->owner & ~PA_HIDDEN);
  return o ? o->depth : 0;
}
static const pa_task *ancestor_at_n(const pa_task *t, int64_t depth, int64_t *n) {   /* t's ancestor (or t) at that depth, NULL none; *n less the steps taken */
  while (t && t->depth > depth) { PA_TASKS_STEP(); (*n)--; const pa_task *j = jump_of(t); t = j && j->depth >= depth ? j : t->parent; }
  return t && t->depth == depth ? t : NULL;
}
static const pa_task *ancestor_at(const pa_task *t, int64_t depth) { int64_t n = 0; return ancestor_at_n(t, depth, &n); }

/* task t must end for root to end: it lies below root through children of groups only.  Below a future the chain
   ends, since nobody may be waiting for that future.  So root is t, or its ancestor with no future from t up to
   root, root itself excepted: the nearest future at or above t is root or lies above it */
static int needed_by(const pa_task *t, const pa_task *root) {
  if (t == root) return 1;
  if (!t || !root || t->depth <= root->depth || task_futd(t) > root->depth) return 0;
  return ancestor_at(t, root->depth) == root;
}

/* ---- whom a queued task wakes ----
   The sleeper the walk from a (the parent of a task just queued) upwards meets first: the nearest task at whose join a
   worker sleeps (*what = 1), else the nearest future, whose awaiters are woken (*what = 2), else nobody (0).  Sixteen
   steps up the walk goes as it went; beyond them the sleepers are asked instead of the chain: of those announced
   (sleeping_on[w], the task worker w has announced itself the sleeper of: set before the announcement, cleared after
   it is withdrawn, so that every announced sleeper is in the row) the one at the deepest ancestor of a that does not
   lie above the nearest future at or above a; else that future.  Which is the walk's answer: the walk ends at that
   future, and a sleeper announced at the future itself is met there before the future is.  (The walk always ended at a
   future: the user task's record is one, kind 0, and every chain ends there) */
static int32_t task_sleeper(const pa_task *t) { return atomic_load((_Atomic int32_t *)&t->sleeper); }
static const pa_task *wake_choice(const pa_task *a, int nw, pa_task *_Atomic *sleeping_on, int *what) {
  *what = 0;
  for (int k = 0; a && k < 16; a = a->parent, k++) {
    PA_TASKS_STEP();
    if (task_sleeper(a) > 0) { *what = 1; return a; }
    if (a->kind == 0) { *what = 2; return a; }
  }
  if (!a) return NULL;
  const pa_task *best = NULL; int64_t futd = task_futd(a);
  for (int w = 0; w < nw; w++) {
    const pa_task *s = atomic_load(&sleeping_on[w]);
    if (!s || task_sleeper(s) <= 0 || s->depth < futd || s->depth > a->depth || (best && s->depth <= best->depth)) continue;
    if (ancestor_at(a, s->depth) == s) best = s;
  }
  if (best) { PA_TASKS_SEEN(0); *what = 1; return best; }
  PA_TASKS_SEEN(1); *what = 2;
  return ancestor_at(a, futd);   /* (the user task's record at the worst: a future at depth 0, which every chain ends at) */
}

/* ---- the marks log ----
   An entry: the count of outcomes fixed (dooms in pa68par.c) a marking pass ends with, and the least depth it marks
   (a group's tasks: the group's depth; the runs given up: the shallowest of them, which stops; the futures nothing
   reaches: 0).  Kept as a stack whose depths rise towards the newest: an older entry no shallower than a newer one is
   dropped, since every count before the newer one's has the newer one after it.  So the least depth marked after a
   count is the depth of the oldest entry newer than that count.  A full log gives up its older half, and the largest
   count given up is the floor: nothing is known after a count below it.
   Beside it the recent passes, each as it marks: the tasks at one depth (exact: doom marks a group's tasks, every one a
   child of the group's creator) or anything from a depth on (a run given up and what it made; the futures nothing
   reaches).  An older note on task x whose passes since are all among them and all exact asks of each pass at or above
   x's depth the one ancestor of x at that depth (ancestor_at): a mark there cancels x, none leaves x as the note found
   it.  So a deep recursion that keeps asking while a failure comes up another one (an outcome fixed at every level,
   each at a depth above the first one's tasks) asks a step or two for every pass between two of its asks, where it
   walked down to that depth: the passes since a note are found by halving the ring (its counts rise) and looked at the
   newest eight first, each from x (the pass that cancels x is often the last), then the rest the oldest first, the
   ancestor at a pass's depth found from the one at the last pass's (a failure coming up marks a level shallower at
   every pass: a step up).  The first form looked at every pass from x, a logarithm each, up to the ring's 1024 for a
   note that old, and a poll walked again at every turn while the count was odd: 11 000 steps an ask where two failures
   came up at once (the review of X206, F1).  The passes a walk looks at have a budget, shared by its asks and by their
   retries under the sequence count: the depth of the task the walk began at and 64 steps (a slot of the ring looked at
   and every step of ancestor_at count); a note behind more passes than the budget left says nothing at once, and the
   walk goes on up, which costs no more than the passes would have and renews what it passes.  A note older than the
   ring's passes (1024) says nothing at once.  So an ask costs the least of about the passes since its note and the
   depth.  The parent of the task a walk ends at gets the walk's note too (task_cancelled), so that a chain of joins
   that asks from the bottom up finds the note the level below wrote.
   Written under the pool's lock, before the pass's first mark; read without a lock under a sequence count the writer
   makes odd while it changes them */
#ifndef PA_MARKS_CAP
#define PA_MARKS_CAP 16384
#endif
#ifndef PA_PASSES_CAP
#define PA_PASSES_CAP 1024
#endif
static int64_t marks_count[PA_MARKS_CAP], marks_depth[PA_MARKS_CAP];
static _Atomic int64_t marks_n = 0, marks_seq = 0, marks_floor = 0;
static int64_t recent_end[PA_PASSES_CAP], recent_depth[PA_PASSES_CAP]; static uint8_t recent_exact[PA_PASSES_CAP];
static _Atomic int64_t recent_n = 0;   /* the passes ever, the newest at (recent_n - 1) % PA_PASSES_CAP */
static void marks_add(int64_t count, int64_t depth, int exact) {
  atomic_fetch_add(&marks_seq, 1);
  {
    int64_t k = atomic_load(&recent_n), i = k % PA_PASSES_CAP;
    __atomic_store_n(&recent_end[i], count, __ATOMIC_RELAXED); __atomic_store_n(&recent_depth[i], depth, __ATOMIC_RELAXED); __atomic_store_n(&recent_exact[i], (uint8_t)exact, __ATOMIC_RELAXED);
    atomic_store(&recent_n, k + 1);
  }
  int64_t n = atomic_load(&marks_n);
  while (n > 0 && __atomic_load_n(&marks_depth[n - 1], __ATOMIC_RELAXED) >= depth) { PA_TASKS_SEEN(2); n--; }
  if (n == PA_MARKS_CAP) {   /* the older half goes */
    PA_TASKS_SEEN(3);
    int64_t h = PA_MARKS_CAP / 2;
    atomic_store(&marks_floor, __atomic_load_n(&marks_count[h - 1], __ATOMIC_RELAXED));
    for (int64_t i = h; i < n; i++) {
      __atomic_store_n(&marks_count[i - h], __atomic_load_n(&marks_count[i], __ATOMIC_RELAXED), __ATOMIC_RELAXED);
      __atomic_store_n(&marks_depth[i - h], __atomic_load_n(&marks_depth[i], __ATOMIC_RELAXED), __ATOMIC_RELAXED);
    }
    n -= h;
  }
  __atomic_store_n(&marks_count[n], count, __ATOMIC_RELAXED); __atomic_store_n(&marks_depth[n], depth, __ATOMIC_RELAXED); n++;
  atomic_store(&marks_n, n);
  atomic_fetch_add(&marks_seq, 1);
}
static int64_t marked_after(int64_t d) {   /* the least depth a pass ending after count d marks; INT64_MAX: none; -1: not known */
  for (;;) {
    int64_t s = atomic_load(&marks_seq);
    if (s & 1) continue;
    if (d < atomic_load(&marks_floor)) return -1;
    int64_t n = atomic_load(&marks_n), lo = 0, hi = n;
    while (lo < hi) { int64_t mid = lo + (hi - lo) / 2; if (__atomic_load_n(&marks_count[mid], __ATOMIC_RELAXED) > d) hi = mid; else lo = mid + 1; }
    int64_t r = lo < n ? __atomic_load_n(&marks_depth[lo], __ATOMIC_RELAXED) : INT64_MAX;
    atomic_thread_fence(memory_order_acquire);
    if (atomic_load(&marks_seq) == s) return r;
  }
}

/* whether an older note of count c on task x still holds at the present count: 1 it does, 2 x lies below a mark set
   since, 0 not known (the walk goes on); *budget: the steps the walk may still spend on the recent passes.  The passes
   since c are found by halving the ring (its counts rise); where there are more than the budget, they are not looked at */
#ifndef PA_ASK_STEPS
#define PA_ASK_STEPS 64
#endif
#ifndef PA_PASSES_NEWEST
#define PA_PASSES_NEWEST 8
#endif
/* (X215, the first review's F5) a task made inside a callback of its creator (PA_TASK_INCB) is not cancelled by what
   cancels the creator or a task above it: the creator is inside a foreign call (5.4), and what its routine makes there
   runs as it would outside any clause whose outcome is fixed.  The walk stops at such a task: not cancelled where no
   mark lies between; and a pass that marked a task at or above the boundary names no ancestor of a task below it
   (beyond_boundary, asked only where such a task was ever made: cb_tasks_made) */
static _Atomic int cb_tasks_made = 0;
static int beyond_boundary(const pa_task *x, int64_t dp) {   /* a task made inside its creator's callback lies between x and its ancestor at depth dp */
  for (const pa_task *u = x; u && u->depth > dp; u = u->parent) if (u->flags & PA_TASK_INCB) return 1;
  return 0;
}
static int pass_names(const pa_task *x, int64_t j, const pa_task **last, int64_t *budget) {   /* the pass in slot j of the ring: 1 it marks no ancestor of x, 2 it does, 0 not known (it marks anything from a depth on) */
  PA_TASKS_STEP(); (*budget)--;
  int64_t dp = __atomic_load_n(&recent_depth[j], __ATOMIC_RELAXED);
  if (dp > x->depth) return 1;
  if (!__atomic_load_n(&recent_exact[j], __ATOMIC_RELAXED)) return 0;
  const pa_task *a = ancestor_at_n(*last && (*last)->depth >= dp ? *last : x, dp, budget);
  if (a && __atomic_load_n(&a->doomed, __ATOMIC_ACQUIRE) > 0) {
    if (atomic_load(&cb_tasks_made) && beyond_boundary(x, dp)) { PA_TASKS_SEEN(17); return 1; }   /* (X215) a mark above x's boundary */
    return 2;
  }
  *last = a;
  return 1;
}
static int note_holds(const pa_task *x, int64_t c, int64_t *budget) {
  for (;;) {
    int64_t s = atomic_load(&marks_seq);
    if (s & 1) continue;
    int r;
    int64_t m = -1;
    if (c >= atomic_load(&marks_floor)) {
      int64_t n = atomic_load(&marks_n), lo = 0, hi = n;
      while (lo < hi) { int64_t mid = lo + (hi - lo) / 2; if (__atomic_load_n(&marks_count[mid], __ATOMIC_RELAXED) > c) hi = mid; else lo = mid + 1; }
      m = lo < n ? __atomic_load_n(&marks_depth[lo], __ATOMIC_RELAXED) : INT64_MAX;
    }
    if (m > x->depth) r = 1;
    else {   /* the recent passes since c, the newest first */
      int64_t k = atomic_load(&recent_n), first = k > PA_PASSES_CAP ? k - PA_PASSES_CAP : 0, lo = first, hi = k;
      while (lo < hi) { int64_t mid = lo + (hi - lo) / 2; if (__atomic_load_n(&recent_end[mid % PA_PASSES_CAP], __ATOMIC_RELAXED) > c) hi = mid; else lo = mid + 1; }   /* lo: the oldest pass of the ring that ended after c */
      if (lo == k) r = 1;   /* (none: the log no longer knows c, the ring does) */
      else if (lo == first && first > 0) r = 0;   /* passes after c older than the ring: not known */
      else if (k - lo > *budget) { PA_TASKS_SEEN(13); r = 0; }   /* more than the walk may look at: walking on costs no more */
      else {   /* the newest eight first (the pass that cancels x is often the last one), then the rest the oldest first: a
                  failure coming up a recursion marks shallower at every pass, and the ancestor at the next depth is found
                  from the last one, a step or two up (from x where a pass marked deeper) */
        int64_t head = k - lo > PA_PASSES_NEWEST ? k - PA_PASSES_NEWEST : lo;
        const pa_task *last = x;
        r = 1;
        for (int64_t i = k - 1; r == 1 && i >= head; i--) r = pass_names(x, i % PA_PASSES_CAP, &last, budget);
        last = x;
        for (int64_t i = lo; r == 1 && i < head; i++) r = pass_names(x, i % PA_PASSES_CAP, &last, budget);
        if (r == 1) PA_TASKS_SEEN(10);
      }
    }
    atomic_thread_fence(memory_order_acquire);
    if (atomic_load(&marks_seq) == s) return r;
  }
}

/* ---- the cancellation test ----
   Whether task `from` is cancelled when the count of outcomes fixed is d: a task at or above it is marked (doomed > 0),
   or was made in a run of a future that its awaiter gave up (X160: that run's work is of no use to anybody).  The
   field doomed: 1 marked; -(c + 1) found not cancelled at the even count c, which a walk at count c still relies on;
   anything else says nothing.  The walk goes up to a mark, a note of d, or a note of an older count c that still holds:
   every pass that has marked since ended after c and marked deeper than the noted task, so no task above it
   (marked_after), or the recent passes since c were all exact and none marked an ancestor of it (note_holds).  Where it
   finds a mark (or a run given up, or a mark the recent passes name), every task it passed is marked: each is cancelled for good
   (the test is monotone, a mark is never taken back), and the next walk from one of them stops there.  Where it finds
   none, every task it passed gets the note of d, where d is even: a walk that began under an odd count may have missed
   a mark being set (the log would answer for such a note too, as it holds the pass's entry from before the pass's
   first mark; the even count keeps such notes out of the argument); a walk that began before a pass and missed it
   writes a note of its count, which a later walk takes only where the marks log says that pass marked deeper.  The
   parent of the task the walk ended at, which is not cancelled where that task is not (whatever cancels it cancels
   every task below it), gets the note as well (pa68par.c's stops asks its task once a count) */
static int task_cancelled(const pa_task *from, int64_t d) {
  if (d == 0 || !from) return 0;
  const pa_task *t, *hit = NULL; int held = 0, bounded = 0; int64_t budget = from->depth + PA_ASK_STEPS;
  for (t = from; t; t = t->parent) {
    if (t != from) PA_TASKS_STEP();   /* (a test that stops at the task it asks of is no step up: a poll while an outcome is outstanding is one) */
    int64_t v = __atomic_load_n(&t->doomed, __ATOMIC_ACQUIRE);
    if (v > 0) { PA_TASKS_SEEN(4); hit = t; break; }
    if (v == -(d + 1)) { PA_TASKS_SEEN(5); break; }
    if (v < 0 && -v - 1 < d) {
      int h = note_holds(t, -v - 1, &budget);
      if (h == 1) { PA_TASKS_SEEN(6); held = 1; break; }
      if (h == 2) { PA_TASKS_SEEN(9); hit = t; break; }
    }
    if (t->flags & PA_TASK_INCB) { PA_TASKS_SEEN(16); bounded = 1; break; }   /* (X215) its creator's doom does not reach it */
    const pa_task *p = t->parent;
    if (p && p->kind == 0 && t->of_run <= __atomic_load_n(&p->given_up, __ATOMIC_ACQUIRE)) { PA_TASKS_SEEN(7); hit = t; break; }
  }
  if (hit) {
    if (hit != from) PA_TASKS_SEEN(8);
    for (const pa_task *u = from; u != hit; u = u->parent) PA_TASKS_STEP(), __atomic_store_n((int64_t *)&u->doomed, (int64_t)1, __ATOMIC_RELEASE);
    if (__atomic_load_n(&hit->doomed, __ATOMIC_ACQUIRE) <= 0) __atomic_store_n((int64_t *)&hit->doomed, (int64_t)1, __ATOMIC_RELEASE);
    return 1;
  }
  const pa_task *stop = held || bounded ? t->parent : t;   /* (a note that held is renewed; (X215) the task at the boundary is not cancelled either) */
  if (!(d & 1)) {
    for (const pa_task *u = from; u != stop; u = u->parent) {
      PA_TASKS_STEP();
      int64_t w = __atomic_load_n(&u->doomed, __ATOMIC_ACQUIRE);
      if (w <= 0 && w != -(d + 1)) __atomic_compare_exchange_n((int64_t *)&u->doomed, &w, -(d + 1), 0, __ATOMIC_RELEASE, __ATOMIC_RELAXED);   /* (a mark set meanwhile stays) */
    }
    const pa_task *p = t && !(t->flags & PA_TASK_INCB) ? t->parent : NULL;   /* (t: the task the walk ended at, noted now, also where its note was of d already: a note a child's walk gave it; NULL: the walk went to the root, or (X215) t lies at a boundary, above which the answer is another) */
    if (p) {
      PA_TASKS_STEP();
      int64_t w = __atomic_load_n(&p->doomed, __ATOMIC_ACQUIRE);
      if (w <= 0 && w != -(d + 1) && __atomic_compare_exchange_n((int64_t *)&p->doomed, &w, -(d + 1), 0, __ATOMIC_RELEASE, __ATOMIC_RELAXED)) PA_TASKS_SEEN(14);
    }
  }
  return __atomic_load_n(&from->doomed, __ATOMIC_ACQUIRE) > 0;
}

/* ---- the runs a worker gives up (X160) ----
   A future its awaiter runs in place whose awaiter is to stop gives that run up while it runs (others may await the
   future: it is put back pending).  A worker's runs in place are a list of their own from its nearest (ip_here in
   pa68par.c): each names the next below it (ipnext) and the depth of the deepest awaiter of the runs from it down
   (ipd).  A run is to be given up only once its awaiter stops, which a pass that marks only deeper than the awaiter
   cannot bring about: a look for the passes since a count goes down the list only while ipd is no shallower than the
   least depth they marked (md).  give_up_runs gives up, in one pass, what the loop of X160 gave up one run at a time
   (the lowest run to be given up, then the lowest of the rest, ...): the lowest, then every run above it that is then
   to be given up, asked from below once every run below it that is to be given up has been (whether a run is to be
   given up depends on the runs below it only: its awaiter stops).  begin (least) comes before the first run is given
   up, with the depth of the shallowest run that may be (pa68par.c: the pass's entry of the marks log, the count made
   odd); it yields the count the runs above the lowest are asked under.
   Where every run's awaiter lies below the awaiter of the run below it (the list is chained: a future awaited by the
   task that made it, at every level), whatever stops one awaiter stops the nearest one (a mark above it is above that
   one, and a run given up cancels what was made in it, the nearer awaiters among it), and a run is to be given up only
   where its awaiter stops: so the nearest awaiter alone is asked, and the list is gone through only where it stops.  A
   second recursion's failure coming up beside one whose runs are in place (its passes shallower than every awaiter)
   went through the whole list at every pass (the review of X206: up to 46 million steps for 10 000 levels) */
static pa_task *task_below(const pa_task *t) { return (pa_task *)((uintptr_t)t->below & ~PA_HIDDEN); }
static pa_task *ip_next(const pa_task *t) { return (pa_task *)(t->ipnext & ~(PA_HIDDEN | 1)); }
static int run_chained(const pa_task *t) { return (int)(t->ipnext & 1); }   /* the list from t down is chained (bit 0 of ipnext: records lie on 16 bytes) */
static int run_given_up(const pa_task *t) {   /* t is a future whose present run is given up (the user task's never is) */
  return t && t->kind == 0 && t->parent && __atomic_load_n(&t->given_up, __ATOMIC_ACQUIRE) >= __atomic_load_n(&t->runs, __ATOMIC_ACQUIRE) && t->runs > 0;
}
static int run_stops(const pa_task *t, int64_t d) { return task_cancelled(t, d) || run_given_up(t); }   /* t ends at its next cancellation point */
static int run_to_give_up(const pa_task *t, int64_t d) {
  const pa_task *a = task_below(t);
  return (t->flags & PA_TASK_INPLACE) && a && atomic_load((_Atomic int32_t *)&t->state) == PA_FUT_RUNNING && !run_given_up(t) && run_stops(a, d);
}
static int64_t give_up_depth(int64_t least) { return least + 1; }   /* the marks log's depth for runs given up from depth least on: what they made (the runs themselves stop, and a run whose awaiter one of them is lies above it in its chain, given up in the same pass) */
static void place_run(pa_task *t, const pa_task *awaiter, pa_task *next) {   /* t is run in place by awaiter (NULL: the user task), next the run below it */
  int64_t ad = awaiter ? awaiter->depth : -1, bd = next ? next->ipd : -1;
  const pa_task *na = next ? task_below(next) : NULL;   /* (NULL: the user task, above every task) */
  int chained = !next || (run_chained(next) && awaiter && (!na || (awaiter->depth > na->depth && ancestor_at(awaiter, na->depth) == na)));
  t->ipnext = (uintptr_t)next | PA_HIDDEN | (uintptr_t)chained; t->ipd = ad > bd ? ad : bd;
}
static int nothing_to_give_up(const pa_task *top, int64_t d) {   /* a chained list whose nearest awaiter does not stop */
  if (!run_chained(top)) return 0;
  PA_TASKS_STEP();
  const pa_task *a = task_below(top);
  if (a && run_stops(a, d)) return 0;
  PA_TASKS_SEEN(15); return 1;
}
static int runs_to_give_up(const pa_task *top, int64_t md, int64_t d) {   /* top: the nearest run in place of a chain */
  if (top && top->ipd >= md && nothing_to_give_up(top, d)) return 0;
  for (const pa_task *t = top; t && t->ipd >= md; t = ip_next(t)) { PA_TASKS_STEP(); if (run_to_give_up(t, d)) return 1; }
  return 0;
}
static int give_up_runs(pa_task *top, int64_t *md, int64_t d, int64_t (*begin)(int64_t least), pa_task ***runs, int64_t *cap) {
  if (top && top->ipd >= *md && nothing_to_give_up(top, d)) return 0;
  int64_t k = 0, lowest = -1;
  for (pa_task *t = top; t && t->ipd >= *md; t = ip_next(t)) {
    PA_TASKS_STEP();
    if (k == *cap) { *cap = *cap ? 2 * *cap : 64; *runs = (pa_task **)realloc(*runs, (size_t)*cap * sizeof **runs); if (!*runs) abort(); }
    (*runs)[k] = t; if (run_to_give_up(t, d)) lowest = k;
    k++;
  }
  if (lowest < 0) return 0;
  int64_t least = INT64_MAX;   /* the shallowest run that may be given up */
  for (int64_t i = 0; i <= lowest; i++) if ((*runs)[i]->depth < least) least = (*runs)[i]->depth;
  int64_t d2 = begin(least);
  if (least < *md) *md = least;
  int given = 0;
  for (int64_t i = lowest; i >= 0; i--) {
    pa_task *t = (*runs)[i];
    if (i == lowest || run_to_give_up(t, d2)) { PA_TASKS_SEEN(i == lowest ? 11 : 12); __atomic_store_n(&t->given_up, __atomic_load_n(&t->runs, __ATOMIC_ACQUIRE), __ATOMIC_RELEASE); given++; }
  }
  return given;
}
#endif
