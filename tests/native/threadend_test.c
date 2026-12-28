/* threadend_test.c (X229) - the caches of threads that end, against the system layer alone (rt/sys/src/gc.rs).  A thread that
   takes part in the collections (pa68_gc_thread_known, or the thread that made the collector) gets a cache of free blocks
   at its first refill; where it ends, the cache goes back to the collector, under the allocator's lock and behind a
   collection that runs.  What must hold, part by part:
   - refusals, each in a child process made before any thread (status 70 and the message): a thread the runtime does not
     know that takes a cache, asks for a large block or for a block of another domain; a thread that allocates after
     its cache was given back (a destructor of its thread-local storage that runs behind the collector's).  Not asked:
     an unknown thread on the path of one thread, which takes no cache (status 0, nothing registered).  And the control:
     a thread that says it takes part allocates and ends with status 0.  (The review of X229, F2) Refused too: a thread
     that took no cache and allocates in a later destructor, and one whose first block is asked in the fourth and last
     round of the destructors (the key's value is set where a thread becomes known, not at its first refill).
   - ends: a thread ends between collections, for ten classes.  Its cache is taken off the registry, and the next
     collection does not write into the thread's storage: the test gave the thread its stack, which holds the thread's
     thread-local storage, and fills it with a pattern behind the thread's end (the bytes that changed are counted).  The
     blocks of its list go back to the class's free list (the next blocks of that class are exactly the dropped blocks
     the thread had not used); the rest of its range goes back to its span (the next block of the class is the one
     behind the thread's last, and no page behind that was written: mincore, before and after a collection); the
     heap's account holds exactly what the thread used, and the counts of the collector say what it gave back.
   - during: a thread ends while the world is stopped for a collection that marks, inside the sweep (the unmap of a
     library domain's block, which that sweep gives back, opens the thread's gate), and while another thread holds the
     allocator's lock (the map of a library domain, called under it): 200 ms later it has not ended, and it ends behind.
   - idle: a thread that takes part and takes no cache ends while a collection runs: it does not wait behind it, and the
     counts do not move.
   - fork: the child of a fork has the forking thread alone: its registry holds that thread's cache only and its
     collection writes nothing into the copy of another thread's storage; a fork while another thread holds the
     allocator's lock (a library's map) waits for it, so that the child finds the lock free (the review of X229, F3).
   - many: 32 threads allocate and drop in rounds; the main thread stops them and collects 300 times (more, where no
     thread's end has fallen into a collection yet); at random moments a thread ends (its end may then fall into a
     collection, beside another's refill, beside another's end) and a new one takes its place.  After every collection
     every block in use has its pattern, no two overlap, and the heap's account is what is in use; at the end the
     registry holds what it held before the threads, and an empty heap is 0.
   Usage: threadend_test [refusals|ends|during|idle|fork|many|all] (all by default; check-native runs it as it is, with
   PA68_GC=poison and with PA68_GC=stress,poison).  Prints "threadend_test: ..." lines, "threadend_test ok" at the end and
   ends with 0, or names what failed and ends with 1. */
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
extern void *pa68_gc_alloc(size_t size, uintptr_t layout, size_t count);
extern void *pa68_gc_alloc_in(int32_t d, size_t size, uintptr_t layout, size_t count);
extern void pa68_gc_init(void), pa68_gc_begin(void), pa68_gc_end(void), pa68_gc_multi(void), pa68_gc_thread_known(void);
extern void pa68_gc_mark_words(const void *p, size_t n);
extern void pa68_gc_stats(int64_t *out), pa68_gc_threads(int64_t *out), pa68_gc_domain_stats(int32_t d, int64_t *out);
typedef struct { void *(*map)(void *ctx, size_t bytes); int (*unmap)(void *ctx, void *p, size_t bytes); void (*fill)(void *ctx, void *p, int byte, size_t n); } pa_gc_domain_ops;
extern int32_t pa68_gc_domain_new(const pa_gc_domain_ops *ops, void *ctx, size_t first_arena, int32_t fresh_zero, size_t budget);
extern size_t pa68_gc_take_freed(int32_t d, uintptr_t *out, size_t max);

static int failures = 0;
#define CHECK(c, ...) do { if (!(c)) { if (failures < 30) { printf("threadend_test: FAIL (line %d) ", __LINE__); printf(__VA_ARGS__); printf("\n"); fflush(stdout); } failures++; } } while (0)

enum { GRANULE = 1 << 18, PAGE = 4096 };
static const size_t classes[22] = { 16, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192, 12288, 16384, 24576, 32768 };
/* what the collector charges for a block of `size` bytes: its class, or its pages (the rule of rt/sys/src/gc.rs written again) */
static size_t charged(size_t size) {
  size_t s = size == 0 ? 16 : (size + 15) & ~(size_t)15, t = s + 16;
  for (int i = 0; i < 22; i++) if (classes[i] >= t) return classes[i];
  return (t + PAGE - 1) & ~(size_t)(PAGE - 1);
}
static size_t want_of(size_t c) { size_t w = 32768 / c; return w < 4 ? 4 : w; }   /* the blocks a refill takes of a list */
static void ms_sleep(int ms) { struct timespec t = { ms / 1000, (long)(ms % 1000) * 1000000L }; while (nanosleep(&t, &t) != 0) { } }

typedef struct { int64_t reg, ended, waited, listed, ranged, bytes; } counts;
static counts counts_now(void) { int64_t v[6]; pa68_gc_threads(v); counts c = { v[0], v[1], v[2], v[3], v[4], v[5] }; return c; }
static int64_t heap_bytes(void) { int64_t st[4]; pa68_gc_stats(st); return st[1]; }
static int64_t heap_since(void) { int64_t st[10]; pa68_gc_domain_stats(0, st); return st[1]; }   /* allocated since the last collection */

/* the roots: a table of words that every collection of the test marks */
enum { ROOTS = 1 << 14 };
static void *roots[ROOTS]; static int nroots;
static void keep(void *p) { if (nroots < ROOTS) roots[nroots++] = p; }
static void collect(void) { pa68_gc_begin(); pa68_gc_mark_words(roots, sizeof roots); pa68_gc_end(); }

typedef struct { pthread_mutex_t m; pthread_cond_t c; int open; } gate;
static void gate_init(gate *g) { pthread_mutex_init(&g->m, NULL); pthread_cond_init(&g->c, NULL); g->open = 0; }
static void gate_open(gate *g) { pthread_mutex_lock(&g->m); g->open = 1; pthread_cond_broadcast(&g->c); pthread_mutex_unlock(&g->m); }
static void gate_wait(gate *g) { pthread_mutex_lock(&g->m); while (!g->open) pthread_cond_wait(&g->c, &g->m); pthread_mutex_unlock(&g->m); }

/* a thread on a stack the test owns (its thread-local storage lies at the stack's top: the C library puts it there) */
enum { STACK = 1 << 20 };
typedef struct { unsigned char *stack; pthread_t th; } owned;
static int start_owned(owned *o, void *(*f)(void *), void *arg) {
  o->stack = (unsigned char *)mmap(NULL, STACK, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (o->stack == MAP_FAILED) return 0;
  pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setstack(&a, o->stack, STACK);
  int r = pthread_create(&o->th, &a, f, arg); pthread_attr_destroy(&a);
  return r == 0;
}
static size_t changed_bytes(const unsigned char *p, size_t n, unsigned char b) { size_t k = 0; for (size_t i = 0; i < n; i++) k += p[i] != b; return k; }

/* a thread's work: it takes part, allocates k blocks of `size` bytes, and waits at its gate where it has one */
typedef struct { size_t size; int k; void *got[1024]; unsigned char *stack; int tls_inside; gate *g; _Atomic int ready; } job;
static __thread int tls_probe;
static void *job_body(void *arg) {
  job *j = (job *)arg;
  pa68_gc_thread_known();
  j->tls_inside = j->stack == NULL || ((unsigned char *)&tls_probe >= j->stack && (unsigned char *)&tls_probe < j->stack + STACK);
  for (int i = 0; i < j->k; i++) j->got[i] = pa68_gc_alloc(j->size, 1, 0);
  atomic_store(&j->ready, 1);
  if (j->g) gate_wait(j->g);
  return NULL;
}

/* ---- refusals (a child process each) ---- */
static void *unknown_small(void *a) { (void)a; (void)pa68_gc_alloc(48, 1, 0); return NULL; }
static void *unknown_large(void *a) { (void)a; (void)pa68_gc_alloc(100000, 1, 0); return NULL; }
static void *unknown_domain(void *a) { (void)a; (void)pa68_gc_alloc_in(1, 1000, 1, 0); return NULL; }
static void *known_small(void *a) { (void)a; pa68_gc_thread_known(); for (int i = 0; i < 1000; i++) (void)pa68_gc_alloc(48, 1, 0); return NULL; }
static void run_thread(void *(*f)(void *)) { pthread_t t; if (pthread_create(&t, NULL, f, NULL) != 0) _exit(98); pthread_join(t, NULL); }
static void c_cache(void) { pa68_gc_init(); pa68_gc_multi(); run_thread(unknown_small); }
static void c_large(void) { pa68_gc_init(); pa68_gc_multi(); run_thread(unknown_large); }
static void c_domain(void) { pa68_gc_init(); pa68_gc_multi(); run_thread(unknown_domain); }
static void c_single(void) { pa68_gc_init(); run_thread(unknown_small); int64_t v[6]; pa68_gc_threads(v); if (v[0] != 0) _exit(95); }   /* (not asked there: it takes no cache) */
static void c_known(void) { pa68_gc_init(); pa68_gc_multi(); run_thread(known_small); int64_t v[6]; pa68_gc_threads(v); if (v[1] != 1) _exit(97); }
static pthread_key_t later;
static void alloc_later(void *v) { (void)v; (void)pa68_gc_alloc(48, 1, 0); }
static void *known_then_later(void *a) { (void)a; pa68_gc_thread_known(); (void)pa68_gc_alloc(48, 1, 0); pthread_setspecific(later, (void *)1); return NULL; }
static void c_after(void) {
  pa68_gc_init(); pa68_gc_multi();   /* (the collector's key is made with the collector, before the test's) */
  (void)pa68_gc_alloc(48, 1, 0);
  if (pthread_key_create(&later, alloc_later) != 0) _exit(96);
  run_thread(known_then_later);
}
/* (the review of X229, F2) a thread that took no cache and allocates in a later destructor; and one whose first block is
   asked in the last round of the destructors (a key of the test's own that sets itself again three times) */
static void *known_idle_then_later(void *a) { (void)a; pa68_gc_thread_known(); pthread_setspecific(later, (void *)1); return NULL; }
static void c_after_idle(void) {
  pa68_gc_init(); pa68_gc_multi();
  if (pthread_key_create(&later, alloc_later) != 0) _exit(96);
  run_thread(known_idle_then_later);
}
static int round_n;
static void round_later(void *v) { (void)v; if (++round_n < 4) pthread_setspecific(later, (void *)1); else (void)pa68_gc_alloc(48, 1, 0); }
static void c_round4(void) {
  pa68_gc_init(); pa68_gc_multi();
  if (pthread_key_create(&later, round_later) != 0) _exit(96);
  run_thread(known_idle_then_later);
  if (round_n != 4) _exit(94);   /* (the C library ran fewer rounds: the case tried nothing) */
}
static int child(void (*f)(void), char *err, size_t n) {
  int p[2]; if (pipe(p) != 0) return -1;
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) { dup2(p[1], 2); close(p[0]); alarm(30); f(); _exit(0); }
  close(p[1]);
  size_t got = 0; ssize_t r;
  while (got + 1 < n && (r = read(p[0], err + got, n - 1 - got)) > 0) got += (size_t)r;
  err[got] = 0; close(p[0]);
  int st; waitpid(pid, &st, 0);
  return WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
}
static void part_refusals(void) {
  static const struct { const char *name; void (*f)(void); int status; const char *says; } cases[] = {
    { "an unknown thread's first cache", c_cache, 70, "a thread the runtime does not know allocated from the collector" },
    { "an unknown thread's large block", c_large, 70, "a thread the runtime does not know allocated from the collector" },
    { "an unknown thread's block of domain 1", c_domain, 70, "a thread the runtime does not know allocated from the collector" },
    { "an unknown thread on the path of one thread (not asked: it takes no cache, its end leaves nothing)", c_single, 0, NULL },
    { "an allocation behind the thread's end", c_after, 70, "a thread allocated from the collector after its end" },
    { "an allocation behind the end of a thread that took no cache", c_after_idle, 70, "a thread allocated from the collector after its end" },
    { "a first block in the last round of the destructors", c_round4, 70, "a thread allocated from the collector after its end" },
    { "a thread that takes part (the control)", c_known, 0, NULL },
  };
  for (size_t i = 0; i < sizeof cases / sizeof cases[0]; i++) {
    char err[2048]; int st = child(cases[i].f, err, sizeof err);
    CHECK(st == cases[i].status, "%s: status %d, %d expected (%s)", cases[i].name, st, cases[i].status, err);
    if (cases[i].says) CHECK(strstr(err, cases[i].says) != NULL && strstr(err, "F-implementation") != NULL, "%s: the message is \"%s\"", cases[i].name, err);
    else CHECK(err[0] == 0, "%s: it said \"%s\"", cases[i].name, err);
  }
  printf("threadend_test: refusals: %zu children, each with its status and message\n", sizeof cases / sizeof cases[0]);
}

/* ---- ends: a thread ends between collections ---- */
static int resident_pages(uintptr_t from, uintptr_t to) {   /* pages of [from, to) that exist */
  if (to <= from) return 0;
  size_t n = (to - from + PAGE - 1) / PAGE; unsigned char vec[GRANULE / PAGE + 1]; if (n > sizeof vec) return -1;
  if (mincore((void *)from, to - from, vec) != 0) return -1;
  int k = 0; for (size_t i = 0; i < n; i++) k += vec[i] & 1;
  return k;
}
static int cmp_ptr(const void *a, const void *b) { uintptr_t x = *(const uintptr_t *)a, y = *(const uintptr_t *)b; return x < y ? -1 : x > y; }
static int64_t pattern_changes;   /* bytes of the stacks of ended threads that a collection wrote */
static void end_range(size_t c) {   /* a class nobody has used: the thread's cache is a range, the rest of a new span */
  size_t size = c - 16, want = want_of(c), nblocks = GRANULE / c; int k = (int)(want / 2 > 1 ? want / 2 : 2);
  static job j; memset(&j, 0, sizeof j); j.size = size; j.k = k;
  counts c0 = counts_now(); int64_t b0 = heap_bytes(), a0 = heap_since();
  owned o; CHECK(start_owned(&o, job_body, &j), "no thread"); j.stack = o.stack;
  pthread_join(o.th, NULL);
  CHECK(j.tls_inside, "class %zu: the thread's storage does not lie in its stack (the pattern's test is void)", c);
  counts c1 = counts_now(); int64_t b1 = heap_bytes(), a1 = heap_since();
  CHECK(a1 - a0 == (int64_t)((size_t)k * c), "class %zu: allocated since the last collection grew by %lld for %zu in use", c, (long long)(a1 - a0), (size_t)k * c);
  uintptr_t base = (uintptr_t)j.got[0] - 16;
  for (int i = 0; i < k; i++) { CHECK((uintptr_t)j.got[i] == base + 16 + (uintptr_t)i * c, "class %zu: block %d of the range is not the next", c, i); keep(j.got[i]); }
  CHECK(base % GRANULE == 0, "class %zu: the range is not a new span's", c);
  CHECK(c1.reg == c0.reg, "class %zu: %lld caches registered behind the thread's end, %lld before it", c, (long long)c1.reg, (long long)c0.reg);
  CHECK(c1.ended == c0.ended + 1 && c1.waited == c0.waited, "class %zu: %lld caches given back, %lld behind a collection", c, (long long)(c1.ended - c0.ended), (long long)(c1.waited - c0.waited));
  CHECK(c1.ranged - c0.ranged == (int64_t)(nblocks - (size_t)k) && c1.listed == c0.listed, "class %zu: %lld blocks of ranges given back, %zu expected", c, (long long)(c1.ranged - c0.ranged), nblocks - (size_t)k);
  size_t paid = (want < nblocks ? want : nblocks) * c;
  CHECK(c1.bytes - c0.bytes == (int64_t)(paid - (size_t)k * c), "class %zu: %lld bytes taken off the account, %zu expected", c, (long long)(c1.bytes - c0.bytes), paid - (size_t)k * c);
  CHECK(b1 - b0 == (int64_t)((size_t)k * c), "class %zu: the heap's account grew by %lld for %zu in use", c, (long long)(b1 - b0), (size_t)k * c);
  uintptr_t behind = (base + (uintptr_t)k * c + PAGE - 1) & ~(uintptr_t)(PAGE - 1), end = base + nblocks * c;
  CHECK(resident_pages(behind, end) == 0, "class %zu: %d pages behind the thread's last block were written", c, resident_pages(behind, end));
  void *next = pa68_gc_alloc(size, 1, 0); keep(next);
  CHECK((uintptr_t)next == base + 16 + (uintptr_t)k * c, "class %zu: the next block is not the one behind the thread's last (%p, %p expected)", c, next, (void *)(base + 16 + (uintptr_t)k * c));
  memset(o.stack, 0xa5, STACK);
  collect();
  size_t ch = changed_bytes(o.stack, STACK, 0xa5); pattern_changes += (int64_t)ch;
  CHECK(ch == 0, "class %zu: a collection wrote %zu bytes into the storage of a thread that had ended", c, ch);
  behind = (base + (uintptr_t)(k + 1) * c + PAGE - 1) & ~(uintptr_t)(PAGE - 1);
  CHECK(resident_pages(behind, end) == 0, "class %zu: behind a collection %d pages behind the blocks in use were written", c, resident_pages(behind, end));
  munmap(o.stack, STACK);
}
static void end_list(size_t c) {   /* a class whose dropped blocks a collection put on the free list: the thread's cache is a list */
  size_t size = c - 16, want = want_of(c), made = 3 * want, m = 0; int k = (int)(want / 2 > 1 ? want / 2 : 2);
  void **dropped = (void **)malloc(made * sizeof *dropped), **again = (void **)malloc(made * sizeof *again);
  /* every tenth is kept, so that no span is empty (an empty span is given up whole, and its blocks are a range again) */
  for (size_t i = 0; i < made; i++) { void *p = pa68_gc_alloc(size, 1, 0); if (i % 10 == 0) keep(p); else dropped[m++] = p; }
  collect();   /* the others are free, on the class's list */
  static job j; memset(&j, 0, sizeof j); j.size = size; j.k = k;
  counts c0 = counts_now(); int64_t b0 = heap_bytes(), a0 = heap_since();
  owned o; CHECK(start_owned(&o, job_body, &j), "no thread"); j.stack = o.stack;
  pthread_join(o.th, NULL);
  counts c1 = counts_now(); int64_t b1 = heap_bytes(), a1 = heap_since();
  CHECK(a1 - a0 == (int64_t)((size_t)k * c), "class %zu: allocated since the last collection grew by %lld for %zu in use", c, (long long)(a1 - a0), (size_t)k * c);
  qsort(dropped, m, sizeof *dropped, cmp_ptr);
  for (int i = 0; i < k; i++) CHECK(bsearch(&j.got[i], dropped, m, sizeof *dropped, cmp_ptr) != NULL, "class %zu: the thread's block %d is not one of the dropped ones", c, i);
  CHECK(c1.reg == c0.reg, "class %zu: %lld caches registered behind the thread's end, %lld before it", c, (long long)c1.reg, (long long)c0.reg);
  CHECK(c1.ended == c0.ended + 1, "class %zu: %lld caches given back", c, (long long)(c1.ended - c0.ended));
  CHECK(c1.listed - c0.listed == (int64_t)(want - (size_t)k) && c1.ranged == c0.ranged, "class %zu: %lld blocks of lists given back, %zu expected", c, (long long)(c1.listed - c0.listed), want - (size_t)k);
  CHECK(c1.bytes - c0.bytes == (int64_t)((want - (size_t)k) * c), "class %zu: %lld bytes taken off the account, %zu expected", c, (long long)(c1.bytes - c0.bytes), (want - (size_t)k) * c);
  CHECK(b1 - b0 == (int64_t)((size_t)k * c), "class %zu: the heap's account grew by %lld for %zu in use", c, (long long)(b1 - b0), (size_t)k * c);
  /* the next m - k blocks of the class are the dropped ones the thread did not use, every one of them */
  for (size_t i = 0; i < m - (size_t)k; i++) again[i] = pa68_gc_alloc(size, 1, 0);
  qsort(again, m - (size_t)k, sizeof *again, cmp_ptr);
  size_t match = 0, a = 0;
  for (size_t i = 0; i < m; i++) {
    int used = 0; for (int q = 0; q < k; q++) used |= j.got[q] == dropped[i];
    if (used) continue;
    while (a < m - (size_t)k && (uintptr_t)again[a] < (uintptr_t)dropped[i]) a++;
    match += a < m - (size_t)k && again[a] == dropped[i];
  }
  CHECK(match == m - (size_t)k, "class %zu: of the %zu dropped blocks the thread did not use, %zu came back as the next ones", c, m - (size_t)k, match);
  memset(o.stack, 0xa5, STACK);
  collect();
  size_t ch = changed_bytes(o.stack, STACK, 0xa5); pattern_changes += (int64_t)ch;
  CHECK(ch == 0, "class %zu: a collection wrote %zu bytes into the storage of a thread that had ended", c, ch);
  munmap(o.stack, STACK); free(dropped); free(again);
}
static void part_ends(void) {
  static const size_t ranged[] = { 48, 192, 1024, 6144, 32768 }, listed[] = { 32, 96, 512, 4096, 24576 };
  counts c0 = counts_now();
  for (size_t i = 0; i < sizeof ranged / sizeof ranged[0]; i++) end_range(ranged[i]);
  for (size_t i = 0; i < sizeof listed / sizeof listed[0]; i++) end_list(listed[i]);
  counts c1 = counts_now();
  printf("threadend_test: ends: 10 threads ended between collections, %lld caches given back (%lld blocks of lists, %lld of ranges, %lld bytes off the account); "
         "%lld bytes of their stacks written by a collection\n", (long long)(c1.ended - c0.ended), (long long)(c1.listed - c0.listed), (long long)(c1.ranged - c0.ranged),
         (long long)(c1.bytes - c0.bytes), (long long)pattern_changes);
}

/* ---- during: a thread ends while another collects, inside a sweep, and while another holds the allocator's lock ---- */
static int armed_map, armed_unmap, hook_ran, hook_busy;
static void (*map_hook)(void);   /* (called inside the library's map, under the allocator's lock, where set) */
static gate *hook_gate; static pthread_t hook_thread;
static void hook(void) {   /* (inside an entry of the library: no call of the collector here) */
  hook_ran = 1; gate_open(hook_gate); ms_sleep(200);
  hook_busy = pthread_tryjoin_np(hook_thread, NULL) == EBUSY;
}
static void *t_map(void *ctx, size_t bytes) {
  (void)ctx;
  unsigned char *r = (unsigned char *)mmap(NULL, bytes + GRANULE, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (r == MAP_FAILED) return NULL;
  unsigned char *at = (unsigned char *)(((uintptr_t)r + GRANULE - 1) & ~(uintptr_t)(GRANULE - 1));
  if (at > r) munmap(r, (size_t)(at - r));
  if (r + bytes + GRANULE > at + bytes) munmap(at + bytes, (size_t)(r + bytes + GRANULE - (at + bytes)));
  if (armed_map) { armed_map = 0; hook(); }
  if (map_hook) { void (*h)(void) = map_hook; map_hook = NULL; h(); }
  return at;
}
static int t_unmap(void *ctx, void *p, size_t bytes) { (void)ctx; if (armed_unmap) { armed_unmap = 0; hook(); } munmap(p, bytes); return 0; }
static void t_fill(void *ctx, void *p, int byte, size_t n) { (void)ctx; memset(p, byte, n); }
static const pa_gc_domain_ops t_ops = { t_map, t_unmap, t_fill };
static void start_waiting(job *j, gate *g, pthread_t *th) {
  memset(j, 0, sizeof *j); gate_init(g); j->size = 80; j->k = 40; j->g = g;
  CHECK(pthread_create(th, NULL, job_body, j) == 0, "no thread");
  while (!atomic_load(&j->ready)) ms_sleep(1);
}
static int32_t libd;   /* the library domain of part_during, which part_fork uses again */
static void part_during(void) {
  static job j; gate g; pthread_t th;
  /* while the world is stopped and blocks are marked */
  start_waiting(&j, &g, &th);
  counts c0 = counts_now();
  pa68_gc_begin();
  gate_open(&g); ms_sleep(200);
  int busy = pthread_tryjoin_np(th, NULL) == EBUSY;
  counts cm = counts_now();
  pa68_gc_mark_words(roots, sizeof roots); pa68_gc_end();
  if (busy) pthread_join(th, NULL);
  counts c1 = counts_now();
  CHECK(busy && cm.ended == c0.ended, "a thread that ended while blocks were marked did not wait for the collection's end");
  CHECK(c1.ended == c0.ended + 1 && c1.waited == c0.waited + 1, "while blocks were marked: %lld given back, %lld behind a collection", (long long)(c1.ended - c0.ended), (long long)(c1.waited - c0.waited));
  CHECK(c1.reg == c0.reg - 1, "while blocks were marked: %lld caches registered, %lld before the end", (long long)c1.reg, (long long)c0.reg);
  /* inside the sweep: a library's block mapped by itself, freed by one collection, its entry taken, given back by the sweep behind which nobody has taken it for long enough */
  int32_t d = libd = pa68_gc_domain_new(&t_ops, NULL, 1 << 20, 1, 0);
  CHECK(d >= 2, "no library domain");
  void *p = pa68_gc_alloc_in(d, (size_t)5 << 20, 1, 0); CHECK(p != NULL, "no block of the library"); (void)p;
  start_waiting(&j, &g, &th);
  collect();
  uintptr_t taken[32]; size_t nt = pa68_gc_take_freed(d, taken, 32);
  CHECK(nt == 1, "%zu entries of the library's list, 1 expected", nt);
  hook_gate = &g; hook_thread = th; hook_ran = 0; hook_busy = 0;
  c0 = counts_now(); armed_unmap = 1;
  for (int k = 0; k < 20 && !hook_ran; k++) collect();
  if (hook_busy) pthread_join(th, NULL);
  c1 = counts_now();
  CHECK(hook_ran, "the sweep gave the library's block back without its unmap (the hook did not run)");
  if (!hook_ran) { gate_open(&g); pthread_join(th, NULL); }
  CHECK(hook_busy, "a thread that ended inside a sweep did not wait for the collection's end");
  CHECK(c1.ended == c0.ended + 1 && c1.waited == c0.waited + 1, "inside a sweep: %lld given back, %lld behind a collection", (long long)(c1.ended - c0.ended), (long long)(c1.waited - c0.waited));
  /* while another thread holds the allocator's lock: the map of a library's block, under it */
  start_waiting(&j, &g, &th);
  hook_gate = &g; hook_thread = th; hook_ran = 0; hook_busy = 0;
  c0 = counts_now(); armed_map = 1;
  void *q = pa68_gc_alloc_in(d, (size_t)5 << 20, 1, 0); keep(q);
  if (hook_busy) pthread_join(th, NULL);
  c1 = counts_now();
  CHECK(hook_ran, "the library was not asked to map (the hook did not run)");
  if (!hook_ran) { gate_open(&g); pthread_join(th, NULL); }
  CHECK(hook_busy, "a thread that ended while another held the allocator's lock did not wait for it");
  CHECK(c1.ended == c0.ended + 1 && c1.waited == c0.waited, "beside the lock: %lld given back, %lld behind a collection", (long long)(c1.ended - c0.ended), (long long)(c1.waited - c0.waited));
  printf("threadend_test: during: three threads ended while the world was stopped, inside a sweep and beside the allocator's lock; each waited %s\n", failures ? "(not all)" : "200 ms and more");
}

/* ---- idle: a thread that takes part and takes no cache ends while a collection runs: it does not wait (the review of
   X229, F2: its key's value is set where it becomes known, so its destructor runs, and finds nothing to give back) ---- */
static void *idle_body(void *a) { (void)a; pa68_gc_thread_known(); return NULL; }
static void part_idle(void) {
  counts c0 = counts_now();
  pa68_gc_begin();
  pthread_t th; CHECK(pthread_create(&th, NULL, idle_body, NULL) == 0, "no thread");
  struct timespec until; clock_gettime(CLOCK_REALTIME, &until); until.tv_sec += 5;
  int r = pthread_timedjoin_np(th, NULL, &until);
  counts cm = counts_now();
  pa68_gc_mark_words(roots, sizeof roots); pa68_gc_end();
  if (r != 0) pthread_join(th, NULL);
  counts c1 = counts_now();
  CHECK(r == 0, "a thread that took no cache did not end while a collection ran (it waited behind it)");
  CHECK(cm.reg == c0.reg && cm.ended == c0.ended && c1.ended == c0.ended && c1.waited == c0.waited,
        "a thread that took no cache moved the counts: %lld registered (%lld before), %lld given back (%lld), %lld behind a collection (%lld)",
        (long long)c1.reg, (long long)c0.reg, (long long)c1.ended, (long long)c0.ended, (long long)c1.waited, (long long)c0.waited);
  printf("threadend_test: idle: a thread that took part and took no cache ended while a collection ran, and gave nothing back\n");
}

/* ---- fork: the child of a fork has the forking thread alone (the review of X229, F3): its registry keeps that
   thread's cache only, and its collections write nothing into the copy of another thread's storage; and a fork while
   another thread holds the allocator's lock (a library's map, called under it) waits for it, so that the child's lock
   is free ---- */
static _Atomic int in_map;
static void hold_in_map(void) { atomic_store(&in_map, 1); ms_sleep(300); }
static void *maps_big(void *a) { (void)a; pa68_gc_thread_known(); map_hook = hold_in_map; (void)pa68_gc_alloc_in(libd, (size_t)5 << 20, 1, 0); return NULL; }
static void *forks_often(void *a) { (void)a; for (int k = 0; k < 200; k++) { pid_t p = fork(); if (p == 0) _exit(0); int st; waitpid(p, &st, 0); } return NULL; }
static void part_fork(void) {
  static job j; gate g; owned o;
  memset(&j, 0, sizeof j); gate_init(&g); j.size = 80; j.k = 40; j.g = &g;
  o.stack = NULL; CHECK(start_owned(&o, job_body, &j), "no thread");
  while (!atomic_load(&j.ready)) ms_sleep(1);
  (void)pa68_gc_alloc(2032, 1, 0);   /* (the main thread's cache is registered) */
  counts c0 = counts_now();
  fflush(stdout);
  pid_t pid = fork();
  if (pid == 0) {
    alarm(30);
    int64_t v[6]; pa68_gc_threads(v);
    int bad = v[0] != 1 ? 1 : 0;
    memset(o.stack, 0xa5, STACK);
    collect();
    if (changed_bytes(o.stack, STACK, 0xa5) != 0) bad |= 2;
    if (pa68_gc_alloc(80, 1, 0) == NULL) bad |= 4;
    _exit(bad);
  }
  int st; waitpid(pid, &st, 0);
  int code = WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
  CHECK(code == 0, "the child of a fork: status %d (1: not the forking thread's cache alone registered, %lld before the fork; 2: the copy of another thread's storage written by a collection)", code, (long long)c0.reg);
  gate_open(&g); pthread_join(o.th, NULL); munmap(o.stack, STACK);
  /* a fork while another thread holds the allocator's lock */
  atomic_store(&in_map, 0);
  pthread_t a; CHECK(pthread_create(&a, NULL, maps_big, NULL) == 0, "no thread");
  while (!atomic_load(&in_map)) ms_sleep(1);
  fflush(stdout);
  pid = fork();
  if (pid == 0) { alarm(10); int64_t v[6]; pa68_gc_threads(v); (void)pa68_gc_alloc(4080, 1, 0); _exit(0); }   /* (both take the lock) */
  waitpid(pid, &st, 0);
  code = WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
  pthread_join(a, NULL);
  CHECK(code == 0, "the child of a fork made while another thread held the allocator's lock: status %d (142: the lock was held in the child)", code);
  /* forks of several threads at once (X278): each lets go the lock that it took itself, and none is lost */
  fflush(stdout);
  pid = fork();
  if (pid == 0) { alarm(60); pthread_t t[64]; for (int k = 0; k < 64; k++) if (pthread_create(&t[k], NULL, forks_often, NULL)) _exit(1); for (int k = 0; k < 64; k++) pthread_join(t[k], NULL); _exit(0); }
  waitpid(pid, &st, 0); code = WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
  CHECK(code == 0, "threads that fork at once: status %d (142: they stood still)", code);
  printf("threadend_test: fork: the child keeps the forking thread's cache alone (%lld registered before the fork), writes nothing into another's storage, and finds the lock free\n", (long long)c0.reg);
}

/* ---- many: threads allocate, end and start while the main thread collects ---- */
enum { NT = 32, MAXLIVE = 192, ROUNDS = 300, SURV = 4096 };
typedef struct { uint64_t s; } rng;
static uint64_t next_r(rng *g) { g->s ^= g->s << 13; g->s ^= g->s >> 7; g->s ^= g->s << 17; return g->s; }
static size_t below(rng *g, size_t n) { return (size_t)(next_r(g) % n); }
typedef struct { void *p; size_t size; } blk;
typedef struct { blk live[MAXLIVE]; int nlive, in, gone, gone_at; uint64_t seed; pthread_t th; } worker;
static worker ws[NT];
static pthread_mutex_t wm = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t wcv = PTHREAD_COND_INITIALIZER;
static int running, parked, round_now; static _Atomic int stopping, finishing;
static blk surv[SURV]; static int nsurv;
static _Atomic long allocations, endings;
static uint64_t word_of(const void *p, size_t i) { return ((uint64_t)(uintptr_t)p * 0x9e3779b97f4a7c15ull) ^ (uint64_t)i; }
static void fill_block(void *p, size_t n) { uint64_t *w = (uint64_t *)p; size_t nw = n / 8; for (size_t i = 0; i < nw; i += (nw > 64 ? 61 : 1)) w[i] = word_of(p, i); if (nw) w[nw - 1] = word_of(p, nw - 1); }
static int block_ok(const void *p, size_t n) { const uint64_t *w = (const uint64_t *)p; size_t nw = n / 8; for (size_t i = 0; i < nw; i += (nw > 64 ? 61 : 1)) if (w[i] != word_of(p, i)) return 0; return nw == 0 || w[nw - 1] == word_of(p, nw - 1); }
static void safepoint(void) {
  if (!atomic_load(&stopping)) return;
  pthread_mutex_lock(&wm); parked++; pthread_cond_broadcast(&wcv);
  while (atomic_load(&stopping)) pthread_cond_wait(&wcv, &wm);
  parked--; pthread_mutex_unlock(&wm);
}
static size_t a_size(rng *g) { size_t k = below(g, 100); return k < 70 ? 8 + below(g, 600) : k < 95 ? 600 + below(g, 6000) : 33000 + below(g, 150000); }
static void *worker_body(void *arg) {
  worker *w = (worker *)arg; rng g = { w->seed };
  pa68_gc_thread_known();
  for (;;) {
    for (int b = 0; b < 64; b++) {
      size_t n = a_size(&g); void *p = pa68_gc_alloc(n, 1, 0); atomic_fetch_add(&allocations, 1);
      fill_block(p, n);
      if (w->nlive < MAXLIVE) w->live[w->nlive++] = (blk){ p, n };
      else w->live[below(&g, MAXLIVE)] = (blk){ p, n };
      if (below(&g, 3) == 0 && w->nlive > 0) { int i = (int)below(&g, (size_t)w->nlive); w->live[i] = w->live[--w->nlive]; }
      safepoint();
    }
    if (atomic_load(&finishing) || below(&g, 30) == 0) break;
  }
  /* it ends: a few of its blocks stay in use (the main thread holds them), the rest is dropped */
  pthread_mutex_lock(&wm);
  for (int i = 0; i < w->nlive && i < 8 && nsurv < SURV; i++) surv[nsurv++] = w->live[i];
  w->nlive = 0; w->in = 0; w->gone = 1; w->gone_at = round_now; running--; atomic_fetch_add(&endings, 1);
  pthread_cond_broadcast(&wcv); pthread_mutex_unlock(&wm);
  ms_sleep((int)below(&g, 4));   /* it takes part no more: its end may fall into a collection, beside a refill, beside another's end */
  return NULL;
}
static int cmp_blk(const void *a, const void *b) { uintptr_t x = (uintptr_t)((const blk *)a)->p, y = (uintptr_t)((const blk *)b)->p; return x < y ? -1 : x > y; }
static void start_worker(int i, uint64_t seed) {
  memset(&ws[i], 0, sizeof ws[i]); ws[i].seed = seed; ws[i].in = 1; running++;
  if (pthread_create(&ws[i].th, NULL, worker_body, &ws[i]) != 0) { ws[i].in = 0; running--; CHECK(0, "no thread"); }
}
static void part_many(void) {
  nroots = 0; memset(roots, 0, sizeof roots); collect();   /* what the parts before kept goes: the heap's account is then what the threads hold */
  CHECK(heap_bytes() == 0, "an empty heap holds %lld bytes", (long long)heap_bytes());
  counts c0 = counts_now();
  long started = 0, collections = 0, bad_blocks = 0, overlaps = 0, accounts = 0;
  static blk all[NT * MAXLIVE + SURV];
  pthread_mutex_lock(&wm);
  for (int i = 0; i < NT; i++) { start_worker(i, 0x9e3779b97f4a7c15ull * (uint64_t)(i + 7)); started++; }
  pthread_mutex_unlock(&wm);
  /* ROUNDS collections, and more (up to ten times as many) until a thread's end has fallen into one: under a heavy load
     the moments may keep apart for a while, and the part is to try that shape */
  for (int r = 0; r < ROUNDS || (r < 10 * ROUNDS && counts_now().waited == c0.waited); r++) {
    ms_sleep(1);
    pthread_mutex_lock(&wm);
    round_now = r;
    atomic_store(&stopping, 1);
    while (parked < running) pthread_cond_wait(&wcv, &wm);
    pa68_gc_begin();
    for (int i = 0; i < NT; i++) if (ws[i].in) for (int k = 0; k < ws[i].nlive; k++) pa68_gc_mark_words(&ws[i].live[k].p, sizeof(void *));
    for (int k = 0; k < nsurv; k++) pa68_gc_mark_words(&surv[k].p, sizeof(void *));
    pa68_gc_mark_words(roots, sizeof roots);
    pa68_gc_end(); collections++;
    int n = 0; size_t want = 0;
    for (int i = 0; i < NT; i++) if (ws[i].in) for (int k = 0; k < ws[i].nlive; k++) all[n++] = ws[i].live[k];
    for (int k = 0; k < nsurv; k++) all[n++] = surv[k];
    for (int k = 0; k < n; k++) if (!block_ok(all[k].p, all[k].size)) bad_blocks++;
    qsort(all, (size_t)n, sizeof *all, cmp_blk);
    for (int k = 0; k < n; k++) { if (k > 0 && all[k].p == all[k - 1].p) continue; want += charged(all[k].size); if (k > 0 && (uintptr_t)all[k - 1].p + all[k - 1].size > (uintptr_t)all[k].p) overlaps++; }
    if (heap_bytes() != (int64_t)want) accounts++;
    /* the threads that left before this round are joined (their ends may have waited behind this collection), and as many start */
    atomic_store(&stopping, 0); pthread_cond_broadcast(&wcv);
    pthread_mutex_unlock(&wm);
    for (int i = 0; i < NT; i++) if (ws[i].gone && ws[i].gone_at < r) {
      pthread_join(ws[i].th, NULL);
      if (nsurv > SURV - 64) { pthread_mutex_lock(&wm); nsurv = nsurv / 2; pthread_mutex_unlock(&wm); }
      pthread_mutex_lock(&wm); start_worker(i, 0x2545f4914f6cdd1dull * (uint64_t)(started + 3)); started++; pthread_mutex_unlock(&wm);
    }
  }
  atomic_store(&finishing, 1);
  for (int i = 0; i < NT; i++) pthread_join(ws[i].th, NULL);
  CHECK(c0.waited < counts_now().waited, "no thread's end fell into a collection: the part tried nothing of that");
  counts c1 = counts_now();
  CHECK(bad_blocks == 0, "%ld blocks in use lost their patterns", bad_blocks);
  CHECK(overlaps == 0, "%ld blocks in use overlap", overlaps);
  CHECK(accounts == 0, "%ld collections left an account that is not what is in use", accounts);
  CHECK(c1.reg == c0.reg, "%lld caches registered behind the threads' ends, %lld before them", (long long)c1.reg, (long long)c0.reg);
  CHECK(c1.ended - c0.ended == started, "%lld caches given back, %ld threads ended", (long long)(c1.ended - c0.ended), started);
  /* everything dropped: the heap holds nothing */
  nsurv = 0; collect();
  CHECK(heap_bytes() == 0, "an empty heap holds %lld bytes", (long long)heap_bytes());
  printf("threadend_test: many: %ld threads ended beside %ld collections and %ld allocations (%lld of them behind a collection), every block kept its pattern, the account held\n",
         started, collections, atomic_load(&allocations), (long long)(c1.waited - c0.waited));
}

int main(int argc, char **argv) {
  const char *what = argc > 1 ? argv[1] : "all";
  int all = !strcmp(what, "all");
  setvbuf(stdout, NULL, _IOLBF, 0);
  if (all || !strcmp(what, "refusals")) part_refusals();   /* (children first: no thread yet, no collector) */
  pa68_gc_init(); pa68_gc_multi();
  if (all || !strcmp(what, "ends")) part_ends();
  if (all || !strcmp(what, "during")) part_during();
  if (all || !strcmp(what, "idle")) part_idle();
  if (all || !strcmp(what, "fork")) { if (!libd) libd = pa68_gc_domain_new(&t_ops, NULL, 1 << 20, 1, 0); part_fork(); }
  if (all || !strcmp(what, "many")) part_many();
  if (failures) { printf("threadend_test: %d failures\n", failures); return 1; }
  printf("threadend_test ok\n");
  return 0;
}
