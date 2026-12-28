/* pa68vec_learn.h (V8h): what the choice between the host and the devices learns from whole turns of a loop.  No clock and no device here: times come in, a choice goes out, so that tests/native/learn_test.c can play a loop's life.

   A SIDE is the host, or a device by one way (in place, or by copies).  For a side the model foresees what a turn takes alone; behind
   the turn the caller says what it took.  Of the two the table keeps the factor K = took / foreseen, by

     - the entry: the text that runs, a loop with the routines that it was handed (a new list of routines begins with what the loop
       itself learnt last, under any list);
     - the size: one place for every power of four of n (a size not seen begins with the nearest one seen, and never below 1).

   K is the LESSER of the last two, the start value standing before the first: one delay changes no choice, an improvement counts at
   once, and a side that disappoints is tried a second time and then no more.

   A device's side of which nothing is known begins with the least that any other side of a device has learnt for the loop, that device's other way or
   another device: a forecast that is wrong is wrong by the loop's count of operations, on every device.

   The side that has the loop keeps it within a tenth.  A side that K alone keeps out is asked again (a TRY) when what a turn of it is thought to
   lose (with the rows' way there and back; a quarter of a turn at least) is no more than 1/32 of what the loop has really taken since it was asked last:
   asking costs three per cent, whatever the loss.  The host's first turn at a size where a device has the loop stands under the same account, though nothing
   but the forecast speaks of it: where that says a hundred times slower it is practically never asked, and a device foreseen as slower than the side that has the loop never.

   One task at a time tries a side.  The one that begins sets the side's account ahead by 1024 times the loss that is thought, the end of its turn sets it to
   what the loop has taken by then (pa_learn_turn, pa_learn_ended); a turn that fails says nothing, and the side waits for the 1024.  The others go on where the loop is.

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
#define PA_LEARN_PART 17        /* (V8h4) device i with a part of the loop: 17 + i, so that what devices take beside each other says nothing of one alone */
#define PA_LEARN_DIVIDED 27     /* the loop divided among devices, by copies */
#define PA_LEARN_SIDES 29
#define PA_LEARN_AHEAD 1024     /* a try is taken for lost after so many times the loss that was thought */
#define PA_LEARN_SEEN 29        /* no sides: the sizes at which anything was measured, what a loop has lost without its text on a device (the size is the device) and whether it is there, and the loop at a size */
#define PA_LEARN_BUILD 30
#define PA_LEARN_LOOP 31
typedef struct { _Alignas(32) _Atomic uint64_t key; _Atomic uint64_t k; _Atomic int64_t at, next; } pa_learnt;   /* k: the factor before and the last, two floats; 0 not measured (the loop's place: the side that has it, and 1).
                                                                               at: the loop's time when the side was asked last or lost the loop (the loop's place: its time; the build's: the loss), ns.
                                                                               next: the loop's place alone, the caller's: where its next result is made (0 not decided) */
typedef struct { pa_learnt *at; uint32_t cap; } pa_learn_table;   /* cap a power of two, all zero at first */
typedef struct { int side; double ahead, alone, count, k; } pa_learn_side;   /* seconds: what stands before the launch now (the load, the moves), and what the model foresees for the turn
                                                                               itself; count: of equal devices the least; k: the factor that pa_learn_choose used, written by it */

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
static inline uint32_t pa_learn_seen(const pa_learn_table *t, const void *entry) { const pa_learnt *p = pa_learn_place(t, entry, 0, PA_LEARN_SEEN, 0); return p ? (uint32_t)atomic_load(&p->k) : 0; }
static inline void pa_learn_see(const pa_learn_table *t, const void *entry, int size, int side) {   /* (k: the sizes, a bit each; at: the sides) */
  pa_learnt *p = pa_learn_place(t, entry, 0, PA_LEARN_SEEN, 1); if (!p) return;
  if (!(atomic_load(&p->k) >> size & 1)) atomic_fetch_or(&p->k, (uint64_t)1 << size);
  if (!(atomic_load(&p->at) >> side & 1)) atomic_fetch_or(&p->at, (int64_t)1 << side);
}
static inline double pa_learn_nearest(const pa_learn_table *t, const void *entry, int size, int side) {
  uint32_t seen = pa_learn_seen(t, entry);
  for (int far = 0; seen && far < 32; far++) {
    double k = size - far >= 0 && seen >> (size - far) & 1 ? pa_learn_known(t, entry, size - far, side) : 0; if (k > 0) return k;
    k = size + far < 32 && seen >> (size + far) & 1 ? pa_learn_known(t, entry, size + far, side) : 0; if (k > 0) return k;
  }
  return 0;
}
/* the least factor of the devices' other sides */
static inline double pa_learn_others(const pa_learn_table *t, const void *entry, int size, int side) {
  const pa_learnt *p = pa_learn_place(t, entry, 0, PA_LEARN_SEEN, 0); double k = 0;
  for (uint64_t m = p ? (uint64_t)atomic_load(&p->at) & (((uint64_t)1 << PA_LEARN_PART) - 1) & ~((uint64_t)1 << PA_LEARN_HOST | (uint64_t)1 << side) : 0; m;   /* (V8h4: of devices alone) */ m &= m - 1) {
    double q = pa_learn_nearest(t, entry, size, __builtin_ctzll(m)); if (q > 0 && (!(k > 0) || q < k)) k = q;
  }
  return k;
}
/* the factor of a side that is not measured at a size: its own at the nearest one, else the loop's under its last list, else (a device's) the least of the other devices' sides */
static inline double pa_learn_start(const pa_learn_table *t, const void *entry, const void *loop, int size, int side) {
  if (side == PA_LEARN_DIVIDED) return 1;   /* (its forecast is made of its parts' factors: its own has what these do not explain) */
  if (side >= PA_LEARN_PART && side < PA_LEARN_DIVIDED) {   /* (a part begins with its device's by copies) */
    const int alone = 2 + 2 * (side - PA_LEARN_PART); double q = pa_learn_nearest(t, entry, size, side); if (q > 0) return q;
    q = pa_learn_known(t, entry, size, alone); return q > 0 ? q : pa_learn_start(t, entry, loop, size, alone);
  }
  double k = pa_learn_nearest(t, entry, size, side); if (!(k > 0) && loop != entry) k = pa_learn_nearest(t, loop, size, side);
  if (!(k > 0) && side != PA_LEARN_HOST) { k = pa_learn_others(t, entry, size, side); if (!(k > 0) && loop != entry) k = pa_learn_others(t, loop, size, side); }
  return k > 1 ? k : 1;
}

/* the choice: s[0] is the host, the others the devices that can do the loop; the index of the side, *tried 1 where it is asked again.  look: nothing
   is written, and what comes back is what would be chosen */
static inline int pa_learn_choose(const pa_learn_table *t, const void *entry, const void *loop, int64_t n, pa_learn_side *s, int m, int *tried, int look) {
  int size = pa_learn_size(n), known[PA_LEARN_SIDES], dev = -1, best = 0; double at[PA_LEARN_SIDES];
  int any = pa_learn_seen(t, entry) || (loop != entry && pa_learn_seen(t, loop));   /* (of most loops the host keeps nothing is ever measured) */
  pa_learnt *l = pa_learn_place(t, entry, size, PA_LEARN_LOOP, !look); int held = l ? (int)atomic_load(&l->k) - 1 : -1;
  *tried = 0; if (m > PA_LEARN_SIDES) m = PA_LEARN_SIDES;
  for (int j = 0; j < m; j++) {
    double k = any ? pa_learn_known(t, entry, size, s[j].side) : 0; known[j] = k > 0;
    s[j].k = known[j] ? k : any ? pa_learn_start(t, entry, loop, size, s[j].side) : 1; at[j] = s[j].ahead + s[j].k * s[j].alone;
  }
  for (int j = 1; j < m; j++) {
    double a = at[j] * (s[j].side == held ? 1 : PA_LEARN_KEEP), b = dev < 0 ? 0 : at[dev] * (s[dev].side == held ? 1 : PA_LEARN_KEEP);
    if (dev < 0 || a < b || (a == b && s[j].count < s[dev].count)) dev = j;
  }
  if (dev > 0) {
    int both = known[0] && known[dev], has = both && held > PA_LEARN_HOST;
    best = has ? !(at[0] * PA_LEARN_KEEP < at[dev]) : at[dev] * (both ? PA_LEARN_KEEP : PA_LEARN_MARGIN) < at[0]; best = best ? dev : 0;
  }
  if (!l) return best;
  int64_t taken = atomic_load(&l->at), since = 0; int ask = -1; double least = 0; pa_learnt *asked = NULL;
  for (int j = 0; j < m; j++) if (j != best) {
    double plain = s[j].ahead + s[j].alone, loss = at[j] + s[j].ahead - at[best]; if (loss < at[best] / PA_LEARN_LEAST) loss = at[best] / PA_LEARN_LEAST;
    if (j == 0 && !known[0] ? 0 : !(plain * (j == 0 ? 1 : PA_LEARN_MARGIN) < at[best])) continue;   /* (the model itself keeps it out) */
    pa_learnt *p = pa_learn_place(t, entry, size, s[j].side, !look); int64_t was = p ? atomic_load(&p->at) : 0;
    if (!(p || look) || taken <= was || !((double)(taken - was) * 1e-9 >= loss * PA_LEARN_SHARE)) continue;   /* (not due) */
    if (ask < 0 || loss < least) ask = j, least = loss, asked = p, since = was;
  }
  if (ask >= 0) {
    double ahead = least * PA_LEARN_AHEAD * 1e9;
    if (look || atomic_compare_exchange_strong(&asked->at, &since, taken + (int64_t)(ahead < 1e17 ? ahead : 1e17))) { *tried = 1; return ask; }
  }
  if (!look && s[best].side != held) {   /* the side that had the loop loses it: its account begins now */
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
/* a try that ended without a measure: the side was asked, now */
static inline void pa_learn_ended(const pa_learn_table *t, const void *entry, int64_t n, int side) {
  const pa_learnt *l = pa_learn_place(t, entry, pa_learn_size(n), PA_LEARN_LOOP, 0); pa_learnt *p = pa_learn_place(t, entry, pa_learn_size(n), side, 0);
  if (p) atomic_store(&p->at, l ? atomic_load(&l->at) : 0);
}
/* (V8h4) The factor of a division: it goes with the devices that shared the loop and with what the parts' factors made of the forecast (`by`: the forecast over the one with every
   factor 1).  Where other devices would share it now, or those factors have moved it by more than a tenth, it is forgotten and begins again at 1: what it had
   held was a mistake of the parts' forecasts, which they have corrected since.  A tenth: less than that moves no choice (PA_LEARN_KEEP) */
static inline int64_t pa_learn_sign(uint32_t set, double by) { float f = (float)by; uint32_t b; memcpy(&b, &f, 4); return (int64_t)((uint64_t)set << 32 | b); }
static inline void pa_learn_division(const pa_learn_table *t, const void *entry, int64_t n, int64_t sign) {   /* before a choice: whether what was learnt of it holds */
  pa_learnt *p = pa_learn_place(t, entry, pa_learn_size(n), PA_LEARN_DIVIDED, 0); if (!p || !atomic_load(&p->k)) return;
  uint64_t was = (uint64_t)atomic_load(&p->next), now = (uint64_t)sign; float a, b; uint32_t x = (uint32_t)was, y = (uint32_t)now; memcpy(&a, &x, 4); memcpy(&b, &y, 4);
  if (was >> 32 != now >> 32 || !(b < a * PA_LEARN_KEEP && a < b * PA_LEARN_KEEP)) atomic_store(&p->k, 0);
}
static inline void pa_learn_divided(const pa_learn_table *t, const void *entry, int64_t n, int64_t sign) {   /* behind its turn */
  pa_learnt *p = pa_learn_place(t, entry, pa_learn_size(n), PA_LEARN_DIVIDED, 0); if (p) atomic_store(&p->next, sign);
}
/* a try of one side holds others too: their accounts are set as far ahead as its own */
static inline void pa_learn_hold(const pa_learn_table *t, const void *entry, int64_t n, int side, int with) {
  const pa_learnt *p = pa_learn_place(t, entry, pa_learn_size(n), side, 0); pa_learnt *q = pa_learn_place(t, entry, pa_learn_size(n), with, 1);
  if (p && q && atomic_load(&q->at) < atomic_load(&p->at)) atomic_store(&q->at, atomic_load(&p->at));
}
/* a part of a divided loop on a device: its factor, without the loop's time (the division's turn has that) */
static inline void pa_learn_part(const pa_learn_table *t, const void *entry, const void *loop, int64_t n, int side, double start, double foreseen, double took) {
  int size = pa_learn_size(n); if (!(foreseen > 0) || !(took > 0)) return;
  double k = took / foreseen; if (k < 1e-6) k = 1e-6; if (k > 1e6) k = 1e6;
  pa_learnt *p = pa_learn_place(t, entry, size, side, 1), *q = loop != entry ? pa_learn_place(t, loop, size, side, 1) : NULL;
  if (p) pa_learn_note(p, start, k);
  if (q) atomic_store(&q->k, pa_learn_two(k, k));
  pa_learn_see(t, entry, size, side); if (q) pa_learn_see(t, loop, size, side);
}
/* behind a turn on a side: what the model had foreseen of it alone, and what it took without what stood before it (seconds); start: the factor that
   the choice used (0: worked out here); tried: the turn was a try */
static inline void pa_learn_turn(const pa_learn_table *t, const void *entry, const void *loop, int64_t n, int side, double start, double foreseen, double took, int tried) {
  int size = pa_learn_size(n); if (!(foreseen > 0) || !(took > 0)) { if (tried) pa_learn_ended(t, entry, n, side); return; }
  double k = took / foreseen; if (k < 1e-6) k = 1e-6; if (k > 1e6) k = 1e6;
  if (!(start > 0)) start = pa_learn_start(t, entry, loop, size, side);
  pa_learnt *l = pa_learn_place(t, entry, size, PA_LEARN_LOOP, 1), *p = pa_learn_place(t, entry, size, side, 1), *q = loop != entry ? pa_learn_place(t, loop, size, side, 1) : NULL;
  int64_t more = (int64_t)(took * 1e9) + 1, taken = l ? atomic_fetch_add(&l->at, more) + more : 0;
  if (p) { pa_learn_note(p, start, k); if (tried) atomic_store(&p->at, taken); }
  pa_learn_see(t, entry, size, side); if (q) pa_learn_see(t, loop, size, side);
  if (q) atomic_store(&q->k, pa_learn_two(k, k));   /* (for the lists to come: the last alone) */
}

/* ---- the build of a text ---- */
#define PA_LEARN_BUILD_START 2.5e-3   /* a START VALUE, seconds a kilobyte of PTX: one card's and one driver's, for a device whose record says none.  A device's own builds correct it */
typedef struct { _Atomic uint64_t k; } pa_learn_builder;   /* a device's last two builds over its start value */
static inline double pa_learn_build_price(const pa_learn_builder *b, int64_t bytes, double start) {
  uint64_t w = atomic_load(&b->k); float f[2]; memcpy(f, &w, 8);
  return (double)bytes / 1024 * start * (w ? ((double)f[0] + (double)f[1]) / 2 : 1);
}
static inline void pa_learn_built(pa_learn_builder *b, int64_t bytes, double start, double took) {
  if (bytes <= 0 || !(took > 0) || !(start > 0)) return;
  double k = took / ((double)bytes / 1024 * start); uint64_t was = atomic_load(&b->k), now;
  do now = pa_learn_two(was ? pa_learn_last(was) : k > 3 || k < 1.0 / 3 ? k : 1, k); while (!atomic_compare_exchange_weak(&b->k, &was, now));   /* (a first build that is far off is believed at once) */
}
/* whether a device has the program of a text; and that it has, or never will (the driver refused the text).  A full table: as if it had */
static inline int pa_learn_ready(const pa_learn_table *t, const void *entry, int device) { const pa_learnt *p = pa_learn_place(t, entry, device, PA_LEARN_BUILD, 1); return !p || atomic_load(&p->k) != 0; }
static inline void pa_learn_make_ready(const pa_learn_table *t, const void *entry, int device) { pa_learnt *p = pa_learn_place(t, entry, device, PA_LEARN_BUILD, 1); if (p) atomic_store(&p->k, 1); }
/* 1: the text is built for that device now, for the gain foreseen of this turn and what the loop's turns elsewhere have lost without it; 0: this turn goes elsewhere, and its loss is added */
static inline int pa_learn_build(const pa_learn_table *t, const void *entry, int device, double gain, double price) {
  pa_learnt *p; if (!(price > 0)) return 1;
  if (gain < price) {
    if (!(gain > 0) || !(p = pa_learn_place(t, entry, device, PA_LEARN_BUILD, 1))) return 0;
    int64_t g = (int64_t)(gain * 1e9); if (atomic_fetch_add(&p->at, g) + g < (int64_t)(price * 1e9)) return 0;
  }
  for (int d = 0; d < (PA_LEARN_SIDES - 1) / 2; d++) if ((p = pa_learn_place(t, entry, d, PA_LEARN_BUILD, 0))) atomic_store(&p->at, 0);   /* (what the turns have lost was lost for want of any text: one is there now) */
  return 1;
}
#endif
