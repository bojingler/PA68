/* faults.c: C functions that fail, for tests/tools/faults-check.py (X267; spec/foreign_interface.md 5.5): every way a function
   ends its process by a fault, at a depth of its own calls, beside callbacks, in threads of the library's own */
#define _GNU_SOURCE
#include <pthread.h>
#include <setjmp.h>
#include <signal.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <unistd.h>

static volatile int64_t sink;
static void *returned;   /* where the last call of faults_plain went back to: an address that lies on the stack still when that call has long ended */
int64_t faults_no_core(void) { return prctl(PR_SET_DUMPABLE, 0); }
int64_t faults_plain(int64_t v) { returned = __builtin_return_address(0); return v + 1; }
/* before a fault that ends the process: no core and no crash reporter, which takes ten seconds for each and asks the limit of cores only where it is one byte */
static void no_core(void) {
  prctl(PR_SET_DUMPABLE, 0);
#ifdef ONCE   /* (what the thread holds back itself stays so while the library's handler runs) */
  sigset_t s; sigemptyset(&s); sigaddset(&s, SIGWINCH); pthread_sigmask(SIG_BLOCK, &s, NULL);
#endif
}

static __attribute__((noinline)) void segv(void) { *(volatile int *)(uintptr_t)(sink * 0 + 8) = 1; sink++; }
static __attribute__((noinline)) void fpe(void) { volatile int64_t zero = 0; sink = 7 / zero; sink++; }
static __attribute__((noinline)) void ill(void) { __asm__ volatile("ud2"); sink++; }
static __attribute__((noinline)) void bus(void) {   /* a page of a file that has no such page */
  int fd = memfd_create("faults", 0);
  char *p = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0); *(volatile char *)p = 1; sink++;
}
static __attribute__((noinline)) void nowhere(void) { void (*volatile f)(void) = (void (*)(void))(uintptr_t)16; f(); sink++; }
static __attribute__((noinline)) void smashed(void) {   /* the return address of this function written over, as a buffer too short does */
  void *volatile *frame = __builtin_frame_address(0); frame[1] = (void *)(uintptr_t)0x4141414141414141ull; sink++;
}
static __attribute__((noinline)) void smashed_low(void) {   /* the same with an address that the processor takes */
  void *volatile *frame = __builtin_frame_address(0); frame[1] = (void *)(uintptr_t)0x41414141ull; sink++;
}
static __attribute__((noinline)) void misled(void) {   /* and the word above it is the address that another call has gone back to: the way up looks whole and is not this call's */
  void *volatile *frame = __builtin_frame_address(0); frame[1] = (void *)(uintptr_t)0x41414141ull; frame[2] = returned; sink++;
}
static __attribute__((noinline)) void circle(void) {   /* the caller's frame pointer written over: the frames lead round in a circle, and a way up never ends */
  void *volatile *frame = __builtin_frame_address(0); frame[0] = (void *)frame; segv(); sink++;
}
static __attribute__((noinline)) void in_circle(void) { volatile char *room = __builtin_alloca((size_t)(sink * 0 + 64)); room[0] = 1; circle(); sink += room[0]; }   /* (a frame of a size that runs: found by its pointer alone) */
static void (*const kinds[])(void) = { segv, bus, ill, fpe, abort, nowhere, smashed, smashed_low, misled, in_circle };
static __attribute__((noinline)) int64_t deeper(int64_t kind, int64_t depth) {   /* a frame with storage nobody has written */
  char room[400]; __asm__ volatile("" :: "r"(room) : "memory");
  if (depth > 0) return deeper(kind, depth - 1) + room[0] * 0 + 1;
  no_core(); kinds[kind](); return room[1];
}
/* the kinds as the row above names them, below so many calls of the library's own */
int64_t faults_fail(int64_t kind, int64_t depth) { return deeper(kind, depth); }
/* a callback first, then the fault: the place is that of this call and not of one the callback made */
int64_t faults_after(int64_t (*f)(int64_t), int64_t v, int64_t kind) { int64_t r = f(v); return r + deeper(kind, 2); }
int64_t faults_apply(int64_t (*f)(int64_t), int64_t v) { return f(v) + 1; }
/* a thread of the library's own fails */
static void *thread_main(void *kind) { deeper((int64_t)(intptr_t)kind, 1); return NULL; }
int64_t faults_thread(int64_t kind) { pthread_t t; if (pthread_create(&t, NULL, thread_main, (void *)(intptr_t)kind) != 0) return -1; pthread_join(t, NULL); return 0; }
/* the same some time after the call, which returns at once */
static void *later_main(void *us) { usleep((useconds_t)(intptr_t)us); deeper(0, 1); return NULL; }
int64_t faults_later(int64_t us) { pthread_t t; if (pthread_create(&t, NULL, later_main, (void *)(intptr_t)us) != 0) return -1; pthread_detach(t); return 0; }
/* a handler of the library's own, which goes on behind the fault */
static sigjmp_buf back;
static void mine(int sig) { (void)sig; siglongjmp(back, 1); }
int64_t faults_handled(int64_t kind) {
  static const int sigs[] = { SIGSEGV, SIGBUS, SIGILL, SIGFPE };
  struct sigaction sa, old[4]; memset(&sa, 0, sizeof sa); sa.sa_handler = mine;
  for (int k = 0; k < 4; k++) sigaction(sigs[k], &sa, &old[k]);
  int64_t r = 1; if (sigsetjmp(back, 1) == 0) { kinds[kind](); r = 0; }
  for (int k = 0; k < 4; k++) sigaction(sigs[k], &old[k], NULL);
  return r;
}
/* on a signal stack of the smallest size that is offered (8192 bytes), with nothing below it: what a handler of the runtime's takes has to fit */
int64_t faults_small(int64_t kind, int64_t depth) {
  char *p = mmap(NULL, 3 * 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); mprotect(p, 4096, PROT_NONE);
  stack_t ss, was; memset(&ss, 0, sizeof ss); ss.ss_sp = p + 4096; ss.ss_size = 2 * 4096; sigaltstack(&ss, &was);
  int64_t r = deeper(kind, depth); sigaltstack(&was, NULL); return r;
}
int64_t faults_turn(int64_t v) { static int64_t next = 2; return next > 1 ? next-- : v; }   /* 2 at the first call, then what it is given */
/* names that begin as the runtime's do */
int64_t pa_x_faults_user(int64_t kind) { return deeper(kind, 1); }
int64_t pa68_faults_user(int64_t kind) { return deeper(kind, 1); }
#ifdef ONCE   /* the library libpa68ffifaultsonce: a handler set for one time, which asks what is held back while it runs and goes back to the fault */
static void looks(int sig) {
  static const char right[] = "the library looks at it\n", wrong[] = "the library looks at it, called otherwise than it asked\n";
  sigset_t now; pthread_sigmask(SIG_BLOCK, NULL, &now);
  int as_asked = sigismember(&now, SIGUSR1) == 1 && sigismember(&now, SIGWINCH) == 1 && sigismember(&now, SIGUSR2) == 0 && sigismember(&now, sig) == 0;
  if (write(2, as_asked ? right : wrong, as_asked ? sizeof right - 1 : sizeof wrong - 1) < 0) { }
}
__attribute__((constructor)) static void begins(void) {
  struct sigaction sa; memset(&sa, 0, sizeof sa); sa.sa_handler = looks; sa.sa_flags = SA_RESETHAND | SA_NODEFER; sigaddset(&sa.sa_mask, SIGUSR1);
  sigaction(SIGSEGV, &sa, NULL); sigaction(SIGFPE, &sa, NULL);
}
#endif
#ifdef OWN   /* the library libpa68ffifaultsown: handlers of its own from the start, which end the process their way */
static void ours(int sig) { static const char say[] = "the library has handled it\n"; (void)sig; if (write(2, say, sizeof say - 1) < 0) { } _exit(9); }
__attribute__((constructor)) static void begins(void) { signal(SIGSEGV, ours); signal(SIGFPE, ours); }
#endif
/* calls the address given as its last act, by a jump: the way back that lies on the stack is that of its own call */
__asm__(".text\n\t.globl faults_tail\n\t.type faults_tail, @function\nfaults_tail:\n\t.cfi_startproc\n\tjmp *%rdi\n\t.cfi_endproc\n\t.size faults_tail, .-faults_tail\n");
int64_t faults_raise(int64_t sig) { no_core(); return raise((int)sig); }                 /* the function's own thread */
int64_t faults_kill(int64_t sig) { no_core(); kill(getpid(), (int)sig); sleep(5); return 0; }   /* the process */
int64_t faults_child(int64_t kind) {   /* the child of a fork fails: 1 where it ended by the signal */
  pid_t c = fork(); if (c == 0) { deeper(kind, 0); _exit(0); }
  int st = 0; extern pid_t waitpid(pid_t, int *, int); waitpid(c, &st, 0); return (st & 0x7f) != 0;
}
int64_t faults_late(int64_t kind, int64_t ms) { usleep((useconds_t)ms * 1000); return deeper(kind, 1); }
/* several calls fail at one moment: the last that comes lets all go on */
int64_t faults_together(int64_t kind, int64_t n) { static int come; __atomic_add_fetch(&come, 1, __ATOMIC_SEQ_CST); while (__atomic_load_n(&come, __ATOMIC_SEQ_CST) < n) { } no_core(); return deeper(kind, 1); }
int64_t faults_give(int64_t (*f)(int64_t *), int64_t v) { no_core(); return f((int64_t *)(intptr_t)v); }   /* a name of nothing, for the program itself to use */
int64_t faults_wait(int64_t ms) { usleep((useconds_t)ms * 1000); return 0; }
int64_t faults_overflow(int64_t n) { volatile char room[4096]; room[n & 4095] = 1; return faults_overflow(n + 1) + room[0]; }   /* the stack's end inside a C function */
