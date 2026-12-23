/* fresh_test.c - where the collector's memory comes from (rt/sys/src/gc.rs, X97; doc/native/heap.md, "Where the heap's
   memory comes from").  The contract towards everything above the collector: every byte of a new block, as far as
   it was asked for, is zero when the block is handed out, whatever the block's memory was before (zero pages of
   the system that nobody has touched, a block that a collection freed, the granules of a span or of a large
   block that a collection gave up, memory given back to the system and taken again, a block of a thread's
   cache); and a block that is in use keeps what was written into it.  No output of a program shows which of
   these ways a block came, so they are driven here, against the system layer alone:

   1. what nobody has touched is not touched, and what will be read is written to first: the page faults of the
      first block of every size class and of large blocks of plain values of which a byte or two are written
      (before X97 every span and every such row was cleared by hand when it was taken: 64 and 257 page faults);
      of blocks of a class and of rows of words, which are touched when they are handed out, as far as they
      were asked for, so that a program or a collection that reads them before anything is written to them
      meets no page twice (a page of zero from the system that is read first costs two faults); and of a
      collection that finds a block in use on every span (it looks at the blocks that have been handed out,
      not at the others); the arenas ask the system for no huge pages, a block mapped by itself for huge ones;
   2. a model: blocks of every class, of sizes at the classes' edges, large ones and ones mapped by themselves are
      taken, checked for zero, filled to their capacity with a pattern of no zero byte, dropped at random and
      collected, while the heap grows to 200 MiB and falls to nearly nothing several times, so that spans are
      given up and their granules taken again by other classes and by large blocks, and memory is given back to
      the system and taken again; the blocks in use are compared with their patterns after every collection, what
      was dropped is free then, the heap's account is what the model holds, and words that point at blocks freed
      long ago are among the roots (a program's stacks hold such words);
   3. what is kept and what is given back: 256 MiB that a collection frees at once are kept at first (what a
      program took before a collection it may take again before the next), given back at the next collection
      but for twice the allowance, the rest half by half once nobody has taken it for the time of eight
      collections, and the pages go (the resident set);
   4. the same model in eight threads with caches of their own, collected while they stand at a barrier; the
      heap's account before a collection is what the threads took, and no more beyond it than what their caches
      have paid for in advance;
   5. (`fresh_test rule`, a process of its own) the rule of giving back, step by step against the rule written a
      second time here: what the program took before a collection, twice of what it is to take, half of what
      nobody took for the time of eight collections, nothing below 4 MiB, the times lowered by what was given.
   6. what the system does not take back stays a used granule (the first review of X97): with every call refused
      (this file has the `madvise` the collector calls: a sandbox refuses it so), and with pages locked in rows
      (mlock, as foreign code may; where the system allows no lock, played by that `madvise`: what lies before
      the page goes, the call fails), rows are filled, dropped and given back, and the rows handed out where
      they lay are zero; nothing counts as given back that was refused, a refused granule is not asked for
      again while it lies free, and around a locked page everything but its granule goes.
   7. (`fresh_test pieces`, a process of its own) free storage in pieces, against the same second rule: a used
      run is taken before a run of zero pages that fits better; fresh memory and zero pages taken while used
      granules lie free are answered by giving back as much, 4 MiB at a time; and a collection gives back
      runs of single granules that hold no whole 2 MiB at a multiple of 2 MiB, rounded up to a granule.
   8. with PA68_GC=poison in the environment (or as `fresh_test poisoned`, for a build that always fills): what a
      collection frees is filled, a block of a class and a large one, every byte of each; and what is given back
      is filled before the system is asked (with every call refused, the rows show it from their first byte on).

   Run by `make check-native`, as it is, as `fresh_test rule`, as `fresh_test pieces` and with PA68_GC=poison (a
   collection fills what it frees and what it gives back, and compares its account of the free memory with
   the span map: the model's blocks are filled anyway, the mode's own writes must stay inside what they
   fill).  The figures of the faults are bounds with room; the build before X97 took 1408 for part 1's
   classes and 2056 for its rows. */
#define _GNU_SOURCE
#include <errno.h>
#include <math.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <unistd.h>
extern void *pa68_gc_alloc(size_t size, uintptr_t layout, size_t count);
extern void pa68_gc_init(void), pa68_gc_begin(void), pa68_gc_end(void), pa68_gc_multi(void);
extern void pa68_gc_thread_known(void);   /* (X229) a thread that allocates says that it takes part in the collections */
extern void pa68_gc_mark_words(const void *p, size_t n);
extern int32_t pa68_gc_in_use(const void *p);
extern size_t pa68_gc_capacity(const void *p);
extern void pa68_gc_memory(int64_t *out), pa68_gc_stats(int64_t *out);

static int failures = 0;
#define CHECK(c, ...) do { if (!(c)) { if (failures < 20) { printf("fresh_test: FAIL (line %d) ", __LINE__); printf(__VA_ARGS__); printf("\n"); } failures++; } } while (0)

static long faults(void) { struct rusage r; getrusage(RUSAGE_SELF, &r); return r.ru_minflt + r.ru_majflt; }
static long resident_kib(void) {
  long pages = 0, res = 0; FILE *f = fopen("/proc/self/statm", "r");
  if (f == NULL || fscanf(f, "%ld %ld", &pages, &res) != 2) res = -1;
  if (f != NULL) fclose(f);
  return res < 0 ? -1 : res * (sysconf(_SC_PAGESIZE) / 1024);
}

/* ---- the `madvise` the collector calls: this one, found before the C library's.  It passes the call on to the
   system, counts the calls that give pages back, and can refuse them: all of them, as a sandbox does, or as the
   system does for a locked page: what lies before the page in the call is taken, and the call fails ---- */
enum { PLAYED = 8 };
static int refuse_all; static unsigned char *played[PLAYED]; static int n_played;
static long calls_given, calls_refused;
int madvise(void *addr, size_t len, int advice) {
  unsigned char *a = (unsigned char *)addr;
  if (advice == MADV_DONTNEED) {
    calls_given++;
    if (refuse_all) { calls_refused++; errno = EPERM; return -1; }
    unsigned char *first = NULL;
    for (int k = 0; k < n_played; k++) if (played[k] >= a && played[k] < a + len && (first == NULL || played[k] < first)) first = played[k];
    if (first != NULL) { if (first > a) syscall(SYS_madvise, a, (size_t)(first - a), advice); calls_refused++; errno = EINVAL; return -1; }
  }
  int r = (int)syscall(SYS_madvise, addr, len, advice);
  if (r != 0 && advice == MADV_DONTNEED) calls_refused++;
  return r;
}
/* the flags of the mapping an address lies in, as /proc/self/smaps has them ("" where the system does not say) */
static void mapping_flags(const void *p, char *out, size_t n) {
  FILE *f = fopen("/proc/self/smaps", "r"); char line[512]; int inside = 0; out[0] = 0;
  if (f == NULL) return;
  while (fgets(line, sizeof line, f) != NULL) {
    unsigned long lo, hi;
    if (sscanf(line, "%lx-%lx ", &lo, &hi) == 2) inside = (unsigned long)(uintptr_t)p >= lo && (unsigned long)(uintptr_t)p < hi;
    else if (inside && strncmp(line, "VmFlags:", 8) == 0) { snprintf(out, n, "%s", line + 8); break; }
  }
  fclose(f);
}

/* ---- a generator of its own (the C library's is one for all threads) ---- */
typedef struct { uint64_t s; } rng;
static uint64_t next(rng *g) { g->s ^= g->s << 13; g->s ^= g->s >> 7; g->s ^= g->s << 17; return g->s; }
static size_t below(rng *g, size_t n) { return (size_t)(next(g) % n); }
/* a size between lo and hi: half of them anywhere between, half so that small ones are as likely as large ones */
static size_t between(rng *g, size_t lo, size_t hi) {
  double r = (double)(next(g) >> 11) / 9007199254740992.0;
  if (next(g) & 1) return lo + (size_t)((double)(hi - lo) * r);
  size_t n = (size_t)exp(log((double)lo) + r * (log((double)hi) - log((double)lo)));
  return n < lo ? lo : n > hi ? hi : n;
}
static const size_t classes[22] = { 16, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192, 12288, 16384, 24576, 32768 };
/* the size of a model's next block: small ones mostly; sizes at a class's edge (the most a class holds, a little
   less, a little more); the upper classes; large blocks; and, where large_max allows, blocks mapped by themselves */
static size_t a_size(rng *g, size_t large_max) {
  static const long edge[6] = { -32, -16, -1, 0, 1, 16 };
  size_t k = below(g, 100);
  if (k < 55) return 1 + below(g, 2048);
  if (k < 70) { long n = (long)classes[below(g, 22)] - 16 + edge[below(g, 6)]; return n < 1 ? 1 : (size_t)n; }
  if (k < 90) return between(g, 2049, 32752);
  if (k < 99) return between(g, 32753, large_max < 4000000 ? large_max : 4000000);
  return large_max > (4u << 20) ? between(g, (4u << 20) - 4096, large_max) : between(g, 32753, large_max);
}

/* ---- the blocks of a model ---- */
typedef struct { unsigned char *p; size_t size, cap; uint32_t seed; } block;
enum { GONE = 4096, STALE = 64 };
typedef struct { block *b; size_t n, room, bytes, taken; rng g; const char *who;
                 unsigned char *gone[GONE]; size_t n_gone;      /* dropped since the last collection (the first of them) */
                 unsigned char *stale[STALE]; } model;           /* freed by a collection before the last: words that still point there */
static unsigned char pat(uint32_t seed, size_t k) { return (unsigned char)(((seed + (uint32_t)k) * 2654435761u) >> 24) | 1; }   /* never 0 */
static void fill(block *b) { for (size_t k = 0; k < b->cap; k++) b->p[k] = pat(b->seed, k); }
static int same(const block *b, size_t from, size_t to) { for (size_t k = from; k < to; k++) if (b->p[k] != pat(b->seed, k)) return 0; return 1; }
static void take(model *m, size_t size) {
  unsigned char *p = (unsigned char *)pa68_gc_alloc(size, 1, 0);
  size_t asked = (size + 15) & ~(size_t)15, cap = pa68_gc_capacity(p), bad = asked;
  for (size_t k = 0; k < asked; k++) if (p[k] != 0) { bad = k; break; }
  CHECK(bad == asked, "%s: a new block of %zu bytes has the byte %u at %zu", m->who, size, (unsigned)p[bad < asked ? bad : 0], bad);
  CHECK(cap >= asked && pa68_gc_in_use(p), "%s: a new block of %zu bytes has the capacity %zu, in use %d", m->who, size, cap, (int)pa68_gc_in_use(p));
  if (m->n == m->room) { m->room = m->room == 0 ? 1024 : 2 * m->room; m->b = (block *)realloc(m->b, m->room * sizeof(block)); }
  block *b = &m->b[m->n++]; b->p = p; b->size = size; b->cap = cap; b->seed = (uint32_t)next(&m->g); m->bytes += cap + 16; m->taken += cap + 16;
  fill(b);
}
static void drop(model *m, size_t i) {
  if (m->n_gone < GONE) m->gone[m->n_gone++] = m->b[i].p;
  m->bytes -= m->b[i].cap + 16; m->b[i] = m->b[--m->n];
}
/* the blocks in use against their patterns: both ends of every block, places at random, one block in sixteen whole */
static void compare(model *m) {
  for (size_t i = 0; i < m->n; i++) {
    block *b = &m->b[i]; int ok = pa68_gc_in_use(b->p) && pa68_gc_capacity(b->p) == b->cap;
    if (ok) {
      size_t head = b->cap < 64 ? b->cap : 64;
      ok = same(b, 0, head) && same(b, b->cap - head, b->cap);
      for (int r = 0; ok && r < 8; r++) { size_t k = below(&m->g, b->cap); ok = same(b, k, k + 1); }
      if (ok && (next(&m->g) & 15) == 0) ok = same(b, 0, b->cap);
    }
    CHECK(ok, "%s: a block of %zu bytes that is in use has lost what was written into it", m->who, b->size);
  }
}

/* ---- one thread: the world is collected by this thread, with every model's blocks as the roots ---- */
static model *all_models; static int n_models; static size_t held_before;   /* what the models held after the last collection */
/* what a thread's cache may have paid for in advance, all classes together: 32 KiB or four blocks of each */
#define PAID_AHEAD ((size_t)18 * 32768 + 4 * (12288 + 16384 + 24576 + 32768))
static void collect(int threads) {
  int64_t st[4]; size_t taken = 0, held = 0;
  for (int j = 0; j < n_models; j++) taken += all_models[j].taken;
  pa68_gc_stats(st);
  CHECK((size_t)st[1] >= held_before + taken && (size_t)st[1] <= held_before + taken + (size_t)threads * PAID_AHEAD,
        "the heap's account before a collection is %lld; %zu were in use after the last one, %zu were taken since, %d caches may have paid %zu each in advance",
        (long long)st[1], held_before, taken, threads, PAID_AHEAD);
  pa68_gc_begin();
  for (int j = 0; j < n_models; j++) {
    model *m = &all_models[j];
    for (size_t i = 0; i < m->n; i++) pa68_gc_mark_words(&m->b[i].p, sizeof m->b[i].p);
    /* words that point where a block was freed long ago and none is now (one that is in use there would be held by them) */
    for (int i = 0; i < STALE; i++) if (m->stale[i] != NULL && !pa68_gc_in_use(m->stale[i])) pa68_gc_mark_words(&m->stale[i], sizeof m->stale[i]);
  }
  pa68_gc_end();
  for (int j = 0; j < n_models; j++) {
    model *m = &all_models[j]; size_t wrong = 0;
    for (size_t i = 0; i < m->n_gone; i++) wrong += pa68_gc_in_use(m->gone[i]) != 0 || pa68_gc_capacity(m->gone[i]) != 0;
    CHECK(wrong == 0, "%s: %zu of %zu blocks that were dropped are in use after a collection", m->who, wrong, m->n_gone);
    for (size_t i = 0; i < m->n_gone && i < STALE; i++) if (next(&m->g) & 1) m->stale[below(&m->g, STALE)] = m->gone[i];
    m->n_gone = 0; m->taken = 0;
    compare(m); held += m->bytes;
  }
  pa68_gc_stats(st);
  CHECK((size_t)st[1] == held, "the models hold blocks of %zu bytes in all and the heap's account says %lld after a collection", held, (long long)st[1]);
  held_before = held;
}
/* steps of a model: takes, and drops down to the target */
static void steps(model *m, int count, size_t target, size_t large_max) {
  for (int s = 0; s < count; s++) {
    take(m, a_size(&m->g, large_max));
    while (m->bytes > target && m->n > 0) drop(m, below(&m->g, m->n));
    if ((next(&m->g) & 3) == 0 && m->n > 0) drop(m, below(&m->g, m->n));
  }
}

static void part_untouched(void) {
  /* (everything here lies on memory that nobody has had: a block that lies where a span has been given up is
     cleared as far as it is asked for, every page of it.  The blocks are kept, so that the collections further
     down free nothing: in the mode that fills what is freed they would write to every page of them) */
  enum { PLAIN = 400, SMALL = 4000, TOP = 300, KEPT = PLAIN + 22 + 8 + SMALL + TOP };
  static unsigned char *keep[KEPT], *early[8]; int n = 0; int64_t st[4];
  /* before any collection nobody reads a block for the program: rows of words are left as the system gave them
     too (a program that never collects, as one compiled through C, makes all its rows so).  Then a collection
     runs: from now on the collector reads what holds pointers */
  pa68_gc_stats(st); long f0 = faults();
  if (st[0] == 0) {
    for (int k = 0; k < 8; k++) { unsigned char *p = early[k] = (unsigned char *)pa68_gc_alloc(1u << 20, 2, 0); p[8] = 1; p[(1u << 20) - 1] = 1; }
    long before = faults() - f0;
    CHECK(before <= 8 * 5, "eight rows of 1 MiB of words with two bytes written, before any collection, took %ld page faults (the bound is %d)", before, 8 * 5);
  }
  pa68_gc_begin(); pa68_gc_mark_words(early, sizeof early); pa68_gc_end();
  /* 400 large blocks of plain values, 40 000 bytes each, one byte written of each: its page, not the block's ten */
  f0 = faults();
  for (int k = 0; k < PLAIN; k++) { unsigned char *p = keep[n++] = (unsigned char *)pa68_gc_alloc(40000, 1, 0); p[100] = 1; }
  long top = faults() - f0;
  CHECK(top <= PLAIN + 100, "400 large blocks of 40 000 bytes with one byte written took %ld page faults (the bound is %d)", top, PLAIN + 100);
  /* the first block of every class: its pages (one to eight), a page of the collector's notes about the span, little else */
  f0 = faults();
  for (int c = 0; c < 22; c++) { unsigned char *p = keep[n++] = (unsigned char *)pa68_gc_alloc(classes[c] - 16, 1, 0); p[0] = 1; }
  long per_class = faults() - f0;
  CHECK(per_class <= 22 * 6, "the first block of each of 22 classes took %ld page faults (the bound is %d)", per_class, 22 * 6);
  /* eight rows of 1 MiB of plain values, two bytes written of each */
  f0 = faults();
  for (int k = 0; k < 8; k++) { unsigned char *p = keep[n++] = (unsigned char *)pa68_gc_alloc(1u << 20, 1, 0); p[0] = 1; p[(1u << 20) - 1] = 1; }
  long rows = faults() - f0;
  CHECK(rows <= 8 * 5, "eight rows of 1 MiB with two bytes written took %ld page faults (the bound is %d)", rows, 8 * 5);
  /* blocks of a class are touched when they are handed out: read first and written afterwards, a page of them
     is met once.  3000 bytes (three quarters of a page each) and the largest class (eight pages); left as the
     system gave them they took 1.6 and 1.9 times as many */
  unsigned long seen = 0;
  f0 = faults();
  for (int k = 0; k < SMALL; k++) { unsigned char *p = keep[n++] = (unsigned char *)pa68_gc_alloc(3000, 1, 0); for (int i = 0; i < 3000; i++) seen += p[i]; memset(p, 1, 3000); }
  long small_read = faults() - f0;
  CHECK(small_read <= 3000 + 400, "4000 blocks of 3000 bytes, read and then written, took %ld page faults (the bound is %d: their pages)", small_read, 3000 + 400);
  f0 = faults();
  for (int k = 0; k < TOP; k++) { unsigned char *p = keep[n++] = (unsigned char *)pa68_gc_alloc(32752, 1, 0); for (int i = 0; i < 32752; i++) seen += p[i]; memset(p, 1, 32752); }
  long class_read = faults() - f0;
  CHECK(class_read <= TOP * 8 + 300, "300 blocks of 32 KiB, read and then written, took %ld page faults (the bound is %d: their pages)", class_read, TOP * 8 + 300);
  /* rows of words (the collector reads every word of them when it marks them) are touched too, whatever their
     size: made, marked by a collection, then written, a page of them is met once (left as the system gave them:
     twice, and once more by the collection) */
  static uint64_t *words[8];
  f0 = faults();
  for (int k = 0; k < 8; k++) words[k] = (uint64_t *)pa68_gc_alloc(1u << 20, 2, 0);
  pa68_gc_begin(); pa68_gc_mark_words(words, sizeof words); pa68_gc_mark_words(keep, sizeof keep); pa68_gc_mark_words(early, sizeof early); pa68_gc_end();
  for (int k = 0; k < 8; k++) for (size_t i = 0; i < (1u << 20) / 8; i++) { seen += words[k][i]; words[k][i] = 7; }
  long word_rows = faults() - f0;
  CHECK(word_rows <= 8 * 257 + 100, "eight rows of 1 MiB of words, made, marked and then written, took %ld page faults (the bound is %d: their pages)", word_rows, 8 * 257 + 100);
  CHECK(seen == 0, "blocks that nobody has had hold bytes that are not zero (their sum is %lu)", seen);
  /* the mappings: an arena asks for no huge pages (nh), a block mapped by itself for huge ones (hg) */
  char small_flags[256], own_flags[256];
  long res0 = resident_kib();
  void *own = pa68_gc_alloc(64u << 20, 2, 0);   /* (of words: it is not touched either, its pages are the system's huge ones) */
  long res1 = resident_kib();
  CHECK(res0 < 0 || res1 - res0 <= 4096, "a block of 64 MiB of words, mapped by itself, made %ld KiB resident when it was handed out (it is left as the system gave it: the huge page of its header)", res1 - res0);
  mapping_flags(keep[PLAIN], small_flags, sizeof small_flags); mapping_flags(own, own_flags, sizeof own_flags);
  if (small_flags[0] == 0 || access("/sys/kernel/mm/transparent_hugepage/enabled", F_OK) != 0) printf("fresh_test: (the system does not say what its mappings ask for, or has no huge pages: not tried)\n");
  else {
    CHECK(strstr(small_flags, " nh") != NULL && strstr(small_flags, " hg") == NULL, "an arena's mapping has the flags%s: it is to ask for no huge pages (nh)", small_flags);
    CHECK(strstr(own_flags, " hg") != NULL, "a block of 64 MiB lies in a mapping with the flags%s: it is to ask for huge pages (hg)", own_flags);
  }
  /* everything is dropped; the next eight rows of 1 MiB lie on what was left and are zero (cleared by hand where
     they are asked for: at most their own pages are touched) */
  memset(words, 0, sizeof words); memset(keep, 0, sizeof keep); memset(early, 0, sizeof early);
  pa68_gc_begin(); pa68_gc_end();
  f0 = faults(); int zero = 1;
  for (int k = 0; k < 8; k++) { unsigned char *p = (unsigned char *)pa68_gc_alloc(1u << 20, 1, 0); zero &= p[0] == 0 && p[(1u << 20) - 1] == 0; p[0] = 1; p[(1u << 20) - 1] = 1; }
  long again = faults() - f0;
  CHECK(zero, "a row of 1 MiB taken again holds what the row before it had");
  CHECK(again <= 8 * 5 + 8 * 256, "eight rows of 1 MiB taken again took %ld page faults", again);
  pa68_gc_begin(); pa68_gc_end();
  /* a block of every class stays in use: the collection looks at it and not at the rest of its span */
  unsigned char *held[22];
  for (int c = 0; c < 22; c++) { held[c] = (unsigned char *)pa68_gc_alloc(classes[c] - 16, 1, 0); held[c][0] = 1; }
  f0 = faults();
  pa68_gc_begin(); pa68_gc_mark_words(held, sizeof held); pa68_gc_end();
  long swept = faults() - f0; int kept = 1;
  for (int c = 0; c < 22; c++) kept &= pa68_gc_in_use(held[c]) && held[c][0] == 1;
  CHECK(kept, "a block that is in use was freed by a collection, or lost its byte");
  CHECK(swept <= 22 * 2, "a collection over 22 spans with one block in use each took %ld page faults (the bound is %d)", swept, 22 * 2);
  printf("fresh_test: page faults: the first block of 22 classes %ld, eight rows of 1 MiB %ld, taken again %ld, 400 large blocks of 40 000 bytes %ld, a collection over 22 spans %ld\n", per_class, rows, again, top, swept);
  printf("fresh_test: page faults of blocks read before they are written: 4000 of 3000 bytes %ld, 300 of 32 KiB %ld, eight rows of 1 MiB of words with a collection between %ld\n", small_read, class_read, word_rows);
  pa68_gc_begin(); pa68_gc_end();
}

static void part_model(void) {
  static model m; memset(&m, 0, sizeof m); m.g.s = 0x9e3779b97f4a7c15ull; m.who = "one thread";
  all_models = &m; n_models = 1; held_before = 0;
  static const size_t targets[] = { 200u << 20, 2u << 20, 120u << 20, 1u << 20, 60u << 20, 300u << 10, 200u << 20, 0 };
  int64_t mem0[3], mem1[3]; pa68_gc_memory(mem0);
  for (size_t ph = 0; ph < sizeof targets / sizeof targets[0]; ph++) {
    for (int round = 0; round < 12; round++) { steps(&m, 500, targets[ph], ph % 2 == 0 ? 12u << 20 : 600000); collect(0); }
  }
  while (m.n > 0) drop(&m, 0);
  collect(0); pa68_gc_memory(mem1);
  CHECK(mem1[2] > mem0[2], "the model's heap fell from 200 MiB to nothing three times and nothing was given back to the system");
  printf("fresh_test: the model, one thread: %lld KiB of arenas, %lld KiB given back in all, %lld KiB kept at its end\n", (long long)(mem1[0] >> 10), (long long)(mem1[2] >> 10), (long long)(mem1[1] >> 10));
  free(m.b); n_models = 0;
}

static void part_given_back(void) {
  int64_t mem[3], st[4]; enum { N = 256 }; unsigned char *p[N];
  for (int k = 0; k < 20; k++) { pa68_gc_begin(); pa68_gc_end(); }   /* what the model left is given back first */
  pa68_gc_memory(mem); int64_t kept0 = mem[1], given0 = mem[2];
  long res0 = resident_kib();
  CHECK(res0 < (100 << 10), "the model's blocks are freed, what they left has been given back, and %ld KiB are resident", res0);
  for (int k = 0; k < N; k++) { p[k] = (unsigned char *)pa68_gc_alloc((1u << 20) - 4096, 1, 0); memset(p[k], 0x5a, (1u << 20) - 4096); }
  long res1 = resident_kib();
  pa68_gc_begin(); pa68_gc_end();   /* nothing is marked: all 256 MiB are free, and used */
  pa68_gc_memory(mem); pa68_gc_stats(st);
  CHECK(st[1] == 0, "nothing was marked and %lld bytes are in use", (long long)st[1]);
  CHECK(mem[1] - kept0 >= (240 << 20) && mem[2] == given0, "256 MiB taken between two collections and freed: %lld KiB kept, %lld KiB given back at once (the program may take them again)",
        (long long)((mem[1] - kept0) >> 10), (long long)((mem[2] - given0) >> 10));
  pa68_gc_begin(); pa68_gc_end();   /* nothing was taken since: what is beyond twice the allowance of 16 MiB goes */
  pa68_gc_memory(mem); long res2 = resident_kib();
  int64_t kept = mem[1] - kept0, given = mem[2] - given0;
  CHECK(kept <= (40 << 20) && given >= (200 << 20), "256 MiB freed and not taken again: %lld KiB kept, %lld KiB given back (twice the allowance of 16 MiB may be kept)", (long long)(kept >> 10), (long long)(given >> 10));
  CHECK(res0 < 0 || res1 - res0 >= (200 << 10), "256 MiB written and the resident set grew by %ld KiB", res1 - res0);
  CHECK(res0 < 0 || res1 - res2 >= (180 << 10), "256 MiB freed and given back, and the resident set fell by %ld KiB only", res1 - res2);
  /* what nobody takes for the time of eight collections goes half by half; less than 8 MiB stay */
  for (int k = 0; k < 16; k++) { pa68_gc_begin(); pa68_gc_end(); }
  pa68_gc_memory(mem);
  CHECK(mem[1] - kept0 < (8 << 20) + (2 << 20), "after sixteen collections in which nobody took anything %lld KiB are still kept", (long long)((mem[1] - kept0) >> 10));
  /* and what was given back is taken again: zero, though it was written to and nothing clears it by hand */
  int zero = 1;
  for (int k = 0; k < N; k++) {
    unsigned char *q = (unsigned char *)pa68_gc_alloc((1u << 20) - 4096, 1, 0);
    for (size_t i = 0; i < (1u << 20) - 4096; i++) if (q[i] != 0) { zero = 0; break; }
    q[0] = 1;
  }
  CHECK(zero, "memory given back to the system and taken again is not zero");
  printf("fresh_test: 256 MiB freed at once: %lld KiB kept, %lld KiB given back, the resident set %ld KiB before, %ld with them, %ld after\n",
         (long long)(kept >> 10), (long long)(given >> 10), res0, res1, res2);
  pa68_gc_begin(); pa68_gc_end();
}

/* ---- what the system does not take back ---- */
enum { ROWS = 64, ROW = (1 << 20) - 4096 };   /* rows of 1 MiB: four granules each */
static void collections(int n) { for (int k = 0; k < n; k++) { pa68_gc_begin(); pa68_gc_end(); } }   /* nothing is marked */
static void rows_filled(unsigned char **row) { for (int k = 0; k < ROWS; k++) { row[k] = (unsigned char *)pa68_gc_alloc(ROW, 1, 0); memset(row[k], 0x5a, ROW); } }
/* rows are taken until one has been handed out at every place of `old` (or `limit` rows have been), and every byte
   of each is read: how many of them were not zero */
static int rows_again(unsigned char **old, int limit, int *places) {
  int seen = 0, bad = 0;
  for (int k = 0; k < limit && seen < ROWS; k++) {
    unsigned char *q = (unsigned char *)pa68_gc_alloc(ROW, 1, 0); int zero = 1;
    for (size_t i = 0; i < ROW; i++) if (q[i] != 0) { zero = 0; break; }
    bad += !zero; q[0] = 1;
    for (int j = 0; j < ROWS; j++) if (old[j] == q) { seen++; break; }
  }
  *places = seen; return bad;
}
static void part_not_taken(void) {
  static unsigned char *old[ROWS]; int64_t m0[3], m1[3]; int places, bad;
  collections(24);   /* what the parts before left is given back first */
  /* (a) every call is refused.  64 MiB are filled and dropped: beyond twice the allowance, so the collector asks */
  rows_filled(old);
  pa68_gc_memory(m0); long c0 = calls_given, r0 = calls_refused;
  refuse_all = 1;
  collections(6);
  pa68_gc_memory(m1); long asked = calls_given - c0;
  CHECK(asked > 0 && calls_refused - r0 == asked, "64 MiB were freed with the system refusing: the collector made %ld calls to give pages back, %ld were refused", asked, calls_refused - r0);
  CHECK(m1[2] == m0[2], "the system took nothing and %lld KiB count as given back", (long long)((m1[2] - m0[2]) >> 10));
  CHECK(m1[1] - m0[1] == (int64_t)ROWS << 20, "64 MiB were freed and not taken by the system: %lld KiB more are kept", (long long)((m1[1] - m0[1]) >> 10));
  CHECK(asked <= 2 * ROWS * 4, "256 granules were asked for by %ld calls (each once among its neighbours and once by itself at the most)", asked);
  collections(6);
  CHECK(calls_given - c0 == asked, "granules that the system refused were asked for again while they lay free (%ld calls more)", calls_given - c0 - asked);
  /* they are free granules like the others: no block lies there, and a word that points there holds nothing */
  int there = 0;
  pa68_gc_begin(); pa68_gc_mark_words(old, sizeof old); pa68_gc_end();
  for (int k = 0; k < ROWS; k++) there += pa68_gc_in_use(old[k]) != 0 || pa68_gc_capacity(old[k]) != 0;
  CHECK(there == 0, "%d of 64 rows that were freed and not taken by the system are in use", there);
  bad = rows_again(old, 4096, &places);
  CHECK(places == ROWS, "%d of 64 places of rows that were filled and dropped were handed out again", places);
  CHECK(bad == 0, "%d rows hold what was there before: the system had not taken their pages and the collector took them for zero pages", bad);
  refuse_all = 0;
  /* dropped once more they are used granules like any others: asked for again, and taken now */
  collections(3);
  pa68_gc_memory(m1);
  CHECK(m1[2] - m0[2] >= (int64_t)(ROWS - 40) << 20, "the system takes again, and of rows freed once more %lld KiB were given back", (long long)((m1[2] - m0[2]) >> 10));
  /* (b) pages that are locked, one in each of six rows: the system takes what lies before the first of them in a
     call and fails.  All but the granules of those pages goes (and what the rule keeps: less than 8 MiB) */
  enum { LOCKS = 6 }; unsigned char *page[LOCKS]; int locked = 0;
  collections(24);
  rows_filled(old);
  for (int k = 0; k < LOCKS; k++) { page[k] = (unsigned char *)(((uintptr_t)old[5 + 10 * k] + ROW / 2) & ~(uintptr_t)4095); locked += mlock(page[k], 4096) == 0; }
  if (locked != LOCKS) { for (int k = 0; k < LOCKS; k++) { munlock(page[k], 4096); played[k] = page[k]; } n_played = LOCKS; }
  pa68_gc_memory(m0); r0 = calls_refused;
  collections(40);
  pa68_gc_memory(m1);
  CHECK(calls_refused > r0, "pages were locked in six rows that were given back, and no call was refused");
  CHECK(m1[2] - m0[2] >= (int64_t)(ROWS - 12) << 20, "64 MiB with six locked pages were freed: %lld KiB were given back (all but 8 MiB and six granules can go)", (long long)((m1[2] - m0[2]) >> 10));
  bad = rows_again(old, 4096, &places);
  CHECK(places == ROWS, "%d of 64 places of rows with locked pages were handed out again", places);
  CHECK(bad == 0, "%d rows hold what was there before: a locked page, or what lay behind one, was taken for zero pages", bad);
  for (int k = 0; k < LOCKS; k++) munlock(page[k], 4096);
  n_played = 0;
  printf("fresh_test: what the system does not take: %ld calls refused in all; six pages %s; every row handed out afterwards was zero\n", calls_refused, locked == LOCKS ? "locked" : "played as locked (the system allows no lock here)");
  collections(3);
}

/* ---- eight threads with caches of their own; the main thread collects while they stand at the barrier ---- */
enum { THREADS = 8, ROUNDS = 40 };
static pthread_barrier_t at_work, at_rest;
static void *worker(void *arg) {
  model *m = (model *)arg;
  pa68_gc_thread_known();   /* (X229) it stops at the barrier while the main thread collects */
  static const size_t targets[] = { 24u << 20, 300u << 10, 12u << 20, 0, 30u << 20, 100u << 10 };
  for (int r = 0; r < ROUNDS; r++) {
    pthread_barrier_wait(&at_work);
    steps(m, 300, targets[(r / 4) % 6], 3u << 20);
    pthread_barrier_wait(&at_rest);
  }
  pthread_barrier_wait(&at_work);   /* stays until the last collection has been made: its cache is the collector's to empty */
  return NULL;
}
static void part_threads(void) {
  static model ms[THREADS]; static const char *names[THREADS] = { "thread 1", "thread 2", "thread 3", "thread 4", "thread 5", "thread 6", "thread 7", "thread 8" };
  pthread_t th[THREADS];
  memset(ms, 0, sizeof ms);
  for (int i = 0; i < THREADS; i++) { ms[i].g.s = 0x243f6a8885a308d3ull * (uint64_t)(i + 1) + 1; ms[i].who = names[i]; }
  all_models = ms; n_models = THREADS; held_before = 0;
  pthread_barrier_init(&at_work, NULL, THREADS + 1); pthread_barrier_init(&at_rest, NULL, THREADS + 1);
  pa68_gc_multi();
  for (int i = 0; i < THREADS; i++) pthread_create(&th[i], NULL, worker, &ms[i]);
  for (int r = 0; r < ROUNDS; r++) {
    pthread_barrier_wait(&at_work); pthread_barrier_wait(&at_rest);
    collect(THREADS);
  }
  int64_t st[4]; pa68_gc_stats(st);
  size_t live = 0; for (int i = 0; i < THREADS; i++) live += ms[i].bytes;
  printf("fresh_test: the model, eight threads: %d rounds, %zu KiB in use at the end, %lld collections\n", ROUNDS, live >> 10, (long long)st[0]);
  pthread_barrier_wait(&at_work);
  for (int i = 0; i < THREADS; i++) pthread_join(th[i], NULL);
  n_models = 0;
}

/* ---- the rule of giving back, against the rule written a second time (a process of its own: the collector is new,
   every block is 1 MiB, four granules, and what is free lies in whole units of 2 MiB) ---- */
#define MIB ((int64_t)1 << 20)
#define GRANULE ((int64_t)1 << 18)
typedef struct { int64_t kept, low, lows[8], given, owed; int n; } rule;
static int64_t granules_of(int64_t bytes) { return (bytes + GRANULE - 1) / GRANULE * GRANULE; }
static void rule_take(rule *r, int64_t bytes) { r->kept -= bytes; if (r->kept < r->low) r->low = r->kept; }   /* blocks taken where blocks were freed */
/* zero pages are taken (fresh memory, or a run given back before) while used granules lie free: as much is owed, and goes 4 MiB at a time */
static void rule_fresh(rule *r, int64_t bytes) {
  if (r->kept == 0) return;
  r->owed += bytes;
  if (r->owed >= 4 * MIB) {
    int64_t g = granules_of(r->owed); if (g > r->kept) g = r->kept;
    r->kept -= g; r->given += g; r->owed = 0;
    if (r->kept < r->low) r->low = r->kept;
  }
}
static void rule_collect(rule *r, int64_t took, int64_t freed, int64_t in_use) {
  r->kept += freed; r->n++;
  int64_t allowance = 2 * in_use > 16 * MIB ? 2 * in_use : 16 * MIB, need = took > allowance ? took : allowance;
  int64_t beyond = r->kept > 2 * need ? r->kept - 2 * need : 0, idle;
  r->lows[r->n % 8] = r->low; idle = r->lows[0];
  for (int k = 1; k < 8; k++) if (r->lows[k] < idle) idle = r->lows[k];
  int64_t surplus = idle / 2 > beyond ? idle / 2 : beyond;
  if (surplus >= 4 * MIB) {
    int64_t g = granules_of(surplus); if (g > r->kept) g = r->kept;   /* whole granules */
    r->kept -= g; r->given += g;
    for (int k = 0; k < 8; k++) r->lows[k] = r->lows[k] > g ? r->lows[k] - g : 0;
  }
  r->low = r->kept;
}
static int rule_step = 0;
static void rule_check(const rule *r, const char *what) {
  int64_t mem[3]; pa68_gc_memory(mem); rule_step++;
  CHECK(mem[1] == r->kept && mem[2] == r->given, "the rule, step %d (%s): %lld KiB kept and %lld KiB given back, by the rule %lld and %lld",
        rule_step, what, (long long)(mem[1] >> 10), (long long)(mem[2] >> 10), (long long)(r->kept >> 10), (long long)(r->given >> 10));
}
static unsigned char *a_mib(void) { return (unsigned char *)pa68_gc_alloc((1u << 20) - 4096, 1, 0); }
static unsigned char *granules(int n) { return (unsigned char *)pa68_gc_alloc((size_t)n * GRANULE - 4096, 1, 0); }   /* a block of n granules exactly */
static int part_rule(void) {
  rule r; memset(&r, 0, sizeof r);
  static unsigned char *live[32], *more[8];
  for (int k = 0; k < 32; k++) live[k] = a_mib();   /* they stay in use for a while */
  for (int k = 0; k < 48; k++) (void)a_mib();        /* they do not */
#define COLLECT(roots, took, freed, in_use, what) do { pa68_gc_begin(); if (roots) pa68_gc_mark_words(live, sizeof live); pa68_gc_mark_words(more, sizeof more); pa68_gc_end(); \
                                                       rule_collect(&r, (took) * MIB, (freed) * MIB, (in_use) * MIB); rule_check(&r, what); } while (0)
  COLLECT(1, 80, 48, 32, "48 MiB freed that were taken since the start: kept, the program may take them again");
  COLLECT(1, 0, 0, 32, "nothing taken: 48 MiB are not beyond twice the allowance of 64 MiB");
  COLLECT(1, 0, 0, 32, "idle for two collections");
  for (int k = 0; k < 8; k++) more[k] = a_mib();   /* 8 MiB of the 48 are taken, and dropped at once */
  rule_take(&r, 8 * MIB); memset(more, 0, sizeof more);
  COLLECT(1, 8, 8, 32, "8 MiB taken and freed: 40 MiB is the least that was kept in this time");
  for (int k = 0; k < 5; k++) COLLECT(1, 0, 0, 32, "idle, but not yet for eight collections");
  COLLECT(1, 0, 0, 32, "eight collections: half of the 40 MiB that nobody took in their time goes");
  COLLECT(0, 0, 32, 0, "32 MiB more are freed: beyond twice the allowance of 16 MiB, and the times are lowered by what goes");
  COLLECT(0, 0, 0, 0, "the 32 MiB were freed a collection ago: not idle");
  for (int k = 0; k < 6; k++) COLLECT(0, 0, 0, 0, "not idle for eight collections yet");
  COLLECT(0, 0, 0, 0, "eight collections: half of 32 MiB goes");
  COLLECT(0, 0, 0, 0, "half of 16 MiB");
  COLLECT(0, 0, 0, 0, "half of 8 MiB: 4 MiB, the least that is given back");
  COLLECT(0, 0, 0, 0, "half of 4 MiB is less: it stays");
  COLLECT(0, 0, 0, 0, "and stays");
  /* runs are given back from their upper ends and taken from their lower ones: the 4 MiB that are left are what four blocks take */
  for (int k = 0; k < 4; k++) more[k] = a_mib();
  rule_take(&r, 4 * MIB); rule_check(&r, "4 MiB taken: the used granules that are left, at the lower end of their run");
  int64_t mem[3]; pa68_gc_memory(mem);
  printf("fresh_test: the rule of giving back, %d steps: %lld KiB kept, %lld KiB given back at the end\n", rule_step, (long long)(mem[1] >> 10), (long long)(mem[2] >> 10));
  if (failures != 0) { printf("fresh_test: %d FAILURES\n", failures); return 1; }
  printf("fresh_test ok\n");
  return 0;
}

/* ---- free storage in pieces (a process of its own: the collector is new and its first arena has 32 MiB, so the
   places of the blocks are known) ---- */
static int part_pieces(void) {
  rule r; memset(&r, 0, sizeof r);
  static unsigned char *p[30], *more[6], *g[74];
  int64_t in_use = 0;
#define STEP(what) rule_check(&r, what)
#define COLLECTED(took, freed, what) do { in_use -= (freed); pa68_gc_begin(); pa68_gc_mark_words(p, sizeof p); pa68_gc_mark_words(more, sizeof more); pa68_gc_mark_words(g, sizeof g); pa68_gc_end(); \
                                          rule_collect(&r, (took), (freed), in_use); rule_check(&r, what); } while (0)
  /* thirty blocks of 1 MiB, and two of 3 MiB that the 2 MiB left of the arena do not hold: they lie in the next
     arena, and the 2 MiB are a free run of zero pages.  (36 MiB of fresh memory while nothing is kept: nothing
     is owed for them) */
  for (int k = 0; k < 30; k++) p[k] = granules(4);
  more[0] = granules(12); more[4] = granules(12); in_use = 36 * MIB;
  COLLECTED(36 * MIB, 0, "36 MiB in use, nothing freed");
  /* three blocks side by side are dropped: a used run of 3 MiB */
  p[10] = p[11] = p[12] = NULL;
  COLLECTED(0, 3 * MIB, "3 MiB freed side by side");
  /* a block of 2 MiB: the run of zero pages holds it exactly, the used run holds it and 1 MiB more.  What is
     resident is taken first */
  more[1] = granules(8); in_use += 2 * MIB; rule_take(&r, 2 * MIB);
  STEP("2 MiB taken: from the used run of 3 MiB, not from the run of zero pages that fits exactly");
  /* five blocks are dropped, each between two that stay: with the 1 MiB left of the run, six used runs of 1 MiB */
  p[0] = p[2] = p[4] = p[6] = p[8] = NULL;
  COLLECTED(2 * MIB, 5 * MIB, "five blocks of 1 MiB freed, each between two in use");
  /* a block of 3 MiB: no free run holds it: fresh memory, and 3 MiB are owed, less than what is given back at a time */
  more[2] = granules(12); in_use += 3 * MIB; rule_fresh(&r, 3 * MIB);
  STEP("3 MiB of fresh memory taken beside 6 MiB of used granules: owed, nothing goes yet");
  /* a block of 2 MiB: no used run holds it, the run of zero pages does: 5 MiB are owed now, and five of the six
     used runs go (granules by themselves: none of them holds 2 MiB at a multiple of 2 MiB) */
  more[3] = granules(8); in_use += 2 * MIB; rule_fresh(&r, 2 * MIB);
  STEP("2 MiB of zero pages taken beside used granules: the 5 MiB owed are given back");
  /* and are owed no longer: 3 MiB more of fresh memory are 3 MiB owed */
  more[5] = granules(12); in_use += 3 * MIB; rule_fresh(&r, 3 * MIB);
  STEP("3 MiB of fresh memory more: owed anew, nothing goes");
  /* blocks of one granule: the first four lie on the used run that is left, the others on zero pages; every other
     one is dropped: 37 used runs of one granule */
  for (int k = 0; k < 74; k++) { g[k] = granules(1); in_use += GRANULE; if (k < 4) rule_take(&r, GRANULE); else rule_fresh(&r, GRANULE); }
  STEP("74 blocks of one granule taken: the last used run first");
  for (int k = 0; k < 74; k += 2) g[k] = NULL;
  COLLECTED(8 * MIB + 74 * GRANULE, 37 * GRANULE, "every other block of one granule freed: 9.25 MiB in runs of one granule");
  for (int k = 0; k < 7; k++) COLLECTED(0, 0, "idle, but not yet for eight collections");
  COLLECTED(0, 0, "eight collections: half of 9.25 MiB goes, rounded up to a granule: 19 runs of one granule");
  COLLECTED(0, 0, "half of what is left is less than 4 MiB: it stays");
  int64_t mem[3]; pa68_gc_memory(mem);
  printf("fresh_test: free storage in pieces, %d steps: %lld KiB kept, %lld KiB given back at the end\n", rule_step, (long long)(mem[1] >> 10), (long long)(mem[2] >> 10));
  if (failures != 0) { printf("fresh_test: %d FAILURES\n", failures); return 1; }
  printf("fresh_test ok\n");
  return 0;
}

/* ---- the mode that fills what a collection frees: the judge of "cleared when taken again" must itself be there ---- */
static void part_poison(void) {
  enum { SMALL = 1000, LARGE_ONE = 100000 };
  unsigned char *a = (unsigned char *)pa68_gc_alloc(SMALL, 1, 0), *b = (unsigned char *)pa68_gc_alloc(LARGE_ONE, 1, 0);
  size_t ca = pa68_gc_capacity(a), cb = pa68_gc_capacity(b), wrong = 0;
  memset(a, 0x11, ca); memset(b, 0x22, cb);
  pa68_gc_begin(); pa68_gc_end();   /* neither is marked; their memory stays where it is, kept */
  for (size_t k = 0; k < ca; k++) wrong += a[k] != 0xa5;
  for (size_t k = 0; k < cb; k++) wrong += b[k] != 0xa5;
  CHECK(wrong == 0, "a collection that fills what it frees left %zu of %zu bytes as they were", wrong, ca + cb);
  /* and what is given back is filled before the system is asked: with the system refusing, the rows stay as the
     collector left them, and those it gave back are the fill from the first byte of their granules on (the
     sweep's fill leaves a block's header) */
  static unsigned char *row[40]; int filled = 0;
  for (int k = 0; k < 40; k++) { row[k] = (unsigned char *)pa68_gc_alloc(ROW, 1, 0); memset(row[k], 0x33, ROW); }
  refuse_all = 1; collections(3); refuse_all = 0;   /* 40 MiB are free: 8 MiB of them are beyond twice the allowance at the second collection (and with every call refused the collector goes on to the others) */
  for (int k = 0; k < 40; k++) { int all = 1; for (int i = -16; i < 16; i++) all &= row[k][i] == 0xa5; filled += all; }
  CHECK(filled >= 8, "40 MiB were freed with the system refusing: %d rows were filled from their first byte on before the system was asked (8 at the least were to be given back)", filled);
  printf("fresh_test: a collection filled the %zu bytes of the two blocks it freed, and %d rows of 1 MiB before it gave them back\n", ca + cb, filled);
  collections(2);
}

int main(int argc, char **argv) {
  pa68_gc_init();
  if (argc == 2 && strcmp(argv[1], "rule") == 0) return part_rule();
  if (argc == 2 && strcmp(argv[1], "pieces") == 0) return part_pieces();
  const char *mode = getenv("PA68_GC");
  if ((argc == 2 && strcmp(argv[1], "poisoned") == 0) || (mode != NULL && strstr(mode, "poison") != NULL)) part_poison();
  part_untouched();
  part_model();
  part_given_back();
  part_not_taken();
  part_threads();
  if (failures != 0) { printf("fresh_test: %d FAILURES\n", failures); return 1; }
  printf("fresh_test ok\n");
  return 0;
}
