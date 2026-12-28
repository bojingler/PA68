/* nap_test.c - (X281) how a wait for a launch looks for its end (rt/c/pa68vec.h: pa_vec_nap, pa_vec_turn, pa_vec_doze), without a clock: the rule against a table, waits on a
   made clock, and what the nap leaves of the thread's timer slack.
   The made clock adds to a nap what Linux adds with a slack of a microsecond, and to a look what a driver's answer takes.  Held: for launches of 0.1 to 30 ms the end is
   seen a fiftieth of the launch late on the average at most, and six microseconds more; never a twentieth and twelve; a wait of a second looks 1300 times at most, also in slices as
   the layer waits in; and a limit is kept to a tenth of a millisecond */
#include "pa68vec.h"
#include <math.h>
#include <signal.h>
#include <unistd.h>
static int bad;
#define WANT(ok, ...) do { if (!(ok)) { bad++; printf("nap_test: FAIL "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static const double LOOK = 0.6e-6, OVER = 2.4e-6;
/* a wait for a launch that ends at `end`, in calls of `slice` seconds each: when the end was seen; *looks: how often it looked; *late: how far the last call that gave up went beyond its limit */
static double wait_for(double end, double slice, long *looks, double *late) {
  double now = 1.0, since = 0; end += now; *looks = 0; *late = 0;
  for (;;) for (double t0 = now;;) {
    ++*looks; if (now >= end) return now - end;
    now += LOOK; double nap = pa_vec_turn(&since, t0, now, slice);
    if (nap < 0) { *late = fmax(*late, now - t0 - slice); break; }
    if (nap > 0) now += nap + OVER;
  }
}
/* what a signal that comes into the nap finds: it runs on the thread that sleeps */
static volatile sig_atomic_t during;
static void in_the_nap(int s) { (void)s; during = prctl(PR_GET_TIMERSLACK, 0, 0, 0, 0); }
static int slack(void) { return prctl(PR_GET_TIMERSLACK, 0, 0, 0, 0); }
int main(void) {
  static const struct { double waited, nap; } table[] = { { 0, 0 }, { 1e-6, 0 }, { 49.9e-6, 0 }, { 50e-6, 5e-6 }, { 100e-6, 5e-6 }, { 160e-6, 5e-6 }, { 320e-6, 10e-6 }, { 640e-6, 20e-6 }, { 1e-3, 31.25e-6 },
    { 3.2e-3, 100e-6 }, { 16e-3, 500e-6 }, { 32e-3, 1e-3 }, { 33e-3, 1e-3 }, { 1, 1e-3 }, { 100, 1e-3 } };
  for (size_t i = 0; i < sizeof table / sizeof *table; i++) { double n = pa_vec_nap(table[i].waited); WANT(fabs(n - table[i].nap) < 1e-12, "behind %g s a nap of %g s, %g due", table[i].waited, n, table[i].nap); }
  /* the turn: the limit first, a nap never beyond it, the beginning kept */
  double since = 0; WANT(pa_vec_turn(&since, 5.0, 5.00001, 1.0) == 0 && since == 5.0, "the first look does not note when the wait began");
  WANT(fabs(pa_vec_turn(&since, 7.0, 7.0, 0.05) - 1e-3) < 1e-12 && since == 5.0, "a second call begins the wait anew");
  WANT(fabs(pa_vec_turn(&since, 7.0, 7.0498, 0.05) - 2e-4) < 1e-9, "a nap goes beyond the limit"); WANT(pa_vec_turn(&since, 7.0, 7.0501, 0.05) < 0 && pa_vec_turn(&since, 7.0, 7.0000001, 1e-9) < 0, "a limit that has passed is not told");
  static const double ms[] = { 0.1, 0.2, 0.3, 0.6, 1, 1.5, 2, 3, 5, 10, 30 }; long looks; double late;
  for (size_t i = 0; i < sizeof ms / sizeof *ms; i++) {
    double sum = 0, most = 0, l = ms[i] * 1e-3; int n = 1000;
    for (int k = 0; k < n; k++) { double e = l * (0.9 + 0.2 * k / n), x = wait_for(e, 0.05, &looks, &late); sum += x; if (x > most) most = x; }
    WANT(sum / n <= l / 50 + 6e-6, "a launch of %g ms is seen %.1f us late on the average", ms[i], sum / n * 1e6); WANT(most <= l / 20 + 12e-6, "a launch of %g ms is seen %.1f us late", ms[i], most * 1e6);
  }
  double x = wait_for(1.0, 1e9, &looks, &late); WANT(x < 1.1e-3 && looks < 1300, "a wait of a second: %ld looks, seen %.2f ms late", looks, x * 1e3);
  x = wait_for(1.0, 0.05, &looks, &late); WANT(x < 1.1e-3 && looks < 1300 && late < 1e-4, "the same in slices of 50 ms: %ld looks, seen %.2f ms late, a slice %.3f ms too long", looks, x * 1e3, late * 1e3);
  /* the nap's slack: gone behind it, whatever it was */
  int was = slack(); if (was < 0) { printf("NOT HAD nap_test: the thread's timer slack cannot be read here\n"); return bad != 0; }
  static const int set[] = { 0, 123456, 700, 1000, 1001 };
  for (size_t i = 0; i < sizeof set / sizeof *set; i++) { if (set[i]) prctl(PR_SET_TIMERSLACK, (unsigned long)set[i], 0, 0, 0); int due = slack(); pa_vec_doze(5e-6); WANT(slack() == due, "a nap leaves a slack of %d ns, %d before", slack(), due); }
  prctl(PR_SET_TIMERSLACK, 50000UL, 0, 0, 0); signal(SIGALRM, in_the_nap);
  for (int k = 0; k < 20 && during != 1000; k++) { ualarm(20000, 0); pa_vec_doze(0.5); }   /* (the signal ends the nap; one that comes before it finds the slack as it was) */
  WANT(during == 1000, "a thread naps with a slack of %d ns", (int)during);
  printf("nap_test: %d failures\n", bad); return bad != 0;
}
