/* oracle.c - the correctly rounded elementary functions by MPFR (300 bits and a mark of what lies behind them, rounded once to the target format), for
   tests/tools/math-check.py (WP L2, plan/l_design.md).  Reads lines "f x" with f a function name and x the binary64
   bit pattern of the argument (hexadecimal, or two patterns for arctan2 and pow; for 80 bits two for each argument, whose sum it is), writes "f x r" with r the bit
   pattern of the correctly rounded result in the format named by the first argument (64, 32 or 80 bits).
   Build: cc -I <mpfr source>/src -I <gmp source> oracle.c -lmpfr -lgmp -o oracle (the library of the system, the
   headers of the source tree when the system has none). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <gmp.h>
#include <mpfr.h>

static double of_bits(uint64_t b) { double d; memcpy(&d, &b, 8); return d; }
static uint64_t bits_of(double d) { uint64_t b; memcpy(&b, &d, 8); return b; }
static uint32_t bits_of_f(float f) { uint32_t b; memcpy(&b, &f, 4); return b; }

/* the bit pattern of r correctly rounded to the format: the mantissa taken as an integer from MPFR at the format's precision
   (fewer bits for a subnormal), composed by hand, since this library's conversions to double flush subnormals */
static void put_bits(mpfr_t r, int fmt) {
  int prec = fmt == 32 ? 24 : fmt == 80 ? 64 : 53, emin = fmt == 32 ? -125 : fmt == 80 ? -16381 : -1021;   /* MPFR exponents of the smallest normal */
  int bias = fmt == 32 ? 127 : fmt == 80 ? 16383 : 1023, emax = fmt == 32 ? 128 : fmt == 80 ? 16384 : 1024;
  int neg = mpfr_signbit(r) != 0;
  unsigned long long mant = 0; long bexp = 0;   /* the mantissa field and the biased exponent field */
  if (mpfr_nan_p(r)) { bexp = 2 * bias + 1; mant = 1ULL << (prec - 2); neg = 0; if (fmt == 80) mant |= 1ULL << 63; }   /* the canonical quiet NaN (the sign of a NaN is not compared) */
  else if (mpfr_inf_p(r)) { bexp = 2 * bias + 1; mant = fmt == 80 ? 1ULL << 63 : 0; }   /* x87 infinities carry the integer bit */
  else if (mpfr_zero_p(r)) { bexp = 0; mant = 0; }
  else {
    mpfr_t a, d; mpfr_init2(a, mpfr_get_prec(r)); mpfr_abs(a, r, MPFR_RNDN);
    long e = mpfr_get_exp(a);   /* a in [2^(e-1), 2^e) */
    if (e >= emin) {
      mpfr_init2(d, prec); mpfr_set(d, a, MPFR_RNDN);   /* rounded to the format's precision, ties to even */
      mpz_t z; mpz_init(z); long ex = mpfr_get_z_2exp(z, d);   /* d = z * 2^ex, z of prec bits */
      mant = mpz_get_ui(z); bexp = ex + prec - 1 + bias;
      if (fmt != 80) mant &= (1ULL << (prec - 1)) - 1;   /* the hidden bit */
      if (bexp >= 2 * bias + 1) { bexp = 2 * bias + 1; mant = fmt == 80 ? 1ULL << 63 : 0; }   /* overflow after rounding */
      mpz_clear(z); mpfr_clear(d);
    } else {   /* subnormal: the integer nearest to a * 2^(1 - emin + prec - 2) ... scaled to the format's subnormal grid */
      mpfr_init2(d, mpfr_get_prec(a)); mpfr_mul_2si(d, a, bias - 2 + prec, MPFR_RNDN); mpfr_rint(d, d, MPFR_RNDN);
      mant = (unsigned long long)mpfr_get_uj(d, MPFR_RNDN);
      if (fmt != 80 && mant == (1ULL << (prec - 1))) { mant = 0; bexp = 1; } else bexp = 0;   /* rounded up to the smallest normal */
      if (fmt == 80 && mant == (1ULL << (prec - 1))) bexp = 1;
      mpfr_clear(d);
    }
    mpfr_clear(a);
  }
  if (fmt == 32) printf("%08llx\n", ((unsigned long long)neg << 31) | ((unsigned long long)bexp << 23) | mant);
  else if (fmt == 80) printf("%04llx%016llx\n", ((unsigned long long)neg << 15) | (unsigned long long)bexp, mant);
  else printf("%016llx\n", ((unsigned long long)neg << 63) | ((unsigned long long)bexp << 52) | mant);
}
/* the binary64 a bit pattern denotes, exactly: mantissa times a power of two.  For the x87 format an operand is the sum of two, which has 64 bits at most */
static void set_bits(mpfr_t x, unsigned long long b) {
  int e = (int)((b >> 52) & 0x7ff); unsigned long long m = b & 0xfffffffffffffULL;
  if (e == 0x7ff) { if (m) mpfr_set_nan(x); else mpfr_set_inf(x, (b >> 63) ? -1 : 1); return; }
  if (e) m |= 1ULL << 52; else e = 1;
  mpfr_set_uj_2exp(x, (uintmax_t)m, e - 1075, MPFR_RNDN);
  if (b >> 63) mpfr_neg(x, x, MPFR_RNDN);
}
int main(int argc, char **argv) {
  int fmt = argc > 1 ? atoi(argv[1]) : 64;
  mpfr_t x, y, r; mpfr_init2(x, 64); mpfr_init2(y, 64); mpfr_init2(r, 300);
  char f[32]; unsigned long long bx, by, lx = 0, ly = 0; mpfr_t l; mpfr_init2(l, 64);
  while (scanf("%31s %llx", f, &bx) == 2) {
    int two = strcmp(f, "arctan2") == 0 || strcmp(f, "pow") == 0;
    if (fmt == 80 && scanf("%llx", &lx) != 1) break;
    if (two && scanf("%llx", &by) != 1) break;
    if (two && fmt == 80 && scanf("%llx", &ly) != 1) break;
    set_bits(x, bx); if (lx << 1) { set_bits(l, lx); if (mpfr_add(x, x, l, MPFR_RNDN)) { fprintf(stderr, "oracle: an operand of more than 64 bits\n"); return 2; } }
    if (two) { set_bits(y, by); if (ly << 1) { set_bits(l, ly); if (mpfr_add(y, y, l, MPFR_RNDN)) { fprintf(stderr, "oracle: an operand of more than 64 bits\n"); return 2; } } }
    int cut;   /* (X303) towards 0, and the last bit set where something was cut off: so a value beside a middle is no middle for the rounding that follows */
    mpfr_clear_flags();
    if (!strcmp(f, "exp")) cut = mpfr_exp(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "ln")) cut = mpfr_log(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "log")) cut = mpfr_log10(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "sin")) cut = mpfr_sin(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "cos")) cut = mpfr_cos(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "tan")) cut = mpfr_tan(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "arcsin")) cut = mpfr_asin(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "arccos")) cut = mpfr_acos(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "arctan")) cut = mpfr_atan(r, x, MPFR_RNDZ);
    else if (!strcmp(f, "arctan2")) cut = mpfr_atan2(r, x, y, MPFR_RNDZ);
    else if (!strcmp(f, "pow")) cut = mpfr_pow(r, x, y, MPFR_RNDZ);
    else if (!strcmp(f, "sqrt")) cut = mpfr_sqrt(r, x, MPFR_RNDZ);
    else { fprintf(stderr, "oracle: unknown function %s\n", f); return 2; }
    if (mpfr_overflow_p()) mpfr_set_inf(r, mpfr_sgn(r));   /* towards 0 it is the largest number of MPFR */
    else if (cut && mpfr_regular_p(r) && mpfr_min_prec(r) < mpfr_get_prec(r)) { if (mpfr_sgn(r) > 0) mpfr_nextabove(r); else mpfr_nextbelow(r); }
    if (fmt == 80 && two) printf("%s %llx %llx %llx %llx ", f, bx, lx, by, ly); else if (fmt == 80) printf("%s %llx %llx ", f, bx, lx); else if (two) printf("%s %llx %llx ", f, bx, by); else printf("%s %llx ", f, bx);
    put_bits(r, fmt);
  }
  return 0;
}
