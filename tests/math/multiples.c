/* multiples.c [PROCESSES]: sin, cos and tan of the value of each size that is nearest to k pi / 2, for every k of 1 to 2^20, against MPFR.  Where a multiple of
   pi / 2 lies next to a value of the format the reduction of the argument cancels most of its bits: so these arguments show a reduction that has too few,
   which operands drawn at random do not.  The runtime core is asked as compiled programs ask it.  It gives no storage back to a C program: every 2048 k are a process of their own */
#define PA_PROGRAM
#include "pa68rt.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#include <mpfr.h>
extern void pa68rt_init(void);
typedef pa_real (*real_fn)(pa_real, pa_ref); typedef pa_lreal (*long_fn)(pa_lreal, pa_ref); typedef int (*mpfr_fn)(mpfr_t, const mpfr_t, mpfr_rnd_t);
static const struct { const char *name; real_fn real, shorter; long_fn longer; mpfr_fn right; } F[] = {
  {"sin", pa68rt_realsin, pa68rt_realsin32, pa68rt_lrealsin, mpfr_sin}, {"cos", pa68rt_realcos, pa68rt_realcos32, pa68rt_lrealcos, mpfr_cos}, {"tan", pa68rt_realtan, pa68rt_realtan32, pa68rt_lrealtan, mpfr_tan}};
static const int bits_of_size[] = {24, 53, 64}; static const char *size_name[] = {"SHORT REAL", "REAL", "LONG REAL"};
enum { LAST = 1 << 20, CHUNK = 2048 };
typedef struct { long asked, wrong, k; double units; } account;   /* k: where it is wrong by most */
static void ask(int b, long from, account *mine) {
  int bits = bits_of_size[b]; mpfr_t pi, w, a, z; mpfr_init2(pi, 400); mpfr_const_pi(pi, MPFR_RNDN); mpfr_init2(w, 400); mpfr_init2(a, bits); mpfr_init2(z, bits);
  for (long k = from; k < from + CHUNK && k <= LAST; k++) {
    mpfr_mul_ui(w, pi, (unsigned long)k, MPFR_RNDN); mpfr_div_2ui(w, w, 1, MPFR_RNDN); mpfr_set(a, w, MPFR_RNDN); long double x = mpfr_get_ld(a, MPFR_RNDN);
    for (int f = 0; f < 3; f++) {
      pa_int st = 0; pa_ref r = {&st, 0}; long double got = b == 0 ? (long double)F[f].shorter((double)x, r) : b == 1 ? (long double)F[f].real((double)x, r) : F[f].longer(x, r);
      F[f].right(z, a, MPFR_RNDN); long double want = mpfr_get_ld(z, MPFR_RNDN); account *t = mine + f; t->asked++;
      if (st || got != want) { t->wrong++; double u = (double)(fabsl(got - want) / ldexpl(1, ilogbl(want) - bits + 1)); if (u > t->units) { t->units = u; t->k = k; } }
    }
  }
}
int main(int argc, char **argv) {
  int processes = argc > 1 ? atoi(argv[1]) : 8, running = 0, lost = 0, bad = 0, chunks = 3 * (LAST / CHUNK);
  account *all = mmap(0, (size_t)chunks * 3 * sizeof(account), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0); if (all == MAP_FAILED) return 2;
  pa_init(); pa68rt_init();
  for (int c = 0; c < chunks || running; ) {
    if (c < chunks && running < processes) { pid_t p = fork(); if (p < 0) return 2; if (p == 0) { ask(c / (LAST / CHUNK), 1 + (long)(c % (LAST / CHUNK)) * CHUNK, all + 3 * c); _exit(0); } c++; running++; continue; }
    int st; if (wait(&st) < 0) return 2; running--; lost += st != 0;
  }
  for (int b = 0; b < 3; b++) for (int f = 0; f < 3; f++) {
    account s = {0, 0, 0, 0}; for (int c = 0; c < LAST / CHUNK; c++) { account *t = all + 3 * (b * (LAST / CHUNK) + c) + f; s.asked += t->asked; s.wrong += t->wrong; if (t->units > s.units) { s.units = t->units; s.k = t->k; } }
    if (s.wrong || s.asked != LAST) { bad++; printf("MULTIPLES FAIL %s of a %s: %ld of %ld wrong, by %.0f units in the last place at most, next to %ld pi / 2\n", F[f].name, size_name[b], s.wrong, s.asked, s.units, s.k); }
  }
  printf("multiples: every k of 1 to %d, three functions in three sizes, %d of 9 not right, %d processes lost\n", LAST, bad, lost); return bad || lost;
}
