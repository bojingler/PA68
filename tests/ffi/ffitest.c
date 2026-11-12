/* ffitest.c - C functions for the tests of the foreign interface (the programs of tests/ffi; spec/foreign_interface.md 3.1):
   what the C library has no function for.  Truth values, the short integers, 128-bit integers, long double,
   arguments beyond the registers of every class, results whose register holds more than the result's type, and a
   function with a visible effect and no result.  Built by `make check-ffi` into a shared library that the programs
   name in a link pragmat. */
#include <stdbool.h>
#include <stddef.h>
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

/* an argument of sixteen bytes on the stack lies at a multiple of sixteen: after an odd number of stack words a word is
   left out (the seventh integer is one word; the ninth double likewise) */
int64_t ffitest_pad128(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, __int128 w) {
  return (int64_t)(w >> 64) * 1000 + (int64_t)w + g + (a + b + c + d + e + f - 21);
}
int64_t ffitest_pad80(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, long double x) {
  return (int64_t)(x * 8) + g + (a + b + c + d + e + f - 21);
}
long double ffitest_pad_mixed(double d1, double d2, double d3, double d4, double d5, double d6, double d7, double d8, double d9,
                              long double x, int64_t i1, int64_t i2, int64_t i3, int64_t i4, int64_t i5, int64_t i6, int64_t i7,
                              __int128 w, int64_t i8, long double y) {
  return d1 + d2 + d3 + d4 + d5 + d6 + d7 + d8 + 100 * d9 + 1000 * x + (long double)(i1 + i2 + i3 + i4 + i5 + i6) + 10000 * (long double)i7 +
         100000 * (long double)w + 1000000 * (long double)i8 + 10000000 * y;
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

/* the stack at a call: the platform's convention has it at a multiple of sixteen bytes when the call is made, and a C
   compiler builds on that (aligned stores of vector registers). Each function yields the bytes by which it was called
   out of step, 0 when the caller kept the convention, whatever went to the stack before the call: nothing, three
   integral arguments, a row's three words with a long double */
#define OUT_OF_STEP ((int64_t)((uintptr_t)__builtin_frame_address(0) & 15))
__attribute__((noinline, optimize("no-omit-frame-pointer"))) int64_t ffitest_out_of_step(void) { return OUT_OF_STEP; }
__attribute__((noinline, optimize("no-omit-frame-pointer"))) int64_t ffitest_out_of_step9(int64_t a, int64_t b, int64_t c, int64_t d,
                                                                                          int64_t e, int64_t f, int64_t g, int64_t h,
                                                                                          int64_t i) {
  return OUT_OF_STEP + 100 * (a + b + c + d + e + f + g + h + i - 45);
}
__attribute__((noinline, optimize("no-omit-frame-pointer"))) int64_t ffitest_out_of_step_row(const int64_t *e, size_t n, ptrdiff_t stride,
                                                                                             long double x, int64_t g) {
  (void)e;
  (void)stride;
  return OUT_OF_STEP + 100 * ((int64_t)n - 3 + (int64_t)x - 2 + g - 7);
}

/* floats that are no finite numbers (0 an infinity, 1 the negative one, 2 no number), as a result and through a pointer,
   and the bits of a float */
float ffitest_float_special(int32_t which) { return which == 0 ? __builtin_inff() : which == 1 ? -__builtin_inff() : __builtin_nanf(""); }
void ffitest_float_special_at(float *p, int32_t which) { *p = ffitest_float_special(which); }
int32_t ffitest_float_bits(float x) {
  int32_t bits;
  __builtin_memcpy(&bits, &x, sizeof bits);
  return bits;
}
double ffitest_double_special(int32_t which) { return which == 0 ? __builtin_inf() : which == 1 ? -__builtin_inf() : __builtin_nan(""); }

/* a function that keeps truth in bytes of any value, and one that yields and stores any code for a character */
void ffitest_set_byte(uint8_t *p, uint8_t v) { *p = v; }
void ffitest_fill_bytes(uint8_t *e, size_t n, ptrdiff_t stride, uint8_t v) {
  for (size_t k = 0; k < n; k++) e[(ptrdiff_t)k * stride] = (uint8_t)(v + k);
}
uint32_t ffitest_code(uint32_t c) { return c; }
void ffitest_set_code(uint32_t *p, uint32_t v) { *p = v; }

/* an effect and no result */
static int64_t counted;
void ffitest_count(int64_t n) { counted += n; }
int64_t ffitest_counted(void) { return counted; }

/* names (spec 4.1): the function reads and writes what its pointer refers to; a nil name is a null pointer */
void ffitest_bump(int8_t *a, int16_t *b, int32_t *c, int64_t *d, __int128 *e, uint8_t *f, uint16_t *g, uint32_t *h,
                  unsigned __int128 *i) {
  *a = (int8_t)(*a + 1);
  *b = (int16_t)(*b + 2);
  *c += 3;
  *d += 4;
  *e += 5;
  *f = (uint8_t)(*f + 6);
  *g = (uint16_t)(*g + 7);
  *h += 8;
  *i <<= 9;
}
void ffitest_divide(float *f, double *d, long double *l) {
  *f /= 2;
  *d /= 4;
  *l /= 8;
}
void ffitest_flip(bool *b, uint32_t *c) {
  *b = !*b;
  *c += 1;
}
void ffitest_swap(int64_t *a, int64_t *b) {
  int64_t t = *a;
  *a = *b;
  *b = t;
}
/* through two pointers that may be one: the place gains eleven then */
void ffitest_add_to_both(int64_t *a, int64_t *b) {
  *a += 1;
  *b += 10;
}
/* 1 for a null pointer; any other pointer gets the value */
int32_t ffitest_set(int64_t *p, int64_t v) {
  if (!p) return 1;
  *p = v;
  return 0;
}

/* rows (spec 3.1): the first element, the number of elements, the stride in elements */
int64_t ffitest_sum(const int64_t *e, size_t n, ptrdiff_t stride) {
  int64_t s = 0;
  for (size_t k = 0; k < n; k++) s += e[(ptrdiff_t)k * stride];
  return s;
}
double ffitest_dot(const double *a, size_t na, ptrdiff_t sa, const double *b, size_t nb, ptrdiff_t sb) {
  double s = 0;
  for (size_t k = 0; k < na && k < nb; k++) s += a[(ptrdiff_t)k * sa] * b[(ptrdiff_t)k * sb];
  return s;
}
int64_t ffitest_count_char(const uint32_t *e, size_t n, ptrdiff_t stride, uint32_t c) {
  int64_t found = 0;
  for (size_t k = 0; k < n; k++) found += e[(ptrdiff_t)k * stride] == c;
  return found;
}
/* 1000 for a null pointer, else the number of elements */
int64_t ffitest_length(const int8_t *e, size_t n, ptrdiff_t stride) {
  (void)stride;
  return e ? (int64_t)n : 1000 + (int64_t)n;
}
/* the function writes the elements: of a row behind a name */
void ffitest_scale(double *e, size_t n, ptrdiff_t stride, double f) {
  for (size_t k = 0; k < n; k++) e[(ptrdiff_t)k * stride] *= f;
}
void ffitest_reverse(int32_t *e, size_t n, ptrdiff_t stride) {
  for (size_t k = 0; k < n / 2; k++) {
    int32_t t = e[(ptrdiff_t)k * stride];
    e[(ptrdiff_t)k * stride] = e[(ptrdiff_t)(n - 1 - k) * stride];
    e[(ptrdiff_t)(n - 1 - k) * stride] = t;
  }
}
void ffitest_fill(int16_t *e, size_t n, ptrdiff_t stride, int16_t first) {
  for (size_t k = 0; k < n; k++) e[(ptrdiff_t)k * stride] = (int16_t)(first + (int16_t)k);
}
void ffitest_upper(uint32_t *e, size_t n, ptrdiff_t stride) {
  for (size_t k = 0; k < n; k++)
    if (e[(ptrdiff_t)k * stride] >= 'a' && e[(ptrdiff_t)k * stride] <= 'z') e[(ptrdiff_t)k * stride] -= 32;
}
long double ffitest_sum_long(const long double *e, size_t n, ptrdiff_t stride) {
  long double s = 0;
  for (size_t k = 0; k < n; k++) s += e[(ptrdiff_t)k * stride];
  return s;
}
void ffitest_negate_wide(__int128 *e, size_t n, ptrdiff_t stride) {
  for (size_t k = 0; k < n; k++) e[(ptrdiff_t)k * stride] = -e[(ptrdiff_t)k * stride];
}
void ffitest_toggle(bool *e, size_t n, ptrdiff_t stride) {
  for (size_t k = 0; k < n; k++) e[(ptrdiff_t)k * stride] = !e[(ptrdiff_t)k * stride];
}
/* a name and a row at once: when the name is an element of the row, the sum sees what was written through the name */
int64_t ffitest_first_and_row(int64_t *first, const int64_t *e, size_t n, ptrdiff_t stride) {
  *first += 100;
  return ffitest_sum(e, n, stride);
}
/* two rows that may be one storage: every element of the first gets the element of the second added that lies as far
   from its row's end (so the function reads what it has written when the rows share elements) */
void ffitest_add_rows(int64_t *a, size_t na, ptrdiff_t sa, const int64_t *b, size_t nb, ptrdiff_t sb) {
  for (size_t k = 0; k < na && k < nb; k++) a[(ptrdiff_t)k * sa] += b[(ptrdiff_t)(nb - 1 - k) * sb];
}
/* rows among other arguments, beyond the registers: two rows are six integral arguments already */
double ffitest_rows_mixed(int32_t i, const double *a, size_t na, ptrdiff_t sa, double x, const int64_t *b, size_t nb, ptrdiff_t sb,
                          int64_t j, const float *c, size_t nc, ptrdiff_t sc, double y) {
  double s = i + x + (double)j + y;
  for (size_t k = 0; k < na; k++) s += a[(ptrdiff_t)k * sa];
  for (size_t k = 0; k < nb; k++) s += 2.0 * (double)b[(ptrdiff_t)k * sb];
  for (size_t k = 0; k < nc; k++) s += 3.0 * c[(ptrdiff_t)k * sc];
  return s;
}
