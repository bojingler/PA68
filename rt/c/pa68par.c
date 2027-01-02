/* pa68par.c - the parallel runtime (WP R0, plan/r0_design.md): worker threads, the task queue, the joins of DPAR and
   DPAR FOR with failure selection by the least index (spec 5.11.2), futures (5.8, 5.9, 8.6), the failure outcomes of
   tasks (5.11.1) and the logical task paths (8.8).  Linked from libpa68rt.a; the emitted code calls the pa_x_ entry
   points declared in pa68rt.h.
   Model: a task is a routine value with captured arguments and a result slot (the record pa_task, whose first 56 bytes
   are the future record the emitted thunks read).  A DPAR spawns one task per unit, a DPAR FOR one task per chunk of
   iterations, an ASYNC a pending future.  With one worker (PA68_WORKERS=1, the default) children run at the spawn in
   index order; with more, a task goes to the queue of the worker that creates it; that worker runs its children at
   the join in index order, idle workers take the oldest of any queue, and a task blocked at a join or an await runs
   besides only what its wait needs (the queues, below).  A failing task records its
   outcome and unwinds to the worker's task entry; a join drops the queued children after the least failing index k once
   no child before k is unfinished, cancels the running ones at their next poll (R0.4) and raises k's outcome in the
   parent; an AWAIT of a
   failed future raises the outcome with the await position appended (5.11.3).  A future awaited while pending runs in
   the awaiting worker; one running elsewhere is waited for; a cycle through this worker's running tasks is the deadlock
   failure of stage 0.  Each worker has its own data stack, environ counter, task path and frame chain (the PA_TLS
   state).  A collection stops the world (R0.3): the worker that takes the request waits until every other worker is
   parked or has stopped at a poll with its roots published, scans them all (pa_x_collect in rt/c/pa68main.c) and
   releases them. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <time.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#if defined(__x86_64__)
#include <emmintrin.h>
#endif
#include <linux/membarrier.h>
#include <semaphore.h>
#include <signal.h>
#include <ucontext.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <linux/futex.h>
#include "pa68rt.h"
static void walk_step(void);   /* (X206) a step over a chain of task records, counted for the pool's report */
#define PA_TASKS_STEP() walk_step()
#include "pa68tasks.h"
#include "pa68par_look.h"
static uintptr_t fiber_top_of(uintptr_t sp, uintptr_t *low);   /* (X203b) below, with the fibers */
static int on_user_stack(uintptr_t sp);                          /* (X210) below: sp lies in the user task's own stack */

/* ---- the machine stack runs out: a failure of the class resource exhaustion (manifest 10) ----
   A thread that runs compiled code has an alternate stack for signals. A fault in the guard of the stack in use is a
   push or a new frame that found no page: the thread has reached the end of that stack (the system's limit for the
   main thread, the guard below a worker's stack or a parallel constituent's). The program ends there with the
   failure; where it stood is not known. Any other fault is left to the system, as before.
   (X203) Where each stack ends is asked of the thread when it starts: the main thread's from the system's limit
   (pthread_getattr_np works it out from RLIMIT_STACK; the kernel keeps its stack guard gap, 1 MiB, between a stack
   and the mapping below it), a worker's from the attributes it was made with (STACK_GUARD below its stack), a fiber's
   from its own mapping (its first STACK_GUARD bytes are the guard). The stack in use is the one the stack pointer
   lies in. A helper thread (F6b-2) runs compiled code on the stack of the fiber it took alone, its own stack runs the
   runtime: it notes none. Before X203 any fault from a page below the stack pointer to STACK_GUARD above it was
   taken for the end of the stack, also a protected mapping just above a stack. No frame steps over a guard: the
   native emitter lowers the stack pointer page by page, touching each, wherever it takes more than a margin (64 KiB,
   sp_down in src/backend/amdsysv.a68), and the C compiler does as much (-fstack-clash-protection). Where the main
   thread's stack has no limit (RLIMIT_STACK infinity) it has no end to ask: the test of before stays there
   (main_unlimited); the stack meets the mapping below it only when memory or address space has run out first.
   (X203b, D115) In a task the end of a stack is the task's failure where the handler can unwind the task safely
   (may_unwind, below run_task's neighbours): the instruction lies in the program's compiled code, the thread holds none
   of the pool's locks, the task has begun no group it has not joined, and its entry is at hand (run_task; in a compiled
   session the input's, run_entry in rt/c/pa68jit.c).  The handler jumps there; everything else is done at the landing,
   on the task's stack (stack_landing).  Elsewhere, in the runtime, in foreign code, with a group open, on a helper
   thread, the program ends as before; in the user task and in a constituent of a PAR on the main thread (Report code,
   8.8) with the task path in the line, as the reference interpreter writes it.  Nothing after the jump may meet the
   end again: the handler unblocks SIGSEGV before it jumps (a second fault with the signal held is the system's end of
   the process), it gives back the park of a call that may wait before the stack is used again (unpark_call: a
   collection reads the frames the park published), and the last STACK_ROOM of a stack are the runtime's: a poll, an
   AWAIT, the begin of a group or a parallel loop entered with less left is that stack's end (room_check: what the
   runtime does below such an entry, a task in place and its landing included, needs that much).  Where the main thread's stack truly ends is asked of the
   system's map of the process (main_stack_bounds): the band of X203 above, which takes in the kernel's gap on either
   side, is where a fault counts as the end, not how much is left. */
extern void pa68_sys_exit_now(int32_t code, const uint8_t *message, size_t length) __attribute__((noreturn));
/* (X267) rt/c/pa68ffi.c: the parts of a fault's end that the reference interpreter uses too */
extern void pa_x_fault_watch(void (*handler)(int, siginfo_t *, void *));
extern int pa_x_fault_sent(const siginfo_t *si);
extern int pa_x_ffi_fault(int sig, siginfo_t *si);
extern void pa_x_ffi_stack_end(int sig, const siginfo_t *si);
extern int pa_x_runtime_name(const char *name);
extern void pa_x_fault_leave(int sig, siginfo_t *si);
extern void pa_x_fault_end(int sig, siginfo_t *si, const char *place, const char *name, const char *path, int in_session);
#define ALT_STACK ((size_t)256 << 10)
#define STACK_GUARD ((size_t)1 << 20)          /* below a worker's stack and a constituent's: a frame is smaller, so it cannot step over */
static int fiber_stack_end(uintptr_t at, uintptr_t sp);   /* below: 1 the end of the fiber's stack sp lies in, 0 elsewhere in it, -1 no fiber's */
extern __thread int pa_device_thread;   /* (V7b) below: this thread runs a body as a device would */
static __thread sigjmp_buf device_jb;   /* (V7b) below: where a failure on that thread goes */
static int may_unwind(uintptr_t pc);                       /* (X203b) below: 1 to the running task's entry, 2 to the session's input's, 0 not at all */
static void unwind_exhausted(int target) __attribute__((noreturn));
static pa_task *pa_cur_task_now(void);                     /* (X203b) below: the task the thread runs, NULL none */
/* (X267, D140) C's errno is the program's between a call of a C function and the read of it (c_errno of the library's module
   CTEXTS; spec/foreign_interface.md 5.5): where the runtime works between the two on its own account, a poll with its
   collection, the ends of a call marked BLOCKING, a trampoline's, a fault that a device's memory causes, it leaves the
   value as it found it.  KEEP_ERRNO at the head of a block does that.  The value lies on the stack in use, a fiber's where
   a constituent runs, and goes with it: a block that begins on a helper thread and ends on the main thread gives the main
   thread the helper's value.  So each thread's errno is asked by a call (never by an address kept over a switch), and
   an ordinary call pays nothing: the emitted text has no part in it */
__attribute__((noinline)) int pa_x_errno_here(void) { return errno; }
__attribute__((noinline)) void pa_x_errno_back(int kept) { errno = kept; }
static inline __attribute__((always_inline)) void errno_goes_back(const int *kept) { pa_x_errno_back(*kept); }   /* (in place, so that the value needs no address: a frame with one is guarded at every entry) */
#define KEEP_ERRNO __attribute__((cleanup(errno_goes_back))) const int errno_kept = pa_x_errno_here()
void pa_x_poll_room(void);                                 /* (X203b) below: a poll near the end of a stack is its end */
static __thread int stack_ended = 0;                       /* (X203b) for the landing: 1 the thread's own stack ended, 2 a fiber's */
static __thread uintptr_t stack_end_at = 0, stack_end_top = 0;   /* (X203b) where it ended, and the top of that stack */
static void unpark_call(void);                             /* (X203b) below: the main thread's park for a call that may wait, given back */
static int stack_in_use(uintptr_t sp, uintptr_t *end, uintptr_t *top, int *fiber);   /* (X203b) below: the true end and the top of the stack sp lies in */
#define STACK_ROOM_KIB 16                                  /* (X203b) the last of every stack that is the runtime's (room_check, below): three
                                                              times the deepest path measured below an entry (5.2 KiB, doc/native.md) */
#define STACK_ROOM ((uintptr_t)STACK_ROOM_KIB << 10)
/* (X210, D117) the sizes of the stacks: the user task's (PR main stack SIZE PR, PA68_MAIN_STACK) and a task's (PR task
   stack SIZE PR, PA68_TASK_STACK: a worker's and a constituent's), the guard not counted.  The compiler records the
   largest any unit of the program asks for (pa_main_stack_kib, pa_task_stack_kib, weak: a program whose units ask for
   none has neither), and a variable set when the program starts overrides it, exactly.  Without either the user task
   runs on the system's stack and a task's is 256 MiB, as before (a constituent's mapping holds its guard then).  A
   tool (ownstack.o's pa_stacks_hosted) reads neither variable for itself: they are the stacks of the program it hosts,
   which the interactive engine hands on (pa_x_jit_stacks) */
extern const long pa_main_stack_kib __attribute__((weak)), pa_task_stack_kib __attribute__((weak));
extern const int pa_stacks_hosted __attribute__((weak));
static size_t main_stack = 0, task_stack = (size_t)256 << 20, fiber_mapping = (size_t)256 << 20;
static int task_stack_given = 0;
/* a size as the compiler reads one (COMPILATION.stack_size_of): digits, a point and digits, then K, M, G or T in either
   case (none: bytes), in KiB rounded up; 0, or the fault: 1 not a size, 2 below 64K (4 written without a unit), 3 beyond 1T */
static int stack_size_text(const char *s, int64_t *kib) {
  const int64_t tib = (int64_t)1 << 40, most = 2 * tib;
  int64_t whole = 0, unit = 1, part = 0; int digits = 0, big = 0, rest = 0, bare = 1, shift = 0;
  const char *p = s, *frac = NULL; size_t places = 0;
  for (; *p >= '0' && *p <= '9'; p++) { if (!big) { whole = whole * 10 + (*p - '0'); big = whole > most; } digits++; }
  if (*p == '.') {
    p++; frac = p;
    for (; *p >= '0' && *p <= '9'; p++) places++;
    if (places == 0) digits = 0;
  }
  if (*p) {
    bare = 0;
    switch (*p) { case 'K': case 'k': shift = 10; break; case 'M': case 'm': shift = 20; break;
                  case 'G': case 'g': shift = 30; break; case 'T': case 't': shift = 40; break; default: shift = -1; }
    p++;
  }
  if (digits == 0 || *p || shift < 0) return 1;
  unit = (int64_t)1 << shift;
  if (big || whole > most / unit) return 3;
  if (places > 0) {   /* the fraction times the unit exactly (the review's F3): its decimal digits doubled shift times */
    unsigned char *d = (unsigned char *)malloc(places); if (!d) return 1;
    for (size_t q = 0; q < places; q++) d[q] = (unsigned char)(frac[q] - '0');
    for (int k = 0; k < shift; k++) {
      int carry = 0;
      for (size_t q = places; q-- > 0;) { int v = 2 * d[q] + carry; d[q] = (unsigned char)(v % 10); carry = v / 10; }
      part = 2 * part + carry;
    }
    for (size_t q = 0; q < places; q++) if (d[q]) rest = 1;
    free(d);
  }
  int64_t bytes = whole * unit + part + rest;
  if (bytes > tib) return 3;
  *kib = (bytes + 1023) / 1024;
  return *kib >= 64 ? 0 : bare ? 4 : 2;
}
static size_t stack_bytes(int64_t kib) { return (((size_t)kib << 10) + 4095) & ~(size_t)4095; }
static void set_task_stack(int64_t kib) { task_stack = stack_bytes(kib); fiber_mapping = task_stack + STACK_GUARD; task_stack_given = 1; }
static void size_words(char *line, size_t cap, size_t bytes) {   /* "64 MiB" */
  size_t kib = bytes >> 10;
  if (kib % ((size_t)1 << 20) == 0) { pa_append_int(line, cap, (int64_t)(kib >> 20)); pa_append_cstr(line, cap, " GiB"); }
  else if (kib % 1024 == 0) { pa_append_int(line, cap, (int64_t)(kib >> 10)); pa_append_cstr(line, cap, " MiB"); }
  else { pa_append_int(line, cap, (int64_t)kib); pa_append_cstr(line, cap, " KiB"); }
}
static void stacks_from_environment(void) {   /* in the main thread, before any worker or fiber */
  if (&pa_stacks_hosted && pa_stacks_hosted) return;
  static const char *const names[2] = { "PA68_MAIN_STACK", "PA68_TASK_STACK" };
  int64_t asked[2] = { &pa_main_stack_kib ? (int64_t)pa_main_stack_kib : 0, &pa_task_stack_kib ? (int64_t)pa_task_stack_kib : 0 };
  for (int k = 0; k < 2; k++) {
    const char *v = getenv(names[k]); int64_t kib = 0;
    if (!v || !*v) continue;
    if (stack_size_text(v, &kib) != 0) {
      char line[400]; line[0] = 0; char cut[220]; size_t n = strlen(v); if (n > 200) n = 200; memcpy(cut, v, n); cut[n] = 0;
      pa_append_cstr(line, sizeof line, "pa68: "); pa_append_cstr(line, sizeof line, names[k]); pa_append_cstr(line, sizeof line, "=");
      pa_append_cstr(line, sizeof line, cut); pa_append_cstr(line, sizeof line, strlen(v) > 200 ? "..." : "");
      pa_append_cstr(line, sizeof line, " is not a stack size: digits with K, M, G or T, from 64K to 1T\n");
      pa_write_cstr(2, line); pa68_sys_exit(2);
    }
    asked[k] = kib;
  }
  if (asked[0] > 0) main_stack = stack_bytes(asked[0]);
  if (asked[1] > 0) set_task_stack(asked[1]);
}
static void stack_refused(const char *what, size_t bytes) {   /* a stack asked for that the system does not give: the program's end */
  char line[200]; line[0] = 0;
  pa_append_cstr(line, sizeof line, "pa68: error F-resource-exhaustion: "); pa_append_cstr(line, sizeof line, what);
  pa_append_cstr(line, sizeof line, " ("); size_words(line, sizeof line, bytes); pa_append_cstr(line, sizeof line, ") cannot be had\n");
  pa_write_cstr(2, line); pa68_sys_exit(71);
}

static __thread uintptr_t own_guard_lo = 0, own_lo = 0, own_hi = 0;   /* (X203) the thread's own stack [own_lo, own_hi) and its guard [own_guard_lo, own_lo); 0: not known */
static __thread uintptr_t own_end = 0;   /* (X203b) where the thread's own stack truly ends: what is left on it is counted from here (a worker's: own_lo) */
/* (X203b, F3) the main thread's stack as the kernel lets it grow: the mapping that holds sp, [from, top), may grow down
   to the limit's end (top - RLIMIT_STACK, page by page) and to no closer than the kernel's gap (STACK_GUARD, its
   stack_guard_gap by default) above an accessible mapping below it (one without access has no gap).  lo is where the C
   library's pthread_getattr_np puts the end (the limit's end, or the mapping below where that lies higher: X203's
   band is around it), end the true end.  0 where the system's map cannot be read (then the C library's answer) */
static int main_stack_bounds(uintptr_t sp, uintptr_t limit, uintptr_t *lo, uintptr_t *end, uintptr_t *top) {
  int fd = open("/proc/self/maps", O_RDONLY | O_CLOEXEC); if (fd < 0) return 0;
  char buf[4096]; size_t have = 0; uintptr_t prev = 0; int prev_access = 0, found = 0;
  for (;;) {
    ssize_t n = read(fd, buf + have, sizeof buf - have);
    if (n <= 0) break;
    have += (size_t)n;
    size_t start = 0;
    for (size_t i = 0; i < have && !found; i++) if (buf[i] == '\n') {
      uintptr_t from = 0, to = 0; size_t j = start;
      while (j < i && buf[j] != '-') { char c = buf[j++]; from = from * 16 + (uintptr_t)(c <= '9' ? c - '0' : c - 'a' + 10); }
      j++;
      while (j < i && buf[j] != ' ') { char c = buf[j++]; to = to * 16 + (uintptr_t)(c <= '9' ? c - '0' : c - 'a' + 10); }
      j++;
      if (sp >= from && sp < to) { found = 1; *top = to; }
      else if (to <= sp) { prev = to; prev_access = j + 3 <= i && !(buf[j] == '-' && buf[j + 1] == '-' && buf[j + 2] == '-'); }
      start = i + 1;
    }
    if (found) break;
    memmove(buf, buf + start, have - start); have -= start;
    if (have == sizeof buf) break;   /* a line longer than the buffer: the C library's answer */
  }
  close(fd);
  if (!found) return 0;
  uintptr_t page = 4096, limit_end = *top > limit ? (*top - limit + page - 1) & ~(page - 1) : 0, gap_end = prev_access ? prev + STACK_GUARD : prev;
  *lo = limit_end > prev ? limit_end : prev;
  *end = limit_end > gap_end ? limit_end : gap_end;
  return 1;
}
static int main_unlimited = 0;   /* (X203, Q6) the main thread's stack has no limit, and so no end that can be asked */
static __thread int on_main_thread = 0;   /* (X203) set in the main thread when the runtime starts */
static void note_own_stack(int main_thread) {   /* (X203) in the thread, when it starts: the main thread and every worker */
  pthread_attr_t a; void *addr; size_t size, g = 0;
  if (main_thread) {   /* (X203b, F3) from the system's map: one read of it, as the C library's answer took */
    struct rlimit lim; uintptr_t lo, end, top;
    if (getrlimit(RLIMIT_STACK, &lim) == 0 && main_stack_bounds((uintptr_t)__builtin_frame_address(0), (uintptr_t)lim.rlim_cur, &lo, &end, &top)) {
      own_lo = lo + STACK_GUARD; own_guard_lo = lo > STACK_GUARD ? lo - STACK_GUARD : 0; own_hi = top; own_end = end;
      return;
    }
  }
  if (pthread_getattr_np(pthread_self(), &a) != 0) return;
  if (pthread_attr_getstack(&a, &addr, &size) == 0) {
    if (pthread_attr_getguardsize(&a, &g) != 0 || g == 0) g = STACK_GUARD;   /* (the main thread's: none named, the kernel's gap) */
    own_lo = (uintptr_t)addr; own_guard_lo = own_lo > g ? own_lo - g : 0; own_hi = own_lo + size;
    /* the main thread's stack ends where its limit says, unless a mapping lies below that end closer than the kernel's
       gap: then it ends up to a gap above that mapping, which may be above the limit's end (the C library cuts the size
       at the mapping where the mapping lies above the limit's end).  Its guard is the gap on either side of that end. */
    own_end = own_lo;   /* (X203b) a worker's stack ends at its guard; the main thread's (without the map) at the C library's end */
    if (main_thread) own_lo += g;
  }
  pthread_attr_destroy(&a);
}
/* (X203b) the program's end where the end of a stack cannot be unwound (the handler, room_check): the line, with the
   task path where the user task or a constituent on the main thread ran (Report code, Q2), written as every path is */
static void __attribute__((noreturn)) exhausted_end(int fiber) {   /* (nothing allocated: the handler may be the caller) */
  char line[PA_PATH_CUT + 160]; line[0] = 0;
  pa_append_cstr(line, sizeof line, fiber ? "pa68: error F-resource-exhaustion: the stack of a parallel constituent is exhausted"
                                          : "pa68: error F-resource-exhaustion: the stack is exhausted");
  if (on_main_thread && !pa_cur_task_now()) { pa_append_cstr(line, sizeof line, " in task "); pa_append_path(line, sizeof line, pa_task_path); }
  pa_append_cstr(line, sizeof line, "\n");
  pa68_sys_exit_now(71, (const uint8_t *)line, strlen(line));
}
extern int pa_x_vec_fault(void *address) __attribute__((weak));   /* (X172c) the layer of devices, where a program has it */
static void foreign_fault(int sig, siginfo_t *si, void *context);   /* (X267) below: a fault that is not the stack's end */
static void stack_fault(int sig, siginfo_t *si, void *context) {
  if (sig != SIGSEGV) { foreign_fault(sig, si, context); return; }
  { KEEP_ERRNO; if (pa_x_vec_fault && pa_x_vec_fault(si->si_addr)) return; }   /* (X172c) shared memory a device held: brought home, the instruction runs again */
  uintptr_t at = (uintptr_t)si->si_addr, sp = (uintptr_t)((ucontext_t *)context)->uc_mcontext.gregs[REG_RSP];
  /* (X203) the stack in use: the thread's own, a fiber's, or none known (the main thread's without a limit: Q6) */
  int fiber = 0, end, mapped = 0;
  if (own_hi != 0 && sp >= own_guard_lo && sp < own_hi) end = at >= own_guard_lo && at < own_lo;
  else if ((end = fiber_stack_end(at, sp)) >= 0) { mapped = 1; fiber = !on_user_stack(sp); }   /* (X210: the user task's own is no constituent's) */
  else end = main_unlimited && on_main_thread && at + 4096 >= sp && at < sp + STACK_GUARD;
  /* (V7b) a body run as a device runs it: its runner's flag (pa_x_device_run), wherever on the thread the end is met: nothing
     that runs there holds a lock (no group, no pool lock, no park; its failure path allocates nothing: pa_x_raise_text);
     siglongjmp restores the mask its sigsetjmp saved, in which SIGSEGV is not held, so a later end on the thread is seen */
  if (end && pa_device_thread) siglongjmp(device_jb, 2);
  if (end) {
    int target = may_unwind((uintptr_t)((ucontext_t *)context)->uc_mcontext.gregs[REG_RIP]);
    if (target) {   /* (X203b) the task's failure, or the input's: made at the landing */
      stack_ended = fiber ? 2 : 1; stack_end_at = at; stack_end_top = mapped ? fiber_top_of(sp, NULL) : own_hi;
      /* (F2) a call made in place that may wait (pa_x_block_begin) has parked the main thread, its roots published: given
         back here, on the alternate stack, while those frames still stand (a collection that reads them ends first);
         the thread holds none of the pool's locks (unwind_target) */
      unpark_call();
      /* (F1) the signal unblocked before the jump: the landing's first push may lie on the same page as the end */
      sigset_t s; sigemptyset(&s); sigaddset(&s, SIGSEGV); pthread_sigmask(SIG_UNBLOCK, &s, NULL);
      unwind_exhausted(target);
    }
    exhausted_end(fiber);
  }
  pa_x_ffi_stack_end(sig, si);           /* (of a thread that the reference interpreter began for a call) */
  foreign_fault(sig, si, context);       /* not the stack */
}
static __thread int knows_thread = 0;   /* (X267) the thread is one of the runtime's */
void pa_x_thread_known(void) { knows_thread = 1; }   /* (a thread of the runtime's in which no code of the program runs) */
static void alt_stack(void) {   /* for the calling thread, once */
  stack_t ss; ss.ss_sp = malloc(ALT_STACK); ss.ss_size = ALT_STACK; ss.ss_flags = 0;
  if (ss.ss_sp) sigaltstack(&ss, NULL);
  knows_thread = 1;
}
static struct sigaction segv_before;   /* (X267) a library's own handler, which a constructor of it has set before the program began */
static void watch_stacks(void) {   /* once, in the main thread */
  struct rlimit lim; main_unlimited = getrlimit(RLIMIT_STACK, &lim) == 0 && lim.rlim_cur == RLIM_INFINITY; on_main_thread = 1;
  if (!main_unlimited) note_own_stack(1);   /* (X203) */
  struct sigaction sa; memset(&sa, 0, sizeof sa);
  sa.sa_sigaction = stack_fault; sa.sa_flags = SA_SIGINFO | SA_ONSTACK; sigemptyset(&sa.sa_mask);
  alt_stack(); sigaction(SIGSEGV, &sa, &segv_before);
  pa_x_fault_watch(stack_fault);   /* (X267) the other signals of a fault, where nobody has set a handler for them */
}
static const char *pa_pos(int64_t node) { return pa_pos_hook ? pa_pos_hook(node) : "?"; }   /* the program's positions */

/* ---- the group: the join of the children of one DPAR or DPAR FOR ---- */
struct pa_group {
  int64_t n;                   /* children */
  _Atomic int64_t ntasks;      /* tasks (a unit, or a chunk of iterations, each); more while a loop's chunks are split (X159, under mu) */
  int64_t cap;                 /* (X159) the room of the task tables: a loop's chunks are split while there is some */
  int64_t used, next;          /* (X273, under mu; but split_at looks at `used` without it, before it makes a chunk: join_group decides) the entries of the tables in use; where the next look for one whose task has ended begins (join_group) */
  int lost;                    /* (X273) in the child of a fork: its tasks but the first are of threads that are not there (fork_child) */
  int again;                   /* (V11) whoever joins it can compute it again: in such a child the join gives it up, and says so in `lost`, where only another thread could end it */
  int home;                    /* (X159) the worker of its creator, which joins it: where chunks split from its chunks are queued */
  _Atomic int64_t done;        /* how many of them have completed */
  _Atomic int64_t failed;      /* the least failing child index so far, 0: none (written under mu) */
  pa_failure *failure;         /* its outcome (under mu) */
  _Atomic uint8_t *task_done;  /* per task: completed */
  pa_task **tasks;             /* per task: its record once it is created (a record lives while its task is queued or running) */
  int64_t *task_first;         /* per task: its first child index */
  char *path; const char *kind;   /* the creator's path; the construct: a child's path is path/KIND@position[index] (8.8) */
  int64_t node, env_seed;
  int inline_mode;             /* one worker: children run at the spawn, in index order */
  int fixed;                   /* the outcome is fixed: queued tasks of this group are dropped */
  _Atomic int64_t queued;      /* its tasks in the creator's queue */
  int64_t spawned;             /* the units of a DPAR spawned so far (the creator's alone) */
  int joins;                   /* (X297) its creator is at the join: nothing is left to spawn or to cut */
  struct pa_group *outer;      /* the group the creator had begun before this one and not joined yet */
  int64_t depth;               /* (X206) one below its creator's: its tasks lie there (all are made by the creator) */
  int64_t *marks; int64_t nmarks;   /* (V8a) the iterations of a loop that a device has left to the host, rising: its marked chunks run these alone */
  int64_t began;               /* (X273) a loop: when its first chunk, which is measured, began */
  const pa_dpar_for_args *offered;   /* (X273) and its arguments, where the rest behind that chunk is offered while it runs; else NULL */
  double each;                 /* (V8h) a loop that a device may take: what its first iterations took, nanoseconds each */
  _Atomic int64_t refs;        /* the tasks and the joiner */
};

/* ---- the worker's state ---- */
static __thread pa_task *pa_cur_task = NULL;   /* the task this worker runs, NULL in the user task */
static __thread jmp_buf pa_task_jb;             /* where the running task's failure unwinds to */
static __thread int pa_worker = 0;              /* the worker number, 0 the main thread */
static __thread pa_group *open_group = NULL;    /* the groups the running task has begun and not joined, the innermost first: it never unwinds over one (abandon_open) */
/* (X215) the boundaries of the callbacks this thread (or the fiber it runs) is inside, the innermost first: a jump or a failure that
   would leave through the C frames behind one lands at it and waits for the call's return (spec/foreign_interface.md 4.4, D120) */
static __thread pa_cb_bound *cb_bound = NULL;
enum { CB_NONE = 0, CB_JUMP = 1, CB_FAIL = 2, CB_STOP = 3, CB_CUT = 4, CB_FIN = 5 };   /* (X215d) CB_CUT: a sibling's jump ends the fiber; (CB_FIN: the first review's F9: the routine in jb, its environment in frame) */
typedef struct { int kind; void *jb, *frame; int label; pa_failure *f; } cb_outcome;
static __thread cb_outcome cb_waiting;   /* the outcome that waits (a fiber's own: saved and loaded with its context) */
static void cb_hold(pa_cb_bound *b, int kind, void *jb, void *frame, int label, pa_failure *f) __attribute__((noreturn));
static int cb_hold_outer(int kind, void *jb, void *frame, int label, pa_failure *f);   /* a constituent's outcome, below */
static void cb_mark(void);
/* (X215d) trampolines that live (records in use: of calls, durable), durable ones, and the main thread's service of requests of
   callbacks from threads the runtime does not know (below, with the callbacks) */
static _Atomic int64_t cb_live = 0, cb_durable_live = 0;
/* (X296) a call of a thread that the runtime does not know holds its trampoline until it is over, also a durable one that the program releases meanwhile.  cb_calls: such calls, from the hold on.  cb_durable_made: one
   has been made: from then on a call may be on its way that nobody can see yet (its thread has read the stub and holds nothing), so the user task's calls that may wait go to a helper for good */
static _Atomic int64_t cb_calls = 0; static _Atomic int cb_durable_made = 0;
static int cb_may_come(void);
extern _Atomic int pa_calls_beside;   /* (F6b-2) the calls of constituents that are out on helper threads */
extern _Atomic int64_t pa_cb_requests;
static void cb_serve_at_wait(void);
static int cb_wanted_here(void);
/* (the second review's F2, F5 and its question about settle_flag) the user task's polls owe a look at the callbacks (cb_due):
   requests wait, or a fiber of a served callback is runnable and does not run, whatever made it so.  Set by the thread that
   posts a request (cb_wake) and on the main thread where such a fiber may run (load_context, the end of a call that came
   home); cleared by the main thread where it looks.  The collector's flag stands up for it only while the main thread can
   serve (main_serves: it runs no task, it is not between two inputs of a session): a poll that cannot serve lets the
   flag down (cb_cannot_serve), and the main thread puts it up again where it can serve once more (cb_turn_back).  cb_due,
   main_serves and the flag are written under mu on every side, and settle_flag reads them under mu: a request counted
   behind a look raises them again behind it (store first, load second).  served_alive: fibers of served callbacks that
   live (the main thread's) */
static _Atomic int cb_due = 0; static int main_serves = 1, served_alive = 0, cb_unrun_all = 0;   /* (cb_unrun_all: an input of a session ends, input_left, below) */
static int cb_may_come(void) { return atomic_load(&cb_durable_live) > 0 || atomic_load(&cb_calls) > served_alive; }   /* (X296) on the main thread: something from outside may come that ends a halt.  A call that has been taken is a fiber like
                                                                                                                         any other: halted itself, it brings nothing */
static void cb_turn_back(void);
static void cb_owe_turns(const void *f);
static void resumed(void);
static void cb_owe_look(void);
static void cut_mark(void);
static void cb_wake(void);
extern void pa_x_cb_request_hook(void (*wake)(void));
static inline void help_relax(int *spins);      /* (below, with the helped computations) */
static __thread int pool_locks = 0;              /* (X203b) mu held by this thread: the handler of a fault unwinds no task that holds it.  The queues'
                                                    locks are held over a few lines of the pool's own and never over compiled code (nor is mu: tests/native/stackend_test.c holds it by a hook) */
static pa_task *pa_cur_task_now(void) { return pa_cur_task; }

/* ---- the pool ---- */
/* whatever sleeps and wakes: no task is queued, taken or completed under it (X16).  (X273) At the beginning of a line: with nidle,
   which every push reads, before it in the same one, a recursion that makes futures took a quarter longer from sixteen workers on */
static pthread_mutex_t mu __attribute__((aligned(128))) = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t *wake_cv = NULL;                      /* per worker: what it sleeps for has come (a queued task, a call to a long copy, the end of a group or a future) */
static uint8_t *idle = NULL;                                /* per worker: parked in its loop with nothing to do (under mu) */
static uint8_t *woken_to_search = NULL;                     /* per worker: woken for a queued task (set under mu): from there, and counted among the searching ones;
                                                               or (X273) from its sleep at a join or an await */
static _Atomic int nidle = 0;                               /* idle workers (changed under mu, read without) */
static _Atomic uint8_t *looking = NULL;                     /* (X177f) per worker: in search, looking for a task (a helped computation may call it) */
static _Atomic int nlooking = 0;                            /* (X177f) of them, how many */
static _Atomic int nsearching = 0;                          /* workers in their loop looking for a task: while there is one, a queued task wakes no other */
static _Atomic int nsleepers = 0;                           /* tasks at a join or an await whose worker sleeps: a task queued below one wakes it */
static _Atomic int nawaiting = 0;                           /* of them, at an await (changed under mu) */
static void help_init(void);                                /* helped computations (the long copy, co-execution), below */
/* (X297) the threads that this process has started for the runtime, counted where each is started: the workers, the watcher of futures, the taker
   of loops and the helpers of calls that may wait.  None of them ends.  0 in the child of a fork, which has none of its parent's (nobody_else).
   Not here: those of the layer of devices, which a child does not have (no_devices, rt/c/pa68vec.c), and those of the reference
   engine, which asks the system otherwise (rt/c/pa68ffi.c) */
static _Atomic int own_threads = 0;
static int nworkers = 1; static _Atomic int threads_started = 0;
static int world_many = 0;                                 /* (X273) the program has threads beside the main thread that take part in collections, or may get them any
                                                              moment: set by the thread that makes the first of them while it is alone (many_threads) */
static pthread_t main_thread;                              /* (X273) */
static pa_task **waits_on = NULL;                          /* per worker: the future it sleeps for (under mu) */
/* the queues (X16): one per worker.  A task is queued on the worker that creates it; that worker takes its newest first, the
   others its oldest.  Each queue has a lock of its own, held for the few instructions of one operation */
typedef struct {
  pthread_mutex_t mu;
  pa_task **buf; int64_t cap, top, bottom;   /* the queued tasks are buf[top .. bottom - 1], the oldest first */
  _Atomic int64_t count;                     /* bottom - top, for a look without the lock */
  _Atomic(pa_task *) newest;                 /* buf[bottom - 1], NULL when empty: likewise */
  int64_t queued, own, taken, below, sleeps_idle, sleeps_blocked, loops, loops_cut, futures_idle, splits, walked;   /* what its worker did, for the report (PA68_POOL_VERBOSE): tasks queued; run from
                                                its own queue, from another's when idle, from another's at a join or an await; its sleeps */
  _Atomic int64_t oldest_seq;                /* the stamp (seq) of buf[top], the largest number when empty: likewise */
  _Atomic int64_t running;                   /* the tasks its worker is running or about to start, one inside the other: such a worker owes a cancellation
                                                point when an outcome is fixed (doom); for the report: who is still at work at the end */
  _Atomic int64_t spec;                      /* (X158) the futures its worker runs that it started when idle (written by the worker alone, read by the watcher) */
} __attribute__((aligned(128))) pa_queue;
static pa_queue *queues = NULL;    /* per worker: the children of groups it has queued */
static __thread int64_t push_seq = 0;   /* counts what this worker queues: the stamps of its tasks */
static __thread int64_t walked_here = 0;   /* (X206) counted here and handed to the queue's record a thousand at a time: the record's line is read by every worker that searches, and a poll asks the cancellation test (a step) while an outcome is outstanding */
static void walk_step(void) { if (++walked_here >= 1024 && queues) { queues[pa_worker].walked += walked_here; walked_here = 0; } }   /* (a helper thread, worker 0 too, walks no chain) */
static pa_queue *fqueues = NULL;   /* per worker: the futures it has queued.  Apart from the children: only an idle worker or its awaiter runs a future,
                                      and the entry of a future run by its awaiter may stay behind; among the children it would hide them */
static int64_t search_ns = 50000;   /* how long a worker with nothing to run looks for a task before it sleeps (PA68_SEARCH_NS): a sleep and a wake-up cost about that */
static int64_t chunk_ns = 20000;    /* the time a chunk of a DPAR FOR should take at least (PA68_CHUNK_NS) */
static int64_t measure_ns = 5000;   /* for how long the first iterations of a DPAR FOR are measured before the rest is cut (PA68_MEASURE_NS) */
static int64_t late_ns = 0;         /* (X273) how long an iteration goes on before the rest behind it is begun by others (PA68_LATE_NS; 0: never, and with one worker) */
/* (X273) of the rests that are offered (offer_rest, below); here, among what is seldom written: every loop reads them */
static __thread int offers_open = 0;        /* how many of its own this worker has in use */
static _Atomic int loops_watched = 0;       /* the taker's thread: 0 not made yet, 1 there, 2 there while the program allocates as one of one thread (alone_again); -1: nothing is offered
                                               any more (no thread, or no membarrier behind the start) */
static _Atomic int workers_due = 0;         /* the taker makes the workers, now or soon */
static int64_t reach_ns = 1000000;  /* (X158) the least time between two collections the watcher asks for (PA68_REACH_NS; 0: it asks for none) */
static int pool_verbose = 0;
static _Atomic int64_t groups_left = 0;   /* groups whose creator ended before the join (abandon_open), for the report */
/* stop-the-world collection (R0.3) */
typedef struct { void *frame_top; char *ds_base, *ds_top; pa_task *task; } pa_roots;
static pa_roots *roots = NULL;     /* per worker: its roots as published when it parked or stopped (under mu) */
static _Atomic int collecting = 0; /* a collection is in progress: a worker reaching a poll or waking from a park waits for its end (looked at without the lock by a worker that searches) */
static int active = 1;             /* workers running compiled code (the main thread from the start); the collector waits for active == 1 */
static pthread_cond_t gc_cv = PTHREAD_COND_INITIALIZER;   /* the last running worker stopped; the collection ended */
static _Atomic int cancelling = 0; /* groups whose outcome is fixed and that are not joined yet: pa_gc_pending stays raised for them (R0.4); changed under mu */
static pa_task **sleeping = NULL;  /* per worker: the task at whose join or await it sleeps (under mu) */
static pa_task *_Atomic *await_of = NULL;      /* (X273) likewise: the future that task awaits, where tasks below it may be run meanwhile (find_for); NULL at a join */
static pa_task *_Atomic *sleeping_on = NULL;   /* (X206) per worker: the task it has announced itself the sleeper of (sleep_at), NULL none: read without the lock (wake_choice) */
static __thread pa_task *ip_here = NULL;       /* (X206) the nearest future this worker runs in place, NULL none (give_up_chain) */
static pa_task *_Atomic *ip_tops = NULL;       /* (X206) per worker: its ip_here, read under mu by after_marks for a worker asleep */
static _Atomic uint8_t *owes = NULL;   /* per worker: it was at work when an outcome was fixed and has not passed a cancellation point since (set under mu) */
static int owed = 0;               /* how many workers owe one (under mu): pa_gc_pending stays raised for them too */
static int64_t mem_now(void);
static int64_t gc_began = 0, gc_took = 0;   /* (X158) the last collection: when the world had stopped, how long it took from there (under mu) */
static _Atomic int64_t collections = 0;     /* (X158) the collections that have ended */
extern int32_t pa68_gc_due(void);  /* a collection is due by the allowance (rt/sys/src/gc.rs) */
static pa_task main_task;                                  /* the user task's record: the root of every dynamic chain */
extern void pa68_gc_multi(void);                           /* the allocator locks from now on (rt/sys/src/gc.rs) */
extern void pa68_gc_alone(void);                           /* (X273) and from here on no more: one thread allocates again */
extern void pa68_gc_thread_known(void);                    /* (X229) this thread takes part in the collections: it may allocate */
void pa_x_fiber_mark(void);

static void lock(void) { pthread_mutex_lock(&mu); pool_locks++; }
static void unlock(void) { pool_locks--; pthread_mutex_unlock(&mu); }
/* for tests alone (tests/native/stackend_test.c): f run with the pool's lock held, as no runtime path runs compiled code */
void pa_x_test_with_pool_lock(void (*f)(void)) { lock(); f(); unlock(); }
static pa_task *cur(void) { return pa_cur_task ? pa_cur_task : &main_task; }
/* under mu: this worker is about to wait (or has stopped at a poll): its roots published, no longer active; and back */
static void park_begin(void) {
  pa_roots *r = &roots[pa_worker]; r->frame_top = pa_gc_frame_top; r->ds_base = pa_ds_base; r->ds_top = pa_ds_top; r->task = pa_cur_task;
  if (--active == 1 && collecting) pthread_cond_broadcast(&gc_cv);
}
static void park_end(void) {
  while (collecting) pthread_cond_wait(&gc_cv, &mu);   /* not into compiled code while a collection scans */
  active++;
}
static void park(pthread_cond_t *cv) { park_begin(); pthread_cond_wait(cv, &mu); park_end(); }
static int no_main = 0;    /* (X297) this process is the child of a fork that a helper made, or a thread of a library's: the main thread is in the parent */
static int is_child = 0;   /* (X273) this process is the child of a fork that another process's workers were beside (fork_child): one thread of the pool is here */
static __attribute__((noinline, noreturn)) void left_alone(void) {
  static const char text[] = "pa68: error F-implementation: the child of a fork needs a thread of the process that made it\n";
  pa68_sys_exit_now(70, (const uint8_t *)text, sizeof text - 1);
}

static void offers_init(void);
static int64_t env_int(const char *name, int64_t dflt) {
  uint8_t buf[64]; int64_t n = pa68_sys_getenv((const uint8_t *)name, strlen(name), buf, sizeof buf - 1);
  if (n < 0) return dflt;
  buf[n] = 0; char *end; long v = strtol((char *)buf, &end, 10);
  return *end == 0 && end != (char *)buf ? v : dflt;
}
int pa_x_pool_workers(void) { return nworkers; }   /* (X170c) the helpers of the vector kernels: long rows at many workers */
void pa_x_pool_init(void) {
  { extern void pa_x_c_primal_stack(char *, char *); pa_x_c_primal_stack(pa_ds_base, pa_ds_limit); }   /* (X100) the main thread's data stack: the modules elaborated once */
  stacks_from_environment();   /* (X210) */
  main_thread = pthread_self();
  int64_t n = env_int("PA68_WORKERS", 1);
  if (n == 0) n = sysconf(_SC_NPROCESSORS_ONLN);
  if (n < 1) n = 1;
  if (n > 4096) n = 4096;
  nworkers = (int)n;
  waits_on = (pa_task **)calloc((size_t)nworkers, sizeof *waits_on); roots = (pa_roots *)calloc((size_t)nworkers, sizeof *roots);
  sleeping = (pa_task **)calloc((size_t)nworkers, sizeof *sleeping); owes = (_Atomic uint8_t *)calloc((size_t)nworkers, 1);
  await_of = (pa_task *_Atomic *)calloc((size_t)nworkers, sizeof *await_of);   /* (X273) */
  sleeping_on = (pa_task *_Atomic *)calloc((size_t)nworkers, sizeof *sleeping_on); ip_tops = (pa_task *_Atomic *)calloc((size_t)nworkers, sizeof *ip_tops);   /* (X206) */
  idle = (uint8_t *)calloc((size_t)nworkers, 1); woken_to_search = (uint8_t *)calloc((size_t)nworkers, 1);
  looking = (_Atomic uint8_t *)calloc((size_t)nworkers, 1);
  wake_cv = (pthread_cond_t *)calloc((size_t)nworkers, sizeof *wake_cv);
  size_t records = (size_t)nworkers + 1;   /* (X273: one more, the counts of the thread that looks at the loops) */
  if (posix_memalign((void **)&queues, 128, records * sizeof *queues) != 0 || posix_memalign((void **)&fqueues, 128, records * sizeof *fqueues) != 0) pa68_sys_exit(2);
  memset(queues, 0, records * sizeof *queues); memset(fqueues, 0, records * sizeof *fqueues);
  for (int w = 0; w < nworkers; w++) { pthread_cond_init(&wake_cv[w], NULL); pthread_mutex_init(&queues[w].mu, NULL); pthread_mutex_init(&fqueues[w].mu, NULL); queues[w].oldest_seq = fqueues[w].oldest_seq = INT64_MAX; }
  pa_x_cb_request_hook(cb_wake);   /* (X215d) */
  help_init(); watch_stacks();
  int64_t v = env_int("PA68_SEARCH_NS", -1); if (v >= 0) search_ns = v;
  v = env_int("PA68_CHUNK_NS", -1); if (v >= 0) chunk_ns = v;
  v = env_int("PA68_MEASURE_NS", -1); if (v >= 0) measure_ns = v;
  v = env_int("PA68_REACH_NS", -1); if (v >= 0) reach_ns = v;
  offers_init();

  pool_verbose = env_int("PA68_POOL_VERBOSE", 0) != 0;
  memset(&main_task, 0, sizeof main_task); main_task.state = PA_FUT_RUNNING; main_task.worker = 0; main_task.path = "main";
  main_task.runs = 1;   /* (X160) its children are made in its first run, which is never given up */
}
/* a collection is due (pa_gc_pending): yields 1 to the worker that collects, once every other worker is parked or stopped;
   a worker arriving while another collects publishes its roots, stops until the end and yields 0 */
/* A task is cancelled when it, or a task above it in the logical tree, is a child of a group whose outcome is fixed and
   lies after the failing index, or a child of a group its creator left before the join (abandon_open): its value is
   never consulted (5.11.2 step 3), and neither is anything below it (a handle created there reaches nobody else), so it
   stops at its next poll (8.6: cancellation points are the polls; a join that has ended and an await are such points
   too).  The mark is put into the task records when the outcome is fixed (doom), so the walk reads task records only,
   which live as long as the walker runs.  A mark is never taken back and the way up never changes, so a task once
   found cancelled stays so: a child dropped as cancelled (run_popped) has a joiner that finds itself cancelled at the
   end of its join, whenever that is.  A task that is cancelled while it runs, in place, a future created outside the
   cancelled part (a pending future it awaits: pa_x_await) cannot end before that future does, and the future cannot
   end with it, since others may await it: that run of the future is given up (X160, give_up_chain).  Whatever the run
   made is cancelled with it (the runs of a future are told apart: a task notes the run of its creator it was made in,
   of_run), the future unwinds at its next cancellation point, and complete puts it back, pending, for whoever awaits
   it next; its body runs again from the start (a body is an isolated computation: nothing it did is seen) */
static _Atomic int64_t dooms = 0;   /* twice the outcomes fixed with tasks under way, odd while one is being marked; while it is 0 no task is marked and nothing is walked */
/* The field doomed of a task record: 1 marked; -(d + 1) found not cancelled when dooms was d (d even).  Without the
   notes every task start, join and await walked the whole way up for the rest of the process once any outcome had been
   fixed (a ladder of pairs 20 000 deep: ten times its time); with a note on the first task only, a failure coming up a
   deep recursion, which fixes an outcome at every level, walked to the root at every level (X206).  The test, the notes
   and the marks log are task_cancelled in rt/c/pa68tasks.h; every pass that marks appends to the log before its first
   mark (doom, give_up_chain, the futures nothing reaches) */
static int cancelled(const pa_task *from) { return task_cancelled(from, atomic_load(&dooms)); }
/* pa_gc_pending is raised for a cancellation until the fixed group is joined and every worker that was running a task
   when the outcome was fixed has passed a cancellation point (it owes one).  The join alone is not enough: it waits for the
   group's children, not for the futures created below a cancelled child, and a worker running one of those that had
   not polled before the flag went down would never look again (it kept a worker busy for as long as the work lasted) */
static _Atomic int gc_wanted = 0;   /* (X158) a collection asked for by the watcher (below): pa_x_stop_world takes it as due */
/* the flag stays up while a collection is under way, whatever began it: one the watcher asked for has taken its request
   back (gc_wanted) when it waits for the workers to stop, and is not due by the allowance; a last owed look passed
   then lowered the flag, a worker in a long task never came to the runtime again, and the collector and every worker
   stopped for it waited for good (the review of X158: 3 to 9 runs in 48 at 128 workers) */
static void settle_flag(void) { if (atomic_load(&cancelling) == 0 && owed == 0 && !pa68_gc_due() && !atomic_load(&gc_wanted) && !atomic_load(&collecting) && !(atomic_load(&cb_due) && main_serves)) pa_gc_pending = 0; }   /* under mu; (X215d) up while a look at the callbacks is owed and the main thread can serve (cb_due and main_serves are written under mu on every side: the rule at cb_wake) */
static void ack_locked(void) { if (owes && owes[pa_worker]) { owes[pa_worker] = 0; owed--; settle_flag(); } }       /* under mu */
static void ack(void) { if (owes && atomic_load(&owes[pa_worker])) { lock(); ack_locked(); unlock(); } }
static void abandon_open(void);
/* (X160) the given-up runs: a future whose awaiter ran it in place and is to stop gives the run up, while it runs */
static __thread int inplace_depth = 0;   /* the futures this worker runs in place for an await, one inside the other */
static _Atomic int64_t given_back = 0;   /* futures put back pending, for the report */
/* t ends at its next cancellation point (run_given_up, run_stops: rt/c/pa68tasks.h).  (X206) A poll of the task this
   thread runs asks the walk once a count: until the count moves only a mark on the task itself or its run given up can
   make it stop (a pass that marks above it moves the count as it ends, and the next poll walks), so the answer that it
   does not stop is kept for the count with the task (fine_task, fine_at; forgotten where the thread's task changes).  A
   poll while an outcome is outstanding read the marks log at every turn where the count was odd, and the walk's end
   gives the parent of the task it ended at the count's note once (the chain of joins above asks with a note one level
   old: the review of X206, F1) */
static __thread const pa_task *fine_task = NULL; static __thread int64_t fine_at = -1;
static int stops(const pa_task *t) {
  if (t && (__atomic_load_n(&t->flags, __ATOMIC_ACQUIRE) & PA_TASK_INCALL)) return 0;   /* (X215, the first review's F5) inside a callback: its call is out (5.4), and the task is cancelled at the first cancellation point behind the call (the cancellation point and the join ask this alone) */
  int64_t d = atomic_load(&dooms);
  if (t && t == fine_task && d == fine_at && t == pa_cur_task) return __atomic_load_n(&t->doomed, __ATOMIC_ACQUIRE) > 0 || run_given_up(t);
  int r = run_stops(t, d);
  if (t && t == pa_cur_task) { fine_task = r ? NULL : t; fine_at = d; }   /* (NULL: the user task, which never stops) */
  return r;
}
/* (X158) the links of the pool between task records that are no reference of the language are hidden from the collector,
   which scans a record as words: the task a worker suspended to run another (below; a reachable future run in place
   above an awaiter would otherwise keep the awaiter), and the computation a task is part of (owner) */
#define PA_HIDDEN ((uintptr_t)1 << 63)
static pa_task *below_of(const pa_task *t) { return (pa_task *)((uintptr_t)t->below & ~PA_HIDDEN); }
static pa_task *computation_of(const pa_task *t) {   /* the future whose computation t is part of; NULL: the user task's */
  if (t == &main_task) return NULL;
  return t->kind == 0 ? (pa_task *)t : (pa_task *)(t->owner & ~PA_HIDDEN);
}
/* (X206) a future run in place by its awaiter that should give its run up (the awaiter is to stop, and the future still
   runs): run_to_give_up of rt/c/pa68tasks.h */
/* (X206) the futures run in place in a worker's chain, from the top, each naming the next below it (run_task sets
   it), so a look goes through these runs only, not through every task the worker runs nested.  And a run keeps the
   depth of the deepest awaiter of the runs at or below it (ipd): a run is to be given up only once its awaiter stops,
   which a pass that marks only deeper than the awaiter (doom: a group's tasks; give_up_chain: runs and what they made;
   the futures nothing reaches: anything) cannot bring about, so a look for the passes since a count goes down the chain
   only while ipd is no shallower than the least depth they marked (marked_after).  A failure coming up a recursion
   marks at every level, each deeper than every awaiter of the runs left below it: the look ends at the top of the
   chain, where it went through the whole chain at every level (f_mix at depth 100 000: 6.9e8 steps).  The nearest run
   in place of a worker's chain is ip_here (and ip_tops[w] for the others to read); each run names the next below it */
static int chain_to_give_up(const pa_task *top, int64_t md) { return runs_to_give_up(top, md, atomic_load(&dooms)); }   /* (rt/c/pa68tasks.h) */
/* under mu: the runs of a worker's chain (top, below, ...) that are to be given up, the lowest first (a future above it
   may be run in place by what the run made); yields how many.  (X206) In one pass, give_up_runs of rt/c/pa68tasks.h:
   the lowest run to be given up, then every run above it that is then, from below; the pass's entry of the marks log
   (one below its shallowest run: what the runs made; the runs themselves stop, and a run whose awaiter is a run given
   up lies above it in the same chain, in the same pass) and the count made odd before the first, even after the last.
   The loop went through the whole chain once for every run it gave up */
static pa_task **gu_runs = NULL; static int64_t gu_cap = 0;   /* (X206) under mu */
static int64_t give_up_begin(int64_t least) { marks_add(atomic_load(&dooms) + 2, give_up_depth(least), 0); return atomic_fetch_add(&dooms, 1) + 1; }
static int give_up_chain(pa_task *top, int64_t *md) {   /* top: the nearest run in place of the chain */
  int given = give_up_runs(top, md, atomic_load(&dooms), give_up_begin, &gu_runs, &gu_cap);
  if (given) atomic_fetch_add(&dooms, 1);
  return given;
}
/* under mu, after tasks were marked to stop (doom, give_up_chain): the poll flag is raised;
   a worker asleep at a join or an await gives up the runs of its chain that stand on a task that is to stop (until
   nothing changes: a run given up in one chain may make a task of another stop), and one at an await that is to stop
   is woken (it stops there; a sleeper at a join is woken by its last child as ever); every other worker that is
   running a task owes a cancellation point from here on.  One that is not (idle, looking for a task, its thread
   never created, or the main thread in the user task, which is no child and may sit in a read for as long as it
   likes) will count itself as running before it looks at the next task it starts, and the marks are set by then
   (run_popped).  A worker asleep looks when it wakes */
static void after_marks(int64_t md) {   /* (X206) md: the least depth the pass marked */
  __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE);
  for (int changed = 1; changed; ) {
    changed = 0;
    for (int w = 0; w < nworkers; w++) if (sleeping[w]) changed += give_up_chain(w == pa_worker ? ip_here : atomic_load(&ip_tops[w]), &md);
  }
  for (int w = 0; w < nworkers; w++) if (sleeping[w] && waits_on[w] && stops(sleeping[w])) pthread_cond_signal(&wake_cv[w]);
  for (int w = 0; w < nworkers; w++) if (w != pa_worker && atomic_load(&queues[w].running) > 0 && !sleeping[w] && !owes[w]) { owes[w] = 1; owed++; }
}
/* a look at the marks that does not stop the running task: the runs of this worker's chain that are to be given up are,
   and a cancellation point this worker owed is passed */
/* (X206) the count at which this worker's last look found nothing to give up: until the count moves nothing can change
   (a run put in place since was started by an awaiter that was not to stop at this count: pa_x_await's cancellation
   point), so the look is done once a count, where it went through the chain at every cancellation point */
static __thread int64_t looked = 0;
static int64_t unlooked(void) {   /* the least depth marked since this worker's last look found nothing; INT64_MAX: nothing since */
  if (atomic_load(&dooms) == looked) return INT64_MAX;
  int64_t m = marked_after(looked);
  return m < 0 ? 0 : m;
}
static void after_marks(int64_t md);
/* under mu: this worker's chain for the passes since its last look, which is then the count behind its own pass: the
   passes after_marks makes in the sleepers' chains are asked at the next look.  Taking the count behind them instead
   (P7 of the review of X206) would pass over them for this chain, which matters only where a sleeper's run they give
   up made an awaiter of this chain while the sleeper's awaiter was made in a run this pass gave up: a cycle of
   creation between the two chains.  It does not close: such an awaiter is newer than the run this pass gave up, so this
   worker took it while it ran inside that run, and a task taken there lies below the task whose wait it serves
   (needed_by: through children of groups; or below a future it awaits that lies below it, descends_from), so the
   sleeper's future lies inside the run given up and the awaiter is cancelled by this pass already.  The count is
   taken before them all the same: it costs nothing and leans on no argument */
static void give_up_look(int64_t md) {
  if (give_up_chain(ip_here, &md)) { int64_t c = atomic_load(&dooms); after_marks(md); looked = c; }
  else looked = atomic_load(&dooms);
}
static void look(void) {
  int64_t d = atomic_load(&dooms);
  if (inplace_depth > 0 && d > 0 && d != looked) {
    int64_t md = unlooked();
    if (chain_to_give_up(ip_here, md)) { lock(); md = unlooked(); if (md != INT64_MAX) give_up_look(md); unlock(); }
    else if (!(d & 1)) looked = d;
  }
  ack();
}
static void cancellation_point(void) { look(); if (stops(pa_cur_task)) { abandon_open(); pa_longjmp(pa_task_jb, 2); } }   /* never in the user task: it is no child */
void pa_x_cancel_poll_own(void) { KEEP_ERRNO; pa_x_poll_room(); cancellation_point(); }   /* (X299) in the texts of the standard environment and of the runtime core: no callback of another thread is taken up there.  Their tables and
   books are between two states at many a poll; so a routine of theirs is one action for the callbacks, but where it calls a routine of the program's or waits (Companion F 4.5) */
void pa_x_cancel_poll(void) { KEEP_ERRNO; pa_x_poll_room(); cb_serve_at_wait(); cancellation_point(); }   /* the C backend's poll at loop heads (no collection there); (X203b) the room first */
/* a call of a C function that may wait (NEST BLOCKING C, spec/foreign_interface.md 5.3; F6b): only the user task makes
   one (its routine is an unqualified PROC, which no deterministic body may call), on the main thread.  For the call
   the thread is no active worker: its roots are published as at a wait in the pool, so that a collection another
   worker starts does not wait for the function to return; coming back, it waits out a collection that runs.  Between
   the two the compiled code loads arguments and calls: no allocation, no poll (the emitters see to it).  The frame
   that holds what is lent to the function is in the published chain (a routine with a foreign call is never
   bare), and the collector moves nothing. */
static int fiber_call_out(void);    /* below: 1 when the calling constituent was handed to a helper thread, on which this returns (F6b-2) */
extern _Atomic int32_t pa_vec_away;  /* below (X172d) */
void pa_x_vec_home(void);
static int fiber_call_home(void);   /* below: 1 on a helper thread: the constituent goes back to the main thread, on which this returns */
static int parked_for_call = 0;     /* the main thread has left the count for a call it makes in place (main thread only) */
static __attribute__((noinline)) void park_call(void) { KEEP_ERRNO; lock(); park_begin(); unlock(); parked_for_call = 1; }   /* (X267: apart, so that a program of one thread pays nothing for the frame) */
static __attribute__((noinline)) void park_call_end(void) { KEEP_ERRNO; parked_for_call = 0; lock(); park_end(); unlock(); }
void pa_x_block_begin(void) {
  if (pa68_out_held) pa68_sys_flush_done();   /* (X76) what the program wrote before the function writes or waits: here, since nothing stands between this and the function */
  if (pa_vec_away) pa_x_vec_home();           /* (X172d) what lies on a device comes home before the function may give it to the system */
  if (fiber_call_out()) return;
  if (world_many) park_call();
}
/* (X172d) a wait for a device as a computation (the layer of devices, plan/x172_design.md 7.4): the thread leaves the active
   workers, its roots published, so that a collection another worker starts goes on; coming back it waits out a collection
   that runs.  Between the two the layer touches nothing of the collector's and runs no compiled code.  A constituent of a
   parallel clause that waits holds the other constituents (no fiber is switched: they are the main thread's) */
static __thread int parked_for_wait = 0;
void pa_x_wait_begin(void) { if (!world_many) return; lock(); park_begin(); unlock(); parked_for_wait = 1; }
void pa_x_wait_end(void) { if (!parked_for_wait) return; parked_for_wait = 0; lock(); park_end(); unlock(); }
void pa_x_block_end(void) {
  if (fiber_call_home()) { resumed(); return; }   /* (X215d: on the main thread again) */
  if (parked_for_call) park_call_end();
}
/* (X203b, F2) the handler of a fault, before it unwinds the main thread (an input of a compiled session) out of compiled
   code between pa_x_block_begin and the call: the park is given back as pa_x_block_end gives it back, while the frames
   it published still stand; the thread holds none of the pool's locks there (unwind_target).  Not on another thread:
   parked_for_call is the main thread's */
static void unpark_call(void) {
  if (!on_main_thread || !parked_for_call) return;
  parked_for_call = 0; lock(); park_end(); unlock();
}
/* for tests alone (tests/native/stackend_test.c): the calling thread's true end of its own stack, where the last stack of
   the thread ended, the room the runtime keeps; and the main thread's park for a call with the count of active workers */
void pa_x_test_stack_facts(uintptr_t *end, uintptr_t *ended_at, uintptr_t *room) { *end = own_end; *ended_at = stack_end_at; *room = STACK_ROOM; }
void pa_x_test_park(int *parked, int *act) { lock(); *parked = parked_for_call; *act = active; unlock(); }
int pa_x_test_asleep(int w) { lock(); int r = sleeping && w >= 0 && w < nworkers && sleeping[w] != NULL; unlock(); return r; }   /* (X206) worker w sleeps at a join or an await, parked (tests/native/pool_test.c) */
/* (V8b) the clock of a thread's work: it stands while the thread stands still for a collection, its own or another worker's.  A loop is
   measured by it, for its chunks and for a device: a collection that fell into the first iteration made all of them look as dear */
static __thread int64_t stood_still = 0, stands_from = 0;
static int64_t work_now(void) { return mem_now() - stood_still; }
int64_t pa_x_test_stood(void) { return stood_still; }   /* for tests alone (tests/native/block_test.c) */
static int stop_world(void);
/* (X273) the main thread, at a poll where a collection is due, in a program whose one other thread is the taker, nothing being offered: the
   taker allocates only while something is offered, and workers are made only then, so from here on this is a program of one thread again, until the next loop (watch_loops) */
static int alone_again(void) {
  int one = 1;
  if (atomic_load(&threads_started) || offers_open > 0 || atomic_load(&workers_due) || !atomic_compare_exchange_strong(&loops_watched, &one, 2)) return 0;
  pa68_gc_alone(); world_many = 0;
  return 1;
}
int pa_x_stop_world_own(void) { cancellation_point(); return stop_world(); }   /* (X299) likewise natively (pa_x_collect_own) */
int pa_x_stop_world(void) { cb_serve_at_wait(); cancellation_point(); return stop_world(); }   /* (X215d) a poll of the user task serves requests of callbacks */
int pa_x_stop_world_quiet(void) { return stop_world(); }   /* (X177f, F5) the same, no cancellation point (the layer's collections) */
static int stop_world(void) {
  if (is_child && !on_main_thread) return 0;   /* (X273: fork_child) */
  if (!world_many) { stands_from = mem_now(); return pa68_gc_due() || atomic_exchange(&gc_wanted, 0); }   /* (the second review's F5) a world of one thread is stopped, but the flag may stand for a cancellation or a look at the callbacks: a collection only where one is due */
  if (!atomic_load(&collecting) && !pa68_gc_due() && !atomic_load(&gc_wanted)) return 0;   /* the poll was raised for a cancellation: nothing to stop for, and no lock (every poll of every task comes here while one is under way) */
  if (!atomic_load(&threads_started) && alone_again()) return stop_world();
  stands_from = mem_now(); lock();
  if (collecting) { park_begin(); park_end(); unlock(); stood_still += mem_now() - stands_from; return 0; }
  if (!pa_gc_pending || !(pa68_gc_due() || atomic_load(&gc_wanted))) { unlock(); return 0; }   /* the collection this poll saw is over, or the poll was raised for a cancellation */
  collecting = 1; atomic_store(&gc_wanted, 0);
  while (active > 1) pthread_cond_wait(&gc_cv, &mu);
  gc_began = mem_now();   /* (X158) the collection's own time, not the wait for the slowest worker: a wait of 286 ms (a session's compilation) made the watcher's next request 14 s away */
  unlock();
  return 1;
}
void pa_x_resume_world(void) {   /* the sweep cleared the flag: raised again while cancellations are outstanding */
  lock();
  collecting = 0; gc_took = mem_now() - gc_began; atomic_fetch_add(&collections, 1);
  if (cancelling > 0 || owed > 0 || (atomic_load(&cb_due) && main_serves)) __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE);
  pthread_cond_broadcast(&gc_cv); unlock();
  stood_still += mem_now() - stands_from;
}

/* ---- failure outcomes ---- */
static pa_failure *new_failure(int status, const char *text, const char *note) {
  KEEP_ERRNO;
  pa_failure *f = (pa_failure *)malloc(sizeof *f); size_t a = strlen(text), b = note ? strlen(note) : 0;
  f->status = status; f->text = (char *)malloc(a + b + 1); memcpy(f->text, text, a); if (note) memcpy(f->text + a, note, b); f->text[a + b] = 0;
  return f;
}
static void free_failure(pa_failure *f) { if (f) { free(f->text); free(f); } }
/* raises f in the current context: recorded in the running task, which unwinds; or the program ends (8.8) */
static int session = 0;   /* a JIT session (X6b): a failure of the main thread ends the input, not the process (pa_x_jit_load runs the entry under pa_stop_jb) */
#include "pa68vec_told.h"   /* (V11) what the word `verify` tells at the end */
void pa_x_session_begin(void) { session = 1; }
static void input_fails(pa_failure *f);   /* (with the fibers) */
uint8_t pa_native_collects = 0;   /* (V7b, the review's F7) set where native code runs and collects: a natively compiled program's
                                     start (rt/c/pa68main.c) and a compiled session's (rt/c/pa68jit.c); never in a program through
                                     C, whatever objects of the runtime it links.  The layer of devices collects only where it is set */
__thread int pa_device_thread;   /* (V7b) this thread runs a body as a device would (pa_x_device_run): no worker's state is its own */
static void raise_failure(pa_failure *f) {
  const int left = errno;   /* (X267) a session's next input reads it (input_errno in rt/c/pa68jit.c) */
  /* (X215, D120) a failure that would leave a callback through the C frames waits for the call's return, the program's too: the
     reference engine cannot leave a C function in the middle, and no engine does */
  if (cb_bound && cb_bound->task == (void *)pa_cur_task) cb_hold(cb_bound, CB_FAIL, NULL, NULL, 0, f);
  cb_hold_outer(CB_FAIL, NULL, NULL, 0, f);   /* (a constituent of a clause inside a callback) */
  if (pa_cur_task || session) abandon_open();   /* the frames above the entry go: no child may be left writing into them */
  if (pa_cur_task) { free_failure(pa_cur_task->failure); pa_cur_task->failure = f; pa_longjmp(pa_task_jb, 1); }
  if (session) { input_fails(f); errno = left; pa_longjmp(pa_stop_jb, 1); }
  pa68_sys_flush(1); pa_write_cstr(2, f->text);
  pa68_sys_exit(f->status);
}
void pa_x_raise_text(int status, const char *text) {
  if (pa_device_thread) pa_longjmp(pa_task_jb, 1);   /* (V7b) on a thread that runs a body as a device would: its runner's flag, nothing allocated (no group, no owed look is that thread's) */
  raise_failure(new_failure(status, text, NULL));
}
/* the outcome propagated through an AWAIT at node (5.11.3).  (X203b) An outcome that passes the AWAIT it passed last (a
   recursion through futures: the end of a stack passes up every level) counts it in that note, "(N times)", as the
   reference interpreter does: the text grows by the places it passed, not by the levels */
static pa_failure *with_note(const pa_failure *f, int64_t node) {
  char note[1024]; note[0] = 0; pa_append_cstr(note, sizeof note, pa_pos(node)); pa_append_cstr(note, sizeof note, ": note: propagated through AWAIT");
  size_t len = strlen(f->text), nl = strlen(note);
  if (len >= 2 && f->text[len - 1] == '\n') {
    const char *end = f->text + len - 1, *b = end;
    while (b > f->text && b[-1] != '\n') b--;   /* the last line, [b, end) */
    size_t ll = (size_t)(end - b);
    long times = 0;
    if (ll == nl && memcmp(b, note, nl) == 0) times = 1;
    else if (ll > nl + 8 && memcmp(b, note, nl) == 0 && b[nl] == ' ' && b[nl + 1] == '(' && memcmp(end - 7, " times)", 7) == 0) {
      times = 0; for (const char *c = b + nl + 2; c < end - 7; c++) { if (*c < '0' || *c > '9' || times > 100000000000L) { times = 0; break; } times = 10 * times + (*c - '0'); }
    }
    if (times > 0) {
      char count[64]; count[0] = 0; pa_append_cstr(count, sizeof count, " ("); pa_append_int(count, sizeof count, times + 1); pa_append_cstr(count, sizeof count, " times)\n");
      size_t keep = (size_t)(b - f->text), c = strlen(count);
      pa_failure *g = (pa_failure *)malloc(sizeof *g); g->status = f->status; g->text = (char *)malloc(keep + nl + c + 1);
      memcpy(g->text, f->text, keep); memcpy(g->text + keep, note, nl); memcpy(g->text + keep + nl, count, c + 1);
      return g;
    }
  }
  pa_append_cstr(note, sizeof note, "\n");
  return new_failure(f->status, f->text, note);
}

/* ---- (X203b, D115) the end of a stack as a failure ----
   Where the program's compiled code lies: every native object registers its .text (an entry of its .init_array,
   src/backend/amdsysv.a68; its cold parts in .text.unlikely are not registered: a stack that ends there is the
   program's end, the safe side), and every C text of a program its object's .text likewise (a toplevel assembler
   statement of src/backend/cgen.a68: a label at its beginning, one in its subsection 1 behind every function, an
   entry of .init_array; no function moves for it).  Code of the runtime, of the C
   library, of Rust and of foreign libraries lies outside: a fault there may hold anything.  The table only grows (a
   session's objects are never unloaded), and the handler reads it without a lock. */
#define CODE_RANGES 16384
static uintptr_t code_lo[CODE_RANGES], code_hi[CODE_RANGES];
static _Atomic int ncode = 0;
static pthread_mutex_t code_mu = PTHREAD_MUTEX_INITIALIZER;
void pa_x_code_ranges(const void *lo, const void *hi) {
  pthread_mutex_lock(&code_mu);
  int n = atomic_load(&ncode);
  if (lo && (uintptr_t)hi > (uintptr_t)lo && n < CODE_RANGES) { code_lo[n] = (uintptr_t)lo; code_hi[n] = (uintptr_t)hi; n++; }
  atomic_store(&ncode, n);
  pthread_mutex_unlock(&code_mu);
}
static int in_code(uintptr_t pc) {
  int n = atomic_load(&ncode);
  for (int k = 0; k < n; k++) if (pc >= code_lo[k] && pc < code_hi[k]) return 1;
  return 0;
}
/* ---- (X267, D140) a fault inside a C function that the program calls (spec/foreign_interface.md 5.5) ----
   Such a fault is no failure of the program's (foreign code has no outcomes): the handler says which call was in progress
   and which signal came, behind what the program has written, and the signal ends the process as it would end a C program
   (its status, a core file where the system is asked for one).

   Which call it was, a word of the thread says (pa_c_call): the emitted text stores the node of the call before every
   call of a C function and 0 behind it (src/backend/amdsysv.a68, mark_call; cgen.a68, PA_C_CALL).  Nothing is asked of the
   stack, which the function may have written over, may have left for one of its own, or for which there may be no
   tables.  A callback sets the word aside: while the routine runs no C function does (pa_x_cb_enter, pa_x_cb_leave); a jump
   or a failure that leaves the callback leaves the word 0, which is right where it arrives.  A constituent's call marked
   BLOCKING stores the word of the helper thread that makes it.  So the word names the call that is in progress, not
   the code that failed: a handler of a library's that the system runs meanwhile is told so too.

   The function's name comes from the objects' tables (the section pa68_calls: a call's node and the distance to the
   name), which are read here alone.  No word, and a thread that the runtime does not know: one that a C library began.
   No word, and a thread of the runtime's: the program's own code or the runtime's, which is left to the system without a line. */
typedef struct { int32_t node, name; } pa_call_name;
static const pa_call_name *names_lo[CODE_RANGES], *names_hi[CODE_RANGES];
static _Atomic int nnames = 0;
void pa_x_call_names(const void *lo, const void *hi) {   /* an object registers its table as it registers its code (pa_x_code_ranges) */
  pthread_mutex_lock(&code_mu);
  int n = atomic_load(&nnames);
  if (lo < hi && n < CODE_RANGES) { names_lo[n] = (const pa_call_name *)lo; names_hi[n] = (const pa_call_name *)hi; atomic_store(&nnames, n + 1); }
  pthread_mutex_unlock(&code_mu);
}
static const char *function_of(int32_t node) {   /* the newest object first: a session gives the nodes of an input that it has thrown away again */
  for (int k = atomic_load(&nnames) - 1; k >= 0; k--)
    for (const pa_call_name *m = names_lo[k]; m < names_hi[k]; m++) if (m->node == node) return (const char *)&m->name + m->name;
  return "?";
}
/* a handler of a library's for SIGSEGV that was there when the program began: called as the system would call it, with the
   signals held back that it asked for and, where it asked for that, once: the default takes its place, and the next fault
   ends the program as the library has wished it.  1 where the signal is the library's */
static int library_handler(int sig, siginfo_t *si, void *context) {
  static _Atomic int spent = 0;
  if (sig != SIGSEGV || (!(segv_before.sa_flags & SA_SIGINFO) && (segv_before.sa_handler == SIG_DFL || segv_before.sa_handler == SIG_IGN))) return 0;
  if ((segv_before.sa_flags & SA_RESETHAND) && atomic_exchange(&spent, 1)) { pa_x_fault_leave(sig, si); return 1; }
  sigset_t held; sigemptyset(&held);
  memcpy(&held, &((ucontext_t *)context)->uc_sigmask, 8);   /* (the system's part of the set: what the thread held back) */
  for (int s = 1; s < NSIG; s++) if (sigismember(&segv_before.sa_mask, s) == 1) sigaddset(&held, s);
  if (!(segv_before.sa_flags & SA_NODEFER)) sigaddset(&held, sig);
  pthread_sigmask(SIG_SETMASK, &held, NULL);                /* (the way back from the handler restores the thread's) */
  if (segv_before.sa_flags & SA_SIGINFO) segv_before.sa_sigaction(sig, si, context); else segv_before.sa_handler(sig);
  return 1;
}
static const char *path_here(void);   /* below: the logical path of the task whose code the thread runs */
static int last_entry;
static void foreign_fault(int sig, siginfo_t *si, void *context) {
  if (library_handler(sig, si, context)) return;
  if (!pa_x_fault_sent(si) && !pa_device_thread) {   /* (a signal somebody sent is what it is) */
    if (pa_x_ffi_fault(sig, si)) return;   /* (the reference interpreter that this program is: it knows the place) */
    int more = session && !last_entry;
    const char *name = pa_c_call != 0 ? function_of(pa_c_call) : NULL;
    if (name && pa_x_runtime_name(name)) name = NULL;   /* (a function of the runtime's own, which a tool that PA/68 compiled calls through a hole, is no foreign code) */
    if (name) { pa_x_fault_end(sig, si, pa_pos(pa_c_call), name, path_here(), more); return; }
    if (!knows_thread) { pa_x_fault_end(sig, si, NULL, NULL, NULL, more); return; }
  }
  pa_x_fault_leave(sig, si);   /* not a C function's: the signal ends the program, without a word of ours */
}
static int input_running = 0;   /* a compiled session runs an input (run_entry, rt/c/pa68jit.c) */
static int between_inputs(void);   /* (X297) with the fibers: the text of a callback that runs while no input does */
static _Atomic int64_t stacks_ended = 0;   /* tasks whose stack ended and became their failure, for the pool's report */
void pa_x_input_running(int on) { input_running = on; if (on) cb_turn_back(); }   /* (F5: the input's polls serve what waited for it) */
/* the handler's question: where the stack has ended, may it unwind to an entry?  Every condition is one a fault there
   would break: code of the runtime or of a foreign library may hold a lock of the C library or Rust and leave a
   structure half made; a lock of the pool would stay held; the units of a group begun and not joined write into the
   frames that go (row 10 of the design); without a task or the session's input there is no entry but the program's */
static int unwind_target(void) {   /* where the code holds nothing of the runtime (the handler's and the poll's) */
  if (pool_locks != 0 || open_group != NULL) return 0;
  if (cb_bound) return 0;   /* (X215) inside a callback: C frames lie between, which nothing may leave in the middle (D120) */
  if (pa_cur_task) return 1;
  if (session && on_main_thread && (input_running || between_inputs())) return 2;
  return 0;
}
static int may_unwind(uintptr_t pc) { return in_code(pc) ? unwind_target() : 0; }
static void constituent_exhausted(void);   /* (X297) with the fibers: the input's, in a constituent or a callback: it fails there */
static void unwind_exhausted(int target) { if (target == 1) pa_longjmp(pa_task_jb, 3); constituent_exhausted(); pa_longjmp(pa_stop_jb, 3); }
static int stack_in_use(uintptr_t sp, uintptr_t *end, uintptr_t *top, int *fiber) {   /* the thread's own stack, or a fiber's */
  uintptr_t low = 0;
  if (own_hi != 0 && sp >= own_guard_lo && sp < own_hi) { *end = own_end; *top = own_hi; *fiber = 0; return 1; }
  if ((*top = fiber_top_of(sp, &low)) != 0) { *end = low + STACK_GUARD; *fiber = !on_user_stack(sp); return 1; }   /* (X210) */
  return 0;
}
/* (X203b) the last STACK_ROOM of every stack are the runtime's.  Where compiled code enters the runtime at a poll
   (pa_x_cancel_poll through C, pa_x_collect natively: the cancellation point, a collection), at an AWAIT, at the begin of
   a group (pa_x_group_begin: its units run in place at the spawn and at the join) or at a parallel loop (pa_x_dpar_for:
   the creator runs the first chunk), the runtime's own frames follow below: a collection, a task run in place on this
   stack, and behind a task the landing, complete and the return through the AWAIT or the join.  Near the end of a stack
   those would meet the end inside the runtime: the program's end where a task could fail, and a landing that faults
   again (F1: a task begun within a few hundred bytes of the end).  So with less than STACK_ROOM left on the stack in use
   (counted from its true end: own_end, a fiber's guard) the entry, which holds nothing yet, is that stack's end: the
   task's failure or the input's (the same landing), and where nothing can be unwound the program's end with the
   handler's line.  Through C a task polls at the entry of every routine it calls while a poll is pending, and one is
   pending whenever a sibling's outcome has just been fixed (two units of a DPAR that recurse at once): without the room
   the second unit's stack met its end in the cancellation point.  STACK_ROOM is the deepest path of the runtime's
   below such an entry measured, with room to spare (doc/native/stacks.md, "Where a stack ends") */
static void room_check(void) {
  uintptr_t sp = (uintptr_t)__builtin_frame_address(0), end, top; int fiber;
  if (!stack_in_use(sp, &end, &top, &fiber) || sp >= end + STACK_ROOM) return;
  stack_ended = fiber ? 2 : 1; stack_end_at = sp; stack_end_top = top;
  int target = unwind_target();
  if (target) unwind_exhausted(target);
  exhausted_end(fiber);
}
void pa_x_poll_room(void) { room_check(); }
/* at the landing, on the stack again (SIGSEGV is unblocked by the handler before its jump): the dead part of the stack
   that ended given back, from where it ended to a margin below the landing's frame, where the landing is on that stack
   (Q5: 128 workers that each ran a task to its end would keep 32 GiB).  The floating-point state needs nothing: the
   kernel hands a handler a clean one (the x87 stack empty, MXCSR its default), and the jump keeps it
   (tests/native/stackend_test.c, fp-state) */
static void stack_landing(void) {
  uintptr_t here = (uintptr_t)__builtin_frame_address(0), page = 4096;
  uintptr_t lo = (stack_end_at + page) & ~(page - 1), hi = (here > ((uintptr_t)64 << 10) ? here - ((uintptr_t)64 << 10) : 0) & ~(page - 1);
  if (stack_end_at < here && here < stack_end_top && lo < hi) madvise((void *)lo, hi - lo, MADV_DONTNEED);
}
static pa_failure *stack_failure(void) {   /* the failure of the stack that ended, in the context it ended in */
  pa_task_path_sync();
  char text[PA_PATH_CUT + 128]; text[0] = 0;
  pa_append_cstr(text, sizeof text, stack_ended == 2 ? "pa68: error F-resource-exhaustion: the stack of a parallel constituent is exhausted in task "
                                                     : "pa68: error F-resource-exhaustion: the stack is exhausted in task ");
  pa_append_path(text, sizeof text, pa_task_path); pa_append_cstr(text, sizeof text, "\n");
  stack_ended = 0;
  return new_failure(71, text, NULL);
}
void pa_x_input_exhausted(void) {   /* the session's landing (run_entry), of the user task's own stack: the input fails as by any failure, the session goes on */
  stack_landing(); input_fails(stack_failure());
}

/* ---- task paths (8.8) ---- */
static char *path_of_future(int64_t node) {   /* the current path, /ASYNC@position: a block of the heap, which goes with the future's record */
  pa_task_path_sync();
  char seg[512]; seg[0] = 0; pa_append_cstr(seg, sizeof seg, "/ASYNC@"); pa_append_cstr(seg, sizeof seg, pa_pos(node));
  size_t a = (size_t)pa_task_path_len, b = strlen(seg); char *p = (char *)pa_heap_raw(a + b + 1);
  memcpy(p, pa_task_path, a); memcpy(p + a, seg, b + 1); return p;
}
static char *copy_path(void) { pa_task_path_sync(); char *p = (char *)malloc((size_t)pa_task_path_len + 1); memcpy(p, pa_task_path, (size_t)pa_task_path_len + 1); return p; }
static void set_path(const char *path) {   /* the worker's path ((X203b) as far as one character beyond the cut: pa_path_add) */
  size_t a = strlen(path); if (a > PA_PATH_CUT + 1) a = PA_PATH_CUT + 1;
  memcpy(pa_task_path, path, a); pa_task_path[a] = 0; pa_task_path_len = (int)a;
}
static void set_child_path(const pa_group *g, int64_t node) {   /* the worker's path up to the index: the group's path, /KIND@position[ */
  set_path(g->path);
  pa_path_add("/"); pa_path_add(g->kind); pa_path_add("@"); pa_path_add(pa_pos(node)); pa_path_add("[");
}
static void set_index(int base, int64_t index) {   /* the worker's path: index] after the base */
  char d[32]; d[0] = 0; pa_append_int(d, sizeof d, index); pa_append_cstr(d, sizeof d, "]");
  pa_task_path_len = base; pa_task_path[base] = 0; pa_path_add(d);
}

/* ---- tasks ---- */
static pa_task *new_task(int kind, void (*run)(pa_task *), pa_frame *env, void *args, int64_t scope, int64_t node) {
  pa_task *t = (pa_task *)pa_heap(sizeof(pa_task));   /* scanned as words: the environ and the arguments stay alive with the task */
  t->kind = kind; t->state = PA_FUT_PENDING; t->run = run; t->env = env; t->args = args; t->scope = scope; t->node = node;
  t->parent = cur(); t->env_seed = pa_env_counter; t->worker = -1;
  if (cb_bound && cb_bound->task == (void *)pa_cur_task) { t->flags |= PA_TASK_INCB; atomic_store(&cb_tasks_made, 1); }   /* (X215, the first review's F5: task_cancelled stops above it) */
  place_task(t);   /* (X206) */
  t->of_run = __atomic_load_n(&t->parent->runs, __ATOMIC_ACQUIRE);   /* (X160) the creator's run it is made in */
  t->owner = (uintptr_t)(kind == 0 ? NULL : computation_of(t->parent)) | PA_HIDDEN;   /* (X158) */
  return t;
}
static void fix_outcome(pa_group *g);
static void release_group(pa_group *g) {
  if (atomic_fetch_sub(&g->refs, 1) == 1) { free(g->task_done); free(g->task_first); free(g->tasks); free(g->marks); free(g->path); free_failure(g->failure); free(g); }
}
static _Atomic int32_t *sleeper_of(pa_task *t) { return (_Atomic int32_t *)&t->sleeper; }
/* under mu: the worker sleeping at a join or an await of task a, if one does and has not been woken yet, is woken.  The
   sign is turned in one step against the sleeper's own leaving (sleep_at takes the field back to 0 without the lock):
   whichever of the two finds it positive counts the sleeper out */
static int wake_sleeper(pa_task *a, int for_task) {   /* yields 1 when it has woken one; for_task: for a queued task, not because its wait is over (hand_on) */
  int32_t w = atomic_load(sleeper_of(a)), at = w - 1;
  if (w <= 0) return 0;
  if (for_task) woken_to_search[at] = 1;   /* (read by the sleeper once it has seen the sign turned) */
  if (atomic_compare_exchange_strong(sleeper_of(a), &w, -w)) { atomic_fetch_sub(&nsleepers, 1); pthread_cond_signal(&wake_cv[at]); return 1; }
  if (for_task) woken_to_search[at] = 0;
  return 0;
}
/* the bookkeeping after a task ran (or was dropped).  A child of a group takes the pool's lock only where something is to
   be told: a failure, an outcome that may be fixed by now, a joiner asleep when the last child ends.  Each of these is
   decided by two stores and two loads in opposite order on the two sides (the completion counts, then looks whether a
   failure is recorded or the joiner sleeps; the other side records, then looks at the counts), so one of them sees the other */
static void spawn(pa_task *t);
static void complete(pa_task *t, int failed) {   /* failed: 0 it ended, 1 it failed, 2 it was cancelled */
  pa_group *g = t->group;
  if (!g) {   /* a future: its state and its awaiters under the lock, as the search for a cycle of awaits reads them */
    /* a cancelled future has no value; whoever holds its handle is cancelled too and stops at its await, so the text below is seen by nobody */
    if (failed == 2) { free_failure(t->failure); t->failure = new_failure(70, "pa68: error F-implementation: a cancelled future was awaited\n", NULL); }
    lock();
    /* (X160) a run given up (its awaiter stopped while it ran in place) is put back pending, whatever it came to: what it
       made is cancelled, and an outcome it reached after the mark may rest on that.  The mark is set under the lock and
       only while the future runs, so an outcome published here is never given up afterwards */
    int back = run_given_up(t) && !cancelled(t);
    if (back) { free_failure(t->failure); t->failure = NULL; t->flags &= ~PA_TASK_INPLACE; atomic_store((_Atomic int32_t *)&t->state, PA_FUT_PENDING); }
    else atomic_store((_Atomic int32_t *)&t->state, failed ? PA_FUT_FAILED : PA_FUT_VALUE);
    __atomic_store_n(&t->worker, (int32_t)-1, __ATOMIC_RELEASE);
    if (atomic_load(&nawaiting) > 0) for (int w = 0; w < nworkers; w++) if (waits_on[w] == t) pthread_cond_signal(&wake_cv[w]);
    unlock();
    if (back) { atomic_fetch_add(&given_back, 1); spawn(t); }   /* (queued again: an idle worker may run it before it is awaited, as at its creation) */
    return;
  }
  if (failed == 1) {
    lock();
    int64_t least = atomic_load(&g->failed);
    if (least == 0 || t->at < least) { free_failure(g->failure); g->failure = t->failure; atomic_store(&g->failed, t->at); }
    else free_failure(t->failure);
    t->failure = NULL;
    unlock();
  }
  atomic_store(&g->task_done[t->tasknum], 1);
  int64_t done = atomic_fetch_add(&g->done, 1) + 1;
  if (done < g->ntasks) { if (atomic_load(&g->failed) != 0) { lock(); fix_outcome(g); unlock(); } }
  else if (atomic_load(sleeper_of(t->parent)) > 0) { lock(); wake_sleeper(t->parent, 0); unlock(); }   /* (the group's creator joins it; its record lives as long as a child's does) */
  release_group(g);
}
static int64_t mem_now(void);
/* ---- (X273) the rest behind an iteration that goes on ----
   The worker of a chunk runs it in parts and looks at the clock between two of them (below), so an iteration that takes
   long held up whatever lies behind it: a loop's rest until its creator had run the first iteration, a chunk's rest until
   the dear one was over, with every other worker idle.  So while a part runs, the rest behind it is offered: a thread that
   looks at the offers now and then (loops_main, below) finds the parts that go on, makes chunks of the rest and queues them,
   where a worker is hungry.  It is the only taker, and what it makes is what the creator of the loop, or the chunk's
   worker, would have made.

   Whose the rest is, two words say, one for each side.  The chunk's worker writes `from`: the first iteration offered (those
   up to `last` with it), OFFER_NONE between two parts and in the last one, OFFER_FREE where no chunk has the offer.  The
   thread that looks, the taker, writes `hand`: HAND_LOOKING, behind which it reads `from` and decides, and then HAND_OFF where the
   rest stays, or HAND_TAKEN.
     worker, behind the part:  from := OFFER_NONE;   reads hand
     taker:                    hand := HAND_LOOKING;  reads from
   Each stores first and reads second, so one of the two sees the other.  Where the taker reads OFFER_NONE it has come
   too late and takes nothing.  Where the worker reads HAND_OFF, the rest is its own.  Where it reads HAND_LOOKING it waits for
   the decision, which is never long: the taker parks nowhere meanwhile, waits for no collection, and for no lock but
   those that are held for a few lines (this worker holds none).  HAND_TAKEN: the chunk ends with this part.  So
   while the taker decides, a chunk that still offers cannot end, and its record, its group, the arguments of the loop in
   the creator's frame and the row stand.
   A part that is left by a failure, a cancellation or the end of a stack takes its rest back in run_task, before the
   chunk completes (offers_end): behind that, others may read the tables of the group, which the taker makes larger for a
   loop's first chunk.  t->last is the end of the part under way, as ever, and the worker's alone.

   A store and a load of another word behind it change places in a processor unless something stands between the two.
   A locked instruction would, and costs a loop of a hundred cheap iterations a tenth of its time (it waits until the
   results are in the cache).  The taker comes seldom, so it pays for both: membarrier (2) makes every thread of the
   process pass such a point.  Where the system does not have it, the worker's side has a fence (offers_fence).  Where it refuses it
   later, as behind a filter of system calls that the program has set up meanwhile, the taker has come too late, every time.

   A worker has OFFERS offers, one for each chunk it runs, one inside the other: of more, the inner ones, the smaller
   pieces, offer nothing */
enum { OFFERS = 8, OFFER_FREE = 0, OFFER_NONE = -1, LOOKS_APART = 16, PARTS_BESIDE = 4 };
enum { HAND_OFF = 0, HAND_LOOKING, HAND_TAKEN };
typedef struct {
  _Atomic int64_t from, since;      /* by the worker: what is offered; when the part under way began */
  _Atomic int hand;                 /* by the taker; HAND_TAKEN is put back by the worker, which has read it */
  pa_task *t;                       /* the chunk */
  const pa_dpar_for_args *a;        /* its loop's arguments, where it is the loop's first chunk (kind 3); else NULL */
  int64_t last;                     /* the chunk's last iteration */
  int64_t first, control;           /* its first one, and the control value of that */
} __attribute__((aligned(128))) pa_offer;
static pa_offer *offers = NULL;             /* OFFERS for each worker */
static int offers_fence = 0;                /* the worker's side has a fence of its own: the system has no membarrier */
static _Atomic int loops_asleep = 0;        /* it sleeps until a loop begins */
static sem_t loops_wake;
static _Atomic int64_t loops_beside = 0, rests_beside = 0;   /* loops cut beside their first iterations, rests of chunks taken: for the report */
static int watch_loops(void);
#ifdef PA_OFFER_AT   /* tests/native/offer_test.c: the points of the race, where it stops a thread */
#define OFFER_TEST 1
extern void PA_OFFER_AT(int point);
void pa_x_test_offers_taken(int64_t *loops, int64_t *rests) { *loops = atomic_load(&loops_beside); *rests = atomic_load(&rests_beside); }
#else
#define PA_OFFER_AT(point) ((void)0)
#endif
enum { AT_OFFERED = 1, AT_BACK, AT_WAITING, AT_LATE, AT_LOOKING, AT_DECIDED, AT_SLEEPY, AT_ASLEEP, AT_REFUSED, AT_WOKEN, AT_MAKING, AT_CHILD, AT_COLLECTS, AT_TAKES, AT_NOTED };
static void offers_init(void) {   /* at the pool's start */
  if (nworkers == 1) return;
  late_ns = env_int("PA68_LATE_NS", 50000);
  /* on pages of their own: beside a line that all workers write, a worker's own is taken away again and again by processors
     that fetch neighbours ahead (90 ns a part with 32 workers) */
  size_t size = ((size_t)nworkers * OFFERS * sizeof *offers + 4095) & ~(size_t)4095;
  if (late_ns <= 0 || posix_memalign((void **)&offers, 4096, size) != 0) { late_ns = 0; return; }
  memset(offers, 0, size); sem_init(&loops_wake, 0, 0);
  /* asked for here, where the program has one thread: with several the system waits until every processor has passed a point
     of rest, tens of milliseconds, and so does the end of a program that ends meanwhile */
  offers_fence = syscall(SYS_membarrier, MEMBARRIER_CMD_REGISTER_PRIVATE_EXPEDITED, 0, 0) != 0;
}
static inline void offers_order(void) {   /* between the worker's store and its load: the compiler keeps them in order; the processor does by the taker's doing */
  atomic_signal_fence(memory_order_seq_cst);
  if (offers_fence) atomic_thread_fence(memory_order_seq_cst);
}
static pa_offer *offer_open(pa_task *t, const pa_dpar_for_args *a) {   /* for chunk t before its first part; NULL: nothing will be offered */
  if (late_ns <= 0 || offers_open == OFFERS) return NULL;
  int there = atomic_load_explicit(&loops_watched, memory_order_relaxed);
  if (there != 1 && (there < 0 || !watch_loops())) return NULL;
  pa_offer *o = &offers[(int64_t)pa_worker * OFFERS + offers_open++];
  o->t = t; o->a = a; o->first = t->index; o->control = t->control;
  return o;
}
/* A thread has from the one that makes it the signals it holds back, the processors it may use, the way it is scheduled and how it rounds.
   The workers that the taker makes are to have those of the program's thread, as if that had made them.  So that thread notes
   them itself, while there are no workers, where it begins a loop that lies in no other, and in no callback.  The taker
   does not ask the system for them when it makes the workers: that is in the middle of an iteration, and a C function may have
   the thread otherwise for its own time.  system holds SIGCHLD back while a command runs, the start of a program all
   signals, a look at each processor pins the thread to one; and a function that calls the program back may hold a signal back
   meanwhile.  Workers would keep that for good, and give it to the programs they start.
   A note is three calls of the system, as much as a short loop: NOTES of them at once, and one in NOTE_NS from then on */
enum { NOTES = 1000, NOTE_NS = 20000, HOW = 48 };   /* HOW: the bytes of the first form of a sched_attr; its first word is its size, 0 where the system has refused it */
typedef struct { int there; uint32_t csr; uint16_t cw; sigset_t held; cpu_set_t may; uint32_t how[HOW / 4]; } pa_note;
static pa_note noted;            /* the program's thread's */
static int64_t note_due = 0;
static __attribute__((noinline)) void note_program(int64_t now) {
  if (cb_bound && noted.there) return;
  if (note_due < now - (int64_t)NOTES * NOTE_NS) note_due = now - (int64_t)NOTES * NOTE_NS;
  note_due += NOTE_NS; noted.there = 1;
#if defined(__x86_64__)
  noted.csr = __builtin_ia32_stmxcsr(); __asm__ volatile("fnstcw %0" : "=m"(noted.cw));
#endif
  pthread_sigmask(SIG_SETMASK, NULL, &noted.held);
  if (sched_getaffinity(0, sizeof noted.may, &noted.may) != 0) CPU_ZERO(&noted.may);
  if (syscall(SYS_sched_getattr, 0, noted.how, HOW, 0) != 0) noted.how[0] = 0;
  PA_OFFER_AT(AT_NOTED);
}
static void offer_rest(pa_offer *o, int64_t from, int64_t last, int64_t since) {   /* the iterations from .. last, behind the part that begins now */
  int began = atomic_load_explicit(&o->from, memory_order_relaxed) == OFFER_FREE;
  if (began && offers_open == 1 && since >= note_due && !atomic_load_explicit(&threads_started, memory_order_relaxed)) note_program(since);
  o->last = last; atomic_store_explicit(&o->since, since, memory_order_relaxed);
  atomic_store_explicit(&o->from, from, memory_order_release);
  if (!began) return;
  /* the chunk's first offer: stored, then the look whether the taker sleeps, which it says before it looks at the offers
     once more: again one of the two sees the other.  Behind it the taker stays awake while the offer is in use */
  offers_order();
  PA_OFFER_AT(AT_OFFERED);
  if (atomic_load_explicit(&loops_asleep, memory_order_relaxed) && atomic_exchange(&loops_asleep, 0)) sem_post(&loops_wake);
}
static __attribute__((noinline)) int offer_decided(pa_offer *o) {   /* the taker was there: 1 the rest is the worker's again, 0 it is taken */
  int hand;
  PA_OFFER_AT(AT_WAITING);
  for (int spins = 0; (hand = atomic_load(&o->hand)) == HAND_LOOKING; ) help_relax(&spins);
  if (hand == HAND_OFF) return 1;   /* (decided so once: a later look finds OFFER_NONE) */
  atomic_store(&o->hand, HAND_OFF);
  return 0;
}
static inline int offer_back(pa_offer *o) {   /* behind the part: likewise */
  PA_OFFER_AT(AT_BACK);
  atomic_store_explicit(&o->from, OFFER_NONE, memory_order_relaxed);
  offers_order();
  return atomic_load_explicit(&o->hand, memory_order_acquire) == HAND_OFF ? 1 : offer_decided(o);
}
static void offers_end(int keep) {   /* the chunk that took the offers behind the first `keep` has ended, however it did */
  while (offers_open > keep) {
    pa_offer *o = &offers[(int64_t)pa_worker * OFFERS + --offers_open];
    if (atomic_load_explicit(&o->from, memory_order_relaxed) > 0) offer_back(o);   /* (left in the middle of a part) */
    atomic_store_explicit(&o->from, OFFER_FREE, memory_order_release);
  }
}
/* the iterations of a DPAR FOR chunk.  The loop's body is compiled as a chunk routine (X18): one call of the thunk runs
   the iterations t->index to t->last in index order, the control value starting at t->control and stepping by t->by,
   each value put into its element of t->results; the routine writes the index it is at into pa_task_index, which the
   logical path reads and from which a failing chunk's index is taken (run_task).  A cancelled chunk stops at a poll
   inside the routine, which has one at the head of its loop or before whatever its body allocates.
   The first chunk of a loop (kind 3) is run by the creating worker and measures what an iteration costs: it calls the
   routine for a batch of iterations at a time, as many as took a quarter of measure_ns so far, and looks at the clock
   between two batches, so iterations that suddenly cost more are noticed after few of them.  It ends, with t->last the
   last iteration it ran, once measure_ns have passed and the rest of the loop is estimated at four chunks of chunk_ns
   or more; a loop that never gets there is run here to its end */
static void run_parts(pa_task *t);
/* (V8a) a chunk of the iterations a device has marked (kind 4): those of the group's list from t->index to t->last, neighbours in
   one call of the routine, each call a chunk of its own.  The indices rise as in every chunk, so the least that fails is the
   chunk's failure; and what the list leaves out has the device's result, so the least of the group is the loop's.
   (V8a's review, F3) The clock is looked at as in run_parts, and the rest of the chunk's marks split in two by the same
   rule: which iterations a device leaves to the host says nothing of what they cost, and the loop's first chunk need not have
   met any like them */
static int worth_splitting(int64_t rest, double each, int64_t ns); static double cost_of(int64_t ns, int64_t done, int64_t part, int64_t n); static int64_t batch_of(double each, int64_t n);
static int wanted(const pa_group *g); static void split_at(pa_task *t, int64_t mid, int64_t control); static void ensure_threads(void);
static int64_t mark_at(const pa_group *g, int64_t k) {   /* the place in the list of the first iteration not below k */
  int64_t lo = 0, hi = g->nmarks;
  while (lo < hi) { int64_t mid = lo + (hi - lo) / 2; if (g->marks[mid] < k) lo = mid + 1; else hi = mid; }
  return lo;
}
static void run_marked(pa_task *t) {
  const pa_group *g = t->group; int64_t first = t->index, control = t->control, i = mark_at(g, first), to = mark_at(g, t->last + 1);   /* (marks i .. to - 1 are left) */
  int looks = nworkers > 1 && !g->inline_mode; int64_t batch = looks ? 1 : INT64_MAX, n = 0, done = 0, start = looks ? mem_now() : 0, part_start = start;
  pa_offer *o = looks && to - i > 1 ? offer_open(t, NULL) : NULL;   /* (X273) the rest: the marks behind the part */
  while (i < to) {
    int64_t last = t->last, k = g->marks[i], end = k; n++;
    while (++i < to && n < batch && g->marks[i] == end + 1) end++, n++;
    int offered = o && i < to;
    if (offered) offer_rest(o, g->marks[i], last, part_start);
    t->index = k; t->last = end; t->control = control + (k - first) * t->by;
    t->run(t);
    t->last = last;
    if (offered && !offer_back(o)) to = i;
    cancellation_point();
    if (n < batch || i == to) continue;
    int64_t now = mem_now(), ns = now - start; done += n;
    double each = cost_of(ns, done, now - part_start, n);
    if (worth_splitting(to - i, each, ns)) {
      ensure_threads();   /* (few cheap marks are the creator's alone: the others may not be there yet) */
      if (wanted(g)) { int64_t mid = i + (to - i) / 2; split_at(t, g->marks[mid], control + (g->marks[mid] - first) * t->by); to = mark_at(g, t->last + 1); }
    }
    batch = batch_of(each, n); n = 0; part_start = now;
  }
  t->index = first; t->control = control;
}
/* (V8h) the first iterations of a loop that a device may take (kind 5): as any loop's, and then until one dear moment no longer makes the average (pa68par_look.h) */
static __attribute__((noinline)) void run_looked(pa_task *t) {
  int64_t first = t->index, last = t->last, control = t->control, start = work_now(), batch = 1, k = first; pa_look x = { 0 };
  for (;;) {
    int64_t end = last - k < batch ? last : k + batch - 1;
    t->index = k; t->last = end; t->control = control + (k - first) * t->by;
    t->run(t);
    cancellation_point();
    int64_t ns = work_now() - start, done = end - first + 1, rest = last - end;
    batch = pa_look_next(&x, ns, end - k + 1, rest, ns >= measure_ns && (double)rest * (double)ns >= 4.0 * (double)chunk_ns * (double)done, measure_ns, nworkers);
    if (end == last || !batch) break;   /* t->last is the last one run */
    k = end + 1;
  }
  t->group->each = pa_look_each(&x, measure_ns); t->index = first; t->control = control;
}
static __attribute__((noinline)) void run_offered(pa_task *t) { if (t->kind == 4) run_marked(t); else run_looked(t); }   /* (apart, so that the frame of every task is no larger for them) */
static void run_chunk(pa_task *t) {
  set_child_path(t->group, t->node); pa_task_index_base = pa_task_path_len;   /* the index is written when the path is read (pa_task_path_sync) */
  pa_task_index = t->index;
  if (t->kind >= 4) { run_offered(t); return; }   /* (4, 5: a loop's that a device was asked for) */
  if (t->kind == 2 && !t->group->inline_mode) { run_parts(t); return; }
  if (t->kind != 3) { t->run(t); return; }
  pa_offer *o = t->group->offered && t->last > t->index ? offer_open(t, t->group->offered) : NULL;   /* (X273; before the clock is read: a program's first loop makes the taker here) */
  int64_t first = t->index, last = t->last, control = t->control, part_start = mem_now(), start = part_start - stood_still, batch = 1, k = first;
  t->group->began = part_start;   /* (the taker's clock; the loop is measured by that of the thread's work, V8b) */
  for (;;) {
    int64_t end = last - k < batch ? last : k + batch - 1;
    int offered = o && end < last;
    if (offered) offer_rest(o, end + 1, last, part_start);
    t->index = k; t->last = end; t->control = control + (k - first) * t->by;
    t->run(t);
    if (offered && !offer_back(o)) last = end;   /* the rest is cut already */
    cancellation_point();
    if (end == last) break;
    part_start = mem_now();
    int64_t ns = part_start - stood_still - start, done = end - first + 1, rest = last - end;
    if (ns >= measure_ns && (double)rest * (double)ns >= 4.0 * (double)chunk_ns * (double)done) break;   /* t->last is the last one run */
    batch = ns > 0 ? done * (measure_ns / 4) / ns : 2 * done;
    batch = batch < 1 ? 1 : batch > 4096 ? 4096 : batch;
    k = end + 1;
  }
  t->index = first; t->control = control;
}
/* (X159) a chunk of a loop that was cut: its iterations in parts, the clock looked at between two (parts of about a
   quarter of chunk_ns, as the creator's first chunk measures them), and the rest split in two where the loop has nothing
   queued (X273) and a worker is hungry (idle, looking for a task, or asleep at a join: the joiner of this loop may be one) and the rest is worth two
   chunks by what the iterations here cost.  The upper half becomes a new chunk of the group, queued where the loop's
   other chunks were (split_at), and this one goes on with the lower half.  So iterations that turn out dearer than
   the first ones the creator measured no longer leave one worker with a long chunk while the others wait at the
   join.  What an iteration costs is taken as the larger of the average so far and the last part's, and nothing is
   split before the chunk has run as long as a chunk should (chunk_ns): a chunk of even iterations is about done
   then, and a first part of one iteration that met a fresh page of the result (a page fault, microseconds at 128
   workers) once made every chunk of a loop of cheap iterations split, again and again, until the tables were full.
   The split is made under mu, where an outcome is fixed and the task tables are read: a group whose outcome is
   fixed, a chunk that is to stop and tables without room split nothing.  With one worker a chunk is the whole loop
   and runs in one call, as before */
static void queue_push_on(pa_queue *q, pa_task *t); static void wake_for(pa_task *t);
static double cost_of(int64_t ns, int64_t done, int64_t part, int64_t n) {   /* what an iteration costs: the larger of the average so far and the last part's */
  double each = (double)ns / (double)done, recent = (double)part / (double)n; return recent > each ? recent : each;
}
static int worth_splitting(int64_t rest, double each, int64_t ns) { return rest >= 2 && ns >= chunk_ns && (double)rest * each >= 2.0 * (double)chunk_ns; }
static int64_t batch_of(double each, int64_t n) {   /* the iterations of the next part */
  int64_t batch = each > 0 ? (int64_t)((double)(chunk_ns / 4) / each) : 2 * n;
  return batch < 1 ? 1 : batch > 4096 ? 4096 : batch;
}
/* a chunk of t's group for the iterations first .. last, the control value of the first given: a sibling of t, not its
   child, as old as t, by whatever thread it is made */
static pa_task *beside(const pa_task *t, int kind, int64_t first, int64_t last, int64_t control) {
  pa_task *n = new_task(kind, t->run, t->env, t->args, 0, t->node);
  n->parent = t->parent; n->of_run = t->of_run; n->owner = t->owner; n->env_seed = t->group->env_seed;
  n->flags = (n->flags & ~PA_TASK_INCB) | (t->flags & PA_TASK_INCB);   /* (X215, the first review's F5) where t was made inside its creator's callback, so was n */
  place_task(n);   /* (X206) among the parents it was given */
  n->group = t->group; n->index = n->at = first; n->last = last; n->control = control; n->by = t->by; n->es = t->es; n->results = t->results;
  n->seq = t->seq;
  return n;
}
/* (X273) a chunk remembers the parts split from it, until its worker has seen to them (run_popped); the last ones alone: a chunk is
   split only while nothing of its loop is queued (wanted, rest_taken), so what was split from it before has been taken by then.
   The part with the least index, and at each the next one of those that were made at once, in fields that a chunk has no
   other use for (its results go into the row, and it has no scope of its own), pointers for the collector like any word of the record */
static pa_task **part_of(pa_task *t) { return (pa_task **)&t->value; }
static pa_task **beside_of(pa_task *t) { return (pa_task **)&t->scope; }
/* the k chunks n[0 ..] made beside t become t's group's, and are queued, n[k - 1] the newest.  0 where the group's outcome
   is fixed, t is to stop or the tables have no room.  Room is an entry nobody has had; and (again) where there is
   none, one whose task has ended: nothing asks of such an entry any more.  A chunk that its own worker splits does without:
   that bounds how often a loop is split, and what is not split is done all the same; behind an iteration that goes on
   the rest would wait for it */
static int join_group(pa_task *t, pa_task *const *n, int k, int again) {
  pa_group *g = t->group;
  lock();
  int64_t at[PARTS_BESIDE]; int found = 0;
  if (!__atomic_load_n(&g->fixed, __ATOMIC_ACQUIRE) && !stops(t)) {
    for (; found < k && g->used + found < g->cap; found++) at[found] = g->used + found;
    if (again) for (int64_t looks = 0; found < k && looks < g->used; looks++, g->next = g->next + 1 < g->used ? g->next + 1 : 0) if (atomic_load(&g->task_done[g->next])) at[found++] = g->next;
  }
  int ok = found == k;
  if (ok) {
    for (int j = 0; j < k; j++) {
      int64_t c = at[j]; if (c >= g->used) __atomic_store_n(&g->used, c + 1, __ATOMIC_RELAXED);   /* (split_at looks at it without the lock) */
      n[j]->tasknum = c; __atomic_store_n(&g->task_first[c], n[j]->index, __ATOMIC_RELEASE); atomic_store(&g->task_done[c], 0); __atomic_store_n(&g->tasks[c], n[j], __ATOMIC_RELEASE);
    }
    atomic_fetch_add(&g->refs, k); atomic_fetch_add(&g->ntasks, k);
  }
  unlock();
  if (!ok) return 0;
  for (int j = 0; j < k; j++) *beside_of(n[j]) = j > 0 ? n[j - 1] : NULL;
  *part_of(t) = n[k - 1];   /* (its worker reads them behind the chunk, which does not end while the taker is here) */
  /* on the queue of the loop's creator, where its join takes them as it takes the other chunks; the joiner is woken if it
     sleeps there.  On the splitter's own queue a part could lie under the chunks of a loop nested in this one while the
     splitter waits at that loop's join (which takes nothing else from its own queue), out of the sight of this loop's
     joiner (which looks at the newest entries of other queues only): kept back until the splitter's chunk ends, the time
     the split was to save */
  for (int j = 0; j < k; j++) queue_push_on(&queues[g->home], n[j]);
  int joiner = atomic_load(sleeper_of(t->parent)) > 0;
  if (joiner) { lock(); joiner = wake_sleeper(t->parent, 1); unlock(); }
  if (!joiner) wake_for(n[k - 1]);   /* (the joiner takes one, and hands the search for the others on) */
  return 1;
}
static void split_at(pa_task *t, int64_t mid, int64_t control) {   /* the iterations up to mid - 1 stay, those from mid (its control value given) go */
  if (__atomic_load_n(&t->group->used, __ATOMIC_RELAXED) >= t->group->cap) return;
  pa_task *n = beside(t, t->kind, mid, t->last, control);
  if (join_group(t, &n, 1, 0)) { t->last = mid - 1; queues[pa_worker].splits++; }
}
static int hungry(void) { return atomic_load(&nidle) > 0 || atomic_load(&nsearching) > 0 || atomic_load(&nsleepers) > 0; }   /* (a sleeper at the loop's join takes the part: wake_for wakes it) */
/* (X273) and something is to be split for it: not while the loop has chunks queued, which it takes first.  Chunks split at a loop's
   start, while the workers came one after the other, filled the tables, and at its end, where it matters, none could be split */
static int wanted(const pa_group *g) { return atomic_load_explicit(&((pa_group *)g)->queued, memory_order_relaxed) == 0 && hungry(); }
static void run_parts(pa_task *t) {
  pa_offer *o = t->last > t->index ? offer_open(t, NULL) : NULL;   /* (X273) */
  int64_t first = t->index, control = t->control, k = first, batch = 1, done = 0, start = mem_now(), part_start = start;
  for (;;) {
    int64_t last = t->last, end = last - k < batch ? last : k + batch - 1;
    int offered = o && end < last;
    if (offered) offer_rest(o, end + 1, last, part_start);
    t->index = k; t->last = end; t->control = control + (k - first) * t->by;
    t->run(t);
    if (offered && !offer_back(o)) last = end;   /* others have the rest */
    t->last = last;
    cancellation_point();
    if (end == last) break;
    int64_t now = mem_now(), ns = now - start, part = now - part_start, n = end - k + 1, rest = last - end;
    done += n; part_start = now;
    double each = cost_of(ns, done, part, n);
    if (worth_splitting(rest, each, ns) && wanted(t->group)) { int64_t mid = end + 1 + rest / 2; split_at(t, mid, control + (mid - first) * t->by); }
    batch = batch_of(each, n);
    k = end + 1;
  }
  t->index = first; t->control = control;
}
/* (V7b) the iterations first..last of a DPAR FOR body run on a thread that is no worker, as a device would run them (the
   sim's host form: rt/c/pa68vec_sim.c): the chunk routine called with a task record of its own (C storage: the routine
   reads its fields, nothing here is the collector's), a data stack of the thread's own (a body's variables of plain
   values: lazily mapped zero pages, made at the thread's first run, of the size asked then: a worker's, 1 GiB, unless the
   device's record says less) and its frames on no chain the collector walks (an eligible body holds nothing of the heap
   but what its creator holds too, and allocates nothing: DEVSUBSET).  Its polls do nothing (pa_device_thread: no
   collection waits for this thread, which takes part in none, and the creator waits parked).  Every failure unwinds here
   and is the layer's flag, the host computes the rest again (the review of V7b, F1: a body the host runs fine must not
   end the program on the device's thread): an iteration's (raise_failure records it in the task), the end of the data
   stack (pa_ds_on_device, which rt/c/pa68rt.h asks before it says the data stack is exhausted), the end of the thread's
   machine stack (stack_fault: a fault in the guard of the thread's own stack, which note_own_stack learns at the
   thread's first run; the thread is made with a guard of STACK_GUARD, rt/c/pa68vec_sim.c), and (X203b) a poll entered
   with less than the runtime's room left on that stack (room_check, from its true end: unwound to the task's buffer, the
   thread being in a task that holds no lock and no group).  So nothing on this thread ends the program.  1 where an
   iteration failed or a stack ended (*failed_at the iteration it was at) */
void pa_ds_on_device(void) { if (pa_device_thread) siglongjmp(device_jb, 1); }   /* (V7b: rt/c/pa68rt.h, pa_ds_exhausted) */
int pa_x_device_run(void (*run)(void *task), void *env, const char *args, int64_t first, int64_t last, int64_t control, int64_t by,
                    char *results, int64_t es, int64_t *failed_at, int64_t data_stack) {
  static __thread char *ds_base, *ds_end;
  if (!ds_base) {
    size_t n = data_stack > 0 && (uint64_t)data_stack < ((uint64_t)1 << 30) ? ((size_t)data_stack + 15) & ~(size_t)15 : (size_t)1 << 30;   /* (a worker's: worker_main) */
    ds_base = (char *)pa68_sys_alloc_zeroed(n); if (!ds_base) return -1;
    ds_end = ds_base + n; alt_stack(); note_own_stack(0);
  }
  pa_task *t = (pa_task *)calloc(1, sizeof *t); if (!t) return -1;
  t->kind = 2; t->run = (void (*)(pa_task *))run; t->env = (pa_frame *)env; t->args = (void *)args; t->worker = -1;
  t->index = t->at = first; t->last = last; t->control = control; t->by = by; t->es = es; t->results = results;
  pa_device_thread = 1; pa_cur_task = t; pa_ds_base = pa_ds_top = ds_base; pa_ds_limit = ds_end; pa_gc_frame_top = NULL; pa_task_index = first;
  volatile int r = 0;
  if (sigsetjmp(device_jb, 1) == 0) {   /* (the ends of the stacks: from a signal handler too, so the mask is restored) */
    if (setjmp(pa_task_jb) == 0) t->run(t);   /* (a failure, pa_x_raise_text; the room's end, room_check) */
    else { r = 1; *failed_at = pa_task_index; }
  } else { r = 1; *failed_at = pa_task_index; }
  free_failure(t->failure); free(t);
  pa_cur_task = NULL; pa_device_thread = 0;
  return r;
}
/* runs t on this worker: the worker's context saved around it, a failure unwinds here and is recorded */
static int run_task(pa_task *t) {   /* yields 0 it ended, 1 it failed, 2 it was cancelled */
  /* the path is saved as text: a task that is no descendant (a pending future awaited in place) writes its own over the buffer */
  pa_task_path_sync();
  pa_task *saved_task = pa_cur_task; int saved_len = pa_task_path_len; void *saved_frame = pa_gc_frame_top; char *saved_ds = pa_ds_top;
  char saved_path[saved_len + 1]; memcpy(saved_path, pa_task_path, (size_t)saved_len + 1);
  int saved_base = pa_task_index_base; int64_t saved_index = pa_task_index; pa_task_index_base = 0;
  jmp_buf saved_jb; memcpy(&saved_jb, &pa_task_jb, sizeof(jmp_buf));
  pa_group *saved_open = open_group; open_group = NULL; int saved_offers = offers_open;
  t->below = (pa_task *)((uintptr_t)saved_task | PA_HIDDEN); t->frame_base = saved_frame; t->ds_mark = saved_ds; __atomic_store_n(&t->worker, (int32_t)pa_worker, __ATOMIC_RELEASE);
  int inplace = t->kind == 0 && (t->flags & PA_TASK_INPLACE);   /* (X160) */
  pa_task *saved_ip = ip_here;   /* (X206) the runs in place of this chain, and their deepest awaiter */
  if (inplace) { place_run(t, saved_task, saved_ip); ip_here = t; if (ip_tops) atomic_store_explicit(&ip_tops[pa_worker], t, memory_order_release); }   /* (read under mu, behind this worker's park: a release store, no fence at every run) */
  if (t->kind == 0) __atomic_store_n(&t->runs, t->runs + 1, __ATOMIC_RELEASE);
  if (inplace) inplace_depth++;
  atomic_fetch_add(&queues[pa_worker].running, 1);
  if (pa_env_counter < t->env_seed) pa_env_counter = t->env_seed;   /* the task's environs are newer than its captures; a worker's ages stay monotone */
  pa_cur_task = t; fine_task = NULL;   /* (X206) */
  int failed = 0;
  switch (setjmp(pa_task_jb)) {
  case 0:
    if (t->kind >= 2) run_chunk(t);
    else { t->at = t->index; if (t->kind == 1) { set_child_path(t->group, t->node); set_index(pa_task_path_len, t->index); } else set_path(t->path); t->run(t); }
    break;
  case 1: failed = 1; if (t->kind >= 2) t->at = pa_task_index; break;   /* a failure outcome, recorded by raise_failure; a chunk fails at the iteration it was at */
  case 3: stack_landing(); free_failure(t->failure); t->failure = stack_failure(); failed = 1; if (t->kind >= 2) t->at = pa_task_index; atomic_fetch_add(&stacks_ended, 1); break;   /* (X203b) its stack ended (stack_fault, room_check) */
  default: failed = 2; break;  /* cancelled at a poll: no outcome */
  }
  if (offers_open > saved_offers) offers_end(saved_offers);   /* (X273) before anything reads the group's tables */
  pa_cur_task = saved_task; fine_task = NULL; pa_gc_frame_top = saved_frame; pa_ds_top = saved_ds;   /* (X206: fine_task) */
  if (!saved_task && !main_serves) cb_turn_back();   /* (the second review's F5) the main thread serves again: what its tasks' polls let down */
  memcpy(pa_task_path, saved_path, (size_t)saved_len + 1); pa_task_path_len = saved_len; pa_task_index_base = saved_base; pa_task_index = saved_index;
  memcpy(&pa_task_jb, &saved_jb, sizeof(jmp_buf)); open_group = saved_open;
  if (inplace) { inplace_depth--; ip_here = saved_ip; if (ip_tops) atomic_store_explicit(&ip_tops[pa_worker], saved_ip, memory_order_release); }   /* (X206) */
  atomic_fetch_sub(&queues[pa_worker].running, 1);
  complete(t, failed);
  return failed;
}

/* ---- chiplets (X13): where the runtime says which threads belong where, and where it does not ----
   A chiplet is the group of cores sharing the third-level cache, as the system reports it
   (cpuN/cache/index3/shared_cpu_list).  What was measured on eight chiplets of eight cores (2026-11-10):
   - a chiplet's path to memory is what a long copy exhausts: 25 GiB a second on one core, 32 on the eight cores of
     one chiplet, 70 on five cores of five chiplets, and no more on all; left to the scheduler, eight threads copied
     at anything between the two;
   - workers bound for good, to cores or to chiplets, meet the workers of every other PA/68 program there: 16 programs
     of four workers at once took 6.4 s bound to the first four cores, 1.5 s bound to the chiplet each had started in,
     and 0.67 s unbound (the scheduler balances between programs, a bound worker cannot follow).
   So the workers are not bound.  A long copy (below) binds its participants, for as long as it runs, each to a
   chiplet of its own while there are chiplets, because there the runtime knows what the scheduler cannot: that these
   threads must not share a path to memory.  Which core of the chiplet is free stays the scheduler's knowledge.
   PA68_PLACES=0 leaves that to the scheduler too. */
static cpu_set_t *chiplet_cpus = NULL;   /* per chiplet: those of the cpus the process may use that it holds */
static int nchiplets = -1;               /* -1: not looked up yet */
static cpu_set_t free_cpus;              /* the cpus the caller of the copy under way may use: its participants are bound inside them and return to them */
static pthread_t *threads = NULL;                      /* per worker: its thread */
static int first_number_in(const char *dir, int cpu, const char *file) {   /* of a list file of the system's cpu directory; -1 when unreadable */
  char path[160]; path[0] = 0;
  pa_append_cstr(path, sizeof path, dir); pa_append_int(path, sizeof path, cpu); pa_append_cstr(path, sizeof path, file);
  int fd = open(path, O_RDONLY); if (fd < 0) return -1;
  char text[32]; ssize_t n = read(fd, text, sizeof text - 1); close(fd);
  if (n <= 0 || text[0] < '0' || text[0] > '9') return -1;
  int v = 0; for (ssize_t i = 0; i < n && text[i] >= '0' && text[i] <= '9'; i++) v = v * 10 + (text[i] - '0');
  return v;
}
static void find_chiplets(void) {   /* under mu, once: at the first long copy that calls helpers */
  nchiplets = 0;
  cpu_set_t allowed_cpus; CPU_ZERO(&allowed_cpus);
  if (env_int("PA68_PLACES", 1) == 0 || sched_getaffinity(0, sizeof allowed_cpus, &allowed_cpus) != 0) return;
  int ids[CPU_SETSIZE];   /* the chiplets are numbered from 0 as they are met */
  chiplet_cpus = (cpu_set_t *)calloc(CPU_SETSIZE, sizeof *chiplet_cpus);
  for (int c = 0; c < CPU_SETSIZE; c++) if (CPU_ISSET(c, &allowed_cpus)) {
    int id = first_number_in("/sys/devices/system/cpu/cpu", c, "/cache/index3/shared_cpu_list"); if (id < 0) id = 0;
    int k = 0; while (k < nchiplets && ids[k] != id) k++;
    if (k == nchiplets) { ids[nchiplets++] = id; CPU_ZERO(&chiplet_cpus[k]); }
    CPU_SET(c, &chiplet_cpus[k]);
  }
  if (nchiplets == 1) nchiplets = 0;   /* one chiplet: nothing to say */
}
static int chiplet_here(void) {   /* the number of the chiplet the calling thread runs in */
  int c = sched_getcpu();
  for (int k = 0; k < nchiplets; k++) if (c >= 0 && CPU_ISSET(c, &chiplet_cpus[k])) return k;
  return 0;
}
static void bind(int w, int chiplet) {   /* worker w into a chiplet, as far as the caller may use it */
  cpu_set_t s;
  if (nchiplets > 0) { CPU_AND(&s, &chiplet_cpus[chiplet], &free_cpus); if (CPU_COUNT(&s) > 0) pthread_setaffinity_np(threads[w], sizeof s, &s); }
}
static void release(int w) { if (nchiplets > 0) pthread_setaffinity_np(threads[w], sizeof free_cpus, &free_cpus); }   /* and free again */

/* ---- helped computations (X13's long copy, generalised by X177f): one computation of slabs, taken by the caller and
   idle workers of the pool ----
   A helped computation is nslabs slabs, slab i done by work (ctx, i).  The caller is participant 0; the idle workers it
   calls singly (help_call: the nearest idle worker after it; where the computation is bound by memory, into the chiplet
   with the fewest participants so far) are the others, of ranks 1, 2, ... in the order they come.  Slabs are taken by a
   counter.  The caller raises `limit` (the slabs that may be taken) and `allowed` (a helper of a rank below it takes
   slabs): at once (pa_x_help_run) or round by round (the long copy measures its participants so, below); it lowers `keep`
   (a helper of that rank or above leaves).  help_end lets the helpers go: one called and not yet come is revoked (it
   stays away when it wakes), the caller waits only for those that came, each of which ends the slab it holds and leaves.
   A slab whose work refuses (0) ends the taking: no slab is taken after it.

   Nothing but time depends on how many come.  The helpers run no compiled code and touch only what the work touches:
   the caller stays active (it never parks between help_begin and help_end), so no collection starts while helpers work,
   and a helper held at its wake-up by a collection that is waiting for the caller is not waited for.  One helped
   computation at a time (help_busy): a second one meanwhile is done by its caller alone. */
enum { PA_HELP_MAX = 256 };
typedef int (*help_work)(void *ctx, int64_t slab);   /* 1 done; 0 refused: no slab is taken after it */
static struct {
  help_work work; void *ctx;                     /* the computation under way */
  int64_t nslabs; int bound;                     /* its slabs; its participants bound to chiplets (a computation bound by memory) */
  _Atomic int64_t next, done, limit;             /* slabs taken; slabs finished; slabs that may be taken (raised by the caller) */
  _Atomic int allowed, keep;                     /* helpers of a rank below allowed take slabs; those of rank keep and above leave */
  _Atomic int joined, left;                      /* helpers that came (their ranks are 1 .. joined) and that left */
  _Atomic int refused;                           /* a slab's work refused */
  int ncalled, called[PA_HELP_MAX], chiplet[PA_HELP_MAX];   /* under mu: the participants called (0 is the caller), their workers and chiplets */
} help;
static _Atomic int help_busy = 0;          /* a helped computation is under way (or claimed: pa_x_help_claim) */
static uint8_t *help_called = NULL;        /* per worker: called to the computation under way and not yet there (under mu) */
static int mem_workers = 1;                /* the participants the last long copy ended with: measured in, where the next one starts */
static size_t mem_long = (size_t)8 << 20, mem_slab = (size_t)2 << 20;
static int mem_fixed = 0;                  /* PA68_MEM_WORKERS: the participants of every long copy, nothing measured (0: measured in) */
static size_t mem_past_cache = (size_t)24 << 20;   /* a copy of this length or more is stored past the caches: three quarters of the shared cache the system reports */
static int mem_verbose = 0;
static void help_init(void) {
  help_called = (uint8_t *)calloc((size_t)nworkers, 1);
#ifdef _SC_LEVEL3_CACHE_SIZE
  long shared = sysconf(_SC_LEVEL3_CACHE_SIZE); if (shared > 0) mem_past_cache = (size_t)shared / 4 * 3;
#endif
  int64_t v = env_int("PA68_MEM_LONG", 0); if (v > 0) mem_long = (size_t)v;   /* the tests force the lengths low */
  v = env_int("PA68_MEM_SLAB", 0); if (v > 0) mem_slab = (size_t)v;
  v = env_int("PA68_MEM_WORKERS", 0); if (v > 0) mem_fixed = v > PA_HELP_MAX ? PA_HELP_MAX : (int)v;
  v = env_int("PA68_MEM_PAST_CACHE", 0); if (v > 0) mem_past_cache = (size_t)v;
  mem_verbose = env_int("PA68_MEM_VERBOSE", 0) != 0;
}
static inline void cpu_pause(void) {
#if defined(__x86_64__) || defined(__i386__)
  __builtin_ia32_pause();
#endif
}
static inline void help_relax(int *spins) {   /* waiting for another participant: briefly in place, then the core is offered to others */
  if (++*spins < 4096) cpu_pause(); else sched_yield();
}
static int help_take(void) {   /* one slab, if one may be taken */
  int64_t i = atomic_load(&help.next);
  while (i < atomic_load(&help.limit)) if (atomic_compare_exchange_weak(&help.next, &i, i + 1)) {
    /* a slab taken behind a refusal is not begun: the refusal is read behind the swap, the one place it is read (the
       review of X177f, F6: read before the swap only, a refusal stored between the two let the slab begin) */
    if (atomic_load(&help.refused)) { atomic_fetch_add(&help.done, 1); return 0; }
    if (!help.work(help.ctx, i)) atomic_store(&help.refused, 1);
    atomic_fetch_add(&help.done, 1);
    return 1;
  }
  return 0;
}
static void help_serve(int rank) {   /* a called worker, until the caller lets it go */
  int spins = 0;
  while (rank < atomic_load(&help.keep)) {
    if (rank < atomic_load(&help.allowed) && help_take()) spins = 0; else help_relax(&spins);
  }
  atomic_fetch_add(&help.left, 1);
}
/* under mu: one more idle worker is called (or, X177f, one that looks for a task), the nearest after the caller (where the
   computation is bound, into the chiplet with the fewest participants so far, the next after the caller's among
   equals); 0 when none is */
static int help_call(void) {
  if (help.ncalled == PA_HELP_MAX || (atomic_load(&nidle) == 0 && atomic_load(&nlooking) == 0)) return 0;
  int target = 0, least = -1;
  if (help.bound) for (int i = 1; i <= nchiplets; i++) {
    int c = (help.chiplet[0] + i) % nchiplets, load = 0;
    for (int j = 0; j < help.ncalled; j++) if (help.chiplet[j] == c) load++;
    if (least < 0 || load < least) { target = c; least = load; }
  }
  int best = -1;
  for (int i = 1; i < nworkers && best < 0; i++) {   /* (X177f: or one that looks for a task, which sees the call and comes) */
    int w = (pa_worker + i) % nworkers;
    if (!help_called[w] && (idle[w] || atomic_load(&looking[w]))) best = w;
  }
  if (best < 0) return 0;
  if (idle[best]) { idle[best] = 0; atomic_fetch_sub(&nidle, 1); }   /* (the review of X177f, F7: the chiplet is bound where it comes) */
  __atomic_store_n(&help_called[best], 1, __ATOMIC_RELEASE);
  help.called[help.ncalled] = best; help.chiplet[help.ncalled] = target; help.ncalled++;
  pthread_cond_signal(&wake_cv[best]);
  return 1;
}
static void start_threads(void);
/* the computation is this caller's (help_busy is held): its state set, the pool's threads started where they are not */
static void help_start(help_work work, void *ctx, int64_t nslabs, int bound) {
  lock();
  if (!threads_started) start_threads();   /* (16 workers start in under a millisecond, 128 in three) */
  help.work = work; help.ctx = ctx; help.nslabs = nslabs; help.bound = bound;
  atomic_store(&help.next, 0); atomic_store(&help.done, 0); atomic_store(&help.limit, 0); atomic_store(&help.refused, 0);
  atomic_store(&help.allowed, 1); atomic_store(&help.keep, PA_HELP_MAX + 1); atomic_store(&help.joined, 0); atomic_store(&help.left, 0);
  help.ncalled = 1; help.called[0] = pa_worker; help.chiplet[0] = 0;
  if (bound) {
    if (nchiplets < 0) find_chiplets();
    if (nchiplets > 0 && pthread_getaffinity_np(pthread_self(), sizeof free_cpus, &free_cpus) != 0) nchiplets = 0;   /* (no binding without knowing what to return to) */
    help.chiplet[0] = chiplet_here(); bind(pa_worker, help.chiplet[0]);
  }
  unlock();
}
static int help_begin(help_work work, void *ctx, int64_t nslabs, int bound) {   /* 0: another is under way, or the pool has one worker */
  int expect = 0;
  if (nworkers == 1 || !atomic_compare_exchange_strong(&help_busy, &expect, 1)) return 0;
  help_start(work, ctx, nslabs, bound);
  return 1;
}
/* the helpers let go: those called and not come are revoked, those that came are waited for (each ends its slab); the
   computation is no longer this caller's.  Yields the helpers that came */
static int help_end(void) {
  atomic_store(&help.keep, 0);
  lock();
  for (int j = 1; j < help.ncalled; j++) help_called[help.called[j]] = 0;   /* a called worker that has not come stays away */
  int joined = atomic_load(&help.joined);
  unlock();
  for (int spins = 0; atomic_load(&help.left) < joined; ) help_relax(&spins);
  if (help.bound) for (int j = 0; j < help.ncalled; j++) release(help.called[j]);
  atomic_store(&help_busy, 0);
  return joined;
}
/* (V8h) the tasks that the other workers run, or have begun to take: for the last line of the scheduler's log (a signal handler may ask: reads alone) */
long pa_x_pool_running(void) { long n = 0; for (int w = 0; w < nworkers; w++) if (w != pa_worker) n += (long)atomic_load(&queues[w].running) + (long)atomic_load(&queues[w].count) + (long)atomic_load(&fqueues[w].count); return n; }
static int64_t mem_now(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return (int64_t)ts.tv_sec * 1000000000 + ts.tv_nsec; }

/* (X177f) the layer's helped computation (co-execution, plan/x177_design.md 5.2).  pa_x_help_claim makes the one helped
   computation this caller's and yields the workers idle or looking for a task at that moment (0 or more; the pool's
   threads are started where they are not), or -1 where another helped computation is under way or the pool has one worker: the caller's part is
   then its own alone, and its share is computed so.  pa_x_help_run does the slabs, the caller and up to `helpers` idle
   workers called singly, and ends the claim; it yields the participants that took part (1 + the helpers that came) and
   sets *refused where a slab's work refused (the slabs after it are not done).  Unclaimed it does the slabs by the
   caller alone.  pa_x_help_drop ends a claim that is not run.  The work runs no compiled code and touches only its
   ranges; between the claim and the end of the run the caller does not park. */
int pa_x_help_claim(void) {
  int expect = 0;
  if (nworkers == 1 || !atomic_compare_exchange_strong(&help_busy, &expect, 1)) return -1;
  if (!threads_started) { lock(); if (!threads_started) start_threads(); unlock(); }
  return atomic_load(&nidle) + atomic_load(&nlooking);
}
/* (the review of X177f, F4) what a claim would yield now, without claiming: the layer's model asks it, and claims only at
   the run, so that nothing parks or collects between a claim and its run */
int pa_x_help_idle(void) {
  if (nworkers == 1 || atomic_load(&help_busy)) return -1;
  if (!threads_started) { lock(); if (!threads_started) start_threads(); unlock(); }
  return atomic_load(&nidle) + atomic_load(&nlooking);
}
void pa_x_help_drop(void) { atomic_store(&help_busy, 0); }
int pa_x_help_run(int (*work)(void *ctx, int64_t slab), void *ctx, int64_t nslabs, int helpers, int *refused, int claimed) {
  *refused = 0;
  if (!claimed) { for (int64_t i = 0; i < nslabs; i++) if (!work(ctx, i)) { *refused = 1; break; } return 1; }
  help_start(work, ctx, nslabs, 0);
  if (helpers > nslabs - 1) helpers = (int)(nslabs - 1);
  if (helpers > PA_HELP_MAX - 1) helpers = PA_HELP_MAX - 1;
  if (helpers > 0) { lock(); while (help.ncalled < 1 + helpers && help_call()) ; unlock(); }
  atomic_store(&help.allowed, PA_HELP_MAX + 1);
  atomic_store(&help.limit, nslabs);
  while (help_take()) ;
  *refused = atomic_load(&help.refused);
  int came = help_end();
  *refused = *refused || atomic_load(&help.refused);
  return 1 + came;
}

/* ---- the long copy (X13): several workers, their number measured in while it runs ----
   A copy of mem_long bytes or more is cut into slabs and done in rounds of a helped computation: in a round every
   participant (the caller and the workers it called) takes one slab.  The caller times the rounds and decides by them:
   one more worker is tried, in the chiplet that has the fewest participants so far, and kept while the bytes a second
   rise by more than a sixteenth; where a step up does not pay, one worker fewer is tried and dropped if nothing is lost.
   The count is kept for the next copy, which starts from it and tries its own step: nothing is derived from the
   topology, and what the memory system yields today (its channels, what else runs) is found again by every long copy.
   Once a copy has tried both directions the rest runs without rounds.  The participants are bound to their chiplets
   while the copy runs and free again after it (help_begin with `bound`).  A long copy while another helped computation
   is under way is done by its caller alone. */
typedef struct { char *dst; const char *src; size_t n, slab; int past_cache; } copy_job;
/* a slab of a copy longer than the caches: the stores bypass them (no line of the destination is read first, none
   displaces what the caches hold); the C library does the same from its own threshold on, which a slab does not reach */
static void mem_copy_slab(char *dst, const char *src, size_t n, int past_cache) {
#if defined(__x86_64__)
  if (past_cache) {
    size_t head = (size_t)(-(uintptr_t)dst & 63); if (head > n) head = n;
    memcpy(dst, src, head); dst += head; src += head; n -= head;
    for (; n >= 64; dst += 64, src += 64, n -= 64) {
      __m128i a = _mm_loadu_si128((const __m128i *)src), b = _mm_loadu_si128((const __m128i *)(src + 16));
      __m128i c = _mm_loadu_si128((const __m128i *)(src + 32)), d = _mm_loadu_si128((const __m128i *)(src + 48));
      _mm_stream_si128((__m128i *)dst, a); _mm_stream_si128((__m128i *)(dst + 16), b);
      _mm_stream_si128((__m128i *)(dst + 32), c); _mm_stream_si128((__m128i *)(dst + 48), d);
    }
    _mm_sfence();
  }
#else
  (void)past_cache;
#endif
  memcpy(dst, src, n);
}
static int copy_work(void *ctx, int64_t i) {
  copy_job *c = (copy_job *)ctx;
  size_t at = (size_t)i * c->slab, len = c->n - at < c->slab ? c->n - at : c->slab;
  mem_copy_slab(c->dst + at, c->src + at, len, c->past_cache);
  return 1;
}
void pa_x_long_copy(void *dst, const void *src, size_t n) {   /* n bytes; the ranges do not overlap */
  copy_job job = { (char *)dst, (const char *)src, n, mem_slab, n >= mem_past_cache };
  int64_t nslabs = (int64_t)((n + mem_slab - 1) / mem_slab);
  if (n < mem_long) { memcpy(dst, src, n); return; }
  KEEP_ERRNO;
  if (!help_begin(copy_work, &job, nslabs, 1)) { memcpy(dst, src, n); return; }
  int fixed = mem_fixed > 0;
  int settled = fixed ? (mem_fixed < nworkers ? mem_fixed : nworkers) : mem_workers;   /* the participants this copy holds */
  int trying = 0, tried_up = 0, tried_down = 0, waited = 0, rounds = 0, first = settled;
  double base = 0; int64_t limit = 0, started = mem_verbose ? mem_now() : 0;
  while (limit < nslabs) {
    int want = settled + (!fixed && !tried_up);   /* participants to have called: those it holds, and one more for the step up */
    if (help.ncalled < want && nslabs - limit > help.ncalled) {   /* some are missing (busy, or the workers are only starting): called when idle */
      lock(); while (help.ncalled < want && nslabs - limit > help.ncalled && help_call()) ; unlock();
    }
    int have = 1 + atomic_load(&help.joined);
    int parts = settled + trying; if (parts > have) parts = have;
    int64_t lim = limit + parts;
    int rest = !fixed && tried_up && (tried_down || settled == 1);   /* nothing left to try: the rest without rounds */
    if (rest || lim > nslabs) lim = nslabs;
    atomic_store(&help.allowed, rest ? settled : parts);   /* (the rest: a helper that comes late still takes part) */
    int64_t t0 = mem_now();
    atomic_store(&help.limit, lim);
    while (help_take()) ;
    for (int spins = 0; atomic_load(&help.done) < lim; ) help_relax(&spins);
    int64_t t1 = mem_now(); rounds++;
    if (!fixed && !rest && lim - limit == parts && t1 > t0) {   /* a whole round: the bytes a nanosecond at this number of participants */
      double rate = (double)((size_t)parts * mem_slab) / (double)(t1 - t0);
      if (trying == 0) {
        if (parts == settled) {
          base = rate;
          if (!tried_up && settled < nworkers && settled < PA_HELP_MAX) { trying = 1; waited = 0; }
          else { tried_up = 1; if (!tried_down && settled > 1) trying = -1; }
        }
      } else if (trying > 0) {
        if (parts == settled + 1) {
          if (rate > base * 1.0625) {   /* it pays: kept, and one more is called */
            settled++; base = rate; tried_down = 1; waited = 0;
            if (settled == PA_HELP_MAX || settled == nworkers) { trying = 0; tried_up = 1; }
          } else { trying = 0; tried_up = 1; atomic_store(&help.keep, settled); }
        } else if (parts == settled) {   /* the helper for the step has not come yet: not waited for beyond a few rounds */
          base = rate;
          if (++waited == 4) { trying = 0; tried_up = 1; atomic_store(&help.keep, settled); }
        }
      } else if (parts == settled - 1) {
        if (rate >= base * 0.97) { settled--; base = rate; atomic_store(&help.keep, settled); if (settled == 1) { trying = 0; tried_down = 1; } }
        else { trying = 0; tried_down = 1; }
      }
    }
    limit = lim;
  }
  if (!fixed) mem_workers = settled;   /* (read by the next long copy behind its own help_begin) */
  int joined = help_end();
  if (mem_verbose) {
    char line[256]; line[0] = 0; int64_t ns = mem_now() - started;
    pa_append_cstr(line, sizeof line, "pa68: long copy: "); pa_append_int(line, sizeof line, (int64_t)(n >> 10)); pa_append_cstr(line, sizeof line, " KiB, ");
    pa_append_int(line, sizeof line, rounds); pa_append_cstr(line, sizeof line, " rounds, participants "); pa_append_int(line, sizeof line, first);
    pa_append_cstr(line, sizeof line, " to "); pa_append_int(line, sizeof line, settled); pa_append_cstr(line, sizeof line, " (");
    pa_append_int(line, sizeof line, joined); pa_append_cstr(line, sizeof line, " helpers came), ");
    pa_append_int(line, sizeof line, ns > 0 ? (int64_t)((double)n * 1000.0 / (double)ns) : 0); pa_append_cstr(line, sizeof line, " MB/s\n");
    pa68_sys_write(2, (const uint8_t *)line, strlen(line));
  }
}

/* ---- the queues (X16) ----
   Who runs a queued task.
   - The worker that queued it, when its task reaches the join: it takes the children of that group, the least index
     first.  That order is not a matter of speed: a child after a failing one may run until it is cancelled, and it is
     cancelled only once the failing one has run (5.11.2), so the joiner must not start a later child while an earlier
     one waits.  The children of a group lie in the queue with the least index newest for that.
   - (X273) The worker of a chunk, behind it: the parts that were split from the chunk and that nobody has begun, before
     it looks for anything else.  The same order needs that.  The joiner may be busy with a task that its wait needs and
     that ends by its cancellation only (it took it when no child of the group was queued), and so may every other
     worker; with the part that fails left in the queue then, nothing would ever cancel them.  A child that runs comes
     to its end by its own worker, and so must what is split from it.
   - An idle worker: the oldest task a worker has queued (take_older).
   - A worker whose task is blocked at a join or an await: besides the above, tasks in other queues that its wait needs
     (needed_by), and nothing else.  Two reasons.  Such a task lies below the blocked one in the logical tree, and a
     descendant cannot hold the handle of a future this worker is running (5.9: a future's handle never reaches its own
     body or the tasks below it), so running it here cannot make a future wait for a task above it on the same stack;
     any other task could, and that would be a deadlock the program does not have.  And what the wait does not need may
     never end (a future nobody awaits, 8.9; whatever lies below one): run in place it would hold the blocked task for
     good, where one worker ends.
   So a task never waits for another worker to come: whoever queued it, or runs the chunk it was split from, runs it, or it is a future, which its awaiter
   runs (an unobserved one may stay queued).  The other workers are there for speed, and every rule below about who is
   woken is a matter of time only.

   Who sleeps, and who wakes whom.  A worker with nothing to run looks through the queues for search_ns, then sleeps on
   its own condition: as idle, or, at a join or an await, as the sleeper of the task it is blocked in.  Queued tasks
   wake one idle worker unless one is searching already, and the last searching worker to find a task wakes the next
   while tasks are left: tasks that keep coming wake the workers one after another, and a burst too short for a wake-up
   wakes one (with tasks of a microsecond, a wake-up for each made the program several times slower than one worker).
   A sleeper at a join is woken by the last child of its group, one at an await by the future's end, either for a task
   queued below its task when no worker is idle.
   (X273) What holds of them: while a task is queued that the wait of a sleeping worker needs, one of these is on its way
   to look for tasks: a worker that searches or has been woken to, or a sleeper that has been woken for a queued task.
   For whoever queues a task wakes such a one or finds one; and that one, behind its look and whatever it has found,
   hands the search on while tasks are left (hand_on): to an idle worker, or, where there is none, to a sleeper that may
   take one.
   (The last idle worker used to wake nobody, and a worker slept at a join above a loop with chunks queued.)
   Every such pair (queue, then look for a sleeper; announce the sleep, then look at the queues once more) stores first
   and loads second on both sides, so one side sees the other and no wake-up is lost. */
static void *worker_main(void *arg);
static void start_watcher_if_wanted(void);   /* (X158, below) */
static sigset_t workers_mask; static int mask_given = 0;   /* (X273) the signals the workers hold back, where the taker has made them */
static void fork_before(void); static void fork_behind(void); static void fork_child(void);
static pthread_once_t forks_once = PTHREAD_ONCE_INIT;
static void forks_hook(void) { pthread_atfork(fork_before, fork_behind, fork_child); }   /* (behind the allocator's: pa_init makes the collector first) */
static void forks_watched(void) { pthread_once(&forks_once, forks_hook); }   /* (X297) before the process has another thread that the program may wait for: a worker or the taker, a helper (give), one of a library's that calls a trampoline (cb_records_made) */
static void many_threads(void) {   /* (X273) by the main thread, while it is alone: from here on its allocations lock and its collections stop the world */
  forks_watched();
  if (!world_many) { pa68_gc_multi(); world_many = 1; }
}
static void start_threads(void) {   /* under mu, once: by the main thread, or by the one that looks at the loops (X273), no collection being under way */
  many_threads(); mask_given = pa_worker == nworkers;   /* (X273: the taker's number) */
  threads = (pthread_t *)calloc((size_t)nworkers, sizeof *threads); threads[0] = main_thread;
  pthread_attr_t attr; pthread_attr_init(&attr); pthread_attr_setstacksize(&attr, task_stack); pthread_attr_setguardsize(&attr, STACK_GUARD);   /* (X210) */
  for (int w = 1; w < nworkers; w++) {
    if (pthread_create(&threads[w], &attr, worker_main, (void *)(intptr_t)w) == 0) { pthread_detach(threads[w]); active++; own_threads++; }
    else if (task_stack_given) stack_refused("the stack of a worker", task_stack);   /* (X210) */
  }
  pthread_attr_destroy(&attr);
  atomic_store(&threads_started, 1);
  start_watcher_if_wanted();   /* (with the workers: made at a future's start, behind the lock that the workers starting up take, it held the
                                  start of that future up, and an idle worker took the oldest task late at 128 workers) */
}
static void ensure_threads(void) { if (!atomic_load(&threads_started)) { lock(); if (!atomic_load(&threads_started)) start_threads(); unlock(); } }
static void queue_changed(pa_queue *q) {   /* under its lock, after every change: what others see without it */
  atomic_store_explicit(&q->oldest_seq, q->bottom > q->top ? q->buf[q->top]->seq : INT64_MAX, memory_order_relaxed);   /* (a hint for the order of two looks, take_older: no wake-up hangs on it, so no ordered store) */
  atomic_store(&q->newest, q->bottom > q->top ? q->buf[q->bottom - 1] : NULL);
  atomic_store(&q->count, q->bottom - q->top);
}
/* under its lock, a queue of futures that is full: the entries of futures that are no longer pending go.  A future
   awaited while pending is run by its awaiter and its entry stays behind (pa_x_await takes it away when it is among the
   newest); only an idle worker would come across it, and with none idle the queue would grow with every future ever
   awaited, each held for the collector.  Yields how many went */
static int64_t queue_sweep(pa_queue *q) {
  int64_t j = q->top;
  for (int64_t i = q->top; i < q->bottom; i++) {
    pa_task *t = q->buf[i];
    if (atomic_load((_Atomic int32_t *)&t->state) == PA_FUT_PENDING) q->buf[j++] = t;
  }
  int64_t gone = q->bottom - j;
  q->bottom = j;
  return gone;
}
/* onto this worker's queue: a future onto the one for futures, a child of a group onto the other.
   The order of a queue: the groups lie in it as its worker has begun them, one inside the other, the innermost newest, and
   the children of one group side by side.  A worker queues for the innermost group it has open: what it has begun inside
   that one has been joined, and nothing of it is queued.  (X273) What others put there, the parts split from a loop's chunks
   and the chunks of a loop that is cut beside its first iterations, has the stamp of the chunk it was made beside,
   so it goes under whatever this worker has queued since.  (On top of it a part lay between two units of a DPAR begun
   inside the loop, or hid the chunks of a loop nested there from the workers whose waits need them: take_needed looks at
   the newest.)  Among the children of a group the least index is the newest as a rule: a DPAR FOR queues its chunks from
   the last to the first, and a unit of a DPAR, which come in index order, goes under those of its group.  Nothing rests
   on that (take_child) */
static void queue_push_on(pa_queue *q, pa_task *t) {   /* onto queue q, its stamp given (X159: a chunk split is queued on its loop's creator's queue) */
  if (t->group) atomic_fetch_add(&t->group->queued, 1);
  pthread_mutex_lock(&q->mu);
  if (q->bottom == q->cap) {
    /* full: room is made by sweeping (futures; worth it while it frees a quarter), by moving the entries down, or by a buffer twice the size */
    if (t->kind == 0 && q->cap > 0 && queue_sweep(q) >= q->cap / 4) ;
    else if (q->top >= q->cap / 2 && q->top > 0) { memmove(q->buf, q->buf + q->top, (size_t)(q->bottom - q->top) * sizeof *q->buf); q->bottom -= q->top; q->top = 0; }
    else { q->cap = q->cap ? 2 * q->cap : 256; q->buf = (pa_task **)realloc(q->buf, (size_t)q->cap * sizeof *q->buf); }
  }
  int64_t at = q->bottom;
  if (t->kind == 1) while (at > q->top && q->buf[at - 1]->group == t->group) at--;
  else while (at > q->top && q->buf[at - 1]->seq > t->seq) at--;
  memmove(&q->buf[at + 1], &q->buf[at], (size_t)(q->bottom - at) * sizeof *q->buf);
  q->buf[at] = t; q->bottom++; q->queued++;
  queue_changed(q);
  pthread_mutex_unlock(&q->mu);
}
static void queue_push(pa_task *t) { t->seq = ++push_seq; queue_push_on(t->kind == 0 ? &fqueues[pa_worker] : &queues[pa_worker], t); }
static pa_task *queue_remove(pa_queue *q, int64_t i) {   /* under its lock: entry i leaves the queue */
  pa_task *t = q->buf[i];
  if (i == q->top) q->top++;
  else { memmove(&q->buf[i], &q->buf[i + 1], (size_t)(q->bottom - 1 - i) * sizeof *q->buf); q->bottom--; }
  if (q->top == q->bottom) q->top = q->bottom = 0;
  queue_changed(q);
  if (t->group) atomic_fetch_sub(&t->group->queued, 1);
  return t;
}
static pa_task *take_oldest(pa_queue *q) {   /* for an idle worker: any task, the oldest */
  if (atomic_load(&q->count) == 0) return NULL;
  pthread_mutex_lock(&q->mu);
  pa_task *t = q->bottom > q->top ? queue_remove(q, q->top) : NULL;
  if (t) PA_OFFER_AT(AT_TAKES);
  pthread_mutex_unlock(&q->mu);
  return t;
}
/* the queued child of group g with the least index, from the queue of the worker that began g, which is this one: the least of
   all that are there, by a look at each.  (X273) That the first one met is the least cannot be had from the order they are
   queued in: parts of several chunks come in the order in which their chunks were split.  The join ran a part that
   waited for its cancellation while the iteration that would fail stayed queued.  The look ends with the last of them
   (queued), not at the oldest entry of the queue */
static pa_task *take_child(pa_group *g) {
  if (atomic_load(&g->queued) == 0) return NULL;
  pa_queue *q = &queues[pa_worker]; pa_task *t = NULL;
  pthread_mutex_lock(&q->mu);
  int64_t at = -1, left = atomic_load(&g->queued);   /* (at the least as many as are there, since a push counts first) */
  for (int64_t i = q->bottom - 1; i >= q->top && left > 0; i--) if (q->buf[i]->group == g) { left--; if (at < 0 || q->buf[i]->index < q->buf[at]->index) at = i; }
  if (at >= 0) t = queue_remove(q, at);
  pthread_mutex_unlock(&q->mu);
  if (t) q->own++;
  return t;
}
#ifdef OFFER_TEST   /* tests/native/offer_test.c, in a world of one worker: what[k] = { 0 a child of the group is taken, else its kind and it is queued; the group; its index; its stamp };
   behind each step the queue's groups, the oldest entry first (into out, a row of n; -1 the end), and the index taken (0: none) */
void pa_x_test_queue(int64_t (*what)[4], int n, int groups, int64_t *taken, int64_t *out) {
  pa_group *g = (pa_group *)calloc((size_t)groups, sizeof *g); pa_task *t = (pa_task *)calloc((size_t)n, sizeof *t); pa_queue *q = &queues[pa_worker];
  for (int k = 0; k < n; k++) {
    pa_group *h = &g[what[k][1]]; taken[k] = 0;
    if (what[k][0]) { t[k].kind = (int32_t)what[k][0]; t[k].group = h; t[k].index = what[k][2]; t[k].seq = what[k][3]; queue_push_on(q, &t[k]); }
    else { pa_task *x = take_child(h); if (x) taken[k] = x->index; }
    int64_t m = 0; for (int64_t i = q->top; i < q->bottom; i++) out[k * (n + 1) + m++] = q->buf[i]->group - g; out[k * (n + 1) + m] = -1;
  }
  for (int k = 0; k < groups; k++) while (take_child(&g[k])) ;
  free(g); free(t);
}
int pa_x_test_many(void) { return world_many; }
#endif
/* (X273) part n of a chunk that this worker has run, out of the queue of worker `home`; 0 where another has taken it */
static int take_part(int home, pa_task *n) {
  pa_queue *q = &queues[home]; int64_t i;
  pthread_mutex_lock(&q->mu);
  for (i = q->bottom - 1; i >= q->top && q->buf[i] != n; i--) ;
  int found = i >= q->top; if (found) queue_remove(q, i);
  pthread_mutex_unlock(&q->mu);
  if (found) { if (home == pa_worker) queues[pa_worker].own++; else queues[pa_worker].taken++; }
  return found;
}
static int descends_from(const pa_task *t, const pa_task *anc) { return t && anc && ancestor_at(t, anc->depth) == anc; }   /* (X206) where it walked the parents */
/* (X206) needed_by, whether task t must end for root to end, is in rt/c/pa68tasks.h */
/* a task of another worker's queue that root needs, NULL when its newest task is none: what a worker queues lies below
   what it runs, so the newest tells whether that worker is at work below root (and no queue is searched through: a
   queue may hold a hundred thousand tasks that are nothing to root).  Of the needed tasks at the newest end the oldest
   is taken, a few being looked at: the largest piece, and the farthest from where that worker is.
   (X273) One thing the newest does not tell: where that worker runs a future in place, what this one has queued hides what lies
   under it.  A worker that goes to sleep, or was woken for a queued task, looks there too (deep) */
enum { SIGHT = 1024, GROUPS_SEEN = 8 };   /* how far down such a queue is looked through; the groups in it that are asked for a sleeper (hand_on) */
static pa_task *take_needed(int v, const pa_task *root, int deep) {
  pa_queue *q = &queues[v]; const pa_task *newest = atomic_load(&q->newest);
  if (!newest || (!needed_by(newest, root) && !(deep && atomic_load(&ip_tops[v])))) return NULL;
  pa_task *t = NULL; int64_t found = -1;
  pthread_mutex_lock(&q->mu);
  int64_t i = q->bottom - 1;
  if (deep) for (int64_t end = i - SIGHT; i >= q->top && i > end && !needed_by(q->buf[i], root); ) i--;
  for (int k = 0; i >= q->top && k < 16 && needed_by(q->buf[i], root); i--, k++) found = i;
  if (found >= 0) t = queue_remove(q, found);
  pthread_mutex_unlock(&q->mu);
  return t;
}
static int work_queued(void) { for (int w = 0; w < nworkers; w++) if (atomic_load(&queues[w].count) > 0 || atomic_load(&fqueues[w].count) > 0) return 1; return 0; }
static __thread unsigned victim_seed = 0;
static int first_victim(void) {   /* where a look through the other queues starts: elsewhere every time */
  victim_seed = victim_seed * 1664525u + 1013904223u + (unsigned)pa_worker;
  return (int)((victim_seed >> 16) % (unsigned)nworkers);
}
/* for an idle worker: the oldest task a worker has queued, child or future, by the stamps of the two queues' oldest
   entries (its own first: the futures that the tasks it ran have left).  What was queued earlier lies nearer the root
   and is the larger piece as a rule.  With the children of every queue before any future (the fourth pass), a future
   created before a tree of pairs was started only at its await and run by its awaiter alone with every other worker
   idle (twice the time at four workers), and futures nobody awaited were left to the end */
static pa_task *take_older(int v) {
  pa_queue *a = &queues[v], *b = &fqueues[v];
  if (atomic_load(&b->oldest_seq) < atomic_load(&a->oldest_seq)) { pa_queue *x = a; a = b; b = x; }
  pa_task *t = take_oldest(a);
  return t ? t : take_oldest(b);
}
static pa_task *find_any(void) {
  pa_queue *mine = &queues[pa_worker];
  pa_task *t = take_older(pa_worker);
  if (t) mine->own++;
  else {
    int v = first_victim();
    for (int i = 0; i < nworkers && !t; i++) { if (v != pa_worker) t = take_older(v); if (++v == nworkers) v = 0; }
    if (t) mine->taken++;
  }
  return t;
}
/* for a task blocked at the join of group g (root is the task) or at an await (g is NULL; root is the awaited future
   if that lies below the task, else NULL: then nothing may be run here): a child of g, else a task root needs (deep: take_needed) */
static pa_task *look_for(pa_group *g, const pa_task *root, int deep) {
  pa_task *t = g ? take_child(g) : NULL;
  if (t || !root || nworkers == 1) return t;
  int v = first_victim();
  for (int i = 0; i < nworkers && !t; i++) { if (v != pa_worker) t = take_needed(v, root, deep); if (++v == nworkers) v = 0; }
  if (t) queues[pa_worker].below++;
  return t;
}
static pa_task *find_for(pa_group *g, const pa_task *root) { return look_for(g, root, 0); }
/* under mu: the idle worker of the lowest number leaves the idle ones to search (few tasks keep to few threads); -1: none */
static int take_idle(void) {
  if (atomic_load(&nidle) > 0) for (int w = 1; w < nworkers; w++) if (idle[w]) { idle[w] = 0; atomic_fetch_sub(&nidle, 1); woken_to_search[w] = 1; return w; }
  return -1;
}
/* tasks have been queued: one idle worker is woken to search, and counted among the searching from here on, unless
   one is searching already.  Yields 0 when nobody is there to look for the tasks */
static int wake_idle(void) {
  if (atomic_load(&nidle) == 0) return 0;
  if (atomic_load(&nsearching) != 0) return 1;
  lock();
  int w = atomic_load(&nsearching) == 0 ? take_idle() : -2;   /* (-2: another push has woken one meanwhile) */
  if (w >= 0) atomic_fetch_add(&nsearching, 1);
  unlock();
  if (w >= 0) pthread_cond_signal(&wake_cv[w]);
  return w != -1;
}
/* (X273) a worker asleep at a wait that needs t, which is queued, is woken for it: at the join of the nearest task above t,
   as far up as t is needed (needed_by: through children of groups), or at an await of the future the way up ends at.
   0: there is none */
static int wake_above(const pa_task *t) {
  for (;;) {
    int what, woken = 0; pa_task *a = (pa_task *)wake_choice(t->parent, nworkers, sleeping_on, &what);   /* (X206) where the walk went up the chain */
    if (what != 1) {
      if (what == 2) for (int w = 0; w < nworkers && !woken; w++) if (atomic_load(&await_of[w]) == a) {
        pa_task *s = atomic_load(&sleeping_on[w]);
        if (s) { lock(); woken = wake_sleeper(s, 1); unlock(); }
      }
      return woken;
    }
    lock(); woken = wake_sleeper(a, 1); unlock();
    if (woken) return 1;   /* (else it has left meanwhile, with another task perhaps: the next one above) */
  }
}
/* tasks have been queued, t one of them: an idle worker is woken, or else a worker asleep that may run t.  A future wakes no
   sleeper: only an idle worker or its awaiter runs it */
static void wake_for(pa_task *t) {
  if (!wake_idle() && t->kind != 0 && atomic_load(&nsleepers) > 0) wake_above(t);
}
/* (X273) a worker that was counted on to look for a queued task has looked, whatever it found: while tasks are left the next
   one is woken, an idle one, or else one asleep at a wait that needs one of them.  A queue's newest task tells who is
   above its tasks, except where its worker runs a future in place: what lies under that future's tasks is no part of it,
   so the groups below are asked too */
static void hand_on(void) {
  if ((atomic_load(&nidle) == 0 && atomic_load(&nsleepers) == 0) || !work_queued() || wake_idle() || atomic_load(&nsleepers) == 0) return;
  for (int i = 0, v = first_victim(); i < nworkers; i++, v = v + 1 == nworkers ? 0 : v + 1) {
    pa_queue *q = &queues[v]; const pa_task *t = atomic_load(&q->newest), *under[GROUPS_SEEN]; int n = 0;
    if (!t) continue;
    if (wake_above(t)) return;
    if (!atomic_load(&ip_tops[v])) continue;
    pthread_mutex_lock(&q->mu);
    for (int64_t k = q->bottom - 2, end = k - SIGHT; k >= q->top && k > end && n < GROUPS_SEEN; k--) if (q->buf[k]->group != q->buf[k + 1]->group) under[n++] = q->buf[k];
    pthread_mutex_unlock(&q->mu);
    for (int k = 0; k < n; k++) if (wake_above(under[k])) return;
  }
}
static void spawn(pa_task *t) { ensure_threads(); queue_push(t); wake_for(t); }
/* ---- (X158) futures that nothing can reach (Foundation 8.6 b, 8.4) ----
   A future is no root of the collector by being queued or running: it is kept as far as something that is no part of
   its own computation reaches it (pa_x_pool_collect, below).  A pending future nothing reaches is dropped from its
   queue, a running one is cancelled, with what its run made (its nested futures become unreachable in turn), and stops
   at its next cancellation point.  It may never end or it may fail: a future that is never awaited has no effect a
   program can see, its failure is retained and not reported (5.10, 5.11), so what changes is time and storage.
   A program that drops futures may allocate so little that no collection is due by the allowance while idle workers run
   what it dropped (they take the oldest task first, D60): so while futures that idle workers started are running, the
   watcher (a thread of its own, no worker, made with the workers) asks for a collection every so often, reach_ns apart at
   the least and fifty times as long as the last collection took (what it asks for costs at most a fiftieth of the time) */
static _Atomic int collects = 0;          /* the program collects (native code, the session, the pool's test): the pool may ask for collections */
void pa_x_pool_collects(void) { atomic_store(&collects, 1); }
static _Atomic int watching = 0;          /* the watcher's thread exists */
static pthread_cond_t watch_cv;           /* (on the monotonic clock: the watcher's timed waits, nothing signals it) */
static _Atomic int64_t asked = 0, dropped = 0, stopped = 0;   /* collections asked for; futures dropped and stopped: for the report */
static int64_t speculating(void) { int64_t n = 0; for (int w = 0; w < nworkers; w++) n += atomic_load(&queues[w].spec); return n; }   /* the futures that idle workers started and that are running */
/* the watcher: while futures that idle workers started are running, a collection asked for every interval (reach_ns
   at the least and fifty times the last collection's time); otherwise a look every sixteen intervals.  Nobody wakes
   it: a start of a future takes no lock (at 128 workers a lock taken at the first start, while the workers started
   up, held the future up behind the tree its creator began) */
static void *watcher_main(void *arg) {
  (void)arg; knows_thread = 1;
  lock();
  for (;;) {
    int busy = speculating() > 0;
    int64_t c0 = atomic_load(&collections), wait = 50 * gc_took > reach_ns ? 50 * gc_took : reach_ns;
    if (!busy) wait *= 16;
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    int64_t ns = ts.tv_nsec + wait; ts.tv_sec += ns / 1000000000; ts.tv_nsec = ns % 1000000000;
    while (pthread_cond_timedwait(&watch_cv, &mu, &ts) == 0) ;   /* (only the time ends the wait) */
    if (busy && speculating() > 0 && atomic_load(&collections) == c0 && !collecting) {
      atomic_store(&gc_wanted, 1); __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE); atomic_fetch_add(&asked, 1);
    }
  }
  return NULL;
}
static void start_watcher(void) {   /* under mu, once: with the workers (start_threads) */
  pthread_condattr_t ca; pthread_condattr_init(&ca); pthread_condattr_setclock(&ca, CLOCK_MONOTONIC); pthread_cond_init(&watch_cv, &ca); pthread_condattr_destroy(&ca);
  pthread_attr_t attr; pthread_attr_init(&attr); pthread_attr_setstacksize(&attr, (size_t)64 << 10);   /* (a size of its own: a thread without one gets the whole stack limit) */
  pthread_t th; if (pthread_create(&th, &attr, watcher_main, NULL) == 0) { pthread_detach(th); own_threads++; }
  pthread_attr_destroy(&attr);
  atomic_store(&watching, 1);
}
extern int32_t pa68_gc_on(void);   /* (rt/sys/src/gc.rs: PA68_GC=off collects never) */
static void start_watcher_if_wanted(void) { if (atomic_load(&collects) && reach_ns > 0 && pa68_gc_on() && !atomic_load(&watching)) start_watcher(); }   /* under mu */
static void spec_begin(void) { _Atomic int64_t *n = &queues[pa_worker].spec; atomic_store(n, atomic_load_explicit(n, memory_order_relaxed) + 1); }   /* an idle worker starts a future: its own count, no line every worker writes */
static void spec_end(void) { _Atomic int64_t *n = &queues[pa_worker].spec; atomic_store(n, atomic_load_explicit(n, memory_order_relaxed) - 1); }
/* runs a queued task: a future is claimed first (an awaiter may have run it), a child of a fixed group is dropped.
   The worker counts as running from before its look at the task: an outcome fixed meanwhile either sees it at work,
   and it owes a cancellation point, or has set its marks before the look (doom) */
static int run_popped(pa_task *t) {   /* yields 1 when it has started a future (the entry of one its awaiter ran is stale) */
  int started = 0;
  atomic_fetch_add(&queues[pa_worker].running, 1);
  ack();   /* (a cancelled task is not started below: the worker has looked) */
  if (t->kind == 0) {
    int32_t expect = PA_FUT_PENDING;
    if (!atomic_compare_exchange_strong((_Atomic int32_t *)&t->state, &expect, PA_FUT_RUNNING)) ;   /* (its awaiter has run it) */
    else if (cancelled(t)) complete(t, 2);
    else { t->flags &= ~PA_TASK_INPLACE; started = 1; spec_begin(); run_task(t); spec_end(); }   /* (a future here is one an idle worker found: run_popped takes no future at a join or an await) */
  } else {
    /* a child; and behind a chunk (X273) the parts split from it that nobody has begun, the least index first, before this worker
       looks for anything else (the rules above, at the queues) */
    int home = t->group->home, chunk = t->kind != 1, part = 0;   /* (behind a task its group may be gone) */
    for (;;) {
      int failed = 2;
      if (__atomic_load_n(&t->group->fixed, __ATOMIC_ACQUIRE) || cancelled(t)) complete(t, 2); else failed = run_task(t);
      if (!chunk || failed) break;
      pa_task *n = *part_of(t) ? *part_of(t) : part ? *beside_of(t) : NULL;   /* (the records are there: this worker has not parked since) */
      while (n && !take_part(home, n)) n = *beside_of(n);
      if (!n) break;
      t = n; part = 1;
    }
  }
  atomic_fetch_sub(&queues[pa_worker].running, 1);
  return started;
}
static void search_pause(void) {   /* between two looks at the queues: briefly in place, then the core is offered to whoever is ready to run on it */
  for (int k = 0; k < 32; k++) cpu_pause();
  sched_yield();
}
static int cycle_through_me(pa_task *f);
/* the task me, blocked at the join of group g or at the await of future f (the other is NULL), has found nothing it may
   run: its worker keeps looking for search_ns, then sleeps, until the group is complete, the future has ended, or a
   task it may run is queued (root as for find_for).  The sleep is announced first and everything looked at once more
   after that.  Yields a task to run, if one turned up.  A cycle of awaits through sleeping workers that closes here
   is the deadlock failure of 5.9 */
static pa_task *sleep_at(pa_task *me, pa_group *g, pa_fut *f, const pa_task *root, int64_t node) {
  if (is_child) left_alone();
  int w = pa_worker, deadlock = 0; pa_task *t = NULL; int32_t sign;
  /* what is waited for is being run by another worker and may end, or queue a task for this one, within less than a
     sleep and a wake-up cost (pairs of tasks of a microsecond: half the time of a sleep at every join) */
  if (search_ns > 0) for (int64_t until = mem_now() + search_ns; ; ) {
    search_pause(); look();   /* (looking is a cancellation point it may owe: nothing of a cancelled task runs meanwhile) */
    if (f && stops(me)) return NULL;   /* (what it awaits is of no use to it: pa_x_await stops it; at a join it waits for its units all the same) */
    if (g ? atomic_load(&g->done) == g->ntasks : atomic_load((_Atomic int32_t *)&f->state) != PA_FUT_RUNNING) return NULL;
    if ((t = find_for(g, root))) return t;
    if (atomic_load(&collecting) || mem_now() >= until) break;   /* (a collection waits for every worker to stop: not kept waiting) */
  }
  atomic_store_explicit(&await_of[w], g ? NULL : (pa_task *)root, memory_order_release);   /* (X273) likewise */
  atomic_store_explicit(&sleeping_on[w], me, memory_order_release);   /* (X206) before the announcement: whoever has seen the count of sleepers rise finds the task in the row */
  atomic_store(sleeper_of(me), w + 1); atomic_fetch_add(&nsleepers, 1);
  if (g ? atomic_load(&g->done) == g->ntasks : atomic_load((_Atomic int32_t *)&f->state) != PA_FUT_RUNNING) ;
  else if ((t = look_for(g, root, 1))) ;
  else {
    lock();
    sleeping[w] = me;
    if (inplace_depth > 0) {   /* (X160: what a run given up here made stops, while this worker sleeps) */
      int64_t md = unlooked();   /* (X206) since this worker's last look; under mu the count is even */
      if (md != INT64_MAX) give_up_look(md);
    }
    ack_locked();
    if (cb_wanted_here()) {   /* (X215d) requests of callbacks wait: served behind this (the hook wakes a sleeping main thread under mu) */
      if (atomic_load(&collecting)) { park_begin(); park_end(); }   /* (X294) two that both wait at a join owe each other the look for good: the main thread goes round between them and never sleeps, so it stops for a collection here */
    }
    else if (g) { if (atomic_load(sleeper_of(me)) > 0) { queues[w].sleeps_blocked++; park(&wake_cv[w]); } }   /* (woken already: the sign has turned) */
    else if (atomic_load((_Atomic int32_t *)&f->state) == PA_FUT_RUNNING && !stops(me)) {   /* (to stop: the await is where it does, pa_x_await) */
      if (cycle_through_me(f)) deadlock = 1;
      else { waits_on[w] = f; atomic_fetch_add(&nawaiting, 1); if (atomic_load(sleeper_of(me)) > 0) { queues[w].sleeps_blocked++; park(&wake_cv[w]); } atomic_fetch_sub(&nawaiting, 1); waits_on[w] = NULL; }
    }
    sleeping[w] = NULL;
    unlock();
  }
  if ((sign = atomic_exchange(sleeper_of(me), 0)) > 0) atomic_fetch_sub(&nsleepers, 1);
  atomic_store_explicit(&sleeping_on[w], (pa_task *)NULL, memory_order_release);   /* (X206) after the announcement is withdrawn */
  atomic_store_explicit(&await_of[w], (pa_task *)NULL, memory_order_release);
  if (sign < 0 && woken_to_search[w]) {   /* (X273) woken for a queued task: it takes one, if its wait is not over, and hands the search on in any case */
    woken_to_search[w] = 0; PA_OFFER_AT(AT_WOKEN);
    if (!t && !(f && stops(me))) t = look_for(g, root, 1);
    hand_on();
  }
  if (deadlock) pa_fail("deadlock", node, "a future awaits itself");
  return t;
}
static pa_task *search(void) {   /* an idle worker looks for a task for search_ns (X177f: or until a helped computation calls it) */
  int64_t until = mem_now() + search_ns; pa_task *t;
  atomic_store(&looking[pa_worker], 1); atomic_fetch_add(&nlooking, 1);
  for (;;) {
    t = find_any();
    if (t || atomic_load(&collecting) || mem_now() >= until || __atomic_load_n(&help_called[pa_worker], __ATOMIC_ACQUIRE)) break;
    search_pause(); ack();
  }
  atomic_fetch_sub(&nlooking, 1); atomic_store(&looking[pa_worker], 0);
  return t;
}
static void *worker_main(void *arg) {
  if (mask_given) pthread_sigmask(SIG_SETMASK, &workers_mask, NULL);
  pa_worker = (int)(intptr_t)arg; alt_stack(); note_own_stack(0);   /* (X203) */
  pa68_gc_thread_known();   /* (X229) a worker stops wherever the world is stopped: it may allocate */
  size_t ds = (size_t)1 << 30;   /* the worker's data stack: lazily mapped zero pages, like the main thread's (pa_init) */
  pa_ds_base = (char *)pa68_sys_alloc_zeroed(ds); pa_ds_top = pa_ds_base; pa_ds_limit = pa_ds_base + ds;
  pa_env_counter = 0; pa_gc_frame_top = NULL; set_path("main");
  int searching = 0;   /* this worker is counted in nsearching */
  for (;;) {
    if (is_child) left_alone();
    pa_task *t = find_any();
    if (!t) {
      if (!searching) { searching = 1; atomic_fetch_add(&nsearching, 1); }
      t = search();
    }
    if (t) {
      if (searching) { searching = 0; if (atomic_fetch_sub(&nsearching, 1) == 1) hand_on(); }   /* the last one searching goes to work: the next takes over */
      if (run_popped(t)) queues[pa_worker].futures_idle++;
      continue;
    }
    lock();
    idle[pa_worker] = 1; atomic_fetch_add(&nidle, 1); ack_locked();
    searching = 0; atomic_fetch_sub(&nsearching, 1);
    /* one more look, now that a queued task would wake this worker.  If it shows a task, the worker is searching again:
       a push that counted on it has woken nobody, so it must hand the search on like any other when it takes the task */
    if (work_queued()) { searching = 1; atomic_fetch_add(&nsearching, 1); }
    else if (!help_called[pa_worker]) { queues[pa_worker].sleeps_idle++; park(&wake_cv[pa_worker]); }
    if (idle[pa_worker]) { idle[pa_worker] = 0; atomic_fetch_sub(&nidle, 1); }   /* not taken by a waker: it saw the task itself, or woke for nothing */
    if (woken_to_search[pa_worker]) { woken_to_search[pa_worker] = 0; searching = 1; }
    int rank = 0;
    int chip = -1;   /* (the review of X177f, F7) a bound computation's chiplet for this worker, bound where it comes */
    if (help_called[pa_worker]) {   /* a helped computation first: it is short */
      help_called[pa_worker] = 0; rank = atomic_fetch_add(&help.joined, 1) + 1;
      if (help.bound) for (int j = 1; j < help.ncalled; j++) if (help.called[j] == pa_worker) chip = help.chiplet[j];
    }
    unlock();
    if (rank) {
      /* (the review of X177f, F1) a worker that serves the helped computation searches no more: it leaves the searching
         count first, and where tasks are queued (a push counted on it while it looked) another worker is woken, as where
         the last one searching goes to work */
      if (searching) { searching = 0; if (atomic_fetch_sub(&nsearching, 1) == 1) hand_on(); }
      if (chip >= 0) bind(pa_worker, chip);
      help_serve(rank);
    }
  }
  return NULL;
}

/* ---- (X158) the collector's roots in the pool, and the futures nothing reaches (above, at the watcher) ----
   The world is stopped.  What the pool holds is taken apart by the computation each part belongs to (computation_of: the
   future it is part of, or the user task's).  A worker's chain is one part: everything above its lowest task was run in
   place by what lies below it (a future by its awaiter, a child by its joiner, what a blocked worker's wait needs), so the
   whole chain is reached when the computation of its lowest task is.  The main thread's chain is the user task's, and so
   is a chain whose lowest task is a child of the user task: those are marked at once with everything else that is no
   future's (pa_x_collect marked the rest), and nothing of them is sorted (a chain of 20 000 futures run in place cost
   a collection at one worker a third more time while each was a part of its own).  The parts left (the chains of
   workers that run a future, or a child of one, and every queued child of a future) are marked as the records of their
   computations are found marked, until no more are (passes over the owners, the collector's stack drained once a pass:
   drained behind every owner opened, a collection at 128 workers with some 500 futures in their chains took a
   millisecond more).  A computation left over is reached by nothing but itself: its future is cancelled, and so is
   every future of its chains that nothing else reaches (one that something reaches has its run given up, X160); a
   pending future in a queue that nothing reaches is dropped from it, a stale entry (a future run by its awaiter or
   ended) goes too (a queue holds no record the collector frees).  Then what follows any marks follows (after_marks;
   this worker owes a look too), and the computations stopped are marked as well: they run until their next
   cancellation point, and what they hold must be there until then (a future dropped that one of them holds is kept,
   cancelled) */
typedef struct { pa_task *owner; pa_task *top; const char *ftop, *fstop; char *dlo, *dhi; int chain; } pa_part;   /* top: a chain's top (its records walked: chain), or a queued child */
typedef struct { pa_task *owner; int64_t first, n; int open; } pa_owner;
static pa_part *parts = NULL; static int64_t nparts = 0, parts_cap = 0;
static pa_owner *owners = NULL; static int64_t nowners = 0, owners_cap = 0;
static _Atomic int64_t parts_sorted = 0;   /* the parts that were not the user task's, for the report */
static void (*scan_frames)(const char *, const char *);
extern void pa68_gc_drain(void); extern int32_t pa68_gc_marked(const void *p);
static void add_part(pa_task *owner, pa_task *top, const char *ftop, const char *fstop, char *dlo, char *dhi, int chain) {
  if (nparts == parts_cap) { parts_cap = parts_cap ? 2 * parts_cap : 256; parts = (pa_part *)realloc(parts, (size_t)parts_cap * sizeof *parts); if (!parts) pa68_sys_exit(71); }
  pa_part p = { owner, top, ftop, fstop, dlo, dhi, chain }; parts[nparts++] = p;
}
static void mark_records(pa_task *top) { for (pa_task *t = top; t; t = below_of(t)) pa68_gc_mark_words(&t, sizeof t); }   /* (the links between them are hidden) */
static void mark_part(const pa_part *p) {
  if (p->ftop) scan_frames(p->ftop, p->fstop);
  if (p->dlo && p->dhi > p->dlo) pa68_gc_mark_stack(p->dlo, (size_t)(p->dhi - p->dlo));
  if (p->chain) mark_records(p->top); else pa68_gc_mark_words(&p->top, sizeof p->top);   /* (a chain's records, or a queued child's) */
}
static void mark_owner(const pa_owner *o) { for (int64_t k = o->first; k < o->first + o->n; k++) mark_part(&parts[k]); }
static int by_owner(const void *a, const void *b) { uintptr_t x = (uintptr_t)((const pa_part *)a)->owner, y = (uintptr_t)((const pa_part *)b)->owner; return x < y ? -1 : x > y; }
static void doom_unreached(pa_task *t) { __atomic_store_n(&t->doomed, (int64_t)1, __ATOMIC_RELEASE); }
void pa_x_pool_collect(void (*scan)(const char *, const char *)) {
  PA_OFFER_AT(AT_COLLECTS);
  scan_frames = scan; nparts = 0; nowners = 0;
  int nw = threads_started ? nworkers : 1;
  for (int w = 0; w < nw; w++) {   /* the chains */
    const char *ft; char *db, *dt; pa_task *top;
    if (w == pa_worker) { ft = (const char *)pa_gc_frame_top; db = pa_ds_base; dt = pa_ds_top; top = pa_cur_task; }
    else { ft = (const char *)roots[w].frame_top; db = roots[w].ds_base; dt = roots[w].ds_top; top = roots[w].task; }
    pa_task *lowest = NULL; if (w != 0) for (pa_task *t = top; t; t = below_of(t)) lowest = t;   /* (worker 0 is the main thread: the user task's, not walked) */
    pa_task *owner = lowest ? computation_of(lowest) : NULL;
    if (!owner) { scan(ft, NULL); if (db && dt > db) pa68_gc_mark_stack(db, (size_t)(dt - db)); mark_records(top); continue; }
    scan((const char *)lowest->frame_base, NULL); if (db && lowest->ds_mark > db) pa68_gc_mark_stack(db, (size_t)(lowest->ds_mark - db));   /* (below its lowest task: the worker's own) */
    add_part(owner, top, ft, (const char *)lowest->frame_base, lowest->ds_mark, dt, 1);
  }
  for (int w = 0; queues && w < nworkers; w++) {   /* the queued children */
    const pa_queue *q = &queues[w];
    for (int64_t i = q->top; i < q->bottom; i++) { pa_task *c = q->buf[i], *o = computation_of(c); if (o) add_part(o, c, NULL, NULL, NULL, NULL, 0); else pa68_gc_mark_words(&q->buf[i], sizeof q->buf[i]); }
  }
  pa_x_fiber_mark();
  cb_mark();   /* (X215) the routines of the trampolines that live */
  pa68_gc_drain();
  atomic_fetch_add(&parts_sorted, nparts);
  qsort(parts, (size_t)nparts, sizeof *parts, by_owner);
  for (int64_t k = 0; k < nparts; ) {
    int64_t j = k; while (j < nparts && parts[j].owner == parts[k].owner) j++;
    if (nowners == owners_cap) { owners_cap = owners_cap ? 2 * owners_cap : 64; owners = (pa_owner *)realloc(owners, (size_t)owners_cap * sizeof *owners); if (!owners) pa68_sys_exit(71); }
    pa_owner o = { parts[k].owner, k, j - k, 0 }; owners[nowners++] = o;
    k = j;
  }
  for (int again = 1; again; ) {   /* the computations of the futures marked, until no more are */
    again = 0;
    for (int64_t i = 0; i < nowners; i++) if (!owners[i].open && pa68_gc_marked(owners[i].owner)) { owners[i].open = again = 1; mark_owner(&owners[i]); }
    pa68_gc_drain();
  }
  lock();
  int64_t nstop = 0, ndrop = 0;
  for (int w = 0; fqueues && w < nworkers; w++) {
    pa_queue *q = &fqueues[w];
    for (int64_t i = q->top; i < q->bottom; i++) if (atomic_load((_Atomic int32_t *)&q->buf[i]->state) == PA_FUT_PENDING && !pa68_gc_marked(q->buf[i])) ndrop++;
  }
  for (int64_t i = 0; i < nowners; i++) if (!owners[i].open) nstop++;
  if (nstop + ndrop > 0) marks_add(atomic_load(&dooms) + 2, 0, 0);   /* (X206) futures at any depth */
  if (nstop + ndrop > 0) atomic_fetch_add(&dooms, 1);   /* (odd while the marks are set: cancelled) */
  for (int64_t i = 0; i < nowners; i++) if (!owners[i].open) {
    doom_unreached(owners[i].owner);
    for (int64_t k = owners[i].first; k < owners[i].first + owners[i].n; k++)   /* the futures of its chains nothing else reaches */
      if (parts[k].chain) for (pa_task *t = parts[k].top; t; t = below_of(t)) if (t->kind == 0 && t != owners[i].owner && !pa68_gc_marked(t)) { doom_unreached(t); nstop++; }
  }
  for (int w = 0; fqueues && w < nworkers; w++) {   /* the queues of futures keep the pending ones something reaches */
    pa_queue *q = &fqueues[w]; int64_t j = q->top;
    pthread_mutex_lock(&q->mu);
    for (int64_t i = q->top; i < q->bottom; i++) {
      pa_task *t = q->buf[i];
      if (atomic_load((_Atomic int32_t *)&t->state) != PA_FUT_PENDING) continue;   /* (stale) */
      if (!pa68_gc_marked(t)) { doom_unreached(t); continue; }
      q->buf[j++] = t;
    }
    q->bottom = j; if (q->top == q->bottom) q->top = q->bottom = 0;
    queue_changed(q);
    pthread_mutex_unlock(&q->mu);
  }
  if (nstop + ndrop > 0) {
    atomic_fetch_add(&dooms, 1);
    atomic_fetch_add(&stopped, nstop); atomic_fetch_add(&dropped, ndrop);
    after_marks(0);   /* (the runs in place given up in the chains of sleepers; a worker that runs gives up its own at its next look) */
    if (atomic_load(&queues[pa_worker].running) > 0 && !owes[pa_worker]) { owes[pa_worker] = 1; owed++; }   /* (this worker too: what it runs may be stopped) */
  }
  unlock();
  for (int64_t i = 0; i < nowners; i++) if (!owners[i].open) mark_owner(&owners[i]);   /* (drained by the collector's end) */
}

/* the report at the program's end (PA68_POOL_VERBOSE=1): who ran the queued tasks, how often the workers slept, and how
   many other workers are still running a task (a future nobody awaits, or cancelled work that has not stopped) */
__attribute__((destructor)) static void pool_report(void) {
  if (!pool_verbose || !queues) return;
  int64_t queued = 0, own = 0, taken = 0, below = 0, si = 0, sb = 0, at_work = 0, loops = 0, cut = 0, futures_idle = 0, splits = 0, walked = 0;
  for (int w = 0; w <= nworkers; w++) {   /* (X273: the last is the record of the thread that looks at the loops) */
    const pa_queue *q = &queues[w];
    queued += q->queued + fqueues[w].queued; own += q->own; taken += q->taken; below += q->below; si += q->sleeps_idle; sb += q->sleeps_blocked;
    loops += q->loops; cut += q->loops_cut; futures_idle += q->futures_idle; splits += q->splits; walked += q->walked + (w == pa_worker ? walked_here : 0);   /* (the other threads' last thousand are not counted) */
    if (w != pa_worker && atomic_load(&queues[w].running) > 0) at_work++;
  }
  char line[1000]; line[0] = 0;
  pa_append_cstr(line, sizeof line, "pa68: pool: "); pa_append_int(line, sizeof line, nworkers); pa_append_cstr(line, sizeof line, " workers, ");
  pa_append_int(line, sizeof line, queued); pa_append_cstr(line, sizeof line, " tasks queued; run by their own worker ");
  pa_append_int(line, sizeof line, own); pa_append_cstr(line, sizeof line, ", by an idle one "); pa_append_int(line, sizeof line, taken);
  pa_append_cstr(line, sizeof line, ", by one blocked above them "); pa_append_int(line, sizeof line, below);
  pa_append_cstr(line, sizeof line, "; sleeps: idle "); pa_append_int(line, sizeof line, si);
  pa_append_cstr(line, sizeof line, ", at a join or an await "); pa_append_int(line, sizeof line, sb);
  pa_append_cstr(line, sizeof line, "; groups left before their join "); pa_append_int(line, sizeof line, atomic_load(&groups_left));
  pa_append_cstr(line, sizeof line, "; workers at work at the end "); pa_append_int(line, sizeof line, at_work);
  pa_append_cstr(line, sizeof line, "; loops "); pa_append_int(line, sizeof line, loops); pa_append_cstr(line, sizeof line, ", cut into chunks "); pa_append_int(line, sizeof line, cut);
  pa_append_cstr(line, sizeof line, "; futures started by an idle worker "); pa_append_int(line, sizeof line, futures_idle);
  pa_append_cstr(line, sizeof line, "; runs given back "); pa_append_int(line, sizeof line, atomic_load(&given_back));
  pa_append_cstr(line, sizeof line, "; futures nothing reached: dropped "); pa_append_int(line, sizeof line, atomic_load(&dropped));
  pa_append_cstr(line, sizeof line, ", stopped "); pa_append_int(line, sizeof line, atomic_load(&stopped));
  pa_append_cstr(line, sizeof line, "; collections asked for "); pa_append_int(line, sizeof line, atomic_load(&asked));
  pa_append_cstr(line, sizeof line, "; parts of futures' computations "); pa_append_int(line, sizeof line, atomic_load(&parts_sorted));
  pa_append_cstr(line, sizeof line, "; chunks split "); pa_append_int(line, sizeof line, splits);
  pa_append_cstr(line, sizeof line, "; stacks ended in tasks "); pa_append_int(line, sizeof line, atomic_load(&stacks_ended));   /* (X203b) */
  pa_append_cstr(line, sizeof line, "; steps over chains of task records "); pa_append_int(line, sizeof line, walked);   /* (X206) */
  pa_append_cstr(line, sizeof line, "; loops cut beside their first iterations "); pa_append_int(line, sizeof line, atomic_load(&loops_beside));   /* (X273) */
  pa_append_cstr(line, sizeof line, "; rests of chunks taken "); pa_append_int(line, sizeof line, atomic_load(&rests_beside)); pa_append_cstr(line, sizeof line, "\n");
  pa68_sys_write(2, (const uint8_t *)line, strlen(line));
}

/* ---- groups: DPAR and DPAR FOR ---- */
static pa_group *new_group(const char *kind, int64_t node, int64_t n, int64_t ntasks) {
  pa_group *g = (pa_group *)calloc(1, sizeof *g);
  g->n = n; g->ntasks = g->used = g->cap = ntasks; g->task_done = (_Atomic uint8_t *)calloc((size_t)ntasks, 1); g->task_first = (int64_t *)calloc((size_t)ntasks, sizeof(int64_t));
  g->tasks = (pa_task **)calloc((size_t)ntasks, sizeof *g->tasks);
  g->path = copy_path(); g->kind = kind; g->node = node; g->env_seed = pa_env_counter;
  g->inline_mode = nworkers == 1; g->refs = ntasks + 1; g->home = pa_worker;
  g->depth = cur()->depth + 1;   /* (X206) */
  return g;
}
pa_group *pa_x_group_begin(const char *kind, int64_t node, int64_t n) { room_check(); pa_group *g = new_group(kind, node, n, n); g->outer = open_group; open_group = g; return g; }   /* (X203b) the room first */
static int outcome_fixed(pa_group *g) {   /* under mu: a child failed and every child before the least failing index has terminated (5.11.2) */
  int64_t failed = atomic_load(&g->failed);
  if (failed == 0) return 0;
  for (int64_t k = 0; k < g->used; k++) if (__atomic_load_n(&g->task_first[k], __ATOMIC_ACQUIRE) < failed && !atomic_load(&g->task_done[k])) return 0;   /* (a task not created yet has first index 0 and is not done) */
  return 1;
}
/* under mu: the tasks of g that begin after index `after` and have not ended are marked cancelled, and whoever sleeps
   at an await below one of them is woken (it stops there; a sleeper at a join is woken by its last child as ever) */
static void doom(pa_group *g, int64_t after) {
  marks_add(atomic_load(&dooms) + 2, g->depth, 1);   /* (X206) the group's tasks, all at its depth */
  atomic_fetch_add(&dooms, 1);   /* odd while the marks are being set (cancelled) */
  for (int64_t k = 0; k < g->used; k++) {
    pa_task *t = __atomic_load_n(&g->tasks[k], __ATOMIC_ACQUIRE);
    if (t && __atomic_load_n(&g->task_first[k], __ATOMIC_ACQUIRE) > after && !atomic_load(&g->task_done[k])) __atomic_store_n(&t->doomed, (int64_t)1, __ATOMIC_RELEASE);
  }
  atomic_fetch_add(&dooms, 1);
  __atomic_store_n(&g->fixed, 1, __ATOMIC_RELEASE); atomic_fetch_add(&cancelling, 1);
  after_marks(g->depth);   /* the sleepers, and who owes a cancellation point */
}
/* under mu: once the outcome is fixed with children still unfinished, the queued ones are dropped when taken and the running
   ones, and what lies below them, see pa_gc_pending at their next poll and stop (R0.4); every completion after a failure
   checks, since the joiner may be running a child of its own at that moment, and the joiner checks before it takes a child,
   since a failure recorded while children were still being created could not tell */
static void fix_outcome(pa_group *g) {
  if (!g->fixed && atomic_load(&g->done) < g->ntasks && outcome_fixed(g)) doom(g, atomic_load(&g->failed));
}
static void skip_task(pa_task *t) { complete(t, 0); }   /* an inline child after a failure: cancelled (5.11.2 step 3) */
void pa_x_spawn(pa_group *g, void (*run)(pa_task *), pa_frame *env, void *args, int64_t index, void *result, int64_t node) {
  pa_task *t = new_task(1, run, env, args, 0, node);
  t->group = g; t->index = t->last = t->at = index; t->value = result; t->tasknum = index - 1; t->env_seed = g->env_seed;
  __atomic_store_n(&g->tasks[index - 1], t, __ATOMIC_RELEASE); __atomic_store_n(&g->task_first[index - 1], index, __ATOMIC_RELEASE); g->spawned++;
  if (g->inline_mode) { if (g->failed == 0) run_task(t); else skip_task(t); }
  else spawn(t);
}
/* the join: runs the children still queued, the least index first, and tasks they need from other queues, until every
   child has terminated or been dropped; sleeps where there is none to run; yields the selected failure if any.  Once
   the outcome is fixed the queued children after the failing index are dropped when taken (5.11.2 step 3); the running
   ones are waited for, since a unit's value slot lies in the parent's frame (cancellation at polls: R0.4) */
static pa_failure *join(pa_group *g) {
  pa_task *me = cur(); g->outer = open_group; open_group = g; g->joins = 1;   /* (X297) begun and not joined, a loop's too: the main thread may leave this join for another fiber, and an end that comes there leaves the group (leave) */
  while (atomic_load(&g->done) != g->ntasks) {
    if (atomic_load(&g->failed) != 0) { lock(); fix_outcome(g); unlock(); }
    pa_task *t = find_for(g, me);
    if (!t && is_child && g->again) { g->lost = 1; break; }
    if (!t) t = sleep_at(me, g, NULL, me, 0);
    if (t) run_popped(t); else cb_serve_at_wait();   /* (X215d) the user task waits: requests of callbacks are served */
  }
  pa_failure *f = NULL;
  if (atomic_load(&g->failed) != 0 || __atomic_load_n(&g->fixed, __ATOMIC_ACQUIRE)) {   /* (no child is left to record one) */
    lock();
    f = g->failure; g->failure = NULL;
    if (g->fixed) { atomic_fetch_sub(&cancelling, 1); settle_flag(); }   /* the flag means a collection again once no cancellation is under way and no worker owes a look */
    unlock();
  }
  open_group = g->outer; release_group(g);
  return f;
}
/* after a join the joining task may itself have been cancelled meanwhile: it stops here (its children have ended) */
static void joined(pa_failure *f) {
  look();
  if (stops(pa_cur_task)) { free_failure(f); abandon_open(); pa_longjmp(pa_task_jb, 2); }
  if (f) raise_failure(f);
}
void pa_x_group_join(pa_group *g) { open_group = g->outer; joined(join(g)); }
/* the running task ends before the join of a group it has begun: by a failure while the units were being initiated (a
   captured name is dereferenced there), or cancelled at a poll between two spawns.  The units it has spawned write into
   its frame, so they are cancelled and waited for before the frame goes; the units not spawned count as ended */
static void abandon_above(pa_group *keep);
static void abandon_open(void) { abandon_above(NULL); }
static void abandon_above(pa_group *keep) {   /* (X215) the groups begun since keep was the innermost (a landing at a callback's boundary) */
  while (open_group && open_group != keep) {
    pa_group *g = open_group; open_group = g->outer;
    int64_t missing = g->joins ? 0 : g->ntasks - g->spawned;
    atomic_fetch_add(&groups_left, 1);
    lock();
    for (int64_t k = g->spawned; missing > 0 && k < g->ntasks; k++) { __atomic_store_n(&g->task_first[k], g->n + 1, __ATOMIC_RELEASE); atomic_store(&g->task_done[k], 1); }
    if (!g->fixed && atomic_load(&g->done) < (g->joins ? atomic_load(&g->ntasks) : g->spawned)) doom(g, 0);   /* every unit spawned and still under way */
    unlock();
    atomic_fetch_add(&g->done, missing); atomic_fetch_sub(&g->refs, missing);
    if (is_child) g->again = 1;   /* (X297) in the child of a fork the units that other threads had begun do not come, and write nowhere in this process: no need of them, as a loop has that is computed again */
    free_failure(join(g));
  }
  ack();   /* (the joins above count this worker as running while they drop the units: an outcome fixed during the last drop left it
              owing, and the user task of a session goes back to its host from here, to a read perhaps: review 5) */
}
static pa_task *chunk_task(pa_group *g, const pa_dpar_for_args *a, int kind, int64_t tasknum, int64_t lo, int64_t hi) {
  pa_task *t = new_task(kind, a->run, a->env, a->args, 0, a->node);
  t->group = g; t->index = lo; t->last = hi; t->at = lo; t->control = a->from + (lo - 1) * a->by; t->by = a->by; t->es = a->es; t->results = a->results;
  t->tasknum = tasknum; t->env_seed = g->env_seed; __atomic_store_n(&g->tasks[tasknum], t, __ATOMIC_RELEASE);
  return t;
}
/* DPAR FOR.  With one worker the iterations are one chunk.  With more, nothing is known of what an iteration costs, so
   it is measured: the creating worker runs the first iterations itself (run_chunk) until it knows, and the rest is cut
   into chunks that take chunk_ns or more each, at most four a worker.  A loop too short to gain from other workers has
   been run to its end by then and queues no task (four chunks a worker, whatever an iteration costs, made a task of
   every iteration of a short loop on many workers: 20 000 loops of 256 iterations of 50 ns took 0.27 s with one
   worker, 2 s with 16 and 18 s with 128).
   (X273) What an iteration costs is known only behind it, so with the first one long the loop waited for it.  Therefore the
   rest is offered while the creator is in its first iterations, and cut beside them where one goes on (offer_rest, loops_main).
   What lies in the same part as the long iteration is not offered: the body's routine has its bounds already
   (V7b) A loop whose body a device may run (dev, an entry the native emitter wrote: plan/vec/v7_design.md 4.2) is
   measured so also with one worker where a device is attached, and the layer is asked for the rest with what an
   iteration cost the host (pa_x_vec_body): where it has computed it, the loop is done; (V8a) where it has computed it but
   for some iterations, the host computes these alone, in chunks of the list of them; else (the model, a device that
   runs no bodies, more iterations the device would not give than it can name) the rest is the host's, from the first
   iteration the row does not hold, cut as it would have been, and with one worker one chunk; and where a device was lost,
   the whole loop again (from 0), into the row of the host's the layer has given the program (the review of V7b, F3: the
   first chunk's elements may have lain on the lost device).  Without a device the loop is what it is without an entry */
static void dpar_for_here(pa_dpar_for_args *a), dpar_for_offered(pa_dpar_for_args *a, const void *dev, void *row, const void *desc);
void pa_x_dpar_for(const pa_dpar_for_args *a) { dpar_for_here((pa_dpar_for_args *)a); }   /* (a is not written) */
#define PA_VEC_TURN_ROOM 160     /* (V8h; rt/c/pa68vec.h) what the layer keeps of a loop until its join has ended; its first word: whether it wants to hear of that, 1 where a device had the rest (or gave it all back); its second when it is asked: the clock then */
extern int pa_x_vec_body(void *args, const void *dev, int64_t done, double ns_each, void *row, const void *desc, int64_t **marks, int64_t *count, void *turn, void **given) __attribute__((weak));   /* (V7b) the layer, where a program has it */
extern void pa_x_vec_turn(void *turn, int64_t from, int64_t to, int64_t stood, int ok) __attribute__((weak));
extern void pa_x_vec_left(void) __attribute__((weak));   /* the main thread's loops are left without that */
#define PA_VECBODY_PARTS 3       /* (rt/c/pa68vec.h) an entry whose texts are put together first */
#define PA_VEC_HAND_ROOM 8192
extern const void *pa_x_vec_hand(void *a, const void *dev, char *room, size_t bytes) __attribute__((weak));   /* (V8g) */
uint8_t pa_vec_bodies = 0;   /* (V7b) a device that runs bodies is attached and ready (the layer raises it with pa_vec_on): only then
                                does a loop with an entry measure its first chunk with one worker and ask the layer (a device
                                that runs no bodies costs a loop nothing) */
/* (V7b) a loop with an entry: its arguments (the record in the creator's frame, which the layer may give a row of the
   host's: results), the entry, the descriptor of the result row the program holds and its elements' descriptor */
static __attribute__((noinline)) void dpar_for_parts(pa_dpar_for_args *a, const void *dev, void *row, const void *desc) {
  pa_dpar_for_args longer = *a; _Alignas(16) char room[PA_VEC_HAND_ROOM];
  dev = pa_x_vec_hand(&longer, dev, room, sizeof room);
  if (dev) dpar_for_offered(&longer, dev, row, desc); else dpar_for_here(a);
}
/* (V8g) a body that calls what its loop was handed, or that reads frames further out: its entry is put together first, and the loop runs
   with that entry and the longer record (rt/c/pa68vec_hand.c); without one it is the host's */
void pa_x_dpar_for_dev(pa_dpar_for_args *a, const void *dev, void *row, const void *desc) {
  if (!dev || !pa_vec_bodies || !pa_x_vec_body) dpar_for_here(a);
  else if (*(const int32_t *)dev == PA_VECBODY_PARTS && pa_x_vec_hand) dpar_for_parts(a, dev, row, desc);
  else dpar_for_offered(a, dev, row, desc);
}
/* the group grows by m tasks: so far it had the one, which has ended, or whose worker does not come to the group before the
   rest beside it is cut (X273), and nothing else holds it; room: for chunks split from them (X159: run_parts) */
static void grow_group(pa_group *g, int64_t m, int64_t room) {
  g->task_done = (_Atomic uint8_t *)realloc(g->task_done, (size_t)(1 + m + room)); memset(g->task_done + 1, 0, (size_t)(m + room));
  g->task_first = (int64_t *)realloc(g->task_first, (size_t)(1 + m + room) * sizeof(int64_t)); memset(g->task_first + 1, 0, (size_t)(m + room) * sizeof(int64_t));
  g->tasks = (pa_task **)realloc(g->tasks, (size_t)(1 + m + room) * sizeof *g->tasks); memset(g->tasks + 1, 0, (size_t)(m + room) * sizeof *g->tasks);
  g->cap = 1 + m + room;
}
/* (V8a) the marked iterations of a loop: where all of them take less than four chunks' time, or with one worker, one chunk that
   the creator runs here; else at most four chunks a worker, each worth chunk_ns by what an iteration cost (each: nanoseconds),
   queued as the chunks of a loop are.  Either is split where the marked iterations turn out dearer (run_marked) */
static void compute_marked(pa_group *g, const pa_dpar_for_args *a, double each) {
  int64_t n = g->nmarks, chunk = n / (4 * (int64_t)nworkers), least = each > 0 ? (int64_t)((double)chunk_ns / each) + 1 : n;
  if (chunk < least) chunk = least;
  if (nworkers == 1 || (double)n * each < 4.0 * (double)chunk_ns || chunk > n) chunk = n;
  int64_t m = (n + chunk - 1) / chunk;
  grow_group(g, m, nworkers == 1 ? 0 : m + 8 * (int64_t)nworkers);
  for (int64_t c = 1; c <= m; c++) g->task_first[c] = g->marks[(c - 1) * chunk];   /* all of them before the first chunk can run and fail */
  g->ntasks = g->used = 1 + m; atomic_fetch_add(&g->refs, m);
  if (m == 1) { run_task(chunk_task(g, a, 4, 1, g->marks[0], g->marks[n - 1])); return; }
  queues[pa_worker].loops_cut++;
  ensure_threads();
  pa_task *last = NULL;
  for (int64_t c = m; c >= 1; c--) {
    int64_t lo = (c - 1) * chunk, hi = lo + chunk - 1; if (hi > n - 1) hi = n - 1;
    last = chunk_task(g, a, 4, c, g->marks[lo], g->marks[hi]); queue_push(last);
  }
  wake_for(last);
}
/* the iterations of a loop behind the first `from`, cut into chunks that take chunk_ns or more each, at most four a worker, by
   what `done` iterations took (ns), and queued.  By the loop's creator behind its first chunk; or (X273) by the thread that
   looks at the loops, while the creator is in that chunk (first), whose siblings they are */
static void cut_rest(pa_group *g, const pa_dpar_for_args *a, const pa_task *first, int64_t from, int64_t done, int64_t ns) {
  int64_t rest = a->count - from, chunk = rest / (4 * (int64_t)nworkers);
  int64_t least = ns > 0 ? (int64_t)((double)chunk_ns * (double)done / (double)ns) + 1 : rest;   /* the iterations that take chunk_ns */
  if (chunk < least) chunk = least;
  if (chunk > rest) chunk = rest;
  int64_t m = (rest + chunk - 1) / chunk;
  grow_group(g, m, m + 8 * (int64_t)nworkers);
  for (int64_t c = 1; c <= m; c++) g->task_first[c] = from + (c - 1) * chunk + 1;   /* all of them before the first chunk can run and fail */
  g->ntasks = g->used = 1 + m; atomic_fetch_add(&g->refs, m);
  queues[pa_worker].loops_cut++;
  ensure_threads();
  pa_task *last = NULL;
  for (int64_t c = m; c >= 1; c--) {   /* from the last to the first: the first is the newest in the queue (queue_push) */
    int64_t lo = from + (c - 1) * chunk + 1, hi = lo + chunk - 1; if (hi > a->count) hi = a->count;
    if (!first) { last = chunk_task(g, a, 2, c, lo, hi); queue_push(last); continue; }
    last = beside(first, 2, lo, hi, a->from + (lo - 1) * a->by); last->tasknum = c; __atomic_store_n(&g->tasks[c], last, __ATOMIC_RELEASE);
    queue_push_on(&queues[g->home], last);
  }
  wake_for(last);
}
/* (X273) in the child of a fork: the group is given up, and the rest is one chunk of another, into the same row.  What failed in the rest
   before the fork fails again */
static void rest_alone(pa_group *g, const pa_dpar_for_args *a, int64_t done, int failed) {
  while (take_child(g)) ;
  atomic_store(&g->done, atomic_load(&g->ntasks));
  pa_failure *f = join(g);
  if (!failed) {
    free_failure(f); g = new_group("DPAR FOR", a->node, a->count, 1); g->task_first[0] = done + 1;
    run_task(chunk_task(g, a, 2, 0, done + 1, a->count)); f = join(g);
  }
  joined(f);
}
/* (V11) the word `verify`: the iterations that devices have given of the loop (the layer knows which) computed again, as any loop is, into a row that nobody else sees, and compared by the
   layer (rt/c/pa68vec_look_loops.h).  It stands behind the end of the loop's turn, which it is no part of, and before the loop's outcome is told: f, its failure at the iteration `failed`, NULL
   none.  Everything before that one is looked at, for a device may have given a value where the program fails.  Yields the loop's failure */
extern void pa_x_vec_second_asked(const void *given, int64_t *from, int64_t *to) __attribute__((weak));
extern void *pa_x_vec_second_room(size_t bytes) __attribute__((weak));
extern void pa_x_vec_second_runs(void *given, int by) __attribute__((weak));
extern void pa_x_vec_second_end(void *given) __attribute__((weak));
extern int pa_x_vec_second(void *given, pa_dpar_for_args *a, void *row, const void *desc, const char *host, int64_t failed, int64_t to) __attribute__((weak));
static __attribute__((noinline)) pa_failure *loop_second(void *given, pa_dpar_for_args *a, void *row, const void *desc, int64_t failed, pa_failure *f) {
  int64_t from, to; if (stops(pa_cur_task)) return f;
  pa_x_vec_second_asked(given, &from, &to);
  if (f && failed <= to) to = failed - 1;
  if (to < from) return f;
  const int64_t t0 = mem_now(), stood = stood_still;
  char *host = pa_x_vec_second_room((size_t)(to * a->es)); pa_dpar_for_args again = *a; again.count = to; if (host) again.results = host;   /* (the pages before its first iteration are never touched) */
  pa_x_vec_second_runs(given, 1);
  pa_group *g = new_group("DPAR FOR", a->node, to, 1); g->task_first[0] = from; g->again = 1; atomic_fetch_add(&g->refs, 1);
  int64_t begun = work_now(); pa_task *first = chunk_task(g, &again, nworkers > 1 ? 3 : 2, 0, from, to);
  run_task(first);
  int64_t done = first->last;
  if (done < to && atomic_load(&g->failed) == 0 && !stops(pa_cur_task)) cut_rest(g, &again, NULL, done, done - from + 1, work_now() - begun);
  pa_failure *h = join(g);
  if (g->lost) {   /* (X289: this is the child of a fork that was made in the join, and what other threads had begun does not come: all of it once more, by this one) */
    free_failure(h); release_group(g); g = new_group("DPAR FOR", a->node, to, 1); g->task_first[0] = from; atomic_fetch_add(&g->refs, 1);
    run_task(chunk_task(g, &again, 2, 0, from, to)); h = join(g);
  }
  int64_t at = h ? atomic_load(&g->failed) : 0; release_group(g);
  pa_x_vec_second_runs(given, -1);
  int r = stops(pa_cur_task) ? 0 : pa_x_vec_second(given, a, row, desc, host, at, to);   /* (given up meanwhile: nothing is told, nothing written) */
  free(host); const int64_t stands = stood + (mem_now() - t0); if (stands > stood_still) stood_still = stands;   /* (another loop of this thread's, in a callback, may have come to its end meanwhile, and has counted more) */
  if (h) { free_failure(f); f = h; }
  if (r < 0) { free_failure(f); f = NULL; dpar_for_here(a); }   /* (a device was lost: the whole loop on the host, into the row that the layer has given) */
  return f;
}
/* (V8h) two routines are made of it: one for every loop where no device is attached and for loops without an entry (dev NULL), in which nothing of a device is left,
   and one for loops that the layer is offered.  There a turn of the loop is timed, from the offer of the rest to the end of the join: that is
   what the layer learns from, whoever had the rest */
static inline __attribute__((always_inline)) void dpar_for(pa_dpar_for_args *a, const void *dev, void *row, const void *desc) {
  if (a->count <= 0) return;
  _Alignas(16) char turn[PA_VEC_TURN_ROOM]; int64_t offered = 0, stood = 0; if (dev) memset(turn, 0, sizeof(int64_t));
  int64_t since = 0;    /* (V11) when stood was read */
  void *given = NULL;   /* (V11) the word `verify`: the layer's note of what devices have given of this loop, where they have.  It is this frame's: the join may run other loops of this thread's (callbacks) */
  room_check();   /* (X203b) the creator runs the first chunk on this stack, and (V7b) the layer's offer of the rest */
  pa_group *g = new_group("DPAR FOR", a->node, a->count, 1);
  g->task_first[0] = 1;
  int measured = nworkers > 1 || dev;
  pa_task *first = chunk_task(g, a, dev ? 5 : measured ? 3 : 2, 0, 1, a->count);
  int64_t begun = measured ? work_now() : 0;
  /* (X273) A loop that a device may run offers nothing while it is measured: the layer decides by what an iteration costs
     the host and by what is left, and with the rest given away it would never get a loop of long iterations, which are
     those a device is for.  What it leaves to the host is offered like any chunk */
  g->offered = dev ? NULL : a; first->seq = ++push_seq;
  int failed = run_task(first);
  if (g->lost) { rest_alone(g, a, first->last, failed); return; }
  int64_t done = first->last, rest = atomic_load(&g->ntasks) > 1 ? 0 : a->count - done;   /* (a first chunk that failed or was cancelled leaves no rest; (X273) nor does one whose rest was cut beside it) */
  int64_t from = done;   /* (V7b) the iterations whose results the row holds: the host computes from + 1 to the count */
  queues[pa_worker].loops++;
  if (dev && rest > 0 && atomic_load(&g->failed) == 0 && !stops(pa_cur_task)) {   /* (V7b) the rest to a device, where the layer takes it */
    int64_t *marks = NULL, count = done; offered = ((int64_t *)(void *)turn)[1] = since = mem_now(); stood = stood_still;
    int r = pa_x_vec_body(a, dev, done, g->each, row, desc, &marks, &count, turn, &given);   /* (the layer's report counts it) */
    if (r == 0 && count == done && *(const int64_t *)(const void *)turn > 1) { stood = stood_still; since = mem_now(); }   /* (the rest is the host's: its turn began with the layer's choice.  Of a launch that gave everything back the turn is the device's still, from the offer on) */
    if (r == 2) { g->marks = marks; g->nmarks = count; if (!stops(pa_cur_task)) compute_marked(g, a, g->each); }
    if (r > 0) rest = 0;
    else if (r < 0) { from = 0; rest = a->count; }   /* (a lost device: the whole loop again, into a row of the host's) */
    else { from = count; rest = a->count - count; }   /* (V8a: the row holds the first `count` iterations) */
  }
  if (rest > 0 && nworkers == 1 && atomic_load(&g->failed) == 0 && !stops(pa_cur_task)) {   /* (V7b) a measured loop with one worker: the rest is
                                                                                                one chunk, run here as the first was (no queue) */
    g->task_done = (_Atomic uint8_t *)realloc(g->task_done, 2); g->task_done[1] = 0;
    g->task_first = (int64_t *)realloc(g->task_first, 2 * sizeof(int64_t)); g->task_first[1] = from + 1;
    g->tasks = (pa_task **)realloc(g->tasks, 2 * sizeof *g->tasks); g->tasks[1] = NULL;
    g->cap = 2; g->ntasks = g->used = 2; atomic_fetch_add(&g->refs, 1);
    run_task(chunk_task(g, a, 2, 1, from + 1, a->count));
    rest = 0;
  }
  if (rest > 0 && atomic_load(&g->failed) == 0 && !stops(pa_cur_task)) {
    cut_rest(g, a, NULL, from, dev ? 1000 : done, dev ? (int64_t)(g->each * 1000) : work_now() - begun);   /* (V8h: of a loop that a device may take by what its first iterations took without the dearest batch) */
  }
  if (given) atomic_fetch_add(&g->refs, 1);
  pa_failure *f = join(g);
  if (dev && *(const int64_t *)(const void *)turn) {
    int64_t now = mem_now(), stands = stood_still - stood; const int known = stands <= now - since;   /* (V11: else a comparison that began before this turn has ended in it, another loop's in a callback, and nobody knows what this one took) */
    pa_x_vec_turn(turn, offered, now, known ? stands : now - since, known && f == NULL && !stops(pa_cur_task));
  }
  if (given) { int64_t at = f ? atomic_load(&g->failed) : 0; release_group(g); f = loop_second(given, a, row, desc, at, f); pa_x_vec_second_end(given); }
  joined(f);
}
static __attribute__((noinline)) void dpar_for_here(pa_dpar_for_args *a) { dpar_for(a, NULL, NULL, NULL); }
static __attribute__((noinline)) void dpar_for_offered(pa_dpar_for_args *a, const void *dev, void *row, const void *desc) { dpar_for(a, dev, row, desc); }

/* ---- (X273) the taker: the thread that looks at the offers (above, at offer_rest) ----
   It is no worker and runs no compiled code.  While loops run it looks after late_ns, then after twice as long while it
   finds nothing to do, up to LOOKS_APART times late_ns; where it has found something, after late_ns again; and once more
   between, where it has seen a part that has just begun, when that would be late.  Where no loop has begun for the
   longest of these times it sleeps, and the first offer of a chunk wakes it.  So a program of short loops wakes it once in
   such a time at the most, and an iteration that goes on behind a pause is seen when it is late, one amid short loops
   that much later at the most.
   It is made with a program's first loop that has a rest.  It makes the workers where an iteration has gone on for as
   long as that takes, late_ns for every two of them and once more (16 are there in less than a millisecond, 128 in three).
   What it takes: from a part that has gone on for late_ns, while a worker is hungry; of a loop's first chunk the whole
   rest, cut as its creator would cut it (cut_rest), the time so far taken as what the iterations begun cost; of another
   chunk the whole rest, as one part for each hungry worker, four at the most: a part offers its own rest in turn, so the
   parts multiply while workers are hungry.  A look serves no more than the hungry workers there are.
   It allocates (the records of the chunks), so while it decides it is counted as a worker that runs: it waits until no
   collection is under way before, and one that begins meanwhile waits for it.  It has nothing for the collector: what it
   made is in a queue when it leaves */
static int hungry_workers(void) { return atomic_load(&nidle) + atomic_load(&nsearching) + atomic_load(&nsleepers); }
static int rest_taken(const pa_offer *o, int64_t from, int hungry) {   /* the offer is looked at: yields the hungry workers served; 0: the rest stays its worker's */
  pa_task *t = o->t; pa_group *g = t->group; int64_t now = mem_now();
  if (now - atomic_load(&o->since) < late_ns || stops(t)) return 0;   /* (another part than the one that was seen to be late) */
  if (o->a) { cut_rest(g, o->a, t, from - 1, from - o->first, now - g->began); atomic_fetch_add(&loops_beside, 1); return hungry; }
  if (atomic_load(&g->queued) > 0) return 0;   /* (as in wanted: what the loop has queued is taken first) */
  int marked = t->kind == 4;   /* (V8a) its iterations are those of the group's list */
  int64_t lo = marked ? mark_at(g, from) : from, hi = marked ? mark_at(g, o->last + 1) : o->last + 1, n = hi - lo, k = hungry < PARTS_BESIDE ? hungry : PARTS_BESIDE;
  if (k > n) k = n;
  pa_task *parts[PARTS_BESIDE];
  for (int64_t j = 0; j < k; j++) {   /* from the last to the first, as they are queued */
    int64_t p = lo + n * (k - 1 - j) / k, q = lo + n * (k - j) / k - 1, i = marked ? g->marks[p] : p;
    parts[j] = beside(t, t->kind, i, marked ? g->marks[q] : q, o->control + (i - o->first) * t->by);
  }
  if (!join_group(t, parts, (int)k, 1)) return 0;
  atomic_fetch_add(&rests_beside, 1);
  return (int)k;
}
/* ---- a fork ----
   The child has the thread that forks alone, and every lock as it was.  So the thread takes each that a thread of the
   pool may hold, in one order, and waits for nothing that may wait for it, whether it is active or not:

     1 loops_mu.  It is held by the taker while it decides (counted as active; it takes 2, 3 and 4), and by another thread
       from here to the end of its fork
     2 mu, and with it the end of a collection that runs.  Only a thread that is not active meets one (the main thread, in a
       call marked BLOCKING); it needs 2, 3 and 4, never 1.  A collection that is wanted is not waited for: it waits
       for every active thread to stop, and one of these may wait for this thread, to fork itself or for what the
       function does behind the fork.  It does not begin before mu is let go
     3 every queue's lock, one after the other, and cb_mu: nobody waits for anything with one of them
     4 the allocator's lock, by its own handler, which comes behind this one (it was there first: many_threads) and waits
       for the end of a collection that runs, too: a thread of a C library, or one that makes a constituent's
       call, comes here from 1

   In the child the program's text goes on where the thread was running it.  Where workers had been made, it is a program with
   one worker, whose pool is as at the start but for what is the thread's own (pool_of_one): nothing is offered, queued
   for others or looked for elsewhere.  A loop in whose first iterations the thread forked, with the rest taken, is
   computed on by it (rest_alone).  What only another thread could bring is not waited for: the process ends
   (left_alone).  A worker's child ends so behind its task, and collects nothing before, for what the task was given
   lies with threads that are gone.  Where no worker had been made, the child is what the program was, with all its
   workers to come; it makes a taker of its own.  (A program that goes into the background before it computes is such a child) */
static pthread_mutex_t loops_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t cb_mu; typedef struct pa_helper pa_helper; static pa_helper *free_helpers;   /* (below) */
static int runs_text(void) { return on_main_thread || pa_worker > 0; }
static void fork_before(void) {
  pthread_mutex_lock(&loops_mu); if (!runs_text()) return;
  lock(); while (collecting && active <= 1) pthread_cond_wait(&gc_cv, &mu);
  for (int w = 0; w < nworkers; w++) { pthread_mutex_lock(&queues[w].mu); pthread_mutex_lock(&fqueues[w].mu); }
  pthread_mutex_lock(&cb_mu);
}
static void fork_behind(void) {
  if (runs_text()) {
    pthread_mutex_unlock(&cb_mu); for (int w = 0; w < nworkers; w++) { pthread_mutex_unlock(&queues[w].mu); pthread_mutex_unlock(&fqueues[w].mu); }
    unlock();
  }
  pthread_mutex_unlock(&loops_mu);
}
static void pool_of_one(void) {   /* every table and count as at the pool's start, but for the thread's own queues, the future it runs in place, and the look it owes */
  int me = pa_worker, owe = atomic_load(&owes[me]); size_t n = (size_t)nworkers; pa_task *top = atomic_load(&ip_tops[me]);
  memset(idle, 0, n); memset(woken_to_search, 0, n); memset((void *)looking, 0, n); memset(help_called, 0, n); memset((void *)owes, 0, n); memset(roots, 0, n * sizeof *roots);
  memset(waits_on, 0, n * sizeof *waits_on); memset(sleeping, 0, n * sizeof *sleeping); memset((void *)sleeping_on, 0, n * sizeof *sleeping_on);
  memset((void *)await_of, 0, n * sizeof *await_of); memset((void *)ip_tops, 0, n * sizeof *ip_tops);
  atomic_store(&ip_tops[me], top); atomic_store(&owes[me], owe); owed = owe;
  atomic_store(&nidle, 0); atomic_store(&nlooking, 0); atomic_store(&nsearching, 0); atomic_store(&nsleepers, 0); atomic_store(&nawaiting, 0);
  atomic_store(&help_busy, 0);
  for (int w = 0; w < (int)n; w++) if (w != me) for (int k = 0; k < 2; k++) {
    pa_queue *q = k ? &fqueues[w] : &queues[w]; q->top = q->bottom = 0; queue_changed(q); atomic_store(&q->running, 0); atomic_store(&q->spec, 0);
  }
  nworkers = 1; is_child = 1;
}
static void calls_gone(void);   /* (X297) with the fibers */
static void fork_child(void) {
  if (!runs_text()) { no_main = !pa_device_thread; fork_behind(); return; }
  for (int k = 0; k < offers_open; k++) { pa_offer *o = &offers[(int64_t)pa_worker * OFFERS + k]; if (o->a && atomic_load(&o->hand) == HAND_TAKEN) o->t->group->lost = 1; }
  active = !(on_main_thread && parked_for_call); atomic_store(&collecting, 0); pthread_cond_init(&gc_cv, NULL);
  fork_behind();
  PA_OFFER_AT(AT_CHILD);
  if (atomic_load(&threads_started)) pool_of_one(); else if (atomic_load(&loops_watched) > 0) atomic_store(&loops_watched, 0);
  calls_gone();
}
#ifdef OFFER_TEST   /* tests/native/offer_test.c.  tables: a bit for each table and count of a pool of n workers that is not as at its start, but for what is this thread's own; dirty: every
   one of them made so, in a child before pool_of_one */
#define TABLES(DO) DO (idle[w], 1) DO (woken_to_search[w], 1) DO (looking[w], 1) DO (help_called[w], 1) DO (owes[w], 1) DO (roots[w].frame_top, &main_task) DO (roots[w].ds_base, (char *)&main_task) \
  DO (roots[w].task, &main_task) DO (waits_on[w], &main_task) DO (sleeping[w], &main_task) DO (sleeping_on[w], &main_task) DO (await_of[w], &main_task) DO (ip_tops[w], &main_task) \
  DO (queues[w].bottom, 1) DO (queues[w].count, 1) DO (queues[w].newest, &main_task) DO (queues[w].running, 1) DO (queues[w].spec, 1) DO (fqueues[w].bottom, 1) DO (fqueues[w].count, 1) DO (fqueues[w].newest, &main_task)
#define COUNTS(DO) DO (nidle, 1) DO (nlooking, 1) DO (nsearching, 1) DO (nsleepers, 1) DO (nawaiting, 1) DO (help_busy, 1) DO (pa_calls_beside, 1) DO (free_helpers, (pa_helper *)&main_task)
int64_t pa_x_test_tables(int n) {
  int64_t bits = 0; int k = 0;
#define ASKED(x, v) for (int w = 0; w < n; w++) if (w != pa_worker && (x)) bits |= (int64_t)1 << k; k++;
  TABLES (ASKED)
#undef ASKED
#define ASKED(x, v) if (x) bits |= (int64_t)1 << k; k++;
  COUNTS (ASKED)
  ASKED (owed != owes[pa_worker], 0) ASKED (collecting, 0) ASKED (active != 1, 0) ASKED (nworkers != 1, 0) ASKED (!is_child, 0)
  return bits;
}
void pa_x_test_dirty(int n) {
#define MADE(x, v) for (int w = 0; w < n; w++) if (w != pa_worker) x = v;
  TABLES (MADE)
#undef MADE
#define MADE(x, v) x = v;
  COUNTS (MADE)
  owed += n;
}
#endif
/* the taker, before it makes the workers, which have it all from it: as the program's thread was where its loop began (note_program).  What is so already is not
   set: processors that are set are a thread's own wish, which the system keeps when it gives the program more of them.  How late a
   sleep may end is what the taker itself was made with */
static pa_note made_as;
static void as_the_program(void) {
  cpu_set_t may; uint32_t how[HOW / 4];
  workers_mask = made_as.held;
  if (CPU_COUNT(&made_as.may) > 0 && sched_getaffinity(0, sizeof may, &may) == 0 && !CPU_EQUAL(&may, &made_as.may)) sched_setaffinity(0, sizeof may, &made_as.may);
  if (made_as.how[0] && syscall(SYS_sched_getattr, 0, how, HOW, 0) == 0 && memcmp(how, made_as.how, HOW) != 0) syscall(SYS_sched_setattr, 0, made_as.how, 0);
  prctl(PR_SET_TIMERSLACK, 0UL, 0UL, 0UL, 0UL);
#if defined(__x86_64__)
  __builtin_ia32_ldmxcsr(made_as.csr); __asm__ volatile("fldcw %0" : : "m"(made_as.cw));
#endif
}
static int count_in(void) { lock(); int in = !collecting; if (in) active++; unlock(); return in; }
static void count_out(void) { lock(); if (--active == 1 && collecting) pthread_cond_broadcast(&gc_cv); unlock(); }
static int all_order(void) {   /* the taker's side of offers_order, for every thread; 0: the system refuses it */
  atomic_thread_fence(memory_order_seq_cst);
  return offers_fence || syscall(SYS_membarrier, MEMBARRIER_CMD_PRIVATE_EXPEDITED, 0, 0) == 0;
}
static int take_late(pa_offer *o, int hungry) {   /* yields the hungry workers served; -1 where a collection is under way: a look soon */
  int served = 0;
  PA_OFFER_AT(AT_LATE);
  pthread_mutex_lock(&loops_mu);
  if (!count_in()) { pthread_mutex_unlock(&loops_mu); return -1; }
  atomic_store(&o->hand, HAND_LOOKING);
  if (!all_order()) { PA_OFFER_AT(AT_REFUSED); atomic_store(&loops_watched, -1); }   /* too late is always a right answer: the rest is its worker's, and so are all that come */
  else {
    int64_t from = atomic_load(&o->from);
    PA_OFFER_AT(AT_LOOKING);
    /* (the workers first, and behind the decision, since they take milliseconds.  They are hungry when they have come: the next look) */
    if (from > 0 && !atomic_load(&threads_started)) { atomic_store(&workers_due, 1); made_as = noted; }   /* (the program's thread is held in its part by this decision, so in its outermost loop: it notes nothing meanwhile) */
    else if (from > 0) served = rest_taken(o, from, hungry);   /* (what is offered now: its worker may have gone on since the look) */
  }
  PA_OFFER_AT(AT_DECIDED);
  atomic_store(&o->hand, served ? HAND_TAKEN : HAND_OFF);
  if (atomic_load(&workers_due) && !atomic_load(&threads_started)) { PA_OFFER_AT(AT_MAKING); as_the_program(); ensure_threads(); prctl(PR_SET_TIMERSLACK, 1000UL, 0UL, 0UL, 0UL); served = 1; }
  count_out(); pthread_mutex_unlock(&loops_mu);
  return served;
}
enum { LOOK_DONE = 1, LOOK_USED = 2 };
static int64_t loops_seen = 0;   /* when a loop was last seen to run */
static int look_at_loops(int64_t *next) {   /* yields LOOK_DONE where it has done something, LOOK_USED where an offer is in use; *next: how long until a part that runs is late */
  static int at = 0;   /* the worker whose offers are looked at first */
  int there = atomic_load(&threads_started), hungry = there ? hungry_workers() : 1, found = 0;
  int64_t now = mem_now(), late = there ? late_ns : late_ns * (1 + nworkers / 2);
  *next = INT64_MAX;
  for (int i = 0, w = at; i < nworkers; i++, w = w + 1 == nworkers ? 0 : w + 1)
    for (int k = 0; k < OFFERS; k++) {
      pa_offer *o = &offers[(int64_t)w * OFFERS + k];
      int64_t from = atomic_load(&o->from), since = atomic_load_explicit(&o->since, memory_order_relaxed);
      if (since > loops_seen) loops_seen = since;
      if (from == OFFER_FREE) break;   /* (those behind it are for chunks inside this one: free too) */
      found |= LOOK_USED;
      if (from <= 0 || atomic_load(&o->hand) != HAND_OFF) continue;   /* (HAND_TAKEN: its worker is in the part still) */
      if (now - since < late) { if (since + late - now < *next) *next = since + late - now; continue; }
      if (hungry <= 0) continue;
      int served = take_late(o, hungry);
      if (served > 0) { found |= LOOK_DONE; hungry -= served; at = w; }
      else if (served < 0 && late_ns < *next) *next = late_ns;
    }
  if (found) loops_seen = now;
  return found;
}
static void *loops_main(void *arg) {
  (void)arg; knows_thread = 1; pa_worker = nworkers;   /* (a record of its own behind the workers', for its counts) */
  pa68_gc_thread_known(); prctl(PR_SET_TIMERSLACK, 1000UL, 0UL, 0UL, 0UL);
  const int64_t longest = LOOKS_APART * late_ns;
  int64_t wait = late_ns, next = INT64_MAX; int between = 0;   /* (the look that comes is one between two) */
  for (;;) {
    /* (membarrier refused: nothing more to do.  It does not end: the end of a thread gives its storage back to the allocator,
       which may be in its mode for one thread) */
    if (atomic_load(&loops_watched) < 0) { pause(); continue; }
    int64_t ns = between ? next : wait; struct timespec ts = { ns / 1000000000, ns % 1000000000 }; nanosleep(&ts, NULL);
    int found = look_at_loops(&next);
    if (found & LOOK_DONE) wait = late_ns; else if (!between) wait = wait < longest / 2 ? 2 * wait : longest;
    between = !between && next < wait;
    if (found || mem_now() - loops_seen < longest) continue;
    PA_OFFER_AT(AT_SLEEPY);
    atomic_store(&loops_asleep, 1);
    if (!all_order()) { atomic_store(&loops_watched, -1); continue; }
    found = look_at_loops(&next);   /* once more, now that an offer would wake it */
    PA_OFFER_AT(AT_ASLEEP);
    if (!found || !atomic_exchange(&loops_asleep, 0)) while (sem_wait(&loops_wake) != 0) ;   /* (the flag taken by an offer: its call has come or comes) */
    wait = late_ns; between = 0; loops_seen = mem_now();
  }
  return NULL;
}
static int watch_loops(void) {   /* by the first worker that has something to offer, and by the main thread behind alone_again; 0: nothing is offered */
  lock();
  int there = atomic_load(&loops_watched);
  if (there == 0 || there == 2) many_threads();
  if (there == 2) atomic_compare_exchange_strong(&loops_watched, &there, 1);
  else if (there == 0) {
    atomic_store(&loops_watched, 1);
    /* a signal is the program's and comes to its threads: the taker holds all of them back.  With the program's one thread
       holding one back, to wait for it, the taker's would be the one it comes to.  Those of faults too, which a program may wait
       for as for any other.  The taker has none of its own that a handler would have to mend: it runs nothing of the program, and reads
       and writes the pool's tables, the records of tasks and of loops, and its small stack.  A device that is simulated takes pages of
       VEC storage alone away, which it never looks into */
    sigset_t all, own; sigfillset(&all); pthread_sigmask(SIG_SETMASK, &all, &own);
    pthread_attr_t attr; pthread_attr_init(&attr); pthread_attr_setstacksize(&attr, (size_t)256 << 10);
    pthread_t th; if (pthread_create(&th, &attr, loops_main, NULL) == 0) { pthread_detach(th); own_threads++; } else atomic_store(&loops_watched, -1);
    pthread_attr_destroy(&attr); pthread_sigmask(SIG_SETMASK, &own, NULL);
  }
  unlock();
  return atomic_load(&loops_watched) > 0;
}

/* ---- futures ---- */
pa_fut *pa_x_async(void (*run)(pa_fut *), pa_frame *env, void *args, int64_t scope, int64_t node) {
  KEEP_ERRNO;
  pa_task *t = new_task(0, run, env, args, scope, node);
  t->path = path_of_future(node);
  if (nworkers > 1) spawn(t);   /* an idle worker may run it before it is awaited */
  return t;
}
static int in_dynamic_chain(const pa_task *f) {   /* f is being run by this worker, below the current task */
  for (const pa_task *t = pa_cur_task; t; t = below_of(t)) { walk_step(); if (t == f) return 1; }
  return 0;
}
static int cycle_through_me(pa_task *f) {   /* under mu: the worker running f waits, through sleeping workers, on a task this worker runs */
  pa_task *x = f;
  for (int steps = 0; steps <= nworkers; steps++) {
    int64_t w = __atomic_load_n(&x->worker, __ATOMIC_ACQUIRE); if (w < 0) return 0;
    if (w == pa_worker) return 1;
    x = waits_on[w]; if (!x) return 0;
  }
  return 0;
}
void pa_x_await(pa_fut *f, int64_t node) {
  /* (X227) a future nobody gave a computation (a null pointer: SKIP, a generator, the zero pattern of storage) is completed
     with an undefined value of its mode (Foundation 2.13.6), which is detected here, as the call of an undefined routine
     is: the failure at once, no wait (X154 had the reader take the zero pattern) */
  if (!f) pa_fail("undefined value", node, "awaiting an undefined future");
  room_check();   /* (X203b) the future may run in place on this stack */
  for (;;) {
    cancellation_point();   /* the awaiting task may have been cancelled while it waited: what it awaits is of no use to it */
    int32_t st = atomic_load_explicit((_Atomic int32_t *)&f->state, memory_order_acquire);
    if (st == PA_FUT_VALUE) return;
    if (st == PA_FUT_FAILED) raise_failure(with_note(f->failure, node));
    if (st == PA_FUT_PENDING) {
      int32_t expect = PA_FUT_PENDING;
      if (atomic_compare_exchange_strong((_Atomic int32_t *)&f->state, &expect, PA_FUT_RUNNING)) {
        f->flags |= PA_TASK_INPLACE;   /* (X160) its run is given up if this task is to stop while it runs */
        pa_queue *q = &fqueues[pa_worker];   /* its entry goes, if it is among the newest here (the future was created by this task a moment ago: the usual case); elsewhere it stays until the queue is swept */
        if (nworkers > 1 && atomic_load(&q->count) > 0) {
          pthread_mutex_lock(&q->mu);
          for (int64_t i = q->bottom - 1, k = 0; i >= q->top && k < 4; i--, k++) if (q->buf[i] == f) { queue_remove(q, i); break; }
          pthread_mutex_unlock(&q->mu);
        }
        run_task(f);
      }
      continue;
    }
    if (in_dynamic_chain(f)) pa_fail("deadlock", node, "a future awaits itself");
    /* another worker runs it: meanwhile the tasks it needs, if it lies below the awaiting task (find_for); with none, asleep until it ends */
    pa_task *me = cur();
    const pa_task *root = descends_from(f, me) ? f : NULL;
    pa_task *t = find_for(NULL, root);
    if (!t) t = sleep_at(me, NULL, f, root, node);
    if (t) run_popped(t); else cb_serve_at_wait();   /* (X215d) the user task waits: requests of callbacks are served */
  }
}

/* ======== Report parallel clauses (RR 3.3, 10.2.4; spec 4.2, 4.3), R1 ========
   The constituents of a PAR clause are fibers of the main thread: each has a machine stack and a data stack region of
   its own, and the running one's state is the thread's (PA_TLS).  Switching is cooperative, at the blocking points
   only: a DOWN that would halt, the end of a constituent, the start of a clause.  Constituents are tried in index
   order, each running until it halts or ends, as the reference interpreter does, so the three engines agree on the
   outcome of racing constituents.  An UP makes the fibers halted on its semaphore runnable again; when no fiber can
   run the program fails with class deadlock, naming the halted DOWNs (4.3).  A jump out of a constituent
   (pa_x_jump) terminates the fibers the jump leaves and resumes the fiber owning the target frame. */
#include <sys/mman.h>
enum { FB_RUNNABLE = 0, FB_BLOCKED = 1, FB_WAITING = 2, FB_DONE = 3, FB_CALLING = 4, FB_LEAVING = 5, FB_GONE = 6 };   /* (F6b-2) FB_CALLING: inside a call of a C function that may wait, on a helper thread.  (X297) FB_LEAVING: it waits for
   those that it leaves (leave); FB_GONE: in the child of a fork, inside such a call: the thread is the parent's */
typedef struct pa_par pa_par;
typedef struct pa_fiber {
  void *sp;                              /* the saved stack pointer; the callee-saved registers lie above it */
  char *stack; size_t stack_size;        /* the machine stack, NULL for the root fiber (the thread's own), (X210) or its own where a main stack is in force */
  char *ds_base, *ds_top, *ds_limit;     /* its data stack region, as saved when suspended */
  void *frame_top;                       /* its collector chain when suspended */
  char *path;                            /* its logical task path */
  _Atomic int state; int index;          /* (a helper thread writes the state of a constituent that calls, under mu) */
  pa_int *sema; int64_t sema_node;       /* halted: the semaphore's cell and the position of the DOWN */
  pa_par *clause;                        /* the clause it is a constituent of, NULL for the root */
  pa_par *waiting;                       /* the clause it is waiting for, while it has one running */
  void (*routine)(pa_frame *); pa_frame *link;
  struct pa_fiber *next;                 /* every live fiber, in creation order */
  pa_group *open;                        /* the groups it has begun and not joined, as saved when suspended */
  struct pa_watched_frame *watched; int nwatched, watched_cap;   /* (X123, X132) the watched frames on its stack */
  pa_cb_bound *cb_bound;                 /* (X215) the boundaries of the callbacks it is inside, as saved when suspended */
  int served;                            /* (X215d) a fiber that runs a callback a thread the runtime does not know asked for */
  int32_t cb_pend; cb_outcome cb_wait;   /* (X215d) its outcome that waits for a call's return (the fibers of the main thread take turns) */
  /* (X297) its tree, and what leaves it (below, "who runs" and "what is waited for") */
  struct pa_fiber *top;                  /* the user task, or the served callback, that it is or stands below */
  struct pa_fiber *interrupted;          /* of a top: the fiber that a poll has switched away from: until it runs again no other of the tree does */
  struct pa_helper *home;                /* come home from this helper for a callback that has not begun yet */
  int left, cut;                         /* a jump or an end has left it: it runs no PA/68 code any more; cut: it has still to come out of what it is in (1; 2: it gives its groups up) */
  struct pa_fiber *leaver;               /* who waits for that */
  int leaves;                            /* it waits so itself, for those it leaves: its text does not go on when it runs again (resumed) */
  pa_cb_record *rec;                     /* of a top: the trampoline that was called, whose witness is asked again where the callback goes on */
  int process;                           /* which process made it: a fork's child has its parent's fibers, whose threads it has not */
  int64_t turn;                          /* a number that grows: when it was made, or ran last */
  int64_t born;                          /* (X242) its place in the order of creation (the root 0) */
  int begun;                             /* (X297) of a served callback: its routine has been asked for (cb_fiber_run) */
  struct pa_fiber *asker;                /* (X297) of a served callback: the fiber that a jump to fin has left whose function called it (ask_here), NULL a thread's */
  int asked;                             /* (X297) of such a fiber: 1 it waits for that callback, 2 the routine has run, 3 it has not */
  pa_cb_bound *asks;                     /* (X297) and the boundary of the adapter that asks */
  int64_t origin;                        /* (X241c) its origin of the transput, as saved when suspended */
  int64_t served_age;                    /* (X271) the scope of the names C gave the callback it runs for such a thread */
} pa_fiber;
struct pa_par { int64_t n, done, node; pa_fiber *parent; pa_fiber **children; };

/* a constituent's stack: fiber_mapping (X210), lazily committed, its guard at its bottom */
#define FIBER_DS ((size_t)256 << 20)
static pa_fiber root_fiber = { .state = FB_RUNNABLE, .path = "main", .top = &root_fiber };
static int process_now = 0;              /* (X297) one more in every child of a fork */
static int fibers_gone = 0;              /* (X297) this is the child of a fork, and fibers of it are in functions of its parent's */
static pa_fiber *cur_fiber = &root_fiber, *all_fibers = &root_fiber;
/* (X242) the revocation by a jump to fin or a stop that revokes (pa68_fin of rt/prelude/modules.a68 tells it by the holes
   revoked and revoking).  The jump has terminated the elaboration of the whole particular program (fin is a label of the
   standard environment, D70; RR 5.4.4.2, 2.1.4.3.e), and the postludes pending are elaborated where it stood, by the task
   that jumped.  While they run every environ of the particular program has ended but those of the modules not yet revoked
   (the frames their postludes are over: kept) and those made since (newer than revoke_age): so the witness of a kept
   routine (pa_x_event_lives) and a jump of the user task (pa_x_jump_at) judge, and of the constituents of parallel
   clauses only the revoking one and those made since run (pick, deadlock).  Nothing is given back: a module on the stack
   has its frame among the program's (in another constituent's fiber, perhaps), and a name it holds is still read.
   A jump to fin inside a postlude begins it anew where it stands (the review's F4): it terminates what it is in, so the
   age, the revoker, the fibers that run and the kept frames are taken there again, and what the first revocation made
   has ended.  Every call of a kept routine made before a revocation begins is forgotten there (the review's F2: its
   environ has ended with the particular program).  Nothing else resets it: a program revokes at its end, and in a
   session no access clause invokes (E-MOD-15), so a revocation comes only behind the end of the standard input, behind
   which nothing of the session runs */
static int revoking = 0; static int64_t revoke_age = 0, fibers_born = 0; static pa_fiber *revoker = NULL;
typedef struct { void *frame; const void *postlude; int64_t age; } kept_module;   /* (X297) postlude: its code, by which a routine's text finds its module (text_lives) */
static kept_module *revoke_kept = NULL; static int64_t revoke_count = 0, revoke_cap = 0;
static int revoke_spares(const void *frame, int64_t age) {   /* an environ of that frame and age lives on through a revocation */
  if (!revoking || age > revoke_age) return 1;
  for (int64_t k = 0; k < revoke_count; k++) if (revoke_kept[k].frame == frame) return 1;
  return 0;
}
static int nkept;   /* (the calls of kept routines, below) */
static void all_left(void);   /* (X297) below: what was under way before a revocation */
static int cb_ever = 0;       /* (X297) the one word that the paths of a program without callbacks test: a durable trampoline has been made, a thread that the runtime does not know has been served, or a revocation goes on */
/* (X297) main thread's stores into a fiber's state: who reads it are the main thread, and a helper's own critical section orders what it has written */
#define FB_SET(f, st) atomic_store_explicit(&(f)->state, (st), memory_order_release)
static void revocation_begins(void) { revoking = 1; cb_ever = 1; revoke_age = pa_env_counter; revoker = cur_fiber; all_left(); }
void pa_x_revoked(pa_int k) {   /* the hole revoked: only the first k modules not yet revoked stay kept (the revocation begins, once a run, where it has not) */
  if (!revoking) revocation_begins();
  if (k >= 0 && k < revoke_count) revoke_count = k;
}
void pa_x_revoking(pa_proc p, pa_int k) {   /* the hole revoking: the frame the postlude p is over is kept as the kth */
  if (k == 1 || !revoking) {   /* the first of a pa68_fin: the revocation begins, also anew inside one */
    revoke_count = 0; nkept = 0; revocation_begins();
  }
  if (k < 1) return;
  if (k > revoke_cap) {
    int64_t cap = 2 * k + 4; kept_module *m = (kept_module *)realloc(revoke_kept, (size_t)cap * sizeof *m);
    if (!m) { pa_write_cstr(2, "pa68: error F-resource-exhaustion: out of memory\n"); pa68_sys_exit(71); }
    revoke_kept = m; revoke_cap = cap;
  }
  revoke_kept[k - 1] = (kept_module){ (void *)p.env, (const void *)p.fn, p.env ? p.env->env : 0 }; revoke_count = k;
}
static uintptr_t fiber_top_of(uintptr_t sp, uintptr_t *low) {   /* (X203b) the top of the fiber's stack sp lies in (and its low end), 0 none */
  for (const pa_fiber *f = all_fibers; f; f = f->next)
    if (f->stack != NULL && sp >= (uintptr_t)f->stack && sp < (uintptr_t)f->stack + f->stack_size) { if (low) *low = (uintptr_t)f->stack; return (uintptr_t)f->stack + f->stack_size; }
  return 0;
}
static int fiber_stack_end(uintptr_t at, uintptr_t sp) {   /* (read in a signal handler: in the thread that runs the constituents, or in a helper thread, which is on the stack of a constituent that calls, F6b-2; X203: the fiber whose stack holds sp, guard included) */
  const pa_fiber *f = cur_fiber;
  if (f->stack != NULL && sp >= (uintptr_t)f->stack && sp < (uintptr_t)f->stack + f->stack_size) return at >= (uintptr_t)f->stack && at < (uintptr_t)f->stack + STACK_GUARD;
  for (f = all_fibers; f; f = f->next)
    if (f->stack != NULL && sp >= (uintptr_t)f->stack && sp < (uintptr_t)f->stack + f->stack_size) return at >= (uintptr_t)f->stack && at < (uintptr_t)f->stack + STACK_GUARD;
  return -1;
}
static pa_fiber *reap_list = NULL;             /* fibers that ended: their stacks are unmapped once nothing runs on them */
/* (X123, D74) whether a frame lies in the live part of a stack of the main thread: of a live fiber from its saved stack
   pointer on (the running one's from the caller's frame on), or of the thread's own stack above its live stack pointer
   (nothing else that is mapped lies above the thread's stack).  A frame of a fiber that has ended is not read: its stack
   is no live fiber's and lies below the thread's own.  Event routines are called on the main thread only (transput inside
   a task is E-EFF-2). */
static int frame_lives_at(uintptr_t at, uintptr_t here) {
  for (const pa_fiber *f = all_fibers; f; f = f->next) {
    if (f->stack == NULL) continue;
    if (at >= (uintptr_t)f->stack && at < (uintptr_t)f->stack + f->stack_size) return at >= (f == cur_fiber ? here : (uintptr_t)f->sp);
  }
  return root_fiber.stack != NULL ? 0 : at >= (cur_fiber == &root_fiber ? here : (uintptr_t)root_fiber.sp);   /* (X210: the user task's own stack is the loop's) */
}
/* (X123) the frames on a stack that event routines were set over, while they run: an entry is made by the witness and goes
   where the frame ends: where a routine that is the home of a routine text returns (pa_x_frame_ends, which compiled code
   calls while anything is watched), where a jump arrives at a frame above it on its stack (pa_x_frames_left), where an
   input of a session ends (pa_x_watch_reset), where a fiber ends.  A stale frame is not told by its bytes: the calls
   behind it may occupy its place on the stack without writing the word of its age.
   (X132) Every stack has the entries of its frames (the fiber's record, the root's for the thread's own stack), ordered by
   the frames' places, the highest (the oldest frame) first: a frame is found by halving after a look at the last entry,
   which in the common case is the frame watched or ended (frames end in the order of the stack; a recursion watches its
   levels in that order), so a recursion that begins a format at every level costs no scan of the levels above it.  A
   frame has one entry, with the age of its newest activation (an older one at the same place has ended).  Frames are
   watched on the main thread only (transput and event routines are not in tasks, E-EFF-2): a worker's returns and
   jumps leave the registry alone */
typedef struct pa_watched_frame { uintptr_t frame; int64_t age; } pa_watched_frame;
static int nwatched = 0;   /* the entries of every stack */
volatile int32_t pa_watching = 0;
static pa_fiber *stack_of(uintptr_t at) {   /* the fiber whose stack holds a place, the root for the thread's own */
  for (pa_fiber *f = all_fibers; f; f = f->next)
    if (f->stack != NULL && at >= (uintptr_t)f->stack && at < (uintptr_t)f->stack + f->stack_size) return f;
  return &root_fiber;
}
static int watch_place(const pa_fiber *s, uintptr_t at) {   /* the first entry of s whose frame is not above at (nwatched: none) */
  int n = s->nwatched;
  if (n == 0 || s->watched[n - 1].frame > at) return n;
  if (s->watched[n - 1].frame == at) return n - 1;
  int lo = 0, hi = n - 1;
  while (lo < hi) { int mid = lo + (hi - lo) / 2; if (s->watched[mid].frame > at) lo = mid + 1; else hi = mid; }
  return lo;
}
static void watch_frame(uintptr_t at, int64_t age) {
  pa_fiber *s = stack_of(at); int i = watch_place(s, at);
  if (i < s->nwatched && s->watched[i].frame == at) { s->watched[i].age = age; return; }
  if (s->nwatched == s->watched_cap) {
    int cap = s->watched_cap ? 2 * s->watched_cap : 16; pa_watched_frame *w = (pa_watched_frame *)malloc((size_t)cap * sizeof *w);
    if (!w) { pa_write_cstr(2, "pa68: error F-resource-exhaustion: out of memory\n"); pa68_sys_exit(71); }
    for (int k = 0; k < s->nwatched; k++) w[k] = s->watched[k];
    free(s->watched); s->watched = w; s->watched_cap = cap;
  }
  for (int k = s->nwatched; k > i; k--) s->watched[k] = s->watched[k - 1];
  s->watched[i] = (pa_watched_frame){ at, age }; s->nwatched++; pa_watching = ++nwatched;
}
static int frame_watched(uintptr_t at, int64_t age) {
  const pa_fiber *s = stack_of(at); int i = watch_place(s, at);
  return i < s->nwatched && s->watched[i].frame == at && s->watched[i].age == age;
}
static void watch_drop(pa_fiber *f) {   /* a fiber has ended: none of its frames lives */
  nwatched -= f->nwatched; f->nwatched = 0; pa_watching = nwatched;
}
void pa_x_frame_ends(void *fp) {   /* (on the stack it runs on) */
  if (pa_worker != 0) return;
  pa_fiber *s = cur_fiber; int i = watch_place(s, (uintptr_t)fp);
  if (i < s->nwatched && s->watched[i].frame == (uintptr_t)fp) {
    for (int k = i + 1; k < s->nwatched; k++) s->watched[k - 1] = s->watched[k];
    s->nwatched--; pa_watching = --nwatched;
  }
}
int32_t pa_x_frames_left(void *sp, int32_t label) {   /* a jump has arrived where sp is: the frames below it on its stack were left
                                                           (sp, not the frame: the program's and the modules' frames are static) */
  if (pa_worker != 0) return label;
  pa_fiber *s = stack_of((uintptr_t)sp); int k = s->nwatched;
  while (k > 0 && s->watched[k - 1].frame < (uintptr_t)sp) k--;
  nwatched -= s->nwatched - k; s->nwatched = k; pa_watching = nwatched;
  return label;
}
void pa_x_watch_reset(void) { watch_drop(&root_fiber); }   /* an input of a session has ended: its frames on the user task's stack are gone.  (X297) No others: a callback that is halted goes on
                                                               later, and its frames are watched until its stack ends (unlink_fiber) or they do */
/* the head every frame has (X123, step a): the age of the frame 8, the bracket depth 16, the ages of the brackets from 40 */
#define FRAME_AGE(at) (*(const int64_t *)((at) + 8))
#define FRAME_DEPTH(at) (*(const int32_t *)((at) + 16))
#define FRAME_BRACKET(at, k) (*(const int64_t *)((at) + 40 + 8 * (uintptr_t)(k)))
/* the witness of the environ that holds the storage of an event routine where it is set (its environ lives then: a
   routine value cannot outlive its environ but in a file): the age of its frame (storage 0), negative for a frame on
   a stack, and the age of the innermost bracket of the frame not newer than the routine's scope (storage 1).  0 and 0
   for a routine of primal scope, for one over a frozen environment on the heap (its values were copied: it lives), and
   for one over the own environ of a frame in static storage (the program's, a module's: it lives as long as the run);
   the brackets of such a frame end, and are asked for */
__attribute__((noinline)) pa_int pa_x_event_witness(pa_proc p, int32_t storage) {
  uintptr_t at = (uintptr_t)p.env;
  if (p.scope == 0 || at == 0) return 0;
  int stack = frame_lives_at(at, (uintptr_t)__builtin_frame_address(0));
  if (!stack && pa68_gc_in_use((const void *)at)) return 0;
  int64_t age = FRAME_AGE(at);
  if (age > p.scope) return 0;
  int64_t s = age; int32_t d = FRAME_DEPTH(at);
  /* (X237) the newest bracket not newer than the scope: the copy entry over a clause of labels' age entry is older, so
     the brackets are no ascending run any more */
  for (int32_t k = 1; k <= d && k <= 1024; k++) { int64_t e = FRAME_BRACKET(at, k); if (e <= p.scope && e > s) s = e; }
  if (s == age && !stack) return 0;
  if (stack) watch_frame(at, age);
  return storage ? s : (stack ? -age : age);
}
/* whether that environ lives where the routine is called: a frame on a stack still lies in the live part of a stack,
   the frame's head holds the age taken where the routine was set (a later activation at the same place has a newer
   age: ages are unique on the thread), and the bracket is among the frame's live ones */
static int witness_there(pa_proc p, pa_int base, pa_int storage);   /* (X297) the environ that was noted is there still, whatever a revocation has ended */
__attribute__((noinline)) pa_bool pa_x_event_lives(pa_proc p, pa_int base, pa_int storage) {
  if (base == 0 && storage == 0) return 1;
  return revoke_spares((const void *)p.env, storage) && witness_there(p, base, storage);   /* (X242) where the particular program is revoked its environs have ended */
}
static int witness_there(pa_proc p, pa_int base, pa_int storage) {
  uintptr_t at = (uintptr_t)p.env;
  if (at == 0) return 0;
  int64_t age = base < 0 ? -base : base;
  if (base < 0 && (!frame_lives_at(at, (uintptr_t)__builtin_frame_address(0)) || !frame_watched(at, age))) return 0;   /* (the registry has the age:
     a frame on a stack that is watched is the activation that was; a static frame keeps its age) */
  if (storage == age) return 1;
  int32_t d = FRAME_DEPTH(at);
  if (d < 0 || d > 1024) return 0;
  for (int32_t k = 1; k <= d; k++) if (FRAME_BRACKET(at, k) == storage) return 1;
  return 0;
}
static int nfibers = 1;

extern void pa_fiber_switch(void **save_sp, void *load_sp);
extern void pa_fiber_trampoline(void);
__asm__(
  ".text\n.globl pa_fiber_switch\n.type pa_fiber_switch, @function\n"
  "pa_fiber_switch:\n"
  "        pushq %rbp\n        pushq %rbx\n        pushq %r12\n        pushq %r13\n        pushq %r14\n        pushq %r15\n"
  "        movq %rsp, (%rdi)\n"
  "        movq %rsi, %rsp\n"
  "        popq %r15\n        popq %r14\n        popq %r13\n        popq %r12\n        popq %rbx\n        popq %rbp\n"
  "        ret\n"
  ".size pa_fiber_switch, .-pa_fiber_switch\n"
  ".globl pa_fiber_trampoline\n.type pa_fiber_trampoline, @function\n"
  "pa_fiber_trampoline:\n"                 /* the first switch into a new fiber returns here with its record in r12 */
  "        movq %r12, %rdi\n"
  "        call pa_fiber_main\n"
  "        ud2\n"
  ".size pa_fiber_trampoline, .-pa_fiber_trampoline\n"
  ".section .note.GNU-stack,\"\",@progbits\n.text\n");

/* (X210, D117) the user task on a stack of its own: where a main stack is in force, the elaboration of the program (the
   body: its setjmp of stop and its entry) runs in the main thread on a mapping of that size with STACK_GUARD below it,
   which is the root fiber's stack: its end, X203b's room and the frames of event routines are a fiber stack's, the words
   of its end the user task's.  The mapping is made once and kept (a compiled session runs every input on it).  0 where
   no main stack is in force: the caller runs the body itself, on the system's stack, as before */
extern void pa_x_on_stack(void *top, void (*body)(void));
__asm__(
  ".text\n.globl pa_x_on_stack\n.type pa_x_on_stack, @function\n"
  "pa_x_on_stack:\n"                       /* rdi the top of the stack (16-byte aligned), rsi the body */
  "        .cfi_startproc\n"
  "        pushq %rbp\n        .cfi_def_cfa_offset 16\n        .cfi_offset %rbp, -16\n"
  "        movq %rsp, %rbp\n        .cfi_def_cfa_register %rbp\n"
  "        movq %rdi, %rsp\n"
  "        call *%rsi\n"
  "        movq %rbp, %rsp\n"
  "        popq %rbp\n        .cfi_def_cfa %rsp, 8\n"
  "        ret\n"
  "        .cfi_endproc\n"
  ".size pa_x_on_stack, .-pa_x_on_stack\n"
  ".section .note.GNU-stack,\"\",@progbits\n.text\n");
int pa_x_user_task(void (*body)(void)) {
  if (main_stack == 0) return 0;
  if (root_fiber.stack == NULL) {
    size_t n = main_stack + STACK_GUARD;
    void *p = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (p == MAP_FAILED || mprotect(p, STACK_GUARD, PROT_NONE) != 0) stack_refused("the main stack", main_stack);
    root_fiber.stack = (char *)p; root_fiber.stack_size = n;
  }
  pa_x_on_stack(root_fiber.stack + root_fiber.stack_size, body);
  return 1;
}
static int on_user_stack(uintptr_t sp) {
  return root_fiber.stack != NULL && sp >= (uintptr_t)root_fiber.stack && sp < (uintptr_t)root_fiber.stack + root_fiber.stack_size;
}
/* the interactive engine: the stacks of what it hosts, in KiB (0: as they are), before anything of it runs; 1 where the
   pool's workers were made before with another task stack (a host that PA/68 compiled may make them for its own
   compilation): they keep theirs */
int64_t pa_x_jit_stacks(int64_t main_kib, int64_t task_kib) {
  if (main_kib > 0 && root_fiber.stack == NULL) main_stack = stack_bytes(main_kib);
  if (task_kib > 0) {   /* (X273: under the lock, since the thread that looks at the loops may be making the workers) */
    lock(); set_task_stack(task_kib); int64_t before = atomic_load(&threads_started) && nworkers > 1; unlock();
    return before;
  }
  return 0;
}

static void *map_region(size_t n) {
  void *p = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if (p == MAP_FAILED) { pa_write_cstr(2, "pa68: error F-resource-exhaustion: no memory for a parallel constituent\n"); pa68_sys_exit(71); }
  return p;
}
static void save_context(pa_fiber *f) { f->ds_base = pa_ds_base; f->ds_top = pa_ds_top; f->ds_limit = pa_ds_limit; f->frame_top = pa_gc_frame_top; f->open = open_group; f->cb_bound = cb_bound; f->cb_pend = pa_cb_pend; f->cb_wait = cb_waiting; f->origin = pa_transput_origin; }
/* (X297) the one place where a suspended fiber gets the main thread: its tree is no more interrupted */
static int64_t turns = 0;
static __attribute__((noinline)) void has_its_turn(pa_fiber *f) { f->turn = ++turns; if (f->top->interrupted == f) f->top->interrupted = NULL; if (served_alive || revoking) cb_owe_turns(f); }
static void load_context(pa_fiber *f) { FB_SET (f, FB_RUNNABLE); if (cb_ever) has_its_turn(f); pa_ds_base = f->ds_base; pa_ds_top = f->ds_top; pa_ds_limit = f->ds_limit; pa_gc_frame_top = f->frame_top; open_group = f->open; cb_bound = f->cb_bound; pa_cb_pend = f->cb_pend; cb_waiting = f->cb_wait; pa_transput_origin = f->origin; set_path(f->path); }
static void reap(void) {   /* the stacks of ended fibers; never the one this call runs on */
  while (reap_list && reap_list != cur_fiber) {
    pa_fiber *f = reap_list; reap_list = f->next;
    if (f->stack) munmap(f->stack, f->stack_size);
    if (f->ds_base) munmap(f->ds_base, FIBER_DS);
    free(f->path); free(f->watched); free(f);
  }
}
static void unlink_fiber(pa_fiber *f) {
  pa_fiber **p = &all_fibers; while (*p && *p != f) p = &(*p)->next;
  if (*p) { *p = f->next; nfibers--; }
  watch_drop(f);   /* (X132) */
}
static void switch_to(pa_fiber *f) {   /* the running fiber suspends, f resumes (or starts) */
  pa_fiber *me = cur_fiber;
  save_context(me); cur_fiber = f; load_context(f);
  pa_fiber_switch(&me->sp, f->sp);
  reap();   /* back on this fiber: whoever ended since can go */
  resumed();
}
/* ---- (X297) who runs ----
   A tree is the user task with its constituents, at any depth, or a callback that a thread the runtime does not know asked
   for with its constituents: top names it.  may_run is the one rule for every place where the main thread looks for a
   fiber.  It is runnable; a revocation lets it run; its tree is not interrupted at another fiber; nobody has left it.
   A wait takes any such fiber (pick): a DOWN that halts, a parallel clause, the end of a constituent, a call that may
   wait and the way back into it, a jump that waits.  All of these come to the idle context, the one place where the main
   thread sleeps for its fibers.
   A poll takes a fiber of another tree, and a callback's only (taken_up), wherever below the callback it stands, the one
   that has waited longest; a join and an await do so between two sleeps.  The tree that is left there is interrupted at the
   running fiber, which may stand in the middle of a join, its units writing into its frame: no other constituent of it,
   that might jump, runs before.
   Behind the end of a callback comes the program, whatever else can run (program_next): a library whose threads call without
   a pause has a call waiting whenever one ends.  An older callback has its turn at the polls, where the new ones come in.
   A fiber that has been left (below) runs only to come out, those of its own clause first.  So does, behind a jump to fin, all that was
   under way before it: the revocation has left everything but the fiber that revokes (all_left), and a poll of a postlude takes
   those up too that stood below the user task, for a postlude may wait for their functions. */
static int descends_from_fiber(const pa_fiber *f, const pa_fiber *anc);
static int waits_for_left(const pa_fiber *by);
static int holds_cut(const pa_fiber *f) {   /* whether a constituent of a clause of f's has still to come out */
  if (f->waiting) for (const pa_fiber *g = all_fibers; g; g = g->next) if (g->cut && descends_from_fiber(g, f)) return 1;
  return 0;
}
static __attribute__((noinline)) int may_come_out(const pa_fiber *f) {
  int st = f->state;
  return f->cut && st != FB_CALLING && st != FB_DONE && st != FB_GONE && f->asked != 1 && !holds_cut(f);
}
static int may_run(const pa_fiber *f) {
  if (f->left) return may_come_out(f);
  int st = f->state;
  if (st != FB_RUNNABLE && !(st == FB_LEAVING && !waits_for_left(f))) return 0;
  const pa_fiber *at = f->top->interrupted;
  return !at || at == f;
}
/* the next fiber from start on that may run, in creation order and cyclically; NULL when every one is halted or waiting */
static pa_fiber *pick(pa_fiber *start) {
  pa_fiber *f = start ? start : all_fibers;
  for (int i = 0; i < nfibers && f; i++) { if (may_run(f)) return f; f = f->next ? f->next : all_fibers; }
  return NULL;
}
/* what a poll of the fiber at takes up: of the callbacks' fibers that may run, and of those that a jump to fin has left and that come out, the one that has not run for longest */
static pa_fiber *taken_up(const pa_fiber *at) {
  if (served_alive == 0 && !revoking) return NULL;
  pa_fiber *g = NULL;
  for (pa_fiber *f = all_fibers; f; f = f->next)
    if (f != at && ((f->left && revoking) || (f->top != &root_fiber && f->top != at->top)) && (!g || f->turn < g->turn) && may_run(f)) g = f;
  return g;
}
static pa_fiber *program_next(void) {   /* the user task, or the constituent of its that may run */
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->top == &root_fiber && may_run(f)) return f;
  return NULL;
}
static void deadlock(void) {   /* no fiber can run: the halted DOWNs, in creation order (4.3) */
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->state == FB_GONE) left_alone();   /* (X297) in the child of a fork: they wait for a function that is the parent's */
  /* (X242, D1 of X238) the user task itself halted at a DOWN outside every clause (a callback that ran meanwhile released the
     last durable callback): its DOWN in task main, as the reference engines report it and as pa_x_sema_wait does where no
     callback can come.  The root halts only outside every clause: inside one it waits for the clause */
  if (root_fiber.state == FB_BLOCKED && !root_fiber.left) { set_path(root_fiber.path); pa_fail("deadlock", root_fiber.sema_node, "the user task is halted at DOWN"); }
  char msg[4096]; msg[0] = 0; pa_append_cstr(msg, sizeof msg, "every constituent of the parallel clause is halted at DOWN (");
  int first = 1; int64_t node = 0;
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->state == FB_BLOCKED && !f->left) {   /* (X242: those a revocation lets run) */
    if (!first) pa_append_cstr(msg, sizeof msg, ", "); first = 0;
    pa_append_path(msg, sizeof msg, f->path); pa_append_cstr(msg, sizeof msg, " at "); pa_append_cstr(msg, sizeof msg, pa_pos(f->sema_node));
    if (f->clause && node == 0) { node = f->clause->node; set_path(f->clause->parent->path); }
  }
  pa_append_cstr(msg, sizeof msg, ")");
  pa_fail("deadlock", node, msg);
}
/* (F6b-2) A constituent inside a call of a C function that may wait (pa_x_block_begin ... pa_x_block_end) does not hold the
   others.  The calling fiber is handed to a helper thread (no worker of the pool: it runs the C function and the few
   instructions around it, on the fiber's own stack) and the main thread goes on with the other constituents.  The
   compiled code between the two calls touches no thread-local state and reaches no poll (the emitters see to it;
   tests/tools/waits-check.py reads it from the text).  What the lists of fibers hold is the main thread's alone: a
   helper writes a state and a counter under mu and nothing else, so a collection, which stops the main thread and not
   the helpers, reads lists that stand still.  The frames of a calling fiber are roots as a halted fiber's are. */
typedef struct pa_helper { pthread_cond_t cv; pa_fiber *job; void *sp; struct pa_helper *next; int held, process; } pa_helper;   /* (X215d) held: its fiber is home for a callback and comes back to it; (X297) process: as a fiber's */
static __thread pa_helper *my_helper = NULL;    /* in a helper thread: its record */
static pa_helper *free_helpers = NULL;          /* helpers with no call (under mu) */
uint8_t pa_vec_on = 0;   /* (X172b) a device is attached and ready (rt/c/pa68vec.h): here, in an object every program links on
                            both paths, so that the native helpers and the C text ask it without bringing in the layer */
_Atomic int32_t pa_vec_away = 0;          /* (X172d) granules of shared memory that lie on a device (the backends count them) */
void (*pa_vec_home_hook)(void) = NULL;    /* (X172d) the layer's: every granule home (set where a device's shared memory is adopted) */
void pa_x_vec_home(void) { KEEP_ERRNO; void (*h)(void) = pa_vec_home_hook; if (h) h(); }   /* asked by native code before a C function is called, where pa_vec_away is not 0 */
_Atomic int pa_calls_beside = 0;   /* calling constituents the main thread will run again (changed under mu): their functions run beside the program */
_Atomic int pa_writers = 0;        /* (X293) who may write into a variable while the program computes: the functions of those calls, which were lent it, and the
                                       durable callbacks that live and the calls of them that are not over (X296), whose routines run at any poll or wait of the main thread's.  Compiled code asks it before it
                                       lends a row to a parallel loop or to a call (X82, X83) */
static void calls_beside(int d) { pa_calls_beside += d; pa_writers += d; }
static pthread_cond_t home_cv = PTHREAD_COND_INITIALIZER;   /* a call has come home (under mu): the main thread may wait for it in the idle context */
static pa_fiber *handoff = NULL;                /* the constituent to hand over as soon as nothing runs on its stack (main thread) */
static pa_fiber idle_fiber = { .state = FB_WAITING, .path = "main", .top = &idle_fiber };   /* the main thread's place while no constituent can run and calls are out: no member of all_fibers */
static char *idle_stack = NULL; static pa_fiber *idle_from = NULL;
#define IDLE_STACK ((size_t)1 << 20)
/* read behind a switch of stacks, by a call: an address of thread-local state worked out before the switch is another thread's */
static __attribute__((noinline)) pa_helper *helper_here(void) { return my_helper; }
static void *helper_main(void *arg) {
  pa_helper *h = (pa_helper *)arg; my_helper = h; alt_stack();
  lock();
  for (;;) {
    while (!h->job) pthread_cond_wait(&h->cv, &mu);
    pa_fiber *f = h->job; unlock();
    pa_fiber_switch(&h->sp, f->sp);   /* into the constituent: pa_x_block_begin returns there, the function is called, pa_x_block_end switches back to here */
    lock();
    h->job = NULL;
    f->state = FB_RUNNABLE; if (h->held) pa_calls_beside--; else calls_beside(-1); pthread_cond_signal(&home_cv);   /* only now: nothing runs on its stack */
    if (f->top != &root_fiber || (f->left && revoking)) cb_owe_look();   /* (the second review's F2; X297: anywhere below it, and whatever a jump to fin has left) a served callback's call has come home: the next poll runs it, and a main thread asleep at a join wakes */
    if (h->held) { h->held = 0; continue; }   /* (X215d) home for a callback: this helper waits for it to come back (pa_x_cb_leave) */
    h->next = free_helpers; free_helpers = h;
  }
  return NULL;
}
static int give(pa_fiber *f) {   /* in the idle context: nothing runs on f's stack any more; 0 when no thread is to be had */
  lock();
  pa_helper *h = free_helpers;
  if (h) { free_helpers = h->next; h->job = f; pthread_cond_signal(&h->cv); unlock(); return 1; }
  unlock();
  h = (pa_helper *)calloc(1, sizeof *h); if (!h) return 0;
  forks_watched();
  pthread_cond_init(&h->cv, NULL); h->job = f; h->process = process_now;
  pthread_attr_t attr; pthread_attr_init(&attr); pthread_attr_setstacksize(&attr, (size_t)1 << 20);
  pthread_t th; int rc = pthread_create(&th, &attr, helper_main, h); pthread_attr_destroy(&attr);
  if (rc != 0) { pthread_cond_destroy(&h->cv); free(h); return 0; }
  pthread_detach(th); own_threads++;
  return 1;
}
static pa_helper *handoff_to = NULL;   /* (X215d) the helper a fiber goes back to behind a callback that came home */
static void cb_take_requests(void);   /* (X215d) below */
/* what may still come where no fiber can run: a function returns, or a thread calls (X215d, D120: while a durable trampoline lives; X296: or has called, and is not served yet) */
/* (X297) in the child of a fork: whether no thread is there but the runtime's own, so that nothing can call a trampoline, a durable one's included (the system's count
   of the threads; where it cannot be had somebody may be there).  What only a function of the parent's could lift is no deadlock: the child ends (left_alone) */
static int nobody_else(void) {
  struct stat t; if (stat("/proc/self/task", &t) != 0 || t.st_nlink < 3) return 0;
  return (int64_t)t.st_nlink - 2 <= 1 + atomic_load(&own_threads);
}
static int may_come(void) { return pa_calls_beside > 0 || (cb_may_come() && !(fibers_gone && nobody_else())); }
static void wait_home(void) {   /* under mu: the main thread has nothing to run.  Where functions are gone it looks again at times: the last thread that could call it may end, and that tells nobody */
  struct timespec t; if (fibers_gone) { clock_gettime(CLOCK_REALTIME, &t); t.tv_nsec += 20000000; if (t.tv_nsec >= 1000000000) { t.tv_sec++; t.tv_nsec -= 1000000000; } }
  if (!fibers_gone && !world_many) { pthread_cond_wait(&home_cv, &mu); return; }
  if (!fibers_gone) { park(&home_cv); return; }
  if (world_many) park_begin();
  pthread_cond_timedwait(&home_cv, &mu, &t);
  if (world_many) park_end();
}
/* no fiber can run and nothing may come: the first halted one runs, finds its semaphore as it was, and tells the deadlock
   (X297; schedule_from), on its own stack and inside whatever holds a failure of it: the idle context's stack is begun anew
   by whoever waits next, the failure's own end of an input perhaps */
static pa_fiber *first_halted(void) {   /* (under mu) */
  pa_fiber *f = all_fibers; while (f && !(f->state == FB_BLOCKED && !f->left)) f = f->next;
  if (!f) { unlock(); deadlock(); }
  return f;
}
static void idle_main(void) {   /* entered afresh at every to_idle, left by a switch that keeps nothing of it */
  void *scrap;
  if (handoff && handoff_to) {   /* (X215d) back to the helper it came home from: its function goes on there */
    pa_fiber *f = handoff; pa_helper *h = handoff_to; handoff = NULL; handoff_to = NULL;
    lock(); h->job = f; pthread_cond_signal(&h->cv); unlock();
  } else if (handoff) {
    pa_fiber *f = handoff; handoff = NULL;
    if (!give(f)) {   /* no thread: the call is made in place, and the others wait for it */
      lock(); calls_beside(-1); unlock();
      cur_fiber = f; load_context(f); pa_fiber_switch(&scrap, f->sp);
    }
  }
  reap();
  lock();
  pa_fiber *f;
  while (!(f = pick(idle_from))) {
    if (cb_wanted_here()) { atomic_store(&cb_due, 0); unlock(); cb_take_requests(); lock(); settle_flag(); continue; }   /* (X215d) requests of callbacks: fibers that can run (cb_due cleared under mu, then the queue read) */
    if (!may_come()) { f = first_halted(); break; }
    if (pa68_out_held) { unlock(); pa68_sys_flush_done(); lock(); continue; }   /* (X76) a function that is out may wait for what a constituent wrote since: that goes out before the thread waits */
    wait_home();
  }
  unlock();
  cur_fiber = f; load_context(f);
  pa_fiber_switch(&scrap, f->sp);
  __builtin_unreachable();
}
static void to_idle(pa_fiber *start) {   /* the running fiber leaves the main thread to the idle context, which looks for a runnable one from start on */
  pa_fiber *me = cur_fiber;
  if (!idle_stack) { idle_stack = (char *)map_region(IDLE_STACK + STACK_GUARD); mprotect(idle_stack, STACK_GUARD, PROT_NONE); }
  void **top = (void **)(idle_stack + IDLE_STACK + STACK_GUARD);
  top[-1] = (void *)pa_fiber_trampoline; top[-2] = NULL; top[-3] = NULL; top[-4] = (void *)&idle_fiber; top[-5] = NULL; top[-6] = NULL; top[-7] = NULL;
  idle_fiber.sp = (void *)(top - 7); idle_from = start;
  save_context(me); cur_fiber = &idle_fiber; load_context(&idle_fiber);
  pa_fiber_switch(&me->sp, idle_fiber.sp);
  /* here again when this fiber runs again: on the main thread, or, handed over, on its helper */
  if (!helper_here()) resumed();
}
static __attribute__((noinline)) int fiber_goes_out(pa_fiber *me) {
  KEEP_ERRNO;
  lock(); me->state = FB_CALLING; calls_beside(1); unlock();
  handoff = me;
  to_idle(me->next ? me->next : all_fibers);
  return helper_here() != NULL;
}
static int fiber_call_out(void) {   /* on the main thread, at the begin of a call that may wait */
  pa_fiber *me = cur_fiber;
  if (me == &root_fiber ? atomic_load(&cb_live) == 0 && !atomic_load(&cb_durable_made) : nfibers == 1) return 0;   /* no other constituent: the call is made in place (F6b-1); (X215d) but the
                                                                                  root's goes to a helper while a trampoline lives, and (X296) from the first durable one on, so that the main thread serves callbacks */
  return fiber_goes_out(me);
}
static __attribute__((noinline)) void fiber_comes_home(pa_helper *h) {
  if (no_main) left_alone();
  KEEP_ERRNO;   /* (the function's, from the helper to the main thread) */
  pa_fiber_switch(&h->job->sp, h->sp);
}
static int fiber_call_home(void) {   /* at the end of such a call: a helper leaves the fiber's stack, and the main thread goes on from here */
  pa_helper *h = helper_here();
  if (!h) return 0;
  fiber_comes_home(h);
  return 1;
}
/* ---- (X297) what is waited for ----
   A jump leaves the constituents below the fiber it goes on in; an input of a session that fails or stops leaves every fiber
   but the one it is told in; a jump to fin leaves the callbacks that were served before it.  leave_fiber marks one: it runs
   no PA/68 code any more.  But it may stand where nothing can be ended:
   - inside a C function, out on a helper, come home from it for a callback, or halted in one.  The function writes into what
     it was lent, and that may be a variable or a row of an activation that is left; it may hold a lock (spec 5.6, 12.6);
   - at the join of a group, or at a poll before it: the units write into its frame.
   With a call goes what other threads have asked of its trampolines (calls_left): the routines were given to that call, and
   the function may wait for these threads.
   Such a fiber is cut: it has still to come out, and does so by itself (resumed, below).  It runs again where it was
   suspended, lands at the boundary of its innermost callback, which yields its pending value, as every callback does that is
   begun meanwhile; its functions return; it gives its groups up; it is done.
   Whoever leaves waits for these as a constituent waits, in the idle context (leave): so callbacks are served, on which such a
   function may wait, and the constituents that are not left go on.  A program that fails, stops or ends waits for nothing,
   but it ends where it stands (left_in_the_middle): its frames stay until the process is gone.
   (X316) Every state that a fiber can be in when it is left, and who ends the trampolines of the calls it has made.  Its text
   ends them behind a call's return, but the text of a fiber that is left goes on behind no call but one:
   - not begun, a constituent's or a callback's: it has made none;
   - suspended in its text, by a poll, a DOWN or a clause: there is none of a call in this text, for a trampoline is made right
     before its call, behind every argument; of calls further out it is inside a callback (below);
   - at work, the running fiber that leaves others: an outcome inside a callback waits for the call's return, behind which
     the text ends the trampolines first;
   - its function is out (also in place, for want of a thread), or calls a callback that has not begun, or waits for one that runs
     apart (ask_here): cut; the function returns, an outcome waits there, and the text ends them (pa_x_cb_resume);
   - inside a callback: cut; those of a call that this callback's text has made end where it runs again (resumed_asks), those of the
     call around behind that one's return;
   - its group is not joined: cut, and as the state is in which the group was begun (cut_end);
   - its function has returned, and it has not run again: it is not cut, for nothing holds it, and never runs: left_calls_end;
   - the same, and an outcome was waiting for that return: the same;
   - it waits itself for others that it leaves: its own are ended already;
   - in the child of a fork, where its function is the parent's: as the state before the last but one.
   The record of a durable trampoline that a callback holds goes with its boundary (pa_x_cb_leave), that of a request with the
   asking thread (pa_x_cb_ask), and groups with cut_end: a fiber that is not cut has neither a boundary nor a group. */
static int comes_out(const pa_fiber *f) { return f->state == FB_CALLING || f->home || f->cb_bound || f->open; }
static void leave_fiber(pa_fiber *f, pa_fiber *by) {
  if (f->state == FB_DONE) return;
  f->left = 1; f->leaver = by;
  if (f->state == FB_LEAVING || f->cb_pend) for (pa_fiber *g = all_fibers; g; g = g->next) if (g->leaver == f) g->leaver = by;   /* (whom it waited for with its own jump, or its outcome, waits for whoever leaves it) */
  if (!f->cut && f->state != FB_GONE && comes_out(f)) f->cut = 1;
}
/* an input's end: the fiber it is told in, and whether its failure waits to be told (what the functions write that are
   inside a callback comes before it; a function that is merely out may take its time) */
static pa_fiber *ender = NULL; static int before_telling = 0;
static int waits_for_left(const pa_fiber *by) {
  for (const pa_fiber *f = all_fibers; f; f = f->next)
    if (f->cut && f->leaver == by && !(by == ender && before_telling && f->state == FB_CALLING && !f->cb_bound)) return 1;
  return 0;
}
static void schedule(void);
static const pa_cb_record *stands_on_ended(const pa_fiber *f, const pa_cb_bound *b); static __attribute__((noinline)) void text_goes_on(const pa_fiber *f, const pa_cb_bound *b);   /* (what a callback stands on) */
static void leave_waits(void) {   /* the running fiber waits for those it leaves */
  pa_fiber *me = cur_fiber;
  if (!waits_for_left(me)) return;
  FB_SET (me, FB_LEAVING); me->leaves = 1; schedule(); me->leaves = 0; FB_SET (me, FB_RUNNABLE);
}
static void calls_left(pa_fiber *by); static int calls_live(void);
static void leave(pa_fiber *target) {   /* a jump of the running fiber to a frame of target's */
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f != cur_fiber && descends_from_fiber(f, target)) {
    if (f->state == FB_GONE) left_alone();   /* (its function is the parent's of this process, and never returns here) */
    leave_fiber(f, cur_fiber);
  }
  if (cb_ever || calls_live()) calls_left(cur_fiber);
  leave_waits();
}
static int left_in_the_middle(void) { for (const pa_fiber *f = all_fibers; f; f = f->next) if (f != cur_fiber && f->state != FB_DONE && comes_out(f)) return 1; return 0; }
/* the callbacks that are left are answered with their pending values, and run no more (the adapter's frame lies on the
   asking thread's stack): each when nothing of its tree has still to come out, for what C gave the callback may be lent on */
static void answer_left(void);
/* An input of a session ends, by a failure or a stop: the next one waits for what it leaves (its frames will lie where this one's
   did).  Requests are answered without their routines from here on until then (cb_unrun_all).  Not so the last entry of the
   process, a program run on the interactive engine (pa_x_session_last, told by the host with the entry): it ends as a
   program does */
static void input_left(int telling) {
  if (!ender) {
    ender = cur_fiber; cb_unrun_all = 1;
    int between = between_inputs();   /* (below: the user task is the session's own then.  Nothing of it is left, and it does not go on before this is over) */
    if (between) root_fiber.interrupted = cur_fiber;
    for (pa_fiber *f = all_fibers; f; f = f->next) if (f != ender && !(between && f == &root_fiber)) leave_fiber(f, ender);
    answer_left();
  }
  before_telling = telling; leave_waits();
}
/* (X297) Between two inputs.  While the session reads and builds the next one, its user task is out on a helper, and the main thread runs what
   can run: a callback whose function comes home then goes on.  Its failure, its stop and the end of its stack are what they are in
   an input: the failure is told, every callback under way is left, their threads are answered.  But no input's frames are there
   to leave, and none to go back to (pa_stop_jb is an older input's, or a host's own): the fiber ends here, and the session goes
   on where it was.  input_over is the one way out behind an input's end, for both.  It is so only where the session can go on:
   its user task is out, or has come home.  Where the user task waits for a clause or is halted, a host runs the pool without an input
   (tests/native/stackend_test.c), and the outcome is that clause's: it ends at the entry the host has given */
static int between_inputs(void) {
  return session && !input_running && on_main_thread && cur_fiber != &root_fiber && (root_fiber.state == FB_CALLING || root_fiber.state == FB_RUNNABLE);
}
static void between_over(void) __attribute__((noreturn));
static void input_over(void) { if (between_inputs()) between_over(); }   /* (returns in an input: the caller jumps to its entry) */
extern void pa68_gc_report(void);
static int last_entry = 0;
void pa_x_session_last(void) { last_entry = 1; }
static const char *path_here(void) {   /* (X267) on a helper the path of the constituent whose call it makes */
  pa_helper *h = helper_here();
  if (h && h->job) return h->job->path;
  pa_task_path_sync(); return pa_task_path;
}
static void ends_here(int status) {   /* a program's end where something is left in the middle: on this stack */
  if (!left_in_the_middle()) return;
  int st = pa_x_end_output(status); pa68_gc_report(); pa68_sys_exit(st);
}
static void input_fails(pa_failure *f) {   /* the failure of an input of a session, or of the program that is the last entry */
  if (!last_entry) input_left(1);
  pa68_sys_flush(1); pa_write_cstr(2, f->text);
  if (last_entry) ends_here(f->status); else input_left(0);
  int status = f->status; free_failure(f);
  input_over(); pa_status = status;
}
/* (X121, D73: "A program whose output cannot be written because of a "disk full error" shall receive this exact error".)
   The end of a program's run: what the descriptors hold is written out, and a write of it that the system refused (a
   device without space: "No space left on device"), now or earlier where the program was not told of it, is the
   run's failure F-transput with the system's own text, where the run has not failed already; yields the status the
   run ends with.  Every end of a run comes here: the program's main (native and through C), a stop with functions
   out, the last entry of the interactive engine (a program that pa68jrun runs), the POSIX layer's exit.  Between two
   inputs of a session nothing is told: a refusal is kept for the descriptor's next write and the session's end (a
   session whose standard output cannot be written ends at its own first prompt, X111). */
extern int pa_x_vec_lost_at_end(void) __attribute__((weak));   /* the layer of devices, where a program has it: a device it computed on was lost */
int pa_x_end_output(int status) {
  int32_t code = 0; int32_t fd = pa68_sys_flush_end(&code);
  if (status != 0) return status;
  if (fd < 0) {   /* (a program that says it ended well has read nothing of a device's that was lost by then: spec/vec.md 4.4) */
    if (!pa_x_vec_lost_at_end || !pa_x_vec_lost_at_end()) return 0;
    pa_write_cstr(2, "pa68: error F-resource-exhaustion: a device on which this program computed was lost: what it has written may be wrong\n");
    return 71;
  }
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
/* at a stop (pa_stop, rt/c/pa68rt.h), before the frames above the program's entry go.  A program ends here, on this stack,
   and does not wait: the frames a function or a unit may still write into stay where they are until the process is gone */
void pa_x_before_stop(void) {
  if (cb_bound && cb_bound->task == (void *)pa_cur_task) cb_hold(cb_bound, CB_STOP, NULL, NULL, 0, NULL);   /* (X215) the run ends when the call has returned */
  cb_hold_outer(CB_STOP, NULL, NULL, 0, NULL);   /* (a constituent of a clause inside a callback) */
  if (!on_main_thread) return;
  if (session && !last_entry) { input_left(0); input_over(); } else ends_here(pa_status);
}
static void schedule_from(pa_fiber *start) {   /* the running fiber has halted, ended or started a clause, or it leaves others: run another */
  int come = may_come();   /* (read before the look: a call that comes home between the two is found by the idle context, under mu) */
  pa_fiber *f = pick(start);
  if (!f) { if (!come && cur_fiber->state == FB_BLOCKED) deadlock(); to_idle(start); return; }   /* (told in the fiber that halts; one that has ended is no place for a failure: first_halted) */
  if (f != cur_fiber) switch_to(f);
}
static void schedule(void) { schedule_from(cur_fiber->next ? cur_fiber->next : all_fibers); }
void pa_fiber_main(pa_fiber *f) {   /* a constituent's life: the routine, then the clause's bookkeeping; never returns */
  if (f == &idle_fiber) idle_main();
  if (cb_ever && f->clause) text_goes_on(f, NULL);
  f->routine(f->link);
  FB_SET (f, FB_DONE);
  pa_par *c = f->clause;
  if (c && ++c->done == c->n) { FB_SET (c->parent, FB_RUNNABLE); c->parent->waiting = NULL; }   /* (X215d: a served callback has no clause) */
  pa_fiber *after = f->next;
  unlink_fiber(f); f->next = reap_list; reap_list = f;
  if (f->served) { pa_fiber *g = program_next(); if (g) after = g; }
  schedule_from(after ? after : all_fibers);
  __builtin_unreachable();
}
static pa_fiber *new_fiber(pa_par *c, int index, void (*routine)(pa_frame *), pa_frame *link) {
  pa_fiber *f = (pa_fiber *)calloc(1, sizeof *f);
  f->clause = c; f->index = index; f->routine = routine; f->link = link; f->state = FB_RUNNABLE; f->born = ++fibers_born; f->process = process_now;
  f->top = c ? cur_fiber->top : f; f->turn = ++turns;   /* (X297: a served callback begins a tree of its own) */
  f->stack_size = fiber_mapping; f->stack = (char *)map_region(fiber_mapping); mprotect(f->stack, STACK_GUARD, PROT_NONE);   /* (a guard below it: the end of the stack is a fault, not the memory mapped next) */
  f->ds_base = (char *)map_region(FIBER_DS); f->ds_top = f->ds_base; f->ds_limit = f->ds_base + FIBER_DS;
  char seg[64]; seg[0] = 0; char head[600]; head[0] = 0;
  if (c) { pa_append_cstr(seg, sizeof seg, "["); pa_append_int(seg, sizeof seg, index); pa_append_cstr(seg, sizeof seg, "]"); pa_append_cstr(head, sizeof head, "/PAR@"); pa_append_cstr(head, sizeof head, pa_pos(c->node)); }
  const char *base = c ? cur_fiber->path : "callback";   /* (X215d) a served callback is a logical task of its own */
  size_t a = strlen(base), b = strlen(head), d = strlen(seg);
  f->path = (char *)malloc(a + b + d + 1); memcpy(f->path, base, a); memcpy(f->path + a, head, b); memcpy(f->path + a + b, seg, d + 1);
  if (a + b + d > PA_PATH_CUT + 1) f->path[PA_PATH_CUT + 1] = 0;   /* (X203b, F4) kept as the worker's path is */
  /* the initial stack: six callee-saved registers (r12 the record) and the trampoline as the return address */
  void **top = (void **)(f->stack + fiber_mapping);
  top[-1] = (void *)pa_fiber_trampoline; top[-2] = NULL; top[-3] = NULL; top[-4] = (void *)f; top[-5] = NULL; top[-6] = NULL; top[-7] = NULL;
  f->sp = (void *)(top - 7);
  /* into the list after the running fiber's predecessors: creation order */
  pa_fiber **p = &all_fibers; while (*p) p = &(*p)->next; *p = f; nfibers++;
  return f;
}
void pa_x_par(int64_t n, void (*const *routines)(pa_frame *), pa_frame *link, int64_t node) {
  pa_par *c = (pa_par *)calloc(1, sizeof *c); c->n = n; c->node = node; c->parent = cur_fiber; c->children = (pa_fiber **)calloc((size_t)n, sizeof *c->children);
  for (int64_t i = 0; i < n; i++) c->children[i] = new_fiber(c, (int)i + 1, routines[i], link);
  FB_SET (cur_fiber, FB_WAITING); cur_fiber->waiting = c;
  schedule();   /* returns once every constituent has ended */
  free(c->children); free(c);
}
void pa_x_sema_wait(pa_int *cell, int64_t node) {
  while (*cell <= 0) {
    FB_SET (cur_fiber, FB_BLOCKED); cur_fiber->sema = cell; cur_fiber->sema_node = node;
    schedule();
  }
  (*cell)--;
}
void pa_x_sema_signal(pa_int *cell) {
  (*cell)++;
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->state == FB_BLOCKED && f->sema == cell) { FB_SET (f, FB_RUNNABLE); f->sema = NULL; }
  if (cb_ever && served_alive) cb_owe_turns(cur_fiber);   /* (the second review's F2) a served callback woken behind a DOWN runs at the next poll */
}
/* the fiber whose machine stack holds frame: the root for a frame outside every fiber stack (the thread's stack, a module frame) */
static pa_fiber *owner_of(const void *frame) {
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->stack && (const char *)frame >= f->stack && (const char *)frame < f->stack + f->stack_size) return f;
  return &root_fiber;
}
/* (X297) in the child of a fork, with or without workers: no helper and no thread of a library's is here.  A constituent whose
   function is out never comes home (FB_GONE: deadlock and leave say so), one that is home for a callback cannot go back
   (pa_x_cb_leave), requests are the parent's (rt/c/pa68ffi.c drops the queue), and nobody waits for a callback (cb_answer) */
static void calls_gone(void) {
  process_now++; free_helpers = NULL; atomic_store(&own_threads, 0); atomic_store(&pa_calls_beside, 0); atomic_store(&cb_calls, 0); atomic_store(&pa_writers, (int)atomic_load(&cb_durable_live));
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->state == FB_CALLING) { f->state = FB_GONE; fibers_gone = 1; }
}
static int descends_from_fiber(const pa_fiber *f, const pa_fiber *anc) {   /* f is a constituent below anc */
  for (const pa_par *c = f->clause; c; c = c->parent->clause) if (c->parent == anc) return 1;
  return 0;
}
/* the fibers a jump to target leaves end: the constituents below it (RR 2.1.4.3, 5.4.4), when those have come out that are in
   the middle of something (leave); then target runs (the running fiber is one of those that end, or target itself) */
static void leave_to(pa_fiber *target, int inside) {   /* inside: the label lies in the text inside the target's innermost callback, not further out */
  leave(target);
  if (cb_ever && inside) text_goes_on(target, target->cb_bound);
  for (pa_fiber *f = all_fibers, *nx; f; f = nx) {
    nx = f->next;
    if (descends_from_fiber(f, target)) { unlink_fiber(f); f->state = FB_DONE; f->next = reap_list; reap_list = f; }
  }
  if (target->waiting) { free(target->waiting->children); free(target->waiting); target->waiting = NULL; }
  save_context(cur_fiber); cur_fiber = target; load_context(target);
  /* this fiber's stack stays mapped until another switch reaps it; the target's data stack top is set by the label */
}
void pa_x_jump(void *jb, void *frame, int label) {
  /* (X215, D120) a jump that would leave a callback through the C frames lands at the callback's boundary and goes on behind the
     call's return: its target is no frame of the callback (one between this point of the stack and the boundary) */
  if (cb_bound && cb_bound->task == (void *)pa_cur_task) {
    uintptr_t here = (uintptr_t)__builtin_frame_address(0);
    if (!((uintptr_t)frame >= here && (uintptr_t)frame < (uintptr_t)cb_bound)) cb_hold(cb_bound, CB_JUMP, jb, frame, label, NULL);
  }
  pa_fiber *target = owner_of(frame);
  if (cur_fiber->served && target != cur_fiber)   /* (X215d) out of a callback that a thread the runtime does not know asked for */
    pa_x_raise_text(1, "pa68: error F-scope: a jump leaves a callback that a thread the program does not know called: its target belongs to another task in task callback\n");
  if (target != cur_fiber) {
    int inside = !target->cb_bound || ((uintptr_t)frame >= (uintptr_t)target->sp && (uintptr_t)frame < (uintptr_t)target->cb_bound);
    leave_to(target, inside);
    /* (X215, D120) the target is inside a callback and the label lies outside it (a constituent of a clause inside the callback
       jumps out of it): the jump waits at the target's boundary, as one of the target's own would; the frames of the callback
       lie between the point where the target was suspended and its boundary */
    if (!inside) cb_hold(cb_bound, CB_JUMP, jb, frame, label, NULL);
  }
  else if (cb_ever && on_main_thread && pa_cur_task == NULL) text_goes_on(target, cb_bound);
  pa_longjmp(*(jmp_buf *)jb, label);
}
/* (X242, D127) the routine a failing jump stands in, named in its message: the setter of a routine a file keeps, where the
   jump is made within a call of one (the place of the setter's call: the origin of the transput there, X241c, which
   the setter takes into the routine's witness), else the routine text.  The calls of kept routines
   (the prelude brackets them: `kept call`, `kept done`) are a stack of the main thread (event routines and formats are
   called there only, E-EFF-2): an entry is a fiber's and the place of its helper's frame on that fiber's stack; it is
   the innermost call of the running fiber while that place lies above the running code.  A jump to a frame above it
   leaves the call (pa_x_jump_at drops it); a fiber that has ended matches no entry (its number of creation) */
typedef struct { int64_t setter; uintptr_t at; const pa_fiber *fiber; int64_t born; } kept_call;
static kept_call *kept_calls = NULL; static int nkept = 0, kept_cap = 0;   /* (nkept is declared before pa_x_revoking too) */
__attribute__((noinline)) void pa_x_kept_call(pa_int setter) {
  if (nkept == kept_cap) {
    int cap = kept_cap ? 2 * kept_cap : 16; kept_call *m = (kept_call *)realloc(kept_calls, (size_t)cap * sizeof *m);
    if (!m) { pa_write_cstr(2, "pa68: error F-resource-exhaustion: out of memory\n"); pa68_sys_exit(71); }
    kept_calls = m; kept_cap = cap;
  }
  kept_calls[nkept++] = (kept_call){ setter, (uintptr_t)__builtin_frame_address(0), cur_fiber, cur_fiber->born };
}
void pa_x_kept_done(void) {   /* the running fiber's innermost call has returned: the calls a jump left above it went at that jump */
  for (int i = nkept - 1; i >= 0; i--)
    if (kept_calls[i].fiber == cur_fiber && kept_calls[i].born == cur_fiber->born) { for (int k = i + 1; k < nkept; k++) kept_calls[k - 1] = kept_calls[k]; nkept--; return; }
}
static void set_at(char *msg, size_t cap, int64_t setter) { pa_append_cstr(msg, cap, "; the routine set at "); pa_append_cstr(msg, cap, pa_pos(setter)); }
/* (X269a) the hole `scope error`: the environ of a kept routine has ended, and the prelude has begun its call for this failure
   alone.  The message names where the routine was set, as a failing jump's does, where that is known */
void pa_x_kept_ended(int64_t node, const char *what) {
  char msg[4096]; msg[0] = 0; pa_append_cstr(msg, sizeof msg, what);
  if (nkept > 0 && kept_calls[nkept - 1].setter != 0) set_at(msg, sizeof msg, kept_calls[nkept - 1].setter);
  pa_fail("scope", node, msg);
}
static int kept_beside(const kept_call *e, const pa_fiber *t) {   /* the call of a fiber that lives on beside a jump that goes on in t */
  for (const pa_fiber *g = all_fibers; g; g = g->next)
    if (g == e->fiber && g->born == e->born) return g->state != FB_DONE && g != t && !descends_from_fiber(g, t);
  return 0;   /* (a fiber that has ended) */
}
/* (the review's F3) a jump of the running fiber to frame: the calls of kept routines it leaves.  The fiber it goes on in (the
   owner of the frame: the root for static storage) keeps the calls deeper than the frame, none where the frame is static
   (the program's outermost, a module's invoked once: every call of the root lies above it); every fiber below that one
   (the jumping one and the constituents the jump ends) and every fiber that has ended keeps none.  So the entries are the
   calls still running, and no more: the idiom of an event routine that jumps out to the program's clause in a loop would
   otherwise grow them by one a turn, each jump scanning them all */
static void kept_left(const void *frame) {
  pa_fiber *t = owner_of(frame);
  uintptr_t low = t == cur_fiber ? (uintptr_t)__builtin_frame_address(0) : (uintptr_t)t->sp;   /* the top of t's stack in use */
  int whole = (uintptr_t)frame < low;   /* static storage: it lies below every stack */
  int k = 0;
  for (int i = 0; i < nkept; i++) {
    const kept_call *e = &kept_calls[i];
    int stays = e->fiber == t && e->born == t->born ? !whole && e->at >= (uintptr_t)frame : kept_beside(e, t);
    if (stays) kept_calls[k++] = kept_calls[i];
  }
  nkept = k;
}
static void jump_fails(int64_t node, int64_t rnode, const char *what) {   /* F-scope at the jump, naming the routine */
  char msg[1024]; msg[0] = 0; pa_append_cstr(msg, sizeof msg, what);
  uintptr_t here = (uintptr_t)__builtin_frame_address(0); int64_t setter = 0;
  for (int i = nkept - 1; i >= 0 && setter == 0; i--)
    if (kept_calls[i].fiber == cur_fiber && kept_calls[i].born == cur_fiber->born && kept_calls[i].at > here) { setter = kept_calls[i].setter; if (setter == 0) break; }
  if (setter != 0) set_at(msg, sizeof msg, setter);
  else { pa_append_cstr(msg, sizeof msg, "; the routine at "); pa_append_cstr(msg, sizeof msg, pa_pos(rnode)); }
  pa_fail("scope", node, msg);
}
/* (X242) a jump of the program's text, with its node and the node of the routine it stands in: while the particular program
   is revoked, a jump of the user task to a label of a frame older than the revocation (not a kept module's) goes into a
   clause the jump to fin has left, which is no longer being elaborated (RR 5.4.4.2 presupposes it; X138 has the same
   for a module's prelude that is done).  (D127) Every check here comes before anything is left: pa_x_jump ends fibers,
   lands at a callback's boundary and longjmps, and the label drops watched frames, all behind; so the failure is the
   jumping fiber's, with every clause of every constituent still where it was */
void pa_x_jump_at(void *jb, void *frame, int label, int64_t node, int64_t rnode) {
  if (revoking && pa_cur_task == NULL) {
    if (!revoke_spares(frame, FRAME_AGE((uintptr_t)frame)))
      jump_fails(node, rnode, "a jump to a label of a clause that a jump to fin, or a stop that revokes, has left");
    /* (X297) a routine that a function calls which the jump to fin has left is the left constituent's: a jump out of it fails as the constituent's would (below) */
    const pa_fiber *t = owner_of(frame), *f = cur_fiber;
    while (f != t && f->clause) f = f->clause->parent;
    if (f != t && f->asker) jump_fails(node, rnode, "a jump to a label of a clause that another constituent of a parallel clause elaborates");
  }
  /* (X242) a constituent's jump to a frame that no fiber around it holds: a label of a clause that another constituent
     elaborates.  RR 5.4.4.2 gives the jump no completion in the jumping constituent: F-scope here, as a jump out of a
     callback that a thread the program does not know called has it (X215d).  A constituent of a clause in such a callback
     whose jump leaves the callback is that rule's, with its outcome (the reference engines': the callback's task, no
     position); the compiled engines went out of the callback with it (the JIT died) */
  if (pa_cur_task == NULL && cur_fiber->clause) {
    pa_fiber *t = owner_of(frame); const pa_fiber *top = cur_fiber;
    while (top->clause) top = top->clause->parent;
    if (t != cur_fiber && !descends_from_fiber(cur_fiber, t)) {
      if (top->served)
        pa_x_raise_text(1, "pa68: error F-scope: a jump leaves a callback that a thread the program does not know called: its target belongs to another task in task callback\n");
      if (top == &root_fiber) jump_fails(node, rnode, "a jump to a label of a clause that another constituent of a parallel clause elaborates");
    }
  }
  if (nkept > 0 && pa_cur_task == NULL) kept_left(frame);   /* (D127) the calls of kept routines the jump leaves */
  pa_x_jump(jb, frame, label);
}
/* (X215, D120) an outcome of a constituent of a clause that stands inside a callback (a stop, the program's failure; a jump
   is judged by its target in pa_x_jump): it waits at the boundary of the nearest fiber around that is inside a callback, as
   one of that fiber's own would: the constituents below that fiber end (those inside callbacks of their own are cut), and
   it lands at its boundary.  0 where no fiber around is inside one (on the main thread only: the fibers are its own) */
static int cb_hold_outer(int kind, void *jb, void *frame, int label, pa_failure *f) {
  if (!on_main_thread) return 0;
  pa_fiber *a = NULL;
  for (pa_par *c = cur_fiber->clause; c && !a; c = c->parent->clause)
    if (c->parent->cb_bound && c->parent->cb_bound->task == (void *)pa_cur_task) a = c->parent;
  if (!a) return 0;
  leave_to(a, 0);   /* (the outcome waits at a's boundary: no text goes on) */
  cb_hold(cb_bound, kind, jb, frame, label, f);
}
/* ---- (X215) callbacks of the foreign interface (spec/foreign_interface.md 4.4, D120; plan/x215_design.md) ----
   A routine handed to a C function is a stub of rt/c/pa68ffi.c whose slot holds a record of this file and an entry: the
   adapter the compiler wrote for the routine's signature (native: it takes the record from r10) or the bridge (through C: it
   puts the record into pa_cb_current and goes on to the adapter, a C function that cannot read r10).  The adapter asks
   pa_x_cb_enter, calls the routine with its static link and the arguments, and asks pa_x_cb_leave.

   Records.  A thread takes and gives back the records of its calls without a lock, from chunks that are registered once: the
   collector marks the routine of every record in use (a trampoline that lives keeps its routine and its environment), the
   world being stopped then.  The routine value given to the call is also the call's argument, but its place in the caller's
   frame may be another value's by the time C calls back (X129): the record is what keeps it.

   Boundaries.  pa_x_cb_enter opens one on the adapter's frame: the thread's data stack and dynamic chain, its innermost
   group, the task and the fiber.  A jump whose target is no frame of the callback, a failure of the task or of a session's
   input, a stop of an input lands at the innermost boundary of the running task (cb_hold): the state comes back to the
   boundary's, the outcome waits (the first one; D120: "the first one wins and the rest are discarded"), pa_cb_pend is
   set, and the adapter yields the record's pending value to C.  Every callback that is entered while an outcome waits
   yields its own pending value at once and runs no PA/68 code.  Behind the return of every call of a C function the
   emitted code tests pa_cb_pend and comes to pa_x_cb_resume, which takes the outcome up again from there: a jump goes on
   (it may land at the next boundary out), a failure is raised again, a stop stops.  So no C function is left in the
   middle (5.4: a foreign call is a cancellation-free region; F6b-2: a constituent is not ended while its function is out),
   the program's failure and a stop included: the reference engine cannot end a C function in the middle, and the
   engines agree.

   Threads.  A callback runs where the call was made: on the main thread (the user task, a constituent), on a worker (a
   pure routine of a task), on the thread of a device's body.  The main thread inside a call marked BLOCKING made in place
   is parked: the boundary unparks it and leave parks it again.  A helper thread that runs a constituent's call marked
   BLOCKING, and a thread the runtime does not know, come with X215d; until then such a callback ends the process with a
   diagnostic, as a call through an ended stub does (spec 5.5). */
enum { CB_FREE = 0, CB_CALL = 1, CB_DURABLE = 2, CB_ENDED = 3, CB_RELEASED = 4 };   /* (the last two: ended, kept a while: pa_x_cb_end) */
#define CB_CHUNK 256
typedef struct cb_chunk { struct cb_chunk *next; pa_cb_record recs[CB_CHUNK]; } cb_chunk;
static pthread_mutex_t cb_mu = PTHREAD_MUTEX_INITIALIZER;
static cb_chunk *_Atomic cb_chunks = NULL;           /* every chunk of records, for the collector */
static __thread pa_cb_record *cb_free_list = NULL;   /* this thread's records not in use */
extern void *pa_x_stub_take(void *record, void *entry); extern void pa_x_stub_end(void *stub); extern void *pa_x_stub_record(void *stub);
static __attribute__((noinline)) void cb_records_made(void) {   /* (X267: errno kept, apart, so that the way of an ordinary callback stays short) */
  KEEP_ERRNO;
  cb_chunk *c = (cb_chunk *)calloc(1, sizeof *c);
  if (!c) pa68_sys_exit(71);
  forks_watched();
  for (int k = CB_CHUNK - 1; k >= 0; k--) { c->recs[k].next = cb_free_list; cb_free_list = &c->recs[k]; }
  pthread_mutex_lock(&cb_mu); c->next = atomic_load(&cb_chunks); atomic_store(&cb_chunks, c); pthread_mutex_unlock(&cb_mu);
}
static pa_cb_record *cb_take(void) {
  if (!cb_free_list) cb_records_made();
  pa_cb_record *r = cb_free_list; cb_free_list = r->next; r->next = NULL;
  atomic_fetch_add(&cb_live, 1);
  return r;
}
static void cb_mark(void) {   /* (under a stopped world) the routines of the trampolines that live */
  for (cb_chunk *c = atomic_load(&cb_chunks); c; c = c->next)
    for (int k = 0; k < CB_CHUNK; k++) if (c->recs[k].state != CB_FREE) pa68_gc_mark_words(&c->recs[k].routine.env, sizeof c->recs[k].routine.env);
}
static void cb_no_stub(void) __attribute__((noreturn));
static void cb_no_stub(void) {
  /* (the second review's F11) a durable trampoline's stub is never given out again: a program that makes them without end
     meets the system's limit here, and ends as at any resource that runs out (status 71) */
  static const char text[] = "pa68: error F-resource-exhaustion: the system gives no more executable pages for the trampolines of callbacks\n";
  pa68_sys_exit_now(71, (const uint8_t *)text, sizeof text - 1);
}
/* a trampoline for the call that follows (io_callback): the routine, the adapter of its signature (or through the bridge), the
   pending value as C has it (D120; size bytes, at most sixteen: a scalar's) */
void *pa_x_cb_for_call(const pa_proc *routine, void *adapter, int32_t bridged, const void *pending, int64_t size) {
  pa_cb_record *r = cb_take();
  r->routine = *routine; r->adapter = adapter; memset(r->pending, 0, sizeof r->pending);
  if (pending && size > 0) memcpy(r->pending, pending, (size_t)(size < (int64_t)sizeof r->pending ? size : (int64_t)sizeof r->pending));
  __atomic_store_n(&r->state, CB_CALL, __ATOMIC_RELEASE);
  r->owner_worker = on_main_thread ? -1 : pa_worker; r->owner_fiber = on_main_thread ? (void *)cur_fiber : NULL; r->owner_task = (void *)pa_cur_task;
  r->wbase = (int64_t)(intptr_t)cb_bound;   /* (X297) the callback that the call is made in (call_left) */
  r->stub = pa_x_stub_take(r, bridged ? (void *)pa_cb_bridge : adapter);
  if (!r->stub) cb_no_stub();
  return r->stub;
}
/* behind the call's return, or at release callback: the stub ends (a later call through it is the diagnostic of rt/c/pa68ffi.c).
   The record keeps its routine (the collector marks it) until CB_RETIRED others of this thread have ended after it, the
   length of the stubs' quarantine: a call that read the record from its stub before the stub ended (a task's pure C
   function calling a durable trampoline that the program releases meanwhile) runs the routine it called, never another
   trampoline's.  Then it goes back */
#define CB_RETIRED 1024
static __thread pa_cb_record **cb_retired = NULL; static __thread int64_t cb_retired_head = 0, cb_retired_count = 0, cb_retired_cap = 0;
static __attribute__((noinline)) int cb_retired_grown(void) {   /* (X267: errno kept, apart) */
  KEEP_ERRNO;
  int64_t cap = cb_retired_cap ? 2 * cb_retired_cap : CB_RETIRED + 1;
  pa_cb_record **ring = malloc((size_t)cap * sizeof *ring);
  if (!ring) return 0;
  for (int64_t k = 0; k < cb_retired_count; k++) ring[k] = cb_retired[(cb_retired_head + k) % cb_retired_cap];
  free(cb_retired); cb_retired = ring; cb_retired_cap = cap; cb_retired_head = 0;
  return 1;
}
static int cb_retired_push(pa_cb_record *r) {   /* (a ring that grows: a held record waits behind the others again) */
  if (cb_retired_count == cb_retired_cap && !cb_retired_grown()) return 0;
  cb_retired[(cb_retired_head + cb_retired_count) % cb_retired_cap] = r; cb_retired_count++;
  return 1;
}
extern void pa_x_stub_retire(void *stub);
void pa_x_cb_end(void *stub) {
  pa_cb_record *r = (pa_cb_record *)pa_x_stub_record(stub);
  int32_t st = r ? __atomic_load_n(&r->state, __ATOMIC_ACQUIRE) : CB_FREE;
  if (st == CB_DURABLE) pa_x_stub_retire(stub); else pa_x_stub_end(stub);   /* (the second review's F11) a durable one's stub for good */
  if (!r) return;
  __atomic_store_n(&r->state, st == CB_DURABLE ? CB_RELEASED : CB_ENDED, __ATOMIC_RELEASE); r->stub = NULL;
  atomic_fetch_sub(&cb_live, 1);   /* (X215d) trampolines that live, for the user task's calls marked BLOCKING */
  if (!cb_retired_push(r)) return;   /* (the record is lost, never taken again: never a wrong reuse) */
  if (cb_retired_count > CB_RETIRED) {
    pa_cb_record *o = cb_retired[cb_retired_head]; cb_retired_head = (cb_retired_head + 1) % cb_retired_cap; cb_retired_count--;
    if (__atomic_load_n(&o->holds, __ATOMIC_ACQUIRE) > 0) { (void)cb_retired_push(o); return; }   /* (the second review's F3) a request holds it: it waits for a later end */
    __atomic_store_n(&o->state, CB_FREE, __ATOMIC_RELEASE); memset(&o->routine, 0, sizeof o->routine);
    o->next = cb_free_list; cb_free_list = o;
  }
}
static __attribute__((noreturn)) void cb_unknown_thread(int helper) {
  static const char a[] = "pa68: error F-implementation: a C function called a callback on the helper thread of a call marked BLOCKING (not yet: X215d)\n";
  static const char b[] = "pa68: error F-implementation: a C function called a callback on a thread the runtime does not know (not yet: X215d)\n";
  if (helper) pa68_sys_exit_now(70, (const uint8_t *)a, sizeof a - 1);
  pa68_sys_exit_now(70, (const uint8_t *)b, sizeof b - 1);
}
static pa_helper *helper_here(void);
/* (the first review's F4) a routine given to a C call runs on the logical task that made the call alone (spec 4.4): a call of
   its trampoline from another thread, fiber or task the runtime knows ends the process, as a call after the call's return
   does; it never runs the routine elsewhere */
extern int64_t pa_x_ffi_wrong_task(int64_t unused) __attribute__((noreturn));   /* (rt/c/pa68ffi.c: the reference engine says it too) */
static __attribute__((noreturn)) void cb_wrong_task(void) { pa_x_ffi_wrong_task(0); }
static int32_t cb_enter_here(pa_cb_record *rec, pa_cb_bound *b);
static int has_returned(const pa_cb_record *r); extern void pa_x_stub_expired(void) __attribute__((noreturn));   /* (X316) below: the call that a trampoline was made for is over */
static int text_lives(const pa_cb_record *r); static int environ_lives(const pa_cb_record *r); static int left_by_fin(const pa_fiber *f);   /* (X297) whose text C calls, below */
static __attribute__((noinline)) void cb_come_home(pa_helper *h);
int32_t pa_x_cb_enter(pa_cb_record *rec, pa_cb_bound *b) {
  b->pushed = 0; b->unparked = 0; b->doom = 0; b->held = 0; b->rec = rec; b->helper = NULL;
  b->c_call = pa_c_call; pa_c_call = 0;   /* (X267) no C function runs in the thread while the routine does */
  if (!on_main_thread && pa_worker == 0 && !pa_device_thread) {
    pa_helper *h = helper_here();
    if (!h) { if (no_main) left_alone(); atomic_fetch_add(&pa_writers, 1); atomic_fetch_add(&cb_calls, 1); __atomic_fetch_add(&rec->holds, 1, __ATOMIC_ACQ_REL); return 2; }   /* (X215d) a thread the runtime does not know: the main thread runs the call (the adapter's inner part; pa_x_cb_ask, the record held) */
    if (no_main) left_alone();
    b->helper = h; cb_come_home(h);   /* (X215d) the helper of a constituent's call marked BLOCKING: the fiber comes home, and this returns on the main thread */
    cur_fiber->home = NULL; cut_mark();
  }
  return cb_enter_here(rec, b);
}
static __attribute__((noinline)) int32_t cb_enter_here(pa_cb_record *rec, pa_cb_bound *b) {   /* (on the thread that runs the callback: read afresh behind a switch) */
  if (__atomic_load_n(&rec->state, __ATOMIC_ACQUIRE) == CB_CALL   /* (F4: the helper's fiber has come home here; a thread the runtime does not know is served apart) */
      && (rec->owner_task != (void *)pa_cur_task || rec->owner_worker != (on_main_thread ? -1 : pa_worker) || rec->owner_fiber != (on_main_thread ? (void *)cur_fiber : NULL))) {
    if (on_main_thread && has_returned(rec)) pa_x_stub_expired();
    cb_wrong_task();
  }
  if (revoking && on_main_thread && pa_cur_task == NULL) {   /* (X297: whose text C calls) */
    if (!text_lives(rec)) return 1;
    if (left_by_fin(cur_fiber)) { cur_fiber->asks = b; return 2; }
  }
  if (pa_cb_pend) return 1;   /* an outcome waits for the return of a call this callback is inside: the pending value, no PA/68 code */
  if (b->helper && __atomic_load_n(&rec->state, __ATOMIC_ACQUIRE) == CB_CALL && stands_on_ended(cur_fiber, (const pa_cb_bound *)(intptr_t)rec->wbase)) return 1;   /* (X297: what a callback stands on) */
  if (on_main_thread && parked_for_call) { parked_for_call = 0; lock(); park_end(); unlock(); b->unparked = 1; }   /* (the main thread's call marked BLOCKING, in place) */
  b->prev = cb_bound; b->ds_top = pa_ds_top; b->frame_top = pa_gc_frame_top; b->group = open_group; b->task = pa_cur_task; b->fiber = on_main_thread ? (void *)cur_fiber : NULL;
  b->age = ++pa_env_counter;   /* a fresh environ: the names C gives the callback have its scope */
  cb_bound = b; b->pushed = 1;
  if (on_main_thread) cur_fiber->cb_bound = b;   /* (the first review's F2) the fiber's record is right at every moment, not only behind a switch */
  if (pa_cur_task) __atomic_fetch_or(&pa_cur_task->flags, PA_TASK_INCALL, __ATOMIC_RELEASE);   /* (F5) stops says no while the call is out */
  int32_t st = __atomic_load_n(&rec->state, __ATOMIC_ACQUIRE);
  if (st == CB_DURABLE || st == CB_RELEASED) {   /* (X215c) a durable trampoline (one released while this call was on its way): its routine's environ, and who calls */
    if (on_main_thread) { __atomic_fetch_add(&rec->holds, 1, __ATOMIC_ACQ_REL); b->held = 1; }   /* (X297) it is read while the callback is under way (stands_on_ended), also when it has been released long ago */
    if (!environ_lives(rec)) b->doom = 1;
    else if (!rec->pure && pa_cur_task) b->doom = 2;   /* a task runs pure routines only (a pure C function called it back) */
  }
  return 0;
}
/* (X215c) a durable trampoline (callback, NEST PA68): a record that lives until release callback ends it, with the witness of
   its routine's environ (D74's rule: a call after the environ has ended is F-scope at the call) */
void *pa_x_cb_durable(const pa_proc *routine, void *adapter, int32_t flags, const void *pending, int64_t size, int64_t node) {
  KEEP_ERRNO;
  pa_cb_record *r = cb_take(); atomic_store(&cb_durable_made, 1); __atomic_store_n(&cb_ever, 1, __ATOMIC_RELAXED);
  r->routine = *routine; r->adapter = adapter; memset(r->pending, 0, sizeof r->pending);
  if (pending && size > 0) memcpy(r->pending, pending, (size_t)(size < (int64_t)sizeof r->pending ? size : (int64_t)sizeof r->pending));
  r->wbase = pa_x_event_witness(*routine, 0); r->wstore = pa_x_event_witness(*routine, 1); r->node = node; r->pure = (flags & 4) != 0;
  __atomic_store_n(&r->state, CB_DURABLE, __ATOMIC_RELEASE); atomic_fetch_add(&cb_durable_live, 1); atomic_fetch_add(&pa_writers, 1);
  r->stub = pa_x_stub_take(r, (flags & 1) ? (void *)pa_cb_bridge : adapter);
  if (!r->stub) cb_no_stub();
  return r->stub;
}
extern int32_t pa_x_stub_owned(const void *p);
void pa_x_cb_release(uint64_t stub, int64_t node) {
  KEEP_ERRNO;
  pa_cb_record *r = pa_x_stub_owned((const void *)(uintptr_t)stub) ? (pa_cb_record *)pa_x_stub_record((void *)(uintptr_t)stub) : NULL;
  if (!r || __atomic_load_n(&r->state, __ATOMIC_ACQUIRE) != CB_DURABLE || r->stub != (void *)(uintptr_t)stub)
    pa_fail("implementation", node, "release callback is given no durable callback that lives (released already, made by no callback, or the trampoline of a call)");
  atomic_fetch_sub(&cb_durable_live, 1); atomic_fetch_sub(&pa_writers, 1);
  pa_x_cb_end((void *)(uintptr_t)stub);
}
/* (X215d) requests of callbacks from threads the runtime does not know (spec/foreign_interface.md 4.5, D120): such a thread
   runs no PA/68 code; it queues a request (rt/c/pa68ffi.c) and waits, and the main thread runs it as a fresh fiber, a logical
   task of its own (path "callback"), at a poll or a wait of the user task (a constituent's too: pa_cur_task is NULL there),
   in the idle context, at a join or an await it sleeps at, while the root's call marked BLOCKING is out on a helper (made
   so while a trampoline lives).  Not while a task runs on it for a join, not between two inputs of a session.  The fiber
   runs until it ends or halts, as a constituent does; its end answers the request.  A failure there is the program's (8.8:
   nothing awaits that task); a jump out of it is F-scope (pa_x_jump) */
extern void *pa_x_cb_request_take(void); extern void *pa_x_cb_request_arg(void *req, void (*run)(void *)); extern void pa_x_cb_request_run(void *req); extern void pa_x_cb_request_answer(void *req);
static void cb_owe_look(void) {   /* under mu: a look at the callbacks is owed (there is a request, or a fiber that a poll takes up), and a main thread that sleeps, in the idle context or at a join, wakes */
  /* The rule (the second review's question about settle_flag): both sides under mu.  Here cb_due and the flag are stored
     under mu; settle_flag reads cb_due and lets the flag down under mu.  So a request counted behind settle_flag's look
     raises the flag behind its letting down, never between the two.  (Stored outside mu, as before, the store could fall
     between settle_flag's look and its store of 0, and the wake-up was lost.) */
  atomic_store(&cb_due, 1); if (main_serves) __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE);
  pthread_cond_broadcast(&home_cv); if (wake_cv) pthread_cond_broadcast(&wake_cv[0]);
}
static void cb_wake(void) { lock(); cb_owe_look(); unlock(); }   /* on the asking thread, its request counted */
static int cb_can_serve(void) { return on_main_thread && pa_cur_task == NULL && !pa_device_thread && (!session || input_running || ender); }   /* (X297: an end between two inputs waits for functions, which may wait for these threads) */
static int cb_wanted_here(void) { return atomic_load(&cb_due) && cb_can_serve(); }
static void cb_cannot_serve(void) { lock(); main_serves = 0; settle_flag(); unlock(); }   /* (F5) a poll of a task or between inputs: the flag goes down */
static void cb_turn_back(void) {   /* (F5) on the main thread, where it can serve again: the flag goes up where a look is owed */
  if (!on_main_thread || main_serves) return;
  lock(); main_serves = 1; if (atomic_load(&cb_due)) __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE); unlock();
}
static void cb_owe_turns(const void *running) {   /* (F2) on the main thread: a poll of the fiber that runs would take another up: a look is owed */
  if (!on_main_thread || running == (const void *)&idle_fiber || !taken_up((const pa_fiber *)running)) return;   /* (the idle context picks for itself) */
  lock(); cb_owe_look(); unlock();
}
/* (F4) cb_unrun_all: an input of a session has failed or stopped: requests are answered without running until the next input */
extern void pa_x_cb_request_unrun(void *req);
static void cb_call_over(void) { atomic_fetch_sub(&cb_calls, 1); atomic_fetch_sub(&pa_writers, 1); }   /* (X296) on the main thread, before the request is answered: its thread goes on then, and wakes nobody */
/* the one way out for every request: what the program has written is written out before its thread goes on, as pa_x_cb_leave has it in place */
static void cb_answered(void *req, int unrun) {
  if (pa68_out_held) pa68_sys_flush_done();
  cb_call_over(); if (unrun) pa_x_cb_request_unrun(req); else pa_x_cb_request_answer(req);
}
static void cb_answer(pa_fiber *f, int unrun) {   /* the callback that f has run is over (its thread takes what it yielded), or it runs no further (the pending value) */
  f->served = 2; served_alive--;
  if (f->asker) { if (pa68_out_held) pa68_sys_flush_done(); cb_call_over(); f->asker->asked = unrun ? 3 : 2; return; }   /* (ask_here) */
  if (f->process != process_now) return;   /* (in the child of a fork nobody waits for it) */
  cb_answered(f->link, unrun);
}
static void cut_end(void) __attribute__((noreturn));
/* what a thread asks: the trampoline with the call (pa_x_cb_ask; on that thread's stack) */
typedef struct { pa_cb_record *rec; void (*run)(void *); void *arg; } cb_asked;
static void cb_run_asked(void *p) { const cb_asked *a = (const cb_asked *)p; a->run(a->arg); }
static int asked_in_vain(const pa_cb_record *rec);
static void cb_fiber_run(pa_frame *link) {
  void *req = (void *)link;
  const pa_cb_record *rec = cur_fiber->rec;
  cur_fiber->begun = 1;
  if (rec && (revoking ? asked_in_vain(rec) : __atomic_load_n(&rec->state, __ATOMIC_ACQUIRE) == CB_CALL && !has_returned(rec) && stands_on_ended(cur_fiber, NULL) != NULL)) { cur_fiber->left = 1; cut_end(); }   /* (X297: whose text C calls, and what a callback stands on) */
  if (cur_fiber->asker) cb_run_asked(req); else pa_x_cb_request_run(req);
  cb_answer(cur_fiber, 0);
}
static pa_fiber *callback_fiber(pa_cb_record *rec, void *link) {
  pa_fiber *f = new_fiber(NULL, 0, cb_fiber_run, (pa_frame *)link); f->served = 1; f->rec = rec; served_alive++; cb_ever = 1;
  return f;
}
/* (X297) A function of a fiber that a jump to fin has left calls a routine of a module that is not revoked yet.  The routine runs as what a
   thread asks for does, on a fiber of its own (it may halt, and fail), and this one waits for its end; then the function goes on: in
   place, or on the helper that it came home from */
static __attribute__((noinline)) void cb_go_back(pa_helper *h);
static __attribute__((noinline)) void c_goes_on(int32_t node);
static int32_t ask_here(pa_cb_record *rec, void (*run)(void *), void *arg) {
  pa_fiber *me = cur_fiber; pa_cb_bound *b = me->asks; cb_asked a = { rec, run, arg };
  __atomic_fetch_add(&rec->holds, 1, __ATOMIC_ACQ_REL); atomic_fetch_add(&pa_writers, 1); atomic_fetch_add(&cb_calls, 1);
  pa_fiber *f = callback_fiber(rec, &a); f->asker = me; me->asked = 1;
  free(f->path); f->path = (char *)malloc(strlen(me->path) + 1); strcpy(f->path, me->path);   /* (a callback of that constituent's call, not a thread's) */
  while (me->asked == 1) schedule();
  int ran = me->asked == 2; me->asked = 0;
  __atomic_fetch_sub(&rec->holds, 1, __ATOMIC_ACQ_REL);
  if (b->helper) { if (((pa_helper *)b->helper)->process != process_now) left_alone(); cb_go_back((pa_helper *)b->helper); }
  c_goes_on(b->c_call);
  return ran;
}
static void cb_take_requests(void) {   /* on the main thread: a fiber for every request that waits (they run when they are picked) */
  void *req;
  for (int64_t n = atomic_load(&pa_cb_requests); n > 0 && (req = pa_x_cb_request_take()); n--) {   /* (X297: as many as wait now; who asks behind this wakes for another look) */
    const cb_asked *a = (const cb_asked *)pa_x_cb_request_arg(req, cb_run_asked); pa_cb_record *rec = a ? a->rec : NULL;
    if (cb_unrun_all || asked_in_vain(rec)) { cb_answered(req, 1); continue; }
    (void)callback_fiber(rec, req);
  }
}
/* at a poll, a join or an await of the user task (or of a constituent, or of a served callback): the requests that wait become
   fibers, and one of a callback's tree runs (taken_up: "who runs"); the others run again when they are picked or at a
   later look (load_context owes it where there is one).  The running fiber's tree is interrupted here meanwhile, and the
   constituents of a parallel clause keep their order (R1) */
static void cb_serve_at_wait(void) {
  if (!atomic_load(&cb_due) || !on_main_thread) return;
  if (!cb_can_serve()) { cb_cannot_serve(); return; }
  lock(); atomic_store(&cb_due, 0); unlock();   /* (store first: a request counted behind this owes the look again) */
  cb_take_requests();                            /* (load second: the queue) */
  lock(); settle_flag(); unlock();
  pa_fiber *f = taken_up(cur_fiber);
  if (f) { cur_fiber->top->interrupted = cur_fiber; switch_to(f); }
}
/* The tree that goes on (X297).  Whoever leaves others runs, or waits for them.  Its own tree is neither left for the call it
   came by nor taken off the list, whoever has made that call: it is
   - the running fiber's, until this one is done itself (cut_end);
   - that of the fiber an input's end is told in (ender), a constituent of a callback's clause perhaps;
   - that of the fiber that elaborates the postludes (revoker): this is the program now, also where a callback has jumped to fin.
   Its thread is answered all the same, for the callback runs no further as one.
   This is asked where trees are taken off the list (tree_ends).  Where they are left, the loops pass over that fiber itself (leave,
   input_left, all_left), and calls_left over a tree that has been left or answered already, as such a fiber's has been.
   leave ends constituents of one tree, below the jump's target; pa_x_session_reset ends every fiber, on the user task's stack */
static int goes_on(const pa_fiber *top) {
  return (top == cur_fiber->top && cur_fiber->state != FB_DONE) || (ender && top == ender->top) || (revoking && top == revoker->top);
}
static int tree_ends(const pa_fiber *s) {   /* the fibers of a callback that was left and is answered: nothing runs on their stacks any more (but the running fiber, which is done and goes to another) */
  if (goes_on(s)) return 0;
  for (pa_fiber *f = all_fibers, *nx; f; f = nx) {
    nx = f->next; if (f->top != s) continue;
    if (f->waiting) { free(f->waiting->children); free(f->waiting); f->waiting = NULL; }
    unlink_fiber(f); f->state = FB_DONE; f->next = reap_list; reap_list = f;
  }
  return 1;
}
/* (X316) the trampolines of the calls of those that are left and have nothing to come out of ("what is waited for" has the list).
   Behind the look at the callbacks that other threads have asked of them (calls_left), which are left with the call */
static int calls_live(void) { return atomic_load(&cb_live) > atomic_load(&cb_durable_live); }   /* a trampoline that was made for a call lives */
static void left_calls_end(void) {
  for (cb_chunk *c = atomic_load(&cb_chunks); c; c = c->next)
    for (int k = 0; k < CB_CHUNK; k++) {
      pa_cb_record *r = &c->recs[k]; const pa_fiber *f = all_fibers;
      if (__atomic_load_n(&r->state, __ATOMIC_ACQUIRE) != CB_CALL || !r->owner_fiber) continue;
      while (f && f != r->owner_fiber) f = f->next;
      if (f && f->left && !f->cut) pa_x_cb_end(r->stub);
    }
}
static void answer_left(void) {
  if (calls_live()) left_calls_end();
  for (int more = 1; more; ) {
    more = 0;
    for (pa_fiber *s = all_fibers; s && !more; s = s->next) if (s->served == 1 && (s->left || (ender && s == ender->top) || (revoking && s == revoker->top))) {
      const pa_fiber *f = all_fibers; while (f && !(f->top == s && f->cut)) f = f->next;
      if (!f) { cb_answer(s, 1); more = tree_ends(s); }
    }
  }
}
/* ---- (X297) what a callback stands on ----
   The text of a callback may use the environ of its routine, and that may end while the callback is under way: whoever holds
   it goes on wherever the callback is halted, at a join, or out in a function.  One question is asked before such text
   begins or goes on: does what it stands on still live?  It goes outwards from the text (a fiber, and the innermost
   callback around the text on that fiber's stack), to the first durable trampoline or to the user task.
   - The routine of a durable trampoline has a witness of its environ (pa_x_event_lives), and stands on nothing else.
   - The routine given to a call stands on what the text stands on that made the call, whichever thread the function calls it on.
     It has no witness, which every call would pay for.  Where the call has returned meanwhile, its trampoline has ended.
   - A constituent stands on what its clause stands on.
   - The user task, and its constituents, leave an environ by their own steps, or by a jump, which waits for the functions that
     are out (leave): such text is never asked for in vain.
   Where text goes on it fails with F-scope, in the fiber that would go on, or that jumps there (text_goes_on):
   - a suspended fiber runs again, behind a switch or its function's return: resumed (not where an outcome waits, or the fiber
     leaves others: its text does not go on there, and a jump asks for the text at its label);
   - a jump lands: pa_x_jump, leave_to;
   - a constituent begins: pa_fiber_main (its clause may have been made before the end).
   Where a callback begins:
   - a durable one fails with F-scope at the call: cb_enter_here, pa_x_cb_served;
   - the routine of a call yields its pending value, and whoever made the call fails behind its return: cb_enter_here where the
     fiber has come home from a helper for it, cb_fiber_run for another thread.
   Where a callback ends in place (pa_x_cb_leave), C goes on in the middle of a call of the text around it.  Others may have run while
   that callback was halted, though the environ of its own routine lives: the text around it is asked for there.  The failure
   waits for the function's return, and what the function calls until then yields its pending value.  Nothing else lets others
   run during a call in place;
   - behind a jump to fin the text decides before this is asked (whose text C calls).
   A program that ends before that ends as it does: no text has run over the environ, and none will.
   A new way for the text of a callback to begin or to go on asks here too */
/* ---- (X297) whose text C calls ----
   Behind a jump to fin the text that a routine stands in decides whether a callback that begins runs it, and nothing else: not who asks (a
   thread, a function of a constituent or of a callback that was left, the postlude's own), nor what the routine needs, nor whether its
   trampoline is a call's or a durable one's.  A routine in the text of a module that is not revoked yet runs; so does one of the standard
   environment.  Any other yields its pending value: the program has ended, and what calls it need not know.
   The environ that such a routine needs may have ended all the same, with the program: a range of a routine of the module that the program
   had called.  It lives where it was made behind the jump, where it is the module's own, and where it stands around the module, in the
   program or in the module that holds this one: the postlude itself stands on all of these, and a jump to fin gives nothing back.
   An environ around a module that waits is not newer than the module (around_waits).  A module that holds another one is the older
   one of the two, and is revoked behind it.  A module without a postlude is on no list of those that wait.  What is
   invoked last is revoked first: what its routines need lives while a module waits that is not older.
   The objects tell their texts, in a section that the linker puts together and nobody reads before it is asked (a start pays nothing for
   it), and a session's each where it is loaded (pa_x_cb_texts): three words a routine, its code; the code of its module's postlude, or 1 for a module without one, or 0
   for the standard environment; and whether the routine stands over the module's own frame or what is around the module, or else (0)
   over a range of a routine in it.  A routine that is in no table is the program's.
   One routine answers for every callback that begins: cb_enter_here (on the main thread, whoever's function it is), cb_take_requests
   and cb_fiber_run (for a thread).  In a task it is not asked: a pure routine over values, which ends with its task */
static struct cb_texts { const void *const *told; int64_t n; struct cb_texts *next; } *cb_texts = NULL;
extern const void *const __start_pa_cb_texts[] __attribute__((weak, visibility("hidden"))), *const __stop_pa_cb_texts[] __attribute__((weak, visibility("hidden")));
void pa_x_cb_texts(const void *const *told, int64_t n) {   /* (where a session loads an object) */
  struct cb_texts *t = (struct cb_texts *)malloc(sizeof *t);
  if (!t) { pa_write_cstr(2, "pa68: error F-resource-exhaustion: out of memory\n"); pa68_sys_exit(71); }
  *t = (struct cb_texts){ told, n, cb_texts }; cb_texts = t;
}
static const void *const *text_in(const void *const *told, const void *const *end, const void *fn) {
  for (; told < end; told += 3) if (told[0] == fn) return told;
  return NULL;
}
static const void *const *text_of(const pa_cb_record *r) {
  const void *fn = (const void *)r->routine.fn; const void *const *at = text_in(__start_pa_cb_texts, __stop_pa_cb_texts, fn);
  for (const struct cb_texts *t = cb_texts; t && !at; t = t->next) at = text_in(t->told, t->told + 3 * t->n, fn);
  return at;
}
static int64_t text_since(const pa_cb_record *r) {   /* the age of the environ that the routine needs: a durable one's witness has it, a call's the routine value */
  int32_t st = __atomic_load_n(&r->state, __ATOMIC_ACQUIRE);
  return st == CB_CALL || st == CB_ENDED ? r->routine.scope : r->wstore;
}
static int around_waits(const pa_cb_record *r, const void *const *at) {   /* that environ is the routine's module or around it, and the module waits */
  if (!at || !at[2]) return 0;
  int64_t since = text_since(r);
  for (int64_t k = 0; k < revoke_count; k++) if ((at[1] == (const void *)1 || revoke_kept[k].postlude == at[1]) && since <= revoke_kept[k].age) return 1;
  return 0;
}
static __attribute__((noinline)) int text_lives(const pa_cb_record *r) {
  const void *const *at = text_of(r);
  if (!at) return 0;
  if ((uintptr_t)at[1] > 1) { int64_t k = 0; while (k < revoke_count && revoke_kept[k].postlude != at[1]) k++; if (k == revoke_count) return 0; }
  int64_t since = text_since(r);
  return since == 0 || revoke_spares(r->routine.env, since) || pa68_gc_in_use(r->routine.env) || around_waits(r, at);   /* (in use: a frozen environment, values) */
}
static int environ_lives(const pa_cb_record *r) {   /* a durable one's: its witness, as an event routine's (D74, pa_x_event_lives); behind a jump to fin what is around a module that waits is spared too */
  if ((r->wbase == 0 && r->wstore == 0) || !witness_there(r->routine, r->wbase, r->wstore)) return r->wbase == 0 && r->wstore == 0;
  return revoke_spares(r->routine.env, r->wstore) || around_waits(r, text_of(r));
}
static int left_by_fin(const pa_fiber *f) { return revoking && f->left && !f->leaver; }
/* whether what a thread asks yields the pending value: its routine's text behind a jump to fin; else where the call is left that the trampoline was made for */
static int call_left(const pa_cb_record *rec);
static int asked_in_vain(const pa_cb_record *rec) { return (revoking && rec && !text_lives(rec)) || call_left(rec); }
extern void pa_x_stub_expired(void) __attribute__((noreturn));
/* (X316) whether the function of the call that a trampoline was made for has returned: the trampoline has ended, or the task that made the
   call has not run again yet, and ends it then (or has been left: "what is waited for").  Nobody can tell the one from the other, so
   every question is the same: a call through it, by whom ever, and a callback through it that would go on, are the diagnostic.
   Of a fiber that does not run a trampoline at its innermost boundary is one of a call that it was suspended in, with the
   function out, or behind */
static int has_returned(const pa_cb_record *r) {
  int32_t st = __atomic_load_n(&r->state, __ATOMIC_ACQUIRE);
  if (st != CB_CALL || !r->owner_fiber) return st == CB_ENDED;
  const pa_fiber *f = all_fibers; while (f && f != r->owner_fiber) f = f->next;
  return f && f->state != FB_CALLING && f->state != FB_GONE && !f->home && !f->asked && r->wbase == (int64_t)(intptr_t)f->cb_bound;
}
static const pa_cb_record *stands_on_ended(const pa_fiber *f, const pa_cb_bound *b) {   /* the trampoline whose routine's environ, or whose call, has ended below that text; NULL where all lives */
  if (!cb_ever) return NULL;
  const pa_cb_record *last = NULL;
  for (;;) {
    const pa_cb_record *r;
    if (b) r = b->rec;
    else {
      if (revoking && f == revoker) return NULL;   /* (the postludes stand on the program.  What was under way before the jump to fin runs no more, and asks nothing) */
      if (f->clause) { f = f->clause->parent; b = f->cb_bound; continue; }
      if (!(r = f->rec)) return NULL;
    }
    last = r;
    int32_t st = __atomic_load_n(&r->state, __ATOMIC_ACQUIRE);
    if (has_returned(r)) return r;
    if (st != CB_CALL) return environ_lives(r) ? NULL : r;
    if (!b) {   /* asked for by another thread: the call is another fiber's */
      if (!r->owner_fiber) return NULL;   /* (a task's: what it stands on are values) */
      f = all_fibers; while (f && f != r->owner_fiber) f = f->next;
      if (!f) return r;
      if (left_by_fin(f)) return text_lives(r) ? NULL : r;   /* (the text around that call is the program's: it is not asked for) */
    }
    b = (const pa_cb_bound *)(intptr_t)r->wbase;
  }
}
static void calls_end(void);
static __attribute__((noinline)) void text_goes_on(const pa_fiber *f, const pa_cb_bound *b) {   /* (apart: every end of a callback asks whether there is anything to ask) */
  const pa_cb_record *r = stands_on_ended(f, b);
  if (!r) return;
  if (has_returned(r)) pa_x_stub_expired();
  if (f == cur_fiber) calls_end();
  pa_fail("scope", r->node, "a durable callback goes on after the environ of its routine has ended");
}
/* (X297) whether the call that a trampoline was made for runs no PA/68 code any more: who made it has been left, or an outcome
   waits for its return (spec 5.6; it is the call out of the callback, or out of none, that the fiber is in then: wbase, set by
   pa_x_cb_for_call).  What other threads ask of the trampoline is answered with the pending value then.  Of the running fiber it is
   asked where its outcome lands (cb_hold), its boundary still open */
static int call_left(const pa_cb_record *rec) {
  if (!rec || __atomic_load_n(&rec->state, __ATOMIC_ACQUIRE) != CB_CALL || !rec->owner_fiber) return 0;
  const pa_fiber *f = all_fibers; while (f && f != rec->owner_fiber) f = f->next;
  if (!f) return 1;   /* (its stack has ended, and the call with it) */
  if (f->left) return !left_by_fin(f);   /* (behind a jump to fin the text has decided) */
  if (f == cur_fiber) return pa_cb_pend && cb_bound && rec->wbase == (int64_t)(intptr_t)cb_bound->prev;
  return f->cb_pend && rec->wbase == (int64_t)(intptr_t)f->cb_bound;
}
static void calls_left(pa_fiber *by) {   /* the same for those that run already: they are left, with what they have called */
  for (int more = served_alive > 0; more; ) {
    more = 0;
    for (pa_fiber *s = all_fibers; s; s = s->next) if (s->served == 1 && !s->left && call_left(s->rec)) {
      for (pa_fiber *f = all_fibers; f; f = f->next) if (f->top == s) leave_fiber(f, by);
      more = 1;
    }
  }
  answer_left();
}
/* (X297) a jump to fin, or a stop that revokes: the particular program is no longer elaborated.  All that is under way is left, as by any jump
   out of everything: the user task, constituents, callbacks.  A function that is out returns, and the callbacks it is inside of yield
   their pending values (spec 5.6, 12.6): a postlude may wait for what such a function does.  The threads of the callbacks that were served
   are answered, also that of the one that jumps: what it runs now is the program's.  Nobody waits here; those that have to come
   out do so where the main thread waits or polls.  The stacks of the program's fibers stay (a module on the stack has its frame there).
   A callback that has been asked for and has not begun is no part of it: what its routine's text is decides when it
   begins (text_lives).  Under mu: a helper asks whether the fiber that it brings home is left (helper_main) */
static void all_left(void) {
  lock();
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f != cur_fiber && !(f->served == 1 && !f->begun)) leave_fiber(f, NULL);
  unlock();
  answer_left(); cb_owe_turns(cur_fiber);
}
/* (the second review's F3) a call of a thread the runtime does not know: the record is held while its request waits and runs
   (pa_x_cb_enter took the hold), so that no end of other trampolines gives it out again; 1 where the routine ran */
int32_t pa_x_cb_ask(pa_cb_record *rec, void (*run)(void *), void *arg) {
  if (on_main_thread) return ask_here(rec, run, arg);
  cb_asked a = { rec, run, arg };
  int32_t ran = pa_x_cb_request(cb_run_asked, &a);
  __atomic_fetch_sub(&rec->holds, 1, __ATOMIC_ACQ_REL);
  return ran;
}
/* (X215d) on the main thread, running the inner part of an adapter for a thread the runtime does not know: a durable one's
   environ asked (a failure there is the program's: nothing awaits that task), the names' scope a fresh environ's age */
extern void pa_x_stub_expired(void) __attribute__((noreturn));
int64_t pa_x_cb_served(pa_cb_record *rec) {   /* (rec may have ended while the call waited in the queue: it is held, pa_x_cb_ask) */
  int32_t st = __atomic_load_n(&rec->state, __ATOMIC_ACQUIRE);
  if (has_returned(rec)) pa_x_stub_expired();   /* (F3) a call's trampoline whose call has returned meanwhile: the diagnostic of an ended one */
  if ((st == CB_DURABLE || st == CB_RELEASED) && !environ_lives(rec))
    pa_fail("scope", rec->node, "a durable callback is called after the environ of its routine has ended");
  return cur_fiber->served_age = ++pa_env_counter;
}
/* the callback fails where its boundary is open: the failure waits for the return of the C call (D120) */
void pa_x_cb_doom(pa_cb_bound *b) {
  pa_cb_record *r = b->rec;
  if (b->doom == 1) pa_fail("scope", r ? r->node : 0, "a durable callback is called after the environ of its routine has ended");
  pa_fail("implementation", r ? r->node : 0, "a durable callback whose routine is not pure is called back inside a task");
  __builtin_unreachable();
}
static __attribute__((noinline)) void cb_go_back(pa_helper *h);
static __attribute__((noinline)) void c_goes_on(int32_t node) { pa_c_call = node; }   /* (X267; apart: behind cb_go_back the thread is another than the callback's end began on) */
void pa_x_cb_leave(pa_cb_bound *b) {
  if (cb_ever && b->pushed && !b->helper && on_main_thread && pa_cur_task == NULL && !pa_cb_pend) text_goes_on(cur_fiber, b->prev);   /* (what a callback stands on: it lands here again) */
  if (b->pushed) {
    cb_bound = b->prev; b->pushed = 0; if (on_main_thread) cur_fiber->cb_bound = cb_bound;
    if (b->held) __atomic_fetch_sub(&b->rec->holds, 1, __ATOMIC_ACQ_REL);
    if (pa_cur_task && !(cb_bound && cb_bound->task == (void *)pa_cur_task)) __atomic_fetch_and(&pa_cur_task->flags, ~PA_TASK_INCALL, __ATOMIC_RELEASE);
  }
  if (pa68_out_held) pa68_sys_flush_done();   /* (X76) C goes on: what the program wrote comes before what it writes */
  if (pa_vec_away) pa_x_vec_home();           /* (X172d) and what lies on a device comes home */
  if (b->unparked) { lock(); park_begin(); unlock(); parked_for_call = 1; }
  if (b->helper) { if (((pa_helper *)b->helper)->process != process_now) left_alone(); cb_go_back((pa_helper *)b->helper); c_goes_on(b->c_call); return; }   /* (X215d) back to the helper the fiber came from: this returns there, and C goes on */
  pa_c_call = b->c_call;
}
/* (X215d) a callback on the helper of a constituent's call marked BLOCKING (F6b-2): the fiber comes home as pa_x_block_end has
   it come (the helper leaves its stack and waits, held for it), the main thread runs the callback in the constituent when
   its turn comes, and behind it the fiber goes back to the same helper, on which the C function goes on.  The C frames
   lie on the fiber's stack; nothing of a thread's own is read across the switches but through calls */
static __attribute__((noinline)) void cb_come_home(pa_helper *h) {
  pa_fiber *f = h->job;
  KEEP_ERRNO;
  lock(); h->held = 1; f->home = h; unlock();
  pa_fiber_switch(&f->sp, h->sp);   /* to helper_main, which makes the fiber runnable and keeps the helper for it */
}
static __attribute__((noinline)) void cb_go_back(pa_helper *h) {   /* on the main thread, in the fiber */
  pa_fiber *me = cur_fiber;
  KEEP_ERRNO;
  lock(); me->state = FB_CALLING; pa_calls_beside++; unlock();   /* (as a writer it was counted all the time) */
  handoff = me; handoff_to = h;
  to_idle(me->next ? me->next : all_fibers);   /* returns on the helper */
}
/* an outcome lands at boundary b: the thread's state is the boundary's again, and the adapter goes on at its landing */
static __attribute__((noreturn)) void cb_land(pa_cb_bound *b) {
  abandon_above((pa_group *)b->group);   /* (the groups the callback began: no unit of theirs writes into frames that go) */
  pa_ds_top = b->ds_top; pa_gc_frame_top = b->frame_top;
  if (pa_watching) (void)pa_x_frames_left(b->kind == 0 ? b->sp : (void *)b, 0);
  if (b->kind == 1) __builtin_longjmp(b->jb, 1);
  __asm__ volatile("movq %0, %%rsp\n\tmovq %1, %%rbp\n\tjmp *%2" ::"a"(b->sp), "c"(b->bp), "d"(b->landing) : "memory");
  __builtin_unreachable();
}
static void cb_hold(pa_cb_bound *b, int kind, void *jb, void *frame, int label, pa_failure *f) {
  /* (D120: "the first one wins, the rest are discarded") holds by construction: while an outcome waits, no PA/68 code of this
     thread runs (every callback yields its pending value at once), so no second outcome comes here before the first goes on */
  cb_waiting.kind = kind; cb_waiting.jb = jb; cb_waiting.frame = frame; cb_waiting.label = label; cb_waiting.f = f;
  pa_cb_pend = 1;
  if (on_main_thread && served_alive && pa_cur_task == NULL) calls_left(cur_fiber);   /* (X297) what threads have asked of the call that is waited for */
  cb_land(b);
}
static void cut_end(void) __attribute__((noreturn));
void pa_x_cb_resume(void) {
  if (on_main_thread && pa_cur_task == NULL) leave_waits();   /* (X297: those have come out, calls_left; the fiber may be left itself meanwhile, its outcome is CB_CUT then) */
  int kind = cb_waiting.kind; void *jb = cb_waiting.jb, *frame = cb_waiting.frame; int label = cb_waiting.label; pa_failure *f = cb_waiting.f;
  cb_waiting.kind = CB_NONE; cb_waiting.f = NULL; pa_cb_pend = 0;
  switch (kind) {
    case CB_JUMP: pa_x_jump(jb, frame, label); break;
    case CB_FAIL: raise_failure(f); break;
    case CB_STOP: pa_x_before_stop(); pa_longjmp(pa_stop_jb, 1);   /* (X210: the unchecked jump: a stop may come from a constituent's stack) */
    case CB_FIN: pa_x_cb_settle((pa_proc){ (pa_code)jb, (pa_frame *)frame, 0 }); ((void (*)(pa_frame *))jb)((pa_frame *)frame); pa_x_before_stop(); pa_longjmp(pa_stop_jb, 1);
    case CB_CUT: if (cb_bound) cb_hold(cb_bound, CB_CUT, NULL, NULL, 0, NULL); cut_end();   /* (X215d) the next callback out, or the end */
    default: break;
  }
}
/* (the first review's F9) the hole `callback settle`, before the routine of the standard prelude that a jump to fin, a stop
   that revokes or one that writes the books calls where it stands: inside a callback of the task (or a constituent's of a
   clause inside one) the routine and the stop wait for the C call's return (CB_FIN), and pa_x_cb_resume calls it there,
   after it has waited at every boundary further out */
void pa_x_cb_settle(pa_proc action) {
  if (cb_bound && cb_bound->task == (void *)pa_cur_task) cb_hold(cb_bound, CB_FIN, (void *)action.fn, (void *)action.env, 0, NULL);
  cb_hold_outer(CB_FIN, (void *)action.fn, (void *)action.env, 0, NULL);
}
/* (X215d, X297) a fiber that is cut comes out: what follows is reached wherever a suspended fiber runs again on the main thread
   (resumed), and behind the return of each of its C functions (pa_x_cb_resume, CB_CUT).  An outcome of its own that waited
   for such a return goes with it */
static void cut_pends(void) {   /* the pending value for every callback until the function has returned, and then the end */
  if (cb_waiting.kind == CB_FAIL) free_failure(cb_waiting.f);
  cb_waiting.kind = CB_CUT; cb_waiting.f = NULL; pa_cb_pend = 1;
}
/* The running text of this fiber, at this boundary, does not go on behind a call that it made: the trampolines of the call
   are ended here, as the text would have ended them behind its return.  A function that has kept one meets the diagnostic */
static void calls_end(void) {
  for (cb_chunk *c = atomic_load(&cb_chunks); c; c = c->next)
    for (int k = 0; k < CB_CHUNK; k++) {
      pa_cb_record *r = &c->recs[k];
      if (__atomic_load_n(&r->state, __ATOMIC_ACQUIRE) == CB_CALL && r->owner_fiber == (void *)cur_fiber && r->wbase == (int64_t)(intptr_t)cb_bound) pa_x_cb_end(r->stub);
    }
}
static void cut_end(void) {   /* the cut fiber is inside no callback any more, and no function of its is out: it gives its groups up and is done */
  pa_fiber *me = cur_fiber;
  calls_end();
  me->cut = 2; abandon_open();   /* (the joins may leave this fiber and come back to it) */
  me->cut = 0; me->state = FB_DONE; me->cb_bound = NULL; cb_bound = NULL; pa_cb_pend = 0;
  answer_left(); schedule_from(all_fibers);
  __builtin_unreachable();
}
static __attribute__((noinline)) void resumed_asks(void) {   /* a suspended fiber runs again on the main thread: it comes out, if it is cut */
  pa_fiber *me = cur_fiber;
  if (me->cut != 1) { if (!me->cut && !pa_cb_pend && !me->leaves) text_goes_on(me, cb_bound); return; }   /* (what a callback stands on) */
  if (pa_cb_pend) { cut_pends(); return; }
  if (cb_bound) { calls_end(); cb_hold(cb_bound, CB_CUT, NULL, NULL, 0, NULL); }
  cut_end();
}
static inline void resumed(void) { if (cb_ever | cur_fiber->cut) resumed_asks(); }
static __attribute__((noinline)) void cut_mark(void) { if (cur_fiber->cut == 1) cut_pends(); }   /* a cut fiber come home for a callback: it yields the pending value at once */
/* (X297) the stack of a constituent, or of a served callback, has ended in an input of a session: its frames are gone, and the
   failure is raised on that stack, from its top, as any failure of that fiber (it may stand in a clause inside a callback, and
   what it leaves is waited for).  The user task's stack is not the place: a C function of the user task's may be out on it */
static void constituent_failed(void) { stack_landing(); raise_failure(stack_failure()); }
static void constituent_exhausted(void) {
  pa_fiber *me = cur_fiber;
  if (me == &root_fiber) return;
  pa_gc_frame_top = NULL; pa_ds_top = pa_ds_base; void *top = me->stack + me->stack_size - 64;
  if (pa_watching) (void)pa_x_frames_left(top, 0);
  __asm__ volatile("movq %0, %%rsp\n\txorl %%ebp, %%ebp\n\tcall *%1\n\tud2" ::"a"(top), "c"((void (*)(void))constituent_failed) : "memory");
  __builtin_unreachable();
}
/* the bridge of the C path: the stub's slot is in r10 */
__asm__(".text\n\t.globl pa_cb_bridge\n\t.type pa_cb_bridge, @function\npa_cb_bridge:\n\t"
        "movq (%r10), %r11\n\tmovq %r11, %fs:pa_cb_current@tpoff\n\tjmp *24(%r11)\n\t.size pa_cb_bridge, .-pa_cb_bridge\n");

/* after a failed input of a JIT session (rt/c/pa68jit.c): the fibers the input left end, the main thread is the root fiber again
   with the frame chain and task path it had before the input (the host's data stack is the caller's to restore); tasks of the input still running on workers finish
   on their own (their results go to frames nobody reads) */
void pa_x_session_reset(void *frame_top, int path_len) {
  ender = NULL; cb_unrun_all = 0; served_alive = 0;   /* (the second review's F4: every served thread goes on; requests from here on wait for the next input) */
  root_fiber.left = root_fiber.cut = 0; root_fiber.interrupted = NULL;   /* (a callback failed while the user task or a constituent was interrupted; X297: or jumped to fin) */
  for (pa_fiber *f = all_fibers, *nx; f; f = nx) {
    nx = f->next;
    if (f != &root_fiber) { unlink_fiber(f); f->state = FB_DONE; f->next = reap_list; reap_list = f; }
  }
  if (root_fiber.waiting) { free(root_fiber.waiting->children); free(root_fiber.waiting); root_fiber.waiting = NULL; }
  root_fiber.state = FB_RUNNABLE;
  if (cur_fiber != &root_fiber) { cur_fiber = &root_fiber; load_context(&root_fiber); }
  if (pa_x_vec_left) pa_x_vec_left();   /* (its loops went with its frames) */
  pa_gc_frame_top = frame_top; pa_task_path_len = path_len; pa_task_path[path_len] = 0; pa_task_index_base = 0;   /* the data stack: the host's, restored by the caller */
  reap();
}
static void between_over(void) {   /* (X297) an outcome between two inputs has been told, and those have come out that it left: every callback's fiber ends, this one too, and the session goes on */
  pa_fiber *me = cur_fiber;
  ender = NULL; cb_unrun_all = 0; served_alive = 0; root_fiber.interrupted = NULL;
  for (pa_fiber *f = all_fibers, *nx; f; f = nx) {
    nx = f->next; if (f == &root_fiber) continue;
    if (f->waiting) { free(f->waiting->children); free(f->waiting); f->waiting = NULL; }
    unlink_fiber(f); FB_SET (f, FB_DONE); f->next = reap_list; reap_list = f;
  }
  if (pa_x_vec_left) pa_x_vec_left();   /* (their loops) */
  me->cb_bound = NULL; cb_bound = NULL; pa_cb_pend = 0; open_group = NULL;
  schedule_from(&root_fiber);
  __builtin_unreachable();
}
void pa_x_fiber_mark(void) { for (pa_fiber *f = all_fibers; f; f = f->next) if (f->sema) pa68_gc_mark_words(&f->sema, sizeof f->sema); }   /* the semaphores halted fibers wait on */
/* the suspended fibers' roots for the collector: the kth one, 0 beyond */
int pa_x_fiber_roots(int k, void **frame_top, char **ds_base, char **ds_top) {
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f != cur_fiber) { if (k-- == 0) { *frame_top = f->frame_top; *ds_base = f->ds_base; *ds_top = f->ds_top; return 1; } }
  return 0;
}

/* ---- (X100, decision D72) what a C function is lent: the bytes of a C representation that are no value (the padding
   between and behind the fields of a structure, the six bytes of a long double beyond its ten) are zeros when the
   function sees them.  ranges: their runs for one value, so many pairs (offset, length) behind their number, by the
   one rule of src/backend/cabi.a68 (c_value_bytes).  A value is handed over as a copy whose runs the emitted text
   clears.  What a name refers to and the elements of a row are the program's own storage and are written here,
   before the call (and before the bracket of a call that may wait: pa_x_block_begin); such a byte is part of no
   value, so nothing in the language reads it.  It is looked at first and written only where it is not zero: storage
   that is clean is read and nothing else, whoever reads it beside this call (the bodies of a parallel loop that
   were lent the row, a C function on a helper thread).  What is not the program's is not written: an object of a
   C library (spec 12; perhaps a constant in storage that cannot be written) and whatever else a C function handed
   out the name of.  The scope of the name tells them apart, and for the primal scope the place does.  A name that C
   gave a callback, and whatever is made of it (a field, a row), has the scope of that callback's boundary, a fresh
   age no variable has, for as long as the callback runs (X271, the review's F2): c_gave asks the boundaries this
   thread is inside.  A name of any other newer scope refers to a variable of the program; a name of the primal scope
   refers to the program's storage
   where a heap generator made it (it lies in a block of the collector) and where a module that is elaborated once
   at the start, or an input of a session, declared it (it lies on the main thread's data stack, or on the
   session's: pa_x_c_primal_stack), and to nothing of the program's otherwise.  No question takes a lock (a
   block is there while its name is, and no collection runs beside compiled text that is not at a poll; the
   loader, which was asked at first, has one lock for all threads: sixty nanoseconds a call from four workers on) ---- */
static char *c_primal[2][2];                                            /* the data stacks with storage of the primal scope: base and limit */
void pa_x_c_primal_stack(char *base, char *limit) { int k = c_primal[0][0] != NULL; c_primal[k][0] = base; c_primal[k][1] = limit; }
static int c_gave(int64_t scope) {                                       /* whether a name of that scope is one C gave a callback that runs: of this fiber or of one it is a constituent below */
  for (const pa_cb_bound *b = cb_bound; b; b = b->prev) if (b->age == scope) return 1;
  if (on_main_thread) for (const pa_fiber *f = cur_fiber; f; f = f->clause ? f->clause->parent : NULL) {
    if (f->served_age == scope) return 1;
    if (f != cur_fiber) for (const pa_cb_bound *b = f->cb_bound; b; b = b->prev) if (b->age == scope) return 1;
  }
  return 0;
}
static inline int c_ours(const void *p, int64_t scope) {
  const char *q = p;
  if (scope != 0) return !c_gave(scope);
  return pa68_gc_in_use(p) || (q >= c_primal[0][0] && q < c_primal[0][1]) || (q >= c_primal[1][0] && q < c_primal[1][1]);
}
/* (X139, X153, D83) a row value handed to a C function by value: unless the emitted text found it fresh for the call (IR's
   fresh_for_call: made for the argument and held by nothing else), the function is given a copy of its elements, so
   that what it writes is lost, on every engine (spec 3.2; the reference interpreter writes into a copy and drops it):
   words are the first element (an address), their number and the stride in elements, as the emitted text has worked
   them out; the first and the stride are replaced, and the copy is the caller's to free behind the call (NULL: none
   was made, a row without elements).  The copy is malloc's: a collection may run beside a call that may wait, and
   nothing but this frame holds the copy */
void *pa_x_c_copy_row(int64_t *words, int64_t esize) {
  const char *first = (const char *)(intptr_t)words[0]; int64_t n = words[1], st = words[2];
  if (n <= 0 || esize <= 0) return NULL;
  int *err = &errno, kept = *err;                                               /* (X267) the function finds errno as the program left it */
  char *copy = (char *)malloc((size_t)n * (size_t)esize);
  if (!copy) { pa_write_cstr(2, "pa68: error F-resource-exhaustion: out of memory\n"); pa68_sys_exit(71); }
  *err = kept;
  if (st == 1) memcpy(copy, first, (size_t)n * (size_t)esize);                  /* (X153: one copy where the elements follow each other) */
  else switch (esize) {   /* (X153, the second review) moves of a size the C compiler sees; memcpy is fortified (a call of
                             __memcpy_chk an element, the copy's size being known at run time only) */
    case 1: for (int64_t k = 0; k < n; k++) __builtin_memcpy(copy + k, first + k * st, 1); break;
    case 2: for (int64_t k = 0; k < n; k++) __builtin_memcpy(copy + 2 * k, first + k * st * 2, 2); break;
    case 4: for (int64_t k = 0; k < n; k++) __builtin_memcpy(copy + 4 * k, first + k * st * 4, 4); break;
    case 8: for (int64_t k = 0; k < n; k++) __builtin_memcpy(copy + 8 * k, first + k * st * 8, 8); break;
    case 16: for (int64_t k = 0; k < n; k++) __builtin_memcpy(copy + 16 * k, first + k * st * 16, 16); break;
    default: for (int64_t k = 0; k < n; k++) memcpy(copy + k * esize, first + k * st * esize, (size_t)esize);
  }
  words[0] = (int64_t)(intptr_t)copy; words[2] = 1;
  return copy;
}
/* the same for the C emitter's descriptor of one dimension (data, offset, lower and upper bound, stride in bytes) */
void *pa_x_c_copy_row1(int64_t *d, int64_t esize) {
  int64_t n = d[3] < d[2] ? 0 : d[3] - d[2] + 1;
  int64_t words[3] = { d[0] + d[1], n, esize > 0 ? d[4] / esize : 1 };
  void *copy = pa_x_c_copy_row(words, esize);
  if (copy) { d[0] = words[0]; d[1] = 0; d[4] = esize; }
  return copy;
}
static inline int c_any(const char *p, int32_t n) {                     /* whether one of n bytes is not zero: words, the last one overlapping */
  if (n >= 8) { uint64_t w, any = 0; int32_t k = 0; for (; k + 8 <= n; k += 8) { memcpy(&w, p + k, 8); any |= w; } memcpy(&w, p + n - 8, 8); return (any | w) != 0; }
  if (n >= 4) { uint32_t first, last; memcpy(&first, p, 4); memcpy(&last, p + n - 4, 4); return (first | last) != 0; }
  if (n >= 2) { uint16_t first, last; memcpy(&first, p, 2); memcpy(&last, p + n - 2, 2); return (first | last) != 0; }
  return n == 1 && p[0] != 0;
}
static inline void c_clean(char *e, const int32_t *ranges) {            /* the runs of one value: looked at, written where not zero */
  for (int32_t k = 0; k < ranges[0]; k++) {
    char *run = e + ranges[1 + 2 * k]; int32_t n = ranges[2 + 2 * k];
    if (c_any(run, n)) memset(run, 0, (size_t)n);
  }
}
/* a value that is handed over: its copy, made here with zeros in its runs.  Here, and not in the text of the program: a C
   compiler hands over byte for byte what a function it cannot see into has written, and not always what it has
   seen cleared (cgen.a68, op_foreign) */
void pa_x_c_value(void *copy, const void *value, int64_t size, const int32_t *ranges) {
  memcpy(copy, value, (size_t)size);
  for (int32_t k = 0; k < ranges[0]; k++) memset((char *)copy + ranges[1 + 2 * k], 0, (size_t)ranges[2 + 2 * k]);
}
void pa_x_c_pad(void *p, int64_t scope, const int32_t *ranges) {         /* what a name refers to (p with its scope) */
  if (!p) return;                                                       /* the nil name: a null pointer for the function */
  if (!c_ours(p, scope)) return;                                        /* an object of C's: its bytes are C's */
  c_clean(p, ranges);
}
/* (X153; D72 as the owner decided it, 2026-11-27) an object of C's that the program has assigned, by the identifier of the
   object's name or a selection from it (io_c_clean): its bytes that are no value are zeros for the C functions that read it,
   looked at and written where they are not zero.  The assignation has written the object: it is no constant */
void pa_x_c_pad_object(void *p, const int32_t *ranges) { if (p) c_clean(p, ranges); }
/* n values, st bytes from one to the next.  One run of at most eight bytes (a long real's six, the gap of most
   structures) is two loads and a test an element: the run's first bytes and its last, which overlap in between */
#define C_CLEAN_RUN(L, T) case L: for (int64_t k = 0; k < n; k++, e += st) { T first, last; memcpy(&first, e + off, sizeof first); memcpy(&last, e + off + L - sizeof last, sizeof last); if (first | last) memset(e + off, 0, L); } return;
static void c_clean_elems(char *e, int64_t n, int64_t st, const int32_t *ranges) {
  if (ranges[0] == 1) {
    int64_t off = ranges[1];
    switch (ranges[2]) {
      C_CLEAN_RUN(1, uint8_t) C_CLEAN_RUN(2, uint16_t) C_CLEAN_RUN(3, uint16_t) C_CLEAN_RUN(4, uint32_t)
      C_CLEAN_RUN(5, uint32_t) C_CLEAN_RUN(6, uint32_t) C_CLEAN_RUN(7, uint32_t) C_CLEAN_RUN(8, uint64_t)
      default: break;
    }
  }
  for (int64_t k = 0; k < n; k++, e += st) c_clean(e, ranges);
}
/* the elements of a row that is lent (d: its descriptor, NULL behind a nil name; scope: that of the row's name, and -1, no
   environ's age, for a row value, whose elements are the program's own).  The name of an object of C's may have been rowed: the row is
   the object then, and is asked for like the name */
void pa_x_c_pad_row(const pa_row1 *d, int64_t scope, const int32_t *ranges) {
  if (!d || !c_ours(d->data + d->off, scope)) return;
  c_clean_elems(d->data + d->off, pa_elems(d->lw[0], d->up[0]), d->st[0], ranges);
}

/* (X100, second step) the row behind the name of one of its elements: C takes an array as a pointer to the first
   element with the number beside it and reads past the element it was given (spec 3.1, 9), so every element of the
   row is clean for it.  desc: the row's descriptor, of dims dimensions (the bounds and strides of all dimensions
   follow each other in it); a dimension without elements is no element at all */
static void c_pad_dim(char *e, const int64_t *lw, int64_t dims, int64_t d, const int32_t *ranges) {
  int64_t n = pa_elems(lw[d], lw[dims + d]), st = lw[2 * dims + d];
  if (d + 1 == dims) c_clean_elems(e, n, st, ranges);
  else for (int64_t k = 0; k < n; k++) c_pad_dim(e + k * st, lw, dims, d + 1, ranges);
}
/* Behind a call: a truth value behind a name is 1 where a byte other than 0 or 1 lies there, whoever's the storage is, if
   it can be written.  A truth value of the program that stays another byte is TRUE and FALSE at once, and an
   assignation spreads it; so it is not asked, as for the bytes that are no value above, by what way the name came (X271,
   the second look: C may have given back the program's own variable).  A byte that is 0 or 1 is not written, and one in
   storage that cannot be written, a constant's of a C library, stays (spec 2.1).
   Whether a byte can be written: the place says it of the program's own storage (c_place_known: the heap, whose pages a
   device may hold for the handler of faults to bring home; the data stacks, the machine stack in use, the data of
   the executable), else the system is asked (c_asked).  The question is an operation of the futex call on the word
   around the byte, which adds zero to it, whole and at once: it changes nothing, whoever writes there meanwhile, it
   says EFAULT where no store would go through, and it wakes nobody (its second half compares the word with zero, and the
   word holds the byte).  Refused (a filter of system calls), it leaves the byte.  The store is made where the byte is
   still the one seen: a thread of C's that has written it meanwhile keeps what it wrote.  One question a page.
   pa_x_c_truth: the one byte, which is neither (the emitted text has looked); pa_x_c_truths_row: the elements of a row of
   truth values behind a name (d: its descriptor, NULL behind the nil name); pa_x_c_truths_around (X153): the whole row that a
   call was lent by the name of one element (lend-row with c = 1), offs the number of the truth values in an element, then
   the byte offset of each */
extern char __data_start[] __attribute__((weak)), _end[] __attribute__((weak));
static int c_place_known(const unsigned char *b) {
  const char *q = (const char *)b; uintptr_t at = (uintptr_t)b, sp = (uintptr_t)__builtin_frame_address(0);
  if (pa68_gc_in_use(b) || (q >= pa_ds_base && q < pa_ds_limit) || (q >= c_primal[0][0] && q < c_primal[0][1]) || (q >= c_primal[1][0] && q < c_primal[1][1])) return 1;
  if (at >= sp && at < (own_hi != 0 && sp >= own_lo && sp < own_hi ? own_hi : fiber_top_of(sp, NULL))) return 1;
  return at >= (uintptr_t)__data_start && at < (uintptr_t)_end;
}
static int c_asked(const unsigned char *b) {
  static uint32_t nobody;   /* (the call's first word: nobody waits for it) */
  KEEP_ERRNO;
  return syscall(SYS_futex, &nobody, FUTEX_WAKE_OP | FUTEX_PRIVATE_FLAG, 0, 0L, (uint32_t *)((uintptr_t)b & ~(uintptr_t)3), FUTEX_OP(FUTEX_OP_ADD, 0, FUTEX_OP_CMP_EQ, 0)) >= 0;
}
struct c_page { uintptr_t page; int can; };                             /* the page asked last, and the answer */
static __attribute__((noinline)) void c_truth_made(unsigned char *b, struct c_page *p) {   /* (a byte that is neither) */
  if (p->page != (uintptr_t)b >> 12) { p->page = (uintptr_t)b >> 12; p->can = c_place_known(b) || c_asked(b); }
  if (!p->can) return;
  unsigned char is = __atomic_load_n(b, __ATOMIC_RELAXED);
  while (is > 1 && !__atomic_compare_exchange_n(b, &is, 1, 0, __ATOMIC_RELAXED, __ATOMIC_RELAXED)) { }
}
void pa_x_c_truth(unsigned char *b) { struct c_page p = {0, 0}; c_truth_made(b, &p); }
void pa_x_c_truths_row(const pa_row1 *d) {
  if (!d) return;
  int64_t n = pa_elems(d->lw[0], d->up[0]), st = d->st[0]; unsigned char *b = (unsigned char *)d->data + d->off; struct c_page p = {0, 0};
  for (int64_t k = 0; k < n; k++, b += st) if (*b > 1) c_truth_made(b, &p);
}
static void c_truths_dim(char *e, const int64_t *lw, int64_t dims, int64_t d, const int32_t *offs, struct c_page *p) {
  int64_t n = pa_elems(lw[d], lw[dims + d]), st = lw[2 * dims + d];
  for (int64_t k = 0; k < n; k++, e += st) {
    if (d + 1 < dims) c_truths_dim(e, lw, dims, d + 1, offs, p);
    else for (int32_t j = 0; j < offs[0]; j++) { unsigned char *b = (unsigned char *)e + offs[1 + j]; if (*b > 1) c_truth_made(b, p); }
  }
}
void pa_x_c_truths_around(const void *desc, int64_t dims, const int32_t *offs) {   /* (the row's descriptor, of dims dimensions) */
  const pa_row1 *h = desc; struct c_page p = {0, 0};
  if (h) c_truths_dim(h->data + h->off, h->lw, dims, 0, offs, &p);
}
void pa_x_c_pad_around(const void *desc, int64_t dims, int64_t scope, const int32_t *ranges) {   /* (a name of the row, with its scope: the nil name was refused at the slice before this) */
  const pa_row1 *h = desc;
  if (!c_ours(h->data + h->off, scope)) return;                         /* the rowed name of an object of C's */
  c_pad_dim(h->data + h->off, h->lw, dims, 0, ranges);
}
