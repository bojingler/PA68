/* unit test of the rules that say which rows cannot be had (X86; rt/c/pa68rt.h: pa_row_count, pa_row_dim and
   pa_row_elems_exact, pa_trim_one and pa_trim_up, pa_loop_count, pa_times_room, pa_width_room, pa_new_row1,
   pa_new_row_d; rt/c/pa68native.c: pa_n_init_storage, pa_n_times_room), against a model in integers of 128 bits,
   and of the allocators below them at the end of the integers (pa_heap_d, pa68_gc_alloc).  The data stack's
   allocators at the end of the integers are in ds_test.c.

   The bounds: any two integers, and a dimension whose upper bound is less than its lower one has no elements,
   however far apart they lie; a dimension with elements has an integral number of them (u - l is max int - 1 at
   most), whatever the other dimensions are; the upper bound of a trim, d + (u - l), is worked out exactly (the
   difference may be beyond the integers while the bound is not).  A generator with a dimension of more
   elements and a trim whose upper bound is no integer are the failure `implementation`.  The storage: the
   elements of a row take as many bytes as there are elements (the product of the lengths of its dimensions;
   none where a dimension is empty) times the size of one, and a row whose elements take 2^47 bytes or more is
   the failure `resource exhaustion`.  The dimensions are asked first.  Each failure is at the node given; here
   the runtime is told that a session runs, so a failure comes back to the test (as to the host of a session)
   and its text is read from the standard error.

   Bounds and counts are drawn around every place where something used to wrap or a rule changes its answer:
   the ends of the integers, 2^47 and its quotients by the element sizes, 2^15 and 2^23 (where the ordinary row's
   short cut ends), 2^32 (two lengths whose product is 2^64), and small numbers.  What comes back is compared with the model,
   as the makers ask and the exact way alone; a refusal must be the right one of the two, name the node and
   leave the data stack as it was; a row that is made has the bounds asked for and storage for every element
   (the last one is written). */
#define _GNU_SOURCE 1
#define PA_PROGRAM 1
#include "pa68rt.h"
#include "pa68desc.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/wait.h>
static const char *pa_pos(int64_t node) { static char b[40]; snprintf(b, sizeof b, "node%ld", (long)node); return b; }
static int failures = 0; static long step = 0, tried = 0, refusals = 0, made = 0;
#define CHECK(c) do { if (!(c)) { if (failures < 20) printf("rows_test: FAIL %s (line %d, step %ld)\n", #c, __LINE__, step); failures++; } } while (0)
extern void pa_x_session_begin(void);
extern void pa_n_init_storage(const pa_desc *d, void *p, const int64_t *bounds, int64_t nb, int on_heap, int64_t node);
extern void pa_n_times_room(const pa_row1 *s, int64_t n, int64_t node);
typedef __int128 wide;
#define LIMIT ((wide)1 << 47)
static uint64_t seed = 0x2545F4914F6CDD1Dull;
static uint64_t rnd(void) { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; return seed; }

/* ---- the failure, caught: the text the runtime wrote on the standard error ---- */
static int errfd = -1; static char said[600];
static void listen(void) { errfd = memfd_create("rows_test", 0); fflush(stderr); dup2(errfd, 2); }
static void heard(void) {   /* what was written since the last call, into said */
  off_t n = lseek(errfd, 0, SEEK_CUR); if (n > (off_t)sizeof said - 1) n = sizeof said - 1;
  ssize_t k = pread(errfd, said, (size_t)n, 0); said[k > 0 ? k : 0] = 0;
  if (ftruncate(errfd, 0) != 0) said[0] = 0;
  lseek(errfd, 0, SEEK_SET);
}
/* runs the call; where it was refused at node, 1: by the failure `resource exhaustion`, a row beyond the address space;
   2: by the failure `implementation`, a bound or the number of elements of a dimension beyond the integers (STORAGE, BOUNDS) */
enum { STORAGE = 1, BOUNDS = 2 };
static int refused_at(int64_t node) {
  char storage[200], bounds[200];
  snprintf(storage, sizeof storage, "node%ld: error F-resource-exhaustion: a row beyond the address space in task main\n", (long)node);
  snprintf(bounds, sizeof bounds, "node%ld: error F-implementation: a bound, or the number of elements of a dimension, beyond the integers in task main\n", (long)node);
  heard(); refusals++;
  if (strcmp(said, bounds) == 0) { CHECK(pa_status == 70); return BOUNDS; }
  CHECK(strcmp(said, storage) == 0); CHECK(pa_status == 71);
  return STORAGE;
}
#define REFUSED(call, node) ({ int refused_; tried++; if (setjmp(pa_stop_jb) == 0) { call; heard(); CHECK(said[0] == 0); refused_ = 0; } else refused_ = refused_at(node); refused_; })
static int64_t sum(int64_t a, int64_t b) { __int128 s = (__int128)a + (__int128)b; return s > INT64_MAX ? INT64_MAX : s < INT64_MIN ? INT64_MIN : (int64_t)s; }   /* kept inside the integers */

/* ---- the model ---- */
static wide model_row(int dims, const int64_t *lw, const int64_t *up, wide es) {   /* the number of elements; -2: a dimension has more than the integers count, -1: the storage */
  wide n = 1; int flat = 0;
  for (int d = 0; d < dims; d++) { wide more = (wide)up[d] - (wide)lw[d]; if (more > (wide)INT64_MAX - 1) return -2; }   /* (a dimension without elements: any bounds) */
  for (int d = 0; d < dims; d++) {
    if (up[d] < lw[d]) { flat = 1; continue; }
    if (n < LIMIT) n *= (wide)up[d] - (wide)lw[d] + 1;   /* (n stays below 2^47 * 2^63) */
  }
  if (flat) return 0;
  return n >= LIMIT || n * es >= LIMIT ? -1 : n;   /* (n is below 2^110, es below 2^31: the model itself must not wrap) */
}
static int code(wide want) { return want == -2 ? BOUNDS : want == -1 ? STORAGE : 0; }   /* what REFUSED yields for the model's answer */
static wide model_loop(int64_t from, int64_t by, int64_t to, wide es) {
  if (by > 0 ? to < from : to > from) return 0;
  wide diff = by > 0 ? (wide)to - (wide)from : (wide)from - (wide)to, pace = by > 0 ? (wide)by : -(wide)by;
  wide count = diff / pace + 1;   /* (at most 2^64) */
  return count * es >= LIMIT ? -1 : count;
}

/* the question as the makers of a row ask it (the text the C backend writes; pa_n_init_at in rt/c/pa68native.c): the
   ordinary row a dimension at a time, any other row the exact way */
static int64_t asked(int dims, const int64_t *lw, const int64_t *up, size_t es, int64_t node) {
  uint64_t n = 1; int ordinary = 1;
  for (int d = 0; d < dims; d++) ordinary &= pa_row_dim(&n, lw[d], up[d]);
  return ordinary && pa_row_ordinary(es) ? (int64_t)n : pa_row_elems_exact(dims, lw, up, es, node);
}

/* ---- numbers around the places that matter ---- */
static int64_t near(void) {
  static const int shifts[] = { 0, 1, 2, 3, 11, 12, 14, 15, 16, 22, 23, 24, 31, 32, 33, 38, 39, 42, 43, 44, 45, 46, 47, 48, 55, 60, 61, 62 };
  uint64_t pick = rnd() % 40; int64_t v;
  if (pick < 28) v = (int64_t)1 << shifts[pick];
  else if (pick < 30) v = INT64_MAX;
  else if (pick < 32) v = INT64_MIN;
  else if (pick < 34) v = 0;
  else if (pick < 36) v = (int64_t)(((uint64_t)1 << 47) / (uint64_t)(1 + rnd() % 600));
  else v = (int64_t)(rnd() % 100);
  if (rnd() % 3 == 0 && v != INT64_MIN) v = -v;
  int64_t jitter = (int64_t)(rnd() % 7) - 3;
  if (rnd() % 2 == 0 && !((jitter > 0 && v > INT64_MAX - jitter) || (jitter < 0 && v < INT64_MIN - jitter))) v += jitter;
  return v;
}
static size_t size(void) { static const size_t sizes[] = { 1, 2, 4, 8, 16, 24, 40, 63, 64, 65, 512, 4096, 65536, 0x7fffffff, (1 << 23) - 1, 1 << 23 }; return sizes[rnd() % 16]; }

/* ---- the question, as the makers ask it and the exact way alone, against the model ---- */
static void elems(long turns) {
  for (long t = 0; t < turns; t++) {
    step++;
    int dims = 1 + (int)(rnd() % 5); int64_t lw[5], up[5]; size_t es = size();
    for (int d = 0; d < dims; d++) {
      lw[d] = rnd() % 4 == 0 ? 1 : near();
      int64_t len = near(); if (len < 0 && len != INT64_MIN && rnd() % 5 != 0) len = -len;
      up[d] = rnd() % 5 == 0 ? near() : sum(sum(lw[d], len), -1);   /* any number, or the lower bound and a length around a place that matters */
    }
    wide want = model_row(dims, lw, up, (wide)es); int64_t got = -2, exact = -2;
    int r1 = REFUSED(got = asked(dims, lw, up, es, 1000 + t % 7), 1000 + t % 7);
    int r2 = REFUSED(exact = pa_row_elems_exact(dims, lw, up, es, 3), 3);
    CHECK(r1 == code(want)); CHECK(r2 == code(want));
    if (want >= 0) { CHECK((wide)got == want); CHECK((wide)exact == want); }
  }
}
/* every element size at its last row and the first beyond it, in one dimension and in two */
static void edges(void) {
  static const size_t sizes[] = { 1, 2, 3, 4, 8, 16, 24, 40, 64, 65, 100, 512, 1000, 4096 };
  for (int k = 0; k < 14; k++) {
    step++;
    size_t es = sizes[k]; int64_t most = (int64_t)((((uint64_t)1 << 47) - 1) / es); int64_t got = 0;
    int64_t lw1[1] = { 1 }, up1[1] = { most };
    CHECK(!REFUSED(got = asked(1, lw1, up1, es, 5), 5)); CHECK(got == most);
    CHECK(!REFUSED(got = pa_row_count(most, es, 5), 5)); CHECK(got == most);
    up1[0] = most + 1;
    CHECK(REFUSED(asked(1, lw1, up1, es, 6), 6)); CHECK(REFUSED(pa_row_count(most + 1, es, 7), 7));
    lw1[0] = -most; up1[0] = 0;                                              /* the same length, from below zero */
    CHECK(REFUSED(asked(1, lw1, up1, es, 8), 8));
    lw1[0] = INT64_MIN; up1[0] = INT64_MIN + most - 1;
    CHECK(!REFUSED(got = asked(1, lw1, up1, es, 9), 9)); CHECK(got == most);
    lw1[0] = INT64_MAX - most + 1; up1[0] = INT64_MAX;                         /* ... up to the last integer */
    CHECK(!REFUSED(got = asked(1, lw1, up1, es, 9), 9)); CHECK(got == most);
    int64_t a = most / 1024, lw2[2] = { 1, 1 }, up2[2] = { 1024, a };          /* two dimensions: 1024 * a <= most < 1024 * (a + 1) */
    CHECK(!REFUSED(got = asked(2, lw2, up2, es, 10), 10)); CHECK(got == 1024 * a);
    up2[1] = a + 1;
    CHECK(REFUSED(asked(2, lw2, up2, es, 11), 11) == (1024 * (a + 1) > most));
  }
  /* the short cut is for rows of fewer than 2^15 elements in each dimension and fewer than 2^23 in all, in any number of
     dimensions (the product is asked a dimension at a time, so it cannot wrap unseen): on either side of the first end the
     answers agree, and where the product of the lengths would wrap (four dimensions of 2^16 elements, five of 2^13, eight
     of 2^8: 2^64 and 2^65 elements), also with a last dimension of one element or of none behind them */
  for (int dims = 1; dims <= 8; dims++) for (int64_t len = (1 << 15) - 2; len <= (1 << 15) + 1; len++) for (int all = 0; all < 2; all++) for (int e = 0; e < 3; e++) {
    step++;
    static const size_t sizes[] = { 1, 8, 4096 };
    int64_t lw[8] = { 5, -7, 1, 0, INT64_MAX - 70000, 3, INT64_MIN, -1 }, up[8]; int64_t got = -2;   /* (one dimension as long, or all) */
    for (int d = 0; d < dims; d++) up[d] = lw[d] + (all || d == dims - 1 ? len : 2) - 1;
    wide want = model_row(dims, lw, up, (wide)sizes[e]);
    CHECK(REFUSED(got = asked(dims, lw, up, sizes[e], 12), 12) == code(want)); if (want >= 0) CHECK((wide)got == want);
  }
  for (int dims = 4; dims <= 9; dims++) for (int shift = 6; shift <= 17; shift++) for (int last = 0; last < 3; last++) {
    step++;
    int64_t lw[9] = { 1, 1, 1, 1, 1, 1, 1, 1, 1 }, up[9]; int64_t got = -2; for (int d = 0; d < 9; d++) up[d] = (int64_t)1 << shift;
    if (last == 1) up[dims - 1] = 1;   /* (the last dimension as long as the others; of one element; without elements) */
    if (last == 2) up[dims - 1] = 0;
    wide want = model_row(dims, lw, up, 1);
    if (last == 0 && dims * shift >= 47) CHECK(want == -1);   /* (2^47 elements and more: the storage, wherever the product of 64 bits would stand) */
    CHECK(REFUSED(got = asked(dims, lw, up, 1, 12), 12) == code(want)); if (want >= 0) CHECK((wide)got == want);
  }
  /* a short product and one long dimension whose product is 2^64 or a little more: the length of a dimension is asked so
     that such a product cannot wrap (any end of the ordinary dimension up to 2^41 would do; it is 2^15), in either order,
     and with a dimension of one element or of none beside them */
  for (int k = 1; k <= 22; k++) for (int order = 0; order < 2; order++) for (int more = 0; more < 3; more++) for (int third = 0; third < 3; third++) {
    step++;
    int64_t small = (int64_t)1 << k, large = ((int64_t)1 << (64 - k - (k == 1))) + more, lw[3] = { 1, 1, 1 }, up[3]; int64_t got = -2;
    int dims = third == 0 ? 2 : 3;
    up[0] = order ? large : small; up[1] = order ? small : large; up[2] = third == 1 ? 1 : 0;
    wide want = model_row(dims, lw, up, 1);
    if (third < 2) CHECK(want == -1);
    CHECK(REFUSED(got = asked(dims, lw, up, 1, 13), 13) == code(want)); if (want >= 0) CHECK((wide)got == want);
  }
  /* it ends below 2^23 elements, of fewer than 2^23 bytes each: on either side of each end the answers agree, in one
     dimension and where two or three dimensions come to so many together */
  for (int dims = 1; dims <= 3; dims++) for (int64_t len = (1 << 23) - 2; len <= (1 << 23) + 1; len++) for (size_t es = (1 << 23) - 2; es <= (1 << 23) + 1; es++) {
    step++;
    int64_t lw[3] = { 5, -7, 1 }, up[3] = { 5 + len - 1, -7 + (dims == 3 ? 1 : len) - 1, 1 }; int64_t got = -2;   /* (two of the three have one element) */
    wide want = model_row(dims, lw, up, (wide)es);
    CHECK(REFUSED(got = asked(dims, lw, up, es, 12), 12) == code(want)); if (want >= 0) CHECK((wide)got == want);
  }
  for (int64_t a = (1 << 11) - 1; a <= (1 << 11) + 1; a++) for (int e = 0; e < 4; e++) for (int flat = 0; flat < 2; flat++) {
    step++;
    static const size_t sizes[] = { 8, 512, (1 << 23) - 1, 1 << 23 };
    int64_t lw[3] = { 1, INT64_MAX - a + 1, 4 }, up[3] = { 1 << 12, INT64_MAX, flat ? 3 : 4 }; int64_t got = -2;   /* 2^12 times about 2^11 elements; and none of them */
    wide want = model_row(3, lw, up, (wide)sizes[e]);
    CHECK(REFUSED(got = asked(3, lw, up, sizes[e], 12), 12) == code(want)); if (want >= 0) CHECK((wide)got == want);
  }
  { step++;   /* twice that end either way: fewer than 2^24 elements (4096 by 4095) of fewer than 2^24 bytes each may be more than the address space */
    int64_t lw[2] = { 1, 1 }, up[2] = { 4096, 4095 }; size_t es = 8390657; int64_t got = -2;
    CHECK(model_row(2, lw, up, (wide)es) == -1); CHECK(REFUSED(got = asked(2, lw, up, es, 12), 12) == STORAGE);
    es = 8390656; CHECK(model_row(2, lw, up, (wide)es) == 4096 * 4095); CHECK(!REFUSED(got = asked(2, lw, up, es, 12), 12)); CHECK(got == 4096 * 4095);
  }
  /* rows that the short cut of the first version did not take: elements of more than 64 bytes and a third dimension */
  struct { int dims; int64_t len[3]; size_t es; int beyond; } ends[] = {
    { 2, { 1 << 19, 1 << 19 }, 512, 1 }, { 2, { 1 << 19, (1 << 19) - 1 }, 512, 0 }, { 2, { 1 << 18, 1 << 17 }, 4096, 1 }, { 2, { 1 << 18, (1 << 17) - 1 }, 4096, 0 },
    { 2, { (1 << 20) - 1, (1 << 20) - 1 }, 65, 0 }, { 2, { (1 << 20) - 1, (1 << 20) - 1 }, 129, 1 }, { 1, { (1 << 20) - 1 }, 0x7fffffff, 1 }, { 1, { 65535 }, 0x7fffffff, 0 },
    { 3, { 1 << 15, 1 << 15, 1 << 14 }, 8, 1 }, { 3, { 1 << 15, 1 << 15, (1 << 14) - 1 }, 8, 0 }, { 3, { (1 << 20) - 1, (1 << 20) - 1, 129 }, 1, 1 }, { 3, { 1 << 16, 1 << 16, 1 << 15 }, 1, 1 } };
  for (int c = 0; c < (int)(sizeof ends / sizeof ends[0]); c++) {
    step++;
    int64_t lw[3] = { 1, -3, 7 }, up[3]; int64_t got = -2; wide n = 1;
    for (int d = 0; d < ends[c].dims; d++) { up[d] = lw[d] + ends[c].len[d] - 1; n *= ends[c].len[d]; }
    CHECK((n * (wide)ends[c].es >= LIMIT) == ends[c].beyond);
    CHECK(REFUSED(got = asked(ends[c].dims, lw, up, ends[c].es, 17), 17) == ends[c].beyond); if (!ends[c].beyond) CHECK((wide)got == n);
  }
  /* the bounds: a dimension with elements at each end of what the integers count, and dimensions without elements whose
     bounds lie as far apart as may be (their difference is no integer: nothing is asked of them), in the first, a middle
     and the last dimension; the dimensions are asked before the storage, each that has elements, also where another has none */
  struct { int64_t lw, up; int refused; } apart[] = {
    { 0, INT64_MAX, BOUNDS }, { 1, INT64_MAX, STORAGE }, { -1, INT64_MAX - 1, BOUNDS }, { -1, INT64_MAX - 2, STORAGE }, { INT64_MIN, INT64_MAX, BOUNDS },
    { INT64_MIN, -2, STORAGE }, { INT64_MIN, -1, BOUNDS }, { -((int64_t)1 << 62), (int64_t)1 << 62, BOUNDS },
    { 0, INT64_MIN, 0 }, { 1, INT64_MIN, 0 }, { 5, INT64_MIN + 5, 0 }, { 6, INT64_MIN + 5, 0 }, { INT64_MAX, -1, 0 }, { INT64_MAX, -2, 0 },
    { INT64_MAX, INT64_MIN, 0 }, { INT64_MAX, -INT64_MAX, 0 }, { ((int64_t)1 << 62) + 1, -((int64_t)1 << 62) - 1, 0 }, { (int64_t)1 << 62, -((int64_t)1 << 62), 0 } };
  for (int c = 0; c < (int)(sizeof apart / sizeof apart[0]); c++) for (int dims = 1; dims <= 3; dims++) for (int at = 0; at < dims; at++) for (int other = 0; other < 3; other++) {
    step++;   /* the other dimensions: two elements each; none; as many as are beyond the address space by themselves */
    int64_t lw[3] = { 1, 1, 1 }, up[3]; int64_t got = -2;
    for (int d = 0; d < dims; d++) up[d] = other == 0 ? 2 : other == 1 ? 0 : (int64_t)1 << 50;
    lw[at] = apart[c].lw; up[at] = apart[c].up;
    wide want = model_row(dims, lw, up, 8);
    if (apart[c].refused == BOUNDS) CHECK(want == -2);
    if (dims == 1) CHECK(code(want) == apart[c].refused);
    CHECK(REFUSED(got = asked(dims, lw, up, 8, 18), 18) == code(want)); if (want >= 0) CHECK((wide)got == want);
    CHECK(REFUSED(got = pa_row_elems_exact(dims, lw, up, 8, 19), 19) == code(want)); if (want >= 0) CHECK((wide)got == want);
  }
  /* counts that are no count: nothing is asked of them */
  int64_t got = 0;
  CHECK(!REFUSED(got = pa_row_count(0, 8, 13), 13)); CHECK(got == 0);
  CHECK(!REFUSED(got = pa_row_count(-5, 8, 13), 13)); CHECK(got == -5);
  CHECK(!REFUSED(got = pa_row_count(INT64_MIN, 4096, 13), 13)); CHECK(got == INT64_MIN);
  CHECK(REFUSED(pa_row_count(INT64_MAX, 1, 14), 14)); CHECK(REFUSED(pa_row_count((int64_t)1 << 61, 8, 15), 15)); CHECK(REFUSED(pa_row_count(((int64_t)1 << 62) + 1, 8, 16), 16));
  /* the number of elements of a dimension, compared first (pa_elems: the one helper of the C texts): none where the upper bound
     is less than the lower one, also where their difference is no integer and u - l + 1 wraps to 3, to 2, to max int */
  CHECK(pa_elems(INT64_MAX, -INT64_MAX) == 0); CHECK(pa_elems(INT64_MAX, INT64_MIN) == 0); CHECK(pa_elems((int64_t)1 << 62, -((int64_t)1 << 62) - 2) == 0);
  CHECK(pa_elems(1, INT64_MIN) == 0); CHECK(pa_elems(5, 4) == 0); CHECK(pa_elems(5, -3) == 0); CHECK(pa_elems(0, INT64_MIN) == 0);
  CHECK(pa_elems(3, 3) == 1); CHECK(pa_elems(INT64_MIN, -2) == INT64_MAX); CHECK(pa_elems(1, INT64_MAX) == INT64_MAX); CHECK(pa_elems(INT64_MAX - 2, INT64_MAX) == 3);
}

/* ---- pa_loop_count: the iterations of a DPAR FOR, against the model ---- */
static void loops(long turns) {
  for (long t = 0; t < turns; t++) {
    step++;
    int64_t from = near(), to = near(), by = near(); size_t es = size();
    if (rnd() % 3 == 0) by = rnd() % 2 ? 1 : -1;
    if (by == 0) by = 1;
    wide want = model_loop(from, by, to, (wide)es); int64_t got = -2;
    CHECK(REFUSED(got = pa_loop_count(from, by, to, es, 20), 20) == code(want));
    if (want >= 0) CHECK((wide)got == want);
  }
  int64_t got = 0;   /* the difference of the control values is no integer, the count is */
  CHECK(!REFUSED(got = pa_loop_count(-((int64_t)1 << 62), (int64_t)1 << 62, (int64_t)1 << 62, 8, 21), 21)); CHECK(got == 3);
  CHECK(!REFUSED(got = pa_loop_count(INT64_MIN, INT64_MAX, INT64_MAX, 8, 21), 21)); CHECK(got == 3);
  CHECK(!REFUSED(got = pa_loop_count(INT64_MAX, INT64_MIN, INT64_MIN, 8, 21), 21)); CHECK(got == 2);
  CHECK(REFUSED(pa_loop_count(INT64_MIN, 1, INT64_MAX, 1, 22), 22)); CHECK(REFUSED(pa_loop_count(INT64_MAX, -1, INT64_MIN, 1, 23), 23));
}

/* ---- a text n times ---- */
static void texts(long turns) {
  for (long t = 0; t < turns; t++) {
    step++;
    int64_t len = near(), n = near();
    wide chars = len > 0 && n > 0 ? (wide)len * (wide)n : 0; int want = chars >= LIMIT / 4;   /* (four bytes a character; chars may be 2^126) */
    CHECK(REFUSED(pa_times_room(len, n, 30), 30) == want);
    if (len >= 0 && len < 1000) {   /* the same through a row of len characters, as the native code asks */
      pa_row1 s; s.data = NULL; s.off = 0; s.lw[0] = 4; s.up[0] = 4 + len - 1; s.st[0] = 4;
      CHECK(REFUSED(pa_n_times_room(&s, n, 31), 31) == want);
    }
  }
  pa_row1 flat; flat.data = NULL; flat.off = 0; flat.lw[0] = 0; flat.up[0] = INT64_MIN; flat.st[0] = 4;   /* (a row whose upper bound lies as far below the lower one as may be is empty) */
  CHECK(!REFUSED(pa_n_times_room(&flat, INT64_MAX, 32), 32));
}

/* ---- pa_trim_one, pa_trim_up: the upper bound of a trim, against the model: the lower bound (1, or the revised one) plus
        (hi - lo), exactly, refused where it is no integer.  A trim with elements lies inside a row, whose dimensions obey
        the rule (its difference is max int - 1 at most: nothing else is asked here); one without may be asked for with
        any two integers, whose difference may be beyond the integers while the bound is not ---- */
static long beyond_and_made = 0;   /* (trims whose difference is no integer and whose upper bound is one: counted, the loop must draw them) */
static void trim(int64_t at, int64_t lo, int64_t hi) {
  wide more = (wide)hi - (wide)lo, up = (wide)at + more, one = 1 + more; int64_t got = 0;
  if (lo <= hi && more > (wide)INT64_MAX - 1) return;
  int want = one < (wide)INT64_MIN || one > (wide)INT64_MAX ? BOUNDS : 0;
  CHECK(REFUSED(got = pa_trim_one(lo, hi, 59), 59) == want);
  if (!want) CHECK((wide)got == one);
  want = up < (wide)INT64_MIN || up > (wide)INT64_MAX ? BOUNDS : 0;
  CHECK(REFUSED(got = pa_trim_up(at, lo, hi, 60), 60) == want);
  if (!want) CHECK((wide)got == up);
  if (!want && more < (wide)INT64_MIN) beyond_and_made++;
}
static void trims(long turns) {
  for (long t = 0; t < turns; t++) {
    step++;
    int64_t lo = near(), hi = rnd() % 3 == 0 ? near() : sum(lo, (int64_t)(rnd() % 9) - 2), at = rnd() % 3 == 0 ? 1 : near();
    trim(at, lo, hi);
    wide more = (wide)hi - (wide)lo;   /* and with the revised lower bound at which the upper one is the last integer, the first that is none */
    for (int k = -1; k <= 1; k++) {
      wide high = (wide)INT64_MAX - more + k, low = (wide)INT64_MIN - more + k;
      if (high >= (wide)INT64_MIN && high <= (wide)INT64_MAX) trim((int64_t)high, lo, hi);
      if (low >= (wide)INT64_MIN && low <= (wide)INT64_MAX) trim((int64_t)low, lo, hi);
    }
  }
  CHECK(beyond_and_made > turns / 200);
  /* the trims that wrapped: from max int to the least integer and the like; a revised lower bound near the end (the sum) */
  step++;
  int64_t got = 0;
  CHECK(REFUSED(pa_trim_up(1, INT64_MAX, INT64_MIN, 61), 61) == BOUNDS); CHECK(REFUSED(pa_trim_up(1, 2, INT64_MIN, 61), 61) == BOUNDS);
  CHECK(REFUSED(pa_trim_up(1, ((int64_t)1 << 62) + 1, -((int64_t)1 << 62) - 1, 61), 61) == BOUNDS);
  CHECK(!REFUSED(got = pa_trim_up(1, 1, INT64_MIN, 61), 61)); CHECK(got == INT64_MIN);   /* (the difference is one less than the least integer, the bound is the least) */
  /* the difference beyond the integers and the bound among them: the trim of the MC Test Set's stow08, from max int to - max
     int at max int, and its neighbours */
  CHECK(!REFUSED(got = pa_trim_up(INT64_MAX, INT64_MAX, -INT64_MAX, 61), 61)); CHECK(got == -INT64_MAX);
  CHECK(!REFUSED(got = pa_trim_up(INT64_MAX, INT64_MAX, INT64_MIN, 61), 61)); CHECK(got == INT64_MIN);
  CHECK(!REFUSED(got = pa_trim_up(INT64_MAX - 1, INT64_MAX, -INT64_MAX, 61), 61)); CHECK(got == INT64_MIN);
  CHECK(REFUSED(pa_trim_up(INT64_MAX - 2, INT64_MAX, -INT64_MAX, 61), 61) == BOUNDS); CHECK(REFUSED(pa_trim_up(INT64_MAX - 1, INT64_MAX, INT64_MIN, 61), 61) == BOUNDS);
  CHECK(!REFUSED(got = pa_trim_up(INT64_MAX, 2, INT64_MIN, 61), 61)); CHECK(got == -3);
  CHECK(REFUSED(pa_trim_up(5, 7, INT64_MIN, 61), 61) == BOUNDS); CHECK(!REFUSED(got = pa_trim_up(7, 5, INT64_MIN, 61), 61)); CHECK(got == INT64_MIN + 2);
  CHECK(!REFUSED(got = pa_trim_up(1, 0, INT64_MIN, 61), 61)); CHECK(got == INT64_MIN + 1);
  CHECK(!REFUSED(got = pa_trim_up(0, 0, INT64_MIN, 61), 61)); CHECK(got == INT64_MIN); CHECK(REFUSED(pa_trim_up(-1, 0, INT64_MIN, 61), 61) == BOUNDS);
  CHECK(!REFUSED(got = pa_trim_up(INT64_MAX - 2, 1, 3, 62), 62)); CHECK(got == INT64_MAX); CHECK(REFUSED(pa_trim_up(INT64_MAX - 1, 1, 3, 62), 62) == BOUNDS);
  CHECK(!REFUSED(got = pa_trim_up(INT64_MIN + 1, 5, 4, 62), 62)); CHECK(got == INT64_MIN); CHECK(REFUSED(pa_trim_up(INT64_MIN, 5, 4, 62), 62) == BOUNDS);
  CHECK(!REFUSED(got = pa_trim_up(INT64_MIN, INT64_MAX - 3, INT64_MAX, 62), 62)); CHECK(got == INT64_MIN + 3);
  CHECK(!REFUSED(got = pa_trim_up(1, 2, 3, 62), 62)); CHECK(got == 2); CHECK(!REFUSED(got = pa_trim_up(1, 5, 2, 62), 62)); CHECK(got == -2);
  CHECK(!REFUSED(got = pa_trim_one(2, 3, 63), 63)); CHECK(got == 2); CHECK(!REFUSED(got = pa_trim_one(5, 2, 63), 63)); CHECK(got == -2);
  CHECK(REFUSED(pa_trim_one(INT64_MAX, INT64_MIN, 63), 63) == BOUNDS); CHECK(REFUSED(pa_trim_one(2, INT64_MIN, 63), 63) == BOUNDS);
  CHECK(REFUSED(pa_trim_one(INT64_MAX, -INT64_MAX, 63), 63) == BOUNDS);   /* (from 1, the upper bound of stow08's trim would be 3 - 2^64) */
  CHECK(!REFUSED(got = pa_trim_one(1, INT64_MIN, 63), 63)); CHECK(got == INT64_MIN);
  CHECK(!REFUSED(got = pa_trim_one(0, INT64_MIN, 63), 63)); CHECK(got == INT64_MIN + 1);
  CHECK(!REFUSED(got = pa_trim_one(INT64_MIN, -2, 63), 63)); CHECK(got == INT64_MAX);   /* (the whole of the longest row there is) */
}

/* ---- pa_width_room: a number laid out in a width has as many characters as its absolute value says ---- */
static void widths(long turns) {
  wide most = LIMIT / 4;   /* (four bytes a character) */
  for (long t = 0; t < turns; t++) {
    step++;
    int64_t w = near(); wide chars = w < 0 ? -(wide)w : (wide)w;
    CHECK(REFUSED(pa_width_room(w, 70), 70) == (chars >= most ? STORAGE : 0));
  }
  step++;
  int64_t edge = (int64_t)1 << 45;
  CHECK(REFUSED(pa_width_room(edge, 71), 71) == STORAGE); CHECK(!REFUSED(pa_width_room(edge - 1, 71), 71));
  CHECK(REFUSED(pa_width_room(-edge, 71), 71) == STORAGE); CHECK(!REFUSED(pa_width_room(1 - edge, 71), 71));
  CHECK(REFUSED(pa_width_room(INT64_MIN, 72), 72) == STORAGE); CHECK(REFUSED(pa_width_room(INT64_MAX, 72), 72) == STORAGE);   /* (the least integer has no absolute value among the integers) */
  CHECK(!REFUSED(pa_width_room(0, 72), 72)); CHECK(!REFUSED(pa_width_room(-1, 72), 72));
}

/* ---- the makers: pa_new_row1, pa_new_row_d, pa_n_init_storage ---- */
static const pa_desc d_int = { PA_K_INT, 8, 8, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "INT" };
static const pa_desc d_char = { PA_K_CHAR, 4, 4, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "CHAR" };
static const pa_desc d_bool = { PA_K_BOOL, 1, 1, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "BOOL" };
static const pa_desc d_refint = { PA_K_REF, 16, 8, 0, PA_F_FLAT | PA_F_SCOPE, 0, &d_int, NULL, NULL, NULL, "REF INT" };
static const pa_desc r_int = { PA_K_ROW, 40, 8, 1, 0, 0, &d_int, NULL, NULL, NULL, "[] INT" };
static const pa_desc r_char = { PA_K_ROW, 40, 8, 1, 0, 0, &d_char, NULL, NULL, NULL, "[] CHAR" };
static const pa_desc r_bool = { PA_K_ROW, 40, 8, 1, 0, 0, &d_bool, NULL, NULL, NULL, "[] BOOL" };
static const pa_desc r_ref = { PA_K_ROW, 40, 8, 1, 0, 0, &d_refint, NULL, NULL, NULL, "[] REF INT" };
static const pa_desc r2_int = { PA_K_ROW, 64, 8, 2, 0, 0, &d_int, NULL, NULL, NULL, "[, ] INT" };
static const pa_desc r3_int = { PA_K_ROW, 88, 8, 3, 0, 0, &d_int, NULL, NULL, NULL, "[, , ] INT" };
static const pa_desc r4_int = { PA_K_ROW, 112, 8, 4, 0, 0, &d_int, NULL, NULL, NULL, "[, , , ] INT" };
static const pa_desc r5_int = { PA_K_ROW, 136, 8, 5, 0, 0, &d_int, NULL, NULL, NULL, "[, , , , ] INT" };
static const pa_desc r_rows = { PA_K_ROW, 40, 8, 1, 0, 0, &r_int, NULL, NULL, NULL, "[] [] INT" };
static const pa_desc r_int_bounded = { PA_K_ROW, 40, 8, 1, PA_F_BOUNDED, 0, &d_int, NULL, NULL, NULL, "[] INT" };   /* (as an element whose bounds an assignation compares: MC35) */
static const pa_desc f_rows = { PA_K_ROW, 40, 8, 1, PA_F_FLEX, 0, &r_int_bounded, NULL, NULL, NULL, "FLEX [] [] INT" };
static const pa_desc *const holder_fields[] = { &d_int, &r_int }; static const int32_t holder_offsets[] = { 0, 8 };
static const pa_desc d_holder = { PA_K_STRUCT, 48, 8, 2, 0, 0, NULL, NULL, holder_fields, holder_offsets, "STRUCT (INT count, [] INT part)" };
static const pa_desc r_holder = { PA_K_ROW, 40, 8, 1, 0, 0, &d_holder, NULL, NULL, NULL, "[] STRUCT (INT count, [] INT part)" };
static void makers(long turns) {
  int64_t big = (int64_t)1 << 61;
  /* fresh rows [1 : n]: refused before the heap is asked; a small one has its bounds and zeros */
  CHECK(REFUSED(pa_new_row1(big, 8), 0)); CHECK(REFUSED(pa_new_row1(((int64_t)1 << 62) + 1, 8), 0)); CHECK(REFUSED(pa_new_row1(INT64_MAX, 1), 0));
  CHECK(REFUSED(pa_new_row1((int64_t)1 << 45, 4), 0)); CHECK(REFUSED(pa_new_row_d(big, &d_refint, 16), 0)); CHECK(REFUSED(pa_new_row_d((int64_t)1 << 43, &d_refint, 16), 0));
  pa_row1 r; memset(&r, 0, sizeof r);   /* (every call that may fail is asked through REFUSED: a failure comes back there, and to nowhere otherwise) */
  CHECK(!REFUSED(r = pa_new_row1(1000, 8), 0)); CHECK(r.lw[0] == 1 && r.up[0] == 1000 && r.st[0] == 8);
  if (r.data) { ((int64_t *)r.data)[999] = 7; CHECK(((int64_t *)r.data)[0] == 0); }
  CHECK(!REFUSED(r = pa_new_row1(-3, 8), 0)); CHECK(r.up[0] == -3 && r.data != NULL);
  CHECK(!REFUSED(r = pa_new_row_d(10, &d_refint, 16), 0)); CHECK(r.up[0] == 10); if (r.data) ((pa_ref *)r.data)[9].env = 1;
  /* generators: every shape that wrapped, local and on the heap; nothing is taken from the data stack by a refusal */
  size_t ds = (size_t)1 << 24; pa_ds_base = (char *)mmap(NULL, ds, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); pa_ds_top = pa_ds_base; pa_ds_limit = pa_ds_base + ds;
  struct { const pa_desc *d; int nb; int64_t b[10]; int how; } beyond[] = {   /* (how: BOUNDS; otherwise the storage) */
    { &r4_int, 8, { 1, 65536, 1, 65536, 1, 65536, 1, 65536 } },   /* 2^64 elements: their number was 0 */
    { &r4_int, 8, { 1, 16384, 1, 16384, 1, 16384, 1, 16384 } },
    { &r5_int, 10, { 1, 8192, 1, 8192, 1, 8192, 1, 8192, 1, 8192 } },   /* 2^65 */
    { &r5_int, 10, { 1, 4096, 1, 4096, 1, 4096, 1, 4096, 1, 4096 } },
    { &r_int, 2, { 1, big } },                                    /* 2^61 * 8 = 2^64: the size was 0 */
    { &r_int, 2, { 1, big + 1 } },                                /* ... 8 */
    { &r_int, 2, { 1, (int64_t)1 << 60 } },                       /* 2^63 */
    { &r_int, 2, { 1, (int64_t)1 << 44 } },                       /* the first beyond the rule */
    { &r_int, 2, { -((int64_t)1 << 62), (int64_t)1 << 62 }, BOUNDS },     /* the length is no integer */
    { &r_int, 2, { INT64_MIN, INT64_MAX }, BOUNDS },                      /* the length wrapped to 0 */
    { &r_int, 2, { 0, INT64_MAX }, BOUNDS },
    { &r2_int, 4, { 0, INT64_MAX, 1, big }, BOUNDS },                     /* the dimensions are asked first, each that has elements */
    { &r3_int, 6, { 1, 0, 1, big, 0, INT64_MAX }, BOUNDS },               /* ... also where another has none */
    { &r2_int, 4, { INT64_MAX, INT64_MIN, INT64_MIN, INT64_MAX }, BOUNDS },
    { &r_rows, 4, { 1, 3, INT64_MIN, INT64_MAX }, BOUNDS }, { &r_rows, 4, { 0, INT64_MAX, 1, 3 }, BOUNDS },
    { &f_rows, 4, { 1, 0, 0, INT64_MAX }, BOUNDS },                       /* the ghost of a flexible row without elements */
    { &d_holder, 2, { INT64_MIN, -1 }, BOUNDS }, { &r_holder, 4, { 1, 2, 0, INT64_MAX }, BOUNDS },
    { &r_char, 2, { 1, (int64_t)1 << 62 } }, { &r_char, 2, { 1, (int64_t)1 << 45 } },
    { &r_bool, 2, { 1, INT64_MAX } }, { &r_bool, 2, { 1, (int64_t)1 << 47 } },
    { &r_ref, 2, { 1, (int64_t)1 << 60 } }, { &r_ref, 2, { 1, (int64_t)1 << 43 } },
    { &r2_int, 4, { 1, (int64_t)1 << 32, 1, (int64_t)1 << 32 } }, /* the number of elements was 0 */
    { &r2_int, 4, { 1, 3, 1, 6148914691236517206 } },             /* ... 2 */
    { &r2_int, 4, { 1, 2, 1, ((int64_t)1 << 62) + 5 } },          /* ... below zero */
    { &r2_int, 4, { 1, (int64_t)1 << 22, 1, (int64_t)1 << 22 } },
    { &r2_int, 4, { 1, 0, 0, INT64_MAX }, BOUNDS },               /* no element, and a dimension longer than max int */
    { &r3_int, 6, { 1, (int64_t)1 << 21, 1, (int64_t)1 << 21, 1, (int64_t)1 << 21 } },
    { &r3_int, 6, { 1, (int64_t)1 << 22, 1, (int64_t)1 << 22, 1, (int64_t)1 << 22 } },
    { &r_rows, 4, { 1, 3, 1, big } },                             /* the rows of a row of rows */
    { &r_rows, 4, { 1, big, 1, 3 } },                             /* their descriptors: 40 bytes each */
    { &r_rows, 4, { 1, 3518437208884, 1, 3 } },
    { &f_rows, 4, { 1, 0, 1, big } },                             /* a flexible row without elements: its ghost */
    { &d_holder, 2, { 1, big } },                                 /* a row inside a structure */
    { &r_holder, 4, { 1, 2, 1, big } } };
  for (int c = 0; c < (int)(sizeof beyond / sizeof beyond[0]); c++) for (int heap = 0; heap < 2; heap++) {
    step = 9000000 + 10 * c + heap;
    char *place = (char *)pa_ds_alloc(160); char *top = pa_ds_top; char *far = pa_ds_settle();
    CHECK(REFUSED(pa_n_init_storage(beyond[c].d, place, beyond[c].b, beyond[c].nb, heap, 40 + c), 40 + c) == (beyond[c].how ? BOUNDS : STORAGE));
    if (beyond[c].d != &r_rows && beyond[c].d != &r_holder && beyond[c].d != &f_rows) { CHECK(pa_ds_top == top); CHECK(pa_ds_settle() == far); }   /* (the rows of a row are refused when the row itself is made) */
    pa_ds_top = pa_ds_base;
  }
  /* rows that can be had, with bounds as far out, against the model: the bounds kept, storage for every element */
  for (long t = 0; t < turns; t++) {
    step++;
    int dims = 1 + (int)(rnd() % 3); const pa_desc *d = dims == 1 ? &r_int : dims == 2 ? &r2_int : &r3_int; int64_t b[6], lw[3], up[3];
    for (int k = 0; k < dims; k++) {
      lw[k] = rnd() % 3 == 0 ? 1 : near(); int64_t len = (int64_t)(rnd() % (dims == 1 ? 3000 : 40)); if (rnd() % 9 == 0) len = -len;
      if (lw[k] > INT64_MAX - 3100) lw[k] = INT64_MAX - 3100;
      if (lw[k] < INT64_MIN + 3100) lw[k] = INT64_MIN + 3100;
      up[k] = lw[k] + len - 1; b[2 * k] = lw[k]; b[2 * k + 1] = up[k];
    }
    wide want = model_row(dims, lw, up, 8); CHECK(want >= 0);
    int heap = (int)(rnd() % 2); char *place = (char *)pa_ds_alloc(160);
    CHECK(!REFUSED(pa_n_init_storage(d, place, b, 2 * dims, heap, 50), 50));
    for (int k = 0; k < dims; k++) { CHECK(pa_rd_lw(place, dims)[k] == lw[k]); CHECK(pa_rd_up(place, dims)[k] == up[k]); }
    CHECK((wide)pa_elements_d(d, place) == want);
    if (want > 0) { int64_t *data = (int64_t *)*pa_rd_data(place); CHECK(data[0] == 0 && data[want - 1] == 0); data[want - 1] = t; data[0] = t; made++; }
    pa_ds_top = pa_ds_base;
  }
  /* a row without elements whose other dimension is as long as an integer counts: no storage, the bounds kept */
  char *place = (char *)pa_ds_alloc(160); int64_t b[4] = { 1, 0, 1, INT64_MAX };
  CHECK(!REFUSED(pa_n_init_storage(&r2_int, place, b, 4, 0, 51), 51)); CHECK(pa_rd_up(place, 2)[1] == INT64_MAX); CHECK(pa_elements_d(&r2_int, place) == 0);
  /* and rows without elements whose bounds lie as far apart as may be (their difference is no integer; [max int : min int] T
     was a row whose trims had two elements, [max int : - max int] is the row of the MC Test Set's stow08): local and on the
     heap, alone, beside dimensions with elements, as the rows of a row, as the ghost of a flexible row, in a structure.
     The bounds are kept as they were given, there is no element, and the storage of the other dimensions is not asked */
  struct { const pa_desc *d; int nb; int64_t b[6]; int64_t outer; } flats[] = {   /* (outer: the elements of the row itself) */
    { &r_int, 2, { 0, INT64_MIN }, 0 }, { &r_int, 2, { 5, INT64_MIN + 5 }, 0 }, { &r_int, 2, { INT64_MAX, -1 }, 0 },
    { &r_int, 2, { INT64_MAX, INT64_MIN }, 0 }, { &r_int, 2, { INT64_MAX, -INT64_MAX }, 0 }, { &r_int, 2, { 1, INT64_MIN }, 0 }, { &r_int, 2, { 6, INT64_MIN + 5 }, 0 },
    { &r_char, 2, { INT64_MAX, INT64_MIN }, 0 }, { &r_ref, 2, { INT64_MAX, -2 }, 0 },
    { &r2_int, 4, { 1, 3, INT64_MAX, INT64_MIN }, 0 }, { &r2_int, 4, { INT64_MAX, INT64_MIN, 1, 3 }, 0 }, { &r2_int, 4, { INT64_MAX, -INT64_MAX, INT64_MAX, INT64_MIN }, 0 },
    { &r2_int, 4, { 1, big, INT64_MAX, INT64_MIN }, 0 }, { &r2_int, 4, { INT64_MAX, INT64_MIN, 1, INT64_MAX }, 0 },
    { &r3_int, 6, { 1, 2, INT64_MAX, INT64_MIN, 1, 2 }, 0 },
    { &r_rows, 4, { 1, 3, INT64_MAX, INT64_MIN }, 3 }, { &r_rows, 4, { INT64_MAX, INT64_MIN, 1, 3 }, 0 }, { &f_rows, 4, { 1, 0, INT64_MAX, INT64_MIN }, 0 },
    { &d_holder, 2, { INT64_MAX, INT64_MIN }, -1 }, { &r_holder, 4, { 1, 2, INT64_MAX, -INT64_MAX }, 2 } };
  for (int c = 0; c < (int)(sizeof flats / sizeof flats[0]); c++) for (int heap = 0; heap < 2; heap++) {
    step = 9500000 + 10 * c + heap; pa_ds_top = pa_ds_base; place = (char *)pa_ds_alloc(160);
    const pa_desc *d = flats[c].d; const int64_t *fb = flats[c].b;
    CHECK(!REFUSED(pa_n_init_storage(d, place, fb, flats[c].nb, heap, 52), 52));
    if (d->kind == PA_K_ROW) {
      for (int k = 0; k < d->n; k++) CHECK(pa_rd_lw(place, d->n)[k] == fb[2 * k] && pa_rd_up(place, d->n)[k] == fb[2 * k + 1]);
      CHECK(pa_elements_d(d, place) == flats[c].outer);
    }
    /* the rows inside: every row of a row of rows, the ghost of the flexible row, the field of the structure, of every structure of a row */
    const char *data = d->kind == PA_K_ROW ? *pa_rd_data(place) : NULL;
    if (d == &r_rows || d == &f_rows) for (int64_t k = 0; k < (d == &f_rows ? 1 : flats[c].outer); k++) {
      char *inner = (char *)data + k * 40; CHECK(pa_rd_lw(inner, 1)[0] == fb[2] && pa_rd_up(inner, 1)[0] == fb[3]); CHECK(pa_elements_d(&r_int, inner) == 0);
    }
    if (d == &d_holder) { char *part = place + 8; CHECK(pa_rd_lw(part, 1)[0] == fb[0] && pa_rd_up(part, 1)[0] == fb[1]); CHECK(pa_elements_d(&r_int, part) == 0); }
    if (d == &r_holder) for (int64_t k = 0; k < 2; k++) { char *part = (char *)data + k * 48 + 8; CHECK(pa_rd_lw(part, 1)[0] == fb[2] && pa_rd_up(part, 1)[0] == fb[3]); CHECK(pa_elements_d(&r_int, part) == 0); }
    made++;
  }
  munmap(pa_ds_base, ds);
}

/* ---- the allocators below the rule, at the end of the integers: each asked in a child, which must end with the failure ---- */
static void refuses(int which, const char *text) {
  int fds[2]; if (pipe(fds) != 0) { CHECK(0); return; }
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) {
    dup2(fds[1], 2); close(fds[0]); close(fds[1]);
    void *p = pa_heap(100); memset(p, 1, 100);                    /* (the heap is in use before it is asked for the impossible) */
    switch (which) {
    case 0: p = pa_heap_d(&d_int, (size_t)1 << 61, 8); break;                    /* 2^64: the product wrapped to 0 */
    case 1: p = pa_heap_d(&d_int, ((size_t)1 << 61) + 3, 8); break;              /* ... to 24 */
    case 2: p = pa_heap_d(&d_refint, (size_t)1 << 60, 16); break;
    case 3: p = pa68_gc_alloc(~(size_t)0 - 7, 1, 0); break;                      /* 2^64 - 8: the rounding wrapped, a block of 16 came back */
    case 4: p = pa68_gc_alloc(~(size_t)0, 2, 0); break;
    case 5: p = pa68_gc_alloc((size_t)1 << 63, 1, 0); break;                     /* no Layout: the layer ended in a panic */
    case 6: p = pa68_gc_alloc(((size_t)1 << 63) - 4096, 2, 0); break;
    case 7: p = pa68_gc_alloc(((size_t)1 << 47) + 1, 1, 0); break;               /* the first size beyond the address space */
    case 8: p = pa_heap_raw(((size_t)1 << 62) + 5); break;
    }
    _exit(p ? 3 : 4);   /* (a block came back, or none without the failure) */
  }
  close(fds[1]); char heard_text[512]; ssize_t got = 0, k;
  while ((k = read(fds[0], heard_text + got, sizeof heard_text - 1 - (size_t)got)) > 0) got += k;
  heard_text[got] = 0; close(fds[0]);
  int status = 0; waitpid(pid, &status, 0); step = 8000000 + which;
  CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 71); CHECK(strcmp(heard_text, text) == 0);
}

int main(void) {
  for (int which = 0; which <= 8; which++) refuses(which, "pa68: error F-resource-exhaustion: out of memory\n");
  pa_pos_hook = pa_pos;   /* (the positions of the failures the runtime library raises, as a native program gives them) */
  pa_x_session_begin(); listen();
  elems(400000); edges(); loops(200000); texts(100000); trims(200000); widths(20000); makers(20000);
  printf("rows_test: %s (%ld questions, %ld refusals, %ld rows made)\n", failures ? "FAILED" : "ok", tried, refusals, made);
  return failures != 0;
}
