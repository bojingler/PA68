/* learn_test.c - what a loop learns from its turns (rt/c/pa68vec_learn.h), and how its first iterations are measured (rt/c/pa68par_look.h), without a clock: tables of true times are played, and the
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
#include "pa68par_look.h"
#define CHOOSE(t, e, l, n, s, m, a) pa_learn_choose (t, e, l, n, s, m, a, 0)
#define TURN(t, e, l, n, side, f, x) pa_learn_turn (t, e, l, n, side, 0, f, x, 0)
static int checks, failed, table;
#define CHECK(c, ...) do { checks++; if (!(c)) { failed++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define CARD 1
static double loops[64];   /* (their addresses are the entries) */
static pa_learn_table fresh(uint32_t cap) { return (pa_learn_table){ calloc(cap, sizeof(pa_learnt)), cap }; }
static int near(double x, double y) { return fabs(x - y) <= 0.011 * fabs(y); }   /* (a factor is kept to one per cent) */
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
    int c = CHOOSE(&t, &loops[0], &loops[0], n, side, 2, &asked); double extra = 0; const int chose = c;
    if (c && !built) {
      double gain = side[0].alone * fmax(1, pa_learn_known(&t, &loops[0], pa_learn_size(n), 0)) - side[1].alone;
      if (pa_learn_build(&t, &loops[0], 3, gain, pa_learn_build_price(&b, bytes, PA_LEARN_BUILD_START))) { built = 1; extra = build; pa_learn_built(&b, bytes, PA_LEARN_BUILD_START, build * 1e-3); } else c = 0;
    }
    double one = (c ? x.card : x.host) * (1 + noise * draw(&seed)) * (noise > 0 && draw(&seed) < 0.01 ? 8 : 1);
    pa_learn_turn(&t, &loops[0], &loops[0], n, side[c].side, side[c].k, side[c].alone, one * 1e-3, asked && c == chose); if (asked && c != chose) pa_learn_ended(&t, &loops[0], n, side[chose].side);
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
    { "10^5 iterations, 1000 marks: card 2.85, host 0.38", row1, 0.33, 0.05 }, { "10^6 iterations, 1000 marks: card 4.4, host 3.1", row2, 0.05, 0.035 }, { "10^6 iterations, one mark: card 0.33, host 3.1", row3, 0.001, 0.03 } };   /* (three per cent: the host is asked again at 32 of its losses) */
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
  for (uint64_t seed = 1; seed <= 20; seed++) { s = play(tie, 1000, 0.05, 0, 0, seed * 104729); if (seed == 1) told("a tie, noise to 5 %", s, 1000); CHECK(s.flips <= 6, "a tie, seed %d: the choice changed %d times, asking apart", (int)seed, s.flips);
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
  enum { T = 8 }; pa_learn_table t = fresh(256); double free_at = 0, until[T] = { 0 }, now = 0, queued[T]; int side[T], again[T] = { 0 }, left = 8 * 300, onhost = 0, asked = 0, oncard = 0; double foresaw[T], took[T]; for (int q = 0; q < T; q++) side[q] = -1;
  double last = 0;
  while (1) {
    int q = -1; for (int j = 0; j < T; j++) if (until[j] >= 0 && (q < 0 || until[j] < until[q])) q = j;
    if (q < 0) break;
    now = until[q];
    if (side[q] >= 0) { pa_learn_turn(&t, &loops[0], &loops[0], 1000000, side[q] ? CARD : 0, 0, foresaw[q] * 1e-3, took[q] * 1e-3, again[q]); if (!side[q]) onhost--; last = now; }
    if (left-- <= 0) { until[q] = -1; side[q] = -1; continue; }
    double wait = free_at > now ? free_at - now : 0; pa_learn_side s[2] = { { 0, 0, host * (foreseen ? 1 + onhost : 1) * 1e-3 }, { CARD, wait * 1e-3, 0.3e-3 } };
    int c = CHOOSE(&t, &loops[0], &loops[0], 1000000, s, 2, &again[q]); asked += again[q]; side[q] = c; queued[q] = now;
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
  pa_learn_builder b = { 0 }; double p = pa_learn_build_price(&b, 10240, PA_LEARN_BUILD_START);
  CHECK(fabs(p - 0.025) < 1e-9, "the start value: %g", p); pa_learn_built(&b, 10240, PA_LEARN_BUILD_START, 0.001);   /* (the driver had it: 25 times less) */
  CHECK(fabs(pa_learn_build_price(&b, 10240, PA_LEARN_BUILD_START) - 0.001) < 1e-6, "a first build that is far off is believed at once: %g", pa_learn_build_price(&b, 10240, PA_LEARN_BUILD_START));
  pa_learn_built(&b, 10240, PA_LEARN_BUILD_START, 0.025); CHECK(fabs(pa_learn_build_price(&b, 10240, PA_LEARN_BUILD_START) - 0.013) < 1e-6, "then the mean of two: %g", pa_learn_build_price(&b, 10240, PA_LEARN_BUILD_START));
  pa_learn_builder c = { 0 }; pa_learn_built(&c, 20480, PA_LEARN_BUILD_START, 0.1); CHECK(fabs(pa_learn_build_price(&c, 10240, PA_LEARN_BUILD_START) - 0.0375) < 1e-6, "a first build twice as long: the mean with the start value: %g", pa_learn_build_price(&c, 10240, PA_LEARN_BUILD_START));
  pa_learn_table t = fresh(64); int at = -1; for (int k = 0; k < 100 && at < 0; k++) if (pa_learn_build(&t, &loops[1], 3, 0.0028, 0.08)) at = k;
  CHECK(at == 28, "a build of 80 ms for 2.8 a turn: at turn %d", at); CHECK(pa_learn_build(&t, &loops[2], 3, 1.0, 0.2), "a long turn builds at once"); CHECK(!pa_learn_build(&t, &loops[2], 3, -1.0, 0.2), "a loss builds nothing");
  CHECK(pa_learn_build(&t, &loops[2], 3, 0.001, 0.0), "a text that is there costs nothing"); CHECK(!pa_learn_build(&t, &loops[1], 3, 0.0028, 0.08), "what was lost is paid by the build");
  at = -1; for (int k = 0; k < 100 && at < 0; k++) if (pa_learn_build(&t, &loops[1], 4, 0.0028, 0.08)) at = k;
  CHECK(at == 28, "another device begins anew: at turn %d", at); CHECK(!pa_learn_build(&t, &loops[1], 5, 0.07, 0.08) && !pa_learn_build(&t, &loops[1], 4, 0.07, 0.08), "each device has an account of its own");
  CHECK(pa_learn_build(&t, &loops[1], 5, 0.02, 0.08) && !pa_learn_build(&t, &loops[1], 4, 0.02, 0.08), "a build for one device empties the accounts of all"); CHECK(!pa_learn_ready(&t, &loops[1], 3), "a text is there before it was built"); pa_learn_make_ready(&t, &loops[1], 3);
  CHECK(pa_learn_ready(&t, &loops[1], 3) && !pa_learn_ready(&t, &loops[1], 4) && !pa_learn_ready(&t, &loops[2], 3), "a text is there for the device and the loop it was built for"); free(t.at);
  pa_learn_builder d = { 0 }; CHECK(pa_learn_build_price(&d, 10240, 0) == 0, "a device that builds for nothing"); pa_learn_built(&d, 10240, 0, 1.0); CHECK(pa_learn_build_price(&d, 10240, 0) == 0, "and learns no price");
}

/* ---- what a new list of routines, a new size and a full table begin with ---- */
static void begins(void) {
  pa_learn_table t = fresh(256); const void *body = &loops[3], *list = &loops[4], *other = &loops[5]; int64_t n = 1 << 20;
  CHECK(pa_learn_start(&t, list, body, pa_learn_size(n), CARD) == 1, "nothing known: 1");
  TURN(&t, list, body, n, CARD, 1, 5); CHECK(pa_learn_known(&t, list, pa_learn_size(n), CARD) == 1, "one turn that disappoints is not believed"); TURN(&t, list, body, n, CARD, 1, 6);
  CHECK(near(pa_learn_known(&t, list, pa_learn_size(n), CARD), 5), "the lesser of two: %g", pa_learn_known(&t, list, pa_learn_size(n), CARD)); CHECK(near(pa_learn_start(&t, other, body, pa_learn_size(n), CARD), 6), "another list begins with what the loop learnt last");
  CHECK(near(pa_learn_start(&t, list, body, pa_learn_size(n * 100), CARD), 5), "another size with the nearest"); CHECK(pa_learn_start(&t, other, other, pa_learn_size(n), CARD) == 1, "another loop with nothing");
  TURN(&t, list, body, n, 0, 1, 0.5); TURN(&t, list, body, n, 0, 1, 0.5); CHECK(pa_learn_known(&t, list, pa_learn_size(n), 0) == 0.5 && pa_learn_start(&t, list, body, pa_learn_size(n * 100), 0) == 1, "what went well at one size is no evidence for another");
  TURN(&t, list, body, n, CARD, 1, 0.8); CHECK(pa_learn_known(&t, list, pa_learn_size(n), CARD) > 3, "one good turn of the side that has the loop is one of its turns: %g", pa_learn_known(&t, list, pa_learn_size(n), CARD));
  pa_learn_turn(&t, list, body, n, CARD, 0, 1, 0.8, 1); CHECK(near(pa_learn_known(&t, list, pa_learn_size(n), CARD), 0.8), "a try that is better counts at once"); free(t.at);
  for (int64_t x = 1, k = 0; k < 31; x *= 4, k++) CHECK(pa_learn_size(x) == k && pa_learn_size(x + 3 * x - 1) == k, "the size of %lld", (long long)x);
  CHECK(pa_learn_size(INT64_MAX) == 31 && pa_learn_size(0) == 0, "the sizes at the ends");
  pa_learn_table f = fresh(4); for (int j = 0; j < 4; j++) TURN(&f, &loops[10 + j], &loops[10 + j], n, CARD, 1, 9);
  pa_learn_side s[2] = { { 0, 0, 1 }, { CARD, 0, 0.5 } }, w[2] = { { 0, 0, 1 }, { CARD, 0, 0.8 } }; int asked;
  CHECK(CHOOSE(&f, &loops[20], &loops[20], n, s, 2, &asked) == 1 && CHOOSE(&f, &loops[20], &loops[20], n, w, 2, &asked) == 0, "a full table: the model alone, at its margin"); free(f.at);
}
/* ---- the rows' way counts there and back: a turn of the card is thought to lose 0.5 (the way) + 1.3 - 1, and the way back 0.5: asked behind 32 times 1.3 ---- */
static void ways(void) {
  pa_learn_table t = fresh(256); const void *e = &loops[8]; int64_t n = 1000000; int asked; pa_learn_side s[2] = { { 0, 0, 1 }, { CARD, 0.5, 0.1 } };
  for (int k = 0; k < 2; k++) { TURN(&t, e, e, n, CARD, 0.1, 1.3); TURN(&t, e, e, n, 0, 1, 1); }
  int c = CHOOSE(&t, e, e, n, s, 2, &asked), at = -1; CHECK(c == 0 && !asked, "the host has the loop");
  for (int k = 1; k < 100 && at < 0; k++) { TURN(&t, e, e, n, 0, 1, 1); c = CHOOSE(&t, e, e, n, s, 2, &asked); if (asked) at = k; }
  CHECK(at >= 36 && at <= 42, "asked behind %d turns", at); free(t.at);
}
/* ---- several devices and ways: the load decides between equal ones, and a side that learnt it is slow leaves the loop to the next ---- */
static void several(void) {
  pa_learn_table t = fresh(256); const void *e = &loops[6]; int64_t n = 1000000; int asked; pa_learn_side s[4] = { { 0, 0, 3 }, { 1, 0, 0.5 }, { 2, 0.1, 0.5 }, { 3, 0, 0.55 } };
  CHECK(CHOOSE(&t, e, e, n, s, 4, &asked) == 1, "the least forecast"); TURN(&t, e, e, n, 1, 0.5, 2.0); TURN(&t, e, e, n, 1, 0.5, 2.0);
  int c = CHOOSE(&t, e, e, n, s, 4, &asked), at = -1; CHECK(c == 0 && !asked && s[3].k == 4 && s[2].k == 4, "both other sides begin with what the first learnt: %d, %g", c, s[3].k);
  for (int k = 0; k < 400 && at < 0; k++) { c = CHOOSE(&t, e, e, n, s, 4, &asked); if (c == 3) at = k; pa_learn_turn(&t, e, e, n, s[c].side, s[c].k, s[c].alone, c == 1 ? 2.0 : s[c].alone, asked); }
  c = CHOOSE(&t, e, e, n, s, 4, &asked); CHECK(at >= 0 && c == 3 && !asked, "behind a try of the copies the next device has the loop (turn %d): %d", at, c); s[3].ahead = 5; c = CHOOSE(&t, e, e, n, s, 4, &asked); CHECK(c == 2, "the first device's copies where the next is loaded: %d", c); free(t.at);
}

/* ---- the factor of many turns: kept in ten bits, the mean of twelve with the dearest as the next to it.  One delay changes nothing; what is dear every second, third or fourth turn has its average;
   what has changed for good is seen at the third turn, at the second where it changed by much; a try that is better begins anew ---- */
static double of_turns(const double *k, int n) { pa_learn_table t = fresh(64); for (int j = 0; j < n; j++) pa_learn_turn(&t, &loops[21], &loops[21], 4096, CARD, 1, 1, k[j], 0); double v = pa_learn_known(&t, &loops[21], 6, CARD); free(t.at); return v; }
static void means(void) {
  double last = 0; for (double k = 1.0 / 4096; k < 1000000; k *= 1.003) { double v = pa_learn_factor(pa_learn_code(k)); CHECK(near(v, k) && v >= last, "%g is kept as %g", k, v); last = v; }
  CHECK(pa_learn_factor(pa_learn_code(1)) == 1 && pa_learn_factor(pa_learn_code(1e-9)) == 1.0 / 4096 && pa_learn_factor(pa_learn_code(1e9)) > 1000000 && pa_learn_code(NAN) == 0 && pa_learn_code(INFINITY) == 1023, "the ends of what is kept");
  double k[60];
  for (int at = 0; at < 14; at++) for (double x = 1.5; x < 2000; x *= 7) { for (int j = 0; j < 30; j++) k[j] = j == at ? x : 1; for (int n = 1; n < 30; n++) CHECK(of_turns(k, n) == 1, "one turn in %d, the %dth, took %g times as long: %g", n, at + 1, x, of_turns(k, n)); }
  for (int p = 2; p <= 4; p++) for (int o = 0; o < p; o++) for (double x = 1.3; x < 5000; x *= 3) {
    double mean = (p - 1 + x) / p; for (int j = 0; j < 60; j++) k[j] = j % p == o ? x : 1;
    for (int n = 12; n <= 60; n++) CHECK(fabs(of_turns(k, n) / mean - 1) < 0.1, "every %d. turn takes %g: %g behind %d turns, not %g", p, x, of_turns(k, n), n, mean);
  }
  for (int j = 0; j < 60; j++) k[j] = j < 40 ? 1 : 9;
  CHECK(of_turns(k, 41) == 1 && of_turns(k, 42) > 4.4 && near(of_turns(k, 43), 9), "a change for good: %g, %g, %g", of_turns(k, 41), of_turns(k, 42), of_turns(k, 43));
}
/* a loop whose turns on the device are dear every p-th time: the place that is better on the average, but for the tries.  The host takes 1 */
static void periods(void) {
  double sum = 0; int n = 0;
  for (int p = 2; p <= 4; p++) for (int o = 0; o < p; o++) for (int j = 0; j < 8; j++) for (int cheap = 0; cheap < 2; cheap++) {
    static const double average[] = { 0.4, 0.6, 0.75, 0.9, 1.1, 1.3, 1.6, 2.5 }; const double c = cheap ? 0.3 : 0.05, x = p * average[j] - (p - 1) * c; if (x < 1.2 * c) continue;
    pa_learn_table t = fresh(256); const void *e = &loops[22]; double whole = 0; const int turns = 1200;
    for (int k = 0; k < turns; k++) {
      int asked; pa_learn_side s[2] = { { 0, 0, 1, 0, 0 }, { CARD, 0, 0.5, 0, 0 } }; int d = CHOOSE(&t, e, e, 1 << 20, s, 2, &asked); double took = d ? k % p == o ? x : c : 1;
      whole += took; pa_learn_turn(&t, e, e, 1 << 20, s[d].side, s[d].k, s[d].alone, took, asked);
    }
    double over = whole / turns / fmin(1, average[j]); if (table && o == 0) printf("dear every %d. turn, %.2f and %.2f, the average %.2f of the host's: over the better side %5.1f %%\n", p, c, x, average[j], 100 * (over - 1));
    CHECK(over <= 1.4, "dear every %d. turn (%d), %g and %g: %g over the better side", p, o, c, x, over); free(t.at); sum += over; n++;   /* (the worst: every try falls on a dear turn, for the turns between them are a multiple of p) */
  }
  CHECK(sum <= 1.1 * n, "on the average %g over the better side", sum / n);
}
/* ---- a try pays for the text that it needs: due when 32 times the loss and the build have been spent.  The first iterations: behind a wait the last figure without one counts, if it is less ---- */
static void prices_and_firsts(void) {
  int at[2] = { -1, -1 };
  for (int dear = 0; dear < 2; dear++) {
    pa_learn_table t = fresh(256); const void *body = &loops[23], *list = &loops[24], *other = &loops[25]; int64_t n = 1 << 20; int asked; pa_learn_side s[2] = { { 0, 0, 1, 0, 0 }, { CARD, 0, 0.1, 0, dear ? 5.0 : 0 } };
    for (int k = 0; k < 2; k++) { TURN(&t, list, body, n, CARD, 0.1, 2); TURN(&t, list, body, n, 0, 1, 1); }
    for (int k = 0; k < 1000 && at[dear] < 0; k++) { int c = CHOOSE(&t, other, body, n, s, 2, &asked); if (c) { CHECK(asked, "a list behind one that lost has the device at once"); at[dear] = k; } else TURN(&t, other, body, n, 0, 1, 1); }
    pa_learn_turn(&t, other, body, n, CARD, 0, 0.1, 0.1, 1); CHECK(CHOOSE(&t, other, body, n, s, 2, &asked) == 1 && !asked, "and keeps it when the try was good"); free(t.at);
  }
  CHECK(at[0] >= 32 && at[0] <= 34, "a list behind one that lost is tried at turn %d", at[0]); CHECK(at[1] >= 32 * 6 && at[1] <= 32 * 6 + 3, "with a build of five turns at turn %d", at[1]);
  pa_learn_table t = fresh(256); const void *e = &loops[26]; int64_t n = 1 << 20; int asked; pa_learn_side s[2] = { { 0, 0, 1, 0, 0 }, { CARD, 0, 0.5, 0, 0 } };
  CHECK(pa_learn_first(NULL, 100, 0) == 100 && pa_learn_first(NULL, 190, 1) == 190, "a loop that nothing is noted of"); CHOOSE(&t, e, e, n, s, 2, &asked); pa_learnt *l = pa_learn_place(&t, e, pa_learn_size(n), PA_LEARN_LOOP, 0); pa_learn_next_is(l, 2);
  CHECK(pa_learn_first(l, 96, 0) == 96 && pa_learn_first(l, 190, 1) == 96 && pa_learn_first(l, 90, 1) == 90 && pa_learn_first(l, 190, 1) == 96, "behind a wait");   /* (figures that 16 bits hold) */
  CHECK(pa_learn_first(l, 192, 0) == 192 && pa_learn_first(l, 190, 1) == 96, "one figure that was dear"); CHECK(pa_learn_first(l, 160, 0) == 160 && pa_learn_first(l, 190, 1) == 160 && pa_learn_first(l, 150, 1) == 150, "the last two alone"); CHECK(pa_learn_next(l) == 2, "the place of the next result is %d", pa_learn_next(l));
  pa_learn_next_is(l, 1); CHECK(pa_learn_next(l) == 1 && pa_learn_first(l, 190, 1) == 160, "beside it the figures stay"); CHECK(pa_learn_first(l, 1e-3, 0) == 1e-3 && fabs(pa_learn_first(l, 1, 1) / 1e-3 - 1) < 0.004 && pa_learn_first(l, 3e9, 0) == 3e9 && pa_learn_first(l, 4e9, 0) == 4e9 && fabs(pa_learn_first(l, 1e10, 1) / 3e9 - 1) < 0.004, "what 16 bits keep"); free(t.at);
  /* of two sides that are due the one that loses less */
  t = fresh(256); pa_learn_side d[3] = { { 0, 0, 1, 0, 0 }, { 3, 0, 0.1, 0, 0 }, { CARD, 0, 0.1, 0, 0 } }; for (int k = 0; k < 2; k++) { TURN(&t, e, e, n, 0, 1, 1); TURN(&t, e, e, n, 3, 0.1, 4); TURN(&t, e, e, n, CARD, 0.1, 2); }
  CHOOSE(&t, e, e, n, d, 3, &asked); for (int k = 0; k < 300; k++) TURN(&t, e, e, n, 0, 1, 1);
  int c = CHOOSE(&t, e, e, n, d, 3, &asked); CHECK(c == 2 && asked, "of two sides that are due side %d is tried", d[c].side); c = CHOOSE(&t, e, e, n, d, 3, &asked); CHECK(c == 1 && asked, "then the other: %d", d[c].side); free(t.at);
}

/* ---- a side foreseen as far slower than the one that has the loop: the host's first turn waits until 32 times its thought loss has been spent, a device's never comes ---- */
static int turns_of(double host, double second, int turns, int which, int *first) {   /* a loop of a millisecond on the first device; how often a side has it */
  pa_learn_table t = fresh(256); const void *e = &loops[9]; int64_t n = 1000000; int had = 0; *first = -1;
  for (int k = 0; k < turns; k++) {
    int asked; pa_learn_side s[3] = { { 0, 0, host, 0, 0 }, { 1, 0, 1e-3, 0, 0 }, { 3, 0, second, 0, 0 } }; int c = CHOOSE(&t, e, e, n, s, 3, &asked);
    pa_learn_turn(&t, e, e, n, s[c].side, s[c].k, s[c].alone, s[c].alone, asked); if (c == which) { had++; if (*first < 0) *first = k; }
  }
  free(t.at); return had;
}
static void far_slower(void) {
  int at; CHECK(turns_of(5.0, 1.0, 100, 0, &at) == 0, "a host 5000 times slower has the loop at turn %d of 100", at); CHECK(turns_of(0.1, 1.0, 1000, 0, &at) == 0, "a host a hundred times slower: turn %d of 1000", at);
  CHECK(turns_of(0.01, 1.0, 1000, 0, &at) == 3 && at >= 288 && at <= 289, "a host ten times slower: three times in 1000, first at turn %d (9 losses 32 times)", at); CHECK(turns_of(5.0, 5.0, 2000, 2, &at) == 0, "a second device 5000 times slower: turn %d", at);
  CHECK(turns_of(5.0, 2e-3, 2000, 2, &at) == 0, "a second device foreseen at twice the time: turn %d", at);
}
/* ---- a try is one task's: while it lasts, however long, no other task takes that side; one that fails is given up after 1024 of the losses that were thought ---- */
static void one_tries(void) {
  for (int ends = 0; ends < 3; ends++) {
    pa_learn_table t = fresh(256); const void *e = &loops[10]; int64_t n = 1000000; int asked, tries = 0, second = -1, first = -1; pa_learn_side s[2] = { { 0, 0, 1e-3, 0, 0 }, { CARD, 0, 0.1e-3, 0, 0 } };
    for (int k = 0; k < 2; k++) { TURN(&t, e, e, n, CARD, 0.1e-3, 2e-3); TURN(&t, e, e, n, 0, 1e-3, 1e-3); }   /* the card takes two, the host one: a loss of one turn */
    for (int k = 0; k < 3000 && second < 0; k++) {
      int c = CHOOSE(&t, e, e, n, s, 2, &asked); if (asked) { tries++; if (first < 0) { first = k; if (ends == 1) pa_learn_turn(&t, e, e, n, CARD, 0, 0.1e-3, 2e-3, 1); if (ends == 2) pa_learn_ended(&t, e, n, CARD); continue; } second = k; }
      CHECK(c == (asked ? 1 : 0), "beside a try the host keeps the loop: %d at turn %d", c, k); TURN(&t, e, e, n, 0, 1e-3, 1e-3);
    }
    int behind = second - first; CHECK(ends ? behind >= 32 && behind <= 34 : behind >= 1024 && behind <= 1090, "%s: the next one %d turns behind the first", ends ? "a try that ended" : "a try that never ended", behind); free(t.at);
  }
}
/* ---- a device not seen begins with the least factor of the others; and to look changes nothing ---- */
static void others_and_looks(void) {
  pa_learn_table t = fresh(256); const void *e = &loops[11]; int64_t n = 1000000; int asked; pa_learn_side s[4] = { { 0, 0, 1e-3, 0, 0 }, { 1, 0, 0.1e-3, 0, 0 }, { 3, 0, 0.1e-3, 0, 0 }, { 5, 0, 0.1e-3, 0, 0 } };
  for (int k = 0; k < 2; k++) { TURN(&t, e, e, n, 1, 0.1e-3, 3e-3); TURN(&t, e, e, n, 5, 0.1e-3, 2e-3); }
  int c = CHOOSE(&t, e, e, n, s, 4, &asked); CHECK(c == 0 && near(s[2].k, 20) && s[1].k > 29.6, "the second device begins with %g, the least of the others'", s[2].k);
  CHECK(near(pa_learn_start(&t, e, e, 3, 3), 20), "at another size too"); CHECK(pa_learn_start(&t, e, e, 3, 0) == 1, "the host does not begin with a device's");
  TURN(&t, e, e, n, 3, 0.1e-3, 0.02e-3); CHECK(pa_learn_start(&t, e, e, pa_learn_size(n), 7) == 1, "never below 1"); free(t.at);
  t = fresh(256); pa_learnt *was = malloc(256 * sizeof *was); int looks = 0; uint64_t seed = 5;
  for (int k = 0; k < 400; k++) {   /* a look before each choice says what the choice then does, and the table is as it was */
    s[1].alone = 0.1e-3 + 1e-3 * draw(&seed); s[0].alone = 0.2e-3 + 1e-3 * draw(&seed); int a2; memcpy(was, t.at, 256 * sizeof *was); int would = pa_learn_choose(&t, e, e, n, s, 4, &a2, 1);
    CHECK(!memcmp(was, t.at, 256 * sizeof *was), "a look writes, turn %d", k); c = CHOOSE(&t, e, e, n, s, 4, &asked); CHECK(c == would && asked == a2, "turn %d: a look says %d (%d), the choice is %d (%d)", k, would, a2, c, asked); looks += asked;
    pa_learn_turn(&t, e, e, n, s[c].side, s[c].k, s[c].alone, s[c].alone * (0.5 + 2 * draw(&seed)), asked);
  }
  CHECK(looks >= 5, "only %d tries among 400 looks", looks); free(was); free(t.at);
  s[1].alone = s[2].alone = s[3].alone = 0.1e-3; s[0].alone = 1e-3; s[1].count = 3; s[2].count = 2; s[3].count = 2; t = fresh(256); CHECK(CHOOSE(&t, e, e, n, s, 4, &asked) == 2, "of equal devices the least count, then the first"); free(t.at);
}

/* ---- a division: two devices that are forecast alike, one of them `slow` times slower in truth, and the two together `worse` than their parts explain; from turn 200 on the first device
   takes `later` times as long.  Every turn is held to the best of the four sides (the host, either device, the two together with the right shares).  How far the devices' factors may move the forecast
   before the division's own is forgotten is played for several steps */
static int64_t signed_by(uint32_t set, double by, double step) {   /* a step other than the header's: the forecast's change is stretched so that a tenth of it is that step */
  return pa_learn_sign(set, pow(by, log(PA_LEARN_KEEP) / log(1 + step)));
}
static double divided_life(double slow, double worse, double later, double step, int turns, double *best, int *had) {
  pa_learn_table t = fresh(256); const void *e = &loops[12]; int64_t n = 1000000; double whole = 0; *best = 0; *had = 0; const double each = 1.0, host = 4.0;   /* a device alone foreseen at 1, the host at 4 */
  for (int k = 0; k < turns; k++) {
    double a = each * (k >= 200 ? later : 1), b = each * slow; int asked, size = pa_learn_size(n);   /* in truth */
    double ka = pa_learn_known(&t, e, size, PA_LEARN_PART), kb = pa_learn_known(&t, e, size, PA_LEARN_PART + 1); if (!(ka > 0)) ka = pa_learn_start(&t, e, e, size, PA_LEARN_PART); if (!(kb > 0)) kb = pa_learn_start(&t, e, e, size, PA_LEARN_PART + 1);
    double both = 1 / (1 / ka + 1 / kb), share = both / ka; int64_t sign = signed_by(6, both / 0.5, step); pa_learn_division(&t, e, n, sign);
    pa_learn_side s[4] = { { 0, 0, host, 0, 0 }, { 2, 0, each, 0, 0 }, { 4, 0, each, 0, 0 }, { PA_LEARN_DIVIDED, 0, both, 0, 0 } }; int c = CHOOSE(&t, e, e, n, s, both < 0.95 * fmin(ka, kb) ? 4 : 3, &asked);
    double together = fmax(share * a, (1 - share) * b) * worse, took = c == 0 ? host : c == 1 ? a : c == 2 ? b : together;
    pa_learn_turn(&t, e, e, n, s[c].side, s[c].k, s[c].alone, took, asked);
    if (c == 3) { ++*had; pa_learn_divided(&t, e, n, sign); pa_learn_part(&t, e, e, n, PA_LEARN_PART, ka, share, share * a * worse); pa_learn_part(&t, e, e, n, PA_LEARN_PART + 1, kb, 1 - share, (1 - share) * b * worse); }
    whole += took; *best += fmin(host, fmin(fmin(a, b), worse / (1 / a + 1 / b)));
  }
  free(t.at); return whole;
}
static void divisions(void) {
  static const struct { double slow, worse, later, over; const char *what; } r[] = { { 1, 1, 1, 0.035, "as foreseen" }, { 2, 1, 1, 0.035, "the second twice as slow" }, { 30, 1, 1, 0.1, "the second thirty times as slow" },
    { 1, 1.5, 1, 0.09, "together half as long again as their parts" }, { 1, 4, 1, 0.09, "together four times as long" }, { 1, 1, 3, 0.035, "the first three times as slow from turn 200" }, { 2, 1.3, 0.3, 0.12, "the first three times as fast from turn 200" } };   /* (three per cent of each is the host's turns) */
  static const double steps[] = { 0.02, 0.05, 0.1, 0.2, 0.5 };
  for (int j = 0; j < (int)(sizeof r / sizeof *r); j++) for (int q = 0; q < 5; q++) {
    int had; double best, whole = divided_life(r[j].slow, r[j].worse, r[j].later, steps[q], 1000, &best, &had);
    if (table) printf("a division, %-46s its factor begins again at %2.0f %%: %4d of 1000 turns divided, over the best side %5.1f %%\n", r[j].what, 100 * steps[q], had, 100 * (whole / best - 1));
    if (steps[q] == 0.1) CHECK(whole <= best * (1 + r[j].over), "%s: 1000 turns take %g for %g", r[j].what, whole, best);
  }
  pa_learn_table t = fresh(256); const void *e = &loops[13]; int64_t n = 4096, one = pa_learn_sign(3, 1.0);   /* what makes it forget, and what does not */
  for (int k = 0; k < 2; k++) TURN(&t, e, e, n, PA_LEARN_DIVIDED, 1, 2);
  pa_learn_divided(&t, e, n, one); pa_learn_division(&t, e, n, pa_learn_sign(3, 1.09)); CHECK(pa_learn_known(&t, e, pa_learn_size(n), PA_LEARN_DIVIDED) == 2, "a change of nine per cent");
  pa_learn_division(&t, e, n, pa_learn_sign(3, 0.92)); CHECK(pa_learn_known(&t, e, pa_learn_size(n), PA_LEARN_DIVIDED) == 2, "one the other way"); pa_learn_division(&t, e, n, pa_learn_sign(3, 1.12)); CHECK(pa_learn_known(&t, e, pa_learn_size(n), PA_LEARN_DIVIDED) == 0, "one of twelve");
  CHECK(pa_learn_start(&t, e, e, pa_learn_size(n), PA_LEARN_DIVIDED) == 1 && pa_learn_start(&t, e, e, 9, PA_LEARN_DIVIDED) == 1, "it begins at 1"); for (int k = 0; k < 2; k++) TURN(&t, e, e, n, PA_LEARN_DIVIDED, 1, 2);
  CHECK(pa_learn_start(&t, e, e, pa_learn_size(n), 4) == 1, "no device begins with a division's"); for (int k = 0; k < 2; k++) pa_learn_part(&t, e, e, n, PA_LEARN_PART, 1, 1, 5); CHECK(pa_learn_start(&t, e, e, pa_learn_size(n), 4) == 1 && pa_learn_start(&t, e, e, pa_learn_size(n), 2) == 1, "nor with a part's"); CHECK(near(pa_learn_start(&t, e, e, pa_learn_size(n) + 1, PA_LEARN_PART), 5), "a part begins with its own nearest size"); pa_learn_divided(&t, e, n, one); pa_learn_division(&t, e, n, pa_learn_sign(5, 1.0)); CHECK(pa_learn_known(&t, e, pa_learn_size(n), PA_LEARN_DIVIDED) == 0, "other devices");
  free(t.at);
  /* while the division is tried no device is tried by copies, though its own account is due; behind the try it is, as if the division had not been: the devices' accounts are their own */
  for (int beside = 0; beside < 2; beside++) {
    t = fresh(256); pa_learn_side s[4] = { { 0, 0, 1e-3, 0, 0 }, { 2, 0, 0.4e-3, 0, 0 }, { 4, 0, 0.41e-3, 0, 0 }, { PA_LEARN_DIVIDED, 0, 0.25e-3, 0, 0 } }; int asked = 0, first = -1, tries = 0, inside = 0, turns = 0;
    for (int q = 0; q < 2; q++) { TURN(&t, e, e, n, 0, 1e-3, 1e-3); TURN(&t, e, e, n, 2, 0.4e-3, 3e-3); TURN(&t, e, e, n, 4, 0.41e-3, 3e-3); TURN(&t, e, e, n, PA_LEARN_DIVIDED, 0.25e-3, 1.3e-3); }
    for (; turns < 400 && first < 0; turns++) {
      int c = CHOOSE(&t, e, e, n, s, beside ? 4 : 3, &asked); double x = c == 0 ? 1e-3 : c == 3 ? 1.3e-3 : 3e-3;
      if (asked && c == 3) { tries++; for (int q = 0; q < 200; q++) { int a2, d = CHOOSE(&t, e, e, n, s, 4, &a2); inside += a2 && d < 3; TURN(&t, e, e, n, s[d].side, s[d].alone, 1e-3); if (a2) pa_learn_ended(&t, e, n, s[d].side); } }
      if (asked && c && c != 3) first = turns;
      pa_learn_turn(&t, e, e, n, s[c].side, s[c].k, s[c].alone, x, asked);
    }
    CHECK(!inside, "beside a try of the division a device was tried %d times", inside); CHECK(first >= 0 && first <= 70, "%s: the first try of a device at turn %d", beside ? "a division tried ever and again" : "no division", first); CHECK(!beside || tries, "the division was not tried");
    free(t.at);
  }
}
/* ---- the first iterations of a loop that a device may take: PA68_MEASURE_NS 5000, PA68_CHUNK_NS 20000 ---- */
typedef double (*cost)(int64_t k);   /* nanoseconds of the k-th iteration */
static double each5(int64_t k) { (void)k; return 5; }
static double each10000(int64_t k) { (void)k; return 10000; }
static double page_first(int64_t k) { return k == 1 ? 11000 : 5; }
static double page_later(int64_t k) { return k == 300 ? 3000000 : 5; }
static double page_last(int64_t k) { return k == 1000 ? 25000 : 5; }
static double twice(int64_t k) { return k < 50 ? 200.0 * (double)((int64_t)1 << k) : 1e18; }
static double thousandfold(int64_t k) { return k < 6 ? pow(1000, (double)k) : 1e18; }
static double dear_from_100(int64_t k) { return k <= 100 ? 5 : 1e6; }
static double grows(int64_t k) { return (double)k * 50; }
static void first_look(cost f, int64_t n, int workers, int64_t *common, int64_t *done, double *each) {   /* common: where any other loop would have stopped */
  pa_look x = { 0 }; int64_t k = 0, batch = 1; double ns = 0; *common = 0;
  for (;;) {
    int64_t b = n - k < batch ? n - k : batch; for (int64_t q = 0; q < b; q++) ns += f(++k);
    ns += 25; int64_t rest = n - k; if (rest == 0) break;   /* (25: a look at the clock) */
    int over = ns >= 5000 && (double)rest * ns >= 4.0 * 20000 * (double)k; if (over && !*common) *common = k;
    if (!(batch = pa_look_next(&x, (int64_t)ns, b, rest, over, 5000, workers))) break;
  }
  *done = k; *each = pa_look_each(&x, 5000);
}
static void looks(void) {
  static const struct { const char *what; cost f; int64_t n; int workers; int64_t more_least, more_most; double from, to; } r[] = {   /* the iterations beyond the common measure, and the average told */
    { "5 ns", each5, 1000000, 128, 0, 0, 5, 7 }, { "10 microseconds", each10000, 1000000, 128, 1, 1, 10000, 10030 }, { "5 ns, a page in the first", page_first, 1000000, 128, 100, 600, 5, 12 },
    { "5 ns, a processor lost in the 300th", page_later, 1000000, 128, 0, 600, 5, 12 }, { "5 ns, a page in the 1000th", page_last, 1000000, 128, 0, 600, 5, 7 }, { "each twice the one before", twice, 1000000, 128, 0, 1, 1, 1e4 },
    { "each a thousand times the one before", thousandfold, 1000000, 128, 1, 1, 1000, 1e9 }, { "a millisecond each from the 101st on", dear_from_100, 1000000, 128, 0, 1, 1e4, 1.2e6 }, { "growing by 50 ns each", grows, 1000000, 128, 0, 4, 100, 1000 },
    { "10 microseconds, few left", each10000, 32 * 4, 4, 0, 0, 10000, 10030 }, { "10 microseconds, just enough left", each10000, 32 * 4 + 1, 4, 1, 1, 10000, 10030 },
  };
  for (int j = 0; j < (int)(sizeof r / sizeof *r); j++) {
    int64_t common, done; double each; first_look(r[j].f, r[j].n, r[j].workers, &common, &done, &each);
    if (table) printf("first iterations, %-40s %5lld as any loop, %5lld before an offer, %.1f ns each\n", r[j].what, (long long)common, (long long)done, each);
    CHECK(common > 0 && done - common >= r[j].more_least && done - common <= r[j].more_most, "%s: %lld iterations beyond the common %lld", r[j].what, (long long)(done - common), (long long)common);
    CHECK(each >= r[j].from && each <= r[j].to, "%s: %g ns each", r[j].what, each);
  }
  uint64_t seed = 77; static double c[4096]; int worst = 0;   /* whatever the costs: the bounds */
  for (int round = 0; round < 20000; round++) {
    pa_look x = { 0 }; int64_t ns = 0, k = 0, b = 1, at_over = -1, k_over = 0; int more = 0; int64_t before = 0; double rise = draw(&seed) * 3;
    for (int q = 0; q < 4096; q++) c[q] = pow(10, draw(&seed) * rise + (draw(&seed) < 0.01 ? 3 : 0)) * pow(1 + draw(&seed) * 0.01, q);
    while (k + b < 100000) {
      for (int64_t q = 0; q < b; q++, k++) ns += (int64_t)c[k < 4096 ? k : 4095] + 1;
      int over = ns >= 5000; if (at_over >= 0) { more++; CHECK(b <= (before ? 2 * before : 1), "round %d: a batch of %lld behind one of %lld", round, (long long)b, (long long)before); before = b; }
      if (over && at_over < 0) at_over = ns, k_over = k;
      b = pa_look_next(&x, ns, b, 1000000, over, 5000, 1);
      if (!b) break;
      CHECK(!more || ns < at_over + 2500, "round %d: a batch begun %lld ns behind the common end", round, (long long)(ns - at_over));
    }
    CHECK(more <= PA_LOOK_MORE, "round %d: %d batches more", round, more); if (more > worst) worst = more; (void)k_over;
  }
  CHECK(worst >= 8, "the bounds were never near: %d batches at the most", worst);
  pa_look x = { 0 }; int batches = 0; for (int64_t b = 1; b && batches < 100; batches++) b = pa_look_next(&x, 6000, b, 1000000, 1, 5000, 1); CHECK(batches == PA_LOOK_MORE + 1, "a clock that stands: %d batches", batches);
  x = (pa_look){ 0 }; CHECK(pa_look_next(&x, 40, 1, 1000000, 1, 1, 1) == 0 && pa_look_each(&x, 1) == 40, "a measure of a nanosecond is one iteration");
}

/* ---- real threads on one loop: every account is exchanged once ---- */
static double ns(void) { struct timespec x; clock_gettime(CLOCK_MONOTONIC, &x); return (double)x.tv_sec * 1e9 + (double)x.tv_nsec; }
static pa_learn_table shared; static _Atomic int64_t asks; static double between; static _Atomic int64_t inside; static int ROUNDS = 200000;
static void *worker(void *arg) {
  pa_learn_side s[2] = { { 0, 0, 1e-3 }, { CARD, 0, 0.1e-3 } }; (void)arg;
  double sum = 0; for (int k = 0; k < ROUNDS; k++) { if (between > 0) { double t = ns(); while (ns() - t < between) ; } int again; double t = between > 0 ? ns() : 0; int c = CHOOSE(&shared, &loops[7], &loops[7], 1000000, s, 2, &again); atomic_fetch_add(&asks, again); pa_learn_turn(&shared, &loops[7], &loops[7], 1000000, s[c].side, s[c].k, s[c].alone, c ? 4e-3 : 1e-3, again); if (between > 0) sum += ns() - t; }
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
  lives(); burdens(); eight(0, 0.33, 3.1, 1.15); eight(1, 0.33, 3.1, 1.15); eight(0, 2.0, 1.0, 1.25); eight(1, 2.0, 1.0, 1.25); builds(); begins(); ways(); several(); far_slower(); one_tries(); others_and_looks(); means(); periods(); prices_and_firsts(); divisions(); looks(); threads();
  printf("learn: %d checks, %d failed\n", checks, failed); return failed != 0;
}
