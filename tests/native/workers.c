/* workers.c - many threads that allocate a little each, at the collector's interface (rt/sys/src/gc.rs; X97, X240):
   what is resident of the collector's arenas is what they made, page for page, whatever the scheduler does.  Run by
   tests/tools/heapcost-check.py with PA68_GC=resident (the collector's own count of its arenas' resident pages, which
   tests/native/resident.c proves first).

   workers THREADS
   THREADS threads that take part in the collections (pa68_gc_thread_known) make blocks beside each other, in no order
   among them, in five steps with the main thread between them (a barrier; a collection runs with every thread
   waiting).  Every block is written whole, but a large block of 300 000 raw bytes of which one byte is written.
   1. Of every class but the one of 2048 bytes (twenty classes, 32 to 32 768 bytes with the header: the smallest, the
      largest, and those that do not divide a page among them) twice a refill's worth and one block more (a refill
      takes REFILL_BYTES, 32 KiB, of a class, at least four blocks): the thread pays for its range three times and uses
      one block of the third payment (of the largest class the ninth block takes a second span); and the large block.
   2. Every second block of the twenty classes dropped; a collection.  No span is left without a block: nothing is
      given back, nothing changes.
   3. As many blocks of each class made again as were dropped: the class's free list holds exactly that many, a refill
      takes a refill's worth of it, and every thread asks for one refill: all of them come from the list and lie where
      blocks lay, not a page is added.
   4. Every block of the classes of 1024 and 24 576 bytes dropped; a collection: their spans are empty and their
      granules lie free as used ones (kept: the collector gives back nothing yet).
   5. A refill's worth and one block more of the class of 2048 bytes, which nobody had: new spans, on the used granules
      (taken before zero pages), the second payment used for one block; and as many of the class of 48 bytes, whose list
      is empty: its range is the rest of a span carved before, which a collection gave back to its span.
   At every step the collector's count, at the most and now, must be the pages under every block ever made (its header
   and what was written: nothing is given back, so the pages of dropped blocks stay), worked out from the blocks'
   addresses; at step 3 those pages must be the ones of step 2.  What each step is there for: huge pages in the arenas,
   a span or a range written from end to end when it is taken (fresh, on a used granule, or the rest of a carved span),
   what a thread pays for written when it pays (the first payment or a later one), a large block written on every page:
   pages beyond those under the blocks; a cache that keeps more of its class's free list at a refill than a refill
   takes, or a refill that drops part of the list: in step 3 the threads that find the list empty take fresh blocks,
   which adds pages.  At 128 threads (the check's) the arenas mapped reach the fifth, past its first 128 MiB, and the
   program says so where they do not (fewer threads map fewer arenas).  None of it depends on how many
   processors the program has or in which order its threads run: the order decides which blocks a thread gets, never
   how many pages lie under them.
   Prints a line a step and, where every count is as made, "workers: ... every count as made; the report: N KiB at the
   most, M KiB at the end" last; ends with 1 otherwise. */
#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
extern void *pa68_gc_alloc(size_t size, uintptr_t layout, size_t count);
extern void pa68_gc_init(void), pa68_gc_begin(void), pa68_gc_end(void), pa68_gc_multi(void), pa68_gc_thread_known(void);
extern void pa68_gc_mark_words(const void *p, size_t n);
extern void pa68_gc_resident(int64_t *out), pa68_gc_memory(int64_t *out), pa68_gc_report(void);

#define PAGE 4096
#define REFILL 32768
#define CLASSES 20
static const size_t class_bytes[CLASSES] = { 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 3072, 4096, 6144, 8192, 12288, 16384, 24576, 32768 };
#define LATE 2048                    /* the class nobody has before step 5 */
#define DROPPED_A 1024               /* the classes dropped whole in step 4 */
#define DROPPED_B 24576
#define AGAIN 48                     /* the class whose carved spans step 5 takes ranges of */
#define LARGE_BYTES 300000
static int threads;
static size_t per;                   /* the most blocks a thread makes in all */
static uintptr_t **ever;             /* every block a thread made: its address, */
static size_t **written, **cls;      /* how many bytes were written into it, its class (0: the large block) */
static int **live;
static size_t *count;
static void **roots;
static pthread_barrier_t bar;
static int wrong = 0;

static size_t want(size_t bytes) { return REFILL / bytes < 4 ? 4 : REFILL / bytes; }
static void make(int t, size_t bytes, int large) {
  size_t asked = large ? LARGE_BYTES : bytes - 16;
  unsigned char *p = pa68_gc_alloc(asked, 1, 0);
  if (!p) { printf("WRONG: no block\n"); exit(1); }
  if (large) p[0] = 0x40 + t % 61; else memset(p, 0x40 + t % 61, asked);
  size_t k = count[t]++;
  ever[t][k] = (uintptr_t)p; written[t][k] = large ? 1 : asked; cls[t][k] = large ? 0 : bytes; live[t][k] = 1;
}
static void *body(void *a) {
  int t = (int)(intptr_t)a;
  pa68_gc_thread_known();
  for (int c = 0; c < CLASSES; c++) for (size_t k = 0; k < 2 * want(class_bytes[c]) + 1; k++) make(t, class_bytes[c], 0);
  make(t, 0, 1);
  pthread_barrier_wait(&bar);   /* 1 counted */
  { size_t k = 0; for (int c = 0; c < CLASSES; c++) for (size_t i = 0; i < 2 * want(class_bytes[c]) + 1; i++, k++) if (i % 2 == 1) live[t][k] = 0; }
  pthread_barrier_wait(&bar);   /* 2: the collection, every thread waiting */
  pthread_barrier_wait(&bar);
  for (int c = 0; c < CLASSES; c++) for (size_t i = 0; i < want(class_bytes[c]); i++) make(t, class_bytes[c], 0);
  pthread_barrier_wait(&bar);   /* 3 counted */
  for (size_t k = 0; k < count[t]; k++) if (cls[t][k] == DROPPED_A || cls[t][k] == DROPPED_B) live[t][k] = 0;
  pthread_barrier_wait(&bar);   /* 4: the collection */
  pthread_barrier_wait(&bar);
  for (size_t i = 0; i < want(LATE) + 1; i++) make(t, LATE, 0);
  for (size_t i = 0; i < want(AGAIN) + 1; i++) make(t, AGAIN, 0);
  pthread_barrier_wait(&bar);   /* 5 counted, then the report */
  pthread_barrier_wait(&bar);
  return NULL;
}
static int by_page(const void *a, const void *b) { uintptr_t x = *(const uintptr_t *)a, y = *(const uintptr_t *)b; return x < y ? -1 : x > y; }
static uintptr_t *pages; static size_t room = 0;
static size_t pages_under(void) {   /* the pages under every block made so far (its header and what was written), each once */
  size_t n = 0;
  for (int t = 0; t < threads; t++) for (size_t k = 0; k < count[t]; k++) n += (ever[t][k] + written[t][k] - 1) / PAGE - (ever[t][k] - 16) / PAGE + 1;
  if (n > room) { free(pages); room = n; pages = malloc(sizeof *pages * room); if (!pages) { printf("WRONG: no room to count\n"); exit(1); } }
  n = 0;
  for (int t = 0; t < threads; t++)
    for (size_t k = 0; k < count[t]; k++)
      for (uintptr_t q = (ever[t][k] - 16) / PAGE; q <= (ever[t][k] + written[t][k] - 1) / PAGE; q++) pages[n++] = q;
  qsort(pages, n, sizeof *pages, by_page);
  size_t once = n ? 1 : 0;
  for (size_t k = 1; k < n; k++) if (pages[k] != pages[k - 1]) once++;
  return once;
}
static void expect(const char *step, size_t under) {
  int64_t r[4], m[3]; pa68_gc_resident(r); pa68_gc_memory(m);
  int ok = r[0] == (int64_t)under * PAGE && r[1] == (int64_t)under * PAGE && r[3] == 0 && m[2] == 0;
  printf("%s: %lld pages resident now and %lld at the most, %zu under the blocks made (%s), %lld KiB of arenas mapped, %lld KiB given back\n",
         step, (long long)(r[1] / PAGE), (long long)(r[0] / PAGE), under, ok ? "as made" : "WRONG", (long long)(m[0] >> 10), (long long)(m[2] >> 10));
  if (!ok) wrong = 1;
}
static void collect(void) {
  size_t n = 0;
  for (int t = 0; t < threads; t++) for (size_t k = 0; k < count[t]; k++) if (live[t][k]) roots[n++] = (void *)ever[t][k];
  pa68_gc_begin(); pa68_gc_mark_words(roots, n * sizeof *roots); pa68_gc_end();
}

int main(int argc, char **argv) {
  if (argc != 2 || (threads = atoi(argv[1])) < 2) { fprintf(stderr, "usage: workers THREADS (two or more)\n"); return 2; }
  per = 1 + 2 * (want(LATE) + 1) + want(AGAIN);
  for (int c = 0; c < CLASSES; c++) per += 2 * want(class_bytes[c]) + 1 + want(class_bytes[c]);
  ever = calloc(threads, sizeof *ever); written = calloc(threads, sizeof *written); cls = calloc(threads, sizeof *cls); live = calloc(threads, sizeof *live); count = calloc(threads, sizeof *count);
  for (int t = 0; t < threads; t++) { ever[t] = calloc(per, sizeof **ever); written[t] = calloc(per, sizeof **written); cls[t] = calloc(per, sizeof **cls); live[t] = calloc(per, sizeof **live); }
  roots = malloc(sizeof *roots * (size_t)threads * per);
  pa68_gc_init(); pa68_gc_multi();
  pthread_barrier_init(&bar, NULL, threads + 1);
  pthread_attr_t at; pthread_attr_init(&at); pthread_attr_setstacksize(&at, (size_t)1 << 20);
  pthread_t *th = calloc(threads, sizeof *th);
  for (int t = 0; t < threads; t++) if (pthread_create(&th[t], &at, body, (void *)(intptr_t)t) != 0) { printf("WRONG: no thread\n"); return 1; }
  pthread_barrier_wait(&bar);
  size_t first = pages_under();
  expect("1 the blocks made", first);
  pthread_barrier_wait(&bar);   /* (the threads have dropped every second block) */
  collect();
  expect("2 every second block dropped, a collection", first);
  pthread_barrier_wait(&bar);
  pthread_barrier_wait(&bar);   /* (the threads have made as many again) */
  size_t third = pages_under();
  if (third != first) { printf("WRONG: the blocks made again lie on %zd pages where no block lay before (a cache that keeps more than a refill takes, or a list cut wrong: other threads took fresh blocks)\n", (ssize_t)third - (ssize_t)first); wrong = 1; }
  expect("3 as many made again as were dropped", third);
  pthread_barrier_wait(&bar);   /* (the threads have dropped two classes whole) */
  collect();
  expect("4 the classes of 1024 and 24576 bytes dropped whole, a collection", third);
  pthread_barrier_wait(&bar);
  pthread_barrier_wait(&bar);   /* (the threads have made a new class and a class again) */
  size_t fifth = pages_under();
  int64_t m[3]; pa68_gc_memory(m);
  if (threads >= 128 && m[0] <= (int64_t)480 << 20) { printf("WRONG: the blocks lie in four arenas or fewer (%lld KiB mapped): the test does not reach a fifth\n", (long long)(m[0] >> 10)); wrong = 1; }
  expect("5 a new class on used granules, ranges of carved spans, later payments", fifth);
  for (int t = 0; t < threads; t++)   /* the blocks still held are as they were written */
    for (size_t k = 0; k < count[t]; k++) if (live[t][k] && written[t][k] > 1) {
      unsigned char *b = (unsigned char *)ever[t][k];
      if (b[0] != 0x40 + t % 61 || b[written[t][k] - 1] != b[0]) { printf("WRONG: a block that was kept has changed\n"); wrong = 1; t = threads; break; }
    }
  if (wrong) printf("workers: A COUNT IS NOT AS MADE\n");
  else printf("workers: %d threads, %zu pages under their blocks, every count as made; the report: %lld KiB at the most, %lld KiB at the end\n",
              threads, fifth, (long long)((int64_t)fifth * PAGE >> 10), (long long)((int64_t)fifth * PAGE >> 10));
  fflush(stdout);
  pa68_gc_report();
  pthread_barrier_wait(&bar);
  for (int t = 0; t < threads; t++) pthread_join(th[t], NULL);
  return wrong;
}
