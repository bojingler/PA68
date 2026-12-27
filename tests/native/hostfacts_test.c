/* hostfacts_test.c (X272): how `pa68devices --measure host` makes its figures out of times, on a planted clock.  The two units of the tool are
   taken in whole; the clock, the pause, the simulated device, the pool's helped computation and the kernels are stand-ins that move
   the clock by what the case says, so nothing that runs beside the test changes a figure.
     rates   the best of all passes: the first passes run beside a load, a later one does not; the passes end after a second
     help    the lower quartile over rounds in most of which the helpers were kept from the processors; the counts of threads
     split   a round's own difference, whatever the speed of a round; the least figure is the launch's own time, never 0
     record  which file is written, by how many processors other programs kept busy (the system's account is planted too): host.record, or
             host.preliminary, and for how long that one serves the programs that start meanwhile */
#define _GNU_SOURCE
#include <math.h>
#include <pthread.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
static double at = 1000.0; static pthread_mutex_t at_mu = PTHREAD_MUTEX_INITIALIZER;
static void pass_time(double s) { pthread_mutex_lock(&at_mu); at += s; pthread_mutex_unlock(&at_mu); }
/* the machine: this process keeps OWN processors busy all the time, other programs `beside` of them */
#define OWN 5.0
static double beside, others_until, others_since;
static void beside_now(double processors) { others_until += beside * (at - others_since); others_since = at; beside = processors; }
static FILE *planted_open(const char *path, const char *mode) {
  if (strcmp(path, "/proc/stat")) return fopen(path, mode);
  static char text[400]; double all = (others_until + beside * (at - others_since) + OWN * (at - 1000.0)) * (double)sysconf(_SC_CLK_TCK);   /* (a sixth in each field that counts, and what does not count grows faster) */
  snprintf(text, sizeof text, "cpu  %.0f %.0f %.0f %.0f %.0f %.0f %.0f %.0f 7 7\ncpu0 1 1 1 1 1 1 1 1 1 1\n", all / 6, all / 6, all / 6, at * 1e5, at * 3e4, all / 6, all / 6, all / 6);
  return fmemopen(text, strlen(text), "r");
}
static int planted_clock(clockid_t c, struct timespec *t) {
  pthread_mutex_lock(&at_mu); double s = c == CLOCK_MONOTONIC ? at : OWN * (at - 1000.0); pthread_mutex_unlock(&at_mu);
  t->tv_sec = (time_t)s; t->tv_nsec = (long)((s - (double)t->tv_sec) * 1e9); return 0;
}
static int planted_create(pthread_t *t, const pthread_attr_t *a, void *(*f)(void *), void *p);
static int planted_sleep(const struct timespec *t, struct timespec *r) { (void)r; pass_time((double)t->tv_sec + (double)t->tv_nsec * 1e-9); return 0; }
#define clock_gettime planted_clock
#define nanosleep planted_sleep
#define pthread_create planted_create
#define fopen planted_open
#define pa_x_help_claim planted_claim
#define pa_x_help_run planted_run
#define pa_vec_sim_backend planted_sim
#define pa_x_vec_real_op planted_real
#define pa_x_vec_int_op planted_int
#define pa_x_vec_convert planted_convert
#define pa_x_vec_sum_real planted_sum
#define pa_vec_chain planted_chain
#define main tool_main
#include "pa68devhelp.c"
#include "pa68devices.c"
#undef main
#undef fopen
#undef pthread_create
static int bad;
#define EXPECT(c, ...) do { if (!(c)) { bad++; printf("HOSTFACTS FAIL "); printf(__VA_ARGS__); printf("\n"); } } while (0)

/* ---- the kernels: `speed_of` elements a second at any count of threads, `slow` times less in the first passes ---- */
static size_t whole; static int first_passes; static double speed_of = 1e10, slow, floor_time; static _Atomic long alone;   /* (alone: the calls that did the whole of the first class: three a pass) */
static int dividing, host_parts, between;   /* (dividing: the kernel is a division's host part, two of them a round; between: a launch has begun and is not waited for) */
static double length_of(int round) { static const double speed[8] = { 1, 40, 3, 0.5, 900, 1, 7, 60 }; return 5e-6 * speed[round % 8]; }
static void kernel(int first, size_t n) {
  if (dividing) { pass_time(length_of(host_parts++ / 2)); if (between) between = 2; return; }
  long k = first && n == whole ? alone++ : alone - 1;
  pass_time((double)n / speed_of * (k / 3 < first_passes ? slow : 1.0) + floor_time * (double)n / (double)whole);
}
int planted_real(int l, int op, const double *a, const double *b, double s, double *r, size_t n) { (void)l; (void)op; (void)a; (void)b; (void)s; (void)r; kernel(1, n); return 1; }
int planted_int(int l, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n) { (void)l; (void)op; (void)a; (void)b; (void)s; (void)r; kernel(0, n); return 1; }
int planted_convert(int l, int op, const void *a, void *r, size_t n) { (void)l; (void)op; (void)a; (void)r; kernel(0, n); return 1; }
double planted_sum(int l, const double *x, int64_t st, size_t n, int *ok) { (void)l; (void)x; (void)st; (void)ok; kernel(0, n); return 0; }

/* (V9a) the chains of one thread: 200 000 operations at a speed of each kind's own, `slow` times less in the first passes */
static const double chain_speed[4] = { 1e9, 2e9, 5e9, 4e8 };
void planted_chain(int cls) { pass_time(200000.0 / chain_speed[cls] * ((alone - 1) / 3 < first_passes ? slow : 1.0)); }

/* threads refused where a computation of class `refused_class` or a later one wants more than `room` of them, from pass `refused_from` on */
static int room = 1000, refused_from, refused_class;
static int planted_create(pthread_t *t, const pthread_attr_t *a, void *(*f)(void *), void *p) {
  host_part *q = p; int w = (int)(((double)whole + 0.5 * (double)q->n) / (double)q->n);
  return w > room && q->cls >= refused_class && (alone - 1) / 3 >= refused_from ? EAGAIN : pthread_create(t, a, f, p);
}

/* ---- the pool: a run takes its slabs' share and the cost of its helpers; in `held` of 16 rounds they wait twenty times as long ---- */
static double cost_at[65]; static int held, runs, idle = 63, runs_at[65];
int planted_claim(void) { return idle; }
int planted_run(int (*work)(void *, int64_t), void *ctx, int64_t nslabs, int helpers, int *refused, int claimed) {
  (void)work; (void)ctx; (void)claimed; *refused = 0; int t = (int)(nslabs / SLABS_EACH);
  if (nslabs < SLABS_EACH) return 1;   /* (the pool's threads made) */
  runs++; pass_time(SLABS_EACH * SLAB_US * 1e-6 + cost_at[t] * (runs_at[t]++ % 16 < held ? 20.0 : 1.0)); return helpers + 1;
}

/* ---- the device: a launch takes the caller `call`, the device's thread wakes after `wake` and takes a part as long as the host's; a division
   costs `extra` more, at its end.  Two launches a round.  The rounds differ in speed by a factor of 1800, and in every fourth one launch of the
   two takes thirty times as long as its round: the divided one in one half of them, the part alone in the other ---- */
static double call = 0.4e-6, wake = 2e-6, extra, ends; static int launches;
static int sim_attach(const char *s, pa_vec_device *out, int max, int *found) { (void)s; (void)max; memset(out, 0, sizeof *out); *found = 1; return PA_VEC_OK; }
static int sim_start(pa_vec_device *d, pa_vec_launch *l) {
  (void)d; (void)l; int round = launches / 2, second = launches++ % 2; pass_time(call);
  ends = at + wake + length_of(round) * ((round % 8 == 3 && second) || (round % 8 == 7 && !second) ? 30.0 : 1.0); between = 1; return PA_VEC_OK;
}
static int sim_end(pa_vec_device *d, double limit, pa_vec_launch *l) { (void)d; (void)limit; (void)l; if (ends > at) pass_time(ends - at); if (between == 2) pass_time(extra); between = 0; return PA_VEC_OK; }
const pa_vec_backend planted_sim = { .word = "sim", .attach = sim_attach, .launch = sim_start, .wait = sim_end };

static void host_rates(void) {
  host_figures g; memset(&g, 0, sizeof g); whole = (size_t)2 << 20; int counts[] = { 1, 2, 4, 8, 13 }; g.n = 5; memcpy(g.counts, counts, sizeof counts);
  slow = 5; first_passes = 4; alone = 0; idle = 63;
  int st = host_measure(&g, 0);
  EXPECT(st == 0 && alone == 3 * HOST_PASSES, "rates: status %d after %ld passes of %d", st, (long)alone / 3, HOST_PASSES);
  for (int c = 0; c < 4; c++) for (int i = 0; i < g.n; i++) EXPECT(g.v[c][i] == 1000, "rates: class %d at %d threads: %ld, not 1000, beside a load in 4 of %d passes", c, counts[i], g.v[c][i], HOST_PASSES);
  for (int c = 0; c < 4; c++) EXPECT(fabs(g.one[c] / chain_speed[c] - 1) < 1e-6, "rates: chains of kind %d: %.6g, not %.6g, beside a load in 4 of %d passes", c, g.one[c], chain_speed[c], HOST_PASSES);
  /* over the figures of a record before: the better of each */
  host_figures b = g; b.one[1] = 7e9; b.one[2] = 1e6; b.v[0][1] = 2500; b.v[1][0] = 7; b.split = 1e-7; b.v[4][2] = 1; alone = 0; first_passes = 0; host_measure(&b, 1);
  EXPECT(b.v[0][1] == 2500 && b.v[1][0] == 1000 && b.split == 1e-7 && b.v[4][2] == 1, "rates: over a record before: %ld %ld %g %ld", b.v[0][1], b.v[1][0], b.split, b.v[4][2]);
  EXPECT(b.one[1] == 7e9 && fabs(b.one[2] / chain_speed[2] - 1) < 1e-6, "rates: chains over a record before: %.6g %.6g", b.one[1], b.one[2]);
  /* a pass that takes 0.4 s: no fourth after a second; one that takes three: none behind the first */
  memset(g.v, 0, sizeof g.v); alone = 0; floor_time = 0.4 / 60; host_measure(&g, 0); EXPECT(alone == 9, "rates: %ld passes of 0.4 s in a second, not 3", (long)alone / 3);
  memset(g.v, 0, sizeof g.v); alone = 0; floor_time = 3.0 / 60; host_measure(&g, 0); EXPECT(alone == 3, "rates: %ld passes of 3 s, not 1", (long)alone / 3);
  floor_time = 0;
  /* more than four threads refused: from the first pass on the counts end there; from the third on the two before it are the measurement */
  memset(g.v, 0, sizeof g.v); alone = 0; room = 4; refused_from = 2; st = host_measure(&g, 0);
  EXPECT(st == 0 && g.n == 5 && alone == 9 && g.v[0][4] == 1000 && g.v[3][4] == 1000, "rates: threads refused in the third pass: status %d, %d counts, %ld passes, %ld", st, g.n, (long)alone / 3, g.v[3][4]);
  memset(g.v, 0, sizeof g.v); alone = 0; refused_from = 0; st = host_measure(&g, 0);
  EXPECT(st == 0 && g.n == 3 && g.v[0][2] == 1000 && g.v[3][2] == 1000 && !g.v[0][3], "rates: threads refused from the first pass on: status %d, %d counts", st, g.n);
  int e = dup(2), no = open("/dev/null", O_WRONLY); dup2(no, 2); memset(g.v, 0, sizeof g.v); g.n = 5; alone = 0; refused_class = 1; st = host_measure(&g, 0); dup2(e, 2); close(e); close(no);
  EXPECT(st == 1, "rates: threads refused behind the first class of the first pass: status %d, %d counts, %ld", st, g.n, g.v[1][4]);
  room = 1000; refused_class = 0;
}
static void helpers_cost(void) {
  char l[64];
  for (held = 0; held <= 11; held += 11) { memset(runs_at, 0, sizeof runs_at); int st = pa_devices_help_at(24, l, sizeof l); EXPECT(st == 0 && !strcmp(l, "0 12 14 18 26 34"), "help: the helpers held in %d rounds of 16: %d \"%s\"", held, st, l); }
  held = 0; EXPECT(pa_devices_help_at(1, l, sizeof l) == 0 && !strcmp(l, "0"), "help: one thread: \"%s\"", l);
  idle = -1; EXPECT(pa_devices_help_at(4, l, sizeof l) == -1, "help: a pool that gives no helpers"); idle = 63;
}
static void division(void) {
  static const double extras[] = { 0, 1e-7, 3e-6, 250e-6 };
  for (int i = 0; i < 4; i++) {
    extra = extras[i]; launches = host_parts = 0; dividing = 1; double s = pa_devices_split_lat(), want = extra > call ? extra : call; dividing = 0;
    EXPECT(launches >= 40 && fabs(s - want) < 3e-9, "split: %.4g s in %d rounds where the division costs %.4g beyond its parts and the launch takes %.4g", s, launches / 2, extra, call);
  }
}
/* ---- the files ---- */
static char dir[300], kept[400], early[400], out[400], said[4000], file[4000]; static int measured, status;
static const char *slurp(const char *p, char *b) { FILE *f = fopen(p, "r"); size_t n = f ? fread(b, 1, 3999, f) : 0; b[n] = 0; if (f) fclose(f); return b; }
static int there(const char *p) { return access(p, F_OK) == 0; }
static void aged(double minutes) { struct timespec t[2]; t[0].tv_sec = t[1].tv_sec = time(NULL) - (time_t)(minutes * 60); t[0].tv_nsec = t[1].tv_nsec = 0; utimensat(AT_FDCWD, early, t, 0); }
/* the tool, started by a program (child) or by hand, while other programs keep so many processors busy */
static void measure_beside(double processors, int child) {
  beside_now(processors); if (child) setenv("PA68_VEC_PARENT", "1", 1); else unsetenv("PA68_VEC_PARENT");
  fflush(stdout); int o = dup(1), e = dup(2), to = open(out, O_WRONLY | O_CREAT | O_TRUNC, 0644), no = open("/dev/null", O_WRONLY); dup2(to, 1); dup2(no, 2);
  alone = 0; status = measure_host(); fflush(stdout); dup2(o, 1); dup2(e, 2); close(o); close(e); close(to); close(no); measured = alone > 0; slurp(out, said);
}
static int says(const char *w) { return strstr(said, w) != NULL; }
static void preliminary(const char *old, const char *new) {   /* host.preliminary with one text in the place of another */
  char b[4000]; slurp(early, b); char *p = strstr(b, old); EXPECT(p, "record: no \"%s\" in host.preliminary", old); if (!p) return;
  FILE *f = fopen(early, "w"); fprintf(f, "%.*s%s%s", (int)(p - b), b, new, p + strlen(old)); fclose(f);
}
static void records(void) {
  snprintf(dir, sizeof dir, "%s/hostfacts.XXXXXX", getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp"); if (!mkdtemp(dir)) { bad++; return; }
  setenv("XDG_CACHE_HOME", dir, 1); unsetenv("PA68_VEC_CACHE"); unsetenv("PA68_HOST_QUIET");
  snprintf(kept, sizeof kept, "%s/pa68/devices/host.record", dir); snprintf(early, sizeof early, "%s/pa68/devices/host.preliminary", dir); snprintf(out, sizeof out, "%s/out", dir);
  speed_of = 4e8; slow = 1; first_passes = 0; extra = 3e-6;   /* (three passes in a second) */
  measure_beside(1.4, 1); EXPECT(status == 0 && measured && there(kept) && !there(early) && !says("preliminary") && !strcmp(slurp(kept, file), said), "record: 1.4 processors busy: status %d, host.record %d, preliminary %d", status, there(kept), there(early));
  measure_beside(1.6, 0); EXPECT(measured && says("preliminary 1") && there(early) && !strcmp(slurp(early, file), said) && strstr(slurp(kept, file), PA68_VERSION " [") && !strstr(file, "preliminary"), "record: 1.6 processors busy, and a host.record there: it stays as it is, and host.preliminary is written");
  unlink(kept); measure_beside(0, 1); EXPECT(!measured && status == 0 && says("preliminary 1") && !there(kept) && !strcmp(slurp(early, file), said), "record: a program right behind it takes host.preliminary (measured %d)", measured);
  aged(0.9); measure_beside(50, 1); EXPECT(!measured, "record: after 54 seconds it still serves");
  aged(1.1); measure_beside(50, 1); EXPECT(measured && says("preliminary 2") && !there(kept), "record: after 66 seconds the machine is measured again");
  aged(1.9); measure_beside(50, 1); EXPECT(!measured, "record: the second serves two minutes"); aged(2.1); measure_beside(50, 1); EXPECT(measured && says("preliminary 3"), "record: and no longer");
  measure_beside(50, 0); EXPECT(measured && says("preliminary 4"), "record: by hand it is measured at once");
  slow = 3; first_passes = 1000; aged(100); measure_beside(50, 1); EXPECT(measured && says("rate.tree_at = 40 ") && says("preliminary 5"), "record: a worse measurement takes nothing from the one before: %s", said);
  slow = 0.5; aged(100); measure_beside(0.1, 1); EXPECT(measured && says("rate.int64_at = 80 ") && there(kept) && !there(early) && !says("preliminary"), "record: a quiet machine behind it: host.record, and host.preliminary is gone");
  slow = 1; unlink(kept); measure_beside(50, 1); preliminary("preliminary 1", "preliminary 40");
  aged(1023); measure_beside(50, 1); EXPECT(!measured, "record: after many it serves for 17 hours"); aged(1025); measure_beside(50, 1); EXPECT(measured && says("preliminary 41"), "record: and no longer than that");
  static const char *const wrong[][2] = { { PA68_VERSION " [", "0.0.1 [" }, { "name = ", "name = Another " }, { "limits.compute_units = ", "limits.compute_units = 9" }, { "rate.int64_at = ", "rate.int64_at = x" },
    { "rate.tree_at = 40", "rate.tree_at = 0" }, { "rate.help_at = 0", "rate.help_at = -1" }, { "rate.split_lat = ", "rate.split_lat = -" }, { ", preliminary 1", "" }, { "[host]", "[device]" },
    { "rate.binary32 = ", "rate.binary32 = -" }, { "rate.int64 = ", "rate.nothing = " } };   /* (V9a: the last two) */
  for (size_t i = 0; i < sizeof wrong / sizeof wrong[0]; i++) {
    unlink(early); measure_beside(50, 1); preliminary(wrong[i][0], wrong[i][1]); measure_beside(50, 1);
    EXPECT(measured && says("preliminary 1"), "record: a host.preliminary with \"%s\" is taken", wrong[i][1]);
  }
  unlink(early); mkfifo(early, 0644); measure_beside(50, 1); EXPECT(measured && status == 0, "record: a host.preliminary that is a named pipe");
  unlink(early); unlink(kept); setenv("PA68_HOST_QUIET", "91", 1); measure_beside(90, 1); EXPECT(there(kept) && !there(early), "record: PA68_HOST_QUIET=91 keeps what is measured beside 90");
  unlink(kept); setenv("PA68_HOST_QUIET", "0", 1); measure_beside(0.5, 1); EXPECT(!there(kept) && there(early), "record: PA68_HOST_QUIET=0 keeps nothing beside half a processor"); unsetenv("PA68_HOST_QUIET");
  char lock[420]; snprintf(lock, sizeof lock, "%s.lock", kept); int fd = open(lock, O_RDWR | O_CREAT, 0644); flock(fd, LOCK_EX);
  measure_beside(50, 1); EXPECT(status == 0 && !measured && says("preliminary 1"), "record: while another program measures, host.preliminary serves");
  unlink(early); measure_beside(50, 1); EXPECT(status == 3 && !measured && !said[0], "record: where there is none nothing is measured: status %d", status); close(fd);
  setenv("PA68_VEC_CACHE", "off", 1); measure_beside(50, 1); EXPECT(status == 0 && measured && !there(early) && !there(kept) && says("preliminary 1"), "record: PA68_VEC_CACHE=off writes no file"); unsetenv("PA68_VEC_CACHE");
  const char *rest[] = { kept, early, lock, out }; for (int i = 0; i < 4; i++) unlink(rest[i]);
  snprintf(file, sizeof file, "%s/pa68/devices", dir); rmdir(file); snprintf(file, sizeof file, "%s/pa68", dir); rmdir(file); if (rmdir(dir)) { bad++; printf("HOSTFACTS FAIL record: files are left in %s\n", dir); }
}
int main(void) {
  for (int t = 0; t < 65; t++) cost_at[t] = (10 + t) * 1e-6;
  host_rates(); helpers_cost(); division(); records();
  printf(bad ? "hostfacts_test: %d wrong\n" : "hostfacts_test ok\n", bad); return bad != 0;
}
