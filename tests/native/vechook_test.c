/* vechook_test.c - (review of X172c) the runtime's handler for faults asks the layer of devices first.  A thread with a
   small stack of its own, laid just below an arena of a simulated device's shared memory that lies on the device
   (sim.resident = device), touches the arena while its stack pointer is near the top of its stack: the address lies
   within a mebibyte above the stack pointer, where the runtime's test of the stack (stack_fault in rt/c/pa68par.c) takes
   a fault for the end of the stack.  Asked first, the layer serves it (the granule comes home, the value is read); asked
   after that test, the thread's touch would end the program with status 71 (F-resource-exhaustion).  Then the other way:
   a fault that is no device's and no stack's still ends the program (a child process touches a page of its own that is
   protected and must die by SIGSEGV).  Run by `make check-vec` with PA68_VEC naming a record whose shared memory lies on
   the device, attached before main (PA68_VEC_TUNE=attach=wait); the device needs no verification here: the test maps its
   arena through the sim backend itself, and the layer's hook asks every arena of the sim. */
#define _GNU_SOURCE
#define PA_PROGRAM   /* (the runtime's state is this program's) */
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#include "pa68rt.h"
#include "pa68vec.h"

static const char *pa_pos(int64_t node) { (void)node; return "vechook_test"; }
static unsigned char *arena;
static volatile unsigned char seen;
static void *toucher(void *arg) {   /* its stack pointer lies within a mebibyte below the arena */
  (void)arg;
  unsigned char local[64]; local[0] = 1;
  seen = arena[100] + (unsigned char)(local[0] - 1);
  return NULL;
}
int main(void) {
  pa_init();   /* the runtime's handler for faults (watch_stacks) */
  const char *list = getenv("PA68_VEC");
  if (!list || strncmp(list, "sim:", 4) != 0) { printf("vechook_test: PA68_VEC must name a sim record\n"); return 2; }
  pa_vec_device d[1]; int found = 0;
  if (pa_vec_sim_backend.attach(list + 4, d, 1, &found) != PA_VEC_OK || found != 1) { printf("vechook_test: no device in %s\n", list + 4); return 2; }
  if (pa_x_vec_fault((void *)&found) != 0) { printf("vechook_test: FAIL: the layer claims a fault on the stack\n"); return 1; }
  size_t bytes = (size_t)1 << 18, stack = (size_t)1 << 16;
  arena = pa_vec_sim_backend.shared_map(&d[0], bytes);
  if (!arena) { printf("vechook_test: no arena\n"); return 2; }
  /* the thread's stack in the first free place below the arena whose top lies less than a mebibyte under it */
  unsigned char *below = MAP_FAILED;
  for (size_t off = stack; off + 4096 < ((size_t)1 << 20) && below == MAP_FAILED; off += 4096) {
    below = mmap(arena - off, stack, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (below != MAP_FAILED && below != arena - off) { munmap(below, stack); below = MAP_FAILED; }   /* (a kernel that took the address as a hint) */
  }
  if (below == MAP_FAILED) { printf("vechook_test: no place for a stack within a mebibyte below the arena; nothing was tested\n"); return 2; }
  pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setstack(&a, below, stack);
  pthread_t t;
  if (pthread_create(&t, &a, toucher, NULL) != 0) { printf("vechook_test: no thread\n"); return 2; }
  pthread_join(t, NULL);
  if (seen != 0) { printf("vechook_test: FAIL: the arena read %u where it holds 0\n", seen); return 1; }
  printf("vechook_test: a fault in a device's memory a few bytes above a thread's stack pointer is the layer's: served\n");
  /* a fault that is nobody's still ends the program */
  pid_t c = fork();
  if (c == 0) { unsigned char *p = mmap(NULL, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); seen = p[1]; _exit(0); }
  int st = 0; waitpid(c, &st, 0);
  if (!(WIFSIGNALED(st) && WTERMSIG(st) == SIGSEGV)) { printf("vechook_test: FAIL: a fault of nobody's ended with %#x\n", st); return 1; }
  printf("vechook_test: a fault that is nobody's still ends the program\nvechook_test ok\n");
  return 0;
}
