/* unit test of a long real inside a union (rt/c/pa68rt.h: pa_lreal_box, pa_lreal_unbox; doc/cabi.md, "A long real
   inside a union"): the box has the size, the alignment and the bytes of a long double, its ten bytes as they are and
   zeros in the six behind them, whatever stood there; and the long double comes back bit for bit: zeros of both signs,
   denormals, pseudo-denormals, unnormals, infinities, quiet and signalling NaNs with their payloads, the least and the
   greatest values, and values at random.  Compiled as it is and with PA_PORTABLE_BOX, the form without the processor's
   own load.  Where a long double is a binary128 (WebAssembly) all its sixteen bytes are value: they come back as they are. */
#define PA_PROGRAM 1
#include "pa68rt.h"
#include <float.h>
#include <stdio.h>
#include <string.h>
static const char *pa_pos(int64_t node) { (void)node; return "box_test"; }
static int failures = 0;
#define CHECK(c, m, e) do { if (!(c)) { if (failures < 20) printf("box_test: FAIL %s of %04x %016llx (line %d)\n", #c, (unsigned)(e), (unsigned long long)(m), __LINE__); failures++; } } while (0)

/* a union as the C backend writes one: a long real beside what fills all sixteen bytes */
typedef struct { int32_t tag; union { pa_lreal_boxed a1; pa_ref a2; pa_wide a3; int32_t none; } u; } united;
typedef struct { int32_t tag; union { pa_lreal a1; pa_ref a2; pa_wide a3; int32_t none; } u; } united_plain;
_Static_assert(sizeof(united) == sizeof(united_plain) && _Alignof(united) == _Alignof(united_plain) && offsetof(united, u) == offsetof(united_plain, u), "the layout of a union");

__attribute__((noinline)) static pa_lreal_boxed box(const pa_lreal *x) { return pa_lreal_box(*x); }
__attribute__((noinline)) static void unbox(pa_lreal *x, const pa_lreal_boxed *b) { *x = pa_lreal_unbox(*b); }
__attribute__((noinline)) static united in(pa_lreal x) { united v; memset((void *)&v, 0xA5, sizeof v); v.tag = 1; v.u.a1 = pa_lreal_box(x); return v; }
__attribute__((noinline)) static pa_lreal out(united v) { return v.tag == 1 ? pa_lreal_unbox(v.u.a1) : 0; }

#if LDBL_MANT_DIG == 64
static void one(uint64_t m, uint16_t e) {
  unsigned char b[16], zeros[6] = { 0 }; memset(b, 0x5A, sizeof b); memcpy(b, &m, 8); memcpy(b + 8, &e, 2);
  pa_lreal x; memcpy(&x, b, 16);                                /* the six bytes behind the ten are stained */
  pa_lreal_boxed r = box(&x);
  CHECK(memcmp(&r, b, 10) == 0 && memcmp((char *)&r + 10, zeros, 6) == 0, m, e);
  CHECK(r.low == m && r.high == e, m, e);
  pa_lreal y; memset(&y, 0xC3, sizeof y); unbox(&y, &r); CHECK(memcmp(&y, b, 10) == 0, m, e);
  memset((char *)&r + 10, 0x77, 6); memset(&y, 0xC3, sizeof y); unbox(&y, &r); CHECK(memcmp(&y, b, 10) == 0, m, e);   /* a box another engine wrote: ten bytes count */
  united v = in(x); CHECK(memcmp(&v.u.a1, b, 10) == 0 && memcmp((char *)&v.u.a1 + 10, zeros, 6) == 0, m, e);
  pa_lreal z = out(v); CHECK(memcmp(&z, b, 10) == 0, m, e);
}

#else
static void one(uint64_t m, uint16_t e) {
  uint64_t w[2] = { m, (uint64_t)e << 48 | (m * 0x9e3779b97f4a7c15ull) >> 16 }; pa_lreal x, y; memcpy(&x, w, 16);
  pa_lreal_boxed r = box(&x); CHECK(memcmp(&r, w, 16) == 0, m, e);
  unbox(&y, &r); CHECK(memcmp(&y, w, 16) == 0, m, e);
  united v = in(x); CHECK(memcmp(&v.u.a1, w, 16) == 0, m, e); y = out(v); CHECK(memcmp(&y, w, 16) == 0, m, e);
}
#endif

int main(void) {
  static const uint64_t significands[] = { 0, 1, 0x7ffull, 0x800ull, 0x3fffffffffffffffull, 0x4000000000000000ull, 0x4000000000000001ull, 0x7fffffffffffffffull,
                                           0x8000000000000000ull, 0x8000000000000001ull, 0xbfffffffffffffffull, 0xc000000000000000ull, 0xc000000000111800ull, 0xffffffffffffffffull };
  static const uint16_t exponents[] = { 0, 1, 2, 0x3ffe, 0x3fff, 0x4000, 0x403e, 0x7ffd, 0x7ffe, 0x7fff };
  int n = 0;
  for (unsigned i = 0; i < sizeof significands / sizeof *significands; i++)
    for (unsigned j = 0; j < sizeof exponents / sizeof *exponents; j++) { one(significands[i], exponents[j]); one(significands[i], exponents[j] | 0x8000); n += 2; }
  uint64_t s = 0x9e3779b97f4a7c15ull;
  for (int i = 0; i < 100000; i++) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; one(s, (uint16_t)(s >> 23)); n++; }
  if (failures) { printf("box_test: %d failures\n", failures); return 1; }
  printf("box_test: %d values of %d bits in and out of a union, bit for bit\n", n, LDBL_MANT_DIG);
  return 0;
}
