/* pa68simd.c - the runtime's vector kernels (X170c, V2 of 0.4.0; plan/vec/concept.md 7.1 to 7.4; doc/libraries.md).

   Whole-row work of the library done in C over the C compiler's vector types: the tree of PARALLEL's sum_real and
   sum_int, the element-wise operations of ROWS on REAL and INT rows and its conversions (WIDEN, ENTIER, ROUND), the
   searches and counts of one character of TEXTS.
   Each kernel is written once and instantiated in three forms: the baseline (`base`: SSE2), AVX2 (`v3`, the attribute
   arch=x86-64-v3) and AVX-512 (`v4`, arch=x86-64-v4).  The object is compiled for the baseline in every build (the
   Makefile): the C compiler takes the intrinsics of a lower level into a function of a higher one, never the other way
   round, so the forms below the build's level could not be compiled in a unit of the build's level.  The form is chosen once a process by
   pa_x_isa_level (rt/c/pa68platform.c: cpuid and XCR0, lowered by PA68_ISA): 3 takes v4, 2 v3, below that base.

   What they promise (the contract of X170): not a bit of a result changes against the library's own loops.
   - An element-wise IEEE operation gives the same bits in every lane width; no fused multiply-add is formed (the
     runtime is compiled with -ffp-contract=off and every operation here is written separately); nothing sets
     flush-to-zero.  A scalar operand is broadcast exactly (lane by lane, never as s + 0, which turns -0 into +0).
   - A sum of REAL is the library's tree (doc/libraries.md: of n elements the first (n + 1) / 2 on the left), never a
     sum across lanes in the order of the lanes: the nodes of depth D - 1 of a tree of n elements (2^(D-1) < n <= 2^D)
     hold one or two elements, node t two where the reverse of t's D - 1 bits is below n - 2^(D-1), and above them the
     tree is complete; so the kernel adds the pairs of the bottom and then adjacent pairs level by level, eight or
     four or two at a time, left operand left.  A sum of INT is the same sum whatever its order where no addition of
     the tree leaves the integers: when every element is small enough that no partial sum can (n times the largest
     magnitude is an integer), the lanes are added in any order; otherwise the tree is followed with every addition
     checked.
   - What the library's loop would fail on, the kernel declines (its caller then runs that loop, which fails or not
     as the check set says, at its element): a REAL result that is not finite (an infinity or a NaN: also its payload
     is then the scalar loop's), an INT addition, subtraction, multiplication, negation or absolute value that leaves
     the integers.  A declined call has written nothing the caller keeps.
   - The searches yield indices and counts, which do not depend on how a row is read.

   No kernel calls compiled code, polls, parks or takes a lock; the forms clear the upper halves of the vector
   registers before they return (the attribute's vzeroupper; tests/tools/upper-check.py reads the object), and the
   object holds instructions beyond the baseline in the v3 and v4 forms only (tests/tools/baseline-check.py: the
   functions pa_vec_..._v3 and pa_vec_..._v4, named in BASELINE_RULES).  tests/native/simd_test.c holds every form against plain loops
   written there. */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <x86intrin.h>
/* (the copies inside the forms are the compiler's own, __builtin_memcpy: the C library's fortified memcpy is an
   inline function of the unit's level, which a form of a lower level, AVX2 in a build for x86-64-v4, may not take in) */

int pa_x_isa_level(void);

#define V3 __attribute__((target("arch=x86-64-v3")))
#define V4 __attribute__((target("arch=x86-64-v4")))
#define BASE

/* ---------------------------------------------------------------- the forms of one kernel, as a template ---- */
/* FORMS(T) instantiates the template T (SUFFIX, ATTRIBUTE, VECTOR BYTES) in the three forms */
#define FORMS(T) T(base, BASE, 16) T(v3, V3, 32) T(v4, V4, 64)

#define EXP_BITS 0x7ff0000000000000ull

/* ---------------------------------------------------------------- element-wise REAL ---- */
/* op: 1 a + b, 2 a - b, 3 a * b, 4 a / b (rows); 5 a + s, 6 a - s, 7 s - a, 8 a * s, 9 a / s; 11 - a, 12 ABS a.
   a and b have unit stride; r is a fresh row of n elements.  Yields 1 where every result is finite, else 0. */
#define REAL_OP(SUF, ATTR, VB)                                                                                         \
ATTR static int pa_vec_real_op_##SUF(int op, const double *a, const double *b, double s, double *r, size_t n) {        \
  typedef double V __attribute__((vector_size(VB), aligned(8)));                                                       \
  typedef uint64_t U __attribute__((vector_size(VB), aligned(8)));                                                     \
  enum { L = VB / 8 };                                                                                                 \
  U bad = {0}, ex; V sv; uint64_t badl = 0;                                                                            \
  for (int k = 0; k < L; k++) { sv[k] = s; ex[k] = EXP_BITS; }                                                         \
  size_t i = 0;                                                                                                        \
  /* the elements before the first boundary of the vector width in the result, one by one (concept 7.3) */          \
  while (i < n && ((uintptr_t)(r + i) % VB) != 0) {                                                                    \
    double z = op == 1 ? a[i] + b[i] : op == 2 ? a[i] - b[i] : op == 3 ? a[i] * b[i] : op == 4 ? a[i] / b[i]           \
             : op == 5 ? a[i] + s : op == 6 ? a[i] - s : op == 7 ? s - a[i] : op == 8 ? a[i] * s : op == 9 ? a[i] / s \
             : op == 11 ? -a[i] : __builtin_fabs(a[i]);                                                                 \
    uint64_t e; __builtin_memcpy(&e, &z, 8); badl |= (e & EXP_BITS) == EXP_BITS; r[i++] = z;                                     \
  }                                                                                                                    \
  switch (op) {                                                                                                        \
  case 1: for (; i + L <= n; i += L) { V z = *(const V *)(a + i) + *(const V *)(b + i); bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 2: for (; i + L <= n; i += L) { V z = *(const V *)(a + i) - *(const V *)(b + i); bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 3: for (; i + L <= n; i += L) { V z = *(const V *)(a + i) * *(const V *)(b + i); bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 4: for (; i + L <= n; i += L) { V z = *(const V *)(a + i) / *(const V *)(b + i); bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 5: for (; i + L <= n; i += L) { V z = *(const V *)(a + i) + sv; bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 6: for (; i + L <= n; i += L) { V z = *(const V *)(a + i) - sv; bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 7: for (; i + L <= n; i += L) { V z = sv - *(const V *)(a + i); bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 8: for (; i + L <= n; i += L) { V z = *(const V *)(a + i) * sv; bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 9: for (; i + L <= n; i += L) { V z = *(const V *)(a + i) / sv; bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 11: for (; i + L <= n; i += L) { V z = -*(const V *)(a + i); bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break; \
  case 12: for (; i + L <= n; i += L) { U m; for (int k = 0; k < L; k++) m[k] = ~(1ull << 63);                         \
             V z = (V)((U)*(const V *)(a + i) & m); bad |= ((U)z & ex) == ex; *(V *)(r + i) = z; } break;              \
  default: return 0;                                                                                                   \
  }                                                                                                                    \
  for (; i < n; i++) {                                                                                                 \
    double z = op == 1 ? a[i] + b[i] : op == 2 ? a[i] - b[i] : op == 3 ? a[i] * b[i] : op == 4 ? a[i] / b[i]           \
             : op == 5 ? a[i] + s : op == 6 ? a[i] - s : op == 7 ? s - a[i] : op == 8 ? a[i] * s : op == 9 ? a[i] / s \
             : op == 11 ? -a[i] : __builtin_fabs(a[i]);                                                                 \
    uint64_t e; __builtin_memcpy(&e, &z, 8); badl |= (e & EXP_BITS) == EXP_BITS; r[i] = z;                                       \
  }                                                                                                                    \
  for (int k = 0; k < L; k++) badl |= bad[k];                                                                          \
  return badl == 0;                                                                                                    \
}
FORMS(REAL_OP)

/* ---------------------------------------------------------------- element-wise INT ---- */
/* op: 1 a + b, 2 a - b, 3 a * b (rows); 5 a + s, 6 a - s, 7 s - a, 8 a * s; 11 - a, 12 ABS a.  Yields 1 where no
   operation left the integers, else 0 (the results are then the wrapped ones, which the caller does not keep). */
#define INT_OP(SUF, ATTR, VB)                                                                                          \
ATTR static int pa_vec_int_op_##SUF(int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n) {     \
  typedef uint64_t U __attribute__((vector_size(VB), aligned(8)));                                                     \
  typedef int64_t I __attribute__((vector_size(VB), aligned(8)));                                                      \
  enum { L = VB / 8 };                                                                                                 \
  const uint64_t *ua = (const uint64_t *)a, *ub = (const uint64_t *)b; uint64_t *ur = (uint64_t *)r, us = (uint64_t)s; \
  U ov = {0}, sv; uint64_t ovl = 0; size_t i = 0;                                                                      \
  for (int k = 0; k < L; k++) sv[k] = us;                                                                              \
  if (op == 3 || op == 8) {   /* a product that leaves the integers is found element by element */                     \
    for (; i < n; i++) { int64_t z; ovl |= (uint64_t)__builtin_mul_overflow(a[i], op == 3 ? b[i] : s, &z); r[i] = z; } \
    return ovl == 0;                                                                                                   \
  }                                                                                                                    \
  switch (op) {                                                                                                        \
  case 1: for (; i + L <= n; i += L) { U x = *(const U *)(ua + i), y = *(const U *)(ub + i), z = x + y; ov |= (x ^ z) & (y ^ z); *(U *)(ur + i) = z; } break; \
  case 2: for (; i + L <= n; i += L) { U x = *(const U *)(ua + i), y = *(const U *)(ub + i), z = x - y; ov |= (x ^ y) & (x ^ z); *(U *)(ur + i) = z; } break; \
  case 5: for (; i + L <= n; i += L) { U x = *(const U *)(ua + i), z = x + sv; ov |= (x ^ z) & (sv ^ z); *(U *)(ur + i) = z; } break; \
  case 6: for (; i + L <= n; i += L) { U x = *(const U *)(ua + i), z = x - sv; ov |= (x ^ sv) & (x ^ z); *(U *)(ur + i) = z; } break; \
  case 7: for (; i + L <= n; i += L) { U x = *(const U *)(ua + i), z = sv - x; ov |= (sv ^ x) & (sv ^ z); *(U *)(ur + i) = z; } break; \
  case 11: for (; i + L <= n; i += L) { U x = *(const U *)(ua + i), z = -x; ov |= x & z; *(U *)(ur + i) = z; } break;  \
  case 12: for (; i + L <= n; i += L) { I x = *(const I *)(a + i); U m = (U)(x >> 63), z = ((U)x ^ m) - m;             \
             ov |= z; *(U *)(ur + i) = z; } break;   /* the sign of |x| is set only for the least integer */           \
  default: return 0;                                                                                                   \
  }                                                                                                                    \
  for (; i < n; i++) {                                                                                                 \
    uint64_t x = ua[i], y = op <= 2 ? ub[i] : us, z;                                                                   \
    switch (op) {                                                                                                      \
    case 1: case 5: z = x + y; ovl |= (x ^ z) & (y ^ z); break;                                                        \
    case 2: case 6: z = x - y; ovl |= (x ^ y) & (x ^ z); break;                                                        \
    case 7: z = y - x; ovl |= (y ^ x) & (y ^ z); break;                                                                \
    case 11: z = -x; ovl |= x & z; break;                                                                              \
    default: { uint64_t m = (uint64_t)((int64_t)x >> 63); z = (x ^ m) - m; ovl |= z; }                                 \
    }                                                                                                                  \
    ur[i] = z;                                                                                                         \
  }                                                                                                                    \
  for (int k = 0; k < L; k++) ovl |= ov[k];                                                                            \
  return (ovl >> 63) == 0;                                                                                             \
}
FORMS(INT_OP)

/* ---------------------------------------------------------------- conversions ---- */
/* op 1 WIDEN (an integer to the real next to it, as the scalar conversion rounds), 2 ENTIER, 3 ROUND (halfway cases
   away from zero, D26, C's round, written so that the C compiler can vectorise it: the part behind the point,
   x - trunc (x), is exact, and the integer next to it away from zero is taken where it is a half or more); 2 and 3
   yield 0 where an element is not finite or its result is no integer, and convert only what is in range */
#define CONVERT(SUF, ATTR, VB)                                                                                         \
ATTR static int pa_vec_convert_##SUF(int op, const void *a, void *r, size_t n) {                                       \
  if (op == 1) { const int64_t *x = (const int64_t *)a; double *z = (double *)r; for (size_t i = 0; i < n; i++) z[i] = (double)x[i]; return 1; } \
  const double *x = (const double *)a; int64_t *z = (int64_t *)r; int bad = 0;                                         \
  if (op == 2)                                                                                                         \
    for (size_t i = 0; i < n; i++) {                                                                                   \
      double f = __builtin_floor(x[i]);                                                                                \
      int out = !(f >= -9223372036854775808.0 && f < 9223372036854775808.0); bad |= out; z[i] = (int64_t)(out ? 0.0 : f); \
    }                                                                                                                  \
  else                                                                                                                 \
    for (size_t i = 0; i < n; i++) {                                                                                   \
      double t = __builtin_trunc(x[i]), f = t + (__builtin_fabs(x[i] - t) >= 0.5 ? __builtin_copysign(1.0, x[i]) : 0.0); \
      int out = !(f >= -9223372036854775808.0 && f < 9223372036854775808.0); bad |= out; z[i] = (int64_t)(out ? 0.0 : f); \
    }                                                                                                                  \
  return !bad;                                                                                                         \
}
CONVERT(base, BASE, 16)
/* AVX2 rounds in vectors (vroundpd, the precision exception suppressed) and compares with the range there; it has no
   conversion of a real to a 64-bit integer, so what is in range is converted lane by lane (zeros elsewhere) */
V3 static int pa_vec_convert_v3(int op, const void *a, void *r, size_t n) {
  size_t i = 0;
  if (op == 1) { const int64_t *x = (const int64_t *)a; double *z = (double *)r; for (; i < n; i++) z[i] = (double)x[i]; return 1; }
  const double *x = (const double *)a; int64_t *z = (int64_t *)r; int bad = 0;
  const __m256d lo = _mm256_set1_pd(-9223372036854775808.0), hi = _mm256_set1_pd(9223372036854775808.0);
  const __m256d half = _mm256_set1_pd(0.5), one = _mm256_set1_pd(1.0), sign = _mm256_set1_pd(-0.0);
  for (; i + 4 <= n; i += 4) {
    __m256d v = _mm256_loadu_pd(x + i), f;
    if (op == 2) f = _mm256_round_pd(v, _MM_FROUND_TO_NEG_INF | _MM_FROUND_NO_EXC);
    else {
      __m256d tr = _mm256_round_pd(v, _MM_FROUND_TO_ZERO | _MM_FROUND_NO_EXC);
      __m256d frac = _mm256_andnot_pd(sign, _mm256_sub_pd(v, tr));
      __m256d away = _mm256_or_pd(_mm256_and_pd(v, sign), one);
      f = _mm256_add_pd(tr, _mm256_and_pd(_mm256_cmp_pd(frac, half, _CMP_GE_OQ), away));
    }
    __m256d in = _mm256_and_pd(_mm256_cmp_pd(f, lo, _CMP_GE_OQ), _mm256_cmp_pd(f, hi, _CMP_LT_OQ));
    bad |= _mm256_movemask_pd(in) != 0xf;
    double w[4]; _mm256_storeu_pd(w, _mm256_and_pd(in, f));
    for (int k = 0; k < 4; k++) z[i + k] = (int64_t)w[k];
  }
  for (; i < n; i++) {
    double f;
    if (op == 2) f = __builtin_floor(x[i]);
    else { double tr = __builtin_trunc(x[i]); f = tr + (__builtin_fabs(x[i] - tr) >= 0.5 ? __builtin_copysign(1.0, x[i]) : 0.0); }
    int out = !(f >= -9223372036854775808.0 && f < 9223372036854775808.0); bad |= out; z[i] = (int64_t)(out ? 0.0 : f);
  }
  return !bad;
}
/* AVX-512 has every step in vectors: the integer to the real (vcvtqq2pd), the rounding by vrndscalepd (with the
   precision exception suppressed, as the scalar form's roundsd), the comparison with the range, and the conversion of
   what is in range alone (a masked vcvttpd2qq, zeros elsewhere) */
V4 static int pa_vec_convert_v4(int op, const void *a, void *r, size_t n) {
  size_t i = 0;
  if (op == 1) {
    const int64_t *x = (const int64_t *)a; double *z = (double *)r;
    for (; i + 8 <= n; i += 8) _mm512_storeu_pd(z + i, _mm512_cvtepi64_pd(_mm512_loadu_si512((const void *)(x + i))));
    for (; i < n; i++) z[i] = (double)x[i];
    return 1;
  }
  const double *x = (const double *)a; int64_t *z = (int64_t *)r; int bad = 0;
  const __m512d lo = _mm512_set1_pd(-9223372036854775808.0), hi = _mm512_set1_pd(9223372036854775808.0);
  const __m512d half = _mm512_set1_pd(0.5), one = _mm512_set1_pd(1.0);
  const __m512i sign = _mm512_set1_epi64((long long)0x8000000000000000ull);
  for (; i + 8 <= n; i += 8) {
    __m512d v = _mm512_loadu_pd(x + i), f;
    if (op == 2) f = _mm512_roundscale_pd(v, _MM_FROUND_TO_NEG_INF | _MM_FROUND_NO_EXC);
    else {
      __m512d tr = _mm512_roundscale_pd(v, _MM_FROUND_TO_ZERO | _MM_FROUND_NO_EXC);
      __m512d frac = _mm512_abs_pd(_mm512_sub_pd(v, tr));
      __m512d away = _mm512_castsi512_pd(_mm512_or_si512(_mm512_and_si512(_mm512_castpd_si512(v), sign), _mm512_castpd_si512(one)));
      f = _mm512_mask_add_pd(tr, _mm512_cmp_pd_mask(frac, half, _CMP_GE_OQ), tr, away);
    }
    __mmask8 in = _mm512_cmp_pd_mask(f, lo, _CMP_GE_OQ) & _mm512_cmp_pd_mask(f, hi, _CMP_LT_OQ);
    bad |= in != 0xff;
    _mm512_storeu_si512((void *)(z + i), _mm512_maskz_cvttpd_epi64(in, f));
  }
  for (; i < n; i++) {
    double f;
    if (op == 2) f = __builtin_floor(x[i]);
    else { double tr = __builtin_trunc(x[i]); f = tr + (__builtin_fabs(x[i] - tr) >= 0.5 ? __builtin_copysign(1.0, x[i]) : 0.0); }
    int out = !(f >= -9223372036854775808.0 && f < 9223372036854775808.0); bad |= out; z[i] = (int64_t)(out ? 0.0 : f);
  }
  return !bad;
}

/* ---------------------------------------------------------------- the library's tree ---- */
/* the reverse of the k low bits of t */
static inline unsigned pa_vec_rev(unsigned t, unsigned k) {
  unsigned r = 0; for (unsigned j = 0; j < k; j++) r |= ((t >> j) & 1u) << (k - 1 - j); return r;
}
/* adjacent pairs of one level, left operand left: v[t] = v[2t] + v[2t+1] for t < w / 2 (in place: v[t] reads
   v[2t] and v[2t+1], at or behind t); the shuffles take the even and the odd elements of two vectors */
#define EVEN_16 0, 2
#define ODD_16 1, 3
#define EVEN_32 0, 2, 4, 6
#define ODD_32 1, 3, 5, 7
#define EVEN_64 0, 2, 4, 6, 8, 10, 12, 14
#define ODD_64 1, 3, 5, 7, 9, 11, 13, 15
#define PAIRS_OF(VB) __builtin_shufflevector(x, y, EVEN_##VB) + __builtin_shufflevector(x, y, ODD_##VB)
#define PAIRS(SUF, ATTR, VB)                                                                                           \
ATTR static void pa_vec_pairs_real_##SUF(double *v, size_t half) {                                                     \
  typedef double V __attribute__((vector_size(VB), aligned(8)));                                                       \
  enum { L = VB / 8 }; size_t t = 0;                                                                                   \
  for (; t + L <= half; t += L) { V x = *(V *)(v + 2 * t), y = *(V *)(v + 2 * t + L); *(V *)(v + t) = PAIRS_OF(VB); } \
  for (; t < half; t++) v[t] = v[2 * t] + v[2 * t + 1];                                                                \
}
FORMS(PAIRS)
/* the bottom of a node of m elements, 2 <= m <= PA_VEC_NODE (2^(D-1) < m <= 2^D): node t of depth D - 1 begins at at[t]
   (from the node's first element) and holds two elements where two[t], one otherwise; the two kinds of node a sum
   meets (q and q + 1 elements) are worked out once a call.  twos[g]: the mask of two[] for the nodes 8 g to 8 g + 7 */
enum { PA_VEC_NODE = 1024, PA_VEC_SMALL = 64 };
typedef struct { size_t m, w; uint16_t at[PA_VEC_NODE / 2]; uint8_t two[PA_VEC_NODE / 2], twos[PA_VEC_NODE / 16]; } pa_vec_bottom;
static void pa_vec_bottom_make(pa_vec_bottom *b, size_t m) {
  unsigned D = 0; while (((size_t)1 << D) < m) D++;
  size_t w = (size_t)1 << (D - 1), r = m - w, p = 0; unsigned rv = 0;   /* rv: the reverse of t's D - 1 bits, counted along */
  b->m = m; b->w = w;
  for (size_t t = 0; t < w; t++) {
    int two = rv < r; b->at[t] = (uint16_t)p; b->two[t] = (uint8_t)two; p += 1 + (size_t)two;
    unsigned bit = D >= 2 ? 1u << (D - 2) : 0; while (bit && (rv & bit)) { rv ^= bit; bit >>= 1; } rv |= bit;
  }
  for (size_t g = 0; g * 8 < w; g++) { unsigned k = 0; for (size_t j = 0; j < 8 && g * 8 + j < w; j++) k |= (unsigned)b->two[g * 8 + j] << j; b->twos[g] = (uint8_t)k; }
}
/* the bottoms a thread made last (a sum's leaves come in a few sizes), else made anew.  The cache is worth keeping:
   making a bottom at every call took 1.8 times as long for a sum of 64 elements and 2.8 times for 1024, and the same
   from 16384 elements on (plan/scratch/x170/bench/cache/, 2026-11-30).  A tree of two node sizes looks both up before
   it makes either, and making one never takes the slot that holds the other: the review of X170 (F1) found the
   bottom of q + 1 elements made into the slot that the bottom of q still stood in, so that the nodes of q elements
   were summed as q + 1, one element too many, read behind the row for the last node */
static __thread pa_vec_bottom pa_vec_bottoms[4];
static __thread unsigned pa_vec_bottoms_next;
static int pa_vec_bottom_find(size_t m) { for (int k = 0; k < 4; k++) if (pa_vec_bottoms[k].m == m) return k; return -1; }
static int pa_vec_bottom_slot(int keep) {   /* the next slot in turn that is not keep */
  int k = (int)(pa_vec_bottoms_next++ % 4); if (k == keep) k = (int)(pa_vec_bottoms_next++ % 4); return k;
}
static const pa_vec_bottom *pa_vec_bottom_of(size_t m) {
  int k = pa_vec_bottom_find(m);
  if (k < 0) { k = pa_vec_bottom_slot(-1); pa_vec_bottom_make(&pa_vec_bottoms[k], m); }
  return &pa_vec_bottoms[k];
}
/* the bottoms of q and of q1 elements (q1 = 0: none), q >= 2 */
static void pa_vec_bottoms_of(size_t q, size_t q1, const pa_vec_bottom **bq, const pa_vec_bottom **bq1) {
  int kq = pa_vec_bottom_find(q), kq1 = q1 ? pa_vec_bottom_find(q1) : -1;
  if (kq < 0) { kq = pa_vec_bottom_slot(kq1); pa_vec_bottom_make(&pa_vec_bottoms[kq], q); }
  if (q1 && kq1 < 0) { kq1 = pa_vec_bottom_slot(kq); pa_vec_bottom_make(&pa_vec_bottoms[kq1], q1); }
  *bq = &pa_vec_bottoms[kq]; *bq1 = q1 ? &pa_vec_bottoms[kq1] : *bq;
}
/* for eight nodes whose sizes the mask k gives (bit j: node j holds two): where node j's first element lies from the
   group's first element (j and the twos before it) */
#define PA_VEC_F(k, j) ((j) + __builtin_popcount((unsigned)(k) & ((1u << (j)) - 1u)))
#define PA_VEC_F8(k) { PA_VEC_F(k, 0), PA_VEC_F(k, 1), PA_VEC_F(k, 2), PA_VEC_F(k, 3), PA_VEC_F(k, 4), PA_VEC_F(k, 5), PA_VEC_F(k, 6), PA_VEC_F(k, 7) }
#define PA_VEC_F16(k) PA_VEC_F8((k) + 0), PA_VEC_F8((k) + 1), PA_VEC_F8((k) + 2), PA_VEC_F8((k) + 3), PA_VEC_F8((k) + 4), PA_VEC_F8((k) + 5), \
                      PA_VEC_F8((k) + 6), PA_VEC_F8((k) + 7), PA_VEC_F8((k) + 8), PA_VEC_F8((k) + 9), PA_VEC_F8((k) + 10), PA_VEC_F8((k) + 11), \
                      PA_VEC_F8((k) + 12), PA_VEC_F8((k) + 13), PA_VEC_F8((k) + 14), PA_VEC_F8((k) + 15)
static const int64_t pa_vec_first_of[256][8] __attribute__((aligned(64))) = {
  PA_VEC_F16(0), PA_VEC_F16(16), PA_VEC_F16(32), PA_VEC_F16(48), PA_VEC_F16(64), PA_VEC_F16(80), PA_VEC_F16(96), PA_VEC_F16(112),
  PA_VEC_F16(128), PA_VEC_F16(144), PA_VEC_F16(160), PA_VEC_F16(176), PA_VEC_F16(192), PA_VEC_F16(208), PA_VEC_F16(224), PA_VEC_F16(240) };
/* the bottom level of a node into v: the pairs added, a single element as it is (never + 0, which turns -0 into +0);
   y is the node's elements, contiguous, with one element more readable behind them */
BASE static inline void pa_vec_bottom_base(const double *y, const pa_vec_bottom *b, double *v) {
  for (size_t t = 0; t < b->w; t++) { double one = y[b->at[t]], pair = one + y[b->at[t] + 1]; v[t] = b->two[t] ? pair : one; }
}
V3 static inline void pa_vec_bottom_v3(const double *y, const pa_vec_bottom *b, double *v) {
  for (size_t t = 0; t < b->w; t++) { double one = y[b->at[t]], pair = one + y[b->at[t] + 1]; v[t] = b->two[t] ? pair : one; }
}
/* eight nodes at a time: their elements lie within sixteen from the group's first; the firsts and the seconds by two
   permutations of those sixteen, added where the node holds two (P6's tree_vec) */
V4 static inline void pa_vec_bottom_v4(const double *y, const pa_vec_bottom *b, double *v) {
  size_t t = 0;
  for (; t + 8 <= b->w; t += 8) {
    __mmask8 two = b->twos[t / 8]; const double *g0 = y + b->at[t];
    __m512d lo = _mm512_loadu_pd(g0), hi = _mm512_loadu_pd(g0 + 8);
    __m512i idx = _mm512_load_si512((const void *)pa_vec_first_of[two]);
    __m512d first = _mm512_permutex2var_pd(lo, idx, hi);
    __m512d second = _mm512_permutex2var_pd(lo, _mm512_add_epi64(idx, _mm512_set1_epi64(1)), hi);
    _mm512_storeu_pd(v + t, _mm512_mask_add_pd(first, two, first, second));
  }
  for (; t < b->w; t++) { double one = y[b->at[t]], pair = one + y[b->at[t] + 1]; v[t] = b->two[t] ? pair : one; }
}
/* the tree of a node: its elements copied side by side (a stride taken out; sixteen readable behind them for the
   windows of the bottom), the bottom, the levels */
#define NODE_REAL(SUF, ATTR, VB)                                                                                       \
ATTR static double pa_vec_node_real_##SUF(const double *x, int64_t st, const pa_vec_bottom *b, double *y, double *v) { \
  size_t m = b->m;                                                                                                     \
  if (m == 1) return x[0];                                                                                             \
  if (st == 1) __builtin_memcpy(y, x, m * sizeof (double)); else for (size_t i = 0; i < m; i++) y[i] = x[(int64_t)i * st];       \
  pa_vec_bottom_##SUF(y, b, v);                                                                                        \
  for (size_t half = b->w / 2; half >= 1; half /= 2) pa_vec_pairs_real_##SUF(v, half);                                \
  return v[0];                                                                                                         \
}
FORMS(NODE_REAL)
/* the whole tree: the nodes of depth k (2^k of them, of q or q + 1 elements: one more where the reverse of the node's
   k bits is below n mod 2^k) each by pa_vec_node_real, then the complete tree above them */
#define SUM_REAL(SUF, ATTR, VB)                                                                                        \
/* a row of at most PA_VEC_SMALL elements is one node in a small frame (the whole tree's arrays are 44 kilobytes,      \
   which a frame of the C compiler's stack protection touches page by page at every call: 20 nanoseconds) */           \
ATTR __attribute__((noinline)) static double pa_vec_small_real_##SUF(const double *x, int64_t st, size_t n) {          \
  double y[PA_VEC_SMALL + 16] __attribute__((aligned(64))), v[PA_VEC_SMALL / 2] __attribute__((aligned(64)));          \
  pa_vec_bottom one = { .m = 1 };                                                                                      \
  __builtin_memset(y + PA_VEC_SMALL, 0, 16 * sizeof (double));                                                         \
  return pa_vec_node_real_##SUF(x, st, n >= 2 ? pa_vec_bottom_of(n) : &one, y, v);                                     \
}                                                                                                                      \
ATTR __attribute__((noinline)) static double pa_vec_tree_real_##SUF(const double *x, int64_t st, size_t n, int *ok) {  \
  unsigned k = 0; while ((n >> k) >= PA_VEC_NODE) k++;   /* nodes of q or q + 1 <= PA_VEC_NODE elements */            \
  size_t q = n >> k, extra = n & (((size_t)1 << k) - 1), count = (size_t)1 << k, at = 0;                               \
  double roots[1u << 12], y[PA_VEC_NODE + 16] __attribute__((aligned(64))), v[PA_VEC_NODE / 2] __attribute__((aligned(64))); \
  if (count > sizeof roots / sizeof roots[0]) { *ok = 0; return 0.0; }   /* beyond 4 million elements: the caller's tree */ \
  pa_vec_bottom one = { .m = 1 };                                                                                      \
  const pa_vec_bottom *bq = &one, *bq1 = &one;   /* (q >= 2 here: a tree of more than PA_VEC_SMALL elements) */       \
  if (q >= 2) pa_vec_bottoms_of(q, extra ? q + 1 : 0, &bq, &bq1); else if (extra) bq1 = pa_vec_bottom_of(q + 1);      \
  __builtin_memset(y + PA_VEC_NODE, 0, 16 * sizeof (double));                                                                    \
  for (size_t g = 0; g < count; g++) {                                                                                 \
    int more = pa_vec_rev((unsigned)g, k) < extra;                                                                     \
    roots[g] = pa_vec_node_real_##SUF(x + (int64_t)at * st, st, more ? bq1 : bq, y, v); at += q + (size_t)more;        \
  }                                                                                                                    \
  for (size_t half = count / 2; half >= 1; half /= 2) pa_vec_pairs_real_##SUF(roots, half);                           \
  uint64_t e; __builtin_memcpy(&e, &roots[0], 8); *ok = (e & EXP_BITS) != EXP_BITS;                                               \
  return roots[0];                                                                                                     \
}                                                                                                                      \
ATTR static double pa_vec_sum_real_##SUF(const double *x, int64_t st, size_t n, int *ok) {                             \
  if (n == 0) { *ok = 1; return 0.0; }                                                                                 \
  if (n > PA_VEC_SMALL) return pa_vec_tree_real_##SUF(x, st, n, ok);                                                   \
  double s = pa_vec_small_real_##SUF(x, st, n); uint64_t e; __builtin_memcpy(&e, &s, 8); *ok = (e & EXP_BITS) != EXP_BITS;\
  return s;                                                                                                            \
}
FORMS(SUM_REAL)

/* INT: the tree with every addition checked (where the elements are too large for any order) */
static int pa_vec_add_ov(int64_t a, int64_t b, int64_t *z) { return __builtin_add_overflow(a, b, z); }
static int64_t pa_vec_node_int(const int64_t *x, int64_t st, size_t m, int *bad) {
  if (m == 1) return x[0];
  int64_t v[PA_VEC_NODE / 2];
  unsigned D = 0; while (((size_t)1 << D) < m) D++;
  size_t w = (size_t)1 << (D - 1), r = m - w, p = 0;
  for (size_t t = 0; t < w; t++) {
    if (pa_vec_rev((unsigned)t, D - 1) < r) { *bad |= pa_vec_add_ov(x[p * st], x[(p + 1) * st], &v[t]); p += 2; } else { v[t] = x[p * st]; p += 1; }
  }
  for (size_t half = w / 2; half >= 1; half /= 2) for (size_t t = 0; t < half; t++) *bad |= pa_vec_add_ov(v[2 * t], v[2 * t + 1], &v[t]);
  return v[0];
}
static int64_t pa_vec_tree_int(const int64_t *x, int64_t st, size_t n, int *ok) {
  unsigned k = 0; while ((n >> k) >= PA_VEC_NODE) k++;   /* nodes of q or q + 1 <= PA_VEC_NODE elements */
  size_t q = n >> k, extra = n & (((size_t)1 << k) - 1), count = (size_t)1 << k, at = 0;
  int64_t roots[1u << 12]; int bad = 0;
  if (count > sizeof roots / sizeof roots[0]) { *ok = 0; return 0; }
  for (size_t g = 0; g < count; g++) {
    size_t m = q + (pa_vec_rev((unsigned)g, k) < extra ? 1 : 0);
    roots[g] = pa_vec_node_int(x + (int64_t)at * st, st, m, &bad); at += m;
  }
  for (size_t half = count / 2; half >= 1; half /= 2) for (size_t t = 0; t < half; t++) bad |= pa_vec_add_ov(roots[2 * t], roots[2 * t + 1], &roots[t]);
  *ok = !bad; return roots[0];
}
/* the lanes first: the sum in any order and a bound on the magnitudes (the OR of x XOR its sign: at least |x| - 1) */
#define SUM_INT(SUF, ATTR, VB)                                                                                         \
ATTR static int64_t pa_vec_sum_int_##SUF(const int64_t *x, int64_t st, size_t n, int *ok) {                           \
  if (n == 0) { *ok = 1; return 0; }                                                                                   \
  uint64_t sum = 0, bound = 0; size_t i = 0;                                                                           \
  if (st == 1) {                                                                                                       \
    typedef uint64_t U __attribute__((vector_size(VB), aligned(8)));                                                   \
    typedef int64_t I __attribute__((vector_size(VB), aligned(8)));                                                    \
    enum { L = VB / 8 }; U s = {0}, b = {0};                                                                           \
    for (; i + L <= n; i += L) { I v = *(const I *)(x + i); s += (U)v; b |= (U)v ^ (U)(v >> 63); }                     \
    for (int k = 0; k < L; k++) { sum += s[k]; bound |= b[k]; }                                                        \
  }                                                                                                                    \
  for (; i < n; i++) { int64_t v = x[(int64_t)i * st]; sum += (uint64_t)v; bound |= (uint64_t)v ^ (uint64_t)(v >> 63); } \
  /* every partial sum of the tree has at most n elements of magnitude bound + 1 at the most */                        \
  unsigned __int128 most = (unsigned __int128)(bound + 1) * n;                                                         \
  if (bound < (1ull << 62) && most <= (unsigned __int128)INT64_MAX) { *ok = 1; return (int64_t)sum; }                 \
  return pa_vec_tree_int(x, st, n, ok);                                                                                \
}
FORMS(SUM_INT)

/* ---------------------------------------------------------------- one character ---- */
/* the least k < n at which s[k * st] = c, n for none; the greatest, -1 for none; how many */
static int64_t pa_vec_find_scalar(const uint32_t *s, int64_t st, size_t n, uint32_t c) {
  for (size_t k = 0; k < n; k++) if (s[(int64_t)k * st] == c) return (int64_t)k; return (int64_t)n;
}
static int64_t pa_vec_find_last_scalar(const uint32_t *s, int64_t st, size_t n, uint32_t c) {
  for (size_t k = n; k-- > 0;) if (s[(int64_t)k * st] == c) return (int64_t)k; return -1;
}
static int64_t pa_vec_count_scalar(const uint32_t *s, int64_t st, size_t n, uint32_t c) {
  int64_t m = 0; for (size_t k = 0; k < n; k++) m += s[(int64_t)k * st] == c; return m;
}
/* the forms: a mask of the lanes of 16 characters (four vectors of SSE2, two of AVX2, one of AVX-512) that hold c */
BASE static inline unsigned pa_vec_mask16_base(const uint32_t *p, __m128i cv) {
  unsigned m0 = (unsigned)_mm_movemask_ps(_mm_castsi128_ps(_mm_cmpeq_epi32(_mm_loadu_si128((const __m128i *)p), cv)));
  unsigned m1 = (unsigned)_mm_movemask_ps(_mm_castsi128_ps(_mm_cmpeq_epi32(_mm_loadu_si128((const __m128i *)(p + 4)), cv)));
  unsigned m2 = (unsigned)_mm_movemask_ps(_mm_castsi128_ps(_mm_cmpeq_epi32(_mm_loadu_si128((const __m128i *)(p + 8)), cv)));
  unsigned m3 = (unsigned)_mm_movemask_ps(_mm_castsi128_ps(_mm_cmpeq_epi32(_mm_loadu_si128((const __m128i *)(p + 12)), cv)));
  return m0 | m1 << 4 | m2 << 8 | m3 << 12;
}
V3 static inline unsigned pa_vec_mask16_v3(const uint32_t *p, __m256i cv) {
  unsigned m0 = (unsigned)_mm256_movemask_ps(_mm256_castsi256_ps(_mm256_cmpeq_epi32(_mm256_loadu_si256((const __m256i *)p), cv)));
  unsigned m1 = (unsigned)_mm256_movemask_ps(_mm256_castsi256_ps(_mm256_cmpeq_epi32(_mm256_loadu_si256((const __m256i *)(p + 8)), cv)));
  return m0 | m1 << 8;
}
V4 static inline unsigned pa_vec_mask16_v4(const uint32_t *p, __m512i cv) {
  return (unsigned)_mm512_cmpeq_epi32_mask(_mm512_loadu_si512((const void *)p), cv);
}
#define FIND(SUF, ATTR, CVT, CVSET)                                                                                    \
ATTR static int64_t pa_vec_find_char_##SUF(const uint32_t *s, int64_t st, size_t n, uint32_t c) {                     \
  if (st != 1) return pa_vec_find_scalar(s, st, n, c);                                                                 \
  CVT cv = CVSET; size_t k = 0;                                                                                        \
  for (; k + 16 <= n; k += 16) { unsigned m = pa_vec_mask16_##SUF(s + k, cv); if (m) return (int64_t)(k + (unsigned)__builtin_ctz(m)); } \
  for (; k < n; k++) if (s[k] == c) return (int64_t)k;                                                                 \
  return (int64_t)n;                                                                                                   \
}                                                                                                                      \
ATTR static int64_t pa_vec_find_last_char_##SUF(const uint32_t *s, int64_t st, size_t n, uint32_t c) {                \
  if (st != 1) return pa_vec_find_last_scalar(s, st, n, c);                                                            \
  CVT cv = CVSET; size_t k = n;                                                                                        \
  for (; k >= 16; k -= 16) { unsigned m = pa_vec_mask16_##SUF(s + k - 16, cv); if (m) return (int64_t)(k - 16 + 31 - (unsigned)__builtin_clz(m)); } \
  while (k-- > 0) if (s[k] == c) return (int64_t)k;                                                                    \
  return -1;                                                                                                           \
}
FIND(base, BASE, __m128i, _mm_set1_epi32((int)c))
FIND(v3, V3, __m256i, _mm256_set1_epi32((int)c))
FIND(v4, V4, __m512i, _mm512_set1_epi32((int)c))
/* counts: lanes of 32 bits that subtract the comparisons' -1, emptied before they could wrap */
#define COUNT(SUF, ATTR, VB)                                                                                           \
ATTR static int64_t pa_vec_count_char_##SUF(const uint32_t *s, int64_t st, size_t n, uint32_t c) {                    \
  if (st != 1) return pa_vec_count_scalar(s, st, n, c);                                                                \
  typedef uint32_t U __attribute__((vector_size(VB), aligned(4)));                                                     \
  typedef int32_t I __attribute__((vector_size(VB)));                                                                  \
  enum { L = VB / 4 }; U cv; for (int j = 0; j < L; j++) cv[j] = c;                                                    \
  int64_t total = 0; size_t k = 0;                                                                                     \
  while (k + L <= n) {                                                                                                 \
    I acc = {0}; size_t stop = n - (n - k) % L; if (stop - k > (size_t)L << 30) stop = k + ((size_t)L << 30);         \
    for (; k < stop; k += L) acc -= (I)(*(const U *)(s + k) == cv);                                                    \
    for (int j = 0; j < L; j++) total += (uint32_t)acc[j];                                                             \
  }                                                                                                                    \
  for (; k < n; k++) total += s[k] == c;                                                                               \
  return total;                                                                                                        \
}
FORMS(COUNT)

/* ---------------------------------------------------------------- the dispatch ---- */
typedef struct {
  int (*real_op)(int, const double *, const double *, double, double *, size_t);
  int (*int_op)(int, const int64_t *, const int64_t *, int64_t, int64_t *, size_t);
  int (*convert)(int, const void *, void *, size_t);
  double (*sum_real)(const double *, int64_t, size_t, int *);
  int64_t (*sum_int)(const int64_t *, int64_t, size_t, int *);
  int64_t (*find_char)(const uint32_t *, int64_t, size_t, uint32_t);
  int64_t (*find_last_char)(const uint32_t *, int64_t, size_t, uint32_t);
  int64_t (*count_char)(const uint32_t *, int64_t, size_t, uint32_t);
} pa_vec_forms;
#define TABLE(SUF) { pa_vec_real_op_##SUF, pa_vec_int_op_##SUF, pa_vec_convert_##SUF, pa_vec_sum_real_##SUF, pa_vec_sum_int_##SUF,          \
                     pa_vec_find_char_##SUF, pa_vec_find_last_char_##SUF, pa_vec_count_char_##SUF }
static const pa_vec_forms pa_vec_by_level[3] = { TABLE(base), TABLE(v3), TABLE(v4) };
static const pa_vec_forms *pa_vec_chosen;
/* PA68_VEC_VERBOSE=1: the runtime says at its end how many calls the kernels took and declined (tests/tools/simd-check.py:
   a compiled run takes some); counted only where the variable is set, read when the forms are chosen */
static int pa_vec_verbose;
static uint64_t pa_vec_taken, pa_vec_declined;
static void pa_vec_report(void) {
  const pa_vec_forms *f = __atomic_load_n(&pa_vec_chosen, __ATOMIC_ACQUIRE);
  const char *form = f == &pa_vec_by_level[2] ? "v4" : f == &pa_vec_by_level[1] ? "v3" : "base";
  char line[112]; int k = snprintf(line, sizeof line, "pa68: vector kernels (form %s): %llu taken, %llu declined\n", form,
                                   (unsigned long long)pa_vec_taken, (unsigned long long)pa_vec_declined);
  if (k > 0 && write(2, line, (size_t)k) < 0) return;
}
/* (X269b) a call is noted when its form is known, never before: pa_vec_now reads the variable, so the first call of a
   process, and those that come together with it on other threads, would be missing from the report */
static void pa_vec_note(int taken) {
  if (__atomic_load_n(&pa_vec_verbose, __ATOMIC_RELAXED)) __atomic_fetch_add(taken ? &pa_vec_taken : &pa_vec_declined, 1, __ATOMIC_RELAXED);
}
/* the forms of the processor's level, chosen at the first call of a process (a race between threads chooses the same) */
static const pa_vec_forms *pa_vec_now(void) {
  const pa_vec_forms *f = __atomic_load_n(&pa_vec_chosen, __ATOMIC_ACQUIRE);
  if (f == NULL) {
    const char *v = getenv("PA68_VEC_VERBOSE");
    if (v && strcmp(v, "1") == 0 && !__atomic_exchange_n(&pa_vec_verbose, 1, __ATOMIC_ACQ_REL)) atexit(pa_vec_report);
    int level = pa_x_isa_level();
    f = &pa_vec_by_level[level >= 3 ? 2 : level == 2 ? 1 : 0];
    __atomic_store_n(&pa_vec_chosen, f, __ATOMIC_RELEASE);
  }
  return f;
}
/* the entries (rt/c/pa68rt.h's pa_h_vec_... take the rows apart and call these); level: -1 the processor's forms, 0 to
   2 one form by itself (base, v3, v4: tests/native/simd_test.c) */
static const pa_vec_forms *pa_vec_form(int level) { return level < 0 ? pa_vec_now() : &pa_vec_by_level[level > 2 ? 2 : level]; }
int pa_x_vec_real_op(int level, int op, const double *a, const double *b, double s, double *r, size_t n) { int k = pa_vec_form(level)->real_op(op, a, b, s, r, n); pa_vec_note(k); return k; }
int pa_x_vec_int_op(int level, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n) { int k = pa_vec_form(level)->int_op(op, a, b, s, r, n); pa_vec_note(k); return k; }
int pa_x_vec_convert(int level, int op, const void *a, void *r, size_t n) { int k = pa_vec_form(level)->convert(op, a, r, n); pa_vec_note(k); return k; }
double pa_x_vec_sum_real(int level, const double *x, int64_t st, size_t n, int *ok) { double v = pa_vec_form(level)->sum_real(x, st, n, ok); pa_vec_note(*ok); return v; }
int64_t pa_x_vec_sum_int(int level, const int64_t *x, int64_t st, size_t n, int *ok) { int64_t v = pa_vec_form(level)->sum_int(x, st, n, ok); pa_vec_note(*ok); return v; }
int64_t pa_x_vec_find_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c) { const pa_vec_forms *f = pa_vec_form(level); pa_vec_note(1); return f->find_char(s, st, n, c); }
int64_t pa_x_vec_find_last_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c) { const pa_vec_forms *f = pa_vec_form(level); pa_vec_note(1); return f->find_last_char(s, st, n, c); }
/* (the review of X170, F7) the entries with the program's check set (rt/c/pa68rt.h's helpers: bit 2 the check of integral
   overflow, bit 4 the real check).  A kernel declines where the library's loop would or might fail; where the check is
   off, the loop fails on nothing, and a result it would not fail on is the loop's own: a wrapped integer (the bits of
   two's complement, the same in every lane and in the loop; the sum of integers in any order, which wraps to the
   tree's), an infinity (IEEE's, the same in every lane).  Such a call is taken where it was declined and done again by
   the loop (a wrapping product of a million elements took 1.43 times the loop's time, one infinity in a quotient 1.19).
   A NaN is still declined: its bits may depend on the order of two NaN operands, which the kernel and the loop need not
   share; and a conversion beyond the integers, which no engine defines */
enum { PA_VEC_CHECK_OVERFLOW = 2, PA_VEC_CHECK_REAL = 4 };
static int pa_vec_nan_free(const double *r, size_t n) {
  uint64_t bad = 0;
  for (size_t i = 0; i < n; i++) { uint64_t e; __builtin_memcpy(&e, r + i, 8); bad |= (uint64_t)((e & 0x7fffffffffffffffull) > EXP_BITS); }
  return bad == 0;
}
static int pa_vec_real_code(int op) { return (op >= 1 && op <= 9) || op == 11 || op == 12; }
static int pa_vec_int_code(int op) { return (op >= 1 && op <= 3) || (op >= 5 && op <= 8) || op == 11 || op == 12; }
int pa_x_vec_real_op_c(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n) {
  int k = pa_vec_form(level)->real_op(op, a, b, s, r, n);
  if (!k && !(checks & PA_VEC_CHECK_REAL) && pa_vec_real_code(op)) k = pa_vec_nan_free(r, n);
  pa_vec_note(k); return k;
}
int pa_x_vec_int_op_c(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n) {
  int k = pa_vec_form(level)->int_op(op, a, b, s, r, n);
  if (!k && !(checks & PA_VEC_CHECK_OVERFLOW) && pa_vec_int_code(op)) k = 1;
  pa_vec_note(k); return k;
}
double pa_x_vec_sum_real_c(int level, int checks, const double *x, int64_t st, size_t n, int *ok) {
  double v = pa_vec_form(level)->sum_real(x, st, n, ok);
  if (!*ok && !(checks & PA_VEC_CHECK_REAL)) { uint64_t e; __builtin_memcpy(&e, &v, 8); if ((e & 0x7fffffffffffffffull) == EXP_BITS) *ok = 1; }
  pa_vec_note(*ok); return v;
}
int64_t pa_x_vec_sum_int_c(int level, int checks, const int64_t *x, int64_t st, size_t n, int *ok) {
  int64_t v = pa_vec_form(level)->sum_int(x, st, n, ok);
  /* (the tree with every addition checked yields its wrapped sum where an addition left the integers; beyond 4096
     nodes of PA_VEC_NODE it yields nothing) */
  if (!*ok && !(checks & PA_VEC_CHECK_OVERFLOW) && n <= (size_t)PA_VEC_NODE * 4096) *ok = 1;
  pa_vec_note(*ok); return v;
}
/* (the review of X170, F7) the element-wise entries of the library go chunk by chunk and stop at the first chunk that the
   loop must do: they yield how many elements are done (n where the call is taken), and the library's loop does the
   rest from there (rt/lib/rows.a68), so that the work done twice is at most a chunk; a chunk is PA_VEC_CHUNK elements,
   a multiple of every width, so that every chunk's results lie at the alignment of the first */
enum { PA_VEC_CHUNK = 4096 };
int64_t pa_x_vec_real_op_d(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n) {
  const pa_vec_forms *f = pa_vec_form(level); size_t done = 0;
  if (!pa_vec_real_code(op)) n = 0;
  while (done < n) {
    size_t m = n - done < PA_VEC_CHUNK ? n - done : PA_VEC_CHUNK;
    int k = f->real_op(op, a + done, b ? b + done : b, s, r + done, m);
    if (!k && !(checks & PA_VEC_CHECK_REAL)) k = pa_vec_nan_free(r + done, m);
    if (!k) break;
    done += m;
  }
  pa_vec_note(n > 0 && done == n); return (int64_t)done;
}
int64_t pa_x_vec_int_op_d(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n) {
  const pa_vec_forms *f = pa_vec_form(level); size_t done = 0;
  if (!pa_vec_int_code(op)) n = 0;
  if (!(checks & PA_VEC_CHECK_OVERFLOW)) { if (n > 0) f->int_op(op, a, b, s, r, n); pa_vec_note(n > 0); return (int64_t)n; }   /* (wrapped: the loop's own) */
  while (done < n) {
    size_t m = n - done < PA_VEC_CHUNK ? n - done : PA_VEC_CHUNK;
    if (!f->int_op(op, a + done, b ? b + done : b, s, r + done, m)) break;
    done += m;
  }
  pa_vec_note(n > 0 && done == n); return (int64_t)done;
}
int64_t pa_x_vec_convert_d(int level, int op, const double *a, int64_t *r, size_t n) {   /* 2 ENTIER, 3 ROUND */
  const pa_vec_forms *f = pa_vec_form(level); size_t done = 0;
  if (op != 2 && op != 3) n = 0;
  while (done < n) {
    size_t m = n - done < PA_VEC_CHUNK ? n - done : PA_VEC_CHUNK;
    if (!f->convert(op, a + done, r + done, m)) break;
    done += m;
  }
  pa_vec_note(n > 0 && done == n); return (int64_t)done;
}
/* a call its helper declined before a kernel saw it (rt/c/pa68rt.h: a row whose elements do not lie side by side, a long
   row at many workers), counted as declined */
void pa_x_vec_declined(void) { (void)pa_vec_now(); pa_vec_note(0); }
int64_t pa_x_vec_count_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c) { const pa_vec_forms *f = pa_vec_form(level); pa_vec_note(1); return f->count_char(s, st, n, c); }
