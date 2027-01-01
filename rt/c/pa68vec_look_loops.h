/* pa68vec_look_loops.h - the second look at a loop (V11; the word `verify`: spec/vec.md 6.1.4, 6.1.5).  A part of rt/c/pa68vec.c; the pool's side is loop_second
   (rt/c/pa68par.c), which computes again what is compared here.

   The pool has come to the end of the loop: the devices have given their iterations, the host has computed those that came back, and the time that the model learns from has been
   taken.  Then the pool computes the iterations that devices gave once more, by the body's own code and as it computes any loop, into a row in C memory that nobody else sees, and
   compares.  An iteration that a device had marked was the host's from the beginning: it has the host's value on
   both sides, and where the host fails there, it has failed before this, and nothing from there on is looked at.  Equal: the program's row stays as it is and where it lies.  Different: the
   host's values take the place of all that is compared, and each device whose part differs is set aside.  Where the host's computation fails at an iteration that a device gave, the
   device's value there is a difference, and the pool raises that failure: it is the least one, for everything before it has been computed.

   A device that is lost by now may have taken the program's row with it: the whole loop is computed again, as for a loss during the launch.

   What devices have given of a loop is noted for that loop: the pool holds the note in the loop's frame, from the layer's answer to the end of the comparison.  It is no thread's: while the
   main thread waits in a loop's join it serves the calls of a C library's threads, and the routines called may have loops of their own, begun and ended in any order.  An input of a session
   may end there, by such a routine's failure, and the frame goes: so the notes of a thread are listed, and those left are taken away then (pa_x_vec_left) */
typedef struct { int i; int64_t off, n; } given_part;   /* device i gave the iterations off + 1 to off + n (among them may be marked ones, the host's) */
typedef struct loop_given {
  struct loop_given *next;   /* in its thread's list */
  const pa_vecbody *dev; int np, nw, runs; given_part part[VEC_DEVICES]; pa_sched_range w[PA_VECBODY_FIELDS]; pa_sched_lay *lay;   /* runs: the pool computes it a second time; lay: where its rows lay before the host read them again */
} loop_given;
static __thread loop_given *loop_notes;   /* those of this thread's loops that have not ended */
static int host_again;               /* (under load_mu) the second computations that the pool makes now: like the loops that it computes they slow the others down (host_tick) */
static void note_given(const body_job *j, int i, int64_t off, int64_t n) {
  if (n <= 0) return;
  loop_given *g = *j->given;
  if (!g) {
    if (!(g = calloc(1, sizeof *g))) { pa_x_vec_told_count(PA_VEC_TOLD_NOT); return; }
    g->dev = j->dev; g->nw = j->nw - 1; memcpy(g->w, j->w, (size_t)g->nw * sizeof *g->w);   /* (without the result, the last) */
    g->next = loop_notes; loop_notes = g; *j->given = g;
  }
  g->part[g->np++] = (given_part){ i, off, n };
}
static void note_off(loop_given *g) {
  loop_given **at = &loop_notes; while (*at != g) at = &(*at)->next;   /* (mostly the first: a loop in a callback may end behind the one that it began in) */
  *at = g->next; free(g->lay); free(g);
}
void pa_x_vec_second_end(void *given) {
  note_off(given);
  if (!forked) (void)told_and_unmet();   /* (a context that a kernel ended while the loop was looked at again: the device is set aside; a loss was met by what the look was answered) */
}
/* between which iterations devices gave what the note says */
void pa_x_vec_second_asked(const void *given, int64_t *from, int64_t *to) {
  const loop_given *g = given; *from = INT64_MAX; *to = 0;
  for (int q = 0; q < g->np; q++) { const given_part *p = &g->part[q]; if (p->off + 1 < *from) *from = p->off + 1; if (p->off + p->n > *to) *to = p->off + p->n; }
}
void *pa_x_vec_second_room(size_t bytes) { return tune_room >= 0 && bytes > (size_t)tune_room ? NULL : malloc(bytes); }
static void second_counts(loop_given *g, int by, int64_t now) { host_again += by; g->runs = by > 0; pa_sched_note("verify-runs now=%lld by=%d", (long long)now, by); }   /* (under load_mu, behind host_tick) */
void pa_x_vec_second_runs(void *given, int by) {   /* 1 the pool is to compute it, -1 it has */
  loop_given *g = given; if (forked) return;   /* (as pa_x_vec_second) */
  if (by > 0 && !plan_driver) g->lay = pa_sched_lies(g->w, g->nw);
  pthread_mutex_lock(&load_mu); int64_t now = clock_ns(); host_tick(now); second_counts(g, by, now); pthread_mutex_unlock(&load_mu);
}
static void notes_left(int64_t now) {   /* (under load_mu, behind host_tick: no device is asked, for one that failed is set aside under that lock.  The next computation asks) an input of a session has ended in the middle of the main thread's loops.  (The row of a second computation stays: workers may still write into it) */
  while (loop_notes) { if (loop_notes->runs) second_counts(loop_notes, -1, now); note_off(loop_notes); }
}
typedef struct {
  const loop_given *g; const given_part *p; const char *there, *host; int64_t es, to; int copies;   /* the program's row and the host's second one, by the first iteration; to: the last compared */
  pthread_mutex_t mu; int64_t at; _Atomic int lost;                                                 /* the first iteration that differs, 0 none */
} part_look;
enum { LOOK_BYTES = LOOK_SLAB * 8 };
static int part_slab(void *ctx, int64_t k) {
  part_look *x = ctx; int64_t m = LOOK_BYTES / x->es, f = x->p->off + 1 + k * m, t = f + m - 1 < x->to ? f + m - 1 : x->to; size_t n = (size_t)((t - f + 1) * x->es);
  _Alignas(16) char copy[LOOK_BYTES]; const char *there = x->there + (f - 1) * x->es, *host = x->host + (f - 1) * x->es;
  if (x->copies) {
    int r = backend_of[x->p->i]->look(&devices[x->p->i], copy, there, n);
    if (r == PA_VEC_LOST) { atomic_store(&x->lost, 1); return 0; }
    if (r == PA_VEC_OK) there = copy;
  }
  if (memcmp(there, host, n) == 0) return 1;
  for (int64_t i = f; i <= t; i++) if (memcmp(there + (i - f) * x->es, host + (i - f) * x->es, (size_t)x->es) != 0) {
    pthread_mutex_lock(&x->mu); if (!x->at || i < x->at) x->at = i; pthread_mutex_unlock(&x->mu); break;
  }
  return 1;
}
static void bits_text(char *b, size_t cap, const char *v, int64_t es) {   /* the bits of an element, the highest first */
  size_t k = (size_t)snprintf(b, cap, "16r"); for (int64_t i = es - 1; i >= 0 && k + 3 < cap; i--) k += (size_t)snprintf(b + k, cap - k, "%02x", (unsigned char)v[i]);
}
static int second_lost(pa_dpar_for_args *a, void *row, const void *desc, unsigned lost) {   /* (as body_lost: a row of the host's, and the whole loop) */
  host_row(a, row, desc, 0); met_losses(lost, -1); return -1;
}
static void hosts_values(const loop_given *g, pa_dpar_for_args *a, const char *host, int64_t last) {   /* the host's take the place of all that devices gave up to iteration `last` */
  for (int q = 0; q < g->np; q++) {
    const given_part *p = &g->part[q]; const int64_t end = p->off + p->n < last ? p->off + p->n : last;
    if (end > p->off) memcpy(a->results + p->off * a->es, host + p->off * a->es, (size_t)((end - p->off) * a->es));   /* (a marked iteration has the host's value on both sides) */
  }
}
/* what the pool has computed again compared with what the program holds: host, the second row by its first iteration, the iterations up to `to`; failed: the one at which the host's computation
   failed, 0 none; host NULL: there was no storage, and the host's values stand in the program's row by now.  0: the program's row is right; -1: a device was lost, the whole loop is to be computed */
int pa_x_vec_second(void *given, pa_dpar_for_args *a, void *row, const void *desc, const char *host, int64_t failed, int64_t to) {
  loop_given *g = given; unsigned wrong = 0, lost = 0; int64_t at[VEC_DEVICES], es = a->es, last = failed ? failed - 1 : to;
  if (forked) { if (host) hosts_values(g, a, host, last); return 0; }   /* (X289: the child of a fork that was made in the middle of the loop.  It has no device to compare with or to set aside, and the word's lines are the parent's: it takes the host's values, whatever a device gave) */
  if (!host) pa_x_vec_told_count(PA_VEC_TOLD_NOT);
  for (int q = 0; host && q < g->np; q++) {
    const given_part *p = &g->part[q]; at[q] = 0; const int64_t end = p->off + p->n < last ? p->off + p->n : last;
    part_look x = { .g = g, .p = p, .there = a->results, .host = host, .es = es, .to = end, .mu = PTHREAD_MUTEX_INITIALIZER };
    x.copies = in_shared(p->i, a->results);
    const int64_t m = LOOK_BYTES / es; if (end > p->off) (void)helped(part_slab, &x, (end - p->off + m - 1) / m);
    if (atomic_load(&x.lost)) { lost |= 1u << p->i; continue; }
    if (x.at) at[q] = x.at; else if (failed > p->off && failed <= p->off + p->n) at[q] = failed;
    if (at[q]) { if (is_lost(p->i)) lost |= 1u << p->i; else wrong |= 1u << q; }
  }
  if (lost) { pa_sched_note("verify loop -> lost"); return second_lost(a, row, desc, lost); }
  if (host) { pa_x_vec_told_count(PA_VEC_TOLD_COMPARED); if (wrong) pa_x_vec_told_count(PA_VEC_TOLD_DIFFERENT); pa_sched_note("verify loop -> %s", wrong ? "different" : "same"); }
  if (!wrong) { pa_sched_lay *lay = g->lay; g->lay = NULL; lost = rows_again(lay); return lost ? second_lost(a, row, desc, lost) : 0; }
  for (int q = 0; q < g->np; q++) if (wrong >> q & 1) {
    const int i = g->part[q].i; const char *there = a->results + (at[q] - 1) * es; _Alignas(16) char v[64]; char what[200], which[60], d[40], h[40]; const char *w = pa_pos_hook ? pa_pos_hook(g->dev->node) : NULL;
    if (es <= (int64_t)sizeof v && in_shared(i, a->results) && backend_of[i]->look(&devices[i], v, there, (size_t)es) == PA_VEC_OK) there = v;
    char part[120]; snprintf(what, sizeof what, "the loop at %s", w ? place_text(part, sizeof part, w) : "?"); snprintf(which, sizeof which, "element %lld of %lld", (long long)at[q], (long long)a->count);
    bits_text(d, sizeof d, there, es); if (at[q] != failed) bits_text(h, sizeof h, host + (at[q] - 1) * es, es);
    tell_difference(i, what, which, d, at[q] == failed ? NULL : h); set_aside(i, WRONG_WHY);
  }
  if (!plan_driver) {   /* (what the host reads and writes next: its rows, and the program's row) */
    pa_sched_range r[PA_VECBODY_FIELDS + 1]; long c = 0; memcpy(r, g->w, (size_t)g->nw * sizeof *r); r[g->nw] = (pa_sched_range){ a->results, (size_t)(a->count * es), 1 };
    if ((lost = home_for_host(r, g->nw + 1, &c))) return second_lost(a, row, desc, lost);
  }
  hosts_values(g, a, host, last); return 0;
}
