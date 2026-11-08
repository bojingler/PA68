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
/* the collector's roots (plan/g_design.md, D34): the active native frames of this thread by the dynamic chain (caller at 24, frame map
   at 32), the module and program frames by the emitted table, the data stack as words; the registered ranges the collector scans itself */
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
extern void pa68_gc_defer(void);
void pa_x_collect(void) {
  if (!pa_x_pool_quiescent()) { pa68_gc_defer(); return; }   /* R0.1: other workers hold or run tasks; their roots are not scanned yet (R0.3) */
  pa68_gc_begin();
  pa_x_pool_mark();
  for (const char *fp = (const char *)pa_gc_frame_top; fp; fp = *(const char *const *)(fp + 24)) pa_scan_frame(fp, *(const pa_map *const *)(fp + 32));
  for (int64_t k = 0; k < pa_native_global_count; k++) pa_scan_frame((const char *)pa_native_globals[2 * k], (const pa_map *)pa_native_globals[2 * k + 1]);
  pa68_gc_mark_words(pa_ds_base, (size_t)(pa_ds_top - pa_ds_base));
  pa68_gc_end();
}
int main(void) {
  pa_init(); pa_pos_hook = pa_pos; pa68rt_init();
  if (setjmp(pa_stop_jb) == 0) pa_native_entry();
  pa68_sys_flush(1); pa68_gc_report(); return pa_status;
}
