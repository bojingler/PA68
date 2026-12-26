/* fakecuda.c - a driver double of CUDA's driver API for the tests of the layer's CUDA backend (plan/x176_design.md 7; X176b).

   Built as a libcuda.so.1 of its own and found before the driver's through LD_LIBRARY_PATH (tests/tools/vecdriver-check.py,
   devices-check.py), it answers the entries rt/c/pa68vec_cuda.c calls as the driver API's documentation says and as the
   4090's driver was measured to do, with one device ("a fake CUDA device") whose memory, managed memory included, is the
   host's, and computes each kernel of the backend's PTX by name with host code that models the kernel: the backend's
   dealings with a driver are judged on every machine, without a GPU; the PTX itself on a device (check-vec-device).  Its
   UUID is the OpenCL double's (fakeocl.c): one device reached through both libraries.

   What it holds the backend to (the review of X176b):
   - Strict memory (finding 1, HMM): it keeps every block it handed out (cuMemAlloc, cuMemAllocManaged, cuMemAllocHost);
     every pointer a kernel is given, the device side of every copy and every prefetch must lie in a live block of the
     right kind.  A pointer that does not is memory of malloc, mmap or a stack given to a device (HMM, which the backend
     must never do) or a block freed already: "STRICT: ..." on the standard error (and appended to $STRICT_LOG), and the process aborts.
   - Kernels run as the driver runs them, behind the call: every stream has a thread of its own that runs what is queued
     on it in order (kernels, events, copies, waits for another stream's event).
   - What waits (measured on the 4090): cuMemFree and cuMemFreeHost wait until no stream runs anything; a copy into the
     device from pageable memory waits until its stream has run what was queued before it (from pinned memory it does
     not); cuDevicePrimaryCtxRelease waits for every stream; cuStreamDestroy returns at once (the stream goes when it has
     run what it holds); cuMemcpyDtoH and an allocation wait for nothing.
   - The context: cuCtxPushCurrent and cuCtxPopCurrent keep a stack a thread; an entry that needs a current context answers
     CUDA_ERROR_INVALID_CONTEXT (201) without one, and a pop of an empty stack too; a stack of 8 on one thread is a context
     an entry pushed and did not pop (STRICT).
   - (V7d) A module whose kernel is pa_vecbody is the PTX text of a body of a DPAR FOR loop: its kernel is computed from the
     text itself (tests/native/ptxrun.h), over the grid it is launched with, a thread after the other.  The record, every row
     its descriptors give (behind the copies the launch waits for), its marks (V8a: the device's own memory, with a head as a
     launch finds it: rt/c/pa68vec.h) and the launch's part of the result must lie in live
     blocks of the driver, and every access of the text in one of them (STRICT); a text with a form the interpreter does not
     know is STRICT too.  The compiler (cuLinkCreate, cuLinkAddData, cuLinkComplete) waits for nothing; the load of a
     body's module waits, as on the 4090, for every kernel of the context, for ever behind one that never ends, and other
     threads' cuMemAlloc with it: a load begun while a stream has something to do is STRICT.
   - It models what the driver's compiler was measured to do (P4): a PTX text with a product or a sum in a form without .rn
     (`mul.f32`, `add.f32`, ...) has its binary32 a * b + c fused; `div.approx` or `div.full` divides by a reciprocal.

   PA68_FAKE_DRIVER=WORD[:K],... injects (K: the K-th call, 1 the first; no K: every call):
     no_device        cuInit finds no device (CUDA_ERROR_NO_DEVICE)
     no_managed       the device announces no managed memory; cuMemAllocManaged answers CUDA_ERROR_NOT_SUPPORTED
     ptx_fail         the module is not taken (CUDA_ERROR_INVALID_PTX)
     body_build_fail  (V7d) the compiler does not take a body's text (CUDA_ERROR_INVALID_PTX, with a line in the error log)
     body_build_nomem (V7d) the compiler answers a body's text with CUDA_ERROR_OUT_OF_MEMORY
     body_load_nomem  (V7d) the load of what the compiler made of a body's text answers CUDA_ERROR_OUT_OF_MEMORY
     body_build_lost  (V7d) that load answers CUDA_ERROR_ECC_UNCORRECTABLE, and every later call of the context too
     slow_build:MS    (V7d) the compiler takes MS milliseconds more for a body's text
     slow:K           (V7d) the K-th kernel takes 3 s more
     alloc:K          cuMemAlloc and cuMemAllocManaged refuse (CUDA_ERROR_OUT_OF_MEMORY)
     alloc_first:K    the first K calls of cuMemAlloc refuse (the device's memory full; managed memory is not affected)
     launch:K         cuLaunchKernel refuses: CUDA_ERROR_LAUNCH_OUT_OF_RESOURCES (701), as a launch without resources does
     launch_first:K   the first K launches refuse with CUDA_ERROR_OUT_OF_MEMORY
     sticky:K         the K-th kernel fails (CUDA_ERROR_LAUNCH_FAILED) and every later call of the context too
     ecc:K            the same with CUDA_ERROR_ECC_UNCORRECTABLE (the device's memory is wrong: lost)
     slow_ecc:K       the K-th kernel runs 1.5 s and fails with CUDA_ERROR_ECC_UNCORRECTABLE
     grid:K           (V8a) a body's kernel runs over at most K blocks (the layer asks for a thread an iteration where it can):
                      every thread has many iterations then, as in a loop longer than the largest grid
     marks:K          (V8a) what cuMemcpyDtoH answers about the marks of a body's launch contradicts itself, in the K-th way: 1 a mark
                      twice, 2 the least one gone and another there twice, 3 a mark moved by one, 4 the list 0, 1, 2, ..., 5 marks of
                      0 alone, 6 one below 0, 7 all of them the first, 8 the head's least 0, 9 its least one more, 10 its count 0,
                      11 its count three more, 12 its count beyond 2^31
     move_lost:K      (V8a) the K-th prefetch home is taken, and the device is lost when it runs: its stream and every event behind it say so
     home:K           (V8a) the K-th copy home (cuMemcpyDtoH) answers CUDA_ERROR_ECC_UNCORRECTABLE, and every later call too
     late:K           the K-th kernel never ends (what is queued behind it neither; whatever waits for its stream never returns)
     arith            a binary64 quotient is one unit in the last place off for every eighth element
     advise:K         cuMemAdvise refuses (CUDA_ERROR_NOT_SUPPORTED)
   (X176e) Managed memory as the 4090 keeps it (doc/vec/backends.md, "The CUDA backend"): a managed block is a shared
   memory object seen twice, the program's view (the address handed out) and the device's (where the kernels read and
   write).  A granule of 64 KiB the device takes (a prefetch to it, a kernel's operand) leaves the program's page table
   (MADV_DONTNEED: the data stays in the object, and the host's next touch maps it again, as the driver's fault brings a
   page home); with read-mostly advice a device's read makes a read copy (the granule stays mapped); a prefetch home
   maps the pages and keeps a read copy (measured); the withdrawal of read-mostly drops the copies, the host keeping its
   own; a device write collapses a copy to the device; a host's touch of one page brings the whole granule home
   (measured: the truth takes a granule of which the host maps a page for at home).  Not modelled: the driver's faults
   that take the dense part of a 2 MiB block along, and under read-mostly copies a device write that collapses only the
   page written (the 4090 then splits the granule between the sides: X176e's review, F3; here the device takes the whole
   granule). pa68fake_cuda_truth says per granule whether the device holds it (for tests/native/fakecuda_test.c);
   every range of cuMemAdvise must lie in a managed block (STRICT).
   Built with -DPA68_FAKE_OLD it has only the older names of the entries of CUDA 11.0 to 12.2 (cuDeviceGetUuid,
   cuDevicePrimaryCtxRelease, no cuMemPrefetchAsync_v2); with -DPA68_FAKE_ANCIENT no cuDeviceGetUuid at all. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <sys/mman.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "ptxrun.h"

typedef int CUresult; typedef uint64_t CUdeviceptr; typedef int CUdevice;
typedef struct { int type, id; } CUmemLocation;
enum { OK = 0, INVALID_VALUE = 1, OOM = 2, NO_DEVICE = 100, INVALID_CONTEXT = 201, INVALID_PTX = 218, NOT_FOUND = 500, NOT_READY = 600,
       LAUNCH_OUT_OF_RESOURCES = 701, LAUNCH_FAILED = 719, ECC = 214, NOT_SUPPORTED = 801 };
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t idle_cv = PTHREAD_COND_INITIALIZER;   /* broadcast whenever a stream has run something */
#define LOCK pthread_mutex_lock(&mu)
#define UNLOCK pthread_mutex_unlock(&mu)

static int ready; static long at_alloc = -1, at_launch = -1, at_sticky = -1, at_ecc = -1, at_late = -1, at_slow = -1, alloc_first = -1, launch_first = -1, at_advise = -1;
static int no_device, no_managed, ptx_fail, arith;
static int body_build_fail, body_build_nomem, body_load_nomem, body_build_lost; static long slow_build_ms, at_slow_run = -1;   /* (V7d) */
static long at_home = -1, n_home, at_move_lost = -1, n_moves_home, most_blocks, lie;   /* (V8a) */
static uintptr_t marks_at[64]; static unsigned n_marks_at;   /* (V8a) the marks' blocks of the last launches of bodies: marks:K */
static long n_alloc, n_alloc_dev, n_launch, n_kernel, n_advise;
static CUresult sticky;   /* an error of the context: every call answers it from then on */
static CUresult pending;  /* an error of a kernel that has failed: the next event run behind it says it, then everything */
static void read_env(void) {
  if (ready) return;
  ready = 1;
  const char *e = getenv("PA68_FAKE_DRIVER"); char w[64];
  while (e && *e) {
    size_t n = strcspn(e, ","); if (n >= sizeof w) n = sizeof w - 1;
    memcpy(w, e, n); w[n] = 0; e += n; if (*e == ',') e++;
    char *c = strchr(w, ':'); long k = 0; if (c) { *c = 0; k = atol(c + 1); }
    if (!strcmp(w, "no_device")) no_device = 1; else if (!strcmp(w, "no_managed")) no_managed = 1; else if (!strcmp(w, "ptx_fail")) ptx_fail = 1;
    else if (!strcmp(w, "arith")) arith = 1;
    else if (!strcmp(w, "body_build_fail")) body_build_fail = 1; else if (!strcmp(w, "body_build_nomem")) body_build_nomem = 1;
    else if (!strcmp(w, "body_load_nomem")) body_load_nomem = 1; else if (!strcmp(w, "slow")) at_slow_run = k;
    else if (!strcmp(w, "body_build_lost")) body_build_lost = 1; else if (!strcmp(w, "slow_build")) slow_build_ms = k;
    else if (!strcmp(w, "alloc")) at_alloc = k; else if (!strcmp(w, "launch")) at_launch = k; else if (!strcmp(w, "sticky")) at_sticky = k;
    else if (!strcmp(w, "ecc")) at_ecc = k; else if (!strcmp(w, "late")) at_late = k; else if (!strcmp(w, "slow_ecc")) at_slow = k;
    else if (!strcmp(w, "alloc_first")) alloc_first = k; else if (!strcmp(w, "launch_first")) launch_first = k;
    else if (!strcmp(w, "advise")) at_advise = k; else if (!strcmp(w, "home")) at_home = k; else if (!strcmp(w, "move_lost")) at_move_lost = k;
    else if (!strcmp(w, "grid")) most_blocks = k;
    else if (!strcmp(w, "marks")) lie = k;
  }
}
static int hit(long at, long count) { return at == 0 || (at > 0 && at == count); }

/* ---- the registry of blocks (strict memory) ---- */
enum { K_DEV = 1, K_MANAGED = 2, K_HOST = 4 };
typedef struct { uintptr_t p; size_t n; int kind; } blk;
static blk *blks; static size_t nblks, capblks;
static void reg(void *p, size_t n, int kind) {   /* (under LOCK) */
  if (nblks == capblks) { capblks = capblks ? 2 * capblks : 256; blks = realloc(blks, capblks * sizeof *blks); if (!blks) abort(); }
  blks[nblks++] = (blk){ (uintptr_t)p, n, kind };
}
static int unreg(void *p, int kinds) { for (size_t i = 0; i < nblks; i++) if (blks[i].p == (uintptr_t)p && (blks[i].kind & kinds)) { blks[i] = blks[--nblks]; return 1; } return 0; }
static void violation(const char *what, const char *name, int arg, uintptr_t p, size_t n) {
  char b[400]; snprintf(b, sizeof b, "STRICT: %s %s arg %d: [%#lx, +%zu) lies in no live block of the driver (pid %d)\n", what, name, arg, (unsigned long)p, n, (int)getpid());
  if (write(2, b, strlen(b)) < 0) {}
  const char *lg = getenv("STRICT_LOG");   /* (a harness may collect the violations of every run in one file) */
  if (lg) { FILE *f = fopen(lg, "a"); if (f) { fputs(b, f); fclose(f); } }
  abort();
}
static void strict_text(const char *what) {   /* (a rule of the driver's use broken that is no block: as violation) */
  char b[400]; snprintf(b, sizeof b, "STRICT: %s (pid %d)\n", what, (int)getpid());
  if (write(2, b, strlen(b)) < 0) {}
  const char *lg = getenv("STRICT_LOG");
  if (lg) { FILE *f = fopen(lg, "a"); if (f) { fputs(b, f); fclose(f); } }
  abort();
}
static int lies_in(uintptr_t p, size_t n, int kinds) {
  for (size_t i = 0; i < nblks; i++) if ((blks[i].kind & kinds) && p >= blks[i].p && p + n <= blks[i].p + blks[i].n) return 1;
  return 0;
}
static void inside(const char *what, const char *name, int arg, uintptr_t p, size_t n, int kinds) { if (n && !lies_in(p, n, kinds)) violation(what, name, arg, p, n); }

/* ---- (X176e) managed memory: two views of a shared memory object, a byte a granule of its state ---- */
#define GRAN ((uintptr_t)64 << 10)
typedef struct { uintptr_t prog; char *dev; size_t n; int fd; uint8_t *rm, *dup, *took; } mblk;   /* took: the device took it once */
static mblk **mblks; static size_t nmblks, capmblks;
static mblk *mblk_of(uintptr_t p) { for (size_t i = 0; i < nmblks; i++) if (p >= mblks[i]->prog && p < mblks[i]->prog + mblks[i]->n) return mblks[i]; return NULL; }   /* (under LOCK) */
static void *managed_new(size_t bytes) {   /* (under no lock) the program's view at 2 MiB, fresh (no page mapped, zero) */
  size_t align = (size_t)2 << 20, n = (bytes + 4095) & ~(size_t)4095;
  int fd = memfd_create("fakecuda", MFD_CLOEXEC);
  if (fd < 0 || ftruncate(fd, (off_t)n) != 0) { if (fd >= 0) close(fd); return NULL; }
  char *res = mmap(NULL, n + align, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if (res == MAP_FAILED) { close(fd); return NULL; }
  char *at = (char *)(((uintptr_t)res + align - 1) & ~(uintptr_t)(align - 1));
  if (at > res) munmap(res, (size_t)(at - res));
  if (at + n < res + n + align) munmap(at + n, (size_t)(res + n + align - (at + n)));
  char *prog = mmap(at, n, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, fd, 0), *dev = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
  mblk *m = calloc(1, sizeof *m); size_t ng = (n + GRAN - 1) / GRAN;
  if (prog == MAP_FAILED || dev == MAP_FAILED || !m || !(m->rm = calloc(ng, 1)) || !(m->dup = calloc(ng, 1)) || !(m->took = calloc(ng, 1))) abort();
  m->prog = (uintptr_t)prog; m->dev = dev; m->n = n; m->fd = fd;
  LOCK;
  if (nmblks == capmblks) { capmblks = capmblks ? 2 * capmblks : 64; mblks = realloc(mblks, capmblks * sizeof *mblks); if (!mblks) abort(); }
  mblks[nmblks++] = m;
  UNLOCK;
  return prog;
}
static int managed_free(void *p) {   /* (under LOCK) */
  for (size_t i = 0; i < nmblks; i++) if (mblks[i]->prog == (uintptr_t)p) {
    mblk *m = mblks[i]; mblks[i] = mblks[--nmblks];
    munmap((void *)m->prog, m->n); munmap(m->dev, m->n); close(m->fd); free(m->rm); free(m->dup); free(m->took); free(m);
    return 1;
  }
  return 0;
}
/* [p, p + n) taken by the device (under LOCK): a granule leaves the program's page table, or (read with read-mostly advice) is copied */
static void device_takes(uintptr_t p, size_t n, int writes) {
  mblk *m = n ? mblk_of(p) : NULL; if (!m) return;
  for (uintptr_t g = (p - m->prog) / GRAN; g * GRAN < p + n - m->prog && g * GRAN < m->n; g++) {
    if (m->rm[g] && !writes) { m->dup[g] = 1; continue; }
    m->dup[g] = 0; m->took[g] = 1;
    madvise((void *)(m->prog + g * GRAN), m->n - g * GRAN < GRAN ? m->n - g * GRAN : GRAN, MADV_DONTNEED);
  }
}
static void host_takes(uintptr_t p, size_t n) {   /* (no lock) a prefetch home: the pages mapped again (a read copy stays: measured) */
  for (uintptr_t q = p & ~(uintptr_t)4095; q < p + n; q += 4096) { volatile char c = *(volatile char *)q; (void)c; }
}
static uintptr_t device_view(uintptr_t p) { mblk *m = mblk_of(p); return m ? (uintptr_t)m->dev + (p - m->prog) : p; }   /* (under LOCK) */
static int pm_fd = -2;
static int any_mapped(uintptr_t q, size_t len) {
  if (pm_fd == -2) pm_fd = open("/proc/self/pagemap", O_RDONLY | O_CLOEXEC);
  size_t np = (len + 4095) / 4096; uint64_t e[16];
  if (pm_fd < 0 || np > 16 || pread(pm_fd, e, np * 8, (off_t)((q >> 12) * 8)) != (ssize_t)(np * 8)) return 0;
  for (size_t i = 0; i < np; i++) if (e[i] >> 63) return 1;
  return 0;
}
/* (for the tests) a byte a granule of [p, p + n) of a managed block: 1 where the device holds it (a read copy, or taken and not
   mapped by the host since); -1 where the range is no managed block's */
int pa68fake_cuda_truth(const void *p, size_t n, unsigned char *map) {
  LOCK; mblk *m = mblk_of((uintptr_t)p);
  if (!m || (uintptr_t)p + n > m->prog + m->n) { UNLOCK; return -1; }
  size_t k = 0;
  for (uintptr_t g = ((uintptr_t)p - m->prog) / GRAN; g * GRAN < (uintptr_t)p + n - m->prog; g++, k++)
    map[k] = m->dup[g] || (m->took[g] && !any_mapped(m->prog + g * GRAN, GRAN));   /* (a host's touch of a page brings the granule home: measured) */
  UNLOCK; return 0;
}

/* ---- the context: a stack a thread ---- */
static int ctx_obj; static __thread void *cur[16]; static __thread int ncur;
static int current(void) { return ncur > 0 && cur[ncur - 1] == &ctx_obj; }
#define NEEDS_CONTEXT if (!current()) return INVALID_CONTEXT

/* ---- streams, run by threads of their own ---- */
typedef struct event { long gen, done_gen; CUresult err; } event;
enum { OP_KERNEL, OP_RECORD, OP_COPY, OP_WAIT, OP_PREFETCH };
typedef struct function function;
typedef struct op {
  struct op *next; int kind;
  function *f; uint64_t vals[PX_PARAMS]; int fate;             /* a kernel: its arguments' values, what becomes of it */
  unsigned blocks, threads;                            /* (V7d) and its grid */
  event *e; long gen;                                  /* an event recorded, or waited for (its generation) */
  void *dst; void *src; size_t n;                      /* a copy (src owned by the op where staged) */
} op;
typedef struct stream { op *head, *tail; int busy, stuck, gone; pthread_cond_t cv; pthread_t th; } stream;
enum { FATE_RUN, FATE_STUCK, FATE_STICKY, FATE_ECC, FATE_SLOW_ECC, FATE_SLOW };
static stream *streams[64]; static int nstreams;
static int any_busy(void) { for (int i = 0; i < nstreams; i++) if (streams[i] && (streams[i]->head || streams[i]->busy)) return 1; return 0; }
static int stream_busy(stream *s) { return s->head || s->busy; }
static void wait_all_idle(void) { while (any_busy()) pthread_cond_wait(&idle_cv, &mu); }   /* (under LOCK) */
static void execute(function *f, void **args);
static int operands(const char *n, const uint64_t *v, uintptr_t *p, size_t *len, int *writes);
static int pointer_args(const char *n, int *idx);
static const char *fname(const function *f);
static px_text *body_of(const function *f);
static void run_body(op *o);
static void *run_stream(void *x) {
  stream *s = x;
  LOCK;
  for (;;) {
    while (!s->head && !s->gone) pthread_cond_wait(&s->cv, &mu);
    if (!s->head && s->gone) break;
    op *o = s->head; s->head = o->next; if (!s->head) s->tail = NULL;
    s->busy = 1;
    if (o->kind == OP_KERNEL) {
      if (o->fate == FATE_STUCK) { s->stuck = 1; for (;;) pthread_cond_wait(&s->cv, &mu); }   /* (it never ends, nor what is behind it) */
      if (o->fate == FATE_SLOW) { UNLOCK; usleep(3000000); LOCK; }   /* (V7d; then as any) */
      if (o->fate == FATE_STICKY) pending = LAUNCH_FAILED;
      else if (o->fate == FATE_ECC) pending = ECC;
      else if (o->fate == FATE_SLOW_ECC) { UNLOCK; usleep(1500000); LOCK; pending = ECC; }
      else if (!sticky && !pending && body_of(o->f)) run_body(o);   /* (V7d; it lets the lock go while the text runs) */
      else if (!sticky && !pending) {
        /* (X176e) the kernel works in the device's view; behind it the device holds its operands as the driver keeps them */
        uint64_t dv[8]; void *args[8]; int pi[8], np = pointer_args(fname(o->f), pi);
        memcpy(dv, o->vals, sizeof dv); for (int i = 0; i < np; i++) dv[pi[i]] = device_view(dv[pi[i]]);
        for (int i = 0; i < 8; i++) args[i] = &dv[i];
        UNLOCK; execute(o->f, args); LOCK;
        uintptr_t op_p[4]; size_t op_n[4]; int op_w[4], no = operands(fname(o->f), o->vals, op_p, op_n, op_w);
        for (int i = 0; i < no; i++) device_takes(op_p[i], op_n[i], op_w[i]);
      }
    } else if (o->kind == OP_RECORD) {
      if (pending) { o->e->err = pending; sticky = pending; pending = 0; }
      if (o->gen > o->e->done_gen) o->e->done_gen = o->gen;
    } else if (o->kind == OP_COPY) {
      if (!sticky) { UNLOCK; memcpy(o->dst, o->src, o->n); LOCK; }
      free(o->src);
    } else if (o->kind == OP_PREFETCH) {   /* (X176e) */
      if (o->fate == 2) sticky = ECC;
      if (!sticky) { if (o->fate) device_takes((uintptr_t)o->dst, o->n, 0); else { UNLOCK; host_takes((uintptr_t)o->dst, o->n); LOCK; } }
    } else if (o->kind == OP_WAIT) {
      while (o->e->done_gen < o->gen && !o->e->err) pthread_cond_wait(&idle_cv, &mu);
    }
    free(o);
    s->busy = 0;
    pthread_cond_broadcast(&idle_cv);
  }
  for (int i = 0; i < nstreams; i++) if (streams[i] == s) streams[i] = NULL;
  UNLOCK;
  pthread_cond_destroy(&s->cv); free(s);
  return NULL;
}
static void enqueue(stream *s, op *o) {   /* (under LOCK) */
  o->next = NULL; if (s->tail) s->tail->next = o; else s->head = o; s->tail = o;
  pthread_cond_signal(&s->cv);
}

CUresult cuInit(unsigned f) { (void)f; LOCK; read_env(); UNLOCK; return no_device ? NO_DEVICE : OK; }
CUresult cuDriverGetVersion(int *v) { *v = 13020; return OK; }
CUresult cuDeviceGetCount(int *n) { *n = no_device ? 0 : 1; return OK; }
CUresult cuDeviceGet(CUdevice *d, int i) { if (i != 0) return INVALID_VALUE; *d = 0; return OK; }
CUresult cuDeviceGetName(char *b, int n, CUdevice d) { (void)d; snprintf(b, (size_t)n, "a fake CUDA device"); return OK; }
CUresult cuDeviceTotalMem_v2(size_t *m, CUdevice d) { (void)d; *m = (size_t)8 << 30; return OK; }
static CUresult uuid(unsigned char *u, CUdevice d) { (void)d; for (int i = 0; i < 16; i++) u[i] = (unsigned char)(0xfa + i); return OK; }
#if !defined(PA68_FAKE_OLD) && !defined(PA68_FAKE_ANCIENT)
CUresult cuDeviceGetUuid_v2(unsigned char *u, CUdevice d) { return uuid(u, d); }
#endif
#if !defined(PA68_FAKE_ANCIENT)
CUresult cuDeviceGetUuid(unsigned char *u, CUdevice d) { return uuid(u, d); }
#endif
CUresult cuDeviceGetPCIBusId(char *b, int n, CUdevice d) { (void)d; snprintf(b, (size_t)n, "0000:00:00.0"); return OK; }
CUresult cuDeviceGetAttribute(int *v, int a, CUdevice d) {
  (void)d; read_env();
  switch (a) {
    case 1: *v = 1024; break; case 10: *v = 32; break; case 16: *v = 4; break; case 18: *v = 0; break;
    case 75: *v = 8; break; case 76: *v = 9; break;
    case 83: case 89: *v = !no_managed; break;
    case 88: *v = 1; break;   /* (pageable memory access announced, as the 4090 does: the backend must not use it) */
    default: *v = 0;
  }
  return OK;
}
CUresult cuDevicePrimaryCtxRetain(void **c, CUdevice d) { (void)d; *c = &ctx_obj; return OK; }
static CUresult release(void) { LOCK; wait_all_idle(); UNLOCK; return OK; }   /* (waits for every stream: for ever behind a kernel that never ends) */
#if !defined(PA68_FAKE_OLD)
CUresult cuDevicePrimaryCtxRelease_v2(CUdevice d) { (void)d; return release(); }
#endif
CUresult cuDevicePrimaryCtxRelease(CUdevice d) { (void)d; return release(); }
CUresult cuCtxPushCurrent_v2(void *c) {   /* (an entry pushes once and pops what it pushed: a deeper stack is one left behind) */
  if (c != &ctx_obj) return INVALID_CONTEXT;
  if (ncur == 8) strict_text("cuCtxPushCurrent: a context stack of 8 on one thread: an entry pushed the context and did not pop it");
  cur[ncur++] = c; return OK;
}
CUresult cuCtxPopCurrent_v2(void **c) { if (ncur == 0) return INVALID_CONTEXT; void *x = cur[--ncur]; if (c) *c = x; return OK; }
CUresult cuMemGetInfo_v2(size_t *fr, size_t *tot) { NEEDS_CONTEXT; *fr = (size_t)7 << 30; *tot = (size_t)8 << 30; return sticky; }

typedef struct { char *text; int contract, approx_div; px_text *body; } module;   /* (V7d) body: the text of a body, read */
struct function { module *m; char name[64]; };
/* (V7d) the driver's compiler apart from the load: a state that owns what it made until it is destroyed */
#define CUBIN "\177pa68fakecubin\n"
typedef struct { char *text, *made, *log; size_t made_n, cap; } linker;
CUresult cuLinkCreate_v2(unsigned n, int *opts, void **vals, void **st) {
  read_env(); NEEDS_CONTEXT;
  linker *k = calloc(1, sizeof *k);
  for (unsigned i = 0; i < n; i++) if (opts[i] == 5) k->log = vals[i]; else if (opts[i] == 6) k->cap = (size_t)(uintptr_t)vals[i];   /* (the error log: 5 the buffer, 6 its size) */
  *st = k; return OK;
}
CUresult cuLinkAddData_v2(void *st, int type, void *data, size_t size, const char *name, unsigned n, int *opts, void **vals) {
  (void)name; (void)n; (void)opts; (void)vals; linker *k = st; const char *t = data;
  if (type != 1 || !size || t[size - 1] != 0 || strlen(t) + 1 != size) strict_text("cuLinkAddData: a PTX text (type 1) with its size, the null character included");
  if (slow_build_ms > 0) { struct timespec ts = { slow_build_ms / 1000, (slow_build_ms % 1000) * 1000000L }; nanosleep(&ts, NULL); }
  if (body_build_fail) {
    if (k->log && k->cap) snprintf(k->log, k->cap, "the fake driver refuses a body's text\n(PA68_FAKE_DRIVER=body_build_fail)");
    return INVALID_PTX;
  }
  k->text = strdup(t); return OK;
}
CUresult cuLinkComplete(void *st, void **cubin, size_t *size) {
  linker *k = st; if (!k->text) return INVALID_VALUE;
  if (body_build_nomem) return OOM;
  size_t h = strlen(CUBIN); k->made_n = h + strlen(k->text) + 1; k->made = malloc(k->made_n);
  memcpy(k->made, CUBIN, h); strcpy(k->made + h, k->text); *cubin = k->made; *size = k->made_n; return OK;
}
CUresult cuLinkDestroy(void *st) {   /* (what it made is no image any more: overwritten, and kept, so that a load of it is seen) */
  linker *k = st; if (k->made) memset(k->made, 0xdb, k->made_n);
  if (k->log && k->cap) k->log[k->cap - 1] = 0;
  free(k->text); free(k); return OK;
}
CUresult cuModuleLoadDataEx(void **mp, const void *img, unsigned n, int *opts, void **vals) {
  (void)n; (void)opts; (void)vals; read_env(); NEEDS_CONTEXT;
  if (ptx_fail) return INVALID_PTX;
  const char *t = img; size_t h = strlen(CUBIN);
  if ((unsigned char)t[0] == 0xdb) strict_text("the image of a module is one its link state took with it (cuLinkDestroy)");
  if (!strncmp(t, CUBIN, h)) t += h;
  module *m = calloc(1, sizeof *m); m->text = strdup(t);
  if (strstr(m->text, ".entry pa_vecbody(")) {   /* (V7d) a body's */
    LOCK; CUresult s = sticky; int busy = any_busy(); UNLOCK;
    if (s) return s;
    if (busy) strict_text("a body's module is loaded while the context has something to do (the load waits for all of it, for ever behind a kernel that never ends)");
    if (body_load_nomem) return OOM;
    if (body_build_lost) { LOCK; sticky = ECC; UNLOCK; return ECC; }
    m->body = calloc(1, sizeof *m->body);
    if (!px_read(m->body, m->text)) { char b[300]; snprintf(b, sizeof b, "the PTX of a body: %s", m->body->why); strict_text(b); }
    *mp = m; return OK;
  }
  static const char *const plain[] = { "mul.f32 ", "add.f32 ", "mul.f64 ", "add.f64 ", "sub.f32 ", "sub.f64 " };
  for (size_t i = 0; i < sizeof plain / sizeof plain[0]; i++) if (strstr(m->text, plain[i])) m->contract = 1;
  m->approx_div = strstr(m->text, "div.approx") || strstr(m->text, "div.full");
  *mp = m; return OK;
}
CUresult cuModuleGetFunction(void **fp, void *mp, const char *name) {
  module *m = mp; char pat[96]; snprintf(pat, sizeof pat, ".entry %s(", name);
  if (!strstr(m->text, pat)) return NOT_FOUND;
  function *f = calloc(1, sizeof *f); f->m = m; snprintf(f->name, sizeof f->name, "%s", name); *fp = f; return OK;
}
CUresult cuModuleUnload(void *m) { (void)m; return OK; }
CUresult cuStreamCreate(void **sp, unsigned f) {
  (void)f; NEEDS_CONTEXT;
  stream *s = calloc(1, sizeof *s); pthread_cond_init(&s->cv, NULL);
  LOCK;
  int k = 0; while (k < nstreams && streams[k]) k++;
  if (k == 64) { UNLOCK; free(s); return OOM; }
  streams[k] = s; if (k == nstreams) nstreams++;
  pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED);
  int bad = pthread_create(&s->th, &a, run_stream, s);
  if (bad) { streams[k] = NULL; UNLOCK; free(s); return OOM; }
  CUresult r = sticky; UNLOCK;
  *sp = s; return r;
}
CUresult cuStreamQuery(void *sp) { stream *s = sp; LOCK; CUresult r = sticky ? sticky : stream_busy(s) ? NOT_READY : OK; UNLOCK; return r; }
CUresult cuStreamSynchronize(void *sp) { stream *s = sp; LOCK; while (stream_busy(s)) pthread_cond_wait(&idle_cv, &mu); CUresult r = sticky; UNLOCK; return r; }
CUresult cuStreamDestroy_v2(void *sp) { stream *s = sp; LOCK; s->gone = 1; pthread_cond_signal(&s->cv); UNLOCK; return OK; }   /* (at once: it goes when it has run) */
CUresult cuStreamWaitEvent(void *sp, void *ep, unsigned f) {
  (void)f; stream *s = sp; event *e = ep; LOCK;
  if (e->done_gen < e->gen) { op *o = calloc(1, sizeof *o); o->kind = OP_WAIT; o->e = e; o->gen = e->gen; enqueue(s, o); }
  CUresult r = sticky; UNLOCK; return r;
}
CUresult cuEventCreate(void **e, unsigned f) { (void)f; NEEDS_CONTEXT; *e = calloc(1, sizeof(event)); return sticky; }
CUresult cuEventRecord(void *ep, void *sp) {
  event *e = ep; stream *s = sp; LOCK;
  op *o = calloc(1, sizeof *o); o->kind = OP_RECORD; o->e = e; o->gen = ++e->gen; enqueue(s, o);
  CUresult r = sticky; UNLOCK; return r;
}
CUresult cuEventQuery(void *ep) { event *e = ep; LOCK; CUresult r = e->err ? e->err : sticky ? sticky : e->done_gen >= e->gen ? OK : NOT_READY; UNLOCK; return r; }
CUresult cuEventDestroy_v2(void *e) { (void)e; return OK; }   /* (a stream may still record it: it is kept) */

/* ---- (V7d) a body computed from its text ---- */
static px_text *body_of(const function *f) { return f->m->body; }
/* the device's side of a range of the program's addresses, which must lie in a live block (under LOCK) */
static px_range body_range(int arg, uintptr_t p, size_t n, int kinds) {
  inside("kernel", "pa_vecbody", arg, p, n, kinds);
  return (px_range){ p, n, (intptr_t)(device_view(p) - p) };
}
static void run_body(op *o) {   /* (under LOCK) */
  px_text *t = body_of(o->f); const int D = K_DEV | K_MANAGED;
  uintptr_t rec = (uintptr_t)o->vals[0], rows = (uintptr_t)o->vals[1], res = (uintptr_t)o->vals[2], flag = (uintptr_t)o->vals[3], marks = (uintptr_t)o->vals[4];
  int64_t n = (int64_t)o->vals[6] - (int64_t)o->vals[5] + 1;
  px_range *rd = calloc((size_t)t->nrows + 2, sizeof *rd), wr[3]; int nrd = 0;
  size_t left = 0;   /* the record: from where it was given to the end of its block */
  for (size_t i = 0; i < nblks; i++) if ((blks[i].kind & D) && rec >= blks[i].p && rec < blks[i].p + blks[i].n) left = blks[i].p + blks[i].n - rec;
  rd[nrd++] = body_range(0, rec, left ? left : 1, D);
  for (int k = 0; k < t->nrows; k++) {   /* a captured row: its elements by the descriptor in the record {data, off, lw[], up[], st[]} */
    const px_row *w = &t->row[k]; size_t dn = 16 + 24 * (size_t)w->dims; int64_t f[2], lw, up, st;
    if ((size_t)w->at + dn > left) violation("a row's descriptor beyond the record of", "pa_vecbody", 0, rec + (uintptr_t)w->at, dn);
    const char *q = (const char *)(rec + (uintptr_t)rd[0].view) + w->at; memcpy(f, q, 16);
    __int128 least = 0, most = 0; int none = 0;
    for (int i = 0; i < w->dims; i++) {
      memcpy(&lw, q + 16 + 8 * i, 8); memcpy(&up, q + 16 + 8 * (w->dims + i), 8); memcpy(&st, q + 16 + 8 * (2 * w->dims + i), 8);
      if (up < lw) none = 1;
      __int128 span = ((__int128)up - lw) * st; if (span < 0) least += span; else most += span;
    }
    if (none) continue;
    __int128 lo = (__int128)rows + f[0] + f[1] + least, bytes = most - least + w->width;
    if (lo < 0 || lo > UINTPTR_MAX || bytes > ((__int128)1 << 47)) violation("a row beyond the address space of", "pa_vecbody", 1, (uintptr_t)lo, 1);
    rd[nrd++] = body_range(1, (uintptr_t)lo, (size_t)bytes, D);
  }
  wr[0] = body_range(2, res, (size_t)n * (size_t)t->result_bytes, D); wr[1] = body_range(3, flag, 4, K_HOST | D);
  px_range head = body_range(4, marks, 16, K_DEV); uint32_t h[4]; memcpy(h, (const char *)(marks + (uintptr_t)head.view), 16);   /* (V8a) */
  if (h[0] != 0 || h[1] != 0xffffffffu || h[2] < 1) strict_text("the marks of a body's launch hold those of another (their head is not a launch's beginning)");
  wr[2] = body_range(4, marks, 16 + 8 * (size_t)h[2], K_DEV); wr[2].p += 16; wr[2].n -= 16; rd[nrd++] = head;
  px_text own = *t;   /* (its reason is a launch's own: two streams may run one text) */
  UNLOCK; int fine = px_run(&own, o->vals, o->blocks, o->threads, rd, nrd, wr, 3, head);
  if (!fine) { char b[300]; snprintf(b, sizeof b, "the PTX of a body, %s", own.why); strict_text(b); }
  LOCK;
  for (int k = 1; k < nrd - 1; k++) device_takes(rd[k].p, rd[k].n, 0);
  device_takes(wr[0].p, wr[0].n, 1);
  free(rd);
}

static CUresult take(CUdeviceptr *p, size_t bytes, size_t align, int kind) {
  NEEDS_CONTEXT;
  LOCK; read_env(); long k = ++n_alloc; long kd = kind == K_DEV ? ++n_alloc_dev : 0; CUresult s = sticky; UNLOCK;
  if (s) return s;
  if (kind == K_MANAGED && no_managed) return NOT_SUPPORTED;
  if (hit(at_alloc, k) || bytes > ((size_t)4 << 30) || (alloc_first > 0 && kind == K_DEV && kd <= alloc_first)) return OOM;
  void *q = NULL;
  if (kind == K_MANAGED) { if (!(q = managed_new(bytes ? bytes : 8))) return OOM; }   /* (X176e: fresh, nothing mapped) */
  else { if (posix_memalign(&q, align, bytes ? bytes : 8) != 0) return OOM; memset(q, 0, bytes); }
  *p = (CUdeviceptr)(uintptr_t)q;
  LOCK; reg(q, bytes ? bytes : 8, kind); UNLOCK;
  return OK;
}
CUresult cuMemAlloc_v2(CUdeviceptr *p, size_t bytes) { return take(p, bytes, 256, K_DEV); }
CUresult cuMemAllocManaged(CUdeviceptr *p, size_t bytes, unsigned f) { (void)f; return take(p, bytes, (size_t)2 << 20, K_MANAGED); }
static CUresult give(void *p, int kinds) {   /* (measured: a free waits until no stream runs anything) */
  NEEDS_CONTEXT;
  LOCK; wait_all_idle(); int known = unreg(p, kinds), shared = known && managed_free(p); UNLOCK;
  if (!known) return INVALID_VALUE;
  if (!shared) free(p);
  return OK;
}
CUresult cuMemFree_v2(CUdeviceptr p) { return give((void *)(uintptr_t)p, K_DEV | K_MANAGED); }
CUresult cuMemAllocHost_v2(void **p, size_t bytes) { NEEDS_CONTEXT; *p = calloc(1, bytes); if (!*p) return OOM; LOCK; reg(*p, bytes, K_HOST); UNLOCK; return OK; }
CUresult cuMemFreeHost(void *p) { return give(p, K_HOST); }
CUresult cuMemcpyHtoDAsync_v2(CUdeviceptr d, const void *src, size_t n, void *sp) {
  NEEDS_CONTEXT;
  stream *s = sp; LOCK; inside("copy to the device", "HtoD", 0, (uintptr_t)d, n, K_DEV | K_MANAGED);
  int pinned = lies_in((uintptr_t)src, n, K_HOST);
  if (!pinned) while (stream_busy(s)) pthread_cond_wait(&idle_cv, &mu);   /* (pageable: staged, behind what the stream runs: measured) */
  CUresult r = sticky;
  if (!r) { op *o = calloc(1, sizeof *o); o->kind = OP_COPY; o->dst = (void *)(uintptr_t)d; o->src = malloc(n ? n : 1); o->n = n; memcpy(o->src, src, n); enqueue(s, o); }
  UNLOCK; return r;
}
/* (V8a) marks:K: d holds what the device has of the marks block m, its head or its list: made to contradict itself */
static void lie_of_marks(void *d, size_t n, int of_head) {
  static __thread uint32_t least; uint32_t *h = d; int64_t *q = d; size_t k = n / 8, w = 0;
  if (of_head) { least = h[1]; if (lie == 8) h[1] = 0; if (lie == 9) h[1]++; if (lie == 10) h[0] = 0; if (lie == 11) h[0] += 3; if (lie == 12) h[0] = 0x80000001u; return; }
  for (size_t i = 0; i < k; i++) if (q[i] == (int64_t)least) w = i;
  if (lie == 1 && k > 1) q[1] = q[0];
  if (lie == 2 && k > 1) q[w] = q[w ? 0 : 1];
  if (lie == 3) q[w] += 1;
  if (lie == 4) for (size_t i = 0; i < k; i++) q[i] = (int64_t)i;
  if (lie == 5) memset(q, 0, n);
  if (lie == 6) q[k - 1] = -1;
  if (lie == 7) for (size_t i = 1; i < k; i++) q[i] = q[0];
}
CUresult cuMemcpyDtoH_v2(void *d, CUdeviceptr s, size_t n) {   /* (the legacy stream: it waits for no other stream: measured) */
  NEEDS_CONTEXT;
  LOCK; read_env(); inside("copy home", "DtoH", 1, (uintptr_t)s, n, K_DEV | K_MANAGED); if (hit(at_home, ++n_home)) sticky = ECC; CUresult r = sticky; UNLOCK;
  if (!r) memcpy(d, (void *)(uintptr_t)s, n);
  if (!r && lie > 0) for (int i = 0; i < 64; i++) if (marks_at[i] && (s == marks_at[i] || s == marks_at[i] + 16)) { lie_of_marks(d, n, s == marks_at[i]); break; }
  return r;
}
#if !defined(PA68_FAKE_OLD)
CUresult cuMemPrefetchAsync_v2(CUdeviceptr p, size_t n, CUmemLocation l, unsigned f, void *s) {
  (void)f; NEEDS_CONTEXT;
  LOCK; inside("prefetch", "prefetch", 0, (uintptr_t)p, n, K_MANAGED); CUresult r = sticky;
  if (!r) { op *o = calloc(1, sizeof *o); o->kind = OP_PREFETCH; o->dst = (void *)(uintptr_t)p; o->n = n; o->fate = l.type == 1 ? 1 : hit(at_move_lost, ++n_moves_home) ? 2 : 0; enqueue(s, o); }   /* (X176e) */
  UNLOCK; return r;
}
#endif
/* (X176e) read-mostly advice: set, or withdrawn (the device's read copies dropped, the host keeping its own: measured);
   set on a granule the device holds alone, the device keeps a copy where the host reads it (measured: M8; a host's write
   would drop it, which the double does not see: it takes every touch for a read); preferred location and accessed-by
   taken and not modelled (the backend gives neither) */
static CUresult advise(CUdeviceptr p, size_t n, int advice) {
  NEEDS_CONTEXT;
  LOCK; read_env(); inside("advice", "cuMemAdvise", 0, (uintptr_t)p, n, K_MANAGED); CUresult r = sticky; long k = ++n_advise;
  if (!r && hit(at_advise, k)) r = NOT_SUPPORTED;
  if (!r && (advice < 1 || advice > 6)) r = INVALID_VALUE;
  mblk *m = mblk_of((uintptr_t)p);
  if (!r && m && (advice == 1 || advice == 2))
    for (uintptr_t g = ((uintptr_t)p - m->prog) / GRAN; g * GRAN < (uintptr_t)p + n - m->prog && g * GRAN < m->n; g++) {
      if (advice == 1 && !m->rm[g] && m->took[g] && !any_mapped(m->prog + g * GRAN, GRAN)) m->dup[g] = 1;
      m->rm[g] = advice == 1;
      if (advice == 2) m->dup[g] = 0;
    }
  UNLOCK; return r;
}
CUresult cuMemAdvise(CUdeviceptr p, size_t n, int advice, CUdevice d) { (void)d; return advise(p, n, advice); }
#if !defined(PA68_FAKE_OLD) && !defined(PA68_FAKE_ANCIENT)
CUresult cuMemAdvise_v2(CUdeviceptr p, size_t n, int advice, CUmemLocation l) { (void)l; return advise(p, n, advice); }
#endif

/* ---- the kernels, as the host computes them ---- */
static double tree_r(const double *x, int64_t n) { if (n == 1) return x[0]; int64_t l = (n + 1) / 2; return tree_r(x, l) + tree_r(x + l, n - l); }
static int64_t tree_i(const int64_t *x, int64_t n, int *ov) {
  if (n == 1) return x[0];
  int64_t l = (n + 1) / 2, a = tree_i(x, l, ov), b = tree_i(x + l, n - l, ov), z;
  if (__builtin_add_overflow(a, b, &z)) *ov = 1;
  return z;
}
static int real_bad(double z, int checks) { return isnan(z) || ((checks & 4) && isinf(z)); }
#define P(T, i) (*(T *)args[i])
#define PTR(T, i) ((T *)(uintptr_t)P(CUdeviceptr, i))
/* the sizes of a kernel's arguments, by its name (the values are copied at the launch, as cuLaunchKernel does) */
static int arg_sizes(const char *n, int *z) {
  int op;
  if (sscanf(n, "pa_real_%d", &op) == 1 || sscanf(n, "pa_int_%d", &op) == 1) { int s[] = { 8, 8, 8, 8, 8, 8, 4, 8 }; memcpy(z, s, sizeof s); return 8; }
  if (!strcmp(n, "pa_widen")) { int s[] = { 8, 8, 8, 8 }; memcpy(z, s, sizeof s); return 4; }
  if (sscanf(n, "pa_entier_%d", &op) == 1) { int s[] = { 8, 8, 8, 8, 8 }; memcpy(z, s, sizeof s); return 5; }
  if (!strcmp(n, "pa_tree_real") || !strcmp(n, "pa_tree_int")) { int s[] = { 8, 8, 8, 4, 8, 4, 4, 8 }; memcpy(z, s, sizeof s); return 8; }
  if (sscanf(n, "pa_v32_%d", &op) == 1) { int s[] = { 8, 8, 8, 8 }; memcpy(z, s, sizeof s); return 4; }
  if (sscanf(n, "pa_rounds_%d", &op) == 1) { int s[] = { 8, 8, 4 }; memcpy(z, s, sizeof s); return 3; }
  if (!strcmp(n, "pa_vecbody")) { int s[] = { 8, 8, 8, 8, 8, 8, 8, 8, 8 }; memcpy(z, s, sizeof s); return 9; }
  return 0;
}
/* every pointer a kernel is given lies in a block the driver handed out (under LOCK) */
static void check_args(function *f, void **args) {
  const char *n = f->name; int op = 0; const int D = K_DEV | K_MANAGED, F = K_HOST | K_DEV | K_MANAGED;
  if (sscanf(n, "pa_real_%d", &op) == 1 || sscanf(n, "pa_int_%d", &op) == 1) {
    uintptr_t a = P(CUdeviceptr, 0), b = P(CUdeviceptr, 1), r = P(CUdeviceptr, 3); int64_t from = P(int64_t, 4), to = P(int64_t, 5);
    size_t m = to > from ? (size_t)(to - from) * 8 : 0;
    inside("kernel", n, 0, a + (uintptr_t)from * 8, m, D); if (op >= 1 && op <= 4) inside("kernel", n, 1, b + (uintptr_t)from * 8, m, D);
    inside("kernel", n, 3, r + (uintptr_t)from * 8, m, D); inside("kernel", n, 7, P(CUdeviceptr, 7), 4, F);
  } else if (!strcmp(n, "pa_widen") || sscanf(n, "pa_entier_%d", &op) == 1) {
    int64_t from = P(int64_t, 2), to = P(int64_t, 3); size_t m = to > from ? (size_t)(to - from) * 8 : 0;
    inside("kernel", n, 0, P(CUdeviceptr, 0) + (uintptr_t)from * 8, m, D); inside("kernel", n, 1, P(CUdeviceptr, 1) + (uintptr_t)from * 8, m, D);
    if (n[3] == 'e') inside("kernel", n, 4, P(CUdeviceptr, 4), 4, F);
  } else if (!strcmp(n, "pa_tree_real") || !strcmp(n, "pa_tree_int")) {
    int64_t off = P(int64_t, 1), m0 = P(int64_t, 2); unsigned L = P(unsigned, 3), final = P(unsigned, 5);
    inside("kernel", n, 0, P(CUdeviceptr, 0) + (uintptr_t)off * 8, (size_t)m0 * 8, D);
    inside("kernel", n, 4, P(CUdeviceptr, 4), final ? 8 : (size_t)8 << L, D); inside("kernel", n, 7, P(CUdeviceptr, 7), 4, F);
  } else if (sscanf(n, "pa_v32_%d", &op) == 1) {
    int64_t m = P(int64_t, 3); for (int i = 0; i < 3; i++) inside("kernel", n, i, P(CUdeviceptr, i), (size_t)m * 4, D);
  } else if (sscanf(n, "pa_rounds_%d", &op) == 1) {
    inside("kernel", n, 0, P(CUdeviceptr, 0), (size_t)P(int64_t, 1) * 8, D);
  } else if (f->m->body) {   /* (V7d) the pointers as they are given; the rows, once the record is there (run_body) */
    int64_t first = P(int64_t, 5), last = P(int64_t, 6); if (last < first) strict_text("a body launched over no iteration");
    inside("kernel", n, 0, P(CUdeviceptr, 0), 1, D); if (P(CUdeviceptr, 1)) inside("kernel", n, 1, P(CUdeviceptr, 1), 1, D);
    inside("kernel", n, 2, P(CUdeviceptr, 2), (size_t)(last - first + 1) * (size_t)f->m->body->result_bytes, D); inside("kernel", n, 3, P(CUdeviceptr, 3), 4, F);
    inside("kernel", n, 4, P(CUdeviceptr, 4), 16, K_DEV); marks_at[n_marks_at++ % 64] = P(CUdeviceptr, 4);   /* (V8a) the marks: never the host's memory, whose atomic operations are the driver's grace */
  }
}
/* (X176e) the arguments that are pointers, and the managed operands a kernel reads or writes (by the values at its launch) */
static const char *fname(const function *f) { return f->name; }
static int pointer_args(const char *n, int *idx) {
  int op, k = 0;
  if (sscanf(n, "pa_real_%d", &op) == 1 || sscanf(n, "pa_int_%d", &op) == 1) { idx[k++] = 0; idx[k++] = 1; idx[k++] = 3; idx[k++] = 7; }
  else if (!strcmp(n, "pa_widen")) { idx[k++] = 0; idx[k++] = 1; }
  else if (sscanf(n, "pa_entier_%d", &op) == 1) { idx[k++] = 0; idx[k++] = 1; idx[k++] = 4; }
  else if (!strcmp(n, "pa_tree_real") || !strcmp(n, "pa_tree_int")) { idx[k++] = 0; idx[k++] = 4; idx[k++] = 7; }
  else if (sscanf(n, "pa_v32_%d", &op) == 1) { idx[k++] = 0; idx[k++] = 1; idx[k++] = 2; }
  else if (sscanf(n, "pa_rounds_%d", &op) == 1) idx[k++] = 0;
  return k;
}
static int operands(const char *n, const uint64_t *v, uintptr_t *p, size_t *len, int *writes) {
  int op, k = 0; int64_t from, to;
  #define OPND(x, l, w) do { p[k] = (uintptr_t)(x); len[k] = (size_t)(l); writes[k] = (w); k++; } while (0)
  if (sscanf(n, "pa_real_%d", &op) == 1 || sscanf(n, "pa_int_%d", &op) == 1) {
    from = (int64_t)v[4]; to = (int64_t)v[5]; if (to <= from) return 0;
    OPND(v[0] + (uint64_t)from * 8, (to - from) * 8, 0); if (v[1]) OPND(v[1] + (uint64_t)from * 8, (to - from) * 8, 0); OPND(v[3] + (uint64_t)from * 8, (to - from) * 8, 1);
  } else if (!strcmp(n, "pa_widen") || sscanf(n, "pa_entier_%d", &op) == 1) {
    from = (int64_t)v[2]; to = (int64_t)v[3]; if (to <= from) return 0;
    OPND(v[0] + (uint64_t)from * 8, (to - from) * 8, 0); OPND(v[1] + (uint64_t)from * 8, (to - from) * 8, 1);
  } else if (!strcmp(n, "pa_tree_real") || !strcmp(n, "pa_tree_int")) {
    OPND(v[0] + v[1] * 8, v[2] * 8, 0); OPND(v[4], (uint32_t)v[5] ? 8 : (size_t)8 << (uint32_t)v[3], 1);
  }
  #undef OPND
  return k;
}
static void execute(function *f, void **args) {
  const char *n = f->name; int op = 0;
  if (sscanf(n, "pa_real_%d", &op) == 1) {
    double *a = PTR(double, 0), *b = PTR(double, 1), s = P(double, 2), *r = PTR(double, 3); int64_t from = P(int64_t, 4), to = P(int64_t, 5);
    unsigned checks = P(unsigned, 6); int32_t *flag = PTR(int32_t, 7);
    for (int64_t i = from; i < to; i++) {
      double v = a[i], z;
      switch (op) {
        case 1: z = v + b[i]; break; case 2: z = v - b[i]; break; case 3: z = v * b[i]; break;
        case 4: z = v / b[i]; if (arith && (i & 7) == 3 && isfinite(z) && z != 0) z = nextafter(z, INFINITY); break;
        case 5: z = v + s; break; case 6: z = v - s; break; case 7: z = s - v; break; case 8: z = v * s; break; case 9: z = v / s; break;
        case 11: z = -v; break; default: z = fabs(v);
      }
      if (real_bad(z, (int)checks)) *flag = 1;
      r[i] = z;
    }
  } else if (sscanf(n, "pa_int_%d", &op) == 1) {
    int64_t *a = PTR(int64_t, 0), *b = PTR(int64_t, 1), s = P(int64_t, 2), *r = PTR(int64_t, 3), from = P(int64_t, 4), to = P(int64_t, 5);
    unsigned checks = P(unsigned, 6); int32_t *flag = PTR(int32_t, 7);
    for (int64_t i = from; i < to; i++) {
      int64_t v = a[i], y = op >= 1 && op <= 3 ? b[i] : s, z = 0; int ov = 0;
      switch (op) {
        case 1: case 5: ov = __builtin_add_overflow(v, y, &z); break; case 2: case 6: ov = __builtin_sub_overflow(v, y, &z); break;
        case 7: ov = __builtin_sub_overflow(y, v, &z); break; case 3: case 8: ov = __builtin_mul_overflow(v, y, &z); break;
        case 11: ov = __builtin_sub_overflow((int64_t)0, v, &z); break;
        default: ov = v == INT64_MIN; z = v < 0 ? (int64_t)(0 - (uint64_t)v) : v;
      }
      if (ov && (checks & 2)) *flag = 1;
      r[i] = z;
    }
  } else if (!strcmp(n, "pa_widen")) {
    int64_t *a = PTR(int64_t, 0); double *r = PTR(double, 1); int64_t from = P(int64_t, 2), to = P(int64_t, 3);
    for (int64_t i = from; i < to; i++) r[i] = (double)a[i];
  } else if (sscanf(n, "pa_entier_%d", &op) == 1) {
    double *a = PTR(double, 0); int64_t *r = PTR(int64_t, 1), from = P(int64_t, 2), to = P(int64_t, 3); int32_t *flag = PTR(int32_t, 4);
    for (int64_t i = from; i < to; i++) {
      double v = a[i], fl;
      if (op == 1) fl = floor(v); else { double t = trunc(v); fl = t + (fabs(v - t) >= 0.5 ? copysign(1.0, v) : 0.0); }
      if (!(fl >= -0x1p63 && fl < 0x1p63)) { *flag = 1; r[i] = 0; } else r[i] = (int64_t)fl;
    }
  } else if (!strcmp(n, "pa_tree_real") || !strcmp(n, "pa_tree_int")) {
    int integral = n[8] == 'i';
    char *xs = PTR(char, 0); int64_t off = P(int64_t, 1), m0 = P(int64_t, 2); unsigned L = P(unsigned, 3); char *roots = PTR(char, 4);
    unsigned final = P(unsigned, 5), checks = P(unsigned, 6); int32_t *flag = PTR(int32_t, 7);
    for (int64_t g = 0; g < ((int64_t)1 << L); g++) {
      int64_t lo = off, m = m0;
      for (int b = (int)L - 1; b >= 0; b--) { int64_t left = (m + 1) / 2; if ((g >> b) & 1) { lo += left; m -= left; } else m = left; }
      if (integral) { int ov = 0; ((int64_t *)roots)[g] = tree_i((int64_t *)xs + lo, m, &ov); if (ov && (checks & 2)) *flag = 1; }
      else { double v = tree_r((double *)xs + lo, m); ((double *)roots)[g] = v; if (final && real_bad(v, (int)checks)) *flag = 1; }
    }
  } else if (sscanf(n, "pa_v32_%d", &op) == 1) {
    float *a = PTR(float, 0), *b = PTR(float, 1), *r = PTR(float, 2); int64_t m = P(int64_t, 3);
    for (int64_t i = 0; i < m; i++) {
      if (op == 1) r[i] = f->m->approx_div ? a[i] * (1.0f / b[i]) : a[i] / b[i];
      else if (op == 2) r[i] = a[i] * b[i];
      else if (f->m->contract) r[i] = fmaf(a[i], b[i], b[m - 1 - i]);
      else { volatile float p = a[i] * b[i]; r[i] = p + b[m - 1 - i]; }
    }
  } else if (sscanf(n, "pa_rounds_%d", &op) == 1) {
    double *r = PTR(double, 0); int64_t m = P(int64_t, 1);
    for (int64_t i = 0; i < m; i++) r[i] = (double)i;
  }
}
CUresult cuLaunchKernel(void *fp, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz, unsigned sh, void *sp, void **args, void **extra) {
  (void)gy; (void)gz; (void)by; (void)bz; (void)sh; (void)extra;
  NEEDS_CONTEXT;
  function *f = fp; stream *s = sp;
  int z[PX_PARAMS]; int na = arg_sizes(f->name, z);
  if (na == 0) return INVALID_VALUE;
  LOCK; read_env();
  if (sticky) { UNLOCK; return sticky; }
  long c = ++n_launch;
  if (hit(at_launch, c)) { UNLOCK; return LAUNCH_OUT_OF_RESOURCES; }
  if (launch_first > 0 && c <= launch_first) { UNLOCK; return OOM; }
  check_args(f, args);
  op *o = calloc(1, sizeof *o); o->kind = OP_KERNEL; o->f = f; o->blocks = f->m->body && most_blocks > 0 && most_blocks < (long)gx ? (unsigned)most_blocks : gx; o->threads = bx;
  for (int i = 0; i < na; i++) memcpy(&o->vals[i], args[i], (size_t)z[i]);
  long k = ++n_kernel;
  o->fate = hit(at_late, k) ? FATE_STUCK : hit(at_sticky, k) ? FATE_STICKY : hit(at_ecc, k) ? FATE_ECC : hit(at_slow, k) ? FATE_SLOW_ECC : hit(at_slow_run, k) ? FATE_SLOW : FATE_RUN;
  enqueue(s, o);
  UNLOCK;
  return OK;
}
