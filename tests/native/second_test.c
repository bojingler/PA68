/* second_test.c - (V11) the second computation of a loop, as the pool makes it for the word `verify` (loop_second in rt/c/pa68par.c), with the runtime alone.  This text stands for
   the layer: its device gives every iteration behind the first chunk, and it says which are to be computed again.  Held to:

     which    the iterations that the device gave, each once, into a row of the second computation's own; none before them, none into the program's row
     time     what the second computation and the comparison take has stood still for whoever measures the thread's work (an outer loop's iterations, whose cost cuts its rest):
              nearly the whole of it, and never more than has passed; and it never goes back
     lost     the layer finds the device lost: the whole loop again, by the host, into the program's row
     room     without storage for the second row it goes into the program's row, and the layer is told so
     inside   the main thread waits for a loop's second computation and serves the call of another thread, whose routine has a loop, and while it waits for that one's, a third call: the
              third loop ends behind the second.  The layer is told of each loop by the note that it gave for that loop, and each note is given back once, behind everything else.  And
              the third may be one that no device took, whose turn is timed while the second's comparison ends: no more of it has stood still than has passed, or it teaches nothing.
              The test's own flags make each round such a one, whatever the machine is busy with: a load costs time and no round.  Where a thread has no processor for twenty seconds
              the figure is not had, and the last line says so

   Built with the runtime's archives; run with each number of workers (inside: from four on).  Usage: second_test */
#define _GNU_SOURCE
#define PA_PROGRAM   /* (the runtime's state is this program's) */
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "pa68rt.h"
static const char *pa_pos(int64_t node) { (void)node; return "second_test"; }
extern uint8_t pa_vec_on, pa_vec_bodies, pa_vec_verify;
extern void pa_x_dpar_for_dev(pa_dpar_for_args *a, const void *dev, void *row, const void *desc);
extern int64_t pa_x_test_stood(void);
enum { N = 6000, REST_US = 30000 };
/* a loop: its rows, what ran into which, how the layer answers for it; hold: its last iteration waits in the second computation, on a worker, until `go` is set, and says so in `held`.  The
   program's thread begins none of the chunks that were cut before that: they are queued with the last one first, and a worker takes the oldest */
typedef struct { int64_t row[N + 1]; char *own; int given_from, no_room, lost, ended, notes, hold, rest_us, declined; _Atomic int in_row[N + 1], in_own[N + 1], held, go, over; int64_t looked_at, stood_then; } loop;
static loop outer, middle, inner; static const int entry = 1; static int bad, rounds, crossed[2]; static pthread_t program; static loop *asking; static _Atomic int untold;
static int64_t clock_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }
static int64_t value(int64_t k) { return k * k + 7; }
static void fail(const char *what, int64_t k) { if (bad++ < 12) printf("second: round %d: %s (%lld)\n", rounds, what, (long long)k); }
enum { LONG_S = 20 }; static _Atomic int missed;   /* a flag that did not come in so many seconds: which */
static int wait_for(_Atomic int *flag, int which) {   /* 0: nothing more of this round is waited for */
  for (const int64_t until = clock_now() + LONG_S * (int64_t)1000000000; !atomic_load(flag) && !atomic_load(&missed); usleep(50)) if (clock_now() > until) atomic_store(&missed, which);
  return atomic_load(flag); }
static void body(pa_task *t) {
  loop *x = (loop *)t->args; int64_t *r = (int64_t *)(void *)t->results;
  const int holds = x->hold && ((char *)r == x->own || x->declined), here = pthread_equal(pthread_self(), program);
  if (holds && here && t->kind == 2) (void)wait_for(&x->held, 1);
  for (int64_t k = t->index; k <= t->last; k++) {
    pa_task_index = k; r[k - 1] = value(k);
    if (r == x->row) atomic_fetch_add(&x->in_row[k], 1); else if ((char *)r == x->own) atomic_fetch_add(&x->in_own[k], 1); else fail("an iteration into no row of the two", k);
    if (k == N && holds && !here) { atomic_store(&x->held, 1); while (!atomic_load(&x->go)) usleep(50); }   /* (lets_go sets it in every case) */
  }
}
static loop *noted(const void *given, const char *what) { loop *x = (loop *)given; if (x != &outer && x != &middle && x != &inner) { fail(what, 0); fflush(stdout); _exit(1); } if (x->notes != 1) fail(what, x->notes); return x; }
int pa_x_vec_body(void *args, const void *dev, int64_t done, double ns_each, void *r, const void *desc, int64_t **marks, int64_t *count, void *turn, void **given) {
  (void)dev; (void)ns_each; (void)r; (void)desc; (void)marks; (void)count; loop *x = (loop *)((pa_dpar_for_args *)args)->args;
  if (x->declined) { *(int64_t *)turn = 2; return 0; }
  for (int64_t k = done + 1; k <= N; k++) x->row[k - 1] = value(k);
  if (*given) fail("a loop begins with a note", 0);
  x->given_from = (int)done + 1; x->notes++; *given = x; return 1;
}
void pa_x_vec_turn(void *turn, int64_t from, int64_t to, int64_t stood, int ok) { (void)turn; if (stood < 0 || stood > to - from) fail("more of a turn has stood still than has passed", stood); if (!ok) atomic_fetch_add(&untold, 1); }
void pa_x_vec_second_asked(const void *given, int64_t *from, int64_t *to) { loop *x = noted(given, "asked of another loop"); *from = x->given_from; *to = N; x->looked_at = clock_now(); asking = x; }
void *pa_x_vec_second_room(size_t bytes) { if (asking->no_room) return NULL; asking->own = malloc(bytes); if (asking->own) memset(asking->own, 0, bytes); return asking->own; }   /* (asked at once behind the question above) */
void pa_x_vec_second_runs(void *given, int by) { noted(given, "another loop runs")->ended += by < 0; }
void pa_x_vec_second_end(void *given) { loop *x = noted(given, "the note of another loop given back, or twice"); x->notes = 2; if (!x->ended) fail("a note given back before the end", 0); }
int pa_x_vec_second(void *given, pa_dpar_for_args *a, void *r, const void *desc, const char *host, int64_t failed, int64_t to) {
  (void)r; (void)desc; loop *x = noted(given, "another loop is compared");
  if (a->args != (void *)x) fail("the layer is given the note of another loop", 0);
  if (x->ended != 1) fail("the layer compares before the pool is through", x->ended);
  if (failed != 0 || to != N) fail("the layer is told of another loop", failed);
  if (host != (x->no_room ? NULL : x->own)) fail("the layer is given another row", 0);
  for (int64_t k = 1; k <= N; k++) {
    if (atomic_load(&x->in_own[k]) != (!x->no_room && k >= x->given_from)) fail("computed again otherwise than once, or not one that the device gave", k);
    if (atomic_load(&x->in_row[k]) != (k < x->given_from || x->no_room)) fail("the program's row written by the second computation, or not by the first", k);
  }
  for (int64_t k = x->given_from; host && k <= N; k++) if (((const int64_t *)(const void *)host)[k - 1] != value(k)) fail("the second row has another value", k);
  usleep((useconds_t)x->rest_us); return x->lost ? -1 : 0;
}
static void one(loop *x, int without_room, int lose_it, int rest_us, int hold, int declined) {
  x->declined = declined; x->no_room = without_room; x->lost = lose_it; x->rest_us = rest_us; x->hold = hold; x->own = NULL; x->ended = x->notes = 0;
  for (int k = 0; k <= N; k++) { atomic_store(&x->in_row[k], 0); atomic_store(&x->in_own[k], 0); x->row[k] = 0; }
  pa_dpar_for_args a = { body, NULL, x, 1, 1, N, (char *)x->row, sizeof(int64_t), 4 };
  const int64_t stood = pa_x_test_stood(); pa_x_dpar_for_dev(&a, &entry, NULL, NULL);
  const int64_t stands = pa_x_test_stood() - stood; x->stood_then = stood + stands;
  if (stands < (int64_t)rest_us * 1000 || (!hold && stands > clock_now() - x->looked_at)) fail("the time that stood still is not the second computation's", stands);
  if (x->notes != (declined ? 0 : 2)) fail("the layer did not get its note back", x->notes);
  for (int64_t k = 1; k <= N; k++) {
    if (x->row[k - 1] != value(k)) fail("the program's row has another value", k);
    if (lose_it && atomic_load(&x->in_row[k]) != 1 + (k < x->given_from || without_room)) fail("a lost device's loop is not computed again whole", k);
  }
  atomic_store(&x->over, 1);
}
/* a thread that nobody knows asks for the middle loop when the outer one's second computation waits for its last iteration, and one more for the innermost when the middle one's does.  Then the
   middle one goes on, ends, and only then the innermost: that one began later and ends later */
static void run_middle(void *x) { (void)x; one(&middle, 0, 0, 0, 1, 0); }
static void run_inner(void *x) { (void)x; one(&inner, 0, 0, 0, 1, rounds % 2); if (atomic_load(&middle.over)) { crossed[rounds % 2]++; if (inner.stood_then < middle.stood_then) fail("the time that stood still goes back", middle.stood_then - inner.stood_then); } }
static void *ask_inner(void *x) { (void)x; if (wait_for(&middle.held, 1)) pa_x_cb_request(run_inner, NULL); return NULL; }
static void *lets_go(void *x) { (void)x; if (wait_for(&middle.held, 1) && wait_for(&inner.held, 1)) { atomic_store(&middle.go, 1); (void)wait_for(&middle.over, 2); }
  atomic_store(&middle.go, 1); atomic_store(&inner.go, 1); atomic_store(&outer.go, 1); return NULL; }
static void *ask_middle(void *x) { (void)x; if (wait_for(&outer.held, 1)) pa_x_cb_request(run_middle, NULL); return NULL; }
static void inside(void) {
  pthread_t t[3]; void *(*const does[3])(void *) = { ask_middle, ask_inner, lets_go }; loop *all[3] = { &outer, &middle, &inner };
  for (int i = 0; i < 3; i++) { atomic_store(&all[i]->held, 0); atomic_store(&all[i]->go, 0); atomic_store(&all[i]->over, 0); }
  for (int i = 0; i < 3; i++) pthread_create(&t[i], NULL, does[i], NULL);
  one(&outer, 0, 0, 0, 1, 0);
  for (int i = 0; i < 3; i++) { while (pthread_tryjoin_np(t[i], NULL)) { pa_x_cancel_poll(); usleep(100); } }   /* (a call that came behind the loop is served here) */
}
int main(void) {
  setenv("PA68_MEASURE_NS", "1", 1); setenv("PA68_CHUNK_NS", "2000", 1);   /* (the first chunk leaves the device something) */
  const char *w = getenv("PA68_WORKERS"); program = pthread_self();
  pa_init(); pa_vec_on = pa_vec_bodies = pa_vec_verify = 1;
  for (rounds = 1; rounds <= 6; rounds++) one(&outer, rounds % 3 == 1, rounds % 2, REST_US, 0, 0);
  const int first = rounds, many = w && atoi(w) >= 4;
  for (; many && rounds < first + 6 && !bad && !atomic_load(&missed); rounds++) inside();
  if (many && atomic_load(&missed) == 2) fail("no loop ends while one that began in it is under way", 0);
  else if (many && !bad && !atomic_load(&missed) && (crossed[0] != 3 || crossed[1] != 3)) fail("a round in which the third loop did not end behind the second", crossed[0] + crossed[1]);
  if (many && crossed[1] && !atomic_load(&untold) && !bad) fail("no turn was too short for what stood still in it", 0);
  if (bad) { printf("second: %d failures\n", bad); fflush(stdout); _exit(1); }
  if (atomic_load(&missed)) { printf("NOT HAD second: a thread had no processor for %d seconds in round %d of the loops that cross; %d and %d had crossed\n", LONG_S, rounds - first, crossed[0], crossed[1]); fflush(stdout); _exit(0); }
  printf("second: the iterations a device gave, once each and beside the program's row, each loop by its own note, %d and %d that crossed; their time stood still\n", crossed[0], crossed[1]); fflush(stdout); _exit(0);
}
