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
  "selectors behind colons (an ordinal, gpu, cpu, accelerator, a name, a prefix of the UUID, copies, hmm), any, verify.\n"
  "\n"
  "Switches:\n"
  "  --measure ITEM      verify and measure the device of ITEM (one item of LIST) that --uuid names; write its record\n"
  "                      to the standard output and, unless PA68_VEC_CACHE=off, to its facts' file\n"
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
  "min_shared=BYTES, probe_limit=SECONDS), PA68_VEC_MEMORY=AMOUNT, PA68_VEC_VERBOSE=1, PA68_VEC_SITES=off.\n";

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

static int attach_item(const char *text, pa_vec_device *out, int max, int *found, const pa_vec_backend **be) {
  pa_vec_item it[1]; int n = pa_vec_parse_list(text, it, 1);
  if (n != 1 || strchr(text, ',')) return -1;
  *be = backend_named(it[0].word);
  if (!*be) { *found = 0; return 0; }
  int nf = 0; (*be)->attach(it[0].file, out, max, &nf);
  int k = 0;
  for (int i = 0; i < nf; i++) if (pa_vec_selects(&it[0], &out[i])) { if (k != i) { out[k] = out[i]; *(pa_vec_device **)out[k].backend_device = &out[k]; } k++; }
  *found = k;
  return 1;
}

static int measure(const char *item, const char *uuid) {
  pa_vec_device ds[8]; int nf = 0; const pa_vec_backend *be = NULL;
  int r = attach_item(item, ds, 8, &nf, &be);
  if (r < 0) return refuse("--measure takes one item of a list, not %s", item);
  if (!be) { fprintf(stderr, "pa68devices: %s: not built in this release\n", item); return 1; }
  pa_vec_device *d = NULL;
  for (int i = 0; i < nf; i++) if (!strcmp(pa_vec_get_text(&ds[i].rec, "uuid", ""), uuid)) d = &ds[i];
  if (!d) { fprintf(stderr, "pa68devices: %s has no device with the UUID %s\n", item, uuid); return 1; }
  pa_vec_record found;
  int st = d->set_aside ? PA_VEC_BROKEN : be->verify(d, &found, 0);
  pa_vec_record out = d->rec;   /* what it announced, and what was found over it */
  if (d->set_aside) { memset(&found, 0, sizeof found); pa_vec_set(&found, pa_vec_key_index("state.verification"), "failed: it could not be attached", PA_VF_VERIFIED); }
  for (int k = 0; k < pa_vec_nkeys; k++) if (found.state[k] >= PA_VF_VERIFIED) { strcpy(out.value[k], found.value[k]); out.state[k] = found.state[k]; }
  pa_vec_set(&out, pa_vec_key_index("pa68.version"), PA68_VERSION, PA_VF_VERIFIED);
  char with[PA_VEC_VALUE]; snprintf(with, sizeof with, "pa68devices %s", PA68_VERSION);
  pa_vec_set(&out, pa_vec_key_index("state.measured_with"), with, PA_VF_MEASURED);
  out.nlies = 0;
  printf("pa68 device record 1\n"); pa_vec_write_record(stdout, &out, "[device]"); fflush(stdout);
  const char *c = getenv("PA68_VEC_CACHE");
  if (st == PA_VEC_OK && !(c && !strcmp(c, "off"))) {
    char path[600];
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
  if (r < 0) return refuse("--verify takes one item of a list, not %s", item);
  if (!be) { fprintf(stderr, "pa68devices: %s: not built in this release\n", item); return 1; }
  if (nf == 0) { printf("%s: no device\n", item); return 1; }
  int bad = 0;
  for (int i = 0; i < nf; i++) {
    pa_vec_device *d = &ds[i];
    printf("[device] %s %d \"%s\"\n", d->library, d->ordinal, pa_vec_get_text(&d->rec, "name", "?")); fflush(stdout);
    if (d->set_aside) { printf("set aside: %s\n", d->why); bad = 1; continue; }
    pa_vec_record found;
    int st = pa_vec_verify_device(be, d, &found, 60, stdout, 1);
    pa_vec_write_record(stdout, &found, "[found]");
    if (st != PA_VEC_OK || strcmp(pa_vec_get_text(&found, "binary64", ""), "native") != 0) bad = 1;
    fflush(stdout);
  }
  for (int i = 0; i < nf; i++) if (be->detach) be->detach(&ds[i]);
  return bad;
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
    if (!pa_vec_set(&r[0], k, eq + 1, PA_VF_GIVEN)) return refuse("%s is not a value of its key", kv[i]);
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
    if (!be) { printf("%s: %s\n", items[i].word, strcmp(items[i].word, "any") && strcmp(items[i].word, "verify") ? "not built in this release" : "recognised; it does nothing in this release"); continue; }
    pa_vec_device ds[8]; int nf = 0; be->attach(items[i].file, ds, 8, &nf);
    if (nf == 0) { const char *why = be->why_none ? be->why_none() : NULL; printf("%s:%s: no device%s%s%s\n", items[i].word, items[i].file, why ? " (" : "", why ? why : "", why ? ")" : ""); continue; }
    for (int k = 0; k < nf; k++) {
      if (!pa_vec_selects(&items[i], &ds[k])) continue;
      char section[400]; snprintf(section, sizeof section, "[device] %s %d%s%s", ds[k].library, ds[k].ordinal, ds[k].set_aside ? ": set aside: " : "", ds[k].set_aside ? ds[k].why : "");
      pa_vec_record r = ds[k].rec;
      char path[600];
      if (facts_file(facts_id(pa_vec_get_text(&r, "uuid", "-"), ds[k].library), path, sizeof path, 0)) {
        pa_vec_record f[1];
        if (access(path, F_OK) == 0 && pa_vec_read_records(path, f, 1, NULL, 0, NULL) == 1)
          for (int j = 0; j < pa_vec_nkeys; j++) if (f[0].state[j] >= PA_VF_VERIFIED) { strcpy(r.value[j], f[0].value[j]); r.state[j] = f[0].state[j]; }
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
    if (!uuid) return refuse("--measure %s needs --uuid", measure_item);
    /* (review of X172c, F1, F2) a verification never outlives the program that asked for it: it ends with the thread
       that started it (PR_SET_PDEATHSIG; and where that program has already gone, at once: PA68_VEC_PARENT names it), and
       it ends itself at its --limit */
    const char *parent = getenv("PA68_VEC_PARENT");
    if (parent) { prctl(PR_SET_PDEATHSIG, SIGKILL); if ((long)getppid() != atol(parent)) return 1; }
    if (limit) {
      char *end; double s = strtod(limit, &end);
      if (end == limit || *end || !(s > 0)) return refuse("--limit %s is no number of seconds", limit);
      alarm(s >= 4e9 ? 4000000000u : (unsigned)(s + 0.999999));
    }
    return measure(measure_item, uuid);
  }
  if (uuid) return refuse("--uuid %s goes with --measure", uuid);
  if (limit) return refuse("--limit %s goes with --measure", limit);
  if (show_file) return show(show_file);
  if (verify_item) return verify_all(verify_item);
  if (set_uuid) return set_values(set_uuid, kv, nkv);
  const char *l = rest ? rest : getenv("PA68_VEC");
  return list(l ? l : "none");
}
