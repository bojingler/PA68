/* pa68vec.c - the layer of devices (plan/x172_design.md; spec/vec.md 6.4c, 6).
   X172b: the allocation of a vector generator, with the record of its site.  X172c: attaching, the devices' facts,
   budgets, placement, the report.  No work is offered yet (X172d).

   Linked only into a program with vector generators (the header of a table of sites names pa_vec_layer, which is here)
   and into the compiled session (which links the runtime whole): a program that writes no VEC attaches nothing whatever
   PA68_VEC says.  When the program starts (a constructor of this object) the layer reads PA68_VEC, or the executable's
   recorded default (pa_vec_default, weak), and PA68_VEC_TUNE; for anything but none it starts the attach thread
   (256 KiB of stack), which parses the list, asks each backend for its devices, finds each device's facts (its facts'
   file, or a verification by `pa68devices --measure` in a child process with a time limit), and publishes the devices
   through one atomic pointer, raising pa_vec_on.  The attach thread touches neither the collector nor the pool.  The
   first allocation of a vector generator that sees pa_vec_on *adopts* the devices: their budgets (PA68_VEC_MEMORY, or
   the executable's pa_vec_memory_default, or `default`), and for each device whose shared memory is verified a domain
   of the collector (pa68_gc_domain_new, its entries the backend's).  Until then VEC is HEAP.  PA68_VEC_TUNE=attach=wait
   attaches before the program runs (every test that asserts a path uses it).

   Placement in V4 (5.5): natively a plain block goes to the shared domain of the first device that has one, where its
   bytes are at least min_shared (the record's, or PA68_VEC_TUNE=min_shared=); else to domain 1 (VEC storage on the
   host); a refusal of the shared domain sends it to domain 1.  Through C (a program that does not collect) a block goes
   to domain 1.  Each block is counted per site and domain; PA68_VEC_VERBOSE=1 reports the counts at the end, with what
   was attached, where its facts came from and why a device was set aside, and the backends' own counts.

   The list of what a collection frees in a shared domain is taken at the end of every collection
   (pa_x_vec_after_collection, which the native collection calls weakly, with the world stopped) and handed to the
   backend's discard; so the collector's mark for entries not taken by the next collection never comes in a program.
   A fault in shared memory is asked of the backends first by the runtime's fault handler (pa_x_vec_fault, weakly from
   pa68par.c): a granule that lies on a device is brought home and the instruction runs again. */
#define _GNU_SOURCE
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <spawn.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <math.h>
#include "pa68rt.h"
#include "pa68vec.h"
#include "pa68vec_learn.h"
_Static_assert(sizeof(pa_vecsite) == 128, "the record of a site is the 128 bytes the emitters write");
_Static_assert(offsetof(pa_vecsite, bounds) == 40 && offsetof(pa_vecsite, consumer) == 120, "the record's fields stand where the emitters write them");
_Static_assert(sizeof(pa_vecuse) == 32 && offsetof(pa_vecuse, node) == 24, "a consumer's record is the 32 bytes the emitters write (X177a)");
_Static_assert(sizeof(pa_vecprofile) == 32, "a body's profile is the 32 bytes the emitters write (V7a)");
_Static_assert(sizeof(pa_vecfield) == 16 && sizeof(pa_vecbody) == 88 && offsetof(pa_vecbody, field) == 64 && offsetof(pa_vecbody, layer) == 80,
               "an entry of a body is the 88 bytes the native emitter writes (V7b)");
/* (X177a) a table of a format the layer knows: 1 (X172b), 2 (VECSITES) or 3 (V7a: 2 and the bodies' verdicts, read as 2 in
   this release); any other is no data (concept 4.8) */
static int site_known(const pa_vecsite *s) { return s && s->format >= 1 && s->format <= PA_VECSITE_FORMAT; }
/* the layer's name: the header of every table of sites points at it (its desc), so that a program with vector generators
   links this object and a program without links none of it */
const char pa_vec_layer[] = "the layer of devices";
#ifndef PA68_VERSION
#define PA68_VERSION "unknown"
#endif
extern char **environ;

#define VEC_DEVICES 8
#define VEC_SITES 1024
extern void pa_x_thread_known(void) __attribute__((weak));   /* (X267: rt/c/pa68par.c) the thread is the runtime's, not a library's */
extern const char pa_vec_default[] __attribute__((weak));          /* pa68c --vec=LIST: the executable's default */
extern const char pa_vec_memory_default[] __attribute__((weak));   /* pa68c --vec-memory=AMOUNT */

static pa_vec_device devices[VEC_DEVICES];
static const pa_vec_backend *backend_of[VEC_DEVICES];
static int ndevices;
static _Atomic(pa_vec_device *) published;      /* the devices, once the attach thread has done */
static pthread_t attach_thread; static int attach_started;
static int verbose, wait_attach, sites_off; static int64_t tune_min_shared = -1; static double probe_limit = 20.0;
static int fork_held;        /* (X289: a test aid) PA68_VEC_TUNE=fork_held=yes: the child of a fork finds the layer's locks taken */
static long place_wait_us;   /* (X226) PA68_VEC_TUNE=place_wait=MICROSECONDS: a test aid, the wait in pa_x_vec_d between the choice of
                                the placing device and the allocation in its domain (the window a loss on another thread comes in) */
static int64_t tune_room = -1;   /* (V11: a test aid) PA68_VEC_TUNE=verify_room=BYTES: there is no storage for a longer row of a loop's second look */
static int64_t tune_piece;   /* (X177d) PA68_VEC_TUNE=piece=BYTES: a piece's working set (0: an eighth of the budget, at least what one needs) */
static int loops_mode;   /* (V9b) PA68_VEC_TUNE=loops=model|whole|divided: 0 the model, 1 a loop goes to one device, 2 every loop is divided among all devices that take it by copies */
static int split_mode; static double split_share = 0.5;   /* (X177f) PA68_VEC_TUNE=split=model|never|SHARE: 0 the model, 1 never, 2 the share SHARE (0 < SHARE < 1) wherever a computation may be divided */
static _Atomic long cut_offers, cut_pieces, cut_beside;   /* (X177d) computations cut into pieces, their pieces, those launched beside the one before */
static int verbose_level, sites_scramble; static int64_t tune_return = (int64_t)1 << 20;   /* (X177c) PA68_VEC_VERBOSE=2: the scheduler's log; PA68_VEC_SITES=scramble; PA68_VEC_TUNE=return= */
static char list_text[4096]; static size_t list_too_long;   /* (F5) a list the layer cannot hold is refused, never cut */
static char notes[24][320]; static int nnotes, nnotes_out;  /* what the layer has to say (the report), and how many of these it left out */

/* (X172d) the offer's settings, the host's rates, and what the layer holds during a computation (a root of the collector,
   a row of four words for each thread that offers) */
static int offload;                                   /* 0 model, 1 always, 2 never */
static int plan_driver;                               /* (X177b) PA68_VEC_TUNE=plan=driver: a computation is launched whole, also beyond the
                                                         budget, and its moves are left to the device (the driver alone: the baseline of
                                                         the scheduler's cost checks) */
static double margin = 1.5, launch_limit = 10.0;
static double build_start(int i);   /* (V8h3) below */
static int sim_clock = 0;   /* (V8h: a test aid) clock=sim: a loop's turns take what the simulated device's record says, not what a clock does */
static pa_vec_record host_rates; static int have_host;
static char host_from[400];                           /* (X176c) where the host's rates came from, for the report */
#include <sys/stat.h>
static int regular_file(const char *p) { struct stat st; return stat(p, &st) == 0 && S_ISREG(st.st_mode); }   /* (X176c, C6) */
#define VEC_SLOTS 1024
static void *held_refs[VEC_SLOTS][4];
typedef struct kept_launch kept_launch;
static kept_launch *kept_on[VEC_DEVICES];    /* the launches that somebody stopped waiting for (below), a chain of the collector's blocks a device, the oldest first: a root */

/* the adoption */
static pthread_mutex_t adopt_mu = PTHREAD_MUTEX_INITIALIZER;
static _Atomic int adopted;
static int32_t shared_domain[VEC_DEVICES];      /* the collector's domain of each device's shared memory, 0 none */
static int placing = -1;                        /* the device whose shared domain takes blocks, -1 none */
static char budget_from[VEC_DEVICES][96];

/* the counts per site and domain (the report) */
typedef struct { const pa_vecsite *site; int64_t blocks[3], bytes[3]; } site_count;   /* [0] domain 1, [1] shared, [2] refused by the shared domain */
static site_count counts[VEC_SITES]; static int ncounts; static pthread_mutex_t counts_mu = PTHREAD_MUTEX_INITIALIZER;
static int64_t other_blocks[3], other_bytes[3];

static void note(const char *fmt, const char *a, const char *b) {
  if (nnotes < 24) { snprintf(notes[nnotes], sizeof notes[0], fmt, a, b ? b : ""); nnotes++; } else nnotes_out++;
}

static int has_sel(const pa_vec_item *it, const char *s) { for (int i = 0; i < it->nsels; i++) if (!strcmp(it->sel[i], s)) return 1; return 0; }

/* ---- the facts (6.3): the device's facts' file, or a verification by pa68devices in a child with a time limit ---- */
static int facts_path(const pa_vec_device *d, char *out, size_t cap) {
  const char *u = pa_vec_get_text(&d->rec, "uuid", NULL);
  if (!u) return 0;
  const char *x = getenv("XDG_CACHE_HOME"), *h = getenv("HOME");
  char id[96]; snprintf(id, sizeof id, "%s%s%s", u, strcmp(d->library, "sim") ? "-" : "", strcmp(d->library, "sim") ? d->library : "");   /* (X176b) */
  if (x && *x) snprintf(out, cap, "%s/pa68/devices/%s.record", x, id);
  else if (h && *h) snprintf(out, cap, "%s/.cache/pa68/devices/%s.record", h, id);
  else return 0;
  return 1;
}
static int cache_off(void) { const char *c = getenv("PA68_VEC_CACHE"); return c && !strcmp(c, "off"); }
/* the facts of another driver, backend or PA/68 are not taken (6.3); the parser has refused another format */
static int same_versions(const pa_vec_record *f, const pa_vec_device *d) {
  const char *keys[2] = { "driver.version", "backend.version" };
  for (int i = 0; i < 2; i++) if (strcmp(pa_vec_get_text(f, keys[i], "-"), pa_vec_get_text(&d->rec, keys[i], "+")) != 0) return 0;
  return strcmp(pa_vec_get_text(f, "pa68.version", "-"), PA68_VERSION) == 0;
}
static void take_facts(pa_vec_device *d, const pa_vec_record *f) {   /* what was verified, measured or given goes over what was asked */
  for (int k = 0; k < pa_vec_nkeys; k++) if (f->state[k] >= PA_VF_VERIFIED) { strcpy(d->rec.value[k], f->value[k]); d->rec.state[k] = f->state[k]; }
  for (int i = 0; i < f->ngiven; i++) pa_vec_give(&d->rec, f->given_key[i], f->given_value[i]);
  strcpy(d->rec.refused, f->refused);
}
/* what counts of the capabilities and of the sizes of memory, once a device: found, less what a person took away.  The report names every value
   given that takes away, or would add, which it does not, and says of each whether it was carried over from a file that was refused */
static void take_away(pa_vec_device *d) {
  for (int i = 0; i < d->rec.ngiven; i++) {
    int k = d->rec.given_key[i], known = d->rec.state[k] != PA_VF_ABSENT; char v[PA_VEC_VALUE], what[200], found[100];
    snprintf(what, sizeof what, "%s %d: %s = %s is given%s", d->library, d->ordinal, pa_vec_keys[k].name, d->rec.given_value[i], d->carried >> i & 1 ? ", carried over from the refused facts," : "");
    (void)pa_vec_found_text(&d->rec, k, found, sizeof found);
    if (pa_vec_least(&d->rec, k, v)) note("%s and not used: %s, and a value given by hand only takes away", what, found);
    else if (known && strcmp(v, d->rec.value[k]) != 0) {
      char back[260]; snprintf(back, sizeof back, "%s; to take it back: pa68devices --set %.40s %s=%s", found, pa_vec_get_text(&d->rec, "uuid", "UUID"), pa_vec_keys[k].name, d->rec.value[k]);
      note("%s and counts: %s", what, back);
    } else if (d->carried >> i & 1) note("%s and changes nothing: %s", what, found);
    strcpy(d->rec.value[k], v);
  }
}
static const char *tool_path(char *buf, size_t cap) {   /* PA68_DEVICES, else pa68devices on the PATH */
  const char *t = getenv("PA68_DEVICES");
  if (t && *t) return access(t, X_OK) == 0 ? t : NULL;
  const char *path = getenv("PATH");
  while (path && *path) {
    const char *e = strchr(path, ':'); size_t n = e ? (size_t)(e - path) : strlen(path);
    if (n > 0 && n + 13 < cap) { memcpy(buf, path, n); strcpy(buf + n, "/pa68devices"); if (access(buf, X_OK) == 0) return buf; }
    path = e ? e + 1 : NULL;
  }
  return NULL;
}
static double now_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
/* the verification child (review of X172c, F1 to F3).  It never outlives the program by any way out: it is started under
   probe_mu, which at_end takes to end it (so a spawn cannot slip in behind the program's end, and a pid already reaped is
   never killed: the reaping and the clearing of `probing` are under the same lock); it asks the system to end it when the
   thread that started it ends (PR_SET_PDEATHSIG in pa68devices, which also checks that this process is still its parent:
   PA68_VEC_PARENT), so a program that ends through _exit (status 71, F-resource-exhaustion) takes it along; and it ends
   itself at its --limit (an alarm).  Here nothing waits beyond probe_limit: not for the pipe, not for the child's end
   once the pipe has ended (a child stuck at its exit is killed and the device set aside). */
static pthread_mutex_t probe_mu = PTHREAD_MUTEX_INITIALIZER;
static pid_t probing;              /* (under probe_mu) the child that verifies a device now, 0 none */
static int ending;                 /* (under probe_mu) the program has ended: no child is started any more */
static int reaped(pid_t pid, int *st) {   /* the child's end, without waiting; 1 when it has ended and is reaped */
  pthread_mutex_lock(&probe_mu);
  pid_t r = waitpid(pid, st, WNOHANG);
  if (r == pid || (r < 0 && errno == ECHILD)) probing = 0;
  pthread_mutex_unlock(&probe_mu);
  return r == pid || (r < 0 && errno == ECHILD);
}
static int poll_ms(double left) { return left <= 0 ? 0 : left > 1.0 ? 1000 : (int)(left * 1000) + 1; }   /* (no int that wraps: F minor) */
/* runs `pa68devices --measure ITEM --uuid UUID` and reads the record it writes; 1 taken, 0 failed, -1 ended at the limit */
static int measure(pa_vec_device *d, const char *tool, pa_vec_record *got, char *why, size_t cap) {
  int pfd[2]; if (pipe2(pfd, O_CLOEXEC) != 0) { snprintf(why, cap, "no pipe for its verification"); return 0; }
  posix_spawn_file_actions_t fa; posix_spawn_file_actions_init(&fa);
  posix_spawn_file_actions_addopen(&fa, 0, "/dev/null", O_RDONLY, 0);
  posix_spawn_file_actions_adddup2(&fa, pfd[1], 1);
  if (!verbose) posix_spawn_file_actions_addopen(&fa, 2, "/dev/null", O_WRONLY, 0);
  char limit[32]; snprintf(limit, sizeof limit, "%g", probe_limit + 2);   /* (the child's own end, behind this side's: a backstop where this program has gone) */
  char *dargv[] = { (char *)tool, "--measure", d ? d->item : (char *)"", "--uuid", d ? d->rec.value[pa_vec_key_index("uuid")] : (char *)"", "--limit", limit, NULL };
  char *hargv[] = { (char *)tool, "--measure", (char *)"host", "--limit", limit, NULL };   /* (X176c) d NULL: the host */
  char **argv = d ? dargv : hargv;
  /* its environment: this process's, and PA68_VEC_PARENT naming this process */
  size_t ne = 0; while (environ[ne]) ne++;
  char **env = malloc((ne + 2) * sizeof *env); char parent[48];
  if (!env) { close(pfd[0]); close(pfd[1]); posix_spawn_file_actions_destroy(&fa); snprintf(why, cap, "no storage for its verification"); return 0; }
  size_t k = 0; for (size_t i = 0; i < ne; i++) if (strncmp(environ[i], "PA68_VEC_PARENT=", 16) != 0) env[k++] = environ[i];
  snprintf(parent, sizeof parent, "PA68_VEC_PARENT=%d", (int)getpid()); env[k++] = parent; env[k] = NULL;
  pid_t pid = 0; int r = -1;
  pthread_mutex_lock(&probe_mu);
  if (!ending) { r = posix_spawn(&pid, tool, &fa, NULL, argv, env); if (r == 0 && d) probing = pid; }   /* (X176c, C5: the host's goes on) */
  int was_ending = ending;
  pthread_mutex_unlock(&probe_mu);
  free(env); posix_spawn_file_actions_destroy(&fa); close(pfd[1]);
  if (was_ending) { close(pfd[0]); snprintf(why, cap, "the program ended before its verification"); return 0; }
  if (r != 0) { close(pfd[0]); snprintf(why, cap, "%s could not be started", tool); return 0; }
  char *text = NULL; size_t len = 0, room = 0; double end = now_s() + probe_limit; int over = 0, st = 0;
  for (;;) {
    double left = end - now_s();
    if (left <= 0) { over = 1; break; }
    struct pollfd p = { pfd[0], POLLIN, 0 };
    int q = poll(&p, 1, poll_ms(left));
    if (q < 0 && errno == EINTR) continue;
    if (q <= 0) continue;
    if (len + 4096 > room) { room = room ? 2 * room : 16384; char *t = realloc(text, room); if (!t) break; text = t; }
    ssize_t m = read(pfd[0], text + len, room - len - 1);
    if (m < 0 && errno == EINTR) continue;
    if (m <= 0) break;
    len += (size_t)m;
  }
  close(pfd[0]);
  /* the pipe has ended (or the limit is reached): the child's end, waited for until the limit only */
  int done = 0;
  while (!over && !(done = reaped(pid, &st))) {
    if (now_s() >= end) { over = 1; break; }
    struct timespec ts = { 0, 2000000 }; nanosleep(&ts, NULL);
  }
  if (over) {   /* (P2: a process stuck in a driver cannot be ended; it is not waited for beyond a moment) */
    pthread_mutex_lock(&probe_mu); if (probing == pid) kill(pid, SIGKILL); pthread_mutex_unlock(&probe_mu);
    for (int i = 0; i < 100 && !reaped(pid, &st); i++) { struct timespec ts = { 0, 1000000 }; nanosleep(&ts, NULL); }
    free(text);
    snprintf(why, cap, "its verification did not end within %g s", probe_limit); return -1;
  }
  pthread_mutex_lock(&probe_mu); int killed_at_end = ending; pthread_mutex_unlock(&probe_mu);
  if (killed_at_end && WIFSIGNALED(st)) { free(text); snprintf(why, cap, "its verification was ended with the program"); return 0; }
  if (!text) { snprintf(why, cap, "its verification wrote nothing (status %d)", WIFEXITED(st) ? WEXITSTATUS(st) : -1); return 0; }
  text[len] = 0;
  /* the record comes as a record file of one device: through a file, read by the one parser */
  const char *td = getenv("TMPDIR"); char path[512];
  snprintf(path, sizeof path, "%s/pa68vecXXXXXX", td && *td ? td : "/tmp");
  int fd = mkstemp(path), ok = 0;
  if (fd >= 0) {
    ok = write(fd, text, len) == (ssize_t)len; close(fd);
    pa_vec_record recs[1]; int n = ok ? pa_vec_read_records(path, recs, 1, d ? NULL : got, 0, NULL) : -1;
    unlink(path);
    ok = d ? n == 1 : n == 0 && pa_vec_has(got, pa_vec_key_index("rate.tree_at"));   /* (the host's record is a [host] section) */
    if (ok && d) *got = recs[0];
  }
  free(text);
  if (!ok) { snprintf(why, cap, "its verification wrote no record (status %d)", WIFEXITED(st) ? WEXITSTATUS(st) : -1); return 0; }
  if (!(WIFEXITED(st) && WEXITSTATUS(st) == 0)) {
    snprintf(why, cap, "its verification failed (%s)", pa_vec_get_text(got, "state.verification", "no reason given")); return 0;
  }
  return 1;
}
static const pa_vec_device *said_of;
static void said(const char *line) { char what[60]; snprintf(what, sizeof what, "%s %d", said_of->library, said_of->ordinal); note("%s: %s", what, line); }
/* a facts' file that is not taken: what a person took away from the device there goes on counting (pa68devices, which measures it now, writes the same into the new file) */
static void refuse_facts(pa_vec_device *d, const char *path, const char *why, int readable) {
  said_of = d; int before = d->rec.ngiven, whole = readable ? pa_vec_read_given(path, pa_vec_get_text(&d->rec, "uuid", NULL), &d->rec, said) : -1;
  for (int i = before; i < d->rec.ngiven; i++) d->carried |= (uint32_t)1 << i;
  snprintf(d->facts, sizeof d->facts, "%s refused (%s%s); ", path, why, whole > 0 || !readable ? "" : d->carried ? "; what else was given there by hand is lost" : "; what was given there by hand is lost");
}
/* (X301) a driver that did not take a text of the verification's has no loop of a program (runner_of): the record says `none', and beside it which text and what the driver said */
static const char *const code_keys[2] = { "code.ptx", "code.opencl_c" };
static int no_code(const pa_vec_device *d, const char *key) { return strcmp(pa_vec_get_text(&d->rec, key, ""), "none") == 0; }
static void told_code(const pa_vec_device *d) {
  for (int i = 0; i < 2; i++) if (no_code(d, code_keys[i])) {
    char who[60]; snprintf(who, sizeof who, "%s %d", d->library, d->ordinal);
    note("%s: no loop is given to it: its driver does not take the text of %s", who, d->rec.refused[0] ? d->rec.refused : "a loop that the verification runs");
  }
}
static void find_facts(pa_vec_device *d) {
  char path[600]; int have_path = facts_path(d, path, sizeof path);
  if (have_path && !cache_off() && access(path, F_OK) == 0 && !regular_file(path)) refuse_facts(d, path, "no regular file", 0);
  else if (have_path && !cache_off() && access(path, F_OK) == 0) {
    pa_vec_record f[1]; int n = pa_vec_read_records(path, f, 1, NULL, 0, NULL), whole = n == 1 && pa_vec_has(&f[0], pa_vec_key_index("state.measured_with"));
    if (whole && same_versions(&f[0], d)) {
      pa_vec_record none; memset(&none, 0, sizeof none); said_of = d; (void)pa_vec_read_given(path, NULL, &none, said);   /* (what is passed over is told; the reader before has taken the others) */
      take_facts(d, &f[0]); told_code(d); snprintf(d->facts, sizeof d->facts, "from %s", path); return;
    }
    refuse_facts(d, path, whole ? "another version" : n == 1 ? "it is cut off" : "no record of this format", 1);
  }
  char buf[600]; const char *tool = tool_path(buf, sizeof buf);
  size_t l = strlen(d->facts);
  if (!tool) { snprintf(d->facts + l, sizeof d->facts - l, "none (no pa68devices: PA68_DEVICES or the PATH); what needs a verification is not used"); return; }
  pa_vec_record got; char why[200];
  int r = measure(d, tool, &got, why, sizeof why);
  if (r <= 0) { d->set_aside = 1; snprintf(d->why, sizeof d->why, "%s", why); snprintf(d->facts + l, sizeof d->facts - l, "none: %s", why); return; }
  take_facts(d, &got); told_code(d);
  if (cache_off()) snprintf(d->facts + l, sizeof d->facts - l, "verified now, not kept (PA68_VEC_CACHE=off)");
  else if (have_path) snprintf(d->facts + l, sizeof d->facts - l, "verified now, kept in %s", path);
  else snprintf(d->facts + l, sizeof d->facts - l, "verified now, not kept (neither XDG_CACHE_HOME nor HOME)");
}
/* (X176a; the review of X176b, finding 1) what the backend announced at attach, before any facts: the record as the
   backend (or the sim's record file) gave it */
static void announce(pa_vec_device *d) {
  d->unified_announced = pa_vec_get_bool(&d->rec, "memory.unified", 0);
}
/* a capability that the layer may lean on: verified, and not taken away by hand (take_away) */
static int verified(const pa_vec_device *d, const char *key, const char *value) {
  return pa_vec_get_state(&d->rec, key) >= PA_VF_VERIFIED && !strcmp(pa_vec_get_text(&d->rec, key, ""), value);
}
/* what the layer may lean on: a capability verified, a fact of time in any state (it changes time only); the memory kinds and unified
   memory no further than the backend announced them */
static void derive(pa_vec_device *d) {
  take_away(d);
  /* every way to a device goes over a kind of memory (reach, body_way, the parts of a loop, a domain of the collector): where no verification has passed there is none, so the device
     does nothing, also nothing that needs no format */
  int passed = verified(d, "state.verification", "passed"), st = passed ? pa_vec_get_state(&d->rec, "memory.kinds") : PA_VF_ABSENT;
  d->kinds = (st >= PA_VF_VERIFIED ? pa_vec_kinds_of(pa_vec_get_text(&d->rec, "memory.kinds", "")) : 0) & d->kinds_announced;
  d->shared_zero = verified(d, "shared.zero", "yes");
  d->unified = passed && verified(d, "memory.unified", "yes") && d->unified_announced;
  d->memory_total = pa_vec_get_size(&d->rec, "memory.total", 0);
  d->memory_free = pa_vec_get_size(&d->rec, "memory.free", d->memory_total);
  if (d->memory_free > d->memory_total) d->memory_free = d->memory_total;
  d->granule = pa_vec_get_size(&d->rec, "shared.granule", (int64_t)64 << 10);
  d->min_shared = pa_vec_get_size(&d->rec, "shared.min_shared", d->granule);
  d->launch_most = pa_vec_get_number(&d->rec, "limits.launch_time", 0.0);   /* (V9a) */
}

/* (X176c, C2) host.record is taken only where it is a regular file of one [host] section in which every key is one the
   measurement writes, none twice, the four rates measured lists of 1 to 8 numbers in range, the count of threads matching
   them, and it names this processor and this version of PA/68; anything else is measured again */
static const char *const host_keys[] = { "name", "kind", "backend.version", "pa68.version", "limits.compute_units", "state.verification",
                                         "state.measured_with", "rate.binary64_at", "rate.int64_at", "rate.conversion_at", "rate.tree_at",
                                         "rate.help_at", "rate.split_lat", "rate.binary64", "rate.binary32", "rate.int64", "rate.conversion", "rate.device_bw" };   /* (V9a: the last five, one thread's) */
static int us_list(const char *list, double *at, int cap) {   /* (X177f) seconds at 1, 2, 4, ... threads, from microseconds (0 to 10^6); -1 not such a list */
  int k = 0; const char *p = list;
  while (*p) {
    char *e; long v = strtol(p, &e, 10);
    if (e == p || v < 0 || v > 1000000 || k == cap) return -1;
    at[k++] = (double)v * 1e-6; p = e;
    if (*p == ' ') p++; else if (*p) return -1;
  }
  return k;
}
static int rates_of(const char *list, double *at, int cap) {   /* elements a second at 1, 2, 4, ... threads; -1 not a list in range */
  int k = 0; const char *p = list;
  while (*p) {
    char *e; long v = strtol(p, &e, 10);
    if (e == p || v < 1 || v > 10000 || k == cap) return -1;
    at[k++] = (double)v * 1e7; p = e;
    if (*p == ' ') p++; else if (*p) return -1;
  }
  return k;
}
static int host_record_ok(const char *path, const char *brand) {
  if (!regular_file(path)) return 0;
  FILE *f = fopen(path, "r"); if (!f) return 0;
  char line[512]; int ok = 1, sections = 0, seen[sizeof host_keys / sizeof host_keys[0]] = { 0 }, nline = 0, units = 0, lens[5] = { 0 };
  while (ok && fgets(line, sizeof line, f)) {
    size_t l = strlen(line); if (l == 0 || line[l - 1] != '\n') { ok = 0; break; }
    line[--l] = 0; nline++;
    if (nline == 1) { ok = !strcmp(line, "pa68 device record 1"); continue; }
    if (line[0] == '[') { ok = !strcmp(line, "[host]") && ++sections == 1; continue; }
    if (!sections) { ok = 0; break; }
    char *eq = strstr(line, " = "), *st = strrchr(line, '['); if (!eq || !st || st < eq) { ok = 0; break; }
    *eq = 0; char *val = eq + 3; st[-1] = 0;
    size_t k = 0; while (k < sizeof host_keys / sizeof host_keys[0] && strcmp(host_keys[k], line)) k++;
    if (k == sizeof host_keys / sizeof host_keys[0] || seen[k]++) { ok = 0; break; }
    if (!strcmp(line, "name")) ok = !strcmp(val, brand) && !strcmp(st, "[asked]");
    else if (!strcmp(line, "pa68.version")) ok = !strcmp(val, PA68_VERSION) && !strcmp(st, "[verified]");
    else if (!strcmp(line, "limits.compute_units")) { char *e; long u = strtol(val, &e, 10); ok = !*e && u >= 1 && u <= 64 && !strcmp(st, "[measured]"); units = (int)u; }
    else if (k >= 7 && k <= 10) { double at[8]; int n = rates_of(val, at, 8); ok = n >= 1 && !strcmp(st, "[measured]"); lens[k - 7] = n; }
    else if (k == 11) { double at[8]; int n = us_list(val, at, 8); ok = n >= 1 && at[0] == 0 && !strcmp(st, "[measured]"); lens[4] = n; }   /* (X177f) */
    else if (k == 12) { char *e; double s = strtod(val, &e); ok = e != val && !*e && s >= 0 && s < 1 && !strcmp(st, "[measured]"); }
    else if (k >= 13) { char *e; double s = strtod(val, &e); ok = e != val && !*e && s >= 1e6 && s <= 1e13 && !strcmp(st, "[measured]"); }   /* (V9a) */
  }
  fclose(f);
  if (!ok || sections != 1 || !seen[0] || !seen[3] || !seen[4] || !seen[11] || !seen[12]) return 0;
  for (int k = 13; k <= 17; k++) if (!seen[k]) return 0;   /* (V9a: a record of before has them not: measured again) */
  int want = 1; for (int w = 1; w < units; w = w * 2 > units ? units : w * 2) want++;
  for (int i = 0; i < 5; i++) if (lens[i] != want) return 0;
  return 1;
}
/* (X176c, C1) room for the measurement under the memory limit of the program's control group (cgroup v2): the child takes
   48 MB of rows and its own program; where the limit leaves less than 160 MB above what is in use, nothing is started */
static int room_to_measure(void) {
  FILE *f = fopen("/proc/self/cgroup", "r"); if (!f) return 1;
  char line[512], dir[600] = ""; while (fgets(line, sizeof line, f)) if (!strncmp(line, "0::", 3)) { line[strcspn(line, "\n")] = 0; snprintf(dir, sizeof dir, "/sys/fs/cgroup%s", line + 3); }
  fclose(f);
  for (char *end = dir + strlen(dir); dir[0] && end > dir; ) {   /* (the tightest limit of the group and those above it) */
    char p[700], v[64]; double maxv = -1, cur = -1;
    snprintf(p, sizeof p, "%s/memory.max", dir); FILE *m = fopen(p, "r");
    if (m) { if (fgets(v, sizeof v, m) && strncmp(v, "max", 3)) maxv = atof(v); fclose(m); }
    snprintf(p, sizeof p, "%s/memory.current", dir); m = fopen(p, "r");
    if (m) { if (fgets(v, sizeof v, m)) cur = atof(v); fclose(m); }
    if (maxv > 0 && cur >= 0 && maxv - cur < 160e6) return 0;
    end = strrchr(dir, '/'); if (!end || end == dir || !strcmp(dir, "/sys/fs/cgroup")) break; *end = 0;
  }
  return 1;
}
/* (X176c) the host's rates: host.record in the facts' directory where host_record_ok takes it, else measured by
   `pa68devices --measure host` in a child as a device's facts are (which writes it anew) */
#include <cpuid.h>
static void find_host(void) {
  unsigned r[12] = { 0 }, a, b, c, dd; char brand[96];
  if (__get_cpuid(0x80000000u, &a, &b, &c, &dd) && a >= 0x80000004u)
    for (unsigned k = 0; k < 3; k++) __get_cpuid(0x80000002u + k, &r[4 * k], &r[4 * k + 1], &r[4 * k + 2], &r[4 * k + 3]);
  { char s[49]; memcpy(s, r, 48); s[48] = 0; char *p = s; while (*p == ' ') p++; snprintf(brand, sizeof brand, "%s", *p ? p : "a processor");
    size_t l = strlen(brand); while (l > 0 && brand[l - 1] == ' ') brand[--l] = 0; }
  char path[600] = ""; const char *x = getenv("XDG_CACHE_HOME"), *h = getenv("HOME");
  if (x && *x) snprintf(path, sizeof path, "%s/pa68/devices/host.record", x);
  else if (h && *h) snprintf(path, sizeof path, "%s/.cache/pa68/devices/host.record", h);
  if (path[0] && !cache_off() && host_record_ok(path, brand)) {
    pa_vec_record none[1], hr; memset(&hr, 0, sizeof hr);
    if (pa_vec_read_records(path, none, 1, &hr, 0, NULL) == 0) { host_rates = hr; have_host = 1; snprintf(host_from, sizeof host_from, "from %s", path); return; }
  }
  if (!room_to_measure()) { snprintf(host_from, sizeof host_from, "not known (the memory limit leaves no room to measure them)"); return; }
  char buf[600]; const char *tool = tool_path(buf, sizeof buf);
  if (!tool) { snprintf(host_from, sizeof host_from, "not known (no pa68devices to measure them)"); return; }
  pa_vec_record got; memset(&got, 0, sizeof got); char why[200];
  if (measure(NULL, tool, &got, why, sizeof why) > 0) { host_rates = got; have_host = 1; snprintf(host_from, sizeof host_from, "measured now (%s)", brand); }
  else snprintf(host_from, sizeof host_from, "not known (%s)", why);
}

static const pa_vec_backend *backend_named(const char *word) {
  return !strcmp(word, "sim") ? &pa_vec_sim_backend : !strcmp(word, "opencl") ? &pa_vec_opencl_backend
       : !strcmp(word, "cuda") ? &pa_vec_cuda_backend : NULL;   /* (X176a, X176b) */
}
static void body_runners_read(void); static int runs_bodies(int i), body_runner(int i), body_formats(int i);   /* (V7b) below, with the bodies */
extern uint8_t pa_vec_bodies;    /* (V7b) pa68par.c: a device that runs bodies is attached (a loop with an entry then asks the layer) */
static void *attach_main(void *arg) {
  (void)arg; if (pa_x_thread_known) pa_x_thread_known();
  pa_vec_item items[PA_VEC_ITEMS]; int n = pa_vec_parse_list(list_text, items, PA_VEC_ITEMS);
  if (n < 0) { note("the list is not understood: nothing is attached", "", NULL); n = 0; }   /* (the report has named it) */
  for (int i = 0; i < n; i++) {
    pa_vec_item *it = &items[i];
    if (!strcmp(it->word, "verify")) continue;   /* (V11: no device; pa_vec_verify) */
    const pa_vec_backend *be = backend_named(it->word);
    if (!be) { note("%s: not built in this release; nothing of it is loaded", it->word, NULL); continue; }
    pa_vec_device found[VEC_DEVICES]; int nf = 0;
    int r = be->attach(it->file, found, VEC_DEVICES, &nf);
    if (nf > VEC_DEVICES) {
      char many[80]; snprintf(many, sizeof many, "%d devices are there; the first %d are looked at", nf, VEC_DEVICES); nf = VEC_DEVICES;
      note("%s: %s, and the others passed over (a driver's own variable narrows what it shows: CUDA_VISIBLE_DEVICES of NVIDIA's)", it->word, many);
    }
    if (r == PA_VEC_OK && !have_host && it->file[0]) {   /* (X172d) the host's rates: the first record with a [host] section (no host is measured in this release) */
      pa_vec_record recs[4], h; int k = pa_vec_read_records(it->file, recs, 4, &h, 1, NULL);
      for (int q = 0; k >= 0 && q < pa_vec_nkeys; q++) if (h.state[q] != PA_VF_ABSENT) have_host = 1;
      if (have_host) host_rates = h;
    }
    if (r != PA_VEC_OK || nf == 0) {
      const char *why = be->why_none ? be->why_none() : NULL;   /* (X176b) */
      char f[400]; snprintf(f, sizeof f, "%s: no device (%s)", it->file, why ? why : "");
      if (why) note("%s:%s", it->word, f);
      else note("%s:%s: no device (the record cannot be read, or its library does not load)", it->word, it->file);
      continue;
    }
    for (int k = 0; k < nf; k++) {
      pa_vec_device *d = &found[k];
      char item[sizeof d->item]; snprintf(item, sizeof item, "%s%s%s", it->word, it->file[0] ? ":" : "", it->file);
      if (!pa_vec_selects(it, d)) {
        char what[96]; snprintf(what, sizeof what, "%s %d", d->library, d->ordinal);
        note("%s \"%s\": not selected by the list's selectors", what, pa_vec_get_text(&d->rec, "name", "?"));
        if (be->detach) be->detach(d);
        continue;
      }
      int twice = 0, at = ndevices;   /* one device reached twice (its UUID) counts once (C10) */
      for (int j = 0; j < ndevices; j++) if (!strcmp(pa_vec_get_text(&devices[j].rec, "uuid", "-"), pa_vec_get_text(&d->rec, "uuid", "+"))) twice = 1, at = j;
      if (!twice && ndevices == VEC_DEVICES) {
        char what[96]; snprintf(what, sizeof what, "%s %d", d->library, d->ordinal);
        note("%s \"%s\": passed over (a program uses eight devices at the most)", what, pa_vec_get_text(&d->rec, "name", "?"));
        if (be->detach) be->detach(d);
        continue;
      }
      snprintf(d->item, sizeof d->item, "%s", item);
      pa_vec_set(&d->rec, pa_vec_key_index("pa68.version"), PA68_VERSION, PA_VF_ASKED);
      d->copies = has_sel(it, "copies");
      d->kinds_announced = pa_vec_kinds_of(pa_vec_get_text(&d->rec, "memory.kinds", ""));
      announce(d);
      /* (X176b; the review's findings 7, 8) the view that works: where the device was reached already, the new view is
         asked for its facts only where it may be taken (the old one set aside, or the new one CUDA's, which has managed
         memory: C10), and taken only where its facts leave it usable; each library keeps its own facts' file */
      if (twice) {
        pa_vec_device *o = &devices[at];
        int cuda_new = !strcmp(d->library, "cuda") && strcmp(o->library, "cuda") != 0;
        if (o->set_aside || cuda_new) { if (!d->set_aside) find_facts(d); derive(d); }
        if (d->set_aside || (!o->set_aside && !cuda_new)) {
          if (be->detach) be->detach(d);
          note("%s: a device reached twice counts once; the view already attached is kept (\"%s\")", item, pa_vec_get_text(&d->rec, "name", "?"));
          continue;
        }
        if (backend_of[at]->detach) backend_of[at]->detach(o);
        note("%s: a device reached twice counts once; this view is taken (\"%s\")", item, pa_vec_get_text(&d->rec, "name", "?"));
      } else {
        if (!d->set_aside) find_facts(d);
        derive(d);
      }
      pa_vec_device *t = &devices[at];
      *t = *d;
      *(pa_vec_device **)t->backend_device = t;   /* the backend's state names the record that moved */
      backend_of[at] = be; if (at == ndevices) ndevices++;
    }
  }
  /* (X176c) the host's rates where the offers are decided by the model, a device of a real library is attached and no
     record's [host] section gave them */
  /* (V9a: whatever `offload' says where a device's system ends long launches: how long a body's launch takes there is known by the host's rates) */
  if (!have_host) { int real = 0; for (int i = 0; i < ndevices; i++) if (strcmp(devices[i].library, "sim") != 0 && !devices[i].set_aside && (offload == 0 || devices[i].launch_most > 0)) real = 1; if (real) find_host(); }
  atomic_store(&published, devices);
  body_runners_read(); for (int i = 0; i < ndevices; i++) if (!devices[i].set_aside && runs_bodies(i)) { pa_vec_bodies = 1; break; }   /* (V7b: before pa_vec_on) */
  for (int i = 0; i < ndevices; i++) if (!devices[i].set_aside) { pa_vec_on = 1; break; }   /* (the adoption comes with the next vector generator) */
  return NULL;
}

/* (X172d) every granule that lies on a device, home: before a C function is called (pa_x_vec_home, while pa_vec_away is not
   0), so that what the program lends it can be given to the system */
static void bring_home(void) {
  if (!atomic_load(&adopted)) return;
  for (int i = 0; i < ndevices; i++) if (shared_domain[i] && backend_of[i]->home) backend_of[i]->home(&devices[i]);
}
/* the collector's entries for a device's shared memory: the backend's, with the device as the context */
static int forked;   /* (X289: rt/c/pa68vec_fork.h) this process is the child of a fork: no device, and nothing at these places */
static struct { char *at; size_t bytes; } *areas; static int nareas, careas;   /* (X289) the shared memory that the collector has: written under its lock, which a fork has too */
static void *dom_map(void *ctx, size_t bytes) {
  if (nareas == careas) { int k = careas ? 2 * careas : 16; void *w = realloc(areas, (size_t)k * sizeof *areas); if (!w) return NULL; areas = w; careas = k; }
  pa_vec_device *d = ctx; void *p = backend_of[d - devices]->shared_map(d, bytes);
  if (p) { areas[nareas].at = p; areas[nareas++].bytes = bytes; }
  if (p && !plan_driver) pa_sched_arena(d, p, bytes, 1);   /* (X177c) the scheduler's belief of its granules (the collector's lock is held: the scheduler calls nothing of it) */
  return p;
}
static int dom_unmap(void *ctx, void *p, size_t bytes) {
  if (forked) return 0;   /* (the place stays closed) */
  pa_vec_device *d = ctx; int st = backend_of[d - devices]->shared_unmap(d, p, bytes) == PA_VEC_OK ? 0 : -1;
  if (st == 0) for (int k = 0; k < nareas; k++) if (areas[k].at == p) { areas[k] = areas[--nareas]; break; }
  if (st == 0 && !plan_driver) pa_sched_arena(d, p, bytes, 0);
  return st;
}
static void dom_fill(void *ctx, void *p, int byte, size_t n) { if (forked) return; pa_vec_device *d = ctx; backend_of[d - devices]->fill(d, p, byte, n); }
static const pa_gc_domain_ops dom_ops = { dom_map, dom_unmap, dom_fill };

/* (V9a) the device whose shared memory takes VEC storage: of those that do the library's arithmetic on reals exactly (else of all) the one
   that reads its memory fastest, the first of equal ones: what lies there is computed on there, and nowhere else in place */
static int exact_for(const pa_vec_device *d, int kind, int op);
static double rate_of(const pa_vec_record *r, const char *key);
static void body_rates_read(void);
static int best_placing(void) {
  int best = -1, exact = 0; double bw = 0;
  for (int i = 0; i < ndevices; i++) if (!devices[i].set_aside && shared_domain[i]) {
    int e = exact_for(&devices[i], PA_VEC_REAL, 1); double w = rate_of(&devices[i].rec, "rate.device_bw");
    if (best < 0 || e > exact || (e == exact && w > bw)) best = i, exact = e, bw = w;
  }
  return best;
}
static void budgets(void) {
  const char *text = getenv("PA68_VEC_MEMORY"), *whence = "PA68_VEC_MEMORY";
  if (!text && &pa_vec_memory_default && pa_vec_memory_default[0]) { text = pa_vec_memory_default; whence = "--vec-memory"; }
  pa_vec_item items[PA_VEC_ITEMS]; int n = text ? pa_vec_parse_amounts(text, items, PA_VEC_ITEMS) : 0;
  if (n < 0) { note("the amount is not understood: every budget is the default (%s)", text, NULL); n = 0; }
  for (int i = 0; i < ndevices; i++) {
    pa_vec_device *d = &devices[i];
    const char *a = "default"; int which = -1;
    for (int k = 0; k < n; k++) if (items[k].word[0] && pa_vec_selects(&items[k], d)) { a = items[k].amount; which = k; }
    if (which < 0) for (int k = 0; k < n; k++) if (!items[k].word[0]) { a = items[k].amount; which = k; }
    d->budget = pa_vec_amount_bytes(a, d->memory_free, d->memory_total);
    if (d->budget < 0) d->budget = 0;
    snprintf(budget_from[i], sizeof budget_from[i], "%s, from %s", a, which < 0 ? "the default" : whence);
  }
}
/* (V9a) `own` of a device's record: a backend asks for every byte it is to have of its driver, before it has it */
static _Atomic int64_t own_held[VEC_DEVICES];
static int body_caps_of(int i);
extern void pa68_gc_keep_range(const void *p, size_t n);
static int64_t own_round(int64_t n) { return (n + 255) & ~(int64_t)255; }   /* as a pool rounds it */
static int64_t launch_own(int i, int skeleton, int64_t n) { return backend_of[i]->launch_own ? backend_of[i]->launch_own(skeleton, n) : 0; }
static int own_budget(pa_vec_device *d, int64_t bytes) {
  int i = (int)(d - devices);
  if (shared_domain[i] && !plan_driver) return pa_sched_own(d, bytes);
  int64_t h = atomic_load(&own_held[i]);
  do { if (bytes > 0 && h + bytes > d->budget) return 0; } while (!atomic_compare_exchange_weak(&own_held[i], &h, h + bytes));
  return 1;
}
static void adopt(int collecting) {   /* collecting: a native program (the C path collects nothing: no shared domain) */
  pthread_mutex_lock(&adopt_mu);
  if (!atomic_load(&adopted) && atomic_load(&published)) {
    budgets();
    for (int i = 0; i < ndevices; i++) {
      pa_vec_device *d = &devices[i];
      if (d->set_aside) continue;
      if (!collecting) { snprintf(d->why, sizeof d->why, "no shared memory: the program does not collect (compiled through C)"); continue; }
      if (d->unified) { snprintf(d->why, sizeof d->why, "no shared memory: it works on the host's memory (unified)"); continue; }
      if (d->copies) { snprintf(d->why, sizeof d->why, "no shared memory: the list asks for copies"); continue; }
      if (!(d->kinds & PA_VEC_M2)) { snprintf(d->why, sizeof d->why, "no shared memory verified"); continue; }
      if (d->budget <= 0) { snprintf(d->why, sizeof d->why, "no shared memory: its budget is 0"); continue; }
      size_t first = (size_t)(d->budget < ((int64_t)32 << 20) ? d->budget : ((int64_t)32 << 20));
      int32_t dom = pa68_gc_domain_new(&dom_ops, d, first, d->shared_zero, (size_t)d->budget);
      if (dom < 2) { snprintf(d->why, sizeof d->why, "no shared memory: the collector has no domain left"); continue; }
      shared_domain[i] = dom;
      pa_vec_home_hook = bring_home;
    }
    placing = best_placing(); body_rates_read();
    if (collecting) { pa68_gc_root_range(held_refs, sizeof held_refs); pa68_gc_keep_range(kept_on, sizeof kept_on); }   /* (X172d) what the layer holds during a computation and behind one: (V9a) the second is no value of the program's */
    /* (X177c) the scheduler: the devices with a shared domain, their facts read once, the table's mode, the log */
    for (int i = 0; i < ndevices; i++) if (tune_min_shared >= 0) devices[i].min_shared = tune_min_shared;
    { const pa_vec_backend *be[VEC_DEVICES]; for (int i = 0; i < ndevices; i++) be[i] = backend_of[i];
      if (!plan_driver) {
        pa_sched_adopt(ndevices, devices, be, shared_domain, placing, sites_off ? 1 : sites_scramble ? 2 : 0, offload, margin, &host_rates, have_host, verbose_level, tune_return, tune_piece);
        pa_sched_bodies(placing >= 0 ? body_runner(placing) : 0);   /* (V7b) before any site is read; (V7c) what it takes of a body */
        /* (X177f) the host's facts the division reads, for sched-check */
        for (int i = 0; i < ndevices; i++) if (!devices[i].set_aside) {   /* (every device's facts the division reads, by the layer's numbers) */
          const pa_vec_record *r = &devices[i].rec; int si = -1;
          for (int j = 0, k = 0; j < ndevices; j++) if (shared_domain[j]) { if (j == i) si = k; k++; }
          pa_sched_note("devfacts dev=%d sched=%d unified=%d launch=%.17g bw=%.17g b64=%.17g int=%.17g conv=%.17g ml=%.17g move_in=%.17g move_out=%.17g ret=%lld split=%.17g granule=%lld",
                        i, si, devices[i].unified, pa_vec_get_number(r, "rate.launch_lat", -1.0), pa_vec_get_number(r, "rate.device_bw", -1.0), pa_vec_get_number(r, "rate.binary64", -1.0),
                        pa_vec_get_number(r, "rate.int64", -1.0), pa_vec_get_number(r, "rate.conversion", -1.0), pa_vec_get_number(r, "shared.move_lat", 0.0),
                        pa_vec_get_number(r, "shared.move_in_bw", 0.0), pa_vec_get_number(r, "shared.move_out_bw", 0.0), (long long)tune_return,
                        pa_vec_get_number(r, "rate.split_lat", -1.0), (long long)(devices[i].granule > 0 ? devices[i].granule : 65536));
          pa_sched_note("bodyfacts dev=%d sched=%d of=%d exact=%d bw=%.17g copy_in=%.17g copy_out=%.17g budget=%lld most=%.17g offload=%d margin=%.17g takes=%d formats=%d buffers=%d unified=%d own=%lld build=%.17g lat=%.17g r64=%.17g r32=%.17g rint=%.17g rconv=%.17g loops=%d",
                        i, si, ndevices, exact_for(&devices[i], PA_VEC_REAL, 1),
                        rate_of(r, "rate.device_bw"), rate_of(r, "rate.copy_in_bw"), rate_of(r, "rate.copy_out_bw"), (long long)devices[i].budget, devices[i].launch_most, offload, margin,   /* (V9a) */
                        body_runner(i), body_formats(i), (devices[i].kinds & PA_VEC_M0) != 0, devices[i].unified, (long long)launch_own(i, PA_VEC_BODY, 0), build_start(i),
                        rate_of(r, "rate.launch_lat"), rate_of(r, "rate.binary64"), rate_of(r, "rate.binary32"), rate_of(r, "rate.int64"), rate_of(r, "rate.conversion"), loops_mode);
        }
        static const char *const lk[5] = { "rate.binary64_at", "rate.int64_at", "rate.conversion_at", "rate.tree_at", "rate.help_at" };
        char ls[5][PA_VEC_VALUE];   /* (the lists with commas: a field of the log is one word) */
        for (int q = 0; q < 5; q++) { snprintf(ls[q], sizeof ls[q], "%s", pa_vec_get_text(&host_rates, lk[q], "-")); for (char *c = ls[q]; *c; c++) if (*c == ' ') *c = ','; }
        pa_sched_note("hostfacts have=%d units=%lld b64=%s int=%s conv=%s tree=%s b64_1=%.17g bw_1=%.17g int_1=%.17g conv_1=%.17g b32_1=%.17g help=%s split=%.17g split_mode=%d",
                      have_host, (long long)pa_vec_get_number(&host_rates, "limits.compute_units", 1.0), ls[0], ls[1], ls[2], ls[3],
                      pa_vec_get_number(&host_rates, "rate.binary64", -1.0), pa_vec_get_number(&host_rates, "rate.device_bw", -1.0),
                      pa_vec_get_number(&host_rates, "rate.int64", -1.0), pa_vec_get_number(&host_rates, "rate.conversion", -1.0),
                      pa_vec_get_number(&host_rates, "rate.binary32", -1.0), ls[4], have_host ? pa_vec_get_number(&host_rates, "rate.split_lat", -1.0) : -1.0, split_mode);
      } }
    for (int i = 0; i < ndevices; i++) devices[i].own = own_budget;
    atomic_store(&adopted, 1);
  }
  pthread_mutex_unlock(&adopt_mu);
}

static void count(const pa_vecsite *site, int which, size_t bytes) {
  pthread_mutex_lock(&counts_mu);
  int k = 0;
  if (sites_off || !site) { other_blocks[which]++; other_bytes[which] += (int64_t)bytes; pthread_mutex_unlock(&counts_mu); return; }
  while (k < ncounts && counts[k].site != site) k++;
  if (k == ncounts) {
    if (ncounts == VEC_SITES) { other_blocks[which]++; other_bytes[which] += (int64_t)bytes; pthread_mutex_unlock(&counts_mu); return; }
    counts[ncounts++].site = site;
  }
  counts[k].blocks[which]++; counts[k].bytes[which] += (int64_t)bytes;
  pthread_mutex_unlock(&counts_mu);
}

/* (X267, D140) C's errno is the program's: a generator, or the library's work on a row, may stand between a call of a C
   function and the read of it, and neither the layer's calls of the system nor a driver's are the program's */
static inline void errno_as_it_was(const int *kept) { errno = *kept; }
#define KEEP_ERRNO __attribute__((cleanup(errno_as_it_was))) const int errno_kept = errno
/* a block of a vector generator, natively: count values of the descriptor's mode, which may be placed (the caller asks
   for plain blocks only: pa_n_init_at, the emitter for a plain referent) */
void *pa_x_vec_d(const void *desc, size_t count_, size_t elem_size, const pa_vecsite *site) {
  if (!pa_vec_on) return pa_heap_d(desc, count_, elem_size);   /* nothing attached: VEC is HEAP */
  KEEP_ERRNO;
  if (!atomic_load(&adopted)) adopt(1);
  size_t n; if (__builtin_mul_overflow(count_, elem_size, &n)) n = ~(size_t)0;
  /* a site whose elements the compiler found no part to place (its elem_bytes 0: a row of structures with a FILE, a
     CHANNEL or a FORMAT, which the collector takes for plain values, MODES.vec_plain does not) is never placed (F8) */
  int placeable = !site_known (site) || site->elem_bytes != 0;   /* (the review of X177a, F9) a table of a format this runtime does not
                                                                     know is no data: its block is placed as one without a table */
  /* (X226) the placing device read once: a loss on another thread sets it aside meanwhile (set_aside), and a second read
     took shared_domain[-1], a domain of no device, for its domain: the block lay outside the device's arenas while the
     scheduler was told it lay on the device (its unit had no granule, and sched-check could not read the unit's line) */
  int pl = __atomic_load_n(&placing, __ATOMIC_RELAXED);
  if (pl >= 0 && placeable) {
    pa_vec_device *d = &devices[pl];
    if (place_wait_us) { struct timespec t = { place_wait_us / 1000000, (place_wait_us % 1000000) * 1000 }; nanosleep(&t, NULL); }   /* (a test aid) */
    int64_t least = tune_min_shared >= 0 ? tune_min_shared : d->min_shared;
    if (plan_driver ? (int64_t)n >= least : pa_sched_place(site, n)) {   /* (X177c) the scheduler decides (PA68_VEC_SITES=off: from its history) */
      int32_t used; void *p = pa68_gc_alloc_lying(shared_domain[pl], n, (uintptr_t)desc, count_, 0, &used);   /* (cleared: the program may read it first) */
      if (p) { count(site, 1, n); if (!plan_driver) pa_sched_block(p, n, site, d, 1, used ? PA_BLOCK_CLEARED : PA_BLOCK_NEW); return p; }   /* (F10: the driver alone runs nothing of the scheduler) */
      count(site, 2, n);   /* refused by the shared domain: domain 1 takes it */
    }
  }
  count(site, 0, n);
  void *h = pa68_gc_alloc_in(1, n, (uintptr_t)desc, count_);
  if (pl >= 0 && placeable && h && !plan_driver) pa_sched_block(h, n, site, NULL, 1, PA_BLOCK_NEW);   /* (a unit on the host where the site learns) */
  return h;
}
/* the same through C (a program that does not collect: domain 1, as words) */
void *pa_x_vec_c(size_t n, const pa_vecsite *site) {
  if (!pa_vec_on) return pa_heap(n);
  KEEP_ERRNO;
  if (!atomic_load(&adopted)) adopt(0);
  count(site, 0, n);
  return pa68_gc_alloc_in(1, n, 2, 0);
}

static void note_collection(void);   /* (X172d) below, with the offer */
static _Atomic long building, built_beside;   /* (V7c) builds of bodies' texts under way; collections that ended during one */
static void reap(void);
/* ---- (V9e) a result's storage, as it lies ----
   The block of a result (an operation's, a loop's row) is handed out uncleared: old values of the program's own stand in it.  Cleared by the
   collector it would be written by the host, whose faults bring the pages of a block that lay on the device home, for a kernel that writes every
   element (a result of 3.2 MB on a card: 913 us for 8).  So everything here keeps to this: EVERY ELEMENT IS WRITTEN BEFORE ANYONE CAN READ ONE,
   OR THE BLOCK IS REACHED BY NOBODY.
   - An operation's result reaches the program in one place, `*out = res`, behind a launch (all pieces, both parts of a division) that ended well
     with no element refused: the kernel, and the host's part of a division, wrote every element.  On every other way (refused, an element that
     fails, late, broken, lost, beyond the budget) the library's text makes a row of its own and this block is garbage at once; a launch that has
     not ended keeps it until it has.  A sum's value and its nodes are read by the layer behind the same end.
   - A loop's row (pa_x_vec_new_row_d) is in the creator's frame until the loop is done.  Each iteration's element is written by the kernel or by
     the host, which computes the marked iterations, or everything from the first that the row does not hold, or (a lost device) the whole loop
     into a row of its own.  Where the loop fails or is cancelled, or its creator is, the frame goes and the row with it: a body cannot jump out
     of the loop nor stop the program (E-CAP-3), and a future that nobody awaits gives its value to nobody.
   What stands between the elements and the end of the block nobody reads: a C function that is lent the row gets its elements and their number, the
   copies of rows copy elements, the collector reads nothing in a block without pointers.  An element is one number here (no body yields a
   structure), so nothing lies between its bytes.  A generator's block stays cleared: the program may read it before it writes it.
   Under PA68_GC=poison the block is filled with the pattern first, so an element that nobody wrote shows */
static char *result_block(int32_t domain, size_t n, uintptr_t layout, size_t count_, int *how) {
  int32_t used = 0; char *p = pa68_gc_alloc_lying(domain, n, layout, count_, 1, &used);
  *how = used ? PA_BLOCK_LIES : PA_BLOCK_FRESH; return p;
}
/* the end of every collection: the blocks it freed in a shared domain go to the backend's discard */
static void die_lost(void);
static int live_within(const void *p, size_t n);
static int held_only_there(int i);
static void set_aside(int i, const char *why);
static _Atomic int loss_owed[VEC_DEVICES];   /* (X176b, finding 4) a loss seen behind a collection: met behind the next one */
void pa_x_vec_after_collection(void) {
  if (!atomic_load(&adopted)) return;
  note_collection();
  /* (X176b, finding 4) a loss seen behind the collection before: its results were let go there, this collection has freed
     them; what the program still holds in the lost device's memory ends it (D89) */
  for (int i = 0; i < ndevices; i++)
    if (atomic_exchange(&loss_owed[i], 0) && held_only_there(i)) die_lost();
  reap();
  uintptr_t b[256][2]; size_t m;
  for (int i = 0; i < ndevices; i++) {
    if (!shared_domain[i]) continue;
    while ((m = pa68_gc_take_freed(shared_domain[i], &b[0][0], 256)) > 0)
      for (size_t k = 0; k < m; k++) {
        /* (X177c) the storage the block owns: a large block's whole run (its header and the slack behind it), so that a
           device's granules that held only those go with it */
        uintptr_t st[2];
        if (!pa68_gc_block_storage(b[k][0], st)) { st[0] = b[k][0]; st[1] = b[k][1]; }
        if (!plan_driver) pa_sched_freed((void *)b[k][0], (size_t)b[k][1], (void *)st[0], (size_t)st[1]);
        backend_of[i]->discard(&devices[i], (void *)st[0], (size_t)st[1]);
      }
    (void)pa68_gc_freed_overflowed(shared_domain[i]);   /* (none comes: the list is taken at every collection) */
  }
  if (!plan_driver) pa_sched_after_collection();   /* (X177c) units on the host whose blocks are free */
}

/* ---- (X172d) the offer (plan/x172_design.md 7) ----
   The library's routines (rt/lib/rows.a68 and parallel.a68, through the holes `vec offer ...` and pa68rt.h's helpers) offer
   a computation over whole rows.  It goes to a device only where an operand lies in VEC storage, no function that may
   wait runs beside the program (it may hold any of the program's storage), a device can do it exactly by what its
   facts verify (binary64 native, denormals kept, division correctly rounded where the operation divides; an integral
   operation always), the working set fits the device's budget, and the device can reach the operands: in its shared
   memory, on the host's memory where it is unified, or by copies into memory of its own (M0) where that is verified.
   Then PA68_VEC_TUNE=offload decides: never, always (the device the model finds fastest, the first where it knows no
   rate), or model (the default): the device's time t(d) = latency + moves or copies + n max (bytes / bandwidth, 1 / rate)
   against the host's n max (bytes / bandwidth, 1 / rate), from the record's [host] section (no host is measured in this
   release: without it the model offers nothing), with t(d) * margin < t(host).  One side does the whole computation.
   The launching thread waits for the device as a computation (pa_x_wait_begin: it leaves the active workers, so that
   another worker's collection goes on), with what the layer holds in a root of its own.  What goes wrong: an element
   the device would not give (an integer that leaves the integers, a real not finite under the check, a NaN) is no
   failure here: the library's text does the computation whole and fails where it does; memory refused: not done, the
   device stays; a launch that fails, or does not end within launch_limit: not done, the device set aside; a device lost
   (D89): it is set aside, a collection runs, and where a block in use held values only the lost device had, the program
   ends with F-resource-exhaustion; otherwise the host goes on.  A domain that holds more than its devices' budgets asks
   for a collection at an offer (trigger 2, 4.7) */
extern _Atomic int pa_calls_beside;
extern void pa_x_collect(void) __attribute__((weak));
extern void pa_x_collect_quiet(void) __attribute__((weak));   /* (X177f, F5: rt/c/pa68native.c) */
static void layer_collect(void) { pa68_gc_want(); if (pa_x_collect_quiet) pa_x_collect_quiet(); else pa_x_collect(); }   /* (callers ask may_collect first) */
/* (V7b, the review's F7) the layer may collect where native code runs: pa_native_collects, which only a natively compiled
   program's start and a compiled session's set (rt/c/pa68par.c).  The presence of pa_x_collect (rt/c/pa68native.o) said
   nothing: an object of the runtime given to a link through C (rt/pa68entry.o, or a module compiled apart, which
   registers through rt/c/pa68native.c) brings it in, and the layer then collected in a program through C, whose frames
   no collection sees, and freed rows in use (7399586.0 for 3999895.0 under the collector's stress) */
extern uint8_t pa_native_collects;
static int may_collect(void) { return pa_native_collects && pa_x_collect; }
extern void pa68_sys_exit_now(int32_t code, const uint8_t *message, size_t length) __attribute__((noreturn));
enum { O_DONE, O_NOT_VEC, O_BESIDE, O_NEVER, O_INEXACT, O_UNREACHABLE, O_BUDGET, O_UNKNOWN, O_HOST, O_ELEMENT, O_REFUSED, O_BROKEN, O_LATE, O_ASIDE, O_LOST, O_DIVIDED, O_WRONG, O_N };
static const char *const outcome_names[O_N] = {
  "done on a device", "no operand in VEC storage", "a call that may wait ran beside", "offload=never", "no device does it exactly",
  "no device reaches the operands", "beyond the budget", "a rate not known", "the model chose the host", "an element the device would not give",
  "memory refused", "a device failed", "a device did not end in time", "its device was set aside while it waited", "a device was lost",
  "divided between a device and the host", "the host's result was another (verify)" };
static _Atomic long outcomes[O_N], done_on[VEC_DEVICES], waited_collections, waiting, over_budget;
static _Atomic int nslots; static __thread int my_slot = -1;
static pthread_mutex_t aside_mu = PTHREAD_MUTEX_INITIALIZER;
static int64_t outcome(int o) { atomic_fetch_add(&outcomes[o], 1); return 0; }
/* (review of X172d, F1, F2) what an offer that stopped waiting leaves with its device: the launch's record (the device reads
   and writes it), the device's buffers, and the program's blocks the launch reads and writes (the operands, the result: named by the entry,
   which a root reaches, so that no collection frees a block the device will still write).  Taken back when the device has ended the
   launch (its queue up to it, or everything queued where no launch was queued), or at the device's detach.  A result
   that a collection freed meanwhile is counted: it must never be.
   An entry is a block of the collector's, so there are as many as there must be; but who wants a launch on a device that has VEC_KEPT of them waits until it has
   ended some (room_on), and one that ends none of them for launch_limit is set aside (reap): what a program holds for its devices has a bound */
#define VEC_KEPT 1024
typedef struct { pa_vec_launch *l; int dev, launched; void *ba, *bb, *br; int body; } pending_launch;   /* (V7b) body: a body's launch, whose
                                                                        roots are its result row and the list of the blocks of its captured rows */
struct kept_launch { kept_launch *next; void *ref[3]; pending_launch e; double since; long number; int running; };   /* number: the launches asked of the device so far */
static kept_launch *kept_last[VEC_DEVICES]; static _Atomic int nkept[VEC_DEVICES];
static pthread_mutex_t pending_mu = PTHREAD_MUTEX_INITIALIZER; static _Atomic int npending; static _Atomic long kept_late, kept_most, given_back, freed_early, rows_freed_early;
static int kept_full(int i) { return atomic_load(&nkept[i]) >= VEC_KEPT; }
/* the launches asked of a device are numbered, and whatever one had queued before the next was asked for stands before it.  So where a launch has ended, everything
   has that was given up before it was asked for: a device that always has something to do is never seen idle */
static _Atomic long asked_no[VEC_DEVICES], ended_no[VEC_DEVICES];
static void seen_to_end(int i, const pa_vec_launch *l) { long was = atomic_load(&ended_no[i]); while (l->number > was && !atomic_compare_exchange_weak(&ended_no[i], &was, l->number)) {} }
static int device_stuck(int i, int homes, double since);
static void give_back(const kept_launch *n) {   /* (under pending_mu) */
  const pending_launch *e = &n->e; const pa_vec_backend *be = backend_of[e->dev]; pa_vec_device *d = &devices[e->dev];
  if (n->ref[0] && !pa68_gc_in_use(n->ref[0])) atomic_fetch_add(&freed_early, 1);
  if (e->body && e->l && e->l->body) {   /* (V7b) a body's launch: its result and the rows it read, by what it holds (not by the roots, whose
                                               loss would hide itself) */
    const pa_vec_body_run *b = e->l->body;
    if (b->results && !pa68_gc_in_use(b->results)) atomic_fetch_add(&freed_early, 1);
    for (int f = 0; f < b->dev->nfields && f < PA_VECBODY_FIELDS; f++) if (b->bytes[f] > 0 && !pa68_gc_in_use(b->lo[f])) { atomic_fetch_add(&rows_freed_early, 1); break; }
  }
  be->dev_free(d, e->ba); be->dev_free(d, e->bb); be->dev_free(d, e->br); if (e->l) free(e->l->marks); free(e->l);
  atomic_fetch_sub(&nkept[e->dev], 1); atomic_fetch_sub(&npending, 1); atomic_fetch_add(&given_back, 1);
}
/* what the devices have ended is given back: at every offer, behind every collection, and where a text waited in vain.  The oldest first: a device's queue runs in order,
   so behind some entries that it has not ended there is hardly one that it has.  Who gave a launch up has gone on, so its limit is applied here */
static void reap(void) {
  if (atomic_load(&npending) == 0) return;
  pthread_mutex_lock(&pending_mu);
  for (int i = 0; i < ndevices; i++) {
    pa_vec_device *d = &devices[i]; const pa_vec_backend *be = backend_of[i]; kept_launch *before = NULL, *n = kept_on[i], *next; double since = -1; int all = -1;
    for (int left = 0; n && left < 8; n = next) {
      next = n->next; int w;
      if (n->e.launched) w = be->wait(d, 1e-9, n->e.l);
      else { if (all < 0) all = be->wait(d, 1e-9, NULL); w = all == PA_VEC_LATE && n->number < atomic_load(&ended_no[i]) ? PA_VEC_OK : all; }
      if (w == PA_VEC_LOST) {   /* (finding 4) a device lost after it was set aside as late: D89's rule, behind the next collection */
        set_aside(i, "it was lost during a computation (D89)");
        atomic_store(&loss_owed[i], 1); pa68_gc_want();
      }
      if (w == PA_VEC_LATE) { if (since < 0) since = n->since; left++; before = n; continue; }
      if (w == PA_VEC_OK && n->e.launched) seen_to_end(i, n->e.l);
      give_back(n);
      if (before) before->next = next; else kept_on[i] = next;
      if (kept_last[i] == n) kept_last[i] = before;
    }
    if (since >= 0 && !d->set_aside && device_stuck(i, 0, since)) {
      char why[160]; snprintf(why, sizeof why, "what a refused launch had queued did not end within %g s, and nothing else went on there (launch_limit)", launch_limit); set_aside(i, why);
    }
  }
  pthread_mutex_unlock(&pending_mu);
}
static void keep_pending(pending_launch e, void *res, void *a, void *b) {
  kept_launch *n = (kept_launch *)pa68_gc_alloc(sizeof *n, 2, 0);   /* (scanned as words; the allocator never collects, and its failure is the heap's) */
  *n = (kept_launch){ .ref = { res, a, b }, .e = e, .since = now_s(), .number = atomic_load(&asked_no[e.dev]) };
  pthread_mutex_lock(&pending_mu);
  if (kept_last[e.dev]) kept_last[e.dev]->next = n; else kept_on[e.dev] = n;
  kept_last[e.dev] = n; atomic_fetch_add(&nkept[e.dev], 1); atomic_fetch_add(&kept_late, 1);
  const long now = atomic_fetch_add(&npending, 1) + 1; if (now > atomic_load(&kept_most)) atomic_store(&kept_most, now);
  pthread_mutex_unlock(&pending_mu);
}
static int body_runner(int i);
static pthread_mutex_t load_mu = PTHREAD_MUTEX_INITIALIZER;   /* the loads, the buffers, and what a choice reads of the devices (V9a) */
static int usable(void) { for (int i = 0; i < ndevices; i++) if (!devices[i].set_aside) return 1; return 0; }
static void set_aside(int i, const char *why) {
  pthread_mutex_lock(&aside_mu);
  pa_vec_device *d = &devices[i];
  if (!d->set_aside) {
    pthread_mutex_lock(&load_mu);   /* (V9a: a choice stands before the line and does not see it, or behind both) */
    if (atomic_load(&adopted) && !plan_driver) pa_sched_note("aside dev=%d", i);
    __atomic_store_n(&d->set_aside, 1, __ATOMIC_RELEASE);
    pthread_mutex_unlock(&load_mu);
    d->aside_in_run = 1; snprintf(d->why, sizeof d->why, "%s", why);
    if (placing == i && (placing = best_placing()) >= 0 && !plan_driver) pa_sched_placing(&devices[placing], body_runner(placing));
    if (!usable()) pa_vec_on = pa_vec_bodies = 0;   /* (every device set aside: VEC is HEAP, and the library asks no more) */
  }
  pthread_mutex_unlock(&aside_mu);
}
/* (X298) Who bounds what a driver has taken.  A launch is bounded by its own waiter, from when the device begins it.  What else stands in a device's queue has nobody: the kernel of a
   launch that was refused behind it, copies and moves whose task has gone on.  So who waits for a launch that has not begun bounds that as well: the device has launch_limit to go
   on, from when it was last seen to (device_stuck, the one place that asks).  A step is a launch that begins or ends, whoever made it, a copy to the device, or a move.  So work of which each piece keeps within the
   limit does not add up to more than it.  A launch at work is set aside for by its own waiter no later.  A beginning is seen at the end of a look of LOOK seconds */
#define LOOK 0.05
typedef struct { int dev; double since, began; } launch_watch;   /* since: when the wait began; began: when the launch was seen to, -1 not */
enum { WAIT_ON, WAIT_LATE, WAIT_BEHIND, WAIT_STUCK };            /* go on; it did not end in time; the device was set aside for another's; the device does not come to it */
static launch_watch watch_from(int i) { return (launch_watch){ i, now_s(), -1.0 }; }
/* a device's queue as it was last asked: how many steps it had come (the backend's `steps`), and when more were seen than before.  homes: in the queue of the moves home alone */
static struct { _Atomic long steps; _Atomic int64_t asked, went; } queue_seen[VEC_DEVICES][2];
static void look_at(int i, int homes) {   /* (not more often than twice a look: the library is asked) */
  const pa_vec_backend *be = backend_of[i]; const int64_t now = (int64_t)(now_s() * 1e9);
  if (!be->steps || now - atomic_load(&queue_seen[i][homes].asked) < (int64_t)(LOOK * 0.5e9)) return;
  atomic_store(&queue_seen[i][homes].asked, now);
  const long n = be->steps(&devices[i], homes); long was = atomic_load(&queue_seen[i][homes].steps);
  while (n > was) if (atomic_compare_exchange_weak(&queue_seen[i][homes].steps, &was, n)) { atomic_store(&queue_seen[i][homes].went, now); break; }
}
/* the queue has not come a step further for launch_limit seconds, nor since `since' */
static int device_stuck(int i, int homes, double since) {
  look_at(i, homes); const double last = (double)atomic_load(&queue_seen[i][homes].went) * 1e-9;
  return now_s() - (last > since ? last : since) > launch_limit + 2 * LOOK;
}
static int watch_look(launch_watch *s, const pa_vec_launch *l) {   /* the library has answered that it has not ended */
  if (s->began < 0 && __atomic_load_n(&l->state, __ATOMIC_ACQUIRE) >= 1) s->began = now_s();
  if (s->began >= 0) return now_s() - s->began > launch_limit ? WAIT_LATE : WAIT_ON;
  if (__atomic_load_n(&devices[s->dev].set_aside, __ATOMIC_ACQUIRE)) return WAIT_BEHIND;
  return device_stuck(s->dev, 0, s->since) ? WAIT_STUCK : WAIT_ON;
}
/* room for what a launch may leave with device i, where VEC_KEPT of them lie.  By the model nobody waits: the host does the work, and has the device again as soon as it has ended them.
   (To wait as long as the host would take was tried: a loop's time comes from its first iterations, and one that met a page fault made the wait as long as launch_limit.)  Where the
   program is to compute on the device (offload=always) it waits until there is room, launch_limit at most: refused at once, a program that runs ahead of the device's copies had
   everything refused from then on, though the device went on.  Where nothing goes on there reap sets the device aside.  Who stands here holds no lock, has nothing on a device of what it came for, and holds its rows by its slot or its frame: a collection goes on beside
   it, and nobody waits for it but who waits for its task, as at a launch's end */
enum { ROOM, ROOM_ASIDE, ROOM_NONE };
static _Atomic long room_waits; static _Atomic int64_t room_ns, room_longest;
static int room_on(int i) {
  if (!kept_full(i)) return ROOM;
  if (offload == 0) return ROOM_NONE;
  const double since = now_s(); int r = ROOM;
  atomic_fetch_add(&waiting, 1);
  while (r == ROOM && kept_full(i)) {
    double left = since + launch_limit + 10 * LOOK - now_s();
    if (__atomic_load_n(&devices[i].set_aside, __ATOMIC_ACQUIRE)) r = ROOM_ASIDE;
    else if (!(left > 0)) r = ROOM_NONE;
    else { pa_x_wait_begin(); (void)backend_of[i]->wait(&devices[i], left < LOOK ? left : LOOK, NULL); pa_x_wait_end(); reap(); }
  }
  atomic_fetch_sub(&waiting, 1);
  const int64_t ns = (int64_t)((now_s() - since) * 1e9); int64_t most = atomic_load(&room_longest); atomic_fetch_add(&room_waits, 1); atomic_fetch_add(&room_ns, ns);
  while (ns > most && !atomic_compare_exchange_weak(&room_longest, &most, ns)) {}
  return r;
}
/* why a device is set aside: `what' of so many elements or iterations did not end, or the device did not come to it */
static void set_aside_late(int i, const char *what, int64_t n, const char *of, int how) {
  char why[200];
  if (how == WAIT_STUCK) snprintf(why, sizeof why, "%s of %lld %s did not begin within %g s, and nothing else went on there (launch_limit)", what, (long long)n, of, launch_limit);
  else snprintf(why, sizeof why, "%s of %lld %s did not end within %g s of its beginning (launch_limit)", what, (long long)n, of, launch_limit);
  set_aside(i, why);
}
/* a text waited in vain for an idle device, from `begun' on.  What was given up there has its limit in reap, from when it was.  Anything else that nobody waits for is seen only by a
   wait of launch_limit in which the device did not go on: shorter waits say nothing together, for the device may have been idle between them */
static void text_in_vain(int i, double begun) {
  reap();
  if (__atomic_load_n(&devices[i].set_aside, __ATOMIC_ACQUIRE) || now_s() - begun < launch_limit || backend_of[i]->wait(&devices[i], 1e-9, NULL) != PA_VEC_LATE) return;   /* (idle by now; or another task builds the same text) */
  look_at(i, 0); if ((double)atomic_load(&queue_seen[i][0].went) * 1e-9 > begun) return;
  char why[160]; snprintf(why, sizeof why, "something queued there did not end within %g s, and nobody waits for it (launch_limit)", launch_limit); set_aside(i, why);
}
/* (none of the library's operations, and no node of a sum's tree, has a product and a sum together: whether a device rounds the two at once is asked for loops alone, body_exact) */
static int exact_for(const pa_vec_device *d, int kind, int op) {   /* by what is verified */
  if (kind == PA_VEC_INT) return 1;
  int native = verified(d, "binary64", "native"), denormals = verified(d, "binary32.denormals", "yes"), div = verified(d, "binary32.div", "correct");
  if (kind == PA_VEC_WIDEN) return native;                  /* (an integer widened is never below the normal range) */
  return native && denormals && ((op != 4 && op != 9) || div);
}
static double rate_of(const pa_vec_record *r, const char *key) { return pa_vec_get_number(r, key, -1.0); }
static double work_time(const pa_vec_record *r, int kind, int per, int64_t n) {   /* n max (bytes / bandwidth, 1 / rate); -1 unknown */
  double bw = rate_of(r, "rate.device_bw"), rate = rate_of(r, kind == PA_VEC_REAL ? "rate.binary64" : kind == PA_VEC_INT ? "rate.int64" : "rate.conversion");
  if (bw <= 0 || rate <= 0) return -1.0;
  return (double)n * fmax((double)per / bw, 1.0 / rate);
}
/* how a device takes the operand p (n bytes): 1 where it lies, 2 by a copy; 0 it cannot */
static int reach(int i, const void *p) {
  pa_vec_device *d = &devices[i];
  if (shared_domain[i] && pa68_gc_domain_of(p) == shared_domain[i]) return 1;
  if (d->unified) return 1;
  return (d->kinds & PA_VEC_M0) ? 2 : 0;
}
static double device_time(int i, int kind, int skeleton, int64_t n, const char *a, int ra, const char *b, int rb, int rr) {
  pa_vec_device *d = &devices[i]; const pa_vec_record *r = &d->rec;
  int per = skeleton == PA_VEC_MAP2 ? 24 : skeleton == PA_VEC_TREE_SUM ? 8 : 16;
  double work = work_time(r, kind, per, n), lat = rate_of(r, "rate.launch_lat");
  if (work < 0 || lat < 0) return -1.0;
  double t = lat + work, bytes = (double)n * 8, rbytes = skeleton == PA_VEC_TREE_SUM ? 8.0 : bytes, moved = 0, copied_in = 0, copied_out = 0;
  if (ra == 1 && shared_domain[i]) moved += bytes - (double)backend_of[i]->resident(d, a, (size_t)bytes); else if (ra == 2) copied_in += bytes;
  if (b) { if (rb == 1 && shared_domain[i]) moved += bytes - (double)backend_of[i]->resident(d, b, (size_t)bytes); else if (rb == 2) copied_in += bytes; }
  if (rr == 1 && shared_domain[i]) { moved += rbytes; double out = rate_of(r, "shared.fault_out_bw"); if (out <= 0) return -1.0; t += rbytes / out; }   /* (its return when the host reads it) */
  else if (rr == 2) copied_out += rbytes;
  if (moved > 0) { double in = rate_of(r, "shared.fault_in_bw"), fl = rate_of(r, "shared.fault_lat"); if (in <= 0 || fl < 0) return -1.0; t += fl + moved / in; }
  if (copied_in > 0) { double in = rate_of(r, "rate.copy_in_bw"); if (in <= 0) return -1.0; t += copied_in / in; }
  if (copied_out > 0) { double out = rate_of(r, "rate.copy_out_bw"); if (out <= 0) return -1.0; t += copied_out / out; }
  return t;
}
/* (X176c) the host's time for n elements of a computation the library does with the pool's workers (C3: the pool's own
   count): n over the rate measured at that count of threads (between two counts measured, on the line between them;
   beyond the last, the last), scaled by the bytes an element where the skeleton moves other than the measured kernel (24
   for a + b, 16 for a conversion, 8 for the sum's tree); a record's [host] section without the _at facts is one thread's
   bandwidth and rate as in X172d */
/* (X177f) a value of a list measured at 1, 2, 4, ... units threads, at w threads: between two counts on the line between
   them, beyond the last the last */
static double at_threads(const double *at, int k, int w) {
  int units = (int)pa_vec_get_number(&host_rates, "limits.compute_units", 1.0), counts[8], c = 1;
  for (int i = 0; i < k; i++) { counts[i] = c; c = c * 2 > units ? units : c * 2; }
  if (w < 1) w = 1;
  double r = at[k - 1];
  for (int i = 0; i < k; i++) {
    if (w == counts[i]) { r = at[i]; break; }
    if (i + 1 < k && w > counts[i] && w < counts[i + 1]) { r = at[i] + (at[i + 1] - at[i]) * (double)(w - counts[i]) / (double)(counts[i + 1] - counts[i]); break; }
  }
  return r;
}
static double host_time_w(int kind, int skeleton, int per, int64_t n, int w) {   /* (X177f) at w threads */
  const char *key = skeleton == PA_VEC_TREE_SUM ? "rate.tree_at" : kind == PA_VEC_REAL ? "rate.binary64_at" : kind == PA_VEC_INT ? "rate.int64_at" : "rate.conversion_at";
  int measured = skeleton == PA_VEC_TREE_SUM ? 8 : kind == PA_VEC_REAL || kind == PA_VEC_INT ? 24 : 16;
  const char *list = pa_vec_get_text(&host_rates, key, NULL);
  if (!list) return work_time(&host_rates, kind, per, n);
  double at[8]; int k = rates_of(list, at, 8);
  if (k < 1) return -1.0;
  double r = at_threads(at, k, w);
  return (double)n / (r * measured / per);
}
static double host_time(int kind, int skeleton, int per, int64_t n) { return host_time_w(kind, skeleton, per, n, pa_x_pool_workers()); }
/* (X177f) what calling w idle workers costs (rate.help_at at w + 1 threads; 0 for none), and the division's own cost
   (rate.split_lat of the device's record, else the host's); -1 not known */
static double help_cost(int w) {
  if (w <= 0) return 0.0;
  const char *list = have_host ? pa_vec_get_text(&host_rates, "rate.help_at", NULL) : NULL;
  double at[8]; int k = list ? us_list(list, at, 8) : -1;
  return k < 1 ? -1.0 : at_threads(at, k, w + 1);
}
static double split_cost(int i) {
  double s = pa_vec_get_number(&devices[i].rec, "rate.split_lat", -1.0);
  return s >= 0 ? s : have_host ? pa_vec_get_number(&host_rates, "rate.split_lat", -1.0) : -1.0;
}
/* (X177c) the device's time where its operands and the result lie in its shared memory: the scheduler's moves (a prefetch of
   what of the operands does not lie on the device, the result's granules there, and home again below `return`) in the
   place of the device's faults */
static double device_time(int i, int kind, int skeleton, int64_t n, const char *a, int ra, const char *b, int rb, int rr);
static double sched_time_mv(int i, int kind, int skeleton, int64_t n, double mv, double res);
/* (V9e) the moves of the result's granules, where the collector would put it next: nothing for a block that lies on the device (*home: the host's
   time to have it at home) */
static double result_time(int i, int skeleton, int64_t n, long tag, double *home) {
  size_t rb = skeleton == PA_VEC_TREE_SUM ? 8 : (size_t)n * 8; int32_t used = 0;
  const void *p = pa68_gc_next_lying(shared_domain[i], rb, &used);
  return pa_sched_result(&devices[i], p, rb, used, tag, home);
}
static double sched_time(int i, int kind, int skeleton, int64_t n, const char *a, const char *b) {
  pa_vec_device *d = &devices[i];
  pa_sched_range w[2] = { { a, (size_t)n * 8, 0 }, { b, b ? (size_t)n * 8 : 0, 0 } };
  double home, mv = pa_sched_moves(d, w, b ? 2 : 1, &home);
  if (mv < 0) return device_time(i, kind, skeleton, n, a, 1, b, 1, 1);   /* (no rate of a prefetch: the device's faults are the cost) */
  return sched_time_mv(i, kind, skeleton, n, mv, result_time(i, skeleton, n, 0, &home));
}
static double sched_time_mv(int i, int kind, int skeleton, int64_t n, double mv, double res) {   /* (X177f) with the moves' time given; (V9e) and the result's */
  pa_vec_device *d = &devices[i]; const pa_vec_record *r = &d->rec;
  int per = skeleton == PA_VEC_MAP2 ? 24 : skeleton == PA_VEC_TREE_SUM ? 8 : 16;
  double work = work_time(r, kind, per, n), lat = rate_of(r, "rate.launch_lat");
  if (work < 0 || lat < 0) return -1.0;
  double out = rate_of(r, "shared.move_out_bw"), ml = rate_of(r, "shared.move_lat");
  double rb = skeleton == PA_VEC_TREE_SUM ? 8.0 : (double)n * 8;
  if (ml < 0) ml = 0;
  double t = lat + work + mv + res;
  if (rb < (double)tune_return) t += ml + rb / out;
  return t;
}
static int my_slot_index(void) {
  if (my_slot < 0) { int k = atomic_fetch_add(&nslots, 1); my_slot = k < VEC_SLOTS ? k : VEC_SLOTS; }
  return my_slot < VEC_SLOTS ? my_slot : -1;
}
/* ---- the end of a program after a loss (spec/vec.md 4.4) ----
   What a device has computed or been handed in shared memory may lie with it alone, and the program reads it there without a call of the driver's.
   CUDA's tells of a loss at the next call: where none follows, the program would end well with what it found in a lost device's memory.  So the end of a run
   that has not failed asks each device once from whose work in shared memory the program has gone on, and where the device was lost, whenever that was told,
   the run ends with that failure: nobody can say what the program read between the loss and the driver's word of it.  An operation or a loop that itself met
   the loss is no such work: the program has had nothing of it, and the values that the device held alone were looked for there (met_loss) */
static _Atomic int worked_there[VEC_DEVICES];
/* whether device i is lost, by what its library has told at whatever call (the backend notes it), and with ask by what it answers now; not asked behind a text's
   build, which may hold the driver */
static int told(int i, int ask) { return backend_of[i]->gone ? backend_of[i]->gone(&devices[i], ask && atomic_load(&building) == 0) : 0; }   /* (2: a kernel ended its context) */
static int told_lost(int i, int ask) { return told(i, ask) == 1; }
/* what became of a computation on device i, where it ends: code, by the calls that made it.  there: whether anything of it lay or lies in the device's shared memory: rows
   that were moved for it, launched or not, a result.  Then a loss that any call has told is its end, also one whose caller wanted memory and was given none; and where the
   host is to do the work (host), from those rows, the device is asked once more.  Where there is no loss, the program has gone on from the device's work */
static int ended_as(int i, int code, int there, int host) {
  if (!there || code == PA_VEC_LOST) return code;
  if (told_lost(i, host)) return PA_VEC_LOST;
  if (shared_domain[i]) atomic_store_explicit(&worked_there[i], 1, memory_order_relaxed);
  return code;
}
int pa_x_vec_lost_at_end(void) {
  if (forked || !atomic_load(&published)) return 0;   /* (no driver is called in the child of a fork) */
  for (int i = 0; i < ndevices; i++)
    if (atomic_load(&worked_there[i]) && told_lost(i, 1)) return 1;
  return 0;
}
static void die_lost(void) {
  static const char m[] = "pa68: error F-resource-exhaustion: the device that held these values was lost\n";
  static _Atomic int dying;
  if (atomic_exchange(&dying, 1)) for (;;) pause();   /* (X176b, finding 10: one thread says it and ends the program) */
  pa_sched_log_end("lost");   /* (X196) no line of the scheduler's log half written behind the end (no lock: also from the fault handler) */
  pa68_sys_exit_now(71, (const uint8_t *)m, sizeof m - 1);
}
void pa_x_vec_die_lost(void) { die_lost(); }   /* (X196) the same end, for tests/native/vec_log_test.c */
static int live_within(const void *p, size_t n) { return pa68_gc_live_within(p, n); }
/* (D89) whether a block in use lay only on the lost device i: the backend's answer where it has one, else (-1: it cannot tell)
   the scheduler's belief; the driver alone (plan=driver) has no belief and counts everything as lost there.  (V9a, the second look) CUDA's page table
   answers for a page that is missing; that one is there says nothing: the program may have read it since the loss, which mapped it */
static int held_only_there(int i) {
  int h = backend_of[i]->lost ? backend_of[i]->lost(&devices[i], live_within) : -1;
  if (h >= 0) pa_sched_lost_answered(&devices[i], h);   /* (the review of X177d, O2: the answer in the log, also where it ends the program) */
  if (h < 0) h = plan_driver ? (backend_of[i]->lost ? 1 : 0) : pa_sched_lost(&devices[i], live_within);
  return h;
}
/* a lost device (D89): set aside; a collection, so that what no block in use holds any more is freed; then what the device
   alone held of a block in use is gone: the program ends */
/* (X176b, finding 5) what the layer alone keeps for the launches of the lost device is no block the program holds: D89's rule does not count it
   (pa68_gc_keep_range).  (V9a) Nothing of it is let go here: a device may be lost behind what was queued before the call that said so, and such a launch
   copies its result home still.  Its row was freed here and given to the program again, and the late copy wrote over it (body_late_reused.a68) */
#define LOST_WHY "it was lost during a computation (D89)"
static _Atomic int loss_met[VEC_DEVICES];
static void met_loss(int i, int slot) {
  set_aside(i, LOST_WHY);
  if (slot >= 0) held_refs[slot][0] = NULL;   /* (the result is no block in use: the operands are) */
  if (may_collect()) { layer_collect(); }
  if (held_only_there(i)) die_lost();
  if (shared_domain[i] && !plan_driver) pa_sched_lost_home(&devices[i]);   /* (V9a) nothing the program holds was there alone: what is left of it is at home, and the next device may take it */
  atomic_store(&loss_met[i], 1);
}
/* the devices whose loss was told and not met yet, a bit each: looked at where an operation or a loop leaves the layer, whichever device had it and whatever call told.
   One whose context a kernel ended is set aside here, whatever call told that: its shared memory is the host's, and no more work goes there */
static unsigned told_and_unmet(void) {
  unsigned lost = 0;
  for (int i = 0; i < ndevices; i++) {
    const int g = atomic_load(&loss_met[i]) ? 0 : told(i, 0); if (g == 1) lost |= 1u << i;
    else if (g && !__atomic_load_n(&devices[i].set_aside, __ATOMIC_ACQUIRE)) set_aside(i, "a computation failed on it");
  }
  return lost;
}
/* (4.7 rule 2) a domain over its devices' budgets that has taken, since the last collection, at least the excess: a collection
   gives back at most what was taken since the last one (X177c, the plan's rule too; rule 2 asked wherever anything had been
   taken, so a row beyond the budget that the program holds made every offer collect for nothing).  Otherwise the offer goes
   on as it goes where a collection gives nothing: the plan evicts, or the host does the work */
static void trigger2(void) {
  for (int i = 0; i < ndevices; i++) {
    if (!shared_domain[i]) continue;
    int64_t st[10]; pa68_gc_domain_stats(shared_domain[i], st);
    if (st[0] > devices[i].budget && st[1] >= st[0] - devices[i].budget) { atomic_fetch_add(&over_budget, 1); pa68_gc_want(); return; }
  }
}
/* (4.9) under PA68_GC=stress a collection at every moment of an offer where the layer holds something across the
   collector's view: before it decides, between the result's allocation and the launch, behind the wait, behind the
   outcome (natively: the C path collects nothing).  A reference the layer holds in no root is lost at one of them */
static int stress;
static void stress_point(void) { if (stress && may_collect()) { layer_collect(); } }

/* ---- (X177d) pieces (plan/x177_design.md 4.6): a computation whose working set the device cannot hold whole ----
   A map is cut into ranges of elements, a sum into nodes of PARALLEL's tree; each piece's working set is at most `piece`
   (an eighth of the budget by default, in granules, at least what the computation's ranges need), and two are in flight: piece j + 1 is planned and launched before
   piece j is waited for.  The nodes of a sum are the tree's own (halves, PARALLEL's rule): a node that fits a piece is
   summed by the device as the whole would be, a leaf of the library's kernel (fewer than 16385 elements) is never cut
   (its order is the kernel's), and the layer adds the nodes above in the tree's order with the library's checks: the bits
   are the whole's.  On a device with a shared domain the scheduler plans every piece; the leading pieces up to
   `budget - 2 * piece` stay there behind the computation (the kept part: a working set that comes round again finds it),
   the rest go home behind their launch.  On a device with memory of its own each piece has buffers of its own. */
enum { PIECE_LEAF = 16384 };   /* PARALLEL's reduction_leaf: a leaf is summed by the kernel whole */
/* the piece, in bytes (whole granules): PA68_VEC_TUNE=piece=, else an eighth of the budget (the table in doc/vec.md: best over
   rows of 1.01 to 8 budgets on the sim's clock), raised to the least piece the computation's k ranges need (two granules a
   range for a map, a leaf of the kernel and its slot for a sum) */
static int64_t piece_least(const pa_vec_device *d, int skeleton, int k) {
  int64_t g = d->granule > 0 ? d->granule : 65536;
  return skeleton == PA_VEC_TREE_SUM ? (2 + ((int64_t)PIECE_LEAF * 8 + g - 1) / g) * g : 2 * k * g;
}
static int64_t piece_of(const pa_vec_device *d, int skeleton, int k) {
  int64_t g = d->granule > 0 ? d->granule : 65536, p = tune_piece > 0 ? tune_piece : d->budget / 8;
  p -= p % g;
  if (tune_piece <= 0 && p < piece_least(d, skeleton, k)) p = piece_least(d, skeleton, k);
  return p < g ? g : p;
}
/* the elements of a piece: its ranges (k of them: the operands and a map's result; a sum's node slot besides) lie across
   at most one granule more than their bytes fill, so a piece holds at most `piece` granules: a map's ranges e elements
   each, a sum's node at most e elements (a leaf of the kernel, never cut, must fit: two granules for the range and its
   slot beside it); 0: no piece fits */
static int64_t piece_elements(const pa_vec_device *d, int skeleton, int k) {
  int64_t g = d->granule > 0 ? d->granule : 65536, pg = piece_of(d, skeleton, k) / g, e;
  if (2 * pg * g > d->budget) return 0;   /* (two in flight) */
  if (skeleton == PA_VEC_TREE_SUM) { e = (pg - 2) * (g / 8); return e >= PIECE_LEAF ? e : 0; }
  e = (pg / k - 1) * (g / 8);
  return e > 0 ? e : 0;
}
static int piece_fits(const pa_vec_device *d, int skeleton, int k) { return piece_elements(d, skeleton, k) > 0; }
static int64_t granules_of(const pa_vec_device *d, const void *p, size_t n) {
  uintptr_t g = (uintptr_t)(d->granule > 0 ? d->granule : 65536);
  return p && n ? (int64_t)(((uintptr_t)p + n - 1) / g - (uintptr_t)p / g + 1) : 0;
}
static int is_node(int64_t len, int64_t e) { return len <= e; }   /* (e holds a leaf of the kernel: no leaf is cut) */
static int64_t tree_nodes(int64_t x, int64_t len, int64_t e, int64_t *at, int64_t *ln, int64_t k) {
  if (is_node(len, e)) { if (at) { at[k] = x; ln[k] = len; } return k + 1; }
  int64_t left = (len - 1) / 2 + 1;
  k = tree_nodes(x, left, e, at, ln, k);
  return tree_nodes(x + left, len - left, e, at, ln, k);
}
static int combine_real(int64_t len, int64_t e, const double *v, int64_t *k, int checks, double *out) {
  if (is_node(len, e)) { *out = v[(*k)++]; return 1; }
  int64_t left = (len - 1) / 2 + 1; double l = 0, r = 0;
  int ok = combine_real(left, e, v, k, checks, &l);
  ok &= combine_real(len - left, e, v, k, checks, &r);
  *out = l + r;
  return ok && !(isnan(*out) || ((checks & 4) && !isfinite(*out)));   /* (the library's check at every node: tree_long) */
}
static int combine_int(int64_t len, int64_t e, const int64_t *v, int64_t *k, int checks, int64_t *out) {
  if (is_node(len, e)) { *out = v[(*k)++]; return 1; }
  int64_t left = (len - 1) / 2 + 1, l = 0, r = 0;
  int ok = combine_int(left, e, v, k, checks, &l);
  ok &= combine_int(len - left, e, v, k, checks, &r);
  if (__builtin_add_overflow(l, r, out) && (checks & 2)) ok = 0;
  return ok;
}
static __thread struct { int on, dev, ended; int64_t ns; long tag; } my_offer;   /* the operation this thread has in the layer */
typedef struct { pa_vec_launch *l; void *ba, *bb, *br; long comp; int planned, launched, queued, waited, late; pa_sched_range w[3]; int64_t bytes; } piece_run;
/* waits for a piece's launch as offer_on waits for a whole one: OK, or the code it ended with.  (The review of X177d, G1) A
   launch that began and did not end within launch_limit sets its device aside at once: the other piece in flight is queued
   behind it and never begins, and its wait gives up where the device is set aside, as every other offer's wait on that
   device does (late: the launch is this piece's own, not work behind another's).  (G2) What the device has not been seen to
   end (the launch, copies queued before a refusal) keeps its record, buffers and blocks until it has, as the whole's path
   keeps them (keep_pending); the rest piece_free frees */
/* the moves home that a computation queued for itself on device i have run (r: what the scheduler said of them, mark: theirs, which only this
   device knows, NULL none); not what other tasks have queued.  PA_SCHED_LOST where the device was lost, (V9a) MOVES_LATE where they did not end, else 0.  Where nothing goes on in the
   queue of such moves for launch_limit the device is set aside, and nobody waits for one there again: the limit is paid once.  Where the backend could make no mark, the whole device is
   waited for, launch_limit at most: it may always have something to do */
#define MOVES_LATE 4
static _Atomic int homes_stand[VEC_DEVICES];
static int own_moves_end(int i, void *mark, int r) {
  pa_vec_device *d = &devices[i]; const pa_vec_backend *be = backend_of[i];
  if (mark) {
    const int all = mark == PA_VEC_ALL_MOVES; const double since = now_s(); int w = PA_VEC_LATE, stand = 0;
    pa_x_wait_begin(); look_at(i, !all);
    while (!atomic_load(&homes_stand[i]) && (w = all ? be->wait(d, LOOK, NULL) : be->moved(d, LOOK, mark)) == PA_VEC_LATE)
      if ((stand = device_stuck(i, !all, since)) || (all && now_s() - since > launch_limit)) break;
    if (w == PA_VEC_LATE && !all) (void)be->moved(d, 0, mark);
    pa_x_wait_end();
    if (stand) {
      atomic_store(&homes_stand[i], 1);
      char why[160]; snprintf(why, sizeof why, "moves home did not end within %g s, and nothing else went on there (launch_limit)", launch_limit); set_aside(i, why);
    }
    if (w == PA_VEC_LOST) r = PA_SCHED_LOST; else if (w == PA_VEC_LATE && r != PA_SCHED_LOST) return MOVES_LATE;
    else if (w == PA_VEC_OK) pa_sched_moves_home(d);
  }
  return r == PA_SCHED_LOST ? r : 0;
}
/* what of the ranges lies on a device comes home, for the host is to do the work: from whichever device it lies on, waited for there.  The
   devices that were lost on the way, a bit each; 0 none */
_Static_assert(VEC_DEVICES <= PA_SCHED_WAYS, "a line for every device");
static unsigned home_for_host(const pa_sched_range *w, int nw, long *comp) {
  pa_sched_way way[PA_SCHED_WAYS]; int n = pa_sched_home_ways(w, nw, comp, way); unsigned lost = 0;
  for (int k = 0; k < n; k++) {
    int i = (int)(way[k].d - devices);
    if (own_moves_end(i, way[k].mark, way[k].lost ? PA_SCHED_LOST : 0) == PA_SCHED_LOST) lost |= 1u << i;
  }
  return lost;
}
/* a launch: *queued where the device has something of it to run, taken or (V9a) refused behind a kernel that the driver had taken: what that reads and
   writes is kept as a late launch's (the result of a refused one was a new row's storage when its kernel ran) */
static int launch_on(const pa_vec_backend *be, pa_vec_device *d, pa_vec_launch *l, int *queued) {
  l->number = atomic_fetch_add(&asked_no[d - devices], 1) + 1;
  int code = be->launch(d, l); if (code == PA_VEC_OK || l->left) *queued = 1; return code;
}
/* (V9a, the second look) a sum's value for the program: v, which the layer has read (it, or the nodes it was combined of) where device i wrote them, in its
   shared memory.  They may have lain on the device until then: another computation that pins the granule keeps them there.  A device that is lost before
   the read leaves something else in their place, and since the program never holds them no rule of a loss counts them.  So the device is asked behind
   the read: where it is not lost by then, what was read is right.  Where it is, PA_VEC_LOST: the host adds.  The value lies in a row of the host's */
static char *sum_given(int slot, int i, char *res, const void *v, int *code) {
  char *h = NULL;
  if (!shared_domain[i] || pa68_gc_domain_of(res) != shared_domain[i]) { memcpy(res, v, 8); return res; }   /* (the host's already) */
  if (!backend_of[i]->where && backend_of[i]->wait(&devices[i], 1e-9, NULL) == PA_VEC_LOST) { *code = PA_VEC_LOST; return NULL; }   /* (a look, no wait: LATE where something runs) */
  if (!(h = pa68_gc_alloc_in(1, 8, 1, 0))) { *code = PA_VEC_REFUSED; return NULL; }
  held_refs[slot][0] = h; memcpy(h, v, 8); return h;
}
static void met_losses(unsigned lost, int slot) { for (int i = 0; i < ndevices; i++) if (lost >> i & 1) met_loss(i, slot); }
/* (V11) the second look at an operation (below, behind the host's part of a divided one) */
#define WRONG 100   /* beside the codes PA_VEC_OK and its kin: the host's result is another */
static int second_look(int i, int kind, int op, int skeleton, int checks, const char *a, const char *b, double s, int64_t si, int64_t n, int64_t k, const char *given, int64_t nodes, const int64_t *at, const int64_t *ln);
/* (V8b) what a launch took of the device, as the layer sees it: its end is now (every launch has its waiter, who asks at once) */
static _Atomic int64_t ended_at[VEC_DEVICES];   /* nanoseconds: when the last launch was seen to end */
static double launch_took(int i, double queued_at) {
  int64_t now = (int64_t)(now_s() * 1e9), was = atomic_exchange(&ended_at[i], now);
  return (double)pa_vec_took((int64_t)(queued_at * 1e9), was, now) * 1e-9;
}
static int piece_wait(int best, piece_run *p, int64_t len, const char *res, const char *a, const char *b) {
  pa_vec_device *d = &devices[best]; const pa_vec_backend *be = backend_of[best];
  int w = PA_VEC_OK; p->waited = 1;
  if (p->launched) {
    atomic_fetch_add(&waiting, 1); pa_x_wait_begin();
    launch_watch watch = watch_from(best); int gave = WAIT_ON;
    while (gave == WAIT_ON && (w = be->wait(d, LOOK, p->l)) == PA_VEC_LATE) gave = watch_look(&watch, p->l);
    if (w == PA_VEC_OK) seen_to_end(best, p->l);
    p->late = gave == WAIT_BEHIND ? WAIT_ON : gave;
    (void)launch_took(best, 0.0);
    pa_x_wait_end(); atomic_fetch_sub(&waiting, 1);
    if (w != PA_VEC_LATE) my_offer.ended = 1;   /* (V9a) */
  }
  if (p->late) set_aside_late(best, "a piece", len, "elements of a computation", p->late);
  int ended = !p->queued || (p->launched && w == PA_VEC_OK);
  if (!ended) { keep_pending((pending_launch){ p->l, best, p->launched, p->ba, p->bb, p->br }, (void *)res, (void *)a, (void *)b); p->l = NULL; p->ba = p->bb = p->br = NULL; }
  return w;
}
static void piece_free(int best, piece_run *p) {
  const pa_vec_backend *be = backend_of[best]; pa_vec_device *d = &devices[best];
  if (p->l) free(p->l);
  be->dev_free(d, p->ba); be->dev_free(d, p->bb); be->dev_free(d, p->br);
  memset(p, 0, sizeof *p);
}
static int64_t offer_pieces(int slot, int best, int kind, int op, int skeleton, int checks, const char *a, const char *b, double s, int64_t si,
                            int64_t n, char **out, int ra, int rb, int rr) {
  pa_vec_device *d = &devices[best]; const pa_vec_backend *be = backend_of[best];
  int sum = skeleton == PA_VEC_TREE_SUM;
  int k3 = (b ? 2 : 1) + (sum ? 0 : 1);
  int64_t g = d->granule > 0 ? d->granule : 65536, pg = piece_of(d, skeleton, k3) / g, e = piece_elements(d, skeleton, k3);
  if (e <= 0) return outcome(O_BUDGET);
  int64_t np = sum ? tree_nodes(0, n, e, NULL, NULL, 0) : (n + e - 1) / e;
  int64_t *at = malloc((size_t)np * sizeof *at), *ln = malloc((size_t)np * sizeof *ln);
  if (!at || !ln) { free(at); free(ln); return outcome(O_REFUSED); }
  if (sum) (void)tree_nodes(0, n, e, at, ln, 0);
  else for (int64_t j = 0; j < np; j++) { at[j] = j * e; ln[j] = n - j * e < e ? n - j * e : e; }
  size_t rbytes = sum ? (size_t)np * 8 : (size_t)n * 8, whole = (size_t)n * 8;
  int inplace = ra == 1 && (!b || rb == 1) && rr == 1;
  int how = PA_BLOCK_NEW; char *res = inplace && shared_domain[best] ? result_block(shared_domain[best], rbytes, 1, 0, &how) : NULL;
  if (!res && inplace && shared_domain[best] && !(d->kinds & PA_VEC_M0)) { free(at); free(ln); return outcome(O_REFUSED); }
  if (!res) { inplace = inplace && !shared_domain[best]; res = result_block(1, rbytes, 1, 0, &how); }   /* (unified: in place; else copies) */
  if (!res) { free(at); free(ln); return outcome(O_REFUSED); }
  held_refs[slot][0] = res;
  stress_point();
  int sched = inplace && shared_domain[best] && pa68_gc_domain_of(res) == shared_domain[best];
  if (sched) pa_sched_block(res, rbytes, NULL, d, sum ? 3 : 2, how);
  atomic_fetch_add(&cut_offers, 1);
  piece_run run[2]; memset(run, 0, sizeof run); int64_t last[3] = { -1, -1, -1 };
  int code = PA_VEC_OK, beyond = 0, own_late = 0;
  int64_t own = sched ? launch_own(best, skeleton, e) : 0, failed = -1, keep = d->budget / g - 2 * (pg + (own + g - 1) / g), cum = 0;   /* (the kept part, in granules; own: (V9a) what a piece's launch takes of the device's own) */
  long cut_id = -1;   /* (the first piece's number: names the computation in the scheduler's log) */
  for (int64_t j = 0; j <= np && code == PA_VEC_OK && failed < 0 && !beyond; j++) {
    if (j < np) {   /* piece j: planned (or its buffers filled), launched */
      piece_run *p = &run[j % 2]; int64_t f = at[j], len = ln[j];
      p->w[0] = (pa_sched_range){ a + f * 8, (size_t)len * 8, 0 };
      p->w[1] = (pa_sched_range){ b ? b + f * 8 : NULL, b ? (size_t)len * 8 : 0, 0 };
      p->w[2] = (pa_sched_range){ res + (sum ? j * 8 : f * 8), sum ? 8 : (size_t)len * 8, 1 };
      p->bytes = 0;   /* (the granules the piece adds to those before it: pieces lie in the order of their addresses, range by range) */
      for (int q = 0; q < 3; q++) if (p->w[q].p && p->w[q].n) {
        int64_t g0 = (int64_t)((uintptr_t)p->w[q].p / (uintptr_t)g), g1 = (int64_t)(((uintptr_t)p->w[q].p + p->w[q].n - 1) / (uintptr_t)g);
        int64_t from = g0 > last[q] ? g0 : last[q] + 1;
        if (g1 >= from) p->bytes += g1 - from + 1;
        if (g1 > last[q]) last[q] = g1;
      }
      if (!(p->l = calloc(1, sizeof *p->l))) code = PA_VEC_REFUSED;   /* (V9e: before the plan, as in offer_on) */
      if (sched && code == PA_VEC_OK) {
        int collected = 0, pr;
        while ((pr = pa_sched_plan_own(d, p->w, 3, own, collected, &p->comp)) == PA_SCHED_COLLECT) { collected = 1; if (may_collect()) { layer_collect(); } }
        if (pr == PA_SCHED_BEYOND) beyond = 1;
        else if (pr == PA_SCHED_LOST) code = PA_VEC_LOST;
        else { p->planned = 1; p->queued |= p->w[2].renewed; if (cut_id < 0) cut_id = p->comp; }
      }
      if (!beyond && code == PA_VEC_OK) {
        if (inplace) *p->l = (pa_vec_launch){ .skeleton = skeleton, .kind = kind, .op = op, .checks = checks, .a = a, .b = b,
                                                    .r = sum ? res + j * 8 : res, .s = s, .si = si, .from = f, .to = f + len, .failed = -1 };
        else {   /* memory of its own: the piece's buffers, its operands copied in, its result copied home by the launch */
          size_t pb = (size_t)len * 8, pr8 = sum ? 8 : pb;
          if (!(p->ba = be->dev_alloc(d, pb)) || (b && !(p->bb = be->dev_alloc(d, pb))) || !(p->br = be->dev_alloc(d, pr8))) code = PA_VEC_REFUSED;
          if (code == PA_VEC_OK) p->queued |= (code = be->copy(d, p->ba, a + f * 8, pb, 1)) == PA_VEC_OK;
          if (code == PA_VEC_OK && b) p->queued |= (code = be->copy(d, p->bb, b + f * 8, pb, 1)) == PA_VEC_OK;
          *p->l = (pa_vec_launch){ .skeleton = skeleton, .kind = kind, .op = op, .checks = checks, .a = p->ba, .b = p->bb, .r = p->br, .s = s, .si = si,
                                   .from = 0, .to = len, .out = res + (sum ? j * 8 : f * 8), .out_src = p->br, .out_n = pr8, .failed = -1 };
        }
        if (code == PA_VEC_OK) p->launched = (code = launch_on(be, d, p->l, &p->queued)) == PA_VEC_OK;
        atomic_fetch_add(&cut_pieces, 1);
        if (j >= 1 && p->launched && run[(j - 1) % 2].launched && !run[(j - 1) % 2].waited) atomic_fetch_add(&cut_beside, 1);   /* (two in flight) */
      }
    }
    if (j >= 1) {   /* piece j - 1: waited for, ended */
      piece_run *p = &run[(j - 1) % 2];
      int w = piece_wait(best, p, ln[j - 1], res, a, b);
      if (w != PA_VEC_OK && code == PA_VEC_OK) code = w;
      own_late |= p->late;
      int ok = w == PA_VEC_OK && p->l && p->l->failed < 0;
      if (w == PA_VEC_OK && p->l && p->l->failed >= 0) failed = at[j - 1] + p->l->failed;
      /* the kept part (Q2; by granules, the review of X177d, C3): a piece within its bound stays (1); the piece across the bound
         keeps, range by range, the granules it adds up to the bound and the granule it shares with the piece before, and sends
         the rest home (4); the pieces behind it stream (2) */
      int64_t before = cum; cum += p->bytes;
      int mode = cum <= keep ? 1 : before <= keep && (before < keep || j - 1 > 0) ? 4 : 2;
      if (p->planned) {
        int dr = pa_sched_done_mode(d, p->w, 3, p->comp, ok, mode, cut_id, pg * g, mode == 4 ? keep - before : 0, j - 1 > 0);
        pa_sched_own_done(d, own, p->comp);
        if (dr == PA_SCHED_LOST) code = PA_VEC_LOST;
      }
      piece_free(best, p);
    }
  }
  /* a piece left in flight behind a stop (the other of the two), or refused at its buffers, its copies or its launch (the
     review of X177d, G2): waited for, what the device has not ended kept for it, the rest freed, its pins given back */
  for (int k = 0; k < 2; k++) if (run[k].l || run[k].ba || run[k].bb || run[k].br || run[k].planned) {
    piece_run *p = &run[k];
    int w = piece_wait(best, p, (int64_t)(p->w[0].n / 8), res, a, b);
    if (w != PA_VEC_OK && code == PA_VEC_OK) code = w;
    own_late |= p->late;
    if (p->planned) { (void)pa_sched_done_mode(d, p->w, 3, p->comp, 0, 1, cut_id, pg * g, 0, 0); pa_sched_own_done(d, own, p->comp); }
    piece_free(best, p);
  }
  int64_t r = 0; int whole_ok = code == PA_VEC_OK && !beyond && failed < 0;
  if (sched && cut_id >= 0) {   /* the end of the whole computation, which every computation cut into pieces has (the review of
                                    X177d, S1): the rules behind it, once, where the device did it all (a sum's nodes home: the
                                    layer adds them); its line alone where it stopped */
    pa_sched_range sw[3] = { { a, whole, 0 }, { b, b ? whole : 0, 0 }, { res, rbytes, 1 } };
    void *mark = NULL; int dr = pa_sched_finish_own(d, sw, 3, whole_ok, cut_id, pg * g, &mark); dr = own_moves_end(best, mark, dr);
    if (dr == PA_SCHED_LOST) code = PA_VEC_LOST;
  }
  if (pa_vec_verify && whole_ok && code == PA_VEC_OK) code = second_look(best, kind, op, skeleton, checks, a, b, s, si, n, n, res, np, at, ln);
  if (whole_ok) {
    if (code == PA_VEC_OK && sum) {
      int64_t k = 0; int ok;
      char *h = NULL;
      if (kind == PA_VEC_INT) { int64_t v = 0; ok = combine_int(n, e, (const int64_t *)res, &k, checks, &v); h = sum_given(slot, best, res, &v, &code); }
      else { double v = 0; ok = combine_real(n, e, (const double *)res, &k, checks, &v); h = sum_given(slot, best, res, &v, &code); }
      res = h;
      if (!ok) failed = 0;
    }
  }
  free(at); free(ln);
  code = ended_as(best, code, sched, !(whole_ok && code == PA_VEC_OK && failed < 0));
  if (code != PA_VEC_LOST) stress_point();
  if (beyond && code != PA_VEC_LOST) {   /* a piece found no room beside what other computations pin: the host does the whole */
    held_refs[slot][0] = NULL;
    pa_sched_range hw[2] = { { a, whole, 0 }, { b, b ? whole : 0, 0 } }; long hk = 0;
    unsigned lost = home_for_host(hw, b ? 2 : 1, &hk);
    if (lost) { outcome(O_LOST); met_losses(lost, slot); return 0; }
    return outcome(O_BUDGET);
  }
  switch (code) {
    case PA_VEC_OK:
      if (failed >= 0) { outcome(O_ELEMENT); break; }
      atomic_fetch_add(&outcomes[O_DONE], 1); atomic_fetch_add(&done_on[best], 1); *out = res; r = 1; break;
    case PA_VEC_REFUSED: outcome(O_REFUSED); break;
    case PA_VEC_BROKEN: set_aside(best, "a computation failed on it"); outcome(O_BROKEN); break;
    case WRONG: outcome(O_WRONG); break;
    case PA_VEC_LATE: outcome(own_late ? O_LATE : O_ASIDE); break;   /* (G1: a late piece set its device aside where it was waited for;
                                                                         work queued behind another offer's late launch gave up) */
    case PA_VEC_LOST: default: outcome(O_LOST); met_loss(best, slot); break;
  }
  return r;
}
/* ---- (X177f) co-execution (plan/x177_design.md 5.2): one computation divided between a device and the host ----
   Where the scheduler plans the device (its shared memory holds the operands and the result: a native program), or the
   device works on the host's memory (memory.unified: nothing moves), and the model chose the device, or
   PA68_VEC_TUNE=split=SHARE asks, a computation that the device may do whole may be divided:
   the device takes the head [0, k) of a map, or the nodes of PARALLEL's tree left of a node boundary k of a sum; the host
   the rest, on the offering thread and the pool's idle workers called singly (pa_x_help_run: rt/c/pa68par.c).  The share
   is the concept's closed form (5.3): with the device's fixed part F_d (a launch and a move's latency) and its cost an
   element c_d (its whole time less F_d, over n), the host's F_h (calling the w idle workers: rate.help_at) and c_h (its
   rate at w + 1 threads and what of the operands it brings home first, over n), the device takes
   nd = (c_h n + F_h - F_d) / (c_d + c_h) elements, cut where the first operand's granules begin (a map: the element
   nearest nd; the result has the operand's alignment in the collector's runs, and is cut at its own where not) or at a
   node boundary of the tree (a sum: the starts of the nodes of at most max (16384, n / 64) elements, the nearest).  It is
   divided where 0 < k < n and T + F_split < min (whole on the device, whole on the host): T the later end of the two at
   that cut (a sum's device part is one launch a subtree left of k), F_split the division's own cost (rate.split_lat of the
   device's record, else the host's); otherwise as before (whole to the faster side).  c_d and c_h of a class (skeleton and
   kind) are scaled by what the last division of the class measured over what was predicted (the run's history, 4.8):
   the host's side is timed exactly; the device's only where it ended after the host's (else only bounded from above).
   A decision of the class that keeps the whole (known, not forced) moves both corrections a quarter of the way back to
   1: what keeps a class whole measures nothing more of the side it leaves out, and a division that one passing delay
   made slow would keep the class whole for the rest of the run.  The operands' tail that lies on the device comes home first (the scheduler's moves, waited for), then the head is
   planned and launched, the host's part runs while the device computes, the helpers are let go, and only then does the
   caller park for the device.  The host's part is the runtime's kernels, which give what the library's text gives
   element by element (a map) and node by node (a sum's nodes; all nodes are added in the tree's order with the library's
   checks): the bits are the whole's.  An element either side would not give ends the computation as a whole one's does
   (the library's text does it, the least failing index its own); a device that fails, is late or is lost ends it as
   offer_on's does. */
extern int pa_x_vec_real_op_c(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n);
extern int pa_x_vec_int_op_c(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
extern int pa_x_vec_convert(int level, int op, const void *a, void *r, size_t n);
extern int64_t pa_x_vec_convert_d(int level, int op, const double *a, int64_t *r, size_t n);
static _Atomic long split_runs, split_called, split_came; static _Atomic int64_t split_dev_elems, split_host_elems;
static pthread_mutex_t split_mu = PTHREAD_MUTEX_INITIALIZER;
static double split_corr[2][4][4];   /* (under split_mu) [0 the device, 1 the host][skeleton - 1][kind - 1]: measured over predicted, 0 for 1 */
static double corr_of(int side, int skeleton, int kind) { double c = split_corr[side][skeleton - 1][kind - 1]; return c > 0 ? c : 1.0; }   /* (under split_mu) */
/* the element nearest nd (0 <= nd <= n) at which the granules of base begin, or 0 or n */
static int64_t map_cut(const char *base, int64_t g, int64_t n, double nd) {
  int64_t ge = g / 8, first = (int64_t)((((uintptr_t)g - (uintptr_t)base % (uintptr_t)g) % (uintptr_t)g) / 8);
  if (nd <= 0) return 0;
  if (nd >= (double)n) return n;
  int64_t j = (int64_t)floor((nd - (double)first) / (double)ge), lo = j * ge + first, hi = lo + ge;
  if (lo < 0) lo = 0;
  if (lo > n) lo = n;
  if (hi > n) hi = n;
  return nd - (double)lo <= (double)hi - nd ? lo : hi;
}
static int64_t sum_grain(int64_t n) { int64_t e = (n + 63) / 64; return e > PIECE_LEAF ? e : PIECE_LEAF; }
/* the node boundary nearest nd: the starts of the tree's nodes of at most e elements, and n */
static int64_t sum_cut(int64_t n, double nd) {
  int64_t e = sum_grain(n), np = tree_nodes(0, n, e, NULL, NULL, 0), best = 0;
  int64_t *at = malloc((size_t)np * sizeof *at), *ln = malloc((size_t)np * sizeof *ln);
  if (!at || !ln) { free(at); free(ln); return 0; }
  (void)tree_nodes(0, n, e, at, ln, 0);
  for (int64_t j = 0; j <= np; j++) { int64_t c = j < np ? at[j] : n; if (fabs((double)c - nd) < fabs((double)best - nd)) best = c; }
  free(at); free(ln);
  return best;
}
/* the tree over [x, x + len) cut at p: the subtrees wholly left of p (the device's launches, as large as they come) and the
   nodes right of it of at most eh elements (the host's slabs), each in the tree's order; counted where the rows are NULL */
static void split_nodes(int64_t x, int64_t len, int64_t p, int64_t eh, int64_t *dat, int64_t *dln, int64_t *nd, int64_t *hat, int64_t *hln, int64_t *nh) {
  if (x + len <= p) { if (dat) { dat[*nd] = x; dln[*nd] = len; } (*nd)++; return; }
  if (x >= p && is_node(len, eh)) { if (hat) { hat[*nh] = x; hln[*nh] = len; } (*nh)++; return; }
  int64_t left = (len - 1) / 2 + 1;
  split_nodes(x, left, p, eh, dat, dln, nd, hat, hln, nh);
  split_nodes(x + left, len - left, p, eh, dat, dln, nd, hat, hln, nh);
}
static int split_combine_real(int64_t x, int64_t len, int64_t p, int64_t eh, const double *dv, int64_t *kd, const double *hv, int64_t *kh, int checks, double *out) {
  if (x + len <= p) { *out = dv[(*kd)++]; return 1; }
  if (x >= p && is_node(len, eh)) { *out = hv[(*kh)++]; return 1; }
  int64_t left = (len - 1) / 2 + 1; double l = 0, r = 0;
  int ok = split_combine_real(x, left, p, eh, dv, kd, hv, kh, checks, &l);
  ok &= split_combine_real(x + left, len - left, p, eh, dv, kd, hv, kh, checks, &r);
  *out = l + r;
  return ok && !(isnan(*out) || ((checks & 4) && !isfinite(*out)));   /* (the library's check at every node: tree_long) */
}
static int split_combine_int(int64_t x, int64_t len, int64_t p, int64_t eh, const int64_t *dv, int64_t *kd, const int64_t *hv, int64_t *kh, int checks, int64_t *out) {
  if (x + len <= p) { *out = dv[(*kd)++]; return 1; }
  if (x >= p && is_node(len, eh)) { *out = hv[(*kh)++]; return 1; }
  int64_t left = (len - 1) / 2 + 1, l = 0, r = 0;
  int ok = split_combine_int(x, left, p, eh, dv, kd, hv, kh, checks, &l);
  ok &= split_combine_int(x + left, len - left, p, eh, dv, kd, hv, kh, checks, &r);
  if (__builtin_add_overflow(l, r, out) && (checks & 2)) ok = 0;
  return ok;
}
extern double pa_vec_tree_real(const double *x, int64_t n, int checks, int *ok);    /* (the sim's exact sum: PARALLEL's tree; pa68vec_sim.c) */
extern int64_t pa_vec_tree_int(const int64_t *x, int64_t n, int checks, int *ok);
/* the host's part: slabs of a map's elements [from, to), or the host's nodes of a sum; what the runtime's kernels give is
   the library's (they decline where the library's loop would or might fail: 0, and no slab is taken after it) */
typedef struct {
  int kind, op, skeleton, checks; const char *a, *b; double s; int64_t si; char *r;
  int64_t from, slab, to;
  const int64_t *hat, *hln; int64_t *hv;
} host_job;
static int host_range(const host_job *j, int64_t f, size_t m, char *r);
static int host_slab(void *ctx, int64_t i) {
  host_job *j = ctx; int ok = 1;
  if (j->skeleton == PA_VEC_TREE_SUM) {
    if (j->kind == PA_VEC_INT) j->hv[i] = pa_vec_tree_int((const int64_t *)j->a + j->hat[i], j->hln[i], j->checks, &ok);
    else { double v = pa_vec_tree_real((const double *)j->a + j->hat[i], j->hln[i], j->checks, &ok); memcpy(&j->hv[i], &v, 8); }
    return ok;
  }
  int64_t f = j->from + i * j->slab, t = f + j->slab < j->to ? f + j->slab : j->to;
  return host_range(j, f, (size_t)(t - f), j->r + f * 8);
}
#include "pa68vec_look.h"   /* (V11) the second look */
static int host_range(const host_job *j, int64_t f, size_t m, char *r) {   /* m elements from f on, the results at r; 0 where the kernel gives none */
  const char *a = j->a + f * 8, *b = j->b ? j->b + f * 8 : NULL;
  switch (j->kind) {
    case PA_VEC_REAL: return pa_x_vec_real_op_c(-1, j->checks, j->op, (const double *)a, (const double *)b, j->s, (double *)r, m);
    case PA_VEC_INT: return pa_x_vec_int_op_c(-1, j->checks, j->op, (const int64_t *)a, (const int64_t *)b, j->si, (int64_t *)r, m);
    case PA_VEC_WIDEN: pa_x_vec_convert(-1, 1, a, r, m); return 1;
    case PA_VEC_ENTIER: return pa_x_vec_convert_d(-1, j->op + 1, (const double *)a, (int64_t *)r, m) == (int64_t)m;
  }
  return 0;
}
/* the model's division (5.2) of a computation the device would do whole in tb (the host whole in th; -1 not known), or
   the share split=SHARE gives; asks the pool what a claim would yield now (the claim itself is taken at the run: F4) */
typedef struct { int divide, w, freep, forced; long tag; int64_t k, nsub; double nd, fd, cd, fh, ch, fs, t, tb, th, mv, home, hr, kd, kh; } split_t;
enum { SPLIT_WHOLE = -1 };
static long split_tags;   /* (under split_mu) the tag of a decision's moves in the scheduler's log */
static void split_plan(int i, int kind, int skeleton, const char *a, const char *b, int64_t n, double tb, double th, split_t *sp) {
  pa_vec_device *d = &devices[i]; memset(sp, 0, sizeof *sp);
  sp->forced = split_mode == 2;
  int sum = skeleton == PA_VEC_TREE_SUM, per = skeleton == PA_VEC_MAP2 ? 24 : sum ? 8 : 16;
  int64_t g = d->granule > 0 ? d->granule : 65536;
  /* (the decision and its line under split_mu, and the history read there: sched-check reads the decisions and the
     measured ends of divisions in the order they were made) */
  pthread_mutex_lock(&split_mu); long tag = ++split_tags; sp->tag = tag;
  int c = pa_x_help_idle(); sp->freep = c >= 0; sp->w = c > 0 ? c : 0;
  /* the facts: the device's (its launch, a move's latency; its whole time tb), the host's at w + 1 threads and what of the
     operands lies on the device (it comes home first), the division's own cost; the class's history */
  double lat = pa_vec_get_number(&d->rec, "rate.launch_lat", -1.0), ml = shared_domain[i] ? pa_vec_get_number(&d->rec, "shared.move_lat", 0.0) : 0.0;
  pa_sched_range hw[2] = { { a, (size_t)n * 8, 0 }, { b, b ? (size_t)n * 8 : 0, 0 } };
  /* the moves where the scheduler plans the device: its own line, under its lock, tagged (unified: nothing moves); the
     whole times on either side made again from them, as offer_on makes them */
  double rmove = 0, rhome = 0;   /* (V9e) the result's block, as the collector would give it next: its moves, and to have it at home for the host's part */
  if (shared_domain[i]) { sp->mv = pa_sched_moves_tagged(d, hw, b ? 2 : 1, &sp->home, tag); if (sp->home < 0) sp->home = 0; rmove = result_time(i, skeleton, n, tag, &rhome); }
  sp->tb = tb < 0 ? -1.0 : shared_domain[i] ? (sp->mv >= 0 ? sched_time_mv(i, kind, skeleton, n, sp->mv, rmove) : -1.0) : tb;
  sp->th = th < 0 ? -1.0 : host_time(kind, skeleton, per, n) + sp->home;
  if (!sum) sp->home += rhome;   /* (the whole on the host makes a row of its own; a division's tail is the result's) */
  tb = sp->tb; th = sp->th;
  double tw = have_host ? host_time_w(kind, skeleton, per, n, sp->w + 1) : -1.0;
  sp->fd = lat + (ml > 0 ? ml : 0); sp->fh = help_cost(sp->w); sp->fs = split_cost(i);
  int known = tb >= 0 && th >= 0 && tw >= 0 && lat >= 0 && sp->fh >= 0 && sp->fs >= 0 && sp->mv >= 0;
  sp->kd = corr_of(0, skeleton, kind); sp->kh = corr_of(1, skeleton, kind);
  if (known) {
    /* (the review of X177f, F2) what of the tail lies on the device comes home before the device's part is launched: its
       time an element of the tail (hr) is waited for first, apart from the host's rate */
    sp->cd = (tb - sp->fd) / (double)n * sp->kd;
    sp->ch = tw / (double)n * sp->kh;
    sp->hr = sp->home / (double)n;
    if (sp->cd <= 0 || sp->ch <= 0) known = 0;
  }
  if (sp->forced) sp->nd = split_share * (double)n;
  else if (known) { sp->nd = (sp->ch * (double)n + sp->fh - sp->fd) / (sp->cd + sp->ch); if (sp->nd < 0) sp->nd = 0; if (sp->nd > (double)n) sp->nd = (double)n; }
  if (sp->forced || known) {
    sp->k = sum ? (n > 2 * PIECE_LEAF ? sum_cut(n, sp->nd) : 0) : map_cut(a, g, n, sp->nd);
    /* (the review of X177f, F3) in shared memory a map is cut where the granules of every operand begin (and the result's,
       made with the operand's alignment: offer_divided checks it); where the second operand's granules lie otherwise
       (a trim) there is no such place, and the computation is not divided */
    if (!sum && shared_domain[i] && b && (uintptr_t)b % (uintptr_t)g != (uintptr_t)a % (uintptr_t)g) sp->k = 0;
    if (sum && sp->k > 0 && sp->k < n) split_nodes(0, n, sp->k, n, NULL, NULL, &sp->nsub, NULL, NULL, &(int64_t){ 0 });
    double fd = sum ? (double)sp->nsub * lat + (ml > 0 ? ml : 0) : sp->fd;
    if (known) { double td = fd + sp->cd * (double)sp->k, th2 = sp->fh + sp->ch * (double)(n - sp->k); sp->t = sp->hr * (double)(n - sp->k) + (td > th2 ? td : th2); }
    /* (against the whole on either side by the same corrected rates: the device's whole F_d + c_d n, the host's whole th
       scaled as the host's c_h is) */
    double tbc = sp->fd + (tb - sp->fd) * sp->kd, thc = th * sp->kh;
    sp->divide = sp->k > 0 && sp->k < n && (sp->forced || (known && sp->t + sp->fs < (tbc < thc ? tbc : thc)));
  }
  pa_sched_note("split tag=%ld dev=%d kind=%d skel=%d n=%lld per=%d w=%d free=%d pool=%d forced=%d share=%.17g a=%#lx b=%#lx g=%lld tb=%.17g th=%.17g tw=%.17g mv=%.17g home=%.17g "
                "lat=%.17g ml=%.17g fh=%.17g fs=%.17g kd=%.17g kh=%.17g cd=%.17g ch=%.17g nd=%.17g k=%lld nsub=%lld t=%.17g known=%d -> %s",
                tag, i, kind, skeleton, (long long)n, per, sp->w, sp->freep, pa_x_pool_workers(), sp->forced, split_share, (unsigned long)(uintptr_t)a, (unsigned long)(uintptr_t)b, (long long)g,
                tb, th, tw, sp->mv, sp->home, lat, ml, sp->fh, sp->fs, sp->kd, sp->kh, sp->cd, sp->ch, sp->nd, (long long)sp->k, (long long)sp->nsub, sp->t, known, sp->divide ? "divide" : "whole");
  /* (a decision that keeps the whole: the class's corrections a quarter of the way back to 1, behind the line that read them) */
  if (known && !sp->forced && !sp->divide)
    for (int side = 0; side < 2; side++) { double *c = &split_corr[side][skeleton - 1][kind - 1]; if (*c > 0) *c = 1.0 + (*c - 1.0) * 0.75; }
  pthread_mutex_unlock(&split_mu);
}
/* waits for the device's launches of a divided computation as offer_on and the pieces wait (piece_wait: a late launch sets
   its device aside, what the device has not ended is kept until it has) */
static int64_t offer_divided(int slot, int best, int kind, int op, int skeleton, int checks, const char *a, const char *b, double s, int64_t si,
                             int64_t n, char **out, split_t *sp) {
  pa_vec_device *d = &devices[best]; const pa_vec_backend *be = backend_of[best];
  int sum = skeleton == PA_VEC_TREE_SUM;
  int64_t g = d->granule > 0 ? d->granule : 65536, k = sp->k, nsub = 0, nh = 0, eh = 0;
  int64_t *dat = NULL, *dln = NULL, *hat = NULL, *hln = NULL, *hv = NULL;
  if (sum) {
    eh = (n - k + 8 * (int64_t)(sp->w + 1) - 1) / (8 * (int64_t)(sp->w + 1)); if (eh < PIECE_LEAF) eh = PIECE_LEAF;   /* (eight slabs a participant) */
    split_nodes(0, n, k, eh, NULL, NULL, &nsub, NULL, NULL, &nh);
    dat = malloc((size_t)nsub * 8); dln = malloc((size_t)nsub * 8); hat = malloc((size_t)nh * 8); hln = malloc((size_t)nh * 8); hv = malloc((size_t)nh * 8);
    if (!dat || !dln || !hat || !hln || !hv) { free(dat); free(dln); free(hat); free(hln); free(hv); return SPLIT_WHOLE; }
    nsub = nh = 0; split_nodes(0, n, k, eh, dat, dln, &nsub, hat, hln, &nh);
  }
  size_t rbytes = sum ? (size_t)nsub * 8 : (size_t)n * 8; int sched = shared_domain[best] != 0;
  int how; char *res = result_block(sched ? shared_domain[best] : 1, rbytes, 1, 0, &how);   /* (unified: VEC storage on the host, where the device reaches it) */
  /* (the review of X177f, F3) the result's granules: in shared memory a map whose result lies otherwise than its operands
     in its granules has no cut where the granules of all begin, and is not divided; on the host's memory (unified)
     nothing moves, and the cut is the result's own */
  if (res && !sum && (uintptr_t)res % (uintptr_t)g != (uintptr_t)a % (uintptr_t)g) k = sched ? 0 : map_cut(res, g, n, sp->nd);
  pa_sched_note("split-run tag=%ld res=%#lx k=%lld nsub=%lld nh=%lld eh=%lld", sp->tag, (unsigned long)(uintptr_t)res, (long long)k, (long long)nsub, (long long)nh, (long long)eh);
  if (!res || k <= 0 || k >= n) { free(dat); free(dln); free(hat); free(hln); free(hv); return SPLIT_WHOLE; }
  held_refs[slot][0] = res;
  if (sched) pa_sched_block(res, rbytes, NULL, d, sum ? 3 : 2, how);
  int code = PA_VEC_OK; int64_t failed = -1; int beyond = 0, own_late = 0, ok_all = 1, lost_home = 0;
  /* the host's part, home first: of what of its operands (and a map's result there) lies on the device, only the tail's
     own granules (the review of X177f, F2: the whole unit went home, and the plan below brought the head back) */
  pa_sched_range hw[3] = { { a + k * 8, (size_t)(n - k) * 8, 0 }, { b ? b + k * 8 : NULL, b ? (size_t)(n - k) * 8 : 0, 0 },
                           { sum ? NULL : res + k * 8, sum ? 0 : (size_t)(n - k) * 8, 1 } };
  long hcomp = 0; void *hmark = NULL; int hr = sched ? pa_sched_home_own(hw, 3, &hcomp, &hmark) : 0;
  hr = own_moves_end(best, hmark, hr);
  if (hr == PA_SCHED_LOST) lost_home = 1;
  /* the device's part: planned (its moves, pins), launched.  A sum's cut is a node boundary of PARALLEL's tree, inside a
     granule of the row (the collector's block begins 16 bytes into its granule): that granule is the host's part's (it
     came home with the tail), the plan takes the head's granules below it, and the device's last node reads the few
     elements it has there as the driver moves them */
  size_t head_a = (size_t)k * 8;
  if (sum) { uintptr_t e = ((uintptr_t)a + head_a) / (uintptr_t)g * (uintptr_t)g; head_a = e > (uintptr_t)a ? (size_t)(e - (uintptr_t)a) : 0; }
  pa_sched_range sw[3] = { { head_a ? a : NULL, head_a, 0 }, { b, b ? (size_t)k * 8 : 0, 0 }, { res, sum ? rbytes : (size_t)k * 8, 1 } };
  long comp = 0; int planned = 0, pr = 0; int64_t own = 0;   /* (V9a) what the launches of the device's part take of its own, all of them in flight at once */
  for (int64_t j = 0; sched && j < (sum ? nsub : 1); j++) own += launch_own(best, skeleton, sum ? dln[j] : k);
  int64_t nl = sum ? nsub : 1;
  piece_run *run = calloc((size_t)nl, sizeof *run);
  if (!run || !(run[0].l = calloc(1, sizeof *run[0].l))) code = PA_VEC_REFUSED;   /* (V9e: before the plan, as in offer_on) */
  if (!lost_home && sched && code == PA_VEC_OK) {
    int collected = 0;
    while ((pr = pa_sched_plan_own(d, sw, 3, own, collected, &comp)) == PA_SCHED_COLLECT) { collected = 1; if (may_collect()) layer_collect(); }
    if (pr == PA_SCHED_BEYOND) beyond = 1; else if (pr == PA_SCHED_LOST) code = PA_VEC_LOST; else { planned = 1; run[0].queued = sw[2].renewed; }
  } else if (lost_home) code = PA_VEC_LOST;
  double t0 = now_s();
  for (int64_t j = 0; j < nl && code == PA_VEC_OK && !beyond; j++) {
    piece_run *p = &run[j];
    if (!p->l && !(p->l = calloc(1, sizeof *p->l))) { code = PA_VEC_REFUSED; break; }
    *p->l = (pa_vec_launch){ .skeleton = skeleton, .kind = kind, .op = op, .checks = checks, .a = a, .b = b, .r = sum ? res + j * 8 : res, .s = s, .si = si,
                             .from = sum ? dat[j] : 0, .to = sum ? dat[j] + dln[j] : k, .failed = -1 };
    p->launched = (code = launch_on(be, d, p->l, &p->queued)) == PA_VEC_OK;
  }
  /* the host's part while the device computes: the caller and the idle workers it calls.  The pool's helped computation is
     claimed here, behind the moves home, the plan and its collection (the review of X177f, F4): between the claim and
     the end of its run nothing parks, collects or jumps, and the run ends the claim on every way */
  double h0 = now_s(), h1 = h0; int refused = 0, came = 0;
  if (code == PA_VEC_OK && !beyond) {
    host_job job = { kind, skeleton == PA_VEC_MAP2 ? op : op, skeleton, checks, a, skeleton == PA_VEC_MAP2 ? b : NULL, s, si, res,
                     k, g / 8, n, hat, hln, hv };
    int64_t nslabs = sum ? nh : (n - k + g / 8 - 1) / (g / 8);
    int c = pa_x_help_claim();
    pa_sched_note("split-claim tag=%ld hk=%ld pk=%ld c=%d", sp->tag, hcomp, comp, c);   /* (sched-check: behind its moves home and its plan) */
    int want = sp->w < (c > 0 ? c : 0) ? sp->w : (c > 0 ? c : 0); if (want > nslabs - 1) want = (int)(nslabs - 1);
    came = pa_x_help_run(host_slab, &job, nslabs, want, &refused, c >= 0) - 1;
    h1 = now_s();
    atomic_fetch_add(&split_called, want); atomic_fetch_add(&split_came, came);
  }
  int dev_before = 1;
  for (int64_t j = 0; j < nl; j++) if (run && run[j].launched && __atomic_load_n(&run[j].l->state, __ATOMIC_ACQUIRE) != 2) dev_before = 0;
  /* then the device: waited for (parked), what it has not ended kept for it */
  for (int64_t j = 0; run && j < nl; j++) if (run[j].l || run[j].queued) {
    piece_run *p = &run[j];
    int w = piece_wait(best, p, sum ? dln[j] : k, res, a, b);
    if (w != PA_VEC_OK && code == PA_VEC_OK) code = w;
    own_late |= p->late;
    if (w == PA_VEC_OK && p->l && p->l->failed >= 0 && failed < 0) failed = (sum ? dat[j] : 0) + p->l->failed;
    if (!(w == PA_VEC_OK && p->l && p->l->failed < 0)) ok_all = 0;
    piece_free(best, p);
  }
  double t1 = now_s();
  free(run);
  if (refused && failed < 0) failed = k;   /* (the host's part would not give an element: the library's text does the whole) */
  int whole_ok = code == PA_VEC_OK && !beyond && ok_all && failed < 0;
  if (planned) {
    void *mark = NULL; int dr = pa_sched_plan_own_done(d, sw, 3, own, comp, whole_ok, &mark); dr = own_moves_end(best, mark, dr);
    if (dr == PA_SCHED_LOST) code = PA_VEC_LOST;
  }
  if (pa_vec_verify && whole_ok && code == PA_VEC_OK) code = second_look(best, kind, op, skeleton, checks, a, b, s, si, n, k, res, nsub, dat, dln);
  if (whole_ok && code == PA_VEC_OK && sum) {
    int64_t kd = 0, kh = 0; int ok;
    char *h = NULL;
    if (kind == PA_VEC_INT) { int64_t v = 0; ok = split_combine_int(0, n, k, eh, (const int64_t *)res, &kd, hv, &kh, checks, &v); h = sum_given(slot, best, res, &v, &code); }
    else { double v = 0; ok = split_combine_real(0, n, k, eh, (const double *)res, &kd, (const double *)hv, &kh, checks, &v); h = sum_given(slot, best, res, &v, &code); }
    res = h;
    if (!ok) failed = 0;
  }
  free(dat); free(dln); free(hat); free(hln); free(hv);
  /* the history of the class: the host's side measured, the device's where it ended after the host's (else bounded) */
  if (whole_ok && code == PA_VEC_OK && failed < 0 && !sp->forced && sp->cd > 0 && sp->ch > 0) {
    double lat = pa_vec_get_number(&d->rec, "rate.launch_lat", 0.0), ml = sched ? pa_vec_get_number(&d->rec, "shared.move_lat", 0.0) : 0.0;
    double fd = sum ? (double)nsub * lat + (ml > 0 ? ml : 0) : sp->fd;
    double ph = sp->fh + sp->ch * (double)(n - k), pd = fd + sp->cd * (double)k, mh = h1 - h0, md = t1 - t0;
    pthread_mutex_lock(&split_mu);   /* (held over the line too: the next decision of the class follows it in the log) */
    double *ch = &split_corr[1][skeleton - 1][kind - 1], *cd = &split_corr[0][skeleton - 1][kind - 1];
    double oh = *ch > 0 ? *ch : 1.0, od = *cd > 0 ? *cd : 1.0, nh2 = oh * mh / ph, nd2 = od;
    if (!dev_before) nd2 = od * md / pd; else if (h1 - t0 < pd) nd2 = od * (h1 - t0) / pd;
    nh2 = nh2 < 0.125 ? 0.125 : nh2 > 8 ? 8 : nh2; nd2 = nd2 < 0.125 ? 0.125 : nd2 > 8 ? 8 : nd2;
    *ch = nh2; *cd = nd2;
    pa_sched_note("split-end tag=%ld kind=%d skel=%d n=%lld k=%lld ok=1 history=1 host=%.17g dev=%.17g dev_before=%d bound=%.17g ph=%.17g pd=%.17g corr_h=%.17g corr_d=%.17g came=%d hk=%ld pk=%ld",
                  sp->tag, kind, skeleton, (long long)n, (long long)k, mh, dev_before ? -1.0 : md, dev_before, h1 - t0, ph, pd, nh2, nd2, came, hcomp, comp);
    pthread_mutex_unlock(&split_mu);
  } else pa_sched_note("split-end tag=%ld kind=%d skel=%d n=%lld k=%lld ok=%d history=0 host=%.17g dev=%.17g came=%d hk=%ld pk=%ld", sp->tag, kind, skeleton, (long long)n, (long long)k,
                       whole_ok && code == PA_VEC_OK && failed < 0, h1 - h0, t1 - t0, came, hcomp, comp);
  code = ended_as(best, code, sched, !(whole_ok && code == PA_VEC_OK && failed < 0));
  if (code != PA_VEC_LOST) stress_point();
  if (beyond && code != PA_VEC_LOST) {   /* the head found no room beside what other computations pin: the host does the whole (the scheduler's device only) */
    held_refs[slot][0] = NULL;
    pa_sched_range ow[2] = { { a, (size_t)n * 8, 0 }, { b, b ? (size_t)n * 8 : 0, 0 } }; long ok2 = 0;
    unsigned lost = home_for_host(ow, b ? 2 : 1, &ok2);
    if (lost) { outcome(O_LOST); met_losses(lost, slot); return 0; }
    return outcome(O_BUDGET);
  }
  int64_t r = 0;
  switch (code) {
    case PA_VEC_OK:
      if (failed >= 0) { outcome(O_ELEMENT); break; }
      atomic_fetch_add(&outcomes[O_DIVIDED], 1); atomic_fetch_add(&done_on[best], 1); atomic_fetch_add(&split_runs, 1);
      atomic_fetch_add(&split_dev_elems, k); atomic_fetch_add(&split_host_elems, n - k);
      *out = res; r = 1; break;
    case PA_VEC_REFUSED: outcome(O_REFUSED); break;
    case PA_VEC_BROKEN: set_aside(best, "a computation failed on it"); outcome(O_BROKEN); break;
    case WRONG: outcome(O_WRONG); break;
    case PA_VEC_LATE: outcome(own_late ? O_LATE : O_ASIDE); break;
    case PA_VEC_LOST: default: outcome(O_LOST); met_loss(best, slot); break;
  }
  return r;
}
/* ---- (V9a) the load of a device, where there are several ----
   What a device still has to do: its computations in flight (loops from their choice on, the library's operations), the sum of what the model
   foresaw for each, and since when it has shown no sign of life (the first of them began, or one of them ended).  The load is the greater of
   the two: a sum alone would keep sending loops to a device whose launch does not end, for as long as launch_limit.  Only a launch of the
   device's that was seen to end is a sign of life: an operation that the model left to the host, a refusal and a wait given up say nothing of
   it (the review: a sum that stayed on the host made a device that had hung for a second look alive).  It is a bound, never a
   truth: each one is taken off where its launch is seen to end, where the layer stops waiting for it, and where nothing was launched, in the
   task that added it; a device that hangs is set aside at launch_limit and not asked again.  (V8h) With one device it is kept too: it stands against the host.
   Beside them the buffers of launches by copies on a device the scheduler does not plan (memory of its own): bytes of its budget */
static struct { int n; int64_t sum, alive; } loads[VEC_DEVICES];   /* (nanoseconds) */
static int64_t buffers[VEC_DEVICES];
static _Atomic long load_tag = 1000000000;   /* (a number for the log: a loop's or an operation's; a loop's moves have it and the next) */
static int64_t clock_ns(void) { return (int64_t)(now_s() * 1e9); }
static int64_t load_ns(double t) { return t > 0 ? (int64_t)(fmin(t, 1e6) * 1e9 + 0.5) : 0; }   /* (not known: nothing) */
static int64_t load_quiet(int i, int64_t now) { return loads[i].n ? now - loads[i].alive : 0; }
static void load_on(int i, int64_t ns, int64_t now) { if (!loads[i].n++) loads[i].alive = now; loads[i].sum += ns; }   /* (load_mu held) */
static void load_off(int i, int64_t ns, int64_t own, long tag, int ended) {   /* ended: a launch of it was seen to end on the device */
  pthread_mutex_lock(&load_mu);
  int64_t now = clock_ns();
  loads[i].n--; loads[i].sum -= ns; if (ended) loads[i].alive = now;
  buffers[i] -= own;
  if (tag) pa_sched_note("off tag=%ld dev=%d at=%lld ended=%d", tag, i, (long long)now, ended);
  pthread_mutex_unlock(&load_mu);
}
static void offer_load(int i, double t) {
  pthread_mutex_lock(&load_mu);
  my_offer.on = 1; my_offer.ended = 0; my_offer.dev = i; my_offer.ns = load_ns(t); my_offer.tag = verbose_level >= 2 ? (load_tag += 2) : 0;
  int64_t now = clock_ns(); load_on(i, my_offer.ns, now);
  if (my_offer.tag) pa_sched_note("busy tag=%ld dev=%d ns=%lld at=%lld", my_offer.tag, i, (long long)my_offer.ns, (long long)now);
  pthread_mutex_unlock(&load_mu);
}
static void offer_load_end(void) { if (my_offer.on) { my_offer.on = 0; load_off(my_offer.dev, my_offer.ns, 0, my_offer.tag, my_offer.ended); } }
static int64_t offer_on(int slot, int kind, int op, int skeleton, int checks, const char *a, const char *b, double s, int64_t si, int64_t n, char **out) {
  trigger2();
  if (offload == 2) return outcome(O_NEVER);
  size_t bytes = (size_t)n * 8, rbytes = skeleton == PA_VEC_TREE_SUM ? 8 : bytes;
  int best = -1, why = O_ASIDE, best_ra = 0, best_rb = 0, best_rr = 0, best_cut = 0; double tb = -1;   /* (O_ASIDE: every device was set aside since the program last looked) */
  for (int i = 0; i < ndevices; i++) {
    pa_vec_device *d = &devices[i];
    if (d->set_aside) continue;
    if (why == O_ASIDE) why = O_INEXACT;
    if (!exact_for(d, kind, op)) continue;
    int ra = reach(i, a), rb = b ? reach(i, b) : 1, rr = shared_domain[i] ? 1 : d->unified ? 1 : (d->kinds & PA_VEC_M0) ? 2 : 0;
    if (!ra || !rb || !rr) { if (why < O_UNREACHABLE) why = O_UNREACHABLE; continue; }
    /* (X177d) by granules, as the scheduler counts them: the operands where they lie, the result (not made yet) as a block
       of the collector lies, its elements behind a header of 16 bytes from where its run begins (a result in a size class
       that does not divide a granule may lie across one more: its plan then finds no room, and the host does the work) */
    int64_t gr = d->granule > 0 ? d->granule : 65536;
    int cut = !plan_driver && (granules_of(d, a, bytes) + granules_of(d, b, b ? bytes : 0) + ((int64_t)rbytes + 16 + gr - 1) / gr) * gr > d->budget;
    /* (X177d: else it is cut into pieces) where no two pieces fit, a device the scheduler plans is given the whole: its plan
       finds no room and sends the operands home first, and the host does the work (X177c's way: not by the host's faults) */
    if (cut && !piece_fits(d, skeleton, (b ? 2 : 1) + (skeleton == PA_VEC_TREE_SUM ? 0 : 1))) {
      if (!shared_domain[i]) { if (why < O_BUDGET) why = O_BUDGET; continue; }
      cut = 0;
    }
    double t = shared_domain[i] && !plan_driver && ra == 1 && rb == 1 && rr == 1 ? sched_time(i, kind, skeleton, n, a, b)   /* (X177c) */
                                                                                  : device_time(i, kind, skeleton, n, a, ra, b, rb, rr);
    if (offload == 0 && t < 0) { if (why < O_UNKNOWN) why = O_UNKNOWN; continue; }
    if (best < 0 || (t >= 0 && (tb < 0 || t < tb))) { best = i; tb = t; best_ra = ra; best_rb = rb; best_rr = rr; best_cut = cut; }
  }
  if (best < 0) return outcome(why);
  int room = room_on(best); if (room != ROOM) return outcome(room == ROOM_ASIDE ? O_ASIDE : O_REFUSED);
  offer_load(best, tb);   /* (V9a) taken off where the offer ends (offer_counted) */
  /* (X177f) a computation the scheduler plans whole on the device may be divided with the host */
  int divisible = split_mode != 1 && !best_cut && !plan_driver && best_ra == 1 && best_rb == 1 && best_rr == 1 && (shared_domain[best] || devices[best].unified);
  if (offload == 0) {
    int per = skeleton == PA_VEC_MAP2 ? 24 : skeleton == PA_VEC_TREE_SUM ? 8 : 16;
    double th = have_host ? host_time(kind, skeleton, per, n) : -1.0;
    if (th < 0 && !(divisible && split_mode == 2)) return outcome(O_UNKNOWN);
    pa_sched_range hw[2] = { { a, bytes, 0 }, { b, b ? bytes : 0, 0 } };
    if (th >= 0 && shared_domain[best] && !plan_driver) { double home = 0; (void)pa_sched_moves(&devices[best], hw, b ? 2 : 1, &home); if (home > 0) th += home; }   /* (X177c: the host's part brought home first) */
    if (divisible && (split_mode == 2 || (tb >= 0 && th >= 0))) {
      split_t sp; split_plan(best, kind, skeleton, a, b, n, tb, th, &sp);
      if (sp.divide) { int64_t r = offer_divided(slot, best, kind, op, skeleton, checks, a, b, s, si, n, out, &sp); if (r != SPLIT_WHOLE) return r; }
    }
    if (th < 0) return outcome(O_UNKNOWN);
    if (!(tb * margin < th)) {
      if (!plan_driver) { long k = 0; met_losses(home_for_host(hw, b ? 2 : 1, &k), -1); }   /* (X177c) what lies on a device comes home by prefetches, not by the host's faults */
      return outcome(O_HOST);
    }
  }
  if (offload == 1 && divisible && split_mode == 2) {   /* (X177f) split=SHARE: divided whatever the model says */
    split_t sp; split_plan(best, kind, skeleton, a, b, n, tb, -1.0, &sp);
    if (sp.divide) { int64_t r = offer_divided(slot, best, kind, op, skeleton, checks, a, b, s, si, n, out, &sp); if (r != SPLIT_WHOLE) return r; }
  }
  if (best_cut) return offer_pieces(slot, best, kind, op, skeleton, checks, a, b, s, si, n, out, best_ra, best_rb, best_rr);   /* (X177d) */
  pa_vec_device *d = &devices[best]; const pa_vec_backend *be = backend_of[best];
  /* the result: where the device writes it (its shared memory), else VEC storage on the host (domain 1) */
  int how = PA_BLOCK_NEW; char *res = best_rr == 1 && shared_domain[best] ? result_block(shared_domain[best], rbytes, 1, 0, &how) : NULL;
  if (!res && best_rr == 1 && shared_domain[best]) { if (!(d->kinds & PA_VEC_M0)) return outcome(O_REFUSED); best_rr = 2; }
  if (!res) res = result_block(1, rbytes, 1, 0, &how);
  if (!res) return outcome(O_REFUSED);
  held_refs[slot][0] = res;
  stress_point();
  /* (X177c) the plan: the result a unit of its own; evictions, prefetches and pins before the launch; a collection first
     where the device is full and the domain has taken memory since the last one (the offer is a safepoint) */
  long comp = 0; int planned = 0; int64_t own = 0;
  pa_sched_range sw[3] = { { a, bytes, 0 }, { b, b ? bytes : 0, 0 }, { res, rbytes, 1 } };
  /* (review of X172d, F1, F2) the record on the heap; (V9e) before the plan: one that took the result's pages to the device without their contents has
     queued something */
  pa_vec_launch *l = calloc(1, sizeof *l);
  if (!l) { held_refs[slot][0] = NULL; return outcome(O_REFUSED); }
  if (shared_domain[best] && !plan_driver && best_rr == 1 && pa68_gc_domain_of(res) == shared_domain[best]) {
    pa_sched_block(res, rbytes, NULL, d, skeleton == PA_VEC_TREE_SUM ? 3 : 2, how);   /* (3: a sum's value, which the layer reads once and the
                                                                                  program never holds: the second review of X177b+c, N1) */
    int collected = 0, pr;
    own = (best_ra == 2 ? own_round((int64_t)bytes) : 0) + (b && best_rb == 2 ? own_round((int64_t)bytes) : 0) + launch_own(best, skeleton, n);   /* (V9a: what it takes of the device's own: granules make room for it) */
    while ((pr = pa_sched_plan_own(d, sw, 3, own, collected, &comp)) == PA_SCHED_COLLECT) { collected = 1; if (may_collect()) { layer_collect(); } }
    if (pr == PA_SCHED_BEYOND) {   /* (the host does it: what of the operands lies on the device comes home first) */
      held_refs[slot][0] = NULL; free(l);
      met_losses(home_for_host(sw, 2, &comp), slot);
      return outcome(O_BUDGET);
    }
    if (pr == PA_SCHED_LOST) { free(l); outcome(O_LOST); met_loss(best, slot); return 0; }
    planned = 1;
  }
  void *ba = NULL, *bb = NULL, *br = NULL; int code = PA_VEC_OK;
  if (best_ra == 2 && !(ba = be->dev_alloc(d, bytes))) code = PA_VEC_REFUSED;
  if (code == PA_VEC_OK && b && best_rb == 2 && !(bb = be->dev_alloc(d, bytes))) code = PA_VEC_REFUSED;
  if (code == PA_VEC_OK && best_rr == 2 && !(br = be->dev_alloc(d, rbytes))) code = PA_VEC_REFUSED;
  /* the result's copy home (memory of its own) is the launch's last step */
  *l = (pa_vec_launch){ .skeleton = skeleton, .kind = kind, .op = op, .checks = checks, .a = ba ? ba : a, .b = bb ? bb : b,
                               .r = br ? br : res, .s = s, .si = si, .from = 0, .to = n, .out = br ? res : NULL, .out_src = br,
                               .out_n = br ? rbytes : 0, .failed = -1, .state = 0 };
  int queued = sw[2].renewed, launched = 0, w = PA_VEC_OK, gave = WAIT_ON;
  if (code == PA_VEC_OK && ba) queued |= (code = be->copy(d, ba, a, bytes, 1)) == PA_VEC_OK;
  if (code == PA_VEC_OK && bb) queued |= (code = be->copy(d, bb, b, bytes, 1)) == PA_VEC_OK;
  if (code == PA_VEC_OK) launched = (code = launch_on(be, d, l, &queued)) == PA_VEC_OK;
  if (launched) {
    /* (F3) the limit counts the launch's own work: from when the device begins it; while it waits behind other work it
       waits, unless the device is set aside meanwhile (another offer's work did not end) or does not come to it (X298: launch_watch) */
    atomic_fetch_add(&waiting, 1); pa_x_wait_begin();
    launch_watch watch = watch_from(best);
    while (gave == WAIT_ON && (w = be->wait(d, LOOK, l)) == PA_VEC_LATE) gave = watch_look(&watch, l);
    if (w == PA_VEC_OK) seen_to_end(best, l);
    (void)launch_took(best, 0.0);
    pa_x_wait_end(); atomic_fetch_sub(&waiting, 1);
    if (w != PA_VEC_LATE) my_offer.ended = 1;   /* (V9a) */
    code = w;
  }
  /* what the device has not been seen to end (a late launch, copies queued before a refusal or a failure) keeps its record,
     buffers and blocks until it has (F1, F2); everything else is given back now */
  int ended = !queued || (launched && w == PA_VEC_OK);
  if (!ended) { keep_pending((pending_launch){ l, best, launched, ba, bb, br }, res, (void *)a, (void *)b); l = NULL; ba = bb = br = NULL; }
  int64_t r = 0, failed = l ? l->failed : -1;
  if (l) free(l);
  be->dev_free(d, ba); be->dev_free(d, bb); be->dev_free(d, br);
  void *mark = NULL; int dr = planned ? pa_sched_plan_own_done(d, sw, 3, own, comp, code == PA_VEC_OK && failed < 0, &mark) : 0;   /* (X177c) unpinned; returns, advice: the moves home waited for */
  dr = own_moves_end(best, mark, dr);
  if (dr == PA_SCHED_LOST) code = PA_VEC_LOST;   /* (a move home met the lost device: D89, and the host does the work) */
  if (code == PA_VEC_OK && failed < 0 && skeleton == PA_VEC_TREE_SUM) { char v[8]; memcpy(v, res, 8); res = sum_given(slot, best, res, v, &code); }
  if (pa_vec_verify && code == PA_VEC_OK && failed < 0) { int64_t at0 = 0; code = second_look(best, kind, op, skeleton, checks, a, b, s, si, n, n, res, 1, &at0, &n); }
  /* (a sum's value counts only where the driver was asked behind the read of it) */
  code = ended_as(best, code, shared_domain[best] && (best_ra == 1 || (b && best_rb == 1) || (best_rr == 1 && skeleton != PA_VEC_TREE_SUM)), code != PA_VEC_OK || failed >= 0);
  if (code != PA_VEC_LOST) stress_point();   /* (a lost device collects by itself: met_loss) */
  switch (code) {
    case PA_VEC_OK:
      if (failed >= 0) { outcome(O_ELEMENT); break; }
      atomic_fetch_add(&outcomes[O_DONE], 1); atomic_fetch_add(&done_on[best], 1); *out = res; r = 1; break;
    case PA_VEC_REFUSED: outcome(O_REFUSED); break;
    case PA_VEC_BROKEN: set_aside(best, "a computation failed on it"); outcome(O_BROKEN); break;
    case WRONG: outcome(O_WRONG); break;
    case PA_VEC_LATE:
      if (gave == WAIT_BEHIND) { outcome(O_ASIDE); break; }   /* (another offer's work did not end; this one's had not begun) */
      { set_aside_late(best, "a computation", n, "elements", gave); outcome(O_LATE);
        /* (V9a) the host reads the operands now: they come home by moves whose end is seen, beside the launch (move_home), as for any other work of
           the host's.  Taken by its faults alone they stayed believed on the device, and a loss that the late launch ends with took them for lost */
        if (planned) { long k = 0; met_losses(home_for_host(sw, 2, &k), slot); }
        break; }
    case PA_VEC_LOST: default: outcome(O_LOST); met_loss(best, slot); break;
  }
  return r;
}
/* (X196) the offers begun and not returned: the scheduler's log says at its end how many were in flight, where sched-check
   accepts computations that the end left unfinished (a future nobody awaits computes on); where none was, every one ended.
   Counted only where the log is written (PA68_VEC_VERBOSE=2): no cost elsewhere */
static _Atomic long in_flight;
long pa_vec_offers_in_flight(void) { return atomic_load(&in_flight); }
static int64_t offer_counted(int kind, int op, int checks, const char *a, const char *b, double s, int64_t si, int64_t n, char **out);
int64_t pa_x_vec_offer(int kind, int op, int checks, const char *a, const char *b, double s, int64_t si, int64_t n, char **out) {
  KEEP_ERRNO;
  if (verbose_level < 2) return offer_counted(kind, op, checks, a, b, s, si, n, out);
  atomic_fetch_add(&in_flight, 1);
  int64_t r = offer_counted(kind, op, checks, a, b, s, si, n, out);
  atomic_fetch_sub(&in_flight, 1);
  return r;
}
static int64_t offer_counted(int kind, int op, int checks, const char *a, const char *b, double s, int64_t si, int64_t n, char **out) {
  if (!atomic_load(&adopted) || n <= 0) return 0;
  reap();
  int skeleton = op == PA_VEC_SUM ? PA_VEC_TREE_SUM : (kind == PA_VEC_REAL || kind == PA_VEC_INT) && op >= 1 && op <= 4 ? PA_VEC_MAP2
                 : (kind == PA_VEC_REAL || kind == PA_VEC_INT) && op >= 5 && op <= 9 ? PA_VEC_MAP_SCALAR : PA_VEC_MAP1;
  if (skeleton != PA_VEC_MAP2) b = NULL;
  if (pa68_gc_domain_of(a) < 1 && (!b || pa68_gc_domain_of(b) < 1)) return outcome(O_NOT_VEC);
  if (!plan_driver && pa68_gc_domain_of(a) == 1) pa_sched_offered_on_host(a);   /* (X177c) a site that learns: its block on the host offered */
  if (!plan_driver && b && pa68_gc_domain_of(b) == 1) pa_sched_offered_on_host(b);
  if (atomic_load(&pa_calls_beside) > 0) return outcome(O_BESIDE);
  int slot = my_slot_index(); if (slot < 0) return outcome(O_REFUSED);
  held_refs[slot][1] = (void *)a; held_refs[slot][2] = (void *)b;   /* (the operands, held from here: a collection may come at the stress points) */
  stress_point();
  int64_t r = offer_on(slot, kind, op, skeleton, checks, a, b, s, si, n, out);
  met_losses(told_and_unmet(), -1);   /* (the result, held still, and the operands count: the program or the host reads them next) */
  offer_load_end();
  stress_point();
  held_refs[slot][0] = held_refs[slot][1] = held_refs[slot][2] = NULL;
  return r;
}
/* ---- (V7b) the bodies of DPAR FOR loops (plan/vec/v7_design.md 4.1 to 4.4, 5.2) ----
   A loop whose body DEVSUBSET found eligible has an entry where the program is compiled with --vec (pa_vecbody).  Its
   result row lies in the shared domain of a device that runs bodies (pa_x_vec_new_row_d); the pool measures what an
   iteration costs the host (also with one worker) and offers the rest (pa_x_vec_body).  A device runs a body where it
   has its text (V7c, V7d) or, the sim's host form (sim.bodies = host), the host's routine over the device's view of
   the rows; where the formats the body needs are verified on it; where every captured row and the result lie within one
   block it reaches (4.4: a row whose descriptor reaches further, as one a foreign call built, is not launched); and by
   the model (the host's measured cost scaled by the profile's mix at the two sides' rates) or offload=always.  The
   scheduler plans the working set (the rows read, the result's part written) and the log names the launch (body k=);
   the creator waits parked.
   (V8a) An iteration the device would not give is marked, and the host computes the marked ones alone, in their order,
   writing over what the device wrote there: the outcome, the failure and which one it is, are the host's (an iteration
   that is not marked has the host's value, so none of them failed).  More of them than a launch has room for: the host
   computes everything from the least mark on (what stands before it is the device's).  In shared memory the granules of
   the result that the host is to write come home first (bring_marked): a device lost meanwhile is met there, while the
   loop can still be computed again whole.  How large a part of a loop came back is kept with the loop (below), and the
   model adds its cost to the device's side.
   (The review of V7b, F2, F3) A launch the layer gives up (late, or set aside while it waited) keeps everything it reads
   until the device has ended it: its record and its copy of the argument record (the launch's block), the blocks of the
   captured rows and the result row (in a root: keep_body), as X172d keeps an offer's; the frames it reads by name are
   static storage (the standard environment's constants: DEVSUBSET reads no slot of an activation, the static link is
   stored and never read).  And it never writes into a row the program holds: the program is given a row of the host's
   (host_row: the first chunk's elements copied), into which the host computes the rest, and the old row is the
   launch's.  (V9a) Where the old row lies in the device's shared memory the first chunk's elements lie there as well: they are not read from a device that
   has not answered, and the host computes the whole loop again (-1).  A device lost during the offer: the program is given a row of the host's and the host computes the whole
   loop again (-1): the bodies are pure, so D88's fallback holds for the loop's own result, which is no value the program
   held before the loop ended (the coordinator's reading of D89); a captured row that lay only on the lost device ends
   the program as D89 says (met_loss) */
enum { B_DONE, B_MARKED, B_FLAG, B_NO_RUNNER, B_INEXACT, B_UNREACHABLE, B_UNKNOWN, B_HOST, B_NEVER, B_BUDGET, B_REFUSED, B_BROKEN, B_LATE, B_ASIDE,
       B_LOST, B_FIELDS, B_NO_TEXT, B_TEXT, B_PLACES, B_BUSY, B_LONG, B_N };
static const char *const body_names[B_N] = {
  "done on a device", "done but for marked iterations", "given back by the flag", "no device runs bodies", "no device does it exactly", "a row no device reaches",
  "a rate not known", "the model chose the host", "offload=never", "beyond the budget", "memory refused",
  "a device failed", "a device did not end in time", "its device was set aside while it waited", "a device was lost",
  "more captures than a launch takes", "no device takes its text", "a text the driver did not take", "places the layer refused",
  "a text not loaded on a busy device", "longer than a launch may take there" };
static _Atomic long loops_divided, loops_parts;   /* (V9b) the loops divided among devices, and into how many parts in all */
static _Atomic long body_outcomes[B_N], body_iterations_device, body_iterations_redone, body_shared_results, body_host_rows;
static int body_outcome(int o) { atomic_fetch_add(&body_outcomes[o], 1); return 0; }
/* (V7c) what device i takes of a body: PA_VECBODY_ELIGIBLE its host routine over the device's view (the sim's host form),
   PA_VECBODY_OPENCLC its OpenCL C text (the sim's openclc and strict forms, OpenCL), PA_VECBODY_PTX its PTX text (V7d, CUDA) */
static int runner_of(int i) {
  if (!strcmp(devices[i].library, "sim")) {
    const char *b = pa_vec_get_text(&devices[i].rec, "sim.bodies", "none");
    return !strcmp(b, "host") ? PA_VECBODY_ELIGIBLE : !strcmp(b, "openclc") || !strcmp(b, "strict") ? PA_VECBODY_OPENCLC : 0;
  }
  int ocl = !strcmp(devices[i].library, "opencl");
  return !ocl && strcmp(devices[i].library, "cuda") ? 0 : no_code(&devices[i], code_keys[ocl]) ? 0 : ocl ? PA_VECBODY_OPENCLC : PA_VECBODY_PTX;
}
static int device_runner[VEC_DEVICES];   /* (V8h: read once, by body_runners_read, before anything asks: a loop's choice asks for it many times) */
static void body_runners_read(void) { for (int i = 0; i < ndevices; i++) device_runner[i] = runner_of(i); }
static int body_runner(int i) { return device_runner[i]; }
static int runs_bodies(int i) { return body_runner(i) != 0; }
static int body_exact(const pa_vec_device *d, int need) {   /* one of the bits of a body's needs (pa_vecbody), verified */
  return need == PA_VECNEED_BINARY64 ? verified(d, "binary64", "native")
       : need == PA_VECNEED_BINARY32 ? verified(d, "binary32.denormals", "yes") && verified(d, "binary32.div", "correct") && verified(d, "binary32.round", "nearest") && verified(d, "binary32.contract", "no")
       : verified(d, need == PA_VECNEED_SQRT64 ? "binary64.sqrt" : "binary32.sqrt", "correct");
}
/* what a device does for bodies, worked out once from its record (a key is found by a walk over the keys, and the two
   answers above ask a dozen: some hundreds of nanoseconds a loop otherwise): 0 not yet, else 1, and 2 it runs bodies, 4
   binary64 exact, 8 binary32 exact, 16 it takes the OpenCL C text, 32 the PTX text, 64 and 128 the square roots of binary64 and of
   binary32 exact.  The record does not change once the devices are published */
static _Atomic int body_caps[VEC_DEVICES];
static int body_caps_of(int i) {
  int c = atomic_load_explicit(&body_caps[i], memory_order_relaxed);
  if (!c) {
    c = 1 | (runs_bodies(i) ? 2 : 0) | (body_exact(&devices[i], PA_VECNEED_BINARY64) ? 4 : 0) | (body_exact(&devices[i], PA_VECNEED_BINARY32) ? 8 : 0)
        | (body_runner(i) == PA_VECBODY_OPENCLC ? 16 : 0) | (body_runner(i) == PA_VECBODY_PTX ? 32 : 0)
        | (body_exact(&devices[i], PA_VECNEED_SQRT64) ? 64 : 0) | (body_exact(&devices[i], PA_VECNEED_SQRT32) ? 128 : 0);
    atomic_store_explicit(&body_caps[i], c, memory_order_relaxed);
  }
  return c;
}
static int body_formats(int i) { int c = body_caps_of(i); return ((c >> 2) & 3) | ((c >> 4) & 12); }   /* (the bits of a body's needs that the device does exactly) */
static int body_fits(int i, const pa_vecbody *e, int any) {   /* the device runs bodies (any: whatever their texts and formats), or this one:
                                                                (V7c) with the text it takes, in the formats it needs, exactly */
  int c = body_caps_of(i);
  if (!(c & 2)) return 0;
  if (any == 1) return 1;
  if (!(c & 48) && e->format != PA_VECBODY_FORMAT) return 0;   /* (V8g) put together for a launch: only its texts can run */
  if ((c & 16) && !(e->openclc && e->openclc_bytes > 0)) return 0;
  if ((c & 32) && !(e->ptx && e->ptx_bytes > 0)) return 0;
  return any == 2 || !(e->needs & ~body_formats(i));
}
/* the elements of a captured row from its descriptor, the runtime's row of dims dimensions {data, off, lw[dims], up[dims],
   st[dims]} (doc/cabi.md; V7b read (lw, up, st) a dimension, right for one dimension only: the review of V7c, F3): the bytes
   [*lo, *lo + *n), 0 bytes where it has none; 0 where its bounds and strides reach beyond the address space */
static int row_range(const char *desc, int dims, int width, const char **lo, int64_t *n) {
  const char *data; int64_t off; memcpy(&data, desc, 8); memcpy(&off, desc + 8, 8);
  int64_t least = 0, most = 0;
  for (int d = 0; d < dims; d++) {
    int64_t lw, up, st, span; memcpy(&lw, desc + 16 + 8 * d, 8); memcpy(&up, desc + 16 + 8 * (dims + d), 8); memcpy(&st, desc + 16 + 8 * (2 * dims + d), 8);
    if (up < lw) { *lo = NULL; *n = 0; return 1; }
    if (__builtin_sub_overflow(up, lw, &span) || __builtin_mul_overflow(span, st, &span)) return 0;
    if (span < 0) { if (__builtin_add_overflow(least, span, &least)) return 0; } else if (__builtin_add_overflow(most, span, &most)) return 0;
  }
  int64_t base, bytes;
  if (__builtin_add_overflow((int64_t)(intptr_t)data, off, &base) || __builtin_add_overflow(base, least, &base)) return 0;
  if (__builtin_sub_overflow(most, least, &bytes) || __builtin_add_overflow(bytes, (int64_t)width, &bytes)) return 0;
  *lo = (const char *)(intptr_t)base; *n = bytes; return 1;
}
/* (4.4, V9a) the domain of the collector's block that holds [p, p + n) whole: 0 the heap's, NO_BLOCK where none does, NO_BYTES where n is 0 */
#define NO_BLOCK (-1)
#define NO_BYTES (-2)
static int32_t domain_whole(const char *p, int64_t n) {
  if (n <= 0) return NO_BYTES;
  uintptr_t st[2];
  if (!pa68_gc_block_storage((uintptr_t)p, st)) return NO_BLOCK;
  if ((uintptr_t)p < st[0] || (uintptr_t)n > st[1] || (uintptr_t)p - st[0] > st[1] - (uintptr_t)n) return NO_BLOCK;
  return pa68_gc_domain_of(p);
}
/* how device i takes a loop whose ranges lie in the domains dom[0..n): where they lie, all of them, in its shared memory (or on the host's
   memory, where it works on that); by copies, where it takes a text of the body's and has memory of its own (V7c; (V9a) a device with shared
   memory too, for ranges in any block of the collector: a row below min_shared, a row of the heap, one of another device's domain); not at all */
enum { WAY_NONE, WAY_PLACE, WAY_COPIES };
static int body_way(int i, const int32_t *dom, int n) {
  int there = 1, texted = body_caps_of(i) & 48;
  for (int k = 0; k < n; k++) if (dom[k] == NO_BLOCK) return WAY_NONE; else if (dom[k] != NO_BYTES && dom[k] != shared_domain[i]) there = 0;
  const int copies = texted && (devices[i].kinds & PA_VEC_M0);
  if (!shared_domain[i]) return copies ? WAY_COPIES : devices[i].unified ? WAY_PLACE : WAY_NONE;
  return there ? WAY_PLACE : copies ? WAY_COPIES : WAY_NONE;
}
/* the time of n iterations on device i: its launch, the moves (mv), and the iterations at the profile's mix; -1 not known.  (V8b) An operation of 128
   bits is more operations on a device than on the host: those count at the device's rates alone.  (V9a) The profile is one pass, an inner loop counted
   once however often it turns.  So for a body with a loop of its own the host's measured time of an iteration says how much it does: the mix's time at
   the device's rates, scaled by that over the mix's time at the host's (without it a loop of 100 000 steps an iteration was taken for one step's,
   0.07 ms foreseen for a launch of 16).  For any other body the count is all there is to do, and the host's time says something else: how well its code
   for the loop goes (three to eight times the rates' for simple loops), which is no affair of the device's */
typedef struct { double lat, bw, b64, b32, i64, conv, cin, cout, build; } body_rates;   /* (seconds, operations and bytes a second, and seconds a kilobyte of a text; -1 not known) */
static body_rates device_rates[VEC_DEVICES], host_body;   /* (read once, where the layer is adopted: a loop that every device declines asks for all of them, and a name looked up in a record costs a thousand instructions) */
static body_rates model_rates(const pa_vec_record *r) {
  return (body_rates){ rate_of(r, "rate.launch_lat"), rate_of(r, "rate.device_bw"), rate_of(r, "rate.binary64"), rate_of(r, "rate.binary32"), rate_of(r, "rate.int64"), rate_of(r, "rate.conversion"),
                       rate_of(r, "rate.copy_in_bw"), rate_of(r, "rate.copy_out_bw"), rate_of(r, "rate.build") };
}
static double mix_time(const body_rates *r, const pa_vecprofile *p, int device) {
  double t = 0;
  struct { int32_t ops; double rate; } c[4] = { { p->binary64, r->b64 }, { p->binary32, r->b32 }, { p->integer + p->branches + (device ? PA_VECPROF_EMULATED(p) : 0), r->i64 }, { p->conversions, r->conv } };
  for (int k = 0; k < 4; k++) if (c[k].ops > 0) { if (c[k].rate <= 0) return -1.0; t += (double)c[k].ops / c[k].rate; }
  if (r->bw <= 0) return -1.0;
  double mem = (double)(p->read_bytes + p->written_bytes) / r->bw;
  return mem > t ? mem : t;
}
/* the host's time for one pass, compiled, on one thread: one operation behind the other, at the rates `pa68devices --measure host` finds of a chain of
   each kind; where they are not known, an operation a nanosecond and ten bytes in one */
static int host_mix_known(const pa_vecprofile *p) { return have_host && mix_time(&host_body, p, 0) > 0; }
static void body_rates_read(void) {
  for (int i = 0; i < ndevices; i++) {
    device_rates[i] = model_rates(&devices[i].rec); double *b = &device_rates[i].build;   /* (V8h3: 0 for a device that takes no text, and for a simulated one whose record says nothing) */
    if (!(body_runner(i) & (PA_VECBODY_OPENCLC | PA_VECBODY_PTX))) *b = 0; else if (*b < 0) *b = strcmp(devices[i].library, "sim") ? PA_LEARN_BUILD_START : 0;
  }
  host_body = model_rates(&host_rates);
}
static double host_mix(const pa_vecprofile *p) {
  if (host_mix_known(p)) return mix_time(&host_body, p, 0);
  double t;
  t = (double)(p->binary64 + p->binary32 + p->integer + p->branches + p->conversions) * 1e-9;
  double mem = (double)(p->read_bytes + p->written_bytes) * 1e-10; return mem > t ? mem : t;
}
static double body_each(int i, const pa_vecbody *dev, double ns_each) {   /* one iteration among many (seconds), -1 not known */
  double dm = mix_time(&device_rates[i], dev->profile, 1), hm = dm >= 0 && dev->profile->flags & 1 ? host_mix(dev->profile) : 0;
  return hm > 0 && ns_each > 0 ? ns_each * 1e-9 * dm / hm : dm;
}
static double body_time(int i, int64_t n, double each, double ns_each) {   /* of so many iterations, without what stands before the launch; each: body_each's */
  double lat = device_rates[i].lat; if (lat < 0 || each < 0) return -1.0;
  return lat + pa_vec_iterations_time(n, each, ns_each * 1e-9);   /* (V8g) */
}
/* ---- (V8h) what a loop has learnt from its turns ----
   For every loop, at every size, the factor between what a turn took and what the model had foreseen, for the host and for every device by each of its two
   ways: the rules are pa68vec_learn.h's.  A turn is the time from the offer of the rest to the end of the loop's join, whoever had the rest: the launch, the
   iterations, the marked ones that came back, their way home and what the host made of them.  What stood before it is taken off as it was (the wait
   behind other launches, a text's build) or as it was foreseen (the moves of the rows, which the choice counts by itself).

   The host's workers are shared by the loops that the pool computes at the same time.  The choice counts those there are; the end of a turn counts
   those there were on average, so a turn that others joined teaches what it would have taken alone.

   Written under load_mu alone, so that the order of the log's lines is the order in which the table changed */
#define LEARNT 4096   /* a power of two: loops by their sizes and sides */
static pa_learnt learnt_at[LEARNT];
static const pa_learn_table learnt = { learnt_at, LEARNT };
static int host_loops; static int64_t host_sum, host_since;   /* the loops that the pool computes now, their number summed over time (nanoseconds), and until when */
/* A loop is counted from its choice to pa_x_vec_turn behind its join, and its creator comes there whatever the loop does: a failure of an iteration, a cancellation and the end of the stack
   unwind inside the join (run_task), what the creator itself meets is raised behind it (joined), memory refused ends the program, and a body holds no jump out of itself.  The child of a fork,
   which lacks the threads of the other loops, asks no device any more, so nothing there reads the count (X289).  One thing leaves a loop in the middle: an input of a session that ends while its
   loop is waited for, by the callback of a thread of a C library, which the wait serves, and which fails or stops.  The main thread's loops go with the input's frames (pa_x_vec_left) */
static __thread int own_loops;   /* those this thread has begun */
static _Atomic long asked_again;
/* the build of a loop's text for a device: seconds a kilobyte at first, by its record or the start value (the simulated device builds for nothing where its record says
   nothing: its texts go through a C compiler, which says nothing of a driver's), and what its own builds took over that */
static pa_learn_builder builders[VEC_DEVICES]; static _Atomic long builds_put_off;
static double build_start(int i) {
  return device_rates[i].build;
}
static int64_t text_bytes(int i, const pa_vecbody *e) { return body_runner(i) == PA_VECBODY_PTX ? e->ptx_bytes : e->openclc_bytes; }
typedef struct { int64_t on; const void *entry, *loop; pa_learnt *noted; int64_t count, sum, since, sign; double k, foreseen, off, modelled, marked; long tag; int side, tried; } turn_record;   /* on: 1 a device's, 2 the host's, 3 the host's of a loop that nothing is learnt from (its end alone is told); since: when the choice was made */
_Static_assert(sizeof(turn_record) <= PA_VEC_TURN_ROOM, "a loop's turn has its room in the pool's frame");
static int host_again; static __thread struct loop_given *loop_notes; static void notes_left(int64_t now);   /* (V11: rt/c/pa68vec_look_loops.h) */
static void host_tick(int64_t now) { host_sum += (host_loops + host_again) * (now - host_since); host_since = now; }
static double sim_says(const char *key) { for (int i = 0; i < ndevices; i++) { double v = pa_vec_get_number(&devices[i].rec, key, -1.0); if (v >= 0) return v; } return -1.0; }   /* (-1: no record says it) */
void pa_x_vec_turn(void *turn, int64_t from, int64_t to, int64_t stood, int ok) {
  if (forked) return;   /* (X289: the loop began before the fork) */
  turn_record *r = turn; if (r->side == PA_LEARN_HOST) from = r->since;   /* (the host's begins with the choice) */
  double took = (double)(to - from - stood) * 1e-9, loops = 1, workers = (double)pa_x_pool_workers();
  pthread_mutex_lock(&load_mu); int64_t now = 0;
  if (r->side == PA_LEARN_HOST) {
    now = to; host_tick(now); host_loops--; own_loops--;
    if (now > r->since) loops = (double)(host_sum - r->sum) / (double)(now - r->since);
    if (!(loops > 1) || sim_clock) loops = 1;
  }
  if (sim_clock) {   /* (the host's: all its iterations.  What no record says is as it was foreseen, and marks cost the host nothing) */
    double each = sim_says("sim.host_each"), mark = sim_says("sim.host_mark");
    if (r->side != PA_LEARN_HOST) { r->off = 0; if (from > r->since) r->modelled = 0; }   /* (a turn that begins behind the launch has not the launch in it) */
    took = r->off + (r->side != PA_LEARN_HOST ? r->modelled + (mark > 0 ? r->marked * mark / workers : 0) : each >= 0 ? r->marked * each / workers : r->foreseen);
  }
  double left = took - r->off; if (left < took / 16) left = took / 16;
  int told = ok && r->on < 3; if (told) pa_learn_turn_at(&learnt, r->noted, r->entry, r->loop, r->count, r->side, r->k, r->foreseen * loops, left, r->tried);
  if (told && r->side == PA_LEARN_DIVIDED) pa_learn_divided(&learnt, r->entry, r->count, r->sign);
  if (r->tag) pa_sched_note("turn tag=%ld from=%lld at=%lld stood=%lld now=%lld clock=%s side=%d ok=%d told=%d loops=%.17g foreseen=%.17g whole=%.17g off=%.17g took=%.17g", r->tag, (long long)from, (long long)to, (long long)stood, (long long)now, sim_clock ? "sim" : "real", r->side, ok, told, loops, r->foreseen * loops, took, r->off, left);
  pthread_mutex_unlock(&load_mu);
}
/* the main thread, behind an input of a session that did not come to its end: none of its loops comes to pa_x_vec_turn */
void pa_x_vec_left(void) {
  if (forked || (!own_loops && !loop_notes)) return;   /* (X289: a loop's end there, of one that began before the fork, takes nothing off) */
  pthread_mutex_lock(&load_mu); const int64_t now = clock_ns(); host_tick(now); host_loops -= own_loops;
  pa_sched_note("left at=%lld loops=%d", (long long)now, own_loops); own_loops = 0;
  notes_left(now);
  pthread_mutex_unlock(&load_mu);
}
/* where the loop's next result is made (pa_learnt.next: 1 on the heap, 2 in the shared memory of the device that takes VEC storage) */
static int next_on_heap(const pa_vecbody *e, int64_t n) { const pa_learnt *l = pa_learn_place(&learnt, e, pa_learn_size(n), PA_LEARN_LOOP, 0); return l && pa_learn_next(l) == 1; }
/* (4.4) the captured rows' elements: their ranges in lo and bytes (0 bytes for a scalar or a row without elements), the domain each lies in
   (NO_BLOCK for a local row, and one a foreign call built) */
static void captured_rows(const pa_dpar_for_args *a, const pa_vecbody *dev, const char **lo, int64_t *bytes, int32_t *dom) {
  for (int f = 0; f < dev->nfields; f++) {
    const pa_vecfield *x = &dev->field[f]; lo[f] = NULL; bytes[f] = 0; dom[f] = NO_BYTES;
    if (x->dims <= 0 || x->kind == 0) continue;
    if (!a->args || !row_range((const char *)a->args + x->offset, x->dims, x->width, &lo[f], &bytes[f])) { bytes[f] = 0; dom[f] = NO_BLOCK; continue; }
    dom[f] = domain_whole(lo[f], bytes[f]);
  }
}
/* the result row of a loop with an entry: where a device that runs the body has a shared domain, in it (the scheduler
   decides as for a site, from its size); a row without data (0) everywhere else, and the emitted code makes it on the heap
   with pa_x_new_row_d: a result smaller than the device's min_shared, a loop under offload=never or one the model gave the
   host at about its length, a loop with a captured row the device cannot reach (the review of V7b, F4: asked here, before
   a result is made in shared memory for nothing; the emitted code makes the argument record first), no device.  The
   layer names nothing of rt/c/pa68entry.c: a reference from its object would bring that object into every program
   through C that has VEC rows (their own helpers are static copies; the review's F7 found why such programs failed under
   the collector's stress: pa_native_collects) */
pa_row1 pa_x_vec_new_row_d(int64_t n, const void *desc, size_t es, const pa_vecbody *dev, const void *args) {
  pa_row1 none; memset(&none, 0, sizeof none);
  if (!pa_vec_bodies || !dev || n <= 0) return none;
  if (!atomic_load(&adopted)) adopt(1);
  int i = __atomic_load_n(&placing, __ATOMIC_RELAXED);   /* (V9a: the one device whose memory takes storage, the first of the list or not; read once: X226) */
  if (i < 0 || !body_fits(i, dev, 0)) return none;
  pa_dpar_for_args longer; _Alignas(16) char room[PA_VEC_HAND_ROOM];   /* (V8g) */
  if (dev->format == PA_VECBODY_PARTS && args) { longer = *(const pa_dpar_for_args *)args; dev = pa_vec_hand(&longer, dev, room, sizeof room, 0); args = &longer; if (!dev || !body_fits(i, dev, 0)) return none; }
  size_t bytes; if (__builtin_mul_overflow((size_t)n, es, &bytes) || bytes >= ((size_t)1 << 47)) return none;   /* (its failure is the heap's: X86) */
  pa_vec_device *d = &devices[i];
  int64_t least = tune_min_shared >= 0 ? tune_min_shared : d->min_shared;
  if (offload == 2 || (offload == 0 && next_on_heap(dev, n))) return none;
  const char *lo[PA_VECBODY_FIELDS]; int64_t rb[PA_VECBODY_FIELDS]; int32_t dom[PA_VECBODY_FIELDS];
  if (dev->nfields > PA_VECBODY_FIELDS || !args) return none;
  captured_rows((const pa_dpar_for_args *)args, dev, lo, rb, dom);
  if (body_way(i, dom, dev->nfields) != WAY_PLACE) return none;
  int how; void *p = (plan_driver ? (int64_t)bytes >= least : pa_sched_place(NULL, bytes)) ? result_block(shared_domain[i], bytes, (uintptr_t)desc, (size_t)n, &how) : NULL;   /* (the scheduler keeps a block below min_shared on the host: "small") */
  if (!p) return none;
  count(NULL, 1, bytes); atomic_fetch_add(&body_shared_results, 1);
  if (!plan_driver) pa_sched_block(p, bytes, NULL, d, 1, how);
  pa_row1 r; r.data = (char *)p; r.off = 0; r.lw[0] = 1; r.up[0] = n; r.st[0] = (int64_t)es; return r;
}
typedef struct { pa_vec_launch l; pa_vec_body_run b; char record[]; } body_launch;   /* one block: the record, what it runs, a copy of the argument record */
/* (the review of V7b, F2) a launch the layer gives up keeps what it reads and writes until the device has ended it: its block
   (the record and the copy of the argument record) in the table of pending launches, the result row it writes and the
   blocks of the captured rows it reads with the entry (ref: the row, and a block of the collector that lists the
   captured rows' blocks), given back when reap sees the launch ended */
static void keep_body(int i, body_launch *bl, char *result, const pa_vecbody *dev, const char *const *lo, const int64_t *bytes,
                     void *ba, void *bb, void *br, int launched) {   /* (V7c) and the launch's buffers on memory of its own */
  int nr = 0; for (int f = 0; f < dev->nfields; f++) if (bytes[f] > 0) nr++;
  void **roots = nr > 0 ? (void **)pa68_gc_alloc((size_t)nr * sizeof(void *), 2, 0) : NULL;   /* (scanned as words; the allocator never collects) */
  for (int f = 0, k = 0; roots && f < dev->nfields; f++)
    if (bytes[f] > 0) { uintptr_t st[2]; roots[k++] = pa68_gc_block_storage((uintptr_t)lo[f], st) ? (void *)st[0] : (void *)lo[f]; }
  keep_pending((pending_launch){ &bl->l, i, launched, ba, bb, br, 1 }, result, roots, NULL);
}
/* (the review of V7b, F2, F3) the program is given a row of the host's for the loop's result: the descriptor it holds (row:
   its first word is the data; the offset, the bounds and the stride stay) and the loop's arguments name it from here, with
   keep elements of the old row copied (the first chunk's).  The old row is a launch's that keep_body keeps, or garbage */
static void host_row(pa_dpar_for_args *a, void *row, const void *desc, int64_t keep) {
  char *p = (char *)pa68_gc_alloc((size_t)a->count * (size_t)a->es, desc ? (uintptr_t)desc : 1, (size_t)a->count);   /* (its failure is the heap's) */
  if (keep > 0) memcpy(p, a->results, (size_t)keep * (size_t)a->es);
  a->results = p; if (row) memcpy(row, &p, sizeof p);
  atomic_fetch_add(&body_host_rows, 1);
}
/* (V8a) the granules of a result in shared memory that the host is to write come home before it does, by prefetches: the marked
   iterations m[0..nm) of the part at res (rising, counted from its first), or everything from m[0] to the n-th where all is set.
   Marks near each other are one range, the nearer the more there are, so that a launch's marks are never more than RANGES of
   them.  PA_SCHED_LOST where the device was lost: nothing of the result has been written yet, and the loop is computed again */
#define BRING_RANGES 32
static int bring_marked(int i, long comp, const char *res, int64_t es, const int64_t *m, int64_t nm, int64_t n, int all) {
  pa_sched_range w[BRING_RANGES]; int nw;
  if (es <= 0) return 0;   /* (nothing is written) */
  for (int64_t gap = devices[i].granule > es ? devices[i].granule / es : 1; ; gap *= 4) {
    nw = 0; int64_t first = m[0], last = all ? n - 1 : m[0], k = 1;
    for (; !all && k <= nm && nw < BRING_RANGES; k++)
      if (k < nm && m[k] - last <= gap) last = m[k];
      else { w[nw++] = (pa_sched_range){ res + first * es, (size_t)((last - first + 1) * es), 1 }; if (k < nm) first = last = m[k]; }
    if (all) w[nw++] = (pa_sched_range){ res + first * es, (size_t)((last - first + 1) * es), 1 };
    if (all || k > nm) break;
  }
  void *mark = NULL; int r = pa_sched_home_own(w, nw, &comp, &mark);   /* (under the computation's own number: sched-check holds the ranges to its result) */
  return own_moves_end(i, mark, r);
}
/* ---- (V9a) a loop among the devices ----
   What the host's first iterations leave goes to one device, whole: of those that do the body exactly and where the loop pays (by the model
   against the host's measured time, as for one device), the one that has it done first: the least of its load and the loop's time on it.  Of
   equal ones the faster by the count (V8g's floor makes a short loop's times equal on unlike devices), then the first of the list.  A device takes the loop where its rows lie, else by copies (body_way).  Where nothing was launched on the
   device chosen (its driver refuses the text or the memory, another task's buffers fill its budget, its context fails before the launch) the
   next one is asked; behind a launch the host does what is left, as before.
   By copies the rows are read while the loop's creator waits, parked: they are its frame's, which a collection beside reads, the collector moves
   no block, and a row lent to a body is written by nobody before the loop has ended (X82); a launch the layer gives up keeps their blocks
   (keep_body).  What of them lies on a device comes home first, by moves of the loop's own that the model has charged: the copies would take it
   by the host's faults, a granule each.  And the launch's buffers count against the device's budget, beside the granules the scheduler keeps there */
typedef struct { int way, pays, why; double alone, t, back, each, count; int64_t bytes; } body_offer;   /* what a device offers: pays: it can have the loop; alone the launch and the iterations, t with the moves (-1 not known), back the way home of the rows that move in and that the program reads, count the iterations by the rates alone (without a floor), bytes the memory of its own that the launch takes */
typedef struct {
  pa_dpar_for_args *a; const pa_vecbody *dev; int64_t done, n, packed; double ns_each, th, homes; void *row; const void *desc; int64_t **marks, *count;
  const char *lo[PA_VECBODY_FIELDS]; int64_t bytes[PA_VECBODY_FIELDS], packed_at[PA_VECBODY_FIELDS]; int32_t dom[PA_VECBODY_FIELDS + 1];
  pa_sched_range w[PA_VECBODY_FIELDS + 1]; int nw;   /* the working set: every captured row's elements (read), the result's part (written, the last) */
  long tag, beyond; int why;                         /* the loop's number in the log; the plan that found no room in shared memory; why a device did not take it */
  int parts;                                         /* (V9b) its devices are asked for parts of it */
  struct body_cut *cut; const void *loop; pa_learnt *noted; pa_learn_side s[2 + VEC_DEVICES]; int m, side, tried, measured; unsigned builds, lack; double shared_at; unsigned put_off; double k, foreseen, off, moves, modelled, marked, queue[VEC_DEVICES]; int64_t host_sum, host_since;   /* (V8h) the sides as the choice saw them; the one
                                                        chosen, its factor, and whether it was a try; the host's: host_sum and since when; of a launch that says something: what stood before it, the simulated device's time, the marks; what stands before each device; the bytes of a text that is built for this launch, and the devices that did not get the loop for the build's price */
  void **given;                                      /* (V11) the note of what devices give of the loop, in the loop's frame */
  int sent;                                          /* (V9a) the next device is not to be asked: something was queued on the one it was given to, or no device can do it */
} body_job;
/* (V9b) what one device gets of a loop: the iterations behind the host's first `off` + 1 to `off` + `n`, all of them or a part, and what is known of it */
typedef struct {
  int i; int64_t off, n; int way; int64_t bytes; double t;   /* the device; how it takes them, the memory of its own for that; the model's time (-1 not known) */
  int loaded, ended; int64_t load, own;                      /* what the device has of it; whether a launch of it was seen to end there */
  body_launch *bl; void *ba, *bb, *br; long comp;            /* the launch's record and buffers, its number in the scheduler */
  int planned, queued, launched, gave, over, code;           /* over: nothing of it runs or waits on the device any more */
  double queued_at, took, waited, modelled; int seen;        /* when it was queued, what it took, and as which of the loop's its end was seen (0: nothing of it was queued) */
  int64_t failed, nm, *m;                                    /* the iterations the device would not give, counted from its first */
} body_part;
/* (V8h4) the loop divided as the choice saw it: the parts, when all have ended (with the loads and without), what the devices' factors make of the forecast and the
   sign it is known by; off: it is not to be asked again in this turn; the devices' factors, and what a part was foreseen as without them */
typedef struct body_cut { int np, off; double end, alone, k[VEC_DEVICES], part[VEC_DEVICES]; int64_t sign; body_part p[VEC_DEVICES]; } body_cut;
#define DIVIDED 99      /* (body_choose: not one device) */
#define NEXT_DEVICE 3   /* (body_on: nothing was launched, the rows and the result are as they were: another device may take the loop) */
#define PART_LOST 5     /* (the device was lost before the launch) */
#define PART_PLACES 6   /* (a captured row does not lie as the text reads it: no device's) */
static int side_of(int i, int way) { return 1 + 2 * i + (way == WAY_COPIES); }   /* (V8h: pa68vec_learn.h) */
_Static_assert(2 * VEC_DEVICES < PA_LEARN_SIDES, "every device has two sides");
static void note_given(const body_job *j, int i, int64_t off, int64_t n);   /* (V11) for the second look */
static int next_device(body_job *j, int why) { j->why = why; return NEXT_DEVICE; }
/* the same before a part's launch; of a division the log says who would not have it (the driver, the scheduler's plan, the budget, the layer), for its other parts go on */
static int part_refused(body_job *j, const body_part *p, int why, const char *by) {
  static const char *const word[B_N] = { [B_TEXT] = "text", [B_REFUSED] = "memory", [B_BUSY] = "busy", [B_ASIDE] = "aside", [B_BROKEN] = "broken", [B_BUDGET] = "budget" };
  if (j->tag && j->parts) pa_sched_note("refuse tag=%ld dev=%d why=%s by=%s k=%ld", j->tag, p->i, word[why], by, p->comp);
  return next_device(j, why);
}
static void part_unload(const body_job *j, body_part *p) { if (p->loaded) { p->loaded = 0; load_off(p->i, p->load, p->own, j->tag, p->ended); p->own = 0; } }
static int rows_in(const body_job *j, int32_t domain, pa_sched_range *w) {   /* the captured rows that lie in a device's shared memory, (V9e) and the result's part */
  int k = 0;
  for (int f = 0; f < j->dev->nfields; f++) if (j->bytes[f] > 0 && j->dom[f] == domain) w[k++] = (pa_sched_range){ j->lo[f], (size_t)j->bytes[f], 0 };
  if (j->dom[j->dev->nfields] == domain) w[k++] = j->w[j->nw - 1];   /* (its block may lie on the device as it was left: the copy home would take it by faults) */
  return k;
}
static double homes_time(const body_job *j) {   /* the model's time for the moves home before copies, -1 not known */
  double t = 0; pa_sched_range w[PA_VECBODY_FIELDS + 1]; int k, unknown = 0;
  for (int i = 0; i < ndevices && !plan_driver; i++) if (shared_domain[i] && (k = rows_in(j, shared_domain[i], w)) > 0) {
    double home = 0; (void)pa_sched_moves_tagged(&devices[i], w, k, &home, j->tag ? j->tag + 1 : 0);
    if (home < 0) unknown = 1; else t += home;   /* (every device is asked: V9a's review, F7) */
  }
  return unknown ? -1.0 : t;
}
/* the moves home themselves, waited for (nobody else's): 0, MOVES_LATE, or PA_SCHED_LOST where the device `lost` met its loss */
static int rows_home(const body_job *j, int *lost) {
  pa_sched_range w[PA_VECBODY_FIELDS + 1]; int k;
  for (int i = 0; i < ndevices && !plan_driver; i++) if (shared_domain[i] && (k = rows_in(j, shared_domain[i], w)) > 0) {
    long comp = 0; void *mark = NULL; int r = pa_sched_home_own(w, k, &comp, &mark);
    if (j->tag) pa_sched_note("rows-home tag=%ld dev=%d k=%ld", j->tag, i, comp);
    if ((r = own_moves_end(i, mark, r)) != 0) { *lost = i; return r; }
  }
  return 0;
}
static void body_look(int i, const body_job *j, body_offer *o) {   /* what device i offers the loop */
  const pa_vecbody *dev = j->dev; pa_vec_device *d = &devices[i]; int64_t record = dev->record_bytes > 0 ? dev->record_bytes : 0, rbytes = (int64_t)j->w[j->nw - 1].n;
  double mv = 0.0;
  o->pays = 0; o->back = 0; o->t = o->alone = -1.0; o->count = INFINITY; o->bytes = 0;
  if (o->way == WAY_NONE) { o->why = B_UNREACHABLE; return; }
  /* (V9a) the memory of its own that the launch takes, as the driver gives it (by 256 bytes): the buffers, the argument record where the device
     reads a copy of it, and what the backend adds (the marks) */
  if (o->way == WAY_COPIES || body_runner(i) == PA_VECBODY_PTX)
    o->bytes = own_round(o->way == WAY_COPIES ? j->packed : 0) + own_round(record ? record : 8) + own_round(o->way == WAY_COPIES ? rbytes : 0) + launch_own(i, PA_VEC_BODY, 0);
  if (o->bytes > d->budget) { o->why = B_BUDGET; return; }
  if (o->way == WAY_COPIES) {   /* (V7c) the copies in and the result's copy home, at the record's rates */
    double cin = device_rates[i].cin, cout = device_rates[i].cout;
    mv = cin > 0 && cout > 0 && j->homes >= 0 ? (double)(j->packed + record) / cin + (double)rbytes / cout + j->homes : -1.0;
  } else if (shared_domain[i] && !plan_driver) { double home = 0; mv = pa_sched_moves_loop(d, j->w, j->nw, &home, &o->back, j->tag); }
  const double each = body_each(i, dev, j->ns_each); o->alone = body_time(i, j->n, each, j->ns_each); o->each = each;
  if (o->alone >= 0 && mv >= 0) o->t = o->alone + mv, o->count = (double)j->n * each;
  /* (a system that ends long kernels ends the context with them: every loop of the program would lose the device.  An inner loop counts once in the
     profile, so where the host's rates are not known either, how long such a body takes there is not known: not launched) */
  int longer = d->launch_most > 0 && (o->alone > d->launch_most || ((dev->profile->flags & 1) && !(host_mix_known(dev->profile) && j->ns_each > 0)));
  if (offload == 0 && (o->t < 0 || !(j->ns_each > 0))) { o->why = B_UNKNOWN; return; }
  o->pays = !longer; o->why = B_LONG;   /* (V8h: whether it pays is the choice's, from what the loop has learnt) */
}
/* what the choice is made from, for the log: the loop (a line), then every asking (which way each device takes it, its times, its load) */
static __attribute__((noinline)) void loop_line(const body_job *j) {
  char ws[PA_SCHED_RANGES]; pa_sched_ranges(ws, sizeof ws, j->w, j->nw); int apart = 0; const pa_vecprofile *p = j->dev->profile;
  for (int f = 0; f <= j->dev->nfields; f++) apart |= j->dom[f] == NO_BLOCK;   /* (a range that lies in no block of the collector's: no device takes the loop) */
  pa_sched_note("loop tag=%ld site=%lld entry=%#lx loop=%#lx count=%lld n=%lld ns=%.17g workers=%d rows=%lld rec=%lld ocl=%lld ptx=%lld needs=%d texts=%d apart=%d prof=%d,%d,%d,%d,%lld,%d,%d w=%s", j->tag, (long long)j->dev->node, (unsigned long)(uintptr_t)j->dev, (unsigned long)(uintptr_t)j->loop, (long long)j->a->count, (long long)j->n, j->ns_each, pa_x_pool_workers(),
                (long long)j->packed, (long long)(j->dev->record_bytes > 0 ? j->dev->record_bytes : 0), (long long)j->dev->openclc_bytes, (long long)j->dev->ptx_bytes, j->dev->needs,
                (j->dev->format == PA_VECBODY_FORMAT ? PA_VECBODY_ELIGIBLE : 0) | (j->dev->openclc && j->dev->openclc_bytes > 0 ? PA_VECBODY_OPENCLC : 0) | (j->dev->ptx && j->dev->ptx_bytes > 0 ? PA_VECBODY_PTX : 0), apart,
                p->binary64, p->binary32, p->integer + p->branches, p->conversions, (long long)p->read_bytes + (long long)p->written_bytes, p->flags & 1, PA_VECPROF_EMULATED(p), ws);
}
static __attribute__((noinline)) void choice_line(const body_job *j, const body_offer *o, unsigned fits, unsigned may, unsigned asked, int64_t now, int loops, int best) {
  char b[VEC_DEVICES * 160], c[VEC_DEVICES * 32 + 120]; size_t k = 0;
  for (int i = 0; i < ndevices; i++) if (fits >> i & 1)
    k += (size_t)snprintf(b + k, sizeof b - k, "%s%d:%c:%.17g:%.17g:%lld:%lld:%d", k ? "," : "", i, "-pc"[o[i].way], o[i].alone, o[i].t, (long long)loads[i].sum, (long long)load_quiet(i, now),
                          o[i].pays ? may >> i & 1 ? 1 : 2 : 0);   /* (2: asked before, or set aside meanwhile) */
  k = 0; c[0] = '-'; c[1] = 0;
  for (int q = 0; offload == 0 && q < j->m; q++) k += (size_t)snprintf(c + k, sizeof c - k, "%s%d:%.17g", q ? "," : "", j->s[q].side, j->s[q].k);   /* (V8h: the factor used for every side) */
  pa_sched_note("choose tag=%ld asked=%#x at=%lld loops=%d of=%s k=%s tried=%d -> dev=%d", j->tag, asked, (long long)now, loops, b, c, j->tried, best);
}
/* a launch's buffers in memory the scheduler does not plan: 0 where those of other launches leave no room for them */
static int buffers_take(const body_job *j, body_part *p) {
  int i = p->i; int64_t bytes = p->bytes;
  pthread_mutex_lock(&load_mu);
  int room = buffers[i] <= devices[i].budget - bytes;
  if (room) { buffers[i] += bytes; p->own = bytes; }
  if (j->tag) pa_sched_note("room tag=%ld dev=%d own=%lld held=%lld -> %s", j->tag, i, (long long)bytes, (long long)buffers[i], room ? "taken" : "none");
  pthread_mutex_unlock(&load_mu);
  return room;
}
/* the end of a launch in the scheduler: of its working set, or (by copies) of its buffers alone */
static int part_done(const body_job *j, const body_part *p, int ok, void **mark) {
  pa_vec_device *d = &devices[p->i];
  if (p->way == WAY_COPIES) { pa_sched_buffers_done(d, p->bytes, p->comp, ok); return 0; }
  return pa_sched_plan_own_done(d, j->w, j->nw, p->bytes, p->comp, ok, mark);
}
/* the program of the body's text made ready on the part's device, before anything of the loop is there: 0, NEXT_DEVICE, PART_LOST */
static int part_ready(body_job *j, const body_part *p) {
  int i = p->i; pa_vec_device *d = &devices[i]; const pa_vec_backend *be = backend_of[i];
  /* (V7c) a device that takes a text of the body's (its program is made ready behind the model's decision, here); (V7d) a device that takes the
     PTX text reads the argument record in a buffer of its own in shared memory too (own_record; the sim lays its view of the record out itself) */
  int texted = (body_runner(i) & (PA_VECBODY_OPENCLC | PA_VECBODY_PTX)) != 0, own_record = p->way == WAY_COPIES || body_runner(i) == PA_VECBODY_PTX;
  if (own_record && !be->copy_at) return part_refused(j, p, B_REFUSED, "layer");
  int room = room_on(i);   /* (no part of a divided loop is launched before all are ready) */
  if (room != ROOM) return part_refused(j, p, room == ROOM_ASIDE ? B_ASIDE : B_REFUSED, "layer");
  double patience = launch_limit;   /* (V7d) how long a text's load may wait for an idle device: by the model no longer than the host takes */
  if (offload == 0 && j->th < patience) patience = j->th > 0.005 ? j->th : 0.005;
  /* (V7c) the program of the body's text made ready at the first launch the model chose (never for a loop the model gives the
     host: the review of V7c, F4), the creator parked (a collection may run beside the build: nothing of the heap is held here
     alone, the rows and the result are the creator's frame's).  A text the driver does not take and memory refused are two
     outcomes (F5) */
  if (texted && be->body_prepare) {
    look_at(i, 0); const double begun = now_s(); double t0 = begun; atomic_fetch_add(&building, 1); pa_x_wait_begin(); int pr = be->body_prepare(d, j->dev, patience); pa_x_wait_end(); atomic_fetch_sub(&building, 1); t0 = now_s() - t0; j->off += t0;
    if (offload == 0 && (pr == PA_VEC_OK || pr == PA_VEC_NOT_TAKEN)) {   /* (V8h3: the program is there; what it took is the device's price from now on) */
      pthread_mutex_lock(&load_mu);
      if (!pa_learn_ready(&learnt, j->dev, i)) {   /* (asked under the lock: other tasks may have waited for the same build) */
        const int64_t bytes = text_bytes(i, j->dev); if (sim_clock) t0 = (double)bytes / 1024 * (sim_says("sim.build") >= 0 ? sim_says("sim.build") : build_start(i));
        const int taken = pr == PA_VEC_OK; pa_learn_make_ready(&learnt, j->dev, i); if (taken && j->builds >> i & 1) pa_learn_built(&builders[i], bytes, build_start(i), t0);   /* (a text that the driver refused says nothing of what one costs) */
        if (j->tag && j->builds >> i & 1) pa_sched_note("built tag=%ld dev=%d bytes=%lld taken=%d took=%.17g", j->tag, i, (long long)bytes, taken, t0);
        else if (j->tag && build_start(i) > 0) pa_sched_note("ready tag=%ld dev=%d", j->tag, i);   /* (X298: that no choice asked for, with loops=divided: what comes behind it needs no build) */
      }
      pthread_mutex_unlock(&load_mu);
    }
    if (pr == PA_VEC_NOT_TAKEN) return part_refused(j, p, B_TEXT, "driver");
    if (pr == PA_VEC_REFUSED) return part_refused(j, p, B_REFUSED, "driver");
    if (pr == PA_VEC_LATE) { text_in_vain(i, begun); return part_refused(j, p, __atomic_load_n(&d->set_aside, __ATOMIC_ACQUIRE) ? B_ASIDE : B_BUSY, "layer"); }   /* (V7d) nothing was queued */
    if (pr == PA_VEC_LOST) return PART_LOST;   /* (V7d; F3: the whole loop on the host) */
    if (pr != PA_VEC_OK) { set_aside(i, "the build of a body's text failed on it"); return part_refused(j, p, B_BROKEN, "driver"); }
  }
  return 0;
}
/* the part's record, its places looked at, its room in the budget and its memory of the driver: 0 (p->code says whether the driver gave it), else
   NEXT_DEVICE, PART_LOST, PART_PLACES, and it holds nothing */
static int part_room(body_job *j, body_part *p) {
  const pa_dpar_for_args *a = j->a; const pa_vecbody *dev = j->dev; int i = p->i; pa_vec_device *d = &devices[i]; const pa_vec_backend *be = backend_of[i];
  int64_t before = j->done + p->off, first = before + 1, last = before + p->n, n = p->n; pa_sched_range *w = j->w; int nw = j->nw;
  const char *const *lo = j->lo; const int64_t *bytes = j->bytes, *packed_at = j->packed_at;
  /* (no test of pa_calls_beside here: a C function on a helper thread writes only what it was lent, and a row lent to it
     that a body reads is the copy the loop's creator made (X82: a lent deref copies while such a call is out, and none
     can begin between that deref and this call: the creator runs); a copy lies on the heap, which no device's domain
     holds, or it is the program's own private copy, which nothing beside writes) */
  int copies = p->way == WAY_COPIES, own_record = copies || body_runner(i) == PA_VECBODY_PTX;
  char *res = a->results + before * a->es; int64_t rbytes = n * a->es, packed = copies ? j->packed : 0;
  int sched = shared_domain[i] && !plan_driver;
  body_launch *bl = p->bl = calloc(1, sizeof *bl + (size_t)(dev->record_bytes > 0 ? dev->record_bytes : 0));
  if (!bl) return part_refused(j, p, B_REFUSED, "host");
  if (dev->record_bytes > 0 && a->args) memcpy(bl->record, a->args, (size_t)dev->record_bytes);   /* (the device reads its own copy of the record) */
  bl->b = (pa_vec_body_run){ .run = (void (*)(void *))a->run, .env = a->env, .args = bl->record, .first = first, .last = last,
                             .control = a->from + before * a->by, .by = a->by, .results = a->results, .es = a->es, .dev = dev };
  for (int f = 0; f < dev->nfields; f++) { bl->b.lo[f] = lo[f]; bl->b.bytes[f] = bytes[f]; }
  bl->l = (pa_vec_launch){ .skeleton = PA_VEC_BODY, .kind = 0, .op = 0, .checks = 0, .from = first, .to = last, .failed = -1, .state = 0, .body = &bl->b };
  /* (V7c) memory of its own: the record copy's data fields rewritten as the rows' offsets in the packed buffer (data + (at - lo):
     the text then forms an element's place from the descriptor as the host does), the places asserted on the host before
     anything is made (each row's elements from its rewritten descriptor exactly its range in the buffer, inside it; the
     result's part n elements): a failing assertion is the host's work, never a launch.  Then the buffers, the copies (each row
     at its offset, the record), and the result's part copied home by the launch.
     (V7d) In shared memory (own_record without copies) the rows are read where they lie: the data fields are rewritten as offsets
     from the least of the rows' elements, the places asserted alike, and the record alone is copied */
  const char *base = NULL;   /* (shared memory: the least of the rows' elements) */
  if (own_record) {
    for (int f = 0; f < dev->nfields && !copies; f++) if (bytes[f] > 0 && (!base || lo[f] < base)) base = lo[f];
    int ok = rbytes == n * a->es && (dev->record_bytes > 0 ? 1 : dev->nfields == 0);
    for (int f = 0; f < dev->nfields && ok; f++) {
      const pa_vecfield *x = &dev->field[f];
      if (x->dims <= 0 || x->kind == 0) continue;
      int64_t at = copies ? packed_at[f] : bytes[f] > 0 ? lo[f] - base : 0;
      char *field = bl->record + x->offset; int64_t data; memcpy(&data, field, 8);
      int64_t moved = bytes[f] > 0 ? (int64_t)((uint64_t)data + ((uint64_t)at - (uint64_t)(uintptr_t)lo[f])) : 0;
      memcpy(field, &moved, 8);
      const char *lo2 = NULL; int64_t n2 = 0;
      if (bytes[f] > 0) ok = row_range(field, x->dims, x->width, &lo2, &n2) && (int64_t)(intptr_t)lo2 == at && n2 == bytes[f] && (!copies || at + n2 <= packed);
    }
    if (!ok) { free(bl); p->bl = NULL; return PART_PLACES; }   /* (no device would find other places) */
  }
  /* (V9e: behind the record and the check of its places: the plan may take pages of the result to the device without their contents, and then the launch
     has something queued, or the row is the host's no more) */
  if (sched) {
    int collected = 0, pr;
    while ((pr = copies ? pa_sched_buffers(d, p->bytes, collected, &p->comp) : pa_sched_plan_own(d, w, nw, p->bytes, collected, &p->comp)) == PA_SCHED_COLLECT) { collected = 1; if (may_collect()) layer_collect(); }
    if (pr != PA_SCHED_GO) { free(bl); p->bl = NULL; }
    if (pr == PA_SCHED_BEYOND) { if (!copies) j->beyond = p->comp; return part_refused(j, p, B_BUDGET, "plan"); }
    if (pr == PA_SCHED_LOST) return PART_LOST;
    p->planned = 1;
  } else if (p->bytes > 0 && !buffers_take(j, p)) { free(bl); p->bl = NULL; return part_refused(j, p, B_BUDGET, "room"); }
  void *ba = NULL, *bb = NULL, *br = NULL; int code = PA_VEC_OK; p->queued = !copies && w[nw - 1].renewed;
  if (own_record) {
    if ((copies && packed > 0 && !(ba = be->dev_alloc(d, (size_t)packed))) || !(bb = be->dev_alloc(d, (size_t)(dev->record_bytes > 0 ? dev->record_bytes : 8)))
        || (copies && !(br = be->dev_alloc(d, (size_t)rbytes)))) code = PA_VEC_REFUSED;
    bl->l.b = bb;
    if (copies) {
      bl->l.a = ba; bl->l.r = br; bl->l.out = res; bl->l.out_src = br; bl->l.out_n = (size_t)rbytes;
      bl->b.copied = 1; bl->b.rows_bytes = packed;
    } else { bl->l.a = base; bl->l.r = res; }
  }
  if (code == PA_VEC_OK && be->room) code = be->room(d, &bl->l, 1);   /* (what the launch itself takes, the marks: a refusal behind the copies would leave the loop half queued) */
  if (code != PA_VEC_OK) (void)part_refused(j, p, B_REFUSED, "driver"); else if (j->tag && j->parts) pa_sched_note("have tag=%ld dev=%d k=%ld", j->tag, i, p->comp);
  p->ba = ba; p->bb = bb; p->br = br; p->code = code; return 0;
}
/* its launch, the rows at home where they are copied (rows_home): p->code says whether the device took it, p->queued whether it has something of it */
static void part_launch(const body_job *j, body_part *p) {
  const pa_vecbody *dev = j->dev; int i = p->i, code = p->code, copies = p->way == WAY_COPIES; pa_vec_device *d = &devices[i]; const pa_vec_backend *be = backend_of[i]; body_launch *bl = p->bl;
  for (int f = 0; f < dev->nfields && copies && code == PA_VEC_OK; f++)
    if (j->bytes[f] > 0) p->queued |= (code = be->copy_at(d, p->ba, (size_t)j->packed_at[f], j->lo[f], (size_t)j->bytes[f])) == PA_VEC_OK;
  if (p->bb && code == PA_VEC_OK && dev->record_bytes > 0) p->queued |= (code = be->copy_at(d, p->bb, 0, bl->record, (size_t)dev->record_bytes)) == PA_VEC_OK;
  if (j->tag) pa_sched_note("on tag=%ld dev=%d copies=%d k=%ld", j->tag, i, copies, p->comp);
  pa_sched_note("body k=%ld n=%lld first=%lld site=%lld", p->comp, (long long)p->n, (long long)(j->done + p->off + 1), (long long)dev->node);
  p->queued_at = now_s();
  if (code == PA_VEC_OK) code = launch_on(be, d, &bl->l, &p->queued);
  p->code = code; p->launched = code == PA_VEC_OK;
}
/* what the part held is given back, or kept until the device has ended it (kept: the result's row as it was launched), and the scheduler told of its end */
static void part_over(const body_job *j, body_part *p, char *kept) {
  int i = p->i; pa_vec_device *d = &devices[i]; const pa_vec_backend *be = backend_of[i];
  if (!p->launched && be->room) (void)be->room(d, &p->bl->l, 0);
  if (!p->over) keep_body(i, p->bl, kept, j->dev, j->lo, j->bytes, p->ba, p->bb, p->br, p->launched);
  else { free(p->bl); be->dev_free(d, p->ba); be->dev_free(d, p->bb); be->dev_free(d, p->br); }
  p->bl = NULL; p->ba = p->bb = p->br = NULL; if (p->over) part_unload(j, p);
  if (p->planned) {   /* (V8a: with marks too, the result's part lies on the device; what goes home at once is waited for, and nothing else) */
    void *mark = NULL; int dr = part_done(j, p, p->code == PA_VEC_OK, &mark);
    if (own_moves_end(i, mark, dr) == PA_SCHED_LOST) p->code = PA_VEC_LOST;
  }
}
static void part_late(const body_part *p) {
  if (p->launched) { set_aside_late(p->i, "the body of a loop", p->n, "iterations", p->gave); return; }
  char why[160]; snprintf(why, sizeof why, "what a refused launch had queued did not end within %g s, and nothing else went on there (launch_limit)", launch_limit); set_aside(p->i, why);
}
/* the part's end as the device answered it, seen now: p->code, p->over whether nothing of it runs or waits there any more; the iterations it would not give */
static void part_seen(body_part *p, int w, int order) {
  if (p->launched) { p->took = launch_took(p->i, p->queued_at); p->code = w; p->ended = w != PA_VEC_LATE; p->waited = now_s() - p->queued_at - p->took; }
  p->seen = order; p->over = w == PA_VEC_OK; p->modelled = p->over && p->launched ? p->bl->l.modelled : 0; p->failed = p->over && p->launched ? p->bl->l.failed : -1; p->nm = 0; p->m = NULL;
  if (p->failed >= 0) { p->nm = p->bl->l.nmarks; p->m = p->bl->l.marks; }   /* (V8a) m: counted from the part's first */
}
/* the next of the open parts that has ended, or is given up: its place, and *w what its device answered; the creator is parked until then.  A device alone is waited for as
   its library does it, in short steps.  Several are looked at in turn, each with its own limit from when it was seen to begin: none waits for the part before it.
   (V7c) What was queued before a refusal is waited for as well: the copies read the program's rows */
typedef struct { launch_watch part[VEC_DEVICES]; double from; int seen; } part_watch;   /* seen: a first short look was made: what has begun meanwhile is a step of then, not of now */
static int part_next(body_part *p, int np, unsigned open, part_watch *s, int *w) {
  int got = -1, alone = !(open & (open - 1));
  atomic_fetch_add(&waiting, 1); pa_x_wait_begin();
  while (got < 0) {
    for (int q = 0; q < np && got < 0; q++) if (open >> q & 1) {
      body_part *x = &p[q]; pa_vec_device *d = &devices[x->i]; pa_vec_launch *l = x->launched ? &x->bl->l : NULL; double left = launch_limit - (now_s() - s->from);
      *w = backend_of[x->i]->wait(d, !alone ? 1e-9 : l || left < LOOK || !s->seen ? LOOK : left, l); if (alone && !l && !s->seen) { s->seen = 1; look_at(x->i, 0); }
      if (*w == PA_VEC_LATE) {
        const double waited = now_s() - s->from;   /* (X298: what was queued before a refusal: the device is set aside where it does not come to its end, else left to those who wait there) */
        x->gave = l ? watch_look(&s->part[q], l) : waited < launch_limit ? WAIT_ON : device_stuck(x->i, 0, s->from) ? WAIT_STUCK : waited < launch_limit + 10 * LOOK ? WAIT_ON : WAIT_LATE;
        if (x->gave == WAIT_ON) continue;
      }
      got = q;
    }
    double nap = got < 0 && !alone ? pa_vec_nap(now_s() - s->from) : 0;   /* (X281) */
    if (nap > 0) pa_vec_doze(nap);
  }
  pa_x_wait_end(); atomic_fetch_sub(&waiting, 1);
  return got;
}
/* the end of one part of several.  Other tasks choose while the loop's other parts still run, so what it had of its device is the device's again here: its load and its
   buffers.  A device that failed, was lost or did not end it is set aside here.  What has not ended keeps its record and buffers until the program has its new row (body_combine) */
static void part_ended(const body_job *j, body_part *p) {
  if (j->tag) pa_sched_note("part tag=%ld dev=%d off=%lld n=%lld k=%ld code=%d launched=%d queued=%d over=%d seen=%d took=%.6f marks=%lld least=%lld", j->tag, p->i, (long long)p->off, (long long)p->n, p->comp, p->code, p->launched, p->queued != 0, p->over, p->seen, p->took,
                            (long long)(p->code != PA_VEC_OK || p->failed < 0 ? 0 : p->nm > 0 ? p->nm : -1),
                            (long long)(p->code != PA_VEC_OK || p->failed < 0 ? -1 : p->off + (p->nm > 0 ? p->m[0] : p->failed - (j->done + p->off + 1))));
  if (p->over) part_over(j, p, NULL); else part_unload(j, p);
  if (p->code == PA_VEC_BROKEN) set_aside(p->i, "a computation failed on it");
  else if (p->code == PA_VEC_LOST) set_aside(p->i, LOST_WHY);   /* (what lay there is met behind the last part: met_loss) */
  else if (!p->launched && p->gave == WAIT_STUCK) part_late(p);
  else if (p->code == PA_VEC_LATE && p->gave != WAIT_BEHIND) part_late(p);
}
static void parts_wait(const body_job *j, body_part *p, int np) {
  part_watch s = { .from = now_s() }; unsigned open = 0; int order = 0, w;   /* (what was queued behind nothing has launch_limit in all, the others' work counted in) */
  for (int q = 0; q < np; q++) {
    s.part[q] = watch_from(p[q].i);
    if (p[q].launched || p[q].queued) open |= 1u << q; else { part_seen(&p[q], PA_VEC_OK, 0); if (np > 1) part_ended(j, &p[q]); }
  }
  while (open) {
    int q = part_next(p, np, open, &s, &w);
    if (p[q].launched && w == PA_VEC_OK) seen_to_end(p[q].i, &p[q].bl->l);
    open &= ~(1u << q); part_seen(&p[q], w, ++order); if (np > 1) part_ended(j, &p[q]);
  }
}
/* a device's loss met before the loop given to the part's is launched: `at` is the device lost, that one or one its rows were to come home from */
static int body_lost(body_job *j, body_part *p, int at) {
  part_unload(j, p); host_row(j->a, j->row, j->desc, 0); body_outcome(B_LOST); met_loss(at, -1); return -1;
}
/* the rows that are copied come home first, where they lie on a device: 0, else the job's end (body_lost, or a moves' late end: nothing but moves was queued) */
static int rows_ready(body_job *j, body_part *p) {
  int at = p->i, hr = rows_home(j, &at);
  if (hr == PA_SCHED_LOST) return body_lost(j, p, at);
  if (hr == MOVES_LATE) { j->sent = 1; body_outcome(B_LATE); return MOVES_LATE; }   /* (the moves are queued still: no other device; the host does the loop, and takes them by its faults, as it does without a device) */
  return 0;
}
/* the loop on the device chosen: 1, 2, 0 and -1 as pa_x_vec_body answers, NEXT_DEVICE where nothing was launched */
static int body_on(body_job *j, body_part *p) {
  pa_dpar_for_args *a = j->a; int64_t **marks = j->marks, *count = j->count; int64_t done = j->done, first = done + 1, n = p->n; int i = p->i, r;
  if ((r = part_ready(j, p)) != 0) return r == PART_LOST ? body_lost(j, p, i) : r;
  stress_point();
  if (p->way == WAY_COPIES && (r = rows_ready(j, p)) != 0) return r < 0 ? r : 0;
  if ((r = part_room(j, p)) != 0) { if (r == PART_PLACES) { j->sent = 1; return body_outcome(B_PLACES); } return r == PART_LOST ? body_lost(j, p, i) : r; }
  part_launch(j, p); parts_wait(j, p, 1); if (p->waited > 0) j->off += p->waited; j->modelled = p->modelled;
  j->sent = p->launched || !p->over;
  char *kept = a->results, *res = kept + done * a->es; int again = 0;
  if (!p->over) {
    part_unload(j, p);   /* (V9a: the device has nothing more of it that anyone waits for) */
    /* (the review of V7b, F2) a launch the device has not been seen to end: it keeps its block, the result row and the
       captured rows' blocks until it has (keep_body), and the program
       gets a row of the host's with the first chunk's elements, into which the host computes the rest; a launch on a
       lost device gets one without them (the first chunk's granules may have lain there): the whole loop again, below */
    again = p->way != WAY_COPIES && done > 0;   /* (V9a) */
    host_row(a, j->row, j->desc, p->code == PA_VEC_LOST || again ? 0 : done);
  }
  part_over(j, p, kept);
  int64_t *m = p->m, nm = p->nm, failed = p->failed, least = failed >= 0 ? failed - first : 0, back = failed < 0 ? 0 : nm > 0 ? nm : n - least;   /* (V8a) how many come back to the host */
  if (p->code == PA_VEC_OK && failed >= 0) {
    int there = p->planned && p->way != WAY_COPIES;
    pa_sched_note("redo k=%ld n=%lld es=%lld marks=%lld least=%lld", there ? p->comp : 0, (long long)n, (long long)a->es, (long long)(nm > 0 ? nm : -1), (long long)(nm > 0 ? m[0] : least));
    if (there && bring_marked(i, p->comp, res, a->es, nm > 0 ? m : &least, nm, n, nm <= 0) == PA_SCHED_LOST) p->code = PA_VEC_LOST;
  }
  if (p->code != PA_VEC_OK) { free(m); m = NULL; }
  p->code = ended_as(i, p->code, p->way != WAY_COPIES && (p->planned || p->launched || p->queued), p->code != PA_VEC_OK || failed >= 0);
  if (p->code != PA_VEC_LOST) stress_point();
  switch (p->code) {
    case PA_VEC_OK:
      j->measured = 1; j->marked = (double)back;
      if (offload == 0 && j->tag) { const double waits = fmax(p->waited, 0); pa_sched_note("stood tag=%ld before=%.17g waits=%.17g", j->tag, j->off - j->moves - waits, waits); }
      atomic_fetch_add(&body_iterations_device, n - back); atomic_fetch_add(&body_iterations_redone, back);
      if (pa_vec_verify) note_given(j, i, done, failed >= 0 && nm <= 0 ? least : n);
      if (failed >= 0 && nm <= 0) { *count = done + least; return body_outcome(B_FLAG); }
      atomic_fetch_add(&done_on[i], 1);
      if (failed >= 0) { for (int64_t k = 0; k < nm; k++) m[k] += first; *marks = m; *count = nm; body_outcome(B_MARKED); return 2; }
      body_outcome(B_DONE); return 1;
    case PA_VEC_REFUSED: if (p->gave == WAIT_STUCK) part_late(p);
      return p->over ? next_device(j, B_REFUSED) : body_outcome(B_REFUSED) - again;
    case PA_VEC_BROKEN: set_aside(i, "a computation failed on it"); return p->over && !p->launched ? next_device(j, B_BROKEN) : body_outcome(B_BROKEN) - again;
    case PA_VEC_LATE:
      if (p->gave == WAIT_BEHIND) return body_outcome(B_ASIDE) - again;
      part_late(p); return body_outcome(B_LATE) - again;   /* (-1: the whole loop) */
    case PA_VEC_LOST: default:   /* (F3) a row of the host's (one given already where the launch was not seen to end) and the whole loop */
      if (p->over) host_row(a, j->row, j->desc, 0);
      body_outcome(B_LOST); met_loss(i, -1); return -1;
  }
}
/* ---- (V9b) one loop on several devices ----
   What the host's first iterations leave is cut into contiguous ranges, one a device, each launched as a loop by copies is: the captured rows go to
   every device whole (any iteration may read any element), each writes a buffer of its own, and its launch copies its part home.  So nobody shares a
   granule, and any iteration may be the cut.
   The shares: device k has a fixed part f = its load + the rows' way home + the copies queued before its own and its own (one thread launches, and a
   driver takes ordinary memory within the call) + a launch, and takes e seconds an iteration, its result's copy home with it.  All end together at
   T = (n + sum of f / e) / (sum of 1 / e).  The device that ends first alone begins; each one more joins that makes T least, where T falls by a twentieth
   at least. Divided only where T is a twentieth below the end on the best single device, and against the host by the margin, as a single one; by the model (V8h4)
   the division is one side of the choice among the others (cut_look, body_choose).  A device that reads the rows in place counts as if they lay there
   already: a program that computes with them again and again has them moved once, and a division copies them every time.  A device whose system bounds a launch, or whose budget has no room for the rows beside its part, takes none it has no room for.
   The outcome is one that the pool knows.  Every part done: the marks of all, in rising order.  Else the host computes everything from the least
   iteration that is marked or belongs to a part not done (a device that would not say which it gave back, one that refused, failed or did not end);
   with a device lost, the whole loop, in a row of the host's.  A part that has not ended keeps its buffers and the row it was launched with, and
   the program gets a new one with what is done */
#define DIVIDE_GAIN 0.95
typedef struct { int known; double fixed, copy, lat, alone, each, least; } body_side;   /* fixed: its load; copy: the rows'; alone: an iteration; each: with its result's copy home; least: what all its iterations take at least */
static void side_look(const body_job *j, int i, int64_t now, body_side *x) {   /* load_mu held */
  double lat = device_rates[i].lat, cin = device_rates[i].cin, cout = device_rates[i].cout;
  double each = body_each(i, j->dev, j->ns_each); int64_t q = load_quiet(i, now), l = loads[i].sum > q ? loads[i].sum : q;
  *x = (body_side){ .fixed = (double)l * 1e-9 };
  if (lat < 0 || each < 0 || cin <= 0 || cout <= 0 || j->homes < 0 || !(j->ns_each > 0)) return;
  x->known = 1; x->lat = lat; x->copy = (double)(j->packed + (j->dev->record_bytes > 0 ? j->dev->record_bytes : 0)) / cin;
  x->alone = each; x->each = x->alone + (double)j->a->es / cout; x->least = j->ns_each * 1e-9;
}
/* the devices of `can` that take a part, in the order of their copies, and the parts: how many (0: the loop is not divided); *end: T.
   An iteration takes no device less than it took the host's thread (V8g): no device ends before its fixed part and that, however small its share.  The
   shares are cut as if it were not so; whether they are worth it is asked of the end that is */
static int body_shares(const body_job *j, const body_side *x, unsigned can, body_part *p, double *end) {
  int order[VEC_DEVICES], np = 0; double f[VEC_DEVICES], copies = j->homes > 0 ? j->homes : 0.0, s1 = 0, s2 = 0, T = INFINITY, even = 0, longest = 0, n = (double)j->n; unsigned in = 0; int equal = 0;
  for (int k = 0; k < ndevices; k++) if (can >> k & 1 && !x[k].known) equal = loops_mode == 2;
  while (!equal) {
    int b = -1; double bt = loops_mode == 2 ? INFINITY : np ? T * DIVIDE_GAIN : INFINITY, be = 0;
    for (int k = 0; k < ndevices; k++) if (can >> k & 1 && !(in >> k & 1) && x[k].known) {
      double fk = x[k].fixed + copies + x[k].copy + x[k].lat, t = (n + s1 + fk / x[k].each) / (s2 + 1.0 / x[k].each); int all = t > fk;
      for (int q = 0; q < np; q++) all &= t > f[q];
      double end_ = fmax(t, fmax(longest, fk + x[k].least));
      if ((all || loops_mode == 2) && end_ < bt) b = k, bt = end_, be = t;
    }
    if (b < 0) break;
    f[np] = x[b].fixed + copies + x[b].copy + x[b].lat; copies += x[b].copy; s1 += f[np] / x[b].each; s2 += 1.0 / x[b].each; T = bt; even = be; longest = fmax(longest, f[np] + x[b].least); in |= 1u << b; order[np++] = b;
  }
  for (int q = 0; q < np; q++) if (!(even > f[q])) equal = loops_mode == 2;   /* (loops=divided: a device whose fixed part is longer than all of it has a share all the same) */
  if (equal) { np = 0; for (int k = 0; k < ndevices; k++) if (can >> k & 1) order[np++] = k; }
  *end = equal ? -1.0 : T;
  if (np < 2 || j->n < np) return 0;
  double at = 0; int64_t cut = 0;
  for (int q = 0; q < np; q++) {
    int k = order[q]; at += equal ? n / (double)np : (even - f[q]) / x[k].each;
    int64_t to = q == np - 1 ? j->n : (int64_t)floor(at + 0.5), most = j->n - (np - 1 - q);
    if (to <= cut) to = cut + 1;
    if (to > most) to = most;
    p[q] = (body_part){ .i = k, .off = cut, .n = to - cut, .way = WAY_COPIES, .t = equal ? -1.0 : T - x[k].fixed }; cut = to;
    p[q].bytes = own_round(j->packed) + own_round(j->dev->record_bytes > 0 ? j->dev->record_bytes : 8) + own_round(p[q].n * j->a->es) + launch_own(k, PA_VEC_BODY, 0);
  }
  return np;
}
/* (V8h4) which devices may have a part of a loop: those that take its text and have memory of their own */
static unsigned body_sharers(const body_job *j, unsigned fits) {
  unsigned can = 0;
  for (int i = 0; i < ndevices; i++) if (fits >> i & 1 && body_caps_of(i) & 48 && (devices[i].kinds & PA_VEC_M0) && backend_of[i]->copy_at) {
    if (devices[i].launch_most > 0 && (j->dev->profile->flags & 1) && !(host_mix_known(j->dev->profile) && j->ns_each > 0)) continue;   /* (how long it takes there is not known: body_look) */
    can |= 1u << i;
  }
  return can;
}
static unsigned parts_too_large(const body_job *j, const body_side *x, const body_part *p, int np) {   /* the devices whose budget or whose system has no room for their parts */
  unsigned bad = 0;
  for (int q = 0; q < np; q++) {
    const pa_vec_device *d = &devices[p[q].i];
    if (p[q].bytes > d->budget || (d->launch_most > 0 && x[p[q].i].known && x[p[q].i].lat + fmax((double)p[q].n * x[p[q].i].alone, x[p[q].i].least) > d->launch_most)) bad |= 1u << p[q].i;
  }
  return bad;
}
/* (V8h4; load_mu held) the loop divided as one side of the choice: every device's launch and iterations by its factor (by copies, at the loop's size), its result's copy
   home by the record alone.  The shares three times: with the loads, which says who has what and when all have ended; without them, which is the forecast that a turn is held
   to; and without them and the factors, which says how far these have moved it.  0: fewer than two devices share it */
static int cut_look(const body_job *j, unsigned can, int64_t now, body_cut *c) {
  body_side x[VEC_DEVICES], y[VEC_DEVICES]; body_part other[VEC_DEVICES]; double plain; c->np = 0; const int size = pa_learn_size(j->a->count); const double cout_es = (double)j->a->es;
  for (int i = 0; i < ndevices; i++) if (can >> i & 1) {
    side_look(j, i, now, &x[i]); double k = pa_learn_known(&learnt, j->dev, size, PA_LEARN_PART + i); if (!(k > 0)) k = pa_learn_start(&learnt, j->dev, j->loop, size, PA_LEARN_PART + i);
    c->k[i] = k; y[i] = x[i]; y[i].fixed = 0; if (!x[i].known) continue;
    x[i].lat *= k; x[i].alone *= k; x[i].least *= k; x[i].each = x[i].alone + cout_es / device_rates[i].cout;
  }
  for (unsigned bad = 1; bad; can &= ~bad) { c->np = body_shares(j, x, can, c->p, &c->end); if (c->np < 2 || c->end < 0) { c->np = 0; return 0; } bad = parts_too_large(j, x, c->p, c->np); }
  unsigned set = 0; for (int q = 0; q < c->np; q++) { int i = c->p[q].i; set |= 1u << i; c->part[q] = y[i].lat + fmax((double)c->p[q].n * y[i].alone, y[i].least); }
  for (int i = 0; i < ndevices; i++) if (set >> i & 1) x[i].fixed = 0;
  if (body_shares(j, x, set, other, &c->alone) < 1 && !(c->alone > 0)) { c->np = 0; return 0; }
  if (body_shares(j, y, set, other, &plain) < 1 && !(plain > 0)) { c->np = 0; return 0; }
  c->sign = pa_learn_sign(set, c->alone / plain); return 1;
}
/* whether the division counts beside device i, which would read the rows in place: only where it is shorter than that device's time without the way in.  A division brings the
   rows home every time, so with the way in counted they would never be moved there */
static int divided_counts(const body_job *j, int i, double alone) {
  const int size = pa_learn_size(j->a->count), sd = side_of(i, WAY_PLACE); double f = pa_learn_known(&learnt, j->dev, size, sd); if (!(f > 0)) f = pa_learn_start(&learnt, j->dev, j->loop, size, sd);
  return j->shared_at < j->queue[i] + f * alone;
}
static __attribute__((noinline)) void cut_line(const body_job *j, unsigned can, const body_cut *c, int64_t now) {
  char b[VEC_DEVICES * 80], d[VEC_DEVICES * 80]; size_t k = 0, m = 0; b[0] = d[0] = 0;
  for (int i = 0; i < ndevices; i++) if (can >> i & 1) k += (size_t)snprintf(b + k, sizeof b - k, "%s%d:%.17g", k ? "," : "", i, c->k[i]);
  for (int q = 0; q < c->np; q++) m += (size_t)snprintf(d + m, sizeof d - m, "%s%d:%lld:%lld", m ? "," : "", c->p[q].i, (long long)c->p[q].off, (long long)c->p[q].n);
  pa_sched_note("shares tag=%ld at=%lld of=%s end=%.17g alone=%.17g parts=%s", j->tag, (long long)now, b, c->np ? c->end : -1.0, c->np ? c->alone : -1.0, c->np ? d : "-");
}
static __attribute__((noinline)) void divide_line(const body_job *j, const body_side *x, unsigned can, unsigned unready, double single, double T, const body_part *p, int np, int64_t now, int go) {
  char b[VEC_DEVICES * 200], c[VEC_DEVICES * 80]; size_t k = 0, m = 0; b[0] = c[0] = 0;
  for (int i = 0; i < ndevices; i++) if (can >> i & 1)
    k += (size_t)snprintf(b + k, sizeof b - k, "%s%d:%lld:%lld:%d", k ? "," : "", i, (long long)loads[i].sum, (long long)load_quiet(i, now), x[i].known);
  for (int q = 0; q < np; q++) m += (size_t)snprintf(c + m, sizeof c - m, "%s%d:%lld:%lld", m ? "," : "", p[q].i, (long long)p[q].off, (long long)p[q].n);
  pa_sched_note("divide tag=%ld at=%lld unready=%#x single=%.17g of=%s end=%.17g parts=%s -> %s", j->tag, (long long)now, unready, isinf(single) ? -1.0 : single, b, isinf(T) ? -1.0 : T, np ? c : "-", go ? "divided" : "whole");
}
static int body_combine(body_job *j, body_part *p, int np, double T);
static void parts_teach(body_job *j, const body_part *p, int np, int64_t back);
/* every part's memory before anything of the loop is queued: 1; or it is all given back, and `out` has the devices that had none, or r the loop's end */
static int body_rooms(body_job *j, body_part *p, int np, unsigned *out, int *r) {
  int e = 0, q = 0; *out = 0; *r = NEXT_DEVICE;
  for (; q < np && !e && !*out; q++) if ((e = part_room(j, &p[q])) == NEXT_DEVICE || (!e && p[q].code != PA_VEC_OK)) { e = 0; *out = 1u << p[q].i; }
  if (!e && !*out) return 1;
  for (int k = 0; k < np; k++) { p[k].over = 1; if (p[k].bl) { p[k].code = PA_VEC_REFUSED; part_over(j, &p[k], j->a->results); } else part_unload(j, &p[k]); }
  if (j->tag) pa_sched_note("divided tag=%ld least=0 -> %s", j->tag, *out ? "again" : e == PART_LOST ? "lost" : "end");
  if (e == PART_LOST) *r = body_lost(j, &p[q - 1], p[q - 1].i);
  if (e == PART_PLACES) { j->sent = 1; *r = body_outcome(B_PLACES); }
  return 0;
}
/* the loop divided among the devices of `fits` that take it by copies, where that pays (single: when the best of them alone has it done, INFINITY none);
   1, 2, 0 and -1 as pa_x_vec_body answers, NEXT_DEVICE where it is not divided, or nothing was launched */
static int body_divided(body_job *j, const body_offer *o, unsigned fits) {
  unsigned can = 0, ready = 0, unready = 0, out = 0; body_part p[VEC_DEVICES]; j->parts = 1; body_side x[VEC_DEVICES]; int np = 0, r, home = 0, said = 0; double T = INFINITY;
  can = body_sharers(j, fits);
  for (;;) {
    if (__builtin_popcount(can) < 2) {   /* (where the texts of the others were not taken before anything was decided, the log says so) */
      if (j->tag && unready && !said) pa_sched_note("undivided tag=%ld unready=%#x", j->tag, unready);
      return NEXT_DEVICE;
    }
    pthread_mutex_lock(&load_mu);
    unsigned gone = 0; for (int i = 0; i < ndevices; i++) if (can >> i & 1 && devices[i].set_aside) gone |= 1u << i;   /* (another task's doing, while a text was built, say) */
    if (gone) { can &= ~gone; pthread_mutex_unlock(&load_mu); continue; }
    int64_t now = clock_ns(); double single = INFINITY; unsigned bad = 0;
    for (int i = 0; i < ndevices; i++) if (can >> i & 1) side_look(j, i, now, &x[i]);
    for (int i = 0; i < ndevices; i++) if (fits >> i & 1 && o[i].pays && o[i].t >= 0 && !devices[i].set_aside) {
      int64_t q = load_quiet(i, now), l = loads[i].sum > q ? loads[i].sum : q; double at = (double)l * 1e-9 + (o[i].way == WAY_PLACE ? o[i].alone : o[i].t); if (at < single) single = at;
    }
    np = body_shares(j, x, can, p, &T);
    bad = parts_too_large(j, x, p, np);
    int go = np >= 2 && !bad && (loops_mode == 2 || (T <= single * DIVIDE_GAIN));
    unsigned ask = 0; for (int q = 0; q < np && go; q++) if (!(ready >> p[q].i & 1)) ask |= 1u << p[q].i;
    if (j->tag && !ask) { divide_line(j, x, can, unready, single, T, p, np, now, go); said = 1; }
    if (go && !ask) for (int q = 0; q < np; q++) { p[q].loaded = 1; p[q].load = load_ns(p[q].t); load_on(p[q].i, p[q].load, now); }
    pthread_mutex_unlock(&load_mu);
    if (bad) { can &= ~bad; continue; }
    if (!go) return NEXT_DEVICE;
    if (!ask) {
      if (!home) {   /* (what lies on a device comes home before it is copied) */
        stress_point(); home = 1;
        if ((r = rows_ready(j, &p[0])) != 0) {
          for (int q = 0; q < np; q++) part_unload(j, &p[q]);
          if (j->tag) pa_sched_note("divided tag=%ld least=0 -> %s", j->tag, r < 0 ? "lost" : "end");
          return r < 0 ? r : 0;
        }
      }
      if (body_rooms(j, p, np, &out, &r)) break;
      if (!out) return r;
      can &= ~out; unready |= out; continue;
    }
    home = 0;   /* (building takes seconds, and another task may have had a row moved to a device meanwhile) */
    for (int q = 0; q < np; q++) if (ask >> p[q].i & 1) {   /* (their texts made ready first; what is not taken there is no reason to leave the others) */
      if ((r = part_ready(j, &p[q])) == PART_LOST) return body_lost(j, &p[q], p[q].i);
      if (r) { can &= ~(1u << p[q].i); unready |= 1u << p[q].i; } else ready |= 1u << p[q].i;
    }
  }
  for (int q = 0; q < np; q++) part_launch(j, &p[q]);
  parts_wait(j, p, np);
  return body_combine(j, p, np, T);
}
/* the parts' ends put together: each is over, and its device has nothing more of it, or it is kept until it is */
static int body_combine(body_job *j, body_part *p, int np, double T) {
  pa_dpar_for_args *a = j->a; int64_t done = j->done, n = j->n, least = n, nm = 0, back = 0; int lost = 0, late = 0, sent = 0, bad = -1; double took = 0;
  for (int q = 0; q < np; q++) {
    int64_t first = done + p[q].off + 1;
    if (p[q].code == PA_VEC_LOST) lost = 1;
    late |= !p[q].over; sent |= p[q].launched | p[q].queued; if (p[q].took > took) took = p[q].took;
    if (p[q].code != PA_VEC_OK) { if (bad < 0) bad = q; if (p[q].off < least) least = p[q].off; }
    else if (p[q].failed >= 0 && p[q].nm > 0) nm += p[q].nm;
    else if (p[q].failed >= 0 && p[q].off + p[q].failed - first < least) least = p[q].off + p[q].failed - first;
  }
  if (least < n) for (int q = 0; q < np; q++) if (p[q].code == PA_VEC_OK && p[q].nm > 0 && p[q].off + p[q].m[0] < least) least = p[q].off + p[q].m[0];   /* (the host goes on from one place: from the first iteration that is not settled) */
  char *kept = a->results;
  if (late) {   /* (what has not ended writes its part into the row it was launched with; the program gets a new one with what is done, and only then may the old one go) */
    host_row(a, j->row, j->desc, lost ? 0 : done + least);
    for (int q = 0; q < np; q++) if (!p[q].over) part_over(j, &p[q], kept);
  }
  if (!sent && !lost) { if (j->tag) pa_sched_note("divided tag=%ld least=0 -> next", j->tag); return NEXT_DEVICE; }   /* (nothing was queued anywhere: a single device is asked, or the host does it) */
  atomic_fetch_add(&loops_divided, 1); atomic_fetch_add(&loops_parts, np);
  if (j->tag) pa_sched_note("divided tag=%ld least=%lld -> %s", j->tag, (long long)(lost ? 0 : least < n ? least : -1), lost ? "lost" : "end");
  int64_t *m = NULL;
  if (!lost && least == n && nm > 0) {
    if (!(m = malloc((size_t)nm * sizeof *m))) { for (int q = 0; q < np; q++) if (p[q].nm > 0 && p[q].off + p[q].m[0] < least) least = p[q].off + p[q].m[0]; }   /* (no memory for the list: from the first of them on) */
    else for (int q = 0, k = 0; q < np; q++) for (int64_t h = 0; h < p[q].nm; h++) m[k++] = done + p[q].off + 1 + p[q].m[h];
  }
  for (int q = 0; q < np; q++) { if (p[q].over) free(p[q].m); p[q].m = NULL; }
  if (!lost) stress_point();
  for (int q = 0; q < np; q++) if (p[q].code == PA_VEC_OK) atomic_fetch_add(&done_on[p[q].i], 1);
  if (lost) {
    if (!late) host_row(a, j->row, j->desc, 0);
    body_outcome(B_LOST); for (int q = 0; q < np; q++) if (p[q].code == PA_VEC_LOST) met_loss(p[q].i, -1);
    return -1;
  }
  back = least < n ? n - least : nm; if (bad < 0) parts_teach(j, p, np, back);
  atomic_fetch_add(&body_iterations_device, n - back); atomic_fetch_add(&body_iterations_redone, back);
  if (pa_vec_verify) for (int q = 0; q < np; q++) if (p[q].code == PA_VEC_OK) note_given(j, p[q].i, done + p[q].off, p[q].n < least - p[q].off ? p[q].n : least - p[q].off);
  if (least < n) {
    *j->count = done + least;
    return body_outcome(bad < 0 ? B_FLAG : p[bad].code == PA_VEC_BROKEN ? B_BROKEN : p[bad].code == PA_VEC_LATE ? p[bad].gave == WAIT_BEHIND ? B_ASIDE : B_LATE : B_REFUSED);
  }
  if (nm > 0) { *j->marks = m; *j->count = nm; body_outcome(B_MARKED); return 2; }
  body_outcome(B_DONE); return 1;
}
/* (V8h3) the devices that have no text of the loop yet and would need one for a turn on that side, where a build costs something */
static unsigned texts_wanted(const body_job *j, const body_cut *cut, int side) {
  unsigned w = 0;
  if (side == PA_LEARN_DIVIDED) { for (int q = 0; q < cut->np; q++) w |= 1u << cut->p[q].i; } else if (side > PA_LEARN_HOST) w = 1u << (side - 1) / 2;
  return w & j->lack;
}
static void side_left_out(body_job *j, int c) { j->m--; memmove(&j->s[c], &j->s[c + 1], (size_t)(j->m - c) * sizeof *j->s); }
/* (V8h) where the loop's next result is made: in the shared memory of the device that takes VEC storage where that device has the loop in place, or where the loop
   would go there (or be tried there) if this turn's result had lain there with the rows it reads; on the heap otherwise: a page of shared memory costs a loop
   on the host up to its own time again.  Asked behind the first choice of a turn, load_mu held; the line `next` says why */
static void next_place(const body_job *j, const body_offer *o, const body_cut *cut, unsigned fits) {
  pa_learnt *l = j->noted; if (!l) return;
  const int p = __atomic_load_n(&placing, __ATOMIC_RELAXED); int want = 0; const char *why = "none"; double moves = 0; pa_sched_range w[PA_VECBODY_FIELDS]; int nw = 0;
  if (p >= 0 && fits >> p & 1 && o[p].way == WAY_PLACE) {   /* (V8h3: a device whose text is not built yet would have it, had it the text) */
    const int has = (int)atomic_load(&l->k) - 1 == side_of(p, WAY_PLACE); want = has || j->put_off >> p & 1; why = has ? "has" : want ? "text" : "elsewhere";
  } else if (p >= 0 && fits >> p & 1) {
    int there = j->a->count * j->a->es >= (tune_min_shared >= 0 ? tune_min_shared : devices[p].min_shared); const double each = o[p].alone >= 0 ? o[p].each : body_each(p, j->dev, j->ns_each), alone = o[p].alone >= 0 ? o[p].alone : body_time(p, j->n, each, j->ns_each); why = "small";
    for (int f = 0; f < j->dev->nfields && there; f++) if (j->dom[f] != NO_BYTES) { there = j->dom[f] == shared_domain[p]; why = "rows"; if (there) w[nw++] = (pa_sched_range){ j->lo[f], (size_t)j->bytes[f], 0 }; }
    if (there) why = "time";
    if (there && alone >= 0 && j->ns_each > 0 && !(devices[p].launch_most > 0 && alone > devices[p].launch_most)) {
      pa_learn_side s[2 + VEC_DEVICES]; int m = 0, tried, at; double price = 0;
      for (int q = 0; q < j->m; q++) if (j->s[q].side != side_of(p, WAY_COPIES) && (j->s[q].side != PA_LEARN_DIVIDED || divided_counts(j, p, alone))) s[m++] = j->s[q];
      for (unsigned x = texts_wanted(j, cut, side_of(p, WAY_PLACE)); x; x = 0) price = pa_learn_build_price(&builders[p], text_bytes(p, j->dev), build_start(p));
      at = m; s[m++] = (pa_learn_side){ .side = side_of(p, WAY_PLACE), .ahead = j->queue[p], .alone = alone, .count = (double)j->n * each, .price = price };
      want = pa_learn_choose_at(&learnt, j->noted, j->dev, j->loop, j->a->count, s, m, &tried, 1) == at; why = "slower";
      if (want && !plan_driver) {   /* (the moves of its rows are asked only where the loop would go there without them) */
        double home = 0, back = 0, mv = pa_sched_moves_loop(&devices[p], w, nw, &home, &back, -j->tag); moves = mv > 0 ? mv + back : 0;
        const size_t rb = (size_t)(j->a->count * j->a->es); int used = 0; double rhome = 0; const void *rp = pa68_gc_next_lying(shared_domain[p], rb, &used); moves += pa_sched_result(&devices[p], rp, rb, used, -j->tag, &rhome);   /* (and the result, which would lie there: its granules are counted as well) */
        s[at].ahead += moves; want = mv >= 0 && pa_learn_choose_at(&learnt, j->noted, j->dev, j->loop, j->a->count, s, m, &tried, 1) == at; why = "moves";
      }
      if (want) why = "would";
    }
  }
  if (j->tag) pa_sched_note("next tag=%ld dev=%d why=%s least=%lld moves=%.17g -> %s", j->tag, p, why, p < 0 ? 0 : (long long)(tune_min_shared >= 0 ? tune_min_shared : devices[p].min_shared), moves, want ? "shared" : "heap");
  pa_learn_next_is(l, 1 + want);
}
/* the choice, and the loop's time added to the load of the device chosen in the same breath: two tasks that choose at once take two devices.
   (V8h) By the model the host is one side more: its forecast is the loop's time by its first iterations, shared among the loops that the pool computes.  Between
   the sides pa68vec_learn.h decides; `margin` weighs the host's forecast.  Where the host has the loop, its turn begins here */
static int body_choose(body_job *j, const body_offer *o, unsigned fits, unsigned asked, body_part *p, body_cut *cut) {
  pthread_mutex_lock(&load_mu);
  int best = -1, loops = host_loops; double least = 0; int64_t now = clock_ns(); unsigned may = 0, can = 0; const unsigned open = fits & ~asked; j->lack = 0;
  j->tried = 0; j->m = 1; j->s[0] = (pa_learn_side){ .side = PA_LEARN_HOST, .ahead = (j->homes > 0 ? j->homes : 0) * PA_LEARN_MARGIN / margin, .alone = j->th * (1 + loops) * PA_LEARN_MARGIN / margin };   /* (its rows come home first) */
  for (int i = 0; i < ndevices; i++) {
    int64_t q = load_quiet(i, now); j->queue[i] = (double)(loads[i].sum > q ? loads[i].sum : q) * 1e-9;   /* (what stands before each) */
    if (!(open >> i & 1) || devices[i].set_aside) continue;
    if (o[i].way != WAY_NONE) can |= 1u << i;
    if (build_start(i) > 0 && offload == 0 && !pa_learn_ready(&learnt, j->dev, i)) j->lack |= 1u << i;
    if (!o[i].pays) continue;
    may |= 1u << i;
    if (offload == 0) { j->s[j->m++] = (pa_learn_side){ .side = side_of(i, o[i].way), .ahead = j->queue[i] + (o[i].t - o[i].alone) + o[i].back, .alone = o[i].alone, .count = o[i].count }; continue; }
    double at = o[i].t < 0 ? INFINITY : j->queue[i] + o[i].t;   /* (offload=always: a device whose time is not known behind all others) */
    if (best < 0 || at < least || (at == least && o[i].count < o[best].count)) best = i, least = at;
  }
  if (offload == 0) {
    int c = 0; j->builds = 0; j->shared_at = INFINITY;
    /* (V8h4) the division, where two devices or more can share the loop */
    if (cut->off || !(can & (can - 1))) can = 0; else can &= body_sharers(j, open);
    if (can & (can - 1)) {
      const int there = cut_look(j, can, now, cut); if (j->tag) cut_line(j, can, cut, now);
      if (there) {
        pa_learn_division(&learnt, j->dev, j->a->count, cut->sign); const double k = pa_learn_known(&learnt, j->dev, pa_learn_size(j->a->count), PA_LEARN_DIVIDED), all = cut->end - cut->alone + (k > 0 ? k : 1) * cut->alone;
        int shorter = 1; j->shared_at = all; for (int q = 1; q < j->m; q++) if (j->s[q].side % 2 == 1 && !divided_counts(j, (j->s[q].side - 1) / 2, j->s[q].alone)) shorter = 0;
        if (shorter) j->s[j->m++] = (pa_learn_side){ .side = PA_LEARN_DIVIDED, .ahead = cut->end - cut->alone, .alone = cut->alone };
      }
    }
    /* (V8h3) a device whose text is not built gets the loop when the build is paid: by what this turn gains over the side that would have it otherwise, and what the
       loop's turns have lost so far.  Until then the choice is made without that device.  A try gains nothing: the build is a part of the loss that made it due, and
       every text that it wants is built */
    for (int q = 1; q < j->m && j->lack; q++) for (unsigned w = texts_wanted(j, cut, j->s[q].side); w; w &= w - 1) {
      const int i = __builtin_ctz(w); j->s[q].price += pa_learn_build_price(&builders[i], text_bytes(i, j->dev), build_start(i)); }
    while (j->m > 1) {
      c = pa_learn_choose_at(&learnt, j->noted, j->dev, j->loop, j->a->count, j->s, j->m, &j->tried, 0); if (!c) break;
      const unsigned want = texts_wanted(j, cut, j->s[c].side); if (!want) break;
      if (j->tried) {
        pa_learn_paid(&learnt, j->dev); j->builds = want;
        if (j->tag) for (unsigned w = want; w; w &= w - 1) { const int i = __builtin_ctz(w); pa_sched_note("build tag=%ld dev=%d bytes=%lld price=%.17g gain=0 -> tried", j->tag, i, (long long)text_bytes(i, j->dev), pa_learn_build_price(&builders[i], text_bytes(i, j->dev), build_start(i))); }
        break;
      }
      const int i = __builtin_ctz(want);
      if (want & (want - 1)) { side_left_out(j, c); c = 0; continue; }   /* (a division builds one text at a time; where more are wanted, a single device's is the next) */
      pa_learn_side s[2 + VEC_DEVICES]; int m = 1, other; s[0] = j->s[0];   /* (weighed against the sides that need no build: a gain over a device that has no text either is none) */
      for (int q = 1; q < j->m; q++) if (q != c && j->s[q].side != PA_LEARN_DIVIDED && !(j->s[q].price > 0)) s[m++] = j->s[q];
      const int e = m > 1 ? pa_learn_choose_at(&learnt, j->noted, j->dev, j->loop, j->a->count, s, m, &other, 1) : 0;
      const double gain = s[e].ahead + s[e].k * s[e].alone - (j->s[c].ahead + j->s[c].k * j->s[c].alone), price = j->s[c].price;
      const int now = pa_learn_build(&learnt, j->dev, i, gain, price);
      if (j->tag) pa_sched_note("build tag=%ld dev=%d bytes=%lld price=%.17g gain=%.17g -> %s", j->tag, i, (long long)text_bytes(i, j->dev), price, gain, now ? "now" : "later");
      if (now) { j->builds = want; break; }
      if (j->s[c].side != PA_LEARN_DIVIDED) j->put_off |= 1u << i;
      atomic_fetch_add(&builds_put_off, 1); side_left_out(j, c); c = 0;
    }
    if (j->m == 1 && !j->put_off) j->s[0].k = 0;   /* (not worked out) */
    j->side = j->s[c].side; j->k = j->s[c].k; j->foreseen = c ? j->s[c].alone : j->th; if (c) best = j->side == PA_LEARN_DIVIDED ? DIVIDED : (j->side - 1) / 2;
    if (j->tried) atomic_fetch_add(&asked_again, 1);
    j->host_since = now; if (best < 0) { host_tick(now); host_loops++; own_loops++; j->host_sum = host_sum; }
  }
  if (j->tag) choice_line(j, o, fits, may, asked, now, loops, best);
  if (offload == 0 && !j->noted) j->noted = pa_learn_place(&learnt, j->dev, pa_learn_size(j->a->count), PA_LEARN_LOOP, 0);   /* (the choice has made it, where a device could have the loop) */
  if (offload == 0 && !asked) next_place(j, o, cut, fits);
  if (best == DIVIDED) {   /* (its parts' loads in the same breath) */
    j->sent = 0; j->off = cut->end - cut->alone; j->cut = cut;
    for (int q = 0; q < cut->np; q++) {
      body_part *b = &cut->p[q]; b->loaded = 1; b->load = load_ns(b->t); load_on(b->i, b->load, now);
    }
  } else if (best >= 0) {
    j->sent = 0; j->off = j->moves = o[best].t - o[best].alone;   /* (V8h) what stands before the launch: the moves as foreseen, a text's build and the wait behind other launches as they were */
    *p = (body_part){ .i = best, .n = j->n, .way = o[best].way, .bytes = o[best].bytes, .t = o[best].t, .loaded = 1, .load = load_ns(offload == 0 ? o[best].t - o[best].alone + j->k * o[best].alone : o[best].t) };
    load_on(best, p->load, now);
  }
  pthread_mutex_unlock(&load_mu);
  return best;
}
/* (V8h4) the loop divided as the choice cut it: 1, 2, 0 and -1 as pa_x_vec_body answers, NEXT_DEVICE where nothing was launched: the choice is made again without a division */
static int body_divide_on(body_job *j, body_cut *c) {
  body_part *p = c->p; int np = c->np, r = 0; unsigned out;
  for (int q = 0; q < np && !r; q++) if ((r = part_ready(j, &p[q])) != 0) {
    for (int k = 0; k < np; k++) if (k != q || r != PART_LOST) part_unload(j, &p[k]);
    if (j->tag) pa_sched_note("divided tag=%ld least=0 -> %s", j->tag, r == PART_LOST ? "lost" : "again");
    return r == PART_LOST ? body_lost(j, &p[q], p[q].i) : NEXT_DEVICE;
  }
  stress_point();
  if ((r = rows_ready(j, &p[0])) != 0) {
    for (int q = 0; q < np; q++) part_unload(j, &p[q]);
    if (j->tag) pa_sched_note("divided tag=%ld least=0 -> %s", j->tag, r < 0 ? "lost" : "end");
    return r < 0 ? r : 0;
  }
  if (!body_rooms(j, p, np, &out, &r)) return out ? NEXT_DEVICE : r;
  for (int q = 0; q < np; q++) part_launch(j, &p[q]);
  parts_wait(j, p, np);
  return body_combine(j, p, np, c->end);
}
/* what the parts teach, where nothing came back: every device's factor, from what its launch took without its result's copy home (body_combine).  The lines stand under the lock
   together, so that no other task's choice lies between them */
static void parts_teach(body_job *j, const body_part *p, int np, int64_t back) {
  body_cut *c = j->cut; if (!c) return;   /* (not the model's) */
  j->measured = 1; j->marked = (double)back; j->modelled = 0; double copied = j->homes > 0 ? j->homes : 0, stood = 0;   /* (copied: the rows' copies one behind the other, by the records) */
  pthread_mutex_lock(&load_mu);
  for (int q = 0; q < np; q++) {
    int i = p[q].i; double home = (double)(p[q].n * j->a->es) / device_rates[i].cout, took = sim_clock ? p[q].modelled : p[q].took - home; if (!(took > p[q].took / 16) && !sim_clock) took = p[q].took / 16;
    copied += (double)(j->packed + (j->dev->record_bytes > 0 ? j->dev->record_bytes : 0)) / device_rates[i].cin;
    if (copied + p[q].modelled + home > j->modelled) j->modelled = copied + p[q].modelled + home;
    stood = fmax(stood, copied + fmax(p[q].waited, 0) + c->k[i] * c->part[q] + home);
    if (back == 0) pa_learn_part(&learnt, j->dev, j->loop, j->a->count, PA_LEARN_PART + i, c->k[i], c->part[q], took);
    if (j->tag) pa_sched_note("part-took tag=%ld dev=%d told=%d foreseen=%.17g waited=%.17g launch=%.17g took=%.17g", j->tag, i, back == 0, c->part[q], sim_clock ? -1.0 : fmax(p[q].waited, 0), sim_clock ? p[q].modelled : p[q].took, took);
  }
  if (!sim_clock) {   /* (what the parts waited behind other launches is known now: the end with those waits, over the one without any, in the place of the loads; what the choice and their texts took stays) */
    const double before = j->off - (c->end - c->alone); stood = fmax(stood - c->alone, 0); j->off = before + stood; if (j->tag) pa_sched_note("stood tag=%ld before=%.17g waits=%.17g", j->tag, before, stood);
  }
  pthread_mutex_unlock(&load_mu);
}
static __thread int behind_launch;   /* whether this thread's last loop waited for a launch */
void pa_x_vec_second_end(void *given);   /* (rt/c/pa68vec_look_loops.h) */
/* a loop leaves the layer with r: a loss that was told and that it has not met itself.  What its first iterations gave may have lain there, so the host has the whole loop */
static int loop_leaves(int r, pa_dpar_for_args *a, void *row, const void *desc, int64_t **marks, turn_record *turn, void **given) {
  unsigned lost = told_and_unmet(); if (!lost) return r;
  if (r != -1) { if (turn->on) { pa_x_vec_turn(turn, 0, clock_ns(), 0, 0); turn->on = 0; } host_row(a, row, desc, 0); }
  free(*marks); *marks = NULL; if (*given) { pa_x_vec_second_end(*given); *given = NULL; }   /* (no device has given anything) */
  met_losses(lost, -1); return -1;
}
static int vec_body(void *args, const pa_vecbody *dev, int64_t done, double ns_each, void *row, const void *desc, int64_t **marks, int64_t *count, turn_record *turn, void **given) {
  *marks = NULL; *count = done; const double t0 = (double)((const int64_t *)(const void *)turn)[1] * 1e-9; memset(turn, 0, sizeof *turn);   /* (t0: the offer) */
  pa_dpar_for_args *a = (pa_dpar_for_args *)args;
  if (!atomic_load(&adopted) || !dev || (dev->format != PA_VECBODY_FORMAT && dev->format != PA_VECBODY_TOGETHER)) return 0;
  reap();
  int64_t n = a->count - done;
  if (sim_clock) { const double behind = behind_launch ? sim_says("sim.first_behind") : -1, v = behind >= 0 ? behind : sim_says("sim.first_each"); if (v >= 0) ns_each = v * 1e9; }   /* (sim.first_behind: more slowly behind a wait) */
  if (offload == 2) return body_outcome(B_NEVER);
  if (dev->nfields > PA_VECBODY_FIELDS) return body_outcome(B_FIELDS);
  int any = 0, takes = 0; unsigned fits = 0;
  if (!usable()) return body_outcome(B_ASIDE);   /* (every device was set aside since the program last looked) */
  for (int k = 0; k < ndevices; k++)
    if (!devices[k].set_aside && body_fits(k, dev, 1)) { any = 1; if (body_fits(k, dev, 2)) { takes = 1; if (body_fits(k, dev, 0)) fits |= 1u << k; } }
  if (!fits) return body_outcome(!any ? B_NO_RUNNER : !takes ? B_NO_TEXT : B_INEXACT);
  const long tag = verbose_level >= 2 ? (load_tag += 2) : 0; pa_learnt *noted = NULL;   /* (V8h: the loop's place in the table, where it has one) */
  if (offload == 0) {   /* (V8h: what the first iterations say) */
    const double said = ns_each; if (tag) pthread_mutex_lock(&load_mu);   /* (for the order of the log's lines alone) */
    noted = pa_learn_place(&learnt, dev, pa_learn_size(a->count), PA_LEARN_LOOP, 0); ns_each = pa_learn_first(noted, said, behind_launch);
    if (tag) pa_sched_note("first tag=%ld entry=%#lx count=%lld each=%.17g behind=%d -> %.17g", tag, (unsigned long)(uintptr_t)dev, (long long)a->count, said, behind_launch, ns_each);
    if (tag) pthread_mutex_unlock(&load_mu);
    behind_launch = 0;
  }
  body_job j; j.given = given; j.a = a; j.dev = dev; j.done = done; j.n = n; j.ns_each = ns_each; j.row = row; j.desc = desc; j.marks = marks; j.count = count;
  j.nw = 0; j.packed = 0; j.homes = 0; j.beyond = 0; j.sent = 0; j.parts = 0; j.th = (double)n * ns_each * 1e-9 / (double)pa_x_pool_workers();
  j.tag = tag; j.noted = noted; j.loop = pa_vec_hand_body(dev); j.measured = j.tried = 0; j.off = 0; j.put_off = 0; j.builds = 0; j.shared_at = INFINITY; j.cut = NULL; body_cut cut; cut.sign = 0;
  captured_rows(a, dev, j.lo, j.bytes, j.dom);
  for (int f = 0; f < dev->nfields; f++) {   /* (V7c) by copies: the rows packed into one buffer, each range at a multiple of 16 */
    j.packed_at[f] = j.packed;
    if (j.bytes[f] > 0) { j.w[j.nw++] = (pa_sched_range){ j.lo[f], (size_t)j.bytes[f], 0 }; j.packed += (j.bytes[f] + 15) & ~(int64_t)15; }
  }
  char *res = a->results + done * a->es;
  j.w[j.nw++] = (pa_sched_range){ res, (size_t)(n * a->es), 1 }; j.dom[dev->nfields] = domain_whole(res, n * a->es);
  body_offer o[VEC_DEVICES]; int copied = 0, pays = 0;
  for (int k = 0; k < ndevices; k++) if (fits >> k & 1) { o[k].way = body_way(k, j.dom, dev->nfields + 1); copied |= o[k].way == WAY_COPIES; }
  int several = ndevices > 1 && loops_mode != 1 && !plan_driver && __builtin_popcount(fits) > 1 && n > 1;   /* (V9b) */
  if (several) { several = 0; for (int k = 0; k < ndevices; k++) if (fits >> k & 1 && o[k].way != WAY_NONE) several++; several = several > 1; }
  cut.off = !several || loops_mode != 0;
  if (copied || several || offload == 0) j.homes = homes_time(&j);   /* (V8h2b: before the host has the loop too) */
  int why = B_UNREACHABLE;   /* where no device takes it: what stood in the way of the one that came nearest to it */
  static const char near[B_N] = { [B_UNREACHABLE] = 1, [B_BUDGET] = 2, [B_UNKNOWN] = 3, [B_HOST] = 4, [B_LONG] = 5 };
  for (int k = 0; k < ndevices; k++) if (fits >> k & 1) {
    body_look(k, &j, &o[k]);
    if (o[k].pays) { pays = 1; continue; }
    if (near[o[k].why] > near[why]) why = o[k].why;
  }
  if (pays && near[B_HOST] > near[why]) why = B_HOST;   /* (V8h: a device can have it, so where it stays the choice kept it) */
  if (j.tag) loop_line(&j);
  unsigned asked = 0; int r = several && (offload != 0 || loops_mode == 2) ? body_divided(&j, o, fits) : NEXT_DEVICE, i = 0; body_part q; j.parts = 0;
  while (r == NEXT_DEVICE && (fits & ~asked) && (i = body_choose(&j, o, fits, asked, &q, &cut)) >= 0) {
    j.off += now_s() - t0;   /* (another device was asked first) */
    j.parts = i == DIVIDED; r = i == DIVIDED ? body_divide_on(&j, &cut) : body_on(&j, &q); j.parts = 0;
    if (i != DIVIDED) part_unload(&j, &q);
    if (offload == 0 && !j.measured && j.tried) { pthread_mutex_lock(&load_mu); pa_learn_ended(&learnt, dev, a->count, j.side); if (j.tag) pa_sched_note("untold tag=%ld side=%d", j.tag, j.side); pthread_mutex_unlock(&load_mu); }
    if (i == DIVIDED) { cut.off = 1; j.cut = NULL; continue; }   /* (asked again, where nothing was launched, without a division) */
    if (j.tag) pa_sched_note("asked tag=%ld dev=%d sent=%d -> %s", j.tag, i, j.sent, r == NEXT_DEVICE ? "next" : r < 0 ? "lost" : "end");
    if (r == NEXT_DEVICE && !asked) why = j.why;
    asked |= 1u << i;
  }
  if (j.measured) behind_launch = 1;
  if (offload == 0 && j.measured) *turn = (turn_record){ 1, dev, j.loop, j.noted, a->count, 0, j.host_since, cut.sign, j.k, j.foreseen, j.off, j.modelled, j.marked, j.tag, j.side, j.tried };
  if (r != NEXT_DEVICE) return r;
  if (offload == 0 && i < 0) {   /* (V8h) the choice said the host */
    const int account = j.m > 1 || j.noted;   /* (a loop that no device can have as its rows lie, but that has been noted: its account goes on) */
    *turn = (turn_record){ account ? 2 : 3, dev, j.loop, j.noted, a->count, j.host_sum, j.host_since, 0, j.k, j.foreseen, j.homes > 0 ? j.homes : 0, 0, (double)n, j.tag, PA_LEARN_HOST, j.tried };
  }
  if (j.beyond) {   /* (its rows lie on the device that had no room for the loop: the host reads them next) */
    unsigned lost = home_for_host(j.w, j.nw - 1, &j.beyond);
    body_outcome(why);
    if (lost) { if (turn->on) { pa_x_vec_turn(turn, 0, clock_ns(), 0, 0); turn->on = 0; } host_row(a, row, desc, 0); met_losses(lost, -1); return -1; }   /* (F3: the whole loop on the host; V8h: which is no turn, and is no more counted: a row may fail) */
    return 0;
  }
  return body_outcome(why);
}
#include "pa68vec_look_loops.h"   /* (V11) the second look at a loop */
/* (V8a's review, F5) counted while it is in the layer, as an offer is: a run that a failure of another task ends then says so in
   the last line of the scheduler's log, whose judge knows by it that the lines of this one are cut */
int pa_x_vec_body(void *args, const pa_vecbody *dev, int64_t done, double ns_each, void *row, const void *desc, int64_t **marks, int64_t *count, void *turn, void **given) {
  if (verbose_level >= 2) atomic_fetch_add(&in_flight, 1);
  int r = loop_leaves(vec_body(args, dev, done, ns_each, row, desc, marks, count, turn, given), args, row, desc, marks, turn, given);
  if (verbose_level >= 2) atomic_fetch_sub(&in_flight, 1);
  return r;
}
/* the end of every collection, also while an offer waits (counted: tests/tools/vec-check.py reads that the waiting thread
   did not hold a collection up) */
#include "pa68vec_fork.h"   /* (X289) the child of a fork */
static void note_collection(void) {
  if (atomic_load(&waiting) > 0) atomic_fetch_add(&waited_collections, 1);
  if (atomic_load(&building) > 0) atomic_fetch_add(&built_beside, 1);
}

/* the runtime's fault handler asks first (a signal handler: no lock, no allocation); (X172d) a granule that a lost device
   held, read by the host before the layer met the loss, ends the program as the layer would */
int pa_x_vec_fault(void *address) {
  if (forked) return fork_fault(address);
  if (!atomic_load(&published)) return 0;
  for (int i = 0; i < ndevices; i++) {
    int r = backend_of[i]->fault ? backend_of[i]->fault(address) : 0;
    if (r == 2) die_lost();
    if (r) return 1;
  }
  return 0;
}

static void say(const char *line) {   /* in one write (the C library's fprintf cuts what is longer than 128 bytes into several): the child of a fork, and its parent, write there too */
  const size_t n = strlen(line); char *b = malloc(n + 1); if (!b) { fputs(line, stderr); fputc('\n', stderr); return; }
  memcpy(b, line, n); b[n] = '\n'; fwrite(b, 1, n + 1, stderr); free(b);
}
static const char *kinds_text(int k, char *b) {
  b[0] = 0; for (int i = 0; i < 4; i++) if (k & (1 << i)) sprintf(b + strlen(b), "%sM%d", b[0] ? "," : "", i);
  if (!b[0]) strcpy(b, "none");
  return b;
}
static void report(void) {
  char b[800], k1[16], k2[16];
  if (list_too_long) { snprintf(b, sizeof b, "pa68 vec: the list of PA68_VEC has %zu bytes, more than the %zu the layer takes: nothing is attached", list_too_long, sizeof list_text - 1); say(b); return; }
  if (!list_text[0]) { say("pa68 vec: nothing attached (no list, or the list none)"); return; }
  snprintf(b, sizeof b, "pa68 vec: the list %s (from %s)", list_text, getenv("PA68_VEC") ? "PA68_VEC" : "--vec"); say(b);
  if (!atomic_load(&published)) { say("pa68 vec: the devices were not attached when the program ended"); return; }
  for (int i = 0; i < nnotes; i++) { snprintf(b, sizeof b, "pa68 vec: %s", notes[i]); say(b); }
  if (nnotes_out) { snprintf(b, sizeof b, "pa68 vec: %d notes like these are left out", nnotes_out); say(b); }
  for (int i = 0; i < ndevices; i++) {
    pa_vec_device *d = &devices[i];
    snprintf(b, sizeof b, "pa68 vec: device %s %d \"%s\" (%s, uuid %s, by %s): %s%s", d->library, d->ordinal, pa_vec_get_text(&d->rec, "name", "?"),
             pa_vec_get_text(&d->rec, "kind", "?"), pa_vec_get_text(&d->rec, "uuid", "none"), d->item, d->set_aside ? "set aside: " : "attached",
             d->set_aside ? d->why : ""); say(b);
    snprintf(b, sizeof b, "pa68 vec:   facts: %s", d->facts[0] ? d->facts : "none"); say(b);
    if (d->set_aside && !d->aside_in_run) continue;
    snprintf(b, sizeof b, "pa68 vec:   memory: %lld bytes, %lld free; kinds announced %s, usable %s; fresh shared memory zero: %s; unified: %s",
             (long long)d->memory_total, (long long)d->memory_free, kinds_text(d->kinds_announced, k1),
             kinds_text(d->kinds, k2), d->shared_zero ? "yes" : "not known (filled)", d->unified ? "yes" : "no"); say(b);
    if (atomic_load(&adopted)) {
      if (shared_domain[i]) snprintf(b, sizeof b, "pa68 vec:   budget %lld (%s), shared domain %d%s", (long long)d->budget, budget_from[i], shared_domain[i], placing == i ? ", takes VEC storage" : "");
      else snprintf(b, sizeof b, "pa68 vec:   budget %lld (%s), %s", (long long)d->budget, budget_from[i], d->why);
      say(b);
    }
    if (backend_of[i]->report) backend_of[i]->report(d, say);
  }
  /* (X172d) the word native code asks before a C function: the granules that lie on a device, which the backends' own
     counts above add up to (tests/tools/devices-check.py and vec-check.py hold the two together); (X195) read at the
     moment of the counts: the sim's report has let what was queued run (its moves home would land between the two) */
  snprintf(b, sizeof b, "pa68 vec: granules that lie on a device (the word asked before a C function): %d", (int)atomic_load(&pa_vec_away)); say(b);
  if (!pa_vec_on) say("pa68 vec: no device is used (none was attached, or every one was set aside): VEC is HEAP");
  else if (!atomic_load(&adopted)) say("pa68 vec: not adopted: no vector generator ran while the devices were attached");
  /* (X172d) what became of the offers */
  long all = 0; for (int o = 0; o < O_N; o++) all += atomic_load(&outcomes[o]);
  if (all > 0) {
    int k = snprintf(b, sizeof b, "pa68 vec: offers %ld:", all);
    for (int o = 0; o < O_N && k < (int)sizeof b; o++) if (atomic_load(&outcomes[o])) k += snprintf(b + k, sizeof b - (size_t)k, " %ld %s;", atomic_load(&outcomes[o]), outcome_names[o]);
    say(b);
  }
  for (int i = 0; i < ndevices; i++) if ((all > 0 || ndevices > 1) && atomic_load(&done_on[i])) {   /* (V9a: among several devices also where loops alone went there) */
    snprintf(b, sizeof b, "pa68 vec:   done on device %s %d: %ld", devices[i].library, devices[i].ordinal, atomic_load(&done_on[i])); say(b);
  }
  long bodies = 0; for (int o = 0; o < B_N; o++) bodies += atomic_load(&body_outcomes[o]);
  if (bodies > 0) {   /* (V7b) what became of the bodies offered */
    long noted = 0, on_heap = 0;
    for (int q = 0; q < LEARNT; q++) if ((atomic_load(&learnt_at[q].key) & 31) == PA_LEARN_LOOP && atomic_load(&learnt_at[q].k)) { noted++; on_heap += pa_learn_next(&learnt_at[q]) == 1; }
    int k = snprintf(b, sizeof b, "pa68 vec: bodies %ld:", bodies);
    for (int o = 0; o < B_N && k < (int)sizeof b; o++) if (atomic_load(&body_outcomes[o])) k += snprintf(b + k, sizeof b - (size_t)k, " %ld %s;", atomic_load(&body_outcomes[o]), body_names[o]);
    say(b);
    snprintf(b, sizeof b, "pa68 vec:   iterations of bodies on a device %ld, given back by it to the host %ld; results made in shared memory %ld, "
             "rows of the host's given for a launch given up or lost %ld; loops noted %ld (one a size), their next results on the heap %ld, sides tried again %ld, turns elsewhere for want of a text %ld; "
             "collections beside the build of a text %ld",
             atomic_load(&body_iterations_device), atomic_load(&body_iterations_redone), atomic_load(&body_shared_results), atomic_load(&body_host_rows),
             noted, on_heap, atomic_load(&asked_again), atomic_load(&builds_put_off), atomic_load(&built_beside)); say(b);
    if (atomic_load(&loops_divided)) { snprintf(b, sizeof b, "pa68 vec:   loops divided among devices %ld, into %ld parts", atomic_load(&loops_divided), atomic_load(&loops_parts)); say(b); }   /* (V9b) */
  }
  pa_vec_hand_report(say);   /* (V8g) */
  if (atomic_load(&split_runs)) {   /* (X177f) */
    snprintf(b, sizeof b, "pa68 vec: computations divided between a device and the host: %ld; elements on a device %lld, on the host %lld; helpers called %ld, came %ld",
             atomic_load(&split_runs), (long long)atomic_load(&split_dev_elems), (long long)atomic_load(&split_host_elems), atomic_load(&split_called), atomic_load(&split_came)); say(b);
  }
  if (atomic_load(&cut_offers)) {
    snprintf(b, sizeof b, "pa68 vec: computations cut into pieces: %ld, in %ld pieces, %ld of them launched while the one before ran", atomic_load(&cut_offers),
             atomic_load(&cut_pieces), atomic_load(&cut_beside)); say(b);
  }
  if (atomic_load(&kept_late)) {
    pthread_mutex_lock(&pending_mu);
    long hang = 0;
    for (int i = 0; i < ndevices; i++) for (const kept_launch *n = kept_on[i]; n && pa68_gc_in_use(n) && (!n->ref[0] || pa68_gc_in_use(n->ref[0])); n = n->next) hang++;
    if (hang != atomic_load(&kept_late) - atomic_load(&given_back)) atomic_fetch_add(&freed_early, 1);   /* (what is on no chain, or gone from it) */
    pthread_mutex_unlock(&pending_mu);
    snprintf(b, sizeof b, "pa68 vec: launches kept with their storage after the offer stopped waiting: %ld, given back: %ld, at most %ld at a time%s%s", atomic_load(&kept_late),
             atomic_load(&given_back), atomic_load(&kept_most), atomic_load(&freed_early) ? "; A RESULT FREED BEFORE ITS DEVICE ENDED IT" : "",
             atomic_load(&rows_freed_early) ? "; A ROW A BODY READ FREED BEFORE ITS DEVICE ENDED IT" : ""); say(b);
    if (atomic_load(&room_waits)) {
      snprintf(b, sizeof b, "pa68 vec: waits for a place among them: %ld, %.1f ms in all, the longest %.1f ms", atomic_load(&room_waits), (double)atomic_load(&room_ns) * 1e-6, (double)atomic_load(&room_longest) * 1e-6); say(b);
    }
  }
  if (atomic_load(&adopted)) pa_sched_report(say);   /* (the scheduler's work, counted: the cost checks; under plan=driver too, where it is nothing) */
  if (atomic_load(&waited_collections) || atomic_load(&over_budget)) {
    snprintf(b, sizeof b, "pa68 vec: collections while an offer waited: %ld; asked for by a domain over its budgets: %ld",
             atomic_load(&waited_collections), atomic_load(&over_budget)); say(b);
  }
  snprintf(b, sizeof b, "pa68 vec: the offer's settings: offload=%s, margin %g, launch_limit %g s, the host's rates %s%s", offload == 0 ? "model" : offload == 1 ? "always" : "never",
           margin, launch_limit, host_from[0] ? host_from : have_host ? "from the record's [host] section" : "not known", plan_driver ? ", plan=driver" : ""); say(b);
  const char *which[3] = { "the host's memory", "shared memory", "the host's memory (shared memory was refused)" };   /* (V10: a user reads it) */
  for (int k = 0; k < ncounts; k++) for (int w = 0; w < 3; w++) if (counts[k].blocks[w]) {
    const char *at = pa_pos_hook ? pa_pos_hook(counts[k].site->node) : NULL;
    snprintf(b, sizeof b, "pa68 vec: site %d at %s: %lld blocks, %lld bytes in %s", site_known(counts[k].site) ? counts[k].site->site : 0, at ? at : "?",
             (long long)counts[k].blocks[w], (long long)counts[k].bytes[w], which[w]); say(b);
  }
  /* (X177a) what the table says of each site counted: format 2's description, as the compiler's pass found it */
  static const char *const access[4] = { "unknown", "none", "only before the first consumer", "after a consumer" };
  static const char *const offers[5] = { "?", "real", "int", "widen", "entier" };
  for (int k = 0; k < ncounts; k++) {
    const pa_vecsite *s = counts[k].site; const char *at = pa_pos_hook ? pa_pos_hook(s->node) : NULL;
    if (!site_known(s)) { snprintf(b, sizeof b, "pa68 vec: site at %s: a table of format %d, read as no data", at ? at : "?", s ? s->format : 0); say(b); continue; }
    if (s->format < 2) continue;
    char esc[160]; esc[0] = 0;
    static const char *const bits[6] = { "stored", "an unknown routine", "C", "yielded", "an unknown use", "code compiled apart" };
    for (int q = 0; q < 6; q++) if (s->escapes > 0 && (s->escapes >> q & 1)) snprintf(esc + strlen(esc), sizeof esc - strlen(esc), "%s%s", esc[0] ? ", " : "", bits[q]);
    snprintf(b, sizeof b, "pa68 vec: site %d at %s: consumers %d, host writes %s, host reads %s, escapes %s", s->site, at ? at : "?", s->consumers,
             s->host_writes >= -1 && s->host_writes <= 2 ? access[s->host_writes + 1] : "?", s->host_reads >= -1 && s->host_reads <= 2 ? access[s->host_reads + 1] : "?",
             s->escapes < 0 ? "unknown" : esc[0] ? esc : "none"); say(b);
    for (int q = 0; q < s->consumers && s->consumer; q++) {
      const pa_vecuse *c = &s->consumer[q]; const char *cat = pa_pos_hook && c->node ? pa_pos_hook(c->node) : NULL;
      char what[40]; if (c->kind == 2) snprintf(what, sizeof what, "body"); else snprintf(what, sizeof what, "offer %s op %d", offers[c->what >= 1 && c->what <= 4 ? c->what : 0], c->op);
      snprintf(b, sizeof b, "pa68 vec:   consumer %s at %s: loop depth %d, in loops with the generator %d", what, cat ? cat : "?", c->depth, c->shared); say(b);
    }
  }
  for (int w = 0; w < 3; w++) if (other_blocks[w]) {
    snprintf(b, sizeof b, "pa68 vec: sites not counted: %lld blocks, %lld bytes in %s", (long long)other_blocks[w], (long long)other_bytes[w], which[w]); say(b);
  }
}
static void at_end_work(void) {
  if (forked) {   /* (X289: devices, threads, counts and rows are the parent's) */
    if (verbose && list_text[0]) { fflush(stdout); say("pa68 vec: this process is the child of a fork: it has computed with the host alone; the devices are its parent's, and so is their report"); }
    return;
  }
  pthread_mutex_lock(&probe_mu);   /* no verification starts from now on, and one running ends with the program */
  ending = 1;
  if (probing > 0) kill(probing, SIGKILL);
  pthread_mutex_unlock(&probe_mu);
  int joined = !attach_started;
  if (attach_started) {   /* the report waits for the attach thread as long as a verification may take, never longer (F3) */
    struct timespec until; clock_gettime(CLOCK_REALTIME, &until);
    double t = (double)until.tv_sec + (double)until.tv_nsec * 1e-9 + (verbose ? probe_limit : 0.0);
    until.tv_sec = (time_t)t; until.tv_nsec = (long)((t - (double)(time_t)t) * 1e9);
    joined = pthread_timedjoin_np(attach_thread, NULL, &until) == 0;
    if (joined) attach_started = 0;
  }
  if (verbose) { fflush(stdout); report(); }
  if (!joined || !atomic_load(&published)) return;   /* the attach thread is still at work: nothing of its is touched */
  /* (V7b, the review's F5) the end of the run waits for no launch nobody waits for: a launch a device has not ended now
     (a body's given up, or one of a future nobody awaits) keeps what was kept for it, and the sim's detach does not wait
     for a thread that runs a body (the process ends with it) */
  pthread_mutex_lock(&pending_mu);
  for (int i = 0; i < ndevices; i++) for (kept_launch *n = kept_on[i]; n; n = n->next) n->running = backend_of[i]->wait(&devices[i], 1e-9, n->e.launched ? n->e.l : NULL) == PA_VEC_LATE;
  pthread_mutex_unlock(&pending_mu);
  /* (V9a) a driver's device stays: a task that nobody awaits may have chosen one that had run nothing yet, and released here it was gone under its copies (a
     crash at the end of a program that had failed) */
  for (int i = 0; i < ndevices; i++) if (backend_of[i]->detach && !backend_of[i]->stays) backend_of[i]->detach(&devices[i]);
  pthread_mutex_lock(&pending_mu);   /* (what was kept for a launch the device had ended goes) */
  for (int i = 0; i < ndevices; i++) for (kept_launch *n = kept_on[i]; n; n = n->next) if (!n->running) { free(n->e.l); n->e.l = NULL; n->running = 1; }
  pthread_mutex_unlock(&pending_mu);
}
/* (X196) The layer's end is the exit's last handler that writes the scheduler's log (registered by pa_vec_start, the
   layer's constructor, before anything that logs): behind its work, whatever that returned from, it ends the log, so that
   the exit cuts no line of another thread's (pa_sched_log_end; nothing where no log is written).  At its end, not before:
   the devices' threads it waits for may still write lines */
static void at_end(void) { at_end_work(); pa_sched_log_end("exit"); }   /* (X289: the child of a fork has no log) */

/* PA68_VEC_TUNE=ITEM=VALUE,... (6.7): attach=wait|async, min_shared=N, probe_limit=SECONDS; anything else is said in the
   report and ignored (the items of the offer come with it) */
static void tune(const char *t) {
  char b[200];
  while (t && *t) {
    const char *e = strchr(t, ','); size_t len = e ? (size_t)(e - t) : strlen(t);
    if (len < sizeof b) {
      memcpy(b, t, len); b[len] = 0;
      if (!strcmp(b, "attach=wait")) wait_attach = 1;
      else if (!strcmp(b, "attach=async")) wait_attach = 0;
      else if (!strncmp(b, "min_shared=", 11) && pa_vec_size_of(b + 11) >= 0) tune_min_shared = pa_vec_size_of(b + 11);
      else if (!strncmp(b, "probe_limit=", 12) && atof(b + 12) > 0) probe_limit = atof(b + 12);
      else if (!strcmp(b, "offload=model")) offload = 0;   /* (X172d) */
      else if (!strcmp(b, "offload=always")) offload = 1;
      else if (!strcmp(b, "offload=never")) offload = 2;
      else if (!strcmp(b, "plan=model")) plan_driver = 0;   /* (X177b) */
      else if (!strcmp(b, "plan=driver")) plan_driver = 1;
      else if (!strncmp(b, "return=", 7) && pa_vec_size_of(b + 7) >= 0) tune_return = pa_vec_size_of(b + 7);   /* (X177c) */
      else if (!strncmp(b, "verify_room=", 12) && pa_vec_size_of(b + 12) >= 0) tune_room = pa_vec_size_of(b + 12);   /* (V11) */
      else if (!strncmp(b, "piece=", 6) && pa_vec_size_of(b + 6) > 0) tune_piece = pa_vec_size_of(b + 6);   /* (X177d) */
      else if (!strcmp(b, "loops=model")) loops_mode = 0;   /* (V9b) */
      else if (!strcmp(b, "loops=whole")) loops_mode = 1;
      else if (!strcmp(b, "loops=divided")) loops_mode = 2;
      else if (!strcmp(b, "split=model")) split_mode = 0;   /* (X177f) */
      else if (!strcmp(b, "split=never")) split_mode = 1;
      else if (!strncmp(b, "split=", 6) && atof(b + 6) > 0 && atof(b + 6) < 1) { split_mode = 2; split_share = atof(b + 6); }
      else if (!strncmp(b, "margin=", 7) && atof(b + 7) > 0) margin = atof(b + 7);
      else if (!strcmp(b, "clock=sim")) sim_clock = 1;   /* (V8h: a test aid) */
      else if (!strncmp(b, "place_wait=", 11) && atol(b + 11) > 0 && atol(b + 11) <= 1000000) place_wait_us = atol(b + 11);   /* (X226: a test aid) */
      else if (!strcmp(b, "fork_held=yes")) fork_held = 1;   /* (X289: a test aid) */
      else if (!strncmp(b, "launch_limit=", 13) && atof(b + 13) > 0) launch_limit = atof(b + 13);
      else note("PA68_VEC_TUNE: %s is no item of this release; it is ignored", b, NULL);
    }
    t = e ? e + 1 : t + len;
  }
}

extern unsigned char pa_vec_unused __attribute__((weak));   /* (src/sysio/vecsession.c, in pa68i alone) this process uses no device */
static int names_devices(const char *list) {   /* (V11) whether an item of the list attaches something: not where it is refused, nor where it has the word verify alone */
  pa_vec_item items[PA_VEC_ITEMS]; int n = pa_vec_parse_list(list, items, PA_VEC_ITEMS);
  for (int i = 0; i < n; i++) if (strcmp(items[i].word, "verify") != 0) return 1;
  return 0;
}
__attribute__((constructor)) static void pa_vec_start(void) {
  const char *list = getenv("PA68_VEC");
  if (!list && &pa_vec_default) list = pa_vec_default;
  const char *v = getenv("PA68_VEC_VERBOSE"); verbose = v && *v && strcmp(v, "0") != 0; verbose_level = !verbose ? 0 : atoi(v) >= 2 ? 2 : 1;
  const char *so = getenv("PA68_VEC_SITES"); sites_off = so && strcmp(so, "off") == 0; sites_scramble = so && strcmp(so, "scramble") == 0;
  { const char *g = getenv("PA68_GC"); char w[64]; size_t k = 0;   /* (X172d) the collector's stress mode: a word of PA68_GC */
    for (const char *p = g; p; p++) { if (*p == ',' || !*p) { w[k] = 0; if (!strcmp(w, "stress")) stress = 1; k = 0; if (!*p) break; } else if (k < sizeof w - 1) w[k++] = *p; } }
  tune(getenv("PA68_VEC_TUNE"));
  atexit(at_end);
  if (&pa_vec_unused && pa_vec_unused) return;
  if (!list || !*list || strcmp(list, "none") == 0) return;   /* (spec 6.2: no library, no thread) */
  if (strlen(list) >= sizeof list_text) { list_too_long = strlen(list); return; }
  if (pthread_atfork(NULL, NULL, no_devices) != 0) return;   /* (X289: refused, there are no devices) */
  snprintf(list_text, sizeof list_text, "%s", list);
  if (wait_attach || !names_devices(list_text)) { attach_main(NULL); return; }   /* attach=wait: before the program runs, so that its first VEC sees the devices; (V11) no device: no thread */
  pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setstacksize(&a, (size_t)256 << 10);
  attach_started = pthread_create(&attach_thread, &a, attach_main, NULL) == 0;
  pthread_attr_destroy(&a);
}
