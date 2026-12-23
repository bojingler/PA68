/* pieces.c - what stays resident beside what a program holds when free storage lies in pieces (rt/sys/src/gc.rs,
   X97, its first review; doc/native/heap.md, "Where the heap's memory comes from").  Run by
   tests/tools/heapcost-check.py with bounds on the largest resident set.

   pieces FIRST SECOND COUNT EVERY ROUNDS
   COUNT blocks of FIRST bytes are made and written whole.  Then ROUNDS times: of the blocks held all but every
   EVERY-th are dropped, three collections run, and blocks of the other size (SECOND, then FIRST, in turns) are
   made and written whole until the program holds as many bytes as at the beginning.  A block of the other size
   does not go where a block was dropped, or leaves a rest there: the free storage is pieces between blocks that
   stay.  Every block is written whole, so what the program holds is resident whatever the collector does; what
   is resident beside it is the collector's doing: pieces it keeps although nothing asked for fits them.  The
   collector gives back as much of them as the program takes of zero pages meanwhile, and takes a used piece
   before a piece of zero pages (before the review the pieces of the first round stayed until eight collections
   had passed: up to 1.44 times of what the build before X97 had resident).

   Prints the largest resident set and the most the program held, in KiB. */
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
extern void *pa68_gc_alloc(size_t size, uintptr_t layout, size_t count);
extern void pa68_gc_init(void), pa68_gc_begin(void), pa68_gc_end(void);
extern void pa68_gc_mark_words(const void *p, size_t n);

int main(int argc, char **argv) {
  if (argc != 6) { fprintf(stderr, "usage: pieces FIRST SECOND COUNT EVERY ROUNDS\n"); return 2; }
  size_t size[2] = { (size_t)atol(argv[1]), (size_t)atol(argv[2]) }, count = (size_t)atol(argv[3]), every = (size_t)atol(argv[4]);
  int rounds = atoi(argv[5]);
  size_t whole = count * size[0], least = size[0] < size[1] ? size[0] : size[1], places = 2 * (whole / least) + 16, held = 0, most = 0;
  unsigned char **block = calloc(places, sizeof *block); size_t *bytes = calloc(places, sizeof *bytes);
  pa68_gc_init();
  for (size_t k = 0; k < count; k++) { block[k] = pa68_gc_alloc(size[0], 1, 0); memset(block[k], 0x31, size[0]); bytes[k] = size[0]; held += size[0]; }
  most = held;
  for (int r = 0; r < rounds; r++) {
    size_t now = size[(r + 1) % 2], n = 0, k = 0;
    for (size_t i = 0; i < places; i++) if (block[i] != NULL && n++ % every != 0) { block[i] = NULL; held -= bytes[i]; bytes[i] = 0; }
    for (int c = 0; c < 3; c++) { pa68_gc_begin(); pa68_gc_mark_words(block, places * sizeof *block); pa68_gc_end(); }
    while (held + now <= whole) {
      while (k < places && block[k] != NULL) k++;
      if (k == places) break;
      block[k] = pa68_gc_alloc(now, 1, 0); memset(block[k], 0x32, now); bytes[k] = now; held += now;
    }
    if (held > most) most = held;
  }
  /* what stayed is as it was written */
  for (size_t i = 0; i < places; i++) if (block[i] != NULL && (block[i][0] != block[i][bytes[i] - 1] || (block[i][0] != 0x31 && block[i][0] != 0x32))) { printf("A BLOCK THAT WAS KEPT HAS CHANGED\n"); return 1; }
  struct rusage u; getrusage(RUSAGE_SELF, &u);
  printf("%ld %zu\n", u.ru_maxrss, most >> 10);
  return 0;
}
