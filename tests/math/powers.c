/* powers.c (X303): which powers of two values of a binary format end within one bit more than the format has (a value of
   the format, or a middle between two), found by trying and held to the rule that rt/core/realmath.a68 states: x = s^(2^j) and
   y = k / 2^j, or x a power of 2.  The trying uses no theorem: it looks at the digits of the power itself.
     toy P E     every x and every y of a format of P bits with exponents -E to E, by MPFR at 1200 bits: a power that differs
                 from such a value by less than 2^-1000 of itself is called one
     short       every x of SHORT REAL (exponents 0 to 15, for x * 2^16 gives the same digits) and every y = k / 16 up to 16
                 either way, then y = 17 to 40: a power within 2^-52 of itself of such a value is worked out in integers
   Build: as oracle.c, with -fopenmp. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <gmp.h>
#include <mpfr.h>
static int bits_of(uint64_t v) { return v ? 64 - __builtin_clzll(v) : 0; }
/* the rule: m 2^e with m odd, k 2^-j with k odd or j = 0; whether the power has at most `most` bits */
static int rule(uint64_t m, long e, long k, int j, int most) {
  for (; j; j--) { if (e & 1) return 0; uint64_t s = (uint64_t)sqrtl((long double)m); while (s * s > m) s--; while ((s + 1) * (s + 1) <= m) s++; if (s * s != m) return 0; m = s; e /= 2; }
  if (m == 1) return 1;
  if (k < 0) return 0;
  unsigned __int128 p = 1; for (long i = 0; i < k; i++) { p *= m; if (p >> most) return 0; }
  return 1;
}
static long toy(int P, int E) {
  long pairs = 0, ends = 0, wrong = 0; int lo = 1 << (P - 1), hi = 1 << P;
#pragma omp parallel for num_threads(8) schedule(dynamic) collapse(2) reduction(+ : pairs, ends, wrong)
  for (int xm = lo; xm < hi; xm++) for (int xe = -E; xe <= E; xe++) {
    mpfr_t x, y, r, q, d; mpfr_inits2(1200, x, y, r, q, d, (mpfr_ptr)0); mpfr_set_ui_2exp(x, xm, xe - P + 1, MPFR_RNDN); if (mpfr_cmp_ui(x, 1) == 0) goto next;
    for (int ym = lo; ym < hi; ym++) for (int ye = -E; ye <= E; ye++) for (int s = -1; s <= 1; s += 2) {
      mpfr_set_si_2exp(y, s * ym, ye - P + 1, MPFR_RNDN); mpfr_pow(r, x, y, MPFR_RNDN); pairs++;
      mpfr_prec_round(q, P + 1, MPFR_RNDN); mpfr_set(q, r, MPFR_RNDN); mpfr_sub(d, r, q, MPFR_RNDN); mpfr_prec_round(q, 1200, MPFR_RNDN);
      int near = mpfr_zero_p(d) || mpfr_get_exp(d) < mpfr_get_exp(r) - 1000;
      uint64_t m = xm; long e = xe - P + 1; while (!(m & 1)) { m >>= 1; e++; }
      long k = ym; int j = -(ye - P + 1); while (j > 0 && !(k & 1)) { k >>= 1; j--; } if (j < 0) { k <<= -j; j = 0; }
      if (near) ends++;
      if (near != rule(m, e, s * k, j, P + 1)) { wrong++; printf("%d 2^%d ** %d 2^%d: ends %d, the rule %d\n", xm, xe - P + 1, s * ym, ye - P + 1, near, !near); }
    }
    next: mpfr_clears(x, y, r, q, d, (mpfr_ptr)0);
  }
  printf("toy: %d bits, exponents to %d: %ld powers, %ld end within %d bits, %ld against the rule\n", P, E, pairs, ends, P + 1, wrong); return wrong;
}
/* (m 2^e)^(k / 16) = r exactly, r = v / 2^w a value of 25 bits: m^|k| 2^(e |k|) = r^16, or 1 / r^16 */
static int equal(uint64_t m, long e, long k, long double v) {
  int w; long double f = frexpl(v, &w); uint64_t n = (uint64_t)(f * 0x1p25L); long g = w - 25; mpz_t a, b; mpz_inits(a, b, (mpz_ptr)0); mpz_ui_pow_ui(a, m, labs(k)); mpz_ui_pow_ui(b, n, 16);
  long ea = e * labs(k), eb = 16 * g; int same;
  if (k < 0) { mpz_mul(a, a, b); ea += eb; same = mpz_popcount(a) == 1 && (long)mpz_sizeinbase(a, 2) - 1 == -ea; }
  else { if (ea > eb) mpz_mul_2exp(a, a, ea - eb); else mpz_mul_2exp(b, b, eb - ea); same = mpz_cmp(a, b) == 0; }
  mpz_clears(a, b, (mpz_ptr)0); return same;
}
static inline int close_to(long double v) { union { long double x; struct { uint64_t m; uint16_t e; } b; } u = {v}; uint64_t low = u.b.m << 25 >> 25; return low < (1u << 11) || low > (1ull << 39) - (1u << 11); }   /* 64 bits: 25, and 39 below them */
static long whole_short(void) {
  long tried = 0, looked = 0, ends = 0, wrong = 0;
#pragma omp parallel for num_threads(8) schedule(dynamic, 4096) reduction(+ : tried, looked, ends, wrong)
  for (uint32_t M = 1u << 23; M < 1u << 24; M++) {
    uint64_t m = M; long e0 = -23; while (!(m & 1)) { m >>= 1; e0++; }
    long double lg = log2l((long double)M) - 23;
    for (int e = 0; e < 16; e++) {
      if (m == 1) continue;   /* a power of 2: the rule's second case, tried by the small formats */
      long double root = exp2l((lg + e) / 16), up = 1, down = 1, inv = 1 / root;
      for (int k = 1; k <= 256; k++) for (int s = 0; s < 2; s++) {
        long double v = s ? (down *= inv) : (up *= root); tried++; if (!close_to(v)) continue;
        looked++; int w; long double f = frexpl(v, &w), n = rintl(f * 0x1p25L); int is = equal(m, e0 + e, s ? -k : k, ldexpl(n, w - 25)); long kk = k; int j = 4; while (j && !(kk & 1)) { kk >>= 1; j--; }
        ends += is; if (is != rule(m, e0 + e, s ? -kk : kk, j, 25)) { wrong++; printf("%u 2^%d ** %s%d/16: ends %d\n", M, e - 23, s ? "-" : "", k, is); }
      }
      if (e == 0) { long double x = (long double)M * 0x1p-23L, p = powl(x, 16), t = p, u = 1 / p; for (int k = 17; k <= 40; k++) { t *= x; u /= x; tried += 2;
          for (int s = 0; s < 2; s++) if (close_to(s ? u : t)) { int w; long double f = frexpl(s ? u : t, &w), n = rintl(f * 0x1p25L); looked++; int is = equal(m, e0, (s ? -16 : 16) * k, ldexpl(n, w - 25)); ends += is; if (is) { wrong++; printf("%u ** %d ends\n", M, s ? -k : k); } } } }
    }
    /* the other way: every power that the rule calls one is among those looked at */
    for (int j = 0; j <= 4; j++) for (int e = 0; e < 16; e++) for (long k = 1; k <= 16 << j && k <= 25; k += j ? 2 : 1)
      if (m > 1 && rule(m, e0 + e, k, j, 25)) { long double v = 1, r = exp2l((lg + e) / 16); for (long i = 0; i < k << (4 - j); i++) v *= r; if (!close_to(v)) { wrong++; printf("missed: %u 2^%d ** %ld/2^%d\n", M, e - 23, k, j); } }
  }
  printf("short: %ld powers of SHORT REAL tried, %ld looked at in integers, %ld end within 25 bits, %ld against the rule\n", tried, looked, ends, wrong); return wrong;
}
int main(int argc, char **argv) { return argc == 4 && !strcmp(argv[1], "toy") ? toy(atoi(argv[2]), atoi(argv[3])) != 0 : argc == 2 && !strcmp(argv[1], "short") ? whole_short() != 0 : 2; }
