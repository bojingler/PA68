/* vec_sim_test.c - the simulated device (rt/c/pa68vec_sim.c, X172c; plan/x172_design.md section 3) driven by itself, without
   a program: what no program of this change can show (no work is offered yet, so nothing moves shared memory to a
   device in a program).  Its parts:
   1. records: the first line, one to four devices, keys with their states in brackets, an unknown key skipped, a file
      that is no record refused; sim.attach = fail sets the device aside;
   2. shared memory: an arena lies at a multiple of 256 KiB, the program's view and the device's view are one memory,
      fresh memory is zero (or the record's pattern under sim.zero = no), the injected refusal at the K-th map, the
      shared limit, a device without M2 refuses, an arena given back is gone;
   3. residency: a prefetch to the device protects the granules in the program's view; a host read and a host write of
      such a granule fault, the backend's fault entry brings the granule home (counted) and the access goes on with the
      values the device's view holds; a prefetch home and a fill bring granules home (V9e: a fill is the host's writing: every
      granule it touches, and the host's clock pays), a discard moves none; a fault outside every arena is not the sim's;
   4. memory of its own: buffers within memory.total, the injected refusal, copies queued and waited for;
   5. (X172d) the word pa_vec_away: it counts what lies on the device through moves there and home, faults, fills,
      memory that lies on the device when it is mapped and arenas given back; the entry `home` brings every granule
      home; and under threads that fault on the granules the device's thread moves to it again and again, every move
      is counted once (what went to the device came home by a move, by a fault, or lies there still); (X195) the report
      counts the granules on the device once what was queued before it has run, so that the word the layer reads behind
      it is of the same moment (moves home queued and slow: the count is the word's after they have run).
   6. (X177b) the model the scheduler is judged by: its own memory, the moves' costs, the two engines, read copies and
      mapped reads, the entry `where` (part_model).
   Run by `make check-vec`. */
#define _GNU_SOURCE
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include "pa68vec.h"
#include <time.h>
#include <pthread.h>
#include <stdatomic.h>

static int failures;
#define CHECK(c, ...) do { if (!(c)) { printf("vec_sim_test: FAIL (line %d) ", __LINE__); printf(__VA_ARGS__); printf("\n"); failures++; } } while (0)
static char dir[256];

static const char *record(const char *name, const char *text) {
  static char path[512]; snprintf(path, sizeof path, "%s/%s", dir, name);
  FILE *f = fopen(path, "w"); fputs(text, f); fclose(f); return path;
}
static volatile long faults_seen;   /* written by the handler: volatile, or the compiler keeps the value it stored */
static void on_segv(int sig, siginfo_t *si, void *u) {
  (void)u;
  if (pa_vec_sim_backend.fault(si->si_addr)) { faults_seen++; return; }
  signal(sig, SIG_DFL);
}
static char lines[2][400]; static int nlines;
static void keep_line(const char *l) { if (nlines < 2) snprintf(lines[nlines++], sizeof lines[0], "%s", l); }
static int read_count(pa_vec_device *d, const char *what) {   /* a count from the backend's report lines */
  nlines = 0; pa_vec_sim_backend.report(d, keep_line);
  for (int i = 0; i < nlines; i++) { char *p = strstr(lines[i], what); if (p) return atoi(p + strlen(what)); }
  return -1;
}
static const char *text_of(pa_vec_device *d, const char *key) { return pa_vec_get_text(&d->rec, key, "(absent)"); }

static void part_records(void) {
  pa_vec_device d[4]; int found = -1;
  int r = pa_vec_sim_backend.attach(record("two.rec",
    "pa68 device record 1\n# two devices\n[device]\nname = first [asked]\nmemory.kinds = M0,M2\nmemory.total = 8M\nshared.granule = 64K\n"
    "a.key.no.release.knows = 7 [measured]\nmemory.free = 6M [nonsense]\n[host]\nrate.binary64 = 1e9\n[device]\nname = second\nkind = cpu\nmemory.kinds = M0\n"
    "memory.total = 1M\nuuid = 00112233-4455-6677-8899-AABBCCDDEEFF\nsim.attach = fail\n"), d, 4, &found);
  CHECK(r == PA_VEC_OK && found == 2, "two devices: status %d, %d found", r, found);
  CHECK(!strcmp(text_of(&d[0], "name"), "first") && !strcmp(text_of(&d[0], "memory.kinds"), "M0,M2") && !strcmp(text_of(&d[0], "memory.total"), "8388608")
        && !strcmp(text_of(&d[0], "shared.granule"), "65536") && !d[0].set_aside && pa_vec_get_state(&d[0].rec, "memory.free") == PA_VF_ABSENT,
        "the first device's record: %s %s %s %s, set aside %d, free %s", text_of(&d[0], "name"), text_of(&d[0], "memory.kinds"),
        text_of(&d[0], "memory.total"), text_of(&d[0], "shared.granule"), d[0].set_aside, text_of(&d[0], "memory.free"));
  CHECK(strlen(text_of(&d[0], "uuid")) == 32 && strcmp(text_of(&d[0], "driver.version"), "(absent)") != 0, "a device without a UUID gets one: %s; a driver: %s",
        text_of(&d[0], "uuid"), text_of(&d[0], "driver.version"));
  CHECK(!strcmp(text_of(&d[1], "name"), "second") && !strcmp(text_of(&d[1], "kind"), "cpu") && d[1].set_aside
        && !strcmp(text_of(&d[1], "uuid"), "00112233445566778899aabbccddeeff"), "the second device: %s %s %s, set aside %d", text_of(&d[1], "name"),
        text_of(&d[1], "kind"), text_of(&d[1], "uuid"), d[1].set_aside);
  pa_vec_sim_backend.detach(&d[0]); pa_vec_sim_backend.detach(&d[1]);
  found = -1; r = pa_vec_sim_backend.attach(record("bad.rec", "pa68 device record 2\n[device]\nname = later\n"), d, 4, &found);
  CHECK(r != PA_VEC_OK && found == 0, "a record of another format: status %d, %d found", r, found);
  found = -1; r = pa_vec_sim_backend.attach("/nonexistent/x.rec", d, 4, &found);
  CHECK(r != PA_VEC_OK && found == 0, "no file: status %d, %d found", r, found);
  found = -1; r = pa_vec_sim_backend.attach(record("nolib.rec", "pa68 device record 1\n[device]\nsim.library = libpa68-there-is-no-such-library.so\n"), d, 4, &found);
  CHECK(found == 0, "a library that does not load: %d devices", found);
  found = -1; r = pa_vec_sim_backend.attach(record("lib.rec", "pa68 device record 1\n[device]\nsim.library = libm.so.6\n"), d, 4, &found);
  CHECK(found == 1, "a library that loads: %d devices", found);
  if (found == 1) pa_vec_sim_backend.detach(&d[0]);
  /* a lie: announced, not done; the verification finds what is done */
  found = 0; pa_vec_sim_backend.attach(record("lie.rec", "pa68 device record 1\n[device]\nmemory.kinds = M0,M2\nmemory.total = 8M\nshared.zero = no\n"
                                                         "sim.lie.shared.zero = yes\nsim.lie.memory.total = 1G\n"), d, 4, &found);
  CHECK(found == 1 && !strcmp(text_of(&d[0], "shared.zero"), "yes") && !strcmp(text_of(&d[0], "memory.total"), "1073741824"),
        "what a lying device announces: zero %s, total %s", text_of(&d[0], "shared.zero"), text_of(&d[0], "memory.total"));
  pa_vec_record v; int st = pa_vec_sim_backend.verify(&d[0], &v, 5);
  CHECK(st == PA_VEC_OK && !strcmp(pa_vec_get_text(&v, "shared.zero", "-"), "no") && pa_vec_get_state(&v, "shared.zero") == PA_VF_VERIFIED
        && !strcmp(pa_vec_get_text(&v, "memory.kinds", "-"), "M0,M2"), "what its verification finds: status %d, zero %s, kinds %s", st,
        pa_vec_get_text(&v, "shared.zero", "-"), pa_vec_get_text(&v, "memory.kinds", "-"));
  pa_vec_sim_backend.detach(&d[0]);
  found = 0; pa_vec_sim_backend.attach(record("liem2.rec", "pa68 device record 1\n[device]\nmemory.kinds = M0\nsim.lie.memory.kinds = M0,M2\n"), d, 4, &found);
  st = pa_vec_sim_backend.verify(&d[0], &v, 5);
  CHECK(!strcmp(text_of(&d[0], "memory.kinds"), "M0,M2") && !strcmp(pa_vec_get_text(&v, "memory.kinds", "-"), "M0"),
        "shared memory announced and not there: announced %s, verified %s", text_of(&d[0], "memory.kinds"), pa_vec_get_text(&v, "memory.kinds", "-"));
  pa_vec_sim_backend.detach(&d[0]);
  found = 0; pa_vec_sim_backend.attach(record("vfail.rec", "pa68 device record 1\n[device]\nsim.verify = fail\n"), d, 4, &found);
  st = pa_vec_sim_backend.verify(&d[0], &v, 5);
  CHECK(st == PA_VEC_BROKEN && !strncmp(pa_vec_get_text(&v, "state.verification", "-"), "failed", 6), "a verification that fails: %d %s", st, pa_vec_get_text(&v, "state.verification", "-"));
  pa_vec_sim_backend.detach(&d[0]);
  struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
  found = 0; pa_vec_sim_backend.attach(record("delay.rec", "pa68 device record 1\n[device]\nsim.attach_delay = 0.25\n"), d, 4, &found);
  clock_gettime(CLOCK_MONOTONIC, &t1);
  double took = (double)(t1.tv_sec - t0.tv_sec) + (double)(t1.tv_nsec - t0.tv_nsec) * 1e-9;
  CHECK(found == 1 && took >= 0.25, "an attach that takes its time: %d devices in %.3f s", found, took);
  if (found == 1) pa_vec_sim_backend.detach(&d[0]);
  printf("vec_sim_test: records: two devices, keys and states no release knows skipped, a device set aside, two files refused, a library that does not load; lies announced and found out\n");
}

/* what a person gives beside what was found (spec/vec.md 6.4): it takes away and never adds.  A key, its value found with its state, the value given; the value that counts, and
   whether the one given would add */
/* the values of a facts' file that is not taken (pa_vec_read_given): what takes away is read from a file of any version, whole or damaged, and what is passed over is told */
static char told[2000];
static void tell(const char *line) { snprintf(told + strlen(told), sizeof told - strlen(told), "%s|", line); }
static void part_carried(void) {
  static const struct { const char *what, *text; int yields; const char *given, *says; } w[] = {
    { "an older file", "pa68 device record 1\n[device]\nuuid = 00000000000000000000000000000001 [asked]\npa68.version = 0.0.1 [verified]\nbinary64 = native [verified]\nbinary64 = none [given]\nmemory.total = 8G [asked]\n"
      "memory.total = 1G [given]\nrate.binary64 = 7 [given]\nlimits.launch_time = 0 [given]\nstate.measured_with = pa68devices 0.0.1 [measured]\n", 1, "binary64=none memory.total=1073741824 ", "" },
    { "keys of another version, a value of no kind, what is never given", "pa68 device record 1\n[device]\nfp99 = no [given]\nbinary64 = maybe [given]\ndriver.version = 7 [given]\nbinary32.div = approximate [given]\nstate.measured_with = x [measured]\n", 1,
      "binary32.div=approximate ", "fp99 = no, given by hand, is passed over: this version knows no such key|binary64 = maybe, given by hand, is passed over: it is no value of that key|driver.version = 7, given by hand, is passed over: that is found, and never given|" },
    { "cut behind a line", "pa68 device record 1\n[device]\nbinary64 = none [given]\nmemory.total = 8G [asked]\n", 0, "binary64=none ", "" },
    { "cut within a line", "pa68 device record 1\n[device]\nbinary64 = none [given]\nmemory.total = 1G [giv", 0, "binary64=none ", "" },
    { "cut within the last line", "pa68 device record 1\n[device]\nshared.zero = no [given]\nstate.measured_with = pa68devices 0.0.1 [mea", 0, "shared.zero=no ", "" },
    { "another format", "pa68 device record 9\n[device]\nshared.renew = no [given]\nstate.measured_with = x [measured]\n", 0, "shared.renew=no ", "" },
    { "no text at all", "\001\002\003", 0, "", "" }, { "empty", "", -1, "", "" },
    { "another device's", "pa68 device record 1\n[device]\nbinary32.div = approximate [given]\nuuid = 00000000000000000000000000000002 [asked]\nbinary64 = none [given]\nstate.measured_with = x [measured]\n", 1, "",
      "the file is another device's: nothing that is given there is taken over|" } };
  for (size_t i = 0; i < sizeof w / sizeof w[0]; i++) {
    char path[512], got[400] = ""; snprintf(path, sizeof path, "%s", record("old.rec", w[i].text)); pa_vec_record r; memset(&r, 0, sizeof r); told[0] = 0;
    int y = pa_vec_read_given(path, "00000000000000000000000000000001", &r, tell);
    for (int g = 0; g < r.ngiven; g++) snprintf(got + strlen(got), sizeof got - strlen(got), "%s=%s ", pa_vec_keys[r.given_key[g]].name, r.given_value[g]);
    CHECK(y == w[i].yields && !strcmp(got, w[i].given) && !strcmp(told, w[i].says), "%s: %d, given %s, told %s", w[i].what, y, got, told);
  }
  pa_vec_record r; memset(&r, 0, sizeof r); CHECK(pa_vec_read_given("/nonexistent/x.record", NULL, &r, NULL) == -1 && r.ngiven == 0, "a file that is not there: %d", r.ngiven);
}
static void part_given(void) {
  static const struct { const char *key, *found; int state; const char *given, *counts; int beyond; } w[] = {
    { "binary64", "none", PA_VF_VERIFIED, "native", "none", 1 }, { "binary64", "native", PA_VF_VERIFIED, "none", "none", 0 }, { "binary64", "native", PA_VF_VERIFIED, "native", "native", 0 },
    { "binary64", "emulated", PA_VF_VERIFIED, "native", "emulated", 1 }, { "binary64", "native", PA_VF_VERIFIED, "emulated", "emulated", 0 },
    { "binary64", "native", PA_VF_ASKED, "none", "none", 0 }, { "binary64", "none", PA_VF_ASKED, "native", "none", 1 },   /* (an announcement keeps its state: no verification stands behind it, given or not) */
    { "binary32.div", "approximate", PA_VF_VERIFIED, "correct", "approximate", 1 }, { "binary32.div", "correct", PA_VF_VERIFIED, "approximate", "approximate", 0 },
    { "binary64.sqrt", "approximate", PA_VF_VERIFIED, "correct", "approximate", 1 }, { "binary32.sqrt", "correct", PA_VF_VERIFIED, "approximate", "approximate", 0 },
    { "binary32.round", "other", PA_VF_VERIFIED, "nearest", "other", 1 }, { "binary32.round", "nearest", PA_VF_VERIFIED, "other", "other", 0 },
    { "binary32.denormals", "no", PA_VF_VERIFIED, "yes", "no", 1 }, { "binary32.denormals", "yes", PA_VF_VERIFIED, "no", "no", 0 },
    { "binary32.contract", "yes", PA_VF_VERIFIED, "no", "yes", 1 }, { "binary32.contract", "no", PA_VF_VERIFIED, "yes", "yes", 0 },   /* (yes is the fault here) */
    { "shared.zero", "no", PA_VF_VERIFIED, "yes", "no", 1 }, { "shared.renew", "no", PA_VF_VERIFIED, "yes", "no", 1 }, { "shared.renew", "yes", PA_VF_VERIFIED, "no", "no", 0 },
    { "memory.unified", "no", PA_VF_ASKED, "yes", "no", 1 }, { "memory.unified", "yes", PA_VF_VERIFIED, "no", "no", 0 },
    { "memory.kinds", "M0", PA_VF_VERIFIED, "M0,M2", "M0", 1 }, { "memory.kinds", "M0,M2", PA_VF_VERIFIED, "M0", "M0", 0 }, { "memory.kinds", "M0,M2", PA_VF_VERIFIED, "M2,M3", "M2", 1 },
    { "memory.kinds", "M0", PA_VF_VERIFIED, "M2", "", 1 },
    { "memory.total", "8G", PA_VF_ASKED, "64G", "8589934592", 1 }, { "memory.total", "8G", PA_VF_ASKED, "1G", "1073741824", 0 }, { "memory.free", "6G", PA_VF_ASKED, "7G", "6442450944", 1 },
    { "binary64", NULL, 0, "native", "", 1 }, { "memory.total", NULL, 0, "64G", "", 1 } };
  int n = (int)(sizeof w / sizeof w[0]);
  for (int i = 0; i < n; i++) {
    pa_vec_record r; memset(&r, 0, sizeof r); int k = pa_vec_key_index(w[i].key); char v[PA_VEC_VALUE]; const char *g;
    if (w[i].found) CHECK(pa_vec_set(&r, k, w[i].found, w[i].state), "%s = %s is of its key", w[i].key, w[i].found);
    CHECK(pa_vec_give(&r, k, "nothing of a kind, and of no key") == 0, "%s: a value that is none of its key's", w[i].key);
    CHECK(pa_vec_give(&r, k, w[i].given) && pa_vec_give(&r, k, w[i].given) && r.ngiven == 1, "%s given twice is noted once: %d", w[i].key, r.ngiven);
    int beyond = pa_vec_least(&r, k, v); g = pa_vec_given(&r, k);
    CHECK(!strcmp(v, w[i].counts) && beyond == w[i].beyond, "%s found %s, given %s: %s counts%s", w[i].key, w[i].found ? w[i].found : "nowhere", w[i].given, v, beyond ? ", the given one would add" : "");
    CHECK(g && r.state[k] == (w[i].found ? w[i].state : PA_VF_ABSENT), "%s: what was found stands beside what is given (state %d)", w[i].key, r.state[k]);
    /* written and read again it is the same record */
    char path[512]; snprintf(path, sizeof path, "%s", record("given.rec", "")); FILE *f = fopen(path, "w"); fprintf(f, "pa68 device record 1\n"); pa_vec_write_record(f, &r, "[device]"); fclose(f);
    pa_vec_record q[1]; int m = pa_vec_read_records(path, q, 1, NULL, 0, NULL);
    CHECK(m == 1 && q[0].ngiven == 1 && q[0].state[k] == r.state[k] && !strcmp(pa_vec_given(&q[0], k), g) && !strcmp(q[0].value[k], r.value[k]), "%s written and read again: %d, %d given", w[i].key, m, m == 1 ? q[0].ngiven : -1);
  }
  /* a rate, a granule and the bound on a launch's time change time: what is given for them counts */
  static const char *const free_keys[] = { "rate.binary64", "shared.granule", "shared.min_shared", "limits.launch_time", "shared.move_in_bw" };
  for (int i = 0; i < 5; i++) {
    pa_vec_record r; memset(&r, 0, sizeof r); int k = pa_vec_key_index(free_keys[i]); pa_vec_set(&r, k, "1", PA_VF_MEASURED);
    CHECK(pa_vec_give(&r, k, "7") && r.ngiven == 0 && !strcmp(r.value[k], "7") && r.state[k] == PA_VF_GIVEN, "%s takes the value given: %s", free_keys[i], r.value[k]);
  }
  /* what is found and never given: not by the routine, and a line of a file that says so is passed over and told */
  static const char *const never[] = { "uuid", "kind", "driver.version", "backend.version", "pa68.version", "state.verification", "state.set_aside", "state.measured_with", "int128", "fp8", "fp4", "memory.largest", "limits.work_group" };
  for (size_t i = 0; i < sizeof never / sizeof never[0]; i++) {
    pa_vec_record r; memset(&r, 0, sizeof r); int k = pa_vec_key_index(never[i]);
    CHECK(k >= 0 && !pa_vec_giveable(k) && !pa_vec_give(&r, k, "1") && r.ngiven == 0 && r.state[k] == PA_VF_ABSENT, "%s is never given", never[i]);
  }
  part_carried();
  printf("vec_sim_test: given: %d values beside what was found, taken away or not used; those of time taken as they are\n", n);
}

static void part_shared(void) {
  pa_vec_device d[2]; int found = 0;
  pa_vec_sim_backend.attach(record("m2.rec", "pa68 device record 1\n[device]\nname = m2\nmemory.kinds = M0,M2\nmemory.total = 16M\nsim.shared_limit = 3M\nsim.map_fail = 2\n"), d, 2, &found);
  CHECK(found == 1, "m2: %d devices", found);
  unsigned char *a = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(a != NULL && ((uintptr_t)a & ((1 << 18) - 1)) == 0, "an arena of 1 MiB at %p (a multiple of 256 KiB)", (void *)a);
  size_t nz = 0; for (size_t k = 0; a && k < (1 << 20); k += 4093) nz += a[k] != 0;
  CHECK(nz == 0, "fresh shared memory is not zero: %zu bytes", nz);
  unsigned char *b = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(b == NULL, "the second map is refused by the record (sim.map_fail = 2): %p", (void *)b);
  b = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(b != NULL, "the third map is given");
  unsigned char *c = pa_vec_sim_backend.shared_map(&d[0], 2 << 20);
  CHECK(c == NULL, "beyond the shared limit of 3 MiB: %p", (void *)c);
  if (a) {
    a[100] = 7; pa_vec_sim_backend.fill(&d[0], a + 200, 0x33, 10);
    CHECK(a[200] == 0x33 && a[209] == 0x33 && a[210] == 0, "a fill through the device's view is not seen in the program's view");
  }
  CHECK(a && pa_vec_sim_backend.shared_unmap(&d[0], a, 1 << 20) == PA_VEC_OK, "an arena given back");
  CHECK(pa_vec_sim_backend.shared_unmap(&d[0], a, 1 << 20) != PA_VEC_OK, "an arena given back twice");
  CHECK(pa_vec_sim_backend.fault(a + 5) == 0, "a fault where an arena was given back is the sim's");
  pa_vec_sim_backend.shared_unmap(&d[0], b, 1 << 20);
  /* slots of arenas given back are taken again: more maps than the sim keeps arenas at once */
  int maps_ok = 0;
  for (int k = 0; k < 600; k++) { void *x = pa_vec_sim_backend.shared_map(&d[0], 1 << 18); if (x) { maps_ok++; pa_vec_sim_backend.shared_unmap(&d[0], x, 1 << 18); } }
  CHECK(maps_ok == 600, "600 maps, each given back: %d given", maps_ok);
  pa_vec_sim_backend.detach(&d[0]);
  pa_vec_device e[1]; found = 0;
  pa_vec_sim_backend.attach(record("pattern.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 8M\nsim.zero = no\n"), e, 1, &found);
  unsigned char *p = pa_vec_sim_backend.shared_map(&e[0], 1 << 18);
  CHECK(p && p[0] == 0x5c && p[(1 << 18) - 1] == 0x5c, "fresh shared memory under sim.zero = no is the pattern");
  pa_vec_sim_backend.shared_unmap(&e[0], p, 1 << 18); pa_vec_sim_backend.detach(&e[0]);
  pa_vec_device m0[1]; found = 0;
  pa_vec_sim_backend.attach(record("m0.rec", "pa68 device record 1\n[device]\nmemory.kinds = M0\nmemory.total = 1M\nsim.alloc_fail = 3\n"), m0, 1, &found);
  CHECK(pa_vec_sim_backend.shared_map(&m0[0], 1 << 18) == NULL, "a device without M2 maps shared memory");
  void *x1 = pa_vec_sim_backend.dev_alloc(&m0[0], 300000), *x2 = pa_vec_sim_backend.dev_alloc(&m0[0], 300000);
  void *x3 = pa_vec_sim_backend.dev_alloc(&m0[0], 1000), *x4 = pa_vec_sim_backend.dev_alloc(&m0[0], 600000);
  CHECK(x1 && x2 && !x3 && !x4, "buffers of its own: %p %p, the third refused by the record %p, beyond memory.total %p", x1, x2, x3, x4);
  static unsigned char host[300000]; for (int k = 0; k < 300000; k++) host[k] = (unsigned char)(k * 7);
  pa_vec_sim_backend.copy(&m0[0], x1, host, sizeof host, 1);
  pa_vec_sim_backend.copy(&m0[0], x2, x1, sizeof host, 1);
  pa_vec_sim_backend.wait(&m0[0], 10, NULL);
  CHECK(x2 && memcmp(x2, host, sizeof host) == 0, "two copies queued and waited for");
  pa_vec_sim_backend.dev_free(&m0[0], x1); pa_vec_sim_backend.dev_free(&m0[0], x2);
  void *x5 = pa_vec_sim_backend.dev_alloc(&m0[0], 600000);
  CHECK(x5 != NULL, "memory of its own given back is taken again");
  pa_vec_sim_backend.dev_free(&m0[0], x5); pa_vec_sim_backend.detach(&m0[0]);
  printf("vec_sim_test: shared memory: arenas aligned, one memory in two views, zero or the pattern, refusals by the record and the limit; buffers of its own and copies\n");
}

static void part_residency(void) {
  pa_vec_device d[1]; int found = 0;
  pa_vec_sim_backend.attach(record("res.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 16M\nshared.granule = 64K\n"), d, 1, &found);
  unsigned char *a = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(a != NULL, "an arena");
  if (!a) return;
  for (int k = 0; k < (1 << 20); k++) a[k] = (unsigned char)(k % 251);
  volatile unsigned char *va = a;   /* the touches that are counted go through a volatile view: at -O2 a plain read was
                                       moved before the store that clears faults_seen, and a write may sink past its read */
  pa_vec_sim_backend.prefetch(&d[0], a + (64 << 10), 3 * (64 << 10), 1);   /* granules 1, 2, 3 to the device */
  pa_vec_sim_backend.wait(&d[0], 10, NULL);
  CHECK(read_count(&d[0], "moves to the device ") == 3, "three granules moved to the device: %d", read_count(&d[0], "moves to the device "));
  faults_seen = 0;
  volatile unsigned char got = va[(64 << 10) + 5];   /* a host read of granule 1 */
  CHECK(got == (unsigned char)(((64 << 10) + 5) % 251) && faults_seen == 1 && read_count(&d[0], "host faults ") == 1,
        "a host read of a granule on the device: %u, %ld faults seen, %d counted", got, faults_seen, read_count(&d[0], "host faults "));
  va[(2 << 16) + 9] = 99;                            /* a host write of granule 2 */
  CHECK(faults_seen == 2 && va[(2 << 16) + 9] == 99, "a host write of a granule on the device: %ld faults", faults_seen);
  volatile unsigned char again = va[(64 << 10) + 6];   /* granule 1 is home: no fault */
  CHECK(faults_seen == 2 && again == (unsigned char)(((64 << 10) + 6) % 251), "a granule brought home faults again: %ld", faults_seen);
  pa_vec_sim_backend.prefetch(&d[0], a, 1 << 20, 1); pa_vec_sim_backend.wait(&d[0], 10, NULL);
  pa_vec_sim_backend.discard(&d[0], a + 100, (4 << 16) - 100);   /* granules 1, 2, 3 wholly inside; 0 and 4 not */
  long before = faults_seen;
  volatile unsigned char g0 = va[5], g2 = va[(2 << 16) + 1], g4 = va[(4 << 16) + 1];
  (void)g0; (void)g2; (void)g4;
  CHECK(faults_seen - before == 3, "a discard moves no granule: %ld faults for granules 0, 2, 4", faults_seen - before);
  CHECK(g2 == 0x5d && g0 == (unsigned char)(5 % 251) && va[(4 << 16) + 1] == (unsigned char)(((4 << 16) + 1) % 251),
        "a discard writes a pattern over the block and nothing beside it: %02x %02x", g2, g0);
  pa_vec_sim_backend.prefetch(&d[0], a + (8 << 16), 1 << 16, 0); pa_vec_sim_backend.wait(&d[0], 10, NULL);
  before = faults_seen; volatile unsigned char g8 = va[(8 << 16) + 3]; (void)g8;
  CHECK(faults_seen == before && read_count(&d[0], ", home ") >= 1, "a prefetch home: %ld faults, %d moves home", faults_seen - before, read_count(&d[0], ", home "));
  /* (V9e) a fill is the host's writing: granules 9 to 11, which it touches, come home, and no other */
  pa_vec_sim_backend.fill(&d[0], a + (9 << 16) + 100, 0x44, 2 << 16); before = faults_seen;
  volatile unsigned char f9 = va[(9 << 16) + 100], f9b = va[(9 << 16) + 99], f11 = va[(11 << 16) + 99], f11b = va[(11 << 16) + 100];
  CHECK(faults_seen == before && f9 == 0x44 && f9b == (unsigned char)(((9 << 16) + 99) % 251) && f11 == 0x44 && f11b == (unsigned char)(((11 << 16) + 100) % 251),
        "a fill of granules on the device: %ld faults behind it, %02x %02x %02x %02x", faults_seen - before, f9, f9b, f11, f11b);
  volatile unsigned char g12 = va[(12 << 16) + 1]; (void)g12;
  CHECK(faults_seen == before + 1 && read_count(&d[0], "fills ") == 1 && read_count(&d[0], "fills 1 (") == 3, "a granule beside it stays: %ld faults, %d fills, %d granules home for them",
        faults_seen - before, read_count(&d[0], "fills "), read_count(&d[0], "fills 1 ("));
  static unsigned char outside[100];
  CHECK(pa_vec_sim_backend.fault(outside) == 0, "a fault outside every arena is the sim's");
  pa_vec_sim_backend.shared_unmap(&d[0], a, 1 << 20); pa_vec_sim_backend.detach(&d[0]);
  /* sim.resident = device: fresh shared memory lies on the device, and the host's first touch brings it home */
  found = 0; pa_vec_sim_backend.attach(record("resident.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 16M\nsim.resident = device\n"), d, 1, &found);
  unsigned char *b = pa_vec_sim_backend.shared_map(&d[0], 1 << 18);
  CHECK(b != NULL && read_count(&d[0], "granules on the device ") == 4, "fresh shared memory lies on the device: %d granules", read_count(&d[0], "granules on the device "));
  pa_vec_sim_backend.fill(&d[0], b, 0x11, 16);   /* (V9e) granule 0 comes home for it */
  before = faults_seen;
  volatile unsigned char *vb = b; volatile unsigned char first = vb[3]; vb[70000] = 5;   /* (a volatile view, as above) */
  CHECK(first == 0x11 && faults_seen - before == 1 && read_count(&d[0], "granules on the device ") == 2, "the host's touches: %u, %ld faults, %d granules left",
        first, faults_seen - before, read_count(&d[0], "granules on the device "));
  pa_vec_sim_backend.shared_unmap(&d[0], b, 1 << 18); pa_vec_sim_backend.detach(&d[0]);
  printf("vec_sim_test: residency: moves to the device protect, host reads and writes fault and come home with the device's values, fills and prefetches home, discards move nothing\n");
}

/* (X172d) the word, against the backend's own scan of where each granule lies */
static int on_device(pa_vec_device *d) { return read_count(d, "granules on the device "); }
static volatile int counted_late;   /* (X195) the report's count, asked in a thread of its own */
static void *report_late(void *arg) { counted_late = on_device((pa_vec_device *)arg); return NULL; }
static unsigned char *volatile racing;   /* the threads' granules (two of them), 0 when they are to stop */
static _Atomic int stop_racing;
static void *racer(void *arg) {
  long k = (long)arg; unsigned long sum = 0;
  while (!atomic_load(&stop_racing)) { volatile unsigned char *a = racing; sum += a[(k & 1) << 16]; }   /* a read of granule 0 or 1 (through a volatile view: none is left out): a fault where it lies on the device */
  return (void *)sum;
}
static void part_word(void) {
  pa_vec_device d[1]; int found = 0;
  CHECK(pa_vec_away == 0, "nothing is away before a device: %d", (int)pa_vec_away);
  pa_vec_sim_backend.attach(record("word.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 64M\n"), d, 1, &found);
  unsigned char *a = pa_vec_sim_backend.shared_map(&d[0], 4 << 20);   /* 64 granules */
  CHECK(a != NULL, "an arena"); if (!a) return;
  pa_vec_sim_backend.prefetch(&d[0], a, 4 << 20, 1); pa_vec_sim_backend.wait(&d[0], 10, NULL);
  CHECK(pa_vec_away == 64 && on_device(&d[0]) == 64, "moves to the device are counted: %d away, %d on the device", (int)pa_vec_away, on_device(&d[0]));
  volatile unsigned char *va = a;   /* (the touches that are counted go through a volatile view, as in part 3) */
  long before = faults_seen; volatile unsigned char x = va[3]; (void)x;
  CHECK(pa_vec_away == 63 && faults_seen - before == 1, "a fault brings one granule home: %d away", (int)pa_vec_away);
  int homes = read_count(&d[0], ", home ");
  pa_vec_sim_backend.home(&d[0]);
  CHECK(pa_vec_away == 0 && on_device(&d[0]) == 0 && read_count(&d[0], ", home ") - homes == 63, "home brings every granule home: %d away, %d moves home",
        (int)pa_vec_away, read_count(&d[0], ", home ") - homes);
  before = faults_seen; x = va[(5 << 16) + 1];
  CHECK(faults_seen == before, "a granule brought home by home faults no more");
  pa_vec_sim_backend.prefetch(&d[0], a, 8 << 16, 1); pa_vec_sim_backend.wait(&d[0], 10, NULL);
  pa_vec_sim_backend.prefetch(&d[0], a + (2 << 16), 2 << 16, 0); pa_vec_sim_backend.wait(&d[0], 10, NULL);
  CHECK(pa_vec_away == 6, "a prefetch home is counted: %d away", (int)pa_vec_away);
  pa_vec_sim_backend.discard(&d[0], a + (4 << 16), 2 << 16);   /* granules 4 and 5 wholly inside */
  CHECK(pa_vec_away == 6 && on_device(&d[0]) == 6, "a discard moves nothing: %d away, %d on the device", (int)pa_vec_away, on_device(&d[0]));
  pa_vec_sim_backend.fill(&d[0], a + (4 << 16), 0, 2 << 16);
  CHECK(pa_vec_away == 4 && on_device(&d[0]) == 4, "a fill is counted: %d away, %d on the device", (int)pa_vec_away, on_device(&d[0]));
  pa_vec_sim_backend.shared_unmap(&d[0], a, 4 << 20);
  CHECK(pa_vec_away == 0, "an arena given back with granules on the device: %d away", (int)pa_vec_away);
  /* memory that lies on the device when it is mapped */
  found = 0; pa_vec_sim_backend.detach(&d[0]);
  pa_vec_sim_backend.attach(record("wordres.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 64M\nsim.resident = device\n"), d, 1, &found);
  unsigned char *b = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(b != NULL && pa_vec_away == 16 && on_device(&d[0]) == 16, "an arena that lies on the device: %d away", (int)pa_vec_away);
  pa_vec_sim_backend.shared_unmap(&d[0], b, 1 << 20); pa_vec_sim_backend.detach(&d[0]);
  CHECK(pa_vec_away == 0, "given back: %d away", (int)pa_vec_away);
  /* the threads: four read two granules while the device's thread moves the two there again and again; each move is
     counted once (the granule's mark: two threads that find it on the device count one fault) */
  found = 0; pa_vec_sim_backend.attach(record("race.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 64M\n"), d, 1, &found);
  unsigned char *c = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(c != NULL, "an arena"); if (!c) return;
  memset(c, 7, 2 << 16); racing = c; atomic_store(&stop_racing, 0);
  pthread_t th[4];
  for (long k = 0; k < 4; k++) pthread_create(&th[k], NULL, racer, (void *)k);
  for (int round = 0; round < 3000; round++) { pa_vec_sim_backend.prefetch(&d[0], c, 2 << 16, 1); pa_vec_sim_backend.wait(&d[0], 10, NULL); }
  atomic_store(&stop_racing, 1);
  for (int k = 0; k < 4; k++) pthread_join(th[k], NULL);
  int in = read_count(&d[0], "moves to the device "), out = read_count(&d[0], ", home "), faults = read_count(&d[0], "host faults "), left = on_device(&d[0]);
  CHECK(in == out + faults + left && pa_vec_away == left, "under threads every move is counted once: %d to the device, %d home, %d by faults, %d there, %d away",
        in, out, faults, left, (int)pa_vec_away);
  CHECK(faults > 100, "the threads met the granules on the device: %d faults", faults);
  pa_vec_sim_backend.shared_unmap(&d[0], c, 1 << 20); pa_vec_sim_backend.detach(&d[0]);
  /* (X195) the report and the word at one moment: four granules on a device that sleeps its modelled time, their four moves
     home queued (a granule 65 ms home) and not waited for; the report's count is the word's once the moves have run (the
     report before X195 counted the four while they were queued, the word said 0 behind them) */
  found = 0; pa_vec_sim_backend.attach(record("slowhome.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 64M\nsim.sleep = yes\n"
                                              "shared.move_in_bw = 1e12\nshared.move_out_bw = 1e6\n"), d, 1, &found);
  unsigned char *e = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(e != NULL, "an arena"); if (!e) return;
  pa_vec_sim_backend.prefetch(&d[0], e, 4 << 16, 1); pa_vec_sim_backend.wait(&d[0], 10, NULL);
  CHECK(pa_vec_away == 4, "four granules on the device: %d away", (int)pa_vec_away);
  pa_vec_sim_backend.prefetch(&d[0], e, 4 << 16, 0);   /* (queued: the device's thread sleeps a quarter of a second before they are home) */
  int counted = on_device(&d[0]);
  pa_vec_sim_backend.wait(&d[0], 10, NULL);
  CHECK(counted == (int)pa_vec_away && pa_vec_away == 0, "the report counts what the word says once the queue has run: %d on the device, %d away",
        counted, (int)pa_vec_away);
  pa_vec_sim_backend.shared_unmap(&d[0], e, 1 << 20); pa_vec_sim_backend.detach(&d[0]);
  /* (X195) the report does not wait behind a launch that does not end (sim.late): a slow move home, then such a launch,
     are queued; the report, asked while the move runs, ends once the move has (the device's thread is then held by the
     launch, and nothing behind it runs before the detach) and counts the granule home; it is asked in a thread of its
     own and given five seconds */
  found = 0; pa_vec_sim_backend.attach(record("slowlate.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 64M\nsim.sleep = yes\n"
                                              "shared.move_in_bw = 1e12\nshared.move_out_bw = 1e6\nsim.late = 1\n"), d, 1, &found);
  unsigned char *f = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(f != NULL, "an arena"); if (!f) return;
  pa_vec_sim_backend.prefetch(&d[0], f, 1 << 16, 1); pa_vec_sim_backend.wait(&d[0], 10, NULL);
  pa_vec_sim_backend.prefetch(&d[0], f, 1 << 16, 0);
  pa_vec_launch late = { .skeleton = PA_VEC_MAP1, .kind = PA_VEC_REAL, .op = 11, .checks = 0, .a = (double *)(f + (2 << 16)),
                         .r = (double *)(f + (3 << 16)), .from = 0, .to = 8, .failed = -1 };
  CHECK(pa_vec_sim_backend.launch(&d[0], &late) == PA_VEC_OK, "a launch that does not end, queued");
  pthread_t rt; counted_late = -1; pthread_create(&rt, NULL, report_late, &d[0]);
  struct timespec limit; clock_gettime(CLOCK_REALTIME, &limit); limit.tv_sec += 5;
  int joined = pthread_timedjoin_np(rt, NULL, &limit) == 0;
  CHECK(joined, "the report ends behind a launch that does not end (it waited five seconds)");
  pa_vec_sim_backend.detach(&d[0]);   /* (ends the launch: a report still waiting ends with it) */
  if (!joined) pthread_join(rt, NULL);
  CHECK(!joined || (counted_late == 0 && pa_vec_away == 0), "the report counts the granule home behind the move: %d on the device, %d away",
        counted_late, (int)pa_vec_away);
  pa_vec_sim_backend.shared_unmap(&d[0], f, 1 << 20);
  /* (X195) such a launch alone, queued and asked for the report at once: most runs find it at the head of the queue not
     yet taken (the device's thread is still waking), and the report does not wait for it there either */
  found = 0; pa_vec_sim_backend.attach(record("onlylate.rec", "pa68 device record 1\n[device]\nmemory.kinds = M2\nmemory.total = 64M\nsim.late = 1\n"), d, 1, &found);
  unsigned char *g = pa_vec_sim_backend.shared_map(&d[0], 1 << 20);
  CHECK(g != NULL, "an arena"); if (!g) return;
  pa_vec_launch alone = { .skeleton = PA_VEC_MAP1, .kind = PA_VEC_REAL, .op = 11, .checks = 0, .a = (double *)g, .r = (double *)(g + (1 << 16)),
                          .from = 0, .to = 8, .failed = -1 };
  CHECK(pa_vec_sim_backend.launch(&d[0], &alone) == PA_VEC_OK, "a launch that does not end, queued alone");
  counted_late = -1; pthread_create(&rt, NULL, report_late, &d[0]);
  clock_gettime(CLOCK_REALTIME, &limit); limit.tv_sec += 5;
  joined = pthread_timedjoin_np(rt, NULL, &limit) == 0;
  CHECK(joined && counted_late == 0, "the report ends with such a launch queued: %s, %d on the device", joined ? "ended" : "it waited five seconds", counted_late);
  pa_vec_sim_backend.detach(&d[0]);
  if (!joined) pthread_join(rt, NULL);
  pa_vec_sim_backend.shared_unmap(&d[0], g, 1 << 20);
  printf("vec_sim_test: the word: moves, faults, home, discards, resident memory and arenas given back counted; under threads %d moves to the device, each counted once; the report counts behind what was queued, not behind a launch that does not end\n", in);
}

/* (X177b) 6. the model the scheduler is judged by: its own memory (memory.total) with the least recently touched granule sent
   home first, the moves' own costs, the two engines of the modelled clock, read copies and mapped reads, the entry
   `where`.  The record's rates make a granule of 64 KiB 1 ms by a prefetch to the device, 2 ms by one home, 4 ms by the
   device's faults behind 0.5 ms, 5 ms by host faults, 8 ms by the device's own eviction, 0.5 ms read mapped; a prefetch's
   fixed part 0.1 ms, a launch's 1 ms; no rate of work (a launch's work counts nothing).  The figures below are worked out
   by hand from those rates */
static char mlines[8][600]; static int nmlines;
static void keep_mline(const char *l) { if (nmlines < 8) snprintf(mlines[nmlines++], sizeof mlines[0], "%s", l); }
static double model_number(pa_vec_device *d, const char *what) {   /* a number behind `what` in the sim's report */
  nmlines = 0; pa_vec_sim_backend.report(d, keep_mline);
  for (int i = 0; i < nmlines; i++) { char *p = strstr(mlines[i], what); if (p) return atof(p + strlen(what)); }
  return -1;
}
static int near(double a, double b) { return a > b - 1e-9 && a < b + 1e-9; }
static void neg_launch(pa_vec_device *d, double *a, double *r, int64_t n) {   /* r[i] = -a[i] on the device, waited for */
  pa_vec_launch l = { .skeleton = PA_VEC_MAP1, .kind = PA_VEC_REAL, .op = 11, .checks = 0, .a = a, .r = r, .from = 0, .to = n, .failed = -1 };
  CHECK(pa_vec_sim_backend.launch(d, &l) == PA_VEC_OK && pa_vec_sim_backend.wait(d, 10, &l) == PA_VEC_OK && l.failed < 0, "a launch of %lld elements", (long long)n);
}
static void part_model(void) {
  pa_vec_device d[1]; int found = 0;
  pa_vec_sim_backend.attach(record("model.rec", "pa68 device record 1\n[device]\nname = model\nmemory.kinds = M0,M2\nmemory.total = 256K\n"
    "shared.granule = 64K\nshared.zero = yes\nrate.launch_lat = 0.001\nshared.move_in_bw = 6.5536e7\nshared.move_out_bw = 3.2768e7\n"
    "shared.move_lat = 0.0001\nshared.fault_in_bw = 1.6384e7\nshared.fault_lat = 0.0005\nshared.fault_out_bw = 1.31072e7\n"
    "shared.thrash_bw = 8.192e6\nshared.mapped_bw = 1.31072e8\nshared.dup_invalidate = 0.0001\n"), d, 1, &found);
  CHECK(found == 1, "the model's record: %d devices", found);
  if (found != 1) return;
  const size_t G = 64 << 10; const int64_t E = (int64_t)(G / 8);   /* a granule, and the reals in one */
  unsigned char *m = pa_vec_sim_backend.shared_map(&d[0], 16 * G);
  CHECK(m != NULL, "an arena of 16 granules");
  if (!m) return;
  double *x = (double *)m;
  for (int64_t k = 0; k < 16 * E; k++) x[k] = (double)k;
  /* the two engines: granules 0 and 1 prefetched (1 ms each behind 0.1 ms: the move engine ends at 2.1 ms); a launch reads them
     and writes granules 2 and 3, which come by faults (0.5 ms and 4 ms each, behind the launch's 1 ms: 9.5 ms), starting when
     its granules are there, at 2.1 ms: the compute engine ends at 11.6 ms; granules 2 and 3 home by a prefetch (2 ms each and
     0.1 ms), behind the launch that wrote them: the move engine ends at 15.7 ms, the device's time */
  pa_vec_sim_backend.prefetch(&d[0], m, 2 * G, 1);
  neg_launch(&d[0], x, x + 2 * E, 2 * E);
  pa_vec_sim_backend.prefetch(&d[0], m + 2 * G, 2 * G, 0);
  pa_vec_sim_backend.wait(&d[0], 10, NULL);
  double moving = model_number(&d[0], "engines "), computing = model_number(&d[0], " s moving, "), modelled = model_number(&d[0], "modelled time ");
  CHECK(near(moving, 0.0157) && near(computing, 0.0116) && near(modelled, 0.0157), "two engines: moving %.6g s (0.0157), computing %.6g s (0.0116), the device %.6g s (0.0157)",
        moving, computing, modelled);
  CHECK(x[2 * E + 5] == -5.0 && x[3 * E + E - 1] == -(double)(2 * E - 1), "the launch's values: %g %g", x[2 * E + 5], x[3 * E + E - 1]);
  unsigned char map[16];
  CHECK(pa_vec_sim_backend.where(&d[0], m, 16 * G, map) == PA_VEC_OK && map[0] == 1 && map[1] == 1 && map[2] == 0 && map[3] == 0 && map[4] == 0,
        "where: %d %d %d %d %d", map[0], map[1], map[2], map[3], map[4]);
  /* its own memory, four granules: granules 4 to 7 prefetched; 0 and 1 lie there, so 6 and 7 send 0 and 1 home (touched least
     recently): two evictions of its own (8 ms each); four granules in (4 ms) and 0.1 ms: 20.1 ms more on the move engine */
  pa_vec_sim_backend.prefetch(&d[0], m + 4 * G, 4 * G, 1);
  pa_vec_sim_backend.wait(&d[0], 10, NULL);
  CHECK(pa_vec_sim_backend.where(&d[0], m, 16 * G, map) == PA_VEC_OK && !map[0] && !map[1] && map[4] && map[5] && map[6] && map[7],
        "the device's own eviction took the least recently touched: %d %d %d %d %d %d", map[0], map[1], map[4], map[5], map[6], map[7]);
  CHECK(near(model_number(&d[0], "its own evictions "), 2) && near(model_number(&d[0], "engines "), 0.0358),
        "two evictions of its own (%g), the move engine at %.6g s (0.0358)", model_number(&d[0], "its own evictions "), model_number(&d[0], "engines "));
  /* a read copy: granule 8 advised read-mostly and read by a launch that writes granule 9 (two faults in, two evictions of its
     own: 4 and 5 go); the host reads granule 8 without a fault and writes it with one, which drops the copy */
  CHECK(pa_vec_sim_backend.advise(&d[0], m + 8 * G, G, PA_VEC_ADV_READ_MOSTLY) == PA_VEC_OK, "advice given");
  neg_launch(&d[0], x + 8 * E, x + 9 * E, E);
  volatile double *vx = x;
  faults_seen = 0;
  double r8 = vx[8 * E + 3];
  CHECK(r8 == (double)(8 * E + 3) && faults_seen == 0, "a host read of a read copy: %g, %ld faults", r8, faults_seen);
  vx[8 * E + 3] = 7.0;
  CHECK(faults_seen == 1 && vx[8 * E + 3] == 7.0 && near(model_number(&d[0], "dropped by host writes "), 1) && near(model_number(&d[0], "read copies "), 1),
        "a host write to a read copy: %ld faults, copies %g, dropped %g", faults_seen, model_number(&d[0], "read copies "), model_number(&d[0], "dropped by host writes "));
  CHECK(pa_vec_sim_backend.where(&d[0], m + 8 * G, G, map) == PA_VEC_OK && map[0] == 0, "the dropped copy lies at home");
  CHECK(near(model_number(&d[0], "its own evictions "), 4), "two more evictions of its own: %g", model_number(&d[0], "its own evictions "));
  /* mapped: granule 10 read where it lies by a launch that writes granule 11: no move for it, 64 KiB read mapped */
  CHECK(pa_vec_sim_backend.advise(&d[0], m + 10 * G, G, PA_VEC_ADV_MAPPED) == PA_VEC_OK, "advice given");
  double before = model_number(&d[0], "moves to the device ");
  neg_launch(&d[0], x + 10 * E, x + 11 * E, E);
  CHECK(near(model_number(&d[0], "mapped reads "), 65536) && near(model_number(&d[0], "moves to the device ") - before, 1),
        "a mapped read: %g bytes, %g moves", model_number(&d[0], "mapped reads "), model_number(&d[0], "moves to the device ") - before);
  CHECK(pa_vec_sim_backend.where(&d[0], m + 10 * G, 2 * G, map) == PA_VEC_OK && map[0] == 0 && map[1] == 1, "the mapped granule stays at home");
  CHECK(pa_vec_sim_backend.advise(&d[0], m + 10 * G, G, PA_VEC_ADV_MAPPED | PA_VEC_ADV_UNSET) == PA_VEC_OK, "advice withdrawn");
  neg_launch(&d[0], x + 10 * E, x + 12 * E, E);
  CHECK(pa_vec_sim_backend.where(&d[0], m + 10 * G, G, map) == PA_VEC_OK && map[0] == 1, "withdrawn, the granule moves");
  CHECK(x[11 * E] == -(double)(10 * E) && x[12 * E + 1] == -(double)(10 * E + 1), "the values: %g %g", x[11 * E], x[12 * E + 1]);
  /* (the review of X177b+c, F2) a read copy whose advice is withdrawn is dropped: granule 14 advised read-mostly and read by a
     launch that writes granule 15 is a read copy; withdrawn, it lies at home (no move) and the host writes it without a fault */
  CHECK(pa_vec_sim_backend.advise(&d[0], m + 14 * G, G, PA_VEC_ADV_READ_MOSTLY) == PA_VEC_OK, "advice given");
  neg_launch(&d[0], x + 14 * E, x + 15 * E, E);
  CHECK(pa_vec_sim_backend.where(&d[0], m + 14 * G, G, map) == PA_VEC_OK && map[0] == 1, "a read copy lies on the device too");
  CHECK(pa_vec_sim_backend.advise(&d[0], m + 14 * G, G, PA_VEC_ADV_READ_MOSTLY | PA_VEC_ADV_UNSET) == PA_VEC_OK, "advice withdrawn");
  CHECK(pa_vec_sim_backend.where(&d[0], m + 14 * G, G, map) == PA_VEC_OK && map[0] == 0, "the advice withdrawn, the read copy is dropped");
  faults_seen = 0;
  vx[14 * E + 1] = 3.0;
  CHECK(faults_seen == 0 && vx[14 * E + 1] == 3.0 && x[15 * E + 2] == -(double)(14 * E + 2), "a host write behind it: %ld faults, the values %g %g",
        faults_seen, vx[14 * E + 1], x[15 * E + 2]);
  CHECK(pa_vec_sim_backend.where(&d[0], (void *)&found, 8, map) == PA_VEC_REFUSED, "where of memory that is no arena's: refused");
  pa_vec_sim_backend.home(&d[0]);
  pa_vec_sim_backend.shared_unmap(&d[0], m, 16 * G); pa_vec_sim_backend.detach(&d[0]);
  printf("vec_sim_test: the model: two engines, its own memory sending home the least recently touched, read copies and mapped reads, where\n");
}

/* (V9e) what a used block costs and a fresh one: a prefetch of granules nobody has touched goes at shared.fresh_bw, of others at shared.move_in_bw,
   and a fill of granules on the device costs the host their way home at shared.fault_out_bw */
static void part_fresh(void) {
  pa_vec_device d[1]; int found = 0; const size_t G = 64 << 10;
  pa_vec_sim_backend.attach(record("fresh.rec", "pa68 device record 1\n[device]\nname = fresh\nmemory.kinds = M2\nmemory.total = 4M\nshared.granule = 64K\nshared.zero = yes\n"
    "shared.move_in_bw = 6.5536e7\nshared.fresh_bw = 6.5536e8\nshared.move_out_bw = 6.5536e7\nshared.move_lat = 0.0001\nshared.fault_out_bw = 3.2768e7\n"), d, 1, &found);
  CHECK(found == 1, "the record with a rate for fresh memory: %d devices", found); if (found != 1) return;
  unsigned char *m = pa_vec_sim_backend.shared_map(&d[0], 16 * G); CHECK(m != NULL, "an arena"); if (!m) return;
  m[2 * G + 5] = 1; m[3 * G] = 1;   /* granules 2 and 3 touched: 1 ms each, 0 and 1: 0.1 ms each, the prefetch 0.1 ms */
  pa_vec_sim_backend.prefetch(&d[0], m, 4 * G, 1); pa_vec_sim_backend.wait(&d[0], 10, NULL);
  CHECK(near(model_number(&d[0], "engines "), 0.0023), "two fresh granules and two used: %.6g s (0.0023)", model_number(&d[0], "engines "));
  pa_vec_sim_backend.fill(&d[0], m, 0, 3 * G);   /* 2 ms each */
  CHECK(near(model_number(&d[0], "the host's faults "), 0.006), "a fill of three granules on the device: the host %.6g s (0.006)", model_number(&d[0], "the host's faults "));
  pa_vec_sim_backend.fill(&d[0], m, 0, 3 * G);
  CHECK(near(model_number(&d[0], "the host's faults "), 0.006), "a fill of granules at home costs no way home: %.6g s", model_number(&d[0], "the host's faults "));
  pa_vec_sim_backend.prefetch(&d[0], m, 4 * G, 1); pa_vec_sim_backend.wait(&d[0], 10, NULL);   /* all used now: 3 ms, 0.1 ms */
  CHECK(near(model_number(&d[0], "engines "), 0.0054), "used granules once more: %.6g s (0.0054)", model_number(&d[0], "engines "));
  pa_vec_sim_backend.home(&d[0]); pa_vec_sim_backend.shared_unmap(&d[0], m, 16 * G); pa_vec_sim_backend.detach(&d[0]);
  printf("vec_sim_test: fresh memory and used: a prefetch at the rate of each, a fill pays the way home\n");
}

int main(void) {
  snprintf(dir, sizeof dir, "%s/vec_sim_test.XXXXXX", getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp");
  if (!mkdtemp(dir)) { perror("mkdtemp"); return 2; }
  struct sigaction sa; memset(&sa, 0, sizeof sa); sa.sa_sigaction = on_segv; sa.sa_flags = SA_SIGINFO; sigemptyset(&sa.sa_mask); sigaction(SIGSEGV, &sa, NULL);
  part_records(); part_given();
  part_shared();
  part_residency();
  part_word();
  part_model();
  part_fresh();
  char cmd[600]; snprintf(cmd, sizeof cmd, "rm -r '%s'", dir); if (system(cmd) != 0) printf("vec_sim_test: %s was not removed\n", dir);
  if (failures) { printf("vec_sim_test: %d FAILURES\n", failures); return 1; }
  printf("vec_sim_test ok\n");
  return 0;
}
