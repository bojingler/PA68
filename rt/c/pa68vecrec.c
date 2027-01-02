/* pa68vecrec.c - a device's record as text (plan/x172_design.md 2.2): the keys and their order, the parser of a record
   file and of a facts' file, and the canonical form that `pa68devices --show` writes.  One table of keys for the layer,
   the sim and the tool.

   A record file: a first line `pa68 device record 1` (the format's version; another first line: no record), then
   sections `[device]` (one to four) and optionally `[host]`, each of lines `key = value [state]`; `#` begins a comment
   line.  A value is taken only with a known state (asked, verified, measured, given, absent); in a sim's record file a
   value without a state is the device's announcement (asked).  An unknown key is skipped (a later version may add
   some) and counted.  `sim.lie.KEY = VALUE` makes the sim announce VALUE for KEY (3.5).  `refused = TEXT` has no state: which text of
   a loop the driver did not take, and what it said, beside `code.ptx = none` or `code.opencl_c = none`. */
#define _GNU_SOURCE
#include <ctype.h>
#include <strings.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pa68vec.h"

const pa_vec_key pa_vec_keys[] = {
  /* identity */
  { "name", PA_VK_TEXT, NULL }, { "vendor", PA_VK_TEXT, NULL }, { "kind", PA_VK_ENUM, "gpu cpu accelerator" },
  { "integrated", PA_VK_BOOL, NULL }, { "uuid", PA_VK_UUID, NULL }, { "pci", PA_VK_TEXT, NULL },
  { "driver.version", PA_VK_TEXT, NULL }, { "backend.version", PA_VK_TEXT, NULL }, { "pa68.version", PA_VK_TEXT, NULL },
  /* code */
  { "code.ptx", PA_VK_TEXT, NULL }, { "code.sm", PA_VK_TEXT, NULL }, { "code.opencl_c", PA_VK_TEXT, NULL }, { "code.spirv", PA_VK_BOOL, NULL },
  /* the formats */
  { "binary32.denormals", PA_VK_BOOL, NULL }, { "binary32.round", PA_VK_ENUM, "nearest other" },
  { "binary32.div", PA_VK_ENUM, "correct approximate" }, { "binary32.sqrt", PA_VK_ENUM, "correct approximate" },
  { "binary32.contract", PA_VK_BOOL, NULL }, { "binary64", PA_VK_ENUM, "none emulated native" }, { "binary64.sqrt", PA_VK_ENUM, "correct approximate" },
  { "int128", PA_VK_ENUM, "none emulated native" }, { "fp8", PA_VK_BOOL, NULL }, { "fp4", PA_VK_BOOL, NULL },
  /* memory */
  { "memory.total", PA_VK_SIZE, NULL }, { "memory.free", PA_VK_SIZE, NULL }, { "memory.largest", PA_VK_SIZE, NULL },
  { "memory.kinds", PA_VK_KINDS, NULL }, { "memory.unified", PA_VK_BOOL, NULL }, { "shared.zero", PA_VK_BOOL, NULL },
  { "memory.align", PA_VK_SIZE, NULL },
  /* rates */
  { "rate.launch_lat", PA_VK_NUMBER, NULL }, { "rate.copy_in_bw", PA_VK_NUMBER, NULL }, { "rate.copy_out_bw", PA_VK_NUMBER, NULL },
  { "rate.device_bw", PA_VK_NUMBER, NULL }, { "rate.binary32", PA_VK_NUMBER, NULL }, { "rate.binary64", PA_VK_NUMBER, NULL },
  { "rate.int64", PA_VK_NUMBER, NULL }, { "rate.conversion", PA_VK_NUMBER, NULL },
  /* (X176c) the host's: tens of millions of elements a second at 1, 2, 4, ... threads, the last at limits.compute_units */
  { "rate.binary64_at", PA_VK_TEXT, NULL }, { "rate.int64_at", PA_VK_TEXT, NULL }, { "rate.conversion_at", PA_VK_TEXT, NULL },
  { "rate.tree_at", PA_VK_TEXT, NULL },
  /* (X177f) co-execution: what calling w idle workers costs, microseconds at 1, 2, 4, ... threads (w + 1; the first 0), and
     the division's own cost in seconds (a device's record may give its own) */
  { "rate.help_at", PA_VK_TEXT, NULL }, { "rate.split_lat", PA_VK_NUMBER, NULL }, { "rate.build", PA_VK_NUMBER, NULL },   /* (V8h: the seconds of a kilobyte of a loop's text) */

  /* shared memory */
  { "shared.move_in_bw", PA_VK_NUMBER, NULL }, { "shared.move_out_bw", PA_VK_NUMBER, NULL }, { "shared.move_lat", PA_VK_NUMBER, NULL },
  { "shared.fresh_bw", PA_VK_NUMBER, NULL },   /* (V9e) a prefetch to the device of pages nobody has touched: no contents move */
  /* (V9e) the one call that takes pages to the device without their contents loses nothing that is written behind it: verified for this device
     and this driver; its fixed part, and its rate over pages at home */
  { "shared.renew", PA_VK_BOOL, NULL }, { "shared.renew_lat", PA_VK_NUMBER, NULL }, { "shared.renew_bw", PA_VK_NUMBER, NULL },
  { "shared.fault_in_bw", PA_VK_NUMBER, NULL }, { "shared.fault_out_bw", PA_VK_NUMBER, NULL }, { "shared.fault_lat", PA_VK_NUMBER, NULL },
  { "shared.granule", PA_VK_SIZE, NULL }, { "shared.mapped_bw", PA_VK_NUMBER, NULL }, { "shared.dup_invalidate", PA_VK_NUMBER, NULL },
  { "shared.thrash_bw", PA_VK_NUMBER, NULL }, { "shared.min_shared", PA_VK_SIZE, NULL }, { "shared.peer_bw", PA_VK_NUMBER, NULL },
  { "shared.peer_lat", PA_VK_NUMBER, NULL },
  /* limits */
  { "limits.compute_units", PA_VK_NUMBER, NULL }, { "limits.work_group", PA_VK_NUMBER, NULL }, { "limits.sub_group", PA_VK_NUMBER, NULL },
  { "limits.launch_time", PA_VK_NUMBER, NULL },   /* (V9a) seconds: no launch that the model puts beyond them (none given: no bound) */
  /* state */
  { "state.set_aside", PA_VK_TEXT, NULL }, { "state.verification", PA_VK_TEXT, NULL }, { "state.measured_with", PA_VK_TEXT, NULL },
  /* the sim's own (3.6): no real backend reads them */
  { "sim.attach", PA_VK_ENUM, "ok fail" }, { "sim.library", PA_VK_TEXT, NULL }, { "sim.verify", PA_VK_ENUM, "ok fail hang" },
  { "sim.attach_delay", PA_VK_NUMBER, NULL }, { "sim.launch_fail", PA_VK_NUMBER, NULL }, { "sim.copy_fail", PA_VK_NUMBER, NULL },
  { "sim.alloc_fail", PA_VK_NUMBER, NULL }, { "sim.map_fail", PA_VK_NUMBER, NULL }, { "sim.lost_at", PA_VK_NUMBER, NULL }, { "sim.lost_at_move", PA_VK_NUMBER, NULL }, { "sim.lost_at_home", PA_VK_NUMBER, NULL }, { "sim.lost_exact", PA_VK_BOOL, NULL }, { "sim.where", PA_VK_BOOL, NULL },
  { "sim.late", PA_VK_NUMBER, NULL }, { "sim.zero", PA_VK_BOOL, NULL }, { "sim.busy", PA_VK_NUMBER, NULL },
  { "sim.sleep", PA_VK_BOOL, NULL }, { "sim.resident", PA_VK_ENUM, "host device" }, { "sim.shared_limit", PA_VK_SIZE, NULL },
  { "sim.bodies", PA_VK_ENUM, "none host openclc strict" },   /* (V7b) the bodies of DPAR FOR loops it runs: the host's routine over its view; (V7c) their OpenCL C
                                                                text compiled as C (openclc), and so with every element access held to the launch's places
                                                                and a signed overflow trapping (strict) */
  { "sim.stack", PA_VK_SIZE, NULL }, { "sim.data_stack", PA_VK_SIZE, NULL },   /* (V7b, the review's F1) its thread's stacks where it runs bodies: a worker's unless less is said */
  { "sim.wrong", PA_VK_NUMBER, NULL }, { "sim.lost_at_look", PA_VK_NUMBER, NULL }, { "sim.wrong_times", PA_VK_NUMBER, NULL }, { "sim.wrong_at", PA_VK_ENUM, "first middle last all" }, { "sim.wrong_how", PA_VK_ENUM, "bit given" },   /* (V11) wrong values: below */
  { "sim.renew_fail", PA_VK_NUMBER, NULL },   /* (V9e) the k-th call that takes pages without their contents can be neither done nor undone */
  { "sim.body_each", PA_VK_NUMBER, NULL }, { "sim.mark_each", PA_VK_NUMBER, NULL },   /* (V8h) the seconds that an iteration of a body takes in truth, and that a marked one takes more */
  { "sim.host_each", PA_VK_NUMBER, NULL }, { "sim.host_mark", PA_VK_NUMBER, NULL }, { "sim.first_each", PA_VK_NUMBER, NULL }, { "sim.first_behind", PA_VK_NUMBER, NULL }, { "sim.build", PA_VK_NUMBER, NULL },   /* (V8h; clock=sim) what an iteration takes a thread of the host, what a marked one does, and what the first ones say */
  { "sim.hold", PA_VK_TEXT, NULL },   /* (V10) a body's launch begins when the program has made that file, and the device removes the file when the launch has ended */
  { "sim.lag", PA_VK_NUMBER, NULL },   /* (V7b, the review's F2) a body's launch begins so many seconds after its thread took it (a device busy with other work) */
};
const int pa_vec_nkeys = (int)(sizeof pa_vec_keys / sizeof pa_vec_keys[0]);
_Static_assert(sizeof pa_vec_keys / sizeof pa_vec_keys[0] <= PA_VEC_KEYS, "a record holds every key");
const char *const pa_vec_states[5] = { "absent", "asked", "verified", "measured", "given" };

int pa_vec_key_index(const char *key) {
  for (int k = 0; k < pa_vec_nkeys; k++) if (strcmp(pa_vec_keys[k].name, key) == 0) return k;
  return -1;
}
/* a size: digits with an optional K, M, G (powers of 1024); -1 where it is none */
/* a number as a list or an amount writes it: digits, and a point with digits behind it (no sign, exponent, blank, hex or
   word: strtod would take them all); the text behind it in *end; -1 where there is none.  The drivers check with the same
   rule (vec_number_ok in src/driver/driver.a68) */
static double number_of(const char *v, const char **end) {
  const char *p = v; double x = 0;
  while (*p >= '0' && *p <= '9') x = 10 * x + (*p++ - '0');
  if (p == v) return -1;
  if (*p == '.') {
    const char *q = ++p; double f = 0.1;
    while (*p >= '0' && *p <= '9') { x += f * (*p++ - '0'); f /= 10; }
    if (p == q) return -1;
  }
  *end = p;
  return x;
}
int64_t pa_vec_size_of(const char *v) {
  const char *end; double x = number_of(v, &end);
  if (x < 0) return -1;
  if (*end == 'K' || *end == 'k') { x *= 1024; end++; } else if (*end == 'M' || *end == 'm') { x *= 1048576; end++; }
  else if (*end == 'G' || *end == 'g') { x *= 1073741824.0; end++; } else if (*end == 'T' || *end == 't') { x *= 1099511627776.0; end++; }
  if (*end) return -1;
  return x > 9.2e18 ? INT64_MAX : (int64_t)x;
}
static int in_list(const char *v, const char *list) {   /* v is one of the words of list */
  size_t n = strlen(v); const char *p = list;
  while (p && *p) { const char *e = strchr(p, ' '); size_t m = e ? (size_t)(e - p) : strlen(p); if (m == n && strncmp(p, v, n) == 0) return 1; p = e ? e + 1 : NULL; }
  return 0;
}
/* the canonical text of a value of key k, into out; 0 where the value is not one of the key's kind */
int pa_vec_canonical(int k, const char *v, char *out, size_t cap) {
  const pa_vec_key *key = &pa_vec_keys[k];
  switch (key->kind) {
  case PA_VK_TEXT: if (strlen(v) >= cap) return 0; strcpy(out, v); return 1;
  case PA_VK_ENUM: if (!in_list(v, key->values)) return 0; snprintf(out, cap, "%s", v); return 1;
  case PA_VK_BOOL:
    if (!strcmp(v, "yes") || !strcmp(v, "1") || !strcmp(v, "true")) { snprintf(out, cap, "yes"); return 1; }
    if (!strcmp(v, "no") || !strcmp(v, "0") || !strcmp(v, "false")) { snprintf(out, cap, "no"); return 1; }
    return 0;
  case PA_VK_SIZE: { int64_t s = pa_vec_size_of(v); if (s < 0) return 0; snprintf(out, cap, "%lld", (long long)s); return 1; }
  case PA_VK_NUMBER: { char *end; double x = strtod(v, &end); if (end == v || *end) return 0; snprintf(out, cap, "%.9g", x); return 1; }
  case PA_VK_UUID: {
    size_t n = 0; char b[33];
    for (const char *p = v; *p; p++) { if (*p == '-') continue; if (!isxdigit((unsigned char)*p) || n == 32) return 0; b[n++] = (char)tolower((unsigned char)*p); }
    if (n != 32) return 0;
    b[32] = 0; snprintf(out, cap, "%s", b); return 1;
  }
  case PA_VK_KINDS: {
    int m = 0; const char *p = v;
    while (*p) {
      while (*p == ',' || *p == ' ') p++;
      if (!*p) break;
      if (p[0] != 'M' || p[1] < '0' || p[1] > '3' || (p[2] && p[2] != ',' && p[2] != ' ')) return 0;
      m |= 1 << (p[1] - '0'); p += 2;
    }
    out[0] = 0; for (int i = 0; i < 4; i++) if (m & (1 << i)) { size_t l = strlen(out); snprintf(out + l, cap - l, "%sM%d", l ? "," : "", i); }
    return 1;
  }
  }
  return 0;
}
static char *trim(char *s) {
  while (*s == ' ' || *s == '\t') s++;
  size_t n = strlen(s); while (n > 0 && (s[n - 1] == ' ' || s[n - 1] == '\t' || s[n - 1] == '\n' || s[n - 1] == '\r')) s[--n] = 0;
  return s;
}
/* sets key k of a record to v with state st; 0 where the value is not of the key's kind */
int pa_vec_set(pa_vec_record *r, int k, const char *v, int st) {
  char c[PA_VEC_VALUE];
  if (!pa_vec_canonical(k, v, c, sizeof c)) return 0;
  strcpy(r->value[k], c); r->state[k] = (uint8_t)st;
  return 1;
}
/* what a person gives only takes away (spec/vec.md 6.4): a capability, for which the verification decides, and a size of the device's
   memory, for which the driver does.  A value given for another key (a rate, a granule, a bound on the time of a launch) changes time, and
   replaces what was measured */
static const char *const held_keys[] = { "binary32.denormals", "binary32.round", "binary32.div", "binary32.sqrt", "binary32.contract", "binary64", "binary64.sqrt",
                                         "memory.total", "memory.free", "memory.kinds", "memory.unified", "shared.zero", "shared.renew" };
/* what is found and never given: which device and driver the facts are of, and by which versions; the state of a verification; and what is there to be read
   alone, for nothing asks for it */
static const char *const found_keys[] = { "name", "vendor", "kind", "integrated", "uuid", "pci", "driver.version", "backend.version", "pa68.version", "code.ptx", "code.sm", "code.opencl_c",
                                          "code.spirv", "state.set_aside", "state.verification", "state.measured_with", "int128", "fp8", "fp4", "memory.largest", "memory.align",
                                          "limits.compute_units", "limits.work_group", "limits.sub_group" };
_Static_assert(sizeof held_keys / sizeof held_keys[0] <= PA_VEC_GIVEN, "a record holds a value given for each");
static int held_key(int k) {
  for (size_t i = 0; i < sizeof held_keys / sizeof held_keys[0]; i++) if (!strcmp(pa_vec_keys[k].name, held_keys[i])) return 1;
  return 0;
}
int pa_vec_giveable(int k) {
  for (size_t i = 0; k >= 0 && i < sizeof found_keys / sizeof found_keys[0]; i++) if (!strcmp(pa_vec_keys[k].name, found_keys[i])) return 0;
  return k >= 0;
}
/* a value given by hand (pa68devices --set, a line with [given]); 0 where it is not of the key's kind, or the key is none that is given */
int pa_vec_give(pa_vec_record *r, int k, const char *v) {
  char c[PA_VEC_VALUE];
  if (!pa_vec_giveable(k)) return 0;
  if (!held_key(k)) return pa_vec_set(r, k, v, PA_VF_GIVEN);
  if (!pa_vec_canonical(k, v, c, sizeof c)) return 0;
  int i = 0; while (i < r->ngiven && r->given_key[i] != k) i++;
  if (i == r->ngiven) { r->given_key[i] = (int16_t)k; r->ngiven++; }
  strcpy(r->given_value[i], c);
  return 1;
}
const char *pa_vec_given(const pa_vec_record *r, int k) {   /* what a person gave beside what was found; NULL: nothing */
  for (int i = 0; i < r->ngiven; i++) if (r->given_key[i] == k) return r->given_value[i];
  return NULL;
}
static int word_at(const char *v, const char *list) {   /* the place of a word in a list of words, from 0; -1 it is none of them */
  int at = 0; size_t n = strlen(v);
  for (const char *p = list; p; at++) { const char *e = strchr(p, ' '); size_t m = e ? (size_t)(e - p) : strlen(p); if (m == n && !strncmp(p, v, n)) return at; p = e ? e + 1 : NULL; }
  return -1;
}
/* the value of key k that counts, into out: what was found, less what a person took away; 1 where the value given would add to it and does not.
   A capability that nothing found stays so, and one that the driver only announces keeps that state: neither is used, whatever is given */
int pa_vec_least(const pa_vec_record *r, int k, char *out) {
  const char *g = pa_vec_given(r, k), *f = r->state[k] != PA_VF_ABSENT ? r->value[k] : ""; int kind = pa_vec_keys[k].kind;
  strcpy(out, f);
  if (!g || !strcmp(f, g)) return 0;
  if (!*f) return 1;
  switch (kind) {
  case PA_VK_SIZE: if (pa_vec_size_of(g) > pa_vec_size_of(f)) return 1; strcpy(out, g); return 0;
  case PA_VK_BOOL: {   /* yes is the capability, but for the one that is a fault: products and sums fused */
    const char *less = strcmp(pa_vec_keys[k].name, "binary32.contract") ? "no" : "yes";
    if (strcmp(g, less)) return 1; strcpy(out, g); return 0; }
  case PA_VK_ENUM: {   /* the formats' words ascend (none emulated native), those of a rounding descend (correct approximate) */
    const char *words = pa_vec_keys[k].values; int up = !strncmp(words, "none ", 5), a = word_at(f, words), b = word_at(g, words);
    if (up ? b > a : b < a) return 1; strcpy(out, g); return 0; }
  case PA_VK_KINDS: {
    int a = pa_vec_kinds_of(f), b = pa_vec_kinds_of(g); out[0] = 0;
    for (int i = 0; i < 4; i++) if (a & b & (1 << i)) { size_t l = strlen(out); snprintf(out + l, PA_VEC_VALUE - l, "%sM%d", l ? "," : "", i); }
    return (b & ~a) != 0; }
  default: return 1;
  }
}
int pa_vec_read_given(const char *path, const char *uuid, pa_vec_record *r, void (*say)(const char *line)) {
  FILE *f = fopen(path, "r"); if (!f) return -1;
  char *line = NULL; size_t cap = 0; int first = 1, format = 0, whole = 0, read = 0, before = r->ngiven; char b[320];
  while (getline(&line, &cap, f) >= 0) {
    char *l = trim(line); read = 1;
    if (first) { format = !strcmp(l, "pa68 device record 1"); first = 0; continue; }
    char *eq = strchr(l, '='), *br = strrchr(l, '['); if (!eq || !br || br < eq || l[strlen(l) - 1] != ']') continue;   /* (a line that is cut has no state) */
    *eq = 0; *br = 0; char *key = trim(l), *v = trim(eq + 1); int k = pa_vec_key_index(key);
    if (!strcmp(key, "state.measured_with")) whole = 1;   /* (written last) */
    if (!strcmp(key, "uuid") && uuid && strcmp(v, uuid) != 0) {
      r->ngiven = before; if (say) say("the file is another device's: nothing that is given there is taken over"); whole = format = 1; break;
    }
    if (strcmp(br + 1, "given]") != 0) continue;
    if (k < 0) { snprintf(b, sizeof b, "%.60s = %.60s, given by hand, is passed over: this version knows no such key", key, v); if (say) say(b); }
    else if (!pa_vec_giveable(k)) { snprintf(b, sizeof b, "%.60s = %.60s, given by hand, is passed over: that is found, and never given", key, v); if (say) say(b); }
    else if (held_key(k) && !pa_vec_give(r, k, v)) { snprintf(b, sizeof b, "%.60s = %.60s, given by hand, is passed over: it is no value of that key", key, v); if (say) say(b); }
  }
  int bad = ferror(f); free(line); fclose(f);
  return bad || !read ? -1 : format && whole;
}
/* in words, what stands against a value given for key k (the report of a run, and pa68devices --set) */
const char *pa_vec_found_text(const pa_vec_record *r, int k, char *out, size_t cap) {
  if (r->state[k] == PA_VF_ABSENT) snprintf(out, cap, "nothing found it");
  else snprintf(out, cap, "the %s %s", r->state[k] == PA_VF_ASKED ? "driver says" : "verification found", r->value[k]);
  return out;
}
/* reads a record file.  `in_sim`: a value without a state is asked (the device's announcement), and sim.lie keys are
   taken; otherwise such a value is not taken.  Yields the number of [device] sections read (at most max), or -1 where
   the file is no record of this format; *unknown counts the keys skipped */
int pa_vec_read_records(const char *path, pa_vec_record *out, int max, pa_vec_record *host, int in_sim, int *unknown) {
  FILE *f = fopen(path, "r");
  if (!f) return -1;
  char *line = NULL; size_t cap = 0;   /* a line is read whole, however long (review of X172c, F7: one of 512 bytes was split in two) */
  if (getline(&line, &cap, f) < 0 || strcmp(trim(line), "pa68 device record 1") != 0) { free(line); fclose(f); return -1; }
  int n = 0; pa_vec_record *r = NULL; int skipped = 0;
  if (host) memset(host, 0, sizeof *host);
  while (getline(&line, &cap, f) >= 0) {
    char *l = trim(line);
    if (*l == '#' || *l == 0) continue;
    if (strcmp(l, "[device]") == 0) {
      if (n < max) { r = &out[n++]; memset(r, 0, sizeof *r); } else r = NULL;
      continue;
    }
    if (strcmp(l, "[host]") == 0) { r = host; continue; }
    if (*l == '[') { r = NULL; continue; }
    if (!r) continue;
    char *eq = strchr(l, '='); if (!eq) { skipped++; continue; }
    *eq = 0; char *key = trim(l), *v = trim(eq + 1);
    if (!strcmp(key, "refused") && r != host) { snprintf(r->refused, sizeof r->refused, "%s", v); continue; }
    int st = in_sim ? PA_VF_ASKED : -1;
    char *br = strrchr(v, '[');
    if (br && v[strlen(v) - 1] == ']') {
      v[strlen(v) - 1] = 0; char *sname = trim(br + 1); *br = 0; v = trim(v); st = -1;
      for (int s = 0; s < 5; s++) if (strcmp(sname, pa_vec_states[s]) == 0) st = s;
    }
    if (st < 0) { skipped++; continue; }   /* no known state: not taken */
    if (strncmp(key, "sim.lie.", 8) == 0 && in_sim && r != host) {
      int k = pa_vec_key_index(key + 8); char c[PA_VEC_VALUE];
      if (k < 0 || r->nlies == PA_VEC_LIES || !pa_vec_canonical(k, v, c, sizeof c)) { skipped++; continue; }
      r->lie_key[r->nlies] = (int16_t)k; strcpy(r->lie_value[r->nlies++], c);
      continue;
    }
    int k = pa_vec_key_index(key);
    if (k < 0 || (strncmp(key, "sim.", 4) == 0 && !in_sim) || !(st == PA_VF_GIVEN && r != host ? pa_vec_give(r, k, v) : pa_vec_set(r, k, v, st))) { skipped++; continue; }
  }
  free(line); fclose(f);
  if (unknown) *unknown = skipped;
  return n;
}
/* the canonical form of one record: its known keys in the table's order, each with its state, a value given behind what was found; the lies last */
void pa_vec_write_record(FILE *f, const pa_vec_record *r, const char *section) {
  fprintf(f, "%s\n", section);
  for (int k = 0; k < pa_vec_nkeys; k++) {
    const char *g = pa_vec_given(r, k);
    if (r->state[k] != PA_VF_ABSENT) fprintf(f, "%s = %s [%s]\n", pa_vec_keys[k].name, r->value[k], pa_vec_states[r->state[k]]);
    if (g) fprintf(f, "%s = %s [given]\n", pa_vec_keys[k].name, g);
  }
  if (r->refused[0]) fprintf(f, "refused = %s\n", r->refused);
  for (int i = 0; i < r->nlies; i++) fprintf(f, "sim.lie.%s = %s\n", pa_vec_keys[r->lie_key[i]].name, r->lie_value[i]);
}
int pa_vec_has(const pa_vec_record *r, int k) { return k >= 0 && r->state[k] != PA_VF_ABSENT; }
int64_t pa_vec_get_size(const pa_vec_record *r, const char *key, int64_t otherwise) {
  int k = pa_vec_key_index(key); return pa_vec_has(r, k) ? pa_vec_size_of(r->value[k]) : otherwise;
}
double pa_vec_get_number(const pa_vec_record *r, const char *key, double otherwise) {
  int k = pa_vec_key_index(key); return pa_vec_has(r, k) ? strtod(r->value[k], NULL) : otherwise;
}
int pa_vec_get_bool(const pa_vec_record *r, const char *key, int otherwise) {
  int k = pa_vec_key_index(key); return pa_vec_has(r, k) ? strcmp(r->value[k], "yes") == 0 : otherwise;
}
const char *pa_vec_get_text(const pa_vec_record *r, const char *key, const char *otherwise) {
  int k = pa_vec_key_index(key); return pa_vec_has(r, k) ? r->value[k] : otherwise;
}
int pa_vec_get_state(const pa_vec_record *r, const char *key) { int k = pa_vec_key_index(key); return k < 0 ? PA_VF_ABSENT : r->state[k]; }
int pa_vec_kinds_of(const char *v) {   /* M0..M3 as bits */
  int m = 0; for (const char *p = v; *p; p++) if (p[0] == 'M' && p[1] >= '0' && p[1] <= '3') m |= 1 << (p[1] - '0');
  return m;
}

/* LIST and AMOUNT (spec/vec.md 6.1, 6.4): the rule of an item and of a list is rt/c/pa68veclist.h's */
int pa_vec_parse_list(const char *list, pa_vec_item *items, int max) { return pa_veclist_parse(list, items, max); }
int64_t pa_vec_amount_bytes(const char *a, int64_t free_bytes, int64_t total) {   /* -1: not an amount */
  if (!strcmp(a, "default")) {
    int64_t keep = free_bytes / 10 > ((int64_t)1 << 30) ? free_bytes / 10 : ((int64_t)1 << 30);
    return free_bytes > keep ? free_bytes - keep : 0;
  }
  size_t n = strlen(a);
  if (n > 1 && a[n - 1] == '%') {
    const char *end; double x = number_of(a, &end);
    if (x < 0 || end != a + n - 1) return -1;
    /* at most 100, judged on the digits (F5: a sum of doubles took 99.99999999999999999 for more than 100 and
       100.0000000000000001 for 100): the whole part below 100, or 100 and no digit behind the point but zeros */
    const char *q = a; while (*q == '0') q++;
    size_t whole = 0; while (q[whole] >= '0' && q[whole] <= '9') whole++;
    int over = whole > 3 || (whole == 3 && strncmp(q, "100", 3) > 0);
    if (!over && whole == 3) for (const char *f = q + 3; *f && *f != '%'; f++) if (*f >= '1' && *f <= '9') over = 1;
    if (over) return -1;
    return x >= 100 ? free_bytes : (int64_t)(x / 100.0 * (double)free_bytes);
  }
  int64_t v = pa_vec_size_of(a);
  if (v < 0) return -1;
  return v > total ? total : v;
}
/* AMOUNT (6.4): items separated by commas, each an amount (a size, a share N%, default) or WORD[:SEL...]=AMOUNT; the item
   without a selector applies to every device no other item selects.  Yields the number of items, or -1 */
int pa_vec_parse_amounts(const char *text, pa_vec_item *items, int max) {
  int n = 0; const char *p = text;
  if (!text || !*text || strlen(text) > PA_VEC_AMOUNT_BYTES) return -1;
  for (;;) {
    const char *e = strchr(p, ','); size_t len = e ? (size_t)(e - p) : strlen(p);
    char w[256]; if (len == 0 || len >= sizeof w) return -1;
    memcpy(w, p, len); w[len] = 0;
    pa_vec_item it; memset(&it, 0, sizeof it);
    char *eq = strchr(w, '='), *amount = w;
    if (eq) { *eq = 0; amount = eq + 1; if (!pa_veclist_item(w, strlen(w), &it, 0)) return -1; }
    if (strlen(amount) >= sizeof it.amount || pa_vec_amount_bytes(amount, (int64_t)1 << 40, (int64_t)1 << 40) < 0) return -1;
    strcpy(it.amount, amount);
    if (n == max || n == PA_VEC_ITEMS) return -1;
    items[n++] = it;
    if (!e) break;
    p = e + 1;
  }
  return n;
}
static int is_hex_prefix(const char *s) {
  int n = 0; for (; *s; s++) { if (*s == '-') continue; if (!isxdigit((unsigned char)*s)) return 0; n++; }
  return n >= 8;
}
static int all_digits(const char *s) { if (!*s) return 0; for (; *s; s++) if (!isdigit((unsigned char)*s)) return 0; return 1; }
/* whether the selectors of an item hold for a device (copies selects no device) */
int pa_vec_selects(const pa_vec_item *it, const pa_vec_device *d) {
  if (strcmp(it->word, d->library) != 0) return 0;
  for (int i = 0; i < it->nsels; i++) {
    const char *s = it->sel[i];
    if (!strcmp(s, "copies")) continue;
    if (all_digits(s)) { if (atoi(s) != d->ordinal) return 0; continue; }
    if (!strcmp(s, "gpu") || !strcmp(s, "cpu") || !strcmp(s, "accelerator")) { if (strcmp(pa_vec_get_text(&d->rec, "kind", ""), s) != 0) return 0; continue; }
    if (is_hex_prefix(s)) {
      const char *u = pa_vec_get_text(&d->rec, "uuid", ""); size_t k = 0;
      for (const char *q = s; *q; q++) { if (*q == '-') continue; if (!u[k] || tolower((unsigned char)*q) != u[k]) return 0; k++; }
      continue;
    }
    if (strcasecmp(pa_vec_get_text(&d->rec, "name", ""), s) != 0) return 0;
  }
  return 1;
}
