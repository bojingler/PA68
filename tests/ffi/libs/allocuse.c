/* (X256) storage that crosses between a library and the C library, and every function of the allocator's family: each case
   takes a block from one of them and gives it to another */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <malloc.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
extern void free_sized(void *, size_t) __attribute__((weak)), free_aligned_sized(void *, size_t, size_t) __attribute__((weak));
static int64_t ends(char *p, size_t n) { memset(p, 7, n); return p[0] + p[n - 1]; }   /* (14: the block is there) */
int64_t ffialloc_crosses(int64_t k) {
  char *p = NULL;
  int64_t r = 0;
  switch (k) {
    case 1:
      p = strdup("hello"); r = strcmp(p, "hello") == 0;
      p = realloc(p, 4000); r += strcmp(p, "hello") == 0; free(p); return r;
    case 2: r = asprintf(&p, "%d", 12345); free(p); return r;
    case 3: {
      FILE *f = fmemopen("line\n", 5, "r"); size_t c = 0;
      r = getline(&p, &c, f); free(p); fclose(f); return r;
    }
    case 4: p = strndup("seven letters", 5); p = reallocarray(p, 10, 10); r = (int64_t)strlen(p); free(p); return r;
    case 5: p = strdup("size"); r = malloc_usable_size(p) >= 5; free(p); return r;
    case 6: p = calloc(5, 20); r = p[99] + ends(p, 100); free(p); return r;
    case 7: if (posix_memalign((void **)&p, 64, 100) != 0) return -1; r = ends(p, 100); free(p); return r;
    case 8: p = aligned_alloc(64, 128); r = ends(p, 128); free(p); return r;
    case 9: p = memalign(64, 100); r = ends(p, 100); free(p); return r;
    case 10: p = valloc(100); r = ends(p, 100); free(p); return r;
    case 11: p = pvalloc(100); r = ends(p, 100); free(p); return r;
    case 12: p = strdup("sized"); if (free_sized) free_sized(p, 6); else free(p); return 12;
    case 13: p = aligned_alloc(64, 128); if (free_aligned_sized) free_aligned_sized(p, 64, 128); else free(p); return 13;
    case 14: p = getcwd(NULL, 0); r = p[0] == '/'; free(p); return r;
    case 15: {
      size_t n = 0; FILE *f = open_memstream(&p, &n);
      fputs("a stream", f); fclose(f); r = (int64_t)n; free(p); return r;
    }
    case 16: {
      struct dirent **e; const int n = scandir("/", &e, NULL, alphasort);
      for (int j = 0; j < n; j++) free(e[j]);
      if (n > 0) free(e);
      return n > 0;
    }
  }
  return -1;
}
extern int its_nice __asm__("nice") __attribute__((weak));   /* (the allocator's datum: the C library's is a function) */
int64_t ffialloc_index(void) { return 10 * optind + its_nice; }
/* the allocator's own functions of names that the process has too: a datum of the C library's, a function of PA/68's runtime */
extern int64_t its_environ(int64_t) __asm__("environ") __attribute__((weak)), pa_x_isa_level(int64_t) __attribute__((weak));
int64_t ffialloc_asks(int64_t k) { return its_environ(k) * 100 + pa_x_isa_level(k); }
/* (while the library is loaded, before any hole is called) */
static int64_t begun;
__attribute__((constructor)) static void at_the_load(void) { begun = ffialloc_crosses(1) + ffialloc_crosses(4); }
int64_t ffialloc_begun(void) { return begun; }
