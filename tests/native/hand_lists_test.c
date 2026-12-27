/* hand_lists_test.c (V8g): the texts that the layer keeps for loops which are handed routines (rt/c/pa68vec_hand.c, the file itself included below),
   asked for by eight threads that go through the loops together, and beyond both bounds, which are smaller here so that they are met a
   thousand times.  What must hold, though a list is looked for without a lock: every thread that has a text for a loop and its
   routines has the same one, and it is theirs; a list that is refused to one thread is made for none; the bounds are met exactly;
   one routine alone has none; and the report counts every loop that was refused, and names sixteen reasons and how many more there are */
#define HANDED_LISTS 3
#define HANDED_ALL 3000
#include "../../rt/c/pa68vec_hand.c"
const char *(*pa_pos_hook)(int64_t) = NULL;
enum { THREADS = 8, LOOPS = 1200, GOOD = 12, BAD = 20, ASKED = 24, ROUNDS = 8 };
static int failed;
#define CHECK(c, ...) do { if (!(c) && failed++ < 5) { printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static const int32_t sig[4] = { 1, 8, 1, 8 };                                     /* an integer in, an integer out */
static const int32_t two[12] = { 0, 1, 1, 8, 1, 8, 24, 1, 1, 8, 1, 8 }, one[6] = { 0, 1, 1, 8, 1, 8 };   /* the calls: the routine at 0 of the record, the one at 24 */
static const pa_vecprofile none; static const pa_vecfield field[2];
static char code[GOOD + BAD], texts[GOOD][16], whys[BAD][24]; static pa_vecroutine routine[GOOD + BAD]; static pa_vecbody3 loop[LOOPS + 1];
static const pa_vecbody *got[THREADS][LOOPS][ASKED]; static char no[THREADS][LOOPS][ASKED]; static long refusals[THREADS]; static pthread_barrier_t together;
static int wanted(int l, int k) { return (int)(((unsigned)l * 7919u + (unsigned)k * 5u) % (GOOD * GOOD)); }   /* the list that is asked for as the k-th: its two routines */
static const pa_vecbody *ask(const pa_vecbody3 *b, int f, int g) {
  _Alignas(16) char room[PA_VEC_HAND_ROOM]; pa_proc record[2] = { { (pa_code)(void *)&code[f], NULL, 0 }, { (pa_code)(void *)&code[g], NULL, 0 } };
  pa_dpar_for_args a = { .args = record };
  return pa_vec_hand(&a, &b->b, room, sizeof room, 1);
}
static void *run(void *me) {
  int t = (int)(intptr_t)me;
  for (int l = 0; l < LOOPS; l++) {
    pthread_barrier_wait(&together);
    for (int q = 0; q < ASKED; q++) {   /* (all threads ask for the same list at a time, or half of them for its neighbour: at a bound the same list and different ones meet) */
      int k = q ^ (t & l & 1), w = wanted(l, k); const pa_vecbody *e = ask(&loop[l], w / GOOD, w % GOOD);
      if (e) got[t][l][k] = e; else { no[t][l][k] = 1; refusals[t]++; }
    }
    if (l % 100 == 0) for (int k = 0; k < BAD; k++) if (!ask(&loop[l], GOOD + k, 0)) refusals[t]++;
  }
  return NULL;
}
static int lines, named; static char last[200]; static long said = -1;
static void say(const char *l) { if (!lines++) sscanf(strrchr(l, ' '), "%ld", &said); else if (strstr(l, "the loop at")) named++; snprintf(last, sizeof last, "%s", l); }
int main(void) {
  for (int k = 0; k < GOOD + BAD; k++) {
    if (k < GOOD) snprintf(texts[k], sizeof texts[k], "`K`\nr%d", k); else snprintf(whys[k - GOOD], sizeof whys[0], "reason %d", k - GOOD);
    routine[k] = (pa_vecroutine){ .format = PA_VECROUTINE_FORMAT, .fn = &code[k], .node = k, .name = "", .nparams = 1, .sig = sig, .profile = &none, .openclc = k < GOOD ? texts[k] : NULL, .reason = k >= GOOD, .why = k < GOOD ? NULL : whys[k - GOOD] };
  }
  pa_x_vec_routines(routine, GOOD + BAD);
  for (int k = 0; k <= LOOPS; k++) loop[k] = (pa_vecbody3){ .b = { .format = PA_VECBODY_PARTS, .node = k, .nfields = k < LOOPS ? 2 : 1, .record_bytes = 48, .field = field, .profile = &none, .openclc = k < LOOPS ? "a `B1` b `B2` c" : "a `B1` b" },
                                                    .ncalls = k < LOOPS ? 2 : 1, .call = k < LOOPS ? two : one };
  pthread_t th[THREADS]; pthread_barrier_init(&together, NULL, THREADS);
  for (int round = 0; round < ROUNDS; round++) {   /* (a bound that is met beside another thread's look is a matter of nanoseconds: eight thousand times, with everything forgotten between the rounds) */
    for (int h = 0; h < HOMES; h++) { atomic_store(&lists[h], NULL); atomic_store(&tallies[h], NULL); }
    atomic_store(&made_lists, 0); memset(got, 0, sizeof got); memset(no, 0, sizeof no);
    for (int t = 0; t < THREADS; t++) if (pthread_create(&th[t], NULL, run, (void *)(intptr_t)t)) return 2;
    for (int t = 0; t < THREADS; t++) pthread_join(th[t], NULL);
    int all = 0;
    for (int l = 0; l < LOOPS; l++) {
      int mine = 0;
      for (int k = 0; k < ASKED; k++) {
        const pa_vecbody *e = NULL; int refused_to = 0, w = wanted(l, k); char want[32]; snprintf(want, sizeof want, "a r%d b r%d c", w / GOOD, w % GOOD);
        for (int t = 0; t < THREADS; t++) { const pa_vecbody *m = got[t][l][k]; CHECK(!m || !e || m == e, "loop %d, list %d: two texts", l, k); if (m) e = m; refused_to += no[t][l][k]; }
        CHECK(!e || !refused_to, "loop %d, list %d: a text, and refused to %d threads", l, k, refused_to);
        CHECK(!e || (e->format == PA_VECBODY_TOGETHER && !strcmp(e->openclc, want)), "loop %d, list %d: the text %s", l, k, e ? e->openclc : "");
        mine += e != NULL;
      }
      CHECK(mine == (l < HANDED_ALL / HANDED_LISTS ? HANDED_LISTS : 0), "loop %d has %d lists", l, mine); all += mine;   /* (every loop before the bound of all is met has its own) */
    }
    CHECK(all == HANDED_ALL, "%d lists in all", all);
  }
  long kept = 0; for (int t = 0; t < THREADS; t++) kept += refusals[t];
  for (int f = 0; f < GOOD; f++) CHECK(ask(&loop[LOOPS], f, 0) && ask(&loop[LOOPS], f, 0) == ask(&loop[LOOPS], f, 1), "one routine alone, %d", f);
  pa_vec_hand_report(say); int reasons = LOOPS + LOOPS / 100 * BAD;
  char want[64]; snprintf(want, sizeof want, "pa68 vec:   and %d reasons more", reasons - HANDED_NOTES);
  CHECK(said == kept, "%ld loops kept, the report says %ld", kept, said);
  CHECK(named == HANDED_NOTES && lines == HANDED_NOTES + 2 && !strcmp(last, want), "%d reasons named, %d lines, the last: %s", named, lines, last);
  printf("hand_lists: %d rounds of %d threads, %d lists for %d loops, %ld launches refused for %d reasons; %d failed\n", ROUNDS, THREADS, HANDED_ALL, LOOPS, kept, reasons, failed);
  return failed != 0;
}
