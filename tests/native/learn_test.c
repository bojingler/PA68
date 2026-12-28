/* learn_test.c - what a loop learns from its turns (rt/c/pa68vec_learn.h), without a clock: tables of true times are played, and the
   sum of all turns is held to the better side's.  The three rows are an RTX 4090's beside 128 threads (milliseconds; what the model
   had foreseen beside them): a hundred thousand iterations with a thousand marks, a million with a thousand, a million with one.
     --table   prints every line, and what a turn costs in nanoseconds with 1 and with 8 threads on one loop
   The last part has real threads: of all that would ask a side again at one moment one does. */
#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "pa68vec_learn.h"
static int checks, failed, table;
#define CHECK(c, ...) do { checks++; if (!(c)) { failed++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define CARD 1
static double loops[64];   /* (their addresses are the entries) */
static pa_learn_table fresh(uint32_t cap) { return (pa_learn_table){ calloc(cap, sizeof(pa_learnt)), cap }; }
static double draw(uint64_t *x) { *x ^= *x << 13; *x ^= *x >> 7; *x ^= *x << 17; return (double)(*x >> 11) / 9007199254740992.0; }

/* ---- one loop after another turn ---- */
typedef struct { double card, host, card_foreseen, host_foreseen; } times;   /* ms */
typedef times (*life)(int turn, int64_t *n);
typedef struct { double whole, better, middle; int card, asked, moved, wrong, flips; char first[8]; } story;
static int up(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return x < y ? -1 : x > y; }
static double way;   /* what the rows' way to the other side takes, foreseen */
static story play(life f, int turns, double noise, double build, int64_t bytes, uint64_t seed) {
  pa_learn_table t = fresh(256); pa_learn_builder b = { 0 }; story s = { 0 }; double *took = malloc((size_t)turns * sizeof *took); int was = -1, chosen = -1, built = build <= 0;
  for (int k = 0; k < turns; k++) {
    int64_t n = 0; times x = f(k, &n); int asked = 0;
    pa_learn_side side[2] = { { PA_LEARN_HOST, was == 1 ? way * 1e-3 : 0, x.host_foreseen * 1e-3 }, { CARD, was == 1 ? 0 : way * 1e-3, x.card_foreseen * 1e-3 } };
    int c = pa_learn_choose(&t, &loops[0], &loops[0], n, side, 2, &asked); double extra = 0;
    if (c && !built) {
      double gain = side[0].alone * fmax(1, pa_learn_known(&t, &loops[0], pa_learn_size(n), 0)) - side[1].alone;
      if (pa_learn_build(&t, &loops[0], gain, pa_learn_build_price(&b, bytes))) { built = 1; extra = build; pa_learn_built(&b, bytes, build * 1e-3); } else c = 0;
    }
    double one = (c ? x.card : x.host) * (1 + noise * draw(&seed)) * (noise > 0 && draw(&seed) < 0.01 ? 8 : 1);
    pa_learn_turn(&t, &loops[0], &loops[0], n, side[c].side, side[c].alone, one * 1e-3);
    extra += side[c].ahead * 1e3; took[k] = one + extra; s.whole += took[k]; s.better += fmin(x.card, x.host); s.card += c; s.asked += asked; s.moved += was >= 0 && c != was; was = c;
    if (!asked) { s.flips += chosen >= 0 && c != chosen; chosen = c; }
    s.wrong += (c ? x.card : x.host) > 1.02 * fmin(x.card, x.host); if (k < 3) s.first[k] = c ? 'd' : 'h';
  }
  qsort(took, (size_t)turns, sizeof *took, up); s.middle = took[turns / 2]; free(took); free(t.at); return s;
}
static story told(const char *what, story s, int turns) {
  if (table) printf("%-66s %5d turns: first %s, device %4d, asked again %3d, moved %3d; middle %7.3f; whole %9.2f, the better side %9.2f, over it %6.1f %%\n", what, turns, s.first, s.card, s.asked, s.moved, s.middle, s.whole, s.better, 100 * (s.whole / s.better - 1));
  return s;
}
static double cold;   /* what the first turn of a device takes more */
static int cold_at_first(int k) { return k == 0; }
static times row1(int k, int64_t *n) { *n = 100000; return (times){ 2.85 + (cold_at_first(k) ? cold : 0), 0.38, 0.03, 0.38 }; }
static times row2(int k, int64_t *n) { *n = 1000000; return (times){ 4.4 + (cold_at_first(k) ? cold : 0), 3.1, 0.2, 3.1 }; }
static times row3(int k, int64_t *n) { *n = 1000000; return (times){ 0.33 + (cold_at_first(k) ? cold : 0), 3.1, 0.2, 3.1 }; }
static times unseen(int k, int64_t *n) { (void)k; *n = 10000; return (times){ 7.0, 0.08, 0.02, 0.08 }; }   /* no marks; the forecast wrong by 350 times */
static times by_n(int64_t n) { double x = (double)n; return (times){ 0.28 + 2.2e-7 * x, 4e-6 * x, 0.02 + 2e-7 * x, 4e-6 * x }; }   /* the card loses at 10^4, wins at 10^6 */
static times in_turn(int k, int64_t *n) { *n = k & 1 ? 1000000 : 10000; return by_n(*n); }
static times at_random(int k, int64_t *n) { static const int64_t v[5] = { 10000, 30000, 100000, 300000, 1000000 }; uint64_t x = (uint64_t)k * 0x9E3779B97F4A7C15ull + 1; draw(&x); draw(&x); *n = v[(int)(draw(&x) * 5)]; return by_n(*n); }
static times phases(int k, int64_t *n) { *n = 1000000; return (times){ k < 300 || k >= 600 ? 0.33 : 6.0, 3.1, 0.2, 3.1 }; }
static times tie(int k, int64_t *n) { (void)k; *n = 1000000; return (times){ 1.0, 1.0, 0.5, 1.0 }; }
static double burden_card, burden_times; static int burden_known;   /* a load on the host's processors from turn 200 to 299: every host turn takes so many times as long, foreseen or not */
static times burdened(int k, int64_t *n) { double f = k >= 200 && k < 300 ? burden_times : 1; *n = 1000000; return (times){ burden_card, f, 0.3, burden_known ? f : 1 }; }

static void lives(void) {
  static const struct { const char *what; life f; double over41, over1000; } r[] = {
    { "10^5 iterations, 1000 marks: card 2.85, host 0.38", row1, 0.33, 0.05 }, { "10^6 iterations, 1000 marks: card 4.4, host 3.1", row2, 0.05, 0.035 }, { "10^6 iterations, one mark: card 0.33, host 3.1", row3, 0.001, 0.01 } };
  for (int j = 0; j < 3; j++) {
    cold = 0; story a = told(r[j].what, play(r[j].f, 41, 0, 0, 0, 1), 41), b = told(r[j].what, play(r[j].f, 1000, 0, 0, 0, 1), 1000); times x; int64_t n; x = r[j].f(1, &n);
    CHECK(a.middle == fmin(x.card, x.host), "%s: the middle of 41 turns is %g", r[j].what, a.middle);
    CHECK(a.whole <= a.better * (1 + r[j].over41), "%s: 41 turns take %g for %g", r[j].what, a.whole, a.better); CHECK(b.whole <= b.better * (1 + r[j].over1000), "%s: 1000 turns take %g for %g", r[j].what, b.whole, b.better);
  }
  /* what a user sees of a program with one loop of three turns (a build of 25 ms is one of 10 KB) */
  static const struct { double cold, build; const char *sides[3]; } first[] = { { 0, 0, { "ddh", "ddh", "ddd" } }, { 10, 0, { "dhd", "ddh", "ddd" } }, { 0, 25, { "hhh", "hhh", "hhh" } }, { 10, 25, { "hhh", "hhh", "hhh" } } };
  for (int c = 0; c < 4; c++) for (int j = 0; j < 3; j++) {
    char w[128]; cold = first[c].cold; snprintf(w, sizeof w, "three turns%s%s; %.40s", first[c].cold > 0 ? ", the first cold (10 ms)" : "", first[c].build > 0 ? ", a build of 25 ms" : "", r[j].what);
    story s = told(w, play(r[j].f, 3, 0, first[c].build, 10240, 1), 3);
    CHECK(!strcmp(s.first, first[c].sides[j]), "%s: the turns are %s, not %s", w, s.first, first[c].sides[j]);
  }
  cold = 10; story s = told("41 turns, the first cold, a build of 25 ms; the third row", play(row3, 41, 0, 25, 10240, 1), 41); cold = 0;
  CHECK(s.whole <= 2 * (25 + 41 * 0.33) , "the third row with a build: %g", s.whole);
  s = told("no marks, the forecast wrong 350 times: card 7, host 0.08", play(unseen, 1000, 0, 0, 0, 1), 1000); CHECK(s.card <= 3 && s.middle == 0.08, "a forecast wrong by 350 times: %d turns on the device", s.card);
  s = told("10^4 and 10^6 in turn, the card wins at 10^6 alone", play(in_turn, 1000, 0, 0, 0, 1), 1000); CHECK(s.whole <= 1.04 * s.better && s.card >= 498, "sizes by a hundred: %g for %g", s.whole, s.better);
  s = told("10^4 to 10^6 at random", play(at_random, 1000, 0, 0, 0, 1), 1000); CHECK(s.whole <= 1.04 * s.better, "sizes at random: %g for %g", s.whole, s.better);
  for (uint64_t seed = 1; seed <= 20; seed++) { s = play(in_turn, 1000, 0.3, 0, 0, seed * 7919); if (seed == 1) told("sizes in turn, noise to 30 %, one turn in a hundred eight times", s, 1000); CHECK(s.wrong <= 25, "noise, seed %d: %d turns on the worse side", (int)seed, s.wrong); }
  s = told("sizes by a hundred, a way of the rows of 0.5 ms", (way = 0.5, play(in_turn, 1000, 0, 0, 0, 1)), 1000); way = 0;
  s = told("the card 0.33, 6 from turn 300, 0.33 again from 600", play(phases, 1000, 0, 0, 0, 1), 1000); CHECK(s.whole <= 1161 + 2 * 5.67 + 32 * (6 - 3.1) / 3.1 * 2.77 + 0.032 * 1161, "phases: %g for %g", s.whole, s.better);   /* (two turns that find it out, the wait until the card is asked again, three per cent) */
  for (uint64_t seed = 1; seed <= 20; seed++) { s = play(tie, 1000, 0.05, 0, 0, seed * 104729); if (seed == 1) told("a tie, noise to 5 %", s, 1000); CHECK(s.flips <= 2, "a tie, seed %d: the choice changed %d times, asking apart", (int)seed, s.flips);
    way = 0.5; s = play(tie, 1000, 0.05, 0, 0, seed * 104729); way = 0; if (seed == 1) told("the same, a way of the rows of 0.5 ms", s, 1000); CHECK(s.moved * 0.5 <= 0.04 * s.better, "a tie, seed %d: %d times over a way of half a turn", (int)seed, s.moved); }
}

/* ---- a load on the host that comes and goes: 100 turns of the host take three times as long.  Behind it the host is asked again when that costs
   a thirty-second: at the worst (the device's turn the square root of three of the host's) that is 32 (sqrt 3 - 1)^2, 17 turns of the host's, lost.  Where the forecast knows the load, nothing has to be learnt ---- */
static void burdens(void) {
  static const double card[] = { 0.7, 1.2, 1.5, 1.732, 2.0, 2.5, 2.9, 3.5 }; double worst = 0;
  for (int known = 0; known < 2; known++) for (int j = 0; j < 8; j++) {
    burden_card = card[j]; burden_known = known; burden_times = 1; story b = play(burdened, 1000, 0, 0, 0, 1); burden_times = 3; story a = play(burdened, 1000, 0, 0, 0, 1);
    double behind = (a.whole - b.whole) - (a.better - b.better); char w[128]; snprintf(w, sizeof w, "host 1, three times that for 100 turns%s; card %.2f", known ? ", foreseen" : "", card[j]); told(w, a, 1000);
    if (table) printf("%66s lost by the load and behind it, over what the same turns lose without one: %.1f turns of the host's\n", "", behind);
    if (!known && behind > worst) worst = behind;
    CHECK(behind <= (known ? 8 : 32 * (sqrt(3) - 1) * (sqrt(3) - 1) + 2 * 2.5), "%s: %g lost behind the load", w, behind);
  }
  if (table) printf("the worst: %.1f\n", worst);
}

/* ---- eight tasks in the same loop: the device takes one launch after the other, the host's workers are shared by the tasks that compute there ---- */
static void eight(int foreseen, double card, double host, double limit) {
  enum { T = 8 }; pa_learn_table t = fresh(256); double free_at = 0, until[T] = { 0 }, now = 0, queued[T]; int side[T], left = 8 * 300, onhost = 0, asked = 0, oncard = 0; double foresaw[T], took[T]; for (int q = 0; q < T; q++) side[q] = -1;
  double last = 0;
  while (1) {
    int q = -1; for (int j = 0; j < T; j++) if (until[j] >= 0 && (q < 0 || until[j] < until[q])) q = j;
    if (q < 0) break;
    now = until[q];
    if (side[q] >= 0) { pa_learn_turn(&t, &loops[0], &loops[0], 1000000, side[q] ? CARD : 0, foresaw[q] * 1e-3, took[q] * 1e-3); if (!side[q]) onhost--; last = now; }
    if (left-- <= 0) { until[q] = -1; side[q] = -1; continue; }
    int again = 0; double wait = free_at > now ? free_at - now : 0; pa_learn_side s[2] = { { 0, 0, host * (foreseen ? 1 + onhost : 1) * 1e-3 }, { CARD, wait * 1e-3, 0.3e-3 } };
    int c = pa_learn_choose(&t, &loops[0], &loops[0], 1000000, s, 2, &again); asked += again; side[q] = c; queued[q] = now;
    if (c) { foresaw[q] = 0.3; took[q] = card; free_at = now + wait + card; until[q] = free_at; oncard++; }   /* (what it waited behind the others is taken off: the load has it) */
    else { onhost++; foresaw[q] = s[0].alone * 1e3; took[q] = host * onhost; until[q] = now + took[q]; }
  }
  /* the best that a fixed rule could: k tasks for ever on the device, the others on the host */
  double best = 1e30; for (int k = 0; k <= T; k++) { double rate = (k ? 1 / card : 0) + (k < T ? 1 / host : 0), x = 2400 / rate; if (x < best) best = x; }
  if (table) printf("eight tasks, 2400 turns%s: card %.2f, host %.2f: %7.1f ms, both sides without a pause %7.1f; %d on the device, asked again %d\n", foreseen ? ", the host's load foreseen" : "", card, host, last, best, oncard, asked);
  CHECK(last <= limit * best, "eight tasks: %g for %g", last, best); (void)queued; free(t.at);
}

/* ---- the build's price ---- */
static void builds(void) {
  pa_learn_builder b = { 0 }; double p = pa_learn_build_price(&b, 10240);
  CHECK(fabs(p - 0.025) < 1e-9, "the start value: %g", p); pa_learn_built(&b, 10240, 0.001);   /* (the driver had it: 25 times less) */
  CHECK(fabs(pa_learn_build_price(&b, 10240) - 0.001) < 1e-6, "a first build that is far off is believed at once: %g", pa_learn_build_price(&b, 10240));
  pa_learn_built(&b, 10240, 0.025); CHECK(fabs(pa_learn_build_price(&b, 10240) - 0.013) < 1e-6, "then the mean of two: %g", pa_learn_build_price(&b, 10240));
  pa_learn_builder c = { 0 }; pa_learn_built(&c, 20480, 0.1); CHECK(fabs(pa_learn_build_price(&c, 10240) - 0.0375) < 1e-6, "a first build twice as long: the mean with the start value: %g", pa_learn_build_price(&c, 10240));
  pa_learn_table t = fresh(64); int at = -1; for (int k = 0; k < 100 && at < 0; k++) if (pa_learn_build(&t, &loops[1], 0.0028, 0.08)) at = k;
  CHECK(at == 28, "a build of 80 ms for 2.8 a turn: at turn %d", at); CHECK(pa_learn_build(&t, &loops[2], 1.0, 0.2), "a long turn builds at once"); CHECK(!pa_learn_build(&t, &loops[2], -1.0, 0.2), "a loss builds nothing");
  CHECK(pa_learn_build(&t, &loops[2], 0.001, 0.0), "a text that is there costs nothing"); CHECK(!pa_learn_build(&t, &loops[1], 0.0028, 0.08), "what was lost is paid by the build"); free(t.at);
}

/* ---- what a new list of routines, a new size and a full table begin with ---- */
static void begins(void) {
  pa_learn_table t = fresh(256); const void *body = &loops[3], *list = &loops[4], *other = &loops[5]; int64_t n = 1 << 20;
  CHECK(pa_learn_start(&t, list, body, pa_learn_size(n), CARD) == 1, "nothing known: 1");
  pa_learn_turn(&t, list, body, n, CARD, 1, 5); CHECK(pa_learn_known(&t, list, pa_learn_size(n), CARD) == 1, "one turn that disappoints is not believed"); pa_learn_turn(&t, list, body, n, CARD, 1, 6);
  CHECK(pa_learn_known(&t, list, pa_learn_size(n), CARD) == 5, "the lesser of two: %g", pa_learn_known(&t, list, pa_learn_size(n), CARD)); CHECK(pa_learn_start(&t, other, body, pa_learn_size(n), CARD) == 6, "another list begins with what the loop learnt last");
  CHECK(pa_learn_start(&t, list, body, pa_learn_size(n * 100), CARD) == 5, "another size with the nearest"); CHECK(pa_learn_start(&t, other, other, pa_learn_size(n), CARD) == 1, "another loop with nothing");
  pa_learn_turn(&t, list, body, n, 0, 1, 0.5); pa_learn_turn(&t, list, body, n, 0, 1, 0.5); CHECK(pa_learn_known(&t, list, pa_learn_size(n), 0) == 0.5 && pa_learn_start(&t, list, body, pa_learn_size(n * 100), 0) == 1, "what went well at one size is no evidence for another");
  pa_learn_turn(&t, list, body, n, CARD, 1, 0.8); CHECK(fabs(pa_learn_known(&t, list, pa_learn_size(n), CARD) - 0.8) < 1e-6, "what gets better counts at once"); free(t.at);
  for (int64_t x = 1, k = 0; k < 31; x *= 4, k++) CHECK(pa_learn_size(x) == k && pa_learn_size(x + 3 * x - 1) == k, "the size of %lld", (long long)x);
  CHECK(pa_learn_size(INT64_MAX) == 31 && pa_learn_size(0) == 0, "the sizes at the ends");
  pa_learn_table f = fresh(4); for (int j = 0; j < 4; j++) pa_learn_turn(&f, &loops[10 + j], &loops[10 + j], n, CARD, 1, 9);
  pa_learn_side s[2] = { { 0, 0, 1 }, { CARD, 0, 0.5 } }, w[2] = { { 0, 0, 1 }, { CARD, 0, 0.8 } }; int asked;
  CHECK(pa_learn_choose(&f, &loops[20], &loops[20], n, s, 2, &asked) == 1 && pa_learn_choose(&f, &loops[20], &loops[20], n, w, 2, &asked) == 0, "a full table: the model alone, at its margin"); free(f.at);
}
/* ---- the rows' way counts there and back: a turn of the card is thought to lose 0.5 (the way) + 1.3 - 1, and the way back 0.5: asked behind 32 times 1.3 ---- */
static void ways(void) {
  pa_learn_table t = fresh(256); const void *e = &loops[8]; int64_t n = 1000000; int asked; pa_learn_side s[2] = { { 0, 0, 1 }, { CARD, 0.5, 0.1 } };
  for (int k = 0; k < 2; k++) { pa_learn_turn(&t, e, e, n, CARD, 0.1, 1.3); pa_learn_turn(&t, e, e, n, 0, 1, 1); }
  int c = pa_learn_choose(&t, e, e, n, s, 2, &asked), at = -1; CHECK(c == 0 && !asked, "the host has the loop");
  for (int k = 1; k < 100 && at < 0; k++) { pa_learn_turn(&t, e, e, n, 0, 1, 1); c = pa_learn_choose(&t, e, e, n, s, 2, &asked); if (asked) at = k; }
  CHECK(at >= 36 && at <= 42, "asked behind %d turns", at); free(t.at);
}
/* ---- several devices and ways: the load decides between equal ones, and a side that learnt it is slow leaves the loop to the next ---- */
static void several(void) {
  pa_learn_table t = fresh(256); const void *e = &loops[6]; int64_t n = 1000000; int asked; pa_learn_side s[4] = { { 0, 0, 3 }, { 1, 0, 0.5 }, { 2, 0.1, 0.5 }, { 3, 0, 0.55 } };
  CHECK(pa_learn_choose(&t, e, e, n, s, 4, &asked) == 1, "the least forecast"); pa_learn_turn(&t, e, e, n, 1, 0.5, 2.0); pa_learn_turn(&t, e, e, n, 1, 0.5, 2.0);
  int c = pa_learn_choose(&t, e, e, n, s, 4, &asked); CHECK(c == 3 && !asked, "the next device, not the host: %d", c); s[3].ahead = 5; c = pa_learn_choose(&t, e, e, n, s, 4, &asked); CHECK(c == 2, "the first device's copies where the next is loaded: %d", c); free(t.at);
}

/* ---- real threads on one loop: every account is exchanged once ---- */
static double ns(void) { struct timespec x; clock_gettime(CLOCK_MONOTONIC, &x); return (double)x.tv_sec * 1e9 + (double)x.tv_nsec; }
static pa_learn_table shared; static _Atomic int64_t asks; static double between; static _Atomic int64_t inside; static int ROUNDS = 200000;
static void *worker(void *arg) {
  pa_learn_side s[2] = { { 0, 0, 1e-3 }, { CARD, 0, 0.1e-3 } }; (void)arg;
  double sum = 0; for (int k = 0; k < ROUNDS; k++) { if (between > 0) { double t = ns(); while (ns() - t < between) ; } int again; double t = between > 0 ? ns() : 0; int c = pa_learn_choose(&shared, &loops[7], &loops[7], 1000000, s, 2, &again); atomic_fetch_add(&asks, again); pa_learn_turn(&shared, &loops[7], &loops[7], 1000000, s[c].side, s[c].alone, c ? 4e-3 : 1e-3); if (between > 0) sum += ns() - t; }
  atomic_fetch_add(&inside, (int64_t)sum); return NULL;
}
static void threads(void) {
  for (int m = 1; m <= 8; m *= 8) {
    pthread_t h[8]; shared = fresh(4096); atomic_store(&asks, 0); double t = ns(); for (int k = 0; k < m; k++) pthread_create(&h[k], NULL, worker, NULL); for (int k = 0; k < m; k++) pthread_join(h[k], NULL); t = ns() - t;
    int64_t taken = atomic_load(&pa_learn_place(&shared, &loops[7], pa_learn_size(1000000), PA_LEARN_LOOP, 0)->at); double most = (double)taken * 1e-9 / (32 * 3e-3) + 1;
    if (table) printf("%d thread%s on one loop: %.0f ns a turn; asked again %lld times, at most %.0f are due\n", m, m > 1 ? "s" : "", t / ROUNDS, (long long)atomic_load(&asks), most);
    CHECK((double)atomic_load(&asks) <= most, "%d threads: a side was asked %lld times where %g were due", m, (long long)atomic_load(&asks), most); CHECK(atomic_load(&asks) > most / 4, "%d threads: asked %lld times only", m, (long long)atomic_load(&asks)); free(shared.at);
  }
  for (int m = 1; table && m <= 8; m *= 8) {   /* what a turn pays in a loop of 20 microseconds, the clock's two reads of this measure in it */
    pthread_t h[8]; shared = fresh(4096); atomic_store(&inside, 0); between = 2e4; ROUNDS = 20000; for (int k = 0; k < m; k++) pthread_create(&h[k], NULL, worker, NULL); for (int k = 0; k < m; k++) pthread_join(h[k], NULL);
    printf("%d thread%s, 20 microseconds between the turns: %.0f ns a turn\n", m, m > 1 ? "s" : "", (double)atomic_load(&inside) / m / ROUNDS); free(shared.at);
  }
}
int main(int argc, char **argv) {
  table = argc > 1 && !strcmp(argv[1], "--table");
  lives(); burdens(); eight(0, 0.33, 3.1, 1.15); eight(1, 0.33, 3.1, 1.15); eight(0, 2.0, 1.0, 1.25); eight(1, 2.0, 1.0, 1.25); builds(); begins(); ways(); several(); threads();
  printf("learn: %d checks, %d failed\n", checks, failed); return failed != 0;
}
