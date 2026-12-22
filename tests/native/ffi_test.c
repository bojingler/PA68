/* ffi_test.c - the generic caller of C functions (rt/c/pa68ffi.c), which the reference interpreter uses, tried from C:
   arguments beyond the registers (the C library has no function with that many), every kind of result with the bits
   beyond its type set, 128-bit integers in registers and on the stack, long double both ways it is handed over,
   structures by value of every class as arguments and as results, the lookup by name, the loading of libraries, and a call with more than the caller offers.  Linked with pa68ffi.o alone. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <signal.h>
#include <float.h>
#include <malloc.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

extern int64_t pa_x_ffi_begin(int64_t);
extern int64_t pa_x_ffi_open_error(int64_t);   /* (X235) */
extern int64_t pa_x_ffi_name(int64_t);
extern int64_t pa_x_ffi_lookup(int64_t);
extern int64_t pa_x_ffi_int(int64_t);
extern int64_t pa_x_ffi_real(double);
extern int64_t pa_x_ffi_short_real(double);
extern int64_t pa_x_ffi_fits(int64_t);
extern int64_t pa_x_ffi_call_int(int64_t, int64_t);
extern double pa_x_ffi_call_real(int64_t, int64_t);
extern int64_t pa_x_ffi_wide(int64_t, int64_t);
extern int64_t pa_x_ffi_call_wide(int64_t);
extern int64_t pa_x_ffi_high(int64_t);
extern int64_t pa_x_ffi_long_real_double(double);
extern int64_t pa_x_ffi_long_real_parts(int64_t, int64_t, int64_t, int64_t);
extern int64_t pa_x_ffi_call_long_real(int64_t);
extern double pa_x_ffi_long_double(int64_t);
extern int64_t pa_x_ffi_long_part(int64_t);
extern int64_t pa_x_ffi_storage(int64_t);
extern int64_t pa_x_ffi_put_int(int64_t, int64_t, int64_t);
extern int64_t pa_x_ffi_put_real(int64_t, int64_t, double);
extern int64_t pa_x_ffi_put_long_real_double(int64_t, double);
extern int64_t pa_x_ffi_put_long_real_parts(int64_t, int64_t, int64_t, int64_t, int64_t);
extern int64_t pa_x_ffi_get_int(int64_t, int64_t);
extern double pa_x_ffi_get_real(int64_t, int64_t);
extern int64_t pa_x_ffi_get_long_real(int64_t);
extern int64_t pa_x_ffi_aggregate(int64_t, int64_t, int64_t, int64_t, int64_t);
extern int64_t pa_x_ffi_call_aggregate(int64_t, int64_t, int64_t, int64_t);
extern int64_t pa_x_ffi_path(int64_t);
extern int64_t pa_x_ffi_open(int64_t);
extern int64_t pa_x_ffi_loaded(int64_t);

static int failures = 0;
static void expect(int ok, const char *what) {
  if (!ok) {
    failures++;
    printf("ffi_test: FAIL %s\n", what);
  }
}

/* ten integers: four of them travel on the stack */
int64_t ffi_test_ints(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, int64_t h, int64_t i,
                      int64_t j) {
  return a + 2 * b + 3 * c + 4 * d + 5 * e + 6 * f + 7 * g + 8 * h + 9 * i + 10 * j;
}
/* eleven doubles: three on the stack */
double ffi_test_reals(double a, double b, double c, double d, double e, double f, double g, double h, double i, double j,
                      double k) {
  return a + 2 * b + 3 * c + 4 * d + 5 * e + 6 * f + 7 * g + 8 * h + 9 * i + 10 * j + 11 * k;
}
/* the classes mixed, beyond both sets of registers: the stack holds f4, i7, g2, f5, i8, d9 in this order */
double ffi_test_mixed(int32_t i1, double d1, float f1, int64_t i2, double d2, int16_t i3, float f2, double d3, int8_t i4,
                      double d4, uint32_t i5, float f3, double d5, int64_t i6, float f4, int64_t i7, double g2, float f5,
                      int64_t i8, double d9) {
  return i1 + 2 * d1 + 3 * f1 + 4 * i2 + 5 * d2 + 6 * i3 + 7 * f2 + 8 * d3 + 9 * i4 + 10 * d4 + 11.0 * i5 + 12 * f3 + 13 * d5 +
         14 * i6 + 15 * f4 + 16 * i7 + 17 * g2 + 18 * f5 + 19 * i8 + 20 * d9;
}
float ffi_test_float(float a, float b) { return a * b; }
static int64_t noted;
void ffi_test_void(int64_t a) { noted = a; }
/* a result register with every bit set above the low byte, word or half: only the bits of the result's type count */
int64_t ffi_test_dirty(int64_t low) { return (int64_t)0xA5A5A5A500000000 | low; }
int64_t ffi_test_high(int64_t unused) {
  (void)unused;
  return (int64_t)0xFFFFFFFFFFFFFF00;   /* the low byte is zero: FALSE as a bool, 0 as a byte */
}

/* a function whose symbol has the longest name the caller takes, 4095 characters: a longer name must not be cut to it */
#define A16 "aaaaaaaaaaaaaaaa"
#define A64 A16 A16 A16 A16
#define A256 A64 A64 A64 A64
#define A1024 A256 A256 A256 A256
int64_t ffi_test_long_name(void) __asm__(A1024 A1024 A1024 A256 A256 A256 A64 A64 A64 A16 A16 A16 "aaaaaaaaaaaaaaa");
int64_t ffi_test_long_name(void) { return 4095; }

/* 128-bit integers: two in registers; one for which a single register is left, which goes to the stack whole while the
   next integer takes that register; one after an odd number of stack words, which lies at an alignment of sixteen */
unsigned __int128 ffi_test_wide2(unsigned __int128 a, unsigned __int128 b) { return a * 3 + b; }
unsigned __int128 ffi_test_wide_split(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, unsigned __int128 w, int64_t f) {
  return w + (unsigned __int128)(a + 2 * b + 3 * c + 4 * d + 5 * e) + 1000 * (unsigned __int128)f;
}
unsigned __int128 ffi_test_wide_odd(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g,
                                    unsigned __int128 w, int64_t h) {
  return w * 2 + (unsigned __int128)(a + b + c + d + e + f + 10 * g + 100 * h);
}
/* long double: on the stack at an alignment of sixteen, after no, one and two words there; the result on the x87 stack */
long double ffi_test_long3(long double a, long double b, long double c) { return a * b + c; }
long double ffi_test_long_odd(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, long double x,
                              int64_t h, long double y) {
  return x * 2 + y * 3 + (long double)(a + b + c + d + e + f + 10 * g + 100 * h);
}
long double ffi_test_long_same(long double x) { return x; }
void ffi_test_swap(int64_t *a, int64_t *b) {
  int64_t t = *a;
  *a = *b;
  *b = t;
}

static int64_t address(const char *name) {
  pa_x_ffi_begin(0);
  for (const char *p = name; *p; p++) pa_x_ffi_name((unsigned char)*p);
  return pa_x_ffi_lookup(0);
}

/* structures by value: one for every way the convention has (rt/c/pa68ffi.c, pa_x_ffi_aggregate) */
struct t_ints { int64_t a, b; };
struct t_reals { double x, y; };
struct t_int_real { int64_t n; double x; };
struct t_real_int { double x; int64_t n; };
struct t_floats { float a, b; };
struct t_floats_int { float a, b; int32_t n; };
struct t_three { uint8_t a, b, c; };
struct t_big { int64_t a, b, c; };
struct t_long { long double x; };
struct t_long_and { long double x; int32_t n; };
int64_t ffi_test_s_ints(struct t_ints p, int64_t tail) { return p.a + 1000 * p.b + 1000000 * tail; }
int64_t ffi_test_s_split_ints(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, struct t_ints p, int64_t f) {
  return a + 2 * b + 3 * c + 4 * d + 5 * e + 100 * p.a + 10000 * p.b + 1000000 * f;
}
double ffi_test_s_split_reals(double a, double b, double c, double d, double e, double f, double g, struct t_reals p, double h) {
  return a + b + c + d + e + f + g + 100 * p.x + 10000 * p.y + 1000000 * h;
}
double ffi_test_s_split_mixed(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, struct t_int_real p, double x,
                              struct t_real_int q) {
  return (double)(a + b + c + d + e + f) + 100 * (double)p.n + 10000 * p.x + 1000000 * x + 10000000 * q.x + 100000000 * (double)q.n;
}
double ffi_test_s_small(struct t_floats f, struct t_floats_int g, struct t_three t) {
  return (double)f.a + 10 * (double)f.b + 100 * (double)g.a + 1000 * (double)g.b + 10000 * g.n + 100000 * (t.a + 2 * t.b + 4 * t.c);
}
long double ffi_test_s_memory(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, struct t_long_and p,
                              struct t_big q, int64_t h, struct t_long r) {
  return (long double)(a + b + c + d + e + f - 21) + g + 10 * p.x + 100 * p.n + 1000 * (long double)(q.a + 2 * q.b + 3 * q.c) + 100000 * (long double)h +
         1000000 * r.x;
}
int64_t ffi_test_s_register(int64_t r) { return r; }   /* (the whole register a small structure came in) */
struct t_ints ffi_test_s_make_ints(int64_t a) { return (struct t_ints){a, -a}; }
struct t_reals ffi_test_s_make_reals(double x) { return (struct t_reals){x, x / 2}; }
struct t_int_real ffi_test_s_make_int_real(int64_t n) { return (struct t_int_real){n, (double)n / 4}; }
struct t_real_int ffi_test_s_make_real_int(int64_t n) { return (struct t_real_int){(double)n / 8, n}; }
struct t_floats ffi_test_s_make_floats(float a) { return (struct t_floats){a, a * 2}; }
struct t_floats_int ffi_test_s_make_floats_int(float a) { return (struct t_floats_int){a, a * 4, 77}; }
struct t_three ffi_test_s_make_three(uint8_t a) { return (struct t_three){a, (uint8_t)(a + 1), (uint8_t)(a + 2)}; }
struct t_big ffi_test_s_make_big(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f) { return (struct t_big){a + b, c + d, e + 100 * f}; }
struct t_long ffi_test_s_make_long(long double x) { return (struct t_long){x / 4}; }

static int64_t address_of(const char *name) {
  pa_x_ffi_begin(0);
  for (const char *q = name; *q; q++) pa_x_ffi_name((unsigned char)*q);
  return pa_x_ffi_lookup(0);
}
/* the address of a function by dlsym itself: the lookup of the caller begins a new call, this one keeps the call in the making */
static int64_t address_of_kept(const char *name) { return (int64_t)(intptr_t)dlsym(RTLD_DEFAULT, name); }
/* six integers in registers, then three words of the stack: the third of them */
int64_t ffi_test_s_third_word(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t w1, int64_t w2, int64_t w3) {
  (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)w1; (void)w2;
  return w3;
}

/* a structure laid out in lent storage and handed over by its classes: in registers, with the registers running out,
   in memory at both alignments; and as a result out of every pair of registers */
static void structures(void) {
  int64_t f, at, more, third;
  struct t_ints ints = {3, 4};
  struct t_reals reals = {2.0, 3.0};
  struct t_int_real int_real = {7, 0.5};
  struct t_real_int real_int = {0.25, 3};
  struct t_floats floats = {1.5f, 2.5f};
  struct t_floats_int floats_int = {0.5f, 0.25f, 3};
  struct t_three three = {1, 2, 3};
  struct t_big big = {1, 2, 3};
  struct t_long_and long_and = {1.5L, 2};
  struct t_long lone = {4.0L};

  f = address_of("ffi_test_s_ints");
  pa_x_ffi_begin(0);
  at = pa_x_ffi_storage(16);
  memcpy((void *)(intptr_t)at, &ints, sizeof ints);
  pa_x_ffi_aggregate(at, 16, 8, 1, 1);
  pa_x_ffi_int(5);
  expect(pa_x_ffi_fits(0) == 1 && pa_x_ffi_call_int(f, 4) == 5004003, "two integral eightbytes travel in two integer registers");

  f = address_of("ffi_test_s_split_ints");
  pa_x_ffi_begin(0);
  at = pa_x_ffi_storage(16);
  memcpy((void *)(intptr_t)at, &(struct t_ints){6, 7}, 16);
  for (int k = 1; k <= 5; k++) pa_x_ffi_int(k);
  pa_x_ffi_aggregate(at, 16, 8, 1, 1);
  pa_x_ffi_int(8);
  expect(pa_x_ffi_call_int(f, 4) == 8070655, "a structure of two integers goes to the stack whole when one register is left, which the next integer takes");

  f = address_of("ffi_test_s_split_reals");
  pa_x_ffi_begin(0);
  at = pa_x_ffi_storage(16);
  memcpy((void *)(intptr_t)at, &reals, 16);
  for (int k = 1; k <= 7; k++) pa_x_ffi_real(1.0);
  pa_x_ffi_aggregate(at, 16, 8, 2, 2);
  pa_x_ffi_real(4.0);
  expect(pa_x_ffi_call_real(f, 0) == 4030207.0, "a structure of two reals goes to the stack whole when one register is left, which the next real takes");

  f = address_of("ffi_test_s_split_mixed");
  pa_x_ffi_begin(0);
  at = pa_x_ffi_storage(16);
  more = pa_x_ffi_storage(16);
  memcpy((void *)(intptr_t)at, &int_real, 16);
  memcpy((void *)(intptr_t)more, &real_int, 16);
  for (int k = 1; k <= 6; k++) pa_x_ffi_int(k);
  pa_x_ffi_aggregate(at, 16, 8, 1, 2);
  pa_x_ffi_real(2.0);
  pa_x_ffi_aggregate(more, 16, 8, 2, 1);
  expect(pa_x_ffi_call_real(f, 0) == 304505721.0, "a structure of both kinds goes to the stack whole when its integer register is lacking, and takes no real one");

  f = address_of("ffi_test_s_small");
  pa_x_ffi_begin(0);
  at = pa_x_ffi_storage(16);
  more = pa_x_ffi_storage(16);
  third = pa_x_ffi_storage(16);
  memcpy((void *)(intptr_t)at, &floats, sizeof floats);
  memcpy((void *)(intptr_t)more, &floats_int, sizeof floats_int);
  memset((void *)(intptr_t)third, 0xEE, 16);   /* what lies behind a structure in its storage is not handed over */
  memcpy((void *)(intptr_t)third, &three, sizeof three);
  pa_x_ffi_aggregate(at, 8, 4, 2, 0);
  pa_x_ffi_aggregate(more, 12, 4, 2, 1);
  pa_x_ffi_aggregate(third, 3, 1, 1, 0);
  expect(pa_x_ffi_call_real(f, 0) == 1.5 + 25 + 50 + 250 + 30000 + 100000 * 17, "two floats in one register, floats and an integer in two, three bytes in one");

  /* a structure smaller than its register: the bytes behind it in its storage stay where they are */
  f = address_of("ffi_test_s_register");
  pa_x_ffi_begin(0);
  third = pa_x_ffi_storage(16);
  memset((void *)(intptr_t)third, 0xEE, 16);
  memcpy((void *)(intptr_t)third, &three, sizeof three);
  pa_x_ffi_aggregate(third, 3, 1, 1, 0);
  expect(pa_x_ffi_call_int(f, 4) == 0x030201, "the register of a structure of three bytes holds those three and nothing from behind them");
  /* and a structure in memory ends where it ends: the words of the stack hold its bytes and zeros */
  pa_x_ffi_begin(0);
  at = pa_x_ffi_storage(32);
  memset((void *)(intptr_t)at, 0xEE, 32);
  memcpy((void *)(intptr_t)at, &big, 20);
  for (int k = 1; k <= 6; k++) pa_x_ffi_int(k);
  pa_x_ffi_aggregate(at, 20, 8, 4, 0);   /* twenty bytes: three words, the last of them half */
  {
    extern int64_t ffi_test_s_third_word(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t);
    expect(pa_x_ffi_call_int(address_of_kept("ffi_test_s_third_word"), 4) == 3, "the last word of a structure in memory is filled with zeros, not with what lies behind it");
  }

  f = address_of("ffi_test_s_memory");
  pa_x_ffi_begin(0);
  at = pa_x_ffi_storage(32);
  more = pa_x_ffi_storage(24);
  third = pa_x_ffi_storage(16);
  memcpy((void *)(intptr_t)at, &long_and, sizeof long_and);
  memcpy((void *)(intptr_t)more, &big, sizeof big);
  memcpy((void *)(intptr_t)third, &lone, sizeof lone);
  for (int k = 1; k <= 7; k++) pa_x_ffi_int(k);     /* the seventh is one word of the stack */
  pa_x_ffi_aggregate(at, 32, 16, 4, 0);            /* at a multiple of sixteen: a word is left out before it */
  pa_x_ffi_aggregate(more, 24, 8, 4, 0);           /* three words, no gap */
  pa_x_ffi_int(9);                                 /* one word */
  pa_x_ffi_aggregate(third, 16, 16, 3, 0);         /* a lone long double: in memory as an argument, no gap needed here */
  expect(pa_x_ffi_fits(0) == 1, "structures in memory fit");
  pa_x_ffi_call_long_real(f);
  expect(pa_x_ffi_long_double(0) == 0 + 7 + 15 + 200 + 1000 * 14 + 900000 + 4000000, "structures in memory lie on the stack at their alignment");

  /* results */
  int64_t out;
  f = address_of("ffi_test_s_make_ints");
  pa_x_ffi_begin(0);
  out = pa_x_ffi_storage(16);
  pa_x_ffi_int(41);
  pa_x_ffi_call_aggregate(f, out, 1, 1);
  expect(pa_x_ffi_get_int(out, 4) == 41 && pa_x_ffi_get_int(out + 8, 4) == -41, "a result of two integers comes in rax and rdx");
  f = address_of("ffi_test_s_make_reals");
  pa_x_ffi_begin(0);
  out = pa_x_ffi_storage(16);
  pa_x_ffi_real(5.0);
  pa_x_ffi_call_aggregate(f, out, 2, 2);
  expect(pa_x_ffi_get_real(out, 0) == 5.0 && pa_x_ffi_get_real(out + 8, 0) == 2.5, "a result of two reals comes in xmm0 and xmm1");
  f = address_of("ffi_test_s_make_int_real");
  pa_x_ffi_begin(0);
  out = pa_x_ffi_storage(16);
  pa_x_ffi_int(6);
  pa_x_ffi_call_aggregate(f, out, 1, 2);
  expect(pa_x_ffi_get_int(out, 4) == 6 && pa_x_ffi_get_real(out + 8, 0) == 1.5, "an integer and a real come in rax and xmm0");
  f = address_of("ffi_test_s_make_real_int");
  pa_x_ffi_begin(0);
  out = pa_x_ffi_storage(16);
  pa_x_ffi_int(12);
  pa_x_ffi_call_aggregate(f, out, 2, 1);
  expect(pa_x_ffi_get_real(out, 0) == 1.5 && pa_x_ffi_get_int(out + 8, 4) == 12, "a real and an integer come in xmm0 and rax");
  f = address_of("ffi_test_s_make_floats");
  pa_x_ffi_begin(0);
  out = pa_x_ffi_storage(16);
  pa_x_ffi_short_real(1.25);
  pa_x_ffi_call_aggregate(f, out, 2, 0);
  expect(pa_x_ffi_get_real(out, 1) == 1.25 && pa_x_ffi_get_real(out + 4, 1) == 2.5, "two floats come in xmm0");
  f = address_of("ffi_test_s_make_floats_int");
  pa_x_ffi_begin(0);
  out = pa_x_ffi_storage(16);
  pa_x_ffi_short_real(0.5);
  pa_x_ffi_call_aggregate(f, out, 2, 1);
  expect(pa_x_ffi_get_real(out, 1) == 0.5 && pa_x_ffi_get_real(out + 4, 1) == 2.0 && pa_x_ffi_get_int(out + 8, 3) == 77, "two floats and an integer come in xmm0 and rax");
  f = address_of("ffi_test_s_make_three");
  pa_x_ffi_begin(0);
  out = pa_x_ffi_storage(16);
  pa_x_ffi_int(250);
  pa_x_ffi_call_aggregate(f, out, 1, 0);
  expect(pa_x_ffi_get_int(out, 5) == 250 && pa_x_ffi_get_int(out + 1, 5) == 251 && pa_x_ffi_get_int(out + 2, 5) == 252, "three bytes come in rax");
  /* in memory: the place is the first integral argument, which the function's own arguments follow */
  f = address_of("ffi_test_s_make_big");
  pa_x_ffi_begin(0);
  out = pa_x_ffi_storage(24);
  pa_x_ffi_int(out);
  for (int k = 1; k <= 6; k++) pa_x_ffi_int(10 * k);   /* the sixth goes to the stack: the place has taken a register */
  pa_x_ffi_call_int(f, 0);
  expect(pa_x_ffi_get_int(out, 4) == 30 && pa_x_ffi_get_int(out + 8, 4) == 70 && pa_x_ffi_get_int(out + 16, 4) == 6050, "a result in memory is written where the first argument points");
  /* a lone long double comes on the x87 stack */
  f = address_of("ffi_test_s_make_long");
  pa_x_ffi_begin(0);
  pa_x_ffi_long_real_double(3.0);
  pa_x_ffi_call_long_real(f);
  expect(pa_x_ffi_long_double(0) == 0.75, "a structure that is one long double comes on the x87 stack");
}

/* ---- (F6b-2) calls started on threads of their own: the reference interpreter's way to let the other constituents of a
   parallel clause run while a function waits.  Every function here waits for a byte in a pipe, so that the test
   says when it returns. */
extern int64_t pa_x_ffi_start(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t);
extern int64_t pa_x_ffi_done(int64_t);
extern int64_t pa_x_ffi_wait(int64_t);
extern int64_t pa_x_ffi_take(int64_t);
extern int64_t pa_x_ffi_drop(int64_t);
static int64_t wait_and_add(int64_t fd, int64_t a, int64_t *into) {
  uint8_t b = 0;
  if (read((int)fd, &b, 1) != 1) return -1;
  if (into) *into = a + b;
  return 1000 * a + b;
}
static double wait_and_halve(int64_t fd, double x) { uint8_t b = 0; return read((int)fd, &b, 1) == 1 ? x / 2 + b : -1; }
static unsigned __int128 wait_and_widen(int64_t fd, int64_t a) {
  uint8_t b = 0;
  return read((int)fd, &b, 1) == 1 ? ((unsigned __int128)(uint64_t)a << 64) | b : 0;
}
static long double wait_and_extend(int64_t fd) { uint8_t b = 0; return read((int)fd, &b, 1) == 1 ? 2.5L + b : -1; }
static void put_byte(int fd, uint8_t b) { expect(write(fd, &b, 1) == 1, "a byte goes into the pipe"); }
static void started_calls(void) {
  int one[2], two[2];
  expect(pipe(one) == 0 && pipe(two) == 0, "two pipes");
  /* a call that waits, with storage lent to it; a call made in place beside it; then the first one's result and storage */
  pa_x_ffi_begin(0);
  int64_t lent = pa_x_ffi_storage(8);
  pa_x_ffi_put_int(lent, 8, 77);
  pa_x_ffi_int(one[0]); pa_x_ffi_int(5); pa_x_ffi_int(lent);
  int64_t h = pa_x_ffi_start((int64_t)(intptr_t)&wait_and_add, 1, 4, 0, 0, 0);
  expect(h > 0, "a call is started");
  expect(pa_x_ffi_done(h) == 0, "a started call has not returned while its function waits");
  pa_x_ffi_begin(0);   /* (gives back this thread's storage of the call before: the started call's is its own now) */
  int64_t beside = pa_x_ffi_storage(8);
  pa_x_ffi_put_int(beside, 8, -1);
  expect(beside != lent, "the storage of a started call is not given to the call that begins next");
  pa_x_ffi_int(-9);
  expect(pa_x_ffi_call_int((int64_t)(intptr_t)&labs, 4) == 9, "a call in place beside a started one has its own arguments");
  put_byte(one[1], 2);
  pa_x_ffi_wait(0);
  expect(pa_x_ffi_done(h) == 1, "the wait ends when the function has returned");
  expect(pa_x_ffi_take(h) == 1, "a returned call is taken");
  expect(pa_x_ffi_call_int(0, 4) == 5002, "the next call yields the taken call's result and calls nothing");
  expect(pa_x_ffi_get_int(lent, 4) == 7, "the storage lent to a started call holds what the function wrote, after other calls began");
  pa_x_ffi_begin(0);
  pa_x_ffi_int(-3);
  expect(pa_x_ffi_call_int((int64_t)(intptr_t)&labs, 4) == 3, "and the call after that is a call again");
  expect(pa_x_ffi_take(h) == 0, "a call is taken once");
  /* two out, the second back first: a real result and a 128-bit one */
  pa_x_ffi_begin(0);
  pa_x_ffi_int(one[0]); pa_x_ffi_real(9.0);
  int64_t first = pa_x_ffi_start((int64_t)(intptr_t)&wait_and_halve, 2, 0, 0, 0, 0);
  pa_x_ffi_begin(0);
  pa_x_ffi_int(two[0]); pa_x_ffi_int(3);
  int64_t second = pa_x_ffi_start((int64_t)(intptr_t)&wait_and_widen, 3, 0, 0, 0, 0);
  expect(first > 0 && second > 0 && first != second, "two calls are out");
  put_byte(two[1], 4);
  pa_x_ffi_wait(0);
  expect(pa_x_ffi_done(second) == 1 && pa_x_ffi_done(first) == 0, "the wait ends for the one that returned, whichever");
  expect(pa_x_ffi_take(second) == 1 && pa_x_ffi_call_wide(0) == 4 && pa_x_ffi_high(0) == 3, "a taken 128-bit result has both words");
  put_byte(one[1], 1);
  pa_x_ffi_wait(0);
  expect(pa_x_ffi_take(first) == 1 && pa_x_ffi_call_real(0, 0) == 5.5, "a taken real result");
  /* a long double */
  pa_x_ffi_begin(0);
  pa_x_ffi_int(one[0]);
  h = pa_x_ffi_start((int64_t)(intptr_t)&wait_and_extend, 5, 0, 0, 0, 0);
  put_byte(one[1], 3);
  pa_x_ffi_wait(0);
  expect(pa_x_ffi_take(h) == 1 && pa_x_ffi_call_long_real(0) == 0 && pa_x_ffi_long_double(0) == 5.5, "a taken long double result");
  /* a call that nobody will take: no wait is held up by it, and it gives its record back by itself */
  pa_x_ffi_begin(0);
  pa_x_ffi_int(one[0]); pa_x_ffi_int(1); pa_x_ffi_int(0);
  h = pa_x_ffi_start((int64_t)(intptr_t)&wait_and_add, 1, 4, 0, 0, 0);
  pa_x_ffi_drop(h);
  pa_x_ffi_wait(0);   /* (at once: no call is out that somebody waits for; a wait here would be the test's time limit) */
  expect(pa_x_ffi_take(h) == 0, "a dropped call is not taken");
  put_byte(one[1], 9);
  pa_x_ffi_drop(0);
  pa_x_ffi_wait(0);
  close(one[0]); close(one[1]); close(two[0]); close(two[1]);
}

/* (X235) a text for pa_x_ffi_link_item, a character at a time */
extern int64_t pa_x_ffi_link_begin(int64_t), pa_x_ffi_link_item(int64_t), pa_x_ffi_link_run(int64_t);
static int64_t link_item(int64_t kind, const char *text) {
  pa_x_ffi_begin(0);
  for (const char *q = text; *q; q++) pa_x_ffi_path((unsigned char)*q);
  return pa_x_ffi_link_item(kind);
}
int main(int argc, char **argv) {
  structures();
  /* the lookup: the C library's, this program's own (linked with -rdynamic), none, and names that are refused */
  int64_t labs_at = address("labs");
  expect(labs_at != 0, "labs is found");
  expect(address("ffi_test_ints") == (int64_t)(intptr_t)ffi_test_ints, "the program's own function is found");
  expect(address("pa68_no_such_function") == 0, "an unknown name is not found");
  expect(address("") == 0, "an empty name is not found");
  /* a character beyond ASCII is no part of a C name: it must not be taken for the character its low byte spells */
  pa_x_ffi_begin(0);
  pa_x_ffi_name('l' + 256);
  pa_x_ffi_name('a');
  pa_x_ffi_name('b');
  pa_x_ffi_name('s');
  expect(pa_x_ffi_lookup(0) == 0, "a name with a character beyond ASCII is not found");
  /* the longest name is found; a longer one is not cut to it */
  pa_x_ffi_begin(0);
  for (int k = 0; k < 4095; k++) pa_x_ffi_name('a');
  expect(pa_x_ffi_lookup(0) == (int64_t)(intptr_t)ffi_test_long_name, "a name of 4095 characters is found");
  pa_x_ffi_begin(0);
  for (int k = 0; k < 4200; k++) pa_x_ffi_name('a');
  expect(pa_x_ffi_lookup(0) == 0, "a name of 4200 characters is not found");

  pa_x_ffi_begin(0);
  pa_x_ffi_int(-12345678901);
  expect(pa_x_ffi_call_int(labs_at, 4) == 12345678901, "labs through the caller");

  pa_x_ffi_begin(0);
  for (int k = 1; k <= 10; k++) pa_x_ffi_int(k * 1000003);
  expect(pa_x_ffi_fits(0) == 1, "ten integers fit");
  expect(pa_x_ffi_call_int((int64_t)(intptr_t)ffi_test_ints, 4) ==
             ffi_test_ints(1000003, 2000006, 3000009, 4000012, 5000015, 6000018, 7000021, 8000024, 9000027, 10000030),
         "ten integers, four on the stack");

  pa_x_ffi_begin(0);
  for (int k = 1; k <= 11; k++) pa_x_ffi_real(k + 0.25);
  expect(pa_x_ffi_call_real((int64_t)(intptr_t)ffi_test_reals, 0) ==
             ffi_test_reals(1.25, 2.25, 3.25, 4.25, 5.25, 6.25, 7.25, 8.25, 9.25, 10.25, 11.25),
         "eleven doubles, three on the stack");

  pa_x_ffi_begin(0);
  pa_x_ffi_int(-7);          /* i1 */
  pa_x_ffi_real(1.5);        /* d1 */
  pa_x_ffi_short_real(2.5);  /* f1 */
  pa_x_ffi_int(1LL << 40);   /* i2 */
  pa_x_ffi_real(-3.25);      /* d2 */
  pa_x_ffi_int(-300);        /* i3 */
  pa_x_ffi_short_real(0.5);  /* f2 */
  pa_x_ffi_real(4.75);       /* d3 */
  pa_x_ffi_int(-5);          /* i4 */
  pa_x_ffi_real(6.5);        /* d4 */
  pa_x_ffi_int(4000000000);  /* i5 */
  pa_x_ffi_short_real(-1.5); /* f3 */
  pa_x_ffi_real(7.125);      /* d5 */
  pa_x_ffi_int(-9);          /* i6 */
  pa_x_ffi_short_real(8.5);  /* f4: the eight real registers are taken, the first argument on the stack */
  pa_x_ffi_int(11);          /* i7: the six integer registers are taken */
  pa_x_ffi_real(9.75);       /* g2 */
  pa_x_ffi_short_real(10.5); /* f5 */
  pa_x_ffi_int(-13);         /* i8 */
  pa_x_ffi_real(12.25);      /* d9 */
  expect(pa_x_ffi_fits(0) == 1, "the mixed arguments fit");
  expect(pa_x_ffi_call_real((int64_t)(intptr_t)ffi_test_mixed, 0) ==
             ffi_test_mixed(-7, 1.5, 2.5f, 1LL << 40, -3.25, -300, 0.5f, 4.75, -5, 6.5, 4000000000u, -1.5f, 7.125, -9, 8.5f, 11,
                            9.75, 10.5f, -13, 12.25),
         "integers, doubles and floats beyond both sets of registers");

  pa_x_ffi_begin(0);
  pa_x_ffi_short_real(1.5);
  pa_x_ffi_short_real(-2.5);
  expect(pa_x_ffi_call_real((int64_t)(intptr_t)ffi_test_float, 1) == -3.75, "a float result");

  pa_x_ffi_begin(0);
  pa_x_ffi_int(424242);
  expect(pa_x_ffi_call_int((int64_t)(intptr_t)ffi_test_void, 0) == 0 && noted == 424242, "no result");

  /* the kinds of an integral result: 1 to 4 signed, 5 to 8 unsigned, 9 bool */
  static const struct {
    int64_t low, kind, want;
  } results[] = {{0x80, 1, -128},        {0x7f, 1, 127},          {0x8000, 2, -32768},          {0x1234, 2, 0x1234},
                 {0x80000000, 3, -2147483648LL}, {0x7fffffff, 3, 2147483647}, {0x80, 5, 128},     {0xffff, 6, 65535},
                 {0xffffffff, 7, 4294967295LL},  {0x100, 9, 0},           {0x01, 9, 1},                 {0x40, 9, 1}};
  for (unsigned k = 0; k < sizeof results / sizeof results[0]; k++) {
    pa_x_ffi_begin(0);
    pa_x_ffi_int(results[k].low);
    char what[80];
    snprintf(what, sizeof what, "a result of kind %d with the low bits %#llx", (int)results[k].kind,
             (unsigned long long)results[k].low);
    expect(pa_x_ffi_call_int((int64_t)(intptr_t)ffi_test_dirty, results[k].kind) == results[k].want, what);
  }
  pa_x_ffi_begin(0);
  pa_x_ffi_int(0);
  expect(pa_x_ffi_call_int((int64_t)(intptr_t)ffi_test_high, 9) == 0, "a bool whose byte is zero under set bits is FALSE");
  pa_x_ffi_begin(0);
  pa_x_ffi_int(5);
  expect(pa_x_ffi_call_int((int64_t)(intptr_t)ffi_test_dirty, 4) == ((int64_t)0xA5A5A5A500000000 | 5), "a word comes whole");
  pa_x_ffi_begin(0);
  pa_x_ffi_int(5);
  expect(pa_x_ffi_call_int((int64_t)(intptr_t)ffi_test_dirty, 8) == ((int64_t)0xA5A5A5A500000000 | 5), "an unsigned word comes whole");

  /* 128-bit integers */
  {
    const unsigned __int128 one = 1, a = (one << 100) + 12345, b = (one << 127) + 7, w = (one << 90) - 1;
    pa_x_ffi_begin(0);
    pa_x_ffi_wide((int64_t)a, (int64_t)(a >> 64));
    pa_x_ffi_wide((int64_t)b, (int64_t)(b >> 64));
    unsigned __int128 want = ffi_test_wide2(a, b);
    int64_t low = pa_x_ffi_call_wide((int64_t)(intptr_t)ffi_test_wide2);
    expect(low == (int64_t)want && pa_x_ffi_high(0) == (int64_t)(want >> 64), "two 128-bit integers in registers, a 128-bit result");
    pa_x_ffi_begin(0);
    for (int k = 1; k <= 5; k++) pa_x_ffi_int(k * 11);
    pa_x_ffi_wide((int64_t)w, (int64_t)(w >> 64));
    pa_x_ffi_int(-3);
    want = ffi_test_wide_split(11, 22, 33, 44, 55, w, -3);
    low = pa_x_ffi_call_wide((int64_t)(intptr_t)ffi_test_wide_split);
    expect(low == (int64_t)want && pa_x_ffi_high(0) == (int64_t)(want >> 64), "a 128-bit integer on the stack, the register after it taken");
    pa_x_ffi_begin(0);
    for (int k = 1; k <= 7; k++) pa_x_ffi_int(k);
    pa_x_ffi_wide((int64_t)w, (int64_t)(w >> 64));
    pa_x_ffi_int(9);
    want = ffi_test_wide_odd(1, 2, 3, 4, 5, 6, 7, w, 9);
    low = pa_x_ffi_call_wide((int64_t)(intptr_t)ffi_test_wide_odd);
    expect(low == (int64_t)want && pa_x_ffi_high(0) == (int64_t)(want >> 64), "a 128-bit integer after one word of the stack");
  }

  /* long double: a value a double holds goes as that double, any other as its sign, its significand in two halves and
     its exponent; a result comes back the same way */
  {
    static const long double values[] = {1.0L,          -2.5L,       1.0L / 3,    -1.0L / 7,          1e19L,  LDBL_MAX, -LDBL_MAX,
                                         LDBL_MIN,      -4e-4940L,   3.6e-4951L,  18446744073709551615.0L, 0.0L, -0.0L,
                                         (long double)INFINITY, -(long double)INFINITY};
    int n = sizeof values / sizeof values[0], wrong = 0, parts = 0;
    for (int k = 0; k < n; k++) {
      long double x = values[k];
      pa_x_ffi_begin(0);
      if ((long double)(double)x == x) pa_x_ffi_long_real_double((double)x);
      else {
        int e;
        long double m = frexpl(fabsl(x), &e);
        uint64_t significand = (uint64_t)ldexpl(m, 64);
        pa_x_ffi_long_real_parts((int64_t)(significand >> 32), (int64_t)(significand & 0xFFFFFFFF), e - 64, x < 0);
      }
      long double got;
      if (pa_x_ffi_call_long_real((int64_t)(intptr_t)ffi_test_long_same) == 0) got = (long double)pa_x_ffi_long_double(0);
      else {
        parts++;
        got = ldexpl((long double)(((uint64_t)pa_x_ffi_long_part(1) << 32) | (uint64_t)pa_x_ffi_long_part(2)), (int)pa_x_ffi_long_part(3));
        if (pa_x_ffi_long_part(0)) got = -got;
      }
      if (memcmp(&got, &x, 10) != 0) wrong++;
    }
    expect(wrong == 0, "long double values there and back, bit for bit");
    expect(parts == 8, "the eight values a double does not hold come back in parts");
    pa_x_ffi_begin(0);
    pa_x_ffi_long_real_double((double)NAN);
    expect(pa_x_ffi_call_long_real((int64_t)(intptr_t)ffi_test_long_same) == 0 && pa_x_ffi_long_double(0) != pa_x_ffi_long_double(0),
           "what is no number stays none");
    pa_x_ffi_begin(0);
    pa_x_ffi_long_real_double(1.5);
    pa_x_ffi_long_real_double(-2.0);
    pa_x_ffi_long_real_double(0.25);
    expect(pa_x_ffi_call_long_real((int64_t)(intptr_t)ffi_test_long3) == 0 && pa_x_ffi_long_double(0) == -2.75, "three long doubles on the stack");
    pa_x_ffi_begin(0);
    for (int k = 1; k <= 7; k++) pa_x_ffi_int(k);
    pa_x_ffi_long_real_double(0.5);
    pa_x_ffi_int(9);
    pa_x_ffi_long_real_double(-0.125);
    expect(pa_x_ffi_call_long_real((int64_t)(intptr_t)ffi_test_long_odd) == 0 &&
               (long double)pa_x_ffi_long_double(0) == ffi_test_long_odd(1, 2, 3, 4, 5, 6, 7, 0.5L, 9, -0.125L),
           "long doubles after one and after four words of the stack");
  }

  /* storage lent for a call: zeroed, aligned for every C type, several blocks apart from each other, and every value
     put into it lies there as its C type and comes out as it went in */
  {
    pa_x_ffi_begin(0);
    int64_t a = pa_x_ffi_storage(100), b = pa_x_ffi_storage(1), c = pa_x_ffi_storage(0);
    expect(a != 0 && b != 0 && c != 0 && a % 16 == 0 && b % 16 == 0 && c % 16 == 0, "storage is lent at an alignment of sixteen");
    expect((a + 100 <= b || b + 1 <= a) && (a + 100 <= c || c <= a) && b != c, "the blocks lie apart");
    int zeroed = 1;
    for (int k = 0; k < 100; k++) zeroed &= ((const char *)(intptr_t)a)[k] == 0;
    expect(zeroed, "lent storage is zeroed");
    expect(pa_x_ffi_storage(-1) == 0, "no storage of a negative size");
    int8_t i8; int16_t i16; int32_t i32; int64_t i64; float f; double d; long double l;
    pa_x_ffi_put_int(a, 1, -2); memcpy(&i8, (void *)(intptr_t)a, 1);
    pa_x_ffi_put_int(a + 2, 2, -300); memcpy(&i16, (void *)(intptr_t)(a + 2), 2);
    pa_x_ffi_put_int(a + 4, 4, -70000); memcpy(&i32, (void *)(intptr_t)(a + 4), 4);
    pa_x_ffi_put_int(a + 8, 8, -5000000000); memcpy(&i64, (void *)(intptr_t)(a + 8), 8);
    expect(i8 == -2 && i16 == -300 && i32 == -70000 && i64 == -5000000000, "integers lie in storage by their width");
    expect(((const char *)(intptr_t)a)[1] == 0, "an integer of one byte leaves the next byte alone");
    expect(pa_x_ffi_get_int(a, 1) == -2 && pa_x_ffi_get_int(a, 5) == 254 && pa_x_ffi_get_int(a + 2, 2) == -300 && pa_x_ffi_get_int(a + 2, 6) == 65236 &&
               pa_x_ffi_get_int(a + 4, 3) == -70000 && pa_x_ffi_get_int(a + 4, 7) == 4294897296 && pa_x_ffi_get_int(a + 8, 4) == -5000000000 &&
               pa_x_ffi_get_int(a + 8, 8) == -5000000000,
           "integers come out of storage by the kind asked for");
    pa_x_ffi_put_int(a + 16, 1, 0x40);
    expect(pa_x_ffi_get_int(a + 16, 9) == 1 && pa_x_ffi_get_int(a + 17, 9) == 0, "a truth value comes out as one or zero");
    pa_x_ffi_put_real(a + 24, 4, 0.1); memcpy(&f, (void *)(intptr_t)(a + 24), 4);
    pa_x_ffi_put_real(a + 32, 8, 0.1); memcpy(&d, (void *)(intptr_t)(a + 32), 8);
    expect(f == 0.1f && d == 0.1 && pa_x_ffi_get_real(a + 24, 1) == (double)0.1f && pa_x_ffi_get_real(a + 32, 0) == 0.1, "reals of both formats in storage");
    expect(((const char *)(intptr_t)a)[28] == 0, "a float leaves the bytes after it alone");
    pa_x_ffi_put_long_real_double(a + 48, -2.5); memcpy(&l, (void *)(intptr_t)(a + 48), 10);
    expect(l == -2.5L && pa_x_ffi_get_long_real(a + 48) == 0 && pa_x_ffi_long_double(0) == -2.5, "a long double that a double holds, in storage");
    {
      long double third = -1.0L / 3; int e;
      long double m = frexpl(fabsl(third), &e);
      uint64_t significand = (uint64_t)ldexpl(m, 64);
      pa_x_ffi_put_long_real_parts(a + 64, (int64_t)(significand >> 32), (int64_t)(significand & 0xFFFFFFFF), e - 64, 1);
      memcpy(&l, (void *)(intptr_t)(a + 64), 10);
      expect(l == third, "a long double in parts lies in storage exactly");
      expect(pa_x_ffi_get_long_real(a + 64) == 1 && pa_x_ffi_long_part(0) == 1 && pa_x_ffi_long_part(1) == (int64_t)(significand >> 32) &&
                 pa_x_ffi_long_part(2) == (int64_t)(significand & 0xFFFFFFFF) && pa_x_ffi_long_part(3) == e - 64,
             "and comes out in the same parts");
    }
    /* a function called with lent storage: it writes there, and the storage lasts until the next call begins */
    pa_x_ffi_begin(0);
    int64_t p = pa_x_ffi_storage(16), q = pa_x_ffi_storage(16);
    pa_x_ffi_put_int(p, 8, 111); pa_x_ffi_put_int(q, 8, 222);
    pa_x_ffi_int(p); pa_x_ffi_int(q);
    pa_x_ffi_call_int((int64_t)(intptr_t)ffi_test_swap, 0);
    expect(pa_x_ffi_get_int(p, 4) == 222 && pa_x_ffi_get_int(q, 4) == 111, "a function writes into lent storage");
    /* the storage of a call is given back when the next call begins: a thousand calls of 4 KiB each leave nothing behind */
    pa_x_ffi_begin(0);
    struct mallinfo2 before = mallinfo2();
    for (int k = 0; k < 1000; k++) {
      pa_x_ffi_begin(0);
      expect(pa_x_ffi_storage(4096) != 0, "storage in a call after many");
    }
    pa_x_ffi_begin(0);
    struct mallinfo2 after = mallinfo2();
    expect(after.uordblks < before.uordblks + 100000, "the storage of a call is given back when the next begins");
  }

  /* libraries: a file that does not exist; a file in a directory whose name has characters of two, three and four
     bytes (a link to the mathematical library's file, found through one of its functions); a library that is part
     of the process */
  pa_x_ffi_begin(0);
  for (const char *q = "/pa68/no/such/file.so"; *q; q++) pa_x_ffi_path((unsigned char)*q);
  expect(pa_x_ffi_open(0) == 0, "a file that does not exist is not loaded");
  {
    char dir[4200], sub[4300], file[4400];
    const char *tmp = getenv("TMPDIR");
    Dl_info info;
    snprintf(dir, sizeof dir, "%s/pa68ffitest.XXXXXX", tmp && *tmp ? tmp : "/tmp");
    int made = mkdtemp(dir) != NULL && dladdr((void *)(intptr_t)cosl, &info) != 0 && info.dli_fname != NULL;
    if (made) {
      snprintf(sub, sizeof sub, "%s/\xC3\xA4\xE2\x82\xAC\xF0\x9F\x98\x80", dir);   /* U+00E4, U+20AC, U+1F600 */
      snprintf(file, sizeof file, "%s/libshared.so", sub);
      made = mkdir(sub, 0700) == 0 && symlink(info.dli_fname, file) == 0;
    }
    expect(made, "a directory with a name beyond ASCII and a link in it are made");
    if (made) {
      pa_x_ffi_begin(0);
      for (const char *q = dir; *q; q++) pa_x_ffi_path((unsigned char)*q);
      pa_x_ffi_path('/');
      pa_x_ffi_path(0xE4);
      pa_x_ffi_path(0x20AC);
      pa_x_ffi_path(0x1F600);
      for (const char *q = "/libshared.so"; *q; q++) pa_x_ffi_path((unsigned char)*q);
      expect(pa_x_ffi_open(0) == 1, "a file under a directory named beyond ASCII is loaded");
      unlink(file);
      rmdir(sub);
    }
    rmdir(dir);
  }
  pa_x_ffi_begin(0);
  for (const char *q = "libm.so.6"; *q; q++) pa_x_ffi_path((unsigned char)*q);
  expect(pa_x_ffi_open(0) == 1, "the mathematical library is loaded by its file name");
  pa_x_ffi_begin(0);
  pa_x_ffi_path('m');
  expect(pa_x_ffi_loaded(0) == 1, "the library m is part of the process");
  pa_x_ffi_begin(0);
  pa_x_ffi_path('c');
  expect(pa_x_ffi_loaded(0) == 1, "the library c is part of the process");
  pa_x_ffi_begin(0);
  for (const char *q = "pa68nosuchlibrary"; *q; q++) pa_x_ffi_path((unsigned char)*q);
  expect(pa_x_ffi_loaded(0) == 0, "an unknown library is not part of the process");
  pa_x_ffi_begin(0);
  for (const char *q = "c.s"; *q; q++) pa_x_ffi_path((unsigned char)*q);
  expect(pa_x_ffi_loaded(0) == 0, "the beginning of a library's file name names no library");
  pa_x_ffi_begin(0);
  expect(pa_x_ffi_loaded(0) == 0 && pa_x_ffi_open(0) == 0, "no name names no library");

  /* (X235) why a file was not loaded (pa_x_ffi_open_error): a text under a library's name, refused with a reason that names
     the file; a load that succeeds leaves no reason */
  {
    char dir[4200], f[4400];
    const char *tmp = getenv("TMPDIR");
    snprintf(dir, sizeof dir, "%s/pa68ffiwhy.XXXXXX", tmp && *tmp ? tmp : "/tmp");
    int made = mkdtemp(dir) != NULL;
    expect(made, "a directory for a text is made");
    if (made) {
      snprintf(f, sizeof f, "%s/libtext.so", dir);
      FILE *o = fopen(f, "w");
      expect(o != NULL && fputs("GROUP ( nothing )\n", o) >= 0 && fclose(o) == 0, "a text is written");
      pa_x_ffi_begin(0);
      for (const char *q = f; *q; q++) pa_x_ffi_path((unsigned char)*q);
      expect(pa_x_ffi_open(0) == 0 && pa_x_ffi_open_error(0) > 0 && pa_x_ffi_open_error(-1) == -1, "a text is not loaded and the system says why");
      char why[4200]; int64_t k = 0, c;
      while ((c = pa_x_ffi_open_error(k)) >= 0 && k < (int64_t)sizeof why - 1) why[k++] = (char)c;
      why[k] = 0;
      expect(strstr(why, f) != NULL, "the reason names the file");
      pa_x_ffi_begin(0);
      for (const char *q = "libm.so.6"; *q; q++) pa_x_ffi_path((unsigned char)*q);
      expect(pa_x_ffi_open(0) == 1 && pa_x_ffi_open_error(0) == -1, "a load that succeeds leaves no reason");
      unlink(f);
      rmdir(dir);
    }
  }

  /* more than the caller offers: six registers and thirty-two stack words */
  pa_x_ffi_begin(0);
  for (int k = 0; k < 38; k++) pa_x_ffi_int(k);
  expect(pa_x_ffi_fits(0) == 1, "thirty-eight integers fit");
  pa_x_ffi_int(38);
  expect(pa_x_ffi_fits(0) == 0, "thirty-nine integers do not fit");
  pa_x_ffi_begin(0);
  expect(pa_x_ffi_fits(0) == 1, "a new call starts afresh");

  started_calls();

  /* (X235, round three) given the helper (argv[1]) and a library that defines a name the runtime exports (argv[2]) */
  if (argc > 2) {
    /* the second review's O2: a runtime name is taken from the engine itself, never from a library */
    void *h = dlopen(argv[2], RTLD_NOW | RTLD_GLOBAL);
    expect(h != NULL, "a library that defines a name the runtime exports is loaded");
    expect(address("pa68_sys_flush_fd") == 0, "a name the runtime exports is not taken from a library that defines it");
    expect(address("pa_x_ffi_begin") == (int64_t)(intptr_t)pa_x_ffi_begin, "a name the runtime exports is taken from the engine that has it");
    /* the second review's F10: no directory for the object can be made (4, and why); the helper is waited for where
       SIGCHLD is ignored */
    const char *tmp = getenv("TMPDIR");
    char keep[4200]; snprintf(keep, sizeof keep, "%s", tmp && *tmp ? tmp : "/tmp");
    setenv("TMPDIR", "/nonexistent-pa68-ffi-test/dir", 1);
    pa_x_ffi_link_begin(0); link_item(1, argv[1]); link_item(2, "ffi_test"); link_item(5, "labs");
    expect(pa_x_ffi_link_run(0) == 4, "no directory for the object: status 4");
    char why[4200]; int64_t k = 0, c;
    while ((c = pa_x_ffi_open_error(k)) >= 0 && k < (int64_t)sizeof why - 1) why[k++] = (char)c;
    why[k] = 0;
    expect(strstr(why, "/nonexistent-pa68-ffi-test/dir") != NULL, "the reason names the directory");
    setenv("TMPDIR", keep, 1);
    signal(SIGCHLD, SIG_IGN);
    pa_x_ffi_link_begin(0); link_item(1, argv[1]); link_item(2, "ffi_test"); link_item(5, "labs");
    expect(pa_x_ffi_link_run(0) == 0, "the helper is waited for where SIGCHLD is ignored");
    expect(address("labs") == (int64_t)(intptr_t)dlsym(RTLD_DEFAULT, "labs"), "the hole is bound to the C library's labs");
    signal(SIGCHLD, SIG_DFL);
    /* (round four, the third review's F8) a datum this program has a copy of (it names environ itself), under each of the
       C library's names for it: the copy, which the C library uses */
    pa_x_ffi_link_begin(0); link_item(1, argv[1]); link_item(2, "ffi_test");
    link_item(5, "environ"); link_item(5, "__environ"); link_item(5, "_environ");
    expect(pa_x_ffi_link_run(0) == 0, "the C library's three names of the environment are linked");
    int64_t copy = (int64_t)(intptr_t)&environ;
    expect(address("environ") == copy && address("__environ") == copy && address("_environ") == copy, "every name of a copied datum is the copy");
  }
  if (failures == 0) printf("ffi_test: every call as expected\n");
  return failures != 0;
}
