/* pa68vec_sched.c - the scheduler of shared memory for one device (X177c; plan/x177_design.md 4; concept 4.8, D89, D90).

   What lies where in a device's shared memory is a matter of time only: managed memory is coherent, and a move changes no
   value.  So the scheduler decides by cost alone, from the facts of the device (read once, at the adoption), the table of
   sites the compiler wrote (format 2: what each site's storage is used for, X177a) and what it has seen in the run, and
   keeps a belief of where every granule lies (refreshed where the backend can tell, `where`).  It has no thread: the layer
   (pa68vec.c) calls it at every allocation of a vector generator, before and behind every computation it gives a device,
   where a computation goes to the host, at the end of every collection, and when a device is lost.  One lock over its
   tables, never held across a wait, a park, a poll, a collection or a call of compiled code; the fault handler never
   takes it.  Under PA68_VEC_TUNE=plan=driver the layer calls none of it.

   Placement (4.3): a block of a vector generator goes to the shared domain of the device that takes VEC storage, or to
   domain 1 (VEC storage on the host: the scheduler's "heap", decision 2 of the design), by the first rule that applies:
   fewer bytes than min_shared: the host; a site whose table (format 2, not PA68_VEC_SITES=off) has no escape and no offer
   among its consumers: the host (only host code uses it); an offer among them: shared, unless even a computation on the
   whole block lying there would not pay (offload=model with the host's rates): the host; a table without that knowledge
   (format 1, an escape, off): the site's history (a block offered: shared; a block freed unoffered and none offered: the
   host, and a block of the site on the host that is offered later sends its next blocks to shared memory again:
   decision 3; not under offload=never, where nothing is offered); else D89's default, shared.

   The tables (the review of X177b+c, F5, F8, F10, F11): units in a treap by their base (nodes that never move: finding the
   unit that holds an address, making and dropping one cost the logarithm of their number); per granule of an arena the
   belief (0 home, 1 the device, 2 a read copy), the pins of computations in flight, the live units that lie on it, the
   number of the last move queued on it, the read-mostly advice in force on it and the live units that ask for it; per
   device the granules believed on it and the granules pinned, the moves queued and settled, the eviction candidates in
   eight lists (a unit's site repeats or not, a value or a name, never used or used: least recently used first, no
   sorting), and the granules on it that no unit lies on (dead).  Every unit with a granule believed on the device is in
   a list or in a computation's working set: a move that takes a granule onto the device lists the units on it (the
   second review of X177b+c, N3).  Every unit lives until the collector frees its block but a sum's value, which the
   layer reads behind its computation and the program never holds (N1).  Everything grows by
   doubling in C memory, under the lock; nothing of it is the collector's.

   The plan (4.4), before a computation on a device: its working set W (the granules of its operands and its result).  The
   beliefs of W's units are refreshed (asked of `where` in chunks of 256 granules; a granule whose last queued move is not
   yet known to have run keeps its belief: a move another thread queued is not undone by an answer from before it ran).  W
   beyond the budget beside what other computations pin (the granules with pins, each once): the host does it.  The bytes
   of W not on the device beyond the room: dead granules go home first; then a collection, where the domain has taken
   since the last one at least what the plan still lacks (a collection gives back at most that); then units not in W and
   not pinned go home by a prefetch, candidate by candidate in the order of the lists, each asked of `where` before it is
   moved (what already went home makes room without a move); a granule a computation in flight pins never goes home, and
   a unit with read copies among them ends its advice first (its copies dropped, no move).  Then W's granules not on the
   device are prefetched to it (a read copy where the unit is advised so, the advice is in force on the granule and no
   range of W writes it), and W's granules are pinned.  Behind the computation (done): its pins go (advice nobody asks for
   any more is withdrawn from a granule at its last unpin), its units' last use is noted; the moves queued before its plan
   ended have run (settled); the granules it wrote are on the device alone; a result below `return` goes home (the layer
   reads it; a map's result is the program's row, and its unit stays, in no list, until its block is freed; a sum's value
   the program never holds, and its unit goes); a name's unit whose site the host writes or reads
   after a device use (the table, 2) or has taken home after one (the history) goes home by the return rule: the granules
   the host took in the last pass (or, where it took none, those returned the last time), the whole unit where those are
   more than half of it, nothing where nothing is known yet (the host's faults teach it; a unit of at most 16 granules goes
   home whole at its first return, a guess made once); a value read by the host and by
   the device gets read-mostly advice, which ends when its unit is freed or its copies are dropped.  Where the model
   sends the work to the host, the operands' granules that lie on a device come home first (a prefetch, not the host's
   faults).  A move that meets the lost device ends the work it belongs to: the plan (the host does the work), the rules
   behind a computation (the units after it get nothing: a result below `return` stays where it lies), the host's work and
   a division's host part (the units after it stay); the layer meets the loss behind it (X226).  A lost device (D89)
   whose backend cannot say what it held: the units with a granule believed on it alone (asked of `where` once more where
   the backend can tell) and still in use.  The belief holds a read copy (2) only where
   the read-mostly advice is in force on the granule (N2): what a loss takes is never believed to be the host's.

   PA68_VEC_VERBOSE=2 writes every event and decision with its inputs, a line each, to the standard error or to
   PA68_VEC_LOG; tests/tools/sched-check.py replays them by the rules above, with the sim's own lines (its answers to
   `where`, the advice it took, what a loss took), and fails where the log decides otherwise.  Under that log level a plan
   that finds no room after every candidate also asks `where` of the device's every granule (beyond-check: it changes
   nothing), so that the checker can hold the belief against the truth (invariant 3).  The line behind a computation (after)
   names the working set it was given, as the plan's lines do, and the checker holds the three to each other: a working set
   that changes under the scheduler is a defect of its caller, outside every rule (X226: a stop on a worker, before X198
   made it E-CAP-3, ran the program's end on the main thread's stack and wrote over an offer's working set there).
   PA68_VEC_SITES=scramble reads every field of a record through a fixed garbling (a test aid: the table is a hint). */
#define _GNU_SOURCE
#include <fcntl.h>
#include <math.h>
#include <poll.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "pa68vec.h"
extern int32_t pa68_gc_in_use(const void *p);

#define SCHED_DEVICES PA_SCHED_WAYS
#define WHERE_CHUNK 256          /* granules asked of `where` at a time */
#define RETURN_FIRST 16          /* a unit of at most this many granules goes home whole at its first return where nothing is known */
#define PROBE_CAP 8              /* (the review of X177d, C1) the return rule's probe interval doubles up to this many returns */
#define W_TEXT 3072              /* (X226) the text of the largest working set: PA_VECBODY_FIELDS captures and the result, 65
                                    ranges of at most 42 characters (it held 11 ranges in 300 before) */
#define LINE_TEXT 4080           /* (X226) a line of the log, its head and newline beside: a plan line with the largest working
                                    set fits, and a line is one write within a pipe's atomic size (4096) */
typedef struct sunit sunit;
typedef struct { int a; size_t g; } sdead;
typedef struct { long k; uint64_t seq; } sflight;
typedef struct {                    /* a device with a shared domain */
  pa_vec_device *d; const pa_vec_backend *be; int32_t domain; int index;
  int64_t budget, granule, min_shared, ret;
  double move_in_bw, move_out_bw, move_lat, launch_lat, mapped_bw;
  int tells;             /* (V9e) its backend has a `where`, and has not refused to answer */
  int renew; double renew_lat, renew_bw;   /* (V9e) shared.renew and its times: a result's granules may be taken to the device without their contents */
  double fresh_bw;       /* (V9e) shared.fresh_bw: a prefetch of pages nobody has touched (0 not known: as any prefetch) */
  double fault_out_bw;   /* (X177d) shared.fault_out_bw: what the host's faults on what the device holds cost */
  double dev_bw, dev_rate;          /* (rate.device_bw, rate.binary64: read once, for never_pays) */
  int64_t on_g;                     /* granules believed on it (read copies too) */
  int64_t pinned_g;                 /* granules a computation in flight pins */
  int64_t own_g;                    /* (V9a) memory of the device's own promised to launches in flight, in granules: the budget's too */
  int64_t held;                     /* (V9a) and the bytes of it that the driver has given, blocks kept for later launches among them (pa_sched_own) */
  uint64_t qseq, settled;           /* moves queued, numbered from 1; every move numbered below `settled` has run */
  uint64_t own_seen;                /* (V9a) the last move home of a computation's own (move_home) that was seen to end: those before it have too */
  sunit *lru_head[8], *lru_tail[8], *lru_tree[8];   /* eviction candidates: (repeats * 4) + (name * 2) + used; a treap each by last use */
  sdead *dead; size_t ndead, cdead; /* granules once believed on it with no unit on them (checked when taken) */
  sflight *flight; int nflight, cflight;   /* computations planned and not yet done */
} sdev;
typedef struct {
  uintptr_t base; size_t bytes, ng; int dev, alive, idx;
  uint8_t *belief, *deadmark, *adv, *sent; uint32_t *pins, *nunits, *advn; uint64_t *qseq;   /* (adv: read-mostly in force; advn: the units that ask for it;
                                    (V9a) sent: the last move went home, 1 in the launches' order, 2 as a computation's own; 0 to the device, or none) */
} sarena;
struct sunit {
  uintptr_t base; size_t bytes; const pa_vecsite *site;
  int dev, domain, kind, id, pins; uint64_t last;
  long seen_plan, seen_after, seen_returns, seen_home;   /* the computation that last took it in each pass (a unit two ranges of W hold: once) */
  uint8_t offered, on_device_once, host_touched, advice, lclass, in_lru, returned, probing;
  uint8_t unsure;                      /* (V9e) a result's block as it lies, on a device that does not tell where: until its first plan */
  uint8_t fresh;                       /* (V9e) a result in memory nobody has used, until its first plan or until the host writes it */
  uint16_t probe_every, since_probe;   /* (X177d) returns since the return rule's last probe, and the interval between probes */
  sunit *left, *right; uint32_t prio;        /* the treap */
  sunit *prev, *next, *ll, *lr;              /* its list of candidates, and that list's treap by last use */
  uint8_t *touched, *retset, *prevtook; size_t ntouched;   /* (X177d: prevtook, the granules the host took in the pass before) */   /* (F7, N4) the granules the host took home since the last return, and those the
                                                  return rule sent home the last time: a bit each from its first */
};
typedef struct {
  const pa_vecsite *site; int known, consumers, offers, writes, reads, escapes, repeats;   /* the record as read (known: format 2 or 3, not off) */
  long blocks, offered, freed_unoffered, host_offered, back_and_forth;
} ssite;

static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
/* the lock order: the collector's lock is taken before ours (it maps an arena under its lock and tells us: pa_sched_arena),
   so nothing that takes the collector's lock is asked while we hold ours.  The thread notes that it holds ours, and every
   such question looks first (asking_the_collector): a question put under our lock ends the program at once in every run
   that plans, where the deadlock it makes would come in one run of many (twotasks.a68 at 128 workers, once in three).
   (pa68_gc_in_use takes no lock: it is asked under ours) */
static __thread int holding_mu;
static void lock_mu(void) { pthread_mutex_lock(&mu); holding_mu = 1; }
static void unlock_mu(void) { holding_mu = 0; pthread_mutex_unlock(&mu); }
static void asking_the_collector(const char *what) {
  if (!holding_mu) return;
  fprintf(stderr, "pa68: the scheduler of shared memory asked the collector %s while it held its own lock (the lock order)\n", what);
  pa_sched_log_end("abort");   /* (X196) no line of the log half written behind the abort */
  abort();
}
static sdev devs[SCHED_DEVICES]; static int ndevs, placing = -1;
static sarena *arenas; static int narenas, carenas;
static sunit *root; static long nunits_all; static int next_unit = 1; static uint32_t rnd_state = 2463534242u;
static ssite **sites; static int csites, nsites;                /* open addressing by the record's address: names of records that
                                                                    never move, the table doubled at three quarters */
static uint64_t clock_uses; static long next_comp = 1;
static int sites_mode;                                           /* 0 the table, 1 off, 2 scrambled */
static int offload_mode; static double margin_v = 1.5; static int have_host_rates; static double host_bw, host_rate;
/* (X196) The log (PA68_VEC_VERBOSE=2: to PA68_VEC_LOG, or the standard error).  Every line is made whole in a buffer and
   written by one write(2) under log_lock, the innermost lock (a writer holds nothing else it waits for there: the
   scheduler's mu may be held around it, never taken inside).  The lock is an atomic word, not a mutex, so that an end may
   take it inside the fault handler.  A run's end must not stop a line half written: the system ends the process inside a
   write where it stands, at a page of the file, and the log is cut mid-line, which sched-check refuses (before X196, 1 run
   in 2100 under load where a device was lost while another task wrote).  So every end of the run that the layer or the
   runtime makes on purpose calls pa_sched_log_end: it takes the lock, waiting a second at most for the line in progress,
   writes the log's last line (log-end, with why the run ends and how many offers were in flight: sched-check accepts
   computations left unfinished behind it where some were) and marks the log ended; nothing is written behind the end (a
   later line is lost, never cut).  Where the line in progress does not end within the second (a pipe nobody reads, a full
   device) the end marks the log ended without its line and goes on: an end never waits for ever on the log.  The ends:
   - an exit of the runtime (pa68_sys_exit, the system layer's std::process::exit): the C library's exit runs the layer's
     end, at_end in pa68vec.c, which the layer's constructor registers before anything that logs, so that it runs behind
     every other handler; its last act ends the log, behind its own lines and those of the devices' threads it waits for;
   - the end by a lost device's values (die_lost in pa68vec.c, an immediate exit), also from the fault handler
     (stack_fault, pa_x_vec_fault): what pa_sched_log_end does there is atomic words, nanosleep, poll and write;
   - the collector's aborts at a fault of its own (rt/sys/src/gc.rs: a library's entry that calls it, a broken account),
     through pa68_sys_before_abort, and the scheduler's abort at a broken lock order (asking_the_collector).
   What does not end the log, and may cut its last line: the system layer's panics (built with panic=abort: an unwrap or
   an index of Rust's that fails), a signal's default action (a fault that is not the layer's, a kill), and the stage-0
   start's _exit before anything runs.  Whole lines are promised for PA68_VEC_LOG=FILE: on the standard error the lines of
   the log are whole against each other, but others write there too (the collector's verbose lines, written in pieces)
   and may come between them.  Where no log is written (logging 0) nothing of this is taken. */
static int log_fd = -1; static int logging;
static _Atomic int log_lock;    /* 0 free, 1 a line (or the end) is being written */
static _Atomic int log_ended;   /* an end of the run has come: nothing more is written */
long pa_vec_offers_in_flight(void) __attribute__((weak));   /* the layer's (pa68vec.c): the offers begun and not returned */
long pa_x_pool_running(void) __attribute__((weak));         /* (V8h) the pool's: the tasks that other threads run now */
static void log_take(void) {
  for (int k = 0; atomic_exchange_explicit(&log_lock, 1, memory_order_acquire); k++) {
    struct timespec t = { 0, k < 16 ? 2000 : 50000 }; nanosleep(&t, NULL);
  }
}
static void log_give(void) { atomic_store_explicit(&log_lock, 0, memory_order_release); }
/* one line, whole, under the log's lock: by one write (a line is shorter than a pipe's atomic size, and a file takes it
   whole unless the process ends inside the write, which the ends keep from happening) */
static void log_write(const char *b, size_t n) {
  log_take();
  if (!atomic_load(&log_ended)) { ssize_t w = write(log_fd, b, n); (void)w; }
  log_give();
}
static size_t put_text(char *b, size_t k, const char *s) { while (*s) b[k++] = *s++; return k; }   /* (no snprintf: a signal handler) */
static size_t put_long(char *b, size_t k, long v) {
  char d[24]; int n = 0; unsigned long u = v < 0 ? 0 : (unsigned long)v;
  do d[n++] = (char)('0' + u % 10); while ((u /= 10) > 0);
  while (n > 0) b[k++] = d[--n];
  return k;
}
void pa_sched_log_end(const char *why) {
  if (!logging) return;
  int got = 0;
  for (int k = 0; k < 1000; k++) {   /* a second at most for the line in progress */
    if (!atomic_exchange_explicit(&log_lock, 1, memory_order_acquire)) { got = 1; break; }
    struct timespec t = { 0, 1000000 }; nanosleep(&t, NULL);
  }
  if (atomic_exchange(&log_ended, 1)) { if (got) log_give(); return; }   /* (an end before this one: its line is there) */
  if (got) {
    char b[128]; size_t k = put_text(b, 0, "pa68 sched: log-end why="); k = put_text(b, k, why);
    k = put_text(b, k, " offers="); k = put_long(b, k, pa_vec_offers_in_flight ? pa_vec_offers_in_flight() : 0);
    const long tasks = pa_x_pool_running ? pa_x_pool_running() : 0; if (tasks > 0) { k = put_text(b, k, " running="); k = put_long(b, k, tasks); }   /* (a program may end while futures that nobody awaits run) */
    b[k++] = '\n';
    struct pollfd p = { log_fd, POLLOUT, 0 };   /* (where the log takes no line now, the end goes on without it) */
    if (poll(&p, 1, 0) == 1 && (p.revents & POLLOUT)) { ssize_t w = write(log_fd, b, k); (void)w; }
    log_give();
  }
}
static void log_end_abort(void) { pa_sched_log_end("abort"); }
void pa_sched_forked(void) { logging = 0; }   /* (X289: the log is the parent's) */
extern void pa68_sys_before_abort(void (*f)(void)) __attribute__((weak));   /* the system layer's (absent where a test links the scheduler alone) */
static unsigned char *map_buf; static size_t map_cap;           /* the answers of `where`, grown by doubling */
static long long n_steps, n_tree, n_lists, n_gran, n_dead; static long n_units_max;   /* (F8, F10, F11) the work, counted: the cost checks bound it */
static long n_listed, n_listed_max;                                            /* (N1) the units in the lists of candidates */

static __attribute__((noinline)) void say_line(const char *fmt, va_list ap) {   /* (X226: the line's buffer in the logging path alone) */
  char b[LINE_TEXT + 16]; memcpy(b, "pa68 sched: ", 12);
  int k = vsnprintf(b + 12, LINE_TEXT, fmt, ap);
  k = 12 + (k < 0 ? 0 : k > LINE_TEXT - 1 ? LINE_TEXT - 1 : k); b[k++] = '\n';
  log_write(b, (size_t)k);
}
static void say(const char *fmt, ...) {
  if (!logging) return;
  va_list ap; va_start(ap, fmt); say_line(fmt, ap); va_end(ap);
}
/* (X177f) the layer's lines (a division's model and its run) go to the same log, in order with the scheduler's */
void pa_sched_note(const char *fmt, ...) {
  if (!logging) return;
  lock_mu(); va_list ap; va_start(ap, fmt); say_line(fmt, ap); va_end(ap); unlock_mu();   /* (V9a: as long a line as the scheduler's: a loop's ranges) */
}
/* the sim's own lines (its answers to `where`, what a loss took) go to the same log, written by the sim */
static void sim_line(const char *line) { if (logging) log_write(line, strlen(line)); }

/* ---- sites: the record read once (format 2 or 3, not off; scrambled where asked), and the history ---- */
static int bodies_run;   /* (V7b) the placing device runs the bodies of DPAR FOR loops: an eligible body (format 3) counts as an offer */
void pa_sched_bodies(int runner) { bodies_run = runner; }   /* (V7c) what the placing device takes of a body: PA_VECBODY_ELIGIBLE (its host routine), PA_VECBODY_OPENCLC (its OpenCL C text), 0 none */
static uint64_t mix(uint64_t x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdull; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ull; x ^= x >> 33; return x; }
static void grow_sites(void) {
  int c = csites ? 2 * csites : 1024;
  ssite **t = calloc((size_t)c, sizeof *t);
  if (!t) return;
  for (int k = 0; k < csites; k++) {
    ssite *x = sites[k]; if (!x) continue;
    size_t h = (size_t)(mix((uint64_t)(uintptr_t)x->site) & (uint64_t)(c - 1));
    while (t[h]) h = (h + 1) & (size_t)(c - 1);
    t[h] = x;
  }
  free(sites); sites = t; csites = c;
}
/* the record of a site, made at its first block: every site has one (none only where C storage is refused) */
static ssite *site_of(const pa_vecsite *s) {
  if (!s) return NULL;
  if (4 * (nsites + 1) > 3 * csites) grow_sites();
  if (nsites >= csites) return NULL;   /* (no storage for a larger table, and this one is full) */
  size_t h = (size_t)(mix((uint64_t)(uintptr_t)s) & (uint64_t)(csites - 1));
  for (int probe = 0; probe < csites; probe++, h = (h + 1) & (size_t)(csites - 1)) {
    if (sites[h] && sites[h]->site == s) return sites[h];
    if (sites[h]) continue;
    ssite *x = calloc(1, sizeof *x);
    if (!x) return NULL;
    sites[h] = x; nsites++;
    x->site = s;
    x->known = sites_mode != 1 && s->format >= 2 && s->format <= PA_VECSITE_FORMAT;   /* (V7a: format 3 is 2 with the bodies' verdicts) */
    if (x->known) {
      x->consumers = s->consumers; x->writes = s->host_writes; x->reads = s->host_reads; x->escapes = s->escapes;
      for (int k = 0; k < s->consumers && s->consumer; k++) {
        const pa_vecuse *c = &s->consumer[k];
        if (c->kind == 1) x->offers++;
        else if (c->kind == 2 && bodies_run && s->format >= 3 && (c->what & PA_VECBODY_ELIGIBLE) && (c->what & bodies_run)) x->offers++;   /* (V7b, 5.3) a body a device may run; (V7c) with the text it takes */
        if (c->depth > c->shared || c->shared < 0) x->repeats = 1;   /* (a loop holds the consumer and not the generator: the same block again) */
      }
      if (sites_mode == 2) {   /* the scrambled table: every field another's, fixed by the site's number and position (the same in every
                                  run: an address would differ with the address space's layout) */
        uint64_t m = mix(((uint64_t)(uint32_t)s->site << 32) ^ (uint64_t)s->node ^ 0x5ca1ab1eu);
        x->offers = (int)(m & 3); x->escapes = (int)((m >> 2) & 63) * (int)((m >> 8) & 1); x->writes = (int)((m >> 9) % 4) - 1;
        x->reads = (int)((m >> 11) % 4) - 1; x->repeats = (int)((m >> 13) & 1); x->consumers = x->offers + (int)((m >> 14) & 1);
      }
    }
    return x;
  }
  return NULL;
}

/* ---- arenas and the granules ---- */
static sarena *arena_of(uintptr_t p) {
  for (int i = 0; i < narenas; i++) if (arenas[i].alive && p >= arenas[i].base && p < arenas[i].base + arenas[i].bytes) return &arenas[i];
  return NULL;
}
static size_t gran_of(int dev) { return (size_t)devs[dev].granule; }
/* the granules [g0, g1) of the arena that hold the bytes [p, p + n) */
static int granules(int dev, uintptr_t p, size_t n, sarena **a, size_t *g0, size_t *g1) {
  sarena *r = arena_of(p); if (!r || r->dev != dev || n == 0) return 0;
  size_t g = gran_of(dev), off = (size_t)(p - r->base);
  *a = r; *g0 = off / g; *g1 = (off + n + g - 1) / g; if (*g1 > r->ng) *g1 = r->ng;
  return *g1 > *g0;
}
static void push_dead(int dev, sarena *r, size_t g) {
  sdev *s = &devs[dev];
  if (r->deadmark[g]) return;   /* (once in the list) */
  if (s->ndead == s->cdead) { size_t c = s->cdead ? 2 * s->cdead : 64; sdead *x = realloc(s->dead, c * sizeof *x); if (!x) return; s->dead = x; s->cdead = c; }
  s->dead[s->ndead].a = r->idx; s->dead[s->ndead].g = g; s->ndead++; r->deadmark[g] = 1;
}
static void believe(int dev, sarena *r, size_t g, uint8_t to) {
  n_gran++;
  if (!r->belief[g] && to) devs[dev].on_g++;
  if (r->belief[g] && !to) devs[dev].on_g--;
  r->belief[g] = to;
  if (to && r->nunits[g] == 0) push_dead(dev, r, g);
}
static int64_t unit_on_device(const sunit *u) {   /* the granules of it believed on its device */
  sarena *r; size_t g0, g1; int64_t on = 0;
  if (u->dev < 0 || !granules(u->dev, u->base, u->bytes, &r, &g0, &g1)) return 0;
  for (size_t g = g0; g < g1; g++) on += r->belief[g] != 0;
  return on;
}
static const char *map_text(int dev, uintptr_t base, size_t bytes) {   /* the belief of the granules of [base, base + bytes), a digit each */
  static char t[300]; sarena *r; size_t g0, g1; t[0] = 0;
  if (granules(dev, base, bytes, &r, &g0, &g1)) {
    size_t k = 0;
    for (size_t g = g0; g < g1 && k < sizeof t - 4; g++) t[k++] = (char)('0' + r->belief[g]);
    if (g1 - g0 > k) { t[k++] = '+'; }
    t[k] = 0;
  }
  return t;
}
/* the answers of `where` for the granules [g0, g1) of an arena, in chunks; 0 where the backend cannot tell */
static int ask_where(int dev, sarena *r, size_t g0, size_t g1) {
  if (!devs[dev].be->where) return 0;
  size_t n = g1 - g0;
  if (n > map_cap) { size_t c = map_cap ? map_cap : 256; while (c < n) c *= 2; unsigned char *x = realloc(map_buf, c); if (!x) return 0; map_buf = x; map_cap = c; }
  for (size_t at = 0; at < n; at += WHERE_CHUNK) {
    size_t m = n - at < WHERE_CHUNK ? n - at : WHERE_CHUNK;
    if (devs[dev].be->where(devs[dev].d, (void *)(r->base + (g0 + at) * gran_of(dev)), m * gran_of(dev), map_buf + at) != PA_VEC_OK) { devs[dev].tells = 0; return 0; }
  }
  return 1;
}

/* ---- units: a treap by base ---- */
static uint32_t rnd(void) { rnd_state ^= rnd_state << 13; rnd_state ^= rnd_state >> 17; rnd_state ^= rnd_state << 5; return rnd_state; }
static sunit *rot_right(sunit *t) { sunit *l = t->left; t->left = l->right; l->right = t; return l; }
static sunit *rot_left(sunit *t) { sunit *r = t->right; t->right = r->left; r->left = t; return r; }
static sunit *t_insert(sunit *t, sunit *n) {
  n_tree++;
  if (!t) return n;
  if (n->base < t->base) { t->left = t_insert(t->left, n); if (t->left->prio > t->prio) t = rot_right(t); }
  else { t->right = t_insert(t->right, n); if (t->right->prio > t->prio) t = rot_left(t); }
  return t;
}
static sunit *t_erase(sunit *t, sunit *n) {
  n_tree++;
  if (!t) return NULL;
  if (t == n) {
    if (!t->left) return t->right;
    if (!t->right) return t->left;
    if (t->left->prio > t->right->prio) { t = rot_right(t); t->right = t_erase(t->right, n); }
    else { t = rot_left(t); t->left = t_erase(t->left, n); }
    return t;
  }
  if (n->base < t->base) t->left = t_erase(t->left, n); else t->right = t_erase(t->right, n);
  return t;
}
static sunit *unit_at(uintptr_t p) {   /* the unit whose block holds p, NULL none */
  sunit *t = root, *best = NULL;
  while (t) { n_tree++; if (t->base <= p) { best = t; t = t->right; } else t = t->left; }
  return best && p < best->base + (best->bytes ? best->bytes : 1) ? best : NULL;
}
static sunit *t_ceil(uintptr_t x) {   /* the unit of the least base at or above x, NULL none */
  sunit *t = root, *best = NULL;
  while (t) { n_tree++; if (t->base >= x) { best = t; t = t->left; } else t = t->right; }
  return best;
}
/* every unit in the order of their bases (a loss, the end of a collection: the rare walks), into a row grown by doubling */
static sunit **all_units(long *n) {
  sunit **out = malloc((size_t)(nunits_all + 1) * sizeof *out), **stack = malloc((size_t)(nunits_all + 1) * sizeof *stack);
  long k = 0, sp = 0; sunit *t = root;
  if (!out || !stack) { free(out); free(stack); *n = -1; return NULL; }
  while (t || sp) { while (t) { stack[sp++] = t; t = t->left; } t = stack[--sp]; out[k++] = t; t = t->right; }
  free(stack); *n = k; return out;
}

/* ---- the lists of candidates ---- */
/* A list each class, in the order of the units' last uses (then of their numbers): least recently used first.  A unit taken
   along to the device by another's move goes in by its last use (the second review of X177b+c, N3), so beside each list a
   treap by the same key finds where a unit goes (a walk from the tail past the units used after it cost the length of the
   list).  A unit's last use changes only while it is in no list. */
static int lkey_lt(const sunit *a, const sunit *b) { return a->last != b->last ? a->last < b->last : a->id < b->id; }
static sunit *lt_rot_right(sunit *t) { sunit *l = t->ll; t->ll = l->lr; l->lr = t; return l; }
static sunit *lt_rot_left(sunit *t) { sunit *r = t->lr; t->lr = r->ll; r->ll = t; return r; }
static sunit *lt_insert(sunit *t, sunit *n) {
  n_lists++;
  if (!t) return n;
  if (lkey_lt(n, t)) { t->ll = lt_insert(t->ll, n); if (t->ll->prio > t->prio) t = lt_rot_right(t); }
  else { t->lr = lt_insert(t->lr, n); if (t->lr->prio > t->prio) t = lt_rot_left(t); }
  return t;
}
static sunit *lt_erase(sunit *t, sunit *n) {
  n_lists++;
  if (!t) return NULL;
  if (t == n) {
    if (!t->ll) return t->lr;
    if (!t->lr) return t->ll;
    if (t->ll->prio > t->lr->prio) { t = lt_rot_right(t); t->lr = lt_erase(t->lr, n); }
    else { t = lt_rot_left(t); t->ll = lt_erase(t->ll, n); }
    return t;
  }
  if (lkey_lt(n, t)) t->ll = lt_erase(t->ll, n); else t->lr = lt_erase(t->lr, n);
  return t;
}
static sunit *lt_before(sunit *t, const sunit *u) {   /* the unit of the greatest key below u's, NULL none */
  sunit *best = NULL;
  while (t) { n_lists++; if (lkey_lt(t, u)) { best = t; t = t->lr; } else t = t->ll; }
  return best;
}
static sunit *lt_after(sunit *t, const sunit *u) {   /* the unit of the least key above u's (u in its list or not), NULL none */
  sunit *best = NULL;
  while (t) { n_lists++; if (lkey_lt(u, t)) { best = t; t = t->ll; } else t = t->lr; }
  return best;
}
static int lru_class(const sunit *u) {
  ssite *s = site_of(u->site);
  return (s && s->known && s->repeats ? 4 : 0) + (u->kind == 1 ? 2 : 0) + (u->last > 0 ? 1 : 0);
}
static void lru_remove(sunit *u) {
  if (!u->in_lru) return;
  sdev *s = &devs[u->dev]; int c = u->lclass;
  if (u->prev) u->prev->next = u->next; else s->lru_head[c] = u->next;
  if (u->next) u->next->prev = u->prev; else s->lru_tail[c] = u->prev;
  s->lru_tree[c] = lt_erase(s->lru_tree[c], u);
  u->prev = u->next = u->ll = u->lr = NULL; u->in_lru = 0; n_listed--;
}
/* into its list by its last use: behind every unit used before it (at the tail where it was just used) */
static void lru_insert(sunit *u) {
  lru_remove(u);
  if (u->dev < 0) return;
  sdev *s = &devs[u->dev]; int c = lru_class(u);
  sunit *at = lt_before(s->lru_tree[c], u);
  u->lclass = (uint8_t)c; u->prev = at; u->next = at ? at->next : s->lru_head[c];
  if (u->next) u->next->prev = u; else s->lru_tail[c] = u;
  if (at) at->next = u; else s->lru_head[c] = u;
  s->lru_tree[c] = lt_insert(s->lru_tree[c], u);
  u->in_lru = 1;
  if (++n_listed > n_listed_max) n_listed_max = n_listed;
}
static int64_t unit_on_device(const sunit *u);
/* (N3) the units on the granules [g0, g1) that a move took: to the device, those in no list are listed (a unit taken along by
   another's move is a candidate from now on); home, those in a list with nothing on the device any more leave it (no
   refresh asks for them later) */
static void list_units_on(int dev, sarena *r, size_t g0, size_t g1, int to_device) {
  uintptr_t lo = r->base + g0 * gran_of(dev), hi = r->base + g1 * gran_of(dev);
  sunit *u = unit_at(lo);
  if (!u) u = t_ceil(lo);
  while (u && u->base < hi) {
    if (u->dev == dev && to_device && !u->in_lru) lru_insert(u);
    else if (u->dev == dev && !to_device && u->in_lru && !unit_on_device(u)) lru_remove(u);
    u = t_ceil(u->base + 1);
  }
}
static void count_granules(sunit *u, int by) {   /* the live units that lie on each granule of u */
  sarena *r; size_t g0, g1;
  if (u->dev < 0 || !granules(u->dev, u->base, u->bytes, &r, &g0, &g1)) return;
  for (size_t g = g0; g < g1; g++) {
    if (by > 0) r->nunits[g]++;
    else if (r->nunits[g] && !--r->nunits[g] && r->belief[g]) push_dead(u->dev, r, g);
  }
}
static sunit *add_unit(uintptr_t base, size_t bytes, const pa_vecsite *site, int dev, int domain, int kind) {
  sunit *u = calloc(1, sizeof *u);
  if (!u) return NULL;
  u->base = base; u->bytes = bytes; u->site = site; u->dev = dev; u->domain = domain; u->kind = kind; u->id = next_unit++; u->prio = rnd();
  root = t_insert(root, u); nunits_all++; if (nunits_all > n_units_max) n_units_max = nunits_all;
  count_granules(u, 1);
  return u;
}
static void drop_unit(sunit *u) {   /* (its pins are gone: a pinned unit is never freed, the layer holds its block) */
  lru_remove(u); count_granules(u, -1);
  root = t_erase(root, u); nunits_all--;
  sarena *r; size_t g0, g1;
  if (u->dev >= 0 && granules(u->dev, u->base, u->bytes, &r, &g0, &g1))   /* (V9a) a granule it shared, on the device: the unit left on it is its candidate now */
    for (size_t g = g0; ; g = g1 - 1) { if (r->belief[g] && r->nunits[g]) list_units_on(u->dev, r, g, g + 1, 1); if (g == g1 - 1) break; }
  free(u->touched); free(u->retset); free(u->prevtook); free(u);
}

/* ---- the adoption, and the arenas the collector maps through the device ---- */
void pa_sched_adopt(int ndevice, pa_vec_device *d, const pa_vec_backend *const *be, const int32_t *domain, int placing_device,
                    int sites_how, int offload, double margin, const pa_vec_record *host_rates, int have_host, int verbose, int64_t ret,
                    int64_t piece) {
  lock_mu();
  sites_mode = sites_how; offload_mode = offload; margin_v = margin; have_host_rates = have_host;
  if (have_host) { host_bw = pa_vec_get_number(host_rates, "rate.device_bw", -1.0); host_rate = pa_vec_get_number(host_rates, "rate.binary64", -1.0); }
  if (verbose >= 2) {
    const char *path = getenv("PA68_VEC_LOG");
    log_fd = path && *path ? open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0666) : -1; if (log_fd < 0) log_fd = 2;   /* (the mode by the umask, as fopen's) */
    if (pa68_sys_before_abort) pa68_sys_before_abort(log_end_abort);
    logging = 1; pa_vec_sim_say = sim_line;
  }
  for (int i = 0; i < ndevice && ndevs < SCHED_DEVICES; i++) {
    if (!domain[i]) continue;
    sdev *s = &devs[ndevs]; memset(s, 0, sizeof *s);
    s->d = &d[i]; s->be = be[i]; s->domain = domain[i]; s->index = i;
    s->budget = d[i].budget; s->granule = d[i].granule > 0 ? d[i].granule : 65536; s->min_shared = d[i].min_shared; s->ret = ret;
    s->move_in_bw = pa_vec_get_number(&d[i].rec, "shared.move_in_bw", 0); s->move_out_bw = pa_vec_get_number(&d[i].rec, "shared.move_out_bw", 0);
    s->move_lat = pa_vec_get_number(&d[i].rec, "shared.move_lat", 0); s->launch_lat = pa_vec_get_number(&d[i].rec, "rate.launch_lat", 0);
    s->mapped_bw = pa_vec_get_number(&d[i].rec, "shared.mapped_bw", 0);
    s->fault_out_bw = pa_vec_get_number(&d[i].rec, "shared.fault_out_bw", 0); s->fresh_bw = pa_vec_get_number(&d[i].rec, "shared.fresh_bw", 0);
    s->dev_bw = pa_vec_get_number(&d[i].rec, "rate.device_bw", -1.0); s->dev_rate = pa_vec_get_number(&d[i].rec, "rate.binary64", -1.0);
    s->settled = 1; s->tells = s->be->where != NULL;
    s->renew = s->be->renew != NULL && !strcmp(pa_vec_get_text(&d[i].rec, "shared.renew", "no"), "yes");
    s->renew_lat = pa_vec_get_number(&d[i].rec, "shared.renew_lat", -1.0); s->renew_bw = pa_vec_get_number(&d[i].rec, "shared.renew_bw", 0);
    if (s->renew_bw <= 0) s->renew_bw = s->move_in_bw;   /* (not measured: as a prefetch) */
    if (s->renew_lat < 0) s->renew_lat = s->move_lat;
    if (i == placing_device) placing = ndevs;
    say("adopt dev=%d backend=%s places=%d budget=%lld granule=%lld min_shared=%lld return=%lld piece=%lld move_in=%.17g move_out=%.17g move_lat=%.17g launch=%.17g mapped=%.17g fault_out=%.17g "
        "where=%d advise=%d sites=%s offload=%d margin=%.17g host=%d dev_bw=%.17g dev_b64=%.17g host_bw=%.17g host_b64=%.17g dev_int=%.17g dev_conv=%.17g dev_split=%.17g fresh=%.17g renew=%d renew_lat=%.17g renew_bw=%.17g",
        ndevs, s->be->word, i == placing_device, (long long)s->budget, (long long)s->granule, (long long)s->min_shared, (long long)s->ret, (long long)piece, s->move_in_bw, s->move_out_bw, s->move_lat, s->launch_lat,
        s->mapped_bw, s->fault_out_bw, s->be->where != NULL, s->be->advise != NULL, sites_how == 0 ? "table" : sites_how == 1 ? "off" : "scramble", offload, margin, have_host,
        s->dev_bw, s->dev_rate, have_host ? host_bw : -1.0, have_host ? host_rate : -1.0, pa_vec_get_number(&d[i].rec, "rate.int64", -1.0),
        pa_vec_get_number(&d[i].rec, "rate.conversion", -1.0), pa_vec_get_number(&d[i].rec, "rate.split_lat", -1.0), s->fresh_bw,
        s->renew, s->renew_lat, s->renew_bw);
    ndevs++;
  }
  unlock_mu();
}
static int sched_dev_of(const pa_vec_device *d) { for (int i = 0; i < ndevs; i++) if (devs[i].d == d) return i; return -1; }
static int64_t room_of(const sdev *s, int64_t gb) { int64_t h = (s->held + gb - 1) / gb; return s->budget / gb - (h > s->own_g ? h : s->own_g) - s->on_g; }   /* the granules that may still come to the device */
/* (V9a) the device that takes VEC storage from here on: the one before was set aside */
void pa_sched_placing(const pa_vec_device *d, int runner) {
  lock_mu(); int dev = sched_dev_of(d);
  if (dev >= 0) { placing = dev; bodies_run = runner; say("placing dev=%d", dev); }
  unlock_mu();
}
void pa_sched_arena(const pa_vec_device *d, void *p, size_t bytes, int mapped) {   /* the collector mapped or gave back an arena of d's domain */
  lock_mu();
  int dev = sched_dev_of(d);
  if (dev >= 0 && p) {
    if (mapped) {
      if (narenas == carenas) { int c = carenas ? 2 * carenas : 32; sarena *x = realloc(arenas, (size_t)c * sizeof *x); if (x) { arenas = x; carenas = c; } }
      if (narenas < carenas) {
        size_t ng = (bytes + gran_of(dev) - 1) / gran_of(dev);
        sarena *r = &arenas[narenas]; memset(r, 0, sizeof *r);
        r->base = (uintptr_t)p; r->bytes = bytes; r->ng = ng; r->dev = dev; r->alive = 1; r->idx = narenas;
        r->belief = calloc(ng, 1); r->deadmark = calloc(ng, 1); r->pins = calloc(ng, sizeof *r->pins); r->nunits = calloc(ng, sizeof *r->nunits); r->qseq = calloc(ng, sizeof *r->qseq); r->sent = calloc(ng, 1);
        r->adv = calloc(ng, 1); r->advn = calloc(ng, sizeof *r->advn);
        if (r->belief && r->deadmark && r->pins && r->nunits && r->qseq && r->adv && r->advn && r->sent) narenas++;
        else { free(r->belief); free(r->deadmark); free(r->pins); free(r->nunits); free(r->qseq); free(r->adv); free(r->advn); free(r->sent); }
        say("arena dev=%d base=%#lx bytes=%zu", dev, (unsigned long)p, bytes);
      }
    } else {
      sarena *r = arena_of((uintptr_t)p);
      if (r) {
        for (size_t g = 0; g < r->ng; g++) { if (r->belief[g]) devs[dev].on_g--; if (r->pins[g]) devs[dev].pinned_g--; }
        r->alive = 0; free(r->belief); free(r->deadmark); free(r->pins); free(r->nunits); free(r->qseq); free(r->adv); free(r->advn); free(r->sent);
        r->belief = r->deadmark = r->adv = r->sent = NULL; r->pins = r->nunits = r->advn = NULL; r->qseq = NULL;
        say("arena-gone dev=%d base=%#lx", dev, (unsigned long)p);
      }
    }
  }
  unlock_mu();
}

/* ---- placement (4.3) ---- */
/* the device's time for a computation of n elements of 8 bytes, its operands' granules all on it (the least it can cost),
   against the host's: whether even then the host is faster (offload=model with the host's rates, read at the adoption) */
static double rate_time(double bw, double rate, int per, int64_t n) {
  if (bw <= 0 || rate <= 0) return -1.0;
  return (double)n * fmax((double)per / bw, 1.0 / rate);
}
static int never_pays(int dev, size_t bytes) {
  if (offload_mode == 2) return 1;
  if (offload_mode != 0 || !have_host_rates) return 0;
  int64_t n = (int64_t)(bytes / 8);
  double td = rate_time(devs[dev].dev_bw, devs[dev].dev_rate, 24, n), th = rate_time(host_bw, host_rate, 24, n);
  if (td < 0 || th < 0) return 0;
  return !((devs[dev].launch_lat + td) * margin_v < th);
}
/* 1: the block goes to the shared domain of the device that takes VEC storage; 0: domain 1 */
int pa_sched_place(const pa_vecsite *site, size_t bytes) {
  lock_mu();
  int r = 0; const char *why;
  if (placing < 0) { unlock_mu(); return 0; }
  ssite *s = site_of(site);
  if (s) s->blocks++;
  if ((int64_t)bytes < devs[placing].min_shared) why = "small";
  else if (s && s->known && s->escapes == 0 && s->offers == 0) why = "host only";
  else if (s && s->known && s->offers > 0) { r = !never_pays(placing, bytes); why = r ? "offered" : "never pays"; }
  else if (s && s->offered > 0) { r = 1; why = "history offered"; }
  else if (s && s->freed_unoffered > 0 && s->host_offered == 0) why = "history unoffered";
  else if (s && s->host_offered > 0) { r = offload_mode != 2; why = r ? "history offered on the host" : "history offered on the host, nothing offloaded"; }
  else { r = 1; why = "default"; }
  say("place site=%#lx known=%d offers=%d escapes=%d writes=%d reads=%d repeats=%d blocks=%ld offered=%ld freed_unoffered=%ld host_offered=%ld bytes=%zu -> %s why=%s",
      (unsigned long)(uintptr_t)site, s ? s->known : 0, s ? s->offers : 0, s ? s->escapes : 0, s ? s->writes : 0, s ? s->reads : 0, s ? s->repeats : 0,
      s ? s->blocks : 0L, s ? s->offered : 0L, s ? s->freed_unoffered : 0L, s ? s->host_offered : 0L, bytes, r ? "shared" : "host", why);
  unlock_mu();
  return r;
}
/* a block made: a unit where it lies in a shared domain (dev the scheduler's device), and on the host (domain 1) where its site
   learns from its history (no table that says what it is for: its offers on the host are what brings it back).  (V9e) how: as
   it was handed out (PA_BLOCK_NEW and its kin): one that was cleared has its pages at home, whatever was believed of the
   block that lay there before; one handed out as it lies keeps the belief.  Where the backend does not tell where pages lie
   (a card) that belief is no more than a guess: the host may have read the last result there, and its faults, which took
   the pages home, were seen by nobody.  So such a block is unsure: its first plan asks for every granule of it.  Measured on a
   card, for results of 0.8 to 8 MB: a needless prefetch costs 3 to 6 us, a wrong belief 0.4 to 3.2 ms of the kernel's
   faults.  The model charges what is believed, and a request's time where nothing is believed to move: it takes a result
   long enough not to be sent home for one that is used where it lies, for the block as for what the host does next */
static void end_advice(sunit *u, const char *why);
static const char *const how_name[4] = { "new", "cleared", "lies", "fresh" };
static void at_home(int dev, uintptr_t p, size_t n) {   /* (V9e) the host has written [p, p + n): its granules are at home, but those a computation pins */
  sarena *r; size_t g0, g1;
  if (!granules(dev, p, n, &r, &g0, &g1)) return;
  for (size_t g = g0; g < g1; g++) if (r->belief[g] && !r->pins[g]) believe(dev, r, g, 0);
  list_units_on(dev, r, g0, g1, 0);
}
void pa_sched_block(void *p, size_t bytes, const pa_vecsite *site, const pa_vec_device *d, int kind, int how) {
  lock_mu();
  int dev = d ? sched_dev_of(d) : -1;
  ssite *s = site_of(site);
  int learning = s && !(s->known && (s->offers > 0 || s->escapes == 0));
  if (p && (dev >= 0 || learning)) {
    sunit *old = unit_at((uintptr_t)p);
    if (old && old->base == (uintptr_t)p) {   /* (a stale entry the collector's list did not name: it goes as a freed unit does, its
                                                 advice ended first: the third review's R1, no program found that reaches it) */
      say("stale u=%d", old->id); end_advice(old, "stale"); drop_unit(old);
    }
    sunit *u = add_unit((uintptr_t)p, bytes, site, dev, dev >= 0 ? devs[dev].domain : 1, kind);
    if (u && dev >= 0 && how == PA_BLOCK_CLEARED) at_home(dev, u->base, u->bytes);
    if (u && how == PA_BLOCK_FRESH) u->fresh = 1;
    if (u && dev >= 0) {   /* (a block on a granule that lies on the device: the belief is asked, every granule) */
      sarena *r; size_t g0, g1;
      if (granules(dev, u->base, u->bytes, &r, &g0, &g1)) {
        if (ask_where(dev, r, g0, g1)) { for (size_t g = g0; g < g1; g++) if (r->qseq[g] < devs[dev].settled) believe(dev, r, g, map_buf[g - g0] ? (r->belief[g] == 2 ? 2 : 1) : 0); }
        else u->unsure = how == PA_BLOCK_LIES;
      }
      if (unit_on_device(u)) lru_insert(u);
    }
    if (u) say("unit u=%d base=%#lx bytes=%zu site=%#lx kind=%s how=%s dev=%d map=%s", u->id, (unsigned long)u->base, bytes, (unsigned long)(uintptr_t)site,
               kind == 1 ? "name" : kind == 3 ? "sum" : "value", how_name[how & 3], dev, dev >= 0 ? map_text(dev, u->base, u->bytes) : "-");
  }
  unlock_mu();
}
/* (the second review of X177b+c, N2) read-mostly advice is given a unit's granules (adv: in force on the granule; advn: the
   live units that ask for it there).  A unit's advice ends where its unit is freed or its copies are dropped (an eviction, a
   return, the host's work), and the unit's flag goes with it; the advice is withdrawn from a granule where no unit asks for
   it any more, but not while a computation in flight pins the granule (it may read the copy): there at its last unpin.  So
   a unit's flag means the advice is in force on its every granule (the flag is cleared before anything of its advice is
   withdrawn, and another's withdrawal leaves the granules it asks for), and a withdrawal drops the belief of a read copy at
   once: a read copy (2) is believed only where the advice is in force, which sched-check judges against the sim's own
   lines of advice.  The withdrawal collapses the copies to the host's (the sim's model; a backend whose collapse may keep the
   granule on the device answers `where`, which the next refresh asks) */
static void withdraw(int dev, sarena *r, size_t g0, size_t g1, int id, const char *why) {
  sdev *s = &devs[dev];
  if (g1 <= g0 || !s->be->advise) return;
  /* (the third review's R3) a backend that refuses the withdrawal leaves the advice in force: adv stays 1, the truth.  The
     belief stays right: a read copy is believed only on an advised unit's moves (advn counts it), and a granule with the
     advice and no unit asking for it is believed the device's alone when it moves, a copy there being the conservative
     error; the withdrawal is tried again at the granule's next last unpin (pin_w) */
  if (s->be->advise(s->d, (void *)(r->base + g0 * gran_of(dev)), (g1 - g0) * gran_of(dev), PA_VEC_ADV_READ_MOSTLY | PA_VEC_ADV_UNSET) != PA_VEC_OK) return;
  for (size_t g = g0; g < g1; g++) { r->adv[g] = 0; if (r->belief[g] == 2) believe(dev, r, g, 0); }
  say("unadvise u=%d base=%#lx bytes=%zu why=%s", id, (unsigned long)(r->base + g0 * gran_of(dev)), (g1 - g0) * gran_of(dev), why);
}
static void end_advice(sunit *u, const char *why) {
  sarena *r; size_t g0, g1;
  if (!(u->advice & PA_VEC_ADV_READ_MOSTLY)) return;
  u->advice &= (uint8_t)~PA_VEC_ADV_READ_MOSTLY;
  if (u->dev < 0 || !granules(u->dev, u->base, u->bytes, &r, &g0, &g1)) return;
  for (size_t g = g0; g < g1; g++) if (r->advn[g]) r->advn[g]--;
  size_t run = g1;
  for (size_t g = g0; g <= g1; g++) {
    int take = g < g1 && r->adv[g] && !r->advn[g] && !r->pins[g];
    if (take && run == g1) run = g;
    if (!take && run != g1) { withdraw(u->dev, r, run, g, u->id, why); run = g1; }
  }
}
static int advise_unit(sunit *u) {   /* read-mostly advice on the unit's granules: 1 where the backend took it */
  sarena *r; size_t g0, g1; sdev *s = &devs[u->dev];
  if (!s->be->advise || !granules(u->dev, u->base, u->bytes, &r, &g0, &g1)) return 0;
  if (s->be->advise(s->d, (void *)(r->base + g0 * gran_of(u->dev)), (g1 - g0) * gran_of(u->dev), PA_VEC_ADV_READ_MOSTLY) != PA_VEC_OK) return 0;
  u->advice |= PA_VEC_ADV_READ_MOSTLY;
  for (size_t g = g0; g < g1; g++) { r->advn[g]++; r->adv[g] = 1; }
  return 1;
}
static void unit_gone(sunit *u, const char *how) {
  ssite *s = site_of(u->site);
  if (s && !u->offered) s->freed_unoffered++;
  say("freed u=%d offered=%d how=%s", u->id, u->offered, how);
  end_advice(u, "freed");   /* (F2, N2) withdrawn before its storage is used again, where no other unit asks for it */
  drop_unit(u);
}
/* the collector freed a block of a shared domain (the layer drained its list, and tells the backend to discard it): its unit
   goes, and the granules stay where they lie (V9e: a discard moves nothing, and the driver is told nothing of it): those on
   the device with no unit left on them are dead ones, which a plan without room sends home first, and which the next block
   there finds on the device where it is handed out as it lies.  The storage is what the block owns (pa68_gc_block_storage):
   a large block's whole run, its header and the slack behind it included; the line says how many of its granules are
   believed on the device */
void pa_sched_freed(void *p, size_t bytes, void *start, size_t storage) {
  lock_mu();
  sunit *u = unit_at((uintptr_t)p);
  if (u && u->base == (uintptr_t)p) unit_gone(u, "the collector");
  sarena *r = arena_of((uintptr_t)start);
  if (r) {
    size_t g = gran_of(r->dev), off = (size_t)((uintptr_t)start - r->base), g0 = (off + g - 1) / g, g1 = (off + storage) / g;
    if (g1 > r->ng) g1 = r->ng;
    if (logging) {
      size_t on = 0; for (size_t k = g0; k < g1; k++) on += r->belief[k] != 0;
      say("release base=%#lx bytes=%zu storage=%#lx:%zu there=%zu", (unsigned long)(uintptr_t)p, bytes, (unsigned long)(uintptr_t)start, storage, on);
    }
  }
  unlock_mu();
}
/* the end of every collection, the world stopped: units on the host whose block is free go */
void pa_sched_after_collection(void) {
  lock_mu();
  long n; sunit **all = all_units(&n);
  for (long i = 0; i < n; i++) if (all[i]->domain == 1 && !pa68_gc_in_use((const void *)all[i]->base)) unit_gone(all[i], "domain 1");
  free(all);
  unlock_mu();
}

/* ---- the plan (4.4) ---- */
/* the belief of a unit's granules asked of the backend (where it can tell), but for granules whose last queued move is not
   known to have run; a granule that lay on the device for the unit alone and is home now was taken home by the host (a
   fault): its site's history notes it, for the return rule, and the unit notes which (F7) */
static int refresh(int dev, sunit *u) {   /* whether the backend answered */
  sarena *r; size_t g0, g1;
  if (!granules(dev, u->base, u->bytes, &r, &g0, &g1) || !ask_where(dev, r, g0, g1)) return 0;
  int was = 0, now = 0, changed = 0, kept = 0, took = 0;
  for (size_t g = g0; g < g1; g++) {
    if (r->qseq[g] >= devs[dev].settled) { kept++; was += r->belief[g] != 0; now += r->belief[g] != 0; continue; }
    uint8_t to = map_buf[g - g0] ? (r->belief[g] == 2 ? 2 : 1) : 0;   /* (a read copy stays one: its advice is in force, N2) */
    if (r->belief[g] && !to && r->nunits[g] == 1 && u->on_device_once) {   /* (a neighbour's write in a shared granule is no touch of u) */
      took++;
      if (!u->touched) { u->ntouched = g1 - g0; u->touched = calloc((u->ntouched + 7) / 8, 1); }
      if (u->touched && g - g0 < u->ntouched) u->touched[(g - g0) / 8] |= (uint8_t)(1u << ((g - g0) % 8));
    }
    was += r->belief[g] != 0; now += to != 0; changed |= to != r->belief[g]; believe(dev, r, g, to);
  }
  if (took && !u->host_touched) { u->host_touched = 1; ssite *s = site_of(u->site); if (s) s->back_and_forth++; }
  (void)changed;
  say("refresh u=%d was=%d now=%d kept=%d took=%d map=%s", u->id, was, now, kept, took, map_text(dev, u->base, u->bytes));
  if (!unit_on_device(u)) lru_remove(u);
  else if (!u->in_lru) lru_insert(u);   /* (V9a) a launch took a granule that no plan had named (one that a division shares with the host's part): in no list, a plan
                                           that refreshed it and did not go left it beyond the reach of every other one (invariant 3) */
  return 1;
}
static int in_w_granule(int dev, sarena *r, size_t g, const pa_sched_range *w, int nw) {   /* a granule W needs */
  uintptr_t lo = r->base + g * gran_of(dev), hi = lo + gran_of(dev);
  for (int k = 0; k < nw; k++) if (w[k].p && w[k].n && (uintptr_t)w[k].p < hi && (uintptr_t)w[k].p + w[k].n > lo) return 1;
  return 0;
}
static int in_w_granule(int dev, sarena *r, size_t g, const pa_sched_range *w, int nw);
/* (X177d) whether the walk may send anything of u home: a granule believed on the device that no computation in flight pins
   and W does not need.  A unit pinned in part or W's in part (a row of a computation cut into pieces: pinned in the granules
   of its piece in flight, W in those of the piece being planned) is a candidate for the rest: passed over whole, its kept
   part was beyond the reach of every plan, its own pieces' included, and a plan beside other computations' pins found no
   room where the kept part could have made it (invariant 3, the conc3 and dpar3 programs of the third look's harness) */
static int evictable(int dev, const sunit *u, const pa_sched_range *w, int nw) {
  sarena *r; size_t g0, g1;
  if (!granules(dev, u->base, u->bytes, &r, &g0, &g1)) return 0;
  for (size_t g = g0; g < g1; g++) if (r->belief[g] && !r->pins[g] && !in_w_granule(dev, r, g, w, nw)) return 1;
  return 0;
}
/* (V9a, the second look) whether what granule g holds may be on the device alone: believed there, or sent home by a move that nobody has seen end.  The belief
   says home as soon as the move is asked for; a device that is lost under it never makes it, and the program may read the page meanwhile, which maps it */
static int not_known_home(const sdev *s, const sarena *r, size_t g) {
  return r->belief[g] == 1 || (r->sent[g] == 1 && r->qseq[g] >= s->settled) || (r->sent[g] == 2 && r->qseq[g] > s->own_seen);
}
static __thread uint64_t my_own[SCHED_DEVICES];   /* the last move home that this thread asked for as its computation's own, and waits for */
void pa_sched_moves_home(const pa_vec_device *d) {   /* (V9a) that move was seen to end */
  lock_mu(); int dev = sched_dev_of(d);
  if (dev >= 0 && my_own[dev] > devs[dev].own_seen) { devs[dev].own_seen = my_own[dev]; say("moves-home dev=%d seq=%llu", dev, (unsigned long long)my_own[dev]); }
  unlock_mu();
}
/* a run of granules [g0, g1) of an arena moved by a prefetch, the belief following it, the move numbered */
static int move(int dev, sarena *r, size_t g0, size_t g1, int to_device, uint8_t as, long comp, const char *why, void **own) {   /* own: (V8a) home for the caller alone, its mark; else NULL */
  if (g1 <= g0) return PA_VEC_OK;
  const pa_vec_backend *be = devs[dev].be; void *at = (void *)(r->base + g0 * gran_of(dev)); size_t bytes = (g1 - g0) * gran_of(dev); int st;
  if (own && be->move_home) st = be->move_home(devs[dev].d, at, bytes, own);
  else { st = be->prefetch(devs[dev].d, at, bytes, to_device); if (own && st == PA_VEC_OK) *own = PA_VEC_ALL_MOVES; }
  uint64_t q = ++devs[dev].qseq;
  if (st == PA_VEC_OK) for (size_t g = g0; g < g1; g++) { believe(dev, r, g, to_device ? as : 0); r->qseq[g] = q; r->sent[g] = to_device ? 0 : own ? 2 : 1; }
  if (st == PA_VEC_OK && own && !to_device) my_own[dev] = q;
  if (st == PA_VEC_OK) list_units_on(dev, r, g0, g1, to_device);   /* (N3) */
  say("prefetch k=%ld base=%#lx bytes=%zu to=%s why=%s status=%d seq=%llu%s", comp, (unsigned long)(r->base + g0 * gran_of(dev)), (g1 - g0) * gran_of(dev),
      to_device ? "device" : "host", why, st, (unsigned long long)q, own && !to_device ? " own=1" : "");
  return st;
}
/* (V9e) a run of granules that the launch behind it writes whole to the device without their contents: a move that brings nothing, else as `move` */
static int renew(int dev, sarena *r, size_t g0, size_t g1, long comp) {
  size_t gb = gran_of(dev); int st = devs[dev].be->renew(devs[dev].d, (void *)(r->base + g0 * gb), (g1 - g0) * gb); uint64_t q = ++devs[dev].qseq;
  if (st == PA_VEC_OK) { for (size_t g = g0; g < g1; g++) { believe(dev, r, g, 1); r->qseq[g] = q; r->sent[g] = 0; } list_units_on(dev, r, g0, g1, 1); }
  say("renew k=%ld base=%#lx bytes=%zu status=%d seq=%llu", comp, (unsigned long)(r->base + g0 * gb), (g1 - g0) * gb, st, (unsigned long long)q);
  return st;
}
/* the granules [g0, g1) that lie on the device home (whole runs), but those a computation in flight pins and those W needs.
   (N2) Where a read copy is among them, the unit's advice ends first: its copies are dropped by the withdrawal, no move; a
   granule still believed on the device behind it (the device's alone, or a copy whose advice another unit keeps) moves */
static int send_granules(int dev, sunit *u, sarena *r, size_t g0, size_t g1, const pa_sched_range *w, int nw, long comp, const char *why, void **own) {
  int st = PA_VEC_OK, copies = 0; size_t run = g1;
  for (size_t g = g0; g < g1 && !copies; g++) copies = r->belief[g] == 2 && !r->pins[g] && !(w && in_w_granule(dev, r, g, w, nw));
  if (copies) end_advice(u, why);
  for (size_t g = g0; g <= g1 && st != PA_VEC_LOST; g++) {
    int take = g < g1 && r->belief[g] && !r->pins[g] && !(w && in_w_granule(dev, r, g, w, nw));
    if (take && run == g1) run = g;
    if (!take && run != g1) { st = move(dev, r, run, g, 0, 0, comp, why, own); run = g1; }
  }
  return st;
}
static int send_home(int dev, sunit *u, const pa_sched_range *w, int nw, long comp, const char *why, void **own) {
  sarena *r; size_t g0, g1;
  if (!granules(dev, u->base, u->bytes, &r, &g0, &g1)) return PA_VEC_OK;
  int st = send_granules(dev, u, r, g0, g1, w, nw, comp, why, own);
  if (!unit_on_device(u)) lru_remove(u);
  return st;
}
/* the device's time for the moves of a computation's working set as the plan would make them, and the host's for bringing
   home what lies on the device (prefetches, not faults); -1 where a rate is not known */
static void w_text(char *ws, size_t cap, const pa_sched_range *w, int nw);
static double moves_of(const pa_vec_device *d, const pa_sched_range *w, int nw, double *home, double *back, long tag);
double pa_sched_moves(const pa_vec_device *d, const pa_sched_range *w, int nw, double *home) { return moves_of(d, w, nw, home, NULL, 0); }
/* (X177f) the same, and its line (moves tag=T): a division's model reads it, and sched-check makes it again from the beliefs */
double pa_sched_moves_tagged(const pa_vec_device *d, const pa_sched_range *w, int nw, double *home, long tag) { return moves_of(d, w, nw, home, NULL, tag); }
double pa_sched_moves_loop(const pa_vec_device *d, const pa_sched_range *w, int nw, double *home, double *back, long tag) { return moves_of(d, w, nw, home, back, tag); }
static double moves_of(const pa_vec_device *d, const pa_sched_range *w, int nw, double *home, double *back, long tag) {
  lock_mu();
  int dev = sched_dev_of(d); double t = 0, h = 0, b = 0;
  if (dev < 0 || devs[dev].move_in_bw <= 0 || devs[dev].move_out_bw <= 0) {
    if (tag) say("moves tag=%ld dev=%d none", tag, dev);
    unlock_mu(); *home = -1; if (back) *back = 0; return -1;
  }
  for (int k = 0; k < nw; k++) {
    sarena *r; size_t g0, g1;
    if (!w[k].p || !granules(dev, (uintptr_t)w[k].p, w[k].n, &r, &g0, &g1)) continue;
    int64_t off = 0, on = 0;
    sunit *u = w[k].writes ? unit_at((uintptr_t)w[k].p) : NULL;
    for (size_t g = g0; g < g1; g++) { if (r->belief[g]) on += (int64_t)gran_of(dev); else off += (int64_t)gran_of(dev); }
    if (off && u && !u->fresh && devs[dev].renew) t += devs[dev].renew_lat + (double)off / devs[dev].renew_bw;   /* (V9e: without their contents) */
    else if (off) t += devs[dev].move_lat + (double)off / (u && u->fresh && devs[dev].fresh_bw > 0 ? devs[dev].fresh_bw : devs[dev].move_in_bw);   /* (V9e: pages nobody has touched) */
    else if (u && u->unsure) t += devs[dev].move_lat;   /* (V9e: asked for all the same) */
    if (on) h += devs[dev].move_lat + (double)on / devs[dev].move_out_bw;
    if (off && back && !w[k].writes) { const sunit *u = unit_at((uintptr_t)w[k].p); const ssite *x = u ? site_of(u->site) : NULL; if (x && x->known && x->reads > 0) b += devs[dev].move_lat + (double)off / devs[dev].move_out_bw; }
  }
  if (back) *back = b;
  if (tag && logging) { char ws[W_TEXT]; w_text(ws, sizeof ws, w, nw); if (back) say("moves tag=%ld dev=%d w=%s t=%.17g home=%.17g back=%.17g", tag, dev, ws, t, h, b); else say("moves tag=%ld dev=%d w=%s t=%.17g home=%.17g", tag, dev, ws, t, h); }
  unlock_mu();
  *home = h; return t;
}
/* (V9e) the device's time to have the granules of a result that is not made yet: n bytes where the collector would put it next (p, used; NULL: in new
   memory).  Nothing where the block lies on the device, a prefetch of what lies at home, and for memory that nobody has
   used the rate of that (shared.fresh_bw; not known: a prefetch's).  *home the host's for bringing home what lies there, as
   a division's host part does with its share */
double pa_sched_result(const pa_vec_device *d, const void *p, size_t n, int used, long tag, double *home) {
  lock_mu(); int dev = sched_dev_of(d); double t = 0, h = 0; int64_t off = 0, on = 0; sarena *r; size_t g0, g1;
  if (dev < 0 || devs[dev].move_in_bw <= 0) {   /* (no rate of a move: the caller has no time for the operands' either) */
    if (tag) say("result tag=%ld dev=%d none", tag, dev);
    unlock_mu(); *home = 0; return 0;
  }
  sdev *s = &devs[dev]; double ml = s->move_lat < 0 ? 0 : s->move_lat;
  if (used && p && granules(dev, (uintptr_t)p, n, &r, &g0, &g1)) {
    for (size_t g = g0; g < g1; g++) { if (r->belief[g]) on += (int64_t)gran_of(dev); else off += (int64_t)gran_of(dev); }
    if (off) t = (s->renew ? s->renew_lat : ml) + (double)(off < (int64_t)n ? off : (int64_t)n) / (s->renew ? s->renew_bw : s->move_in_bw);
    else if (!s->tells) t = ml;   /* (asked for all the same) */
    if (on && s->move_out_bw > 0) h = ml + (double)(on < (int64_t)n ? on : (int64_t)n) / s->move_out_bw;
  } else { used = 0; t = ml + (double)n / (s->fresh_bw > 0 ? s->fresh_bw : s->move_in_bw); }
  if (tag) say("result tag=%ld dev=%d p=%#lx n=%zu used=%d t=%.17g home=%.17g", tag, dev, (unsigned long)(uintptr_t)p, n, used, t, h);
  unlock_mu(); *home = h; return t;
}
/* the working set as the log names it, every range "p:n:w" (X226: a body that reads twelve rows or more had a working set
   the judge could not make again, its first 11 ranges named); one that W_TEXT does not hold whole ends in "+", which
   sched-check refuses as a log that cannot name it */
static void w_text(char *ws, size_t cap, const pa_sched_range *w, int nw) {
  size_t o = 0; int j = 0; ws[0] = 0;
  for (; j < nw && o + 48 < cap; j++) o += (size_t)snprintf(ws + o, cap - o, "%s%#lx:%zu:%d", j ? "," : "", (unsigned long)(uintptr_t)w[j].p, w[j].p ? w[j].n : 0, w[j].writes);
  if (j < nw) snprintf(ws + o, cap - o, "+");
}
void pa_sched_ranges(char *b, size_t cap, const pa_sched_range *w, int nw) { w_text(b, cap, w, nw); }   /* (V9a) for a line of the layer's */
/* the pins of W's granules (by +1 or -1), each granule's count; the device's pinned granules follow */
static void pin_w(int dev, const pa_sched_range *w, int nw, int by) {
  for (int j = 0; j < nw; j++) {
    sarena *r; size_t g0, g1;
    if (!w[j].p || !granules(dev, (uintptr_t)w[j].p, w[j].n, &r, &g0, &g1)) continue;
    for (size_t g = g0; g < g1; g++) {
      if (by > 0) { if (!r->pins[g]++) devs[dev].pinned_g++; }
      else if (r->pins[g] && !--r->pins[g]) {
        devs[dev].pinned_g--;
        if (r->adv[g] && !r->advn[g]) withdraw(dev, r, g, g + 1, 0, "unpinned");   /* (N2) advice nobody asks for, held while pinned */
      }
    }
  }
}
static int cmp_dead(const void *x, const void *y) {
  const sdead *a = x, *b = y;
  return a->a != b->a ? (a->a < b->a ? -1 : 1) : a->g != b->g ? (a->g < b->g ? -1 : 1) : 0;
}
/* (the second review of X177b+c, N3) under PA68_VEC_VERBOSE=2, a plan that finds no room after every candidate asks `where`
   of every granule of the device's arenas and changes nothing: the sim's answers in the log let sched-check hold the belief
   against the truth (a granule believed on the device that no pin holds, whose move has run and that lies at home is a
   budget filled by nothing: invariant 3) */
static void beyond_check(int dev) {
  int answered = devs[dev].be->where != NULL;
  for (int i = 0; i < narenas && answered; i++) if (arenas[i].alive && arenas[i].dev == dev) answered = ask_where(dev, &arenas[i], 0, arenas[i].ng);
  say("beyond-check dev=%d answered=%d", dev, answered);
}
static int plan_ends(sdev *s, int64_t mine, int r) { s->own_g -= mine; unlock_mu(); return r; }   /* (V9a) a plan that does not go keeps no room */
static int plan_with(const pa_vec_device *d, pa_sched_range *w, int nw, int64_t own, int collected, long *comp);
int pa_sched_plan(const pa_vec_device *d, pa_sched_range *w, int nw, int collected, long *comp) { return plan_with(d, w, nw, 0, collected, comp); }
/* (V9a) memory of the device's own for a launch on a device whose shared memory the scheduler keeps (the buffers of a launch by copies, the marks): `bytes` of
   the budget are promised to it from here to pa_sched_buffers_done, in granules, and the granules that stand in their way go home as for any plan */
int pa_sched_buffers(const pa_vec_device *d, int64_t bytes, int collected, long *comp) { return plan_with(d, NULL, 0, bytes, collected, comp); }
int pa_sched_plan_own(const pa_vec_device *d, pa_sched_range *w, int nw, int64_t bytes, int collected, long *comp) { return plan_with(d, w, nw, bytes, collected, comp); }
/* (V9a) every byte of it that the backend asks the driver for, and what goes back (negative): 1 where the budget leaves it beside the granules on the
   device, and it is counted; 0 where not */
int pa_sched_own(const pa_vec_device *d, int64_t bytes) {
  lock_mu(); int dev = sched_dev_of(d); if (dev < 0) { unlock_mu(); return 1; }
  sdev *s = &devs[dev]; int ok = bytes <= 0 || s->on_g * (int64_t)gran_of(dev) + s->held + bytes <= s->budget;
  if (ok) s->held += bytes;
  say("own dev=%d bytes=%lld held=%lld -> %s", dev, (long long)bytes, (long long)s->held, ok ? "ok" : "none");
  unlock_mu(); return ok;
}
static int plan_with(const pa_vec_device *d, pa_sched_range *w, int nw, int64_t own, int collected, long *comp) {
  /* what the domain took since the last collection, asked before our lock: the collector's lock is taken before ours where
     it maps an arena (pa_sched_arena), so ours is never held while the collector's is asked for (the devices' table is
     written once, at the adoption) */
  int64_t since[10] = { 0 }; int pre = sched_dev_of(d);
  if (pre >= 0) { asking_the_collector("for its domain's figures"); pa68_gc_domain_stats(devs[pre].domain, since); }
  lock_mu();
  int dev = sched_dev_of(d);
  if (dev < 0) { unlock_mu(); return PA_SCHED_GO; }   /* (a device without a shared domain: its copies are the layer's) */
  long k = *comp ? *comp : next_comp++; *comp = k;
  sdev *s = &devs[dev]; int64_t gb = (int64_t)gran_of(dev);
  int64_t mine = (own + gb - 1) / gb; s->own_g += mine;
  char os[40]; os[0] = 0; if (mine) snprintf(os, sizeof os, " own=%lld", (long long)(mine * gb));
  if (logging) { char ws[W_TEXT]; w_text(ws, sizeof ws, w, nw); say("plan-begin k=%ld dev=%d w=%s%s", k, dev, ws, os); }
  /* the beliefs of W's units (only theirs: the candidates are asked when they come up) */
  for (int j = 0; j < nw; j++) {
    sunit *u = w[j].p ? unit_at((uintptr_t)w[j].p) : NULL;
    if (u && u->dev == dev && u->seen_plan != k) { u->seen_plan = k; refresh(dev, u); }
  }
  int64_t need = 0, wset = 0, wfree = 0;
  for (int j = 0; j < nw; j++) {
    sarena *r; size_t g0, g1;
    if (!w[j].p || !granules(dev, (uintptr_t)w[j].p, w[j].n, &r, &g0, &g1)) continue;
    for (size_t g = g0; g < g1; g++) {
      if (in_w_granule(dev, r, g, w, j)) continue;   /* (a granule an earlier range of W has: counted once) */
      wset++; if (!r->pins[g]) wfree++;
      if (!r->belief[g]) need++;
    }
  }
  if (need > room_of(s, gb) && s->held > 0 && s->be->own_trim) {   /* (V9a) memory kept for later launches stands in the way: back to the driver, where nothing runs */
    int64_t back = s->be->own_trim(s->d);
    if (back) { s->held -= back; say("own dev=%d bytes=%lld held=%lld -> ok", dev, (long long)-back, (long long)s->held); }
  }
  int64_t room = room_of(s, gb);
  if (s->own_g) snprintf(os, sizeof os, " own=%lld", (long long)(s->own_g * gb));
  if (logging) { char ws[W_TEXT]; w_text(ws, sizeof ws, w, nw);
    say("plan k=%ld dev=%d w=%s wset=%lld need=%lld room=%lld pinned=%lld budget=%lld collected=%d allocated_since=%lld%s", k, dev, ws, (long long)(wset * gb),
        (long long)(need * gb), (long long)(room * gb), (long long)(s->pinned_g * gb), (long long)s->budget, collected, (long long)since[1], os); }
  /* beyond the budget beside the granules other computations pin (each once; W's own pinned granules count once) and the buffers of launches */
  if ((s->pinned_g + wfree + s->own_g) * gb > s->budget) { say("case k=%ld beyond", k); return plan_ends(s, mine, PA_SCHED_BEYOND); }
  if (need > room) {
    /* dead granules first: on the device with no unit on them (F6: storage of freed blocks smaller than a granule), taken off
       the list until they make the room, then home in runs, a prefetch a run (the second review: a move a granule paid the
       latency each); the walk counted.  A dead granule a computation pins or W needs cannot be: a pinned granule lies under
       a unit of the working set that pins it, and every unit lives until its block is freed (N1); one is said (sched-check
       refuses it) and kept */
    size_t nkeep = 0, npop = 0, cpop = 0; sdead *keep = NULL, *pop = NULL; int64_t freeing = 0;
    while (need > room_of(s, gb) + freeing && s->ndead) {
      sdead x = s->dead[--s->ndead]; sarena *r = &arenas[x.a]; n_dead++;
      if (r->alive && x.g < r->ng) r->deadmark[x.g] = 0;
      if (!r->alive || x.g >= r->ng || !r->belief[x.g] || r->nunits[x.g]) continue;   /* (no longer dead) */
      if (r->pins[x.g] || in_w_granule(dev, r, x.g, w, nw)) {
        say("dead-kept k=%ld base=%#lx", k, (unsigned long)(r->base + x.g * (size_t)gb));
        sdead *y = realloc(keep, (nkeep + 1) * sizeof *y); if (y) { keep = y; keep[nkeep++] = x; } continue;
      }
      if (npop == cpop) { size_t c = cpop ? 2 * cpop : 16; sdead *y = realloc(pop, c * sizeof *y); if (!y) break; pop = y; cpop = c; }
      pop[npop++] = x; freeing++;
    }
    for (size_t q = 0; q < nkeep; q++) { n_dead++; push_dead(dev, &arenas[keep[q].a], keep[q].g); }
    free(keep);
    if (npop) {
      say("case k=%ld dead", k);
      qsort(pop, npop, sizeof *pop, cmp_dead);
      for (size_t q = 0; q < npop; ) {
        size_t e = q + 1;
        while (e < npop && pop[e].a == pop[q].a && pop[e].g == pop[e - 1].g + 1) e++;
        if (move(dev, &arenas[pop[q].a], pop[q].g, pop[e - 1].g + 1, 0, 0, k, "dead", NULL) == PA_VEC_LOST) {
          for (; q < npop; q++) push_dead(dev, &arenas[pop[q].a], pop[q].g);   /* (V9a: they are where they were, and another plan may come before the loss is met) */
          free(pop); return plan_ends(s, mine, PA_SCHED_LOST);
        }
        q = e;
      }
    }
    free(pop);
    room = room_of(s, gb);
  }
  if (need > room) {
    /* a collection first only where the domain has taken, since the last one, at least what the plan lacks: a collection gives
       back at most that (the concept's "where it has taken anything" collected at every plan on a full device for a result of
       eight bytes) */
    int64_t shortfall = (need - room) * gb;
    if (!collected && since[1] >= shortfall) {
      say("case k=%ld collect shortfall=%lld taken=%lld", k, (long long)shortfall, (long long)since[1]); return plan_ends(s, mine, PA_SCHED_COLLECT);
    }
    /* evict: the candidates in the order of their lists, each asked where it lies when it comes up, until W's moves have room */
    say("case k=%ld evict shortfall=%lld taken=%lld", k, (long long)shortfall, (long long)since[1]);
    for (int c = 0; c < 8 && need > room_of(s, gb); c++) {
      sunit *u = s->lru_head[c];
      while (u && need > room_of(s, gb)) {   /* (the next by the key: a move home may take its neighbours out of the list) */
        n_lists++;
        if (!evictable(dev, u, w, nw)) { u = lt_after(s->lru_tree[c], u); continue; }   /* (X177d: by granules) */
        refresh(dev, u);
        /* (the third review of X177b+c, E1) what the refresh found already home has made room without a move: the walk
           asks again whether the plan still lacks room before it sends the candidate home */
        if (u->in_lru && evictable(dev, u, w, nw) && need > room_of(s, gb)) {
          say("evict k=%ld u=%d last=%llu kind=%s", k, u->id, (unsigned long long)u->last, u->kind == 1 ? "name" : u->kind == 3 ? "sum" : "value");
          if (send_home(dev, u, w, nw, k, "evict", NULL) == PA_VEC_LOST) return plan_ends(s, mine, PA_SCHED_LOST);
        }
        u = lt_after(s->lru_tree[c], u);
      }
    }
    if (need > room_of(s, gb)) {
      say("case k=%ld beyond room=%lld", k, (long long)(room_of(s, gb) * gb));
      if (logging) beyond_check(dev);
      return plan_ends(s, mine, PA_SCHED_BEYOND);
    }
  } else say("case k=%ld fits", k);
  /* W's granules to the device (a read copy where the unit is advised read-mostly), then its granules pinned.  (V9e) Of a range that the launch writes, a
     used block's granules that lie wholly in it go there without their contents where the device's record allows that; its first and last granule, which
     it may share with its neighbours, and memory that nobody has used go as ever.  Never where another range of W lies there: its contents are read */
  for (int j = 0; j < nw; j++) w[j].renewed = 0;
  for (int j = 0; j < nw; j++) {
    sarena *r; size_t g0, g1;
    if (!w[j].p || !granules(dev, (uintptr_t)w[j].p, w[j].n, &r, &g0, &g1)) continue;
    sunit *u = unit_at((uintptr_t)w[j].p); uint8_t as = (u && (u->advice & PA_VEC_ADV_READ_MOSTLY) && !w[j].writes) ? 2 : 1;
    if (u && (u->advice & PA_VEC_ADV_MAPPED) && !w[j].writes) continue;   /* (read where it lies) */
    size_t run = g1, w0 = g1, w1 = g1; int all = w[j].writes && u && u->unsure, how = 0;   /* (V9e) */
    if (w[j].writes && s->renew && u && !u->fresh) {
      uintptr_t p = (uintptr_t)w[j].p, e = p + w[j].n; int alone = 1;
      for (int q = 0; q < nw; q++) if (q != j && w[q].p && (uintptr_t)w[q].p < e && p < (uintptr_t)w[q].p + w[q].n) alone = 0;
      if (alone) { w0 = (p - r->base + (size_t)gb - 1) / (size_t)gb; w1 = (e - r->base) / (size_t)gb; }
    }
    for (size_t g = g0; g <= g1; g++) {
      int take = g < g1 && (all || !r->belief[g]) ? (g >= w0 && g < w1 ? 2 : 1) : 0;
      if (run != g1 && take != how) {
        int st = how == 2 ? renew(dev, r, run, g, k) : move(dev, r, run, g, 1, as, k, "operand", NULL);
        if (how == 2) w[j].renewed = 1;
        if (st == PA_VEC_LOST) return plan_ends(s, mine, PA_SCHED_LOST);
        run = g1;
      }
      if (take && run == g1) { run = g; how = take; }
    }
  }
  /* (N2) a granule a range of W writes holds no read copy behind the launch: believed the device's alone already (a loss while
     the computation is in flight takes it) */
  for (int j = 0; j < nw; j++) {
    sarena *r; size_t g0, g1;
    sunit *fu = w[j].writes && w[j].p ? unit_at((uintptr_t)w[j].p) : NULL; if (fu) fu->fresh = fu->unsure = 0;   /* (V9e: its pages have been touched, and asked for) */
    if (!w[j].writes || !w[j].p || !granules(dev, (uintptr_t)w[j].p, w[j].n, &r, &g0, &g1)) continue;
    for (size_t g = g0; g < g1; g++) if (r->belief[g] == 2) believe(dev, r, g, 1);
  }
  pin_w(dev, w, nw, 1);
  for (int j = 0; j < nw; j++) {
    sunit *u = w[j].p ? unit_at((uintptr_t)w[j].p) : NULL;
    if (u && u->dev == dev) { u->pins++; say("pin k=%ld u=%d", k, u->id); }
  }
  /* the computation in flight: the moves queued so far run before its launch (one ordered stream a device) */
  if (s->nflight == s->cflight) { int c = s->cflight ? 2 * s->cflight : 16; sflight *x = realloc(s->flight, (size_t)c * sizeof *x); if (x) { s->flight = x; s->cflight = c; } }
  if (s->nflight < s->cflight) { s->flight[s->nflight].k = k; s->flight[s->nflight].seq = s->qseq + 1; s->nflight++; }
  say("pinned k=%ld granules=%lld", k, (long long)s->pinned_g);
  unlock_mu();
  return PA_SCHED_GO;
}

/* behind a computation the device has done (ok) or not: pins, last uses, the settled moves, what it wrote; a result below
   `return` home (the unit stays, in no list: N1); the return rule; read-mostly advice on a value both sides read.  1 where
   moves home were queued (the layer waits for them: the host reads a result at once, and writes a name of the return rule
   next), PA_SCHED_LOST where a move met a lost device.
   The return rule (F7, and the second review's N4, N5): what the host took in the last pass (the faults the refreshes saw
   since the last return; a pass where it took nothing keeps what was returned the last time: the host found that at home,
   which tells nothing against it) goes home, those granules alone where they are at most half of the unit, the whole unit
   where they are more; nothing where nothing is known yet: the host's faults teach it.  One guess is made: a unit of at most
   RETURN_FIRST granules goes home whole at its first return where nothing is known (a name the table says the host uses
   next is small more often than not); after that, nothing until the faults have taught (a unit sent home whole at every
   return never learned the host's part: the host found it home and never faulted).
   (X177d) What goes home is what the host took in two passes in a row (both seen as faults): a host that takes other
   granules each pass (a different one, a different quarter: retmove, retquarter, rethalf of X176e's review) would find
   what was sent home untouched, and the device would take it back at its next plan, for nothing.  A granule sent home
   stays in the set while the host takes it, and that is invisible (it finds it at home): so the rule probes (the third
   look's C1): at the second return since the last probe, then twice as many after each probe the host answered, it sends
   nothing home (return-probe) and the unit stays on the device; at the next return, of the granules sent home before
   those the host took meanwhile (faults) stay in the set and the others are forgotten, and the interval doubles where any
   stays, up to PROBE_CAP returns, else starts again (the review of X177d, C1: without a cap a host that wrote for K passes
   was learned to have stopped up to K returns late; the cap is chosen by the table in doc/vec.md).  A host that takes the
   same granules every pass meets a probe every PROBE_CAP returns. */
/* (X177d) whether a return pays, by the device's facts: its prefetches home (`runs` of them, each move_lat, the `moved`
   granules at move_out_bw) against the host's faults it spares (`spared` granules at fault_out_bw: so the sim charges a
   host's fault, and a device's measure of fault_out_bw is the host reading what lies on the device, the faults' latency
   inside; shared.fault_lat is the device's first fault on what lies on the host, no figure of the host's).  The move back
   to the device is the same either way: a host's fault takes the granule home too (the sim's model; a device whose host
   fault takes less than a granule home would need that figure in its facts).  Facts missing: it pays, as before */
static int return_pays(int dev, size_t moved, size_t runs, size_t spared) {
  sdev *s = &devs[dev]; double g = (double)gran_of(dev);
  if (s->move_out_bw <= 0 || s->fault_out_bw <= 0) return 1;
  return (double)runs * s->move_lat + (double)moved * g / s->move_out_bw < (double)spared * g / s->fault_out_bw;
}
static int return_unit(int dev, sunit *u, long comp, const char *why, void **own) {
  sarena *r; size_t g0, g1;
  if (!granules(dev, u->base, u->bytes, &r, &g0, &g1)) return PA_VEC_OK;
  size_t ng = g1 - g0, nt = 0, nb = (u->ntouched + 7) / 8;
  if (u->touched && !u->retset) u->retset = calloc(nb, 1);
  if (u->touched && !u->prevtook) u->prevtook = calloc(nb, 1);
  if (u->touched && u->retset && u->prevtook) {
    if (u->probing) {   /* (X177d) the pass behind a probe: of what was sent home before, what the host took meanwhile stays */
      uint8_t kept = 0; u->probing = 0;
      for (size_t b = 0; b < nb; b++) { u->retset[b] &= u->touched[b]; kept |= u->retset[b]; }
      u->probe_every = !kept ? 0 : !u->probe_every ? 4 : 2u * u->probe_every < PROBE_CAP ? (uint16_t)(2 * u->probe_every) : PROBE_CAP;
    }
    for (size_t b = 0; b < nb; b++) { u->retset[b] |= u->touched[b] & u->prevtook[b]; u->prevtook[b] = u->touched[b]; u->touched[b] = 0; }   /* (two passes in a row) */
  }
  if (u->retset) for (size_t g = 0; g < ng && g < u->ntouched; g++) nt += (u->retset[g / 8] >> (g % 8)) & 1;
  if (!nt) {
    if (!u->returned && ng <= RETURN_FIRST) { u->returned = 1; return send_home(dev, u, NULL, 0, comp, why, own); }   /* (the first guess) */
    say("return-none k=%ld u=%d granules=%zu", comp, u->id, ng); return PA_VEC_OK;
  }
  u->returned = 1;
  if (!return_pays(dev, 2 * nt <= ng ? nt : ng, 2 * nt <= ng ? nt : 1, nt)) {   /* (X177d) the host's faults cost less than the moves */
    say("return-dear k=%ld u=%d granules=%zu of=%zu", comp, u->id, nt, ng); return PA_VEC_OK;
  }
  if (++u->since_probe >= (u->probe_every ? u->probe_every : 2)) {   /* (X177d) a probe: nothing goes home this time */
    u->since_probe = 0; u->probing = 1;
    say("return-probe k=%ld u=%d granules=%zu of=%zu", comp, u->id, nt, ng); return PA_VEC_OK;
  }
  if (2 * nt <= ng) {   /* the host's part: those granules alone */
    int st = PA_VEC_OK;
    for (size_t g = 0; g < ng && st != PA_VEC_LOST; g++)
      if (g < u->ntouched && ((u->retset[g / 8] >> (g % 8)) & 1)) st = send_granules(dev, u, r, g0 + g, g0 + g + 1, NULL, 0, comp, why, own);
    say("return-part k=%ld u=%d granules=%zu of=%zu", comp, u->id, nt, ng);
    if (!unit_on_device(u)) lru_remove(u);
    return st;
  }
  return send_home(dev, u, NULL, 0, comp, why, own);
}
/* (X177d) a piece of a computation cut into pieces ends: its pins go, its units' last uses, the moves settled and what it
   wrote as for a whole computation; then its granules stay (mode 1, the kept part) or go home (mode 2, streamed: a piece
   behind the kept part is the most recently used, and the next pieces need the room; a granule the next piece pins stays;
   mode 4, the first piece behind the kept part: a range's first granule that the piece before shares stays with it);
   the rules behind a computation (results, the return rule, advice) wait for the end of the whole (mode 3, comp 0: its own
   number, its working set the whole's in the log) */
static const char *const mode_name[5] = { "", "keep", "stream", "finish", "edge" };
static int done_mode(const pa_vec_device *d, const pa_sched_range *w, int nw, long comp, int ok, int mode, long cut, int64_t piece, int64_t keep, int shared, void **own);
int pa_sched_done(const pa_vec_device *d, const pa_sched_range *w, int nw, long comp, int ok) { return done_mode(d, w, nw, comp, ok, 0, 0, 0, 0, 0, NULL); }
int pa_sched_done_own(const pa_vec_device *d, const pa_sched_range *w, int nw, long comp, int ok, void **own) { return done_mode(d, w, nw, comp, ok, 0, 0, 0, 0, 0, own); }
int pa_sched_done_mode(const pa_vec_device *d, const pa_sched_range *w, int nw, long comp, int ok, int mode, long cut, int64_t piece,
                       int64_t keep, int shared) { return done_mode(d, w, nw, comp, ok, mode, cut, piece, keep, shared, NULL); }
int pa_sched_finish_own(const pa_vec_device *d, const pa_sched_range *w, int nw, int ok, long cut, int64_t piece, void **own) { return done_mode(d, w, nw, 0, ok, 3, cut, piece, 0, 0, own); }
/* (V9a) behind such a launch: what was promised to it is the budget's again (what the driver gave stays counted until it goes back) */
void pa_sched_own_done(const pa_vec_device *d, int64_t bytes, long comp) {
  if (bytes <= 0) return;
  lock_mu(); int dev = sched_dev_of(d);
  if (dev >= 0) {
    int64_t gb = (int64_t)gran_of(dev), mine = (bytes + gb - 1) / gb;
    devs[dev].own_g -= mine; say("buffers k=%ld dev=%d back=%lld", comp, dev, (long long)(mine * gb));
  }
  unlock_mu();
}
void pa_sched_buffers_done(const pa_vec_device *d, int64_t bytes, long comp, int ok) { pa_sched_own_done(d, bytes, comp); (void)done_mode(d, NULL, 0, comp, ok, 0, 0, 0, 0, 0, NULL); }
int pa_sched_plan_own_done(const pa_vec_device *d, const pa_sched_range *w, int nw, int64_t bytes, long comp, int ok, void **own) {
  pa_sched_own_done(d, bytes, comp);
  return own ? pa_sched_done_own(d, w, nw, comp, ok, own) : pa_sched_done(d, w, nw, comp, ok);
}
/* (V9a) a device was lost and no block in use lost its values: what is left of its shared memory lies at home, whatever was believed (a loop behind the
   loss asked the lost device for a move home, and took its answer for a loss of its own) */
void pa_sched_lost_home(const pa_vec_device *d) {
  lock_mu(); int dev = sched_dev_of(d);
  if (dev >= 0) {
    devs[dev].settled = devs[dev].qseq + 1; devs[dev].own_seen = devs[dev].qseq; say("lost-home dev=%d", dev);
    for (int i = 0; i < narenas; i++) if (arenas[i].alive && arenas[i].dev == dev) {
      for (size_t g = 0; g < arenas[i].ng; g++) if (arenas[i].belief[g]) believe(dev, &arenas[i], g, 0);
      list_units_on(dev, &arenas[i], 0, arenas[i].ng, 0);
    }
  }
  unlock_mu();
}
static int done_mode(const pa_vec_device *d, const pa_sched_range *w, int nw, long comp, int ok, int mode, long cut, int64_t piece, int64_t keep, int shared, void **own) {
  lock_mu();
  int dev = sched_dev_of(d), moved = 0, lost = 0;
  if (dev < 0) { unlock_mu(); return 0; }
  sdev *s = &devs[dev]; uint64_t now = ++clock_uses;
  char ws[W_TEXT]; ws[0] = 0; if (logging) w_text(ws, sizeof ws, w, nw);   /* (X226) the working set given at the end, which the judge holds to its plan's */
  if (mode == 3) { comp = next_comp++; say("after k=%ld ok=%d mode=finish cut=%ld dev=%d w=%s", comp, ok, cut, dev, ws); goto rules; }
  if (mode == 4) say("after k=%ld ok=%d mode=%s cut=%ld piece=%lld keep=%lld w=%s", comp, ok, mode_name[mode], cut, (long long)piece, (long long)keep, ws);
  else if (mode) say("after k=%ld ok=%d mode=%s cut=%ld piece=%lld w=%s", comp, ok, mode_name[mode], cut, (long long)piece, ws);
  else say("after k=%ld ok=%d w=%s", comp, ok, ws);
  pin_w(dev, w, nw, -1);
  for (int j = 0; j < nw; j++) {
    sunit *u = w[j].p ? unit_at((uintptr_t)w[j].p) : NULL;
    if (!u || u->dev != dev) continue;
    if (u->pins > 0) u->pins--;
    if (u->seen_after == comp) continue;   /* (a unit two ranges of W hold: once) */
    u->seen_after = comp;
    say("unpin k=%ld u=%d", comp, u->id);
    lru_remove(u); u->last = now;   /* (out of its list while its key changes) */
    if (!ok) { if (unit_on_device(u)) lru_insert(u); continue; }
    u->offered = 1; u->on_device_once = 1;
    ssite *st = site_of(u->site); if (st) st->offered++;
    lru_insert(u);
  }
  /* the computation's moves have run (it ended: everything queued before its launch has); what it wrote lies on the device alone (F3) */
  for (int f = 0; f < s->nflight; f++) if (s->flight[f].k == comp) {
    if (ok && s->flight[f].seq > s->settled) s->settled = s->flight[f].seq;
    s->flight[f] = s->flight[--s->nflight]; break;
  }
  if (ok) for (int j = 0; j < nw; j++) {
    sarena *r; size_t g0, g1;
    if (!w[j].writes || !w[j].p || !granules(dev, (uintptr_t)w[j].p, w[j].n, &r, &g0, &g1)) continue;
    for (size_t g = g0; g < g1; g++) if (r->belief[g] != 1) believe(dev, r, g, 1);
  }
  say("settled k=%ld seq=%llu", comp, (unsigned long long)s->settled);
  int64_t left = mode == 4 ? keep : 0;   /* (the review of X177d, C3: the granules of the piece across the bound that it keeps) */
  if ((mode == 2 || mode == 4) && ok) for (int j = 0; j < nw && !lost; j++) {   /* (X177d) streamed: the piece's granules home, but those pinned */
    sunit *u = w[j].p ? unit_at((uintptr_t)w[j].p) : NULL; sarena *r; size_t g0, g1;
    if (!u || u->dev != dev || !granules(dev, (uintptr_t)w[j].p, w[j].n, &r, &g0, &g1)) continue;
    if (mode == 4 && shared && (uintptr_t)w[j].p % gran_of(dev)) g0++;   /* (the granule the piece before shares stays) */
    if (mode == 4) { size_t k = left < (int64_t)(g1 - g0) ? (size_t)left : g1 - g0; g0 += k; left -= (int64_t)k; }   /* (up to the bound) */
    if (g0 < g1) lost = send_granules(dev, u, r, g0, g1, NULL, 0, comp, "stream", own) == PA_VEC_LOST;   /* (a unit left with nothing on the
                                                   device leaves its list in the move: list_units_on) */
  }
  if (mode == 1 || mode == 2 || mode == 4) goto end;
rules:
  for (int j = 0; ok && j < nw && !lost; j++) {
    sunit *u = w[j].p ? unit_at((uintptr_t)w[j].p) : NULL;
    if (!u || u->dev != dev || u->seen_returns == comp) continue;
    u->seen_returns = comp;
    ssite *st = site_of(u->site);
    if (w[j].writes && u->kind != 1 && (int64_t)u->bytes < s->ret) {   /* a result the layer reads at once: home */
      say("return k=%ld u=%d why=result", comp, u->id); moved |= unit_on_device(u) > 0;
      lost = send_home(dev, u, NULL, 0, comp, "result", own) == PA_VEC_LOST;
      /* a map's result is a row the program holds: its unit lives on until the collector frees its block, in no list while it
         lies at home (the second review, N1: a loss must count it, and its next use is planned); a sum's value the layer
         reads now and the program never holds: no unit any more */
      if (u->kind == 3) { say("handed k=%ld u=%d", comp, u->id); drop_unit(u); }
      continue;
    }
    if (u->kind == 1 && st && ((st->known && (st->writes == 2 || st->reads == 2)) || st->back_and_forth > 0)) {
      say("return k=%ld u=%d why=%s", comp, u->id, st->back_and_forth > 0 ? "history" : "site");
      int64_t before = unit_on_device(u);
      lost = return_unit(dev, u, comp, "return", own) == PA_VEC_LOST;
      moved |= unit_on_device(u) < before;
      continue;
    }
    if (!w[j].writes && u->kind == 2 && u->host_touched && s->be->advise && !(u->advice & PA_VEC_ADV_READ_MOSTLY) && advise_unit(u))
      say("advise k=%ld u=%d advice=read-mostly", comp, u->id);
  }
end:
  say("done k=%ld ok=%d", comp, ok);
  unlock_mu();
  return lost ? PA_SCHED_LOST : moved;
}
/* the host does the computation: what of its operands lies on a device comes home first, by prefetches; 1 where moves were
   queued (the layer waits for them before the host reads), PA_SCHED_LOST where one met a lost device */
static int home_ways(const pa_sched_range *w, int nw, long *comp, pa_sched_way *way, int own);
int pa_sched_home(const pa_sched_range *w, int nw, long *comp) {
  pa_sched_way way[PA_SCHED_WAYS]; int n = home_ways(w, nw, comp, way, 0);
  for (int j = 0; j < n; j++) if (way[j].lost) return PA_SCHED_LOST;
  return n > 0;
}
int pa_sched_home_ways(const pa_sched_range *w, int nw, long *comp, pa_sched_way *way) { return home_ways(w, nw, comp, way, 1); }
static int home_ways(const pa_sched_range *w, int nw, long *comp, pa_sched_way *way, int own) {
  lock_mu();
  long k = *comp ? *comp : next_comp++; *comp = k; int n = 0;
  if (logging) { char ws[W_TEXT]; w_text(ws, sizeof ws, w, nw); say("host k=%ld w=%s", k, ws); }
  for (int j = 0; j < nw; j++) {
    sunit *u = w[j].p ? unit_at((uintptr_t)w[j].p) : NULL;
    if (!u || u->dev < 0 || u->seen_home == k) continue;
    u->seen_home = k;
    if (!unit_on_device(u)) continue;
    int i = 0; while (i < n && way[i].d != devs[u->dev].d) i++;
    if (i == n) way[n++] = (pa_sched_way){ devs[u->dev].d, NULL, 0 };
    if (way[i].lost) continue;
    say("home k=%ld u=%d", k, u->id); way[i].lost = send_home(u->dev, u, NULL, 0, k, "host_work", own ? &way[i].mark : NULL) == PA_VEC_LOST;
  }
  unlock_mu();
  return n;
}
/* (X177f; the review's F2) a division's host part: of each range only the granules it covers come home (the unit's
   others stay where they lie: the device's part, planned behind, needs them there); 1 where a move was queued */
int pa_sched_home_part(const pa_sched_range *w, int nw, long *comp) { return pa_sched_home_own(w, nw, comp, NULL); }
int pa_sched_home_own(const pa_sched_range *w, int nw, long *comp, void **own) {
  lock_mu();
  long k = *comp ? *comp : next_comp++; *comp = k; int moved = 0, lost = 0;
  if (logging) { char ws[W_TEXT]; w_text(ws, sizeof ws, w, nw); say("host-part k=%ld w=%s", k, ws); }
  for (int j = 0; j < nw && !lost; j++) {
    sunit *u = w[j].p && w[j].n ? unit_at((uintptr_t)w[j].p) : NULL;
    sarena *r; size_t g0, g1;
    if (!u || u->dev < 0 || !granules(u->dev, (uintptr_t)w[j].p, w[j].n, &r, &g0, &g1)) continue;
    int any = 0;
    for (size_t g = g0; g < g1 && !any; g++) any = r->belief[g] && !r->pins[g];
    if (!any) continue;
    say("home-part k=%ld u=%d base=%#lx bytes=%zu", k, u->id, (unsigned long)(uintptr_t)w[j].p, w[j].n);
    lost = send_granules(u->dev, u, r, g0, g1, NULL, 0, k, "host_part", own) == PA_VEC_LOST; moved = 1;
    if (!unit_on_device(u)) lru_remove(u);
  }
  unlock_mu();
  return lost ? PA_SCHED_LOST : moved;
}
/* an offer that found an operand on the host (domain 1) whose site learns: noted, for the next block of the site */
void pa_sched_offered_on_host(const void *p) {
  lock_mu();
  sunit *u = p ? unit_at((uintptr_t)p) : NULL;
  if (u && u->domain == 1 && !u->offered) { ssite *st = site_of(u->site); if (st) st->host_offered++; u->offered = 1; say("offered-on-host u=%d", u->id); }
  unlock_mu();
}
/* (V11) `verify`: the host is about to read these ranges, for it does a computation again.  What of them lies on a device alone will come home by its faults, and is to go
   back behind the comparison, so that the run goes on as without the word.  So it is noted before: the granules believed there that lie there, by the backend's own answer
   where it has one (the host may have taken one home already, for a marked iteration say, and there it stays).  Nothing is learnt from the answer.  NULL: nothing, or no storage */
struct pa_sched_lay { long k; int n, cap; struct { int dev, arena; size_t g0, g1; int unit; } run[]; };   /* (the arena by its number: the table moves when it grows, and others make rows meanwhile) */
pa_sched_lay *pa_sched_lies(const pa_sched_range *w, int nw) {
  static long looks; pa_sched_lay *l = NULL; lock_mu(); const long k = ++looks;
  if (logging) { char ws[W_TEXT]; w_text(ws, sizeof ws, w, nw); say("lies-begin look=%ld w=%s", k, ws); }
  for (int j = 0; j < nw; j++) {
    sunit *u = w[j].p && w[j].n ? unit_at((uintptr_t)w[j].p) : NULL; sarena *r; size_t g0, g1; int any = 0;
    if (!u || u->dev < 0 || !granules(u->dev, (uintptr_t)w[j].p, w[j].n, &r, &g0, &g1)) continue;
    for (size_t g = g0; g < g1 && !any; g++) any = r->belief[g] == 1;
    if (!any) continue;
    const int told = ask_where(u->dev, r, g0, g1); const size_t gb = gran_of(u->dev);
    for (size_t g = g0; g < g1; ) {
      if (r->belief[g] != 1 || (told && !map_buf[g - g0])) { g++; continue; }
      size_t e = g; while (e < g1 && r->belief[e] == 1 && !(told && !map_buf[e - g0])) e++;
      if (!l || l->n == l->cap) {
        const int cap = l ? 2 * l->cap : 8; pa_sched_lay *x = realloc(l, sizeof *x + (size_t)cap * sizeof x->run[0]); if (!x) break;
        if (!l) { x->n = 0; x->k = k; }
        l = x; l->cap = cap;
      }
      l->run[l->n].dev = u->dev; l->run[l->n].arena = r->idx; l->run[l->n].g0 = g; l->run[l->n].g1 = e; l->run[l->n].unit = u->id; l->n++;
      say("lies look=%ld u=%d dev=%d base=%#lx bytes=%zu", k, u->id, u->dev, (unsigned long)(r->base + g * gb), (e - g) * gb);
      g = e;
    }
  }
  say("lies-end look=%ld", k); unlock_mu(); return l;
}
/* Behind it: the belief says still that they lie there (what another task's plan has sent home meanwhile stays at home), and it is what the run without the word goes by; so
   no move is numbered and no use noted.  Nothing goes to a device that is set aside.  The devices whose moves the caller waits for, a bit each by the layer's numbers; *lost
   those that were lost */
unsigned pa_sched_again(pa_sched_lay *l, unsigned *lost) {
  unsigned moved = 0; if (!l) return 0;
  lock_mu(); say("again-begin look=%ld", l->k);
  for (int j = 0; j < l->n; j++) {
    const int dev = l->run[j].dev; sdev *s = &devs[dev]; sarena *r = &arenas[l->run[j].arena]; const size_t gb = gran_of(dev), g1 = l->run[j].g1;
    if (__atomic_load_n(&s->d->set_aside, __ATOMIC_ACQUIRE) || *lost >> s->index & 1) continue;
    for (size_t g = l->run[j].g0; g < g1; ) {
      if (r->belief[g] != 1) { g++; continue; }
      size_t e = g; while (e < g1 && r->belief[e] == 1) e++;
      int st = s->be->prefetch(s->d, (void *)(r->base + g * gb), (e - g) * gb, 1);
      say("again u=%d dev=%d base=%#lx bytes=%zu status=%d", l->run[j].unit, dev, (unsigned long)(r->base + g * gb), (e - g) * gb, st);
      if (st == PA_VEC_OK) moved |= 1u << s->index;
      if (st == PA_VEC_LOST) { *lost |= 1u << s->index; break; }
      g = e;
    }
  }
  say("again-end"); unlock_mu(); free(l); return moved;
}
const pa_vecsite *pa_sched_site_at(const void *p) {
  lock_mu(); const sunit *u = p ? unit_at((uintptr_t)p) : NULL; const pa_vecsite *s = u ? u->site : NULL; unlock_mu();
  return s;
}
/* a lost device (D89) whose backend cannot say what it held: the units believed to lie only there (not as a read copy, asked
   of `where` once more where the backend can tell: everything queued before the loss has run) that are still in use behind
   the collection; 1 where one is.  Its decisions are logged under the lock (the review: a line of another thread's plan
   was never split) */
/* the counts of its work, for the layer's report (PA68_VEC_VERBOSE=1): the cost checks bound them per offer */
void pa_sched_report(void (*out)(const char *line)) {
  char b[300];
  lock_mu();
  n_steps = n_tree + n_lists + n_gran;
  n_steps += n_dead;
  snprintf(b, sizeof b, "pa68 vec: scheduler: units %ld (at most %ld), listed at most %ld, steps %lld (the treap %lld, the lists %lld, granules %lld, the dead %lld)",
           nunits_all, n_units_max, n_listed_max, n_steps, n_tree, n_lists, n_gran, n_dead);
  unlock_mu();
  out(b);
}
/* (the review of X177d, O1, O2) A loss's lines are one block under our lock: the units of the device are listed and the
   collector asked which of their blocks are in use first (not under our lock: the lock order), then, at once under it, the
   settling, the refreshes, the checks and the end, so that nothing of another thread's comes between (two tasks that met
   the loss at once wrote their lines into each other).  A unit listed after the question is counted live: it could not be
   asked, and D89 errs on the side of the end.  A device the scheduler does not plan (memory of its own) writes nothing and
   holds nothing of the program alone: its buffers are copies (it wrote an end with no beginning) */
void pa_sched_lost_answered(const pa_vec_device *d, int dead) {
  lock_mu(); int dev = sched_dev_of(d);
  if (dev >= 0) say("lost-answer dev=%d dead=%d", dev, dead);
  unlock_mu();
}
struct asked { uintptr_t base; size_t bytes; int id, live; };
static int asked_order(const void *x, const void *y) {
  const struct asked *a = x, *b = y;
  return a->base != b->base ? (a->base < b->base ? -1 : 1) : (a->id > b->id) - (a->id < b->id);
}
int pa_sched_lost(const pa_vec_device *d, int (*live)(const void *p, size_t n)) {
  lock_mu();
  int dev = sched_dev_of(d), dead = 0;
  if (dev < 0) { unlock_mu(); return 0; }
  long nall = 0, na = 0; sunit **all = all_units(&nall);
  struct asked *ask = malloc((size_t)(nall > 0 ? nall : 1) * sizeof *ask);
  for (long i = 0; ask && all && i < nall; i++) if (all[i]->dev == dev) ask[na++] = (struct asked){ all[i]->base, all[i]->bytes, all[i]->id, 1 };
  free(all);
  unlock_mu();
  if (!ask) return 1;   /* (no room to look: a unit may be live) */
  asking_the_collector("whether a block is live");
  for (long k = 0; k < na; k++) ask[k].live = live((const void *)ask[k].base, ask[k].bytes) != 0;
  qsort(ask, (size_t)na, sizeof *ask, asked_order);
  lock_mu();
  sdev before = devs[dev]; devs[dev].settled = devs[dev].qseq + 1; say("lost-begin dev=%d", dev);
  all = all_units(&nall);
  long *there = all ? malloc((size_t)(nall > 0 ? nall : 1) * sizeof *there) : NULL, nt = 0;
  if (!there) dead = 1;   /* (no room to look: a unit may be live) */
  for (long i = 0; there && i < nall; i++) {
    sunit *u = all[i]; sarena *r; size_t g0, g1;
    if (u->dev != dev || !granules(dev, u->base, u->bytes, &r, &g0, &g1)) continue;
    int told = refresh(dev, u), on = 0; for (size_t g = g0; g < g1; g++) on |= told ? r->belief[g] == 1 : not_known_home(&before, r, g);   /* (the backend's answer says where it lies) */
    if (on) there[nt++] = i;
  }
  for (long t = 0; t < nt; t++) {
    sunit *u = all[there[t]]; struct asked key = { u->base, 0, u->id, 0 }, *f = bsearch(&key, ask, (size_t)na, sizeof *ask, asked_order);
    int lv = f ? f->live : 1;
    say("lost-check u=%d live=%d", u->id, lv); dead |= lv;
  }
  say("lost-end dev=%d dead=%d", dev, dead);
  unlock_mu();
  free(all); free(there); free(ask);
  return dead;
}
