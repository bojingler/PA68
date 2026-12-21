/* resident.c - the collector's own count of the pages of its arenas that the system has resident (PA68_GC=resident,
   rt/sys/src/gc.rs, X240) against the pages this program has written: tests/tools/heapcost-check.py proves its
   instrument with it before it reads it, in each of three runs.  Run with PA68_GC=resident; prints a line a step and,
   where every count is the one worked out here, "resident: every count as written; the report: N KiB at the most, M
   KiB at the end" last, with the figures the collector's report must give on the standard error at the end.

   A block of 4080 bytes is one of the class of 4096 with its header, and lies on a page of its own (a span starts at
   a multiple of its size); the collector writes nothing else into an arena where only such blocks are made, and a
   large block of raw bytes has its header written and nothing else.  So the count is known, in pages, at every step:

   resident owe       the arenas mapped one after the other, the fourth reached and filled beyond its first 128 MiB
                      (360 MiB of blocks: the first three arenas have 32, 64 and 128), every count as written; the
                      blocks of every second granule dropped and three collections (nothing given back yet: what nobody
                      takes is given back only after eight); then large blocks of 300 000 bytes (two granules, which no free
                      granule holds: cut from the newest arena's zero pages) until the collector gives used granules
                      back for the zero pages taken (the owe rule, 4 MiB at a time, from inside the taking of the block
                      that reaches the 4 MiB, before that block's header is written): the most it saw holds the headers
                      of the blocks made before that one, which only the look before the giving back sees, and what is
                      resident now is less by what was given back (whole granules of written pages);
   resident collect   168 MiB of blocks (the third arena 72 MiB into it) made with no look after them; every second
                      granule dropped; collections until the collector gives back what nobody took through eight of
                      them (a collection's giving back, with the world stopped): the most is all that was written,
                      which only the look before that giving back saw, and what is resident now is less by what was
                      given back;
   resident fall      as collect; then two collections more, a look after each (what is idle goes on being given back):
                      the most stays all that was written and what is resident is less by all that was given back; then
                      blocks of a page made one by one, a look after every sixteen, first on the used granules kept free
                      (nothing is added) and then on the zero pages given back, until the count has risen again by a
                      quarter of what was given back: the most stays all that was written at every look (a most taken
                      where the count rises, or forgotten at a collection, is less);
   resident threads   sixteen threads that take part in the collections (their caches, ranges and refills under the
                      lock) make 512 blocks of a page each: the count as written, by the C entry under the lock; then
                      256 more each, and the report at the end, made while the threads wait (its own look, taken under
                      the lock where threads exist), says what was written. */
#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern void *pa68_gc_alloc(size_t size, uintptr_t layout, size_t count);
extern void pa68_gc_init(void), pa68_gc_begin(void), pa68_gc_end(void), pa68_gc_multi(void), pa68_gc_thread_known(void);
extern void pa68_gc_mark_words(const void *p, size_t n);
extern void pa68_gc_resident(int64_t *out), pa68_gc_memory(int64_t *out), pa68_gc_report(void);

#define PAGE 4096
#define GRANULE ((uintptr_t)1 << 18)
#define SMALL 43008           /* 672 granules of 64 blocks: 168 MiB, 72 MiB of it in the third arena (collect, fall) */
#define OWE 92160             /* 1440 granules: 360 MiB, 136 MiB of it in the fourth arena (owe) */
#define LARGE 64
#define THREADS 16
#define FIRST 512
#define SECOND 256
static int wrong = 0;
static void say_wrong(const char *what) { printf("WRONG: %s\n", what); wrong = 1; }
static void expect(const char *step, int64_t most, int64_t now) {
  int64_t r[4], m[3]; pa68_gc_resident(r); pa68_gc_memory(m);
  int ok = r[0] == most * PAGE && r[1] == now * PAGE && r[2] > 0 && r[3] == 0;
  printf("%s: %lld pages at the most, %lld now (%s %lld and %lld), %lld looks, %lld refused, %lld KiB of arenas mapped, %lld KiB given back%s\n",
         step, (long long)(r[0] / PAGE), (long long)(r[1] / PAGE), ok ? "as written:" : "WRONG: written", (long long)most, (long long)now,
         (long long)r[2], (long long)r[3], (long long)(m[0] >> 10), (long long)(m[2] >> 10), ok ? "" : " <-");
  if (!ok) wrong = 1;
}
static void **small, **more;
static int nsmall, nmore;
static void collect(void **held, size_t n) { pa68_gc_begin(); pa68_gc_mark_words(held, n * sizeof *held); if (nmore) pa68_gc_mark_words(more, nmore * sizeof *more); pa68_gc_end(); }
static void fill(int n, int64_t arenas) {
  int64_t m[3];
  nsmall = n;
  for (int k = 0; k < n; k++) { small[k] = pa68_gc_alloc(4080, 1, 0); memset(small[k], 0x41 + k % 7, 4080); }
  pa68_gc_memory(m);
  if (m[0] < arenas << 20) say_wrong("the blocks lie in fewer arenas than the run is to reach");
}
static void drop_every_second_granule(void) { for (int k = 0; k < nsmall; k++) if (((uintptr_t)small[k] / GRANULE) % 2 == 0) small[k] = NULL; }
static void kept_unchanged(void) {
  for (int k = 0; k < nsmall; k++) {
    unsigned char *b = small[k];
    if (b != NULL && (b[0] != 0x41 + k % 7 || b[4079] != b[0])) { say_wrong("a block that was kept has changed"); return; }
  }
}
static void last_line(int64_t most, int64_t now) {   /* the line the check compares with the collector's report */
  if (wrong) printf("resident: A COUNT IS NOT AS WRITTEN\n");
  else printf("resident: every count as written; the report: %lld KiB at the most, %lld KiB at the end\n", (long long)(most * PAGE >> 10), (long long)(now * PAGE >> 10));
  fflush(stdout);
  pa68_gc_report();
}

static int owe(void) {
  void **large = calloc(LARGE, sizeof *large); int64_t m[3];
  expect("nothing made", 0, 0);
  fill(OWE, 480);
  expect("92160 blocks of a page, four arenas", OWE, OWE);
  drop_every_second_granule();
  for (int c = 0; c < 3; c++) collect(small, OWE);
  pa68_gc_memory(m);
  if (m[2] != 0) say_wrong("the collections gave back: the test's premise (nothing given back yet) does not hold");
  expect("every second granule dropped, three collections", OWE, OWE);
  int n = 0;
  while (n < LARGE) { large[n++] = pa68_gc_alloc(300000, 1, 0); pa68_gc_memory(m); if (m[2] > 0) break; }
  if (m[2] == 0) say_wrong("large blocks made and nothing given back: the test does not reach the giving back");
  if (m[2] % (int64_t)GRANULE != 0) say_wrong("what was given back is no whole granules");
  char step[80]; snprintf(step, sizeof step, "%d large blocks, %lld KiB given back", n, (long long)(m[2] >> 10));
  expect(step, OWE + n - 1, OWE + n - m[2] / PAGE);
  kept_unchanged();
  last_line(OWE + n - 1, OWE + n - m[2] / PAGE);
  return wrong;
}

static int collect_back(int fall) {
  int64_t m[3];
  expect("nothing made", 0, 0);
  fill(SMALL, 224);   /* (no look here: the most must come from the look before the collection's giving back) */
  drop_every_second_granule();
  int c = 0;
  for (; c < 16; c++) { collect(small, SMALL); pa68_gc_memory(m); if (m[2] > 0) break; }
  if (m[2] == 0) say_wrong("sixteen collections and nothing given back: the test does not reach a collection's giving back");
  if (m[2] % (int64_t)GRANULE != 0) say_wrong("what was given back is no whole granules");
  char step[96]; snprintf(step, sizeof step, "43008 blocks, every second granule dropped, %d collections, %lld KiB given back", c + 1, (long long)(m[2] >> 10));
  expect(step, SMALL, SMALL - m[2] / PAGE);
  if (fall) {
    for (int k = 0; k < 2; k++) {   /* collections after a giving back: the most stays */
      collect(small, SMALL); pa68_gc_memory(m);
      snprintf(step, sizeof step, "a collection more, %lld KiB given back in all", (long long)(m[2] >> 10));
      expect(step, SMALL, SMALL - m[2] / PAGE);
    }
    int64_t r[4], low = SMALL - m[2] / PAGE, given = m[2] / PAGE, now = low; int rose = 0;
    while (nmore < SMALL) {   /* blocks made again: the count falls no more and rises; the most stays */
      more[nmore] = pa68_gc_alloc(4080, 1, 0); memset(more[nmore], 0x48, 4080); nmore++;
      if (nmore % 16 == 0) {
        pa68_gc_resident(r);
        if (r[0] != SMALL * PAGE || r[1] < now * PAGE || r[1] > r[0] || r[3] != 0) { printf("WRONG: after %d blocks made again: %lld pages at the most (%d written), %lld now (%lld at the look before)\n", nmore, (long long)(r[0] / PAGE), SMALL, (long long)(r[1] / PAGE), (long long)now); wrong = 1; break; }
        now = r[1] / PAGE;
        if (now >= low + given / 4) { rose = 1; break; }
      }
    }
    if (!rose && !wrong) say_wrong("the count did not rise again: the test does not reach a rise");
    pa68_gc_memory(m);
    snprintf(step, sizeof step, "%d blocks made again, the count risen by %lld pages", nmore, (long long)(now - low));
    expect(step, SMALL, now);
    kept_unchanged();
    last_line(SMALL, now);
    return wrong;
  }
  kept_unchanged();
  last_line(SMALL, SMALL - m[2] / PAGE);
  return wrong;
}

static pthread_barrier_t bar;
static void *held[THREADS][FIRST + SECOND];
static void *body(void *a) {
  int t = (int)(intptr_t)a;
  pa68_gc_thread_known();
  for (int k = 0; k < FIRST; k++) { held[t][k] = pa68_gc_alloc(4080, 1, 0); memset(held[t][k], 0x51, 4080); }
  pthread_barrier_wait(&bar);   /* the main thread counts */
  pthread_barrier_wait(&bar);
  for (int k = FIRST; k < FIRST + SECOND; k++) { held[t][k] = pa68_gc_alloc(4080, 1, 0); memset(held[t][k], 0x52, 4080); }
  pthread_barrier_wait(&bar);   /* the main thread reports */
  pthread_barrier_wait(&bar);
  return NULL;
}
static int threads(void) {
  pthread_t th[THREADS]; pthread_attr_t at; pthread_attr_init(&at); pthread_attr_setstacksize(&at, (size_t)1 << 20);
  pa68_gc_multi();
  pthread_barrier_init(&bar, NULL, THREADS + 1);
  for (int t = 0; t < THREADS; t++) if (pthread_create(&th[t], &at, body, (void *)(intptr_t)t) != 0) { say_wrong("no thread"); return 1; }
  pthread_barrier_wait(&bar);
  expect("sixteen threads, 512 blocks of a page each (the C entry under the lock)", THREADS * FIRST, THREADS * FIRST);
  pthread_barrier_wait(&bar);
  pthread_barrier_wait(&bar);
  last_line(THREADS * (FIRST + SECOND), THREADS * (FIRST + SECOND));   /* (no look before: the report's own) */
  pthread_barrier_wait(&bar);
  for (int t = 0; t < THREADS; t++) pthread_join(th[t], NULL);
  return wrong;
}

int main(int argc, char **argv) {
  if (argc != 2) { fprintf(stderr, "usage: resident owe|collect|fall|threads\n"); return 2; }
  small = calloc(OWE, sizeof *small); more = calloc(SMALL, sizeof *more);
  pa68_gc_init();
  if (!strcmp(argv[1], "owe")) return owe();
  if (!strcmp(argv[1], "collect")) return collect_back(0);
  if (!strcmp(argv[1], "fall")) return collect_back(1);
  if (!strcmp(argv[1], "threads")) return threads();
  fprintf(stderr, "usage: resident owe|collect|fall|threads\n"); return 2;
}
