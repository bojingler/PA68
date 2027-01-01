/* devsteps_test.c - rt/c/pa68vec_steps.h against a model: launches that note their beginning and their end, copies and moves with events of the table's
   own, looks at random moments.  What is held: nothing is counted twice; what has come and stands in the table is counted at the next look, whoever
   made it; a launch that ends takes its places with it, counted once; a full table loses what is new and nothing that it has; an event of the table's own
   is given back once, or stays with its place where the backend records it again.  With the word cuda or opencl: what a backend counts through its double
   (tests/native/fakecuda.c, fakeocl.c), whoever waits */
#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "pa68vec.h"
#include "pa68vec_steps.h"
#define N 4000
typedef struct { int come, noted, counted, gone, dropped, q; } event;   /* gone: its launch has ended it: nobody asks it any more */
static event ev[N]; static int n, bad; static long full[2];   /* how often a table had no place */ static uint64_t x = 88172645463325252ull;
static unsigned r(unsigned k) { x ^= x << 13; x ^= x >> 7; x ^= x << 17; return (unsigned)((x >> 20) % k); }
#define MUST(c, ...) do { if (!(c) && bad++ < 10) { printf("devsteps_test: "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static int over(void *dev, void *e) { (void)dev; event *v = e; MUST(!v->gone && !v->dropped, "event %ld is asked behind its end", (long)(v - ev)); return v->come; }
static void drop(void *dev, void *e) { (void)dev; event *v = e; MUST(!v->dropped, "event %ld is given back twice", (long)(v - ev)); v->dropped = 1; }
static event *fresh(void) { event *v = &ev[n++]; memset(v, 0, sizeof *v); return v; }
static void run(int again, int crowded) {   /* again: the events of the table's own are recorded again, not given back */
  static pa_steps p; typedef struct { event *b, *e; int at[2]; } launch; static launch l[N]; int nl = 0; long due[2] = { 0, 0 };
  static event *stand[N]; int ns = 0;   /* the copies and moves that the table has taken and nobody has seen come */
  steps_init(&p, over, again ? NULL : drop); n = 0;
  while (n < N - 4) {
    unsigned what = r(crowded ? 12 : 8); if (what >= 8) what = what < 10 ? 0 : 2;   /* (crowded: more begins than ends) */
    if (what < 2) {   /* a launch */
      launch *a = &l[nl++]; a->b = fresh(); a->e = fresh();
      int free_ = 0; for (int k = 0; k < PA_STEPS; k++) free_ += p.lent[k].state == 0;
      a->at[0] = steps_note(&p, a->b); a->at[1] = steps_note(&p, a->e); a->b->noted = a->at[0] > 0; a->e->noted = a->at[1] > 0;
      full[0] += free_ < 2;
      MUST(a->b->noted == (free_ > 0) && a->e->noted == (free_ > 1), "a table with %d free places noted %d and %d", free_, a->b->noted, a->e->noted);
    } else if (what == 2) {   /* a copy or a move */
      pthread_mutex_lock(&p.mu); pa_step *s = steps_own(&p, NULL);
      int w = 0; for (int k = 0; k < ns; k++) if (stand[k]->come) { due[0] += stand[k]->q & 1; due[1] += stand[k]->q >> 1; } else stand[w++] = stand[k];   /* (the table counts them now or at its next look) */
      MUST(s || (w == ns && ns == PA_STEPS_OWN), "no place, though %d of %d stand and %d have come", ns, PA_STEPS_OWN, ns - w);
      ns = w; full[1] += !s;
      if (s) { event *v = fresh(); v->q = 1 + (int)r(3); *s = (pa_step){ v, 1, (int8_t)v->q }; stand[ns++] = v; }
      pthread_mutex_unlock(&p.mu);
    } else if (what < 6) {   /* something comes: a launch's end behind its beginning */
      if (nl && r(2)) { launch *a = &l[r((unsigned)nl)]; if (!a->b->come) a->b->come = 1; else a->e->come = 1; }
      else if (ns) stand[r((unsigned)ns)]->come = 1;
    } else if (what == 6) {   /* somebody looks */
      const int q = (int)r(2); const long got = steps_passed(&p, NULL, q);
      for (int k = 0; k < nl; k++) for (int j = 0; j < 2; j++) { event *v = j ? l[k].e : l[k].b; if (v->noted && v->come && !v->counted) { v->counted = 1; due[0]++; } }
      int w = 0; for (int k = 0; k < ns; k++) if (stand[k]->come) { due[0] += stand[k]->q & 1; due[1] += stand[k]->q >> 1; } else stand[w++] = stand[k];
      ns = w; MUST(got == due[q], "count %d is %ld, %ld are due", q, got, due[q]);
    } else if (nl) {   /* a launch whose end has come is seen to by its waiter */
      const int k = (int)r((unsigned)nl); launch *a = &l[k]; if (!a->e->come) continue;
      for (int j = 0; j < 2; j++) { event *v = j ? a->e : a->b; steps_out(&p, &a->at[j]); if (v->noted && !v->counted) { v->counted = 1; due[0]++; } v->gone = 1; }
      l[k] = l[--nl];
    }
  }
  if (again) return;
  int given = 0; for (int k = 0; k < n; k++) given += ev[k].dropped;
  MUST(given > 0, "nothing was given back");
}
static const pa_vec_backend *be; static pa_vec_device *d; static long last[2];
static void came(const char *what, long all, long homes) {   /* since the last call, at once: whatever it was has ended */
  const long a = be->steps(d, 0), h = be->steps(d, 1);
  MUST(a - last[0] == all && h - last[1] == homes, "%s: %ld steps and %ld of moves home, not %ld and %ld", what, a - last[0], h - last[1], all, homes); last[0] = a; last[1] = h;
}
static pa_vec_launch map(void *a, void *r) { pa_vec_launch l; memset(&l, 0, sizeof l); l.skeleton = PA_VEC_MAP1; l.kind = PA_VEC_REAL; l.op = 11; l.a = a; l.r = r; l.to = 8192; l.failed = -1; return l; }
static void backend(int cuda) {   /* (the driver refuses what stands behind the second launch's kernel) */
  const size_t G = (size_t)64 << 10; static pa_vec_device devs[4]; int found = 0; be = cuda ? &pa_vec_cuda_backend : &pa_vec_opencl_backend;
  if (be->attach("", devs, 4, &found) != PA_VEC_OK || found < 1 || devs[0].set_aside) { MUST(0, "the double attaches no device"); return; }
  d = &devs[0]; char *host = calloc(2, G), *A, *R; void *mark = NULL; came("nothing", 0, 0);
  A = be->dev_alloc(d, G); R = be->dev_alloc(d, G); MUST(A && R, "no memory of its own");
  MUST(be->copy(d, A, host, G, 1) == PA_VEC_OK && be->wait(d, 10, NULL) == PA_VEC_OK, "a copy"); came("a copy", 1, cuda);
  if (cuda) {
    char *S = be->shared_map(d, 16 * G); if (!S) { MUST(0, "no shared memory"); return; }
    MUST(be->prefetch(d, S, G, 1) == PA_VEC_OK && be->wait(d, 10, NULL) == PA_VEC_OK, "a move"); came("a move", 1, 0);
    MUST(be->renew(d, S + G, G) == PA_VEC_OK && be->wait(d, 10, NULL) == PA_VEC_OK, "a renewing"); came("a renewing", 1, 0);
    /* (each move home takes 300 ms) a mark outlives a look that is too short, and is ended by the one that sees it, or by limit 0 */
    MUST(be->move_home(d, S, G, &mark) == PA_VEC_OK && mark, "a move home"); int w[3] = { be->moved(d, 0.02, mark), be->moved(d, 0.02, mark), be->moved(d, 10, mark) };
    MUST(w[0] == PA_VEC_LATE && w[1] == PA_VEC_LATE && w[2] == PA_VEC_OK, "a move home, looked at three times: %d %d %d", w[0], w[1], w[2]); came("a move home", 0, 1); mark = NULL;
    MUST(be->move_home(d, S, G, &mark) == PA_VEC_OK && mark && be->moved(d, 0, mark) == PA_VEC_LATE, "a move home given up"); came("one under way", 0, 0);
    MUST(be->wait(d, 10, NULL) == PA_VEC_OK, "the wait behind it"); came("a move home that nobody waited for", 0, 1);
  }
  pa_vec_launch l = map(A, R); MUST(be->launch(d, &l) == PA_VEC_OK && be->wait(d, 30, &l) == PA_VEC_OK, "a launch"); came("a launch", 2, 0);
  l = map(A, R); MUST(be->launch(d, &l) == PA_VEC_REFUSED, "the second launch is refused"); MUST(be->wait(d, 10, NULL) == PA_VEC_OK, "what it had queued"); came("a launch refused behind its kernel", cuda ? 1 : 2, 0);
  l = map(A, R); MUST(be->launch(d, &l) == PA_VEC_OK, "the third"); long n = 0; for (int k = 0; k < 2000 && (n = be->steps(d, 0) - last[0]) < 2; k++) usleep(5000);
  MUST(n == 2, "a launch that nobody waits for: %ld steps", n); came("and once", 2, 0); MUST(be->wait(d, 30, &l) == PA_VEC_OK, "its wait"); came("and not again", 0, 0);
}
int main(int argc, char **argv) {
  if (argc > 1) { backend(!strcmp(argv[1], "cuda")); if (!bad) printf("devsteps_test ok: %s\n", argv[1]); return bad != 0; }
  for (int k = 0; k < 200; k++) run(k & 1, k & 2); MUST(full[0] > 0 && full[1] > 0, "no table was full: %ld, %ld", full[0], full[1]); if (bad) { printf("devsteps_test: %d wrong\n", bad); return 1; } puts("devsteps_test ok"); return 0;
}
