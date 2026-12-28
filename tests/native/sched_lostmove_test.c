/* sched_lostmove_test.c - (X226) the scheduler's lines where a move meets the lost device, and where the working set it is
   given changes under it, without a program; tests/tools/sched-check.py then judges the log (make check-vec).
   A move that meets the lost device ends the work it belongs to: the rules behind a computation stop there and its result
   is not returned (KIND rules), the host's work stops at the unit whose move met the loss (host), a division's host part
   likewise (part); the layer meets the loss behind it, as here.  A working set that changes between the first line of a
   plan and its plan line (plan) or between the plan and the computation's end (w) is the caller's defect, which the
   judge names (before X198 a stop on a worker wrote over an offer's working set on the main thread's stack: the judge
   said "settled k=K: the rules unpin unit U first").  Linked with the scheduler's object and the records' alone: the
   collector's two entries are the test's, and so is the backend: its moves fail as a lost device's once the test sets
   `lose`, its `where` answers from the test's own model of where each granule lies and writes the line the sim would.
   The rules of a sum's value (sum) and of a piece (piece) take the same ways: the sum's own lines behind its lost move
   (handed over all the same), the lines behind the pieces of a computation cut into five (four kept, one across the
   kept part's bound: edge) naming their working sets; a body's working set of eighteen ranges
   named whole in every line (wide: before X226 the log named eleven, and the judge refreshed fewer units than the
   scheduler), and one beyond what a line holds (overwide, 160 short ranges: a body has 65 at most) ending in "+", which the
   judge refuses; a working set of no range (empty: a DPAR FOR body that captures no row, beyond the budget, has its
   host's work so: the review of X226, F1); and a streamed piece whose first move meets the loss while its other range is
   a read copy of an advised value (advice: the advice of the range the stream never reached ends only where its unit is
   freed, which the judge's eager mirror had ended at the settled line: the review's O2).
   (V9a) A granule that a launch took and no plan had named is found by a plan that does not go: the next plan that lacks its room sends it home (unlisted),
   through its neighbour where the unit that was asked about has been freed since (neighbour).  And the device's own memory (own): a byte the backend asks for is
   given beside the granules on the device or refused, and what it keeps goes back to the driver where a plan lacks the room; behind a loss that took no value
   nothing is believed there.  A granule with no unit on it whose move home meets the loss is still there for the next plan that comes before the loss is
   met (dead: the review of V9a, finding 7).
   (V9a, the second look) What a loss takes for lost where the backend does not tell where a granule lies (as CUDA's): a row that a computation of its own had
   sent home, before that move was seen to end (unseen) and behind it (seen), and unseen where the backend does tell (told); a row sent home to make room for a launch that ended with the loss (unsettled) and
   for one that ended well (settled); and a second loss, met behind one that had taken nothing in use (again).
   (V9e) Of a result in a used block, on a device that takes pages without their contents, the granules that lie wholly in it are asked for so, its ends are
   moved; every one is moved where an operand lies in the same granules, and where nobody has used the memory (renew).
   (V9b) A device that has failed and is not lost refuses the moves home: a plan that would make room so finds none, and the granules stay where they are (stays).
   Usage: sched_lostmove_test LOG KIND.  The test holds the scheduler's own lines to the case (status 1 where they are
   not what it asks); whether the judge takes the log is the Makefile's question. */
#include "pa68vec.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void (*pa_vec_sim_say)(const char *line);
void pa68_gc_domain_stats(int32_t d, int64_t *out) { (void)d; for (int i = 0; i < 10; i++) out[i] = 0; }
int32_t pa68_gc_in_use(const void *p) { (void)p; return 1; }

#define GRANULE 65536
#define NG 32                         /* (granules of the arena; the device's budget is 16 of them) */
static char arena[NG * GRANULE] __attribute__((aligned(GRANULE)));
static unsigned char on[NG];          /* the test's model: 1 where a granule lies on the device alone, 2 a read copy */
static unsigned char adv_on[NG];      /* read-mostly advice in force (the backend's advise: the case advice alone) */
static int stuck;                     /* the device refuses every move home (stays) */
static int lose, change_w;            /* moves fail as a lost device's; the next answer of `where` writes over the working set */
static pa_sched_range W[3];
static size_t granule_of(const void *p) { return (size_t)((const char *)p - arena) / GRANULE; }
static int prefetch(pa_vec_device *d, void *p, size_t n, int to_device) {
  (void)d;
  if (lose) return PA_VEC_LOST;
  if (stuck && !to_device) return PA_VEC_BROKEN;
  for (size_t g = granule_of(p); g < granule_of(p) + n / GRANULE && g < NG; g++) on[g] = (unsigned char)(to_device ? (adv_on[g] ? 2 : 1) : 0);
  return PA_VEC_OK;
}
static int advise(pa_vec_device *d, void *p, size_t n, int advice) {   /* (advice: set, or withdrawn and the copies the host's: the sim's model) */
  (void)d;
  for (size_t g = granule_of(p); g < granule_of(p) + n / GRANULE && g < NG; g++) {
    adv_on[g] = !(advice & PA_VEC_ADV_UNSET);
    if (!adv_on[g] && on[g] == 2) on[g] = 0;
  }
  char line[200];   /* (the sim's own line of the advice it took, which the judge holds a read copy to) */
  snprintf(line, sizeof line, "pa68 sim: advise base=%#lx granules=%zu bits=%d unset=%d\n", (unsigned long)(uintptr_t)p, n / GRANULE,
           advice & ~PA_VEC_ADV_UNSET, (advice & PA_VEC_ADV_UNSET) != 0);
  if (pa_vec_sim_say) pa_vec_sim_say(line);
  return PA_VEC_OK;
}
static int where(pa_vec_device *d, const void *p, size_t n, unsigned char *map) {
  (void)d;
  size_t g0 = granule_of(p), k = n / GRANULE; char line[200]; int o;
  o = snprintf(line, sizeof line, "pa68 sim: where base=%#lx granules=%zu map=", (unsigned long)(uintptr_t)p, k);
  for (size_t i = 0; i < k && g0 + i < NG; i++) { map[i] = on[g0 + i] != 0; if (o < (int)sizeof line - 2) line[o++] = (char)('0' + map[i]); }
  line[o++] = '\n'; line[o] = 0;
  if (pa_vec_sim_say) pa_vec_sim_say(line);
  if (change_w) { change_w = 0; W[2].p = NULL; W[2].n = 0; }   /* (plan: the caller's working set written over inside its plan) */
  return PA_VEC_OK;
}
static int64_t kept_own; static int runs;   /* (own) what the backend keeps for later launches; whether something runs there */
static int64_t own_trim(pa_vec_device *d) { (void)d; int64_t k = runs ? 0 : kept_own; kept_own -= k; return k; }
static size_t rn_at, rn_n; static int rn_calls;   /* (renew) the granules asked for without their contents */
static int renew(pa_vec_device *d, void *p, size_t n) {
  (void)d; rn_at = granule_of(p); rn_n = n / GRANULE; rn_calls++; for (size_t g = rn_at; g < rn_at + rn_n && g < NG; g++) on[g] = 1; return PA_VEC_OK;
}
static int dead_values(const void *p, size_t n) { (void)p; (void)n; return 0; }
static const char *in_use; static int one_in_use(const void *p, size_t n) { return (const char *)p <= in_use && in_use < (const char *)p + n; }
static int move_home(pa_vec_device *d, void *p, size_t n, void **mark) { *mark = &in_use; return prefetch(d, p, n, 0); }
static pa_vec_device dev;
/* the layer's way behind a move that met the loss: what the loss took (the sim's line), then the scheduler's loss */
static void meet_loss(void) {
  char line[200]; int o = snprintf(line, sizeof line, "pa68 sim: lose base=%#lx lost=", (unsigned long)(uintptr_t)arena); int first = 1;
  for (int g = 0; g < NG; g++) if (on[g] == 1 && o < (int)sizeof line - 8)   /* (a read copy is not lost: the host has it) */ { o += snprintf(line + o, sizeof line - (size_t)o, "%s%d", first ? "" : ",", g); first = 0; }
  line[o++] = '\n'; line[o] = 0;
  if (pa_vec_sim_say) pa_vec_sim_say(line);
  (void)pa_sched_lost(&dev, dead_values);
}
static int un_dead(const char *kind) { return !strcmp(kind, "unseen") || !strcmp(kind, "unsettled"); }
static char logtext[1 << 16];
static int has(const char *s) { return strstr(logtext, s) != NULL; }
static int bad;
static void want(int ok, const char *kind, const char *what) { if (!ok) { fprintf(stderr, "sched_lostmove_test %s: %s\n", kind, what); bad = 1; } }

int main(int argc, char **argv) {
  static const char *const kinds[] = { "rules", "sum", "host", "part", "w", "plan", "piece", "wide", "overwide", "empty", "advice", "unlisted", "neighbour", "own", "stays", "dead", "unseen", "seen", "told", "unsettled", "settled", "again", "renew" };
  int known = 0;
  for (size_t i = 0; argc == 3 && i < sizeof kinds / sizeof kinds[0]; i++) known |= !strcmp(argv[2], kinds[i]);
  if (!known) { fprintf(stderr, "usage: sched_lostmove_test LOG rules|sum|host|part|w|plan|piece|wide|overwide|empty|advice|unlisted|neighbour|own|stays|dead|unseen|seen|told|unsettled|settled|again|renew\n"); return 2; }
  const char *kind = argv[2];
  setenv("PA68_VEC_LOG", argv[1], 1);
  static pa_vec_backend be = { .word = "test", .prefetch = prefetch, .where = where };
  if (!strcmp(kind, "advice")) be.advise = advise;
  if (!strcmp(kind, "own")) be.own_trim = own_trim;
  int untold = !strcmp(kind, "unseen") || !strcmp(kind, "seen") || !strcmp(kind, "told") || !strcmp(kind, "unsettled") || !strcmp(kind, "settled") || !strcmp(kind, "again");
  if (untold) be.move_home = move_home;
  if (untold && strcmp(kind, "told")) be.where = NULL;
  if (!strcmp(kind, "renew")) { be.renew = renew; pa_vec_set(&dev.rec, pa_vec_key_index("shared.renew"), "yes", PA_VF_VERIFIED); }
  const pa_vec_backend *bes[1] = { &be };
  int32_t domain[1] = { 2 };
  dev.budget = 16 * GRANULE; dev.granule = GRANULE; dev.min_shared = 4096; snprintf(dev.library, sizeof dev.library, "test");
  pa_sched_adopt(1, &dev, bes, domain, 0, 0, 1, 1.5, NULL, 0, 2, 1 << 20, 0);   /* (the table of sites; offload=always; return below 1 MiB) */
  pa_sched_arena(&dev, arena, sizeof arena, 1);
  /* a name whose site the host writes after a device's use (its table: 2), which goes home by the return rule behind a
     computation (unit 1), and a map's result of 160000 bytes below `return`, which goes home behind it as a result (2) */
  static const pa_vecuse use = { .kind = 1, .what = 1, .op = -1, .access = 1, .shared = 0, .depth = 0, .node = 0 };
  static const pa_vecsite site = { .format = PA_VECSITE_FORMAT, .site = 1, .elem_bytes = 8, .dims = 1, .consumers = 1, .host_writes = 2,
                                   .escapes = 0, .host_reads = 0, .consumer = &use };
  char *a = arena + 16, *r = arena + 4 * GRANULE + 16, *sv = arena + 8 * GRANULE + 16;
  size_t n = 160000, pn = 8000; int64_t piece = 4 * GRANULE;
  char *pa[5], *pr2[5];   /* (piece: five pieces, each a range of a granule read and one written, from granule 16 on) */
  for (int j = 0; j < 5; j++) { pa[j] = arena + (size_t)(16 + 2 * j) * GRANULE + 16; pr2[j] = arena + (size_t)(17 + 2 * j) * GRANULE + 16; }
  (void)pa_sched_place(&site, n);
  pa_sched_block(a, n, &site, &dev, 1, PA_BLOCK_NEW);
  pa_sched_block(r, n, NULL, &dev, 2, PA_BLOCK_NEW);
  W[0] = (pa_sched_range){ a, n, 0 }; W[1] = (pa_sched_range){ NULL, 0, 0 }; W[2] = (pa_sched_range){ r, n, 1 };
  if (!strcmp(kind, "sum")) {   /* a sum over the result row: its value (unit 3) a block of 8 bytes the layer reads at once */
    pa_sched_block(sv, 8, NULL, &dev, 3, PA_BLOCK_NEW);
    W[0] = (pa_sched_range){ r, n, 0 }; W[2] = (pa_sched_range){ sv, 8, 1 };
  }
  if (!strcmp(kind, "piece") || !strcmp(kind, "advice"))   /* a computation cut into five pieces (units 3 to 12): the kept part, 16 - 2 * 4 granules, holds
                                   four; the fifth lies across its bound (edge, keep=0 below it); then the finish */
    for (int j = 0; j < 5; j++) { pa_sched_block(pa[j], pn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(pr2[j], pn, NULL, &dev, 2, PA_BLOCK_NEW); }
  /* a body's working set (wide): seventeen rows it reads and its result, every one named in the log's lines; beyond what
     the line holds (overwide: 160 short ranges, where a body has 65 at most) the text ends in "+" */
  static pa_sched_range ww[160]; int nww = !strcmp(kind, "wide") ? 18 : !strcmp(kind, "overwide") ? 160 : 0;
  for (int i = 0; i < nww; i++) {
    char *p = arena + 8 * GRANULE + (size_t)i * 2048 + 16;
    pa_sched_block(p, 1000, NULL, &dev, 2, PA_BLOCK_NEW); ww[i] = (pa_sched_range){ p, 1000, i == nww - 1 };
  }
  long k = 0, k2 = 0; int lost = 0;
  if (!strcmp(kind, "dead")) {
    char *x = arena + 8 * GRANULE + 16, *y = arena + 24 * GRANULE + 16, *z = arena + 26 * GRANULE + 16; size_t xn = 15 * GRANULE - 32; long c1 = 0, c2 = 0, c3 = 0;
    pa_sched_block(x, xn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(y, pn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(z, 1000, NULL, &dev, 2, PA_BLOCK_NEW);
    pa_sched_range wz[1] = { { z, 1000, 0 } }, full[2] = { { x, xn, 0 }, { y, pn, 1 } };
    want(pa_sched_plan(&dev, wz, 1, 1, &c1) == PA_SCHED_GO, kind, "the first plan does not go"); (void)pa_sched_done(&dev, wz, 1, c1, 1);
    pa_sched_freed(z, 1000, z, 1000);   /* (freed: its granule stays on the device, and no unit lies on it) */
    lose = 1;
    want(pa_sched_plan(&dev, full, 2, 1, &c2) == PA_SCHED_LOST, kind, "the first plan's move of the dead granule does not meet the loss");
    want(pa_sched_plan(&dev, full, 2, 1, &c3) == PA_SCHED_LOST, kind, "the second plan does not find the dead granule");
    lost = 1;
  }
  if (untold) {   /* x: eight of the budget's sixteen granules, y: ten; x alone is in use */
    char *x = arena + 8 * GRANULE + 16, *y = arena + 18 * GRANULE + 16; size_t xn = 8 * GRANULE - 32, yn = 10 * GRANULE - 32; long c1 = 0, c2 = 0, h = 0; pa_sched_way way[PA_SCHED_WAYS];
    int again = !strcmp(kind, "again"), un = !strcmp(kind, "unsettled"), evicted = un || !strcmp(kind, "settled"); in_use = again ? NULL : x + 8;
    pa_sched_block(x, xn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(y, yn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_range wx[1] = { { x, xn, 0 } }, wy[1] = { { y, yn, 0 } };
    want(pa_sched_plan(&dev, wx, 1, 1, &c1) == PA_SCHED_GO, kind, "the first plan does not go"); (void)pa_sched_done(&dev, wx, 1, c1, 1);
    if (evicted) { want(pa_sched_plan(&dev, wy, 1, 1, &c2) == PA_SCHED_GO && on[granule_of(x)] == 0, kind, "no room is made for the second plan"); (void)pa_sched_done(&dev, wy, 1, c2, !un); }
    else want(pa_sched_home_ways(wx, 1, &h, way) == 1 && way[0].mark == &in_use && !way[0].lost, kind, "the row is not sent home as the computation's own");
    if (!strcmp(kind, "seen")) pa_sched_moves_home(&dev);
    want(pa_sched_lost(&dev, one_in_use) == (un || !strcmp(kind, "unseen")), kind, "the loss is not told as it is");
    if (again) { pa_sched_lost_home(&dev); in_use = x + 8; want(pa_sched_lost(&dev, one_in_use) == 0, kind, "a loss behind one that took nothing takes what lies at home"); }
  }
  if (!strcmp(kind, "renew")) {
    static const int hows[3] = { PA_BLOCK_LIES, PA_BLOCK_LIES, PA_BLOCK_FRESH };
    for (int j = 0; j < 3; j++) {   /* three results of three granules' bytes, each across four granules: alone, with an operand inside it, in memory nobody has used */
      char *q = arena + (size_t)(10 + 6 * j) * GRANULE + 16; long c = 0; int was = rn_calls;
      pa_sched_block(q, 3 * GRANULE, NULL, &dev, 2, hows[j]);
      pa_sched_range w[3] = { { j == 1 ? q + GRANULE : NULL, j == 1 ? 8000 : 0, 0 }, { NULL, 0, 0 }, { q, 3 * GRANULE, 1 } };
      want(pa_sched_plan(&dev, w, 3, 1, &c) == PA_SCHED_GO, kind, "the plan does not go");
      if (j == 0) want(rn_calls == was + 1 && rn_at == 11 && rn_n == 2 && w[2].renewed, kind, "not the two granules inside the result are asked for without their contents, once, and the plan says so");
      else want(rn_calls == was && !w[2].renewed, kind, j == 1 ? "an operand's granules are asked for without their contents" : "fresh memory is asked for without its contents");
      (void)pa_sched_done(&dev, w, 3, c, 1);
    }
  }
  if (!strcmp(kind, "unlisted") || !strcmp(kind, "neighbour") || !strcmp(kind, "own")) {   /* (V9a) x: fifteen of the budget's sixteen granules; y: one */
    char *x = arena + 8 * GRANULE + 16, *y = arena + 24 * GRANULE + 16, *z = arena + 26 * GRANULE + 16, *z2 = z + 2000; size_t xn = 15 * GRANULE - 32; int nb = !strcmp(kind, "neighbour");
    pa_sched_block(x, xn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(y, pn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(z, 1000, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(z2, 1000, NULL, &dev, 2, PA_BLOCK_NEW);
    long c1 = 0, c2 = 0, c3 = 0; pa_sched_range big[2] = { { x, xn, 0 }, { nb ? z : a, nb ? 1000 : n, 0 } }, full[2] = { { x, xn, 0 }, { y, pn, 1 } };
    if (strcmp(kind, "own")) {
      on[nb ? granule_of(z) : 0] = 1;   /* (a launch took it) */
      if (nb) big[1].n = 1000, full[0].p = arena, full[0].n = 8, pa_sched_block(arena, 8, NULL, &dev, 2, PA_BLOCK_NEW), big[0].n = xn;
      pa_sched_range over[3] = { big[0], big[1], { r, n, 1 } };
      want(pa_sched_plan(&dev, over, 3, 1, &c1) == PA_SCHED_BEYOND, kind, "a working set larger than the budget is taken");
      if (nb) pa_sched_freed(z, 1000, z, 1000);
      full[0] = (pa_sched_range){ x, xn, 0 };
      want(pa_sched_plan(&dev, full, 2, 1, &c2) == PA_SCHED_GO, kind, "the granule on the device is in the way of a plan, and stays");
      want(on[nb ? granule_of(z) : 0] == 0, kind, "the granule is not sent home");
      (void)pa_sched_done(&dev, full, 2, c2, 1);
    } else {
      int64_t b = 3 * GRANULE; runs = 1;
      want(pa_sched_own(&dev, b) == 1, kind, "three granules' bytes are refused on an empty device"); kept_own = b;
      want(pa_sched_plan(&dev, big, 1, 1, &c1) == PA_SCHED_BEYOND, kind, "a plan has the room that the backend's memory takes");
      runs = 0; want(pa_sched_plan(&dev, big, 1, 1, &c2) == PA_SCHED_GO && kept_own == 0, kind, "the backend's memory is not given back for a plan");
      want(pa_sched_own(&dev, 2 * GRANULE) == 0, kind, "two granules' bytes are given beside fifteen granules of sixteen");
      want(pa_sched_own(&dev, GRANULE) == 1, kind, "one granule's bytes are refused beside fifteen of sixteen");
      want(pa_sched_own(&dev, 1) == 0, kind, "a byte beyond the budget is given");
      (void)pa_sched_own(&dev, -(int64_t)GRANULE); (void)pa_sched_done(&dev, big, 1, c2, 1);
      for (int g = 0; g < NG; g++) on[g] = 0;
      pa_sched_lost_home(&dev);   /* (a loss that took nothing: every granule at home) */
      double home = -1; (void)pa_sched_moves(&dev, big, 1, &home);
      want(pa_sched_plan_own(&dev, full, 1, GRANULE, 1, &c3) == PA_SCHED_GO, kind, "a plan with a granule of the device's own does not go on an empty device");
      (void)pa_sched_plan_own_done(&dev, full, 1, GRANULE, c3, 1, NULL);
    }
  }
  if (!strcmp(kind, "stays")) {   /* x: fifteen of the budget's sixteen granules, on the device since a launch that has ended; a's three do not fit beside them */
    char *x = arena + 8 * GRANULE + 16; size_t xn = 15 * GRANULE - 32; long c1 = 0, c2 = 0, c3 = 0; pa_sched_range had[1] = { { x, xn, 0 } }, next[1] = { { a, n, 0 } };
    pa_sched_block(x, xn, NULL, &dev, 2, PA_BLOCK_NEW);
    want(pa_sched_plan(&dev, had, 1, 1, &c1) == PA_SCHED_GO, kind, "fifteen granules do not go on an empty device");
    (void)pa_sched_done(&dev, had, 1, c1, 1); stuck = 1;
    want(pa_sched_plan(&dev, next, 1, 1, &c2) == PA_SCHED_BEYOND && on[granule_of(x)], kind, "a plan has room that the device refused to make"); stuck = 0;
    want(pa_sched_plan(&dev, next, 1, 1, &c3) == PA_SCHED_GO && !on[granule_of(x)], kind, "the granules are not sent home when the device takes the move");
    (void)pa_sched_done(&dev, next, 1, c3, 1);
  }
  if (!strcmp(kind, "plan")) change_w = 1;
  /* (advice) a value B the host takes home after a device's use, advised read-mostly behind the next computation, brought
     home, then read as a read copy by a sixth piece behind the kept part (streamed: A, the piece's other range, goes home
     first and that move meets the loss); B is freed behind the loss: its advice, which the stream never reached, ends */
  char *ua = arena + 26 * GRANULE + 16, *ub = arena + 28 * GRANULE + 16, *r1 = arena + 29 * GRANULE + 16, *r2 = arena + 30 * GRANULE + 16;
  if (!strcmp(kind, "advice")) {
    pa_sched_block(ua, pn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(ub, pn, NULL, &dev, 2, PA_BLOCK_NEW);
    pa_sched_block(r1, pn, NULL, &dev, 2, PA_BLOCK_NEW); pa_sched_block(r2, pn, NULL, &dev, 2, PA_BLOCK_NEW);
    long c1 = 0, c2 = 0, hk = 0;
    pa_sched_range w1[3] = { { ub, pn, 0 }, { NULL, 0, 0 }, { r1, pn, 1 } }, w2[3] = { { ub, pn, 0 }, { NULL, 0, 0 }, { r2, pn, 1 } }, wb[1] = { { ub, pn, 0 } };
    want(pa_sched_plan(&dev, w1, 3, 0, &c1) == PA_SCHED_GO, kind, "the first computation's plan does not go");
    (void)pa_sched_done(&dev, w1, 3, c1, 1);
    on[granule_of(ub)] = 0;   /* (the host takes B's granule home: a fault) */
    want(pa_sched_plan(&dev, w2, 3, 0, &c2) == PA_SCHED_GO, kind, "the second computation's plan does not go");
    (void)pa_sched_done(&dev, w2, 3, c2, 1);
    (void)pa_sched_home(wb, 1, &hk);
  }
  long kp[5] = { 0 };
  if (!strcmp(kind, "piece") || !strcmp(kind, "advice")) {   /* (each piece planned and ended before the next: the layer has two in flight, no rule asks it) */
    for (int j = 0; j < 5; j++) {
      pa_sched_range wp[3] = { { pa[j], pn, 0 }, { NULL, 0, 0 }, { pr2[j], pn, 1 } };
      want(pa_sched_plan(&dev, wp, 3, 0, &kp[j]) == PA_SCHED_GO, kind, "a piece's plan does not go");
      (void)pa_sched_done_mode(&dev, wp, 3, kp[j], 1, j < 4 ? 1 : 4, 1, piece, 0, j > 0);   /* (kept, then the edge: keep=0, shared) */
    }
    pa_sched_range whole[3] = { { pa[0], (size_t)(pa[4] - pa[0]) + pn, 0 }, { NULL, 0, 0 }, { pr2[0], (size_t)(pr2[4] - pr2[0]) + pn, 1 } };
    if (!strcmp(kind, "piece")) (void)pa_sched_done_mode(&dev, whole, 3, 0, 1, 3, 1, piece, 0, 0);   /* (its finish: mode 3, the whole its
                                                                                                         pieces cover; advice: a sixth piece first) */
  }
  int v9a = !strcmp(kind, "renew") || untold || !strcmp(kind, "dead") || !strcmp(kind, "unlisted") || !strcmp(kind, "neighbour") || !strcmp(kind, "own") || !strcmp(kind, "stays");
  int pr = v9a || !strcmp(kind, "piece") ? PA_SCHED_GO : !strcmp(kind, "empty") ? pa_sched_plan(&dev, W, 0, 0, &k)
         : !strcmp(kind, "advice") ? PA_SCHED_GO : nww ? pa_sched_plan(&dev, ww, nww, 0, &k) : pa_sched_plan(&dev, W, 3, 0, &k);
  want(pr == PA_SCHED_GO, kind, "the plan does not go");
  if (!strcmp(kind, "rules") || !strcmp(kind, "sum")) {   /* the computation ended well; the first move home behind it meets the loss */
    lose = 1;
    lost = pa_sched_done(&dev, W, 3, k, 1) == PA_SCHED_LOST;
    want(lost, kind, "the move home behind the computation does not meet the loss");
  } else if (!strcmp(kind, "host") || !strcmp(kind, "part")) {   /* a computation that failed (its units stay), then the host's work */
    want(pa_sched_done(&dev, W, 3, k, 0) == 0, kind, "the failed computation's end moves something");
    lose = 1;
    lost = (!strcmp(kind, "host") ? pa_sched_home(W, 3, &k2) : pa_sched_home_part(W, 3, &k2)) == PA_SCHED_LOST;
    want(lost, kind, "the host's work does not meet the loss");
  } else if (!strcmp(kind, "w")) {   /* the end given another working set than the plan */
    pa_sched_range w2[3] = { W[0], W[1], { NULL, 0, 1 } };
    (void)pa_sched_done(&dev, w2, 3, k, 1);
  } else if (v9a || !strcmp(kind, "piece")) {
  } else if (!strcmp(kind, "empty")) {   /* (a working set of no range: a plan and its end, the host's work and a host part of none) */
    (void)pa_sched_done(&dev, W, 0, k, 1);
    long k3 = 0;
    want(pa_sched_home(W, 0, &k2) == 0 && pa_sched_home_part(W, 0, &k3) == 0, kind, "the host's work of no range moves something");
  } else if (!strcmp(kind, "advice")) {   /* (the sixth piece, streamed, after the edge: A first, B a read copy) */
    pa_sched_range w6[3] = { { ua, pn, 0 }, { NULL, 0, 0 }, { ub, pn, 0 } };
    want(pa_sched_plan(&dev, w6, 3, 0, &k) == PA_SCHED_GO, kind, "the streamed piece's plan does not go");
    lose = 1;
    lost = pa_sched_done_mode(&dev, w6, 3, k, 1, 2, 1, piece, 0, 0) == PA_SCHED_LOST;
    want(lost, kind, "the streamed piece's first move home does not meet the loss");
  } else if (nww) (void)pa_sched_done(&dev, ww, nww, k, 1);
  else (void)pa_sched_done(&dev, W, 3, k, 1);   /* (plan: the end given the working set the plan line names) */
  if (lost) meet_loss();
  if (!strcmp(kind, "advice")) pa_sched_freed(ub, pn, ub, pn);   /* (behind the loss a collection frees B) */
  pa_sched_log_end(lost ? "lost" : "exit");
  FILE *f = fopen(argv[1], "r");
  if (!f) { fprintf(stderr, "sched_lostmove_test: no log %s\n", argv[1]); return 1; }
  size_t got = fread(logtext, 1, sizeof logtext - 1, f); logtext[got] = 0; fclose(f);
  char s[300];
  if (!strcmp(kind, "rules")) {
    snprintf(s, sizeof s, "pa68 sched: return k=%ld u=1 why=site\n", k); want(has(s), kind, "no return of the name by its site");
    want(has("to=host why=return status=3 "), kind, "the name's return did not meet the loss");
    snprintf(s, sizeof s, "pa68 sched: return k=%ld u=2 ", k); want(!has(s), kind, "the result is returned behind a move that met the loss");
  } else if (!strcmp(kind, "sum")) {   /* (the sum's own lines behind its move: handed over all the same) */
    snprintf(s, sizeof s, "pa68 sched: return k=%ld u=3 why=result\n", k); want(has(s), kind, "no return of the sum's value");
    want(has("to=host why=result status=3 "), kind, "the sum's return did not meet the loss");
    snprintf(s, sizeof s, "pa68 sched: handed k=%ld u=3\n", k); want(has(s), kind, "the sum's value is not handed over behind its lost move");
  } else if (!strcmp(kind, "host")) {
    snprintf(s, sizeof s, "pa68 sched: home k=%ld u=1\n", k2); want(has(s), kind, "the host's work does not bring the name home");
    snprintf(s, sizeof s, "pa68 sched: home k=%ld u=2\n", k2); want(!has(s), kind, "the host's work goes on behind a move that met the loss");
  } else if (!strcmp(kind, "part")) {
    snprintf(s, sizeof s, "pa68 sched: home-part k=%ld u=1 ", k2); want(has(s), kind, "the host part does not bring the name home");
    snprintf(s, sizeof s, "pa68 sched: home-part k=%ld u=2 ", k2); want(!has(s), kind, "the host part goes on behind a move that met the loss");
  } else if (!strcmp(kind, "w")) {
    snprintf(s, sizeof s, "pa68 sched: after k=%ld ok=1 w=%#lx:%zu:0,0:0:0,0:0:1\n", k, (unsigned long)(uintptr_t)a, n);   /* (%#lx writes 0 for 0) */
    want(has(s), kind, "the after line does not name the working set it was given");
  } else if (!strcmp(kind, "plan")) {
    snprintf(s, sizeof s, "pa68 sched: plan k=%ld dev=0 w=%#lx:%zu:0,0:0:0,0:0:1 ", k, (unsigned long)(uintptr_t)a, n);
    want(has(s), kind, "the plan line does not name the working set as it found it");
  } else if (!strcmp(kind, "empty")) {
    snprintf(s, sizeof s, "pa68 sched: plan-begin k=%ld dev=0 w=\n", k); want(has(s), kind, "no plan of no range");
    snprintf(s, sizeof s, "pa68 sched: host k=%ld w=\n", k2); want(has(s), kind, "no host's work of no range");
    want(has("pa68 sched: host-part k=") && has(" w=\n"), kind, "no host part of no range");
  } else if (!strcmp(kind, "advice")) {
    want(has(" advice=read-mostly\n"), kind, "B is not advised read-mostly");
    want(has(" mode=stream cut=1 ") && has(" to=host why=stream status=3 "), kind, "the streamed piece's first move does not meet the loss");
    want(has("pa68 sched: unadvise u=14 ") && has(" why=freed\n"), kind, "B's advice does not end where it is freed");
  } else if (untold) {
    want(has(un_dead(kind) ? "pa68 sched: lost-end dev=0 dead=1\n" : "pa68 sched: lost-end dev=0 dead=0\n"), kind, "the log does not tell the loss as it is");
  } else if (v9a) {
    want(!strcmp(kind, "renew") ? has("pa68 sched: renew k=1 ") : !strcmp(kind, "dead") ? has(" to=host why=dead status=3 ") : !strcmp(kind, "stays") ? has(" to=host why=evict status=2 ") && has(" beyond room=") : !strcmp(kind, "own") ? has("pa68 sched: lost-home dev=0\n") && has(" held=0 -> ok\n") : has(" to=host why=evict status=0 "), kind, "the log does not tell it");
  } else if (nww) {
    snprintf(s, sizeof s, ",%#lx:1000:1\n", (unsigned long)(uintptr_t)ww[nww - 1].p);
    if (nww == 18) want(has(s) && !has("+\n"), kind, "the plan-begin line does not name every range of the working set");
    else want(!has(s) && has(":1000:0+\n"), kind, "the plan-begin line of a working set beyond the line does not end in +");
  } else {
    snprintf(s, sizeof s, "pa68 sched: after k=%ld ok=1 mode=keep cut=1 piece=%lld w=%#lx:%zu:0,0:0:0,%#lx:%zu:1\n", kp[0], (long long)piece,
             (unsigned long)(uintptr_t)pa[0], pn, (unsigned long)(uintptr_t)pr2[0], pn);
    want(has(s), kind, "a kept piece's after line does not name the working set it was given");
    snprintf(s, sizeof s, "pa68 sched: after k=%ld ok=1 mode=edge cut=1 piece=%lld keep=0 w=%#lx:%zu:0,0:0:0,%#lx:%zu:1\n", kp[4], (long long)piece,
             (unsigned long)(uintptr_t)pa[4], pn, (unsigned long)(uintptr_t)pr2[4], pn);
    want(has(s), kind, "the edge piece's after line does not name the working set it was given");
    want(has(" mode=finish cut=1 "), kind, "no finish of the computation cut into pieces");
  }
  want(has("pa68 sched: log-end why="), kind, "the log has no end");
  if (!bad) printf("sched_lostmove_test %s: the scheduler's lines are the case's\n", kind);
  return bad;
}
