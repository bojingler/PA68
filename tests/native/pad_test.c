/* unit test of what the runtime writes before a C function is lent storage (rt/c/pa68par.c: pa_x_c_pad, pa_x_c_pad_row;
   X100, decision D72): the bytes of a C representation that are no value become zeros, where the program owns the
   storage.  What no program can show is asked here: storage that is clean is NEVER written (it lies in pages that
   cannot be written, and the passes go through; the same passes over a stained value in such pages end the process:
   a write was tried); whose the storage is: a name of a newer scope than the primal one is the program's, and of
   the primal scope what lies in a block of the collector is (its first byte, a field inside it, an element far
   inside a block of many megabytes, its last element), nothing else: not an object of an image, not memory that
   a C library allocated or mapped (unless it was named as a data stack of the primal scope), and a row over such storage (a name of it that was rowed) no more than its
   name, also where it cannot be written; the nil name and the row behind a nil name are passed over; of a row
   with a stride only the elements are touched, and of an element only the runs that the table names. */
#define PA_PROGRAM 1
#include "pa68rt.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/wait.h>
static const char *pa_pos(int64_t node) { (void)node; return "pad_test"; }
extern void pa_x_c_pad(void *p, int64_t scope, const int32_t *ranges);
extern void pa_x_c_pad_row(const pa_row1 *d, int64_t scope, const int32_t *ranges);
extern void pa_x_c_primal_stack(char *base, char *limit);
extern void pa_x_c_value(void *copy, const void *value, int64_t size, const int32_t *ranges);
static int failures = 0;
#define CHECK(c) do { if (!(c)) { if (failures < 20) printf("pad_test: FAIL %s (line %d)\n", #c, __LINE__); failures++; } } while (0)

struct byte_word { int8_t a; int64_t b; };                    /* a, seven bytes that are no value, b */
static const int32_t byte_word_runs[] = { 1, 1, 7 };
struct two_gaps { int8_t a; int32_t b; int8_t c; };           /* a, three bytes, b, c, three bytes */
static const int32_t two_gaps_runs[] = { 2, 1, 3, 9, 3 };
static const int32_t long_runs[] = { 1, 10, 6 };              /* a long double: ten bytes of value, six behind */

static void stain(void *p, size_t n) { memset(p, 0xA5, n); }
static void put_byte_word(struct byte_word *s, int k) { s->a = (int8_t)(k + 1); s->b = 1000 + k; }
static int byte_word_clean(const struct byte_word *s, int k) {
  const unsigned char *b = (const unsigned char *)s; int clean = 1;
  for (int j = 1; j < 8; j++) clean &= b[j] == 0;
  return clean && s->a == (int8_t)(k + 1) && s->b == 1000 + k;
}
static int byte_word_stained(const struct byte_word *s, int k) {
  const unsigned char *b = (const unsigned char *)s; int stained = 1;
  for (int j = 1; j < 8; j++) stained &= b[j] == 0xA5;
  return stained && s->a == (int8_t)(k + 1) && s->b == 1000 + k;
}
static struct byte_word owned_by_c;                           /* an object of this image: what a C library's object is */

/* a page that holds n structures, stained or clean, and can then not be written */
static struct byte_word *page_of(int n, int stained) {
  struct byte_word *p = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (p == MAP_FAILED) { perror("mmap"); exit(2); }
  for (int k = 0; k < n; k++) { if (stained) stain(&p[k], sizeof p[k]); else memset(&p[k], 0, sizeof p[k]); put_byte_word(&p[k], k); }
  if (mprotect(p, 4096, PROT_READ) != 0) { perror("mprotect"); exit(2); }
  return p;
}
/* whether the pass over a page that cannot be written ends the process (a write was tried): in a child.  scope: that of the
   name; the page is no block of the collector, so under the primal scope (0) it is nobody's that the pass may write */
static int writes(int row, int stained, int64_t scope) {
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) {
    struct byte_word *p = page_of(4, stained);
    if (row) { pa_row1 d; d.data = (char *)p; d.off = 0; d.lw[0] = 1; d.up[0] = 4; d.st[0] = sizeof p[0]; pa_x_c_pad_row(&d, scope, byte_word_runs); }
    else pa_x_c_pad(p, scope, byte_word_runs);
    _exit(0);
  }
  int status = 0; waitpid(pid, &status, 0);
  return WIFSIGNALED(status);
}

int main(void) {
  /* a name of the program's: the runs become zeros, the values stay */
  struct byte_word *s = malloc(sizeof *s);
  stain(s, sizeof *s); put_byte_word(s, 0); pa_x_c_pad(s, 7, byte_word_runs); CHECK(byte_word_clean(s, 0));
  /* the same storage under the primal scope: memory that the C library allocated is not the program's.  Not written */
  stain(s, sizeof *s); put_byte_word(s, 1); pa_x_c_pad(s, 0, byte_word_runs); CHECK(byte_word_stained(s, 1));
  /* a block of the collector's heap, of the primal scope: written; and so is a field inside a block */
  struct byte_word *h = pa_heap_raw(sizeof *h);
  stain(h, sizeof *h); put_byte_word(h, 2); pa_x_c_pad(h, 0, byte_word_runs); CHECK(byte_word_clean(h, 2));
  struct byte_word *three = pa_heap_raw(3 * sizeof *three);
  for (int k = 0; k < 3; k++) { stain(&three[k], sizeof three[k]); put_byte_word(&three[k], k); }
  pa_x_c_pad(&three[1], 0, byte_word_runs); CHECK(byte_word_stained(&three[0], 0)); CHECK(byte_word_clean(&three[1], 1)); CHECK(byte_word_stained(&three[2], 2));
  /* a block of forty megabytes: an element at its begin, far inside, and its last are the collector's (every part of a large
     block answers), by the name's entry and by the row's (a row of the primal scope over the last hundred elements) */
  { enum { MANY = 2500000 }; struct byte_word *big = pa_heap_raw((size_t)MANY * sizeof *big);
    int at[] = { 0, 1, 4095, 4096, 65536, MANY / 2, MANY - 2, MANY - 1 };
    for (size_t q = 0; q < sizeof at / sizeof at[0]; q++) {
      stain(&big[at[q]], sizeof big[0]); put_byte_word(&big[at[q]], (int)q); pa_x_c_pad(&big[at[q]], 0, byte_word_runs); CHECK(byte_word_clean(&big[at[q]], (int)q));
    }
    for (int k = MANY - 100; k < MANY; k++) { stain(&big[k], sizeof big[0]); put_byte_word(&big[k], k % 100); }
    pa_row1 r; r.data = (char *)big; r.off = (int64_t)(MANY - 100) * (int64_t)sizeof big[0]; r.lw[0] = 1; r.up[0] = 100; r.st[0] = sizeof big[0];
    pa_x_c_pad_row(&r, 0, byte_word_runs);
    for (int k = MANY - 100; k < MANY; k++) CHECK(byte_word_clean(&big[k], k % 100));
  }
  /* memory that was mapped, of the primal scope: not the collector's, not written */
  { struct byte_word *m = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (m == MAP_FAILED) { perror("mmap"); exit(2); }
    stain(m, sizeof *m); put_byte_word(m, 4); pa_x_c_pad(m, 0, byte_word_runs); CHECK(byte_word_stained(m, 4));
    pa_x_c_pad(m, 5, byte_word_runs); CHECK(byte_word_clean(m, 4));
    /* ... until it is named as a data stack that holds storage of the primal scope (the main thread's: the variables of a module
       elaborated once; a session's): its first and its last place are the program's, the place behind it is not */
    struct byte_word *behind = &m[4096 / sizeof *m - 1];
    stain(m, sizeof *m); put_byte_word(m, 6); stain(behind, sizeof *behind); put_byte_word(behind, 7); stain(behind - 1, sizeof *behind); put_byte_word(behind - 1, 8);
    pa_x_c_primal_stack((char *)m, (char *)behind);
    pa_x_c_pad(m, 0, byte_word_runs); CHECK(byte_word_clean(m, 6));
    pa_x_c_pad(behind - 1, 0, byte_word_runs); CHECK(byte_word_clean(behind - 1, 8));
    pa_x_c_pad(behind, 0, byte_word_runs); CHECK(byte_word_stained(behind, 7));
  }
  /* an object that C owns: a name of the primal scope into an image.  Not written */
  stain(&owned_by_c, sizeof owned_by_c); put_byte_word(&owned_by_c, 3); pa_x_c_pad(&owned_by_c, 0, byte_word_runs); CHECK(byte_word_stained(&owned_by_c, 3));
  /* the same address under another scope would be the program's: written (no name of the program's lies there; the rule is the scope AND the place) */
  pa_x_c_pad(&owned_by_c, 2, byte_word_runs); CHECK(byte_word_clean(&owned_by_c, 3));
  /* the nil name, and the row behind a nil name */
  pa_x_c_pad(NULL, 0, byte_word_runs); pa_x_c_pad_row(NULL, 0, byte_word_runs); pa_x_c_pad_row(NULL, 1, byte_word_runs);
  /* the name of an object of C's that was rowed: the row is the object.  Not written under the primal scope, by a row of one
     element and by a row of more (an array of the library's); written under another scope */
  { static struct byte_word library[3];
    for (int k = 0; k < 3; k++) { stain(&library[k], sizeof library[k]); put_byte_word(&library[k], k); }
    pa_row1 r; r.data = (char *)library; r.off = 0; r.lw[0] = 1; r.up[0] = 1; r.st[0] = sizeof library[0];
    pa_x_c_pad_row(&r, 0, byte_word_runs); r.up[0] = 3; pa_x_c_pad_row(&r, 0, byte_word_runs);
    for (int k = 0; k < 3; k++) CHECK(byte_word_stained(&library[k], k));
    pa_x_c_pad_row(&r, 9, byte_word_runs);
    for (int k = 0; k < 3; k++) CHECK(byte_word_clean(&library[k], k));
  }
  /* a value that is handed over: the copy has its fields and zeros in the runs, the value is not touched */
  { struct two_gaps from, to; stain(&from, sizeof from); from.a = 7; from.b = 0x0a0b0c0d; from.c = 9; stain(&to, sizeof to);
    pa_x_c_value(&to, &from, sizeof to, two_gaps_runs);
    const unsigned char *b = (const unsigned char *)&to, *f = (const unsigned char *)&from; int ok = to.a == 7 && to.b == 0x0a0b0c0d && to.c == 9;
    for (int j = 1; j < 4; j++) ok &= b[j] == 0 && f[j] == 0xA5; for (int j = 9; j < 12; j++) ok &= b[j] == 0 && f[j] == 0xA5;
    CHECK(ok); }
  /* two runs: only they are written */
  struct two_gaps g; stain(&g, sizeof g); g.a = 1; g.b = 0x01020304; g.c = 5;
  pa_x_c_pad(&g, 1, two_gaps_runs);
  { const unsigned char *b = (const unsigned char *)&g; int ok = b[0] == 1 && b[8] == 5 && g.b == 0x01020304;
    for (int j = 1; j < 4; j++) ok &= b[j] == 0; for (int j = 9; j < 12; j++) ok &= b[j] == 0;
    CHECK(ok); }
  /* a long double: its ten bytes stay, six become zeros */
  long double x; stain(&x, sizeof x); x = 1.5L; unsigned char before[10]; memcpy(before, &x, 10);
  pa_x_c_pad(&x, 1, long_runs);
  { const unsigned char *b = (const unsigned char *)&x; int ok = memcmp(b, before, 10) == 0; for (int j = 10; j < 16; j++) ok &= b[j] == 0; CHECK(ok); }
  /* a row with a stride of three elements: its elements become clean, what lies between them is not touched */
  struct byte_word field[12];
  for (int k = 0; k < 12; k++) { stain(&field[k], sizeof field[k]); put_byte_word(&field[k], k); }
  pa_row1 d; d.data = (char *)field; d.off = (int64_t)sizeof field[0]; d.lw[0] = 5; d.up[0] = 8; d.st[0] = 3 * (int64_t)sizeof field[0];   /* elements 1, 4, 7, 10 */
  pa_x_c_pad_row(&d, 1, byte_word_runs);
  for (int k = 0; k < 12; k++) CHECK(k % 3 == 1 ? byte_word_clean(&field[k], k) : byte_word_stained(&field[k], k));
  /* a row without elements, whatever its bounds: nothing is touched */
  for (int k = 0; k < 12; k++) { stain(&field[k], sizeof field[k]); put_byte_word(&field[k], k); }
  d.off = 0; d.st[0] = sizeof field[0]; d.lw[0] = 1; d.up[0] = 0; pa_x_c_pad_row(&d, 1, byte_word_runs);
  d.lw[0] = INT64_MAX; d.up[0] = INT64_MIN; pa_x_c_pad_row(&d, 1, byte_word_runs);
  for (int k = 0; k < 12; k++) CHECK(byte_word_stained(&field[k], k));
  /* one element */
  d.lw[0] = 4; d.up[0] = 4; d.off = 2 * (int64_t)sizeof field[0]; pa_x_c_pad_row(&d, 1, byte_word_runs);
  for (int k = 0; k < 12; k++) CHECK(k == 2 ? byte_word_clean(&field[k], k) : byte_word_stained(&field[k], k));
  /* a run of every length up to fifteen bytes with ONE stained byte, at every place of it: found and cleared, by the pass over
     a name and by the pass over a row (which looks at a run of at most eight bytes by two loads that overlap), and
     the bytes around the run are not touched */
  for (int32_t len = 1; len <= 15; len++) for (int32_t at = 0; at < len; at++) for (int row = 0; row < 2; row++) {
    unsigned char cell[3][24]; int32_t one_run[] = { 1, 4, len };
    memset(cell, 0, sizeof cell); for (int e = 0; e < 3; e++) { memset(cell[e], 0x11, 4); memset(cell[e] + 4 + len, 0x22, 20 - len); }
    cell[1][4 + at] = 0x80;
    if (row) { pa_row1 r; r.data = (char *)cell; r.off = 0; r.lw[0] = 0; r.up[0] = 2; r.st[0] = 24; pa_x_c_pad_row(&r, 1, one_run); }
    else pa_x_c_pad(cell[1], 1, one_run);
    int ok = 1;
    for (int e = 0; e < 3; e++) for (int b = 0; b < 24; b++) ok &= cell[e][b] == (b < 4 ? 0x11 : b < 4 + len ? 0 : 0x22);
    CHECK(ok);
  }
  /* clean storage is never written: the passes go through pages that cannot be written; over a stained value they try to write */
  CHECK(writes(0, 0, 3) == 0); CHECK(writes(1, 0, 3) == 0);
  CHECK(writes(0, 1, 3) == 1); CHECK(writes(1, 1, 3) == 1);
  /* ... and storage that is not the program's is not written though it is stained: a constant of a C library, by its name and rowed */
  CHECK(writes(0, 1, 0) == 0); CHECK(writes(1, 1, 0) == 0);
  printf("pad_test: %s\n", failures ? "FAILED" : "ok");
  return failures != 0;
}
