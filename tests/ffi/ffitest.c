/* ffitest.c - C functions for the tests of the foreign interface (the programs of tests/ffi; spec/foreign_interface.md 3.1):
   what the C library has no function for.  Truth values, the short integers, 128-bit integers, long double,
   arguments beyond the registers of every class, results whose register holds more than the result's type, and a
   function with a visible effect and no result.  Built by `make check-ffi` into a shared library that the programs
   name in a link pragmat. */
#include <stdbool.h>
#include <stdint.h>

/* truth values */
bool ffitest_not(bool b) { return !b; }
bool ffitest_majority(bool a, bool b, bool c) { return (a && b) || (a && c) || (b && c); }
int32_t ffitest_count_true(bool a, bool b, bool c, bool d) { return a + b + c + d; }

/* the short integers and words, each read by its own type */
int8_t ffitest_neg8(int8_t x) { return (int8_t)-x; }
int16_t ffitest_neg16(int16_t x) { return (int16_t)-x; }
uint8_t ffitest_not8(uint8_t x) { return (uint8_t)~x; }
uint16_t ffitest_not16(uint16_t x) { return (uint16_t)~x; }
int64_t ffitest_sum_short(int8_t a, int16_t b, int32_t c, uint8_t d, uint16_t e, uint32_t f) { return (int64_t)a + b + c + d + e + f; }
uint32_t ffitest_next_char(uint32_t c) { return c + 1; }

/* an argument register read whole: the caller has extended a short argument as its type says */
int64_t ffitest_register(int64_t r) { return r; }
/* a result register with every bit above the low half set: only the bits of the result's type count */
int64_t ffitest_dirty(int64_t low) { return (int64_t)0xA5A5A5A500000000 | low; }

/* 128-bit integers and words */
__int128 ffitest_mul128(__int128 a, __int128 b) { return a * b; }
__int128 ffitest_neg128(__int128 a) { return -a; }
unsigned __int128 ffitest_shl128(unsigned __int128 a, int32_t n) { return a << n; }
int64_t ffitest_high128(__int128 a) { return (int64_t)(a >> 64); }
__int128 ffitest_wide_of(int64_t high, uint64_t low) { return ((__int128)high << 64) | low; }
/* five integers, then a 128-bit one for which one register is left (it goes to the stack whole), then an integer
   that takes that register */
__int128 ffitest_split128(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, __int128 w, int64_t f) {
  return w + a + 2 * b + 3 * c + 4 * d + 5 * e + 1000 * (__int128)f;
}

/* long double: arguments on the stack, the result on the x87 stack */
long double ffitest_third(long double x) { return x / 3; }
long double ffitest_muladd(long double a, long double b, long double c) { return a * b + c; }
long double ffitest_long_of(double x, int32_t n) { return (long double)x / n; }
double ffitest_double_of(long double x) { return (double)x; }
long double ffitest_mixed_long(int32_t i, long double a, double d, long double b, float f, __int128 w) {
  return i + 2 * a + 3 * d + 4 * b + 5 * f + 6 * (long double)w;
}

/* beyond the registers: ten integers, eleven doubles, and the classes mixed */
int64_t ffitest_ints10(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, int64_t h, int64_t i,
                       int64_t j) {
  return a + 2 * b + 3 * c + 4 * d + 5 * e + 6 * f + 7 * g + 8 * h + 9 * i + 10 * j;
}
double ffitest_reals11(double a, double b, double c, double d, double e, double f, double g, double h, double i, double j,
                       double k) {
  return a + 2 * b + 3 * c + 4 * d + 5 * e + 6 * f + 7 * g + 8 * h + 9 * i + 10 * j + 11 * k;
}
double ffitest_mixed20(int32_t i1, double d1, float f1, int64_t i2, double d2, int16_t i3, float f2, double d3, int8_t i4,
                       double d4, uint32_t i5, float f3, double d5, int64_t i6, float f4, int64_t i7, double d6, float f5,
                       bool b1, double d7) {
  return i1 + 2 * d1 + 3 * f1 + 4 * i2 + 5 * d2 + 6 * i3 + 7 * f2 + 8 * d3 + 9 * i4 + 10 * d4 + 11.0 * i5 + 12 * f3 + 13 * d5 +
         14 * i6 + 15 * f4 + 16 * i7 + 17 * d6 + 18 * f5 + 19 * b1 + 20 * d7;
}

/* an effect and no result */
static int64_t counted;
void ffitest_count(int64_t n) { counted += n; }
int64_t ffitest_counted(void) { return counted; }
