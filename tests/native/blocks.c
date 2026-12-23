/* blocks.c: how much a tool of the bootstrap stage does, as a count that no other program on the machine moves
   (tests/tools/lookupcost-check.py).  The tools of the counted build (the Makefile's `counted`) are compiled with
   -fsanitize-coverage=trace-pc, a call of __sanitizer_cov_trace_pc in every basic block of their text, and linked with this
   object; what they copy or clear through the C library stands in no block and is counted by its bytes, a cache line
   of 64 for a block (the linker's --wrap).  A tool writes the count into the file that PA68_BLOCKS names, when it ends. */
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
static unsigned long blocks, bytes;
void __sanitizer_cov_trace_pc(void) { blocks++; }
void *__real_memcpy(void *, const void *, size_t);
void *__real_memmove(void *, const void *, size_t);
void *__real_memset(void *, int, size_t);
void *__wrap_memcpy(void *to, const void *from, size_t n) { bytes += n; return __real_memcpy(to, from, n); }
void *__wrap_memmove(void *to, const void *from, size_t n) { bytes += n; return __real_memmove(to, from, n); }
void *__wrap_memset(void *to, int c, size_t n) { bytes += n; return __real_memset(to, c, n); }
__attribute__((destructor)) static void say(void) {
  const char *name = getenv("PA68_BLOCKS"); FILE *f = name ? fopen(name, "w") : NULL;
  if (f) { fprintf(f, "%lu %lu\n", blocks, bytes); fclose(f); }
}
