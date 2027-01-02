/* pa68devices.c - the installation's tool for devices (plan/x172_design.md 6.3; spec/vec.md 6.4): it lists the devices
   of a list and their records, verifies and measures one device for the runtime (in a child process of the program,
   which ends it at a time limit), writes a record file in its canonical form, and writes given values into a device's
   facts' file.  Linked with the record's and the sim's objects (not the layer's: it attaches only what it is asked to). */
#define _GNU_SOURCE
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <unistd.h>
#include "pa68vec.h"
#ifndef PA68_VERSION
#define PA68_VERSION "unknown"
#endif
#ifndef PA68_SPECIFICATION
#define PA68_SPECIFICATION "unknown"
#endif

static const char help[] =
  "Usage: pa68devices [switch]... [LIST]\n"
  "\n"
  "Lists the devices of LIST (PA68_VEC when no LIST is given) and their records; verifies and measures a device for the\n"
  "runtime, which runs it as a child with a time limit; writes a record file in its canonical form; writes given values\n"
  "into a device's facts' file.  LIST is none, or items separated by commas: sim:FILE, cuda, opencl, each with\n"
  "selectors behind colons (an ordinal, gpu, cpu, accelerator, a name, a prefix of the UUID, copies), and the word verify.\n"
  "\n"
  "Switches:\n"
  "  --measure ITEM      verify and measure the device of ITEM (one item of LIST) that --uuid names; write its record\n"
  "                      to the standard output and, unless PA68_VEC_CACHE=off, to its facts' file; --measure host\n"
  "                      measures the processor's rates for the layer's cost model (host.record)\n"
  "  --uuid UUID         the device --measure verifies\n"
  "  --limit SECONDS     the time the runtime gives --measure (a verification is ended there)\n"
  "  --show FILE         write the record file FILE in its canonical form\n"
  "  --verify ITEM       verify every device of ITEM (one item of LIST) at a larger operand set and say op by op what\n"
  "                      differs from the host; the status is 0 where every device passed with binary64 and nothing\n"
  "                      differed\n"
  "  --set UUID          write the values KEY=VALUE that follow into the facts' file of that device, as given\n"
  "  --help              show this text and end\n"
  "  --version           show the version and end\n"
  "  --                  the end of the switches\n"
  "\n"
  "Environment: PA68_VEC (the list), PA68_VEC_CACHE=off (keep no facts' file), XDG_CACHE_HOME or HOME (where the\n"
  "facts' files lie: pa68/devices/UUID.record), PA68_VEC_TUNE=ITEM=VALUE,... for a run (attach=wait|async,\n"
  "min_shared=BYTES, probe_limit=SECONDS), PA68_VEC_MEMORY=AMOUNT, PA68_VEC_VERBOSE=1, PA68_VEC_SITES=off,\n"
  "PA68_HOST_QUIET=PROCESSORS (how many processors other programs may keep busy while the host is measured,\n"
  "1.5 unless set, for its record to be kept).\n";

/* a command line it does not take: one line on the standard error and the status 2, as every tool (X93) */
static int refuse(const char *fmt, const char *a) { fprintf(stderr, "pa68devices: "); fprintf(stderr, fmt, a); fprintf(stderr, " (pa68devices --help lists the switches)\n"); return 2; }
static const pa_vec_backend *backend_named(const char *word) {
  return !strcmp(word, "sim") ? &pa_vec_sim_backend : !strcmp(word, "opencl") ? &pa_vec_opencl_backend
       : !strcmp(word, "cuda") ? &pa_vec_cuda_backend : NULL;   /* (X176a, X176b) */
}

/* (X176b) a device's facts as one library sees it: UUID-LIBRARY.record, the sim's UUID.record */
static const char *facts_id(const char *uuid, const char *library) {
  static char id[96]; snprintf(id, sizeof id, "%s%s%s", uuid, strcmp(library, "sim") ? "-" : "", strcmp(library, "sim") ? library : "");
  return id;
}
static int facts_file(const char *uuid, char *out, size_t cap, int make_dirs) {
  const char *x = getenv("XDG_CACHE_HOME"), *h = getenv("HOME"); char dir[512];
  if (x && *x) snprintf(dir, sizeof dir, "%s/pa68/devices", x);
  else if (h && *h) snprintf(dir, sizeof dir, "%s/.cache/pa68/devices", h);
  else return 0;
  if (make_dirs) {   /* every directory of the path, as mkdir -p */
    char p[512]; snprintf(p, sizeof p, "%s", dir);
    for (char *c = p + 1; *c; c++) if (*c == '/') { *c = 0; mkdir(p, 0755); *c = '/'; }
    if (mkdir(p, 0755) != 0 && errno != EEXIST) return 0;
  }
  snprintf(out, cap, "%s/%s.record", dir, uuid);
  return 1;
}
/* writes a record of one device to path, through a temporary name and a rename (two programs never read half a record) */
static int write_facts(const char *path, const pa_vec_record *r) {
  char tmp[600]; snprintf(tmp, sizeof tmp, "%s.%d.tmp", path, (int)getpid());
  FILE *f = fopen(tmp, "w"); if (!f) return 0;
  fprintf(f, "pa68 device record 1\n"); pa_vec_write_record(f, r, "[device]");
  int ok = fclose(f) == 0 && rename(tmp, path) == 0;
  if (!ok) unlink(tmp);
  return ok;
}

const int pa_vec_told_none = 1;   /* (V11) the word `verify` in PA68_VEC is the program's that asks, which tells of it (rt/c/pa68vec_told.h) */
static int looked_at(const char *word, int there, int max) {   /* a program looks at so many devices of a library, and so does the tool */
  if (there > max) fprintf(stderr, "pa68devices: %s: %d devices are there; the first %d are looked at, and the others passed over (a driver's own variable narrows what it shows: CUDA_VISIBLE_DEVICES of NVIDIA's)\n", word, there, max);
  return there > max ? max : there;
}
static int attach_item(const char *text, pa_vec_device *out, int max, int *found, const pa_vec_backend **be) {
  pa_vec_item it[1]; int n = pa_vec_parse_list(text, it, 1);
  if (n != 1 || strchr(text, ',') || !strcmp(it[0].word, "verify")) return -1;   /* (one item, and one that names devices) */
  *be = backend_named(it[0].word);
  if (!*be) { *found = 0; return 0; }
  int nf = 0; (*be)->attach(it[0].file, out, max, &nf); nf = looked_at(it[0].word, nf, max);
  int k = 0;
  for (int i = 0; i < nf; i++) if (pa_vec_selects(&it[0], &out[i])) { if (k != i) { out[k] = out[i]; *(pa_vec_device **)out[k].backend_device = &out[k]; } k++; }
  *found = k;
  return 1;
}

static void passed_over(const char *line) { fprintf(stderr, "pa68devices: %s\n", line); }
static int cache_off(void) { const char *c = getenv("PA68_VEC_CACHE"); return c && !strcmp(c, "off"); }
static int measure(const char *item, const char *uuid) {
  pa_vec_device ds[8]; int nf = 0; const pa_vec_backend *be = NULL;
  int r = attach_item(item, ds, 8, &nf, &be);
  if (r < 0) return refuse("--measure takes one item of a list that names devices, not %s", item);
  if (!be) { fprintf(stderr, "pa68devices: %s: not built in this release\n", item); return 1; }
  pa_vec_device *d = NULL;
  for (int i = 0; i < nf; i++) if (!strcmp(pa_vec_get_text(&ds[i].rec, "uuid", ""), uuid)) d = &ds[i];
  if (!d) { fprintf(stderr, "pa68devices: %s has no device with the UUID %s\n", item, uuid); return 1; }
  pa_vec_record found;
  int st = d->set_aside ? PA_VEC_BROKEN : be->verify(d, &found, 0);
  pa_vec_record out = d->rec;   /* what it announced, and what was found over it */
  if (d->set_aside) { memset(&found, 0, sizeof found); pa_vec_set(&found, pa_vec_key_index("state.verification"), "failed: it could not be attached", PA_VF_VERIFIED); }
  for (int k = 0; k < pa_vec_nkeys; k++) if (found.state[k] >= PA_VF_VERIFIED) { strcpy(out.value[k], found.value[k]); out.state[k] = found.state[k]; }
  strcpy(out.refused, found.refused);
  pa_vec_set(&out, pa_vec_key_index("pa68.version"), PA68_VERSION, PA_VF_VERIFIED);
  char with[PA_VEC_VALUE]; snprintf(with, sizeof with, "pa68devices %s", PA68_VERSION);
  pa_vec_set(&out, pa_vec_key_index("state.measured_with"), with, PA_VF_MEASURED);
  out.nlies = 0;
  /* what a person took away from the device stands in the file that is written anew, and goes with it (the program that has this one measured tells of it) */
  char path[600]; int kept = !cache_off() && facts_file(facts_id(uuid, d->library), path, sizeof path, 0); struct stat is;
  if (kept && stat(path, &is) == 0 && S_ISREG(is.st_mode)) {
    int by_hand = !getenv("PA68_VEC_PARENT");
    if (pa_vec_read_given(path, uuid, &out, by_hand ? passed_over : NULL) <= 0 && by_hand) fprintf(stderr, "pa68devices: %s is no whole record: what else was given there by hand is lost\n", path);
  }
  printf("pa68 device record 1\n"); pa_vec_write_record(stdout, &out, "[device]"); fflush(stdout);
  if (st == PA_VEC_OK && kept) {
    if (facts_file(facts_id(uuid, d->library), path, sizeof path, 1) && !write_facts(path, &out)) fprintf(stderr, "pa68devices: cannot write %s\n", path);
  }
  for (int i = 0; i < nf; i++) if (be->detach) be->detach(&ds[i]);
  return st == PA_VEC_OK ? 0 : 1;
}

/* (X176a) --verify ITEM: pa68vecverify.c's comparison of every device of ITEM, op by op on the standard output
   (tests/vec/exact-check.py reads it) */
static int verify_all(const char *item) {
  pa_vec_device ds[8]; int nf = 0; const pa_vec_backend *be = NULL;
  int r = attach_item(item, ds, 8, &nf, &be);
  if (r < 0) return refuse("--verify takes one item of a list that names devices, not %s", item);
  if (!be) { fprintf(stderr, "pa68devices: %s: not built in this release\n", item); return 1; }
  if (nf == 0) { printf("%s: no device\n", item); return 1; }
  int bad = 0;
  for (int i = 0; i < nf; i++) {
    pa_vec_device *d = &ds[i];
    printf("[device] %s %d \"%s\"\n", d->library, d->ordinal, pa_vec_get_text(&d->rec, "name", "?")); fflush(stdout);
    if (d->set_aside) { printf("set aside: %s\n", d->why); bad = 1; continue; }
    pa_vec_record found;
    int st = strcmp(d->library, "sim") ? pa_vec_verify_device(be, d, &found, 60, stdout, 1) : be->verify(d, &found, 60);   /* (a simulated device looks at itself: it copies nothing, as the comparison would have it) */
    pa_vec_write_record(stdout, &found, "[found]");
    /* what a person took away counts for the programs still: a new driver may have repaired what it was given for */
    char path[600]; const char *id = pa_vec_get_text(&d->rec, "uuid", "-"); struct stat is; pa_vec_record hand, seen = found; memset(&hand, 0, sizeof hand);
    if (!cache_off() && facts_file(facts_id(id, d->library), path, sizeof path, 0) && stat(path, &is) == 0 && S_ISREG(is.st_mode)) {
      if (pa_vec_read_given(path, id, &hand, passed_over) <= 0) printf("%s is no whole record: what else was given there by hand is not known\n", path);
      for (int g = 0; g < hand.ngiven; g++) {
        int k = hand.given_key[g]; char was[100];
        if (!pa_vec_has(&seen, k)) { strcpy(seen.value[k], d->rec.value[k]); seen.state[k] = d->rec.state[k]; }
        printf("given by hand: %s = %s (%s); to take it back: pa68devices --set %s %s=%s\n", pa_vec_keys[k].name, hand.given_value[g], pa_vec_found_text(&seen, k, was, sizeof was), id, pa_vec_keys[k].name,
               pa_vec_has(&seen, k) ? seen.value[k] : "VALUE");
      }
    }
    if (st != PA_VEC_OK || strcmp(pa_vec_get_text(&found, "binary64", ""), "native") != 0) bad = 1;
    if (found.refused[0]) bad = 1;   /* (no loop is given to it) */
    static const char *const want[][2] = { { "binary32.div", "correct" }, { "binary32.denormals", "yes" }, { "binary32.contract", "no" }, { "binary64.sqrt", "correct" }, { "binary32.sqrt", "correct" }, { "binary32.round", "nearest" } };
    if (strcmp(d->library, "sim") != 0) for (size_t k = 0; k < sizeof want / sizeof want[0]; k++) if (strcmp(pa_vec_get_text(&found, want[k][0], ""), want[k][1]) != 0) bad = 1;
    fflush(stdout);
  }
  for (int i = 0; i < nf; i++) if (be->detach) be->detach(&ds[i]);
  return bad;
}

/* (X176c) --measure host: the host's rates for the cost model (plan/x177_design.md 5.1): per class, the elements a second of the runtime's vector kernels (pa68simd.c) at 1, 2, 4, ... threads up
   to the processors this process may run on (its affinity mask; at most 64), the least time of all rounds, three in each
   of the passes over all classes and counts (X272: at most HOST_PASSES within a second), every
   thread timed from one start before the threads are let go: binary64 (a + b, 24 bytes an element), int64 (a + b with its
   overflow test, 24), conversion (ROUND, 16) and the sum's tree (the kernel over pieces, 8).  The rows take a small fixed
   storage (2 Mi elements, 48 MB in all: the review of X176c, C1), so the rates are those of rows that the processors'
   caches hold among many threads: they overstate the host for rows beyond the caches, which keeps work on the host where
   the two are close.  The record keeps the rates at every thread count measured (rate.binary64_at ...: tens of millions
   of elements a second at 1, 2, 4, ... threads, the last at limits.compute_units), and binary32, which has no kernel of the
   runtime and no offer in this release, is not measured.  (X177f) Then the two terms of co-execution (rt/c/pa68devhelp.c):
   what calling idle workers of the pool costs (rate.help_at, at the same counts of threads) and the division's own cost on
   the simulated device (rate.split_lat).
   (V9a) And what a compiled loop's body gets of one thread: rate.binary64, .binary32, .int64 and .conversion are operations a second
   of a chain in which each waits for the one before, rate.device_bw the bytes a second of one thread's a + b.  The model scales the
   measured time of a loop's iterations by them (body_time in rt/c/pa68vec.c).
   It is written to host.record in the facts' directory first (unless PA68_VEC_CACHE=off), then to the standard output: a
   child whose program has ended goes on, writes the file and ends (C5).  One measurement at a time: a second finds the
   lock of host.record taken and measures nothing (status 3), so no figure is taken under another measurement's load.

   (X272) host.record stays until PA/68 changes, and every figure is one of time: beside 64 programs that go through the memory the
   rates came out 20 to 50 times too low, and no number of rounds finds the machine's own rate there.  Nor does a figure
   show it: such a load is steady.  So the measurement asks the system how many processors other programs kept busy
   meanwhile (/proc/stat less this process's own time; the program that waits for the rates is one of them, with its one thread).  Where that is
   more than HOST_QUIET (PA68_HOST_QUIET=PROCESSORS; a large number: whatever is measured is kept), however large the machine is (two programs that go
   through the memory halve the rates of 128 processors, eight take three quarters of them; programs that only count do little below thirty), the figures are
   right for the moment and not for good: they go to host.preliminary, and host.record, where there is one, stays as it is.  A program that
   finds no host.record takes host.preliminary for a minute from the first time, two minutes from the second, twice as long
   each time (HOST_TRIES: a day at the most), and behind that the machine is measured again, the best of all these
   measurements kept figure by figure: whatever runs beside a measurement makes a rate lower and a cost higher.  So a machine that is never
   quiet is measured some ten times and not at every program's start. */
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <sys/file.h>
#include <time.h>
#include <cpuid.h>
extern int pa_x_vec_real_op(int level, int op, const double *a, const double *b, double s, double *r, size_t n);
extern int pa_x_vec_int_op(int level, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
extern int pa_x_vec_convert(int level, int op, const void *a, void *r, size_t n);
extern double pa_x_vec_sum_real(int level, const double *x, int64_t st, size_t n, int *ok);
extern int pa_devices_help_at(int units, char *list, size_t cap);   /* (X177f) rt/c/pa68devhelp.c */
extern double pa_devices_split_lat(void);
static double host_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
static void cpu_brand(char *out, size_t cap) {
  unsigned r[12] = { 0 }, a, b, c, d;
  if (__get_cpuid(0x80000000u, &a, &b, &c, &d) && a >= 0x80000004u)
    for (unsigned k = 0; k < 3; k++) __get_cpuid(0x80000002u + k, &r[4 * k], &r[4 * k + 1], &r[4 * k + 2], &r[4 * k + 3]);
  char s[49]; memcpy(s, r, 48); s[48] = 0;
  char *p = s; while (*p == ' ') p++;
  snprintf(out, cap, "%s", *p ? p : "a processor");
  size_t l = strlen(out); while (l > 0 && out[l - 1] == ' ') out[--l] = 0;
}
/* the threads wait at a gate until every one is made (state 1: run; 2: one was refused, give up), then run three rounds,
   each between two barriers: the threads are made outside the time */
typedef struct { pthread_mutex_t mu; pthread_cond_t cv; int state; pthread_barrier_t go; } host_gate;
typedef struct { int cls; const char *a, *b; char *r; size_t n; host_gate *g; } host_part;
static volatile double host_sink;
static void host_kernel(host_part *q) {
  int ok = 1;
  switch (q->cls) {
    case 0: pa_x_vec_real_op(-1, 1, (const double *)q->a, (const double *)q->b, 0, (double *)q->r, q->n); break;
    case 1: pa_x_vec_int_op(-1, 1, (const int64_t *)q->a, (const int64_t *)q->b, 0, (int64_t *)q->r, q->n); break;
    case 2: pa_x_vec_convert(-1, 3, q->a, q->r, q->n); break;
    default:   /* (the kernel takes a bounded number of elements, the library's tree above it: pieces of 256 Ki) */
      for (size_t at = 0; at < q->n; at += (size_t)1 << 18) {
        size_t m = q->n - at < ((size_t)1 << 18) ? q->n - at : (size_t)1 << 18;
        host_sink = pa_x_vec_sum_real(-1, (const double *)q->a + at, 1, m, &ok);
      }
      break;
  }
}
static void *host_run(void *p) {
  host_part *q = p; host_gate *g = q->g;
  pthread_mutex_lock(&g->mu); while (g->state == 0) pthread_cond_wait(&g->cv, &g->mu); int run = g->state == 1; pthread_mutex_unlock(&g->mu);
  if (!run) return NULL;
  for (int round = 0; round < 3; round++) { pthread_barrier_wait(&g->go); host_kernel(q); pthread_barrier_wait(&g->go); }
  return NULL;
}
static void host_open(host_gate *g, int state) { pthread_mutex_lock(&g->mu); g->state = state; pthread_cond_broadcast(&g->cv); pthread_mutex_unlock(&g->mu); }
/* elements a second of class cls over n elements cut into w parts, one thread each, the least time of three rounds, each
   timed from before its threads are let go to when the last has ended (C4; -1 where a thread could not be made) */
static double host_rate(int cls, const char *a, const char *b, char *r, size_t n, int w) {
  pthread_t t[64]; host_part parts[64]; double best = 1e9; host_gate g;
  pthread_mutex_init(&g.mu, NULL); pthread_cond_init(&g.cv, NULL); g.state = 0;
  if (pthread_barrier_init(&g.go, NULL, (unsigned)w + 1) != 0) return -1.0;
  int made = 0;
  for (int k = 0; k < w; k++) {
    size_t lo = n * (size_t)k / (size_t)w, hi = n * (size_t)(k + 1) / (size_t)w;
    parts[k] = (host_part){ cls, a + 8 * lo, b + 8 * lo, r + 8 * lo, hi - lo, &g };
    if (pthread_create(&t[k], NULL, host_run, &parts[k]) != 0) break;
    made++;
  }
  host_open(&g, made == w ? 1 : 2);
  if (made == w)
    for (int round = 0; round < 3; round++) {
      double t0 = host_now();
      pthread_barrier_wait(&g.go);
      pthread_barrier_wait(&g.go); double dt = host_now() - t0; if (dt < best) best = dt;
    }
  for (int k = 0; k < made; k++) pthread_join(t[k], NULL);
  pthread_barrier_destroy(&g.go); pthread_cond_destroy(&g.cv); pthread_mutex_destroy(&g.mu);
  return made == w ? (double)n / best : -1.0;
}
/* (V9a) operations a second of a chain of one kind, the least time of five rounds */
static double chain_rate(int cls) {
  double best = 1e9;
  for (int round = 0; round < 5; round++) { double t0 = host_now(); pa_vec_chain(cls); double dt = host_now() - t0; if (dt < best) best = dt; }
  return 200000.0 / best;
}
enum { HOST_PASSES = 12, HOST_TRIES = 11, HOST_COUNTS = 8 };
#define HOST_QUIET 1.5
static const char *const host_lists[] = { "rate.binary64_at", "rate.int64_at", "rate.conversion_at", "rate.tree_at", "rate.help_at" };
typedef struct { int n, counts[HOST_COUNTS], tries; long v[5][HOST_COUNTS]; double split, one[4]; } host_figures;   /* (v: the lists above, in tens of millions a second and in microseconds; one: (V9a) one thread's, below) */
static const char *const host_ones[4] = { "rate.binary64", "rate.binary32", "rate.int64", "rate.conversion" };
typedef struct { double busy, own, at; } host_mark;
static host_mark host_marked(void) {   /* the processor time used on the machine, and by this process, until now */
  host_mark m = { 0, 0, host_now() }; double v[8] = { 0 }; struct timespec t; FILE *f = fopen("/proc/stat", "r");
  if (f) { if (fscanf(f, "cpu %lf %lf %lf %lf %lf %lf %lf %lf", v, v + 1, v + 2, v + 3, v + 4, v + 5, v + 6, v + 7) == 8) m.busy = (v[0] + v[1] + v[2] + v[5] + v[6] + v[7]) / (double)sysconf(_SC_CLK_TCK); fclose(f); }
  clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t); m.own = (double)t.tv_sec + (double)t.tv_nsec * 1e-9; return m;
}
/* host.preliminary of this processor, version and count of threads into g; the seconds since it was written, -1 where there is none */
static double host_before(const char *path, const char *brand, host_figures *g) {
  struct stat st; pa_vec_record none[1], h; host_figures got = *g; memset(&h, 0, sizeof h);
  if (stat(path, &st) != 0 || !S_ISREG(st.st_mode) || pa_vec_read_records(path, none, 1, &h, 0, NULL) != 0) return -1;
  if (strcmp(pa_vec_get_text(&h, "name", ""), brand) || strcmp(pa_vec_get_text(&h, "pa68.version", ""), PA68_VERSION) || pa_vec_get_number(&h, "limits.compute_units", 0) != g->counts[g->n - 1]) return -1;
  if (sscanf(pa_vec_get_text(&h, "state.measured_with", ""), "%*[^,], preliminary %d", &got.tries) != 1 || got.tries < 1) return -1;
  for (int k = 0; k < 5; k++) {
    const char *p = pa_vec_get_text(&h, host_lists[k], "");
    for (int i = 0; i < g->n; i++) { char *e; got.v[k][i] = strtol(p, &e, 10); if (e == p || got.v[k][i] < (k < 4) || got.v[k][i] > (k < 4 ? 10000 : 1000000)) return -1; p = e; }
  }
  got.split = pa_vec_get_number(&h, "rate.split_lat", -1.0); if (!(got.split >= 0 && got.split < 1)) return -1;
  for (int k = 0; k < 4; k++) { got.one[k] = pa_vec_get_number(&h, host_ones[k], -1.0); if (!(got.one[k] >= 1e6 && got.one[k] <= 1e13)) return -1; }
  *g = got; double age = difftime(time(NULL), st.st_mtime); return age < 0 ? 0 : age;
}
/* the measurement: into g, over the figures of host.preliminary where `before` (the better of the two of each); a status, 0 where all is there */
static int host_measure(host_figures *g, int before) {
  size_t n = (size_t)2 << 20;
  double *a = malloc(n * 8), *b = malloc(n * 8), t0 = host_now(); int64_t *ia = (int64_t *)a, *ib = (int64_t *)b; char *res = malloc(n * 8);
  if (!a || !b || !res) { fprintf(stderr, "pa68devices: no storage to measure the host\n"); return 1; }
  int failed = 0, stop = 0;   /* (a thread refused in the first pass: no record; in a later one: the passes before count) */
  for (int pass = 0; pass < HOST_PASSES && !stop && (pass == 0 || host_now() - t0 < 1.0); pass++)
    for (int cls = 0; cls < 4 && !stop; cls++) {
      if (cls == 1) for (size_t i = 0; i < n; i++) { ia[i] = (int64_t)i; ib[i] = 7; }
      else for (size_t i = 0; i < n; i++) { a[i] = (double)i * 0.25; b[i] = 0.5; }
      memset(res, 0, n * 8);
      for (int i = 0; i < g->n; i++) {
        double rw = host_rate(cls, (const char *)a, (const char *)b, res, n, g->counts[i]);
        if (rw < 0 && pass == 0 && cls == 0 && i > 0) { g->n = i; break; }   /* (the first class sets the counts: those before the refusal, a limit of tasks) */
        long units = rw > 0 ? lround(rw / 1e7) : 0;
        if (units < 1) { failed = pass == 0; stop = 1; break; }
        if (units > g->v[cls][i]) g->v[cls][i] = units > 10000 ? 10000 : units;
      }
    }
  free(a); free(b); free(res);
  if (failed) { fprintf(stderr, "pa68devices: the host's threads could not be made\n"); return 1; }
  /* (X177f) the co-execution terms, behind the rates (the pool's threads are made here) */
  char hl[PA_VEC_VALUE]; double sl;
  if (pa_devices_help_at(g->counts[g->n - 1], hl, sizeof hl) < 0 || (sl = pa_devices_split_lat()) < 0) { fprintf(stderr, "pa68devices: the co-execution terms could not be measured\n"); return 1; }
  const char *p = hl; for (int i = 0; i < g->n; i++) { char *e; long us = strtol(p, &e, 10); p = e; if (!before || us < g->v[4][i]) g->v[4][i] = us; }
  if (!before || sl < g->split) g->split = sl;
  for (int k = 0; k < 4; k++) { double r = chain_rate(k); if (r > g->one[k]) g->one[k] = r; }   /* (V9a) */
  return 0;
}
static int measure_host(void) {
  signal(SIGPIPE, SIG_IGN);   /* (C5: the program that started it may have ended: the file is written all the same) */
  pa_vec_record r; memset(&r, 0, sizeof r);
  char brand[96], v[PA_VEC_VALUE], path[600] = "", early[600] = "", lock[640]; cpu_brand(brand, sizeof brand);
  cpu_set_t set; int most = 1, lfd = -1, busy = 0;
  if (sched_getaffinity(0, sizeof set, &set) == 0) most = CPU_COUNT(&set);
  if (most < 1) most = 1; if (most > 64) most = 64;
  host_figures g; memset(&g, 0, sizeof g);
  for (int w = 1; g.n < HOST_COUNTS; w = w * 2 > most ? most : w * 2) { g.counts[g.n++] = w; if (w == most) break; }
  const char *c = getenv("PA68_VEC_CACHE"), *q = getenv("PA68_HOST_QUIET"); int keep = !(c && !strcmp(c, "off")) && facts_file("host", path, sizeof path, 1);
  double age = -1;
  if (keep) { snprintf(early, sizeof early, "%.*spreliminary", (int)(strlen(path) - 6), path); age = host_before(early, brand, &g); }
  int again = !(getenv("PA68_VEC_PARENT") && age >= 0 && age < 60.0 * (double)(1 << (g.tries < HOST_TRIES ? g.tries - 1 : HOST_TRIES - 1)));   /* (a program's child; by hand it is always measured) */
  if (again && keep) {
    snprintf(lock, sizeof lock, "%s.lock", path);
    lfd = open(lock, O_RDWR | O_CREAT | O_CLOEXEC, 0644);
    if (lfd >= 0 && flock(lfd, LOCK_EX | LOCK_NB) != 0) { fprintf(stderr, "pa68devices: the host is being measured by another program\n"); return 3; }
  }
  if (again) {
    host_mark m0 = host_marked(); int r1 = host_measure(&g, age >= 0); if (r1) return r1;
    host_mark m1 = host_marked();
    double beside = (m1.busy - m0.busy - (m1.own - m0.own)) / (m1.at - m0.at);
    busy = beside > (q && *q ? atof(q) : HOST_QUIET);
    if (busy) { g.tries++; fprintf(stderr, "pa68devices: other programs kept %.1f of %ld processors busy meanwhile: a preliminary record, measured again later (--measure host on a quiet machine makes one that is kept)\n", beside, sysconf(_SC_NPROCESSORS_ONLN)); }
  } else busy = 1;
  for (int k = 0; k < 5; k++) {
    char list[PA_VEC_VALUE] = ""; size_t at = 0;
    for (int i = 0; i < g.n; i++) at += (size_t)snprintf(list + at, sizeof list - at, "%s%ld", i ? " " : "", g.v[k][i]);
    pa_vec_set(&r, pa_vec_key_index(host_lists[k]), list, PA_VF_MEASURED);
  }
  snprintf(v, sizeof v, "%.6g", g.split); pa_vec_set(&r, pa_vec_key_index("rate.split_lat"), v, PA_VF_MEASURED);
  for (int k = 0; k < 4; k++) { snprintf(v, sizeof v, "%.6g", g.one[k]); pa_vec_set(&r, pa_vec_key_index(host_ones[k]), v, PA_VF_MEASURED); }   /* (V9a) */
  snprintf(v, sizeof v, "%.6g", 24.0 * 1e7 * (double)g.v[0][0]); pa_vec_set(&r, pa_vec_key_index("rate.device_bw"), v, PA_VF_MEASURED);
  pa_vec_set(&r, pa_vec_key_index("name"), brand, PA_VF_ASKED);
  pa_vec_set(&r, pa_vec_key_index("kind"), "cpu", PA_VF_ASKED);
  pa_vec_set(&r, pa_vec_key_index("backend.version"), "host 3", PA_VF_ASKED);
  pa_vec_set(&r, pa_vec_key_index("pa68.version"), PA68_VERSION, PA_VF_VERIFIED);
  snprintf(v, sizeof v, "%d", g.counts[g.n - 1]); pa_vec_set(&r, pa_vec_key_index("limits.compute_units"), v, PA_VF_MEASURED);
  char with[PA_VEC_VALUE]; snprintf(with, sizeof with, "pa68devices %s", PA68_VERSION);
  if (busy) snprintf(with + strlen(with), sizeof with - strlen(with), ", preliminary %d", g.tries);
  pa_vec_set(&r, pa_vec_key_index("state.measured_with"), with, PA_VF_MEASURED);
  pa_vec_set(&r, pa_vec_key_index("state.verification"), "passed", PA_VF_VERIFIED);
  if (keep && again) {
    char tmp[640]; const char *to = busy ? early : path; snprintf(tmp, sizeof tmp, "%s.%d.tmp", to, (int)getpid());
    FILE *f = fopen(tmp, "w");
    int ok = f && fprintf(f, "pa68 device record 1\n") > 0;
    if (f) { pa_vec_write_record(f, &r, "[host]"); ok = fclose(f) == 0 && ok && rename(tmp, to) == 0; }
    if (!ok) { unlink(tmp); fprintf(stderr, "pa68devices: cannot write %s\n", to); }
    else if (!busy) unlink(early);
  }
  if (lfd >= 0) close(lfd);
  printf("pa68 device record 1\n"); pa_vec_write_record(stdout, &r, "[host]"); fflush(stdout);
  return 0;
}

static int show(const char *file) {
  pa_vec_record recs[4], host; int unknown = 0;
  int n = pa_vec_read_records(file, recs, 4, &host, 1, &unknown);
  if (n < 0) { fprintf(stderr, "pa68devices: %s is no record (its first line must be: pa68 device record 1)\n", file); return 2; }
  printf("pa68 device record 1\n");
  int any_host = 0; for (int k = 0; k < pa_vec_nkeys; k++) any_host |= host.state[k] != PA_VF_ABSENT;
  if (any_host) pa_vec_write_record(stdout, &host, "[host]");
  for (int i = 0; i < n; i++) pa_vec_write_record(stdout, &recs[i], "[device]");
  if (unknown) fprintf(stderr, "pa68devices: %s: %d lines skipped (a key this release does not know, a value not of its key's kind, or no known state)\n", file, unknown);
  return 0;
}

static int set_values(const char *uuid, char **kv, int n) {
  char path[600];
  if (n == 0) return refuse("--set %s needs values KEY=VALUE", uuid);
  /* (X176b) every facts' file of the UUID: the sim's, and each library's view */
  static const char *const libs[] = { "sim", "opencl", "cuda" }; int done = 0;
  for (int l = 0; l < 3; l++) {
  if (!facts_file(facts_id(uuid, libs[l]), path, sizeof path, 0)) { fprintf(stderr, "pa68devices: neither XDG_CACHE_HOME nor HOME is set\n"); return 1; }
  if (access(path, F_OK) != 0) continue;
  pa_vec_record r[1];
  if (pa_vec_read_records(path, r, 1, NULL, 0, NULL) != 1) { fprintf(stderr, "pa68devices: %s is no facts' file (verify the device first)\n", path); return 1; }
  for (int i = 0; i < n; i++) {
    char b[256]; snprintf(b, sizeof b, "%s", kv[i]);
    char *eq = strchr(b, '=');
    if (!eq) return refuse("%s is no KEY=VALUE", kv[i]);
    *eq = 0; int k = pa_vec_key_index(b);
    if (k < 0 || !strncmp(b, "sim.", 4)) return refuse("%s is no key of a device's record", b);
    if (!pa_vec_giveable(k)) return refuse("%s is found, and never given", b);
    if (!pa_vec_give(&r[0], k, eq + 1)) return refuse("%s is not a value of its key", kv[i]);
    char v[PA_VEC_VALUE], found[100];
    if (pa_vec_least(&r[0], k, v))
      fprintf(stderr, "pa68devices: %s%s%s = %s is noted and not used: %s, and a value given by hand only takes away\n", l > 0 ? libs[l] : "", l > 0 ? ": " : "", b,
              pa_vec_given(&r[0], k), pa_vec_found_text(&r[0], k, found, sizeof found));
  }
  if (!write_facts(path, &r[0])) { fprintf(stderr, "pa68devices: cannot write %s\n", path); return 1; }
  done++;
  }
  if (!done) { fprintf(stderr, "pa68devices: the device %s has no facts' file (verify it first)\n", uuid); return 1; }
  return 0;
}

static int list(const char *text) {
  pa_vec_item items[PA_VEC_ITEMS]; int n = pa_vec_parse_list(text, items, PA_VEC_ITEMS);
  if (n < 0) return refuse("%s is no list of devices", text);
  if (n == 0) { printf("no devices (the list is none)\n"); return 0; }
  for (int i = 0; i < n; i++) {
    const pa_vec_backend *be = backend_named(items[i].word);
    if (!be) { printf("%s: %s\n", items[i].word, strcmp(items[i].word, "verify") ? "not built in this release" : "recognised; it does nothing in this release"); continue; }
    pa_vec_device ds[8]; int nf = 0; be->attach(items[i].file, ds, 8, &nf); nf = looked_at(items[i].word, nf, 8);
    if (nf == 0) { const char *why = be->why_none ? be->why_none() : NULL; printf("%s:%s: no device%s%s%s\n", items[i].word, items[i].file, why ? " (" : "", why ? why : "", why ? ")" : ""); continue; }
    for (int k = 0; k < nf; k++) {
      if (!pa_vec_selects(&items[i], &ds[k])) continue;
      char section[400]; snprintf(section, sizeof section, "[device] %s %d%s%s", ds[k].library, ds[k].ordinal, ds[k].set_aside ? ": set aside: " : "", ds[k].set_aside ? ds[k].why : "");
      pa_vec_record r = ds[k].rec;
      char path[600];
      if (facts_file(facts_id(pa_vec_get_text(&r, "uuid", "-"), ds[k].library), path, sizeof path, 0)) {
        pa_vec_record f[1];
        if (access(path, F_OK) == 0 && pa_vec_read_records(path, f, 1, NULL, 0, NULL) == 1)
          for (int j = 0; j < pa_vec_nkeys; j++) {
            if (f[0].state[j] >= PA_VF_VERIFIED) { strcpy(r.value[j], f[0].value[j]); r.state[j] = f[0].state[j]; }
            if (pa_vec_given(&f[0], j)) pa_vec_give(&r, j, pa_vec_given(&f[0], j));
          }
      }
      pa_vec_write_record(stdout, &r, section);
    }
    for (int k = 0; k < nf; k++) if (be->detach) be->detach(&ds[k]);
  }
  return 0;
}

int main(int argc, char **argv) {
  const char *measure_item = NULL, *uuid = NULL, *show_file = NULL, *set_uuid = NULL, *rest = NULL, *limit = NULL, *verify_item = NULL; int ended = 0;
  char *kv[64]; int nkv = 0;
  for (int i = 1; i < argc; i++) {   /* --help and --version wherever they stand before the operands (X93) */
    if (!strcmp(argv[i], "--")) break;
    if (!strcmp(argv[i], "--help")) { fputs(help, stdout); return 0; }
    if (!strcmp(argv[i], "--version")) { printf("pa68devices (PA/68) %s, Foundation Specification %s\n", PA68_VERSION, PA68_SPECIFICATION); return 0; }
  }
  for (int i = 1; i < argc; i++) {
    const char *a = argv[i];
    if (!ended && !strcmp(a, "--")) { ended = 1; continue; }
    if (!ended && a[0] == '-' && a[1]) {
      const char **slot = !strcmp(a, "--measure") ? &measure_item : !strcmp(a, "--uuid") ? &uuid : !strcmp(a, "--show") ? &show_file
                        : !strcmp(a, "--set") ? &set_uuid : !strcmp(a, "--limit") ? &limit : !strcmp(a, "--verify") ? &verify_item : NULL;
      if (!slot) return refuse("unknown switch %s", a);
      if (i + 1 >= argc) return refuse("the switch %s needs a value", a);
      *slot = argv[++i];
      continue;
    }
    if (set_uuid) { if (nkv < 64) kv[nkv++] = argv[i]; continue; }
    if (rest && rest != argv[i]) return refuse("%s: one list only", a);
    rest = a;
  }
  signal(SIGPIPE, SIG_IGN);
  if (measure_item) {
    if (!uuid && strcmp(measure_item, "host") != 0) return refuse("--measure %s needs --uuid", measure_item);
    /* (review of X172c, F1, F2) a verification never outlives the program that asked for it: it ends with the thread
       that started it (PR_SET_PDEATHSIG; and where that program has already gone, at once: PA68_VEC_PARENT names it), and
       it ends itself at its --limit */
    const char *parent = getenv("PA68_VEC_PARENT");
    int host = strcmp(measure_item, "host") == 0;   /* (X176c, C5: the host's measurement goes on and keeps what it found) */
    if (parent && !host) { prctl(PR_SET_PDEATHSIG, SIGKILL); if ((long)getppid() != atol(parent)) return 1; }
    if (limit) {
      char *end; double s = strtod(limit, &end);
      if (end == limit || *end || !(s > 0)) return refuse("--limit %s is no number of seconds", limit);
      alarm(s >= 4e9 ? 4000000000u : (unsigned)(s + 0.999999));
    }
    return strcmp(measure_item, "host") == 0 ? measure_host() : measure(measure_item, uuid);
  }
  if (uuid) return refuse("--uuid %s goes with --measure", uuid);
  if (limit) return refuse("--limit %s goes with --measure", limit);
  if (show_file) return show(show_file);
  if (verify_item) return verify_all(verify_item);
  if (set_uuid) return set_values(set_uuid, kv, nkv);
  const char *l = rest ? rest : getenv("PA68_VEC");
  return list(l ? l : "none");
}
