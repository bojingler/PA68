/* pa68devhelp.c - (X177f) the two terms of co-execution in the host's record, measured by `pa68devices --measure host`
   behind the host's rates (plan/x177_design.md 5.1, 5.2), with the runtime's own pool and simulated device: this unit is
   a program's C text as the C backend writes one (pa68rt.h with PA_PROGRAM), so that the pool is the pool a program has.

   rate.help_at: what calling w idle workers costs, at w + 1 = 1, 2, 4, ... threads up to the units measured (the counts of
   the rates; 0 at one thread).  A helped computation (pa_x_help_claim, pa_x_help_run: the caller and w idle workers called
   singly) of slabs that each take 5 microseconds of the processor and touch no memory, 64 slabs a participant; the
   workers are asleep at each call (a pause of 2 ms before it).  The cost is the run's time less the slabs' time shared by
   w + 1: the helpers' wake-up one by one, the calls, the end.  (X272) In each of 16 rounds one run at every count of
   threads, so that a load of a moment falls on all; the lower quartile of the rounds, in microseconds: a run beside
   programs that hold the processors is only ever longer.
   rate.split_lat: the division's own cost on the simulated device: a + b in binary64, the sim's thread taking the head and
   this thread the tail, less the later of the two parts done alone: what it costs that two threads do it, not what the
   work costs.  (X272) Formed within a round, the two parts right before and behind the divided run (the order turned
   every round), the median of 40 rounds; until then it was the difference of three medians taken at other moments over 24 MB, 0
   or half a millisecond by what else wanted the memory.  The rows are short, 4096 elements, and stay in the caches: on a
   quiet machine the figure of a round is the same for 2 and for a million elements (the hand-over is in the device's part
   alone too, as it is in a device's rate.launch_lat), and beyond the caches it is the memory's.  It is never less than what the launch itself
   takes this thread, which computes nothing meanwhile: a cost of 0 would be a mistake.  A device's record may give its own
   (the 4090's is measured by X177g). */
#define _GNU_SOURCE
#define PA_PROGRAM
#include "pa68rt.h"
#include "pa68vec.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>
#include <unistd.h>
static const char *pa_pos(int64_t node) { (void)node; return "pa68devices"; }
static double help_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
static int help_cmp(const void *x, const void *y) { double a = *(const double *)x, b = *(const double *)y; return a < b ? -1 : a > b; }
static void help_pause(long us) { struct timespec ts = { us / 1000000, (us % 1000000) * 1000 }; nanosleep(&ts, NULL); }
enum { SLAB_US = 5, SLABS_EACH = 64, HELP_ROUNDS = 16, SPLIT_ROUNDS = 40, SPLIT_LEN = 4096 };
static int spin_slab(void *ctx, int64_t i) {   /* 5 microseconds of the processor, no memory */
  (void)ctx; (void)i;
  double until = help_now() + SLAB_US * 1e-6; volatile unsigned x = 0;
  while (help_now() < until) x++;
  return 1;
}
/* the microseconds at 1, 2, 4, ... units threads into list ("0 c2 c4 ..."); -1 where the pool gives no helpers */
int pa_devices_help_at(int units, char *list, size_t cap) {
  char w[24]; snprintf(w, sizeof w, "%d", units < 2 ? 2 : units); setenv("PA68_WORKERS", w, 1);
  pa_init();
  { int r; int c = pa_x_help_claim(); pa_x_help_run(spin_slab, NULL, 1, 0, &r, c >= 0); }   /* the pool's threads made */
  help_pause(100000);
  double run[8][HELP_ROUNDS]; int counts[8], nc = 0;
  for (int t = 2; t <= units && nc < 8; t = t * 2 > units && t < units ? units : t * 2) counts[nc++] = t;
  for (int k = 0; k < HELP_ROUNDS; k++)
    for (int i = 0; i < nc; i++) {
      help_pause(2000);
      double t0 = help_now(); int t = counts[i], c = pa_x_help_claim(), refused = 0;
      if (c < 0) return -1;
      (void)pa_x_help_run(spin_slab, NULL, (int64_t)SLABS_EACH * t, c < t - 1 ? c : t - 1, &refused, 1);
      run[i][k] = help_now() - t0 - (double)SLABS_EACH * SLAB_US * 1e-6;
    }
  size_t at = (size_t)snprintf(list, cap, "0");
  for (int i = 0; i < nc; i++) {
    qsort(run[i], HELP_ROUNDS, sizeof run[i][0], help_cmp);
    long us = lround(run[i][HELP_ROUNDS / 4] * 1e6); if (us < 0) us = 0; if (us > 1000000) us = 1000000;
    if (at + 12 >= cap) return -1;
    at += (size_t)snprintf(list + at, cap - at, " %ld", us);
  }
  return 0;
}
extern int pa_x_vec_real_op(int level, int op, const double *a, const double *b, double s, double *r, size_t n);
static pa_vec_device split_dev; static double *sa, *sb, *sr;
static int split_launch(pa_vec_launch *l, int64_t from, int64_t to) {
  memset(l, 0, sizeof *l);
  l->skeleton = PA_VEC_MAP2; l->kind = PA_VEC_REAL; l->op = 1; l->a = sa; l->b = sb; l->r = sr; l->from = from; l->to = to; l->failed = -1;
  return pa_vec_sim_backend.launch(&split_dev, l);
}
static double split_dev_part(int64_t from, int64_t to) {
  pa_vec_launch l; double t0 = help_now();
  if (split_launch(&l, from, to) != PA_VEC_OK || pa_vec_sim_backend.wait(&split_dev, 10.0, &l) != PA_VEC_OK) return -1;
  return help_now() - t0;
}
static double split_host_part(int64_t from, int64_t to) { double t0 = help_now(); pa_x_vec_real_op(-1, 1, sa + from, sb + from, 0, sr + from, (size_t)(to - from)); return help_now() - t0; }
static double split_median(double *t, int k) { qsort(t, (size_t)k, sizeof *t, help_cmp); return t[k / 2]; }
double pa_devices_split_lat(void) {
  char path[256]; const char *tmp = getenv("TMPDIR"); snprintf(path, sizeof path, "%s/pa68split.%d.rec", tmp && *tmp ? tmp : "/tmp", (int)getpid());
  FILE *f = fopen(path, "w"); if (!f) return -1;
  fprintf(f, "pa68 device record 1\n[device]\nname = the division's cost\nmemory.kinds = M0\nmemory.unified = yes\nmemory.total = 1G\n"
             "binary64 = native\nbinary32.denormals = yes\nbinary32.div = correct\n");
  fclose(f);
  int found = 0, r = pa_vec_sim_backend.attach(path, &split_dev, 1, &found);
  unlink(path);
  if (r != PA_VEC_OK || found < 1) return -1;
  int64_t n = SPLIT_LEN, h = n / 2; double result = -1;
  sa = malloc((size_t)n * 8); sb = malloc((size_t)n * 8); sr = malloc((size_t)n * 8);
  if (sa && sb && sr) {
    for (int64_t i = 0; i < n; i++) { sa[i] = (double)i * 0.25; sb[i] = 0.5; sr[i] = 0; }
    double fig[SPLIT_ROUNDS], own[SPLIT_ROUNDS]; int bad = 0;
    for (int k = 0; k < SPLIT_ROUNDS && !bad; k++) {
      double td = 0, th = 0, tv = 0; help_pause(200);
      for (int q = 0; q < 3 && !bad; q++) switch (k & 1 ? 2 - q : q) {
        case 0: td = split_dev_part(0, h); bad = td < 0; break;
        case 2: th = split_host_part(h, n); break;
        default: {
          pa_vec_launch l; double t0 = help_now();
          if (split_launch(&l, 0, h) != PA_VEC_OK) { bad = 1; break; }
          own[k] = help_now() - t0;
          (void)split_host_part(h, n);
          if (pa_vec_sim_backend.wait(&split_dev, 10.0, &l) != PA_VEC_OK) { bad = 1; break; }
          tv = help_now() - t0;
        }
      }
      fig[k] = tv - (td > th ? td : th);
    }
    if (!bad) { double f = split_median(fig, SPLIT_ROUNDS), least = split_median(own, SPLIT_ROUNDS); result = f > least ? f : least; }
  }
  free(sa); free(sb); free(sr);
  if (pa_vec_sim_backend.detach) pa_vec_sim_backend.detach(&split_dev);
  return result;
}
