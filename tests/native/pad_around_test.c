/* unit test of the pass over the row behind the name of one of its elements (rt/c/pa68par.c: pa_x_c_pad_around; X100): every
   element of a row of one, two and three dimensions becomes clean, with strides and an offset, and what lies
   between the elements is not touched; a row with a dimension without elements is not touched at all; and a row
   that is clean is NEVER written: it lies in pages that cannot be written and the pass goes through, while one
   stained element there ends the process (a write was tried).  And whose the row is: under the primal scope a row
   that lies in no block of the collector is not the program's (the name of an object of a C library that was
   rowed) and is not written, stained or not, also where it cannot be written; a row in a block of the collector
   is. */
#define PA_PROGRAM 1
#include "pa68rt.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/wait.h>
static const char *pa_pos(int64_t node) { (void)node; return "pad_around_test"; }
extern void pa_x_c_pad_around(const void *desc, int64_t dims, int64_t scope, const int32_t *ranges);
static int failures = 0;
#define CHECK(c) do { if (!(c)) { if (failures < 20) printf("pad_around_test: FAIL %s (line %d)\n", #c, __LINE__); failures++; } } while (0)

struct byte_word { int8_t a; int64_t b; };
static const int32_t runs[] = { 1, 1, 7 };
enum { COUNT = 240 };
static void put(struct byte_word *f, int stained) {
  for (int k = 0; k < COUNT; k++) { memset(&f[k], stained ? 0xA5 : 0, sizeof f[k]); f[k].a = (int8_t)(k + 1); f[k].b = 1000 + k; }
}
static int state(const struct byte_word *s, int k) {          /* 0 clean, 1 stained whole, -1 anything else */
  const unsigned char *b = (const unsigned char *)s; int clean = 1, stained = 1;
  for (int j = 1; j < 8; j++) { clean &= b[j] == 0; stained &= b[j] == 0xA5; }
  if (s->a != (int8_t)(k + 1) || s->b != 1000 + k) return -1;
  return clean ? 0 : stained ? 1 : -1;
}
/* the elements of field that the row of dims dimensions names: bounds lw .. up, strides st in elements, the first at first */
static void expect(const struct byte_word *field, int dims, const int64_t *lw, const int64_t *up, const int64_t *st, int first) {
  static char named[COUNT]; memset(named, 0, sizeof named);
  int64_t n[3] = { 1, 1, 1 }; int none = 0;
  for (int d = 0; d < dims; d++) { n[d] = up[d] >= lw[d] ? up[d] - lw[d] + 1 : 0; if (n[d] == 0) none = 1; }
  if (!none) for (int64_t i = 0; i < n[0]; i++) for (int64_t j = 0; j < n[1]; j++) for (int64_t k = 0; k < n[2]; k++)
    named[first + i * st[0] + (dims > 1 ? j * st[1] : 0) + (dims > 2 ? k * st[2] : 0)] = 1;
  for (int k = 0; k < COUNT; k++) CHECK(state(&field[k], k) == (named[k] ? 0 : 1));
}
static int writes(int stained_at, int64_t scope) {             /* the pass over a row of two dimensions in pages that cannot be written: did it try to write */
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) {
    struct byte_word *p = mmap(NULL, 8192, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) _exit(2);
    put(p, 0); if (stained_at >= 0) memset((char *)&p[stained_at] + 1, 0xA5, 7);
    if (mprotect(p, 8192, PROT_READ) != 0) _exit(2);
    pa_row2 d; d.data = (char *)p; d.off = 0; d.lw[0] = 1; d.up[0] = 12; d.lw[1] = 1; d.up[1] = 20; d.st[0] = 20 * sizeof p[0]; d.st[1] = sizeof p[0];
    pa_x_c_pad_around(&d, 2, scope, runs);
    _exit(0);
  }
  int status = 0; waitpid(pid, &status, 0);
  return WIFSIGNALED(status);
}

int main(void) {
  static struct byte_word field[COUNT]; int64_t es = sizeof field[0];
  { /* one dimension, every element; then with a stride and an offset */
    pa_row1 d; d.data = (char *)field;
    put(field, 1); d.off = 0; d.lw[0] = -3; d.up[0] = 236; d.st[0] = es; pa_x_c_pad_around(&d, 1, 6, runs);
    { int64_t lw[] = { -3 }, up[] = { 236 }, st[] = { 1 }; expect(field, 1, lw, up, st, 0); }
    put(field, 1); d.off = 7 * es; d.lw[0] = 1; d.up[0] = 30; d.st[0] = 5 * es; pa_x_c_pad_around(&d, 1, 6, runs);
    { int64_t lw[] = { 1 }, up[] = { 30 }, st[] = { 5 }; expect(field, 1, lw, up, st, 7); }
  }
  { /* two dimensions: the whole matrix; a part of it with strides (every second line, every third column) */
    pa_row2 d; d.data = (char *)field;
    put(field, 1); d.off = 0; d.lw[0] = 1; d.up[0] = 12; d.lw[1] = 0; d.up[1] = 19; d.st[0] = 20 * es; d.st[1] = es; pa_x_c_pad_around(&d, 2, 6, runs);
    { int64_t lw[] = { 1, 0 }, up[] = { 12, 19 }, st[] = { 20, 1 }; expect(field, 2, lw, up, st, 0); }
    put(field, 1); d.off = 21 * es; d.lw[0] = 1; d.up[0] = 5; d.lw[1] = 1; d.up[1] = 6; d.st[0] = 40 * es; d.st[1] = 3 * es; pa_x_c_pad_around(&d, 2, 6, runs);
    { int64_t lw[] = { 1, 1 }, up[] = { 5, 6 }, st[] = { 40, 3 }; expect(field, 2, lw, up, st, 21); }
    /* a dimension without elements, the first or the second, whatever the other says: nothing is touched */
    put(field, 1); d.off = 0; d.lw[0] = 1; d.up[0] = 0; d.lw[1] = 1; d.up[1] = 20; d.st[0] = 20 * es; d.st[1] = es; pa_x_c_pad_around(&d, 2, 6, runs);
    d.lw[0] = 1; d.up[0] = 12; d.lw[1] = INT64_MAX; d.up[1] = INT64_MIN; pa_x_c_pad_around(&d, 2, 6, runs);
    { int64_t lw[] = { 1, 1 }, up[] = { 0, 20 }, st[] = { 20, 1 }; expect(field, 2, lw, up, st, 0); }
  }
  { /* three dimensions */
    pa_row3 d; d.data = (char *)field;
    put(field, 1); d.off = 0; d.lw[0] = 1; d.up[0] = 4; d.lw[1] = 1; d.up[1] = 5; d.lw[2] = 1; d.up[2] = 6; d.st[0] = 60 * es; d.st[1] = 12 * es; d.st[2] = 2 * es;
    pa_x_c_pad_around(&d, 3, 6, runs);
    { int64_t lw[] = { 1, 1, 1 }, up[] = { 4, 5, 6 }, st[] = { 60, 12, 2 }; expect(field, 3, lw, up, st, 0); }
  }
  /* a clean row is never written; one stained element, the first, one in the middle or the last, is */
  CHECK(writes(-1, 4) == 0); CHECK(writes(0, 4) == 1); CHECK(writes(117, 4) == 1); CHECK(writes(239, 4) == 1);
  /* under the primal scope such pages are nobody's that the pass may write: stained, and no write is tried */
  CHECK(writes(0, 0) == 0); CHECK(writes(117, 0) == 0);
  { /* an array of this image under the primal scope (an object of a C library, rowed): not touched; in a block of the collector: every element */
    pa_row1 d; d.data = (char *)field; put(field, 1); d.off = 0; d.lw[0] = 1; d.up[0] = COUNT; d.st[0] = es; pa_x_c_pad_around(&d, 1, 0, runs);
    for (int k = 0; k < COUNT; k++) CHECK(state(&field[k], k) == 1);
    struct byte_word *heap = pa_heap_raw(COUNT * sizeof *heap);
    put(heap, 1); d.data = (char *)heap; pa_x_c_pad_around(&d, 1, 0, runs);
    for (int k = 0; k < COUNT; k++) CHECK(state(&heap[k], k) == 0);
  }
  printf("pad_around_test: %s\n", failures ? "FAILED" : "ok");
  return failures != 0;
}
