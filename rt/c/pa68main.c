/* pa68main.c - the program unit of a natively compiled program (E3): defines the state every translation unit
   shares (PA_PROGRAM), registers the position and globals tables the native backend emits with the runtime's unit
   registry (rt/c/pa68native.c) and runs the program as the C backend's main does.  pa68nc links it with the
   program's object, libpa68rt.a and libpa68sys.a.  Compiled with -DPA_HOST it defines the state only: pa68host.o,
   the JIT host's program unit (plan/x6_design.md X6b), whose units register themselves when loaded. */
#define PA_PROGRAM
#include "pa68rt.h"
#ifdef PA_HOST
int pa_jit_host_apart = 1;   /* (X158) the bootstrap compiler's host compiles an input in code and storage of its own: rt/c/pa68jit.c */
#endif
#ifndef PA_HOST
extern void pa_native_entry(void);             /* emitted: the modules in order, then the program */
extern const int32_t pa_npos[][4];              /* emitted: (node, unit, line, column) sorted by node */
extern const int64_t pa_npos_count;
extern const char *const pa_unit_name[];        /* emitted: unit 0 is "?" */
extern const void *const pa_native_globals[];   /* emitted: (frame, map) pairs */
extern const int64_t pa_native_global_count;
extern void pa68rt_init(void);
static void user_task(void) { if (setjmp(pa_stop_jb) == 0) pa_native_entry(); }   /* (X210) the user task, on a stack of its own */
extern uint8_t pa_native_collects;   /* (V7b, the review's F7: rt/c/pa68par.c) */
int main(void) {
  pa_native_collects = 1;   /* (native code collects: the layer of devices may) */
  pa_init(); pa_x_register_unit(pa_native_globals, pa_native_global_count, pa_npos, pa_npos_count, pa_unit_name); pa_pos_hook = pa_x_pos; pa68rt_init();
  if (!pa_x_user_task(user_task)) { if (setjmp(pa_stop_jb) == 0) pa_native_entry(); }   /* (X210) where no main stack is in force, as before */
  int st = pa_x_end_output(pa_status); pa68_gc_report(); return st;   /* (X121) a refused write of the output is the run's failure */
}
#endif
