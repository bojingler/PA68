/* unit test of the data stack's two ends (rt/c/pa68rt.h: pa_ds_alloc, pa_ds_alloc_plain, pa_ds_settle; X81) against a
   model: ranges that are entered and left (several at once, as a jump leaves them), blocks taken from the near end
   and, each named by an owner taken at the near end just before, from the far end, two regions that take turns
   (the constituents of a parallel clause).  After every step: a new block reads as zeros, every block of a range
   that is not left holds what was put into it, the near top is where the model has it, and the far end holds the
   far blocks of the ranges that are not left and nothing else.  An owner that lies right at a mark, two far
   blocks of one structure, an owner that is no place of the near end (the block comes from the near end).  Then the
   end of a region, in a child process each: the failure resource exhaustion, not before the region is used up,
   with every block intact until then.  And which rows lie where (pa_n_init_storage in rt/c/pa68native.c): the
   elements of a local row at the far end where their mode holds no pointer (every plain kind, and structures and
   unions of such) and the row is not empty, at the near end, where a collection reads, otherwise.  And sizes at the
   end of the integers (X86): rounded up to sixteen they wrapped to a small number, and a block of nothing came
   back; each is asked for in a child and must be the failure. */
#define PA_PROGRAM 1
#include "pa68rt.h"
#include "pa68desc.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/wait.h>
static const char *pa_pos(int64_t node) { (void)node; return "ds_test"; }
static int failures = 0;
#define CHECK(c) do { if (!(c)) { if (failures < 20) printf("ds_test: FAIL %s (line %d, step %ld)\n", #c, __LINE__, step); failures++; } } while (0)
static long step = 0;

typedef struct { char *p; size_t n; int far; unsigned char tag; } block;
typedef struct {
  char *base, *top, *limit;            /* the region, as the runtime's three words are while another region is in use */
  block *blocks; int nblocks;          /* the blocks of the ranges that are not left, oldest first */
  int marks[4096]; char *tops[4096]; size_t fars[4096]; int nmarks;   /* a range: the number of blocks, the near top and the bytes of the far end when it was entered */
  size_t far;                          /* the bytes the far blocks take at the far end */
} region;
static uint64_t seed = 0x9E3779B97F4A7C15ull;
static uint32_t rnd(uint32_t n) { seed = seed * 6364136223846793005ull + 1442695040888963407ull; return (uint32_t)(seed >> 33) % n; }
static size_t round16(size_t n) { return (n + 15) & ~(size_t)15; }

static void use(region *r) { pa_ds_base = r->base; pa_ds_top = r->top; pa_ds_limit = r->limit; }
static void park(region *r) { r->top = pa_ds_top; }
static void open_region(region *r, size_t size) {
  memset(r, 0, sizeof *r);
  r->base = (char *)mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  r->top = r->base; r->limit = r->base + size; r->blocks = (block *)malloc(sizeof(block) * 200000);
}
static int holds(const block *b) { for (size_t k = 0; k < b->n; k++) if ((unsigned char)b->p[k] != b->tag) return 0; return 1; }
static void note(region *r, char *p, size_t n, int far) {   /* a block just taken: zeros, then filled and remembered */
  int zeros = 1; for (size_t k = 0; k < round16(n); k++) zeros &= p[k] == 0;
  CHECK(zeros);
  block *b = &r->blocks[r->nblocks++]; b->p = p; b->n = n; b->far = far; b->tag = (unsigned char)(1 + rnd(255));
  memset(p, b->tag, n); if (far) r->far += round16(n) + 16;
}
static void take(region *r, size_t n, int far) {   /* from the near end; or an owner of 40 bytes there and the block at the far end */
  if (!far) { note(r, (char *)pa_ds_alloc(n), n, 0); return; }
  char *owner = (char *)pa_ds_alloc(40); note(r, owner, 40, 0);
  note(r, (char *)pa_ds_alloc_plain(n, owner + (n % 5) * 8), n, 1);   /* (any place of the owner names it) */
}
/* what the model says of the region in use: the near top, the far end's top, every block intact, no two blocks over each other */
static void agree(const region *r, int taken, int all) {
  /* the newest blocks are where a wrong step shows first; every block now and then, and the near top summed anew */
  for (int i = r->nblocks - 1; i >= 0 && i >= r->nblocks - 24; i--) CHECK(holds(&r->blocks[i]));
  if (all) {
    size_t near = 0;
    for (int i = 0; i < r->nblocks; i++) { const block *b = &r->blocks[i]; CHECK(holds(b)); near += b->far ? 0 : round16(b->n); }
    CHECK(pa_ds_top == r->base + near);
  }
  if (taken) {   /* the far end is settled where something has just been taken */
    char *newest = *(char **)(r->limit - 8);
    CHECK((newest ? newest : r->limit - 16) == r->limit - 16 - r->far);
  }
}
static void model(size_t size, int steps, int big) {
  region rs[2]; open_region(&rs[0], size); open_region(&rs[1], size); int cur = 0; region *r = &rs[0]; use(r);
  for (int s = 0; s < steps; s++) {
    step++;
    uint32_t what = rnd(100); int taken = 0;
    if (what < 22 && r->nmarks < 4000) { r->marks[r->nmarks] = r->nblocks; r->tops[r->nmarks] = pa_ds_top; r->fars[r->nmarks] = r->far; r->nmarks++; }   /* a range is entered */
    else if (what < 40 && r->nmarks > 0) {                                  /* ranges are left: one, or several as by a jump */
      int k = 1 + (rnd(5) == 0 ? (int)rnd((uint32_t)r->nmarks) : 0); if (k > r->nmarks) k = r->nmarks;
      r->nmarks -= k; r->nblocks = r->marks[r->nmarks]; pa_ds_top = r->tops[r->nmarks]; r->far = r->fars[r->nmarks];
    }
    else if (what < 44) { park(r); cur = 1 - cur; r = &rs[cur]; use(r); }   /* the other region takes its turn */
    else if (r->nblocks < 190000) {
      size_t n = rnd(8) == 0 ? 0 : rnd(6) == 0 ? (size_t)rnd((uint32_t)big) : (size_t)rnd(200);
      size_t room = (size_t)(pa_ds_settle() - pa_ds_top);
      if (round16(n) + 128 < room) { take(r, n, rnd(2) == 0); taken = 1; }
      else if (r->nmarks > 0) { r->nmarks = 0; r->nblocks = r->marks[0]; pa_ds_top = r->tops[0]; r->far = r->fars[0]; }   /* nearly full: leave every range */
    }
    agree(r, taken, s % 512 == 0);
  }
  /* everything is left: the next block taken finds both ends empty */
  for (int k = 0; k < 2; k++) {
    park(r); r = &rs[k]; use(r); r->nmarks = 0; r->nblocks = 0; r->far = 0; pa_ds_top = r->base;
    take(r, 24, 1); agree(r, 1, 1); take(r, 24, 0); agree(r, 1, 1);
  }
  munmap(rs[0].base, size); munmap(rs[1].base, size); free(rs[0].blocks); free(rs[1].blocks);
}
/* an owner that lies right at a mark: left and taken again a thousand times in a region of 64 KiB, its far block
   must not stay (the near top is at the owner then, not below it) */
static void owners(void) {
  region r; open_region(&r, 1 << 16); use(&r);
  pa_ds_alloc(40);
  for (int i = 0; i < 1000; i++) { char *mark = pa_ds_top; char *owner = (char *)pa_ds_alloc(40); char *p = (char *)pa_ds_alloc_plain(4096, owner); memset(p, 7, 4096); pa_ds_top = mark; }
  pa_ds_alloc(8);
  CHECK(*(char **)(r.limit - 8) == NULL);
  /* two far blocks of one structure (their owners are two places of one block), then a block at the near end: each
     holds its own; all three go when the structure's range is left */
  char *mark = pa_ds_top; char *both = (char *)pa_ds_alloc(80);
  char *a = (char *)pa_ds_alloc_plain(100, both); memset(a, 1, 100); char *b = (char *)pa_ds_alloc_plain(100, both + 40); memset(b, 2, 100);
  char *c = (char *)pa_ds_alloc(100); memset(c, 3, 100);
  int ok = 1; for (int k = 0; k < 100; k++) ok &= a[k] == 1 && b[k] == 2 && c[k] == 3;
  CHECK(ok); CHECK(a != b); CHECK(pa_ds_settle() == r.limit - 16 - 2 * (112 + 16));
  pa_ds_top = mark; pa_ds_alloc(8); CHECK(*(char **)(r.limit - 8) == NULL);
  /* an owner that is no place taken at the near end of this data stack (storage of C, a place above the top): there
     is nothing to tell how long the block lives, so it comes from the near end, where the marks release it */
  char elsewhere[40]; char *top = pa_ds_top;
  char *n1 = (char *)pa_ds_alloc_plain(64, elsewhere); CHECK(n1 == top); CHECK(pa_ds_top == top + 64);
  char *n2 = (char *)pa_ds_alloc_plain(64, pa_ds_top + 32); CHECK(n2 == top + 64);
  char *n3 = (char *)pa_ds_alloc_plain(64, r.base - 64); CHECK(n3 == top + 128); CHECK(*(char **)(r.limit - 8) == NULL);   /* (a place below the region) */
  munmap(r.base, 1 << 16); free(r.blocks);
}
/* the end of a region in a child: blocks of 4 KiB from the near end (how = 0), the far end (1) or both in turn (2)
   until the failure; the child's status must be 71 with the message, the blocks taken must fill the region, and
   none was written over (the child ends with another status when one was) */
static void exhaust(int how) {
  size_t size = 1 << 20, each = 4096; int fds[2]; if (pipe(fds) != 0) { CHECK(0); return; }
  int *count = (int *)mmap(NULL, sizeof(int), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0); *count = 0;
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) {
    dup2(fds[1], 2); close(fds[0]); close(fds[1]);
    region r; open_region(&r, size); use(&r);
    for (int i = 0; i < 100000; i++) {
      for (int k = 0; k < r.nblocks; k += 5) if (!holds(&r.blocks[k])) _exit(3);
      take(&r, each, how == 1 || (how == 2 && i % 2 == 1)); if (failures) _exit(4);
      *count = i + 1;
    }
    _exit(5);
  }
  close(fds[1]); char text[512]; ssize_t got = 0, k;
  while ((k = read(fds[0], text + got, sizeof text - 1 - (size_t)got)) > 0) got += k;
  text[got] = 0; close(fds[0]);
  int status = 0; waitpid(pid, &status, 0);
  CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 71);
  CHECK(strstr(text, "F-resource-exhaustion: the data stack is exhausted") != NULL);
  /* a far block takes 16 bytes for its two words, and its owner 48 at the near end: 4160 a block */
  size_t per = how == 0 ? each : how == 1 ? each + 64 : each + 32;
  CHECK((size_t)*count >= (size - 64) / per - 1); CHECK((size_t)*count <= size / per);
  munmap(count, sizeof(int));
}
/* the modes: numbers, a name, a routine, a future; structures and unions with and without a name; rows of each */
static const pa_desc d_int = { PA_K_INT, 8, 8, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "INT" };
static const pa_desc d_real = { PA_K_REAL, 8, 8, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "REAL" };
static const pa_desc d_bool = { PA_K_BOOL, 1, 1, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "BOOL" };
static const pa_desc d_char = { PA_K_CHAR, 4, 4, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "CHAR" };
static const pa_desc d_bits = { PA_K_BITS, 8, 8, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "BITS" };
static const pa_desc d_refint = { PA_K_REF, 16, 8, 0, PA_F_FLAT | PA_F_SCOPE, 0, &d_int, NULL, NULL, NULL, "REF INT" };
static const pa_desc d_proc = { PA_K_PROC, 24, 8, 0, PA_F_FLAT | PA_F_SCOPE, 0, NULL, NULL, NULL, NULL, "PROC INT" };
static const pa_desc d_fut = { PA_K_FUT, 8, 8, 0, PA_F_FLAT, 0, &d_int, NULL, NULL, NULL, "FUT INT" };
static const pa_desc *const plain_fields[] = { &d_int, &d_real }; static const int32_t two_offsets[] = { 0, 8 };
static const pa_desc d_plain_struct = { PA_K_STRUCT, 16, 8, 2, PA_F_FLAT, 0, NULL, NULL, plain_fields, two_offsets, "STRUCT (INT a, REAL b)" };
static const pa_desc *const named_fields[] = { &d_int, &d_refint };
static const pa_desc d_named_struct = { PA_K_STRUCT, 24, 8, 2, PA_F_FLAT | PA_F_SCOPE, 0, NULL, NULL, named_fields, two_offsets, "STRUCT (INT a, REF INT b)" };
static const pa_desc d_plain_union = { PA_K_UNION, 16, 8, 2, PA_F_FLAT, 8, NULL, NULL, plain_fields, NULL, "UNION (INT, REAL)" };
static const pa_desc *const named_modes[] = { &d_int, &d_real, &d_refint };
static const pa_desc d_named_union = { PA_K_UNION, 24, 8, 3, PA_F_FLAT | PA_F_SCOPE, 8, NULL, NULL, named_modes, NULL, "UNION (INT, REAL, REF INT)" };
#define ROW_OF(name, elem, text) static const pa_desc name = { PA_K_ROW, 40, 8, 1, 0, 0, &elem, NULL, NULL, NULL, text }
ROW_OF(r_bool, d_bool, "[] BOOL"); ROW_OF(r_char, d_char, "[] CHAR"); ROW_OF(r_bits, d_bits, "[] BITS");
ROW_OF(r_int, d_int, "[] INT"); ROW_OF(r_real, d_real, "[] REAL"); ROW_OF(r_plain_struct, d_plain_struct, "[] STRUCT (INT a, REAL b)");
ROW_OF(r_plain_union, d_plain_union, "[] UNION (INT, REAL)"); ROW_OF(r_ref, d_refint, "[] REF INT"); ROW_OF(r_proc, d_proc, "[] PROC INT");
ROW_OF(r_fut, d_fut, "[] FUT INT"); ROW_OF(r_named_struct, d_named_struct, "[] STRUCT (INT a, REF INT b)");
ROW_OF(r_named_union, d_named_union, "[] UNION (INT, REAL, REF INT)"); ROW_OF(r_rows, r_real, "[] [] REAL");
extern void pa_n_init_storage(const pa_desc *d, void *p, const int64_t *bounds, int64_t nb, int on_heap, int64_t node);
static void where_rows_lie(void) {
  region r; open_region(&r, 1 << 20); use(&r);
  struct { const pa_desc *row; int64_t n; int far; } cases[] = {
    { &r_int, 1000, 1 }, { &r_real, 1, 1 }, { &r_bool, 70, 1 }, { &r_char, 70, 1 }, { &r_bits, 70, 1 }, { &r_plain_struct, 50, 1 }, { &r_plain_union, 50, 1 },
    { &r_real, 0, 0 }, { &r_ref, 50, 0 }, { &r_proc, 50, 0 }, { &r_fut, 50, 0 }, { &r_named_struct, 50, 0 }, { &r_named_union, 50, 0 } };
  for (int c = 0; c < (int)(sizeof cases / sizeof cases[0]); c++) {
    step = 1000000 + c;
    char *row = (char *)pa_ds_alloc(40); char *top = pa_ds_top; char *far = pa_ds_settle();
    int64_t bounds[2] = { 1, cases[c].n }; pa_n_init_storage(cases[c].row, row, bounds, 2, 0, 0);
    char *data = *pa_rd_data(row); size_t bytes = round16((size_t)cases[c].n * (size_t)cases[c].row->elem->size + 1);
    if (cases[c].far) { CHECK(data == far - bytes); CHECK(pa_ds_top == top); CHECK(pa_ds_settle() == far - bytes - 16); }
    else { CHECK(data == top); CHECK(pa_ds_top == top + bytes); CHECK(pa_ds_settle() == far); }
    if (cases[c].row == &r_char) CHECK(*(pa_char *)data == 32 && *(pa_char *)(data + 69 * 4) == 32);   /* characters begin as blanks */
  }
  /* a row of rows: the rows' descriptors at the near end, the elements of each at the far end */
  step = 2000000;
  char *row = (char *)pa_ds_alloc(40); char *top = pa_ds_top; char *far = pa_ds_settle();
  int64_t bounds[4] = { 1, 6, 1, 9 }; pa_n_init_storage(&r_rows, row, bounds, 4, 0, 0);
  char *outer = *pa_rd_data(row); CHECK(outer == top); CHECK(pa_ds_top == top + round16(6 * 40 + 1));
  for (int k = 0; k < 6; k++) { char *inner = *pa_rd_data(outer + k * 40); CHECK(inner == far - (size_t)(k + 1) * (round16(9 * 8 + 1) + 16) + 16); }
  munmap(r.base, 1 << 20); free(r.blocks);
}
/* a size at the end of the integers, from the near end (how = 0) or the far end (1), in a child whose region is in
   use: the failure, and no block (the child ends with another status when one comes back) */
static void beyond(int how, size_t n) {
  int fds[2]; if (pipe(fds) != 0) { CHECK(0); return; }
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) {
    dup2(fds[1], 2); close(fds[0]); close(fds[1]);
    region r; open_region(&r, 1 << 20); use(&r);
    take(&r, 100, 0); take(&r, 100, 1);
    char *owner = (char *)pa_ds_alloc(40); char *top = pa_ds_top;
    char *p = (char *)(how == 0 ? pa_ds_alloc(n) : pa_ds_alloc_plain(n, owner));
    _exit(p == top ? 3 : 4);   /* (3: the near end gave a block of nothing) */
  }
  close(fds[1]); char text[512]; ssize_t got = 0, k;
  while ((k = read(fds[0], text + got, sizeof text - 1 - (size_t)got)) > 0) got += k;
  text[got] = 0; close(fds[0]);
  int status = 0; waitpid(pid, &status, 0);
  CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 71);
  CHECK(strcmp(text, "pa68: error F-resource-exhaustion: the data stack is exhausted\n") == 0);
}
int main(void) {
  model(1 << 22, 300000, 60000);      /* 4 MiB a region: mostly small blocks, some large */
  model(1 << 16, 200000, 3000);       /* 64 KiB: the two ends meet often */
  model(1 << 12, 50000, 600);         /* a page */
  owners();
  exhaust(0); exhaust(1); exhaust(2);
  long steps = step;
  where_rows_lie();
  static const size_t ends[] = { ~(size_t)0, ~(size_t)0 - 7, ~(size_t)0 - 14, ~(size_t)0 - 15, ~(size_t)0 - 16, (size_t)1 << 63, ((size_t)1 << 63) + 1, (size_t)1 << 47 };
  for (int k = 0; k < (int)(sizeof ends / sizeof ends[0]); k++) { step = 3000000 + k; beyond(0, ends[k]); beyond(1, ends[k]); }
  printf("ds_test: %s (%ld steps)\n", failures ? "FAILED" : "ok", steps);
  return failures != 0;
}
