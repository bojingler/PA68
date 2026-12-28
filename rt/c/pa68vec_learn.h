/* pa68vec_learn.h (V8h): what the choice between the host and the devices learns from whole turns of a loop.  No clock and no device here: times come in, a choice goes out, so that tests/native/learn_test.c can play a loop's life.

   A SIDE is the host, or a device by one way (in place, or by copies).  For a side the model foresees what a turn takes alone; behind
   the turn the caller says what it took.  Of the two the table keeps the factor K = took / foreseen, by

     - the entry: the text that runs, a loop with the routines that it was handed (a new list of routines begins with what the loop
       itself learnt last, under any list);
     - the size: one place for every power of four of n (a size not seen begins with the nearest one seen, and never below 1).

   K is the LESSER of the last two, the start value standing before the first: one delay changes no choice, an improvement counts at
   once, and a side that disappoints is tried a second time and then no more.

   The side that has the loop keeps it within a tenth.  A side that K alone keeps out is asked again when what a turn of it is thought to
   lose (with the rows' way there and back; a quarter of a turn at least) is no more than 1/32 of what the loop has taken since it was asked last: asking costs three per
   cent, whatever the loss.  The host is asked so once at every size where a device has the loop, though nothing speaks for it.

   Nothing waits here.  A place is found by its key and taken by a compare-and-swap, the two factors of a side are one word, and of the
   tasks that would ask a side again the one whose exchange succeeds does.  A turn like the two before it writes one word, the loop's time.  A full table learns nothing new and forgets nothing */
#ifndef PA68VEC_LEARN_H
#define PA68VEC_LEARN_H
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#define PA_LEARN_MARGIN 1.5     /* a side that is not measured at this size must be shorter by so much */
#define PA_LEARN_KEEP 1.1       /* where both are: to take the loop from the side that has it */
#define PA_LEARN_SHARE 32       /* asking again costs one part in so many */
#define PA_LEARN_LEAST 4        /* the loss that is counted at least: a turn's time over this (no side is asked at more than every eighth turn) */
#define PA_LEARN_PROBES 32
#define PA_LEARN_HOST 0         /* the sides: device i in place 1 + 2 i, by copies 2 + 2 i */
#define PA_LEARN_SIDES 29
#define PA_LEARN_BUILD 30       /* no sides: what a loop has lost without its text, and the loop at a size */
#define PA_LEARN_LOOP 31
typedef struct { _Alignas(32) _Atomic uint64_t key; _Atomic uint64_t k; _Atomic int64_t at; } pa_learnt;   /* k: the factor before and the last, two floats; 0 not measured (the loop's place: the side that has it, and 1).
                                                                               at: the loop's time when the side was asked last or lost the loop (the loop's place: its time; the build's: the loss), ns */
typedef struct { pa_learnt *at; uint32_t cap; } pa_learn_table;   /* cap a power of two, all zero at first */
typedef struct { int side; double ahead, alone; } pa_learn_side;   /* seconds: what stands before the launch now (the load, the moves), and what the model foresees for the turn itself */

static inline int pa_learn_size(int64_t n) { return n > 0 ? (63 - __builtin_clzll((uint64_t)n)) / 2 : 0; }
static inline uint64_t pa_learn_two(double before, double last) { float f[2] = { (float)last, (float)before }; uint64_t w; memcpy(&w, f, 8); return w; }
static inline double pa_learn_lesser(uint64_t w) { float f[2]; memcpy(f, &w, 8); return f[0] < f[1] ? f[0] : f[1]; }
static inline double pa_learn_last(uint64_t w) { float f[2]; memcpy(f, &w, 8); return f[0]; }

static inline pa_learnt *pa_learn_place(const pa_learn_table *t, const void *entry, int size, int side, int take) {
  uint64_t key = (uint64_t)((uintptr_t)entry >> 3) << 10 | (uint64_t)size << 5 | (uint64_t)side, h = key * 0x9E3779B97F4A7C15ull; h ^= h >> 32;
  for (uint32_t p = 0; p < PA_LEARN_PROBES && p < t->cap; p++) {
    pa_learnt *x = &t->at[(h + p) & (t->cap - 1)]; uint64_t was = atomic_load(&x->key);
    if (!was) { if (!take) return NULL; if (atomic_compare_exchange_strong(&x->key, &was, key)) return x; }   /* (another took it: for this key perhaps) */
    if (was == key) return x;
  }
  return NULL;
}
/* K of a side at a size: 0 where it is not measured */
static inline double pa_learn_known(const pa_learn_table *t, const void *entry, int size, int side) {
  const pa_learnt *p = pa_learn_place(t, entry, size, side, 0); uint64_t w = p ? atomic_load(&p->k) : 0; return w ? pa_learn_lesser(w) : 0;
}
static inline double pa_learn_nearest(const pa_learn_table *t, const void *entry, int size, int side) {
  for (int far = 0; far < 32; far++) {
    double k = size - far >= 0 ? pa_learn_known(t, entry, size - far, side) : 0; if (k > 0) return k;
    k = size + far < 32 ? pa_learn_known(t, entry, size + far, side) : 0; if (k > 0) return k;
  }
  return 0;
}
static inline double pa_learn_start(const pa_learn_table *t, const void *entry, const void *loop, int size, int side) {
  double k = pa_learn_nearest(t, entry, size, side); if (!(k > 0) && loop != entry) k = pa_learn_nearest(t, loop, size, side);
  return k > 1 ? k : 1;
}

/* the choice: s[0] is the host, the others the devices that can do the loop; the index of the side, *tried 1 where it is asked again */
static inline int pa_learn_choose(const pa_learn_table *t, const void *entry, const void *loop, int64_t n, const pa_learn_side *s, int m, int *tried) {
  int size = pa_learn_size(n), known[PA_LEARN_SIDES], dev = -1, best = 0; double at[PA_LEARN_SIDES];
  pa_learnt *l = pa_learn_place(t, entry, size, PA_LEARN_LOOP, 1); int held = l ? (int)atomic_load(&l->k) - 1 : -1;
  *tried = 0; if (m > PA_LEARN_SIDES) m = PA_LEARN_SIDES;
  for (int j = 0; j < m; j++) {
    double k = pa_learn_known(t, entry, size, s[j].side); known[j] = k > 0;
    at[j] = s[j].ahead + (known[j] ? k : pa_learn_start(t, entry, loop, size, s[j].side)) * s[j].alone;
  }
  for (int j = 1; j < m; j++) if (dev < 0 || at[j] * (s[j].side == held ? 1 : PA_LEARN_KEEP) < at[dev] * (s[dev].side == held ? 1 : PA_LEARN_KEEP)) dev = j;
  if (dev > 0) {
    int both = known[0] && known[dev], has = both && held > PA_LEARN_HOST;
    best = has ? !(at[0] * PA_LEARN_KEEP < at[dev]) : at[dev] * (both ? PA_LEARN_KEEP : PA_LEARN_MARGIN) < at[0]; best = best ? dev : 0;
  }
  if (!l) return best;
  int64_t taken = atomic_load(&l->at); int ask = -1; double least = 0;
  for (int j = 0; j < m; j++) if (j != best) {
    double plain = s[j].ahead + s[j].alone, loss = at[j] + s[j].ahead - at[best]; if (loss < at[best] / PA_LEARN_LEAST) loss = at[best] / PA_LEARN_LEAST;
    if (j == 0 && !known[0] ? 0 : !(plain * (j == 0 ? 1 : PA_LEARN_MARGIN) < at[best])) continue;   /* (the model itself keeps it out) */
    if (ask < 0 || loss < least) ask = j, least = loss;
  }
  if (ask >= 0) {
    pa_learnt *p = pa_learn_place(t, entry, size, s[ask].side, 1); int64_t was = p ? atomic_load(&p->at) : 0;
    if (p && taken > was && (double)(taken - was) * 1e-9 >= least * PA_LEARN_SHARE && atomic_compare_exchange_strong(&p->at, &was, taken)) { *tried = 1; return ask; }
  }
  if (s[best].side != held) {   /* the side that had the loop loses it: its account begins now */
    pa_learnt *p = held >= 0 ? pa_learn_place(t, entry, size, held, 0) : NULL;
    if (p) atomic_store(&p->at, taken);
    atomic_store(&l->k, (uint64_t)s[best].side + 1);
  }
  return best;
}
static inline void pa_learn_note(pa_learnt *p, double start, double k) {
  uint64_t was = atomic_load(&p->k), now; float f[2]; memcpy(f, &was, 8);
  if (was && k > 0.97 * f[0] && k < 1.03 * f[0] && k > 0.97 * f[1] && k < 1.03 * f[1]) return;   /* (as the two before: no write, which other tasks in the loop would pay for) */
  do now = pa_learn_two(was ? pa_learn_last(was) : start, k); while (!atomic_compare_exchange_weak(&p->k, &was, now));
}
/* behind a turn on a side: what the model had foreseen of it alone, and what it took without what stood before it (seconds) */
static inline void pa_learn_turn(const pa_learn_table *t, const void *entry, const void *loop, int64_t n, int side, double foreseen, double took) {
  int size = pa_learn_size(n); if (!(foreseen > 0) || !(took > 0)) return;
  double k = took / foreseen; if (k < 1e-6) k = 1e-6; if (k > 1e6) k = 1e6;
  double start = pa_learn_start(t, entry, loop, size, side);
  pa_learnt *l = pa_learn_place(t, entry, size, PA_LEARN_LOOP, 1), *p = pa_learn_place(t, entry, size, side, 1), *q = loop != entry ? pa_learn_place(t, loop, size, side, 1) : NULL;
  if (l) atomic_fetch_add(&l->at, (int64_t)(took * 1e9) + 1);
  if (p) pa_learn_note(p, start, k);
  if (q) atomic_store(&q->k, pa_learn_two(k, k));   /* (for the lists to come: the last alone) */
}

/* ---- the build of a text ---- */
#define PA_LEARN_BUILD_START 2.5e-3   /* a START VALUE, seconds a kilobyte of PTX: one card's and one driver's.  A device's own builds correct it */
typedef struct { _Atomic uint64_t k; } pa_learn_builder;   /* a device's last two builds over that */
static inline double pa_learn_build_price(const pa_learn_builder *b, int64_t bytes) {
  uint64_t w = atomic_load(&b->k); float f[2]; memcpy(f, &w, 8);
  return (double)bytes / 1024 * PA_LEARN_BUILD_START * (w ? ((double)f[0] + (double)f[1]) / 2 : 1);
}
static inline void pa_learn_built(pa_learn_builder *b, int64_t bytes, double took) {
  if (bytes <= 0 || !(took > 0)) return;
  double k = took / ((double)bytes / 1024 * PA_LEARN_BUILD_START); uint64_t was = atomic_load(&b->k), now;
  do now = pa_learn_two(was ? pa_learn_last(was) : k > 3 || k < 1.0 / 3 ? k : 1, k); while (!atomic_compare_exchange_weak(&b->k, &was, now));   /* (a first build that is far off is believed at once) */
}
/* 1: the text is built now, for the gain foreseen of this turn and what the loop's turns on the host have lost without it; 0: this turn is the host's, and its loss is added */
static inline int pa_learn_build(const pa_learn_table *t, const void *entry, double gain, double price) {
  pa_learnt *p; if (!(price > 0) || gain >= price) return 1;
  if (!(gain > 0) || !(p = pa_learn_place(t, entry, 0, PA_LEARN_BUILD, 1))) return 0;
  int64_t g = (int64_t)(gain * 1e9); if (atomic_fetch_add(&p->at, g) + g < (int64_t)(price * 1e9)) return 0;
  atomic_store(&p->at, 0); return 1;
}
#endif
