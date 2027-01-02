/* pa68web.c - the runtime of the browser configuration (W1, decision D128; doc/web.md): what the reference interpreter's C
   text and the runtime core ask of rt/c/pa68par.c, rt/c/pa68ffi.c and rt/c/pa68platform.c, for WebAssembly (wasm32-wasip1).

   There is one thread, no signal, no guard page, no second stack and no loader of libraries, and the C text never collects
   (doc/cabi/storage.md, "The heap and the collector").  So the pool is the user task alone: a DPAR FOR of the
   interpreter's own text (the optimiser, pa68run --opt) runs its iterations here, in order, as one worker runs the one
   chunk a loop has; a failure of the interpreter's own text ends the run with its line, as a failure outside every task
   does; nothing waits. A program the interpreter runs has its own tasks, constituents and futures in the interpreter
   (src/engine/interp.a68): none of them is a task of this runtime.

   Calls of C functions: the interpreter finds a program's C function among the symbols of the process (pa_x_ffi_lookup),
   and here there are none: a call fails at its position with the interpreter's line ("the C function ... is not among
   the symbols of the reference engine"), and a library of a link pragmat is not found.  So no C function is called and
   none calls back: the entries of the calls and the callbacks below are never reached, and say so if they are.  The value
   helper the interpreter asks for its reals, pa_x_ffi_nan_as, is pa68ffi.c's.  The platform record is the generic
   processor's (pa68platform.c's defaults where a system reports nothing).

   Nothing here is linked into another configuration: the native and C programs and the tools link pa68par.c, pa68ffi.c
   and pa68platform.c (the Makefile's web rules alone take this file). */
#include <stdint.h>
#include <string.h>
#include "pa68rt.h"

/* ---- the pool: one task, the user's ---- */
_Atomic int pa_writers = 0;        /* no C function runs beside the program here, and none calls it (a lent row is never copied for one) */
volatile int32_t pa_watching = 0;  /* no frame is watched: an event routine of the interpreter's own text would link pa_x_event_witness, which is not here */
void pa_x_pool_init(void) { }
void pa_x_cancel_poll_own(void) { }
void pa_x_cancel_poll(void) { }    /* (asked where pa_gc_pending is set, which nothing sets here: no collection, no cancellation) */
void pa_x_block_begin(void) { }    /* a wait of the runtime's own (a read of the standard input): nobody waits beside it */
void pa_x_block_end(void) { }
int pa_x_user_task(void (*body)(void)) { (void)body; return 0; }   /* no stack of its own: the caller runs the program */
void pa_x_frame_ends(void *fp) { (void)fp; }
void pa_x_long_copy(void *dst, const void *src, size_t n) { memcpy(dst, src, n); }
/* a failure of the interpreter's own text (a check of its C text, storage refused): the line, and the run ends with its status */
void pa_x_raise_text(int status, const char *text) {
  pa68_sys_flush(1); pa68_sys_write(2, (const uint8_t *)text, strlen(text));
  pa68_sys_exit(status);
}
/* the end of a run: a write the system refused is its failure F-transput (X121, D73), as pa68par.c says it */
int pa_x_end_output(int status) {
  int32_t code = 0; int32_t fd = pa68_sys_flush_end(&code);
  if (fd < 0 || status != 0) return status;
  uint8_t text[256]; int64_t n = pa68_sys_error_text(code, text, sizeof text - 1);
  if (n < 0) n = 0; if (n > (int64_t)sizeof text - 1) n = (int64_t)sizeof text - 1; text[n] = 0;
  char line[512]; line[0] = 0;
  pa_append_cstr(line, sizeof line, "pa68: error F-transput: ");
  if (fd == 1) pa_append_cstr(line, sizeof line, "the standard output");
  else { pa_append_cstr(line, sizeof line, "the file of descriptor "); pa_append_int(line, sizeof line, fd); }
  pa_append_cstr(line, sizeof line, " cannot be written: "); pa_append_cstr(line, sizeof line, (const char *)text);
  pa_append_cstr(line, sizeof line, "\n");
  pa_write_cstr(2, line);
  return 1;
}
/* DPAR FOR of the interpreter's own text: the one chunk of one worker, its iterations in order (Foundation 5.5: a
   conforming schedule); the body loops from index to last itself (src/backend/cgen.a68, the thunk of a DPAR FOR body) */
void pa_x_dpar_for(const pa_dpar_for_args *a) {
  if (a->count <= 0) return;
  pa_task t; memset(&t, 0, sizeof t);
  t.state = PA_FUT_RUNNING; t.kind = 2; t.run = a->run; t.env = a->env; t.args = a->args; t.node = a->node;
  t.control = a->from; t.index = 1; t.last = a->count; t.at = 1; t.by = a->by; t.es = a->es; t.results = a->results; t.worker = 0;
  a->run(&t);
}

/* ---- calls of C functions and callbacks: none here ---- */
static void never(const char *what) {
  char line[256]; line[0] = 0;
  pa_append_cstr(line, sizeof line, "pa68: error F-implementation: ");
  pa_append_cstr(line, sizeof line, what);
  pa_append_cstr(line, sizeof line, " was reached in the browser configuration, which calls no C function (an internal fault)\n");
  pa_x_raise_text(70, line);
}
#define NEVER(name) never(name); return 0
void *pa_x_cb_for_call(const pa_proc *routine, void *adapter, int32_t bridged, const void *pending, int64_t size) { (void)routine; (void)adapter; (void)bridged; (void)pending; (void)size; NEVER("a trampoline"); }
void pa_x_cb_end(void *stub) { (void)stub; never("the end of a trampoline"); }
int32_t pa_x_cb_enter(pa_cb_record *rec, pa_cb_bound *b) { (void)rec; (void)b; NEVER("a callback"); }
void pa_x_cb_leave(pa_cb_bound *b) { (void)b; never("the end of a callback"); }
void pa_x_cb_resume(void) { }      /* (asked where pa_cb_pend is set: never here) */
void pa_x_cb_doom(pa_cb_bound *b) { (void)b; never("a callback"); for (;;) { } }
int32_t pa_x_cb_ask(pa_cb_record *rec, void (*run)(void *), void *arg) { (void)rec; (void)run; (void)arg; NEVER("a callback"); }
int64_t pa_x_cb_served(pa_cb_record *rec) { (void)rec; NEVER("a callback"); }

/* the generic caller (rt/c/pa68ffi.c's entries, the C types of FOREIGNCALLS): no symbol is found and no library loads */
int64_t pa_x_ffi_lookup(int64_t unused) { (void)unused; return 0; }
int64_t pa_x_ffi_open(int64_t unused) { (void)unused; return 0; }
int64_t pa_x_ffi_loaded(int64_t unused) { (void)unused; return 0; }
/* the link of a program's libraries and holes before it runs (rt/c/pa68ffi.c's pa_x_ffi_link_*: the system's linker on
   the hosts that have one): there is no linker here.  A library of a link pragmat cannot be loaded (status 3, the
   reason below: the program is refused before it runs); the holes' symbols are taken as linked, and a call of one is
   refused at its position, as pa_x_ffi_lookup finds none */
static int libraries_named;
static const char no_linker[] = "the browser's engine loads no C library";
int64_t pa_x_ffi_link_begin(int64_t unused) { (void)unused; libraries_named = 0; return 0; }
int64_t pa_x_ffi_link_item(int64_t kind) { if (kind == 4) libraries_named = 1; return 0; }   /* (4: a library, FOREIGNCALLS.link_library_item) */
int64_t pa_x_ffi_link_run(int64_t unused) { (void)unused; return libraries_named ? 3 : 0; }
int64_t pa_x_ffi_open_error(int64_t k) { return k >= 0 && (uint64_t)k < sizeof no_linker - 1 ? (int64_t)(unsigned char)no_linker[k] : -1; }
int64_t pa_x_ffi_name(int64_t c) { (void)c; return 0; }
/* (X267) no C function runs here that could fail: nothing is kept for its message */
int64_t pa_x_ffi_places_begin(int64_t in_session) { (void)in_session; return 0; }
int64_t pa_x_ffi_place(int64_t node) { (void)node; return 1; }
int64_t pa_x_ffi_place_at(int64_t unused) { (void)unused; return 0; }
int64_t pa_x_ffi_place_name(int64_t node) { (void)node; return 0; }
int64_t pa_x_ffi_task(int64_t unused) { (void)unused; return 0; }
int64_t pa_x_ffi_held(int64_t fd, int64_t keep) { (void)fd; (void)keep; return 0; }
int64_t pa_x_ffi_held_char(int64_t c) { (void)c; return 0; }
int64_t pa_x_ffi_held_goes(int64_t fd, int64_t n) { (void)fd; (void)n; return 0; }
int64_t pa_x_ffi_held_done(int64_t unused) { (void)unused; return 0; }
int64_t pa_x_ffi_path(int64_t c) { (void)c; return 0; }
int64_t pa_x_ffi_begin(int64_t unused) { (void)unused; return 0; }
int64_t pa_x_ffi_serving_on(void) { return 0; }
int64_t pa_x_ffi_requests(void) { return 0; }
int64_t pa_x_ffi_served_call(void) { return 0; }
int64_t pa_x_ffi_wait_request(void) { NEVER("a wait for a callback"); }
int64_t pa_x_ffi_serve(void *entry) { (void)entry; return 0; }
int64_t pa_x_ffi_leave_served(int64_t unused) { (void)unused; return 0; }
/* (X212) a NaN as a format holds it: rt/c/pa68ffi.c's text (the interpreter asks it for every NaN of a binary32, FP8 or FP4 result) */
double pa_x_ffi_nan_as(double v, int64_t form) {
  if (v == v) return v;
  if (form == 1) return (double)(float)v;
  uint64_t u; memcpy(&u, &v, 8); u = (u & 0x8000000000000000ull) | 0x7ff8000000000000ull; memcpy(&v, &u, 8);
  return v;
}
/* (W1) the width of this host's addresses (FOREIGNCALLS: the bound of the interpreter's own rows) */
int64_t pa_x_ffi_address_bits(int64_t unused) { (void)unused; return (int64_t)(sizeof(void *) * 8); }
int64_t pa_x_ffi_storage(int64_t bytes) { (void)bytes; NEVER("storage lent to a C function"); }
int64_t pa_x_ffi_put_int(int64_t address, int64_t width, int64_t v) { (void)address; (void)width; (void)v; NEVER("storage lent to a C function"); }
int64_t pa_x_ffi_put_real(int64_t address, int64_t width, double v) { (void)address; (void)width; (void)v; NEVER("storage lent to a C function"); }
int64_t pa_x_ffi_put_long_real_double(int64_t address, double v) { (void)address; (void)v; NEVER("storage lent to a C function"); }
int64_t pa_x_ffi_put_long_real_parts(int64_t address, int64_t high, int64_t low, int64_t exponent, int64_t negative) { (void)address; (void)high; (void)low; (void)exponent; (void)negative; NEVER("storage lent to a C function"); }
int64_t pa_x_ffi_get_int(int64_t address, int64_t kind) { (void)address; (void)kind; NEVER("storage lent to a C function"); }
double pa_x_ffi_get_real(int64_t address, int64_t kind) { (void)address; (void)kind; NEVER("storage lent to a C function"); }
int64_t pa_x_ffi_get_long_real(int64_t address) { (void)address; NEVER("storage lent to a C function"); }
int64_t pa_x_ffi_int(int64_t v) { (void)v; NEVER("an argument of a C function"); }
int64_t pa_x_ffi_real(double v) { (void)v; NEVER("an argument of a C function"); }
int64_t pa_x_ffi_short_real(double v) { (void)v; NEVER("an argument of a C function"); }
int64_t pa_x_ffi_wide(int64_t low, int64_t high) { (void)low; (void)high; NEVER("an argument of a C function"); }
int64_t pa_x_ffi_long_real_double(double v) { (void)v; NEVER("an argument of a C function"); }
int64_t pa_x_ffi_long_real_parts(int64_t high, int64_t low, int64_t exponent, int64_t negative) { (void)high; (void)low; (void)exponent; (void)negative; NEVER("an argument of a C function"); }
int64_t pa_x_ffi_aggregate(int64_t address, int64_t bytes, int64_t align, int64_t class1, int64_t class2) { (void)address; (void)bytes; (void)align; (void)class1; (void)class2; NEVER("an argument of a C function"); }
int64_t pa_x_ffi_fits(int64_t unused) { (void)unused; NEVER("a call of a C function"); }
int64_t pa_x_ffi_high(int64_t unused) { (void)unused; NEVER("a result of a C function"); }
double pa_x_ffi_long_double(int64_t unused) { (void)unused; NEVER("a result of a C function"); }
int64_t pa_x_ffi_long_part(int64_t which) { (void)which; NEVER("a result of a C function"); }
int64_t pa_x_ffi_call_int_e(int64_t function, int64_t kind, void *entry) { (void)function; (void)kind; (void)entry; NEVER("a call of a C function"); }
double pa_x_ffi_call_real_e(int64_t function, int64_t kind, void *entry) { (void)function; (void)kind; (void)entry; NEVER("a call of a C function"); }
int64_t pa_x_ffi_call_wide_e(int64_t function, void *entry) { (void)function; (void)entry; NEVER("a call of a C function"); }
int64_t pa_x_ffi_call_long_real_e(int64_t function, void *entry) { (void)function; (void)entry; NEVER("a call of a C function"); }
int64_t pa_x_ffi_call_aggregate_e(int64_t function, int64_t address, int64_t class1, int64_t class2, void *entry) { (void)function; (void)address; (void)class1; (void)class2; (void)entry; NEVER("a call of a C function"); }
int64_t pa_x_ffi_start(int64_t function, int64_t form, int64_t kind, int64_t address, int64_t class1, int64_t class2) { (void)function; (void)form; (void)kind; (void)address; (void)class1; (void)class2; NEVER("a call of a C function"); }
int64_t pa_x_ffi_done(int64_t id) { (void)id; NEVER("a call of a C function"); }
int64_t pa_x_ffi_wait(int64_t id) { (void)id; NEVER("a call of a C function"); }
int64_t pa_x_ffi_take(int64_t id) { (void)id; NEVER("a call of a C function"); }
int64_t pa_x_ffi_drop(int64_t id) { (void)id; NEVER("a call of a C function"); }
int64_t pa_x_ffi_pass(int64_t of, int64_t to) { (void)of; (void)to; NEVER("a call of a C function"); }
int64_t pa_x_ffi_wrong_task(int64_t unused) { (void)unused; NEVER("a call of a C function"); }
int64_t pa_x_ffi_cb_new(int64_t id, int64_t n, int64_t rc1, int64_t rc2, int64_t rsize, int64_t ralign) { (void)id; (void)n; (void)rc1; (void)rc2; (void)rsize; (void)ralign; NEVER("a callback"); }
int64_t pa_x_ffi_cb_param(int64_t handle, int64_t k, int64_t c1, int64_t c2, int64_t size, int64_t align) { (void)handle; (void)k; (void)c1; (void)c2; (void)size; (void)align; NEVER("a callback"); }
int64_t pa_x_ffi_cb_offset(int64_t handle, int64_t k) { (void)handle; (void)k; NEVER("a callback"); }
int64_t pa_x_ffi_cb_stub(int64_t handle) { (void)handle; NEVER("a callback"); }
int64_t pa_x_ffi_cb_end(int64_t handle) { (void)handle; NEVER("a callback"); }
int64_t pa_x_ffi_cb_end_durable(int64_t handle) { (void)handle; NEVER("a callback"); }
int64_t pa_x_ffi_stub_expired(int64_t unused) { (void)unused; NEVER("a callback"); }

/* ---- the platform record (rt/c/pa68platform.c): the generic processor, as where a system reports nothing ---- */
int64_t pa68_platform_item(int64_t k) {
  static const int64_t rec[8] = { 64, 32768, 524288, 0, 1, 1, 0, 1 };   /* the line, three levels, their sharers, the processors */
  return k >= 1 && k <= 8 ? rec[k - 1] : 0;
}
