/* sched_lost_test.c - (the review of X177d, O1, O2) the scheduler's lines of a loss, without a program: two threads meet the loss
   of one device at once and each asks the collector (a live() of the test's) while the other is inside its own question, so
   that nothing of one loss may come between the lines of the other: a block each, lost-begin to lost-end, never a beginning
   inside an open loss.  And a device the scheduler does not plan (memory of its own) writes no loss lines at all (it wrote an
   end with no beginning).  Linked with the scheduler's object and the records' alone; the collector's two entries the
   scheduler asks are the test's.  Usage: sched_lost_test LOG (the scheduler's log is written there and read back). */
#include "pa68vec.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

void (*pa_vec_sim_say)(const char *line);
void pa68_gc_domain_stats(int32_t d, int64_t *out) { (void)d; for (int i = 0; i < 10; i++) out[i] = 0; }
int32_t pa68_gc_in_use(const void *p) { (void)p; return 1; }

static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static int arrived, met; static __thread int asked;
/* the collector's answer: each thread's first question waits (at most five seconds) until the other thread asks too */
static int live(const void *p, size_t n) {
  (void)p; (void)n;
  if (asked++) return 0;
  struct timespec until; clock_gettime(CLOCK_REALTIME, &until); until.tv_sec += 5;
  pthread_mutex_lock(&mu);
  if (++arrived == 2) { met = 1; pthread_cond_broadcast(&cv); }
  while (arrived < 2 && pthread_cond_timedwait(&cv, &mu, &until) == 0) ;
  pthread_mutex_unlock(&mu);
  return 0;
}
static pa_vec_device devices[2];
static void *meet(void *x) { (void)x; return (void *)(intptr_t)pa_sched_lost(&devices[0], live); }
static int lines_of(const char *path, char lines[][64], int max) {
  FILE *f = fopen(path, "r"); char b[1300]; int n = 0;
  if (!f) return -1;
  while (fgets(b, sizeof b, f)) if (!strncmp(b, "pa68 sched: lost-", 17) && n < max) { snprintf(lines[n], 64, "%.63s", b + 12); lines[n][strcspn(lines[n], " \n")] = 0; n++; }
  fclose(f); return n;
}
int main(int argc, char **argv) {
  if (argc != 2) { fprintf(stderr, "usage: sched_lost_test LOG\n"); return 2; }
  setenv("PA68_VEC_LOG", argv[1], 1);
  static const pa_vec_backend be = { .word = "test" };
  const pa_vec_backend *bes[2] = { &be, &be };
  int32_t domain[2] = { 2, 0 };   /* (the second device: memory of its own, no domain: the scheduler does not plan it) */
  for (int i = 0; i < 2; i++) { devices[i].budget = 1 << 20; devices[i].granule = 65536; snprintf(devices[i].library, sizeof devices[i].library, "test"); }
  pa_sched_adopt(2, devices, bes, domain, 0, 1, 1, 1.5, NULL, 0, 2, 1 << 20, 0);
  static char arena[1 << 20] __attribute__((aligned(65536)));
  pa_sched_arena(&devices[0], arena, sizeof arena, 1);
  pa_sched_block(arena + 64, 4096, NULL, &devices[0], 2, PA_BLOCK_NEW);
  pthread_t t[2];
  for (int i = 0; i < 2; i++) pthread_create(&t[i], NULL, meet, NULL);
  for (int i = 0; i < 2; i++) pthread_join(t[i], NULL);
  int bad = 0;
  if (!met) { fprintf(stderr, "sched_lost_test: the two losses did not meet in the collector's question (nothing is tried)\n"); bad = 1; }
  char got[16][64]; int n = lines_of(argv[1], got, 16), open = 0, begins = 0;
  for (int i = 0; i < n; i++) {
    if (!strcmp(got[i], "lost-begin")) { if (open) { fprintf(stderr, "sched_lost_test: line %d: a loss begins inside another (the lines of two losses interleave)\n", i + 1); bad = 1; } open = 1; begins++; }
    else if (!strcmp(got[i], "lost-end")) { if (!open) { fprintf(stderr, "sched_lost_test: line %d: a loss ends that has not begun\n", i + 1); bad = 1; } open = 0; }
  }
  if (begins != 2) { fprintf(stderr, "sched_lost_test: %d losses in the log, two expected\n", begins); bad = 1; }
  int r = pa_sched_lost(&devices[1], live), m = lines_of(argv[1], got, 16);   /* (O1) a device the scheduler does not plan */
  if (r != 0 || m != n) { fprintf(stderr, "sched_lost_test: a device the scheduler does not plan: %d lines of a loss, answer %d\n", m - n, r); bad = 1; }
  if (!bad) printf("sched_lost_test: two losses at once, two blocks; a device not planned, no line\n");
  return bad;
}
