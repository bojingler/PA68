/* ffi_test.c - the generic caller of C functions (rt/c/pa68ffi.c), which the reference interpreter uses, tried from C:
   arguments beyond the registers (the C library has no function with that many), every kind of result with the bits
   beyond its type set, the lookup by name, and a call with more than the caller offers.  Linked with pa68ffi.o alone. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

extern int64_t pa_x_ffi_begin(int64_t);
extern int64_t pa_x_ffi_name(int64_t);
extern int64_t pa_x_ffi_lookup(int64_t);
extern int64_t pa_x_ffi_int(int64_t);
extern int64_t pa_x_ffi_real(double);
extern int64_t pa_x_ffi_short_real(double);
extern int64_t pa_x_ffi_fits(int64_t);
extern int64_t pa_x_ffi_call_int(int64_t, int64_t);
extern double pa_x_ffi_call_real(int64_t, int64_t);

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

/* a function whose symbol has the longest name the caller takes, 511 characters: a longer name must not be cut to it */
#define A16 "aaaaaaaaaaaaaaaa"
#define A64 A16 A16 A16 A16
#define A256 A64 A64 A64 A64
int64_t ffi_test_long_name(void) __asm__(A256 A64 A64 A64 A16 A16 A16 "aaaaaaaaaaaaaaa");
int64_t ffi_test_long_name(void) { return 511; }

static int64_t address(const char *name) {
  pa_x_ffi_begin(0);
  for (const char *p = name; *p; p++) pa_x_ffi_name((unsigned char)*p);
  return pa_x_ffi_lookup(0);
}

int main(void) {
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
  for (int k = 0; k < 511; k++) pa_x_ffi_name('a');
  expect(pa_x_ffi_lookup(0) == (int64_t)(intptr_t)ffi_test_long_name, "a name of 511 characters is found");
  pa_x_ffi_begin(0);
  for (int k = 0; k < 600; k++) pa_x_ffi_name('a');
  expect(pa_x_ffi_lookup(0) == 0, "a name of 600 characters is not found");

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

  /* more than the caller offers: six registers and sixteen stack words */
  pa_x_ffi_begin(0);
  for (int k = 0; k < 22; k++) pa_x_ffi_int(k);
  expect(pa_x_ffi_fits(0) == 1, "twenty-two integers fit");
  pa_x_ffi_int(22);
  expect(pa_x_ffi_fits(0) == 0, "twenty-three integers do not fit");
  pa_x_ffi_begin(0);
  expect(pa_x_ffi_fits(0) == 1, "a new call starts afresh");

  if (failures == 0) printf("ffi_test: every call as expected\n");
  return failures != 0;
}
