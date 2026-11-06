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
  static char b[600]; int64_t lo = 0, hi = pa_npos_count - 1, found = -1;
  while (lo <= hi) { int64_t mid = (lo + hi) / 2; if (pa_npos[mid][0] == node) { found = mid; break; } if (pa_npos[mid][0] < node) lo = mid + 1; else hi = mid - 1; }
  if (found < 0) return "?";
  b[0] = 0; pa_append_cstr(b, sizeof b, pa_unit_name[pa_npos[found][1]]); pa_append_cstr(b, sizeof b, ":");
  pa_append_int(b, sizeof b, pa_npos[found][2]); pa_append_cstr(b, sizeof b, ":"); pa_append_int(b, sizeof b, pa_npos[found][3]);
  return b;
}
extern void pa68rt_init(void);
int main(void) {
  pa_init(); pa_pos_hook = pa_pos; pa68rt_init();
  if (setjmp(pa_stop_jb) == 0) pa_native_entry();
  pa68_sys_flush(1); return pa_status;
}
