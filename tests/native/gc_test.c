/* unit test of the collector (rt/sys/src/gc.rs, decision D34): layouts, interior pointers, marking by
   descriptor, the sweep, registered roots, the pending flag, churn under a bounded heap */
#define PA_PROGRAM 1
#include "pa68rt.h"
#include "pa68desc.h"
#include <stdio.h>
#include <string.h>
static const char *pa_pos(int64_t node) { (void)node; return "gc_test"; }
static int failures = 0;
#define CHECK(c) do { if (!(c)) { printf("gc_test: FAIL %s (line %d)\n", #c, __LINE__); failures++; } } while (0)

static const pa_desc d_int = { PA_K_INT, 8, 8, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "INT" };
static const pa_desc d_real = { PA_K_REAL, 8, 8, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "REAL" };
static const pa_desc d_rowreal = { PA_K_ROW, 40, 8, 1, 0, 0, &d_real, NULL, NULL, NULL, "[] REAL" };
static const pa_desc *const s_fields[] = { &d_int, &d_rowreal }; static const int32_t s_offsets[] = { 0, 8 };
static const pa_desc d_struct = { PA_K_STRUCT, 48, 8, 2, 0, 0, NULL, NULL, s_fields, s_offsets, "STRUCT (INT i, [] REAL r)" };
static const pa_desc d_refint = { PA_K_REF, 16, 8, 0, PA_F_FLAT | PA_F_SCOPE, 0, &d_int, NULL, NULL, NULL, "REF INT" };
static const pa_desc *const u_fields[] = { &d_int, &d_real, &d_refint };
static const pa_desc d_union = { PA_K_UNION, 24, 8, 3, PA_F_FLAT | PA_F_SCOPE, 8, NULL, NULL, u_fields, NULL, "UNION (INT, REAL, REF INT)" };

static void collect(void) { pa68_gc_begin(); pa68_gc_end(); }   /* the registered ranges are the only roots */
static void collect_words(const void *p, size_t n) { pa68_gc_begin(); pa68_gc_mark_words(p, n); pa68_gc_end(); }
static void collect_value(const void *p, const pa_desc *d) { pa68_gc_begin(); pa68_gc_mark_value(p, d); pa68_gc_end(); }

int main(void) {
  /* 1. unreachable blocks are freed, a rooted one stays */
  char *a[10]; for (int i = 0; i < 10; i++) a[i] = (char *)pa_heap_raw(100);
  char *keep = a[3];
  collect_words(&keep, sizeof keep);
  for (int i = 0; i < 10; i++) CHECK(pa68_gc_in_use(a[i]) == (i == 3));
  /* 2. an interior pointer keeps its block */
  char *s = (char *)pa_heap(48); char *mid = s + 24;
  collect_words(&mid, sizeof mid); CHECK(pa68_gc_in_use(s));
  /* 3. marking by descriptor: a structure in C memory whose row points at raw storage */
  struct { int64_t i; pa_row1 r; } sv; memset(&sv, 0, sizeof sv);
  sv.r.data = (char *)pa_heap_raw(80); char *other = (char *)pa_heap_raw(80);
  collect_value(&sv, &d_struct); CHECK(pa68_gc_in_use(sv.r.data)); CHECK(!pa68_gc_in_use(other));
  /* 4. a union is scanned by its tag */
  struct { int32_t tag; int32_t pad; pa_ref u; } uv; memset(&uv, 0, sizeof uv);
  char *cell = (char *)pa_heap_raw(8); uv.u.p = cell; uv.tag = 1;   /* INT: the payload is no pointer */
  collect_value(&uv, &d_union); CHECK(!pa68_gc_in_use(cell));
  cell = (char *)pa_heap_raw(8); uv.u.p = cell; uv.tag = 3;   /* REF INT */
  collect_value(&uv, &d_union); CHECK(pa68_gc_in_use(cell));
  /* 5. count values of a descriptor: the storage of a row of four names */
  pa_ref *refs = (pa_ref *)pa_heap_d(&d_refint, 4, sizeof(pa_ref)); char *cells[5];
  for (int i = 0; i < 5; i++) cells[i] = (char *)pa_heap_raw(8);
  for (int i = 0; i < 4; i++) refs[i].p = cells[i];
  pa_ref *root = refs; collect_words(&root, sizeof root);
  for (int i = 0; i < 4; i++) CHECK(pa68_gc_in_use(cells[i]));
  CHECK(!pa68_gc_in_use(cells[4])); CHECK(pa68_gc_in_use(refs));
  /* 6. large blocks, reached through an interior pointer */
  char *big = (char *)pa_heap_raw(1 << 20), *big2 = (char *)pa_heap_raw(3 << 20); char *keep2 = big2 + 12345;
  collect_words(&keep2, sizeof keep2); CHECK(!pa68_gc_in_use(big)); CHECK(pa68_gc_in_use(big2)); CHECK(pa68_gc_in_use(big2 + (3 << 20) - 1));
  /* 7. words inside a WORDS block are followed, a RAW block hides them */
  char **w = (char **)pa_heap(16); char *t1 = (char *)pa_heap_raw(8); w[0] = t1;
  char **r = (char **)pa_heap_raw(16); char *t2 = (char *)pa_heap_raw(8); r[0] = t2;
  { void *two[2] = { w, r }; collect_words(two, sizeof two); }
  CHECK(pa68_gc_in_use(t1)); CHECK(!pa68_gc_in_use(t2)); CHECK(pa68_gc_in_use(w)); CHECK(pa68_gc_in_use(r));
  /* 8. registered ranges are roots */
  static char *reg; reg = (char *)pa_heap_raw(8); pa68_gc_root_range(&reg, sizeof reg); collect(); CHECK(pa68_gc_in_use(reg));
  /* 9. the pending flag: 16 MiB of allocation raise it, a collection clears it */
  pa_gc_pending = 0; for (int i = 0; i < 20; i++) pa_heap_raw(1 << 20);
  CHECK(pa_gc_pending == 1); collect(); CHECK(pa_gc_pending == 0);
  /* 10. churn: about 1.6 GiB of unreachable blocks of mixed sizes, collected when the flag says so, stay under 64 MiB */
  for (int i = 0; i < 1 << 20; i++) { size_t n = (i % 7 == 0) ? 8000 : (i % 3 == 0) ? 1000 : 24; pa_heap_raw(n); if (pa_gc_pending) collect(); }
  collect();
  int64_t st[4]; pa68_gc_stats(st);
  CHECK(st[0] > 50); CHECK(st[1] < (1 << 20)); CHECK(st[2] < (64 << 20)); CHECK(st[3] > (int64_t)1500 << 20);
  /* 11. a recycled block comes back zeroed */
  char *z = (char *)pa_heap_raw(64); memset(z, 0xAB, 64); collect();
  char *z2 = (char *)pa_heap_raw(64); int zeros = 1; for (int k = 0; k < 64; k++) zeros &= z2[k] == 0;
  CHECK(zeros); CHECK(pa68_gc_in_use(reg));
  printf("gc_test: %s (%lld collections, peak %lld KiB)\n", failures ? "FAILED" : "ok", (long long)st[0], (long long)st[2] >> 10);
  return failures != 0;
}
