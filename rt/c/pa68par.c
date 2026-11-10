/* pa68par.c - the parallel runtime (WP R0, plan/r0_design.md): worker threads, the task queue, the joins of DPAR and
   DPAR FOR with failure selection by the least index (spec 5.11.2), futures (5.8, 5.9, 8.6), the failure outcomes of
   tasks (5.11.1) and the logical task paths (8.8).  Linked from libpa68rt.a; the emitted code calls the pa_x_ entry
   points declared in pa68rt.h.
   Model: a task is a routine value with captured arguments and a result slot (the record pa_task, whose first 56 bytes
   are the future record the emitted thunks read).  A DPAR spawns one task per unit, a DPAR FOR one task per chunk of
   iterations, an ASYNC a pending future.  With one worker (PA68_WORKERS=1, the default) children run at the spawn in
   index order; with more, tasks go to a queue that idle worker threads and the joining task itself drain (a parked task
   helps with its logical descendants only, see pop_descendant).  A failing task records its
   outcome and unwinds to the worker's task entry; a join drops the queued children after the least failing index k once
   no child before k is unfinished, cancels the running ones at their next poll (R0.4) and raises k's outcome in the
   parent; an AWAIT of a
   failed future raises the outcome with the await position appended (5.11.3).  A future awaited while pending runs in
   the awaiting worker; one running elsewhere is waited for; a cycle through this worker's running tasks is the deadlock
   failure of stage 0.  Each worker has its own data stack, environ counter, task path and frame chain (the PA_TLS
   state).  A collection stops the world (R0.3): the worker that takes the request waits until every other worker is
   parked or has stopped at a poll with its roots published, scans them all (pa_x_collect in rt/c/pa68main.c) and
   releases them. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <time.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#if defined(__x86_64__)
#include <emmintrin.h>
#endif
#include "pa68rt.h"
static const char *pa_pos(int64_t node) { return pa_pos_hook ? pa_pos_hook(node) : "?"; }   /* the program's positions */

/* ---- the group: the join of the children of one DPAR or DPAR FOR ---- */
struct pa_group {
  int64_t n;                   /* children */
  int64_t ntasks, done;        /* tasks (a unit, or a chunk of iterations, each) and how many have completed */
  int64_t failed;              /* the least failing child index so far, 0: none */
  pa_failure *failure;         /* its outcome */
  uint8_t *task_done;          /* per task: completed */
  int64_t *task_first;         /* per task: its first child index */
  char *path; const char *kind;   /* the creator's path; the construct: a child's path is path/KIND@position[index] (8.8) */
  int64_t node, env_seed;
  int inline_mode;             /* one worker: children run at the spawn, in index order */
  int fixed;                   /* the outcome is fixed: queued tasks of this group are dropped */
  int64_t refs;                /* the tasks and the joiner */
};

/* ---- the worker's state ---- */
static __thread pa_task *pa_cur_task = NULL;   /* the task this worker runs, NULL in the user task */
static __thread jmp_buf pa_task_jb;             /* where the running task's failure unwinds to */
static __thread int pa_worker = 0;              /* the worker number, 0 the main thread */

/* ---- the pool ---- */
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t done_cv = PTHREAD_COND_INITIALIZER;   /* a task completed */
static pthread_cond_t *idle_cv = NULL;                      /* per worker: there is work for it (a queued task, a call to a long copy) */
static uint8_t *idle = NULL;                                /* per worker: parked in its loop with nothing to do (under mu) */
static int nidle = 0;
static void mem_init(void);                                 /* the long copy, below */
static int nworkers = 1, threads_started = 0;
static pa_task *qhead = NULL, *qtail = NULL;
static int64_t nqueued = 0, nrunning = 0;                  /* queued tasks; tasks the worker threads took */
static pa_task **waits_on = NULL;                          /* per worker: the future it is parked on (under mu) */
/* stop-the-world collection (R0.3) */
typedef struct { void *frame_top; char *ds_base, *ds_top; pa_task *task; } pa_roots;
static pa_roots *roots = NULL;     /* per worker: its roots as published when it parked or stopped (under mu) */
static int collecting = 0;         /* a collection is in progress: a worker reaching a poll or waking from a park waits for its end */
static int active = 1;             /* workers running compiled code (the main thread from the start); the collector waits for active == 1 */
static pthread_cond_t gc_cv = PTHREAD_COND_INITIALIZER;   /* the last running worker stopped; the collection ended */
static int cancelling = 0;         /* groups whose outcome is fixed with children still running: pa_gc_pending stays raised for them (R0.4) */
extern int32_t pa68_gc_due(void);  /* a collection is due by the allowance (rt/sys/src/gc.rs) */
static pa_task main_task;                                  /* the user task's record: the root of every dynamic chain */
extern void pa68_gc_multi(void);                           /* the allocator locks from now on (rt/sys/src/gc.rs) */
void pa_x_fiber_mark(void);

static void lock(void) { pthread_mutex_lock(&mu); }
static void unlock(void) { pthread_mutex_unlock(&mu); }
static pa_task *cur(void) { return pa_cur_task ? pa_cur_task : &main_task; }
/* under mu: this worker is about to wait (or has stopped at a poll): its roots published, no longer active; and back */
static void park_begin(void) {
  pa_roots *r = &roots[pa_worker]; r->frame_top = pa_gc_frame_top; r->ds_base = pa_ds_base; r->ds_top = pa_ds_top; r->task = pa_cur_task;
  if (--active == 1 && collecting) pthread_cond_broadcast(&gc_cv);
}
static void park_end(void) {
  while (collecting) pthread_cond_wait(&gc_cv, &mu);   /* not into compiled code while a collection scans */
  active++;
}
static void park(pthread_cond_t *cv) { park_begin(); pthread_cond_wait(cv, &mu); park_end(); }

static int64_t env_int(const char *name, int64_t dflt) {
  uint8_t buf[64]; int64_t n = pa68_sys_getenv((const uint8_t *)name, strlen(name), buf, sizeof buf - 1);
  if (n < 0) return dflt;
  buf[n] = 0; char *end; long v = strtol((char *)buf, &end, 10);
  return *end == 0 && end != (char *)buf ? v : dflt;
}
void pa_x_pool_init(void) {
  int64_t n = env_int("PA68_WORKERS", 1);
  if (n == 0) n = sysconf(_SC_NPROCESSORS_ONLN);
  if (n < 1) n = 1;
  if (n > 4096) n = 4096;
  nworkers = (int)n;
  waits_on = (pa_task **)calloc((size_t)nworkers, sizeof *waits_on); roots = (pa_roots *)calloc((size_t)nworkers, sizeof *roots);
  idle = (uint8_t *)calloc((size_t)nworkers, 1); idle_cv = (pthread_cond_t *)calloc((size_t)nworkers, sizeof *idle_cv);
  for (int w = 0; w < nworkers; w++) pthread_cond_init(&idle_cv[w], NULL);
  mem_init();
  memset(&main_task, 0, sizeof main_task); main_task.state = PA_FUT_RUNNING; main_task.worker = 0; main_task.path = "main";
}
/* the collector's roots inside the pool (8.4): every worker's running tasks (a task record is referenced from the worker's
   state, not from any frame, and the thunk reads it after the body returns) and the queue; a marked record keeps its
   environ, arguments, parent chain and results alive, being scanned as words */
void pa_x_pool_mark(void) {
  for (pa_task *t = pa_cur_task; t; t = t->below) pa68_gc_mark_words(&t, sizeof t);
  lock();
  if (threads_started) for (int w = 0; w < nworkers; w++) if (w != pa_worker) for (pa_task *t = roots[w].task; t; t = t->below) pa68_gc_mark_words(&t, sizeof t);
  for (pa_task *t = qhead; t; t = t->next) pa68_gc_mark_words(&t, sizeof t);
  unlock();
  pa_x_fiber_mark();
}
/* a collection is due (pa_gc_pending): yields 1 to the worker that collects, once every other worker is parked or stopped;
   a worker arriving while another collects publishes its roots, stops until the end and yields 0 */
/* a child of a group whose outcome is fixed, running an index after the failing one: its result is never consulted (5.11.2
   step 3), so it stops here, at its poll (8.6: cancellation points are the polls) */
static int cancelled(const pa_task *t) { return t && t->group && __atomic_load_n(&t->group->fixed, __ATOMIC_ACQUIRE) && t->at > t->group->failed; }
void pa_x_cancel_poll(void) { if (cancelled(pa_cur_task)) longjmp(pa_task_jb, 2); }   /* the C backend's poll at loop heads (no collection there) */
int pa_x_stop_world(void) {
  if (cancelled(pa_cur_task)) longjmp(pa_task_jb, 2);
  if (!threads_started) return 1;
  lock();
  if (collecting) { park_begin(); park_end(); unlock(); return 0; }
  if (!pa_gc_pending || !pa68_gc_due()) { unlock(); return 0; }   /* the collection this poll saw is over, or the poll was raised for a cancellation */
  collecting = 1;
  while (active > 1) pthread_cond_wait(&gc_cv, &mu);
  unlock();
  return 1;
}
void pa_x_resume_world(void) { lock(); collecting = 0; if (cancelling > 0) __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE); pthread_cond_broadcast(&gc_cv); unlock(); }   /* the sweep cleared the flag: raised again while cancellations are outstanding */
/* the roots of worker w for the collector: this worker's from its state, another's as published; 0 beyond the workers */
int pa_x_worker_roots(int w, void **frame_top, char **ds_base, char **ds_top) {
  if (w < 0 || w >= (threads_started ? nworkers : 1)) return 0;
  if (w == pa_worker) { *frame_top = pa_gc_frame_top; *ds_base = pa_ds_base; *ds_top = pa_ds_top; }
  else { *frame_top = roots[w].frame_top; *ds_base = roots[w].ds_base; *ds_top = roots[w].ds_top; }
  return 1;
}

/* ---- failure outcomes ---- */
static pa_failure *new_failure(int status, const char *text, const char *note) {
  pa_failure *f = (pa_failure *)malloc(sizeof *f); size_t a = strlen(text), b = note ? strlen(note) : 0;
  f->status = status; f->text = (char *)malloc(a + b + 1); memcpy(f->text, text, a); if (note) memcpy(f->text + a, note, b); f->text[a + b] = 0;
  return f;
}
static void free_failure(pa_failure *f) { if (f) { free(f->text); free(f); } }
/* raises f in the current context: recorded in the running task, which unwinds; or the program ends (8.8) */
static int session = 0;   /* a JIT session (X6b): a failure of the main thread ends the input, not the process (pa_x_jit_load runs the entry under pa_stop_jb) */
void pa_x_session_begin(void) { session = 1; }
static void raise_failure(pa_failure *f) {
  if (pa_cur_task) { free_failure(pa_cur_task->failure); pa_cur_task->failure = f; longjmp(pa_task_jb, 1); }
  pa68_sys_flush(1); pa_write_cstr(2, f->text);
  if (session) { pa_status = f->status; free_failure(f); longjmp(pa_stop_jb, 1); }
  pa68_sys_exit(f->status);
}
void pa_x_raise_text(int status, const char *text) { raise_failure(new_failure(status, text, NULL)); }
static pa_failure *with_note(const pa_failure *f, int64_t node) {   /* the outcome propagated through an AWAIT at node (5.11.3) */
  char note[1024]; note[0] = 0; pa_append_cstr(note, sizeof note, pa_pos(node)); pa_append_cstr(note, sizeof note, ": note: propagated through AWAIT\n");
  return new_failure(f->status, f->text, note);
}

/* ---- task paths (8.8) ---- */
static char *path_of_future(int64_t node) {   /* the current path, /ASYNC@position, malloc'd */
  pa_task_path_sync();
  char seg[512]; seg[0] = 0; pa_append_cstr(seg, sizeof seg, "/ASYNC@"); pa_append_cstr(seg, sizeof seg, pa_pos(node));
  size_t a = (size_t)pa_task_path_len, b = strlen(seg); char *p = (char *)malloc(a + b + 1);
  memcpy(p, pa_task_path, a); memcpy(p + a, seg, b + 1); return p;
}
static char *copy_path(void) { pa_task_path_sync(); char *p = (char *)malloc((size_t)pa_task_path_len + 1); memcpy(p, pa_task_path, (size_t)pa_task_path_len + 1); return p; }
static void set_path(const char *path) {   /* the worker's path */
  size_t a = strlen(path); if (a >= sizeof pa_task_path - 1) a = sizeof pa_task_path - 1;
  memcpy(pa_task_path, path, a); pa_task_path[a] = 0; pa_task_path_len = (int)a;
}
static void set_child_path(const pa_group *g, int64_t node) {   /* the worker's path up to the index: the group's path, /KIND@position[ */
  set_path(g->path);
  pa_append_cstr(pa_task_path, sizeof pa_task_path, "/"); pa_append_cstr(pa_task_path, sizeof pa_task_path, g->kind); pa_append_cstr(pa_task_path, sizeof pa_task_path, "@");
  pa_append_cstr(pa_task_path, sizeof pa_task_path, pa_pos(node)); pa_append_cstr(pa_task_path, sizeof pa_task_path, "[");
  pa_task_path_len = (int)strlen(pa_task_path);
}
static void set_index(int base, int64_t index) {   /* the worker's path: index] after the base */
  pa_task_path_len = base; pa_task_path[base] = 0;
  pa_append_int(pa_task_path, sizeof pa_task_path, index); pa_append_cstr(pa_task_path, sizeof pa_task_path, "]"); pa_task_path_len = (int)strlen(pa_task_path);
}

/* ---- tasks ---- */
static pa_task *new_task(int kind, void (*run)(pa_task *), pa_frame *env, void *args, int64_t scope, int64_t node) {
  pa_task *t = (pa_task *)pa_heap(sizeof(pa_task));   /* scanned as words: the environ and the arguments stay alive with the task */
  t->kind = kind; t->state = PA_FUT_PENDING; t->run = run; t->env = env; t->args = args; t->scope = scope; t->node = node;
  t->parent = cur(); t->env_seed = pa_env_counter; t->worker = -1;
  return t;
}
static void fix_outcome(pa_group *g);
static void release_group(pa_group *g) {   /* under mu */
  if (--g->refs == 0) { free(g->task_done); free(g->task_first); free(g->path); free_failure(g->failure); free(g); }
}
static void complete(pa_task *t, int failed) {   /* the bookkeeping after a task ran (or was dropped) */
  lock();
  if (t->group) {
    pa_group *g = t->group; g->done++; g->task_done[t->tasknum] = 1;
    if (failed) {
      if (g->failed == 0 || t->at < g->failed) { free_failure(g->failure); g->failed = t->at; g->failure = t->failure; }
      else free_failure(t->failure);
      t->failure = NULL;
    }
    fix_outcome(g);
    release_group(g);
  } else atomic_store_explicit((_Atomic int32_t *)&t->state, failed ? PA_FUT_FAILED : PA_FUT_VALUE, memory_order_release);
  t->worker = -1;
  pthread_cond_broadcast(&done_cv);
  unlock();
}
static void run_chunk(pa_task *t) {   /* the iterations of a DPAR FOR chunk, in index order */
  int64_t control = t->control;
  set_child_path(t->group, t->node); pa_task_index_base = pa_task_path_len;   /* the index is written when the path is read (pa_task_path_sync) */
  for (int64_t k = t->index; k <= t->last; k++) {
    t->at = k; pa_task_index = k; t->control = control; t->value = t->results + (k - 1) * t->es;
    t->run(t); control += t->by;
  }
}
/* runs t on this worker: the worker's context saved around it, a failure unwinds here and is recorded */
static void run_task(pa_task *t) {
  /* the path is saved as text: a task that is no descendant (a pending future awaited in place) writes its own over the buffer */
  pa_task_path_sync();
  pa_task *saved_task = pa_cur_task; int saved_len = pa_task_path_len; void *saved_frame = pa_gc_frame_top; char *saved_ds = pa_ds_top;
  char saved_path[saved_len + 1]; memcpy(saved_path, pa_task_path, (size_t)saved_len + 1);
  int saved_base = pa_task_index_base; int64_t saved_index = pa_task_index; pa_task_index_base = 0;
  jmp_buf saved_jb; memcpy(&saved_jb, &pa_task_jb, sizeof(jmp_buf));
  t->below = saved_task; t->worker = pa_worker;
  if (pa_env_counter < t->env_seed) pa_env_counter = t->env_seed;   /* the task's environs are newer than its captures; a worker's ages stay monotone */
  pa_cur_task = t;
  int failed = 0;
  switch (setjmp(pa_task_jb)) {
  case 0:
    if (t->kind == 2) run_chunk(t);
    else { t->at = t->index; if (t->kind == 1) { set_child_path(t->group, t->node); set_index(pa_task_path_len, t->index); } else set_path(t->path); t->run(t); }
    break;
  case 1: failed = 1; break;   /* a failure outcome, recorded by raise_failure */
  default: break;              /* cancelled at a poll: no outcome */
  }
  pa_cur_task = saved_task; pa_gc_frame_top = saved_frame; pa_ds_top = saved_ds;
  memcpy(pa_task_path, saved_path, (size_t)saved_len + 1); pa_task_path_len = saved_len; pa_task_index_base = saved_base; pa_task_index = saved_index;
  memcpy(&pa_task_jb, &saved_jb, sizeof(jmp_buf));
  complete(t, failed);
}

/* ---- chiplets (X13): where the runtime says which threads belong where, and where it does not ----
   A chiplet is the group of cores sharing the third-level cache, as the system reports it
   (cpuN/cache/index3/shared_cpu_list).  What was measured on eight chiplets of eight cores (2026-11-10):
   - a chiplet's path to memory is what a long copy exhausts: 25 GiB a second on one core, 32 on the eight cores of
     one chiplet, 70 on five cores of five chiplets, and no more on all; left to the scheduler, eight threads copied
     at anything between the two;
   - workers bound for good, to cores or to chiplets, meet the workers of every other PA/68 program there: 16 programs
     of four workers at once took 6.4 s bound to the first four cores, 1.5 s bound to the chiplet each had started in,
     and 0.67 s unbound (the scheduler balances between programs, a bound worker cannot follow).
   So the workers are not bound.  A long copy (below) binds its participants, for as long as it runs, each to a
   chiplet of its own while there are chiplets, because there the runtime knows what the scheduler cannot: that these
   threads must not share a path to memory.  Which core of the chiplet is free stays the scheduler's knowledge.
   PA68_PLACES=0 leaves that to the scheduler too. */
static cpu_set_t *chiplet_cpus = NULL;   /* per chiplet: those of the cpus the process may use that it holds */
static int nchiplets = -1;               /* -1: not looked up yet */
static cpu_set_t free_cpus;              /* the cpus the caller of the copy under way may use: its participants are bound inside them and return to them */
static pthread_t *threads = NULL;                      /* per worker: its thread */
static int first_number_in(const char *dir, int cpu, const char *file) {   /* of a list file of the system's cpu directory; -1 when unreadable */
  char path[160]; path[0] = 0;
  pa_append_cstr(path, sizeof path, dir); pa_append_int(path, sizeof path, cpu); pa_append_cstr(path, sizeof path, file);
  int fd = open(path, O_RDONLY); if (fd < 0) return -1;
  char text[32]; ssize_t n = read(fd, text, sizeof text - 1); close(fd);
  if (n <= 0 || text[0] < '0' || text[0] > '9') return -1;
  int v = 0; for (ssize_t i = 0; i < n && text[i] >= '0' && text[i] <= '9'; i++) v = v * 10 + (text[i] - '0');
  return v;
}
static void find_chiplets(void) {   /* under mu, once: at the first long copy that calls helpers */
  nchiplets = 0;
  cpu_set_t allowed_cpus; CPU_ZERO(&allowed_cpus);
  if (env_int("PA68_PLACES", 1) == 0 || sched_getaffinity(0, sizeof allowed_cpus, &allowed_cpus) != 0) return;
  int ids[CPU_SETSIZE];   /* the chiplets are numbered from 0 as they are met */
  chiplet_cpus = (cpu_set_t *)calloc(CPU_SETSIZE, sizeof *chiplet_cpus);
  for (int c = 0; c < CPU_SETSIZE; c++) if (CPU_ISSET(c, &allowed_cpus)) {
    int id = first_number_in("/sys/devices/system/cpu/cpu", c, "/cache/index3/shared_cpu_list"); if (id < 0) id = 0;
    int k = 0; while (k < nchiplets && ids[k] != id) k++;
    if (k == nchiplets) { ids[nchiplets++] = id; CPU_ZERO(&chiplet_cpus[k]); }
    CPU_SET(c, &chiplet_cpus[k]);
  }
  if (nchiplets == 1) nchiplets = 0;   /* one chiplet: nothing to say */
}
static int chiplet_here(void) {   /* the number of the chiplet the calling thread runs in */
  int c = sched_getcpu();
  for (int k = 0; k < nchiplets; k++) if (c >= 0 && CPU_ISSET(c, &chiplet_cpus[k])) return k;
  return 0;
}
static void bind(int w, int chiplet) {   /* worker w into a chiplet, as far as the caller may use it */
  cpu_set_t s;
  if (nchiplets > 0) { CPU_AND(&s, &chiplet_cpus[chiplet], &free_cpus); if (CPU_COUNT(&s) > 0) pthread_setaffinity_np(threads[w], sizeof s, &s); }
}
static void release(int w) { if (nchiplets > 0) pthread_setaffinity_np(threads[w], sizeof free_cpus, &free_cpus); }   /* and free again */

/* ---- the long copy (X13): several workers, their number measured in while it runs ----
   A copy of mem_long bytes or more is cut into slabs and done in rounds: in a round every participant (the caller and
   the workers it called) takes one slab.  The caller times the rounds and decides by them: one more worker is tried,
   in the chiplet that has the fewest participants so far, and kept while the bytes a second rise by more than a
   sixteenth; where a step up does not pay, one worker fewer is tried and dropped if nothing is lost.  The count is
   kept for the next copy, which starts from it and tries its own step: nothing is derived from the topology, and what
   the memory system yields today (its channels, what else runs) is found again by every long copy.  Once a copy has
   tried both directions the rest runs without rounds.  The participants are bound to their chiplets while the copy
   runs and free again after it.

   Nothing but time depends on any of it.  The helpers run no compiled code and touch no heap structure, only the two
   ranges: the caller stays active (it never parks here), so no collection starts while a copy runs, and a helper held
   at its wake-up by a collection that is waiting for the caller is not waited for.  One long copy at a time uses
   helpers; a second one meanwhile is done by its caller alone. */
enum { PA_MEM_MAX = 256 };
static struct {
  char *dst; const char *src; size_t n, slab;   /* the copy under way; slab i is the bytes from i * slab on */
  int past_cache;                               /* its stores bypass the caches */
  _Atomic int64_t next, done, limit;            /* slabs taken; slabs finished; slabs that may be taken (raised by the caller, round by round) */
  _Atomic int allowed, keep;                    /* helpers of a rank below allowed take slabs; those of rank keep and above leave */
  _Atomic int joined, left;                     /* helpers that came (their ranks are 1 .. joined) and that left */
  int ncalled, called[PA_MEM_MAX], chiplet[PA_MEM_MAX];   /* under mu: the participants called (0 is the caller), their workers and chiplets */
} mem;
static _Atomic int mem_busy = 0;       /* a long copy with helpers is under way */
static uint8_t *mem_called = NULL;     /* per worker: called to the copy under way and not yet there (under mu) */
static int mem_workers = 1;            /* the participants the last long copy ended with: measured in, where the next one starts */
static size_t mem_long = (size_t)8 << 20, mem_slab = (size_t)2 << 20;
static int mem_fixed = 0;              /* PA68_MEM_WORKERS: the participants of every long copy, nothing measured (0: measured in) */
static size_t mem_past_cache = (size_t)24 << 20;   /* a copy of this length or more is stored past the caches: three quarters of the shared cache the system reports */
static int mem_verbose = 0;
static void mem_init(void) {
  mem_called = (uint8_t *)calloc((size_t)nworkers, 1);
#ifdef _SC_LEVEL3_CACHE_SIZE
  long shared = sysconf(_SC_LEVEL3_CACHE_SIZE); if (shared > 0) mem_past_cache = (size_t)shared / 4 * 3;
#endif
  int64_t v = env_int("PA68_MEM_LONG", 0); if (v > 0) mem_long = (size_t)v;   /* the tests force the lengths low */
  v = env_int("PA68_MEM_SLAB", 0); if (v > 0) mem_slab = (size_t)v;
  v = env_int("PA68_MEM_WORKERS", 0); if (v > 0) mem_fixed = v > PA_MEM_MAX ? PA_MEM_MAX : (int)v;
  v = env_int("PA68_MEM_PAST_CACHE", 0); if (v > 0) mem_past_cache = (size_t)v;
  mem_verbose = env_int("PA68_MEM_VERBOSE", 0) != 0;
}
/* a slab of a copy longer than the caches: the stores bypass them (no line of the destination is read first, none
   displaces what the caches hold); the C library does the same from its own threshold on, which a slab does not reach */
static void mem_copy_slab(char *dst, const char *src, size_t n) {
#if defined(__x86_64__)
  if (mem.past_cache) {
    size_t head = (size_t)(-(uintptr_t)dst & 63); if (head > n) head = n;
    memcpy(dst, src, head); dst += head; src += head; n -= head;
    for (; n >= 64; dst += 64, src += 64, n -= 64) {
      __m128i a = _mm_loadu_si128((const __m128i *)src), b = _mm_loadu_si128((const __m128i *)(src + 16));
      __m128i c = _mm_loadu_si128((const __m128i *)(src + 32)), d = _mm_loadu_si128((const __m128i *)(src + 48));
      _mm_stream_si128((__m128i *)dst, a); _mm_stream_si128((__m128i *)(dst + 16), b);
      _mm_stream_si128((__m128i *)(dst + 32), c); _mm_stream_si128((__m128i *)(dst + 48), d);
    }
    _mm_sfence();
  }
#endif
  memcpy(dst, src, n);
}
static inline void mem_relax(int *spins) {   /* waiting for another participant: briefly in place, then the core is offered to others */
  if (++*spins < 4096) {
#if defined(__x86_64__) || defined(__i386__)
    __builtin_ia32_pause();
#endif
  } else sched_yield();
}
static int mem_take(void) {   /* one slab, if one may be taken */
  int64_t i = atomic_load(&mem.next);
  while (i < atomic_load(&mem.limit)) if (atomic_compare_exchange_weak(&mem.next, &i, i + 1)) {
    size_t at = (size_t)i * mem.slab, len = mem.n - at < mem.slab ? mem.n - at : mem.slab;
    mem_copy_slab(mem.dst + at, mem.src + at, len);
    atomic_fetch_add(&mem.done, 1);
    return 1;
  }
  return 0;
}
static void mem_help(int rank) {   /* a called worker, until the caller lets it go */
  int spins = 0;
  while (rank < atomic_load(&mem.keep)) {
    if (rank < atomic_load(&mem.allowed) && mem_take()) spins = 0; else mem_relax(&spins);
  }
  atomic_fetch_add(&mem.left, 1);
}
/* under mu: one more idle worker is called, the nearest after the caller, into the chiplet with the fewest participants
   so far (the next after the caller's among equals); 0 when none is idle */
static int mem_call(void) {
  if (mem.ncalled == PA_MEM_MAX || nidle == 0) return 0;
  int target = 0, least = -1;
  for (int i = 1; i <= nchiplets; i++) {
    int c = (mem.chiplet[0] + i) % nchiplets, load = 0;
    for (int j = 0; j < mem.ncalled; j++) if (mem.chiplet[j] == c) load++;
    if (least < 0 || load < least) { target = c; least = load; }
  }
  int best = -1;
  for (int i = 1; i < nworkers && best < 0; i++) { int w = (pa_worker + i) % nworkers; if (idle[w]) best = w; }
  if (best < 0) return 0;
  bind(best, target);
  idle[best] = 0; nidle--; mem_called[best] = 1;
  mem.called[mem.ncalled] = best; mem.chiplet[mem.ncalled] = target; mem.ncalled++;
  pthread_cond_signal(&idle_cv[best]);
  return 1;
}
static int64_t mem_now(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return (int64_t)ts.tv_sec * 1000000000 + ts.tv_nsec; }
static void start_threads(void);
void pa_x_long_copy(void *dst, const void *src, size_t n) {   /* n bytes; the ranges do not overlap */
  int expect = 0;
  if (n < mem_long || nworkers == 1 || !atomic_compare_exchange_strong(&mem_busy, &expect, 1)) { memcpy(dst, src, n); return; }
  int64_t nslabs = (int64_t)((n + mem_slab - 1) / mem_slab);
  lock();
  if (!threads_started) start_threads();   /* (16 workers start in under a millisecond, 128 in three: a long copy or two earn that back) */
  mem.dst = (char *)dst; mem.src = (const char *)src; mem.n = n; mem.slab = mem_slab; mem.past_cache = n >= mem_past_cache;
  atomic_store(&mem.next, 0); atomic_store(&mem.done, 0); atomic_store(&mem.limit, 0);
  atomic_store(&mem.allowed, 1); atomic_store(&mem.keep, PA_MEM_MAX + 1); atomic_store(&mem.joined, 0); atomic_store(&mem.left, 0);
  if (nchiplets < 0) find_chiplets();
  if (nchiplets > 0 && pthread_getaffinity_np(pthread_self(), sizeof free_cpus, &free_cpus) != 0) nchiplets = 0;   /* (no binding without knowing what to return to) */
  mem.ncalled = 1; mem.called[0] = pa_worker; mem.chiplet[0] = chiplet_here(); bind(pa_worker, mem.chiplet[0]);
  int fixed = mem_fixed > 0;
  int settled = fixed ? (mem_fixed < nworkers ? mem_fixed : nworkers) : mem_workers;   /* the participants this copy holds */
  unlock();
  int trying = 0, tried_up = 0, tried_down = 0, waited = 0, rounds = 0, first = settled;
  double base = 0; int64_t limit = 0, started = mem_verbose ? mem_now() : 0;
  while (limit < nslabs) {
    int want = settled + (!fixed && !tried_up);   /* participants to have called: those it holds, and one more for the step up */
    if (mem.ncalled < want && nslabs - limit > mem.ncalled) {   /* some are missing (busy, or the workers are only starting): called when idle */
      lock(); while (mem.ncalled < want && nslabs - limit > mem.ncalled && mem_call()) ; unlock();
    }
    int have = 1 + atomic_load(&mem.joined);
    int parts = settled + trying; if (parts > have) parts = have;
    int64_t lim = limit + parts;
    int rest = !fixed && tried_up && (tried_down || settled == 1);   /* nothing left to try: the rest without rounds */
    if (rest || lim > nslabs) lim = nslabs;
    atomic_store(&mem.allowed, rest ? settled : parts);   /* (the rest: a helper that comes late still takes part) */
    int64_t t0 = mem_now();
    atomic_store(&mem.limit, lim);
    while (mem_take()) ;
    for (int spins = 0; atomic_load(&mem.done) < lim; ) mem_relax(&spins);
    int64_t t1 = mem_now(); rounds++;
    if (!fixed && !rest && lim - limit == parts && t1 > t0) {   /* a whole round: the bytes a nanosecond at this number of participants */
      double rate = (double)((size_t)parts * mem_slab) / (double)(t1 - t0);
      if (trying == 0) {
        if (parts == settled) {
          base = rate;
          if (!tried_up && settled < nworkers && settled < PA_MEM_MAX) { trying = 1; waited = 0; }
          else { tried_up = 1; if (!tried_down && settled > 1) trying = -1; }
        }
      } else if (trying > 0) {
        if (parts == settled + 1) {
          if (rate > base * 1.0625) {   /* it pays: kept, and one more is called */
            settled++; base = rate; tried_down = 1; waited = 0;
            if (settled == PA_MEM_MAX || settled == nworkers) { trying = 0; tried_up = 1; }
          } else { trying = 0; tried_up = 1; atomic_store(&mem.keep, settled); }
        } else if (parts == settled) {   /* the helper for the step has not come yet: not waited for beyond a few rounds */
          base = rate;
          if (++waited == 4) { trying = 0; tried_up = 1; atomic_store(&mem.keep, settled); }
        }
      } else if (parts == settled - 1) {
        if (rate >= base * 0.97) { settled--; base = rate; atomic_store(&mem.keep, settled); if (settled == 1) { trying = 0; tried_down = 1; } }
        else { trying = 0; tried_down = 1; }
      }
    }
    limit = lim;
  }
  atomic_store(&mem.keep, 0);
  lock();
  for (int j = 1; j < mem.ncalled; j++) mem_called[mem.called[j]] = 0;   /* a called worker that has not come stays away */
  int joined = atomic_load(&mem.joined);
  if (!fixed) mem_workers = settled;
  unlock();
  for (int spins = 0; atomic_load(&mem.left) < joined; ) mem_relax(&spins);
  for (int j = 0; j < mem.ncalled; j++) release(mem.called[j]);
  if (mem_verbose) {
    char line[256]; line[0] = 0; int64_t ns = mem_now() - started;
    pa_append_cstr(line, sizeof line, "pa68: long copy: "); pa_append_int(line, sizeof line, (int64_t)(n >> 10)); pa_append_cstr(line, sizeof line, " KiB, ");
    pa_append_int(line, sizeof line, rounds); pa_append_cstr(line, sizeof line, " rounds, participants "); pa_append_int(line, sizeof line, first);
    pa_append_cstr(line, sizeof line, " to "); pa_append_int(line, sizeof line, settled); pa_append_cstr(line, sizeof line, " (");
    pa_append_int(line, sizeof line, joined); pa_append_cstr(line, sizeof line, " helpers came), ");
    pa_append_int(line, sizeof line, ns > 0 ? (int64_t)((double)n * 1000.0 / (double)ns) : 0); pa_append_cstr(line, sizeof line, " MB/s\n");
    pa68_sys_write(2, (const uint8_t *)line, strlen(line));
  }
  atomic_store(&mem_busy, 0);
}

/* ---- the queue ---- */
static void *worker_main(void *arg);
static void start_threads(void) {   /* under mu, once */
  pa68_gc_multi();
  threads = (pthread_t *)calloc((size_t)nworkers, sizeof *threads); threads[0] = pthread_self();
  pthread_attr_t attr; pthread_attr_init(&attr); pthread_attr_setstacksize(&attr, (size_t)256 << 20);
  for (int w = 1; w < nworkers; w++) if (pthread_create(&threads[w], &attr, worker_main, (void *)(intptr_t)w) == 0) { pthread_detach(threads[w]); active++; }
  pthread_attr_destroy(&attr);
  threads_started = 1;
}
/* under mu: up to n idle workers are woken, one a task, the lowest numbers first (few tasks keep to few threads); the
   waker takes a worker off the idle ones, so that the next task wakes another */
static void wake_idle(int64_t n) {
  for (int w = 1; w < nworkers && n > 0 && nidle > 0; w++) if (idle[w]) { idle[w] = 0; nidle--; pthread_cond_signal(&idle_cv[w]); n--; }
}
static void enqueue_list(pa_task *first, pa_task *last, int64_t n) {   /* a chain of n tasks, linked by next */
  lock();
  if (!threads_started && nworkers > 1) start_threads();
  if (qtail) qtail->next = first; else qhead = first;
  qtail = last; nqueued += n;
  wake_idle(n);
  unlock();
}
static pa_task *unlink_task(pa_task *prev, pa_task *t) {   /* under mu: t, after prev (NULL: the head), leaves the queue */
  if (prev) prev->next = t->next; else qhead = t->next;
  if (qtail == t) qtail = prev;
  t->next = NULL; nqueued--;
  return t;
}
static pa_task *pop(void) { return qhead ? unlink_task(NULL, qhead) : NULL; }   /* under mu: an idle worker takes any task */
static int descends_from(const pa_task *t, const pa_task *anc) { for (; t; t = t->parent) if (t == anc) return 1; return 0; }
/* under mu: the first queued task below the blocked task anc in the logical tree.  A task parked at a join or an await helps
   with its descendants only: a descendant cannot hold the handle of a future this worker is running (5.9: a future's handle
   never reaches its own body or the tasks below it), so helping never makes a parked future wait for a task above it on
   the same stack; any other queued task could, and would turn into a false deadlock */
static pa_task *pop_descendant(pa_task *anc) {
  pa_task *prev = NULL;
  for (pa_task *t = qhead; t; prev = t, t = t->next) if (descends_from(t, anc)) return unlink_task(prev, t);
  return NULL;
}
/* runs a queued task: a future is claimed first (an awaiter may have run it), a child of a fixed group is dropped */
static void run_popped(pa_task *t) {
  if (t->kind == 0) {
    int32_t expect = PA_FUT_PENDING;
    if (!atomic_compare_exchange_strong((_Atomic int32_t *)&t->state, &expect, PA_FUT_RUNNING)) return;
    run_task(t);
  } else {
    lock(); int dropped = t->group->fixed; unlock();
    if (dropped) complete(t, 0); else run_task(t);
  }
}
static void *worker_main(void *arg) {
  pa_worker = (int)(intptr_t)arg;
  size_t ds = (size_t)1 << 30;   /* the worker's data stack: lazily mapped zero pages, like the main thread's (pa_init) */
  pa_ds_base = (char *)pa68_sys_alloc_zeroed(ds); pa_ds_top = pa_ds_base; pa_ds_limit = pa_ds_base + ds;
  pa_env_counter = 0; pa_gc_frame_top = NULL; set_path("main");
  for (;;) {
    lock();
    while (!qhead && !mem_called[pa_worker]) { if (!idle[pa_worker]) { idle[pa_worker] = 1; nidle++; } park(&idle_cv[pa_worker]); }
    if (idle[pa_worker]) { idle[pa_worker] = 0; nidle--; }
    if (mem_called[pa_worker]) {   /* a long copy first: it is short */
      mem_called[pa_worker] = 0; int rank = atomic_fetch_add(&mem.joined, 1) + 1;
      unlock();
      mem_help(rank);
      continue;
    }
    pa_task *t = pop(); nrunning++;
    unlock();
    run_popped(t);
    lock(); nrunning--; unlock();
  }
  return NULL;
}

/* ---- groups: DPAR and DPAR FOR ---- */
static pa_group *new_group(const char *kind, int64_t node, int64_t n, int64_t ntasks) {
  pa_group *g = (pa_group *)calloc(1, sizeof *g);
  g->n = n; g->ntasks = ntasks; g->task_done = (uint8_t *)calloc((size_t)ntasks, 1); g->task_first = (int64_t *)calloc((size_t)ntasks, sizeof(int64_t));
  g->path = copy_path(); g->kind = kind; g->node = node; g->env_seed = pa_env_counter;
  g->inline_mode = nworkers == 1; g->refs = ntasks + 1;
  return g;
}
pa_group *pa_x_group_begin(const char *kind, int64_t node, int64_t n) { return new_group(kind, node, n, n); }
static int outcome_fixed(const pa_group *g) {   /* under mu: a child failed and every child before the least failing index has terminated (5.11.2) */
  if (g->failed == 0) return 0;
  for (int64_t k = 0; k < g->ntasks; k++) if (g->task_first[k] < g->failed && !g->task_done[k]) return 0;
  return 1;
}
/* under mu: once the outcome is fixed with children still unfinished, the queued ones are dropped when popped and the running
   ones see pa_gc_pending at their next poll and cancel themselves (R0.4); every completion checks, since the joiner may be
   running a child of its own at that moment */
static void fix_outcome(pa_group *g) {
  if (!g->fixed && g->done < g->ntasks && outcome_fixed(g)) {
    __atomic_store_n(&g->fixed, 1, __ATOMIC_RELEASE); cancelling++; __atomic_store_n(&pa_gc_pending, 1, __ATOMIC_RELEASE);
  }
}
static void skip_task(pa_task *t) { complete(t, 0); }   /* an inline child after a failure: cancelled (5.11.2 step 3) */
void pa_x_spawn(pa_group *g, void (*run)(pa_task *), pa_frame *env, void *args, int64_t index, void *result, int64_t node) {
  pa_task *t = new_task(1, run, env, args, 0, node);
  t->group = g; t->index = t->last = t->at = index; t->value = result; t->tasknum = index - 1; t->env_seed = g->env_seed;
  g->task_first[index - 1] = index;
  if (g->inline_mode) { if (g->failed == 0) run_task(t); else skip_task(t); }
  else enqueue_list(t, t, 1);
}
/* the join: helps with queued tasks until every child has terminated or been dropped, then raises the selected failure if
   any.  Once the outcome is fixed the queued children after the failing index are dropped when popped (5.11.2 step 3); the
   running ones are waited for, since a unit's value slot lies in the parent's frame (cancellation at polls: R0.4) */
void pa_x_group_join(pa_group *g) {
  lock();
  pa_task *me = cur();
  while (g->done != g->ntasks) {
    fix_outcome(g);
    pa_task *t = pop_descendant(me);
    if (t) { unlock(); run_popped(t); lock(); }
    else park(&done_cv);
  }
  pa_failure *f = g->failed ? g->failure : NULL; g->failure = NULL;
  if (g->fixed) { if (--cancelling == 0 && !pa68_gc_due()) pa_gc_pending = 0; }   /* the last cancellation is over: the flag means a collection again */
  release_group(g);
  unlock();
  if (f) raise_failure(f);
}
void pa_x_dpar_for(const pa_dpar_for_args *a) {
  if (a->count <= 0) return;
  int64_t chunk = nworkers == 1 ? a->count : a->count / (4 * (int64_t)nworkers);   /* four chunks per worker: balance against the per-task cost */
  if (chunk < 1) chunk = 1;
  int64_t ntasks = (a->count + chunk - 1) / chunk;
  pa_group *g = new_group("DPAR FOR", a->node, a->count, ntasks);
  pa_task *first = NULL, *last = NULL;
  for (int64_t c = 0; c < ntasks; c++) {
    int64_t lo = c * chunk + 1, hi = lo + chunk - 1; if (hi > a->count) hi = a->count;
    pa_task *t = new_task(2, a->run, a->env, a->args, 0, a->node);
    t->group = g; t->index = lo; t->last = hi; t->at = lo; t->control = a->from + (lo - 1) * a->by; t->by = a->by; t->es = a->es; t->results = a->results;
    t->tasknum = c; t->env_seed = g->env_seed; g->task_first[c] = lo;
    if (g->inline_mode) { if (g->failed == 0) run_task(t); else skip_task(t); }
    else { if (last) last->next = t; else first = t; last = t; }
  }
  if (first) enqueue_list(first, last, ntasks);
  pa_x_group_join(g);
}

/* ---- futures ---- */
pa_fut *pa_x_async(void (*run)(pa_fut *), pa_frame *env, void *args, int64_t scope, int64_t node) {
  pa_task *t = new_task(0, run, env, args, scope, node);
  t->path = path_of_future(node);
  if (nworkers > 1) enqueue_list(t, t, 1);   /* an idle worker may run it before it is awaited */
  return t;
}
static int in_dynamic_chain(const pa_task *f) {   /* f is being run by this worker, below the current task */
  for (const pa_task *t = pa_cur_task; t; t = t->below) if (t == f) return 1;
  return 0;
}
static int cycle_through_me(pa_task *f) {   /* under mu: the worker running f waits, through parked workers, on a task this worker runs */
  pa_task *x = f;
  for (int steps = 0; steps <= nworkers; steps++) {
    int64_t w = x->worker; if (w < 0) return 0;
    if (w == pa_worker) return 1;
    x = waits_on[w]; if (!x) return 0;
  }
  return 0;
}
void pa_x_await(pa_fut *f, int64_t node) {
  for (;;) {
    int32_t st = atomic_load_explicit((_Atomic int32_t *)&f->state, memory_order_acquire);
    if (st == PA_FUT_VALUE) return;
    if (st == PA_FUT_FAILED) raise_failure(with_note(f->failure, node));
    if (st == PA_FUT_PENDING) {
      int32_t expect = PA_FUT_PENDING;
      if (atomic_compare_exchange_strong((_Atomic int32_t *)&f->state, &expect, PA_FUT_RUNNING)) run_task(f);
      continue;
    }
    if (in_dynamic_chain(f)) pa_fail("deadlock", node, "a future awaits itself");
    lock();
    if (atomic_load_explicit((_Atomic int32_t *)&f->state, memory_order_acquire) == PA_FUT_RUNNING && cycle_through_me(f)) { unlock(); pa_fail("deadlock", node, "a future awaits itself"); }
    pa_task *me = cur();
    while (atomic_load_explicit((_Atomic int32_t *)&f->state, memory_order_acquire) == PA_FUT_RUNNING) {
      pa_task *t = pop_descendant(me);
      if (t) { unlock(); run_popped(t); lock(); }
      else { waits_on[pa_worker] = f; park(&done_cv); waits_on[pa_worker] = NULL; }
    }
    unlock();
  }
}

/* ======== Report parallel clauses (RR 3.3, 10.2.4; spec 4.2, 4.3), R1 ========
   The constituents of a PAR clause are fibers of the main thread: each has a machine stack and a data stack region of
   its own, and the running one's state is the thread's (PA_TLS).  Switching is cooperative, at the blocking points
   only: a DOWN that would halt, the end of a constituent, the start of a clause.  Constituents are tried in index
   order, each running until it halts or ends, as the reference interpreter does, so the three engines agree on the
   outcome of racing constituents.  An UP makes the fibers halted on its semaphore runnable again; when no fiber can
   run the program fails with class deadlock, naming the halted DOWNs (4.3).  A jump out of a constituent
   (pa_x_jump) terminates the fibers the jump leaves and resumes the fiber owning the target frame. */
#include <sys/mman.h>
enum { FB_RUNNABLE = 0, FB_BLOCKED = 1, FB_WAITING = 2, FB_DONE = 3 };
typedef struct pa_par pa_par;
typedef struct pa_fiber {
  void *sp;                              /* the saved stack pointer; the callee-saved registers lie above it */
  char *stack; size_t stack_size;        /* the machine stack, NULL for the root fiber (the thread's own) */
  char *ds_base, *ds_top, *ds_limit;     /* its data stack region, as saved when suspended */
  void *frame_top;                       /* its collector chain when suspended */
  char *path;                            /* its logical task path */
  int state, index;
  pa_int *sema; int64_t sema_node;       /* halted: the semaphore's cell and the position of the DOWN */
  pa_par *clause;                        /* the clause it is a constituent of, NULL for the root */
  pa_par *waiting;                       /* the clause it is waiting for, while it has one running */
  void (*routine)(pa_frame *); pa_frame *link;
  struct pa_fiber *next;                 /* every live fiber, in creation order */
} pa_fiber;
struct pa_par { int64_t n, done, node; pa_fiber *parent; pa_fiber **children; };

#define FIBER_STACK ((size_t)256 << 20)        /* lazily committed */
#define FIBER_DS ((size_t)256 << 20)
static pa_fiber root_fiber = { .state = FB_RUNNABLE, .path = "main" };
static pa_fiber *cur_fiber = &root_fiber, *all_fibers = &root_fiber;
static pa_fiber *reap_list = NULL;             /* fibers that ended: their stacks are unmapped once nothing runs on them */
static int nfibers = 1;

extern void pa_fiber_switch(void **save_sp, void *load_sp);
extern void pa_fiber_trampoline(void);
__asm__(
  ".text\n.globl pa_fiber_switch\n.type pa_fiber_switch, @function\n"
  "pa_fiber_switch:\n"
  "        pushq %rbp\n        pushq %rbx\n        pushq %r12\n        pushq %r13\n        pushq %r14\n        pushq %r15\n"
  "        movq %rsp, (%rdi)\n"
  "        movq %rsi, %rsp\n"
  "        popq %r15\n        popq %r14\n        popq %r13\n        popq %r12\n        popq %rbx\n        popq %rbp\n"
  "        ret\n"
  ".size pa_fiber_switch, .-pa_fiber_switch\n"
  ".globl pa_fiber_trampoline\n.type pa_fiber_trampoline, @function\n"
  "pa_fiber_trampoline:\n"                 /* the first switch into a new fiber returns here with its record in r12 */
  "        movq %r12, %rdi\n"
  "        call pa_fiber_main\n"
  "        ud2\n"
  ".size pa_fiber_trampoline, .-pa_fiber_trampoline\n"
  ".section .note.GNU-stack,\"\",@progbits\n.text\n");

static void *map_region(size_t n) {
  void *p = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if (p == MAP_FAILED) { pa_write_cstr(2, "pa68: error F-resource-exhaustion: no memory for a parallel constituent\n"); pa68_sys_exit(71); }
  return p;
}
static void save_context(pa_fiber *f) { f->ds_base = pa_ds_base; f->ds_top = pa_ds_top; f->ds_limit = pa_ds_limit; f->frame_top = pa_gc_frame_top; }
static void load_context(const pa_fiber *f) { pa_ds_base = f->ds_base; pa_ds_top = f->ds_top; pa_ds_limit = f->ds_limit; pa_gc_frame_top = f->frame_top; set_path(f->path); }
static void reap(void) {   /* the stacks of ended fibers; never the one this call runs on */
  while (reap_list && reap_list != cur_fiber) {
    pa_fiber *f = reap_list; reap_list = f->next;
    if (f->stack) munmap(f->stack, f->stack_size);
    if (f->ds_base) munmap(f->ds_base, FIBER_DS);
    free(f->path); free(f);
  }
}
static void unlink_fiber(pa_fiber *f) {
  pa_fiber **p = &all_fibers; while (*p && *p != f) p = &(*p)->next;
  if (*p) { *p = f->next; nfibers--; }
}
static void switch_to(pa_fiber *f) {   /* the running fiber suspends, f resumes (or starts) */
  pa_fiber *me = cur_fiber;
  save_context(me); cur_fiber = f; load_context(f);
  pa_fiber_switch(&me->sp, f->sp);
  reap();   /* back on this fiber: whoever ended since can go */
}
/* the next runnable fiber from start on, in creation order and cyclically; NULL when every fiber is halted or waiting */
static pa_fiber *pick(pa_fiber *start) {
  pa_fiber *f = start ? start : all_fibers;
  for (int i = 0; i < nfibers && f; i++) { if (f->state == FB_RUNNABLE) return f; f = f->next ? f->next : all_fibers; }
  return NULL;
}
static void deadlock(void) {   /* no fiber can run: the halted DOWNs, in creation order (4.3) */
  char msg[4096]; msg[0] = 0; pa_append_cstr(msg, sizeof msg, "every constituent of the parallel clause is halted at DOWN (");
  int first = 1; int64_t node = 0;
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->state == FB_BLOCKED) {
    if (!first) pa_append_cstr(msg, sizeof msg, ", "); first = 0;
    pa_append_cstr(msg, sizeof msg, f->path); pa_append_cstr(msg, sizeof msg, " at "); pa_append_cstr(msg, sizeof msg, pa_pos(f->sema_node));
    if (f->clause && node == 0) { node = f->clause->node; set_path(f->clause->parent->path); }
  }
  pa_append_cstr(msg, sizeof msg, ")");
  pa_fail("deadlock", node, msg);
}
static void schedule_from(pa_fiber *start) {   /* the running fiber has halted, ended or started a clause: run another */
  pa_fiber *f = pick(start);
  if (!f) deadlock();
  if (f != cur_fiber) switch_to(f);
}
static void schedule(void) { schedule_from(cur_fiber->next ? cur_fiber->next : all_fibers); }
void pa_fiber_main(pa_fiber *f) {   /* a constituent's life: the routine, then the clause's bookkeeping; never returns */
  f->routine(f->link);
  f->state = FB_DONE;
  pa_par *c = f->clause;
  if (++c->done == c->n) { c->parent->state = FB_RUNNABLE; c->parent->waiting = NULL; }
  pa_fiber *after = f->next;
  unlink_fiber(f); f->next = reap_list; reap_list = f;
  schedule_from(after ? after : all_fibers);
  __builtin_unreachable();
}
static pa_fiber *new_fiber(pa_par *c, int index, void (*routine)(pa_frame *), pa_frame *link) {
  pa_fiber *f = (pa_fiber *)calloc(1, sizeof *f);
  f->clause = c; f->index = index; f->routine = routine; f->link = link; f->state = FB_RUNNABLE;
  f->stack_size = FIBER_STACK; f->stack = (char *)map_region(FIBER_STACK);
  f->ds_base = (char *)map_region(FIBER_DS); f->ds_top = f->ds_base; f->ds_limit = f->ds_base + FIBER_DS;
  char seg[64]; seg[0] = 0; pa_append_cstr(seg, sizeof seg, "["); pa_append_int(seg, sizeof seg, index); pa_append_cstr(seg, sizeof seg, "]");
  char head[600]; head[0] = 0; pa_append_cstr(head, sizeof head, "/PAR@"); pa_append_cstr(head, sizeof head, pa_pos(c->node));
  size_t a = strlen(cur_fiber->path), b = strlen(head), d = strlen(seg);
  f->path = (char *)malloc(a + b + d + 1); memcpy(f->path, cur_fiber->path, a); memcpy(f->path + a, head, b); memcpy(f->path + a + b, seg, d + 1);
  /* the initial stack: six callee-saved registers (r12 the record) and the trampoline as the return address */
  void **top = (void **)(f->stack + FIBER_STACK);
  top[-1] = (void *)pa_fiber_trampoline; top[-2] = NULL; top[-3] = NULL; top[-4] = (void *)f; top[-5] = NULL; top[-6] = NULL; top[-7] = NULL;
  f->sp = (void *)(top - 7);
  /* into the list after the running fiber's predecessors: creation order */
  pa_fiber **p = &all_fibers; while (*p) p = &(*p)->next; *p = f; nfibers++;
  return f;
}
void pa_x_par(int64_t n, void (*const *routines)(pa_frame *), pa_frame *link, int64_t node) {
  pa_par *c = (pa_par *)calloc(1, sizeof *c); c->n = n; c->node = node; c->parent = cur_fiber; c->children = (pa_fiber **)calloc((size_t)n, sizeof *c->children);
  for (int64_t i = 0; i < n; i++) c->children[i] = new_fiber(c, (int)i + 1, routines[i], link);
  cur_fiber->state = FB_WAITING; cur_fiber->waiting = c;
  schedule();   /* returns once every constituent has ended */
  free(c->children); free(c);
}
void pa_x_sema_wait(pa_int *cell, int64_t node) {
  while (*cell <= 0) {
    if (nfibers == 1) { pa_fail("deadlock", node, "the user task is halted at DOWN"); }
    cur_fiber->state = FB_BLOCKED; cur_fiber->sema = cell; cur_fiber->sema_node = node;
    schedule();
  }
  (*cell)--;
}
void pa_x_sema_signal(pa_int *cell) {
  (*cell)++;
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->state == FB_BLOCKED && f->sema == cell) { f->state = FB_RUNNABLE; f->sema = NULL; }
}
/* the fiber whose machine stack holds frame: the root for a frame outside every fiber stack (the thread's stack, a module frame) */
static pa_fiber *owner_of(const void *frame) {
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f->stack && (const char *)frame >= f->stack && (const char *)frame < f->stack + f->stack_size) return f;
  return &root_fiber;
}
static int descends_from_fiber(const pa_fiber *f, const pa_fiber *anc) {   /* f is a constituent below anc */
  for (const pa_par *c = f->clause; c; c = c->parent->clause) if (c->parent == anc) return 1;
  return 0;
}
void pa_x_jump(void *jb, void *frame, int label) {
  pa_fiber *target = owner_of(frame);
  if (target != cur_fiber) {
    /* the constituents the jump leaves end here: every fiber below the target (RR 2.1.4.3, 5.4.4) */
    for (pa_fiber *f = all_fibers, *nx; f; f = nx) {
      nx = f->next;
      if (descends_from_fiber(f, target)) { unlink_fiber(f); f->state = FB_DONE; f->next = reap_list; reap_list = f; }
    }
    if (target->waiting) { free(target->waiting->children); free(target->waiting); target->waiting = NULL; }
    target->state = FB_RUNNABLE;
    save_context(cur_fiber); cur_fiber = target; load_context(target);
    /* this fiber's stack stays mapped until another switch reaps it; the target's data stack top is set by the label */
  }
  longjmp(*(jmp_buf *)jb, label);
}
/* after a failed input of a JIT session (rt/c/pa68jit.c): the fibers the input left end, the main thread is the root fiber again
   with the frame chain and task path it had before the input (the host's data stack is the caller's to restore); tasks of the input still running on workers finish
   on their own (their results go to frames nobody reads) */
void pa_x_session_reset(void *frame_top, int path_len) {
  for (pa_fiber *f = all_fibers, *nx; f; f = nx) {
    nx = f->next;
    if (f != &root_fiber) { unlink_fiber(f); f->state = FB_DONE; f->next = reap_list; reap_list = f; }
  }
  if (root_fiber.waiting) { free(root_fiber.waiting->children); free(root_fiber.waiting); root_fiber.waiting = NULL; }
  root_fiber.state = FB_RUNNABLE;
  if (cur_fiber != &root_fiber) { cur_fiber = &root_fiber; load_context(&root_fiber); }
  pa_gc_frame_top = frame_top; pa_task_path_len = path_len; pa_task_path[path_len] = 0; pa_task_index_base = 0;   /* the data stack: the host's, restored by the caller */
  reap();
}
void pa_x_fiber_mark(void) { for (pa_fiber *f = all_fibers; f; f = f->next) if (f->sema) pa68_gc_mark_words(&f->sema, sizeof f->sema); }   /* the semaphores halted fibers wait on */
/* the suspended fibers' roots for the collector: the kth one, 0 beyond */
int pa_x_fiber_roots(int k, void **frame_top, char **ds_base, char **ds_top) {
  for (pa_fiber *f = all_fibers; f; f = f->next) if (f != cur_fiber) { if (k-- == 0) { *frame_top = f->frame_top; *ds_base = f->ds_base; *ds_top = f->ds_top; return 1; } }
  return 0;
}
