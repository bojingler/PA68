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
   The recursions are C functions with a frame of a few kilobytes: the C compiler probes larger frames itself. */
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

int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  setvbuf(stdout, NULL, _IONBF, 0);
  pa_init(); pa_pos_hook = hook_pos;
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
  fprintf(stderr, "usage: stackend_test main-recurse|main-near|main-above|main-touch|worker-recurse|worker-touch|inplace-recurse|fiber-recurse|fiber-touch\n");
  return 2;
}
