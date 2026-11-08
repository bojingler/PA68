/* pa68main.c - the program unit of a natively compiled program (E3): defines the state every translation unit
   shares (PA_PROGRAM), formats source positions from the table the native backend emits, and runs the program
   as the C backend's main does.  pa68nc links it with the program's object, libpa68rt.a and libpa68sys.a. */
#define PA_PROGRAM
#include "pa68rt.h"
extern void pa_native_entry(void);             /* emitted: the modules in order, then the program */
extern const int32_t pa_npos[][4];              /* emitted: (node, unit, line, column) sorted by node */
extern const int64_t pa_npos_count;
extern const char *const pa_unit_name[];        /* emitted: unit 0 is "?" */
static const char *pa_pos(int64_t node) {
  static __thread char b[600]; int64_t lo = 0, hi = pa_npos_count - 1, found = -1;   /* per worker: tasks format their paths */
  while (lo <= hi) { int64_t mid = (lo + hi) / 2; if (pa_npos[mid][0] == node) { found = mid; break; } if (pa_npos[mid][0] < node) lo = mid + 1; else hi = mid - 1; }
  if (found < 0) return "?";
  b[0] = 0; pa_append_cstr(b, sizeof b, pa_unit_name[pa_npos[found][1]]); pa_append_cstr(b, sizeof b, ":");
  pa_append_int(b, sizeof b, pa_npos[found][2]); pa_append_cstr(b, sizeof b, ":"); pa_append_int(b, sizeof b, pa_npos[found][3]);
  return b;
}
extern void pa68rt_init(void);
/* the collector's roots (plan/g_design.md, D34; R0.3): the pool's task records, every worker's native frames by its dynamic chain (caller
   at 24, frame map at 32) and its data stack as words, the module and program frames by the emitted table; the registered ranges the
   collector scans itself.  The world is stopped around the scan (pa_x_stop_world, rt/c/pa68par.c) */
extern const void *const pa_native_globals[];   /* emitted: (frame, map) pairs */
extern const int64_t pa_native_global_count;
typedef struct { int32_t off, words; const void *desc; } pa_map_entry;
typedef struct { int64_t n; pa_map_entry e[]; } pa_map;
static void pa_scan_frame(const char *fp, const pa_map *map) {
  for (int64_t k = 0; k < map->n; k++) {
    const pa_map_entry *e = &map->e[k];
    if (e->desc) pa68_gc_mark_value(fp + e->off, e->desc); else pa68_gc_mark_words(fp + e->off, (size_t)e->words * 8);
  }
}
void pa_x_collect(void) {
  if (!pa_x_stop_world()) return;   /* another worker collected while this one stopped, or the request is over */
  pa68_gc_begin();
  pa_x_pool_mark();
  void *ft; char *db, *dt;
  for (int w = 0; pa_x_worker_roots(w, &ft, &db, &dt); w++) {
    for (const char *fp = (const char *)ft; fp; fp = *(const char *const *)(fp + 24)) pa_scan_frame(fp, *(const pa_map *const *)(fp + 32));
    if (db) pa68_gc_mark_words(db, (size_t)(dt - db));
  }
  for (int k = 0; pa_x_fiber_roots(k, &ft, &db, &dt); k++) {   /* the suspended constituents of parallel clauses (R1) */
    for (const char *fp = (const char *)ft; fp; fp = *(const char *const *)(fp + 24)) pa_scan_frame(fp, *(const pa_map *const *)(fp + 32));
    if (db) pa68_gc_mark_words(db, (size_t)(dt - db));
  }
  for (int64_t k = 0; k < pa_native_global_count; k++) pa_scan_frame((const char *)pa_native_globals[2 * k], (const pa_map *)pa_native_globals[2 * k + 1]);
  pa68_gc_end();
  pa_x_resume_world();
}
int main(void) {
  pa_init(); pa_pos_hook = pa_pos; pa68rt_init();
  if (setjmp(pa_stop_jb) == 0) pa_native_entry();
  pa68_sys_flush(1); pa68_gc_report(); return pa_status;
}
