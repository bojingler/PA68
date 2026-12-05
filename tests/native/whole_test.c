/* whole_test.c: ENTIER and ROUND of a real as the C path does them (pa_entier, pa_round of rt/c/pa68rt.h), against a model
   in another arithmetic: the long double's floor and the sum with a half where the real lies below 2^52 (exact there), the
   real itself above (an integer), and the low 64 bits by the exact remainder of the magnitude modulo 2^64 (fmodl), 0 for
   an infinity and a NaN (X187's rule, spec/manifest.md beside D26).  Built four times by check-native: with the
   processor's conversion (an asm statement) in its AVX form and, at -march=x86-64, in its legacy form, with
   -DPA_PORTABLE_CVT (the cast behind a test, what other machines take), and under the check.  The
   values: the ends of the 64-bit integers and their neighbours, ties and near-ties, the largest and smallest reals,
   subnormals, zeros of both signs, the infinities and NaN, and a million values at random of every exponent and sign
   (the fixed seed); and the overflow check's one value beyond that is no failure, -2^63 (compiled with the check on). */
#define PA_PROGRAM 1
#ifdef WHOLE_CHECKED
#define PA_CHECK_OVERFLOW 1
#endif
#include "pa68rt.h"
#include <stdio.h>
#include <string.h>
#include <math.h>
static const char *pa_pos(int64_t node) { (void)node; return "whole_test"; }   /* (what the backend emits behind its text) */
static int failures = 0;
static long checked = 0;
static uint64_t low64(long double v) {   /* the low 64 bits of the integer v in two's complement */
  if (!(v - v == 0.0L)) return 0;
  long double r = fmodl(fabsl(v), 18446744073709551616.0L);
  uint64_t u = (uint64_t)r;
  return v < 0 ? 0 - u : u;
}
static long double model_entier(double x) { return fabs(x) < 0x1p52 ? floorl((long double)x) : (long double)x; }
static long double model_round(double x) {
  if (!(fabs(x) < 0x1p52)) return (long double)x;
  long double a = floorl(fabsl((long double)x) + 0.5L);
  return x < 0 ? -a : a;
}
static void one(double x) {
  checked++;
  int64_t e = pa_entier(x, 0), r = pa_round(x, 0);
  int64_t me = (int64_t)low64(model_entier(x)), mr = (int64_t)low64(model_round(x));
  if (e != me || r != mr) { if (failures++ < 20) printf("whole_test: FAIL %.17g (%a): ENTIER %lld for %lld, ROUND %lld for %lld\n", x, x, (long long)e, (long long)me, (long long)r, (long long)mr); }
}
static uint64_t state = 0x9e3779b97f4a7c15ULL;
static uint64_t next(void) { state ^= state << 13; state ^= state >> 7; state ^= state << 17; return state; }
int main(void) {
#ifdef WHOLE_CHECKED
  int64_t m = pa_entier(-0x1p63, 0), n = pa_round(-0x1p63, 0);   /* in range: no failure */
  if (m != INT64_MIN || n != INT64_MIN) { printf("whole_test: FAIL -2^63 under the check\n"); return 1; }
  printf("whole_test: -2^63 under the check\n");
  return 0;
#else
  double fixed[] = { 0.0, -0.0, 0.5, -0.5, 1.5, -1.5, 2.5, -2.5, 0.49999999999999994, -0.49999999999999994, 4503599627370495.5,
                     -4503599627370495.5, 4503599627370496.0, 9007199254740993.0, 0x1p63, -0x1p63, 0x1p63 - 1024, -0x1p63 + 1024,
                     -0x1p63 - 2048, 0x1p64, -0x1p64, 0x1p64 + 4096, 0x1.fffffffffffffp1023, -0x1.fffffffffffffp1023, 1e19, -1e19,
                     1e300, -1e300, 0x1p-1074, -0x1p-1074, 0x1p-1022, 1e-300, INFINITY, -INFINITY, NAN, -NAN, 0x1p116, 0x1.8p117 };
  for (size_t k = 0; k < sizeof fixed / sizeof fixed[0]; k++) one(fixed[k]);
  for (int b = 0; b < 1100; b++) {   /* every exponent: the value, its neighbours, a half above */
    double x = ldexp(1.0, b - 60);
    one(x); one(-x); one(nextafter(x, 0)); one(-nextafter(x, 0)); one(nextafter(x, INFINITY)); one(x + 0.5); one(-x - 0.5);
  }
  for (long k = 0; k < 1000000; k++) {
    uint64_t u = next(); double x; memcpy(&x, &u, sizeof x);
    if (k % 4 == 0) { x = ldexp((double)(int64_t)next(), (int)(next() % 100) - 60); }   /* (most of them near the integers' ends) */
    one(x);
  }
  printf("whole_test: %ld reals, %d failures\n", checked, failures);
  return failures != 0;
#endif
}
