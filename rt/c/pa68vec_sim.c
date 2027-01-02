/* pa68vec_sim.c - the simulated device (plan/x172_design.md section 3): the first backend of the layer of devices and the
   test device of every later one.  Its rule: wherever its record says that a real device would behave otherwise than the
   host, the sim behaves otherwise, so that a layer that ignores the record shows it.

   A record file (`PA68_VEC=sim:FILE`) has a first line `pa68 device record 1` and one to four `[device]` sections of
   `key = value` lines (a value may be followed by its state in brackets; the sim reads the value), optionally a `[host]`
   section, which the sim skips.  The keys this change reads: name, kind, uuid (32 hex digits), memory.kinds (M0, M2),
   memory.total, memory.free, memory.unified, shared.zero, shared.granule, shared.min_shared, shared.limit, and the
   injected faults sim.attach = fail, sim.map_fail = K, sim.alloc_fail = K, sim.copy_fail = K, sim.zero = no (each at the
   K-th call).  An unknown key is skipped (a later version may add some).

   Memory: M0 buffers are the sim's own (malloc within memory.total); M2 arenas are a memfd mapped twice, the program's
   view (at a multiple of 256 KiB, which the collector hands out) and the device's view, which only the device's thread
   uses.  A table of one byte per granule says where a granule lies (the host, the device); a granule on the device is
   protected in the program's view, and a host access faults: the runtime's handler asks `fault`, which brings the granule
   home (counted) and the instruction runs again.  Both views are one memory, so no value goes stale: what is modelled is
   where a page lies and what moving it costs.  The device's thread (256 KiB of stack) runs what is queued (copies,
   prefetches) and never touches the collector or the pool.  A system call given a protected granule fails with EFAULT
   where a real driver would move the page: the layer brings granules home before memory goes to code that is not ours
   (X172d: `home`, which the layer calls before a C function is called while any granule is away).

   (X172d) Where a granule lies changes by one rule, `shift`: its byte goes from the state it had to MOVING (a compare and
   exchange), the program's view is protected or opened, and the byte takes the new state; whoever finds a granule
   MOVING waits until it is not (the fault handler too: the thread that moves it is not the one that faults, since it
   touches only the device's view).  So a granule's state and the protection of its pages agree whenever it is not
   MOVING, and two threads never both count one move.  The granules that lie on a device are counted in pa_vec_away
   (pa68par.c), which compiled code asks before it calls a C function.

   (V7b) sim.bodies = host: the sim runs the bodies of DPAR FOR loops the layer gives it (PA_VEC_BODY) with the host's
   routine, on its thread and on its view of the rows (their granules moved there as a launch's operands are, the
   argument record copied with its rows' data naming that view), through the pool's runner (pa_x_device_run: polls that
   do nothing, every failure caught); a failed iteration, the end of a stack of its thread, or a result of a real kind
   that is no number (a device's bits: Q29), is the launch's flag.  Its thread has a worker's machine stack (256 MiB,
   lazily committed, a guard of a MiB below it) and its runner a worker's data stack (1 GiB) where it runs bodies;
   sim.stack and sim.data_stack give less, as a device with smaller stacks has (the tests of the review of V7b, F1).
   The end of the run waits for no body it runs (the review's F5): the report counts behind a running body as it
   stands and says so, the detach leaves such a thread to the process's end and runs no body queued behind (it ends
   them unrun), and nothing waits for the thread from the thread itself (a report from an exit on it). */
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <stddef.h>
#include <math.h>
#include <stdarg.h>
#include <time.h>
#include <unistd.h>
#include "pa68vec.h"
#define PA_OCLC_BUILDER
#include "pa68vec_oclc.h"
extern void pa_x_thread_known(void) __attribute__((weak));   /* (X267: rt/c/pa68par.c) the thread is the runtime's, not a library's */

#define SIM_ALIGN ((size_t)1 << 18)   /* the collector's granule: an arena lies at a multiple of it */
#define SIM_ARENAS 256
#define SIM_DEVICES 32
#define SIM_HOST 0
#define SIM_ON_DEVICE 1
#define SIM_MOVING 2      /* (X172d) its protection is being changed: wait */
#define SIM_LOST 3        /* (X172d) it lay on a device that is lost: its values are gone (protected; a host access ends the program) */
#define SIM_DUP 4         /* (X177b) a read copy: it lies on the device and the host has it too (the program's view read-only) */
/* (X172d) the granules of shared memory that lie on a device now: the runtime's word (pa68par.c), which every program has;
   pa68devices and the sim's own test link no runtime and take this one */
__attribute__((weak)) _Atomic int32_t pa_vec_away = 0;

/* (X177b) beside where a granule lies: the device's last touch of it (its own eviction takes the least), when the move that
   brought it there ends and when the last launch that used it ends (the two engines of the modelled clock), its advice */
typedef struct { unsigned char *prog, *dev; size_t bytes; int fd; _Atomic int alive; _Atomic(unsigned char *) where;
                 uint64_t *last; double *ready, *used; unsigned char *advice; } sim_arena;
typedef struct sim_job { int kind; void *dst; const void *src; size_t n; pa_vec_launch *l; struct sim_job *next; } sim_job;   /* kind 1 copy to the device, 6 a copy home, 2 prefetch in, 3 prefetch out, 4 a launch, 5 a launch that does not end */
typedef struct {
  pa_vec_device *rec;           /* (the first word: the layer moves records and says so here) */
  _Atomic int used;             /* 0 free, 2 being made, 1 in use: a slot is free again behind a detach with no arena left */
  pa_vec_record truth;          /* how the device behaves: its record file without the lies */
  int kinds, unified, zero, resident;
  int64_t granule, total;
  long map_fail, alloc_fail, copy_fail;
  int b64_none, flush, div_approx, root64_approx, root32_approx, cuts, fuses, sleeps;   /* (X172d) how it computes: binary32 for binary64, denormals flushed, division by a reciprocal; time slept */
  long launch_fail, lost_at, late;           /* (X172d) faults injected at the k-th launch */
  long lost_at_move; _Atomic long move_calls;   /* (X177b) the device lost at the k-th move to it */
  long lost_at_home; _Atomic long home_calls;   /* (V8a) and at the k-th move home */
  sim_job *home_head, *home_tail; long home_queued, home_ran;   /* (V8a) the moves home of ended launches: how many were queued, how many have run (under mu) */
  int lost_exact;                               /* (X177c) its `lost` answers exactly (else -1: the scheduler's belief decides) */
  _Atomic int lose_asked;                       /* (the review of X177b+c, F4) a loss asked for at a move or a launch: a job of the queue */
  _Atomic int lose_done;                        /* the loss has taken what lay on the device (lost is set as it begins) */
  int where_off;                                /* sim.where = no: it answers no `where` (the scheduler's belief alone) */
  double busy_s;                             /* (X172d) every launch takes so long more, behind its work */
  double lat, fault_in_bw, fault_lat, bw, rate64, rate_int, rate_conv;   /* (X172d) its rates, for the modelled time */
  _Atomic int lost;                          /* (X172d) the device is gone */
  int64_t shared_limit, mapped, dev_used;
  _Atomic long maps, map_calls, unmaps, fills, fill_home, discards, allocs, alloc_calls, copies, copy_calls, moves_in, moves_out, faults;
  _Atomic long launches, launch_calls, declined_launches;   /* (X172d) */
  double clock;                                             /* (X172d) the modelled time of its work, seconds (its thread's): since X177b the later end of its engines */
  _Atomic int64_t bytes_in, bytes_out;
  /* (X177b) the moves' own rates, its own memory, the two engines and the host's clock (host faults, read copies dropped) */
  double fresh_bw;   /* (V9e) shared.fresh_bw: a prefetch of pages nobody has touched (0: as any) */
  double renew_lat, renew_bw; int renew_fail; _Atomic long renew_calls, renewed; _Atomic int renew_broke;   /* (V9e) shared.renew_lat, .renew_bw; sim.renew_fail = k: the k-th call cannot be done */
  double move_in_bw, move_out_bw, move_lat, fault_out_bw, thrash_bw, mapped_bw, dup_inval, copy_in_bw, copy_out_bw;
  _Atomic int64_t on_device;                                /* bytes of granules on the device (read copies too) */
  _Atomic uint64_t touch;
  double clock_move, clock_compute, last_copy_end, last_launch_end;
  double job_mark;   /* (X177f) under sim.sleep: when the job (or its last sleep) began, by the monotonic clock */
  _Atomic int64_t host_clock_ns;                            /* (the fault handler adds to it: an integer) */
  _Atomic long prefetches_in, prefetches_out, thrash_moves, dup_copies, dup_invalidations, launch_faults;
  _Atomic int64_t thrash_bytes, mapped_bytes;
  sim_arena arenas[SIM_ARENAS]; _Atomic int narenas;
  pthread_t thread; int started; pthread_mutex_t mu; pthread_cond_t cv, idle; sim_job *head, *tail; int busy, stop;
  int late_held;                /* (X195) the device's thread is held by a launch that does not end (sim.late): nothing runs behind it
                                   until the detach or a loss ends it */
  int body_host, body_running;  /* (V7b) it runs bodies in the host form (sim.bodies = host); its thread runs one now (under mu) */
  size_t stack; int64_t data_stack;   /* (V7b) its thread's machine stack, its runner's data stack (0: a worker's) */
  double body_each, mark_each;  /* (V8h) sim.body_each, sim.mark_each */
  long lost_at_look;            /* (V11) at the k-th copy of its shared memory where it lies */
  long wrong, wrong_times, wrong_seen; int wrong_at, wrong_given;   /* (V11) sim.wrong: the launches from the wrong-th on, wrong_times of them, give a wrong value at their first (0),
                                    middle (1) or last (2) element, or at all (3): one bit; or (sim.wrong_how = given) a value where they would give none.  Its thread's */
  long passed;                  /* how far its one queue has come: launches begun, jobs ended (under mu); home_ran is that of the moves home */
  _Atomic long looks;           /* (V11) copies made of its shared memory where it lay */
  double lag;                   /* (V7b) sim.lag: a body's launch begins so long after the thread took it */
  char hold[64];                /* (V10) sim.hold: it begins when this file is there; "" none */
  int body_text, body_strict;   /* (V7c) it runs bodies by their OpenCL C text (sim.bodies = openclc), checked (strict) */
  char text_dir[400];           /* (V7c) where it compiles them: a directory of its own under TMPDIR, removed when the text is loaded */
  struct sim_text { unsigned long key; const char *text; size_t len; pa_oclc_runner run; } *texts; int ntexts, captexts;   /* (V7c) a runner a
                                                                text, under sim_texts_mu; the table grows by doubling */
  _Atomic long texts_built, texts_refused, texts_nomem; char text_why[240];   /* (V7c) the first refusal, for the report (under mu) */
} sim_dev;
static sim_dev sims[SIM_DEVICES];
static _Atomic int top;         /* the slots ever used: arena_at looks no further */
extern void *pa68_sys_load_library(const uint8_t *name, size_t len);   /* the system layer (6.1): a strong reference (a weak one brings no member of an archive) */

static void *sim_thread(void *arg);
static uint64_t text_hash(const char *path) {   /* FNV-1a of the record file: the sim's "driver" changes with its record */
  FILE *f = fopen(path, "rb"); uint64_t h = 1469598103934665603ull; int c;
  if (!f) return 0;
  while ((c = fgetc(f)) != EOF) { h ^= (uint64_t)(unsigned char)c; h *= 1099511628211ull; }
  fclose(f); return h;
}

/* entry 1: the devices of a record file.  What a device announces is its record with the lies applied (state asked
   where the file gives none); how it behaves is the record without them */
static int sim_attach(const char *file, pa_vec_device *out, int max, int *found) {
  *found = 0;
  pa_vec_record recs[4];
  int n = pa_vec_read_records(file, recs, max < 4 ? max : 4, NULL, 1, NULL);
  if (n <= 0) return PA_VEC_BROKEN;
  char version[64]; snprintf(version, sizeof version, "sim 1 record %016llx", (unsigned long long)text_hash(file));
  for (int i = 0; i < n; i++) {
    pa_vec_record *t = &recs[i];
    double delay = pa_vec_get_number(t, "sim.attach_delay", 0);
    if (delay > 0) { struct timespec ts = { (time_t)delay, (long)((delay - (double)(time_t)delay) * 1e9) }; nanosleep(&ts, NULL); }
    const char *lib = pa_vec_get_text(t, "sim.library", NULL);
    if (lib && !pa68_sys_load_library((const uint8_t *)lib, strlen(lib))) continue;   /* C0b: the library does not load */
    sim_dev *s = NULL;
    for (int k = 0; k < SIM_DEVICES && !s; k++) { int z = 0; if (atomic_compare_exchange_strong(&sims[k].used, &z, 2)) s = &sims[k]; }
    if (!s) break;   /* (more devices than the sim keeps at once) */
    memset((char *)s + offsetof(sim_dev, truth), 0, sizeof *s - offsetof(sim_dev, truth));
    s->rec = NULL;
    { int k = (int)(s - sims) + 1, t = atomic_load(&top); while (t < k && !atomic_compare_exchange_weak(&top, &t, k)) {} }
    pthread_mutex_init(&s->mu, NULL); pthread_cond_init(&s->cv, NULL); pthread_cond_init(&s->idle, NULL);
    s->truth = *t;
    pa_vec_device *d = &out[*found]; memset(d, 0, sizeof *d);
    strcpy(d->library, "sim"); d->ordinal = i; d->backend_device = s; s->rec = d;
    /* what it announces */
    d->rec = *t; d->rec.nlies = 0;
    for (int l = 0; l < t->nlies; l++) { int key = t->lie_key[l]; strcpy(d->rec.value[key], t->lie_value[l]); d->rec.state[key] = PA_VF_ASKED; }
    if (!pa_vec_has(&d->rec, pa_vec_key_index("name"))) { char nm[32]; snprintf(nm, sizeof nm, "sim %d", i); pa_vec_set(&d->rec, pa_vec_key_index("name"), nm, PA_VF_ASKED); }
    if (!pa_vec_has(&d->rec, pa_vec_key_index("kind"))) pa_vec_set(&d->rec, pa_vec_key_index("kind"), "gpu", PA_VF_ASKED);
    if (!pa_vec_has(&d->rec, pa_vec_key_index("uuid"))) {   /* a device without one in its record: from the record's text and its place */
      char u[40]; snprintf(u, sizeof u, "%016llx%016llx", (unsigned long long)text_hash(file), (unsigned long long)(0x5349 + i));
      pa_vec_set(&d->rec, pa_vec_key_index("uuid"), u, PA_VF_ASKED);
    }
    pa_vec_set(&d->rec, pa_vec_key_index("driver.version"), version, PA_VF_ASKED);
    pa_vec_set(&d->rec, pa_vec_key_index("backend.version"), "sim 3", PA_VF_ASKED);   /* (3: its verification finds the formats and the square roots: older facts are not taken) */
    /* how it behaves */
    s->kinds = pa_vec_kinds_of(pa_vec_get_text(t, "memory.kinds", "M0"));
    s->unified = pa_vec_get_bool(t, "memory.unified", 0);
    s->zero = pa_vec_get_bool(t, "shared.zero", 1) && pa_vec_get_bool(t, "sim.zero", 1);
    s->resident = strcmp(pa_vec_get_text(t, "sim.resident", "host"), "device") == 0;
    s->total = pa_vec_get_size(t, "memory.total", (int64_t)16 << 20);
    s->granule = pa_vec_get_size(t, "shared.granule", (int64_t)64 << 10);
    if (s->granule < 4096 || (s->granule & (s->granule - 1))) s->granule = 64 << 10;
    s->shared_limit = pa_vec_get_size(t, "sim.shared_limit", INT64_MAX);
    s->map_fail = (long)pa_vec_get_number(t, "sim.map_fail", 0);
    s->alloc_fail = (long)pa_vec_get_number(t, "sim.alloc_fail", 0);
    s->copy_fail = (long)pa_vec_get_number(t, "sim.copy_fail", 0);
    /* (X172d) how it computes, and its faults at a launch */
    s->b64_none = strcmp(pa_vec_get_text(t, "binary64", "native"), "none") == 0;
    s->flush = !pa_vec_get_bool(t, "binary32.denormals", 1);
    s->div_approx = strcmp(pa_vec_get_text(t, "binary32.div", "correct"), "approximate") == 0;
    s->root64_approx = strcmp(pa_vec_get_text(t, "binary64.sqrt", "correct"), "approximate") == 0;   /* (a unit in the last place off, in the texts of bodies) */
    s->cuts = strcmp(pa_vec_get_text(t, "binary32.round", "nearest"), "other") == 0;   /* (what the texts of bodies round to binary32 it cuts off) */
    s->fuses = pa_vec_get_bool(t, "binary32.contract", 0);   /* (a product and a sum of binary32 in one rounding, where its verification looks) */
    s->root32_approx = strcmp(pa_vec_get_text(t, "binary32.sqrt", "correct"), "approximate") == 0;
    s->sleeps = pa_vec_get_bool(t, "sim.sleep", 0);
    s->launch_fail = (long)pa_vec_get_number(t, "sim.launch_fail", 0);
    s->lost_at = (long)pa_vec_get_number(t, "sim.lost_at", 0);
    s->lost_at_move = (long)pa_vec_get_number(t, "sim.lost_at_move", 0);   /* (X177b) */
    s->lost_at_home = (long)pa_vec_get_number(t, "sim.lost_at_home", 0);   /* (V8a) */
    s->lost_exact = pa_vec_get_bool(t, "sim.lost_exact", 1);
    s->where_off = !pa_vec_get_bool(t, "sim.where", 1);
    s->late = (long)pa_vec_get_number(t, "sim.late", 0);
    s->busy_s = pa_vec_get_number(t, "sim.busy", 0);
    s->lat = pa_vec_get_number(t, "rate.launch_lat", 0); s->bw = pa_vec_get_number(t, "rate.device_bw", 0);
    s->fault_in_bw = pa_vec_get_number(t, "shared.fault_in_bw", 0); s->fault_lat = pa_vec_get_number(t, "shared.fault_lat", 0);
    s->rate64 = pa_vec_get_number(t, "rate.binary64", 0); s->rate_int = pa_vec_get_number(t, "rate.int64", 0); s->rate_conv = pa_vec_get_number(t, "rate.conversion", 0);
    s->move_in_bw = pa_vec_get_number(t, "shared.move_in_bw", 0); s->move_out_bw = pa_vec_get_number(t, "shared.move_out_bw", 0);   /* (X177b) */
    s->move_lat = pa_vec_get_number(t, "shared.move_lat", 0); s->fault_out_bw = pa_vec_get_number(t, "shared.fault_out_bw", 0);
    s->fresh_bw = pa_vec_get_number(t, "shared.fresh_bw", 0); s->renew_lat = pa_vec_get_number(t, "shared.renew_lat", s->move_lat);
    s->renew_bw = pa_vec_get_number(t, "shared.renew_bw", s->move_in_bw); s->renew_fail = (int)pa_vec_get_number(t, "sim.renew_fail", 0);
    s->thrash_bw = pa_vec_get_number(t, "shared.thrash_bw", 0); s->mapped_bw = pa_vec_get_number(t, "shared.mapped_bw", 0);
    s->dup_inval = pa_vec_get_number(t, "shared.dup_invalidate", 0);
    s->copy_in_bw = pa_vec_get_number(t, "rate.copy_in_bw", 0); s->copy_out_bw = pa_vec_get_number(t, "rate.copy_out_bw", 0);
    (*found)++;
    atomic_store(&s->used, 1);
    if (strcmp(pa_vec_get_text(t, "sim.attach", "ok"), "fail") == 0) { d->set_aside = 1; snprintf(d->why, sizeof d->why, "the attach failed (its record's sim.attach)"); continue; }
    s->body_host = strcmp(pa_vec_get_text(t, "sim.bodies", "none"), "host") == 0;   /* (V7b) */
    s->body_strict = strcmp(pa_vec_get_text(t, "sim.bodies", "none"), "strict") == 0;   /* (V7c) */
    s->body_text = s->body_strict || strcmp(pa_vec_get_text(t, "sim.bodies", "none"), "openclc") == 0;
    free(s->texts); s->texts = NULL; s->ntexts = s->captexts = 0; s->text_dir[0] = 0; s->text_why[0] = 0;
    s->stack = (size_t)pa_vec_get_size(t, "sim.stack", s->body_host ? (int64_t)PA_DEVICE_STACK : (int64_t)256 << 10);
    if (s->stack < ((size_t)256 << 10)) s->stack = (size_t)256 << 10;   /* (its own frames: run_job, the runner's) */
    s->data_stack = pa_vec_get_size(t, "sim.data_stack", 0);   /* (0: a worker's, pa_x_device_run) */
    s->lag = pa_vec_get_number(t, "sim.lag", 0); snprintf(s->hold, sizeof s->hold, "%s", pa_vec_get_text(t, "sim.hold", ""));
    s->lost_at_look = (long)pa_vec_get_number(t, "sim.lost_at_look", 0); s->wrong = (long)pa_vec_get_number(t, "sim.wrong", 0); s->wrong_times = (long)pa_vec_get_number(t, "sim.wrong_times", 1);   /* (V11) */
    { const char *w = pa_vec_get_text(t, "sim.wrong_at", "middle"); s->wrong_at = !strcmp(w, "first") ? 0 : !strcmp(w, "last") ? 2 : !strcmp(w, "all") ? 3 : 1; }
    s->wrong_given = !strcmp(pa_vec_get_text(t, "sim.wrong_how", "bit"), "given");
    s->body_each = pa_vec_get_number(t, "sim.body_each", -1); s->mark_each = pa_vec_get_number(t, "sim.mark_each", 0);
    pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setstacksize(&a, s->stack);
    if (s->body_host) pthread_attr_setguardsize(&a, (size_t)1 << 20);   /* (V7b: compiled code runs on it, a frame takes up to 64 KiB at once: STACK_GUARD of rt/c/pa68par.c) */
    s->started = pthread_create(&s->thread, &a, sim_thread, s) == 0;
    pthread_attr_destroy(&a);
    if (!s->started) { d->set_aside = 1; snprintf(d->why, sizeof d->why, "its thread could not be started"); }
  }
  return *found > 0 ? PA_VEC_OK : PA_VEC_BROKEN;
}

static sim_dev *sim_of(pa_vec_device *d) { return (sim_dev *)d->backend_device; }
static sim_arena *arena_at(const void *p, sim_dev **owner) {   /* the arena a program address lies in (no lock: entries are written before the count, and die by a flag) */
  uintptr_t a = (uintptr_t)p; int ns = atomic_load(&top);
  for (int k = 0; k < ns; k++) {
    sim_dev *s = &sims[k]; if (atomic_load(&s->used) != 1) continue;
    int n = atomic_load(&s->narenas);
    for (int i = 0; i < n; i++) {
      sim_arena *r = &s->arenas[i];
      if (atomic_load(&r->alive) && a >= (uintptr_t)r->prog && a < (uintptr_t)r->prog + r->bytes) { if (owner) *owner = s; return r; }
    }
  }
  return NULL;
}

/* entry 3: an arena of shared memory, at a multiple of 256 KiB in the program's view */
static void *sim_shared_map(pa_vec_device *d, size_t bytes) {
  sim_dev *s = sim_of(d);
  long call = atomic_fetch_add(&s->map_calls, 1) + 1;
  if (!(s->kinds & PA_VEC_M2) || s->unified || (s->map_fail && call == s->map_fail)) return NULL;
  pthread_mutex_lock(&s->mu);
  /* a slot whose arena was given back is taken again (review of X172c, F6: after 256 maps every map was refused) */
  int i = 0, n = atomic_load(&s->narenas);
  while (i < n && (atomic_load(&s->arenas[i].alive) || atomic_load(&s->arenas[i].where))) i++;
  if (s->mapped + (int64_t)bytes > s->shared_limit || i >= SIM_ARENAS) { pthread_mutex_unlock(&s->mu); return NULL; }
  int fd = memfd_create("pa68 sim shared", MFD_CLOEXEC);
  if (fd < 0 || ftruncate(fd, (off_t)bytes) != 0) { if (fd >= 0) close(fd); pthread_mutex_unlock(&s->mu); return NULL; }
  unsigned char *r = mmap(NULL, bytes + SIM_ALIGN, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if (r == MAP_FAILED) { close(fd); pthread_mutex_unlock(&s->mu); return NULL; }
  unsigned char *at = (unsigned char *)(((uintptr_t)r + SIM_ALIGN - 1) & ~(uintptr_t)(SIM_ALIGN - 1));
  if (at > r) munmap(r, (size_t)(at - r));
  if (r + bytes + SIM_ALIGN > at + bytes) munmap(at + bytes, (size_t)(r + bytes + SIM_ALIGN - (at + bytes)));
  unsigned char *prog = mmap(at, bytes, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, fd, 0);
  unsigned char *dev = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
  size_t ng = (bytes + (size_t)s->granule - 1) / (size_t)s->granule;
  unsigned char *where = calloc(ng, 1), *advice = calloc(ng, 1);
  uint64_t *last = calloc(ng, sizeof *last); double *ready = calloc(ng, sizeof *ready), *used = calloc(ng, sizeof *used);
  if (prog == MAP_FAILED || dev == MAP_FAILED || !where || !advice || !last || !ready || !used) {
    if (prog != MAP_FAILED) munmap(prog, bytes);
    if (dev != MAP_FAILED) munmap(dev, bytes);
    free(where); free(advice); free(last); free(ready); free(used); close(fd);
    pthread_mutex_unlock(&s->mu); return NULL;
  }
  (void)madvise(prog, bytes, MADV_DONTFORK); (void)madvise(dev, bytes, MADV_DONTFORK);   /* (X289) as a driver's memory: the child of a fork has nothing here */
  if (!s->zero) memset(dev, 0x5c, bytes);   /* fresh shared memory that is not zero (shared.zero = no, sim.zero = no) */
  if (s->resident) { memset(where, SIM_ON_DEVICE, ng); atomic_fetch_add(&pa_vec_away, (int32_t)ng); atomic_fetch_add(&s->on_device, (int64_t)ng * s->granule); mprotect(prog, bytes, PROT_NONE); }   /* sim.resident = device: it lies on the device */
  sim_arena *ar = &s->arenas[i]; ar->prog = prog; ar->dev = dev; ar->bytes = bytes; ar->fd = fd;
  free(ar->last); free(ar->ready); free(ar->used); free(ar->advice);   /* (a slot taken again: what its arena had) */
  ar->last = last; ar->ready = ready; ar->used = used; ar->advice = advice;
  atomic_store(&ar->where, where); atomic_store(&ar->alive, 1);
  if (i == n) atomic_store(&s->narenas, i + 1);   /* (the fields are written before the slot is alive or counted: arena_at reads without the lock) */
  s->mapped += (int64_t)bytes; atomic_fetch_add(&s->maps, 1);
  pthread_mutex_unlock(&s->mu);
  return prog;
}
/* entry 4 */
static int sim_shared_unmap(pa_vec_device *d, void *p, size_t bytes) {
  sim_dev *s = sim_of(d);
  pthread_mutex_lock(&s->mu);
  int n = atomic_load(&s->narenas);
  for (int i = 0; i < n; i++) {
    sim_arena *r = &s->arenas[i];
    if (atomic_load(&r->alive) && r->prog == p && r->bytes == bytes) {
      atomic_store(&r->alive, 0);
      size_t ng = (bytes + (size_t)s->granule - 1) / (size_t)s->granule; int32_t away = 0;
      unsigned char *w = atomic_exchange(&r->where, NULL);
      for (size_t g = 0; g < ng && w; g++) away += w[g] == SIM_ON_DEVICE || w[g] == SIM_DUP;   /* (the collector gives back an arena nothing is in: no granule moves) */
      atomic_fetch_sub(&pa_vec_away, away); atomic_fetch_sub(&s->on_device, (int64_t)away * s->granule);
      munmap(r->prog, bytes); munmap(r->dev, bytes); close(r->fd);
      free(w);   /* (X177b: the granules' other tables are kept until the slot is taken again: the device's thread may still read them) */
      s->mapped -= (int64_t)bytes; atomic_fetch_add(&s->unmaps, 1);
      pthread_mutex_unlock(&s->mu); return PA_VEC_OK;
    }
  }
  pthread_mutex_unlock(&s->mu);
  return PA_VEC_REFUSED;
}
/* (X172d) the granule g of an arena from the state `from` to `to`, its pages protected or opened between: 1 where it was in
   `from` and is moved now, 0 where it was in another state (a granule being moved is waited for).  No lock and no
   allocation: the fault handler calls it.  (X177b) The program's view is open on the host, read-only for a read copy,
   closed on the device and for a lost granule; a granule on the device or a read copy counts in pa_vec_away and in the
   device's resident bytes */
static int away_state(unsigned char st) { return st == SIM_ON_DEVICE || st == SIM_DUP; }
static int shift(sim_dev *s, sim_arena *r, size_t g, unsigned char from, unsigned char to) {
  size_t gran = (size_t)s->granule;
  unsigned char *w = atomic_load(&r->where); if (!w) return 0;
  for (;;) {
    unsigned char e = from;
    if (__atomic_compare_exchange_n(&w[g], &e, SIM_MOVING, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) break;
    if (e != SIM_MOVING) return 0;
    __builtin_ia32_pause();
  }
  size_t off = g * gran, len = off + gran > r->bytes ? r->bytes - off : gran;
  if (away_state(to) && !away_state(from)) { atomic_fetch_add(&pa_vec_away, 1); atomic_fetch_add(&s->on_device, (int64_t)gran); }   /* (counted before the pages are protected: a word that says 0 never hides one) */
  mprotect(r->prog + off, len, to == SIM_HOST ? PROT_READ | PROT_WRITE : to == SIM_DUP ? PROT_READ : PROT_NONE);
  __atomic_store_n(&w[g], to, __ATOMIC_RELEASE);
  if (away_state(from) && !away_state(to)) { atomic_fetch_sub(&pa_vec_away, 1); atomic_fetch_sub(&s->on_device, (int64_t)gran); }
  return 1;
}
static size_t glen(sim_dev *s, sim_arena *r, size_t g) { size_t gran = (size_t)s->granule, off = g * gran; return off + gran > r->bytes ? r->bytes - off : gran; }
/* the granules from g0 to g1 (exclusive) of an arena: brought home (the program's view open again), counted or not; a read
   copy is dropped (the host has the granule), never counted as a move */
static void home(sim_dev *s, sim_arena *r, size_t g0, size_t g1, int counted) {
  for (size_t g = g0; g < g1; g++) {
    if (shift(s, r, g, SIM_ON_DEVICE, SIM_HOST) && counted) { atomic_fetch_add(&s->moves_out, 1); atomic_fetch_add(&s->bytes_out, (int64_t)glen(s, r, g)); }
    shift(s, r, g, SIM_DUP, SIM_HOST);
  }
}
/* entry 5: (V9e) the host writes a block, as it does on a card with managed memory: the granules that lie on the device come home by its
   faults, a granule each, and the host's clock pays for them (until V9e the pages were written where they lay, and no figure showed what
   the collector's clearing costs there).  Written through the device's view all the same: the caller holds the collector's lock */
static void sim_fill(pa_vec_device *d, void *p, int byte, size_t n) {
  sim_dev *s; sim_arena *r = arena_at(p, &s);
  if (!r || s->rec != d || n == 0) return;
  size_t gran = (size_t)s->granule, off = (size_t)((unsigned char *)p - r->prog);
  for (size_t g = off / gran; g <= (off + n - 1) / gran; g++) {
    if (shift(s, r, g, SIM_ON_DEVICE, SIM_HOST)) {
      int64_t len = (int64_t)glen(s, r, g); atomic_fetch_add(&s->fill_home, 1);
      if (s->fault_out_bw > 0) atomic_fetch_add(&s->host_clock_ns, (int64_t)((double)len / s->fault_out_bw * 1e9));
    } else if (!shift(s, r, g, SIM_DUP, SIM_HOST)) shift(s, r, g, SIM_LOST, SIM_HOST);
  }
  memset(r->dev + off, byte, n); atomic_fetch_add(&s->fills, 1);
}
/* (V9e) whether nobody has written or read a granule since its arena was mapped: its pages are a hole of the arena's file */
static int untouched(sim_dev *s, sim_arena *r, size_t g) {
  off_t off = (off_t)(g * (size_t)s->granule), at = lseek(r->fd, off, SEEK_DATA);
  return at < 0 ? errno == ENXIO : at >= off + (off_t)glen(s, r, g);
}
/* (X177b) the modelled time: a job of `dt` seconds on the move or the compute engine, starting no sooner than `after`; the
   device's time is the later end of the two; sim.sleep sleeps what it adds.  The device's thread only */
static double engine(sim_dev *s, int move, double after, double dt) {
  double before = s->clock_move > s->clock_compute ? s->clock_move : s->clock_compute;
  double *c = move ? &s->clock_move : &s->clock_compute;
  double start = *c > after ? *c : after, end = start + dt; *c = end;
  double now = s->clock_move > s->clock_compute ? s->clock_move : s->clock_compute;
  s->clock = now;
  if (s->sleeps && now > before) {   /* (X177f) what the model adds, less what the job has taken by itself since it began */
    struct timespec m; clock_gettime(CLOCK_MONOTONIC, &m); double t = now - before - ((double)m.tv_sec + (double)m.tv_nsec * 1e-9 - s->job_mark);
    if (t > 0) { struct timespec ts = { (time_t)t, (long)((t - (double)(time_t)t) * 1e9) }; nanosleep(&ts, NULL); }
    clock_gettime(CLOCK_MONOTONIC, &m); s->job_mark = (double)m.tv_sec + (double)m.tv_nsec * 1e-9;
  }
  return end;
}
static double per(double bytes, double bw) { return bw > 0 ? bytes / bw : 0.0; }
/* (X177b) room for `need` more bytes on the device: what it touched least recently goes home first (the driver's own eviction,
   counted at thrash_bw; a read copy is dropped); 0 where nothing is left to send.  The device's thread only, under the
   device's lock (no arena is made or given back meanwhile) */
static int64_t make_room(sim_dev *s, int64_t need, int64_t *thrashed) {
  pthread_mutex_lock(&s->mu);
  int64_t left = 1;
  while (atomic_load(&s->on_device) + need > s->total) {
    sim_arena *best = NULL; size_t bg = 0; uint64_t bl = UINT64_MAX; int n = atomic_load(&s->narenas);
    for (int i = 0; i < n; i++) {
      sim_arena *r = &s->arenas[i]; unsigned char *w = atomic_load(&r->where);
      if (!atomic_load(&r->alive) || !w) continue;
      size_t ng = (r->bytes + (size_t)s->granule - 1) / (size_t)s->granule;
      for (size_t g = 0; g < ng; g++) if (away_state(__atomic_load_n(&w[g], __ATOMIC_ACQUIRE)) && r->last[g] < bl) { bl = r->last[g]; best = r; bg = g; }
    }
    if (!best) { left = 0; break; }
    if (shift(s, best, bg, SIM_ON_DEVICE, SIM_HOST)) {
      int64_t len = (int64_t)glen(s, best, bg); *thrashed += len;
      atomic_fetch_add(&s->thrash_moves, 1); atomic_fetch_add(&s->thrash_bytes, len);
    } else shift(s, best, bg, SIM_DUP, SIM_HOST);
  }
  pthread_mutex_unlock(&s->mu);
  return left;
}
/* entry 6: the contents of a freed block are not needed: the sim writes a pattern over them through the device's view (as
   a device may lose them: a layer that discarded a block still in use is seen by its values; review of X172c, F9).  (V9e)
   The granules stay where they lie, as on a card, whose driver is told nothing of it: a block handed out next as it lies is
   where the last one was */
static void sim_discard(pa_vec_device *d, void *p, size_t n) {
  sim_dev *s; sim_arena *r = arena_at(p, &s);
  if (!r || s->rec != d) return;
  size_t gran = (size_t)s->granule, off = (size_t)((unsigned char *)p - r->prog);
  if (off + n <= r->bytes) memset(r->dev + off, 0x5d, n);
  size_t g0 = (off + gran - 1) / gran, g1 = (off + n) / gran;
  for (size_t g = g0; g < g1; g++) shift(s, r, g, SIM_LOST, SIM_HOST);   /* (X172d) what a lost device held of a freed block */
  atomic_fetch_add(&s->discards, 1);
}
/* entry 7, 8: memory of its own */
static void *sim_dev_alloc(pa_vec_device *d, size_t bytes) {
  sim_dev *s = sim_of(d); long call = atomic_fetch_add(&s->alloc_calls, 1) + 1;
  if (!(s->kinds & PA_VEC_M0) || (s->alloc_fail && call == s->alloc_fail)) return NULL;
  pthread_mutex_lock(&s->mu);
  int room = s->dev_used + (int64_t)bytes + 16 <= s->total; if (room) s->dev_used += (int64_t)bytes + 16;
  pthread_mutex_unlock(&s->mu);
  int64_t asked = (int64_t)((bytes + 255) & ~(size_t)255); int ours = room && (!d->own || d->own(d, asked));   /* (V9a) the budget is asked as the drivers' backends ask it */
  size_t *b = ours ? malloc(bytes + 16) : NULL; if (b) { b[0] = bytes; atomic_fetch_add(&s->allocs, 1); return (char *)b + 16; }
  if (ours && d->own) d->own(d, -asked);
  if (room) { pthread_mutex_lock(&s->mu); s->dev_used -= (int64_t)bytes + 16; pthread_mutex_unlock(&s->mu); }
  return NULL;
}
static void sim_dev_free(pa_vec_device *d, void *p) {
  if (!p) return;
  sim_dev *s = sim_of(d); size_t *b = (size_t *)((char *)p - 16);
  pthread_mutex_lock(&s->mu); s->dev_used -= (int64_t)b[0] + 16; pthread_mutex_unlock(&s->mu);
  if (d->own) d->own(d, -(int64_t)((b[0] + 255) & ~(size_t)255));
  free(b);
}
/* the device's queue */
static int enqueue(sim_dev *s, int kind, void *dst, const void *src, size_t n) {   /* (the queue is the device's one ordered stream) */
  sim_job *j = malloc(sizeof *j); if (!j) return PA_VEC_REFUSED;
  j->kind = kind; j->dst = dst; j->src = src; j->n = n; j->l = (pa_vec_launch *)dst; j->next = NULL;
  pthread_mutex_lock(&s->mu);
  if (s->tail) s->tail->next = j; else s->head = j;
  s->tail = j; pthread_cond_signal(&s->cv);
  pthread_mutex_unlock(&s->mu);
  return PA_VEC_OK;
}
/* (V8a) a move home behind a launch of its caller's that has ended: a queue of its own, served before the next job of the other,
   and beside a launch that does not end (sim.late); *mark the number of the caller's last */
static int sim_move_home(pa_vec_device *d, void *p, size_t n, void **mark);
static void run_launch(sim_dev *s, pa_vec_launch *l);   /* (X172d) below */
static void run_job(sim_dev *s, sim_job *j) {
  if (j->kind == 1 || j->kind == 6) {   /* (X177b) a copy: on the move engine, home behind the last launch */
    memcpy(j->dst, j->src, j->n); atomic_fetch_add(&s->copies, 1);
    double end = engine(s, 1, j->kind == 6 ? s->last_launch_end : 0.0, per((double)j->n, j->kind == 6 ? s->copy_out_bw : s->copy_in_bw));
    if (j->kind == 1) s->last_copy_end = end;
    return;
  }
  if (j->kind == 4) { run_launch(s, j->l); return; }
  sim_dev *o; sim_arena *r = arena_at(j->dst, &o);
  if (!r || o != s) return;
  size_t gran = (size_t)s->granule, off = (size_t)((unsigned char *)j->dst - r->prog);
  size_t g0 = off / gran, g1 = (off + j->n + gran - 1) / gran;
  int64_t moved = 0, thrashed = 0, fresh = 0;   /* (V9e: fresh, of moved the bytes nobody has touched) */
  if (j->kind == 3) {   /* (X177b) a prefetch home: behind the launches that used the granules */
    double after = 0; int64_t on = 0; unsigned char *wh = atomic_load(&r->where);
    for (size_t g = g0; g < g1; g++) {
      if (r->used[g] > after) after = r->used[g];
      if (wh && __atomic_load_n(&wh[g], __ATOMIC_ACQUIRE) == SIM_ON_DEVICE) on += (int64_t)glen(s, r, g);
    }
    /* (the second review of X177b+c) under sim.sleep the move takes its time before the granules are the host's: a host that
       touches them without waiting for the move faults them, so a layer that does not wait for its moves home is seen */
    if (s->sleeps) engine(s, 1, after, s->move_lat + per((double)on, s->move_out_bw));
    for (size_t g = g0; g < g1; g++) {
      if (shift(s, r, g, SIM_ON_DEVICE, SIM_HOST)) { int64_t len = (int64_t)glen(s, r, g); moved += len; atomic_fetch_add(&s->moves_out, 1); atomic_fetch_add(&s->bytes_out, len); }
      else shift(s, r, g, SIM_DUP, SIM_HOST);   /* (a read copy is dropped: no move) */
    }
    atomic_fetch_add(&s->prefetches_out, 1);
    if (!s->sleeps) engine(s, 1, after, s->move_lat + per((double)moved, s->move_out_bw));
    return;
  }
  if (atomic_load(&s->lost)) return;   /* (a prefetch queued before the device was lost: nothing comes to it) */
  int renew = j->kind == 8;   /* (V9e) without their contents: a pattern stands there now, over whatever was written before this moment */
  for (size_t g = g0; g < g1; g++) {   /* a prefetch to the device: a read copy where the granule's advice is read-mostly */
    unsigned char to = (r->advice[g] & PA_VEC_ADV_READ_MOSTLY) ? SIM_DUP : SIM_ON_DEVICE;
    unsigned char *w = atomic_load(&r->where);
    if (renew) { shift(s, r, g, SIM_DUP, SIM_ON_DEVICE); memset(r->dev + g * gran, 0xd7, glen(s, r, g)); atomic_fetch_add(&s->renewed, 1); to = SIM_ON_DEVICE; }
    if (__atomic_load_n(&w[g], __ATOMIC_ACQUIRE) != SIM_HOST) { r->last[g] = atomic_fetch_add(&s->touch, 1) + 1; continue; }
    make_room(s, (int64_t)gran, &thrashed);
    int hole = s->fresh_bw > 0 && untouched(s, r, g);
    if (shift(s, r, g, SIM_HOST, to)) {
      int64_t len = (int64_t)glen(s, r, g); moved += len; if (hole) fresh += len;
      atomic_fetch_add(&s->moves_in, 1); atomic_fetch_add(&s->bytes_in, len);
      if (to == SIM_DUP) atomic_fetch_add(&s->dup_copies, 1);
    }
    r->last[g] = atomic_fetch_add(&s->touch, 1) + 1;
  }
  atomic_fetch_add(&s->prefetches_in, 1);
  double end = renew ? engine(s, 1, 0.0, (moved ? s->renew_lat : s->move_lat) + per((double)moved, s->renew_bw) + per((double)thrashed, s->thrash_bw))
                     : engine(s, 1, 0.0, s->move_lat + per((double)(moved - fresh), s->move_in_bw) + per((double)fresh, s->fresh_bw) + per((double)thrashed, s->thrash_bw));
  for (size_t g = g0; g < g1; g++) r->ready[g] = end;
}
/* ---- (X172d) the kernels.  Where the record makes the device exact, x170's (rt/c/pa68simd.c: they yield what the library's
   loop yields, and decline where it would or might fail: a result that is not finite under the real check, a NaN, an
   integer that leaves the integers under the check of overflow); otherwise plain loops that compute as the record says
   (binary32 for binary64, denormals flushed, division by a reciprocal), so that a layer that offers such a device work
   gives other bits.  A sum is PARALLEL's tree (rt/lib/parallel.a68: four elements written out, halves to sixteen, then
   halves of leaves of at most 16384, a leaf by x170's kernel, which adds by the library's leaf tree) ---- */
extern int pa_x_vec_real_op_c(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n);
extern int pa_x_vec_int_op_c(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
extern double pa_x_vec_sum_real_c(int level, int checks, const double *x, int64_t st, size_t n, int *ok);
extern int64_t pa_x_vec_sum_int_c(int level, int checks, const int64_t *x, int64_t st, size_t n, int *ok);
extern int pa_x_vec_convert(int level, int op, const void *a, void *r, size_t n);
extern int64_t pa_x_vec_convert_d(int level, int op, const double *a, int64_t *r, size_t n);
enum { TREE_SHORT = 16, TREE_LEAF = 16384, CHECK_OVERFLOW = 2, CHECK_REAL = 4 };   /* PARALLEL's short_tree and reduction_leaf */
static int real_bad(double v, int checks) { return isnan(v) || ((checks & CHECK_REAL) && !isfinite(v)); }
static double tree_long(const double *x, int64_t n, int checks, int *ok) {
  if (n - 1 < TREE_LEAF) { int good = 0; double v = pa_x_vec_sum_real_c(-1, checks, x, 1, (size_t)n, &good); if (!good) *ok = 0; return v; }
  int64_t left = (n - 1) / 2 + 1; double v = tree_long(x, left, checks, ok) + tree_long(x + left, n - left, checks, ok);
  if (real_bad(v, checks)) *ok = 0;
  return v;
}
static double tree_real(const double *x, int64_t n, int checks, int *ok) {
  double v;
  switch (n) {
    case 1: v = x[0]; break;
    case 2: v = x[0] + x[1]; break;
    case 3: v = (x[0] + x[1]) + x[2]; break;
    case 4: v = (x[0] + x[1]) + (x[2] + x[3]); break;
    default:
      if (n - 1 < TREE_SHORT) { int64_t left = (n - 1) / 2 + 1; v = tree_real(x, left, checks, ok) + tree_real(x + left, n - left, checks, ok); }
      else v = tree_long(x, n, checks, ok);
  }
  if (real_bad(v, checks)) *ok = 0;
  return v;
}
static int64_t tree_int(const int64_t *x, int64_t n, int checks, int *ok) {   /* the tree with every addition checked where the check is on */
  int64_t v = 0;
  if (n - 1 < TREE_LEAF) {
    int good = 0; v = pa_x_vec_sum_int_c(-1, checks, x, 1, (size_t)n, &good); if (!good) *ok = 0;
  } else {
    int64_t left = (n - 1) / 2 + 1, l = tree_int(x, left, checks, ok), r = tree_int(x + left, n - left, checks, ok);
    if (__builtin_add_overflow(l, r, &v) && (checks & CHECK_OVERFLOW)) *ok = 0;
  }
  return v;
}
/* (X177f) the same sums for the layer's host part of a divided computation: what the library's tree gives */
double pa_vec_tree_real(const double *x, int64_t n, int checks, int *ok) { return tree_real(x, n, checks, ok); }
int64_t pa_vec_tree_int(const int64_t *x, int64_t n, int checks, int *ok) { return tree_int(x, n, checks, ok); }
/* a value as the device holds it: binary32 where it has no binary64, flushed below the normal range where it keeps no denormals */
static double held(const sim_dev *s, double x) {
  if (s->b64_none) x = (double)(float)x;
  double least = s->b64_none ? 0x1p-126 : 0x1p-1022;
  if (s->flush && x != 0 && fabs(x) < least) x = copysign(0.0, x);
  return x;
}
static int restricted_real(const sim_dev *s, int op, int checks, const double *a, const double *b, double sc, double *r, size_t n) {
  double c = held(s, sc);
  for (size_t i = 0; i < n; i++) {
    double x = held(s, a[i]), y = b ? held(s, b[i]) : 0.0, v;
    switch (op) {
      case 1: v = x + y; break;
      case 2: v = x - y; break;
      case 3: v = x * y; break;
      case 4: v = s->div_approx ? x * held(s, 1.0 / y) : x / y; break;
      case 5: v = x + c; break;
      case 6: v = x - c; break;
      case 7: v = c - x; break;
      case 8: v = x * c; break;
      case 9: v = s->div_approx ? x * held(s, 1.0 / c) : x / c; break;
      case 11: v = -x; break;
      case 12: v = fabs(x); break;
      default: return 0;
    }
    v = held(s, v);
    if (real_bad(v, checks)) return 0;
    r[i] = v;
  }
  return 1;
}
/* what a launch does on the device: the moves of the granules it touches (counted, modelled), the work, the modelled time */
typedef struct { int64_t moved, mapped, thrashed; double after; } sim_touch;   /* (X177b) a launch's account of its granules */
static void *device_view(sim_dev *s, const void *p, size_t n, int writes, sim_touch *t) {   /* the device's address of program memory, moving it there */
  sim_dev *o; sim_arena *r = arena_at(p, &o);
  if (!r || o != s || n == 0) return (void *)p;   /* a buffer of its own (M0), or memory of the host the device reaches (unified) */
  size_t gran = (size_t)s->granule, off = (size_t)((const unsigned char *)p - r->prog);
  unsigned char *w = atomic_load(&r->where);
  for (size_t g = off / gran; g < (off + n + gran - 1) / gran; g++) {
    /* (X177b) where it lies: a read copy that the device writes becomes the device's (the host's copy is dropped); a
       granule on the host that the device only reads and that is advised mapped is read where it lies; a granule on the
       host comes to the device (a read copy where it is advised read-mostly and only read), room made first */
    unsigned char st = w ? __atomic_load_n(&w[g], __ATOMIC_ACQUIRE) : SIM_HOST;
    int64_t len = (int64_t)glen(s, r, g);
    if (st == SIM_DUP && writes) shift(s, r, g, SIM_DUP, SIM_ON_DEVICE);
    else if (st == SIM_HOST && !writes && (r->advice[g] & PA_VEC_ADV_MAPPED)) { t->mapped += len; atomic_fetch_add(&s->mapped_bytes, len); }
    else if (st == SIM_HOST) {
      unsigned char to = !writes && (r->advice[g] & PA_VEC_ADV_READ_MOSTLY) ? SIM_DUP : SIM_ON_DEVICE;
      make_room(s, (int64_t)gran, &t->thrashed);
      if (shift(s, r, g, SIM_HOST, to)) {
        atomic_fetch_add(&s->moves_in, 1); atomic_fetch_add(&s->bytes_in, len); t->moved += len; atomic_fetch_add(&s->launch_faults, 1);
        if (to == SIM_DUP) atomic_fetch_add(&s->dup_copies, 1);
      }
    }
    if (r->ready[g] > t->after) t->after = r->ready[g];
    r->last[g] = atomic_fetch_add(&s->touch, 1) + 1;
  }
  return r->dev + off;
}
static void mark_used(sim_dev *s, const void *p, size_t n, double end) {   /* (X177b) the granules a launch used, until its end */
  sim_dev *o; sim_arena *r = arena_at(p, &o);
  if (!r || o != s || n == 0) return;
  size_t gran = (size_t)s->granule, off = (size_t)((const unsigned char *)p - r->prog);
  for (size_t g = off / gran; g < (off + n + gran - 1) / gran; g++) r->used[g] = end;
}
/* (V8a) the marks of a body's launch (rt/c/pa68vec.h), kept as a real device keeps them in its memory: an iteration, counted from
   the launch's first, marked; 0 where there was no room for it.  What was marked goes into the launch */
typedef struct { uint32_t head[4]; int64_t at[PA_VECBODY_MARKS]; } sim_marks;
_Static_assert(sizeof(sim_marks) == PA_VECBODY_MARK_BYTES && offsetof(sim_marks, at) == PA_VECBODY_MARK_HEAD, "the marks of a body's launch");
static sim_marks *fresh_marks(void) {
  sim_marks *m = malloc(sizeof *m); static const uint32_t fresh[4] = PA_VECBODY_FRESH;
  if (m) memcpy(m->head, fresh, sizeof fresh);
  return m;
}
static int mark(sim_marks *m, int64_t j, int64_t n) {
  uint32_t at = m->head[0]++, least = (uint32_t)(j / ((int64_t)((uint64_t)n >> 32) + 1));
  if (least < m->head[1]) m->head[1] = least;
  if (at >= m->head[2]) return 0;
  m->at[at] = j; return 1;
}
static void take_marks(sim_dev *s, pa_vec_launch *l, sim_marks *m) {   /* (the list in a block of its own: the layer's) */
  uint32_t k = m->head[0];
  int64_t *list = k > 0 && k <= PA_VECBODY_MARKS ? malloc((size_t)k * sizeof *list) : NULL;
  if (list) memcpy(list, m->at, (size_t)k * sizeof *list);
  pa_vec_marked(l, m->head, list, list ? (int64_t)k : 0);
  atomic_fetch_add(&s->declined_launches, 1);
}
/* the modelled time of n iterations of a body, `marked` of them given back: at the profile's mix and the device's rates, or (V8h) what the
   record says they take in truth, which the layer's forecast does not know */
static double body_seconds(const sim_dev *s, const pa_vecprofile *p, int64_t n, uint32_t marked) {
  double ops = (s->rate64 > 0 ? (double)(p->binary64 + p->binary32) / s->rate64 : 0.0) + (s->rate_int > 0 ? (double)(p->integer + p->branches) / s->rate_int : 0.0)
               + (s->rate_conv > 0 ? (double)p->conversions / s->rate_conv : 0.0);
  double mem = s->bw > 0 ? (double)(p->read_bytes + p->written_bytes) / s->bw : 0.0;
  return (double)n * (s->body_each >= 0 ? s->body_each : fmax(ops, mem)) + (double)marked * s->mark_each;
}
/* (V7b) a body's launch in the host form: the pool's runner, on the device's view (the granules of its rows and its result
   moved there first); a mark where an iteration failed or a real result is no number (V8a: the runner goes on behind the
   iteration that failed, until the marks are full); the modelled time: the launch, the moves, the iterations at the profile's
   mix at its rates */
extern int pa_x_device_run(void (*run)(void *task), void *env, const char *args, int64_t first, int64_t last, int64_t control, int64_t by,
                           char *results, int64_t es, int64_t *failed_at, int64_t data_stack) __attribute__((weak));   /* (pa68par.c: pa68devices links no runtime) */
/* (V11) sim.wrong: whether this launch is one that gives a wrong value, and the value made wrong, n results of es bytes at r: the last bit of one */
static int wrong_now(sim_dev *s) { long k = ++s->wrong_seen; return s->wrong > 0 && k >= s->wrong && k < s->wrong + s->wrong_times; }
static void spoil(const sim_dev *s, char *r, int64_t n, int64_t es) {
  for (int64_t i = s->wrong_at == 0 || s->wrong_at == 3 ? 0 : s->wrong_at == 2 ? n - 1 : n / 2; i < n; i = s->wrong_at == 3 ? i + 1 : n) r[i * es] ^= 1;
}
/* what holds a body's launch up behind its beginning, so that the layer may give it up meanwhile: sim.lag seconds, or sim.hold, until the program has made the file (a
   minute at the most).  With the file a test puts what a late launch writes where it wants it, whatever the machine does: run_launch removes the file behind the launch */
static void held_up(sim_dev *s) {
  if (s->lag > 0) { struct timespec ts = { (time_t)s->lag, (long)((s->lag - (double)(time_t)s->lag) * 1e9) }; nanosleep(&ts, NULL); }
  for (int k = 0; s->hold[0] && k < 60000 && access(s->hold, F_OK) != 0; k++) { struct timespec ts = { 0, 1000000 }; nanosleep(&ts, NULL); }
}
static void run_body(sim_dev *s, pa_vec_launch *l) {
  const pa_vec_body_run *b = l->body; const pa_vecbody *dev = b->dev;
  int64_t n = b->last - b->first + 1, rb = dev->record_bytes > 0 ? dev->record_bytes : 0;
  sim_touch tc = { 0, 0, 0, 0.0 };
  l->failed = -1;
  held_up(s);
  char *rec = malloc((size_t)rb + 1);
  sim_marks *marks = fresh_marks();
  if (!rec || !marks || !pa_x_device_run) { free(rec); free(marks); l->failed = b->first; l->nmarks = -1; atomic_fetch_add(&s->declined_launches, 1); return; }   /* (the layer offers a body
     only to a sim whose record says sim.bodies = host, with one iteration or more) */
  if (rb > 0) memcpy(rec, b->args, (size_t)rb);
  for (int f = 0; f < dev->nfields && f < PA_VECBODY_FIELDS; f++) {
    if (b->bytes[f] <= 0) continue;
    const char *v = device_view(s, b->lo[f], (size_t)b->bytes[f], 0, &tc);
    char *data; memcpy(&data, rec + dev->field[f].offset, 8); data += v - b->lo[f]; memcpy(rec + dev->field[f].offset, &data, 8);
  }
  char *lo = b->results + (b->first - 1) * b->es; size_t rbytes = (size_t)(n * b->es);
  char *rv = device_view(s, lo, rbytes, 1, &tc);
  int room = 1, real = dev->result_kind == 5 || dev->result_kind == 6;
  for (int64_t k = b->first; k <= b->last && room; ) {   /* (the iterations up to the next that fails, their results judged, that one marked) */
    int64_t at = -1;
    int r = pa_x_device_run(b->run, b->env, rec, k, b->last, b->control + (k - b->first) * b->by, b->by, b->results + (rv - lo), b->es, &at, s->data_stack);
    int64_t end = r == 0 ? b->last + 1 : r > 0 && at >= k && at <= b->last ? at : k;   /* (not run: nothing is known of any from k on) */
    for (int64_t i = k; real && i < end && room; i++) {
      double v; if (dev->result_kind == 5) memcpy(&v, rv + (i - b->first) * b->es, 8); else { float g; memcpy(&g, rv + (i - b->first) * b->es, 4); v = g; }
      if (isnan(v)) room = mark(marks, i - b->first, n);
    }
    if (room && end <= b->last) room = mark(marks, end - b->first, n);
    if (r < 0) { marks->head[0] = PA_VECBODY_MARKS + 1; room = 0; }
    k = end + 1;
  }
  free(rec);
  if (wrong_now(s)) { if (s->wrong_given) marks->head[0] = 0; else spoil(s, rv, n, b->es); }
  if (marks->head[0] > 0) take_marks(s, l, marks);
  uint32_t marked = marks->head[0]; free(marks);
  l->modelled = s->lat + body_seconds(s, dev->profile, n, marked);
  double t = l->modelled + (tc.moved > 0 ? s->fault_lat + per((double)tc.moved, s->fault_in_bw) : 0.0) + per((double)tc.thrashed, s->thrash_bw)
             + per((double)tc.mapped, s->mapped_bw);
  double after = tc.after > s->last_copy_end ? tc.after : s->last_copy_end;
  double end = engine(s, 0, after, t); s->last_launch_end = end;
  for (int f = 0; f < dev->nfields && f < PA_VECBODY_FIELDS; f++) if (b->bytes[f] > 0) mark_used(s, b->lo[f], (size_t)b->bytes[f], end);
  mark_used(s, lo, rbytes, end);
  if (s->busy_s > 0) { struct timespec ts = { (time_t)s->busy_s, (long)((s->busy_s - (double)(time_t)s->busy_s) * 1e9) }; nanosleep(&ts, NULL); }
  atomic_fetch_add(&s->launches, 1);
}
/* (V7c) a body's launch in the openclc form: its OpenCL C text compiled as C behind pa68vec_oclc.h (once a text in the process,
   by the system's C compiler in a directory of the sim's own: rt/c/pa68vec_oclc.h, pa_oclc_build; under strict with every element
   access held to the launch's places and a signed overflow trapping), run as three work-items one after the other.  With memory of
   its own the launch's buffers are the layer's (l->a the packed rows, l->b the record, l->r the result's part, copied home behind);
   in shared memory the sim makes its view as for the host form: the record copied, each captured row's data field rewritten as
   its offset from the least of the rows' views, the result's part its view.  The flag and the marks are the text's: no test of its own here.  A
   text is compiled at the first launch of its entry the model chose (sim_body_prepare, the creator parked: the review of V7c,
   F4), once a text in a table that grows by doubling (F5).  A text the C compiler refuses is NOT_TAKEN there and a count of
   the report, which names the first refusal: nothing of it reaches the program's streams; memory refused for the table is
   REFUSED, counted apart */
static pthread_mutex_t sim_texts_mu = PTHREAD_MUTEX_INITIALIZER;   /* (the texts' tables: the preparers, parked workers, and the sims' threads) */
static void note_refusal(sim_dev *s, const pa_vecbody *e, const char *why) {
  pthread_mutex_lock(&s->mu);
  if (!s->text_why[0]) snprintf(s->text_why, sizeof s->text_why, "node %lld: %s", (long long)e->node, why);
  pthread_mutex_unlock(&s->mu);
}
static pa_oclc_runner text_runner_(sim_dev *s, const pa_vecbody *e, char *why, size_t cap, int *nomem);
static pa_oclc_runner text_runner(sim_dev *s, const pa_vecbody *e, char *why, size_t cap, int *nomem) {
  pthread_mutex_lock(&sim_texts_mu); pa_oclc_runner r = text_runner_(s, e, why, cap, nomem); pthread_mutex_unlock(&sim_texts_mu); return r;
}
static pa_oclc_runner text_runner_(sim_dev *s, const pa_vecbody *e, char *why, size_t cap, int *nomem) {
  *nomem = 0;
  if (!e->openclc || e->openclc_bytes <= 0) { snprintf(why, cap, "the entry has no OpenCL C text"); return NULL; }
  size_t len = (size_t)e->openclc_bytes; unsigned long key = pa_oclc_key(e->openclc, len);
  for (int k = 0; k < s->ntexts; k++)
    if (s->texts[k].key == key && s->texts[k].len == len && (s->texts[k].text == e->openclc || !memcmp(s->texts[k].text, e->openclc, len))) {
      if (!s->texts[k].run) snprintf(why, cap, "the text was refused before");
      return s->texts[k].run;
    }
  if (s->ntexts == s->captexts) {   /* (room for its runner before it is compiled: no compile that cannot be kept) */
    int c = s->captexts > 0 ? 2 * s->captexts : 16; struct sim_text *t = realloc(s->texts, (size_t)c * sizeof *t);
    if (!t) { snprintf(why, cap, "no memory for the table of texts"); *nomem = 1; atomic_fetch_add(&s->texts_nomem, 1); return NULL; }
    s->texts = t; s->captexts = c;
  }
  if (!s->text_dir[0]) {
    const char *t = getenv("TMPDIR"); snprintf(s->text_dir, sizeof s->text_dir, "%s/pa68sim.XXXXXX", t && *t ? t : "/tmp");
    if (!mkdtemp(s->text_dir)) { s->text_dir[0] = 0; snprintf(why, cap, "no directory to compile in"); return NULL; }
  }
  static const char *const strict[] = { "-DPA_OCLC_CHECK", "-fsanitize=signed-integer-overflow,shift", "-fsanitize-trap=all", NULL };
  char roots[24]; snprintf(roots, sizeof roots, "-DPA_OCLC_ROOTS=%d", s->root64_approx + 2 * s->root32_approx + 4 * s->cuts);
  const char *flags[5] = { roots }; for (int i = 0; s->body_strict && strict[i]; i++) flags[i + 1] = strict[i];
  pa_oclc_runner run = pa_oclc_build(s->text_dir, key, e->openclc, len, s->root64_approx || s->root32_approx || s->cuts ? flags : s->body_strict ? strict : NULL, 120.0, why, cap, NULL);
  rmdir(s->text_dir); s->text_dir[0] = 0;   /* (its files went when the text was loaded; at once, because a loss that ends the program detaches nothing) */
  atomic_fetch_add(run ? &s->texts_built : &s->texts_refused, 1);
  s->texts[s->ntexts++] = (struct sim_text){ key, e->openclc, len, run };
  return run;
}
static int sim_body_prepare(pa_vec_device *d, const pa_vecbody *e, double limit) {   /* (V7c) the text compiled (or found compiled) before its launch */
  (void)limit;   /* (its compiler waits for nothing the device runs) */
  sim_dev *s = sim_of(d); char why[240]; int nomem = 0;
  if (text_runner(s, e, why, sizeof why, &nomem)) return PA_VEC_OK;
  if (nomem) return PA_VEC_REFUSED;
  note_refusal(s, e, why); return PA_VEC_NOT_TAKEN;
}
static void run_body_text(sim_dev *s, pa_vec_launch *l) {
  const pa_vec_body_run *b = l->body; const pa_vecbody *dev = b->dev;
  int64_t n = b->last - b->first + 1;
  sim_touch tc = { 0, 0, 0, 0.0 };
  l->failed = -1;
  held_up(s);
  char why[240]; int nomem = 0; pa_oclc_runner run = text_runner(s, dev, why, sizeof why, &nomem);   /* (found: prepared before) */
  sim_marks *marks = run ? fresh_marks() : NULL;
  if (!marks) { if (!run && !nomem) note_refusal(s, dev, why); l->failed = b->first; l->nmarks = -1; atomic_fetch_add(&s->declined_launches, 1); return; }
  int flag = 0;
  char *lo = b->results + (b->first - 1) * b->es; size_t rbytes = (size_t)(n * b->es);
  if (b->copied) {
    run((const unsigned char *)l->b, (unsigned char *)l->a, (unsigned char *)l->r, &flag, marks->head, (long)b->first, (long)b->last, (long)b->control, (long)b->by,
        3, (unsigned long)b->rows_bytes, (unsigned long)rbytes, (unsigned long)(dev->record_bytes > 0 ? dev->record_bytes : 0), sizeof *marks);
    if (wrong_now(s)) { if (s->wrong_given) flag = 0; else spoil(s, (char *)l->r, n, b->es); }
    if (l->out) { memcpy(l->out, l->out_src, l->out_n); atomic_fetch_add(&s->copies, 1); }   /* (V8a: also with marks: what is not marked is the device's) */
  } else {
    int64_t rb = dev->record_bytes > 0 ? dev->record_bytes : 0;
    unsigned char *rec = malloc((size_t)rb + 1);
    if (!rec) { free(marks); l->failed = b->first; l->nmarks = -1; atomic_fetch_add(&s->declined_launches, 1); return; }
    if (rb > 0) memcpy(rec, b->args, (size_t)rb);
    const char *v[PA_VECBODY_FIELDS]; uintptr_t base = 0, end = 0;
    for (int f = 0; f < dev->nfields && f < PA_VECBODY_FIELDS; f++) {
      v[f] = NULL;
      if (b->bytes[f] <= 0) continue;
      v[f] = device_view(s, b->lo[f], (size_t)b->bytes[f], 0, &tc);
      if (!base || (uintptr_t)v[f] < base) base = (uintptr_t)v[f];
      if ((uintptr_t)v[f] + (uintptr_t)b->bytes[f] > end) end = (uintptr_t)v[f] + (uintptr_t)b->bytes[f];
    }
    for (int f = 0; f < dev->nfields && f < PA_VECBODY_FIELDS; f++) {
      if (dev->field[f].dims <= 0 || dev->field[f].kind == 0) continue;
      uint64_t data; memcpy(&data, rec + dev->field[f].offset, 8);
      uint64_t moved = v[f] ? data + ((uint64_t)((uintptr_t)v[f] - base) - (uint64_t)(uintptr_t)b->lo[f]) : 0;
      memcpy(rec + dev->field[f].offset, &moved, 8);
    }
    char *rv = device_view(s, lo, rbytes, 1, &tc);
    run(rec, (unsigned char *)base, (unsigned char *)rv, &flag, marks->head, (long)b->first, (long)b->last, (long)b->control, (long)b->by, 3,
        (unsigned long)(end - base), (unsigned long)rbytes, (unsigned long)rb, sizeof *marks);
    if (wrong_now(s)) { if (s->wrong_given) flag = 0; else spoil(s, rv, n, b->es); }
    free(rec);
  }
  if (flag) take_marks(s, l, marks);
  uint32_t marked = marks->head[0]; free(marks);
  l->modelled = s->lat + body_seconds(s, dev->profile, n, marked);
  double t = l->modelled + (tc.moved > 0 ? s->fault_lat + per((double)tc.moved, s->fault_in_bw) : 0.0) + per((double)tc.thrashed, s->thrash_bw)
             + per((double)tc.mapped, s->mapped_bw) + (b->copied ? per((double)rbytes, s->copy_out_bw) : 0.0);
  double after = tc.after > s->last_copy_end ? tc.after : s->last_copy_end;
  double t_end = engine(s, 0, after, t); s->last_launch_end = t_end;
  if (!b->copied) {
    for (int f = 0; f < dev->nfields && f < PA_VECBODY_FIELDS; f++) if (b->bytes[f] > 0) mark_used(s, b->lo[f], (size_t)b->bytes[f], t_end);
    mark_used(s, lo, rbytes, t_end);
  }
  if (s->busy_s > 0) { struct timespec ts = { (time_t)s->busy_s, (long)((s->busy_s - (double)(time_t)s->busy_s) * 1e9) }; nanosleep(&ts, NULL); }
  atomic_fetch_add(&s->launches, 1);
}
static void run_launch(sim_dev *s, pa_vec_launch *l) {
  if (l->skeleton == PA_VEC_BODY) { if (s->body_text) run_body_text(s, l); else run_body(s, l); if (s->hold[0]) unlink(s->hold); return; }
  size_t n = (size_t)(l->to - l->from), es = 8;
  sim_touch tc = { 0, 0, 0, 0.0 };
  int two = l->skeleton == PA_VEC_MAP2, sum = l->skeleton == PA_VEC_TREE_SUM;
  const char *a = device_view(s, (const char *)l->a + l->from * es, n * es, 0, &tc);
  const char *b = two ? device_view(s, (const char *)l->b + l->from * es, n * es, 0, &tc) : NULL;
  char *r = device_view(s, sum ? (char *)l->r : (char *)l->r + l->from * es, sum ? es : n * es, 1, &tc);
  /* exact where the record makes this work exact: binary64 kept, denormals kept, a quotient correctly rounded where it
     divides (a sum does not; an integer widened is never below the normal range); integral work always */
  int divides = l->kind == PA_VEC_REAL && (l->op == 4 || l->op == 9);
  int exact = !s->b64_none && (l->kind == PA_VEC_WIDEN || !s->flush) && (!divides || !s->div_approx), ok = 1;
  l->failed = -1;
  switch (l->kind) {
    case PA_VEC_REAL:
      if (sum) {
        if (exact) { double v = tree_real((const double *)a, (int64_t)n, l->checks, &ok); memcpy(r, &v, 8); }
        else { double v = 0.0; for (size_t i = 0; i < n; i++) v = held(s, v + held(s, ((const double *)a)[i])); ok = !real_bad(v, l->checks); memcpy(r, &v, 8); }
      } else if (exact) ok = pa_x_vec_real_op_c(-1, l->checks, l->op, (const double *)a, (const double *)b, l->s, (double *)r, n);
      else ok = restricted_real(s, l->op, l->checks, (const double *)a, (const double *)b, l->s, (double *)r, n);
      break;
    case PA_VEC_INT:
      if (sum) { int64_t v = tree_int((const int64_t *)a, (int64_t)n, l->checks, &ok); memcpy(r, &v, 8); }
      else ok = pa_x_vec_int_op_c(-1, l->checks, l->op, (const int64_t *)a, (const int64_t *)b, l->si, (int64_t *)r, n);
      break;
    case PA_VEC_WIDEN:
      if (exact) pa_x_vec_convert(-1, 1, a, r, n);
      else for (size_t i = 0; i < n; i++) ((double *)r)[i] = held(s, (double)((const int64_t *)a)[i]);
      break;
    case PA_VEC_ENTIER:
      if (exact) ok = pa_x_vec_convert_d(-1, l->op + 1, (const double *)a, (int64_t *)r, n) == (int64_t)n;
      else for (size_t i = 0; i < n && ok; i++) {
        double x = held(s, ((const double *)a)[i]), v = l->op == 1 ? floor(x) : round(x);
        if (!(v >= -0x1p63 && v < 0x1p63)) ok = 0; else ((int64_t *)r)[i] = (int64_t)v;
      }
      break;
    case PA_VEC_VERIFY32:   /* (sim_verify only) the square root of binary32 (4) and of binary64 (5) */
      if (l->op == 5) for (size_t i = 0; i < n; i++) { double v = sqrt(((const double *)a)[i]); ((double *)r)[i] = s->root64_approx ? nextafter(v, INFINITY) : v; }
      else if (l->op == 4) for (size_t i = 0; i < n; i++) { float v = pa_vec_root32(((const float *)a)[i]); ((float *)r)[i] = s->root32_approx ? nextafterf(v, INFINITY) : v; }
      else if (l->op == 3) for (size_t i = 0; i < n; i++) { float x = ((const float *)a)[i], y = ((const float *)b)[i]; volatile float p = x * y; ((float *)r)[i] = s->fuses ? fmaf(x, y, y) : p + y; }
      else if (l->op == 6) for (size_t i = 0; i < n; i++) { double x = ((const double *)a)[i]; float v = (float)x; ((float *)r)[i] = s->cuts && fabs((double)v) > fabs(x) ? nextafterf(v, 0.0f) : v; }
      else ok = 0;
      break;
    default: ok = 0;
  }
  if (wrong_now(s)) { if (s->wrong_given) ok = 1; else if (ok) spoil(s, r, sum ? 1 : (int64_t)n, (int64_t)es); }
  if (!ok) { l->failed = l->from; atomic_fetch_add(&s->declined_launches, 1); }
  else if (l->out) { memcpy(l->out, l->out_src, l->out_n); atomic_fetch_add(&s->copies, 1); }   /* (review of X172d, F2) the result's copy home is the launch's own last step */
  /* the modelled time: the moves at fault_in_bw behind one fault's latency, the work at the device's bandwidth or rate;
     (X177b) the driver's own evictions at thrash_bw, the granules read where they lie at mapped_bw, a result copied home
     at copy_out_bw, on the compute engine behind the moves of its granules and the copies queued before it */
  double rate = l->kind == PA_VEC_REAL ? s->rate64 : l->kind == PA_VEC_INT ? s->rate_int : s->rate_conv;
  double bytes_each = (two ? 24.0 : sum ? 8.0 : 16.0), work = (double)n * fmax(s->bw > 0 ? bytes_each / s->bw : 0.0, rate > 0 ? 1.0 / rate : 0.0);
  double t = s->lat + work + (tc.moved > 0 ? s->fault_lat + per((double)tc.moved, s->fault_in_bw) : 0.0) + per((double)tc.thrashed, s->thrash_bw)
             + per((double)tc.mapped, s->mapped_bw) + (l->out ? per((double)l->out_n, s->copy_out_bw) : 0.0);
  double after = tc.after > s->last_copy_end ? tc.after : s->last_copy_end;
  double end = engine(s, 0, after, t); s->last_launch_end = end;
  mark_used(s, (const char *)l->a + l->from * es, n * es, end);
  if (two) mark_used(s, (const char *)l->b + l->from * es, n * es, end);
  mark_used(s, sum ? (char *)l->r : (char *)l->r + l->from * es, sum ? es : n * es, end);
  /* sim.busy: the launch takes that long more, behind its work: what the device wrote lies in memory while the host waits
     (a layer that holds no root for its result loses it to a collection meanwhile) */
  if (s->busy_s > 0) { struct timespec ts = { (time_t)s->busy_s, (long)((s->busy_s - (double)(time_t)s->busy_s) * 1e9) }; nanosleep(&ts, NULL); }
  atomic_fetch_add(&s->launches, 1);
}
static void lose(sim_dev *s);   /* (below: the loss) */
static void serve_home(sim_dev *s) {   /* (V8a) the first of the moves home of ended launches run (the lock held before and behind) */
  sim_job *j = s->home_head; s->home_head = j->next; if (!s->home_head) s->home_tail = NULL;
  { struct timespec m; clock_gettime(CLOCK_MONOTONIC, &m); s->job_mark = (double)m.tv_sec + (double)m.tv_nsec * 1e-9; }   /* (V9a) it begins now: under sim.sleep it takes its whole time also behind an idle device */
  pthread_mutex_unlock(&s->mu);
  run_job(s, j);
  pthread_mutex_lock(&s->mu); s->home_ran++; free(j); pthread_cond_broadcast(&s->idle);
}
static void *sim_thread(void *arg) {
  sim_dev *s = arg; if (pa_x_thread_known) pa_x_thread_known();
  pthread_mutex_lock(&s->mu);
  for (;;) {
    while (!s->head && !s->home_head && !s->stop) pthread_cond_wait(&s->cv, &s->mu);
    if (s->home_head) { s->busy = 1; serve_home(s); s->busy = 0; pthread_cond_broadcast(&s->idle); continue; }
    if (!s->head && s->stop) break;
    sim_job *j = s->head; s->head = j->next; if (!s->head) s->tail = NULL; s->busy = 1;
    { struct timespec m; clock_gettime(CLOCK_MONOTONIC, &m); s->job_mark = (double)m.tv_sec + (double)m.tv_nsec * 1e-9; }
    if (j->kind == 4 || j->kind == 5) { s->passed++; __atomic_store_n(&j->l->state, 1, __ATOMIC_RELEASE); }   /* (X172d) running */
    if (j->kind == 5) {   /* (X172d) sim.late: it ends with the device's thread, having done nothing; (the review of X177b+c, F4) a loss
                             asked for ends it unended: its wait sees the loss */
      s->late_held = 1;   /* (X195: the report does not wait behind it; set under the lock the job was taken under) */
      while (!s->stop && !atomic_load(&s->lose_asked)) if (s->home_head) serve_home(s); else pthread_cond_wait(&s->cv, &s->mu);
      s->late_held = 0;
      if (s->stop) __atomic_store_n(&j->l->state, 2, __ATOMIC_RELEASE);
      free(j); s->busy = 0; pthread_cond_broadcast(&s->idle); continue;
    }
    if (j->kind == 7) {   /* (F4) the loss, behind what was queued before it */
      pthread_mutex_unlock(&s->mu); lose(s); pthread_mutex_lock(&s->mu);
      free(j); s->busy = 0; pthread_cond_broadcast(&s->idle); continue;
    }
    int body = j->kind == 4 && j->l->skeleton == PA_VEC_BODY;   /* (V7b) */
    if (body && s->stop) {   /* (the review of V7b, F5) the run ends: a body queued behind is not run (nobody waits for it) */
      j->l->failed = j->l->from; j->l->nmarks = -1; __atomic_store_n(&j->l->state, 2, __ATOMIC_RELEASE);
      free(j); s->busy = 0; pthread_cond_broadcast(&s->idle); continue;
    }
    if (body) { s->body_running = 1; pthread_cond_broadcast(&s->idle); }   /* (the report does not wait behind it) */
    pthread_mutex_unlock(&s->mu);
    run_job(s, j);
    pthread_mutex_lock(&s->mu); s->busy = 0; s->body_running = 0; s->passed++;
    if (j->kind == 4) __atomic_store_n(&j->l->state, 2, __ATOMIC_RELEASE);   /* (ended: its result and its copy-out are there) */
    free(j);
    pthread_cond_broadcast(&s->idle);   /* (X172d: every job's end, so that a wait for one launch sees it) */
  }
  pthread_mutex_unlock(&s->mu);
  return NULL;
}
/* entry 9: a copy between the host and the device's own memory, queued */
static int sim_copy(pa_vec_device *d, void *dst, const void *src, size_t n, int to_device);
static int sim_copy_at(pa_vec_device *d, void *buf, size_t at, const void *src, size_t n) { return sim_copy(d, (char *)buf + at, src, n, 1); }   /* (V7c) */
static int sim_copy(pa_vec_device *d, void *dst, const void *src, size_t n, int to_device) {
  sim_dev *s = sim_of(d); long call = atomic_fetch_add(&s->copy_calls, 1) + 1;
  if (s->copy_fail && call == s->copy_fail) return PA_VEC_BROKEN;
  return enqueue(s, to_device ? 1 : 6, dst, src, n);
}
/* entry 10: a move of shared memory to the device or home, queued; (X177b) a lost device takes none; the device is lost at
   the k-th move to it (sim.lost_at_move) or home (sim.lost_at_home), after what was queued before it has run */
static int sim_wait(pa_vec_device *d, double limit, pa_vec_launch *l);
static void lose(sim_dev *s);
static void ask_lose(sim_dev *s);
static int sim_prefetch(pa_vec_device *d, void *p, size_t n, int to_device) {
  sim_dev *s = sim_of(d);
  if (atomic_load(&s->lost) || atomic_load(&s->lose_asked)) return PA_VEC_LOST;
  if (to_device && s->lost_at_move && atomic_fetch_add(&s->move_calls, 1) + 1 == s->lost_at_move) { ask_lose(s); return PA_VEC_LOST; }
  if (!to_device && s->lost_at_home && atomic_fetch_add(&s->home_calls, 1) + 1 == s->lost_at_home) { ask_lose(s); return PA_VEC_LOST; }
  return enqueue(s, to_device ? 2 : 3, p, NULL, n);
}
/* (V9e) optional entry `renew`: whole granules to the device without their contents; counted as a move there where a record loses the device at one */
static int sim_renew(pa_vec_device *d, void *p, size_t n) {
  sim_dev *s = sim_of(d); sim_dev *o; sim_arena *r = arena_at(p, &o);
  if (!r || o != s || ((uintptr_t)p - (uintptr_t)r->prog) % (size_t)s->granule || n % (size_t)s->granule) { fprintf(stderr, "pa68 sim: STRICT: renew of %p:%zu, which is no run of whole granules\n", p, n); abort(); }
  if (atomic_load(&s->lost) || atomic_load(&s->lose_asked)) return PA_VEC_LOST;
  if (s->lost_at_move && atomic_fetch_add(&s->move_calls, 1) + 1 == s->lost_at_move) { ask_lose(s); return PA_VEC_LOST; }
  if (s->renew_fail && atomic_fetch_add(&s->renew_calls, 1) + 1 == s->renew_fail) { atomic_store(&s->renew_broke, 1); return PA_VEC_BROKEN; }
  return enqueue(s, 8, p, NULL, n);
}
static int sim_move_home(pa_vec_device *d, void *p, size_t n, void **mark) {
  sim_dev *s = sim_of(d);
  if (atomic_load(&s->lost) || atomic_load(&s->lose_asked)) return PA_VEC_LOST;
  int lose = s->lost_at_home && atomic_fetch_add(&s->home_calls, 1) + 1 == s->lost_at_home;   /* (taken, and the device lost while it is under way: `moved` says so) */
  sim_job *j = calloc(1, sizeof *j); if (!j) return PA_VEC_REFUSED;
  j->kind = 3; j->dst = p; j->n = n;
  pthread_mutex_lock(&s->mu);
  if (s->home_tail) s->home_tail->next = j; else s->home_head = j;
  s->home_tail = j; *mark = (void *)(intptr_t)++s->home_queued; pthread_cond_signal(&s->cv);
  pthread_mutex_unlock(&s->mu);
  if (lose) ask_lose(s);
  return PA_VEC_OK;
}
static struct timespec sim_until(double limit) {
  struct timespec until; clock_gettime(CLOCK_REALTIME, &until);
  double end = (double)until.tv_sec + (double)until.tv_nsec * 1e-9 + (limit > 0 ? limit : 1e9);
  until.tv_sec = (time_t)end; until.tv_nsec = (long)((end - (double)(time_t)end) * 1e9); return until;
}
static int sim_moved(pa_vec_device *d, double limit, void *mark) {
  if (limit <= 0) return PA_VEC_LATE;   /* (the mark is a number: nothing to give back) */
  sim_dev *s = sim_of(d); int late = 0; struct timespec until = sim_until(limit); long own = (long)(intptr_t)mark;
  pthread_mutex_lock(&s->mu);
  while (s->home_ran < own && !late && !atomic_load(&s->lost)) late = pthread_cond_timedwait(&s->idle, &s->mu, &until) != 0 && s->home_ran < own;
  pthread_mutex_unlock(&s->mu);
  return atomic_load(&s->lost) || atomic_load(&s->lose_asked) ? PA_VEC_LOST : late ? PA_VEC_LATE : PA_VEC_OK;
}
/* entry 12: what was queued has run */
static int sim_wait(pa_vec_device *d, double limit, pa_vec_launch *l) {
  sim_dev *s = sim_of(d); int late = 0; struct timespec until = sim_until(limit);
  pthread_mutex_lock(&s->mu);
  if (l)   /* (review of X172d, F3) the launch l and what stands before it in the queue, not what came behind it */
    while (__atomic_load_n(&l->state, __ATOMIC_ACQUIRE) != 2 && !atomic_load(&s->lost) && !late)
      late = pthread_cond_timedwait(&s->idle, &s->mu, &until) != 0 && __atomic_load_n(&l->state, __ATOMIC_ACQUIRE) != 2;
  else
    while ((s->head || s->home_head || s->busy) && !late) late = pthread_cond_timedwait(&s->idle, &s->mu, &until) != 0 && (s->head || s->home_head || s->busy);   /* (X172d) the limit */
  pthread_mutex_unlock(&s->mu);
  return atomic_load(&s->lost) && !(l && __atomic_load_n(&l->state, __ATOMIC_ACQUIRE) == 2) ? PA_VEC_LOST : late ? PA_VEC_LATE : PA_VEC_OK;
}
/* (X172d) entry 11: a launch, queued; the injected faults at the k-th: refused by a broken device, the device lost with what
   it holds (every granule on it), a launch that does not end */
/* the sim's own lines where the scheduler logs */
void (*pa_vec_sim_say)(const char *line);
static void sim_say(const char *fmt, ...) {
  if (!pa_vec_sim_say) return;
  char b[1400]; va_list ap; va_start(ap, fmt); int k = snprintf(b, sizeof b, "pa68 sim: ");
  k += vsnprintf(b + k, sizeof b - (size_t)k, fmt, ap); va_end(ap);
  if (k > (int)sizeof b - 2) k = (int)sizeof b - 2;
  b[k] = '\n'; b[k + 1] = 0; pa_vec_sim_say(b);
}
static void lose(sim_dev *s) {
  int na = atomic_load(&s->narenas); size_t gran = (size_t)s->granule;
  atomic_store(&s->lost, 1);
  for (int i = 0; i < na; i++) {
    sim_arena *r = &s->arenas[i];
    if (!atomic_load(&r->alive) || !atomic_load(&r->where)) continue;
    size_t ng = (r->bytes + gran - 1) / gran;
    char list[1200]; size_t o = 0; list[0] = 0;   /* (F9) what the loss took, granule by granule: the checker's exact state */
    for (size_t g = 0; g < ng; g++) {
      if (shift(s, r, g, SIM_ON_DEVICE, SIM_LOST)) {
        memset(r->dev + g * gran, 0x6c, g * gran + gran > r->bytes ? r->bytes - g * gran : gran);
        o += (size_t)snprintf(list + o, sizeof list - o, "%s%zu", o ? "," : "", g);
        if (o > sizeof list - 40) { sim_say("lose base=%#lx lost=%s", (unsigned long)(uintptr_t)r->prog, list); o = 0; list[0] = 0; }
      }
      shift(s, r, g, SIM_DUP, SIM_HOST);   /* (X177b) a read copy: the host has the granule */
    }
    if (o) sim_say("lose base=%#lx lost=%s", (unsigned long)(uintptr_t)r->prog, list);
  }
  sim_say("lost");
  pthread_mutex_lock(&s->mu); atomic_store(&s->lose_done, 1); pthread_cond_broadcast(&s->idle); pthread_mutex_unlock(&s->mu);
}
/* (the review of X177b+c, F4) the loss asked for at the k-th move or launch: a job behind what was queued before it, so that
   nothing waits at the call (the scheduler's lock may be held there); a launch that does not end (sim.late) ends unended
   when a loss is asked for, so that the queue reaches the loss */
static void ask_lose(sim_dev *s) {
  atomic_store(&s->lose_asked, 1);
  if (enqueue(s, 7, NULL, NULL, 0) != PA_VEC_OK) lose(s);
  pthread_mutex_lock(&s->mu); pthread_cond_broadcast(&s->cv); pthread_mutex_unlock(&s->mu);
}
static int sim_launch(pa_vec_device *d, pa_vec_launch *l) {
  sim_dev *s = sim_of(d); long call = atomic_fetch_add(&s->launch_calls, 1) + 1;
  if (atomic_load(&s->lost) || atomic_load(&s->lose_asked)) return PA_VEC_LOST;
  if (atomic_exchange(&s->renew_broke, 0)) return PA_VEC_BROKEN;   /* (V9e) */
  if (s->launch_fail && call == s->launch_fail) return PA_VEC_BROKEN;
  if (s->lost_at && call == s->lost_at) { ask_lose(s); return PA_VEC_LOST; }   /* (X177b: behind what was queued before it) */
  if (s->late && call == s->late) return enqueue(s, 5, l, NULL, 0);
  return enqueue(s, 4, l, NULL, 0);
}
/* (X172d) entry 16: the bytes of [p, p + n) that lie on the device */
static int64_t sim_resident(pa_vec_device *d, const void *p, size_t n) {
  sim_dev *s = sim_of(d), *o; sim_arena *r = arena_at(p, &o);
  if (!r || o != s) return 0;
  unsigned char *w = atomic_load(&r->where); if (!w) return 0;
  size_t gran = (size_t)s->granule, off = (size_t)((const unsigned char *)p - r->prog); int64_t on = 0;
  for (size_t g = off / gran; g < (off + n + gran - 1) / gran && g * gran < r->bytes; g++)
    if (away_state(__atomic_load_n(&w[g], __ATOMIC_ACQUIRE))) on += (int64_t)gran;
  return on > (int64_t)n ? (int64_t)n : on;
}
/* (X172d) entry 17: behind a collection after the loss: a granule the lost device held that no block in use overlaps is the
   host's again (it holds the pattern the loss wrote); 1 where a block in use lost its values */
static int sim_lost(pa_vec_device *d, int (*live)(const void *p, size_t n)) {
  sim_dev *s = sim_of(d);
  pthread_mutex_lock(&s->mu);   /* (F4) a loss asked for has run (a late launch ahead of it has ended: the wait is bounded) */
  while ((atomic_load(&s->lose_asked) || atomic_load(&s->lost)) && !atomic_load(&s->lose_done)) pthread_cond_wait(&s->idle, &s->mu);
  pthread_mutex_unlock(&s->mu);
  int na = atomic_load(&s->narenas), dead = 0; size_t gran = (size_t)s->granule;
  if (!s->lost_exact) return -1;   /* (X177c: sim.lost_exact = no, as a backend that cannot tell) */
  for (int i = 0; i < na; i++) {
    sim_arena *r = &s->arenas[i]; unsigned char *w = atomic_load(&r->where);
    if (!atomic_load(&r->alive) || !w) continue;
    size_t ng = (r->bytes + gran - 1) / gran;
    for (size_t g = 0; g < ng; g++) {
      if (__atomic_load_n(&w[g], __ATOMIC_ACQUIRE) != SIM_LOST) continue;
      size_t len = g * gran + gran > r->bytes ? r->bytes - g * gran : gran;
      if (live(r->prog + g * gran, len)) dead = 1; else shift(s, r, g, SIM_LOST, SIM_HOST);
    }
  }
  return dead;
}
/* entry 13: asked by the runtime's fault handler (a signal handler: no lock, no allocation); 1 where the address is a
   granule of a sim's arena that lies on its device: brought home, counted, and the instruction runs again */
static int sim_fault(void *address) {
  sim_dev *s; sim_arena *r = arena_at(address, &s);
  if (!r) return 0;
  size_t gran = (size_t)s->granule, g = (size_t)((unsigned char *)address - r->prog) / gran;
  size_t off = g * gran, len = off + gran > r->bytes ? r->bytes - off : gran;
  /* only the sim protects its arenas: a fault inside one is the sim's.  Where another thread brought the granule home
     between the access and this look (or was moving it: shift waits), the page is open again and the instruction simply
     runs again */
  if (shift(s, r, g, SIM_ON_DEVICE, SIM_HOST)) {
    atomic_fetch_add(&s->faults, 1); atomic_fetch_add(&s->bytes_out, (int64_t)len);
    if (s->fault_out_bw > 0) atomic_fetch_add(&s->host_clock_ns, (int64_t)((double)len / s->fault_out_bw * 1e9));   /* (X177b) */
  } else if (shift(s, r, g, SIM_DUP, SIM_HOST)) {   /* (X177b) a write to a read copy (a read takes nothing): the copy is dropped */
    atomic_fetch_add(&s->dup_invalidations, 1);
    atomic_fetch_add(&s->host_clock_ns, (int64_t)(s->dup_inval * (double)((len + 4095) / 4096) * 1e9));
  }
  unsigned char *w = atomic_load(&r->where);
  return w && __atomic_load_n(&w[g], __ATOMIC_ACQUIRE) == SIM_LOST ? 2 : 1;   /* (X172d) a granule of a lost device: its values are gone */
}
/* (X172d) entry 15: every granule that lies on the device, brought home now by the calling thread (counted as moves home):
   what the layer does before memory goes to code that is not ours */
static void sim_home(pa_vec_device *d) {
  sim_dev *s = sim_of(d); size_t gran = (size_t)s->granule; int na = atomic_load(&s->narenas);
  for (int i = 0; i < na; i++) {
    sim_arena *r = &s->arenas[i];
    if (atomic_load(&r->alive) && atomic_load(&r->where)) home(s, r, 0, (r->bytes + gran - 1) / gran, 1);
  }
}
/* entry 14 */
static void sim_detach(pa_vec_device *d) {
  sim_dev *s = sim_of(d);
  if (s->started) {   /* (V7b, the review's F5) a thread that runs a body is not waited for: the process ends with it */
    pthread_mutex_lock(&s->mu); s->stop = 1; pthread_cond_signal(&s->cv);
    int running = s->body_running || pthread_equal(pthread_self(), s->thread);
    pthread_mutex_unlock(&s->mu);
    if (running) { pthread_detach(s->thread); s->started = 0; return; }   /* (its arenas stay mapped: it reads and writes them) */
    pthread_join(s->thread, NULL); s->started = 0;
  }
  int alive = 0, n = atomic_load(&s->narenas);
  for (int i = 0; i < n; i++) alive |= atomic_load(&s->arenas[i].alive);
  if (!alive) atomic_store(&s->used, 0);   /* (an arena still mapped keeps its slot: the fault handler may yet look) */
}
static void sim_report(pa_vec_device *d, void (*say)(const char *line)) {
  sim_dev *s = sim_of(d); char b[400];
  /* (X195) what was queued has run before anything is counted: the layer reads the word pa_vec_away behind this report,
     and a move home still queued (the moves home of a computation cut into pieces are not waited for) would land between
     the two reads and make them two moments.  Only the sim waits, and only here (the verbose report alone calls a
     backend's report); a launch that does not end (sim.late) is not waited for: its thread runs nothing until the detach.
     The thread keeps the lock from the end of one job to the start of the next and broadcasts at every job's end, so the
     report finds it idle, running a job, held by a launch that does not end, or idle with such a launch at the head of the
     queue (behind which nothing runs either): it waits in the second state only */
  int running = 0;
  if (s->started) {   /* (V7b, the review's F1, F5) never behind a body it runs, nor from its own thread */
    pthread_mutex_lock(&s->mu);
    if (!pthread_equal(pthread_self(), s->thread))
      while (!s->late_held && !s->body_running && (s->busy || s->home_head || (s->head && s->head->kind != 5))) pthread_cond_wait(&s->idle, &s->mu);
    running = s->body_running;
    pthread_mutex_unlock(&s->mu);
  }
  if (running) say("pa68 vec:   sim: a launch of a body was still running at the report (what is queued behind it is not counted)");
  snprintf(b, sizeof b, "pa68 vec:   sim: shared arenas mapped %ld, given back %ld, %lld bytes mapped; fills %ld (%ld granules home for them), discards %ld",
           atomic_load(&s->maps), atomic_load(&s->unmaps), (long long)s->mapped, atomic_load(&s->fills), atomic_load(&s->fill_home), atomic_load(&s->discards)); say(b);
  long away = 0; int n = atomic_load(&s->narenas);   /* the granules that lie on the device now (the end of the run) */
  for (int i = 0; i < n; i++) {
    sim_arena *r = &s->arenas[i]; unsigned char *w = atomic_load(&r->where);
    if (!atomic_load(&r->alive) || !w) continue;
    size_t ng = (r->bytes + (size_t)s->granule - 1) / (size_t)s->granule;
    for (size_t g = 0; g < ng; g++) away += away_state(w[g]);
  }
  snprintf(b, sizeof b, "pa68 vec:   sim: moves to the device %ld (%lld bytes), home %ld, host faults %ld (%lld bytes home); granules on the device %ld; buffers %ld, copies %ld",
           atomic_load(&s->moves_in), (long long)atomic_load(&s->bytes_in), atomic_load(&s->moves_out), atomic_load(&s->faults),
           (long long)atomic_load(&s->bytes_out), away, atomic_load(&s->allocs), atomic_load(&s->copies)); say(b);
  snprintf(b, sizeof b, "pa68 vec:   sim: launches %ld (%ld with an element it would not give), modelled time %.6g s%s",
           atomic_load(&s->launches), atomic_load(&s->declined_launches), s->clock, atomic_load(&s->lost) ? "; lost" : ""); say(b);
  if (s->body_text) {   /* (V7c) the bodies' texts: how many the C compiler took and refused, and the first refusal */
    char why[240]; pthread_mutex_lock(&s->mu); snprintf(why, sizeof why, "%s", s->text_why); pthread_mutex_unlock(&s->mu);
    snprintf(b, sizeof b, "pa68 vec:   sim: bodies' texts compiled %ld, refused %ld%s%s, refused for want of memory %ld", atomic_load(&s->texts_built),
             atomic_load(&s->texts_refused), why[0] ? ": " : "", why, atomic_load(&s->texts_nomem));
    say(b);
  }
  if (s->kinds & PA_VEC_M0) {   /* (the review of X177d, G2) what the layer left allocated (a launch kept for a device that has not ended it: its buffers) */
    pthread_mutex_lock(&s->mu); long long used = (long long)s->dev_used; pthread_mutex_unlock(&s->mu);
    snprintf(b, sizeof b, "pa68 vec:   sim: memory of its own in use at the report: %lld bytes", used); say(b);
  }
  snprintf(b, sizeof b, "pa68 vec:   sim: prefetches %ld in, %ld home; launches' faults %ld; its own evictions %ld (%lld bytes); read copies %ld, dropped by host writes %ld; "
           "mapped reads %lld bytes; engines %.6g s moving, %.6g s computing; the host's faults %.6g s",
           atomic_load(&s->prefetches_in), atomic_load(&s->prefetches_out), atomic_load(&s->launch_faults), atomic_load(&s->thrash_moves), (long long)atomic_load(&s->thrash_bytes),
           atomic_load(&s->dup_copies), atomic_load(&s->dup_invalidations), (long long)atomic_load(&s->mapped_bytes), s->clock_move, s->clock_compute,
           (double)atomic_load(&s->host_clock_ns) * 1e-9); say(b);
}
/* (X177b) entry 18: where each granule of [p, p + n) lies, exact */
static void sim_say(const char *fmt, ...);
static int sim_where(pa_vec_device *d, const void *p, size_t n, unsigned char *map) {
  sim_dev *s = sim_of(d), *o; sim_arena *r = arena_at(p, &o);
  if (r && o == s && s->where_off) { sim_say("where refused base=%#lx", (unsigned long)(uintptr_t)p); return PA_VEC_REFUSED; }   /* (sim.where = no) */
  if (!r || o != s) return PA_VEC_REFUSED;
  unsigned char *w = atomic_load(&r->where); if (!w) return PA_VEC_REFUSED;
  size_t gran = (size_t)s->granule, off = (size_t)((const unsigned char *)p - r->prog), k = 0;
  char text[300];   /* (the review of X177b+c, F9) the answer in the log, as the sim's own line: the checker's input */
  for (size_t g = off / gran; g < (off + n + gran - 1) / gran && g * gran < r->bytes; g++, k++) {
    unsigned char st = __atomic_load_n(&w[g], __ATOMIC_ACQUIRE);
    map[k] = away_state(st) || st == SIM_LOST;   /* (a granule a lost device took lies there: what the belief of a loss asks) */
    if (k < sizeof text - 2) text[k] = (char)('0' + map[k]);
  }
  text[k < sizeof text - 1 ? k : sizeof text - 1] = 0;
  sim_say("where base=%#lx granules=%zu map=%s", (unsigned long)(uintptr_t)p, k, text);
  return PA_VEC_OK;
}
/* (X177b) entry 19: advice on the granules of [p, p + n), set or (PA_VEC_ADV_UNSET) withdrawn; taken at the next move */
static int sim_advise(pa_vec_device *d, void *p, size_t n, int advice) {
  sim_dev *s = sim_of(d), *o; sim_arena *r = arena_at(p, &o);
  if (!r || o != s) return PA_VEC_REFUSED;
  size_t gran = (size_t)s->granule, off = (size_t)((unsigned char *)p - r->prog);
  unsigned char bits = (unsigned char)(advice & 0xff);
  size_t g0 = off / gran, g = g0;
  for (; g < (off + n + gran - 1) / gran && g * gran < r->bytes; g++) {
    r->advice[g] = (advice & PA_VEC_ADV_UNSET) ? (unsigned char)(r->advice[g] & ~bits) : (unsigned char)(r->advice[g] | bits);
    if ((advice & PA_VEC_ADV_UNSET) && (bits & PA_VEC_ADV_READ_MOSTLY)) shift(s, r, g, SIM_DUP, SIM_HOST);   /* (F2) the read copies collapse: the host keeps its own */
  }
  /* (the second review of X177b+c, N2) the advice in the log, as the sim's own line: the checker judges by it that a read copy
     is believed only where the advice is in force */
  sim_say("advise base=%#lx granules=%zu bits=%u unset=%d", (unsigned long)(uintptr_t)(r->prog + g0 * gran), g - g0, (unsigned)bits, (advice & PA_VEC_ADV_UNSET) != 0);
  return PA_VEC_OK;
}
/* entry 2 (pa68devices only, in a child of the program): what the device does, found by trying it.  `found` gets the
   facts with the state verified; a capability that does not behave as announced is recorded as it behaves */
static int sim_verify(pa_vec_device *d, pa_vec_record *found, double limit) {
  sim_dev *s = sim_of(d); (void)limit;
  memset(found, 0, sizeof *found);
  const char *how = pa_vec_get_text(&s->truth, "sim.verify", "ok");
  if (strcmp(how, "hang") == 0) for (;;) pause();   /* the runtime ends the child at its limit */
  if (strcmp(how, "fail") == 0) { pa_vec_set(found, pa_vec_key_index("state.verification"), "failed: the device gave wrong results", PA_VF_VERIFIED); return PA_VEC_BROKEN; }
  int kinds = 0;
  s->map_fail = s->alloc_fail = s->copy_fail = 0; s->wrong = 0;   /* (a child of its own: the faults a record injects are the program's calls, not the probe's) */
  /* M0: a buffer of its own, a copy there and back */
  unsigned char host[4096], back[4096]; for (int i = 0; i < 4096; i++) host[i] = (unsigned char)(i * 13 + 1);
  void *buf = sim_dev_alloc(d, sizeof host);
  if (buf) {
    memset(back, 0, sizeof back);
    if (sim_copy(d, buf, host, sizeof host, 1) == PA_VEC_OK && sim_copy(d, back, buf, sizeof back, 0) == PA_VEC_OK) { sim_wait(d, limit, NULL); if (memcmp(host, back, sizeof host) == 0) kinds |= PA_VEC_M0; }
    sim_dev_free(d, buf);
  }
  /* M2: an arena shared, written by the host, moved to the device and read back; whether fresh memory is zero */
  size_t bytes = (size_t)1 << 18;
  unsigned char *a = sim_shared_map(d, bytes);
  if (a) {
    sim_arena *r = arena_at(a, NULL);
    int zero = 1; for (size_t i = 0; i < bytes; i += 997) if (r->dev[i] != 0) { zero = 0; break; }   /* through the device's view: no move */
    pa_vec_set(found, pa_vec_key_index("shared.zero"), zero ? "yes" : "no", PA_VF_VERIFIED);
    sim_prefetch(d, a, bytes, 0); sim_wait(d, limit, NULL);   /* home, wherever it lay */
    for (size_t i = 0; i < bytes; i++) a[i] = (unsigned char)(i * 7);
    sim_prefetch(d, a, bytes, 1); sim_wait(d, limit, NULL);
    int same = 1; for (size_t i = 0; i < bytes; i += 1009) if (r->dev[i] != (unsigned char)(i * 7)) { same = 0; break; }
    sim_prefetch(d, a, bytes, 0); sim_wait(d, limit, NULL);
    if (same) kinds |= PA_VEC_M2;
    sim_shared_unmap(d, a, bytes);
    atomic_store(&s->maps, 0); atomic_store(&s->unmaps, 0); atomic_store(&s->moves_in, 0); atomic_store(&s->moves_out, 0);
    atomic_store(&s->bytes_in, 0); atomic_store(&s->bytes_out, 0);
  }
  char k[16] = ""; if (kinds & PA_VEC_M0) strcat(k, "M0"); if (kinds & PA_VEC_M2) strcat(k, k[0] ? ",M2" : "M2");
  pa_vec_set(found, pa_vec_key_index("memory.kinds"), k, PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("memory.unified"), s->unified ? "yes" : "no", PA_VF_VERIFIED);
  /* (X172d) the formats, found by computing on the device as a launch does, over memory of the host: whether a sum keeps
     binary64's bits, whether a product below the normal range of its format keeps its value, whether a quotient is the
     correctly rounded one (3 / 5 in binary64 and 3 / 7 in binary32 differ from a product by the reciprocal) */
  s->busy_s = 0; s->sleeps = 0;
  double one[1] = { 1.0 }, tiny[1] = { 0x1p-30 }, got[1];
  pa_vec_launch l = { .skeleton = PA_VEC_MAP2, .kind = PA_VEC_REAL, .op = 1, .checks = 0, .a = one, .b = tiny, .r = got, .from = 0, .to = 1 };
  run_launch(s, &l); int native = got[0] == 1.0 + 0x1p-30;
  double least[1] = { native ? 0x1p-1022 : 0x1p-126 };
  l.skeleton = PA_VEC_MAP_SCALAR; l.op = 8; l.a = least; l.b = NULL; l.s = 0.5; run_launch(s, &l);
  int denormals = got[0] != 0.0;
  double three[1] = { 3.0 };
  l.op = 9; l.a = three; l.s = native ? 5.0 : 7.0; run_launch(s, &l);
  int correct = got[0] == (native ? 3.0 / 5.0 : (double)(float)(3.0 / 7.0));
  double two[1] = { 2.0 }; float two32[2] = { 2.0f, 2.0f };   /* (its roots, as the texts of bodies compute them) */
  l.skeleton = PA_VEC_MAP_SCALAR; l.kind = PA_VEC_VERIFY32; l.b = NULL; l.op = 5; l.a = two; run_launch(s, &l); int root64 = got[0] == sqrt(2.0);
  float root[2]; l.op = 4; l.a = two32; l.r = root; run_launch(s, &l); int root32 = root[0] == pa_vec_root32(2.0f);
  double near[1] = { 0x1.0000019p0 }; l.op = 6; l.a = near; run_launch(s, &l); int nearest = root[0] == 0x1.000002p0f;
  float x3[1] = { 0x1.000002p0f }, y3[1] = { 0x1.000004p0f };   /* (rounded once 0x1.000006p1, twice 0x1.000004p1) */
  l.op = 3; l.skeleton = PA_VEC_MAP2; l.a = x3; l.b = y3; run_launch(s, &l); int twice = root[0] == 0x1.000004p1f;
  pa_vec_set(found, pa_vec_key_index("binary32.contract"), twice ? "no" : "yes", PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("binary32.round"), nearest ? "nearest" : "other", PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("binary64.sqrt"), root64 ? "correct" : "approximate", PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("binary32.sqrt"), root32 ? "correct" : "approximate", PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("binary64"), native ? "native" : "none", PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("binary32.denormals"), denormals ? "yes" : "no", PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("binary32.div"), correct ? "correct" : "approximate", PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("state.verification"), "passed", PA_VF_VERIFIED);
  return PA_VEC_OK;
}

static long sim_steps(pa_vec_device *d, int homes) {
  sim_dev *s = sim_of(d); pthread_mutex_lock(&s->mu); const long n = homes ? s->home_ran : s->passed + s->home_ran; pthread_mutex_unlock(&s->mu); return n;
}
/* (V11) optional entry `look`: what lies there now, by the device's view, which is there wherever the granules lie; nothing moves and nobody waits */
static int sim_look(pa_vec_device *d, void *dst, const void *src, size_t n) {
  sim_dev *s = sim_of(d), *o; sim_arena *r = arena_at(src, &o);
  if (atomic_load(&s->lost) || atomic_load(&s->lose_asked)) return PA_VEC_LOST;
  if (!r || o != s) return PA_VEC_REFUSED;
  if (atomic_fetch_add(&s->looks, 1) + 1 == s->lost_at_look) { ask_lose(s); return PA_VEC_LOST; }   /* (sim.lost_at_look) */
  memcpy(dst, r->dev + ((const unsigned char *)src - r->prog), n);
  return atomic_load(&s->lost) ? PA_VEC_LOST : PA_VEC_OK;
}
const pa_vec_backend pa_vec_sim_backend = {
  "sim", sim_attach, sim_verify, sim_shared_map, sim_shared_unmap, sim_fill, sim_discard, sim_dev_alloc, sim_dev_free,
  sim_copy, sim_prefetch, sim_wait, sim_fault, sim_detach, sim_report, sim_home, sim_launch, sim_resident, sim_lost,
  .where = sim_where, .advise = sim_advise, .copy_at = sim_copy_at, .body_prepare = sim_body_prepare, .move_home = sim_move_home, .moved = sim_moved,
  .renew = sim_renew, .look = sim_look, .steps = sim_steps,
};
