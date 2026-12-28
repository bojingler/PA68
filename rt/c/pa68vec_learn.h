/* pa68vec_learn.h (V8h): what the choice between the host and the devices learns from whole turns of a loop.  No clock and no device here: times come in, a choice goes out, so that tests/native/learn_test.c can play a loop's life.

   A SIDE is the host, or a device by one way (in place, or by copies).  For a side the model foresees what a turn takes alone; behind
   the turn the caller says what it took.  Of the two the table keeps the factor K = took / foreseen, by

     - the entry: the text that runs, a loop with the routines that it was handed (a new list of routines begins with what the loop
       itself learnt last, under any list);
     - the size: one place for every power of four of n (a size not seen begins with the nearest one seen, and never below 1).

   K is the MEAN of the side's last twelve turns, the dearest of them counted as the one next to it: one delay changes no choice, and a side that is dear every
   second, third or fourth turn has what it takes on the average.  It is no less than the least of the last three, nor than half the lesser of the last two: a side
   that has changed for good is seen at the third turn, and at the second where it has changed by much.  Of two turns it is the lesser; of one the lesser of it and the start value, so a side that disappoints has a second turn and then no more.
   A try that is better than K by a tenth begins the twelve anew: an improvement counts at once.

   A device's side of which nothing is known begins with the least that any other side of a device has learnt for the loop, that device's other way or
   another device: a forecast that is wrong is wrong by the loop's count of operations, on every device.

   The side that has the loop keeps it within a tenth.  A side that K keeps out is asked again (a TRY) when what a turn of it is thought to
   lose is no more than 1/32 of what the loop has really taken since it was asked last: asking costs three per cent, whatever the loss.  The loss has the rows' way there
   and back in it, the build of the loop's text where the device has none, and is a quarter of a turn at least.  The host is tried so
   whatever its first iterations say of it, for behind a wait they say too much; a device only where the bare forecast has it faster than the side that has the loop, by PA_LEARN_MARGIN.

   One task at a time tries a side.  The one that begins sets the side's account ahead by 1024 times the loss that is thought, the end of its turn sets it to
   what the loop has taken by then (pa_learn_turn, pa_learn_ended); a turn that fails says nothing, and the side waits for the 1024.  The others go on where the loop is.
   While the division is being tried no device is tried by copies: the division has them.

   The caller writes under one lock (what the first iterations took, and where the next result is made, share a word that is changed by compare-and-swap).  Who only looks may do so without: every word is read whole, and a side's two words that do not belong together make a factor
   between the old one and the new.  A place is found by its key and taken by a compare-and-swap.  A full table learns nothing new and forgets nothing */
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
#define PA_LEARN_SIGN 28        /* no side: what the division's factor goes with (pa_learn_division) */
#define PA_LEARN_SIDES 29
#define PA_LEARN_AHEAD 1024     /* a try is taken for lost after so many times the loss that was thought */
#define PA_LEARN_SEEN 29        /* no sides: the sizes at which anything was measured, what a loop has lost without its text on a device (the size is the device) and whether it is there, and the loop at a size */
#define PA_LEARN_BUILD 30
#define PA_LEARN_LOOP 31
typedef struct { _Alignas(32) _Atomic uint64_t key; _Atomic uint64_t k; _Atomic int64_t at; _Atomic int64_t next; } pa_learnt;
/* k: the six newest factors, ten bits each, the newest lowest, and over them how many of the twelve there are (0: not measured); next: the six before.
   at: the loop's time when the side was asked last or lost the loop, ns.  The loop's place has other things in them: k the side that has it, and 1; at its time; next: where
   its next result is made (the lowest two bits, the caller's: 0 not decided) and, in the upper half, what its first iterations took when they were last read well, and the time before (pa_learn_first).  A build's: k whether the text is there, at the loss for want of it.  The sizes and sides seen: k and at, a bit each */
typedef struct { pa_learnt *at; uint32_t cap; } pa_learn_table;   /* cap a power of two, all zero at first */
typedef struct { int side; double ahead, alone, count, price, k; } pa_learn_side;   /* seconds: what stands before the launch now (the load, the moves), and what the model foresees for the turn
                                                                               itself; count: of equal devices the least; price: of the build that a turn there would need, 0 where the text is there; k: the factor that pa_learn_choose used, written by it */

static inline int pa_learn_size(int64_t n) { return n > 0 ? (63 - __builtin_clzll((uint64_t)n)) / 2 : 0; }
static inline uint64_t pa_learn_two(double before, double last) { float f[2] = { (float)last, (float)before }; uint64_t w; memcpy(&w, f, 8); return w; }
static inline double pa_learn_last(uint64_t w) { float f[2]; memcpy(f, &w, 8); return f[0]; }
/* a factor in ten bits: 32 steps an octave from 2^-12 to 2^20, so it is right to one per cent, and the greater code is the greater factor */
#define PA_LEARN_TURNS 12
static const uint32_t pa_learn_step[32] = {   /* 2^(i / 32), with 28 bits behind the point */
  0x10000000, 0x1059b0d3, 0x10b5586d, 0x111301d0, 0x1172b83c, 0x11d48731, 0x12387a6e, 0x129e9df5,
  0x1306fe0a, 0x1371a737, 0x13dea64c, 0x144e0860, 0x14bfdad5, 0x15342b57, 0x15ab07dd, 0x16247eb0,
  0x16a09e66, 0x171f75e9, 0x17a11474, 0x18258999, 0x18ace542, 0x193737b1, 0x19c49183, 0x1a5503b2,
  0x1ae89f99, 0x1b7f76f3, 0x1c199bde, 0x1cb720dd, 0x1d5818dd, 0x1dfc9733, 0x1ea4afa3, 0x1f50765b };
static inline uint64_t pa_learn_code(double k) {
  k *= 1.0108892860517005; if (!(k > 0)) return 0;   /* (2^(1/64): then the step below is the nearest) */
  uint64_t w; memcpy(&w, &k, 8); int e = (int)(w >> 52) - 1023 + 12, i = 0; if (e < 0) return 0;
  if (e > 31) return 1023;
  const uint32_t f = ((uint32_t)(w >> 24) & 0xFFFFFFF) | 0x10000000; for (int h = 16; h; h >>= 1) if (f >= pa_learn_step[i + h]) i += h;
  return (uint64_t)(e << 5 | i);
}
static inline uint64_t pa_learn_fixed(uint64_t code) { return (uint64_t)pa_learn_step[code & 31] << (code >> 5); }   /* (in units of 2^-40; twelve of them are below 2^64) */
static inline double pa_learn_factor(uint64_t code) { return (double)pa_learn_fixed(code) * 0x1p-40; }
/* K of the turns in two words: 0 of none */
static inline double pa_learn_mean(uint64_t w, uint64_t old) {
  const int n = (int)(w >> 60); if (!n) return 0;
  uint64_t two = w & 1023, a = w >> 10 & 1023, b = 0; if (a < two) two = a;   /* (the lesser of the last two; later the dearest and the next to it) */
  if (n < 3) return pa_learn_factor(two);
  uint64_t three = w >> 20 & 1023, sum = 0; if (two < three) three = two;
  a = 0;
  for (int j = n < 6 ? n : 6, q = 0; q < 2; j = n - 6, w = old, q++) for (; j > 0; j--, w >>= 10) { const uint64_t c = w & 1023; sum += pa_learn_fixed(c); if (c > a) b = a, a = c; else if (c > b) b = c; }
  double m = (double)(sum - pa_learn_fixed(a) + pa_learn_fixed(b)) * 0x1p-40 / n; const double t = pa_learn_factor(three), h = pa_learn_factor(two) / 2; if (m < t) m = t;
  return m < h ? h : m;
}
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
  const pa_learnt *p = pa_learn_place(t, entry, size, side, 0); return p ? pa_learn_mean(atomic_load(&p->k), (uint64_t)atomic_load(&p->next)) : 0;
}
static inline void pa_learn_see(const pa_learn_table *t, const void *entry, int size, int side) {   /* (k: the sizes, a bit each; at: the sides) */
  pa_learnt *p = pa_learn_place(t, entry, 0, PA_LEARN_SEEN, 1); if (!p) return;
  if (!(atomic_load(&p->k) >> size & 1)) atomic_fetch_or(&p->k, (uint64_t)1 << size);
  if (!(atomic_load(&p->at) >> side & 1)) atomic_fetch_or(&p->at, (int64_t)1 << side);
}
static inline double pa_learn_nearest(const pa_learn_table *t, const void *entry, int size, int side) {
  const pa_learnt *p = pa_learn_place(t, entry, 0, PA_LEARN_SEEN, 0); if (!p || !(atomic_load(&p->at) >> side & 1)) return 0;   /* (that side was never measured) */
  const uint32_t seen = (uint32_t)atomic_load(&p->k);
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

/* where a loop's next result is made: 0 not decided, 1 and 2 the caller's */
static inline int pa_learn_next(const pa_learnt *l) { return (int)(atomic_load(&l->next) & 3); }
static inline void pa_learn_next_is(pa_learnt *l, int where) { int64_t was = atomic_load(&l->next); while ((was & 3) != where && !atomic_compare_exchange_weak(&l->next, &was, (was & ~(int64_t)3) | where)) { } }
/* What the first iterations took (nanoseconds each), as it is to be counted.  A thread that has slept for some milliseconds at a stretch may compute at half its pace for a
   while, longer than anything that could be thrown away (short naps spare it that: pa_vec_nap): the host then looks dearer just where the device has the loop.  So behind a wait
   the lesser of the last two figures that had no wait before them counts, if it is less: of two, for a figure that was dear by chance is what gives a device the loop.
   Each is kept in 16 bits, the upper half of a float */
static inline uint32_t pa_learn_short(double v) { float f = (float)v; uint32_t w; memcpy(&w, &f, 4); return (w + 0x8000) >> 16; }
static inline double pa_learn_long(uint32_t w) { float f; w <<= 16; memcpy(&f, &w, 4); return f; }
static inline double pa_learn_first(pa_learnt *l, double each, int behind) {   /* l: the loop's place at the size, NULL where nothing is noted of it */
  if (!l || !(each > 0)) return each;
  int64_t was = atomic_load(&l->next), now;
  if (behind) {
    const uint32_t a = (uint32_t)((uint64_t)was >> 48), b = (uint32_t)((uint64_t)was >> 32) & 0xFFFF; const double v = pa_learn_long(b && b < a ? b : a);   /* (positive floats are in the order of their bits) */
    return a && v * 1.01 < each ? v : each;   /* (less by more than 16 bits leave out) */
  }
  do now = (int64_t)((uint64_t)pa_learn_short(each) << 48 | ((uint64_t)was >> 48) << 32) | (was & 3); while (now != was && !atomic_compare_exchange_weak(&l->next, &was, now));
  return each;
}

/* the choice: s[0] is the host, the others the devices that can do the loop; the index of the side, *tried 1 where it is asked again.  look: nothing
   is written, and what comes back is what would be chosen.  l: the loop's place at the size, where the caller has it */
static inline int pa_learn_choose_at(const pa_learn_table *t, pa_learnt *l, const void *entry, const void *loop, int64_t n, pa_learn_side *s, int m, int *tried, int look) {
  int size = pa_learn_size(n), known[PA_LEARN_SIDES], dev = -1, best = 0; double at[PA_LEARN_SIDES];
  /* (the sides measured at any size, of the entry and of the loop under any list: of most loops that the host keeps no device's ever is) */
  const pa_learnt *of = pa_learn_place(t, entry, 0, PA_LEARN_SEEN, 0), *ol = loop != entry ? pa_learn_place(t, loop, 0, PA_LEARN_SEEN, 0) : NULL;
  const uint64_t here = of ? (uint64_t)atomic_load(&of->at) : 0, any = here | (ol ? (uint64_t)atomic_load(&ol->at) : 0), devices = any & (((uint64_t)1 << PA_LEARN_PART) - 1) & ~(uint64_t)1;
  if (!l) l = pa_learn_place(t, entry, size, PA_LEARN_LOOP, !look);
  int held = l ? (int)atomic_load(&l->k) - 1 : -1;
  *tried = 0; if (m > PA_LEARN_SIDES) m = PA_LEARN_SIDES;
  for (int j = 0; j < m; j++) {
    double k = here >> s[j].side & 1 ? pa_learn_known(t, entry, size, s[j].side) : 0; known[j] = k > 0;
    s[j].k = known[j] ? k : (s[j].side == PA_LEARN_HOST ? any & 1 : devices) ? pa_learn_start(t, entry, loop, size, s[j].side) : 1; at[j] = s[j].ahead + s[j].k * s[j].alone;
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
  const pa_learnt *all = m > 2 ? pa_learn_place(t, entry, size, PA_LEARN_DIVIDED, 0) : NULL; const int shared = all && atomic_load(&all->at) > taken;   /* (the division is being tried) */
  for (int j = 0; j < m; j++) if (j != best && s[j].side != held) {   /* (the side that had the loop until now: its account begins with this choice) */
    double plain = s[j].ahead + s[j].alone, loss = at[j] + s[j].ahead + s[j].price - at[best]; if (loss < at[best] / PA_LEARN_LEAST) loss = at[best] / PA_LEARN_LEAST;
    if (j > 0 && !(plain * PA_LEARN_MARGIN < at[best])) continue;   /* (the model itself keeps it out) */
    if (shared && j > 0 && s[j].side < PA_LEARN_PART && s[j].side % 2 == 0) continue;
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
static inline int pa_learn_choose(const pa_learn_table *t, const void *entry, const void *loop, int64_t n, pa_learn_side *s, int m, int *tried, int look) { return pa_learn_choose_at(t, NULL, entry, loop, n, s, m, tried, look); }
static inline uint64_t pa_learn_alone(double k) { uint64_t c = pa_learn_code(k); return (uint64_t)1 << 60 | c << 10 | c; }
/* a turn's factor; start: what the side began with, tried: the turn was a try */
static inline void pa_learn_note(pa_learnt *p, double start, double k, int tried) {
  uint64_t w = atomic_load(&p->k), old = (uint64_t)atomic_load(&p->next), c = pa_learn_code(k); int n = (int)(w >> 60); const uint64_t six = ((uint64_t)1 << 60) - 1;
  if (n && tried && k * PA_LEARN_KEEP < pa_learn_mean(w, old)) n = 0, start = k;
  if (!n) { atomic_store(&p->k, (uint64_t)1 << 60 | pa_learn_code(start) << 10 | c); atomic_store(&p->next, 0); return; }
  /* (what it began with moves on, always behind the turns that count) */
  uint64_t now = (uint64_t)(n < PA_LEARN_TURNS ? n + 1 : n) << 60 | (w << 10 & six) | c, then = (old << 10 & six) | (w >> 50 & 1023);
  if (now != w || then != old) { atomic_store(&p->next, (int64_t)then); atomic_store(&p->k, now); }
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
  pa_learnt *p = pa_learn_place(t, entry, pa_learn_size(n), PA_LEARN_DIVIDED, 0), *q = pa_learn_place(t, entry, pa_learn_size(n), PA_LEARN_SIGN, 0); if (!p || !atomic_load(&p->k)) return;
  uint64_t was = q ? atomic_load(&q->k) : 0, now = (uint64_t)sign; float a, b; uint32_t x = (uint32_t)was, y = (uint32_t)now; memcpy(&a, &x, 4); memcpy(&b, &y, 4);
  if (was >> 32 != now >> 32 || !(b < a * PA_LEARN_KEEP && a < b * PA_LEARN_KEEP)) { atomic_store(&p->k, 0); atomic_store(&p->next, 0); }
}
static inline void pa_learn_divided(const pa_learn_table *t, const void *entry, int64_t n, int64_t sign) {   /* behind its turn */
  pa_learnt *q = pa_learn_place(t, entry, pa_learn_size(n), PA_LEARN_SIGN, 1); if (q) atomic_store(&q->k, (uint64_t)sign);
}
/* a part of a divided loop on a device: its factor, without the loop's time (the division's turn has that) */
static inline void pa_learn_part(const pa_learn_table *t, const void *entry, const void *loop, int64_t n, int side, double start, double foreseen, double took) {
  int size = pa_learn_size(n); if (!(foreseen > 0) || !(took > 0)) return;
  double k = took / foreseen; if (k < 1e-6) k = 1e-6; if (k > 1e6) k = 1e6;
  pa_learnt *p = pa_learn_place(t, entry, size, side, 1), *q = loop != entry ? pa_learn_place(t, loop, size, side, 1) : NULL;
  if (p) pa_learn_note(p, start, k, 0);
  if (q) atomic_store(&q->k, pa_learn_alone(k));
  pa_learn_see(t, entry, size, side); if (q) pa_learn_see(t, loop, size, side);
}
/* behind a turn on a side: what the model had foreseen of it alone, and what it took without what stood before it (seconds); start: the factor that
   the choice used (0: worked out here); tried: the turn was a try; l as above */
static inline void pa_learn_turn_at(const pa_learn_table *t, pa_learnt *l, const void *entry, const void *loop, int64_t n, int side, double start, double foreseen, double took, int tried) {
  int size = pa_learn_size(n); if (!(foreseen > 0) || !(took > 0)) { if (tried) pa_learn_ended(t, entry, n, side); return; }
  double k = took / foreseen; if (k < 1e-6) k = 1e-6; if (k > 1e6) k = 1e6;
  if (!(start > 0)) start = pa_learn_start(t, entry, loop, size, side);
  if (!l) l = pa_learn_place(t, entry, size, PA_LEARN_LOOP, 1);
  pa_learnt *p = pa_learn_place(t, entry, size, side, 1), *q = loop != entry ? pa_learn_place(t, loop, size, side, 1) : NULL;
  int64_t more = (int64_t)(took * 1e9) + 1, taken = l ? atomic_fetch_add(&l->at, more) + more : 0;
  if (!p || !atomic_load(&p->k)) pa_learn_see(t, entry, size, side);
  if (p) { pa_learn_note(p, start, k, tried); if (tried) atomic_store(&p->at, taken); }
  if (q) pa_learn_see(t, loop, size, side);
  if (q) atomic_store(&q->k, pa_learn_alone(k));   /* (for the lists to come: the last alone) */
}

static inline void pa_learn_turn(const pa_learn_table *t, const void *entry, const void *loop, int64_t n, int side, double start, double foreseen, double took, int tried) { pa_learn_turn_at(t, NULL, entry, loop, n, side, start, foreseen, took, tried); }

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
/* a text is built: what the loop's turns have lost was lost for want of any, and one is there now */
static inline void pa_learn_paid(const pa_learn_table *t, const void *entry) { pa_learnt *p; for (int d = 0; d < (PA_LEARN_SIDES - 1) / 2; d++) if ((p = pa_learn_place(t, entry, d, PA_LEARN_BUILD, 0))) atomic_store(&p->at, 0); }
/* 1: the text is built for that device now, for the gain foreseen of this turn and what the loop's turns elsewhere have lost without it; 0: this turn goes elsewhere, and its loss is added */
static inline int pa_learn_build(const pa_learn_table *t, const void *entry, int device, double gain, double price) {
  pa_learnt *p; if (!(price > 0)) return 1;
  if (gain < price) {
    if (!(gain > 0) || !(p = pa_learn_place(t, entry, device, PA_LEARN_BUILD, 1))) return 0;
    int64_t g = (int64_t)(gain * 1e9); if (atomic_fetch_add(&p->at, g) + g < (int64_t)(price * 1e9)) return 0;
  }
  pa_learn_paid(t, entry); return 1;
}
#endif
