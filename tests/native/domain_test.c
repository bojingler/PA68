/* domain_test.c - the collector's domains (rt/sys/src/gc.rs, X172a; plan/x172_design.md section 4).  A block's memory
   comes from the heap (domain 0), from the heap's arenas as VEC storage on the host (domain 1), or from a library's
   shared memory (domains 2 and up, registered by pa68_gc_domain_new).  No program shows which, so the collector is
   driven here directly, against libraries of this test's own: their memory is a memfd mapped twice, the program's
   view (what the collector hands out) and a view of the "device" (what `fill` writes through), and while the
   collector runs the program's views are protected, so that any byte the collector reads or writes there itself,
   rather than through `fill`, is a fault this test counts (the guard).  What is checked, part by part:

   1. the zero contract in every domain: blocks of every class, at the classes' edges, large ones and ones mapped by
      themselves are zero when handed out, the first time and again after a collection freed them, in a library
      whose fresh memory is zero and in one whose fresh memory is a pattern (every granule of it counts as used and is
      cleared through `fill`); each block is of the domain asked for;
   2. a model per domain (the heap, domain 1, two libraries) beside one another: blocks taken, filled with patterns,
      dropped at random and collected while each grows and falls; the blocks in use keep their patterns, the dropped
      are free, every domain's account is what its model holds (domain 1's bytes are the heap's too), words that
      point where blocks were freed long ago are among the roots;
   3. the allowance of a library domain against the rule written a second time here (the smaller of growth times its
      live bytes and half of what its budgets leave beside them, at least the smaller of 16 MiB and a quarter of the
      budgets; without a budget D44's rule): not due below it, due at it; the reserve (the second arena raises the
      request); a request of the layer (pa68_gc_want); each ended by a collection;
   4. whole arenas given back after eight idle collections, never the first, never one a block lies on, never the
      arena the tail is cut from; runs never joined across arenas (the arenas of this library lie side by side);
      an arena the library refuses to take back is not asked again;
   5. the list of the blocks a collection frees in a library domain: exactly those, with their sizes; beyond 65 536
      the mark that more were freed, and the blocks beyond the list free at once (taken again before the list is
      taken, where no listed one is);
   6. a library that refuses its memory: the allocation yields null, a block mapped by itself too, and the domain
      goes on when the library gives again;
   7. eight threads taking in the heap (their caches), in domain 1 and in a library (under the lock), collected while
      they stand at a barrier;
   8. with PA68_GC=poison: what a collection frees in a library domain is filled through `fill`, in domain 1 as in
      the heap, and every domain's account is checked by the collector itself;
   9. (`domain_test stress`, with PA68_GC=stress) a collection is due after every allocation in a library domain;
   and what the review of X172a found (F1 to F10), each with a part of its own:
  10. a library that refuses large arenas: every size asked of it is a multiple of a granule, also from a first
      arena that is no power of two (F1), and no arena is asked beyond 1 GiB (F9);
  11. (with PA68_GC=poison) an arena the library refuses to take back after the pattern was written into it: blocks
      taken there afterwards are zero (F2), and the collector's audit holds the marks to what it wrote;
  12. the list of freed blocks names no block in use and no memory given back: a listed block (of a class, of its
      own mapping) is put to no other use until its entry is taken; what the layer has not taken by the next
      collection the collector takes, with the mark, and the memory comes back (blocks, an arena, a mapping of its
      own), whatever the layer does (F3);
  13. a new budget: a lower one makes a collection due and raises the poll's flag at once, a higher one leaves the
      flag and pa68_gc_due agreeing (F4);
  14. a library that refuses to take mappings of their own back: they are taken again for later blocks of their own
      (cleared), and what the library has mapped stays bounded: two mappings for blocks of one size made one at a
      time (F5);
  15. a block of its own beyond the domain's first mapping raises the reserve (F6);
  16. domain 1's account says what it took since the last collection, and its allowance is the heap's (F7);
  17. a library whose `map` calls the collector ends the program with the reason, in a child (F8);
  18. (in a child with PA68_GC=verbose) a collection that no allowance, reserve or request called for is reported as
      requested, and domain 1's allowance as the heap's (F10).
   and what V9e added:
  19. a block handed out as it lies (pa68_gc_alloc_lying): nothing is written into it, by the collector or through `fill`,
      and what it holds is what its last owner left, or zero where nobody had it; the word it says tells which; with
      PA68_GC=poison every byte asked for is the pattern instead.  Whoever has the storage next and asks for a cleared
      block has it zero, however often it was handed out as it lay between; asked for with the word and cleared, it is zero
      too.  And pa68_gc_next_lying names the block that comes next, with the word it will say, and takes nothing.
  20. the mapping of a freed block of its own stays with the domain: the next such block of about its size lies there, as the
      last one left it or cleared, and no mapping is made, so a program that makes and drops one such block after another
      has a few mappings for all of them; a block of half its size or less does not take it; what lies free is no more than
      twice the allowance, and goes back after eight collections in which nobody took it; and a library that has no more to give
      (for a block of its own, or an arena) gets the free ones back and is asked again.
   The collections of this test take the list of freed blocks of every library afterwards, as the layer does at its
   next call (part 5 and part 12 take it themselves).
   The guard is shown to work first: a byte read on purpose while it is up is counted.  Run by `make check-native`, as
   it is, with PA68_GC=poison and as `domain_test stress` with PA68_GC=stress. */
#define _GNU_SOURCE
#include <errno.h>
#include <math.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
extern void *pa68_gc_alloc(size_t size, uintptr_t layout, size_t count);
extern void pa68_gc_init(void), pa68_gc_begin(void), pa68_gc_end(void), pa68_gc_multi(void);
extern void pa68_gc_thread_known(void);   /* (X229) a thread that allocates says that it takes part in the collections */
extern void pa68_gc_mark_words(const void *p, size_t n);
extern int32_t pa68_gc_in_use(const void *p), pa68_gc_due(void);
extern size_t pa68_gc_capacity(const void *p);
extern void pa68_gc_stats(int64_t *out);
extern volatile uint8_t pa_gc_pending;
typedef struct { void *(*map)(void *ctx, size_t bytes); int (*unmap)(void *ctx, void *p, size_t bytes); void (*fill)(void *ctx, void *p, int byte, size_t n); } pa_gc_domain_ops;
extern int32_t pa68_gc_domain_new(const pa_gc_domain_ops *ops, void *ctx, size_t first_arena, int32_t fresh_zero, size_t budget);
extern void pa68_gc_domain_budget(int32_t d, size_t bytes);
extern void *pa68_gc_alloc_in(int32_t d, size_t size, uintptr_t layout, size_t count);
extern void *pa68_gc_alloc_lying(int32_t d, size_t size, uintptr_t layout, size_t count, int32_t lying, int32_t *used);
extern const void *pa68_gc_next_lying(int32_t d, size_t size, int32_t *used);
extern int32_t pa68_gc_domain_of(const void *p);
extern size_t pa68_gc_take_freed(int32_t d, uintptr_t *out, size_t max);
extern int32_t pa68_gc_freed_overflowed(int32_t d);
extern void pa68_gc_want(void);
extern void pa68_gc_domain_stats(int32_t d, int64_t *out);
extern void pa68_gc_report(void);

static int failures = 0;
#define CHECK(c, ...) do { if (!(c)) { if (failures < 30) { printf("domain_test: FAIL (line %d) ", __LINE__); printf(__VA_ARGS__); printf("\n"); } failures++; } } while (0)
#define KIB ((size_t)1 << 10)
#define MIB ((size_t)1 << 20)
#define GRANULE ((size_t)1 << 18)
static int poisoned;

/* ---- the libraries of this test ---- */
enum { MAPS = 512 };
typedef struct { unsigned char *prog, *dev; size_t bytes; int fd; } tmap;
typedef struct {
  const char *name; int zero, adjacent, refuse_unmap; long refuse_from; size_t refuse_over, most;   /* (most: the bytes it has to give, 0 any) */
  long maps, refused, unmaps, unmaps_refused, fills, odd; size_t fill_bytes, mapped, largest;
  tmap m[MAPS]; int n;
  unsigned char *region; size_t region_used;   /* (adjacent) the arenas side by side in one reserved range */
  int32_t d;
} tdom;
static tdom *all_tdoms[40]; static int n_tdoms;
static volatile int guarding; static volatile long touches; static void *first_touch;
static tdom *owner(const void *p, int *k) {
  for (int j = 0; j < n_tdoms; j++) for (int i = 0; i < all_tdoms[j]->n; i++) {
    tmap *m = &all_tdoms[j]->m[i];
    if ((const unsigned char *)p >= m->prog && (const unsigned char *)p < m->prog + m->bytes) { if (k) *k = i; return all_tdoms[j]; }
  }
  return NULL;
}
static void on_segv(int sig, siginfo_t *si, void *u) {
  (void)u; int k; tdom *t = guarding ? owner(si->si_addr, &k) : NULL;
  if (t == NULL) { signal(sig, SIG_DFL); return; }
  if (touches++ == 0) first_touch = si->si_addr;
  mprotect(t->m[k].prog, t->m[k].bytes, PROT_READ | PROT_WRITE);   /* the collector goes on; the touch is counted */
}
static void guard_of(tdom *t, int on) { for (int i = 0; i < t->n; i++) mprotect(t->m[i].prog, t->m[i].bytes, on ? PROT_NONE : PROT_READ | PROT_WRITE); }
static void guard(int on) { for (int j = 0; j < n_tdoms; j++) guard_of(all_tdoms[j], on); guarding = on; }
static tdom *of_domain(int32_t d) { for (int j = 0; j < n_tdoms; j++) if (all_tdoms[j]->d == d) return all_tdoms[j]; return NULL; }
static void *t_map(void *ctx, size_t bytes) {
  tdom *t = (tdom *)ctx; t->maps++;
  if (bytes % GRANULE != 0) t->odd++;
  if (bytes > t->largest) t->largest = bytes;
  if (t->most && t->mapped + bytes > t->most) { t->refused++; return NULL; }
  if ((t->refuse_from > 0 && t->maps >= t->refuse_from) || t->n == MAPS || (t->refuse_over && t->maps > 1 && bytes > t->refuse_over)) { t->refused++; return NULL; }
  int fd = memfd_create("pa68 domain_test", MFD_CLOEXEC);
  if (fd < 0 || ftruncate(fd, (off_t)bytes) != 0) { perror("memfd"); exit(2); }
  unsigned char *at;
  if (t->adjacent) {
    if (t->region_used + bytes > ((size_t)1 << 30)) { close(fd); t->refused++; return NULL; }
    at = t->region + t->region_used; t->region_used += bytes;
  } else {   /* a place at a multiple of a granule */
    unsigned char *r = mmap(NULL, bytes + GRANULE, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (r == MAP_FAILED) { perror("mmap"); exit(2); }
    at = (unsigned char *)(((uintptr_t)r + GRANULE - 1) & ~(uintptr_t)(GRANULE - 1));
    if (at > r) munmap(r, (size_t)(at - r));
    if (r + bytes + GRANULE > at + bytes) munmap(at + bytes, (size_t)(r + bytes + GRANULE - (at + bytes)));
  }
  unsigned char *prog = mmap(at, bytes, guarding ? PROT_NONE : PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, fd, 0);
  unsigned char *dev = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
  if (prog == MAP_FAILED || dev == MAP_FAILED) { perror("mmap"); exit(2); }
  if (!t->zero) memset(dev, 0x5c, bytes);   /* fresh memory that is not zero */
  tmap *m = &t->m[t->n++]; m->prog = prog; m->dev = dev; m->bytes = bytes; m->fd = fd; t->mapped += bytes;
  return prog;
}
static int t_unmap(void *ctx, void *p, size_t bytes) {
  tdom *t = (tdom *)ctx;
  if (t->refuse_unmap) { t->unmaps_refused++; return -1; }
  for (int i = 0; i < t->n; i++) if (t->m[i].prog == p) {
    CHECK(t->m[i].bytes == bytes, "%s: %zu bytes given back of a mapping of %zu", t->name, bytes, t->m[i].bytes);
    if (t->adjacent) mmap(p, bytes, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED | MAP_NORESERVE, -1, 0);   /* the range stays reserved */
    else munmap(p, bytes);
    munmap(t->m[i].dev, bytes); close(t->m[i].fd); t->mapped -= bytes;
    t->m[i] = t->m[--t->n]; t->unmaps++;
    return 0;
  }
  CHECK(0, "%s: given back %p, which it did not give", t->name, p);
  return -1;
}
static void t_fill(void *ctx, void *p, int byte, size_t n) {
  tdom *t = (tdom *)ctx; int k; tdom *o = owner(p, &k);
  CHECK(o == t && (unsigned char *)p + n <= t->m[k].prog + t->m[k].bytes, "%s: fill of %zu bytes at %p outside its memory", t->name, n, p);
  if (o != t) return;
  memset(t->m[k].dev + ((unsigned char *)p - t->m[k].prog), byte, n); t->fills++; t->fill_bytes += n;
}
static const pa_gc_domain_ops t_ops = { t_map, t_unmap, t_fill };
static tdom *library(const char *name, int zero, int adjacent, size_t first, size_t budget) {
  tdom *t = (tdom *)calloc(1, sizeof(tdom)); t->name = name; t->zero = zero; t->adjacent = adjacent;
  if (adjacent) {
    unsigned char *r = mmap(NULL, ((size_t)1 << 30) + 2 * MIB, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    t->region = (unsigned char *)(((uintptr_t)r + 2 * MIB - 1) & ~(uintptr_t)(2 * MIB - 1));
  }
  if (n_tdoms == 40) { printf("domain_test: too many libraries\n"); exit(2); }
  all_tdoms[n_tdoms++] = t;
  t->d = pa68_gc_domain_new(&t_ops, t, first, zero, budget);
  CHECK(t->d >= 2, "%s: the domain is %d", name, (int)t->d);
  return t;
}
/* the collector's calls, with the guard up */
static void *galloc(int32_t d, size_t size) {   /* (the guard over the library asked; a collection's over all of them) */
  tdom *t = of_domain(d);
  if (t) { guard_of(t, 1); guarding = 1; }
  void *p = pa68_gc_alloc_in(d, size, 1, 0);
  if (t) { guarding = 0; guard_of(t, 0); }
  return p;
}
static void *glying(int32_t d, size_t size, int lying, int32_t *used) {
  tdom *t = of_domain(d);
  if (t) { guard_of(t, 1); guarding = 1; }
  void *p = pa68_gc_alloc_lying(d, size, 1, 0, lying, used);
  if (t) { guarding = 0; guard_of(t, 0); }
  return p;
}
static int drain = 1;   /* the collections take every library's list of freed blocks afterwards (the layer does at its next call) */
static size_t drain_one(tdom *t) { uintptr_t buf[256][2]; size_t n = 0, m; while ((m = pa68_gc_take_freed(t->d, &buf[0][0], 256)) > 0) n += m; return n; }
static void drain_all(void) { for (int j = 0; j < n_tdoms; j++) drain_one(all_tdoms[j]); }
static void gcollect(void **roots, size_t n) { guard(1); pa68_gc_begin(); if (n) pa68_gc_mark_words(roots, n * sizeof *roots); pa68_gc_end(); guard(0); if (drain) drain_all(); }

/* ---- what an allocation is charged: a class, or the pages of a block of its own ---- */
static const size_t classes[22] = { 16, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192, 12288, 16384, 24576, 32768 };
static size_t charged(size_t size) {
  size_t s = size == 0 ? 16 : (size + 15) & ~(size_t)15, total = s + 16;
  if (total <= 32768) { for (int c = 0; c < 22; c++) if (classes[c] >= total) return classes[c]; }
  return (total + 4095) & ~(size_t)4095;
}
static size_t first_nonzero(const unsigned char *p, size_t n) { for (size_t k = 0; k < n; k++) if (p[k] != 0) return k; return n; }

/* ---- a generator of its own ---- */
typedef struct { uint64_t s; } rng;
static uint64_t next(rng *g) { g->s ^= g->s << 13; g->s ^= g->s >> 7; g->s ^= g->s << 17; return g->s; }
static size_t below(rng *g, size_t n) { return (size_t)(next(g) % n); }
static size_t a_size(rng *g, size_t large_max) {
  static const long edge[6] = { -32, -16, -1, 0, 1, 16 };
  size_t k = below(g, 100);
  if (k < 55) return 1 + below(g, 2048);
  if (k < 70) { long n = (long)classes[below(g, 22)] - 16 + edge[below(g, 6)]; return n < 1 ? 1 : (size_t)n; }
  if (k < 90) return 2049 + below(g, 30000);
  if (k < 99) return 32753 + below(g, (large_max < (4u << 20) ? large_max : (4u << 20)) - 32753);
  return large_max > (4u << 20) ? (4u << 20) - 4096 + below(g, large_max - (4u << 20)) : 32753 + below(g, large_max - 32753);
}

/* ---- 0. the guard counts what it is to count ---- */
static void part_guard(void) {
  tdom *t = library("the guard's library", 1, 0, MIB, 0);
  unsigned char *p = (unsigned char *)galloc(t->d, 100);
  touches = 0; guard(1); volatile unsigned char c = p[3]; (void)c; guard(0);
  CHECK(touches == 1, "a byte read on purpose with the guard up was counted %ld times", touches);
  touches = 0;
}

/* ---- 1. the zero contract in every domain ---- */
static void zero_round(int32_t d, const char *who, size_t *sizes, int n, void **kept, int round) {
  for (int i = 0; i < n; i++) {
    unsigned char *p = (unsigned char *)(d == 0 ? pa68_gc_alloc(sizes[i], 1, 0) : galloc(d, sizes[i]));
    size_t asked = (sizes[i] + 15) & ~(size_t)15, bad = first_nonzero(p, asked);
    CHECK(p != NULL && bad == asked, "%s, round %d: a new block of %zu bytes has the byte %u at %zu", who, round, sizes[i], p ? (unsigned)p[bad < asked ? bad : 0] : 0, bad);
    CHECK(pa68_gc_domain_of(p) == (d == 0 ? 0 : d), "%s: a block of %zu bytes is of domain %d", who, sizes[i], (int)pa68_gc_domain_of(p));
    CHECK(pa68_gc_in_use(p) && pa68_gc_capacity(p) >= asked, "%s: a block of %zu bytes: in use %d, capacity %zu", who, sizes[i], (int)pa68_gc_in_use(p), pa68_gc_capacity(p));
    memset(p, 0x77, pa68_gc_capacity(p));   /* what the program writes */
    kept[i] = p;
  }
}
static void part_zero(void) {
  tdom *zl = library("a library whose fresh memory is zero", 1, 0, 2 * MIB, 0), *nl = library("a library whose fresh memory is not zero", 0, 1, 2 * MIB, 0);
  enum { N = 22 * 3 + 6 }; static size_t sizes[N]; int n = 0;
  for (int c = 0; c < 22; c++) { sizes[n++] = classes[c] - 16; sizes[n++] = classes[c] > 17 ? classes[c] - 17 : 1; sizes[n++] = classes[c] - 15; }
  sizes[n++] = 40000; sizes[n++] = 200000; sizes[n++] = MIB; sizes[n++] = 3 * MIB; sizes[n++] = 5 * MIB; sizes[n++] = 9 * MIB;
  static void *kept[4][N]; const int32_t ds[4] = { 0, 1, zl->d, nl->d }; const char *who[4] = { "the heap", "domain 1", zl->name, nl->name };
  for (int round = 1; round <= 3; round++) {
    for (int j = 0; j < 4; j++) zero_round(ds[j], who[j], sizes, n, kept[j], round);
    gcollect(NULL, 0);   /* nothing is held: everything goes, and is taken again as used memory */
  }
  CHECK(nl->fills > 0 && nl->fill_bytes >= 9 * MIB, "%s: %ld fills of %zu bytes cleared what it gave (its fresh memory is a pattern)", nl->name, nl->fills, nl->fill_bytes);
  CHECK(zl->fills > 0, "%s: no fill cleared a block freed and taken again", zl->name);
  printf("domain_test: the zero contract: %d sizes, three rounds, four domains; %ld fills (%zu KiB) for the library whose memory is not zero, %ld for the other\n", n, nl->fills, nl->fill_bytes >> 10, zl->fills);
}

/* ---- 19. (V9e) blocks handed out as they lie ---- */
static size_t first_other(const unsigned char *p, size_t n, unsigned char c) { for (size_t k = 0; k < n; k++) if (p[k] != c) return k; return n; }
static void part_lying(void) {
  tdom *zl = library("a library for blocks as they lie", 1, 0, 2 * MIB, 0), *nl = library("such a library whose fresh memory is not zero", 0, 0, 2 * MIB, 0);
  const int32_t ds[3] = { 1, zl->d, nl->d }; const char *who[3] = { "domain 1", zl->name, nl->name }; rng g = { 0x9e3779b97f4a7c15ull }; enum { N = 90 };
  long lay = 0, fresh = 0, told = 0, cleared = 0;
  for (int j = 0; j < 3; j++) {
    static void *kept[N];
    for (int round = 0; round < 12; round++) {
      unsigned char mark = (unsigned char)(0x11 + round); int n = 0;
      for (int i = 0; i < N; i++) {
        size_t size = i < 6 ? (size_t[]){ 100, 40000, 300000, 3 * MIB, 5 * MIB, 300000 }[i] : a_size(&g, 6 * MIB), asked = (size + 15) & ~(size_t)15;
        int how = (int)below(&g, 3); int32_t used = 9, will = 9; const void *next_at = NULL; long fills = ds[j] >= 2 ? of_domain(ds[j])->fills : 0;
        if (ds[j] >= 2) { next_at = pa68_gc_next_lying(ds[j], size, &will); CHECK(will == 0 || will == 1, "%s: next: used %d", who[j], (int)will); }
        unsigned char *p = how == 0 ? (unsigned char *)galloc(ds[j], size) : (unsigned char *)glying(ds[j], size, how == 1, &used);
        CHECK(p != NULL && pa68_gc_in_use(p) && pa68_gc_domain_of(p) == ds[j], "%s: a block of %zu bytes (%d): %p", who[j], size, how, (void *)p);
        if (p == NULL) continue;
        if (ds[j] >= 2) {
          CHECK(next_at == NULL || next_at == p, "%s: the next block of %zu bytes was to lie at %p and lies at %p", who[j], size, next_at, (void *)p);
          CHECK(how == 0 || next_at == NULL || will == used, "%s: a block of %zu bytes was to say %d and says %d", who[j], size, (int)will, (int)used);
          told += next_at != NULL;
        }
        if (how != 1) { size_t bad = first_nonzero(p, asked); cleared++; CHECK(bad == asked, "%s: a cleared block of %zu bytes (%d) has the byte %u at %zu", who[j], size, how, (unsigned)p[bad < asked ? bad : 0], bad); }
        else if (poisoned) { size_t bad = first_other(p, asked, 0xa5); CHECK(bad == asked, "%s: a block of %zu bytes as it lies has no pattern at %zu", who[j], size, bad); }
        else {
          if (ds[j] >= 2) CHECK(of_domain(ds[j])->fills == fills, "%s: a block of %zu bytes as it lies was filled", who[j], size);
          if (!used) { size_t bad = first_nonzero(p, asked); fresh++; CHECK(bad == asked, "%s: a block of %zu bytes nobody had has the byte %u at %zu", who[j], size, (unsigned)p[bad < asked ? bad : 0], bad); }
          else {   /* what the last owners left: the marks of earlier rounds, zero where nobody wrote, the pattern of a library's fresh memory */
            lay++; size_t odd = 0; for (size_t k = 0; k < asked; k++) odd += !(p[k] == 0 || (p[k] >= 0x11 && p[k] < mark + 1) || (ds[j] == nl->d && p[k] == 0x5c));
            /* (domain 1 is the heap's: an earlier part's bytes may lie there, and the collector's own words of a block that was) */
            CHECK(ds[j] == 1 || odd == 0, "%s: a block of %zu bytes as it lies has %zu bytes nobody left there", who[j], size, odd);
          }
        }
        memset(p, mark, asked); kept[n++] = p;
      }
      size_t hold = below(&g, (size_t)n); gcollect(kept, hold);   /* some are held over one collection, the rest free */
      for (size_t i = 0; i < hold; i++) CHECK(pa68_gc_in_use(kept[i]) && *(unsigned char *)kept[i] == mark, "%s: a block that was held is gone", who[j]);
      gcollect(NULL, 0);
    }
  }
  CHECK(poisoned || lay > 300, "only %ld blocks were handed out as they lay", lay); CHECK(told > 300, "only %ld answers of the next block", told);
  printf("domain_test: as they lie: %ld used blocks and %ld fresh ones uncleared, %ld cleared beside them, %ld answers of where the next lies\n", lay, fresh, cleared, told);
}

/* ---- 2. the models ---- */
typedef struct { unsigned char *p; size_t size, cap; uint32_t seed; } block;
enum { GONE = 4096, STALE = 64 };
typedef struct { block *b; size_t n, room, bytes, dropped; rng g; const char *who; int32_t d;
                 unsigned char *gone[GONE]; size_t n_gone; unsigned char *stale[STALE]; } model;
static unsigned char pat(uint32_t seed, size_t k) { return (unsigned char)(((seed + (uint32_t)k) * 2654435761u) >> 24) | 1; }
static void mfill(block *b) { for (size_t k = 0; k < b->cap; k++) b->p[k] = pat(b->seed, k); }
static int same(const block *b, size_t from, size_t to) { for (size_t k = from; k < to; k++) if (b->p[k] != pat(b->seed, k)) return 0; return 1; }
static void take(model *m, size_t size, int guarded) {
  unsigned char *p = (unsigned char *)(m->d == 0 ? pa68_gc_alloc(size, 1, 0) : guarded ? galloc(m->d, size) : pa68_gc_alloc_in(m->d, size, 1, 0));
  if (p == NULL) { CHECK(0, "%s: a block of %zu bytes was refused", m->who, size); return; }
  size_t asked = (size + 15) & ~(size_t)15, cap = pa68_gc_capacity(p), bad = first_nonzero(p, asked);
  CHECK(bad == asked, "%s: a new block of %zu bytes has the byte %u at %zu", m->who, size, (unsigned)p[bad < asked ? bad : 0], bad);
  CHECK(pa68_gc_domain_of(p) == m->d, "%s: a new block is of domain %d", m->who, (int)pa68_gc_domain_of(p));
  if (m->n == m->room) { m->room = m->room == 0 ? 1024 : 2 * m->room; m->b = (block *)realloc(m->b, m->room * sizeof(block)); }
  block *b = &m->b[m->n++]; b->p = p; b->size = size; b->cap = cap; b->seed = (uint32_t)next(&m->g); m->bytes += charged(size);
  mfill(b);
}
static void drop(model *m, size_t i) { if (m->n_gone < GONE) m->gone[m->n_gone++] = m->b[i].p; m->bytes -= charged(m->b[i].size); m->dropped++; m->b[i] = m->b[--m->n]; }
static void compare(model *m) {
  for (size_t i = 0; i < m->n; i++) {
    block *b = &m->b[i]; int ok = pa68_gc_in_use(b->p) && pa68_gc_capacity(b->p) == b->cap;
    if (ok) { size_t head = b->cap < 64 ? b->cap : 64; ok = same(b, 0, head) && same(b, b->cap - head, b->cap); for (int r = 0; ok && r < 8; r++) { size_t k = below(&m->g, b->cap); ok = same(b, k, k + 1); } }
    CHECK(ok, "%s: a block of %zu bytes that is in use has lost what was written into it", m->who, b->size);
  }
}
static void mcollect(model *ms, int n, int guarded) {
  pa68_gc_begin();
  if (guarded) guard(1);
  for (int j = 0; j < n; j++) {
    model *m = &ms[j];
    for (size_t i = 0; i < m->n; i++) pa68_gc_mark_words(&m->b[i].p, sizeof m->b[i].p);
    for (int i = 0; i < STALE; i++) if (m->stale[i] != NULL && !pa68_gc_in_use(m->stale[i])) pa68_gc_mark_words(&m->stale[i], sizeof m->stale[i]);
  }
  pa68_gc_end();
  if (guarded) guard(0);
  for (int j = 0; j < n; j++) {   /* a library's list names exactly the blocks its models dropped since the last collection; taken as the layer takes it */
    int seen = 0; for (int i = 0; i < j; i++) seen |= ms[i].d == ms[j].d;
    if (ms[j].d < 2 || seen) continue;
    size_t dropped = 0; for (int i = j; i < n; i++) if (ms[i].d == ms[j].d) dropped += ms[i].dropped;
    size_t listed = drain_one(of_domain(ms[j].d));
    CHECK(listed == dropped || pa68_gc_freed_overflowed(ms[j].d), "%s: %zu blocks listed as freed, %zu were dropped", ms[j].who, listed, dropped);
  }
  for (int j = 0; j < n; j++) ms[j].dropped = 0;
  for (int j = 0; j < n; j++) {
    model *m = &ms[j]; size_t wrong = 0;
    for (size_t i = 0; i < m->n_gone; i++) wrong += pa68_gc_in_use(m->gone[i]) != 0;
    CHECK(wrong == 0, "%s: %zu of %zu blocks that were dropped are in use after a collection", m->who, wrong, m->n_gone);
    for (size_t i = 0; i < m->n_gone && i < STALE; i++) if (next(&m->g) & 1) m->stale[below(&m->g, STALE)] = m->gone[i];
    m->n_gone = 0; compare(m);
  }
}
/* every domain's account against its model: the heap's holds domain 1's too */
static void accounts(model *ms, int n) {
  int64_t st[10], hs[4]; size_t heap = 0;
  for (int j = 0; j < n; j++) {
    if (ms[j].d <= 1) heap += ms[j].bytes;
    if (ms[j].d >= 1) { pa68_gc_domain_stats(ms[j].d, st); CHECK((size_t)st[0] == ms[j].bytes, "%s: the domain's account says %lld after a collection, the model holds %zu", ms[j].who, (long long)st[0], ms[j].bytes); }
  }
  pa68_gc_stats(hs);
  CHECK((size_t)hs[1] == heap, "the heap's account says %lld after a collection, the heap's and domain 1's models hold %zu", (long long)hs[1], heap);
}
static void part_model(void) {
  tdom *a = library("model library A", 1, 0, MIB, 0), *b = library("model library B", 0, 1, MIB, 0);
  static model ms[4]; memset(ms, 0, sizeof ms);
  const int32_t ds[4] = { 0, 1, a->d, b->d }; const char *who[4] = { "the heap's model", "domain 1's model", "library A's model", "library B's model" };
  for (int j = 0; j < 4; j++) { ms[j].d = ds[j]; ms[j].who = who[j]; ms[j].g.s = 0x9e3779b97f4a7c15ull * (uint64_t)(j + 3); }
  static const size_t targets[] = { 30 * MIB, 300 * KIB, 16 * MIB, 0, 40 * MIB, 100 * KIB, 8 * MIB };
  size_t peak = 0;
  for (int r = 0; r < 28; r++) {
    size_t target = targets[(r / 2) % 7];
    for (int s = 0; s < 300; s++) {
      for (int j = 0; j < 4; j++) {
        model *m = &ms[(j + s) % 4];
        take(m, a_size(&m->g, 6 * MIB), (s & 3) == 0);   /* (the guard at one take in four: it costs two calls of the system a mapping) */
        while (m->bytes > target && m->n > 0) drop(m, below(&m->g, m->n));
        if ((next(&m->g) & 3) == 0 && m->n > 0) drop(m, below(&m->g, m->n));
        if (m->bytes > peak) peak = m->bytes;
      }
    }
    mcollect(ms, 4, 1);
    accounts(ms, 4);
  }
  printf("domain_test: the models: four domains, 28 rounds, %zu KiB at the most in one; library A mapped %zu KiB, B %zu KiB, %ld and %ld arenas given back\n", peak >> 10, a->mapped >> 10, b->mapped >> 10, a->unmaps, b->unmaps);
  for (int j = 0; j < 4; j++) { while (ms[j].n > 0) drop(&ms[j], ms[j].n - 1); }
  mcollect(ms, 4, 1);
}

/* ---- 3. the allowance, the reserve, a request ---- */
static size_t rule(size_t live, size_t budget) {
  size_t g = live * 2;
  if (budget == 0) return g > 16 * MIB ? g : 16 * MIB;
  size_t room = (budget > live ? budget - live : 0) / 2, floor = budget / 4 < 16 * MIB ? budget / 4 : 16 * MIB;
  if (floor < GRANULE) floor = GRANULE;
  size_t t = g < room ? g : room;
  return t > floor ? t : floor;
}
static void part_allowance(void) {
  /* no collection must come from elsewhere: the heap's allowance is far, nothing is asked */
  gcollect(NULL, 0);
  static const size_t budgets[] = { 64 * MIB, 8 * MIB, 0, 200 * MIB };
  static const size_t lives[] = { 0, 3 * MIB, 20 * MIB };
  for (int bi = 0; bi < 4; bi++) for (int li = 0; li < 3; li++) {
    size_t budget = budgets[bi], live = lives[li];
    tdom *t = library("an allowance's library", 1, 0, 256 * MIB, budget);   /* (one arena: no reserve) */
    void **held = (void **)calloc(live / MIB + 1, sizeof(void *)); size_t nh = 0;
    for (size_t k = 0; k < live / MIB; k++) held[nh++] = galloc(t->d, MIB - 16 - 4096 + 1);   /* charged 1 MiB - 4096 + 4096 = 1 MiB */
    gcollect(held, nh);
    int64_t st[10]; pa68_gc_domain_stats(t->d, st);
    size_t want = rule((size_t)st[0], budget);
    CHECK((size_t)st[2] == want, "budget %zu KiB, live %lld KiB: the allowance is %lld KiB, the rule says %zu KiB", budget >> 10, (long long)st[0] >> 10, (long long)st[2] >> 10, want >> 10);
    /* blocks of 64 KiB (charged 68 KiB) up to just below the allowance: not due; the one that reaches it: due */
    size_t step = charged(64 * KIB), since = 0; int early = 0;
    while (since + step < want) { galloc(t->d, 64 * KIB); since += step; early |= pa68_gc_due() != 0; }
    CHECK(!early, "budget %zu KiB, live %zu KiB: a collection was due below the allowance", budget >> 10, live >> 10);
    int64_t now[10]; pa68_gc_domain_stats(t->d, now);
    CHECK((size_t)now[0] == (size_t)st[0] + since && (size_t)now[1] == since, "before a collection the account says %lld KiB in use and %lld allocated since; %lld and %zu were", (long long)now[0] >> 10, (long long)now[1] >> 10, (long long)(st[0] + (int64_t)since) >> 10, since >> 10);
    galloc(t->d, 64 * KIB);
    CHECK(pa68_gc_due() && pa_gc_pending, "budget %zu KiB, live %zu KiB: no collection due at the allowance of %zu KiB", budget >> 10, live >> 10, want >> 10);
    gcollect(held, nh);
    CHECK(!pa68_gc_due(), "a collection did not end what was due");
    /* the allowance follows a new budget at once */
    if (budget != 0) { pa68_gc_domain_budget(t->d, budget / 2); pa68_gc_domain_stats(t->d, st); CHECK((size_t)st[2] == rule((size_t)st[0], budget / 2), "a halved budget: the allowance is %lld KiB", (long long)st[2] >> 10); }
    for (size_t k = 0; k < nh; k++) held[k] = NULL;
    gcollect(NULL, 0); free(held);
  }
  /* domain 1 is the heap's memory: what is taken there counts toward the heap's account and its allowance (16 MiB here) */
  gcollect(NULL, 0);
  int64_t h0[4], h1[4]; pa68_gc_stats(h0); size_t took = 0; int soon = 0;
  while (took + charged(64 * KIB) < 16 * MIB) { pa68_gc_alloc_in(1, 64 * KIB, 1, 0); took += charged(64 * KIB); soon |= pa68_gc_due() != 0; }
  pa68_gc_stats(h1);
  CHECK(!soon && (size_t)(h1[1] - h0[1]) == took, "domain 1: %zu KiB taken, the heap's account grew by %lld KiB, due early %d", took >> 10, (long long)(h1[1] - h0[1]) >> 10, soon);
  pa68_gc_alloc_in(1, 64 * KIB, 1, 0);
  CHECK(pa68_gc_due() && pa_gc_pending, "domain 1: 16 MiB taken and no collection due by the heap's allowance");
  gcollect(NULL, 0);
  /* the reserve: arenas of 1 MiB, the allowance far; the block that needs a second arena raises the request */
  tdom *r = library("a reserve's library", 1, 0, MIB, 1u << 30);
  void *keep[4] = { NULL }; int due_before = 0;
  for (int k = 0; k < 3; k++) { keep[k] = galloc(r->d, 200 * KIB); due_before |= pa68_gc_due() != 0; }   /* three granules of the first arena */
  CHECK(!due_before && r->maps == 1, "the first arena: due %d, %ld arenas mapped", due_before, r->maps);
  keep[3] = galloc(r->d, 300 * KIB);   /* two granules: the second arena */
  CHECK(r->maps == 2 && pa68_gc_due() && pa_gc_pending, "the second arena (%ld mapped): no collection due", r->maps);
  gcollect(keep, 4);
  CHECK(!pa68_gc_due(), "the reserve's collection did not end the request");
  pa68_gc_want();
  CHECK(pa68_gc_due() && pa_gc_pending, "a request: no collection due");
  gcollect(keep, 4);
  CHECK(!pa68_gc_due(), "a request's collection did not end it");
  memset(keep, 0, sizeof keep); gcollect(NULL, 0);
  printf("domain_test: the allowance: 12 budgets and lives against the rule; the reserve and a request end with a collection\n");
}

/* ---- 4. whole arenas given back ---- */
static int mapped_whole(tdom *t, const unsigned char *p, size_t n) {
  for (int i = 0; i < t->n; i++) if (p >= t->m[i].prog && p + n <= t->m[i].prog + t->m[i].bytes) return 1;
  return 0;
}
static void part_arenas(void) {
  tdom *t = library("an arenas' library", 1, 1, MIB, 0);
  static void *b[64]; int n = 0;
  for (n = 0; n < 60; n++) b[n] = galloc(t->d, 200 * KIB);   /* a granule each: 15 MiB, arenas of 1, 2, 4, 8, 16 MiB side by side */
  long arenas = t->n; unsigned char *first = t->m[0].prog;
  void *in_second = NULL; for (int k = 0; k < n; k++) if ((unsigned char *)b[k] >= t->m[1].prog && (unsigned char *)b[k] < t->m[1].prog + t->m[1].bytes) { in_second = b[k]; break; }
  CHECK(arenas >= 4 && in_second != NULL, "%ld arenas mapped for 60 granules, a block in the second: %p", arenas, in_second);
  memset(b, 0, sizeof b); b[0] = in_second;
  gcollect(b, 1);
  /* free runs side by side in two arenas: a block of two arenas' worth lies in one */
  void *big = galloc(t->d, 2 * MIB - 64);   /* (two arenas' free runs side by side, joined, would be the best fit) */
  CHECK(big != NULL && mapped_whole(t, (unsigned char *)big, pa68_gc_capacity(big) + 16), "a block of %zu bytes lies across two arenas", pa68_gc_capacity(big));
  b[1] = big;
  /* the arenas that lie free have had one idle collection: six more, and none goes; the next ones give them back */
  for (int k = 0; k < 6; k++) gcollect(b, 2);
  CHECK(t->unmaps == 0, "an arena was given back after %d idle collections: %ld", 7, t->unmaps);
  for (int k = 0; k < 3; k++) gcollect(b, 2);
  int first_kept = 0, second_kept = 0; for (int i = 0; i < t->n; i++) { first_kept |= t->m[i].prog == first; second_kept |= t->m[i].prog <= (unsigned char *)in_second && (unsigned char *)in_second < t->m[i].prog + t->m[i].bytes; }
  CHECK(t->unmaps >= 1 && first_kept && second_kept, "after nine collections: %ld arenas given back of %ld, the first kept %d, the one a block lies on kept %d", t->unmaps, arenas, first_kept, second_kept);
  long given = t->unmaps;
  b[0] = b[1] = NULL;
  for (int k = 0; k < 9; k++) gcollect(b, 0);
  first_kept = 0; for (int i = 0; i < t->n; i++) first_kept |= t->m[i].prog == first;
  CHECK(t->unmaps > given && first_kept, "nothing held: %ld arenas given back in all, the first kept %d", t->unmaps, first_kept);
  /* a library that refuses to take an arena back is asked once */
  tdom *u = library("a library that keeps its arenas", 1, 0, MIB, 0);
  for (n = 0; n < 20; n++) b[n] = galloc(u->d, 200 * KIB);
  u->refuse_unmap = 1; memset(b, 0, sizeof b);
  for (int k = 0; k < 9; k++) gcollect(NULL, 0);
  long asked = u->unmaps_refused;
  for (int k = 0; k < 9; k++) gcollect(NULL, 0);
  CHECK(asked >= 1 && u->unmaps_refused == asked && u->unmaps == 0, "a library that refuses: asked %ld times, then %ld, taken %ld", asked, u->unmaps_refused, u->unmaps);
  int64_t st[10]; pa68_gc_domain_stats(u->d, st);
  CHECK(st[9] >= asked, "the refusals are not counted: %lld", (long long)st[9]);
  printf("domain_test: arenas: %ld of %ld given back after the idle collections, the first and the one a block lies on kept; a refused one asked once (%ld)\n", t->unmaps, arenas, asked);
}

/* ---- 5. the list of what a collection frees in a library domain ---- */
static int cmpu(const void *a, const void *b) { uintptr_t x = *(const uintptr_t *)a, y = *(const uintptr_t *)b; return x < y ? -1 : x > y; }
static void part_freed(void) {
  drain = 0;
  tdom *t = library("a freeing library", 1, 0, 4 * MIB, 0);
  enum { N = 103 }; static uintptr_t mine[N][2], got[N + 8][2];
  gcollect(NULL, 0); while (pa68_gc_take_freed(t->d, &got[0][0], N + 8) > 0) {}
  for (int k = 0; k < N; k++) { size_t sz = k < 100 ? 1000 : 100000 * (size_t)k; void *p = galloc(t->d, sz); mine[k][0] = (uintptr_t)p; mine[k][1] = pa68_gc_capacity(p); }
  gcollect(NULL, 0);
  size_t n = pa68_gc_take_freed(t->d, &got[0][0], N + 8);
  qsort(mine, N, sizeof mine[0], cmpu); qsort(got, n, sizeof got[0], cmpu);
  int same_list = n == N; for (size_t k = 0; same_list && k < n; k++) same_list = got[k][0] == mine[k][0] && got[k][1] == mine[k][1];
  CHECK(same_list && !pa68_gc_freed_overflowed(t->d), "%zu blocks listed as freed, %d were (the same: %d)", n, N, same_list);
  static uintptr_t many[70000], again[5000], listed[65536 + 8];
  for (int k = 0; k < 70000; k++) many[k] = (uintptr_t)galloc(t->d, 16);
  gcollect(NULL, 0);
  for (int k = 0; k < 5000; k++) again[k] = (uintptr_t)galloc(t->d, 16);   /* before the list is taken */
  size_t total = 0; uintptr_t buf[512][2]; size_t m;
  while ((m = pa68_gc_take_freed(t->d, &buf[0][0], 512)) > 0) { for (size_t k = 0; k < m && total + k < 65536 + 8; k++) listed[total + k] = buf[k][0]; total += m; }
  CHECK(total == 65536 && pa68_gc_freed_overflowed(t->d) && !pa68_gc_freed_overflowed(t->d), "70 000 blocks freed: %zu listed, the mark %s", total, "missing or kept");
  qsort(many, 70000, sizeof many[0], cmpu); qsort(listed, total < 65536 + 8 ? total : 65536 + 8, sizeof listed[0], cmpu);
  size_t at_listed = 0, at_unlisted = 0;
  for (int k = 0; k < 5000; k++) {
    int l = bsearch(&again[k], listed, total < 65536 + 8 ? total : 65536 + 8, sizeof listed[0], cmpu) != NULL, f = bsearch(&again[k], many, 70000, sizeof many[0], cmpu) != NULL;
    at_listed += l; at_unlisted += f && !l;
  }
  CHECK(at_listed == 0 && at_unlisted == 70000 - 65536, "the blocks beyond the list: %zu of 5000 new blocks at a listed place, %zu at an unlisted one (%d are free at once)", at_listed, at_unlisted, 70000 - 65536);
  printf("domain_test: the list of what is freed: %d blocks exactly; of 70 000, 65 536 and the mark, the rest free at once\n", N);
  drain = 1; gcollect(NULL, 0);
}

/* ---- 6. a library that refuses its memory ---- */
static void part_refused(void) {
  tdom *t = library("a refusing library", 1, 0, MIB, 0);
  void *a = galloc(t->d, 200 * KIB), *b = galloc(t->d, 200 * KIB), *c = galloc(t->d, 200 * KIB);
  t->refuse_from = t->maps + 1;
  void *d = galloc(t->d, 600 * KIB), *e = galloc(t->d, 5 * MIB);
  /* the granule left of the first arena is a free run now: one block of a granule lies there, a second has no place */
  void *f = galloc(t->d, 200 * KIB), *f2 = galloc(t->d, 200 * KIB);
  CHECK(a && b && c && d == NULL && e == NULL && f != NULL && f2 == NULL, "refused: %p %p; the granule left: %p, and then %p", d, e, f, f2);
  void *roots[4] = { a, b, c, f }; gcollect(roots, 4);
  t->refuse_from = 0;
  void *g = galloc(t->d, 600 * KIB), *h = galloc(t->d, 5 * MIB);
  CHECK(g != NULL && h != NULL && pa68_gc_domain_of(h) == t->d, "given again: %p %p", g, h);
  int64_t st[10]; pa68_gc_domain_stats(t->d, st);
  CHECK(st[9] >= 2, "the refusals are counted: %lld", (long long)st[9]);
  memset(roots, 0, sizeof roots); gcollect(NULL, 0);
  printf("domain_test: a library that refuses: the allocations yield null, and the domain goes on (%lld refusals)\n", (long long)st[9]);
}

/* ---- 7. eight threads ---- */
enum { THREADS = 8, ROUNDS = 24 };
static pthread_barrier_t at_work, at_rest;
static model tms[THREADS * 3];
static void *worker(void *arg) {
  model *m = (model *)arg;
  pa68_gc_thread_known();   /* (X229) it stops at the barrier while the main thread collects */
  static const size_t targets[] = { 12 * MIB, 300 * KIB, 6 * MIB, 0 };
  for (int r = 0; r < ROUNDS; r++) {
    pthread_barrier_wait(&at_work);
    for (int s = 0; s < 200; s++) for (int j = 0; j < 3; j++) {
      model *x = &m[j];
      take(x, a_size(&x->g, 3 * MIB), 0);
      while (x->bytes > targets[(r / 3) % 4] && x->n > 0) drop(x, below(&x->g, x->n));
      if ((next(&x->g) & 3) == 0 && x->n > 0) drop(x, below(&x->g, x->n));
    }
    pthread_barrier_wait(&at_rest);
  }
  pthread_barrier_wait(&at_work);
  return NULL;
}
static void part_threads(void) {
  tdom *t = library("the threads' library", 1, 0, 4 * MIB, 0);
  static char names[THREADS * 3][40];
  memset(tms, 0, sizeof tms);
  for (int i = 0; i < THREADS * 3; i++) {
    tms[i].d = i % 3 == 0 ? 0 : i % 3 == 1 ? 1 : t->d;
    snprintf(names[i], sizeof names[i], "thread %d in domain %d", i / 3 + 1, (int)tms[i].d); tms[i].who = names[i];
    tms[i].g.s = 0x243f6a8885a308d3ull * (uint64_t)(i + 1) + 1;
  }
  pthread_t th[THREADS];
  pthread_barrier_init(&at_work, NULL, THREADS + 1); pthread_barrier_init(&at_rest, NULL, THREADS + 1);
  pa68_gc_multi();
  for (int i = 0; i < THREADS; i++) pthread_create(&th[i], NULL, worker, &tms[3 * i]);
  for (int r = 0; r < ROUNDS; r++) {
    pthread_barrier_wait(&at_work); pthread_barrier_wait(&at_rest);
    mcollect(tms, THREADS * 3, 0);
    int64_t st[10]; size_t lib = 0; for (int i = 2; i < THREADS * 3; i += 3) lib += tms[i].bytes;
    pa68_gc_domain_stats(t->d, st);
    CHECK((size_t)st[0] == lib, "the threads' library holds %lld after a collection, its models %zu", (long long)st[0], lib);
  }
  pthread_barrier_wait(&at_work);
  for (int i = 0; i < THREADS; i++) pthread_join(th[i], NULL);
  printf("domain_test: eight threads in three domains, %d rounds\n", ROUNDS);
}

/* ---- 8. what a collection frees is filled (PA68_GC=poison) ---- */
static void part_poison(void) {
  tdom *t = library("a poisoned library", 1, 0, MIB, 0);
  unsigned char *a = (unsigned char *)galloc(t->d, 1000), *b = (unsigned char *)galloc(t->d, 100000), *v = (unsigned char *)pa68_gc_alloc_in(1, 1000, 1, 0);
  size_t ca = pa68_gc_capacity(a), cb = pa68_gc_capacity(b), cv = pa68_gc_capacity(v), wrong = 0;
  memset(a, 0x11, ca); memset(b, 0x22, cb); memset(v, 0x33, cv);
  long fills = t->fills;
  gcollect(NULL, 0);
  for (size_t k = 0; k < ca; k++) wrong += a[k] != 0xa5;
  for (size_t k = 0; k < cb; k++) wrong += b[k] != 0xa5;
  for (size_t k = 0; k < cv; k++) wrong += v[k] != 0xa5;
  CHECK(wrong == 0 && t->fills >= fills + 2, "a collection that fills what it frees left %zu of %zu bytes as they were (%ld fills)", wrong, ca + cb + cv, t->fills - fills);
  printf("domain_test: a collection filled the %zu bytes it freed in a library (through its fill) and in domain 1\n", ca + cb + cv);
}

/* ---- 10. sizes asked of a library that refuses large arenas (F1), and the largest arena (F9) ---- */
static void halving_in(tdom *t) {
  t->refuse_over = 400 * KIB;   /* after the first arena, nothing larger than 400 KiB (a device nearly full) */
  void *b[8]; int n; long bad = 0;
  for (n = 0; n < 8; n++) { b[n] = galloc(t->d, 200 * KIB); if (!b[n]) break; }
  for (int i = 0; i < n; i++) bad += first_nonzero(b[i], 200 * KIB) != 200 * KIB || !mapped_whole(t, (unsigned char *)b[i] - 16, pa68_gc_capacity(b[i]) + 16);
  CHECK(n == 8 && t->odd == 0 && bad == 0, "%s: %d blocks of 200 KiB, %ld sizes asked that are no multiple of a granule, %ld blocks not zero or not in one mapping", t->name, n, t->odd, bad);
  gcollect(b, (size_t)n);   /* (with PA68_GC=poison the collector audits its account here) */
  memset(b, 0, sizeof b);
  for (int k = 0; k < 10; k++) gcollect(NULL, 0);
}
static void part_halving(void) {
  halving_in(library("a library that refuses large arenas", 1, 1, 768 * KIB, 0));
  halving_in(library("a library that refuses large arenas, not zero", 0, 1, 768 * KIB, 0));
  tdom *w = library("a library of arenas that double", 1, 0, 768 * KIB, 0);
  int k = 0; while (w->maps < 14 && k < 4000) { galloc(w->d, 4 * MIB - 4096 - 16); k++; }
  CHECK(w->maps >= 14 && w->largest <= ((size_t)1 << 30), "%s: %ld arenas for %d blocks, the largest of %zu MiB", w->name, w->maps, k, w->largest >> 20);
  gcollect(NULL, 0);
  printf("domain_test: halving: every size asked of a library that refuses is a granule's multiple; arenas from 768 KiB double to %zu MiB at the most\n", w->largest >> 20);
}

/* ---- 11. an arena given the pattern and refused back (F2) ---- */
static void part_refused_arena(void) {
  tdom *t = library("a library that keeps an arena", 1, 0, MIB, 0);
  void *a[4], *b[7]; for (int i = 0; i < 4; i++) a[i] = galloc(t->d, 200 * KIB);   /* the first arena (1 MiB), full */
  for (int i = 0; i < 7; i++) b[i] = galloc(t->d, 200 * KIB);   /* the second (2 MiB): seven granules */
  void *c = galloc(t->d, 400 * KIB);   /* two granules: the second's last granule (never used) goes to the runs; a third arena */
  CHECK(t->maps == 3, "%s: %ld arenas, three were meant", t->name, t->maps);
  memset(b, 0, sizeof b); (void)b;
  void *roots[5] = { a[0], a[1], a[2], a[3], c };
  t->refuse_unmap = 1;
  for (int k = 0; k < 10; k++) gcollect(roots, 5);   /* the second arena lies free: after eight, offered back (filled first with PA68_GC=poison) and refused */
  long bad = 0; void *got[8];
  for (int i = 0; i < 8; i++) { got[i] = galloc(t->d, 200 * KIB); bad += got[i] == NULL || first_nonzero(got[i], 200 * KIB) != 200 * KIB; }
  CHECK(t->unmaps_refused >= 1 && bad == 0, "%s: %ld refusals, %ld of 8 blocks taken afterwards not zero", t->name, t->unmaps_refused, bad);
  void *r2[13]; for (int i = 0; i < 4; i++) r2[i] = a[i]; r2[4] = c; for (int i = 0; i < 8; i++) r2[5 + i] = got[i];
  gcollect(r2, 13);
  t->refuse_unmap = 0; gcollect(NULL, 0);
  printf("domain_test: an arena refused back%s: the blocks taken there afterwards are zero\n", poisoned ? " after the pattern" : "");
}

/* ---- 12. what the list names is put to no other use until it is taken (F3) ---- */
static void part_listed(void) {
  drain = 0;
  tdom *t = library("a library whose freed blocks are listed", 1, 0, MIB, 0);
  uintptr_t out[64][2];
  /* a block of its own: listed; until its entry is taken its mapping stays the domain's and no block lies there */
  unsigned char *a = (unsigned char *)galloc(t->d, 5 * MIB); long unmaps = t->unmaps;
  gcollect(NULL, 0);
  unsigned char *b = (unsigned char *)galloc(t->d, 5 * MIB); memset(b, 0x42, 5 * MIB);
  size_t n = pa68_gc_take_freed(t->d, &out[0][0], 64);
  int named = n == 1 && out[0][0] == (uintptr_t)a, used = 0; for (size_t k = 0; k < n; k++) used += pa68_gc_in_use((void *)out[k][0]) != 0;
  CHECK(named && used == 0 && b != a && t->unmaps == unmaps && mapped_whole(t, a, 5 * MIB), "a block of its own listed: %zu entries, it named %d, %d in use, the next block at its place %d, its mapping given back %d",
        n, named, used, b == a, t->unmaps != unmaps);
  void *r[2] = { b, NULL }; gcollect(r, 1);
  unsigned char *a1 = (unsigned char *)galloc(t->d, 5 * MIB);   /* (V9e: the mapping is kept) */
  CHECK(a1 == a && first_nonzero(a1, 5 * MIB) == 5 * MIB, "a block of its own whose entry was taken: the next one is not put there after the next collection (or not cleared)");
  a1 = NULL; (void)a1; gcollect(r, 1); pa68_gc_take_freed(t->d, &out[0][0], 64); gcollect(r, 1);
  /* a block of a class: the next block of its size is another one until its entry is taken, then that one */
  unsigned char *c = (unsigned char *)galloc(t->d, 1000); (void)c; gcollect(r, 1);
  unsigned char *c2 = (unsigned char *)galloc(t->d, 1000); memset(c2, 0x55, 1000);
  n = pa68_gc_take_freed(t->d, &out[0][0], 64);
  CHECK(n == 1 && out[0][0] == (uintptr_t)c && c2 != c && !pa68_gc_in_use(c), "a block of a class listed: %zu entries, the next block of its size at its place %d", n, c2 == c);
  unsigned char *c3 = (unsigned char *)galloc(t->d, 1000);
  CHECK(c3 == c && first_nonzero(c3, 1000) == 1000, "a block of a class whose entry was taken is not taken again (or not cleared)");
  /* the layer had its chance: what it has not taken by the next collection the collector takes (with the mark), and
     the memory comes back: the blocks are taken again, an arena of them goes back after its idle collections */
  unsigned char *g[12]; for (int i = 0; i < 12; i++) g[i] = (unsigned char *)galloc(t->d, 200 * KIB);
  void *r3[3] = { b, c2, c3 };
  gcollect(r3, 3);   /* the twelve are listed */
  long u0 = t->unmaps;
  gcollect(r3, 3);   /* not taken: the collector takes them */
  size_t left = pa68_gc_take_freed(t->d, &out[0][0], 64); int mark = pa68_gc_freed_overflowed(t->d);
  unsigned char *h = (unsigned char *)galloc(t->d, 200 * KIB); int at_one = 0; for (int i = 0; i < 12; i++) at_one |= h == g[i];
  CHECK(left == 0 && mark && at_one && first_nonzero(h, 200 * KIB) == 200 * KIB, "entries not taken by the next collection: %zu left, the mark %d, a new block at one of their places %d", left, mark, at_one);
  h = NULL; (void)h;
  for (int k = 0; k < 9; k++) gcollect(r3, 3);
  CHECK(t->unmaps > u0, "an arena of blocks whose entries were never taken: not given back after nine idle collections");
  /* a block of its own whose entry is never taken: its mapping is free at the next collection */
  unsigned char *a2 = (unsigned char *)galloc(t->d, 5 * MIB); long m1 = t->maps;
  gcollect(r3, 3); gcollect(r3, 3); int marked = pa68_gc_freed_overflowed(t->d);
  unsigned char *a3 = (unsigned char *)galloc(t->d, 5 * MIB);
  CHECK(a3 == a2 && t->maps == m1 && marked, "a block of its own whose entry is never taken: the next one at its place %d, %ld mappings made, the mark %d", a3 == a2, t->maps - m1, marked);
  drain = 1; memset(r3, 0, sizeof r3); gcollect(NULL, 0);
  printf("domain_test: listed blocks are put to no other use until the list is taken, and the next collection takes what the layer left\n");
}

/* ---- 13. a new budget, the allowance and the poll's flag (F4) ---- */
static void part_budget(void) {
  tdom *t = library("a budget's library", 1, 0, 32 * MIB, 64 * MIB);
  gcollect(NULL, 0);
  void *b[10]; for (int i = 0; i < 10; i++) b[i] = galloc(t->d, MIB - 16 - 4096 + 1);   /* 10 MiB; the allowance is 16 MiB */
  int quiet = !pa68_gc_due() && !pa_gc_pending;
  pa68_gc_domain_budget(t->d, 8 * MIB);   /* its allowance is 2 MiB: due at once */
  int lower = pa68_gc_due() && pa_gc_pending;
  pa68_gc_domain_budget(t->d, (size_t)1 << 30);   /* a higher one: the collection stays due, the flag stays up */
  int higher = pa68_gc_due() && pa_gc_pending;
  gcollect(b, 10);
  int64_t st[10]; pa68_gc_domain_stats(t->d, st);
  int after = (size_t)st[2] == rule((size_t)st[0], (size_t)1 << 30) && !pa68_gc_due() && !pa_gc_pending;
  CHECK(quiet && lower && higher && after, "a budget: before %d, lower %d, then higher %d, after the collection %d (allowance %lld KiB)", quiet, lower, higher, after, (long long)st[2] >> 10);
  memset(b, 0, sizeof b); gcollect(NULL, 0);
  pa68_gc_domain_budget(t->d, 8 * MIB); gcollect(NULL, 0);   /* allowance 2 MiB */
  for (int i = 0; i < 3; i++) b[i] = galloc(t->d, MIB - 16 - 4096 + 1);
  int due = pa68_gc_due() && pa_gc_pending;
  pa68_gc_domain_budget(t->d, 64 * MIB);
  int agree = pa68_gc_due() == (pa_gc_pending != 0);
  CHECK(due && agree, "past a low budget's allowance: due %d; a higher budget then: flag %d and due %d", due, pa_gc_pending, pa68_gc_due());
  memset(b, 0, sizeof b); gcollect(NULL, 0);
  printf("domain_test: a lower budget makes a collection due at once, a higher one leaves the flag and pa68_gc_due agreeing\n");
}

/* ---- 14. mappings of their own that the library refuses back (F5) ---- */
static void part_kept_maps(void) {
  tdom *t = library("a library that keeps its mappings", 1, 0, MIB, 0); t->refuse_unmap = 1;
  long bad = 0;
  for (int r = 0; r < 10; r++) { unsigned char *p = (unsigned char *)galloc(t->d, 5 * MIB); bad += p == NULL || first_nonzero(p, 5 * MIB) != 5 * MIB; if (p) memset(p, 1, 5 * MIB); gcollect(NULL, 0); }
  unsigned char *q = (unsigned char *)galloc(t->d, 4 * MIB + 100 * KIB);   /* a smaller block of its own takes the kept mapping */
  bad += q == NULL || first_nonzero(q, 4 * MIB + 100 * KIB) != 4 * MIB + 100 * KIB;
  int64_t st[10]; pa68_gc_domain_stats(t->d, st);
  /* (two mappings: a block whose entry is taken goes at the next collection, so the block of the next round has a mapping of its own) */
  CHECK(bad == 0 && t->mapped <= 11 * MIB && (size_t)st[5] == t->mapped, "%s: %ld blocks not zero; the library has %zu KiB mapped, the account says %lld KiB", t->name, bad, t->mapped >> 10, (long long)st[5] >> 10);
  void *r[1] = { q }; gcollect(r, 1); q = NULL; gcollect(NULL, 0);
  t->refuse_unmap = 0;
  printf("domain_test: mappings refused back are taken again: eleven blocks of their own in %zu KiB\n", t->mapped >> 10);
}

/* ---- 20. (V9e) the mapping of a freed block of its own stays for the next ---- */
static void part_mappings(void) {
  tdom *t = library("a library whose mappings are kept", 1, 0, MIB, 0); int64_t st[10]; int32_t used;
  galloc(t->d, 1000); gcollect(NULL, 0);
  /* made and dropped one after another, a collection whenever one is due: a few mappings for all, none given back */
  long collections = 0, bad = 0, lay = 0;
  for (int i = 0; i < 200; i++) {
    int32_t will = 9; const void *at = pa68_gc_next_lying(t->d, 5 * MIB, &will);
    unsigned char *p = (unsigned char *)glying(t->d, 5 * MIB, i & 1, &used); bad += p == NULL || (at != NULL && (at != p || will != 1)) || (at == NULL && used);
    if (p && !(i & 1)) bad += first_nonzero(p, 5 * MIB) != 5 * MIB;
    if (p) { lay += used; memset(p, 0x30 + i % 50, 5 * MIB); }
    if (pa68_gc_due()) { void *r[1] = { p }; gcollect(r, 1); collections++; }
  }
  CHECK(bad == 0 && t->maps <= 12 && t->unmaps == 0 && lay >= 190 && collections < 120, "%s: 200 blocks one after another: %ld wrong, %ld mappings, %ld given back, %ld blocks on a used one, %ld collections",
        t->name, bad, t->maps, t->unmaps, lay, collections);
  long most = t->maps;
  /* a longer block has a mapping of its own; a much shorter one does not take it */
  gcollect(NULL, 0); gcollect(NULL, 0);
  unsigned char *l = (unsigned char *)galloc(t->d, 14 * MIB); CHECK(t->maps == most + 1, "a longer block: %ld mappings made", t->maps - most);
  if (l) l[14 * MIB - 1] = 1;
  gcollect(NULL, 0); gcollect(NULL, 0);
  void *held[16]; int n = 0; long before = t->maps;
  for (; n < 16; n++) { held[n] = galloc(t->d, 5 * MIB); if (held[n] == (void *)l) break; if (t->maps > before + 1) { n++; break; } }
  int took = 0; for (int i = 0; i < n; i++) took |= held[i] == (void *)l;
  CHECK(!took && t->maps > before, "a block of 5 MiB lies on a mapping of 14 MiB (%d), %ld mappings made", took, t->maps - before);
  /* idle: after eight collections in which nobody took them they go back, and the account says what is mapped */
  memset(held, 0, sizeof held); gcollect(NULL, 0); gcollect(NULL, 0); pa68_gc_domain_stats(t->d, st);
  CHECK((size_t)st[5] == t->mapped && t->mapped <= 36 * MIB, "what is kept free: %zu KiB mapped, the account says %lld (the allowance is 16 MiB)", t->mapped >> 10, (long long)st[5] >> 10);
  size_t kept = t->mapped;
  for (int k = 0; k < 5; k++) gcollect(NULL, 0);
  CHECK(t->mapped == kept && kept > 4 * MIB, "after a few collections: %zu KiB mapped, %zu before", t->mapped >> 10, kept >> 10);
  for (int k = 0; k < 4; k++) gcollect(NULL, 0);
  pa68_gc_domain_stats(t->d, st);
  CHECK(t->mapped < 4 * MIB && (size_t)st[5] == t->mapped, "after nine idle collections: %zu KiB mapped, the account says %lld", t->mapped >> 10, (long long)st[5] >> 10);
  /* a library that has no more to give: the free mappings go back, and it is asked once more */
  for (int k = 0; k < 2; k++) {
    tdom *u = library(k ? "a library that is full, an arena asked" : "a library that is full, a longer block asked", 1, 0, MIB, 0);
    u->most = 12 * MIB; galloc(u->d, 1000); void *a = galloc(u->d, 5 * MIB), *b = galloc(u->d, 5 * MIB); CHECK(a && b, "%s: two blocks", u->name);
    void *none = galloc(u->d, 5 * MIB); CHECK(none == NULL, "%s: a third block beyond its memory", u->name);
    gcollect(NULL, 0); gcollect(NULL, 0); CHECK(u->unmaps == 0, "%s: %ld mappings given back before they are wanted", u->name, u->unmaps);
    if (k == 0) { void *c = galloc(u->d, 11 * MIB - 100); CHECK(c != NULL && u->unmaps == 2, "%s: %p, %ld mappings given back", u->name, c, u->unmaps); }
    else { int got = 0; for (int i = 0; i < 20; i++) got += galloc(u->d, 200 * KIB) != NULL; CHECK(got == 20 && u->unmaps > 0, "%s: %d of 20 blocks, %ld mappings given back", u->name, got, u->unmaps); }
  }
  gcollect(NULL, 0);
  printf("domain_test: kept mappings: 200 blocks of their own in %ld mappings with %ld collections; idle ones and what a full library lacks go back\n", most, collections);
}

/* ---- 15. a block of its own is a mapping, and raises the reserve (F6) ---- */
static void part_reserve_own(void) {
  gcollect(NULL, 0);
  tdom *t = library("a reserve's library, blocks of their own", 1, 0, MIB, (size_t)1 << 30);
  void *a = galloc(t->d, 5 * MIB);
  int first = !pa68_gc_due() && !pa_gc_pending;
  void *b = galloc(t->d, 5 * MIB);
  int second = pa68_gc_due() && pa_gc_pending;
  void *r[3] = { a, b, NULL }; gcollect(r, 2);
  int ended = !pa68_gc_due();
  r[2] = galloc(t->d, 1000);   /* the first arena, after two mappings */
  int arena = pa68_gc_due() && pa_gc_pending;
  CHECK(first && second && ended && arena, "the reserve: the first mapping quiet %d, the second raises it %d, ended %d, an arena after them %d", first, second, ended, arena);
  gcollect(r, 3); memset(r, 0, sizeof r); gcollect(NULL, 0);
  printf("domain_test: a mapping beyond the domain's first raises the reserve, a block of its own as an arena\n");
}

/* ---- 16. domain 1's account (F7) ---- */
static void part_dom1(void) {
  void *held[12]; for (int i = 0; i < 12; i++) held[i] = pa68_gc_alloc(MIB, 1, 0);   /* 12 MiB live in the heap: its allowance is above the least */
  gcollect(held, 12);
  for (int i = 0; i < 100; i++) pa68_gc_alloc_in(1, 10000, 1, 0);
  int64_t st[10], h[10]; pa68_gc_domain_stats(1, st); pa68_gc_domain_stats(0, h);
  CHECK((size_t)st[1] == 100 * charged(10000) && st[2] == h[2] && (size_t)h[2] > 16 * MIB, "domain 1: %lld allocated since the collection (%zu were), its allowance %lld, the heap's %lld", (long long)st[1], 100 * charged(10000), (long long)st[2], (long long)h[2]);
  memset(held, 0, sizeof held); gcollect(NULL, 0);
  pa68_gc_domain_stats(1, st);
  CHECK(st[1] == 0, "domain 1: the collection did not start its account again (%lld)", (long long)st[1]);
  printf("domain_test: domain 1 counts what it took since a collection, and its allowance is the heap's\n");
}

/* ---- 17. a library whose entry calls the collector (F8) ---- */
static void *map_and_ask(void *ctx, size_t bytes) { pa68_gc_want(); return t_map(ctx, bytes); }
static void part_reentry(void) {
  int fd[2]; if (pipe(fd) != 0) { perror("pipe"); exit(2); }
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) {
    dup2(fd[1], 2); close(fd[0]);
    static pa_gc_domain_ops ops; ops = t_ops; ops.map = map_and_ask;
    tdom *t = (tdom *)calloc(1, sizeof(tdom)); t->name = "a library that asks inside map"; t->zero = 1; all_tdoms[n_tdoms++] = t;
    t->d = pa68_gc_domain_new(&ops, t, MIB, 1, 0);
    pa68_gc_alloc_in(t->d, 1000, 1, 0);
    _exit(0);
  }
  close(fd[1]);
  char buf[4096]; size_t got = 0; ssize_t r;
  while (got < sizeof buf - 1 && (r = read(fd[0], buf + got, sizeof buf - 1 - got)) > 0) got += (size_t)r;
  buf[got] = 0; close(fd[0]);
  int status = 0; waitpid(pid, &status, 0);
  CHECK(WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT && strstr(buf, "called the collector (pa68_gc_want)") != NULL, "a library that asks inside map: the child ended with %#x and said: %s", status, buf);
  printf("domain_test: a library's entry that calls the collector ends the program with the reason\n");
}

/* ---- 18. the causes in the report (F10), in a child with PA68_GC=verbose ---- */
static int verbose_child(void) {
  tdom *t = library("a reported library", 1, 0, MIB, 0);
  galloc(t->d, 1000); pa68_gc_alloc_in(1, 1000, 1, 0);
  gcollect(NULL, 0);   /* nothing is due: a collection that was requested */
  pa68_gc_report();
  return 0;
}
static void part_verbose(const char *self) {
  int fd[2]; if (pipe(fd) != 0) { perror("pipe"); exit(2); }
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) {
    dup2(fd[1], 2); close(fd[0]); close(fd[1]);
    setenv("PA68_GC", "verbose", 1);
    execl(self, self, "verbose", (char *)NULL);
    _exit(127);
  }
  close(fd[1]);
  static char buf[65536]; size_t got = 0; ssize_t r;
  while (got < sizeof buf - 1 && (r = read(fd[0], buf + got, sizeof buf - 1 - got)) > 0) got += (size_t)r;
  buf[got] = 0; close(fd[0]);
  int status = 0; waitpid(pid, &status, 0);
  CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0 && strstr(buf, "(cause: requested)") && strstr(buf, "(the heap's)") && strstr(buf, "collections requested"),
        "the report of a requested collection (status %#x): %.600s", status, buf);
  printf("domain_test: a collection that nothing in the collector called for is reported as requested\n");
}

int main(int argc, char **argv) {
  struct sigaction sa; memset(&sa, 0, sizeof sa); sa.sa_sigaction = on_segv; sa.sa_flags = SA_SIGINFO; sigemptyset(&sa.sa_mask); sigaction(SIGSEGV, &sa, NULL);
  pa68_gc_init();
  const char *mode = getenv("PA68_GC"); poisoned = mode != NULL && strstr(mode, "poison") != NULL;
  if (argc == 2 && strcmp(argv[1], "stress") == 0) {
    tdom *t = library("a stressed library", 1, 0, MIB, 0); int missing = 0;
    for (int k = 0; k < 200; k++) { void *p = galloc(t->d, 100 + 1000 * (size_t)k); missing += !pa68_gc_due() || !pa_gc_pending; void *r[1] = { p }; gcollect(r, 1); missing += pa68_gc_due() != 0; }
    CHECK(missing == 0, "stress mode: %d allocations in a library domain after which no collection was due, or a collection that did not end it", missing);
    CHECK(touches == 0, "the collector touched a library domain's memory itself %ld times (the first at %p)", touches, first_touch);
    printf(failures ? "domain_test stress: %d FAILURES\n" : "domain_test stress ok\n", failures);
    return failures != 0;
  }
  if (argc == 2 && strcmp(argv[1], "verbose") == 0) return verbose_child();
  if (argc == 2 && strcmp(argv[1], "review") == 0) {   /* what the review of X172a found: a process of its own (a process has 30 library domains) */
    part_guard();
    part_halving();
    part_refused_arena();
    part_listed();
    part_budget();
    part_kept_maps();
    part_mappings();
    part_reserve_own();
    part_dom1();
    CHECK(touches == 0, "the collector touched a library domain's memory itself %ld times (the first at %p)", touches, first_touch);
    part_reentry();
    part_verbose("/proc/self/exe");
    printf(failures ? "domain_test review: %d FAILURES\n" : "domain_test review ok\n", failures);
    return failures != 0;
  }
  part_guard();
  if (poisoned) part_poison();
  part_zero();
  part_lying();
  part_model();
  part_allowance();
  part_arenas();
  part_freed();
  part_refused();
  CHECK(touches == 0, "the collector touched a library domain's memory itself %ld times (the first at %p)", touches, first_touch);
  part_threads();
  if (failures != 0) { printf("domain_test: %d FAILURES\n", failures); return 1; }
  printf("domain_test ok\n");
  return 0;
}
