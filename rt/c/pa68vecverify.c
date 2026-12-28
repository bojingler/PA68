/* pa68vecverify.c - the verification and the measurement of a real device (plan/x176_design.md 5), run by pa68devices
   in a child of the program with a time limit (`--measure`), or by hand (`--verify`).

   It drives the backend through its own entries (dev_alloc, copy, launch, wait: the path of memory of its own, M0), so
   that what it verifies is what the layer will use, and compares every result bit for bit with the runtime's host
   kernels (rt/c/pa68simd.c, which check-simd holds to the library's loops):
   - every element function of the catalogue the layer offers (ROWS's operations on REAL and INT, WIDEN, ENTIER, ROUND)
     over operand sets that tell the bits apart (every class of value: zeros of both signs, subnormal and normal values,
     the ends of the ranges, infinities, NaNs, halfway cases, the integers' ends), with the checks off: every result
     that is not a NaN equal, every NaN a NaN (a NaN is never taken from a device: the flag);
   - the library's tree at lengths around every boundary of the kernels' nodes, with operands that tell trees apart
     (values of unlike magnitude: the neighbouring tree and the sum from left to right give other bits there, P5);
   - the flag word: a row with one element the device must not give (an infinity under the real check, a NaN, an
     overflow under the check of overflow, an ENTIER beyond the integers) raises it, the same row with the check off
     does not (but for the NaN);
   - binary32 (no element function of the library is binary32 yet, but the record's keys say what a later one may
     lean on, and this is how a dropped build option or contraction shows): a quotient correctly rounded, a product
     below the normal range kept, a product followed by a sum rounded twice;
   - the square roots of both formats, which only the body of a loop computes: exact squares and their neighbours, values whose root lies next to
     the middle between two values, subnormal values, the largest, zeros of both signs, and values of every exponent;
   - what a body rounds to binary32, a value of binary64 and an integer of 64 bits: the middles between two values and their neighbours, both
     signs, the ends of the format, what falls below its normal range, and values of every size.
   What it finds: `binary64 = native [verified]` where every binary64 kernel and the real tree agreed (else `none`), the
   binary32 keys, `binary64.sqrt` and `binary32.sqrt`, `memory.kinds` with M0 where a copy there and back held, and `state.verification`: passed, or failed
   where an integral kernel, the integral tree or a flag disagreed (the layer takes integral work as always exact).
   Then the rates, measured: the latency of a launch as the layer waits for it, the copies each way, the device's
   bandwidth, the rates of rounds of binary64, int64, conversions and binary32. */
#define _GNU_SOURCE
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "pa68vec.h"

extern int pa_x_vec_real_op_c(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n);
extern int pa_x_vec_int_op_c(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
extern int pa_x_vec_convert(int level, int op, const void *a, void *r, size_t n);
extern double pa_x_vec_sum_real_c(int level, int checks, const double *x, int64_t st, size_t n, int *ok);
extern int64_t pa_x_vec_sum_int_c(int level, int checks, const int64_t *x, int64_t st, size_t n, int *ok);

typedef struct {
  const pa_vec_backend *be; pa_vec_device *d; double limit; FILE *detail;
  int failed;            /* a wait, a launch or a copy that did not end OK: the verification has failed */
  char why[200];
  int64_t real_bad, int_bad, flag_bad;
} verifier;
static double now_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
static uint64_t rng_state;
static uint64_t rnd(void) { uint64_t x = rng_state; x ^= x << 13; x ^= x >> 7; x ^= x << 17; return rng_state = x; }
static double bits_d(uint64_t b) { double x; memcpy(&x, &b, 8); return x; }
static uint64_t d_bits(double x) { uint64_t b; memcpy(&b, &x, 8); return b; }
static int same_real(double a, double b) { return (isnan(a) && isnan(b)) || d_bits(a) == d_bits(b); }

/* a value of every class, in turns */
static double real_operand(int64_t i) {
  uint64_t r = rnd(), sign = (r >> 63) << 63;
  switch ((i + (int64_t)(r & 7)) % 12) {
    case 0: case 1: return bits_d(sign | (((r >> 11) % 2046 + 1) << 52) | (rnd() & 0xfffffffffffffull));   /* normal, any exponent */
    case 2: return bits_d(sign | (rnd() & 0xfffffffffffffull));                                             /* subnormal (or zero) */
    case 3: return bits_d(sign | ((uint64_t)(1023 + (int)((r >> 11) % 61) - 30) << 52) | (rnd() & 0xfffffffffffffull));   /* moderate */
    case 4: return (r & 1) ? 0.0 : -0.0;
    case 5: { int k = (int)(r % 5); return k == 0 ? INFINITY : k == 1 ? -INFINITY : bits_d(0x7ff0000000000000ull | sign | ((rnd() & 0x7ffffffffffffull) | 1)); }
    case 6: return (double)((int64_t)(r % 4001) - 2000) / 2.0;                                              /* halves */
    case 7: return ldexp((double)((int64_t)(r % 2001) - 1000), 52 + (int)((r >> 20) % 12));                /* near and beyond 2^63 */
    case 8: return bits_d(sign | (0x7feull << 52) | (rnd() & 0xfffffffffffffull));                        /* near the greatest */
    case 9: return bits_d(sign | (1ull << 52) | (rnd() & 0xfffffffffffffull));                             /* the least normal binade */
    case 10: return (double)(int64_t)(rnd() % 1000000) * ((r & 2) ? 1.0 : -1.0) + 0.5;
    default: return bits_d(sign | (((r >> 11) % 2046 + 1) << 52) | (rnd() & 0xfffffffffffffull));
  }
}
static int64_t int_operand(int64_t i) {
  uint64_t r = rnd();
  switch ((i + (int64_t)(r & 3)) % 8) {
    case 0: return (int64_t)rnd();
    case 1: { static const int64_t ends[] = { INT64_MIN, INT64_MAX, 0, 1, -1, INT64_MIN + 1, INT64_MAX - 1, 2 }; return ends[r % 8]; }
    case 2: return (int64_t)(r % 2000001) - 1000000;
    case 3: return (int64_t)(rnd() % 6074000999ull) - 3037000499ll;   /* near the square root of the greatest */
    case 4: return (int64_t)(rnd() >> (r % 64));
    default: return (int64_t)rnd();
  }
}
/* the tree's operands (P5): ones, values of unlike magnitude, zeros of both signs, small values */
static double tree_operand(void) {
  uint64_t r = rnd(); double u = (double)(rnd() >> 11) * 0x1p-53;
  switch (r % 100) {
    case 0 ... 24: return 1.0;
    case 25 ... 31: { static const double big[] = { 0x1p53, -0x1p53, 0x1p60, -0x1p60 }; return big[(r >> 8) % 4]; }
    case 32 ... 37: return (r >> 8) & 1 ? 0.0 : -0.0;
    case 38 ... 69: return (2 * u - 1) * ldexp(1.0, (int)((r >> 8) % 81) - 40);
    default: return u * 1e-3;
  }
}

/* one launch, waited for; the result of memory of its own copied to out behind it */
static int run_launch(verifier *v, pa_vec_launch *l) {
  l->failed = -1; l->state = 0; l->be = NULL;
  int c = v->be->launch(v->d, l);
  if (c != PA_VEC_OK) return c;
  c = v->be->wait(v->d, v->limit, l);
  return c;
}
static int copy_wait(verifier *v, void *dst, const void *src, size_t n, int to_device) {
  int c = v->be->copy(v->d, dst, src, n, to_device);
  if (c == PA_VEC_OK) c = v->be->wait(v->d, v->limit, NULL);
  return c;
}
static void fail(verifier *v, const char *fmt, const char *a, int64_t b) {
  if (!v->failed) { v->failed = 1; snprintf(v->why, sizeof v->why, fmt, a, (long long)b); }
}
typedef struct { void *a, *b, *r; size_t bytes; } bufs;
static int make_bufs(verifier *v, bufs *f, size_t bytes) {
  f->bytes = bytes; f->a = v->be->dev_alloc(v->d, bytes); f->b = v->be->dev_alloc(v->d, bytes); f->r = v->be->dev_alloc(v->d, bytes);
  return f->a && f->b && f->r;
}
static void free_bufs(verifier *v, bufs *f) { v->be->dev_free(v->d, f->a); v->be->dev_free(v->d, f->b); v->be->dev_free(v->d, f->r); }
/* an element function on the device over n elements of A (and B), into D; its flag in *flagged */
static int device_map(verifier *v, bufs *f, int kind, int op, int checks, const void *A, const void *B, double s, int64_t si, void *D, size_t n, int *flagged) {
  int skeleton = kind == PA_VEC_REAL || kind == PA_VEC_INT ? (op <= 4 ? PA_VEC_MAP2 : op <= 9 ? PA_VEC_MAP_SCALAR : PA_VEC_MAP1) : PA_VEC_MAP1;
  int c = copy_wait(v, f->a, A, n * 8, 1);
  if (c == PA_VEC_OK && B && skeleton == PA_VEC_MAP2) c = copy_wait(v, f->b, B, n * 8, 1);
  if (c != PA_VEC_OK) return c;
  pa_vec_launch l = { .skeleton = skeleton, .kind = kind, .op = op, .checks = checks, .a = f->a, .b = f->b, .r = f->r, .s = s, .si = si,
                      .from = 0, .to = (int64_t)n, .out = D, .out_src = f->r, .out_n = n * 8 };
  c = run_launch(v, &l);
  *flagged = l.failed >= 0;
  return c;
}
static void say(verifier *v, const char *what, int op, int64_t bad, int64_t n) {
  if (v->detail) fprintf(v->detail, "%-12s %2d: %lld of %lld differ\n", what, op, (long long)bad, (long long)n);
}

static void verify_reals(verifier *v, bufs *f, size_t n) {
  double *A = malloc(n * 8), *B = malloc(n * 8), *H = malloc(n * 8), *D = malloc(n * 8);
  static const int ops[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12 };
  static const double scalars[] = { 1.5, -0.0, 0x1p-1074, 3.0e300, -7.25 };
  for (size_t k = 0; k < sizeof ops / sizeof ops[0] && !v->failed; k++) {
    int op = ops[k], ns = op >= 5 && op <= 9 ? 5 : 1;
    for (int sc = 0; sc < ns && !v->failed; sc++) {
      for (size_t i = 0; i < n; i++) { A[i] = real_operand((int64_t)i); B[i] = real_operand((int64_t)i + 5); }
      double s = scalars[sc]; int flagged = 0;
      pa_x_vec_real_op_c(-1, 0, op, A, B, s, H, n);
      int c = device_map(v, f, PA_VEC_REAL, op, 0, A, B, s, 0, D, n, &flagged);
      if (c != PA_VEC_OK) { fail(v, "a launch of %s answered %lld", "real_op", c); break; }
      int64_t bad = 0; for (size_t i = 0; i < n; i++) bad += !same_real(H[i], D[i]);
      v->real_bad += bad; say(v, "real_op", op, bad, (int64_t)n);
    }
  }
  /* WIDEN (an integer to the real next to it), ENTIER and ROUND */
  if (!v->failed) {
    int64_t *I = (int64_t *)A; for (size_t i = 0; i < n; i++) I[i] = int_operand((int64_t)i);
    pa_x_vec_convert(-1, 1, I, H, n); int flagged = 0;
    if (device_map(v, f, PA_VEC_WIDEN, 1, 0, I, NULL, 0, 0, D, n, &flagged) != PA_VEC_OK) fail(v, "a launch of %s failed", "widen", 0);
    else { int64_t bad = 0; for (size_t i = 0; i < n; i++) bad += !same_real(H[i], D[i]); v->real_bad += bad; say(v, "widen", 1, bad, (int64_t)n); }
  }
  for (int op = 1; op <= 2 && !v->failed; op++) {
    for (size_t i = 0; i < n; i++) A[i] = real_operand((int64_t)i);
    int64_t *HI = (int64_t *)H, *DI = (int64_t *)D; int flagged = 0;
    pa_x_vec_convert(-1, op + 1, A, HI, n);
    if (device_map(v, f, PA_VEC_ENTIER, op, 0, A, NULL, 0, 0, DI, n, &flagged) != PA_VEC_OK) { fail(v, "a launch of %s failed", "entier", 0); break; }
    int64_t bad = 0; for (size_t i = 0; i < n; i++) bad += HI[i] != DI[i];
    v->real_bad += bad; say(v, op == 1 ? "entier" : "round", op, bad, (int64_t)n);
  }
  free(A); free(B); free(H); free(D);
}
static void verify_ints(verifier *v, bufs *f, size_t n) {
  int64_t *A = malloc(n * 8), *B = malloc(n * 8), *H = malloc(n * 8), *D = malloc(n * 8);
  static const int ops[] = { 1, 2, 3, 5, 6, 7, 8, 11, 12 };
  static const int64_t scalars[] = { 3, INT64_MIN, -1, 3037000500ll };
  for (size_t k = 0; k < sizeof ops / sizeof ops[0] && !v->failed; k++) {
    int op = ops[k], ns = op >= 5 && op <= 8 ? 4 : 1;
    for (int sc = 0; sc < ns && !v->failed; sc++) {
      for (size_t i = 0; i < n; i++) { A[i] = int_operand((int64_t)i); B[i] = int_operand((int64_t)i + 3); }
      int flagged = 0;
      pa_x_vec_int_op_c(-1, 0, op, A, B, scalars[sc], H, n);
      if (device_map(v, f, PA_VEC_INT, op, 0, A, B, 0, scalars[sc], D, n, &flagged) != PA_VEC_OK) { fail(v, "a launch of %s failed", "int_op", 0); break; }
      int64_t bad = 0; for (size_t i = 0; i < n; i++) bad += H[i] != D[i];
      if (bad) fail(v, "the integral operation %s %lld gave other results", "int_op", op);
      v->int_bad += bad; say(v, "int_op", op, bad, (int64_t)n);
    }
  }
  free(A); free(B); free(H); free(D);
}
/* the tree on the device over n elements of X */
static int device_sum(verifier *v, int integral, const void *X, int64_t n, int checks, void *out, int *flagged) {
  void *bx = v->be->dev_alloc(v->d, (size_t)n * 8), *br = v->be->dev_alloc(v->d, 8);
  int c = bx && br ? copy_wait(v, bx, X, (size_t)n * 8, 1) : PA_VEC_REFUSED;
  if (c == PA_VEC_OK) {
    pa_vec_launch l = { .skeleton = PA_VEC_TREE_SUM, .kind = integral ? PA_VEC_INT : PA_VEC_REAL, .op = PA_VEC_SUM, .checks = checks,
                        .a = bx, .r = br, .from = 0, .to = n, .out = out, .out_src = br, .out_n = 8 };
    c = run_launch(v, &l);
    *flagged = l.failed >= 0;
  }
  v->be->dev_free(v->d, bx); v->be->dev_free(v->d, br);
  return c;
}
static const int64_t tree_lengths[] = { 127, 128, 129, 255, 256, 257, 511, 512, 513, 1023, 1024, 1025, 1535, 2047, 2048, 2049,
                                        4095, 4096, 4097, 65535, 65536, 65537, 262145, 1000003, 2097153 };
static void verify_trees(verifier *v, int rounds) {
  int64_t most = 2097153; double *X = malloc((size_t)most * 8); int64_t *XI = malloc((size_t)most * 8);
  int64_t lengths[128]; int nl = 0;
  for (int64_t n = 1; n <= 70; n++) lengths[nl++] = n;
  for (size_t k = 0; k < sizeof tree_lengths / sizeof tree_lengths[0]; k++) lengths[nl++] = tree_lengths[k];
  int64_t bad = 0, ibad = 0;
  for (int k = 0; k < nl && !v->failed; k++) {
    int64_t n = lengths[k];
    for (int64_t i = 0; i < n; i++) { X[i] = tree_operand(); XI[i] = (int64_t)rnd() >> (rnd() % 40); }
    int ok = 0, fl = 0; double h = pa_x_vec_sum_real_c(-1, 0, X, 1, (size_t)n, &ok); int64_t hi = pa_x_vec_sum_int_c(-1, 0, XI, 1, (size_t)n, &ok);
    for (int r = 0; r < rounds && !v->failed; r++) {
      double got = 0; int64_t goti = 0;
      if (device_sum(v, 0, X, n, 0, &got, &fl) != PA_VEC_OK) { fail(v, "a launch of %s failed at %lld elements", "tree_real", n); break; }
      if (!same_real(h, got)) { bad++; if (v->detail) fprintf(v->detail, "tree_real at %lld elements: %a, the host %a\n", (long long)n, got, h); }
      if (device_sum(v, 1, XI, n, 0, &goti, &fl) != PA_VEC_OK) { fail(v, "a launch of %s failed at %lld elements", "tree_int", n); break; }
      if (goti != hi) { ibad++; if (v->detail) fprintf(v->detail, "tree_int at %lld elements: %lld, the host %lld\n", (long long)n, (long long)goti, (long long)hi); }
    }
  }
  if (v->detail) fprintf(v->detail, "%-12s   : %lld of %d lengths (%d rounds) differ\n%-12s   : %lld of %d lengths differ\n", "tree_real", (long long)bad, nl, rounds, "tree_int", (long long)ibad, nl);
  v->real_bad += bad; v->int_bad += ibad;
  if (ibad) fail(v, "the integral %s gave other sums (%lld)", "tree", ibad);
  free(X); free(XI);
}
/* the flag: one element the device must not give, in the middle of a row, raises it where the check asks */
static void verify_flags(verifier *v, bufs *f) {
  enum { N = 1000 }; double A[N], B[N], D[N]; int64_t I[N], J[N], K[N];
  struct { int kind, op, checks, want; int what; } cases[] = {
    { PA_VEC_REAL, 3, 4, 1, 0 }, { PA_VEC_REAL, 3, 0, 0, 0 },   /* an infinity: under the real check only */
    { PA_VEC_REAL, 2, 0, 1, 1 }, { PA_VEC_REAL, 2, 4, 1, 1 },   /* a NaN: always */
    { PA_VEC_INT, 1, 2, 1, 2 }, { PA_VEC_INT, 1, 0, 0, 2 },     /* an overflow: under its check only */
    { PA_VEC_INT, 3, 2, 1, 3 }, { PA_VEC_INT, 3, 0, 0, 3 },
    { PA_VEC_ENTIER, 1, 0, 1, 4 }, { PA_VEC_ENTIER, 2, 0, 1, 4 },   /* beyond the integers: always */
  };
  for (size_t c = 0; c < sizeof cases / sizeof cases[0] && !v->failed; c++) {
    for (int i = 0; i < N; i++) { A[i] = 1.0 + i; B[i] = 2.0; I[i] = i; J[i] = 1; }
    switch (cases[c].what) {
      case 0: A[N / 2] = 1e300; B[N / 2] = 1e300; break;
      case 1: A[N / 2] = INFINITY; B[N / 2] = INFINITY; break;
      case 2: I[N / 2] = INT64_MAX; break;
      case 3: I[N / 2] = INT64_MAX / 2; J[N / 2] = 3; break;
      case 4: A[N / 2] = 1e300; break;
    }
    int flagged = 0, r;
    if (cases[c].kind == PA_VEC_INT) r = device_map(v, f, PA_VEC_INT, cases[c].op, cases[c].checks, I, J, 0, 0, K, N, &flagged);
    else r = device_map(v, f, cases[c].kind, cases[c].op, cases[c].checks, A, B, 0, 0, cases[c].kind == PA_VEC_ENTIER ? (void *)K : (void *)D, N, &flagged);
    if (r != PA_VEC_OK) { fail(v, "a launch of the flag's %s failed (%lld)", "case", (int64_t)c); break; }
    if (flagged != cases[c].want) { v->flag_bad++; fail(v, "the flag of %s case %lld is wrong", "the", (int64_t)c); }
    if (v->detail) fprintf(v->detail, "flag case %zu: %s\n", c, flagged == cases[c].want ? "as it must be" : "WRONG");
  }
  /* every integral operation with one element that leaves the integers (the review's pattern: ABS and - of the least
     integer are the operations whose overflow is no carry): the flag under the check, none and the wrapped value
     without it */
  static const struct { int op; int64_t a, b, s; } ovs[] = {
    { 1, INT64_MAX, 1, 0 }, { 2, INT64_MIN, 1, 0 }, { 3, INT64_MAX / 2, 3, 0 }, { 5, INT64_MAX, 0, 1 }, { 6, INT64_MIN, 0, 1 },
    { 7, 1, 0, INT64_MIN }, { 8, INT64_MAX / 2, 0, 3 }, { 11, INT64_MIN, 0, 0 }, { 12, INT64_MIN, 0, 0 } };
  for (size_t c = 0; c < sizeof ovs / sizeof ovs[0] && !v->failed; c++)
    for (int checks = 0; checks <= 2 && !v->failed; checks += 2) {
      for (int i = 0; i < N; i++) { I[i] = i; J[i] = 1; }
      I[N / 2] = ovs[c].a; J[N / 2] = ovs[c].b;
      int flagged = 0;
      if (device_map(v, f, PA_VEC_INT, ovs[c].op, checks, I, J, 0, ovs[c].s, K, N, &flagged) != PA_VEC_OK) { fail(v, "a launch of the flag's %s failed (%lld)", "overflow", (int64_t)c); break; }
      int64_t want_v = 0; pa_x_vec_int_op_c(-1, 0, ovs[c].op, I + N / 2, J + N / 2, ovs[c].s, &want_v, 1);
      if (flagged != (checks != 0) || (!checks && K[N / 2] != want_v)) { v->flag_bad++; fail(v, "the overflow of the integral operation %s %lld is wrong", "op", ovs[c].op); }
      if (v->detail) fprintf(v->detail, "flag of an integral overflow, op %d, checks %d: %s\n", ovs[c].op, checks, flagged == (checks != 0) ? "as it must be" : "WRONG");
    }
  /* every real operation with a NaN operand: its NaN result raises the flag whatever the checks (the PTX has an entry an
     operation: the NaN of one says nothing of another's) */
  static const int rops[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12 };
  for (size_t c = 0; c < sizeof rops / sizeof rops[0] && !v->failed; c++)
    for (int checks = 0; checks <= 4 && !v->failed; checks += 4) {
      for (int i = 0; i < N; i++) { A[i] = 1.0 + i; B[i] = 2.0; }
      A[N / 2] = NAN;
      int flagged = 0;
      if (device_map(v, f, PA_VEC_REAL, rops[c], checks, A, B, 2.0, 0, D, N, &flagged) != PA_VEC_OK) { fail(v, "a launch of the flag's %s failed (%lld)", "NaN", (int64_t)c); break; }
      if (!flagged) { v->flag_bad++; fail(v, "the NaN of the real operation %s %lld raises no flag", "op", rops[c]); }
      if (v->detail) fprintf(v->detail, "flag of a NaN, op %d, checks %d: %s\n", rops[c], checks, flagged ? "as it must be" : "WRONG");
    }
  /* a sum: an infinity under the real check, a NaN always; an overflow of the tree under its check */
  for (int c = 0; c < 4 && !v->failed; c++) {
    int64_t n = 3000; double X[3000]; int64_t XI[3000]; double got; int64_t goti; int flagged = 0, want;
    for (int i = 0; i < n; i++) { X[i] = 1.0; XI[i] = 1; }
    if (c == 0) { X[1500] = INFINITY; want = 1; if (device_sum(v, 0, X, n, 4, &got, &flagged) != PA_VEC_OK) break; }
    else if (c == 1) { X[1500] = INFINITY; want = 0; if (device_sum(v, 0, X, n, 0, &got, &flagged) != PA_VEC_OK) break; }
    else if (c == 2) { X[1500] = INFINITY; X[2500] = -INFINITY; want = 1; if (device_sum(v, 0, X, n, 0, &got, &flagged) != PA_VEC_OK) break; }
    else { XI[1500] = INT64_MAX; want = 1; if (device_sum(v, 1, XI, n, 2, &goti, &flagged) != PA_VEC_OK) break; }
    if (flagged != want) { v->flag_bad++; fail(v, "the flag of %s case %lld is wrong", "a sum's", c); }
    if (v->detail) fprintf(v->detail, "flag of a sum, case %d: %s\n", c, flagged == want ? "as it must be" : "WRONG");
  }
  /* (the review of X176a, F4) the first overflow of a sum at every pass of the tree: in the second pass and in the last of
     three (300 000 elements: nodes of 293, then 1024 roots in two nodes, then two), in the last of two (3000 elements),
     and an infinity in the last pass of two under the real check: the flag under the check, none and the host's value
     without it */
  static const struct { int64_t n; int64_t div; const char *where; } sum_ovs[] = {
    { 3000, 2000, "the last pass of two" }, { 300000, 100000, "the second pass of three" }, { 300000, 280000, "the last pass of three" } };
  int64_t *XI = malloc(300000 * 8); double *X = malloc(3000 * 8);
  for (size_t c = 0; XI && X && c < sizeof sum_ovs / sizeof sum_ovs[0] && !v->failed; c++)
    for (int checks = 0; checks <= 2 && !v->failed; checks += 2) {
      for (int64_t i = 0; i < sum_ovs[c].n; i++) XI[i] = INT64_MAX / sum_ovs[c].div;
      int flagged = 0, ok = 0; int64_t got = 0;
      if (device_sum(v, 1, XI, sum_ovs[c].n, checks, &got, &flagged) != PA_VEC_OK) { fail(v, "a launch of the flag's %s failed (%lld)", "overflow of a sum", (int64_t)c); break; }
      int64_t want = pa_x_vec_sum_int_c(-1, 0, XI, 1, (size_t)sum_ovs[c].n, &ok);
      int right = flagged == (checks != 0) && (checks || got == want);
      if (!right) { v->flag_bad++; fail(v, "the overflow of a sum in %s is wrong (%lld)", sum_ovs[c].where, (int64_t)checks); }
      if (v->detail) fprintf(v->detail, "flag of a sum's overflow in %s, checks %d: %s\n", sum_ovs[c].where, checks, right ? "as it must be" : "WRONG");
    }
  for (int checks = 0; X && checks <= 4 && !v->failed; checks += 4) {
    for (int i = 0; i < 3000; i++) X[i] = 1e305;
    int flagged = 0, ok = 0; double got = 0;
    if (device_sum(v, 0, X, 3000, checks, &got, &flagged) != PA_VEC_OK) { fail(v, "a launch of the flag's %s failed (%lld)", "infinity of a sum", (int64_t)checks); break; }
    double want = pa_x_vec_sum_real_c(-1, 0, X, 1, 3000, &ok);
    int right = flagged == (checks != 0) && (checks || same_real(got, want));
    if (!right) { v->flag_bad++; fail(v, "the infinity of a sum in %s is wrong (%lld)", "the last pass of two", (int64_t)checks); }
    if (v->detail) fprintf(v->detail, "flag of a sum's infinity in the last pass of two, checks %d: %s\n", checks, right ? "as it must be" : "WRONG");
  }
  free(XI); free(X);
}
/* the library's tree over n elements: the host's kernel takes 2 Mi elements surely, the halves above them are the tree's own
   (a node of m elements has (m + 1) / 2 on the left at every level) */
static double host_tree_real(const double *x, int64_t n) {
  if (n <= ((int64_t)1 << 21)) { int ok = 0; return pa_x_vec_sum_real_c(-1, 0, x, 1, (size_t)n, &ok); }
  int64_t l = (n + 1) / 2;
  return host_tree_real(x, l) + host_tree_real(x + l, n - l);
}
/* (the review of X176a, F4; --verify only: 0.4 and 2 GB) a map beyond the grid's limit (2^24 + 3 elements: every element
   taken by a thread's second turn) and a tree of four passes (2^27 + 1 elements), against the host's kernels bit for bit */
static void verify_big(verifier *v) {
  size_t n = ((size_t)1 << 24) + 3, bytes = n * 8; bufs f = { 0 }; double *A = malloc(bytes), *B = malloc(bytes), *R = malloc(bytes), *H = malloc(bytes);
  int64_t bad = 0; int flagged = 0, c0 = 0;
  if (!A || !B || !R || !H) { fail(v, "%s of %lld bytes refused", "host storage", (int64_t)bytes); goto map_out; }
  for (size_t i = 0; i < n; i++) { A[i] = real_operand((int64_t)i); B[i] = real_operand((int64_t)(i * 7 + 3)); }
  if (!make_bufs(v, &f, bytes)) { if (v->detail) fprintf(v->detail, "%-12s   : not tried (the device refused the memory)\n", "a long map"); goto map_out; }
  pa_x_vec_real_op_c(-1, 0, 1, A, B, 0, H, n);
  c0 = device_map(v, &f, PA_VEC_REAL, 1, 0, A, B, 0, 0, R, n, &flagged);
  if (c0 == PA_VEC_REFUSED) { if (v->detail) fprintf(v->detail, "%-12s   : not tried (the device refused the memory)\n", "a long map"); goto map_out; }
  if (c0 != PA_VEC_OK) { fail(v, "a launch of %s failed at %lld elements", "a long map", (int64_t)n); goto map_out; }
  for (size_t i = 0; i < n; i++) if (!same_real(R[i], H[i])) bad++;
  if (v->detail) fprintf(v->detail, "%-12s   : %lld of %lld differ (beyond the grid's limit)\n", "real_op  1", (long long)bad, (long long)n);
  v->real_bad += bad;
map_out:
  free_bufs(v, &f); free(A); free(B); free(R); free(H);
  if (v->failed) return;
  int64_t m = ((int64_t)1 << 27) + 1; double *X = malloc((size_t)m * 8), got = 0; int ok = 0;
  if (!X) { fail(v, "%s of %lld bytes refused", "host storage", m * 8); return; }
  for (int64_t i = 0; i < m; i++) X[i] = tree_operand();
  double h = host_tree_real(X, m); (void)ok;
  int c = device_sum(v, 0, X, m, 0, &got, &flagged);
  if (c == PA_VEC_REFUSED) { if (v->detail) fprintf(v->detail, "%-12s   : not tried at %lld elements (the device refused the memory)\n", "tree_real", (long long)m); }
  else if (c != PA_VEC_OK) fail(v, "a launch of %s failed at %lld elements", "a tree of four passes", m);
  else {
    int same = same_real(h, got);
    if (v->detail) fprintf(v->detail, "%-12s   : %s at %lld elements (four passes)\n", "tree_real", same ? "the host's bits" : "DIFFERS", (long long)m);
    if (!same) v->real_bad++;
  }
  free(X);
}
/* binary32: 1 a quotient (correctly rounded?), 2 a product below the normal range (kept?), 3 a * b + c (rounded twice?) */
static void verify_binary32(verifier *v, pa_vec_record *found) {
  enum { N = 65536 }; float *A = malloc(N * 4), *B = malloc(N * 4), *R = malloc(N * 4);
  void *ba = v->be->dev_alloc(v->d, N * 4), *bb = v->be->dev_alloc(v->d, N * 4), *br = v->be->dev_alloc(v->d, N * 4);
  int64_t bad[4] = { 0, 0, 0, 0 }; int ran = 1;
  for (int op = 1; op <= 3 && ran; op++) {
    for (int i = 0; i < N; i++) {
      uint32_t ua = (uint32_t)((rnd() >> 41) | ((uint64_t)((rnd() % 200) + 28) << 23)), ub = (uint32_t)((rnd() >> 41) | ((uint64_t)((rnd() % 200) + 28) << 23));
      if (op == 2) { ua = (uint32_t)((rnd() >> 41) | (uint64_t)(rnd() % 40 + 1) << 23); ub = (uint32_t)((rnd() >> 41) | (uint64_t)(rnd() % 40 + 90) << 23); }
      memcpy(&A[i], &ua, 4); memcpy(&B[i], &ub, 4);
    }
    int c = copy_wait(v, ba, A, N * 4, 1);
    if (c == PA_VEC_OK) c = copy_wait(v, bb, B, N * 4, 1);
    pa_vec_launch l = { .skeleton = PA_VEC_MAP2, .kind = PA_VEC_VERIFY32, .op = op, .a = ba, .b = bb, .r = br, .from = 0, .to = N,
                        .out = R, .out_src = br, .out_n = N * 4 };
    if (c == PA_VEC_OK) c = run_launch(v, &l);
    if (c != PA_VEC_OK) { ran = 0; break; }
    for (int i = 0; i < N; i++) {
      volatile float p = A[i] * B[i]; volatile float want = op == 1 ? A[i] / B[i] : op == 2 ? p : p + B[N - 1 - i];
      float w = want; bad[op] += memcmp(&w, &R[i], 4) != 0;
    }
    if (v->detail) fprintf(v->detail, "binary32 %d: %lld of %d differ\n", op, (long long)bad[op], N);
  }
  if (ran) {
    pa_vec_set(found, pa_vec_key_index("binary32.div"), bad[1] ? "approximate" : "correct", PA_VF_VERIFIED);
    pa_vec_set(found, pa_vec_key_index("binary32.denormals"), bad[2] ? "no" : "yes", PA_VF_VERIFIED);
    pa_vec_set(found, pa_vec_key_index("binary32.contract"), bad[3] ? "yes" : "no", PA_VF_VERIFIED);
  }
  v->be->dev_free(v->d, ba); v->be->dev_free(v->d, bb); v->be->dev_free(v->d, br);
  free(A); free(B); free(R);
}

/* the square roots: a value of every kind that tells a rounding, in turns, of binary64 or (single) of binary32 */
static double root_operand(int64_t i, int single) {
  uint64_t r = rnd(); int64_t k = (int64_t)(r >> 8) % (single ? 4095 : (int64_t)1 << 26) + 1; int e = 2 * ((int)(rnd() % (single ? 50 : 480)) - (single ? 25 : 240));
  double square = ldexp((double)(k * k), e);   /* (of at most 24 and 52 bits: exact in its format) */
  double top = single ? (double)3.40282346638528859812e38f : 0x1.fffffffffffffp1023, least = single ? 0x1p-149 : 0x1p-1074;
  switch (i % 12) {
    case 0: return square;
    case 1: return single ? (double)nextafterf((float)square, INFINITY) : nextafter(square, INFINITY);
    case 2: return single ? (double)nextafterf((float)square, 0.0f) : nextafter(square, 0.0);
    case 3: case 4: case 5: {   /* the root lies next to the middle between two neighbours of the format: (1 + k u + u / 2) ** 2 = 1 + (2 k + 1) u and a
                                   little, (2 - k u - u / 2) ** 2 = 4 - (4 k + 2) u and a little */
      double u = single ? 0x1p-23 : 0x1p-52, m = (double)((r >> 8) % (single ? 256 : 1 << 20));
      return ldexp((r >> 60) & 1 ? 1.0 + (2.0 * m + 1.0) * u : 4.0 - (4.0 * m + 2.0) * u, e); }
    case 6: return ldexp((double)(single ? r & 0x7fffff : r & 0xfffffffffffffull), single ? -149 : -1074);   /* subnormal (or zero) */
    case 7: { static const double few[] = { 0.0, -0.0, 1.0, 2.0, 3.0, 0.25 }; int q = (int)(r % 10);
      return q < 6 ? few[q] : q == 6 ? top : q == 7 ? least : q == 8 ? INFINITY : single ? 0x1p-126 : 0x1p-1022; }
    case 8: return single ? (double)nextafterf((float)top, 0.0f) * (1.0 - (double)(r & 1023) * 0x1p-20) : top * (1.0 - (double)(r & 1023) * 0x1p-50);
    case 9: return -square;                    /* no root: a NaN of the device where the host has one */
    default: if (single) { uint32_t u = (uint32_t)(r >> 33) % 0x7f800000u; float f; memcpy(&f, &u, 4); return (double)f; }   /* any exponent */
             return bits_d((r >> 1) % 0x7ff0000000000000ull);
  }
}
static void verify_roots(verifier *v, pa_vec_record *found, int rounds) {
  enum { N = 65536 }; double *A = malloc(N * 8), *R = malloc(N * 8); void *ba = v->be->dev_alloc(v->d, N * 8), *br = v->be->dev_alloc(v->d, N * 8);
  for (int single = 0; single <= 1; single++) {
    int64_t bad = 0, ran = 0; size_t es = single ? 4 : 8;
    for (int q = 0; q < rounds && A && R && ba && br; q++) {
      for (int i = 0; i < N; i++) { double x = root_operand(i, single); if (single) ((float *)A)[i] = (float)x; else A[i] = x; }
      int c = copy_wait(v, ba, A, N * es, 1);
      pa_vec_launch l = { .skeleton = PA_VEC_MAP2, .kind = PA_VEC_VERIFY32, .op = single ? 4 : 5, .a = ba, .b = ba, .r = br, .from = 0, .to = N, .out = R, .out_src = br, .out_n = N * es };
      if (c == PA_VEC_OK) c = run_launch(v, &l);
      if (c != PA_VEC_OK) break;
      ran++;
      for (int i = 0; i < N; i++) {
        if (single) { volatile float w = sqrtf(((float *)A)[i]); float x = w, y = ((float *)R)[i]; bad += !((isnan(x) && isnan(y)) || !memcmp(&x, &y, 4)); }
        else { volatile double w = sqrt(A[i]); bad += !same_real(w, R[i]); }
      }
    }
    if (v->detail) fprintf(v->detail, "the square root of binary%d: %lld of %lld differ\n", single ? 32 : 64, (long long)bad, (long long)ran * N);
    if (ran == rounds) pa_vec_set(found, pa_vec_key_index(single ? "binary32.sqrt" : "binary64.sqrt"), bad ? "approximate" : "correct", PA_VF_VERIFIED);
  }
  v->be->dev_free(v->d, ba); v->be->dev_free(v->d, br); free(A); free(R);
}

/* what is rounded to binary32: of binary64 (from 0) in turns, of an integer (from 1) */
static double narrow_operand(int64_t i) {
  uint64_t r = rnd(); double sign = r >> 63 ? -1.0 : 1.0; uint32_t u = (uint32_t)(r >> 20) % 0x7f7fffffu; float f; memcpy(&f, &u, 4);
  double middle = ((double)f + (double)nextafterf(f, INFINITY)) / 2.0;   /* (exact: a value of 25 bits) */
  switch (i % 8) {
    case 0: return sign * middle;
    case 1: return sign * nextafter(middle, INFINITY);
    case 2: return sign * nextafter(middle, 0.0);
    case 3: { double m = ldexp((double)(r & 0xffffff) + 0.5, -149); return sign * ((r >> 40) & 1 ? m : nextafter(m, (r >> 41) & 1 ? 1.0 : 0.0)); }   /* below the normal range, a middle or beside one */
    case 4: { static const double few[] = { 0.0, 0x1.fffffep127, 0x1.ffffffp127, 0x1.fffffefffffffp127, 0x1p128, 1e300, 0x1p-150, 0x1.0000000000001p-150, 0x1p-151, INFINITY, 0x1p-126, 0x1.fffffffffffffp-127 }; return sign * few[r % 12]; }
    case 5: return (double)f * sign;
    default: return bits_d(((r >> 63) << 63) | (((r >> 11) % 300 + 1023 - 170) << 52) | (rnd() & 0xfffffffffffffull));
  }
}
static int64_t narrow_integer(int64_t i) {
  uint64_t r = rnd(); int s = (int)(r % 39) + 1; int64_t top = (int64_t)(((r >> 8) & 0x7fffff) | 0x800000) << s, half = (int64_t)1 << (s - 1), v;   /* (24 bits and a tail) */
  switch (i % 6) {
    case 0: v = top + half; break;                                   /* the middle between two values of binary32 */
    case 1: v = top + half + 1; break;
    case 2: v = top + half - 1; break;
    case 3: { static const int64_t few[] = { INT64_MAX, INT64_MIN, 0, 1, 16777217, 16777219, INT64_MAX - ((int64_t)1 << 38), INT64_MIN + 1 }; return few[(r >> 32) % 8]; }
    case 4: v = (int64_t)(r >> 1) >> (int)(rnd() % 63); break;
    default: return (int64_t)rnd();
  }
  return (r >> 7) & 1 ? -v : v;
}
static void verify_narrowing(verifier *v, pa_vec_record *found, int rounds) {
  enum { N = 65536 }; double *A = malloc(N * 8); int64_t *I = (int64_t *)A; float *R = malloc(N * 4); void *ba = v->be->dev_alloc(v->d, N * 8), *br = v->be->dev_alloc(v->d, N * 4);
  int64_t bad = 0, ran = 0;
  for (int op = 6; op <= 7; op++) {
    int64_t before = bad, here = 0;
    for (int q = 0; q < rounds && A && R && ba && br; q++) {
      for (int i = 0; i < N; i++) if (op == 6) A[i] = narrow_operand(i); else I[i] = narrow_integer(i);
      int c = copy_wait(v, ba, A, N * 8, 1);
      pa_vec_launch l = { .skeleton = PA_VEC_MAP2, .kind = PA_VEC_VERIFY32, .op = op, .a = ba, .b = ba, .r = br, .from = 0, .to = N, .out = R, .out_src = br, .out_n = N * 4 };
      if (c == PA_VEC_OK) c = run_launch(v, &l);
      if (c != PA_VEC_OK) break;
      here++;
      for (int i = 0; i < N; i++) { volatile float w = op == 6 ? (float)A[i] : (float)I[i]; float x = w; bad += memcmp(&x, &R[i], 4) != 0; }
    }
    ran += here;
    if (v->detail) fprintf(v->detail, "%s rounded to binary32: %lld of %lld differ\n", op == 6 ? "binary64" : "integers", (long long)(bad - before), (long long)here * N);
  }
  if (ran == 2 * rounds) pa_vec_set(found, pa_vec_key_index("binary32.round"), bad ? "other" : "nearest", PA_VF_VERIFIED);
  v->be->dev_free(v->d, ba); v->be->dev_free(v->d, br); free(A); free(R);
}

/* ---- the rates ---- */
static int cmp_d(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return x < y ? -1 : x > y; }
static void put_rate(pa_vec_record *r, const char *key, double x) {
  if (!(x > 0) || !isfinite(x)) return;
  char b[40]; snprintf(b, sizeof b, "%.6g", x); pa_vec_set(r, pa_vec_key_index(key), b, PA_VF_MEASURED);
}
static void measure_rates(verifier *v, pa_vec_record *found) {
  /* a launch and its wait (one element in buffers of one element: a driver may take longer for a launch over large
     buffers, NVIDIA's OpenCL 75 microseconds over 64 MiB where 18 over 8 bytes; the median of 200) */
  bufs f; double t[200], one = 1.0;
  if (!make_bufs(v, &f, 8) || copy_wait(v, f.a, &one, 8, 1) != PA_VEC_OK) { free_bufs(v, &f); return; }
  for (int i = 0; i < 200; i++) {
    pa_vec_launch l = { .skeleton = PA_VEC_MAP1, .kind = PA_VEC_REAL, .op = 11, .a = f.a, .r = f.r, .from = 0, .to = 1 };
    double t0 = now_s(); if (run_launch(v, &l) != PA_VEC_OK) { free_bufs(v, &f); return; } t[i] = now_s() - t0;
  }
  free_bufs(v, &f);
  qsort(t, 200, sizeof t[0], cmp_d); double lat = t[100]; put_rate(found, "rate.launch_lat", lat);
  if (!make_bufs(v, &f, (size_t)64 << 20)) { free_bufs(v, &f); return; }
  /* copies of 64 MiB each way, the least of three */
  size_t bytes = (size_t)64 << 20, n = bytes / 8; double *H = malloc(bytes); if (!H) { free_bufs(v, &f); return; }
  for (size_t i = 0; i < n; i++) H[i] = (double)i;
  double best_in = 1e9, best_out = 1e9;
  for (int k = 0; k < 3; k++) {
    double t0 = now_s(); if (copy_wait(v, f.a, H, bytes, 1) != PA_VEC_OK) break; double t1 = now_s();
    if (copy_wait(v, f.b, H, bytes, 1) != PA_VEC_OK) break;
    double t2 = now_s(); if (copy_wait(v, H, f.a, bytes, 0) != PA_VEC_OK) break; double t3 = now_s();
    if (t1 - t0 < best_in) best_in = t1 - t0; if (t3 - t2 < best_out) best_out = t3 - t2;
  }
  put_rate(found, "rate.copy_in_bw", (double)bytes / best_in); put_rate(found, "rate.copy_out_bw", (double)bytes / best_out);
  /* the device's bandwidth: r = a + b over rows that lie on it (24 bytes an element), the least of three */
  double best = 1e9;
  for (int k = 0; k < 3; k++) {
    pa_vec_launch l = { .skeleton = PA_VEC_MAP2, .kind = PA_VEC_REAL, .op = 1, .a = f.a, .b = f.b, .r = f.r, .from = 0, .to = (int64_t)n };
    double t0 = now_s(); if (run_launch(v, &l) != PA_VEC_OK) break; double dt = now_s() - t0 - lat; if (dt < best) best = dt;
  }
  if (best > 0 && best < 1e9) put_rate(found, "rate.device_bw", (double)n * 24 / best);
  /* the rates of rounds: 2^20 elements, 256 rounds of two chains, four operations a round */
  static const char *const keys[5] = { NULL, "rate.binary64", "rate.int64", "rate.conversion", "rate.binary32" };
  for (int op = 1; op <= 4; op++) {
    double b2 = 1e9; int64_t m = 1 << 20, rounds = 256;
    for (int k = 0; k < 2; k++) {
      pa_vec_launch l = { .skeleton = PA_VEC_MAP1, .kind = PA_VEC_ROUNDS, .op = op, .r = f.r, .si = rounds, .from = 0, .to = m };
      double t0 = now_s(); if (run_launch(v, &l) != PA_VEC_OK) break; double dt = now_s() - t0 - lat; if (dt < b2) b2 = dt;
    }
    if (b2 > 0 && b2 < 1e9) put_rate(found, keys[op], (double)m * (double)rounds * 4 / b2);
  }
  free(H); free_bufs(v, &f);
}
/* (V9a) 200 000 operations of one kind, each waiting for the one before: 0 binary64, 1 binary32, 2 int64, 3 conversions (pa68devices times them) */
#define CHAIN(T, INIT, STEP) { T x = INIT; for (long k = 0; k < 100000; k++) { STEP } __asm__ volatile ("" : : "r" (&x) : "memory"); }
void pa_vec_chain(int cls) {
  switch (cls) {   /* (two operations a step; what stands between them keeps the compiler from joining or dropping any) */
    case 0: CHAIN(double, 0.5, x *= 1.0000001; __asm__ ("" : "+x" (x)); x += 1e-9; __asm__ ("" : "+x" (x));) break;
    case 1: CHAIN(float, 0.5f, x *= 1.00001f; __asm__ ("" : "+x" (x)); x += 1e-6f; __asm__ ("" : "+x" (x));) break;
    case 2: CHAIN(int64_t, 1, x += k; __asm__ ("" : "+r" (x)); x ^= 0x55; __asm__ ("" : "+r" (x));) break;
    default: { double y = 7.5; for (long k = 0; k < 100000; k++) { int64_t i = (int64_t)y; __asm__ ("" : "+r" (i)); y = (double)i; __asm__ ("" : "+x" (y)); } __asm__ volatile ("" : : "x" (y)); } break;
  }
}

int pa_vec_verify_device(const pa_vec_backend *be, pa_vec_device *d, pa_vec_record *found, double limit, FILE *detail, int big) {
  verifier v = { .be = be, .d = d, .limit = limit > 0 ? limit : 60, .detail = detail };
  memset(found, 0, sizeof *found);
  rng_state = 0x9e3779b97f4a7c15ull;
  /* memory of its own: a copy there and back */
  unsigned char host[4096], back[4096]; for (int i = 0; i < 4096; i++) host[i] = (unsigned char)(i * 13 + 1);
  void *buf = be->dev_alloc(d, sizeof host); int m0 = 0;
  if (buf) {
    memset(back, 0, sizeof back);
    if (copy_wait(&v, buf, host, sizeof host, 1) == PA_VEC_OK && copy_wait(&v, back, buf, sizeof back, 0) == PA_VEC_OK) m0 = memcmp(host, back, sizeof host) == 0;
    be->dev_free(d, buf);
  }
  if (!m0) {
    pa_vec_set(found, pa_vec_key_index("state.verification"), "failed: memory of its own does not keep what is copied", PA_VF_VERIFIED);
    return PA_VEC_BROKEN;
  }
  pa_vec_set(found, pa_vec_key_index("memory.kinds"), "M0", PA_VF_VERIFIED);
  size_t n = big ? (size_t)1 << 20 : (size_t)1 << 16;
  bufs f;
  if (!make_bufs(&v, &f, n * 8)) fail(&v, "%s of %lld bytes refused", "buffers", (int64_t)(n * 8));   /* (V8a0: those there were are given back below, once) */
  if (!v.failed) verify_ints(&v, &f, n);
  if (!v.failed) verify_reals(&v, &f, n);
  if (!v.failed) verify_flags(&v, &f);
  free_bufs(&v, &f);
  if (!v.failed) verify_trees(&v, big ? 3 : 1);
  if (!v.failed && big) verify_big(&v);
  if (!v.failed) verify_binary32(&v, found);
  if (!v.failed) verify_roots(&v, found, big ? 16 : 1);
  if (!v.failed) verify_narrowing(&v, found, big ? 16 : 1);
  int b64 = !v.failed && v.real_bad == 0 && strcmp(pa_vec_get_text(&d->rec, "binary64", "none"), "native") == 0;
  pa_vec_set(found, pa_vec_key_index("binary64"), b64 ? "native" : "none", PA_VF_VERIFIED);
  if (v.failed) {
    char w[PA_VEC_VALUE]; snprintf(w, sizeof w, "failed: %s", v.why);
    pa_vec_set(found, pa_vec_key_index("state.verification"), w, PA_VF_VERIFIED);
    if (detail) fprintf(detail, "the verification failed: %s\n", v.why);
    return PA_VEC_BROKEN;
  }
  pa_vec_set(found, pa_vec_key_index("state.verification"), "passed", PA_VF_VERIFIED);
  if (!big) measure_rates(&v, found);
  if (detail) fprintf(detail, "the verification passed: binary64 %s; real kernels differing %lld, integral %lld, flags %lld\n",
                      b64 ? "native" : "none", (long long)v.real_bad, (long long)v.int_bad, (long long)v.flag_bad);
  return PA_VEC_OK;
}
