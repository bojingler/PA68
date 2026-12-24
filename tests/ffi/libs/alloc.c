/* (X256) an allocator of its own, as a library that takes the place of the C library's: small blocks from a pool that is never
   given back, large ones mapped.  A block begins with a mark, and a block without it that is handed to free or realloc is
   counted: storage of the one allocator given to the other.  -DDUP: with a strdup and a strndup of its own, as such
   libraries have, a function called environ, one of a name of PA/68's runtime, and two objects: of the name of an object of
   the C library's (optind) and of a function of it (nice).  -DPART=1: malloc and the library's own functions alone, -DPART=2:
   the others of the family, for a program that has them in two libraries */
#define _GNU_SOURCE
#include <errno.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#ifndef PART
#define PART 3
#endif
#define MARK 0x5a5a1238u   /* (where the C library has the size of a block: one that its free refuses) */
struct head { uint64_t n, base, all, mark; };
#define POOL ((size_t)1 << 36)
static char *pool;   /* (addresses alone until they are written) */
static size_t top;
static int64_t strange;
static char *the_pool(void) {
  char *p = __atomic_load_n(&pool, __ATOMIC_ACQUIRE), *none = 0;
  if (p) return p;
  p = mmap(0, POOL, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if (!__atomic_compare_exchange_n(&pool, &none, p, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) { munmap(p, POOL); p = none; }
  return p;
}
static void *take(size_t align, size_t n) {
  size_t want = n + align + sizeof(struct head) + 16;
  char *b;
  if (n > 1 << 20) {
    b = mmap(0, want, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (b == MAP_FAILED) { errno = ENOMEM; return 0; }
  } else {
    size_t t = __atomic_fetch_add(&top, (want + 15) & ~(size_t)15, __ATOMIC_RELAXED);
    if (t + want > POOL) { errno = ENOMEM; return 0; }
    b = the_pool() + t;
  }
  uintptr_t p = ((uintptr_t)b + sizeof(struct head) + align - 1) & ~(uintptr_t)(align - 1);
  struct head *h = (struct head *)p - 1;
  h->mark = MARK; h->n = n; h->base = (uint64_t)b; h->all = want;
  return (void *)p;
}
static struct head *head_of(void *p) {
  struct head *h = (struct head *)p - 1;
  if (h->mark == MARK) return h;
  __atomic_fetch_add(&strange, 1, __ATOMIC_RELAXED);
  return 0;
}
#if PART & 1
void *malloc(size_t n) { return take(16, n); }
int64_t ffialloc_owns(void *p) { return ((struct head *)p - 1)->mark == MARK; }
#endif
#if PART & 2
void *calloc(size_t n, size_t m) { return take(16, n * m); }
void *memalign(size_t a, size_t n) { return take(a < 16 ? 16 : a, n); }
void *aligned_alloc(size_t a, size_t n) { return take(a < 16 ? 16 : a, n); }
int posix_memalign(void **p, size_t a, size_t n) { void *q = take(a < 16 ? 16 : a, n); if (!q) return ENOMEM; *p = q; return 0; }
/* (each function by the library's own inner one: one of them alone is then of this allocator, whatever serves the others) */
static void give(void *p) {
  struct head *h;
  if (p && (h = head_of(p)) && h->n > 1 << 20) { h->mark = 0; munmap((void *)h->base, h->all); }
}
static void *again(void *p, size_t n) {
  char *q = take(16, n);
  struct head *h = p ? head_of(p) : 0;
  if (q && h) for (size_t k = 0; k < h->n && k < n; k++) q[k] = ((char *)p)[k];
  if (q) give(p);
  return q;
}
void free(void *p) { give(p); }
void *realloc(void *p, size_t n) { return again(p, n); }
void *reallocarray(void *p, size_t n, size_t m) { return again(p, n * m); }
void *valloc(size_t n) { return take(4096, n); }
void *pvalloc(size_t n) { return take(4096, n); }
size_t malloc_usable_size(void *p) { struct head *h = p ? head_of(p) : 0; return h ? h->n : 0; }
void free_sized(void *p, size_t n) { (void)n; give(p); }
void free_aligned_sized(void *p, size_t a, size_t n) { (void)a; (void)n; give(p); }
int64_t ffialloc_strange(void) { return strange; }
#endif
#ifdef DUP
char *strdup(const char *s) { size_t n = strlen(s) + 1; char *p = take(16, n); return p ? memcpy(p, s, n) : 0; }
char *strndup(const char *s, size_t m) { size_t n = strnlen(s, m); char *p = take(16, n + 1); if (p) { memcpy(p, s, n); p[n] = 0; } return p; }
int optind = 9, nice = 7;
int64_t environ(int64_t k) { return 40 + k; }
int64_t pa_x_isa_level(int64_t k) { return 50 + k; }
int64_t ffialloc_names(int64_t k) { return environ(k) * 100 + pa_x_isa_level(k); }
#endif
