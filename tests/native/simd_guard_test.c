/* simd_guard_test.c - the runtime's vector kernels (X170c, rt/c/pa68simd.c) read nothing behind a row.  Every kernel is
   given rows whose last element ends where a page begins that cannot be read (mprotect PROT_NONE), in every form the
   processor has, at lengths around every width, node size and leaf, and in the order of lengths that once made a sum
   read one element behind its row (the review of X170, F1: a node of q elements summed with the bottom of q + 1); a
   read behind the row ends the test with SIGSEGV.  The results are compared with plain loops besides.
   cc -O2 -ffp-contract=off simd_guard_test.c pa68simd.o pa68platform.o -lm -lpthread */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
int pa_x_isa_level(void);
int pa_x_vec_real_op(int level, int op, const double *a, const double *b, double s, double *r, size_t n);
int pa_x_vec_int_op(int level, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
int pa_x_vec_convert(int level, int op, const void *a, void *r, size_t n);
double pa_x_vec_sum_real(int level, const double *x, int64_t st, size_t n, int *ok);
int64_t pa_x_vec_sum_int(int level, const int64_t *x, int64_t st, size_t n, int *ok);
int64_t pa_x_vec_find_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
int64_t pa_x_vec_find_last_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
int64_t pa_x_vec_count_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
static int failures, checks;
static void fail(const char *what, int level, size_t n) { if (failures++ < 20) printf("simd-guard FAIL %s, form %d, %zu elements\n", what, level, n); }
enum { MOST = 70000 };
/* a region of MOST elements of 8 bytes whose end is the start of a page that cannot be read */
static char *guarded(size_t bytes) {
  long page = sysconf(_SC_PAGESIZE); size_t len = (bytes + (size_t)page - 1) / (size_t)page * (size_t)page;
  char *m = mmap(NULL, len + (size_t)page, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (m == MAP_FAILED || mprotect(m + len, (size_t)page, PROT_NONE) != 0) { perror("simd-guard"); exit(2); }
  return m + len;   /* the end */
}
static double tree(const double *x, size_t n) { if (n == 1) return x[0]; size_t left = (n + 1) / 2; return tree(x, left) + tree(x + left, n - left); }
int main(void) {
  int top = pa_x_isa_level(), forms = top >= 3 ? 3 : top == 2 ? 2 : 1;
  double *dend = (double *)guarded(MOST * 8), *bend = (double *)guarded(MOST * 8), *rend = (double *)guarded(MOST * 8);
  int64_t *iend = (int64_t *)guarded(MOST * 8), *jend = (int64_t *)guarded(MOST * 8), *kend = (int64_t *)guarded(MOST * 8);
  uint32_t *cend = (uint32_t *)guarded(MOST * 4);
  for (size_t i = 1; i <= MOST; i++) {
    dend[-(long)i] = (double)(i % 1000 + 1) * (i % 3 ? 0.5 : -0.25); bend[-(long)i] = 1.0 + (double)(i % 7);
    iend[-(long)i] = (int64_t)(i % 1000); jend[-(long)i] = (int64_t)(i % 13); cend[-(long)i] = i % 977 == 0 ? 'b' : 'a';
  }
  static const size_t seq[] = { 600, 700, 800, 900, 1201, 1201, 1025, 2049, 4097, 16385, 65537 };
  size_t lens[400]; size_t nl = 0;
  for (size_t n = 1; n <= 80; n++) lens[nl++] = n;
  for (size_t k = 0; k < sizeof seq / sizeof seq[0]; k++) lens[nl++] = seq[k];
  static const size_t edges[] = { 127, 128, 129, 255, 256, 257, 511, 512, 513, 1023, 1024, 1025, 2047, 2048, 4095, 4096, 8191, 8192, 16383, 16384 };
  for (size_t k = 0; k < sizeof edges / sizeof edges[0]; k++) lens[nl++] = edges[k];
  uint64_t r = 88172645463325252ull;
  while (nl < 400) { r ^= r << 13; r ^= r >> 7; r ^= r << 17; lens[nl++] = 32 + (size_t)(r % 16353); }
  for (int level = 0; level < forms; level++)
    for (size_t k = 0; k < nl; k++) {
      size_t n = lens[k]; const double *x = dend - n, *y = bend - n; const int64_t *a = iend - n, *b = jend - n; const uint32_t *s = cend - n;
      double *z = rend - n; int64_t *zi = kend - n; int ok;
      checks += 8;
      double v = pa_x_vec_sum_real(level, x, 1, n, &ok);
      if (!ok || memcmp(&v, &(double){ tree(x, n) }, 8) != 0) fail("sum real", level, n);
      int64_t vi = pa_x_vec_sum_int(level, a, 1, n, &ok), want = 0; for (size_t i = 0; i < n; i++) want += a[i];
      if (!ok || vi != want) fail("sum int", level, n);
      if (!pa_x_vec_real_op(level, 1, x, y, 0.0, z, n)) fail("real rows", level, n);
      for (size_t i = 0; i < n; i++) if (z[i] != x[i] + y[i]) { fail("real rows: a value", level, n); break; }
      if (!pa_x_vec_real_op(level, 8, x, NULL, 1.5, z, n)) fail("real scalar", level, n);
      if (!pa_x_vec_int_op(level, 1, a, b, 0, zi, n)) fail("int rows", level, n);
      for (size_t i = 0; i < n; i++) if (zi[i] != a[i] + b[i]) { fail("int rows: a value", level, n); break; }
      if (!pa_x_vec_int_op(level, 3, a, b, 0, zi, n)) fail("int product", level, n);
      if (!pa_x_vec_convert(level, 3, x, zi, n)) fail("round", level, n);
      pa_x_vec_convert(level, 1, a, z, n);
      int64_t first = (int64_t)n, last = -1, count = 0;
      for (size_t i = 0; i < n; i++) if (s[i] == 'b') { if (first == (int64_t)n) first = (int64_t)i; last = (int64_t)i; count++; }
      if (pa_x_vec_find_char(level, s, 1, n, 'b') != first) fail("find char", level, n);
      if (pa_x_vec_find_last_char(level, s, 1, n, 'b') != last) fail("find last char", level, n);
      if (pa_x_vec_count_char(level, s, 1, n, 'b') != count) fail("count char", level, n);
    }
  printf("simd-guard: forms 0 to %d, %zu lengths against a page that cannot be read, %d checks, %d failures\n", forms - 1, nl, checks, failures);
  return failures != 0;
}
