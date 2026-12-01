/* pa68isa.h - the processor's vector level from cpuid's words and XCR0 (X170): 0 = the x86-64 baseline (SSE2), 1 = x86-64-v2,
   2 = x86-64-v3 (AVX2, with the AVX state enabled), 3 = x86-64-v4 (AVX-512 F, BW, CD, DQ, VL, with the opmask and ZMM
   state enabled), the levels of the x86-64 psABI.  A level is the processor's only where cpuid announces every feature
   of it AND the system has enabled the state of its registers (a feature that cpuid announces alone is not trusted).
   Two translation units take this text in under names of their own (PA_ISA_NAME): rt/c/pa68platform.c, which answers
   pa_x_isa_level, and rt/c/pa68start.c, the start check, which is compiled for the baseline (D105: the rest of a build is
   made for its level, the Makefile's PA68_MARCH) and runs before anything else of a program or a tool.  PA68_ISA (sse2, sse4, avx2, avx512)
   lowers the level for a test, never raises it; another value leaves it as found. */
#ifndef PA_ISA_NAME
#define PA_ISA_NAME(n) pa_isa_##n
#endif
#include <cpuid.h>
#include <stdlib.h>
#include <string.h>

/* the features cpuid reports: leaf 1 (ecx, edx), leaf 7 subleaf 0 (ebx), leaf 0x80000001 (ecx), and XCR0 where
   OSXSAVE says it may be read; the decision as a function of them alone, so that the unit test can give it any */
typedef struct { unsigned l1c, l1d, l7b, ex1c; unsigned long long xcr0; int has7, hasex, xsave_ok; } pa_isa_facts;
static int PA_ISA_NAME(decide)(const pa_isa_facts *f) {
  unsigned c = f->l1c;
  int v2 = (c & bit_SSE3) && (c & bit_SSSE3) && (c & bit_SSE4_1) && (c & bit_SSE4_2) && (c & bit_POPCNT) && (c & bit_CMPXCHG16B)
           && f->hasex && (f->ex1c & bit_LAHF_LM);
  if (!v2) return 0;
  int os_avx = f->xsave_ok && (c & bit_OSXSAVE) && (f->xcr0 & 0x6) == 0x6;   /* the SSE and AVX state */
  int v3 = os_avx && (c & bit_AVX) && (c & bit_FMA) && (c & bit_F16C) && (c & bit_MOVBE) && (c & bit_XSAVE) && f->has7
           && (f->l7b & bit_AVX2) && (f->l7b & bit_BMI) && (f->l7b & bit_BMI2) && (f->ex1c & bit_LZCNT);
  if (!v3) return 1;
  int os_zmm = (f->xcr0 & 0xe0) == 0xe0;   /* the opmask, the upper halves of ZMM0-15 and ZMM16-31 */
  int v4 = os_zmm && (f->l7b & bit_AVX512F) && (f->l7b & bit_AVX512BW) && (f->l7b & bit_AVX512CD) && (f->l7b & bit_AVX512DQ)
           && (f->l7b & bit_AVX512VL);
  return v4 ? 3 : 2;
}
static void PA_ISA_NAME(read)(pa_isa_facts *f) {
  unsigned a, b, c, d;
  memset(f, 0, sizeof *f);
  if (__get_cpuid(1, &a, &b, &c, &d)) { f->l1c = c; f->l1d = d; }
  if (__get_cpuid_count(7, 0, &a, &b, &c, &d)) { f->has7 = 1; f->l7b = b; }
  if (__get_cpuid(0x80000001, &a, &b, &c, &d)) { f->hasex = 1; f->ex1c = c; }
  if (f->l1c & bit_OSXSAVE) {
    unsigned lo, hi; __asm__ volatile ("xgetbv" : "=a"(lo), "=d"(hi) : "c"(0));
    f->xcr0 = ((unsigned long long)hi << 32) | lo; f->xsave_ok = 1;
  }
}
/* the level PA68_ISA asks for, -1 for none or for a value that names none */
static int PA_ISA_NAME(asked)(const char *v) {
  if (v == 0) return -1;
  if (strcmp(v, "sse2") == 0) return 0;
  if (strcmp(v, "sse4") == 0) return 1;
  if (strcmp(v, "avx2") == 0) return 2;
  if (strcmp(v, "avx512") == 0) return 3;
  return -1;
}
