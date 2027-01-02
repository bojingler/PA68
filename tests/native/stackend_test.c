/* stackend_test.c - (X203) where a stack ends, as the runtime's handler of a fault asks it (stack_fault in
   rt/c/pa68par.c): a fault is the end of a stack only in the guard of the stack in use.  One case a run, named by the
   argument; tests/tools/stackend-check.py runs each in a process of its own and judges how it ended:
     main-recurse     a recursion on the main thread: the failure resource exhaustion (status 71)
     main-near        a readable page mapped half the kernel's gap (1 MiB) below where the limit lets the main thread's
                      stack end, then a recursion: the kernel keeps its gap from that page, so the stack ends half a
                      gap ABOVE the limit's end, and that is the end too: 71
     main-above       a protected page mapped just above the main thread's stack and touched (the stack pointer lies
                      within a mebibyte below it): the system's fault (SIGSEGV), not the end of the stack; exit 3 where
                      the page cannot be mapped there ("not tried")
     main-touch       a page of the main thread's own stack a few kilobytes above its stack pointer protected and
                      touched: SIGSEGV
     worker-recurse   a future that recurses, run by a worker (PA68_WORKERS=4): 71
     worker-touch     the same protected page above the stack pointer in a future a worker runs: SIGSEGV
     inplace-recurse  a future that recurses, awaited on the main thread with one worker (it runs there in place): 71
     fiber-recurse    a constituent of a parallel clause that recurses: 71, the constituent's line
     fiber-touch      the protected page above the stack pointer in a constituent: SIGSEGV
   (Above a worker's stack lie its thread's own records, above a fiber's other mappings that the system merges with it:
   a page there cannot be had for the test; a page of the stack's own above the stack pointer is the same case for
   the handler, which took any fault within a mebibyte above the stack pointer for the end before X203.)
   The recursions are C functions with a frame of a few kilobytes: the C compiler probes larger frames itself.

   (X203b, D115) Where the end of a stack is a task's failure.  The functions marked CODE lie in the section pa68code,
   which main registers as the program's compiled code (as the C emitter's main does); every other function of this
   file is runtime or foreign code to the handler.  A case that recovers runs as a compiled session runs an input
   (pa_x_session_begin: the user task's failure comes back to pa_stop_jb) and says "recovered" with the status:
     task-inplace     a future in compiled code that recurses, awaited with one worker (run in place on the main
                      thread): its failure, with the task path and the AWAIT's note, recovered with status 71
     task-worker      the same with four workers, the future run by a worker
     task-twice       two such futures one after the other on the main thread: both recovered (SIGSEGV unblocked again)
     worker-twice     two such futures run by the one worker of two, one after the other: both recovered
     fp-state         the future leaves eight values on the x87 stack and MXCSR rounding toward zero before it recurses:
                      behind the recovery the x87 stack is empty, MXCSR its default, and arithmetic right
     fiber-task       a constituent of a PAR awaits such a future, run in place on the constituent's stack: the failure
                      names the constituent's stack and comes through the constituent, recovered
     fiber-input      the same in an input of a session, which goes on behind it
     fiber-halted     both constituents of a PAR are halted at a DOWN, in a session and outside an input: the deadlock is told
                      once, recovered
     halted-input     the same in an input of a session, which goes on behind it
     session-input    an input's user task in compiled code recurses: the input fails (the landing pa_x_input_exhausted
                      writes the line), recovered with 71, and the session goes on
     give-back        sixteen such futures with four workers, all recovered: afterwards the stacks they ended are given
                      back (the resident set is printed for the checker to bound)
     poll-room        a future on a worker recurses in compiled code to half the runtime's room above its stack's end,
                      then polls as compiled code through C does (pa_x_cancel_poll, a poll pending): the poll's entry is
                      the end of the stack, recovered (the runtime's frames below it would have met the end inside the
                      runtime)
     collect-room     the same with the native poll, pa_x_collect
     poll-band-main   the same on the main thread (one worker: the future runs there in place): recovered
     poll-clear-main  a poll 128 KiB above the main thread's true end: no end, the poll returns (the room is counted from
                      where the stack truly ends, not from the band of X203 around it, and it is smaller than that)
     main-end         an input's recursion ends the main thread's stack: recovered, and where it ended lies within a few
                      kilobytes below the true end the runtime read from the system's map
     near-end         the same with a readable page mapped half the kernel's gap below the limit's end (before the
                      runtime starts): the true end is a gap above that page, and the stack ends there
     landing-room     an input recurses to 8 KiB above the end and awaits a future (run in place there): the AWAIT's
                      entry is the end of the input's stack, recovered with the input's path; the future never begins
                      (its landing would have had no room)
     landing-band     the same at three quarters of the runtime's room
     group-room       the same at 8 KiB with the begin of a group (its units would run in place at the spawn and join)
     loop-room        the same with a parallel loop (its creator runs the first chunk)
     user-room        the user task of a program (no session) at 8 KiB above the end awaits a future: the program ends
                      there with the user task's line (the future never begins)
     session-parked   an input in compiled code begins a call that may wait (pa_x_block_begin: the main thread parked)
                      and its stack ends before the call: recovered, the park given back, the count of active workers
                      as before
     parked-other     the main thread inside such a call while a worker's task ends its stack: the main thread's park
                      is left as it is (the handler gives back only its own thread's)
     end-alloc        a future on a worker sets the allocator forbidden on its thread and recurses outside the
                      program's code: the program ends (71) and nothing is allocated on the way out
   and a case that must end the program, with status 71, where unwinding is not safe:
     in-runtime       the future's compiled code calls a function outside it (runtime or foreign code) that recurses
     in-runtime-worker  the same on a worker
     with-lock        the future recurses in compiled code while it holds the pool's lock (pa_x_test_with_pool_lock)
     open-group       the future begins a group, spawns a unit, and recurses before the join
     user-task        the user task recurses in compiled code, not in a session: Report code, the line names "main"
     session-between  in a session but outside an input (the session's own work): the program ends
     helper           a constituent's call of C that may wait (pa_x_block_begin): compiled code on the helper thread, on
                      the constituent's stack, recurses: the constituent's line, the program ends */
#define _GNU_SOURCE
#define PA_PROGRAM
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <time.h>
#include <setjmp.h>
#include <stdatomic.h>
#include <pthread.h>
#include "pa68rt.h"

static const char *hook_pos(int64_t node) { static __thread char b[32]; snprintf(b, sizeof b, "h:%lld", (long long)node); return b; }

static __attribute__((noinline)) int64_t down(int64_t n) {   /* a recursion without an end, a few kilobytes a frame */
  volatile char room[3000]; room[0] = (char)n; room[sizeof room - 1] = (char)n;
  return down(n + 1) + room[0] + room[sizeof room - 1];
}
/* the mapping that holds the address p: [lo, hi) and the start of the next mapping above (0: none) */
static int mapping_of(uintptr_t p, uintptr_t *lo, uintptr_t *hi, uintptr_t *next, char *next_perms) {
  FILE *f = fopen("/proc/self/maps", "r"); if (!f) return 0;
  char line[512]; int found = 0; *next = 0;
  while (fgets(line, sizeof line, f)) {
    unsigned long s, e; char perms[8] = "";
    if (sscanf(line, "%lx-%lx %7s", &s, &e, perms) != 3) continue;
    if (found) { *next = s; memcpy(next_perms, perms, 5); break; }
    if (p >= s && p < e) { *lo = s; *hi = e; found = 1; }
  }
  fclose(f); return found;
}
/* touches the page just above the mapping that holds the caller's stack, protected: exit 3 where it cannot be had */
static void touch_above(void) {
  volatile char here = 0; uintptr_t lo, hi, next; char perms[8] = "";
  if (!mapping_of((uintptr_t)&here, &lo, &hi, &next, perms)) { puts("not tried: no mapping holds the stack"); exit(3); }
  volatile char *page = (volatile char *)hi;
  if (next == hi) {
    if (perms[0] != '-' || perms[1] != '-') { printf("not tried: the page above the stack is mapped (%s)\n", perms); exit(3); }
  } else {
    void *m = mmap((void *)hi, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (m != (void *)hi) { puts("not tried: the page above the stack cannot be mapped"); exit(3); }
  }
  fprintf(stderr, "touching the page above the stack, %ld bytes above the stack pointer\n", (long)(hi - (uintptr_t)&here));
  prctl(PR_SET_DUMPABLE, 0);   /* (the fault that follows is the case's outcome: no core) */
  (void)page[0];
  puts("the page above the stack could be read"); exit(4);
}

/* protects a page of the caller's own stack a few kilobytes above its stack pointer (frames the caller never returns
   to) and touches it: a protected page within a mebibyte above the stack pointer that is not the stack's end */
static void touch_protected_above_sp(void) {
  volatile char here = 0; uintptr_t page = ((uintptr_t)&here + 8192 + 4095) & ~(uintptr_t)4095;
  if (mprotect((void *)page, 4096, PROT_NONE) != 0) { puts("not tried: mprotect refused"); exit(3); }
  fprintf(stderr, "touching a protected page %ld bytes above the stack pointer\n", (long)(page - (uintptr_t)&here));
  prctl(PR_SET_DUMPABLE, 0);
  (void)*(volatile char *)page;
  puts("the protected page could be read"); exit(4);
}
static __attribute__((noinline)) void deeper_touch(void) {   /* 64 kilobytes down first: the page above lies inside the stack's mapping */
  volatile char pad[65536]; pad[0] = 1; pad[sizeof pad - 1] = 1; touch_protected_above_sp(); (void)pad[0];
}
/* a readable page half a gap below the end that the C library names for the main thread's stack (its limit) */
static void map_near_end(void) {
  pthread_attr_t a; void *addr; size_t size;
  if (pthread_getattr_np(pthread_self(), &a) != 0 || pthread_attr_getstack(&a, &addr, &size) != 0) { puts("not tried: the stack's end is not known"); exit(3); }
  uintptr_t page = ((uintptr_t)addr - ((uintptr_t)512 << 10)) & ~(uintptr_t)4095;
  if (mmap((void *)page, 4096, PROT_READ, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0) != (void *)page) { puts("not tried: no page can be mapped below the stack's end"); exit(3); }
  fprintf(stderr, "a readable page mapped %ld bytes below the end the limit gives the stack\n", (long)((uintptr_t)addr - page));
}
static void fut_recurse(pa_fut *f) { (void)f; down(1); }
static void fut_touch(pa_fut *f) { (void)f; deeper_touch(); }
static void con_recurse(pa_frame *link) { (void)link; down(1); }
static void con_touch(pa_frame *link) { (void)link; deeper_touch(); }
static void con_noop(pa_frame *link) { (void)link; }

/* ---- (X203b) compiled code, and the cases where its stack ends ---- */
#define CODE __attribute__((section("pa68code"), noinline))
extern char __start_pa68code[], __stop_pa68code[];
extern void pa_x_code_ranges(const void *, const void *);
extern void pa_x_session_begin(void);
extern void pa_x_input_running(int);
extern void pa_x_input_exhausted(void);
extern void pa_x_session_reset(void *frame_top, int path_len);
extern void pa_x_test_with_pool_lock(void (*f)(void));
extern void pa_x_test_stack_facts(uintptr_t *end, uintptr_t *ended_at, uintptr_t *room);
extern void pa_x_test_park(int *parked, int *active);
static uintptr_t stack_end(void) { uintptr_t e, a, r; pa_x_test_stack_facts(&e, &a, &r); return e; }
static uintptr_t stack_room(void) { uintptr_t e, a, r; pa_x_test_stack_facts(&e, &a, &r); return r; }
/* (X203b, F6) the allocator, watched: a case forbids it on one thread (the program's end from the handler must allocate
   nothing: the thread may have been inside the allocator, holding its lock) */
extern void *__libc_malloc(size_t), *__libc_calloc(size_t, size_t), *__libc_realloc(void *, size_t);
static _Atomic int forbid = 0; static pthread_t forbid_on;
static void forbidden(void) { static const char m[] = "allocated at the end\n"; (void)!write(2, m, sizeof m - 1); _exit(99); }
static int forbidden_here(void) { return atomic_load(&forbid) && pthread_equal(pthread_self(), forbid_on); }
void *malloc(size_t n) { if (forbidden_here()) forbidden(); return __libc_malloc(n); }
void *calloc(size_t a, size_t b) { if (forbidden_here()) forbidden(); return __libc_calloc(a, b); }
void *realloc(void *p, size_t n) { if (forbidden_here()) forbidden(); return __libc_realloc(p, n); }
static volatile pthread_t ran_on[16]; static _Atomic int ran_n = 0;
CODE static int64_t code_down(int64_t n) {
  volatile char room[3000]; room[0] = (char)n; room[sizeof room - 1] = (char)n;
  return code_down(n + 1) + room[0] + room[sizeof room - 1];
}
static __attribute__((noinline)) int64_t foreign_down(int64_t n) {   /* outside pa68code: runtime or foreign code to the handler */
  volatile char room[3000]; room[0] = (char)n; room[sizeof room - 1] = (char)n;
  return foreign_down(n + 1) + room[0] + room[sizeof room - 1];
}
CODE static void code_fut_down(pa_fut *f) { (void)f; ran_on[atomic_fetch_add(&ran_n, 1) & 15] = pthread_self(); code_down(1); }
CODE static void code_fut_fp(pa_fut *f) {
  (void)f; uint32_t rz = 0x7f80; __asm__ volatile ("ldmxcsr %0" : : "m"(rz));
  __asm__ volatile ("fld1; fld1; fld1; fld1; fld1; fld1; fld1; fld1" ::: "memory");
  code_down(1);
}
CODE static void code_fut_foreign(pa_fut *f) { (void)f; foreign_down(1); }
CODE static void code_locked_down(void) { code_down(1); }
CODE static void code_fut_locked(pa_fut *f) { (void)f; pa_x_test_with_pool_lock(code_locked_down); }
static int64_t unit_result, loop_results[8];
CODE static void code_unit(pa_task *t) { (void)t; unit_result = 1; }
CODE static void code_fut_open(pa_fut *f) {
  (void)f; pa_group *g = pa_x_group_begin("DPAR", 4, 2);
  pa_x_spawn(g, code_unit, NULL, NULL, 1, &unit_result, 5);
  code_down(1);   /* the group begun, not joined: its units write into these frames */
}
static volatile int poll_kind = 0;   /* 1 pa_x_cancel_poll (the C path's poll), 2 pa_x_collect (the native one) */
extern void pa_x_cancel_poll(void);
extern void pa_x_collect(void);
static volatile uintptr_t near_above = 0;   /* how far above the stack's true end code_near polls (0: half the room) */
CODE static int64_t code_near(int64_t n, uintptr_t stop) {   /* down to stop, then a poll */
  volatile char room[2000]; room[0] = (char)n; room[sizeof room - 1] = (char)n;
  if ((uintptr_t)&room[0] > stop) return code_near(n + 1, stop) + room[0] + room[sizeof room - 1];
  pa_gc_pending = 1;   /* a poll is due */
  if (poll_kind == 1) pa_x_cancel_poll(); else pa_x_collect();
  pa_gc_pending = 0;
  puts("the poll returned"); return 0;
}
CODE static void code_fut_near(pa_fut *f) {
  (void)f; ran_on[atomic_fetch_add(&ran_n, 1) & 15] = pthread_self();
  code_near(1, stack_end() + (near_above ? near_above : stack_room() / 2));
}
CODE static void code_fut_noop(pa_fut *f) { (void)f; }
CODE static int64_t code_to(int64_t n, uintptr_t stop, int what) {   /* down to stop, then an AWAIT (1) or a group (2) */
  volatile char room[2000]; room[0] = (char)n; room[sizeof room - 1] = (char)n;
  if ((uintptr_t)&room[0] > stop) return code_to(n + 1, stop, what) + room[0] + room[sizeof room - 1];
  if (what == 1) { pa_fut *f = pa_x_async(code_fut_down, NULL, NULL, 0, 1); pa_x_await(f, 2); }
  else if (what == 2) { pa_group *g = pa_x_group_begin("DPAR", 4, 2); pa_x_spawn(g, code_unit, NULL, NULL, 1, &unit_result, 5); pa_x_spawn(g, code_unit, NULL, NULL, 2, &unit_result, 5); pa_x_group_join(g); }
  else { pa_dpar_for_args a = { code_unit, NULL, NULL, 1, 1, 4, (char *)loop_results, 8, 6 }; pa_x_dpar_for(&a); }
  puts("no end"); return 0;
}
CODE static void code_blocking_down(void) { pa_x_block_begin(); code_down(1); pa_x_block_end(); }
static void fut_forbidden_down(pa_fut *f) { (void)f; forbid_on = pthread_self(); atomic_store(&forbid, 1); foreign_down(1); }
static pa_int never = 0;
static void con_halts(pa_frame *link) { (void)link; pa_x_sema_wait(&never, 1); }
CODE static void con_awaits(pa_frame *link) { (void)link; pa_fut *f = pa_x_async(code_fut_down, NULL, NULL, 0, 1); pa_x_await(f, 2); }
CODE static void con_blocking(pa_frame *link) { (void)link; pa_x_block_begin(); code_down(1); pa_x_block_end(); }
/* a future of the body awaited in the session's way: the status the user task's failure left, -1 none */
static int awaited(void (*body)(pa_fut *)) {
  void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
  pa_fut *f = pa_x_async(body, NULL, NULL, 0, 1);
  if (setjmp(pa_stop_jb) == 0) { pa_x_await(f, 2); return -1; }
  pa_x_session_reset(frame_top, path_len);
  return (int)pa_status;
}
static int awaited_future(pa_fut *f) {
  void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
  if (setjmp(pa_stop_jb) == 0) { pa_x_await(f, 2); return -1; }
  pa_x_session_reset(frame_top, path_len);
  return (int)pa_status;
}
static void pause_ms(long ms) { struct timespec t = { ms / 1000, (ms % 1000) * 1000000L }; nanosleep(&t, NULL); }
static long rss_kib(void) {
  FILE *f = fopen("/proc/self/status", "r"); char line[256]; long kib = -1;
  while (f && fgets(line, sizeof line, f)) if (!strncmp(line, "VmRSS:", 6)) kib = atol(line + 6);
  if (f) fclose(f);
  return kib;
}
static int unwound_case(const char *c) {   /* the cases of X203b; 2: no such case */
  pthread_t main_thread = pthread_self();
  if (!strcmp(c, "task-inplace") || !strcmp(c, "task-worker")) {
    pa_x_session_begin();
    if (!strcmp(c, "task-worker")) {   /* an idle worker takes it while the main thread waits */
      pa_fut *f = pa_x_async(code_fut_down, NULL, NULL, 0, 1); pause_ms(300);
      int st = awaited_future(f); printf("recovered %d on a worker %s\n", st, atomic_load(&ran_n) > 0 && ran_on[0] != main_thread ? "yes" : "no");
    } else printf("recovered %d\n", awaited(code_fut_down));
    return 0;
  }
  if (!strcmp(c, "task-twice")) {
    pa_x_session_begin();
    int a = awaited(code_fut_down), b = awaited(code_fut_down);
    printf("recovered %d\nrecovered %d\n", a, b); return 0;
  }
  if (!strcmp(c, "worker-twice")) {   /* (PA68_WORKERS=2: the one worker takes both, one after the other) */
    pa_x_session_begin();
    pa_fut *f1 = pa_x_async(code_fut_down, NULL, NULL, 0, 1); pause_ms(400);
    pa_fut *f2 = pa_x_async(code_fut_down, NULL, NULL, 0, 1); pause_ms(400);
    int a = awaited_future(f1), b = awaited_future(f2);
    int same = atomic_load(&ran_n) == 2 && ran_on[0] == ran_on[1] && ran_on[0] != main_thread;
    printf("recovered %d\nrecovered %d\nby one worker %s\n", a, b, same ? "yes" : "no"); return 0;
  }
  if (!strcmp(c, "fp-state")) {
    pa_x_session_begin();
    int st = awaited(code_fut_fp);
    uint32_t csr; __asm__ volatile ("stmxcsr %0" : "=m"(csr));
    uint16_t sw; __asm__ volatile ("fnstsw %0" : "=m"(sw));
    volatile long double a = 1.5L; long double r = a * 3.0L + a;
    volatile double x = 1.0, y = 3.0; double q = x / y * y;
    printf("recovered %d\nfp state %s\n", st, csr == 0x1f80 && ((sw >> 11) & 7) == 0 && r == 6.0L && q == 1.0 ? "clean" : "not clean"); return 0;
  }
  if (!strcmp(c, "fiber-task") || !strcmp(c, "fiber-input") || !strcmp(c, "fiber-halted") || !strcmp(c, "halted-input")) {
    pa_x_session_begin();
    static void (*const ends[2])(pa_frame *) = { con_noop, con_awaits }, (*const halt[2])(pa_frame *) = { con_halts, con_halts };
    int input = !strcmp(c, "fiber-input") || !strcmp(c, "halted-input"); volatile int again = 0;
    void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
    if (input) pa_x_input_running(1);
    if (setjmp(pa_stop_jb) == 0) { pa_x_par(2, strncmp(c, "fiber-halted", 12) && strncmp(c, "halted", 6) ? ends : halt, NULL, 3); puts("no failure"); return 9; }
    if (again++) { puts("told again"); return 8; }
    pa_x_session_reset(frame_top, path_len); if (input) pa_x_input_running(0);
    printf("recovered %d\n", (int)pa_status); if (input) printf("the next input %d\n", (int)(6 * 7)); return 0;
  }
  if (!strcmp(c, "session-input")) {
    pa_x_session_begin();
    void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
    pa_x_input_running(1);
    int how = setjmp(pa_stop_jb);
    if (how == 0) { code_down(1); puts("no end"); return 9; }
    if (how == 3) pa_x_input_exhausted();
    pa_x_session_reset(frame_top, path_len); pa_x_input_running(0);
    printf("recovered %d\n", (int)pa_status);
    printf("the next input %d\n", (int)(6 * 7)); return 0;
  }
  if (!strcmp(c, "poll-room") || !strcmp(c, "collect-room")) {   /* (PA68_WORKERS=2: the one worker takes it) */
    pa_x_session_begin(); poll_kind = !strcmp(c, "poll-room") ? 1 : 2;
    pa_fut *f = pa_x_async(code_fut_near, NULL, NULL, 0, 1); pause_ms(300);
    int st = awaited_future(f); pa_gc_pending = 0;
    printf("recovered %d on a worker %s\n", st, atomic_load(&ran_n) > 0 && ran_on[0] != main_thread ? "yes" : "no"); return 0;
  }
  if (!strcmp(c, "poll-band-main") || !strcmp(c, "poll-clear-main")) {   /* (one worker: the future runs in place on the main thread) */
    pa_x_session_begin(); poll_kind = 1;
    if (!strcmp(c, "poll-clear-main")) near_above = (uintptr_t)128 << 10;
    int st = awaited(code_fut_near); pa_gc_pending = 0;
    if (st < 0) puts("no failure"); else printf("recovered %d\n", st);
    return 0;
  }
  if (!strcmp(c, "main-end") || !strcmp(c, "near-end")) {
    pa_x_session_begin();
    void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
    pa_x_input_running(1);
    int how = setjmp(pa_stop_jb);
    if (how == 0) { code_down(1); puts("no end"); return 9; }
    if (how == 3) pa_x_input_exhausted();
    pa_x_session_reset(frame_top, path_len); pa_x_input_running(0);
    uintptr_t end, at, room; pa_x_test_stack_facts(&end, &at, &room);
    int there = at < end && at + 16384 >= end;
    printf("recovered %d\nthe end where the map says %s\n", (int)pa_status, there ? "yes" : "no");
    if (!there) fprintf(stderr, "ended at %#lx, the true end %#lx\n", (unsigned long)at, (unsigned long)end);
    return 0;
  }
  if (!strcmp(c, "landing-room") || !strcmp(c, "landing-band") || !strcmp(c, "group-room") || !strcmp(c, "loop-room")) {
    pa_x_session_begin();
    uintptr_t stop = stack_end() + (!strcmp(c, "landing-band") ? stack_room() / 4 * 3 : (uintptr_t)8 << 10);
    void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
    pa_x_input_running(1);
    int how = setjmp(pa_stop_jb);
    if (how == 0) { code_to(1, stop, !strcmp(c, "group-room") ? 2 : !strcmp(c, "loop-room") ? 3 : 1); return 9; }
    if (how == 3) pa_x_input_exhausted();
    pa_x_session_reset(frame_top, path_len); pa_x_input_running(0);
    printf("recovered %d\n", (int)pa_status); return 0;
  }
  if (!strcmp(c, "session-parked")) {   /* (PA68_WORKERS=2: the pool's threads started first, so that the call parks) */
    pa_x_session_begin();
    { pa_fut *f = pa_x_async(code_fut_noop, NULL, NULL, 0, 1); awaited_future(f); }
    pause_ms(300); int p0, a0; pa_x_test_park(&p0, &a0);   /* (the worker asleep again: its count settled) */
    void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
    pa_x_input_running(1);
    int how = setjmp(pa_stop_jb);
    if (how == 0) { code_blocking_down(); puts("no end"); return 9; }
    if (how == 3) pa_x_input_exhausted();
    pa_x_session_reset(frame_top, path_len); pa_x_input_running(0);
    pause_ms(300); int p1, a1; pa_x_test_park(&p1, &a1);
    printf("recovered %d\nparked %d, active %s\n", (int)pa_status, p1, a1 == a0 ? "as before" : "changed"); return 0;
  }
  if (!strcmp(c, "give-back")) {
    pa_x_session_begin();
    pa_fut *f[16]; for (int k = 0; k < 16; k++) f[k] = pa_x_async(code_fut_down, NULL, NULL, 0, 1);
    int ok = 0; for (int k = 0; k < 16; k++) ok += awaited_future(f[k]) == 71;
    printf("recovered %d of 16\nresident %ld KiB\n", ok, rss_kib()); return 0;
  }
  if (!strcmp(c, "parked-other")) {   /* (PA68_WORKERS=2: a worker takes the future while the main thread is in the call) */
    pa_x_session_begin();
    { pa_fut *f = pa_x_async(code_fut_noop, NULL, NULL, 0, 1); awaited_future(f); }
    pa_fut *f = pa_x_async(code_fut_down, NULL, NULL, 0, 1);
    pa_x_block_begin();   /* the call: until the worker's task has ended its stack */
    for (int k = 0; k < 1000 && atomic_load_explicit((_Atomic int32_t *)&f->state, memory_order_acquire) != PA_FUT_FAILED; k++) pause_ms(10);
    int pm, am; pa_x_test_park(&pm, &am);
    pa_x_block_end();
    int st = awaited_future(f);
    printf("recovered %d\nparked during the call %d\n", st, pm); return 0;
  }
  if (!strcmp(c, "end-alloc")) {   /* (PA68_WORKERS=4: a worker takes the future) */
    pa_x_session_begin();
    pa_fut *fu = pa_x_async(fut_forbidden_down, NULL, NULL, 0, 1); pause_ms(300);
    printf("recovered %d (the program should have ended)\n", awaited_future(fu)); return 10;
  }
  if (!strcmp(c, "in-runtime") || !strcmp(c, "in-runtime-worker") || !strcmp(c, "with-lock") || !strcmp(c, "open-group")) {
    pa_x_session_begin();
    void (*body)(pa_fut *) = !strcmp(c, "with-lock") ? code_fut_locked : !strcmp(c, "open-group") ? code_fut_open : code_fut_foreign;
    pa_fut *fu = pa_x_async(body, NULL, NULL, 0, 1);
    if (!strcmp(c, "in-runtime-worker")) pause_ms(300);
    printf("recovered %d (the program should have ended)\n", awaited_future(fu)); return 10;
  }
  if (!strcmp(c, "user-task")) { code_down(1); puts("no end"); return 9; }
  if (!strcmp(c, "user-room")) {
    code_to(1, stack_end() + ((uintptr_t)8 << 10), 1); return 9;
  }
  if (!strcmp(c, "session-between")) { pa_x_session_begin(); if (setjmp(pa_stop_jb) == 0) code_down(1); printf("recovered %d (the program should have ended)\n", (int)pa_status); return 10; }
  if (!strcmp(c, "helper")) {
    pa_x_session_begin(); pa_x_input_running(1);
    static void (*const two[2])(pa_frame *) = { con_noop, con_blocking };
    void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
    if (setjmp(pa_stop_jb) == 0) pa_x_par(2, two, NULL, 3);
    pa_x_session_reset(frame_top, path_len);
    printf("recovered %d (the program should have ended)\n", (int)pa_status); return 10;
  }
  return 2;
}

int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  setvbuf(stdout, NULL, _IONBF, 0);
  pa_x_code_ranges(__start_pa68code, __stop_pa68code);   /* (X203b) the functions marked CODE */
  if (!strcmp(c, "near-end")) map_near_end();   /* (before the runtime asks where the main thread's stack ends) */
  pa_init(); pa_pos_hook = hook_pos;
  { int r = unwound_case(c); if (r != 2) return r; }
  if (!strcmp(c, "main-recurse")) return (int)down(1);
  if (!strcmp(c, "main-near")) { map_near_end(); return (int)down(1); }
  if (!strcmp(c, "main-above")) { touch_above(); return 5; }
  if (!strcmp(c, "main-touch")) { deeper_touch(); return 5; }
  if (!strcmp(c, "worker-recurse") || !strcmp(c, "worker-touch")) {
    pa_x_async(!strcmp(c, "worker-recurse") ? fut_recurse : fut_touch, NULL, NULL, 0, 1);   /* nobody awaits it: an idle worker takes it */
    struct timespec t = { 0, 50000000 }; for (int k = 0; k < 1200; k++) nanosleep(&t, NULL);
    puts("the future did not end the program"); return 6;
  }
  if (!strcmp(c, "inplace-recurse")) { pa_fut *f = pa_x_async(fut_recurse, NULL, NULL, 0, 1); pa_x_await(f, 2); return 7; }
  if (!strcmp(c, "fiber-recurse") || !strcmp(c, "fiber-touch")) {
    static void (*const two_recurse[2])(pa_frame *) = { con_noop, con_recurse };
    static void (*const two_touch[2])(pa_frame *) = { con_noop, con_touch };
    pa_x_par(2, !strcmp(c, "fiber-recurse") ? two_recurse : two_touch, NULL, 3);
    puts("the constituent did not end the program"); return 8;
  }
  fprintf(stderr, "usage: stackend_test main-recurse|main-near|main-above|main-touch|worker-recurse|worker-touch|inplace-recurse|fiber-recurse|fiber-touch|"
                  "task-inplace|task-worker|task-twice|worker-twice|fp-state|fiber-task|fiber-input|fiber-halted|halted-input|session-input|poll-room|collect-room|poll-band-main|poll-clear-main|main-end|near-end|"
                  "landing-room|landing-band|group-room|loop-room|user-room|session-parked|parked-other|end-alloc|give-back|in-runtime|in-runtime-worker|with-lock|open-group|user-task|session-between|helper\n");
  return 2;
}
