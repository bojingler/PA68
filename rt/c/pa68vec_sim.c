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
   (pa68par.c), which compiled code asks before it calls a C function. */
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <stddef.h>
#include <unistd.h>
#include "pa68vec.h"

#define SIM_ALIGN ((size_t)1 << 18)   /* the collector's granule: an arena lies at a multiple of it */
#define SIM_ARENAS 256
#define SIM_DEVICES 32
#define SIM_HOST 0
#define SIM_ON_DEVICE 1
#define SIM_MOVING 2      /* (X172d) its protection is being changed: wait */
/* (X172d) the granules of shared memory that lie on a device now: the runtime's word (pa68par.c), which every program has;
   pa68devices and the sim's own test link no runtime and take this one */
__attribute__((weak)) _Atomic int32_t pa_vec_away = 0;

typedef struct { unsigned char *prog, *dev; size_t bytes; int fd; _Atomic int alive; _Atomic(unsigned char *) where; } sim_arena;
typedef struct sim_job { int kind; void *dst; const void *src; size_t n; struct sim_job *next; } sim_job;   /* kind 1 copy, 2 prefetch in, 3 prefetch out */
typedef struct {
  pa_vec_device *rec;           /* (the first word: the layer moves records and says so here) */
  _Atomic int used;             /* 0 free, 2 being made, 1 in use: a slot is free again behind a detach with no arena left */
  pa_vec_record truth;          /* how the device behaves: its record file without the lies */
  int kinds, unified, zero, resident;
  int64_t granule, total;
  long map_fail, alloc_fail, copy_fail;
  int64_t shared_limit, mapped, dev_used;
  _Atomic long maps, map_calls, unmaps, fills, discards, allocs, alloc_calls, copies, copy_calls, moves_in, moves_out, faults;
  _Atomic int64_t bytes_in, bytes_out;
  sim_arena arenas[SIM_ARENAS]; _Atomic int narenas;
  pthread_t thread; int started; pthread_mutex_t mu; pthread_cond_t cv, idle; sim_job *head, *tail; int busy, stop;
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
    pa_vec_set(&d->rec, pa_vec_key_index("backend.version"), "sim 1", PA_VF_ASKED);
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
    (*found)++;
    atomic_store(&s->used, 1);
    if (strcmp(pa_vec_get_text(t, "sim.attach", "ok"), "fail") == 0) { d->set_aside = 1; snprintf(d->why, sizeof d->why, "the attach failed (its record's sim.attach)"); continue; }
    pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setstacksize(&a, (size_t)256 << 10);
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
  unsigned char *where = calloc(ng, 1);
  if (prog == MAP_FAILED || dev == MAP_FAILED || where == NULL) {
    if (prog != MAP_FAILED) munmap(prog, bytes);
    if (dev != MAP_FAILED) munmap(dev, bytes);
    free(where); close(fd);
    pthread_mutex_unlock(&s->mu); return NULL;
  }
  if (!s->zero) memset(dev, 0x5c, bytes);   /* fresh shared memory that is not zero (shared.zero = no, sim.zero = no) */
  if (s->resident) { memset(where, SIM_ON_DEVICE, ng); atomic_fetch_add(&pa_vec_away, (int32_t)ng); mprotect(prog, bytes, PROT_NONE); }   /* sim.resident = device: it lies on the device */
  sim_arena *ar = &s->arenas[i]; ar->prog = prog; ar->dev = dev; ar->bytes = bytes; ar->fd = fd; atomic_store(&ar->where, where); atomic_store(&ar->alive, 1);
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
      for (size_t g = 0; g < ng && w; g++) away += w[g] == SIM_ON_DEVICE;   /* (the collector gives back an arena nothing is in: no granule moves) */
      atomic_fetch_sub(&pa_vec_away, away);
      munmap(r->prog, bytes); munmap(r->dev, bytes); close(r->fd);
      free(w);
      s->mapped -= (int64_t)bytes; atomic_fetch_add(&s->unmaps, 1);
      pthread_mutex_unlock(&s->mu); return PA_VEC_OK;
    }
  }
  pthread_mutex_unlock(&s->mu);
  return PA_VEC_REFUSED;
}
/* entry 5: written through the device's view, which moves no page */
static void sim_fill(pa_vec_device *d, void *p, int byte, size_t n) {
  sim_dev *s; sim_arena *r = arena_at(p, &s);
  if (!r || s->rec != d) return;
  memset(r->dev + ((unsigned char *)p - r->prog), byte, n); atomic_fetch_add(&s->fills, 1);
}
/* (X172d) the granule g of an arena from the state `from` to `to` (the host or the device), its pages protected or opened
   between: 1 where it was in `from` and is moved now, 0 where it was in another state (a granule being moved is waited
   for).  No lock and no allocation: the fault handler calls it */
static int shift(sim_arena *r, size_t gran, size_t g, unsigned char from, unsigned char to) {
  unsigned char *w = atomic_load(&r->where); if (!w) return 0;
  for (;;) {
    unsigned char e = from;
    if (__atomic_compare_exchange_n(&w[g], &e, SIM_MOVING, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) break;
    if (e != SIM_MOVING) return 0;
    __builtin_ia32_pause();
  }
  size_t off = g * gran, len = off + gran > r->bytes ? r->bytes - off : gran;
  if (to == SIM_ON_DEVICE) atomic_fetch_add(&pa_vec_away, 1);   /* (counted before the pages are protected: a word that says 0 never hides one) */
  mprotect(r->prog + off, len, to == SIM_HOST ? PROT_READ | PROT_WRITE : PROT_NONE);
  __atomic_store_n(&w[g], to, __ATOMIC_RELEASE);
  if (from == SIM_ON_DEVICE) atomic_fetch_sub(&pa_vec_away, 1);
  return 1;
}
/* the granules from g0 to g1 (exclusive) of an arena: brought home (the program's view open again), counted or not */
static void home(sim_dev *s, sim_arena *r, size_t g0, size_t g1, int counted) {
  size_t gran = (size_t)s->granule;
  for (size_t g = g0; g < g1; g++)
    if (shift(r, gran, g, SIM_ON_DEVICE, SIM_HOST) && counted) {
      size_t off = g * gran, len = off + gran > r->bytes ? r->bytes - off : gran;
      atomic_fetch_add(&s->moves_out, 1); atomic_fetch_add(&s->bytes_out, (int64_t)len);
    }
}
/* entry 6: the contents of a freed block are not needed: the sim writes a pattern over them through the device's view (as
   a device may lose them: a layer that discarded a block still in use is seen by its values; review of X172c, F9), and
   the granules wholly inside it become the host's without a move */
static void sim_discard(pa_vec_device *d, void *p, size_t n) {
  sim_dev *s; sim_arena *r = arena_at(p, &s);
  if (!r || s->rec != d) return;
  size_t gran = (size_t)s->granule, off = (size_t)((unsigned char *)p - r->prog);
  if (off + n <= r->bytes) memset(r->dev + off, 0x5d, n);
  size_t g0 = (off + gran - 1) / gran, g1 = (off + n) / gran;
  if (g1 > g0) home(s, r, g0, g1, 0);
  atomic_fetch_add(&s->discards, 1);
}
/* entry 7, 8: memory of its own */
static void *sim_dev_alloc(pa_vec_device *d, size_t bytes) {
  sim_dev *s = sim_of(d); long call = atomic_fetch_add(&s->alloc_calls, 1) + 1;
  if (!(s->kinds & PA_VEC_M0) || (s->alloc_fail && call == s->alloc_fail)) return NULL;
  pthread_mutex_lock(&s->mu);
  if (s->dev_used + (int64_t)bytes + 16 > s->total) { pthread_mutex_unlock(&s->mu); return NULL; }
  size_t *b = malloc(bytes + 16); if (b) { b[0] = bytes; s->dev_used += (int64_t)bytes + 16; atomic_fetch_add(&s->allocs, 1); }
  pthread_mutex_unlock(&s->mu);
  return b ? (char *)b + 16 : NULL;
}
static void sim_dev_free(pa_vec_device *d, void *p) {
  if (!p) return;
  sim_dev *s = sim_of(d); size_t *b = (size_t *)((char *)p - 16);
  pthread_mutex_lock(&s->mu); s->dev_used -= (int64_t)b[0] + 16; pthread_mutex_unlock(&s->mu);
  free(b);
}
/* the device's queue */
static int enqueue(sim_dev *s, int kind, void *dst, const void *src, size_t n) {
  sim_job *j = malloc(sizeof *j); if (!j) return PA_VEC_REFUSED;
  j->kind = kind; j->dst = dst; j->src = src; j->n = n; j->next = NULL;
  pthread_mutex_lock(&s->mu);
  if (s->tail) s->tail->next = j; else s->head = j;
  s->tail = j; pthread_cond_signal(&s->cv);
  pthread_mutex_unlock(&s->mu);
  return PA_VEC_OK;
}
static void run_job(sim_dev *s, sim_job *j) {
  if (j->kind == 1) { memcpy(j->dst, j->src, j->n); atomic_fetch_add(&s->copies, 1); return; }
  sim_dev *o; sim_arena *r = arena_at(j->dst, &o);
  if (!r || o != s) return;
  size_t gran = (size_t)s->granule, off = (size_t)((unsigned char *)j->dst - r->prog);
  size_t g0 = off / gran, g1 = (off + j->n + gran - 1) / gran;
  if (j->kind == 3) { home(s, r, g0, g1, 1); return; }
  for (size_t g = g0; g < g1; g++)
    if (shift(r, gran, g, SIM_HOST, SIM_ON_DEVICE)) {
      size_t goff = g * gran, len = goff + gran > r->bytes ? r->bytes - goff : gran;
      atomic_fetch_add(&s->moves_in, 1); atomic_fetch_add(&s->bytes_in, (int64_t)len);
    }
}
static void *sim_thread(void *arg) {
  sim_dev *s = arg;
  pthread_mutex_lock(&s->mu);
  for (;;) {
    while (!s->head && !s->stop) pthread_cond_wait(&s->cv, &s->mu);
    if (!s->head && s->stop) break;
    sim_job *j = s->head; s->head = j->next; if (!s->head) s->tail = NULL; s->busy = 1;
    pthread_mutex_unlock(&s->mu);
    run_job(s, j); free(j);
    pthread_mutex_lock(&s->mu); s->busy = 0;
    if (!s->head) pthread_cond_broadcast(&s->idle);
  }
  pthread_mutex_unlock(&s->mu);
  return NULL;
}
/* entry 9: a copy between the host and the device's own memory, queued */
static int sim_copy(pa_vec_device *d, void *dst, const void *src, size_t n, int to_device) {
  sim_dev *s = sim_of(d); long call = atomic_fetch_add(&s->copy_calls, 1) + 1; (void)to_device;
  if (s->copy_fail && call == s->copy_fail) return PA_VEC_BROKEN;
  return enqueue(s, 1, dst, src, n);
}
/* entry 10: a move of shared memory to the device or home, queued */
static int sim_prefetch(pa_vec_device *d, void *p, size_t n, int to_device) { return enqueue(sim_of(d), to_device ? 2 : 3, p, NULL, n); }
/* entry 12: what was queued has run */
static int sim_wait(pa_vec_device *d, double limit) {
  sim_dev *s = sim_of(d); (void)limit;
  pthread_mutex_lock(&s->mu);
  while (s->head || s->busy) pthread_cond_wait(&s->idle, &s->mu);
  pthread_mutex_unlock(&s->mu);
  return PA_VEC_OK;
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
  if (shift(r, gran, g, SIM_ON_DEVICE, SIM_HOST)) { atomic_fetch_add(&s->faults, 1); atomic_fetch_add(&s->bytes_out, (int64_t)len); }
  return 1;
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
  if (s->started) { pthread_mutex_lock(&s->mu); s->stop = 1; pthread_cond_signal(&s->cv); pthread_mutex_unlock(&s->mu); pthread_join(s->thread, NULL); s->started = 0; }
  int alive = 0, n = atomic_load(&s->narenas);
  for (int i = 0; i < n; i++) alive |= atomic_load(&s->arenas[i].alive);
  if (!alive) atomic_store(&s->used, 0);   /* (an arena still mapped keeps its slot: the fault handler may yet look) */
}
static void sim_report(pa_vec_device *d, void (*say)(const char *line)) {
  sim_dev *s = sim_of(d); char b[400];
  snprintf(b, sizeof b, "pa68 vec:   sim: shared arenas mapped %ld, given back %ld, %lld bytes mapped; fills %ld, discards %ld",
           atomic_load(&s->maps), atomic_load(&s->unmaps), (long long)s->mapped, atomic_load(&s->fills), atomic_load(&s->discards)); say(b);
  long away = 0; int n = atomic_load(&s->narenas);   /* the granules that lie on the device now (the end of the run) */
  for (int i = 0; i < n; i++) {
    sim_arena *r = &s->arenas[i]; unsigned char *w = atomic_load(&r->where);
    if (!atomic_load(&r->alive) || !w) continue;
    size_t ng = (r->bytes + (size_t)s->granule - 1) / (size_t)s->granule;
    for (size_t g = 0; g < ng; g++) away += w[g] == SIM_ON_DEVICE;
  }
  snprintf(b, sizeof b, "pa68 vec:   sim: moves to the device %ld (%lld bytes), home %ld, host faults %ld (%lld bytes home); granules on the device %ld; buffers %ld, copies %ld",
           atomic_load(&s->moves_in), (long long)atomic_load(&s->bytes_in), atomic_load(&s->moves_out), atomic_load(&s->faults),
           (long long)atomic_load(&s->bytes_out), away, atomic_load(&s->allocs), atomic_load(&s->copies)); say(b);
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
  s->map_fail = s->alloc_fail = s->copy_fail = 0;   /* (a child of its own: the faults a record injects are the program's calls, not the probe's) */
  /* M0: a buffer of its own, a copy there and back */
  unsigned char host[4096], back[4096]; for (int i = 0; i < 4096; i++) host[i] = (unsigned char)(i * 13 + 1);
  void *buf = sim_dev_alloc(d, sizeof host);
  if (buf) {
    memset(back, 0, sizeof back);
    if (sim_copy(d, buf, host, sizeof host, 1) == PA_VEC_OK && sim_copy(d, back, buf, sizeof back, 0) == PA_VEC_OK) { sim_wait(d, limit); if (memcmp(host, back, sizeof host) == 0) kinds |= PA_VEC_M0; }
    sim_dev_free(d, buf);
  }
  /* M2: an arena shared, written by the host, moved to the device and read back; whether fresh memory is zero */
  size_t bytes = (size_t)1 << 18;
  unsigned char *a = sim_shared_map(d, bytes);
  if (a) {
    sim_arena *r = arena_at(a, NULL);
    int zero = 1; for (size_t i = 0; i < bytes; i += 997) if (r->dev[i] != 0) { zero = 0; break; }   /* through the device's view: no move */
    pa_vec_set(found, pa_vec_key_index("shared.zero"), zero ? "yes" : "no", PA_VF_VERIFIED);
    sim_prefetch(d, a, bytes, 0); sim_wait(d, limit);   /* home, wherever it lay */
    for (size_t i = 0; i < bytes; i++) a[i] = (unsigned char)(i * 7);
    sim_prefetch(d, a, bytes, 1); sim_wait(d, limit);
    int same = 1; for (size_t i = 0; i < bytes; i += 1009) if (r->dev[i] != (unsigned char)(i * 7)) { same = 0; break; }
    sim_prefetch(d, a, bytes, 0); sim_wait(d, limit);
    if (same) kinds |= PA_VEC_M2;
    sim_shared_unmap(d, a, bytes);
    atomic_store(&s->maps, 0); atomic_store(&s->unmaps, 0); atomic_store(&s->moves_in, 0); atomic_store(&s->moves_out, 0);
    atomic_store(&s->bytes_in, 0); atomic_store(&s->bytes_out, 0);
  }
  char k[16] = ""; if (kinds & PA_VEC_M0) strcat(k, "M0"); if (kinds & PA_VEC_M2) strcat(k, k[0] ? ",M2" : "M2");
  pa_vec_set(found, pa_vec_key_index("memory.kinds"), k, PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("memory.unified"), s->unified ? "yes" : "no", PA_VF_VERIFIED);
  pa_vec_set(found, pa_vec_key_index("state.verification"), "passed", PA_VF_VERIFIED);
  return PA_VEC_OK;
}

const pa_vec_backend pa_vec_sim_backend = {
  "sim", sim_attach, sim_verify, sim_shared_map, sim_shared_unmap, sim_fill, sim_discard, sim_dev_alloc, sim_dev_free,
  sim_copy, sim_prefetch, sim_wait, sim_fault, sim_detach, sim_report, sim_home,
};
