/* simd_test.c - the runtime's vector kernels (rt/c/pa68simd.c, X170c) against plain loops written here, in every form
   the processor has (base, v3, v4; pa_x_isa_level), at the lengths 0 to 70 and around every width and node size, the
   rows aligned and off by one to seven elements, with strides where a kernel takes them:
   - element-wise REAL and INT: the same bits where the kernel takes the row, and it takes it exactly where every result
     is finite (REAL) or no operation leaves the integers (INT);
   - the sum of REAL: the bits of the library's tree (a recursion here: of n elements the first (n + 1) / 2 on the left),
     taken exactly where the sum is finite; and the rows are made so that they tell that tree from its neighbours (the
     other halving, the sum from left to right, the sum of eight lanes): for each neighbour, at most lengths of 9 and
     more the kernel's bits differ from it (X89: a test of "not a bit changes" proves nothing with rows whose bits do
     not depend on what must not change; counted here, and a count too low is a failure of the test);
   - the sum of INT: the exact sum, taken exactly where no addition of the tree leaves the integers;
   - the searches and the count of one character;
   - (X269b) the report of PA68_VEC_VERBOSE=1: this program run again for every entry, its only kernel calls one call of
     that entry, or one from each of 32 threads that are let go at one moment; the report must have every one of them.
   simd_test        one line a finding, then "simd: N failures" (status 1 with any)
   simd_test --only ENTRY THREADS        the calls of such a run */
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
int pa_x_isa_level(void);
int pa_x_vec_real_op(int level, int op, const double *a, const double *b, double s, double *r, size_t n);
int pa_x_vec_int_op(int level, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
int pa_x_vec_convert(int level, int op, const void *a, void *r, size_t n);
int pa_x_vec_real_op_c(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n);
int pa_x_vec_int_op_c(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
double pa_x_vec_sum_real_c(int level, int checks, const double *x, int64_t st, size_t n, int *ok);
int64_t pa_x_vec_sum_int_c(int level, int checks, const int64_t *x, int64_t st, size_t n, int *ok);
int64_t pa_x_vec_real_op_d(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n);
int64_t pa_x_vec_int_op_d(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
int64_t pa_x_vec_convert_d(int level, int op, const double *a, int64_t *r, size_t n);
double pa_x_vec_sum_real(int level, const double *x, int64_t st, size_t n, int *ok);
int64_t pa_x_vec_sum_int(int level, const int64_t *x, int64_t st, size_t n, int *ok);
int64_t pa_x_vec_find_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
int64_t pa_x_vec_find_last_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
int64_t pa_x_vec_count_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
void pa_x_vec_declined(void);

static int failures, checks;
static void fail(const char *what, int level, size_t n, size_t off, const char *more) {
  if (failures < 40) printf("SIMD FAIL %s, form %d, %zu elements, %zu off: %s\n", what, level, n, off, more);
  failures++;
}
static uint64_t seed = 0x2545F4914F6CDD1Dull;
static uint64_t next(void) { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; return seed; }
static uint64_t bits(double x) { uint64_t u; memcpy(&u, &x, 8); return u; }
static int is_finite(double x) { return (bits(x) & 0x7ff0000000000000ull) != 0x7ff0000000000000ull; }

/* reals of unlike magnitude (they tell trees apart), with signed zeros, subnormals, and now and then the given rare one */
static double a_real(int kind) {
  uint64_t r = next();
  switch (r % 11) {
    case 0: return 9007199254740992.0;            /* 2^53 */
    case 1: return -9007199254740992.0;
    case 2: return 1.0;
    case 3: return -0.0;
    case 4: return 0.0;
    case 5: return ldexp(1.0, -30);
    case 6: return 4.9e-324 * (double)(r >> 60);  /* subnormal */
    case 7: return (double)(int64_t)(r >> 11) * 1e-300;
    case 8: return kind == 1 ? 1e308 : 3.0;        /* products that overflow */
    case 9: return kind == 2 ? 0.0 : -1.5;         /* divisors that are zero */
    default: return ((double)(r >> 11) / 9007199254740992.0 - 0.5) * 1e6;
  }
}
/* the reals of a sum: ones, fractions of 52 bits and, one in eight, plus or minus 2^53, whose additions round away the
   lowest bit in a way that depends on how the elements are grouped (the upper bits of the generator decide) */
static double a_summand(void) {
  uint64_t r = next(); unsigned k = (unsigned)(r >> 61);
  return k == 0 ? ((r >> 60) & 1 ? 9007199254740992.0 : -9007199254740992.0) : k <= 3 ? 1.0 : (double)(r >> 12) / 4503599627370496.0;
}
static double tree(const double *x, int64_t st, size_t n) {   /* the library's tree */
  if (n == 1) return x[0];
  size_t left = (n + 1) / 2;
  return tree(x, st, left) + tree(x + (int64_t)left * st, st, n - left);
}
static double tree_floor(const double *x, size_t n) { if (n == 1) return x[0]; size_t left = n / 2; return tree_floor(x, left) + tree_floor(x + left, n - left); }
static double ltor(const double *x, size_t n) { double s = x[0]; for (size_t i = 1; i < n; i++) s += x[i]; return s; }
static double lanes8(const double *x, size_t n) { double l[8] = {0}; for (size_t i = 0; i < n; i++) l[i % 8] += x[i]; return ((l[0] + l[1]) + (l[2] + l[3])) + ((l[4] + l[5]) + (l[6] + l[7])); }
static int itree(const int64_t *x, int64_t st, size_t n, int64_t *v) {   /* 1 where an addition leaves the integers */
  if (n == 1) { *v = x[0]; return 0; }
  size_t left = (n + 1) / 2; int64_t a, b; int bad = itree(x, st, left, &a) | itree(x + (int64_t)left * st, st, n - left, &b);
  return bad | __builtin_add_overflow(a, b, v);
}
static double real_ref(int op, double a, double b, double s) {
  switch (op) { case 1: return a + b; case 2: return a - b; case 3: return a * b; case 4: return a / b; case 5: return a + s;
                case 6: return a - s; case 7: return s - a; case 8: return a * s; case 9: return a / s; case 11: return -a; default: return fabs(a); }
}
static int int_ref(int op, int64_t a, int64_t b, int64_t s, int64_t *z) {
  switch (op) { case 1: return __builtin_add_overflow(a, b, z); case 2: return __builtin_sub_overflow(a, b, z); case 3: return __builtin_mul_overflow(a, b, z);
                case 5: return __builtin_add_overflow(a, s, z); case 6: return __builtin_sub_overflow(a, s, z); case 7: return __builtin_sub_overflow(s, a, z);
                case 8: return __builtin_mul_overflow(a, s, z); case 11: return __builtin_sub_overflow((int64_t)0, a, z);
                default: if (a == INT64_MIN) { *z = a; return 1; } *z = a < 0 ? -a : a; return 0; }
}
static const size_t lengths[] = { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30,
  31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64,
  65, 66, 67, 68, 69, 70, 100, 127, 128, 129, 255, 256, 257, 511, 512, 513, 1000, 1023, 1024, 1025, 1026, 2047, 2048, 2049, 4095, 4096,
  4097, 8191, 8192, 8193, 16383, 16384, 16385, 65537, 1048577 };
#define NL (sizeof lengths / sizeof lengths[0])
enum { MAXN = 1048577 + 64 };
static double ra[MAXN * 3], rb[MAXN], rr[MAXN], rz[MAXN];
static int64_t ia[MAXN * 3], ib[MAXN], ir[MAXN];
static uint32_t cs[MAXN * 2];

static void elementwise(int level) {
  static const int rops[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12 }, iops[] = { 1, 2, 3, 5, 6, 7, 8, 11, 12 };
  for (size_t li = 0; li < NL; li++) {
    size_t n = lengths[li]; if (n > 70000) continue;
    for (size_t off = 0; off < 8; off++) for (int kind = 0; kind < 3; kind++) {
      for (size_t i = 0; i < n + 8; i++) { ra[i] = a_real(kind); rb[i] = a_real(kind); }
      double s = a_real(kind);
      for (unsigned k = 0; k < sizeof rops / sizeof rops[0]; k++) {
        int op = rops[k]; double *out = rr + off; memset(rr, 0, (n + 8) * 8);
        int ok = pa_x_vec_real_op(level, op, ra + off, rb + (off + 3) % 8, s, out, n), want = 1;
        checks++;
        for (size_t i = 0; i < n; i++) { double z = real_ref(op, ra[off + i], rb[(off + 3) % 8 + i], s); if (!is_finite(z)) want = 0; rz[i] = z; }
        if (ok != want) { char m[80]; snprintf(m, sizeof m, "op %d: taken %d, every result finite %d", op, ok, want); fail("real", level, n, off, m); continue; }
        if (ok) for (size_t i = 0; i < n; i++) if (bits(out[i]) != bits(rz[i])) { char m[120]; snprintf(m, sizeof m, "op %d: element %zu is %a, not %a", op, i, out[i], rz[i]); fail("real", level, n, off, m); break; }
      }
      for (size_t i = 0; i < n + 8; i++) {
        uint64_t r = next();
        ia[i] = r % 7 == 0 ? (int64_t)r : r % 7 == 1 ? INT64_MIN + (int64_t)(r >> 60) : r % 7 == 2 ? INT64_MAX - (int64_t)(r >> 60) : (int64_t)(r >> 33) - (1ll << 30);
        if (kind == 0) ia[i] = (int64_t)(r >> 40) - (1ll << 23);   /* small: nothing leaves the integers */
        ib[i] = kind == 0 ? (int64_t)(next() >> 40) - (1ll << 23) : (int64_t)next();
      }
      int64_t is = kind == 0 ? 12345 : (int64_t)next();
      for (unsigned k = 0; k < sizeof iops / sizeof iops[0]; k++) {
        int op = iops[k]; int64_t *out = ir + off;
        int ok = pa_x_vec_int_op(level, op, ia + off, ib + (off + 5) % 8, is, out, n), want = 1;
        checks++;
        for (size_t i = 0; i < n; i++) { int64_t z; if (int_ref(op, ia[off + i], ib[(off + 5) % 8 + i], is, &z)) want = 0; }
        if (ok != want) { char m[80]; snprintf(m, sizeof m, "op %d: taken %d, no overflow %d", op, ok, want); fail("int", level, n, off, m); continue; }
        if (ok) for (size_t i = 0; i < n; i++) { int64_t z; int_ref(op, ia[off + i], ib[(off + 5) % 8 + i], is, &z); if (out[i] != z) { char m[80]; snprintf(m, sizeof m, "op %d: element %zu", op, i); fail("int", level, n, off, m); break; } }
      }
    }
  }
}
/* (X89) the rows of the told test: whole numbers among which 2^53 stands at a period (2^53 + 1 rounds to 2^53, so what
   the tree adds to a 2^53 first decides the bits), and 53 random places; a kind of row "tells" a wrong tree at a length
   where its sum's bits differ from the right tree's.  A wrong tree is "reached" at a length where its shape differs
   from the right one's (a hash of the shapes); reached and told by no kind of row is a gap of the test */
enum { KINDS = 9, DRAWN = 96 };   /* the fixed kinds, and at most so many drawn rows more for a length where a wrong tree is not told yet */
static double told_element(int kind, size_t n, size_t i) {
  const double big = 9007199254740992.0;
  switch (kind) {
    case 0: return i % 4 == 0 ? big : 1.0;
    case 1: return i % 3 == 2 ? big + 2.0 : (i % 2 ? 3.0 : 1.0);
    case 2: return i % 4 == 1 ? big : 1.0;
    case 3: return i % 5 == 0 ? big : 1.0;
    case 4: return i % 6 == 0 ? big : (double)(1 + i % 3);
    case 5: return i % 4 == 3 ? big : 1.0;
    case 6: return i % 3 == 1 ? big + 2.0 : (i % 2 ? 3.0 : 1.0);
    case 7: return i + 8 < n ? 0.0 : ((i - (n - 8)) % 4 == 0 ? big : 1.0);
    case 8: { uint64_t a = next() >> 11; return (double)a; }   /* 53 random places */
    default: {   /* drawn: 2^53 or 2^53 + 2 at a density the kind's number gives, small whole numbers between */
      uint64_t r = next(); unsigned d = 2 + (unsigned)(kind % 5);
      return (r >> 32) % d == 0 ? big + 2.0 * (double)((r >> 62) & 1) : (double)(1 + (r >> 60) % 3);
    }
  }
}
static uint64_t mix(uint64_t a, uint64_t b) { uint64_t h = a * 0x9E3779B97F4A7C15ull ^ (b + 0x632BE59BD9B4E019ull + (a << 6) + (a >> 2)); return h ^ (h >> 29); }
static uint64_t shape(size_t lo, size_t n, int floor_half) { if (n == 1) return lo + 1; size_t left = floor_half ? n / 2 : (n + 1) / 2; return mix(shape(lo, left, floor_half), shape(lo + left, n - left, floor_half)); }
static uint64_t shape_ltor(size_t n) { uint64_t h = 1; for (size_t i = 1; i < n; i++) h = mix(h, i + 1); return h; }
static uint64_t shape_lanes(size_t n) {
  uint64_t l[8]; int have[8] = {0};
  for (size_t i = 0; i < n; i++) { if (have[i % 8]) l[i % 8] = mix(l[i % 8], i + 1); else { l[i % 8] = i + 1; have[i % 8] = 1; } }
  return mix(mix(mix(l[0], l[1]), mix(l[2], l[3])), mix(mix(l[4], l[5]), mix(l[6], l[7])));
}
static void told(int level) {
  static const size_t extra[] = { 1000, 1023, 1024, 1025, 2049, 4097, 16385 };
  size_t reached[3] = {0}, gaps[3] = {0}; const char *names[3] = { "the other halving", "left to right", "eight lanes" };
  for (size_t li = 0; li < 300 + sizeof extra / sizeof extra[0]; li++) {
    size_t n = li < 300 ? li + 2 : extra[li - 300];
    uint64_t right = shape(0, n, 0), wrong[3] = { shape(0, n, 1), shape_ltor(n), n >= 8 ? shape_lanes(n) : right };
    int is_told[3] = {0};
    for (int kind = 0; kind < KINDS + DRAWN; kind++) {
      if (kind >= KINDS && (is_told[0] || wrong[0] == right) && (is_told[1] || wrong[1] == right) && (is_told[2] || wrong[2] == right)) break;
      for (size_t i = 0; i < n; i++) ra[i] = told_element(kind, n, i);
      int ok; double v = pa_x_vec_sum_real(level, ra, 1, n, &ok), want = tree(ra, 1, n);
      checks++;
      if (!ok || bits(v) != bits(want)) { fail("sum real (a told row)", level, n, 0, "not the tree's bits"); continue; }
      if (bits(want) != bits(tree_floor(ra, n))) is_told[0] = 1;
      if (bits(want) != bits(ltor(ra, n))) is_told[1] = 1;
      if (bits(want) != bits(lanes8(ra, n))) is_told[2] = 1;
    }
    for (int w = 0; w < 3; w++) if (wrong[w] != right) { reached[w]++; if (!is_told[w]) { gaps[w]++; if (gaps[w] <= 3) { char m[80]; snprintf(m, sizeof m, "%s is not told", names[w]); fail("a gap of the told rows", level, n, 0, m); } } }
  }
  printf("simd: form %d, the told rows: the other halving reached at %zu lengths, not told at %zu; left to right %zu, %zu; eight lanes %zu, %zu\n",
         level, reached[0], gaps[0], reached[1], gaps[1], reached[2], gaps[2]);
}
/* the conversions: WIDEN as C converts, ENTIER and ROUND (C's floor and round, D26) where the result is an integer */
static void conversions(int level) {
  for (size_t li = 0; li < NL; li++) {
    size_t n = lengths[li]; if (n > 70000) continue;
    /* the edges of the rounding: the reals next to a half, halves where the reals are a half apart, the largest real
       below 2^63 and 2^63 itself, zeros of both signs, a subnormal, the infinities */
    static const double edge[] = { 0.49999999999999994, -0.49999999999999994, 0.5, -0.5, 1.5, -1.5, 2.5, -2.5,
                                   4503599627370495.5, -4503599627370495.5, 4503599627370497.0, 9007199254740993.0,
                                   9223372036854774784.0, -9223372036854774784.0, 9223372036854775808.0, -0.0, 0.0,
                                   4.9406564584124654e-324, -4.9406564584124654e-324, INFINITY, -INFINITY };
    for (size_t off = 0; off < 8; off++) for (int kind = 0; kind < 4; kind++) {
      for (size_t i = 0; i < n + 8; i++) {
        uint64_t r = next(); ia[i] = kind == 2 ? (int64_t)r : (int64_t)(r >> 10) - (1ll << 53);
        ra[i] = kind == 0 ? ((double)(int64_t)(r >> 12) - 2251799813685248.0) / 4.0 + 0.5 * (double)((r >> 3) & 1)   /* halves: ties */
              : kind == 1 ? a_real(0) : kind == 2 ? ((r >> 61) == 0 ? 1e19 : (r >> 61) == 1 ? -9223372036854775808.0 : (r >> 61) == 2 ? NAN : -2.5)
              : edge[(r >> 32) % (sizeof edge / sizeof edge[0] - (n > 16 ? 0 : 2))];   /* (short rows of finite edges, so that some are taken whole) */
      }
      double *zr = rr + off; int64_t *zi = ir + off;
      checks++;
      pa_x_vec_convert(level, 1, ia + off, zr, n);
      for (size_t i = 0; i < n; i++) if (bits(zr[i]) != bits((double)ia[off + i])) { fail("widen", level, n, off, ""); break; }
      for (int op = 2; op <= 3; op++) {
        int ok = pa_x_vec_convert(level, op, ra + off, zi, n), want = 1;
        checks++;
        for (size_t i = 0; i < n; i++) { double f = op == 2 ? floor(ra[off + i]) : round(ra[off + i]); if (!(f >= -9223372036854775808.0 && f < 9223372036854775808.0)) want = 0; }
        if (ok != want) { char m[60]; snprintf(m, sizeof m, "op %d: taken %d, every result an integer %d", op, ok, want); fail("convert", level, n, off, m); continue; }
        if (ok) for (size_t i = 0; i < n; i++) { int64_t w = (int64_t)(op == 2 ? floor(ra[off + i]) : round(ra[off + i])); if (zi[i] != w) { fail("convert", level, n, off, op == 2 ? "ENTIER" : "ROUND"); break; } }
      }
    }
  }
}
static void sums(int level) {
  for (size_t li = 0; li < NL; li++) {
    size_t n = lengths[li]; if (n == 0) continue;
    for (int64_t st = 1; st <= 3; st++) for (size_t off = 0; off < (st == 1 ? 8u : 2u); off++) for (int kind = 0; kind < 3; kind++) {
      if (n * (size_t)st + 8 > MAXN * 3) continue;
      for (size_t i = 0; i < n * (size_t)st + 8; i++) ra[i] = kind == 2 ? ((next() >> 32) % 997 == 0 ? INFINITY : a_real(0)) : kind == 1 ? ((next() >> 62) ? 1e308 : -1e308) : a_summand();
      int ok; double v = pa_x_vec_sum_real(level, ra + off, st, n, &ok), want = tree(ra + off, st, n);
      checks++;
      if (ok != is_finite(want) && !(n > 4194304)) { char m[80]; snprintf(m, sizeof m, "stride %lld: taken %d, the sum %a", (long long)st, ok, want); fail("sum real", level, n, off, m); continue; }
      if (ok && bits(v) != bits(want)) { char m[120]; snprintf(m, sizeof m, "stride %lld: %a, not the tree's %a", (long long)st, v, want); fail("sum real", level, n, off, m); }
      for (size_t i = 0; i < n * (size_t)st + 8; i++) {
        uint64_t r = next();
        ia[i] = kind == 0 ? (int64_t)(r >> 20) - (1ll << 43) : kind == 1 ? (int64_t)r : (r % 5 ? (int64_t)(r >> 4) : INT64_MIN / 2);
      }
      int64_t want_i; int bad = itree(ia + off, st, n, &want_i); int64_t vi = pa_x_vec_sum_int(level, ia + off, st, n, &ok);
      checks++;
      if (ok == bad) { char m[80]; snprintf(m, sizeof m, "stride %lld: taken %d, the tree leaves the integers %d", (long long)st, ok, bad); fail("sum int", level, n, off, m); continue; }
      if (ok && vi != want_i) { char m[80]; snprintf(m, sizeof m, "stride %lld: not the exact sum", (long long)st); fail("sum int", level, n, off, m); }
    }
  }
  told(level);
}
/* sums of ragged lengths one after the other on one thread, as a program sums the rows of a ragged matrix: lengths in
   turn that need bottoms of two sizes, so that the bottoms a thread keeps are found and made in every order (the
   fixed lengths above sum one length many times over, which keeps both bottoms found; the review of X170, F1) */
static void ragged(int level) {
  static const size_t seq[] = { 600, 700, 800, 900, 1201, 1201, 600, 1500, 1025, 2049, 3000, 2001 };
  for (size_t i = 0; i < 16384 + 8; i++) ra[i] = a_summand();
  for (int round = 0; round < 3; round++) {
    for (size_t k = 0; k < 4000 + sizeof seq / sizeof seq[0]; k++) {
      size_t n = k < sizeof seq / sizeof seq[0] ? seq[k] : round == 0 ? 32 + (size_t)(next() % (16384 - 31))
                 : round == 1 ? 1024 + (size_t)(next() % 77) : 1 + (size_t)(next() % 3000);
      int ok; double v = pa_x_vec_sum_real(level, ra, 1, n, &ok), want = tree(ra, 1, n);
      checks++;
      if (!ok || bits(v) != bits(want)) { char m[120]; snprintf(m, sizeof m, "ragged round %d, sum %zu: %a, not the tree's %a", round, k, v, want); fail("sum real", level, n, 0, m); }
    }
  }
}
/* the program's check set (the review of X170, F7): with a check off, a wrapped integer and an infinity are taken (the
   loop's own results, bit for bit); a NaN and, with the check on, both are declined */
static void checks_off(int level) {
  static const size_t ns[] = { 1, 7, 8, 9, 31, 64, 100, 1000, 4097 };
  for (size_t li = 0; li < sizeof ns / sizeof ns[0]; li++) {
    size_t n = ns[li];
    for (int kind = 0; kind < 3; kind++) {   /* 0 one infinity, 1 every element infinite, 2 a NaN (inf - inf) */
      for (size_t i = 0; i < n; i++) { ra[i] = a_summand(); rb[i] = a_summand(); }
      size_t at = n / 2; ra[at] = kind == 2 ? INFINITY : 1e308; rb[at] = kind == 2 ? -INFINITY : 1e308;
      if (kind == 1) for (size_t i = 0; i < n; i++) { ra[i] = 1e308; rb[i] = 1e308; }
      for (int chk = 0; chk <= 6; chk += 2) {
        int want = !(chk & 4) && kind != 2;
        int k = pa_x_vec_real_op_c(level, chk, 1, ra, rb, 0.0, rr, n); checks++;
        if (k != want) { char m[80]; snprintf(m, sizeof m, "checks %d kind %d: taken %d", chk, kind, k); fail("real rows, checks", level, n, 0, m); }
        else if (k) for (size_t i = 0; i < n; i++) if (bits(rr[i]) != bits(ra[i] + rb[i])) { fail("real rows, checks: a value", level, n, 0, ""); break; }
        int ok; double v = pa_x_vec_sum_real_c(level, chk, ra, 1, n, &ok), w = tree(ra, 1, n);
        int swant = (chk & 4) ? is_finite(w) : w == w;
        if (ok != swant || (ok && bits(v) != bits(w))) { char m[80]; snprintf(m, sizeof m, "checks %d kind %d: taken %d", chk, kind, ok); fail("sum real, checks", level, n, 0, m); }
      }
      for (size_t i = 0; i < n; i++) { ia[i] = kind == 0 ? (int64_t)(next() >> 2) : INT64_MAX - (int64_t)(next() % 100); ib[i] = (int64_t)(next() >> 3); }
      for (int chk = 0; chk <= 6; chk += 2)
        for (int op = 1; op <= 3; op++) {
          int64_t z; int over = 0; for (size_t i = 0; i < n; i++) over |= int_ref(op, ia[i], ib[i], 0, &z);
          int k = pa_x_vec_int_op_c(level, chk, op, ia, ib, 0, ir, n), want = !(chk & 2) || !over; checks++;
          if (k != want) { char m[80]; snprintf(m, sizeof m, "op %d checks %d: taken %d, overflow %d", op, chk, k, over); fail("int rows, checks", level, n, 0, m); }
          else if (k) for (size_t i = 0; i < n; i++) { int_ref(op, ia[i], ib[i], 0, &z); if (ir[i] != z) { fail("int rows, checks: a value", level, n, 0, ""); break; } }
          int ok; int64_t v = pa_x_vec_sum_int_c(level, chk, ia, 1, n, &ok), sum = 0; for (size_t i = 0; i < n; i++) sum = (int64_t)((uint64_t)sum + (uint64_t)ia[i]);
          int64_t tv; int bad = itree(ia, 1, n, &tv);
          if (ok != (!(chk & 2) || !bad) || (ok && v != sum)) { char m[80]; snprintf(m, sizeof m, "checks %d: taken %d", chk, ok); fail("sum int, checks", level, n, 0, m); }
        }
    }
  }
}
/* the element-wise entries stop at the first chunk (4096 elements) the loop must do, and say how far they went: the
   elements before are the loop's (the review of X170, F7) */
static void chunks(int level) {
  static const size_t ns[] = { 1, 100, 4095, 4096, 4097, 10000, 20000 };
  for (size_t li = 0; li < sizeof ns / sizeof ns[0]; li++) {
    size_t n = ns[li];
    for (int where = 0; where < 4; where++) {   /* the bad element: none, the first, in the middle, the last */
      size_t bad = where == 0 ? n : where == 1 ? 0 : where == 2 ? n / 2 + n / 7 : n - 1;
      size_t want = bad >= n ? n : bad / 4096 * 4096;
      for (size_t i = 0; i < n; i++) { ra[i] = a_summand(); rb[i] = a_summand(); ia[i] = (int64_t)(next() >> 3); ib[i] = (int64_t)(next() >> 3); }
      if (bad < n) { ra[bad] = INFINITY; rb[bad] = -INFINITY; ia[bad] = INT64_MAX; ib[bad] = 1; }
      checks += 4;
      int64_t d = pa_x_vec_real_op_d(level, 0, 1, ra, rb, 0.0, rr, n);   /* inf - inf: a NaN, declined under any check set */
      if (d != (int64_t)want) { char m[80]; snprintf(m, sizeof m, "real: done %lld, not %zu", (long long)d, want); fail("chunks", level, n, 0, m); }
      for (int64_t i = 0; i < d; i++) if (bits(rr[i]) != bits(ra[i] + rb[i])) { fail("chunks: a real done", level, n, 0, ""); break; }
      d = pa_x_vec_int_op_d(level, 2, 1, ia, ib, 0, ir, n);
      if (d != (int64_t)want) { char m[80]; snprintf(m, sizeof m, "int: done %lld, not %zu", (long long)d, want); fail("chunks", level, n, 0, m); }
      for (int64_t i = 0; i < d; i++) if (ir[i] != ia[i] + ib[i]) { fail("chunks: an integer done", level, n, 0, ""); break; }
      if (pa_x_vec_int_op_d(level, 0, 1, ia, ib, 0, ir, n) != (int64_t)n) fail("chunks: a wrapped sum not taken", level, n, 0, "");
      for (size_t i = 0; i < n; i++) ra[i] = (double)(next() % 1000) / 4.0;
      if (bad < n) ra[bad] = 1e300;
      d = pa_x_vec_convert_d(level, 3, ra, ir, n);
      if (d != (int64_t)want) { char m[80]; snprintf(m, sizeof m, "round: done %lld, not %zu", (long long)d, want); fail("chunks", level, n, 0, m); }
      for (int64_t i = 0; i < d; i++) if (ir[i] != (int64_t)round(ra[i])) { fail("chunks: a rounding done", level, n, 0, ""); break; }
    }
  }
}
static void chars(int level) {
  for (size_t li = 0; li < NL; li++) {
    size_t n = lengths[li];
    for (int64_t st = 1; st <= 2; st++) for (size_t off = 0; off < (st == 1 ? 8u : 2u); off++) for (int dense = 0; dense < 3; dense++) {
      if (n * (size_t)st + 8 > MAXN * 2) continue;
      for (size_t i = 0; i < n * (size_t)st + 8; i++) cs[i] = dense == 0 ? 'a' + (uint32_t)(next() % 3) : dense == 1 ? (next() % 5000 == 0 ? 'b' : 'a') : 0x1F600 + (uint32_t)(next() % 2);
      uint32_t c = dense == 2 ? 0x1F601 : 'b';
      const uint32_t *s = cs + off; int64_t first = (int64_t)n, last = -1, count = 0;
      for (size_t k = 0; k < n; k++) if (s[(int64_t)k * st] == c) { if (first == (int64_t)n) first = (int64_t)k; last = (int64_t)k; count++; }
      checks += 3;
      if (pa_x_vec_find_char(level, s, st, n, c) != first) fail("find char", level, n, off, "");
      if (pa_x_vec_find_last_char(level, s, st, n, c) != last) fail("find last char", level, n, off, "");
      if (pa_x_vec_count_char(level, s, st, n, c) != count) fail("count char", level, n, off, "");
    }
  }
}
/* the entries, each with a call that its kernel takes (the last declines); every one is the first of a process below */
static const char *const entries[] = { "real_op", "int_op", "convert", "sum_real", "sum_int", "find_char", "find_last_char", "count_char", "real_op_c",
                                       "int_op_c", "sum_real_c", "sum_int_c", "real_op_d", "int_op_d", "int_op_d, wrapping", "convert_d", "declined" };
enum { ENTRIES = sizeof entries / sizeof entries[0], TOGETHER = 32 };
static void call_entry(int e) {
  double a[4] = { 1.5, 2.5, 3.5, 4.5 }, r[4]; int64_t k[4] = { 1, 2, 3, 4 }, z[4]; uint32_t s[4] = { 'a', 'b', 'c', 'a' }; int ok;
  switch (e) {
    case 0: pa_x_vec_real_op(-1, 1, a, a, 0.0, r, 4); break;
    case 1: pa_x_vec_int_op(-1, 1, k, k, 0, z, 4); break;
    case 2: pa_x_vec_convert(-1, 1, k, r, 4); break;
    case 3: pa_x_vec_sum_real(-1, a, 1, 4, &ok); break;
    case 4: pa_x_vec_sum_int(-1, k, 1, 4, &ok); break;
    case 5: pa_x_vec_find_char(-1, s, 1, 4, 'c'); break;
    case 6: pa_x_vec_find_last_char(-1, s, 1, 4, 'a'); break;
    case 7: pa_x_vec_count_char(-1, s, 1, 4, 'a'); break;
    case 8: pa_x_vec_real_op_c(-1, 6, 1, a, a, 0.0, r, 4); break;
    case 9: pa_x_vec_int_op_c(-1, 6, 1, k, k, 0, z, 4); break;
    case 10: pa_x_vec_sum_real_c(-1, 6, a, 1, 4, &ok); break;
    case 11: pa_x_vec_sum_int_c(-1, 6, k, 1, 4, &ok); break;
    case 12: pa_x_vec_real_op_d(-1, 6, 1, a, a, 0.0, r, 4); break;
    case 13: pa_x_vec_int_op_d(-1, 6, 1, k, k, 0, z, 4); break;
    case 14: pa_x_vec_int_op_d(-1, 0, 1, k, k, 0, z, 4); break;
    case 15: pa_x_vec_convert_d(-1, 3, a, z, 4); break;
    default: pa_x_vec_declined();
  }
}
static atomic_int arrived, go;
static void *one_caller(void *e) { atomic_fetch_add(&arrived, 1); while (!atomic_load(&go)) ; call_entry((int)(intptr_t)e); return NULL; }
static int only(int e, int threads) {
  if (threads <= 1) { call_entry(e); return 0; }
  pthread_t t[TOGETHER];
  for (int i = 0; i < threads; i++) if (pthread_create(&t[i], NULL, one_caller, (void *)(intptr_t)e)) { fputs("no thread\n", stderr); _exit(3); }
  while (atomic_load(&arrived) < threads) usleep(50);
  atomic_store(&go, 1);
  for (int i = 0; i < threads; i++) pthread_join(t[i], NULL);
  return 0;
}
static void reported(const char *self, int e, int threads) {
  int p[2]; char said[400], want[100], entry[12], many[12]; size_t n = 0; ssize_t k; int st = -1;
  if (pipe(p)) { perror("pipe"); exit(2); }
  snprintf(entry, sizeof entry, "%d", e); snprintf(many, sizeof many, "%d", threads);
  fflush(stdout);
  pid_t child = fork();
  if (child == 0) { dup2(p[1], 2); close(p[0]); close(p[1]); setenv("PA68_VEC_VERBOSE", "1", 1); execl(self, self, "--only", entry, many, (char *)NULL); _exit(4); }
  close(p[1]);
  while (n + 1 < sizeof said && (k = read(p[0], said + n, sizeof said - 1 - n)) > 0) n += (size_t)k;
  said[n] = 0; close(p[0]); waitpid(child, &st, 0); checks++;
  snprintf(want, sizeof want, "): %d taken, %d declined\n", e == ENTRIES - 1 ? 0 : threads, e == ENTRIES - 1 ? threads : 0);
  int fits = st == 0 && strstr(said, want) != NULL;
  if (n > 0 && said[n - 1] == '\n') said[n - 1] = 0;
  if (!fits) { char m[520]; snprintf(m, sizeof m, "%d calls at once, the first of the process: status %d, %s", threads, st, *said ? said : "no report"); fail(entries[e], -1, 4, 0, m); }
}
int main(int argc, char **argv) {
  if (argc == 4 && !strcmp(argv[1], "--only")) return only(atoi(argv[2]), atoi(argv[3]));
  int top = pa_x_isa_level(), forms = top >= 3 ? 3 : top == 2 ? 2 : 1;
  printf("simd: the processor's level %d, forms 0 to %d tried\n", top, forms - 1);
  for (int level = 0; level < forms; level++) { elementwise(level); conversions(level); sums(level); ragged(level); checks_off(level); chunks(level); chars(level); }
  /* the form the processor's level chooses (-1) is one of them */
  int ok; double x[3] = { 1.0, 2.0, 4.0 }; if (pa_x_vec_sum_real(-1, x, 1, 3, &ok) != 7.0 || !ok) fail("the chosen form", -1, 3, 0, "");
  for (int e = 0; e < ENTRIES; e++) { reported("/proc/self/exe", e, 1); for (int round = 0; round < 8; round++) reported("/proc/self/exe", e, TOGETHER); }
  printf("simd: %d checks, %d failures\n", checks, failures);
  return failures != 0;
}
