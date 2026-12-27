/* vecmarks_test.c - what the layer takes from the marks of a body's launch (rt/c/pa68vec.h, pa_vec_marked), over launches of a
   few iterations and of more than 2^32, which no program of the tests makes.  The marks are written here as a text writes them
   (src/backend/openclc.a68, pa_mark): the least kept in 32 bits, in units of (n >> 32) + 1 iterations.  What must hold: the first
   iteration the host computes is not behind the least mark, and at most a unit before it, whatever the order of the marks; every
   mark is in the list where all had room, and the list rises; and a head or a mark that no launch writes, a mark there twice,
   a least one that is not the head's give the whole launch to the host. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pa68vec.h"
static int checks, failed;
#define CHECK(c, ...) do { checks++; if (!(c)) { failed++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
typedef struct { uint32_t head[4]; int64_t at[PA_VECBODY_MARKS]; } marks;
static void mark(marks *m, uint64_t j, uint64_t n) {
  uint32_t at = m->head[0]++, least = (uint32_t)(j / ((n >> 32) + 1));
  if (least < m->head[1]) m->head[1] = least;
  if (at < m->head[2]) m->at[at] = (int64_t)j;
}
static int rising(const void *x, const void *y) { int64_t a = *(const int64_t *)x, b = *(const int64_t *)y; return a < b ? -1 : a > b; }
static int64_t *listed(const marks *m) {
  size_t k = m->head[0]; if (k > PA_VECBODY_MARKS) return NULL;
  int64_t *l = malloc((k + 1) * sizeof *l); if (!l) abort();
  memcpy(l, m->at, k * sizeof *l); return l;
}
/* (V8b) the model's comparison, on numbers worked out by hand: without marks the launch against the host's time at the margin of 1.5; the
   host's part of the loop stands on both sides, the device's own time for it on the device's alone */
static void check_pays(void) {
  static const struct { double tb, marked, redo, part, th; int pays; const char *what; } c[] = {
    { 1, 0, 0, 0, 1.6, 1, "a launch shorter than the host's time by more than the margin" }, { 1, 0, 0, 0, 1.4, 0, "one shorter by less" },
    { 1, 0, 9, 0.1, 10, 1, "15.0 against 18.0" },
    { 1, 0, 3, 0.1, 5, 1, "6.0 against 7.5: with the host's part on the device's side alone 6.0 against 4.5 or 5" },
    { 1, 0, 10, 0.1, 5, 0, "16.5 against 14.5: with the host's part on the host's side alone 1.5 against 14.5" },
    { 1, 3, 2, 0.1, 5, 0, "9.0 against 6.5: without the device's time for the marked ones 4.5 against 6.5" },
    { 1, 0, 0, 0.8, 5, 0, "1.5 against 1.0: the part that comes back is no gain" },
  };
  for (int k = 0; k < (int)(sizeof c / sizeof *c); k++) { checks++; if (pa_vec_loop_pays(c[k].tb, c[k].marked, c[k].redo, c[k].part, c[k].th, 1.5) != c[k].pays) { failed++; printf("FAIL pays %d: %s\n", k, c[k].what); } }
  /* (V8g) the time of the iterations: many by the device's rate, few by what one takes a processor; and which loop that keeps with the host */
  static const struct { int64_t n; double each, alone, time; } it[] = { { 1000000, 1e-9, 1e-6, 1e-3 }, { 1000, 1e-9, 1e-6, 1e-6 }, { 10, 3e-5, 0.1, 0.1 }, { 1, 1e-9, 2, 2 }, { 7, 0.5, 0, 3.5 }, { 7, 0.5, -1, 3.5 } };
  for (int k = 0; k < 6; k++) { checks++; double t = pa_vec_iterations_time(it[k].n, it[k].each, it[k].alone); if (t < it[k].time * 0.999999 || t > it[k].time * 1.000001) { failed++; printf("FAIL iterations %d: %g\n", k, t); } }
  for (int w = 1; w <= 128; w *= 2) for (int64_t n = 1; n < 4000; n++) { checks++; if (pa_vec_loop_pays(pa_vec_iterations_time(n, 1e-6, 1), 0, 0, 0, (double)n / w, 1.5) != (2 * n > 3 * w)) { failed++; printf("FAIL %lld long iterations, %d workers\n", (long long)n, w); } }
  checks += 2; if (pa_vec_redo_time(200, 5000000, 0.25) != 200 * (5000000 * 1e-12)) { failed++; printf("FAIL redo: 200 iterations of 5 microseconds\n"); }
  if (pa_vec_redo_time(8, 0, 0.25) != 2.0) { failed++; printf("FAIL redo: 8 iterations at the average\n"); }
  checks += 5; if (pa_vec_share(1, 3000000) <= 0 || pa_vec_share(1, (int64_t)1 << 47) != 32) { failed++; printf("FAIL part: one mark in many is none\n"); }
  if (pa_vec_share(1, 4) != PA_VEC_WHOLE / 4 || pa_vec_share(7, 7) != PA_VEC_WHOLE || pa_vec_share(0, 9) != 0) { failed++; printf("FAIL part: of a loop\n"); }
  if (pa_vec_share_fades(PA_VEC_WHOLE) != PA_VEC_WHOLE / 4 * 3 || pa_vec_share_fades(1) != 0) { failed++; printf("FAIL part: fades by a quarter, to nothing\n"); }
  static const int64_t t[][4] = { { 10, 4, 25, 15 }, { 10, 18, 25, 7 }, { 10, 0, 25, 15 }, { 10, 10, 10, 0 } };   /* queued, the end before, its end; what it took */
  for (int k = 0; k < 4; k++) { checks++; if (pa_vec_took(t[k][0], t[k][1], t[k][2]) != t[k][3]) { failed++; printf("FAIL took %d\n", k); } }
}
int main(void) {
  static marks m; static int64_t s2[PA_VECBODY_MARKS]; static const uint32_t fresh[4] = PA_VECBODY_FRESH;
  static const int64_t sizes[] = { 1, 2, 7, 8190, 8191, 65536, ((int64_t)1 << 31) - 1, ((int64_t)1 << 32) - 1, (int64_t)1 << 32, ((int64_t)1 << 32) + 1, ((int64_t)1 << 33) - 1,
                                   (int64_t)1 << 33, ((int64_t)3 << 33) + 5, ((int64_t)1 << 40) - 1, ((int64_t)1 << 46) };
  static const int64_t froms[] = { 1, 2, 1000, (int64_t)1 << 45 };
  uint64_t seed = 88172645463325252u;
  for (size_t s = 0; s < sizeof sizes / sizeof *sizes; s++) for (size_t f = 0; f < sizeof froms / sizeof *froms; f++) for (int round = 0; round < 60; round++) {
    int64_t n = sizes[s], from = froms[f]; int k = round < 20 ? 1 : round < 40 ? 1 + round % 7 : round < 50 ? PA_VECBODY_MARKS : PA_VECBODY_MARKS + 1 + round;
    memcpy(m.head, fresh, sizeof fresh); int64_t least = n;
    for (int q = 0; q < k; q++) {
      seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17;
      int64_t j = q == 0 && round % 4 == 0 ? n - 1 : q == 0 && round % 4 == 1 ? 0 : (int64_t)(seed % (uint64_t)n);
      if (round % 4 == 2) j = n - 1 - (int64_t)(seed % (uint64_t)(n < 5 ? n : 5));   /* (all of them at the end: the largest least) */
      if (j < least) least = j;
      mark(&m, (uint64_t)j, (uint64_t)n);
    }
    int twice = 0;   /* (a text marks an iteration once: a draw that came twice is a list that contradicts itself) */
    if (k <= PA_VECBODY_MARKS) { memcpy(s2, m.at, (size_t)k * sizeof *s2); qsort(s2, (size_t)k, sizeof *s2, rising);
      for (int q = 1; q < k; q++) twice |= s2[q] == s2[q - 1]; }
    pa_vec_launch l; memset(&l, 0, sizeof l); l.from = from; l.to = from + n - 1;
    pa_vec_marked(&l, m.head, listed(&m), k <= PA_VECBODY_MARKS ? k : 0);
    int64_t unit = (int64_t)((uint64_t)n >> 32) + 1;
    if (twice) { CHECK(l.failed == from && l.nmarks == -1 && !l.marks, "n %lld: a mark twice among %d: from %lld on, %lld listed", (long long)n, k, (long long)(l.failed - from), (long long)l.nmarks); continue; }
    CHECK(l.failed <= from + least && l.failed > from + least - unit, "n %lld: from %lld on, the least mark %lld", (long long)n, (long long)(l.failed - from), (long long)least);
    CHECK(k <= PA_VECBODY_MARKS ? l.nmarks == k && l.marks : l.nmarks == -1 && !l.marks, "n %lld, %d marks: %lld listed", (long long)n, k, (long long)l.nmarks);
    int sum = 0; for (int64_t q = 0; q < l.nmarks; q++) sum += l.marks[q] == s2[q];
    CHECK(l.nmarks < 0 || sum == k, "n %lld: %d marks of %d in their order", (long long)n, sum, k);
    free(l.marks);
  }
  /* what no launch of 100 iterations from 5 on writes: everything is the host's; and a list that could not be had whole (storage
     refused): everything from the least on */
  static const struct { const char *what; uint32_t head[4]; int64_t at[2]; int64_t nlist, from; } odd[] = {
    { "a mark twice", { 2, 7, PA_VECBODY_MARKS, 0 }, { 7, 7 }, 2, 5 },
    { "a least before the head's", { 2, 7, PA_VECBODY_MARKS, 0 }, { 9, 6 }, 2, 5 },
    { "a least behind the head's", { 2, 7, PA_VECBODY_MARKS, 0 }, { 9, 8 }, 2, 5 },
    { "a flag without a mark", { 0, 0xffffffffu, PA_VECBODY_MARKS, 0 }, { 0, 0 }, 0, 5 },
    { "no least", { 2, 0xffffffffu, PA_VECBODY_MARKS, 0 }, { 7, 8 }, 2, 5 },
    { "a least behind the last", { 2, 100, PA_VECBODY_MARKS, 0 }, { 7, 8 }, 2, 5 },
    { "a mark behind the last", { 2, 7, PA_VECBODY_MARKS, 0 }, { 7, 100 }, 2, 5 },
    { "a mark before the first", { 2, 7, PA_VECBODY_MARKS, 0 }, { -1, 7 }, 2, 5 },
    { "a list cut short", { 2, 7, PA_VECBODY_MARKS, 0 }, { 7, 0 }, 1, 12 },
    { "no list", { 2, 9, PA_VECBODY_MARKS, 0 }, { 0, 0 }, 0, 14 } };
  for (size_t i = 0; i < sizeof odd / sizeof *odd; i++) {
    pa_vec_launch l; memset(&l, 0, sizeof l); l.from = 5; l.to = 104; int64_t *list = NULL;
    if (odd[i].nlist > 0) { list = malloc(sizeof odd[i].at); if (!list) abort(); memcpy(list, odd[i].at, sizeof odd[i].at); }
    pa_vec_marked(&l, odd[i].head, list, odd[i].nlist);
    CHECK(l.failed == odd[i].from && l.nmarks == -1 && !l.marks, "%s: from %lld on, %lld listed", odd[i].what, (long long)l.failed, (long long)l.nmarks);
  }
  check_pays();
  printf("vecmarks_test: %d checks, %d failed\n", checks, failed);
  return failed != 0;
}
