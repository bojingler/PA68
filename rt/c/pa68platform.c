/* pa68platform.c - the platform record (X24, X96): what the machine a program runs on reports about its memory system.

   The standard prelude declares the record as a value (rt/prelude/platform.a68: pa68_platform, the size of a cache
   line, the data caches of three levels and how many processors share one, the processors on line) and asks for
   its eight numbers through the hole `platform item`.  This is what answers, for every engine: the compiled ones
   through pa_h_platform_item of the ABI text, the reference interpreter through FOREIGNCALLS.  The numbers are read
   from the system at the first question, once a process, and stay as they were read: a run sees one record.

   Until X96 the prelude read the files itself, in PA/68, when it was elaborated: seventeen small files, each
   through a read buffer of 64 KiB from the heap (a quarter of a millisecond of every start).  The reading here
   takes no storage: a file is opened, its first line passed over byte by byte, and closed.

   Linux reports the caches of a processor in /sys/devices/system/cpu/cpu0/cache/indexK (level, type, size,
   shared_cpu_list, coherency_line_size), numbered from 0 without a gap, and the processors in
   /sys/devices/system/cpu/online.  Where a system reports nothing the values of the generic processor stand
   (TARGETS: a line of 64 bytes, 32 KiB of first and 512 KiB of second level cache for one processor each, no third
   level, one processor).  What is taken of a file is its first line; a number is the digits it begins with, in
   units of 1024 or 1048576 when a K or an M follows; a list of numbers and ranges (0-7,64-71) names so many
   numbers.  The arithmetic is that of the prelude's text it replaces (the platform's word, wrapping), so that the
   record is the same for whatever a system may report; a level that is none of 1 to 3 is passed over.

   Behind it the processor's vector level (pa_x_isa_level, X170), which the runtime's vector kernels and the programs
   compiled for a level ask. */
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <unistd.h>

/* the first line of a file, byte by byte */
typedef struct { int fd; int at, n; unsigned char b[256]; } pa_line;
static void pa_line_open(pa_line *l, const char *root, int index, const char *name) {
  char path[512]; size_t k = 0;
  for (const char *p = root; *p && k < sizeof path - 64; p++) path[k++] = *p;
  if (index >= 0) { for (const char *p = "cpu0/cache/index"; *p; p++) path[k++] = *p; path[k++] = (char)('0' + index); path[k++] = '/'; }
  for (const char *p = name; *p && k < sizeof path - 1; p++) path[k++] = *p;
  path[k] = 0;
  l->fd = open(path, O_RDONLY | O_CLOEXEC); l->at = l->n = 0;
}
static int pa_line_char(pa_line *l) {   /* the next byte of the line; -1 at its end, at the end of the file and for a file that cannot be read */
  if (l->fd < 0) return -1;
  if (l->at == l->n) {
    ssize_t k; do k = read(l->fd, l->b, sizeof l->b); while (k < 0 && errno == EINTR);
    if (k <= 0) { close(l->fd); l->fd = -1; return -1; }
    l->at = 0; l->n = (int)k;
  }
  int c = l->b[l->at++];
  if (c == '\n') { close(l->fd); l->fd = -1; return -1; }
  return c;
}
static void pa_line_close(pa_line *l) { if (l->fd >= 0) { close(l->fd); l->fd = -1; } }
/* the number a line begins with, in units of 1024 or 1048576 when a K or an M follows; 0 when it begins with none */
static int64_t pa_line_number(const char *root, int index, const char *name) {
  pa_line l; pa_line_open(&l, root, index, name);
  uint64_t v = 0; int c = pa_line_char(&l);
  while (c >= '0' && c <= '9') { v = v * 10 + (uint64_t)(c - '0'); c = pa_line_char(&l); }
  pa_line_close(&l);
  return (int64_t)(c == 'K' ? v * 1024 : c == 'M' ? v * 1048576 : v);
}
/* how many numbers a line of numbers and ranges names: 0-7,64-71 names sixteen */
static int64_t pa_line_count(const char *root, int index, const char *name) {
  pa_line l; pa_line_open(&l, root, index, name);
  uint64_t n = 0, from = 0, v = 0; int range = 0, any = 0, more = 1;
  while (more) {
    int c = pa_line_char(&l); if (c < 0) { c = ','; more = 0; }
    if (c >= '0' && c <= '9') { v = v * 10 + (uint64_t)(c - '0'); any = 1; }
    else if (c == '-') { from = v; v = 0; range = 1; }
    else { if (any) n += range ? v - from + 1 : 1; v = 0; range = any = 0; }
  }
  return (int64_t)n;
}
/* whether the line is that text */
static int pa_line_is(const char *root, int index, const char *name, const char *text) {
  pa_line l; pa_line_open(&l, root, index, name);
  int same = l.fd >= 0, c;
  while ((c = pa_line_char(&l)) >= 0) { if (same && *text && c == (unsigned char)*text) text++; else same = 0; }
  return same && *text == 0;
}
/* the record as its eight numbers: the line, the sizes of the three levels, their sharers, the processors */
static void pa_platform_read(const char *root, int64_t rec[8]) {
  int64_t line = 0; int found = 0;
  for (int k = 0; k < 8; k++) rec[k] = 0;
  for (int k = 0; k <= 9; k++) {
    int64_t level = pa_line_number(root, k, "level");
    if (level == 0) break;
    if (level >= 1 && level <= 3 && !pa_line_is(root, k, "type", "Instruction")) {
      rec[level] = pa_line_number(root, k, "size");
      rec[3 + level] = pa_line_count(root, k, "shared_cpu_list");
      if (line == 0) line = pa_line_number(root, k, "coherency_line_size");
      found = 1;
    }
  }
  if (!found) { rec[1] = 32768; rec[2] = 524288; rec[4] = rec[5] = 1; }
  int64_t on_line = pa_line_count(root, -1, "online");
  rec[0] = line == 0 ? 64 : line; rec[7] = on_line == 0 ? 1 : on_line;
}

static const char *pa_platform_root = "/sys/devices/system/cpu/";   /* (a variable for the unit test, which asks twice with two roots) */
static int64_t pa_platform_record[8];
static pthread_once_t pa_platform_once = PTHREAD_ONCE_INIT;
static void pa_platform_fill(void) { pa_platform_read(pa_platform_root, pa_platform_record); }
/* item k of the record, 1 to 8 in the order above; 0 for another k */
int64_t pa68_platform_item(int64_t k) {
  if (k < 1 || k > 8) return 0;
  pthread_once(&pa_platform_once, pa_platform_fill);
  return pa_platform_record[k - 1];
}

/* (X170) the processor's vector level, for the runtime's vector kernels (rt/c/pa68simd.c) and for a program the native
   emitter compiles for a level (it asks at its start, x171): 0 = the x86-64 baseline (SSE2), 1 = x86-64-v2, 2 =
   x86-64-v3 (AVX2), 3 = x86-64-v4 (AVX-512), the levels of the x86-64 psABI.  A level is the processor's only where
   cpuid announces every feature of the level AND the system has enabled the state of its registers: xgetbv's XCR0
   holds the SSE and AVX state for level 2, the opmask and the upper ZMM state for level 3 (a feature that cpuid
   announces alone is not trusted: a system that does not save the registers at a switch would let another program
   write them).  The environment variable PA68_ISA (sse2, sse4, avx2, avx512) lowers the level for a test, never
   raises it; another value leaves it as found.  Read once a process, as the record above.  This object is compiled
   for the baseline: it must run on any x86-64 processor to say that it is one. */
#include <cpuid.h>
#include <stdlib.h>
#include <string.h>

/* the features cpuid reports: leaf 1 (ecx, edx), leaf 7 subleaf 0 (ebx), leaf 0x80000001 (ecx), and XCR0 where
   OSXSAVE says it may be read; the decision as a function of them alone, so that the unit test can give it any */
typedef struct { unsigned l1c, l1d, l7b, ex1c; unsigned long long xcr0; int has7, hasex, xsave_ok; } pa_isa_facts;
static int pa_isa_decide(const pa_isa_facts *f) {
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
static void pa_isa_read(pa_isa_facts *f) {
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
static int pa_isa_asked(const char *v) {
  if (v == 0) return -1;
  if (strcmp(v, "sse2") == 0) return 0;
  if (strcmp(v, "sse4") == 0) return 1;
  if (strcmp(v, "avx2") == 0) return 2;
  if (strcmp(v, "avx512") == 0) return 3;
  return -1;
}
static int pa_isa_level_found;
static pthread_once_t pa_isa_once = PTHREAD_ONCE_INIT;
static void pa_isa_fill(void) {
  pa_isa_facts f; pa_isa_read(&f);
  int level = pa_isa_decide(&f), asked = pa_isa_asked(getenv("PA68_ISA"));
  pa_isa_level_found = asked >= 0 && asked < level ? asked : level;
}
int pa_x_isa_level(void) {
  pthread_once(&pa_isa_once, pa_isa_fill);
  return pa_isa_level_found;
}
