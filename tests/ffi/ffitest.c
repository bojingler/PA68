/* ffitest.c - C functions for the tests of the foreign interface (the programs of tests/ffi; spec/foreign_interface.md 3.1):
   what the C library has no function for.  Truth values, the short integers, 128-bit integers, long double,
   arguments beyond the registers of every class, results whose register holds more than the result's type, and a
   function with a visible effect and no result; and (at the end) functions that read every byte they are given, the
   padding of structures and the six bytes behind a long double included.  Built by `make check-ffi` into a shared
   library that the programs name in a link pragmat. */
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

/* ---- structures by value and names of structures (spec 3.1): the C struct with the platform's layout ----
   The convention classifies a structure of at most sixteen bytes by its eightbytes: integral, real, or (a lone long
   double) the x87 stack as a result; a larger one, and any other with a long double in it, lies in memory.  One
   structure for every class and size that is treated in a way of its own. */
struct s_ints { int64_t a, b; };                         /* two integer registers */
struct s_reals { double x, y; };                         /* two real registers: also what COMPL is */
struct s_int_real { int64_t n; double x; };              /* an integer register and a real one */
struct s_real_int { double x; int64_t n; };              /* a real one and an integer one */
struct s_floats { float a, b; };                         /* eight bytes: two floats in one real register */
struct s_floats3 { float a, b, c; };                     /* twelve bytes: two real registers */
struct s_float_int { float a; int32_t n; };              /* eight bytes of both kinds: an integer register */
struct s_floats_int { float a, b; int32_t n; };          /* twelve bytes: a real register, then an integer one */
struct s_ints_float { int32_t m, n; float a; };          /* twelve bytes: an integer register, then a real one */
struct s_small { int8_t a; bool t; uint16_t c; };        /* four bytes */
struct s_byte { uint8_t b; };                            /* one byte */
struct s_three { uint8_t a, b, c; };                     /* three bytes */
struct s_five { uint8_t a, b, c, d, e; };                /* five bytes */
struct s_six { int16_t a, b, c; };                       /* six bytes */
struct s_seven { uint8_t a, b, c, d, e, f, g; };         /* seven bytes */
struct s_big { int64_t a, b, c; };                       /* twenty-four bytes: memory */
struct s_long { long double x; };                        /* a lone long double: memory as an argument, the x87 stack as a result */
struct s_long_in { struct s_long inner; };               /* the same, one level down */
struct s_long_and { long double x; int32_t n; };         /* thirty-two bytes at an alignment of sixteen: memory */
struct s_wide { __int128 w; };                           /* two integer registers, aligned at sixteen where it lies in memory */
struct s_wide_and { __int128 w; int8_t t; };             /* memory, aligned at sixteen */
struct s_nested { struct s_floats f; struct s_small s; int16_t n; };   /* sixteen bytes: a real register and an integer one */
struct s_flags { bool a; uint8_t n; bool b; };           /* truth values among other bytes */
struct s_text { uint32_t c; bool t; };                   /* a character */
struct s_handle { uint64_t address; };                   /* what FOREIGN is: one word */

/* by value, in registers */
int64_t ffitest_s_ints(struct s_ints p) { return p.a + 1000 * p.b; }
double ffitest_s_reals(struct s_reals p) { return p.x + 1000 * p.y; }
double ffitest_s_int_real(struct s_int_real p) { return (double)p.n + 1000 * p.x; }
double ffitest_s_real_int(struct s_real_int p) { return p.x + 1000 * (double)p.n; }
double ffitest_s_floats(struct s_floats p) { return (double)p.a + 1000 * (double)p.b; }
double ffitest_s_floats3(struct s_floats3 p) { return (double)p.a + 1000 * (double)p.b + 1000000 * (double)p.c; }
double ffitest_s_float_int(struct s_float_int p) { return (double)p.a + 1000 * (double)p.n; }
double ffitest_s_floats_int(struct s_floats_int p) { return (double)p.a + 1000 * (double)p.b + 1000000 * (double)p.n; }
double ffitest_s_ints_float(struct s_ints_float p) { return (double)p.m + 1000 * (double)p.n + 1000000 * (double)p.a; }
int64_t ffitest_s_small(struct s_small p) { return p.a + 1000 * (int64_t)p.t + 1000000 * (int64_t)p.c; }
int64_t ffitest_s_bytes(struct s_byte one, struct s_three three, struct s_five five, struct s_six six, struct s_seven seven) {
  return one.b + 2 * (three.a + three.b + three.c) + 3 * (five.a + five.b + five.c + five.d + five.e) + 5 * (six.a + six.b + six.c) +
         7 * (seven.a + seven.b + seven.c + seven.d + seven.e + seven.f + seven.g);
}
int64_t ffitest_s_wide(struct s_wide p) { return (int64_t)(p.w >> 64) * 1000 + (int64_t)p.w; }
double ffitest_s_nested(struct s_nested p) { return (double)p.f.a + 10 * (double)p.f.b + 100 * p.s.a + 1000 * p.s.t + 10000 * p.s.c + 100000 * p.n; }
/* by value, in memory */
int64_t ffitest_s_big(struct s_big p) { return p.a + 1000 * p.b + 1000000 * p.c; }
long double ffitest_s_long(struct s_long p) { return p.x * 2; }
long double ffitest_s_long_and(struct s_long_and p) { return p.x * p.n; }
int64_t ffitest_s_wide_and(struct s_wide_and p) { return (int64_t)(p.w >> 64) * 1000 + (int64_t)p.w + 1000000 * p.t; }
/* the registers run out: five integers and a structure of two integral eightbytes (one register is left: the
   structure goes to the stack whole, the integer behind it takes the register); seven reals and a structure of two
   real eightbytes likewise; and a structure of both kinds when only its integer register is lacking */
int64_t ffitest_s_split_ints(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, struct s_ints p, int64_t f) {
  return a + 2 * b + 3 * c + 4 * d + 5 * e + 100 * p.a + 10000 * p.b + 1000000 * f;
}
double ffitest_s_split_reals(double a, double b, double c, double d, double e, double f, double g, struct s_reals p, double h) {
  return a + b + c + d + e + f + g + 100 * p.x + 10000 * p.y + 1000000 * h;
}
double ffitest_s_split_mixed(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, struct s_int_real p, double x,
                             struct s_real_int q) {
  return (double)(a + b + c + d + e + f) + 100 * (double)p.n + 10000 * p.x + 1000000 * x + 10000000 * q.x + 100000000 * (double)q.n;
}
/* in memory after an odd number of stack words: a structure aligned at sixteen is put at a multiple of sixteen */
long double ffitest_s_padded(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, struct s_long_and p,
                             struct s_big q, struct s_wide_and r) {
  return (long double)(a + b + c + d + e + f - 21) + g + 10 * p.x + 100 * p.n + 1000 * (long double)(q.a + q.b + q.c) +
         10000 * (long double)r.w + 100000 * r.t;
}
/* as results: out of the registers of every class, the x87 stack, memory */
struct s_ints ffitest_s_make_ints(int64_t a, int64_t b) { return (struct s_ints){a, b}; }
struct s_reals ffitest_s_make_reals(double x, double y) { return (struct s_reals){x, y}; }
struct s_int_real ffitest_s_make_int_real(int64_t n, double x) { return (struct s_int_real){n, x}; }
struct s_real_int ffitest_s_make_real_int(double x, int64_t n) { return (struct s_real_int){x, n}; }
struct s_floats ffitest_s_make_floats(float a, float b) { return (struct s_floats){a, b}; }
struct s_floats3 ffitest_s_make_floats3(float a, float b, float c) { return (struct s_floats3){a, b, c}; }
struct s_float_int ffitest_s_make_float_int(float a, int32_t n) { return (struct s_float_int){a, n}; }
struct s_floats_int ffitest_s_make_floats_int(float a, float b, int32_t n) { return (struct s_floats_int){a, b, n}; }
struct s_ints_float ffitest_s_make_ints_float(int32_t m, int32_t n, float a) { return (struct s_ints_float){m, n, a}; }
struct s_small ffitest_s_make_small(int8_t a, bool t, uint16_t c) { return (struct s_small){a, t, c}; }
struct s_byte ffitest_s_make_byte(uint8_t b) { return (struct s_byte){b}; }
struct s_three ffitest_s_make_three(uint8_t a) { return (struct s_three){a, (uint8_t)(a + 1), (uint8_t)(a + 2)}; }
struct s_five ffitest_s_make_five(uint8_t a) { return (struct s_five){a, (uint8_t)(a + 1), (uint8_t)(a + 2), (uint8_t)(a + 3), (uint8_t)(a + 4)}; }
struct s_six ffitest_s_make_six(int16_t a) { return (struct s_six){a, (int16_t)(a - 1), (int16_t)(a - 2)}; }
struct s_seven ffitest_s_make_seven(uint8_t a) {
  return (struct s_seven){a, (uint8_t)(a + 1), (uint8_t)(a + 2), (uint8_t)(a + 3), (uint8_t)(a + 4), (uint8_t)(a + 5), (uint8_t)(a + 6)};
}
struct s_big ffitest_s_make_big(int64_t a) { return (struct s_big){a, 2 * a, 3 * a}; }
struct s_long ffitest_s_make_long(long double x) { return (struct s_long){x / 3}; }
struct s_long_in ffitest_s_make_long_in(long double x) { return (struct s_long_in){{x / 7}}; }
struct s_long_and ffitest_s_make_long_and(long double x, int32_t n) { return (struct s_long_and){x / 3, n}; }
struct s_wide ffitest_s_make_wide(int64_t high, uint64_t low) { return (struct s_wide){((__int128)high << 64) | low}; }
struct s_wide_and ffitest_s_make_wide_and(int64_t high, uint64_t low, int8_t t) { return (struct s_wide_and){((__int128)high << 64) | low, t}; }
struct s_nested ffitest_s_make_nested(float a, int8_t b, uint16_t c, int16_t n) { return (struct s_nested){{a, a / 2}, {b, b > 0, c}, n}; }
/* a structure in, a structure out; and with the registers of the result's place in use: a result in memory takes the
   first integer register for its address */
struct s_real_int ffitest_s_turn(struct s_int_real p) { return (struct s_real_int){p.x, p.n}; }
struct s_big ffitest_s_grow(struct s_big p, int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f) {
  return (struct s_big){p.a + a + b, p.b + c + d, p.c + e + 100 * f};
}
/* names of structures: a pointer, read and written; the nil name is the null pointer */
void ffitest_s_scale(struct s_reals *p, double k) {
  if (p) {
    p->x *= k;
    p->y *= k;
  }
}
int32_t ffitest_s_null(const struct s_big *p) { return p == 0; }
void ffitest_s_update(struct s_nested *p, struct s_long_and *q, struct s_wide_and *r) {
  p->f.b = p->f.a * 4;
  p->s.t = !p->s.t;
  p->n = (int16_t)(p->n + 1);
  q->x = q->x * 2;
  q->n += 1;
  r->w = r->w * 3;
  r->t = (int8_t)-r->t;
}
/* a structure and a name of one of its fields are one storage: the second line sees what the first wrote */
int64_t ffitest_s_alias(struct s_ints *p, int64_t *b) {
  *b += 1;
  p->b *= 2;
  return *b;
}
/* a structure of one field and a name of that field: one storage, and as large as each other */
int64_t ffitest_s_alias_one(uint8_t *b, struct s_byte *p) {
  *b = (uint8_t)(*b + 1);
  p->b = (uint8_t)(p->b * 2);
  return *b;
}
/* an array of structures that travel in memory: read and written */
int64_t ffitest_s_big_array(struct s_big *first, size_t n) {
  int64_t sum = 0;
  for (size_t k = 0; k < n; k++) {
    sum += first[k].a + 10 * first[k].b + 100 * first[k].c;
    first[k].c += 1000;
  }
  return sum;
}
/* an array of structures: a pointer to the first and a count beside it; and the row of one field with it, at the
   stride of the structure: the function writes through the one and reads through the other */
double ffitest_s_array(const struct s_int_real *first, size_t n) {
  double sum = 0;
  for (size_t k = 0; k < n; k++) sum += (double)first[k].n * first[k].x;
  return sum;
}
void ffitest_s_fill(struct s_floats_int *first, size_t n) {
  for (size_t k = 0; k < n; k++) first[k] = (struct s_floats_int){(float)k + 0.5f, (float)k * 2, (int32_t)(100 + k)};
}
double ffitest_s_field_row(struct s_int_real *first, size_t count, const double *x, size_t n, ptrdiff_t stride) {
  double sum = 0;
  for (size_t k = 0; k < count; k++) first[k].x += 1;
  for (size_t k = 0; k < n; k++) sum = sum * 10 + x[(ptrdiff_t)k * stride];
  return sum + 100000 * (double)stride * (double)sizeof(double) / (double)sizeof(struct s_int_real);
}
/* truth values and a character inside a structure: whatever byte the function leaves counts as TRUE when it is not zero */
struct s_flags ffitest_s_flags(uint8_t a, uint8_t b) {
  struct s_flags r;
  __builtin_memset(&r, 0, sizeof r);
  __builtin_memcpy(&r.a, &a, 1);
  r.n = 7;
  __builtin_memcpy(&r.b, &b, 1);
  return r;
}
void ffitest_s_flags_at(struct s_flags *p, uint8_t a, uint8_t b) { *p = ffitest_s_flags(a, b); }
int64_t ffitest_s_flags_of(struct s_flags p) {
  uint8_t a, b;
  __builtin_memcpy(&a, &p.a, 1);
  __builtin_memcpy(&b, &p.b, 1);
  return a + 10 * p.n + 1000 * b;
}
struct s_text ffitest_s_text(struct s_text p) { return (struct s_text){p.c + 1, !p.t}; }
struct s_text ffitest_s_text_code(uint32_t code) { return (struct s_text){code, true}; }
/* a handle: one word, as a pointer travels; the memory behind it is the C side's own (spec 4.2) */
static int64_t handle_cell[4];
struct s_handle ffitest_s_cell(int32_t k) { return (struct s_handle){(uint64_t)(uintptr_t)&handle_cell[k & 3]}; }
void ffitest_s_store(struct s_handle h, int64_t v) { *(int64_t *)(uintptr_t)h.address = v; }
int64_t ffitest_s_follow(struct s_handle h) { return *(const int64_t *)(uintptr_t)h.address; }
/* the stack at a call with a structure in memory before it */
__attribute__((noinline, optimize("no-omit-frame-pointer"))) int64_t ffitest_out_of_step_struct(struct s_big p, struct s_long_and q,
                                                                                                int64_t g) {
  return OUT_OF_STEP + 100 * (p.a + p.b + p.c - 6 + (int64_t)q.x - 2 + q.n - 5 + g - 7);
}

/* ---- C objects (spec 2.1): a program reads one as a value, or takes its name and reads and writes through it ---- */
int32_t ffitest_o_count = 7;
int64_t ffitest_o_word = -5;
double ffitest_o_ratio = 1.5;
float ffitest_o_float = 0.25f;
long double ffitest_o_long = 2.5L;
__int128 ffitest_o_wide = 1000;
bool ffitest_o_flag = true;
uint32_t ffitest_o_char = 'a';
uint8_t ffitest_o_byte = 200;
struct s_int_real ffitest_o_pair = {3, 0.5};
struct s_nested ffitest_o_nested = {{1.0f, 2.0f}, {3, true, 4}, 5};
const char *ffitest_o_text = "a text of C";
/* the C side reads them all, and changes them all */
double ffitest_o_sum(void) {
  return ffitest_o_count + 10.0 * (double)ffitest_o_word + 100 * ffitest_o_ratio + 1000 * (double)ffitest_o_float + 10000 * (double)ffitest_o_long +
         (double)ffitest_o_wide + 100000 * ffitest_o_flag + ffitest_o_char + ffitest_o_byte + (double)ffitest_o_pair.n + ffitest_o_pair.x +
         (double)ffitest_o_nested.f.a + (double)ffitest_o_nested.f.b + ffitest_o_nested.s.a + ffitest_o_nested.s.t + ffitest_o_nested.s.c + ffitest_o_nested.n;
}
void ffitest_o_step(void) {
  ffitest_o_count += 1;
  ffitest_o_word *= 2;
  ffitest_o_ratio += 0.25;
  ffitest_o_float *= 2;
  ffitest_o_long /= 2;
  ffitest_o_wide <<= 70;
  ffitest_o_flag = !ffitest_o_flag;
  ffitest_o_char += 1;
  ffitest_o_byte = (uint8_t)(ffitest_o_byte + 100);
  ffitest_o_pair.n += 10;
  ffitest_o_pair.x *= 2;
  ffitest_o_nested.f.b = ffitest_o_nested.f.a * 8;
  ffitest_o_nested.s.t = !ffitest_o_nested.s.t;
  ffitest_o_nested.n = (int16_t)(ffitest_o_nested.n + 1);
}
/* a name of an object given to a function is the object's own address: both ways of reaching it are one storage */
int32_t ffitest_o_is_count(const int32_t *p) { return p == &ffitest_o_count; }
int32_t ffitest_o_is_pair_x(const double *p) { return p == &ffitest_o_pair.x; }
int32_t ffitest_o_add(int32_t *p, int32_t n) {
  *p += n;
  ffitest_o_count += 100;
  return *p;
}
double ffitest_o_field(double *x, struct s_int_real *whole) {
  *x += 1;
  whole->n += 1;
  return ffitest_o_pair.x * 100 + (double)ffitest_o_pair.n;
}
/* a truth value with another byte than 0 or 1 in it */
void ffitest_o_flag_byte(uint8_t v) { __builtin_memcpy(&ffitest_o_flag, &v, 1); }
/* ---- (X75) constants: objects in storage that cannot be written; a program reads them and calls functions beside them ---- */
const int32_t ffitest_k_count = 41;
const int64_t ffitest_k_word = -600613;
const double ffitest_k_ratio = 2.75;
const float ffitest_k_float = 0.125f;
const long double ffitest_k_long = 6.5L;
const long double ffitest_k_tenth = 0.1L;   /* no binary64 holds it */
const __int128 ffitest_k_wide = 3000;
const bool ffitest_k_flag = true;
/* (X139, D83) a function that writes into the row it is given, and one that only reads a truth value through a name */
int64_t ffitest_scribble(uint32_t *e, size_t n, ptrdiff_t stride) { (void) stride; if (n > 0) e[0] = 'X'; return (int64_t) n; }
/* (X153) C's array through its first element: n values written from there (tests/ffi/lend_reference.a68; the reference engine
   lends one element of sixteen bytes where the call does not lend the row, so n of at most four is safe there) */
void ffitest_fill_from(int32_t *first, int32_t n, int32_t v) { for (int32_t k = 0; k < n; k++) first[k] = v + k; }
/* (X153) row values among many arguments, for a hole marked BLOCKING (tests/ffi/written_blocking_args.a68): seven integers
   before a row (the seventh on the stack), one behind it; and two rows in one call.  A sum that tells every argument
   apart, and a write into each row's first element (lost: the rows are values) */
int64_t ffitest_many_rows(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, uint32_t *row, size_t n, ptrdiff_t st, int64_t h) {
  int64_t s = a + 2 * b + 3 * c + 4 * d + 5 * e + 6 * f + 7 * g + 8 * h + (int64_t)n * 100 + (n > 0 ? row[0] : 0) * 1000 + (n > 1 ? row[st] : 0) * 100000;
  if (n > 0) row[0] = 'Z';
  return s;
}
int64_t ffitest_two_rows(uint32_t *r1, size_t n1, ptrdiff_t s1, int64_t k, uint32_t *r2, size_t n2, ptrdiff_t s2) {
  (void)s1; (void)s2;
  int64_t v = (n1 > 0 ? r1[0] : 0) * 1000 + (n2 > 0 ? r2[0] : 0) + k * 1000000 + (int64_t)(n1 * 10 + n2);
  if (n1 > 0) r1[0] = 'Y';
  if (n2 > 0) r2[0] = 'W';
  return v;
}
bool ffitest_peek(const bool *b) { return *b; }
const uint32_t ffitest_k_char = 'k';
const uint8_t ffitest_k_byte = 201;
const struct s_int_real ffitest_k_pair = {9, 0.75};
const struct s_nested ffitest_k_nested = {{1.5f, 2.5f}, {6, true, 7}, 8};
int64_t ffitest_k_twice(int64_t v) { return 2 * v; }

#include <unistd.h>
/* ---- (F6b-2) functions that wait, for the constituents of a parallel clause: each reads a byte from a descriptor first (the
   test writes it when the function is to go on) and looks at what it was lent, or at an object, only then ---- */
int64_t ffitest_w_sum(int32_t fd, const int64_t *e, size_t n, ptrdiff_t stride) {
  uint8_t b = 0;
  if (read(fd, &b, 1) != 1) return -1;
  int64_t s = b;
  for (size_t i = 0; i < n; i++) s += e[(ptrdiff_t)i * stride];
  return s;
}
int64_t ffitest_w_add(int32_t fd, int64_t *p) {
  uint8_t b = 0;
  if (read(fd, &b, 1) != 1) return -1;
  *p += b;
  return *p;
}
int64_t ffitest_w_word(int32_t fd) {
  uint8_t b = 0;
  if (read(fd, &b, 1) != 1) return -1;
  return ffitest_o_word + b;
}
int64_t ffitest_w_put(int32_t fd, uint8_t b) { return write(fd, &b, 1); }
/* more stack than a constituent has (256 MiB): the end of the stack inside a call that may wait */
__attribute__((noinline)) int64_t ffitest_w_deep(int64_t n) {
  volatile char pad[65536];
  pad[0] = (char)n; pad[65535] = (char)(n >> 8);
  return n == 0 ? 0 : ffitest_w_deep(n - 1) + pad[0] + pad[65535];
}

#include <string.h>
/* ---- (X100; spec 3.1, decision D72) the bytes of a C representation that are no value: the padding between and behind the
   fields of a structure, the six bytes of a long double beyond its ten.  A C function sees zeros there.  The functions
   below read all that they are given: the argument registers whole, the words of an argument on the stack, every
   byte of a structure parameter and behind a pointer.  Some are declared here with other parameters than the
   program gives them, on purpose: two registers where the program gives a structure of sixteen bytes, words on the
   stack behind six integers where it gives a structure in memory or a long double.  So the caller's bytes are read
   as the convention hands them over, and no copy that a C compiler makes of a parameter stands between ---- */
int64_t ffitest_p_bytes(const void *p, int32_t n) {          /* a sum that tells which byte holds what */
  const unsigned char *b = p; uint64_t s = 0;
  for (int32_t k = 0; k < n; k++) s = (s * 131 + b[k]) % 1000000007;
  return (int64_t)s;
}
static int64_t p_bits(double d) { int64_t w; memcpy(&w, &d, 8); return w; }
/* the eightbytes of a structure of at most sixteen bytes, in the registers of their classes */
int64_t ffitest_p_first(int64_t first, int64_t second) { (void)second; return first; }
int64_t ffitest_p_second(int64_t first, int64_t second) { (void)first; return second; }
int64_t ffitest_p_real_first(double first, double second) { (void)second; return p_bits(first); }
int64_t ffitest_p_real_second(double first, double second) { (void)first; return p_bits(second); }
int64_t ffitest_p_any_word(int64_t word, double real) { (void)real; return word; }
int64_t ffitest_p_any_real(int64_t word, double real) { (void)word; return p_bits(real); }
/* an argument in memory: its words on the stack, behind six integers that take the registers */
#define P_SIX int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f
#define P_SIX_SUM (a + 2 * b + 3 * c + 4 * d + 5 * e + 6 * f - 91)
int64_t ffitest_p_stack2(P_SIX, uint64_t w0, uint64_t w1) { uint64_t w[2] = { w0, w1 }; return ffitest_p_bytes(w, 16) + P_SIX_SUM; }
int64_t ffitest_p_stack4(P_SIX, uint64_t w0, uint64_t w1, uint64_t w2, uint64_t w3) { uint64_t w[4] = { w0, w1, w2, w3 }; return ffitest_p_bytes(w, 32) + P_SIX_SUM; }
int64_t ffitest_p_stack5(P_SIX, uint64_t w0, uint64_t w1, uint64_t w2, uint64_t w3, uint64_t w4) {
  uint64_t w[5] = { w0, w1, w2, w3, w4 }; return ffitest_p_bytes(w, 40) + P_SIX_SUM;
}
int64_t ffitest_p_stack6(P_SIX, uint64_t w0, uint64_t w1, uint64_t w2, uint64_t w3, uint64_t w4, uint64_t w5) {
  uint64_t w[6] = { w0, w1, w2, w3, w4, w5 }; return ffitest_p_bytes(w, 48) + P_SIX_SUM;
}
/* structures by their own types, of every size up to fifteen bytes that is no multiple of eight (the last eightbyte
   is not whole) and one in memory: the bytes of the parameter as the function has it */
struct p_inner { int8_t a; int32_t b; };
struct p_outer { struct p_inner i; int8_t t; };                               /* twelve bytes: padding inside the inner one and behind */
struct p_big { int8_t a; int64_t b; int8_t c; int64_t d; int8_t e; };         /* forty bytes: memory */
struct p_three { uint8_t a, b, c; };
struct p_five { struct p_three t; uint8_t d, e; };
struct p_six { int16_t a; int8_t b; int16_t c; };                             /* a byte between */
struct p_seven { struct p_three t, u; uint8_t g; };
struct p_nine { struct p_five f; struct p_three t; uint8_t i; };
struct p_ten { struct p_six s; int16_t d, e; };
struct p_eleven { struct p_five f, g; uint8_t k; };
struct p_twelve { int32_t a; int8_t b; int32_t c; };                          /* three bytes between */
struct p_thirteen { struct p_five f, g; struct p_three t; };
struct p_fourteen { struct p_six s, t; int16_t e; };
struct p_fifteen { struct p_five f, g, h; };
#define P_WHOLE(name) int64_t ffitest_p_##name(struct p_##name s) { return ffitest_p_bytes(&s, (int32_t)sizeof s); }
P_WHOLE(outer) P_WHOLE(big) P_WHOLE(three) P_WHOLE(five) P_WHOLE(six) P_WHOLE(seven) P_WHOLE(nine) P_WHOLE(ten) P_WHOLE(eleven)
P_WHOLE(twelve) P_WHOLE(thirteen) P_WHOLE(fourteen) P_WHOLE(fifteen)
/* stains: up to three runs of bytes behind a pointer get a pattern.  What a C function leaves in lent storage is taken
   as it comes, so the next function that is given the same storage, or a copy of its value, must see zeros again */
void ffitest_p_stain(void *p, int32_t at1, int32_t len1, int32_t at2, int32_t len2, int32_t at3, int32_t len3) {
  memset((char *)p + at1, 0xA5, (size_t)len1); memset((char *)p + at2, 0xA5, (size_t)len2); memset((char *)p + at3, 0xA5, (size_t)len3);
}
/* two objects of this library, one of them a constant, with a pattern in the bytes of a structure that are no value: such
   bytes are the library's own, and nothing writes them when a function is given the object's name */
union p_object { struct { int8_t a; int64_t b; } s; unsigned char bytes[16]; };
union p_object ffitest_p_object = { .bytes = { 5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 9, 0, 0, 0, 0, 0, 0, 0 } };
const union p_object ffitest_p_constant = { .bytes = { 6, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 10, 0, 0, 0, 0, 0, 0, 0 } };
void ffitest_p_stain_row(long double *e, size_t n, ptrdiff_t stride) {   /* the six bytes behind each long double of a row */
  for (size_t k = 0; k < n; k++) memset((char *)&e[(ptrdiff_t)k * stride] + 10, 0xA5, 6);
}
/* the elements of a row of long doubles, sixteen bytes each */
int64_t ffitest_p_row(const long double *e, size_t n, ptrdiff_t stride) {
  uint64_t s = 0;
  for (size_t k = 0; k < n; k++) s = (s * 131 + (uint64_t)ffitest_p_bytes(e + (ptrdiff_t)k * stride, 16)) % 1000000007;
  return (int64_t)s;
}

/* ---- (X100, the row behind the name of one of its elements) C takes an array as a pointer to the first element with the
   number beside it and reads past the element it was given (spec 3.1, 9): the bytes that are no value are zeros in
   every element of the row then.  These functions stain such bytes (what a C function leaves in lent storage is
   taken as it comes), count the stained elements, and read from before the element they are given ---- */
struct q_byte_word { int8_t a; int64_t b; };
void ffitest_q_stain(struct q_byte_word *p, int32_t n) { for (int32_t k = 0; k < n; k++) memset((char *)&p[k] + 1, 0xA5, 7); }
void ffitest_q_stain_long(long double *p, int32_t n) { for (int32_t k = 0; k < n; k++) memset((char *)&p[k] + 10, 0xA5, 6); }
/* the same for any structure: two runs of bytes in each of n elements of so many bytes */
void ffitest_q_stain_runs(void *p, int32_t n, int32_t size, int32_t at1, int32_t len1, int32_t at2, int32_t len2) {
  for (int32_t k = 0; k < n; k++) { memset((char *)p + k * size + at1, 0xA5, (size_t)len1); memset((char *)p + k * size + at2, 0xA5, (size_t)len2); }
}
/* how many of the elements p[first .. last] have a byte that is no value and is not zero */
int32_t ffitest_q_stained(const struct q_byte_word *p, int32_t first, int32_t last) {
  int32_t n = 0;
  for (int32_t k = first; k <= last; k++) { const char *b = (const char *)&p[k]; int any = 0; for (int j = 1; j < 8; j++) any |= b[j]; n += any != 0; }
  return n;
}
int32_t ffitest_q_stained_long(const long double *p, int32_t first, int32_t last) {
  int32_t n = 0;
  for (int32_t k = first; k <= last; k++) { const char *b = (const char *)&p[k]; int any = 0; for (int j = 10; j < 16; j++) any |= b[j]; n += any != 0; }
  return n;
}
/* n bytes from so many bytes before the pointer: the elements before the one that was named */
int64_t ffitest_q_bytes_from(const void *p, int32_t before, int32_t n) { return ffitest_p_bytes((const char *)p - before, n); }
/* waits for a byte from a descriptor, then sums n bytes behind the pointer */
int64_t ffitest_q_wait_bytes(int32_t fd, const void *p, int32_t n) {
  uint8_t b = 0;
  if (read(fd, &b, 1) != 1) return -1;
  return ffitest_p_bytes(p, n) + b;
}
/* ---- (X100, after its first review) whose storage a pass before a call may write.  Objects of this library with a
   pattern in the bytes that are no value, one of each kind a constant (it lies where nothing can be written): a
   function that is handed one, by its name or behind a row that was made of its name, sees it as it lies here,
   and nothing has changed it afterwards ---- */
union w_long { long double wide; unsigned char bytes[16]; };
union w_long ffitest_w_long = { .bytes = { 0, 0, 0, 0, 0, 0, 0, 0xA0, 0x00, 0x40, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5 } };                   /* 2.5 */
const union w_long ffitest_w_long_constant = { .bytes = { 0, 0, 0, 0, 0, 0, 0, 0xE0, 0x00, 0x40, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5 } };    /* 3.5 */
/* a byte and a long double: fifteen bytes between them and six behind */
union w_held { struct { int8_t t; long double x; } s; unsigned char bytes[32]; };
#define W_GAP 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5
union w_held ffitest_w_held = { .bytes = { 4, W_GAP, 0, 0, 0, 0, 0, 0, 0, 0xA0, 0x00, 0x40, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5 } };
const union w_held ffitest_w_held_constant = { .bytes = { 5, W_GAP, 0, 0, 0, 0, 0, 0, 0, 0xE0, 0x00, 0x40, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5 } };
static const unsigned char *w_bytes(int32_t which) {            /* 0, 1: a byte and a word; 2, 3: a long double; 4, 5: a byte and a long double; the odd ones constants */
  switch (which) {
    case 0: return ffitest_p_object.bytes; case 1: return ffitest_p_constant.bytes;
    case 2: return ffitest_w_long.bytes; case 3: return ffitest_w_long_constant.bytes;
    case 4: return ffitest_w_held.bytes; default: return ffitest_w_held_constant.bytes;
  }
}
/* n bytes of an object from the given one, as they lie now: read here, where nobody hands them over */
int64_t ffitest_w_lies(int32_t which, int32_t from, int32_t n) { return ffitest_p_bytes(w_bytes(which) + from, n); }
/* sixteen bytes of an object from the given one with zeros in the run of bytes that are no value: what a function sees that
   is handed the VALUE (a copy) */
int64_t ffitest_w_clean(int32_t which, int32_t from, int32_t gap, int32_t len) {
  unsigned char c[16]; memcpy(c, w_bytes(which) + from, 16); memset(c + gap, 0, (size_t)len);
  return ffitest_p_bytes(c, 16);
}
/* a byte and a word by value: every byte of the parameter */
int64_t ffitest_w_byte_word(struct q_byte_word s) { return ffitest_p_bytes(&s, 16); }
/* the sum that a function yields which is handed this long double by value with zeros behind its ten bytes: worked out here
   from the ten bytes alone */
int64_t ffitest_w_long_model(long double x) { unsigned char c[16]; memset(c, 0, 16); memcpy(c, &x, 10); return ffitest_p_bytes(c, 16); }
/* a byte and a long double by value, every byte of the parameter (thirty-two: handed over in memory), and what that sum is
   for an object of this library with zeros where no value is */
struct w_held_s { int8_t t; long double x; };
int64_t ffitest_w_held_whole(struct w_held_s s) { return ffitest_p_bytes(&s, 32); }
int64_t ffitest_w_held_clean(int32_t which) {
  unsigned char c[32]; memcpy(c, w_bytes(which), 32); memset(c + 1, 0, 15); memset(c + 26, 0, 6);
  return ffitest_p_bytes(c, 32);
}
/* ---- (X153; D72 as the owner decided it, 2026-11-27) objects whose bytes that are no value a program assigns: ffitest_a_stain
   puts 0xA5 into those bytes of the three objects, the program assigns an object (by its identifier, a field of it, or a
   name of it that travels), and the functions ..._left count those bytes that are not zero (tests/ffi/object_padding.a68).
   The values the program assigns come from variables whose such bytes the stain functions for values have stained ---- */
struct a_byte_word { int8_t a; int64_t b; };                                  /* seven bytes behind a */
struct a_outer { int16_t k; struct a_byte_word inner; long double x; };       /* six behind k, inner's seven, eight behind inner, x's six */
struct a_byte_word ffitest_a_pair = {1, 2};
struct a_outer ffitest_a_outer = {3, {4, 5}, 6.0L};
long double ffitest_a_long = 7.0L;
struct a_small { int16_t x; int64_t y; };                                     /* six bytes behind x; no function is given one */
struct a_small ffitest_a_small = {10, 11}, ffitest_a_small_source = {12, 13};
static void a_stain(void *p, size_t from, size_t to) { memset((char *)p + from, 0xA5, to - from); }
static int32_t a_left(const void *p, size_t from, size_t to) {
  int32_t n = 0;
  for (size_t k = from; k < to; k++) n += ((const unsigned char *)p)[k] != 0;
  return n;
}
#define A_INNER offsetof(struct a_outer, inner)
#define A_X offsetof(struct a_outer, x)
static void a_stain_pair(struct a_byte_word *p) { a_stain(p, 1, offsetof(struct a_byte_word, b)); }
static void a_stain_outer(struct a_outer *p) {
  a_stain(p, 2, A_INNER); a_stain(p, A_INNER + 1, A_INNER + offsetof(struct a_byte_word, b));
  a_stain(p, A_INNER + sizeof(struct a_byte_word), A_X); a_stain(p, A_X + 10, sizeof(struct a_outer));
}
void ffitest_a_stain(void) {
  a_stain_pair(&ffitest_a_pair); a_stain_outer(&ffitest_a_outer); a_stain(&ffitest_a_long, 10, 16);
  a_stain(&ffitest_a_small, 2, offsetof(struct a_small, y)); a_stain(&ffitest_a_small_source, 2, offsetof(struct a_small, y));
}
void ffitest_a_stain_pair(struct a_byte_word *p) { a_stain_pair(p); }
void ffitest_a_stain_outer(struct a_outer *p) { a_stain_outer(p); }
void ffitest_a_stain_long(long double *p) { a_stain(p, 10, 16); }
int32_t ffitest_a_pair_left(void) { return a_left(&ffitest_a_pair, 1, offsetof(struct a_byte_word, b)); }
int32_t ffitest_a_outer_left(void) {
  const struct a_outer *p = &ffitest_a_outer;
  return a_left(p, 2, A_INNER) + a_left(p, A_INNER + 1, A_INNER + offsetof(struct a_byte_word, b))
         + a_left(p, A_INNER + sizeof(struct a_byte_word), A_X) + a_left(p, A_X + 10, sizeof(struct a_outer));
}
int32_t ffitest_a_long_left(void) { return a_left(&ffitest_a_long, 10, 16); }
int32_t ffitest_a_small_left(void) { return a_left(&ffitest_a_small, 2, offsetof(struct a_small, y)); }
/* what the values of the objects are for C: a sum that tells them apart (zeros written over a value would show) */
int64_t ffitest_a_values(void) {
  return ffitest_a_pair.a + 10 * ffitest_a_pair.b + 100 * ffitest_a_outer.k + 1000 * ffitest_a_outer.inner.a + 10000 * ffitest_a_outer.inner.b
         + 100000 * (int64_t)(ffitest_a_outer.x * 4) + 1000000 * (int64_t)(ffitest_a_long * 4) + 10000000 * (int64_t)ffitest_a_small.x
         + 100000000 * ffitest_a_small.y;
}
/* (X153, the review's finding A) a function that writes into the first element of a row of integers it is given */
int64_t ffitest_scribble_ints(int64_t *e, size_t n, ptrdiff_t stride) { (void) stride; if (n > 0) e[0] = -9; return (int64_t) n; }
/* (X153, the review's finding B) functions that write the byte 2 into truth values, n of them from the first (a C function
   that keeps true as 2): a row of them, and the two truth fields of a row of structures */
void ffitest_twos(uint8_t *first, int32_t n) { for (int32_t k = 0; k < n; k++) first[k] = 2; }
struct t_flagged { int8_t a; bool t, u; };
void ffitest_twos_in(struct t_flagged *first, int32_t n) {
  for (int32_t k = 0; k < n; k++) { memset(&first[k].t, 2, 1); memset(&first[k].u, 2, 1); }
}
/* (X153, the second review) the first element of a row value, then a write into it (lost: the row is a value;
   tests/ffi/values_kept.a68, values made once before a loop) */
int64_t ffitest_first_scribbled(int64_t *e, size_t n, ptrdiff_t stride) { (void) stride; int64_t f = n > 0 ? e[0] : 0; if (n > 0) e[0] = -9; return f; }
int64_t ffitest_first_scribbled_chars(uint32_t *e, size_t n, ptrdiff_t stride) { (void) stride; int64_t f = n > 0 ? (int64_t) e[0] : 0; if (n > 0) e[0] = 'X'; return f; }
/* (X171, the review of X171a) time on the monotonic clock in milliseconds; a computation that lasts ms milliseconds and
   waits for nothing; a mark one task sets and another computes until it sees (or until ms milliseconds have passed): a
   packed loop must make progress while the pool holds the collector's flag up for a cancellation (tests/ffi/fail_maps_stall.a68) */
#include <time.h>
int64_t ffitest_ms(int64_t unused) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); (void) unused; return (int64_t) t.tv_sec * 1000 + t.tv_nsec / 1000000; }
int64_t ffitest_spin(int64_t ms) { int64_t end = ffitest_ms(0) + ms; while (ffitest_ms(0) < end) ; return 1; }
static volatile int64_t ffitest_seen = 0;
int64_t ffitest_mark(int64_t v) { ffitest_seen = v; return v; }
int64_t ffitest_until(int64_t ms) { int64_t end = ffitest_ms(0) + ms; while (!ffitest_seen && ffitest_ms(0) < end) ; return ffitest_seen; }
/* (X171c) a function compiled at the build's level (x86-64-v4 in a default build) that leaves all ones in every vector
   register System V lets it take: %xmm0 to %xmm15, and %xmm16 to %xmm31 where the processor has AVX-512 (glibc's EVEX
   functions take those as scratch).  A REAL home that lives across a call of it must be stored before the call and taken
   again behind it, or it holds a NaN (tests/ffi/homes.a68).  The high registers only where the build's level has them
   (__AVX512F__): the test library is compiled at the build's level, and check-baseline holds it to that level */
#ifdef __AVX512F__
static void ffitest_ones_high(void) {
  __asm__ volatile ("vpternlogd $0xff, %%zmm16, %%zmm16, %%zmm16\n\tvpternlogd $0xff, %%zmm17, %%zmm17, %%zmm17\n\t"
                    "vpternlogd $0xff, %%zmm18, %%zmm18, %%zmm18\n\tvpternlogd $0xff, %%zmm19, %%zmm19, %%zmm19\n\t"
                    "vpternlogd $0xff, %%zmm20, %%zmm20, %%zmm20\n\tvpternlogd $0xff, %%zmm21, %%zmm21, %%zmm21\n\t"
                    "vpternlogd $0xff, %%zmm22, %%zmm22, %%zmm22\n\tvpternlogd $0xff, %%zmm23, %%zmm23, %%zmm23\n\t"
                    "vpternlogd $0xff, %%zmm24, %%zmm24, %%zmm24\n\tvpternlogd $0xff, %%zmm25, %%zmm25, %%zmm25\n\t"
                    "vpternlogd $0xff, %%zmm26, %%zmm26, %%zmm26\n\tvpternlogd $0xff, %%zmm27, %%zmm27, %%zmm27\n\t"
                    "vpternlogd $0xff, %%zmm28, %%zmm28, %%zmm28\n\tvpternlogd $0xff, %%zmm29, %%zmm29, %%zmm29\n\t"
                    "vpternlogd $0xff, %%zmm30, %%zmm30, %%zmm30\n\tvpternlogd $0xff, %%zmm31, %%zmm31, %%zmm31\n\tvzeroupper"
                    ::: "xmm16", "xmm17", "xmm18", "xmm19", "xmm20", "xmm21", "xmm22", "xmm23",
                        "xmm24", "xmm25", "xmm26", "xmm27", "xmm28", "xmm29", "xmm30", "xmm31");
}
#endif
double ffitest_clobber_vectors(double x) {
  __asm__ volatile ("pcmpeqd %%xmm1, %%xmm1\n\tpcmpeqd %%xmm2, %%xmm2\n\tpcmpeqd %%xmm3, %%xmm3\n\tpcmpeqd %%xmm4, %%xmm4\n\t"
                    "pcmpeqd %%xmm5, %%xmm5\n\tpcmpeqd %%xmm6, %%xmm6\n\tpcmpeqd %%xmm7, %%xmm7\n\tpcmpeqd %%xmm8, %%xmm8\n\t"
                    "pcmpeqd %%xmm9, %%xmm9\n\tpcmpeqd %%xmm10, %%xmm10\n\tpcmpeqd %%xmm11, %%xmm11\n\tpcmpeqd %%xmm12, %%xmm12\n\t"
                    "pcmpeqd %%xmm13, %%xmm13\n\tpcmpeqd %%xmm14, %%xmm14\n\tpcmpeqd %%xmm15, %%xmm15"
                    ::: "xmm1", "xmm2", "xmm3", "xmm4", "xmm5", "xmm6", "xmm7", "xmm8", "xmm9", "xmm10", "xmm11", "xmm12", "xmm13", "xmm14", "xmm15");
#ifdef __AVX512F__
  ffitest_ones_high();
#endif
  return x + 0.5;
}

/* (X215) functions that are given routines and call them back (spec/foreign_interface.md 4.4): once, n times folding the
   results, until one answers nonzero (the C loop D120's pending value stops), with pointers to the function's own locals,
   with every class of the convention as parameters and results (a float, a long double, a 128-bit integer, a byte, a
   truth value, a character, structures in real registers, in both kinds, in memory), with more arguments than the
   registers hold, and one that keeps the pointer for a later call */
/* the stack below the caller, where the frame of the routine's adapter will lie, filled with a byte: what an adapter
   leaves unwritten there is that byte (zeros for a name's scope, 0x5a for a structure's padding) */
static __attribute__((noinline)) void ffitest_fill_below(unsigned char v) { volatile unsigned char b[8192]; for (int i = 0; i < 8192; i++) b[i] = v; }
int64_t ffitest_apply(int64_t (*f)(int64_t), int64_t x) { return f(x); }
int64_t ffitest_fold(int64_t (*f)(int64_t, int64_t), int64_t n) { int64_t acc = 0; for (int64_t i = 1; i <= n; i++) acc = f(acc, i); return acc; }
static int64_t ffitest_stopped_at;
int64_t ffitest_stop_on(int64_t n, int32_t (*f)(int64_t)) { int64_t k = 0; while (k < n) { k++; if (f(k)) break; } ffitest_stopped_at = k; return k; }
int64_t ffitest_last_stop(void) { return ffitest_stopped_at; }
int64_t ffitest_visit(int64_t n, void (*f)(int64_t *, int64_t)) {
  int64_t a[16] = {0}; int64_t s = 0;
  if (n > 16) n = 16;
  for (int64_t i = 0; i < n; i++) { ffitest_fill_below(0); f(&a[i], i); }
  for (int64_t i = 0; i < n; i++) s = s * 3 + a[i];
  return s;
}
float ffitest_apply_float(float (*f)(float, double), float x) { return f(x, 2.5); }
long double ffitest_apply_ld(long double (*f)(long double), long double x) { return f(x) + 1; }
__int128 ffitest_apply_wide(__int128 (*f)(__int128, int8_t), __int128 x) { return f(x, -3); }
bool ffitest_any(int64_t n, bool (*f)(int64_t, uint32_t)) { for (int64_t i = 0; i < n; i++) if (f(i, (uint32_t)('a' + i))) return true; return false; }
struct ffitest_pt { double x, y; };
struct ffitest_mix { int32_t i; double d; };
struct ffitest_big { int64_t a, b, c; };
double ffitest_points(int64_t n, struct ffitest_pt (*f)(struct ffitest_pt, int64_t)) {
  struct ffitest_pt p = { 1.0, 2.0 };
  for (int64_t i = 0; i < n; i++) p = f(p, i);
  return p.x + 1000.0 * p.y;
}
int64_t ffitest_big_of(struct ffitest_big (*f)(int64_t, struct ffitest_mix), int64_t k) {
  struct ffitest_mix m = { (int32_t)k, (double)k * 0.5 };
  struct ffitest_big b = f(k, m);
  return b.a + 10 * b.b + 100 * b.c;
}
double ffitest_many(double (*f)(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, double, double, double, double, double,
                                double, double, double, double, int8_t)) {
  return f(1, 2, 3, 4, 5, 6, 7, 0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, -9);
}
static int64_t (*ffitest_kept)(int64_t);
void ffitest_keep(int64_t (*f)(int64_t)) { ffitest_kept = f; }
int64_t ffitest_call_kept(int64_t x) { return ffitest_kept ? ffitest_kept(x) : -1; }
/* (X215) a comparison of C's for qsort, by its address: the cost check gives qsort a routine of the program's and this one */
static int64_t ffitest_compared;
static int ffitest_cmp64(const void *a, const void *b) { int64_t x = *(const int64_t *)a, y = *(const int64_t *)b; ffitest_compared++; return (x > y) - (x < y); }
void *ffitest_cmp64_address(void) { return (void *)ffitest_cmp64; }
int64_t ffitest_compared_count(void) { int64_t n = ffitest_compared; ffitest_compared = 0; return n; }
int64_t ffitest_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }
/* (X215) a truth value as C may give it, any byte (3.1: nonzero is TRUE); a row lent whole by its first element, which C
   writes before it calls back and reads after (the routine reads and writes the same row by the program's name); a C loop
   that says on the standard output, by a write of its own, that it came to its end; and two flags between two tasks */
int64_t ffitest_raw_truth(int64_t (*f)(uint8_t)) { return f(2) * 10 + f(0); }
int64_t ffitest_lent_round(int64_t *a, int64_t n, void (*f)(void)) {
  a[2] = 7; f();
  int64_t s = 0; for (int64_t k = 0; k < n; k++) s = s * 1000 + a[k];
  return s;
}
#include <stdio.h>
#include <unistd.h>
int64_t ffitest_stop_on_say(int64_t n, int32_t (*f)(int64_t)) {
  int64_t k = 0; while (k < n) { k++; if (f(k)) break; }
  char text[64]; int l = snprintf(text, sizeof text, "stop_on_say came to its end at %lld\n", (long long)k);
  if (write(1, text, (size_t)l) < 0) { }
  return k;
}
static volatile int ffitest_flag_a, ffitest_flag_b;
int64_t ffitest_set_a(int64_t v) { ffitest_flag_a = (int)v; return v; }
int64_t ffitest_wait_a_set_b(int64_t ms) { int64_t end = ffitest_ms(0) + ms; while (!ffitest_flag_a && ffitest_ms(0) < end) ; ffitest_flag_b = 1; return ffitest_flag_a; }
int64_t ffitest_flag_b_seen(int64_t unused) { (void)unused; return ffitest_flag_b; }
/* (X215) the bytes of a routine's result that are no value (D72, spec 3.1): a structure with padding in registers and one in
   memory (a structure that is one long double comes back on the x87 stack, where there are none).  The C function calls
   each through a type of the same class without padding (two integral words; three words in memory), so that it reads
   every byte the routine gave and not what its own copy of a structure would keep (a C compiler may store the fields
   alone), and counts the bytes that are not zero there, for each of the two */
struct ffitest_w2 { uint64_t w[2]; };
struct ffitest_w3 { uint64_t w[3]; };
int64_t ffitest_result_pads(void *f, void *g) {
  int64_t bad_p = 0, bad_q = 0, sum = 0;
  for (int64_t k = 1; k <= 3; k++) {
    ffitest_fill_below(0x5a); struct ffitest_w2 p = ((struct ffitest_w2 (*)(int64_t))f)(k);
    ffitest_fill_below(0x5a); struct ffitest_w3 q; memset(&q, 0x5a, sizeof q); q = ((struct ffitest_w3 (*)(int64_t))g)(k);
    const unsigned char *bp = (const unsigned char *)&p, *bq = (const unsigned char *)&q;
    for (int i = 1; i < 8; i++) bad_p += bp[i] != 0;
    for (int i = 1; i < 8; i++) bad_q += bq[i] != 0;
    sum += (int8_t)bp[0] + (int64_t)p.w[1] + (int8_t)bq[0] + (int64_t)q.w[1] + (int64_t)q.w[2];
  }
  return (bad_p * 100 + bad_q) * 1000 + sum;
}
/* (X215c) a function that gives a routine its own pointer: release callback given the trampoline of a call */
int64_t ffitest_call_self(int64_t (*f)(int64_t)) { return f((int64_t)(intptr_t)f); }
/* (X215d) callbacks from threads of the C library's own: n calls on each of several threads at once, joined before the
   function returns (a call that waits for them: the program marks it BLOCKING); and a durable callback called later by a
   thread of its own, while the program goes on, until the program asks for the sum */
#include <pthread.h>
struct ffitest_tjob { int64_t (*f)(int64_t); int64_t n, base, sum; };
static void *ffitest_tbody(void *p) { struct ffitest_tjob *j = p; for (int64_t k = 1; k <= j->n; k++) j->sum += j->f(j->base + k); return NULL; }
int64_t ffitest_on_threads(int64_t (*f)(int64_t), int64_t threads, int64_t n) {
  struct ffitest_tjob jobs[16]; pthread_t th[16]; int64_t started = 0, s = 0;
  if (threads > 16) threads = 16;
  for (int64_t k = 0; k < threads; k++) { jobs[k] = (struct ffitest_tjob){ f, n, 1000 * k, 0 }; if (pthread_create(&th[k], NULL, ffitest_tbody, &jobs[k]) == 0) started++; else break; }
  for (int64_t k = 0; k < started; k++) { pthread_join(th[k], NULL); s += jobs[k].sum; }
  return started == threads ? s : -1;
}
static pthread_t ffitest_ticker; static struct ffitest_tjob ffitest_tick_job; static int ffitest_ticking;
int64_t ffitest_tick_start(int64_t (*f)(int64_t), int64_t n) {
  ffitest_tick_job = (struct ffitest_tjob){ f, n, 0, 0 };
  ffitest_ticking = pthread_create(&ffitest_ticker, NULL, ffitest_tbody, &ffitest_tick_job) == 0;
  return ffitest_ticking;
}
int64_t ffitest_tick_wait(void) { if (ffitest_ticking) { pthread_join(ffitest_ticker, NULL); ffitest_ticking = 0; } return ffitest_tick_job.sum; }
/* (X215d) whether the function goes on, behind a callback, on the thread it began on (C's thread-locals, errno, locks held) */
int64_t ffitest_same_thread(int64_t (*f)(int64_t), int64_t n) {
  pthread_t me = pthread_self(); int64_t s = 0, same = 1;
  for (int64_t k = 1; k <= n; k++) { s += f(k); same &= pthread_equal(me, pthread_self()) != 0; }
  return same ? s : -s;
}
/* (X215d) a loop that stops where its callback answers nonzero, then work deep on its stack for a while (it fills what lies
   below its frame: where the callbacks' frames were) before it returns */
static __attribute__((noinline)) int64_t ffitest_deep(int64_t n) {
  volatile unsigned char b[1024]; for (int i = 0; i < 1024; i++) b[i] = 0x5a;
  if (n == 0) { struct timespec t = { 0, 20000000 }; nanosleep(&t, NULL); return b[7]; }
  return ffitest_deep(n - 1) + b[n % 1024];
}
int64_t ffitest_stop_then_deep(int64_t n, int32_t (*f)(int64_t)) {
  int64_t k = 0; while (k < n) { k++; if (f(k)) break; }
  ffitest_stopped_at = k;
  int64_t d = ffitest_deep(64);
  ffitest_flag_b = 1;   /* (the program's collections may end now) */
  return d > 0 ? k : -k;
}
int64_t ffitest_flags_clear(int64_t unused) { (void)unused; ffitest_flag_a = ffitest_flag_b = 0; return 0; }

/* (X215, the first review of X215a and X215b, build/validation/x215/review/REPORT.md) the functions of its tests: a C function
   that keeps values in the callee-saved registers across its calls of a routine, as a C compiler does at -O2 (F1); two
   names of one storage given to a routine (F3); a trampoline kept by one call and called from another task's call (F4);
   flags between the units of a DPAR (F5); a call that is given one routine and calls the pointer kept from an earlier
   call (F6); truth values as any byte inside structures C passes by value (F7) */
#include <pthread.h>
__attribute__((noinline)) int64_t ffitest_pressure(int64_t n, int32_t (*f)(int64_t)) {
  uint64_t a = 1, b = 2, c = 3, d = 4, e = 5, g = 6;
  for (int64_t k = 1; k <= n; k++) {
    int32_t r = f(k);
    a += (uint64_t)k + (uint64_t)r; b ^= a * 3; c = c * 5 + b; d -= c * 7; e += d ^ a; g += e * b;
  }
  uint64_t s = a ^ b ^ c ^ d ^ e ^ g;
  char t[96]; int l = snprintf(t, sizeof t, "pressure: %llu\n", (unsigned long long)s);
  if (write(1, t, (size_t)l) < 0) { }
  return (int64_t)(s & 0xffff);
}
int64_t ffitest_alias(int64_t (*f)(int64_t *, int64_t *)) { int64_t a = 1; int64_t r = f(&a, &a); return a * 1000 + r; }
int64_t ffitest_elem(int64_t *row, int64_t n, int64_t (*f)(int64_t *, int64_t)) { (void)n; int64_t r = f(&row[1], n); return row[1] * 1000 + r; }
int64_t ffitest_global = 0;
int64_t ffitest_global_ptr(int64_t (*f)(int64_t *)) { ffitest_global = 3; int64_t r = f(&ffitest_global); return ffitest_global * 10000 + r; }
static int64_t (*ffitest_held_cb)(int64_t); static volatile int ffitest_held_state;
int64_t ffitest_hold_and_call(int64_t (*f)(int64_t), int64_t x) { ffitest_held_cb = f; int64_t r = f(x); ffitest_held_cb = NULL; return r; }
int64_t ffitest_hold_and_wait(int64_t (*f)(int64_t), int64_t ms) {   /* (marked BLOCKING by the program) keeps the pointer and waits */
  ffitest_held_cb = f; __atomic_store_n(&ffitest_held_state, 1, __ATOMIC_SEQ_CST);
  int64_t end = ffitest_ms(0) + ms; while (__atomic_load_n(&ffitest_held_state, __ATOMIC_SEQ_CST) != 2 && ffitest_ms(0) < end) { }
  ffitest_held_cb = NULL; return ffitest_held_state;
}
int64_t ffitest_held_ready(int64_t unused) { (void)unused; return __atomic_load_n(&ffitest_held_state, __ATOMIC_SEQ_CST) == 1; }
int64_t ffitest_call_held(int64_t x) {   /* waits until a pointer is held (a while at most), then calls it */
  int64_t end = ffitest_ms(0) + 20000; while (__atomic_load_n(&ffitest_held_state, __ATOMIC_SEQ_CST) != 1 && !ffitest_held_cb && ffitest_ms(0) < end) { }
  int64_t r = ffitest_held_cb ? ffitest_held_cb(x) : -1;
  __atomic_store_n(&ffitest_held_state, 2, __ATOMIC_SEQ_CST); return r;
}
static volatile int64_t ffitest_flags[16];
int64_t ffitest_flag_set(int64_t i) { __atomic_store_n(&ffitest_flags[i & 15], 1, __ATOMIC_SEQ_CST); return i; }
int64_t ffitest_flag_get(int64_t i) { return __atomic_load_n(&ffitest_flags[i & 15], __ATOMIC_SEQ_CST); }
int64_t ffitest_flag_wait(int64_t i) { int64_t end = ffitest_ms(0) + 20000; while (!__atomic_load_n(&ffitest_flags[i & 15], __ATOMIC_SEQ_CST) && ffitest_ms(0) < end) { } return ffitest_flags[i & 15]; }
int64_t ffitest_sleep_ms(int64_t ms) { struct timespec t = { ms / 1000, (ms % 1000) * 1000000 }; nanosleep(&t, NULL); return ms; }
int64_t ffitest_call_then_sleep(int64_t (*f)(int64_t), int64_t x, int64_t ms) {   /* (marked BLOCKING by the program) calls back, then sleeps before it returns */
  int64_t r = f(x); ffitest_sleep_ms(ms); return r;
}
int64_t ffitest_fold3(int64_t n, int64_t (*f)(int64_t)) {   /* every result folded: s * 3 + f(k), said on the standard output */
  int64_t s = 0; for (int64_t k = 1; k <= n; k++) s = s * 3 + f(k);
  char t[64]; int l = snprintf(t, sizeof t, "fold3: %lld\n", (long long)s); if (write(1, t, (size_t)l) < 0) { } return s;
}
int64_t ffitest_kept_with(int64_t (*g)(int64_t), int64_t x) { (void)g; return ffitest_kept ? ffitest_kept(x) : -1; }
struct ffitest_tb { uint8_t b; double d; uint8_t c; };
struct ffitest_tb2 { uint8_t b, c; };
int64_t ffitest_raw_struct(int64_t (*f)(struct ffitest_tb, struct ffitest_tb2, uint8_t)) {
  struct ffitest_tb s = { 2, 1.5, 0 }; struct ffitest_tb2 t = { 0x80, 3 };
  return f(s, t, 0xfe);
}

/* (X215, the second review of X215c and X215d, build/validation/x215/review_cd/REPORT.md) the functions of its tests */
#include <stdatomic.h>
/* whether a request of a thread the runtime does not know is queued for the main thread: the compiled runtime's count or the
   reference engine's (rt/c/pa68ffi.c).  Weak references: the linker exports the counts of a program that links this
   library, the reference engine exports its own; where neither is seen (-1), a while instead */
extern _Atomic int64_t pa_cb_requests __attribute__((weak)), pa_ffi_requests __attribute__((weak));
static int64_t ffitest_queued(void) {
  if (!&pa_cb_requests && !&pa_ffi_requests) return -1;
  return (&pa_cb_requests ? atomic_load(&pa_cb_requests) : 0) + (&pa_ffi_requests ? atomic_load(&pa_ffi_requests) : 0);
}
static void ffitest_until_queued(void) {   /* until the request is queued (a while, where the counts cannot be seen) */
  int64_t end = ffitest_ms(0) + 20000;
  for (;;) { int64_t q = ffitest_queued(); if (q < 0) { struct timespec t = { 0, 200000000 }; nanosleep(&t, NULL); return; } if (q > 0 || ffitest_ms(0) > end) return; }
}
/* F1: a call on its way.  A thread takes the entry from the stub's slot as the stub's jump does (rt/c/pa68ffi.c: the slot lies a
   page behind the stub, the record at 0, the entry at 8), says so, and waits; the program releases the trampoline meanwhile;
   then the thread goes on as the jump goes on: into the entry with the slot in r10 (the record is read there) */
int64_t ffitest_r10_call(void *entry, void *slot, int64_t x);
__asm__(".text\n\t.globl ffitest_r10_call\n\t.type ffitest_r10_call, @function\nffitest_r10_call:\n\t"
        "movq %rsi, %r10\n\tmovq %rdi, %rax\n\tmovq %rdx, %rdi\n\tjmp *%rax\n\t.size ffitest_r10_call, .-ffitest_r10_call\n");
static void *ffitest_way_stub; static _Atomic int ffitest_way_state; static int64_t ffitest_way_result; static pthread_t ffitest_way_th;
static void *ffitest_way_body(void *p) {
  (void)p; char *slot = (char *)ffitest_way_stub + 4096; void *entry = __atomic_load_n((void **)(slot + 8), __ATOMIC_ACQUIRE);
  atomic_store(&ffitest_way_state, 1);
  while (atomic_load(&ffitest_way_state) != 2) { }
  ffitest_way_result = ffitest_r10_call(entry, slot, 7);
  return NULL;
}
int64_t ffitest_way_start(void *stub) { ffitest_way_stub = stub; atomic_store(&ffitest_way_state, 0); return pthread_create(&ffitest_way_th, NULL, ffitest_way_body, NULL) == 0; }
int64_t ffitest_way_read(void) { while (atomic_load(&ffitest_way_state) != 1) { } return 1; }
int64_t ffitest_way_finish(void) { atomic_store(&ffitest_way_state, 2); pthread_join(ffitest_way_th, NULL); return ffitest_way_result; }
/* F3: a thread calls a trampoline and waits in the queue (say it once it is queued); the program meanwhile ends 1024 others */
static int64_t (*ffitest_q_f)(int64_t); static int64_t ffitest_q_x, ffitest_q_result; static _Atomic int ffitest_q_asked; static pthread_t ffitest_q_th;
static void *ffitest_q_body(void *p) { (void)p; atomic_store(&ffitest_q_asked, 1); ffitest_q_result = ffitest_q_f(ffitest_q_x); return NULL; }
int64_t ffitest_q_start(int64_t (*f)(int64_t), int64_t x) { ffitest_q_f = f; ffitest_q_x = x; atomic_store(&ffitest_q_asked, 0); return pthread_create(&ffitest_q_th, NULL, ffitest_q_body, NULL) == 0; }
int64_t ffitest_q_queued(void) { while (!atomic_load(&ffitest_q_asked)) { } ffitest_until_queued(); return 1; }
int64_t ffitest_q_join(void) { pthread_join(ffitest_q_th, NULL); return ffitest_q_result; }
/* F2, F5: threads that call kept trampolines, each after a delay; whether each has asked */
static int64_t (*ffitest_later_f[4])(int64_t); static _Atomic int ffitest_later_asked[4]; static pthread_t ffitest_later_th[4]; static int ffitest_later_n;
struct ffitest_later_job { int i; int64_t ms; };
static struct ffitest_later_job ffitest_later_jobs[4];
static void *ffitest_later_body(void *p) {
  struct ffitest_later_job *j = p;
  if (j->ms > 0) { struct timespec t = { j->ms / 1000, (j->ms % 1000) * 1000000 }; nanosleep(&t, NULL); }
  atomic_store(&ffitest_later_asked[j->i], 1);
  (void)ffitest_later_f[j->i](j->i + 1);
  return NULL;
}
int64_t ffitest_later_keep(int64_t i, int64_t (*f)(int64_t)) { ffitest_later_f[i & 3] = f; return 0; }
int64_t ffitest_later_start(int64_t i, int64_t ms) {
  ffitest_later_jobs[i & 3] = (struct ffitest_later_job){ (int)(i & 3), ms }; atomic_store(&ffitest_later_asked[i & 3], 0);
  return pthread_create(&ffitest_later_th[ffitest_later_n++], NULL, ffitest_later_body, &ffitest_later_jobs[i & 3]) == 0;
}
int64_t ffitest_later_asked_now(int64_t i) { return atomic_load(&ffitest_later_asked[i & 3]); }
int64_t ffitest_later_queued(int64_t i) { while (!atomic_load(&ffitest_later_asked[i & 3])) { } ffitest_until_queued(); return 1; }
__attribute__((pure)) int64_t ffitest_later_kick(int64_t i) { return ffitest_later_start(i, 0) + ffitest_later_queued(i); }   /* (from a task: the program marks it PURE) */
int64_t ffitest_later_join(void) { for (int k = 0; k < ffitest_later_n; k++) pthread_join(ffitest_later_th[k], NULL); ffitest_later_n = 0; return 0; }
/* F6: a thread calls a trampoline, then writes a line of its own on descriptor 1 at once, then calls a second one */
static int64_t (*ffitest_say_f)(int64_t), (*ffitest_say_g)(int64_t); static pthread_t ffitest_say_th;
static void *ffitest_say_body(void *p) {
  (void)p; int64_t r = ffitest_say_f(2);
  char text[64]; int l = snprintf(text, sizeof text, "C thread after the callback: %lld\n", (long long)r);
  if (write(1, text, (size_t)l) < 0) { }
  (void)ffitest_say_g(r);
  return NULL;
}
int64_t ffitest_say_start(int64_t (*f)(int64_t), int64_t (*g)(int64_t)) { ffitest_say_f = f; ffitest_say_g = g; return pthread_create(&ffitest_say_th, NULL, ffitest_say_body, NULL) == 0; }
int64_t ffitest_say_join(void) { pthread_join(ffitest_say_th, NULL); return 0; }
/* the first review's F8: a function that holds a lock while it calls its routine, and says how its call ended; a second call
   while the lock is held (a call left in the middle) says so */
static pthread_mutex_t ffitest_locked_mu = PTHREAD_MUTEX_INITIALIZER;
int64_t ffitest_locked(int64_t (*f)(int64_t), int64_t x) {
  char t[96]; int l;
  if (pthread_mutex_trylock(&ffitest_locked_mu) != 0) { l = snprintf(t, sizeof t, "locked: the lock is held by a call left in the middle\n"); if (write(1, t, (size_t)l) < 0) { } return -1; }
  int64_t r = f(x);
  pthread_mutex_unlock(&ffitest_locked_mu);
  l = snprintf(t, sizeof t, "locked: done %lld\n", (long long)r); if (write(1, t, (size_t)l) < 0) { }
  return r;
}
/* F4, F7: a thread held until the program says go (so that its request comes where the transcript says), then until its
   request is queued */
static _Atomic int ffitest_q_go;
static void *ffitest_qh_body(void *p) {
  (void)p; while (!atomic_load(&ffitest_q_go)) { struct timespec t = { 0, 1000000 }; nanosleep(&t, NULL); }
  atomic_store(&ffitest_q_asked, 1); ffitest_q_result = ffitest_q_f(ffitest_q_x); return NULL;
}
int64_t ffitest_q_held_start(int64_t (*f)(int64_t), int64_t x) {
  ffitest_q_f = f; ffitest_q_x = x; atomic_store(&ffitest_q_asked, 0); atomic_store(&ffitest_q_go, 0);
  return pthread_create(&ffitest_q_th, NULL, ffitest_qh_body, NULL) == 0;
}
int64_t ffitest_q_go_queued(void) { atomic_store(&ffitest_q_go, 1); return ffitest_q_queued(); }
/* F12: the standard input becomes a pipe whose line comes only once a callback has said so (ffitest_late_seen): a read that is
   no wait for callbacks never gets its line */
static int ffitest_late_fd[2]; static _Atomic int ffitest_late_said;
static void *ffitest_late_body(void *p) {
  (void)p; while (!atomic_load(&ffitest_late_said)) { struct timespec t = { 0, 1000000 }; nanosleep(&t, NULL); }
  if (write(ffitest_late_fd[1], "hello\n", 6) < 0) { }
  close(ffitest_late_fd[1]); return NULL;
}
int64_t ffitest_late_stdin(void) {
  pthread_t th; atomic_store(&ffitest_late_said, 0);
  if (pipe(ffitest_late_fd) != 0 || dup2(ffitest_late_fd[0], 0) < 0) return 0;
  close(ffitest_late_fd[0]);
  if (pthread_create(&th, NULL, ffitest_late_body, NULL) != 0) return 0;
  pthread_detach(th); return 1;
}
int64_t ffitest_late_seen(void) { atomic_store(&ffitest_late_said, 1); return 1; }
/* F3: the same, from inside the call the routine is given to: the thread has taken the entry when the call returns */
int64_t ffitest_way_in_call(void *f) { ffitest_way_start(f); return ffitest_way_read(); }
/* (X229) a thread of the library's own that allocates from the program's collector by naming its entry (found where the
   process exports it, as the interactive engine does; -1 where it does not): the thread allocates n blocks and ends */
#include <dlfcn.h>
typedef void *(*ffitest_alloc_fn)(size_t, uintptr_t, size_t);
static int64_t ffitest_alloc_n;
static void *ffitest_alloc_body(void *p) { ffitest_alloc_fn f = (ffitest_alloc_fn)p; for (int64_t k = 0; k < ffitest_alloc_n; k++) (void)f(48, 1, 0); return NULL; }
int64_t ffitest_thread_allocates(int64_t n) {
  ffitest_alloc_fn f = (ffitest_alloc_fn)dlsym((void *)0, "pa68_gc_alloc");   /* (RTLD_DEFAULT, which needs _GNU_SOURCE before the first header) */
  if (!f) return -1;
  ffitest_alloc_n = n; pthread_t t;
  if (pthread_create(&t, NULL, ffitest_alloc_body, (void *)f) != 0) return -2;
  pthread_join(t, NULL);
  return n;
}
/* (X257) what C receives of three routines, one of which yields a structure: said on the standard output by a write of its
   own (the pending values of a hole, one unit a routine, and zeros where none is given) */
int64_t ffitest_three_say(int64_t (*f)(int64_t), int64_t (*g)(int64_t), struct ffitest_pt (*h)(int64_t), int64_t x) {
  int64_t a = f(x), b = g(x); struct ffitest_pt p = h(x);
  char text[96]; int l = snprintf(text, sizeof text, "C received %lld, %lld and (%.1f, %.1f)\n", (long long)a, (long long)b, p.x, p.y);
  if (write(1, text, (size_t)l) < 0) { }
  return a + b;
}
/* (X257) stop_on for a program with an open book: what the file NAME holds when the loop has ended, behind the callback */
int64_t ffitest_stop_on_file(const char *name, int64_t n, int32_t (*f)(int64_t)) {
  int64_t k = 0; while (k < n) { k++; if (f(k)) break; }
  FILE *file = fopen(name, "r"); long size = -1;
  if (file) { if (fseek(file, 0, SEEK_END) == 0) size = ftell(file); fclose(file); }
  char text[96]; int l = snprintf(text, sizeof text, "stop_on_file came to its end at %lld, the file has %ld bytes\n", (long long)k, size);
  if (write(1, text, (size_t)l) < 0) { }
  return k;
}
/* (X271) an argument behind the six integral registers, its whole word read: the caller has extended a short one there too */
int64_t ffitest_seventh(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g) { return a + b + c + d + e + f == 21 ? g : 0; }
/* (X271) what C receives of a routine at its second call, by the class of its result, kept as a number: a pending value where the routine jumps out there */
static int64_t second_seen;
int64_t ffitest_second_seen(void) { return second_seen; }
#define SECOND(NAME, TYPE, NUMBER) int64_t ffitest_second_##NAME(TYPE (*f)(int64_t)) { f(1); TYPE v = f(2); return second_seen = (int64_t)(NUMBER); }
SECOND(int8, int8_t, v)
SECOND(char, uint32_t, v)
SECOND(bool, bool, v)
SECOND(float, float, v * 1000)
SECOND(real, double, v * 1000)
SECOND(long, long double, v * 1000)
SECOND(wide, __int128, (v >> 64) * 10 + (int64_t)v)
SECOND(bits, uint64_t, v)
/* (X271) ffitest_fill_from for an operator, which has two operands */
void ffitest_fill_three(int32_t *p, int32_t first) { ffitest_fill_from(p, 3, first); }
/* (X271) names that C gives a callback: of a constant whose bytes that are no value are not zeros, in storage that nothing can write; of the
   program's own storage, which the function stains first; of an object.  How many of those bytes are not zeros is what the counters yield */
struct ffitest_gpad { int8_t a; int64_t b; };
struct ffitest_gdeep { struct ffitest_gpad p; long double x; };
static const union { unsigned char c[32]; long double align; } ffitest_g_const = { {
  1, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xC0, 0xFF, 0x3F, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5, 0xA5 } };
struct ffitest_gpad ffitest_g_object = { 3, 30 };
static int64_t ffitest_g_nonzero(const void *p, int64_t from, int64_t to) { int64_t k = 0; for (int64_t i = from; i < to; i++) k += ((const unsigned char *)p)[i] != 0; return k; }
int64_t ffitest_g_dirty(const struct ffitest_gpad *p, int64_t n) { int64_t k = 0; for (int64_t i = 0; i < n; i++) k += ffitest_g_nonzero(&p[i], 1, 8); return k; }
int64_t ffitest_g_dirty_long(const long double *e, int64_t n, int64_t st) { int64_t k = 0; for (int64_t i = 0; i < n; i++) k += ffitest_g_nonzero(&e[i * st], 10, 16); return k; }
int64_t ffitest_g_dirty_deep(const struct ffitest_gdeep *d) { return ffitest_g_dirty(&d->p, 1) + ffitest_g_dirty_long(&d->x, 1, 1); }
void ffitest_g_stain(struct ffitest_gpad *p, int64_t n) { for (int64_t i = 0; i < n; i++) memset((char *)&p[i] + 1, 0xA5, 7); }
int64_t ffitest_g_on_const(void (*f)(const struct ffitest_gdeep *)) { const struct ffitest_gdeep *d = (const void *)&ffitest_g_const; f(d); return ffitest_g_dirty_deep(d); }
int64_t ffitest_g_of_const(int64_t (*f)(const struct ffitest_gdeep *)) { return f((const void *)&ffitest_g_const); }
static void *ffitest_g_thread(void *f) { ffitest_g_on_const((void (*)(const struct ffitest_gdeep *))f); return NULL; }
int64_t ffitest_g_on_thread(void (*f)(const struct ffitest_gdeep *)) { pthread_t t; if (pthread_create(&t, NULL, ffitest_g_thread, (void *)f) != 0) return -1; pthread_join(t, NULL); return ffitest_g_dirty_deep((const void *)&ffitest_g_const); }
void ffitest_g_on_own(struct ffitest_gpad *p, int64_t n, void (*f)(struct ffitest_gpad *)) { ffitest_g_stain(p, n); f(p); }
void ffitest_g_each(struct ffitest_gpad *p, int64_t n, void (*f)(struct ffitest_gpad *, int64_t)) { for (int64_t i = 0; i < n; i++) f(&p[i], i + 1); }
int64_t ffitest_g_into(void (*f)(struct ffitest_gpad *, int64_t *)) { ffitest_g_object.a = 3; ffitest_g_object.b = 30; f(&ffitest_g_object, &ffitest_g_object.b); return ffitest_g_object.a * 1000 + ffitest_g_object.b; }
/* the routine is called, then a truth value of every element is written as another byte than 0 or 1 */
void ffitest_g_twos_behind(unsigned char *p, int64_t n, int64_t (*f)(int64_t)) { f(1); for (int64_t i = 0; i < n; i++) p[i] = 2; }
/* (X271) two calls that are out at once with one storage: each waits for a flag (ffitest_flag_wait) that the other, or a third call, sets */
int64_t ffitest_g_sum(const int64_t *p, int64_t n) { int64_t s = 0; for (int64_t i = 0; i < n; i++) s = s * 100 + p[i]; return s; }
int64_t ffitest_g_wait_sum(const int64_t *p, int64_t n, int64_t flag) { ffitest_flag_wait(flag); return ffitest_g_sum(p, n); }
int64_t ffitest_g_set_wait_sum(int64_t *p, int64_t v, int64_t set, int64_t flag, int64_t back, int64_t n) { *p = v; ffitest_flag_set(set); ffitest_flag_wait(flag); return ffitest_g_sum(p - back, n); }
int64_t ffitest_g_row_wait_sum(const int64_t *p, int64_t n, int64_t st, int64_t flag) { ffitest_flag_wait(flag); int64_t s = 0; for (int64_t i = 0; i < n; i++) s = s * 100 + p[i * st]; return s; }
int64_t ffitest_flags_clear_all(int64_t unused) { (void)unused; for (int i = 0; i < 16; i++) __atomic_store_n(&ffitest_flags[i], 0, __ATOMIC_SEQ_CST); return 0; }
/* (X271) null pointers for a callback; an object that a thread changes; the bits of NaNs, there and back */
void ffitest_g_none(void (*f)(struct ffitest_gpad *, int64_t *)) { f(NULL, NULL); }
static pthread_t ffitest_g_later_th;
static void *ffitest_g_later_body(void *v) { ffitest_sleep_ms(20); ffitest_g_object.b = (int64_t)(intptr_t)v; return NULL; }
int64_t ffitest_g_later(int64_t v) { return pthread_create(&ffitest_g_later_th, NULL, ffitest_g_later_body, (void *)(intptr_t)v); }
int64_t ffitest_g_later_wait(void) { pthread_join(ffitest_g_later_th, NULL); return 0; }
float ffitest_g_float_of(int64_t bits) { uint32_t u = (uint32_t)bits; float v; memcpy(&v, &u, 4); return v; }
double ffitest_g_double_of(int64_t bits) { double v; memcpy(&v, &bits, 8); return v; }
long double ffitest_g_long_of(int64_t high, int64_t low) { long double v = 0; memcpy(&v, &low, 8); memcpy((char *)&v + 8, &high, 2); return v; }
int64_t ffitest_g_bits_of_float(float v) { uint32_t u; memcpy(&u, &v, 4); return u; }
int64_t ffitest_g_bits_of_double(double v) { int64_t u; memcpy(&u, &v, 8); return u; }
int64_t ffitest_g_low_of_long(long double v) { int64_t u; memcpy(&u, &v, 8); return u; }
int64_t ffitest_g_high_of_long(long double v) { uint16_t u; memcpy(&u, (char *)&v + 8, 2); return u; }
/* the routine is called, then the row is read */
int64_t ffitest_g_call_sum(int64_t *p, int64_t n, int64_t (*f)(int64_t)) { int64_t r = f(n); return r * 1000000 + ffitest_g_sum(p, n); }
void ffitest_g_put(int64_t *p, int64_t v) { *p = v; }
/* one place, three C types; and the elements of an array of structures, whose fields another call is lent as a row */
void ffitest_g_three(void *p, void (*f)(void *, void *, void *)) { f(p, p, p); }
int64_t ffitest_g_pads_put_wait(struct ffitest_gpad *p, int64_t v, int64_t set, int64_t flag) { p[1].b = v; ffitest_flag_set(set); ffitest_flag_wait(flag); return p[0].b * 10000 + p[1].b * 100 + p[2].b; }
/* (X271) truth values in storage that nothing can write: one that is a bool, and bytes that are neither 0 nor 1, alone and in a structure */
struct ffitest_gtruth { unsigned char t; int64_t b; unsigned char u; };
const bool ffitest_g_const_flag = true;
static const unsigned char ffitest_g_const_two = 2;
static const struct ffitest_gtruth ffitest_g_const_truths[2] = { { 2, 5, 1 }, { 1, 6, 0x80 } };
int64_t ffitest_g_truth_byte(const unsigned char *p) { return *p; }
int64_t ffitest_g_truth_sum(const unsigned char *p, int64_t n, int64_t st) { int64_t s = n * 1000; for (int64_t i = 0; i < n; i++) s += p[i * st]; return s; }
int64_t ffitest_g_truths_of(const struct ffitest_gtruth *p, int64_t n) { int64_t s = 0; for (int64_t i = 0; i < n; i++) s = s * 1000 + p[i].t * 10 + p[i].b + p[i].u; return s; }
int64_t ffitest_g_on_two(void (*f)(const unsigned char *)) { f(&ffitest_g_const_two); return ffitest_g_const_two; }
int64_t ffitest_g_on_truths(void (*f)(const struct ffitest_gtruth *)) { f(ffitest_g_const_truths); return ffitest_g_truths_of(ffitest_g_const_truths, 2); }
void ffitest_g_set_twos(unsigned char *p, int64_t n, int64_t st) { for (int64_t i = 0; i < n; i++) p[i * st] = 2; }
void ffitest_g_set_two(unsigned char *p) { *p = 2; }
void ffitest_g_set_truths(struct ffitest_gtruth *p) { p->t = 4; p->u = 0x80; }
/* (X271) names of the same storage, the smaller thing's first: a field, the structure it is in, and the structure around that */
struct ffitest_garound { struct ffitest_gpad p; int64_t k; };
static struct ffitest_garound ffitest_g_around;
int64_t ffitest_g_inside_out(void (*f)(int64_t *, struct ffitest_gpad *, struct ffitest_garound *)) {
  ffitest_g_around.p.a = 5; ffitest_g_around.p.b = 6; ffitest_g_around.k = 7; f(&ffitest_g_around.p.b, &ffitest_g_around.p, &ffitest_g_around);
  return ffitest_g_around.p.a * 10000 + ffitest_g_around.p.b * 100 + ffitest_g_around.k;
}
struct ffitest_gpad ffitest_g_second = { 3, 4 };
int64_t ffitest_g_field_of(void (*f)(int64_t *)) { f(&ffitest_g_second.b); return ffitest_g_second.a * 100 + ffitest_g_second.b; }
int64_t ffitest_g_value_elem(int64_t *v, int64_t n, int64_t st, void (*f)(int64_t *)) { f(&v[(n - 1) * st]); return v[(n - 1) * st]; }
/* (X271) the pointer goes back to the program at once; truth values of C's that are another byte than 0 or 1, in constants and in objects that can be written */
void ffitest_g_give(unsigned char *p, void (*f)(unsigned char *)) { f(p); }
const unsigned char ffitest_g_const_byte = 0x80;
const struct ffitest_gtruth ffitest_g_const_odd = { 2, 6, 0x80 };
unsigned char ffitest_g_loose = 2;
struct ffitest_gtruth ffitest_g_loose_truths = { 4, 7, 0x40 };
struct ffitest_garound ffitest_g_nested = { { 1, 2 }, 3 };
int64_t ffitest_g_part_of(void (*f)(struct ffitest_gpad *, int64_t *)) { f(&ffitest_g_nested.p, &ffitest_g_nested.k); return ffitest_g_nested.p.a * 10000 + ffitest_g_nested.p.b * 100 + ffitest_g_nested.k; }

/* (X293) a thread that has a routine of the program's write while the program computes: once, when it is let go, or (every > 0) every so many
   microseconds until ffitest_write_join.  ffitest_write_wait: a thread that is not the program's lets it go and waits until the call has returned
   (ten seconds at most); the program's thread, which has to serve the call, goes on after a little, so that a loop is worth cutting */
static int64_t (*ffitest_write_f)(int64_t); static int64_t ffitest_write_every, ffitest_write_calls; static pthread_t ffitest_write_th, ffitest_write_program;
static _Atomic int ffitest_write_let, ffitest_write_came, ffitest_write_over;
static void *ffitest_write_body(void *x) {
  (void)x; while (!atomic_load(&ffitest_write_let) && !atomic_load(&ffitest_write_over)) usleep(50);
  do { ffitest_write_f(++ffitest_write_calls); atomic_store(&ffitest_write_came, 1); if (ffitest_write_every) usleep((useconds_t)ffitest_write_every); }
  while (ffitest_write_every && !atomic_load(&ffitest_write_over));
  return NULL;
}
int64_t ffitest_write_start(int64_t (*f)(int64_t), int64_t every) {
  ffitest_write_f = f; ffitest_write_every = every; ffitest_write_calls = 0; ffitest_write_program = pthread_self();
  atomic_store(&ffitest_write_let, every > 0); atomic_store(&ffitest_write_came, 0); atomic_store(&ffitest_write_over, 0);
  return pthread_create(&ffitest_write_th, NULL, ffitest_write_body, NULL) == 0;
}
int64_t ffitest_write_came_after(int64_t us) { atomic_store(&ffitest_write_let, 1); if (!atomic_load(&ffitest_write_came)) usleep((useconds_t)us); return atomic_load(&ffitest_write_came); }
int64_t ffitest_write_wait(int64_t x) {
  if (pthread_equal(pthread_self(), ffitest_write_program)) usleep(200); else for (int k = 0; k < 100000 && !ffitest_write_came_after(100); k++) { }
  return x;
}
int64_t ffitest_write_join(void) { atomic_store(&ffitest_write_over, 1); pthread_join(ffitest_write_th, NULL); return ffitest_write_calls; }

/* (X296) a function that has its routine called by a thread and calls it itself: the thread a little later (us microseconds), so that the function's own call is out */
static int64_t (*ffitest_home_f)(int64_t); static int64_t ffitest_home_got;
static void *ffitest_home_body(void *p) { (void)p; usleep(20000); ffitest_home_got = ffitest_home_f(2); return NULL; }
int64_t ffitest_home_and_thread(int64_t (*f)(int64_t), int64_t x) {
  pthread_t t; ffitest_home_f = f; ffitest_home_got = 0; if (pthread_create(&t, NULL, ffitest_home_body, NULL) != 0) return -1;
  int64_t r = f(x); pthread_join(t, NULL); return r + ffitest_home_got;
}

#include <errno.h>
#include <sys/syscall.h>
#include <sys/wait.h>
/* (X297) threads of the library that call a routine of the program's so many times, some microseconds before each call; flags that a routine, a function and the
   program set and wait for (ms milliseconds at most: 1 where it came); a function that waits for such a thread; functions that call the routine on the calling thread, and
   go on afterwards: until a flag has come, or setting one; one that writes late into what it was lent; one that writes a line before it returns; one that returns while its thread's call is under way; one whose thread calls when a flag has come, and that notes 1 and what the last call yielded;
   one that calls the routine itself and on a thread, itself first (w below 0) or when flag w has come; and one with 64 KiB of the stack, how many of whose words somebody else has written meanwhile */
typedef struct { int64_t (*f)(int64_t); int64_t calls, gap, first, sum; } ffitest_beside;
static ffitest_beside ffitest_besides[8]; static pthread_t ffitest_beside_th[8]; static int ffitest_nbeside; static _Atomic int64_t ffitest_flag[16];
static void ffitest_beside_rest(int64_t us) { if (us > 0) { struct timespec t = { us / 1000000, us % 1000000 * 1000 }; while (nanosleep(&t, &t) != 0 && errno == EINTR) { } } }
static void *ffitest_beside_body(void *p) {
  ffitest_beside *s = p; for (int64_t k = 0; k < s->calls; k++) { ffitest_beside_rest(s->gap); s->sum += s->f(s->first + k); }
  return NULL;
}
int64_t ffitest_beside_start(int64_t (*f)(int64_t), int64_t calls, int64_t gap, int64_t first) {
  if (ffitest_nbeside == 8) return -1;
  ffitest_besides[ffitest_nbeside] = (ffitest_beside){ f, calls, gap, first, 0 };
  return pthread_create(&ffitest_beside_th[ffitest_nbeside], NULL, ffitest_beside_body, &ffitest_besides[ffitest_nbeside]) == 0 ? ffitest_nbeside++ : -1;
}
static void *ffitest_beside_says_body(void *p) { static const char t[] = "C goes on\n"; ffitest_beside *s = p; (void)ffitest_beside_body(p); if (write(1, t, sizeof t - 1) < 0) s->sum = -1; return NULL; }
int64_t ffitest_beside_says(int64_t (*f)(int64_t), int64_t x, int64_t us) {   /* as start with one call; its thread writes a line behind it */
  if (ffitest_nbeside == 8) return -1;
  ffitest_besides[ffitest_nbeside] = (ffitest_beside){ f, 1, us, x, 0 };
  return pthread_create(&ffitest_beside_th[ffitest_nbeside], NULL, ffitest_beside_says_body, &ffitest_besides[ffitest_nbeside]) == 0 ? ffitest_nbeside++ : -1;
}
int64_t ffitest_beside_join(void) { int64_t s = 0; for (int k = 0; k < ffitest_nbeside; k++) { pthread_join(ffitest_beside_th[k], NULL); s += ffitest_besides[k].sum; } ffitest_nbeside = 0; return s; }
int64_t ffitest_beside_on_thread(int64_t (*f)(int64_t), int64_t calls, int64_t gap) {
  ffitest_beside s = { f, calls, gap, 1, 0 }; pthread_t t; if (pthread_create(&t, NULL, ffitest_beside_body, &s) != 0) return -1;
  pthread_join(t, NULL); return s.sum;
}
int64_t ffitest_beside_early(int64_t (*f)(int64_t), int64_t x, int64_t us) { int64_t k = ffitest_beside_start(f, 1, 0, x); ffitest_beside_rest(us); return k; }   /* (it returns while its thread's call may still be under way) */
int64_t ffitest_beside_nap(int64_t us) { ffitest_beside_rest(us); return us; }
int64_t ffitest_beside_set(int64_t k, int64_t v) { atomic_store(&ffitest_flag[k], v); return v; }
int64_t ffitest_beside_get(int64_t k) { return atomic_load(&ffitest_flag[k]); }
int64_t ffitest_beside_until(int64_t k, int64_t ms) { for (int64_t i = 0; i < 10 * ms && atomic_load(&ffitest_flag[k]) == 0; i++) ffitest_beside_rest(100); return atomic_load(&ffitest_flag[k]) != 0; }
int64_t ffitest_beside_early_at(int64_t (*f)(int64_t), int64_t x, int64_t k) { int64_t s = ffitest_beside_start(f, 1, 0, x); ffitest_beside_until(k, 60000); return s; }   /* (as ffitest_beside_early: it returns when flag k is set) */
int64_t ffitest_beside_write_behind(int64_t *p, int64_t k, int64_t us) { ffitest_beside_until(k, 60000); ffitest_beside_rest(us); *p = 99; atomic_store(&ffitest_flag[7], 1); return us; }   /* (writes when flag k has been set, a while behind it) */
int64_t ffitest_beside_until_elsewhere(int64_t k, int64_t ms) { if (syscall(SYS_gettid) == getpid()) { ffitest_beside_rest(50000); return 1; } return ffitest_beside_until(k, ms); }   /* (on the program's own thread, which has to serve, it waits for nothing) */
static void *ffitest_beside_forks_body(void *p) {
  ffitest_beside *s = p; int st = -1; pid_t c = fork();
  if (c == 0) { (void)s->f(1); _exit(5); }
  waitpid(c, &st, 0); s->sum = st; return NULL;
}
int64_t ffitest_beside_thread_forks(int64_t (*f)(int64_t)) {   /* its thread forks, the child calls the routine; what wait says of the child */
  ffitest_beside s = { f, 1, 0, 1, 0 }; pthread_t t; if (pthread_create(&t, NULL, ffitest_beside_forks_body, &s) != 0) return -1;
  pthread_join(t, NULL); return s.sum;
}
int64_t ffitest_beside_elsewhere(void) { return syscall(SYS_gettid) != getpid(); }
int64_t ffitest_beside_unit(int64_t us, int64_t k) {   /* flags k and k + 1 count those that have begun and ended */
  atomic_fetch_add(&ffitest_flag[k], 1); ffitest_beside_rest(ffitest_beside_elsewhere() ? us : 20000); return atomic_fetch_add(&ffitest_flag[k + 1], 1);
}
int64_t ffitest_beside_here(int64_t (*f)(int64_t), int64_t x, int64_t us, int64_t k) { ffitest_beside_rest(us); int64_t r = f(x); ffitest_beside_rest(us); atomic_store(&ffitest_flag[k], 1); return r; }
int64_t ffitest_beside_here_then(int64_t (*f)(int64_t), int64_t x, int64_t k, int64_t w, int64_t ms) { (void)f(x); atomic_store(&ffitest_flag[k], 1); return ffitest_beside_until(w, ms); }
int64_t ffitest_beside_here_saw(int64_t (*f)(int64_t), int64_t x, int64_t k, int64_t w) { int64_t r = f(x); atomic_store(&ffitest_flag[k], 1 + (atomic_load(&ffitest_flag[w]) != 0)); return r; }
int64_t ffitest_beside_rest_set(int64_t us, int64_t k) { ffitest_beside_rest(us); atomic_store(&ffitest_flag[k], 1); return us; }
typedef struct { int64_t (*f)(int64_t); int64_t calls, k, first, last; } ffitest_beside_later;
static void *ffitest_beside_later_body(void *p) { ffitest_beside_later *s = p; if (s->k >= 0) { ffitest_beside_until(s->k, 60000); ffitest_beside_rest(50000); } for (int64_t c = 0; c < s->calls; c++) s->last = s->f(s->first + c); return NULL; }
int64_t ffitest_beside_on_thread_at(int64_t (*f)(int64_t), int64_t calls, int64_t k) {
  ffitest_beside_later s = { f, calls, k, 1, 0 }; pthread_t t; if (pthread_create(&t, NULL, ffitest_beside_later_body, &s) != 0) return -1;
  pthread_join(t, NULL); atomic_store(&ffitest_flag[k + 1], 1 + s.last); return calls;
}
int64_t ffitest_beside_both(int64_t (*f)(int64_t), int64_t k, int64_t w) {
  ffitest_beside_later s = { f, 1, w < 0 ? k : -1, 2, 0 }; pthread_t t; if (pthread_create(&t, NULL, ffitest_beside_later_body, &s) != 0) return -1;
  if (w >= 0) ffitest_beside_until(w, 60000);
  (void)f(1); atomic_store(&ffitest_flag[k], 1); pthread_join(t, NULL); atomic_store(&ffitest_flag[k + 1], 1 + s.last); return k;
}
int64_t ffitest_beside_early_both(int64_t (*f)(int64_t), int64_t w) { int64_t k = ffitest_beside_start(f, 1, 0, 2); ffitest_beside_until(w, 60000); (void)f(1); return k; }
int64_t ffitest_beside_write_late(int64_t *p, int64_t us) { ffitest_beside_rest(us); *p = 99; atomic_store(&ffitest_flag[7], 1); return us; }
int64_t ffitest_beside_say_late(int64_t us) { static const char t[] = "the function returns\n"; ffitest_beside_rest(us); return write(2, t, sizeof t - 1); }
int64_t ffitest_beside_stack(int64_t ms) {
  volatile int64_t a[8192]; for (int i = 0; i < 8192; i++) a[i] = 0x5a5a000000000000 + i;
  ffitest_beside_rest(1000 * ms); int64_t n = 0; for (int i = 0; i < 8192; i++) n += a[i] != 0x5a5a000000000000 + i;
  return n;
}
int64_t ffitest_beside_keep(int64_t (*f)(int64_t), int64_t us) { ffitest_keep(f); ffitest_beside_rest(us); return us; }   /* it keeps the pointer that it was given for one call */
int64_t ffitest_beside_keep_until(int64_t (*f)(int64_t), int64_t k) { ffitest_keep(f); ffitest_beside_until(k, 60000); return k; }   /* the same, until flag k is set */
int64_t ffitest_beside_start_both(int64_t (*f)(int64_t), int64_t (*g)(int64_t)) { int64_t k = ffitest_beside_start(f, 1, 0, 7); ffitest_beside_rest(40000); (void)ffitest_beside_start(g, 1, 0, 8); ffitest_beside_rest(40000); return k; }
int64_t ffitest_beside_two(int64_t (*f)(int64_t), int64_t (*g)(int64_t), int64_t x) { (void)f(x); return g(x + 1); }   /* f, and then g on the same thread: what g yields */
/* one call on a thread, us microseconds later; behind it the thread says how many bytes the file NAME has */
typedef struct { int64_t (*f)(int64_t); const char *name; int64_t x, us; } ffitest_beside_file;
static void *ffitest_beside_sees_body(void *p) {
  static char text[96]; ffitest_beside_file *s = p; ffitest_beside_rest(s->us); (void)s->f(s->x);
  FILE *file = fopen(s->name, "r"); long size = -1; if (file) { if (fseek(file, 0, SEEK_END) == 0) size = ftell(file); fclose(file); }
  int l = snprintf(text, sizeof text, "the thread sees %ld bytes\n", size); if (write(1, text, (size_t)l) < 0) { }
  return NULL;
}
int64_t ffitest_beside_sees(const char *name, int64_t (*f)(int64_t), int64_t x, int64_t us) {
  static ffitest_beside_file s; s = (ffitest_beside_file){ f, strdup(name), x, us };   /* (the name is lent for this call alone) */
  ffitest_besides[ffitest_nbeside] = (ffitest_beside){ f, 0, 0, 0, 0 };
  return pthread_create(&ffitest_beside_th[ffitest_nbeside], NULL, ffitest_beside_sees_body, &s) == 0 ? ffitest_nbeside++ : -1;
}
/* as start with one call; behind it flag k says whether flag w was up when the call returned (2), or not (1) */
static struct { int64_t (*f)(int64_t); int64_t x, k, w; } ffitest_saw;
static void *ffitest_beside_saw_body(void *p) { (void)p; (void)ffitest_saw.f(ffitest_saw.x); atomic_store(&ffitest_flag[ffitest_saw.k], 1 + (atomic_load(&ffitest_flag[ffitest_saw.w]) != 0)); return NULL; }
int64_t ffitest_beside_start_saw(int64_t (*f)(int64_t), int64_t x, int64_t k, int64_t w) {
  ffitest_saw.f = f; ffitest_saw.x = x; ffitest_saw.k = k; ffitest_saw.w = w; ffitest_besides[ffitest_nbeside] = (ffitest_beside){ f, 0, 0, 0, 0 };
  return pthread_create(&ffitest_beside_th[ffitest_nbeside], NULL, ffitest_beside_saw_body, NULL) == 0 ? ffitest_nbeside++ : -1;
}
/* (X297e) a limit on the address space, so many KiB above what is in use */
#include <sys/resource.h>
int64_t ffitest_beside_room(int64_t kib) {
  unsigned long pages = 0; FILE *p = fopen("/proc/self/statm", "r"); struct rlimit r;
  if (!p) return -1;
  if (fscanf(p, "%lu", &pages) != 1) pages = 0;
  fclose(p); if (pages == 0 || getrlimit(RLIMIT_AS, &r) != 0) return -1;
  r.rlim_cur = (rlim_t)pages * (rlim_t)sysconf(_SC_PAGESIZE) + (rlim_t)kib * 1024; return setrlimit(RLIMIT_AS, &r);
}
void ffitest_beside_two_kept(int64_t (*f)(int64_t), int64_t x, int64_t *yielded) { (void)f(x); *yielded = ffitest_call_kept(x + 1); }   /* the same with the pointer that ffitest_keep has; what it yields stays with the caller */
#include <stdlib.h>
/* (X297f) f here, when flag w has been set; then flag k is 100 and what f yields, so that another reads it */
int64_t ffitest_beside_tells(int64_t (*f)(int64_t), int64_t x, int64_t w, int64_t k) { ffitest_beside_until(w, 60000); int64_t r = f(x); atomic_store(&ffitest_flag[k], 100 + r); return r; }
/* the loop of a library: it calls f every millisecond until flag k is set, and sets flag w */
int64_t ffitest_beside_loop(int64_t (*f)(int64_t), int64_t k, int64_t w) { int64_t n = 0; while (atomic_load(&ffitest_flag[k]) == 0) { (void)f(++n); ffitest_beside_rest(1000); } atomic_store(&ffitest_flag[w], 1); return n; }
/* a thread that lends a place of its own stack to f: flag 8 is 100 and what f yields, flag 9 what the place holds then, flag 11, when flag 10 has been
   set, 1 and the number of its words that somebody has written since (the thread uses that stack for something else) */
typedef struct { int64_t (*f)(int64_t *, int64_t); int64_t us; } ffitest_beside_lends;
static __attribute__((noinline)) void ffitest_beside_lend(const ffitest_beside_lends *s) { volatile int64_t x[4] = { 7, 7, 7, 7 }; int64_t r = s->f((int64_t *)&x[1], 3); atomic_store(&ffitest_flag[9], x[1]); atomic_store(&ffitest_flag[8], 100 + r); }
static __attribute__((noinline)) int64_t ffitest_beside_uses(void) { volatile int64_t a[512]; int64_t n = 0; for (int i = 0; i < 512; i++) a[i] = 0x5a5a; ffitest_beside_until(10, 60000); for (int i = 0; i < 512; i++) n += a[i] != 0x5a5a; return n; }
static void *ffitest_beside_lends_body(void *p) { const ffitest_beside_lends s = *(ffitest_beside_lends *)p; free(p); ffitest_beside_rest(s.us); ffitest_beside_lend(&s); int64_t n = ffitest_beside_uses(); atomic_store(&ffitest_flag[11], 1 + n); return NULL; }
int64_t ffitest_beside_names(int64_t (*f)(int64_t *, int64_t), int64_t us) { ffitest_beside_lends *s = malloc(sizeof *s); *s = (ffitest_beside_lends){ f, us }; pthread_t t; pthread_create(&t, NULL, ffitest_beside_lends_body, s); pthread_detach(t); return us; }
/* as ffitest_beside_tells, and then it waits for flag v, which makes flag k 200 */
int64_t ffitest_beside_tells_then(int64_t (*f)(int64_t), int64_t x, int64_t w, int64_t k, int64_t v) { int64_t r = ffitest_beside_tells(f, x, w, k); if (ffitest_beside_until(v, 60000)) atomic_store(&ffitest_flag[k], 200); return r; }
/* the same as ffitest_beside_tells on a thread, which it waits for; or on one that goes its way, its call on the way when this returns */
typedef struct { int64_t (*f)(int64_t); int64_t x, w, k; } ffitest_beside_told;
static void *ffitest_beside_told_body(void *p) { const ffitest_beside_told s = *(ffitest_beside_told *)p; free(p); (void)ffitest_beside_tells(s.f, s.x, s.w, s.k); return NULL; }
static pthread_t ffitest_beside_telling(int64_t (*f)(int64_t), int64_t x, int64_t w, int64_t k) { ffitest_beside_told *s = malloc(sizeof *s); *s = (ffitest_beside_told){ f, x, w, k }; pthread_t t; pthread_create(&t, NULL, ffitest_beside_told_body, s); return t; }
int64_t ffitest_beside_thread_tells(int64_t (*f)(int64_t), int64_t x, int64_t w, int64_t k) { pthread_join(ffitest_beside_telling(f, x, w, k), NULL); return x; }
int64_t ffitest_beside_start_tells(int64_t (*f)(int64_t), int64_t x, int64_t k) { atomic_store(&ffitest_flag[0], 1); pthread_detach(ffitest_beside_telling(f, x, 0, k)); ffitest_beside_rest(30000); return k; }
double ffitest_beside_real(double (*f)(double), double x) { return f(x); }
/* the sum of what f yields, a structure of four, asked for on a thread (t = 1) or here */
typedef struct { int64_t a, b, c, d; } ffitest_beside_four;
typedef struct { ffitest_beside_four (*f)(int64_t); int64_t x, sum; } ffitest_beside_fours;
static void *ffitest_beside_fours_body(void *p) { ffitest_beside_fours *s = p; ffitest_beside_four r = s->f(s->x); s->sum = r.a + r.b + r.c + r.d; return NULL; }
int64_t ffitest_beside_four_of(ffitest_beside_four (*f)(int64_t), int64_t x, int64_t t) { ffitest_beside_fours s = { f, x, 0 }; pthread_t h; if (t) { pthread_create(&h, NULL, ffitest_beside_fours_body, &s); pthread_join(h, NULL); } else ffitest_beside_fours_body(&s); return s.sum; }
#include <sys/mman.h>
/* f is lent a place of a page, which goes back to the system when f has answered: flag k + 1 is what the place holds then, flag k is 100 and what f yields.  On a thread (t = 1) or here */
typedef struct { int64_t (*f)(int64_t *, int64_t); int64_t k; } ffitest_beside_paged;
static void *ffitest_beside_page_body(void *p) { const ffitest_beside_paged s = *(ffitest_beside_paged *)p; free(p); int64_t *x = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); x[1] = 7;
  int64_t r = s.f(&x[1], 3); atomic_store(&ffitest_flag[s.k + 1], x[1]); munmap(x, 4096); atomic_store(&ffitest_flag[s.k], 100 + r); return NULL; }
int64_t ffitest_beside_page(int64_t (*f)(int64_t *, int64_t), int64_t k, int64_t t) { ffitest_beside_paged *s = malloc(sizeof *s); *s = (ffitest_beside_paged){ f, k }; pthread_t h; if (t) { pthread_create(&h, NULL, ffitest_beside_page_body, s); pthread_detach(h); } else ffitest_beside_page_body(s); return k; }
/* functions that stay until they are asked: stands (s) until it is told to end; asks (s, f, x) has it call f (x), and yields what came; (one after the other, for an asker may have been left).  standing (n) waits until n of them stand */
static struct { _Atomic int st; int64_t (*f)(int64_t); int64_t x, r; pthread_mutex_t one; } ffitest_stand[4] = { [0 ... 3] = { .one = PTHREAD_MUTEX_INITIALIZER } }; static _Atomic int64_t ffitest_stand_n = 0;
int64_t ffitest_beside_stands(int64_t s) { atomic_fetch_add(&ffitest_stand_n, 1); for (;;) { if (atomic_load(&ffitest_stand[s].st) == 1) { ffitest_stand[s].r = ffitest_stand[s].f(ffitest_stand[s].x); atomic_store(&ffitest_stand[s].st, 2); } ffitest_beside_rest(100); } }
int64_t ffitest_beside_standing(int64_t n) { while (atomic_load(&ffitest_stand_n) < n) ffitest_beside_rest(100); return n; }
int64_t ffitest_beside_asks(int64_t (*f)(int64_t), int64_t s, int64_t x) { pthread_mutex_lock(&ffitest_stand[s].one); ffitest_stand[s].f = f; ffitest_stand[s].x = x; atomic_store(&ffitest_stand[s].st, 1); while (atomic_load(&ffitest_stand[s].st) != 2) ffitest_beside_rest(50); int64_t r = ffitest_stand[s].r; atomic_store(&ffitest_stand[s].st, 0); pthread_mutex_unlock(&ffitest_stand[s].one); return r; }
/* f (x) here; flag k is then 100 and what came; when flag v has been set, g (x) here, or on a thread (t = 1), and flag k + 1 is 100 and what came */
typedef struct { int64_t (*g)(int64_t); int64_t x, k; } ffitest_beside_twice;
static void *ffitest_beside_then_body(void *p) { ffitest_beside_twice *s = p; int64_t r = s->g(s->x); atomic_store(&ffitest_flag[s->k + 1], 100 + r); return NULL; }
int64_t ffitest_beside_then(int64_t (*f)(int64_t), int64_t (*g)(int64_t), int64_t x, int64_t k, int64_t v, int64_t t) { int64_t r = f(x); atomic_store(&ffitest_flag[k], 100 + r); ffitest_beside_until(v, 60000);
  ffitest_beside_twice s = { g, x, k }; pthread_t h; if (t) { pthread_create(&h, NULL, ffitest_beside_then_body, &s); pthread_join(h, NULL); } else ffitest_beside_then_body(&s); return r; }
/* (X316) functions whose return is seen from outside: home_keeps keeps f, sets flag 5, waits for flag k and returns; home_first calls f (1) before.  home_seen, on another thread, waits until the thread that
   one of them was called on has come to rest behind the return (ten looks at it asleep, a millisecond apart, or it is gone): the task that made the call may go on then, and has not where the program's thread is in home_seen */
static _Atomic int ffitest_home_thread = 0;
static int64_t ffitest_home_back(int64_t r) { atomic_store(&ffitest_home_thread, (int)syscall(SYS_gettid)); return r; }
int64_t ffitest_home_keeps(int64_t (*f)(int64_t), int64_t k) { ffitest_keep(f); atomic_store(&ffitest_flag[5], 1); ffitest_beside_until(k, 60000); return ffitest_home_back(k); }
int64_t ffitest_home_first(int64_t (*f)(int64_t), int64_t k) { (void)f(1); return ffitest_home_keeps(f, k); }
static int ffitest_home_rests(int t) {
  char name[64], s[512], *e; snprintf(name, sizeof name, "/proc/self/task/%d/stat", t); FILE *f = fopen(name, "r"); if (!f) return 1;
  size_t n = fread(s, 1, sizeof s - 1, f); fclose(f); s[n] = 0; e = strrchr(s, ')'); return !e || e[2] == 'S';
}
int64_t ffitest_home_seen(int64_t ms) {
  int rests = 0; for (int64_t i = 0; i < ms && rests < 10; i++) { int t = atomic_load(&ffitest_home_thread); rests = t && ffitest_home_rests(t) ? rests + 1 : 0; ffitest_beside_rest(1000); }
  atomic_store(&ffitest_home_thread, 0); return rests == 10;
}
/* f kept and called at once: flag 5 before, and home_seen sees its thread at rest while the task has come back for the routine and not begun it; and f kept, flag 5, and called when flag k has been set */
int64_t ffitest_home_calls(int64_t (*f)(int64_t)) { ffitest_keep(f); atomic_store(&ffitest_flag[5], 1); return f(ffitest_home_back(1)); }
int64_t ffitest_home_waits(int64_t (*f)(int64_t), int64_t k) { ffitest_keep(f); atomic_store(&ffitest_flag[5], 1); ffitest_beside_until(k, 60000); return f(1); }
/* f kept and called; a thread that goes its way and calls f (1) when flag 8 has been set; home_rest waits until that one has come to rest, its call waiting; home_returns returns when flag k has been set (home_seen) */
static _Atomic int ffitest_home_other = 0;
static void *ffitest_home_asks(void *f) { ffitest_beside_until(8, 60000); atomic_store(&ffitest_home_other, (int)syscall(SYS_gettid)); (void)((int64_t (*)(int64_t))f)(1); return NULL; }
int64_t ffitest_home_second(int64_t (*f)(int64_t)) { pthread_t t; pthread_create(&t, NULL, ffitest_home_asks, (void *)f); pthread_detach(t); return 1; }
int64_t ffitest_home_rest(int64_t ms) { int rests = 0; for (int64_t i = 0; i < ms && rests < 10; i++) { int t = atomic_load(&ffitest_home_other); rests = t && ffitest_home_rests(t) ? rests + 1 : 0; ffitest_beside_rest(1000); } return rests == 10; }
int64_t ffitest_home_nested(int64_t (*f)(int64_t)) { ffitest_keep(f); return f(1); }
int64_t ffitest_home_returns(int64_t k) { ffitest_beside_until(k, 60000); return ffitest_home_back(k); }
/* the pointer that was kept, for who calls it as a durable one; and a thread that calls f (x) when flag w has been set, and goes its way: flag k is then 100 and what came */
void *ffitest_home_kept(void) { return (void *)ffitest_kept; }
int64_t ffitest_home_start(int64_t (*f)(int64_t), int64_t x, int64_t w, int64_t k) { pthread_detach(ffitest_beside_telling(f, x, w, k)); return x; }
/* f (x) on a thread that goes its way; returns when flag k has been set */
int64_t ffitest_home_threads(int64_t (*f)(int64_t), int64_t x, int64_t k) { atomic_store(&ffitest_flag[0], 1); pthread_detach(ffitest_beside_telling(f, x, 0, 6)); ffitest_beside_until(k, 60000); return ffitest_home_back(k); }
