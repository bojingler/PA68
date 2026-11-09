/* tables.c - the double-double constants and tables of REALMATH (rt/core/realmath.a68), printed as decimal texts that round
   trip to binary64: the pairs (hi, lo), the tables of 2^(j/64), ln (1 + j/64) and arctan (j/8), and the reduction constants
   in parts with trailing zero bits.  MPFR at 300 to 400 bits; the output was pasted into the module.  Build like the oracle. */
#include <stdio.h>
#include <mpfr.h>
static void dd(const char *name, mpfr_t v) {   /* hi = round(v), lo = round(v - hi) */
  double hi = mpfr_get_d(v, MPFR_RNDN); mpfr_t t; mpfr_init2(t, 300); mpfr_sub_d(t, v, hi, MPFR_RNDN); double lo = mpfr_get_d(t, MPFR_RNDN);
  printf("%s: (%.17e, %.17e)\n", name, hi, lo); mpfr_clear(t);
}
static void tables(void) {
  mpfr_t v, w; mpfr_init2(v, 300); mpfr_init2(w, 300);
  mpfr_const_log2(v, MPFR_RNDN); dd("ln2", v);
  mpfr_const_pi(v, MPFR_RNDN); mpfr_div_ui(v, v, 2, MPFR_RNDN); dd("pi/2", v);
  mpfr_const_pi(v, MPFR_RNDN); dd("pi", v);
  mpfr_set_ui(v, 1, MPFR_RNDN); mpfr_const_log2(w, MPFR_RNDN); mpfr_div(v, v, w, MPFR_RNDN); dd("1/ln2", v);
  mpfr_set_ui(v, 10, MPFR_RNDN); mpfr_log(v, v, MPFR_RNDN); dd("ln10", v);
  printf("exp table 2^(j/64), j = 0..63\n");
  for (int j = 0; j < 64; j++) { mpfr_set_ui(v, j, MPFR_RNDN); mpfr_div_ui(v, v, 64, MPFR_RNDN); mpfr_exp2(v, v, MPFR_RNDN); char n[16]; sprintf(n, "  %d", j); dd(n, v); }
  printf("ln table ln(1 + j/64), j = 0..63\n");
  for (int j = 0; j < 64; j++) { mpfr_set_ui(v, 64 + j, MPFR_RNDN); mpfr_div_ui(v, v, 64, MPFR_RNDN); mpfr_log(v, v, MPFR_RNDN); char n[16]; sprintf(n, "  %d", j); dd(n, v); }
  printf("atan table atan(j/8), j = 0..8\n");
  for (int j = 0; j <= 8; j++) { mpfr_set_ui(v, j, MPFR_RNDN); mpfr_div_ui(v, v, 8, MPFR_RNDN); mpfr_atan(v, v, MPFR_RNDN); char n[16]; sprintf(n, "  %d", j); dd(n, v); }
  return;
}

#include <stdio.h>
#include <mpfr.h>
static void parts(const char *name, mpfr_t v, int n, const int *bits) {
  mpfr_t rest, p; mpfr_init2(rest, 400); mpfr_set(rest, v, MPFR_RNDN);
  for (int k = 0; k < n; k++) {
    mpfr_init2(p, bits[k]); mpfr_set(p, rest, MPFR_RNDN); double d = mpfr_get_d(p, MPFR_RNDN);
    printf("%s part %d: %.17e\n", name, k + 1, d); mpfr_sub(rest, rest, p, MPFR_RNDN); mpfr_clear(p);
  }
  mpfr_clear(rest);
}
static void split_parts(void) {
  mpfr_t v; mpfr_init2(v, 400);
  mpfr_const_log2(v, MPFR_RNDN); mpfr_div_ui(v, v, 64, MPFR_RNDN); int b1[] = {32, 32, 53}; parts("ln2/64", v, 3, b1);
  mpfr_const_pi(v, MPFR_RNDN); mpfr_div_ui(v, v, 2, MPFR_RNDN); int b2[] = {33, 33, 33, 53}; parts("pi/2", v, 4, b2);
  mpfr_set_ui(v, 10, MPFR_RNDN); mpfr_log(v, v, MPFR_RNDN); mpfr_ui_div(v, 1, v, MPFR_RNDN); double hi = mpfr_get_d(v, MPFR_RNDN); mpfr_sub_d(v, v, hi, MPFR_RNDN); printf("1/ln10: (%.17e, %.17e)\n", hi, mpfr_get_d(v, MPFR_RNDN));
  return;
}

int main(void) { tables(); split_parts(); return 0; }
