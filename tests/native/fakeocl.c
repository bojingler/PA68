/* fakeocl.c - a driver double of OpenCL for the tests of the layer's OpenCL backend (plan/x176_design.md 7; X176a).

   Built as a libOpenCL.so.1 of its own and found before the system's ICD loader through LD_LIBRARY_PATH
   (tests/tools/vecdriver-check.py), it answers the entries rt/c/pa68vec_opencl.c calls as the OpenCL specification says,
   with one device ("a fake OpenCL device") whose memory is the host's, and computes each kernel of the backend's program
   by name with host code that models the kernel: the backend's dealings with a driver (errors, events, the wait, the
   copies, refusals, a device that never ends) are judged on every machine, without a GPU.  The kernels' own text is
   judged on a device (check-vec-device, tests/vec/exact-check.py).

   It models what NVIDIA's OpenCL was measured to do (P4b): a text without `#pragma OPENCL FP_CONTRACT OFF` has its
   binary32 a * b + c fused; a program built without -cl-fp32-correctly-rounded-divide-sqrt divides binary32 by a
   reciprocal.  So dropping either is seen by the verification here too.

   PA68_FAKE_DRIVER=WORD[:K],... injects (K: the K-th call, 1 the first; no K: every call):
     no_device        clGetPlatformIDs finds no platform
     no_fp64          the device announces no cl_khr_fp64
     build_fail       clBuildProgram fails
     body_build_fail  (V7c) clBuildProgram refuses a body's text (one of OPENCLC's, rt/c/pa68vec_oclc.h)
     body_build_nomem (V7c) clBuildProgram answers a body's text with CL_OUT_OF_HOST_MEMORY
     slow_build:MS    (V7c) the build of a body's text takes MS milliseconds more
                      (V7d) a build of a body's text begun behind a kernel that never ends never returns (NVIDIA's waits for
                      every kernel the context runs)
     alloc:K          clCreateBuffer refuses (CL_MEM_OBJECT_ALLOCATION_FAILURE)
     first_kernel:K   clEnqueueNDRangeKernel refuses with -4, as NVIDIA's at the first kernel of a buffer beyond its memory
     broken:K         the K-th kernel's event ends with an error (-9999: the device is broken)
     late:K           the K-th kernel never ends (its event stays queued; what follows it in the queue is not done either,
                      a read that waits behind it never returns, and the queue's release never returns)
     grid:K           (V8a) a body's kernel runs with at most K work-items (the layer asks for one an iteration where it can):
                      every one has many iterations then, as in a loop longer than the largest grid
     arith            a binary64 quotient is one unit in the last place off for every eighth element
     wrong_int        an integral sum is one off
     lazy             an event is seen ended only 2 ms after its command was queued (as NVIDIA's markers and events are
                      seen late: the review of X176a, F5)
   Every call takes one lock: the double is a model, not a fast device.  (The review of X176a, F1 to F5, and of X176b,
   finding 1.)  Strict memory: every buffer it handed out is kept, a buffer made over the host's own memory
   (CL_MEM_USE_HOST_PTR, or a host pointer given) and a kernel argument or a transfer on anything but a live buffer are
   "STRICT: ..." on the standard error (and appended to $STRICT_LOG) and an abort (a device given the program's own memory: HMM).  A transfer between
   a buffer and the host's (pageable) memory is done within its call behind what its queue holds, as NVIDIA's OpenCL does
   it: on a queue behind a kernel that never ends it never returns, blocking or not; a read into pinned memory (a mapped
   buffer of CL_MEM_ALLOC_HOST_PTR) is queued there and returns.  NVIDIA's last release of a buffer waits for every
   kernel the context runs (0.84 s behind another offer's kernel on the 4090): the double takes such a release, behind a
   kernel that never ends or (lazy) within 2 ms of a command queued without blocking, for a violation; and (lazy) a
   transfer of the program's memory on a queue within 2 ms of a kernel queued there.  An error of one command (broken:K)
   fails that command's event alone, as a conforming driver may.  One difference it keeps on purpose (V7c): NVIDIA's driver
   (620.73.04) writes its count of a refused text's errors ("1 error generated.") on the process's standard error itself,
   whatever the build's options (it takes no option of clang's, -fno-caret-diagnostics included); the double writes
   nothing there, so a test's streams hold what PA/68 writes and nothing else. */
#define _GNU_SOURCE
#include <math.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#define PA_OCLC_BUILDER
#include "pa68vec_oclc.h"

typedef int32_t cl_int; typedef uint32_t cl_uint; typedef uint64_t cl_ulong;
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
#define LOCK pthread_mutex_lock(&mu)
#define UNLOCK pthread_mutex_unlock(&mu)

/* ---- the injections ---- */
static int ready; static long at_alloc = -1, at_first_kernel = -1, at_broken = -1, at_late = -1;
static int no_device, no_fp64, build_fail, arith, wrong_int, lazy;
static int body_build_fail, body_build_nomem; static long slow_build_ms;   /* (V7c) a body's text refused; no memory for its build; a build that takes so long */
static long most_items;   /* (V8a) */
static long n_alloc, n_kernel;
static void read_env(void) {
  if (ready) return;
  ready = 1;
  const char *e = getenv("PA68_FAKE_DRIVER"); char w[64];
  while (e && *e) {
    size_t n = strcspn(e, ","); if (n >= sizeof w) n = sizeof w - 1;
    memcpy(w, e, n); w[n] = 0; e += n; if (*e == ',') e++;
    char *c = strchr(w, ':'); long k = 0; if (c) { *c = 0; k = atol(c + 1); }
    if (!strcmp(w, "no_device")) no_device = 1; else if (!strcmp(w, "no_fp64")) no_fp64 = 1; else if (!strcmp(w, "build_fail")) build_fail = 1;
    else if (!strcmp(w, "arith")) arith = 1; else if (!strcmp(w, "wrong_int")) wrong_int = 1; else if (!strcmp(w, "lazy")) lazy = 1;
    else if (!strcmp(w, "alloc")) at_alloc = k; else if (!strcmp(w, "first_kernel")) at_first_kernel = k;
    else if (!strcmp(w, "broken")) at_broken = k; else if (!strcmp(w, "late")) at_late = k;
    else if (!strcmp(w, "body_build_fail")) body_build_fail = 1; else if (!strcmp(w, "slow_build")) slow_build_ms = k;
    else if (!strcmp(w, "body_build_nomem")) body_build_nomem = 1; else if (!strcmp(w, "grid")) most_items = k;
  }
}
static int hit(long at, long count) { return at == 0 || (at > 0 && at == count); }

/* ---- objects ---- */
static int platform_obj, device_obj;   /* their addresses are the handles */
typedef struct { int refs; } context;
typedef struct { int refs; int stuck; double kernel_until; } queue;   /* stuck: a kernel that never ends stands in it; kernel_until (lazy): its last kernel is seen ended from then on */
typedef struct { int refs; size_t bytes; unsigned char *p; int pinned; } mem;   /* pinned: CL_MEM_ALLOC_HOST_PTR */
typedef struct { int refs; int contract, approx_div; char *text; size_t len; pa_oclc_runner run; char why[240]; } program;   /* (V7c) text: a body's */
typedef struct { int refs; int which; program *prog; unsigned char args[12][16]; int sizes[12]; size_t global; } kernel;
typedef struct { int refs; cl_int status; double born; } event;
static const char *const names[] = { "pa_real_op", "pa_int_op", "pa_widen", "pa_entier", "pa_tree_real", "pa_tree_int", "pa_v32", "pa_rounds", "pa_vecbody" };
enum { CL_SUCCESS = 0, CL_DEVICE_NOT_FOUND = -1, CL_MEM_OBJECT_ALLOCATION_FAILURE = -4, CL_BUILD_PROGRAM_FAILURE = -11,
       CL_INVALID_VALUE = -30, CL_INVALID_KERNEL_NAME = -46, CL_INVALID_ARG_INDEX = -49, CL_PLATFORM_NOT_FOUND_KHR = -1001 };
static double fnow(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
static event *new_event(cl_int status) { event *e = calloc(1, sizeof *e); e->refs = 1; e->status = status; e->born = fnow(); return e; }
/* ---- the registry of buffers (strict memory) ---- */
static void **live; static size_t nlive, caplive;
static void reg(void *m) { if (nlive == caplive) { caplive = caplive ? 2 * caplive : 256; live = realloc(live, caplive * sizeof *live); if (!live) abort(); } live[nlive++] = m; }
static void unreg(void *m) { for (size_t i = 0; i < nlive; i++) if (live[i] == m) { live[i] = live[--nlive]; return; } }
static int is_live(const void *m) { for (size_t i = 0; i < nlive; i++) if (live[i] == m) return 1; return 0; }
static int stuck_any;   /* a kernel that never ends stands in some queue */
static double busy_until;   /* (lazy) the last command queued without blocking is seen ended from then on */
static void queued(void) { if (lazy) { double t = fnow() + 0.002; if (t > busy_until) busy_until = t; } }   /* (LOCK held) */
static int pinned_host(const void *h, size_t n) {   /* h lies in a buffer of CL_MEM_ALLOC_HOST_PTR (mapped: its memory is the host's) */
  for (size_t i = 0; i < nlive; i++) { mem *m = live[i]; if (m->pinned && (const unsigned char *)h >= m->p && (const unsigned char *)h + n <= m->p + m->bytes) return 1; }
  return 0;
}
static void violation(const char *what, int arg, const void *p) {
  char b[300]; snprintf(b, sizeof b, "STRICT: %s arg %d: %p is no live buffer of the driver (pid %d)\n", what, arg, p, (int)getpid());
  if (write(2, b, strlen(b)) < 0) {}
  const char *lg = getenv("STRICT_LOG");   /* (a harness may collect the violations of every run in one file) */
  if (lg) { FILE *f = fopen(lg, "a"); if (f) { fputs(b, f); fclose(f); } }
  abort();
}
static void give_event(void **out, cl_int status) { if (out) *out = new_event(status); }
static void strict(const char *what);
/* (lazy) a transfer of the program's (pageable) memory on a queue whose kernel is not seen ended: NVIDIA's OpenCL does it
   within the call behind that kernel (a wait behind another offer's kernel: the review of X176a, F1) */
static void behind_kernel(const char *call) {
  char b[200]; snprintf(b, sizeof b, "%s of the program's memory on a queue whose kernel has not been seen ended: NVIDIA's waits for it within the call", call);
  strict(b);
}
static void strict(const char *what) {   /* (a rule of the real driver's timing broken: as violation) */
  char b[300]; snprintf(b, sizeof b, "STRICT: %s (pid %d)\n", what, (int)getpid());
  if (write(2, b, strlen(b)) < 0) {}
  const char *lg = getenv("STRICT_LOG");
  if (lg) { FILE *f = fopen(lg, "a"); if (f) { fputs(b, f); fclose(f); } }
  abort();
}

/* ---- platforms and devices ---- */
cl_int clGetPlatformIDs(cl_uint n, void **ps, cl_uint *np) {
  LOCK; read_env(); UNLOCK;
  if (no_device) { if (np) *np = 0; return CL_PLATFORM_NOT_FOUND_KHR; }
  if (np) *np = 1;
  if (ps && n > 0) ps[0] = &platform_obj;
  return CL_SUCCESS;
}
static cl_int put(const void *v, size_t len, size_t cap, void *out, size_t *got) {
  if (got) *got = len;
  if (out) { if (cap < len) return CL_INVALID_VALUE; memcpy(out, v, len); }
  return CL_SUCCESS;
}
cl_int clGetPlatformInfo(void *p, cl_uint what, size_t cap, void *out, size_t *got) {
  (void)p; const char *s = what == 0x0902 ? "Fake OpenCL" : what == 0x0903 ? "PA/68 tests" : "OpenCL 1.2 fake";
  return put(s, strlen(s) + 1, cap, out, got);
}
cl_int clGetDeviceIDs(void *p, cl_ulong type, cl_uint n, void **ds, cl_uint *nd) {
  (void)p; (void)type;
  if (nd) *nd = 1;
  if (ds && n > 0) ds[0] = &device_obj;
  return CL_SUCCESS;
}
cl_int clGetDeviceInfo(void *d, cl_uint what, size_t cap, void *out, size_t *got) {
  (void)d; read_env();
  cl_ulong u = 0; cl_uint w = 0; const char *s = NULL; unsigned char uuid[16];
  switch (what) {
    case 0x102B: s = "a fake OpenCL device"; break;
    case 0x102C: s = "PA/68 tests"; break;
    case 0x102D: s = "fake 1"; break;
    case 0x102F: s = "OpenCL 1.2 fake"; break;
    case 0x103D: s = "OpenCL C 1.2 "; break;
    case 0x1030: s = no_fp64 ? "cl_khr_device_uuid" : "cl_khr_fp64 cl_khr_device_uuid"; break;
    case 0x1000: u = 4; return put(&u, 8, cap, out, got);                       /* a GPU */
    case 0x1002: w = 4; return put(&w, 4, cap, out, got);
    case 0x1004: u = 1024; return put(&u, 8, cap, out, got);
    case 0x1010: u = (cl_ulong)256 << 20; return put(&u, 8, cap, out, got);      /* the largest allocation: 256 MiB */
    case 0x1019: w = 4096; return put(&w, 4, cap, out, got);
    case 0x101B: u = 1 | 2 | 4 | 128; return put(&u, 8, cap, out, got);
    case 0x101F: u = (cl_ulong)8 << 30; return put(&u, 8, cap, out, got);          /* 8 GiB (taken where they are used) */
    case 0x1032: u = no_fp64 ? 0 : 0x3f; return put(&u, 8, cap, out, got);
    case 0x1035: w = 0; return put(&w, 4, cap, out, got);
    case 0x106A: for (int i = 0; i < 16; i++) uuid[i] = (unsigned char)(0xfa + i); return put(uuid, 16, cap, out, got);
    default: return CL_INVALID_VALUE;
  }
  return put(s, strlen(s) + 1, cap, out, got);
}

/* ---- contexts, queues, programs, kernels ---- */
void *clCreateContext(const intptr_t *props, cl_uint n, void *const *ds, void *notify, void *data, cl_int *err) {
  (void)props; (void)n; (void)ds; (void)notify; (void)data;
  context *c = calloc(1, sizeof *c); c->refs = 1; if (err) *err = CL_SUCCESS; return c;
}
void *clCreateCommandQueue(void *c, void *d, cl_ulong props, cl_int *err) {
  (void)c; (void)d; (void)props; queue *q = calloc(1, sizeof *q); q->refs = 1; if (err) *err = CL_SUCCESS; return q;
}
void *clCreateProgramWithSource(void *c, cl_uint n, const char **texts, const size_t *lens, cl_int *err) {
  (void)c; program *p = calloc(1, sizeof *p); p->refs = 1;
  p->contract = 1;
  for (cl_uint i = 0; i < n; i++) {
    size_t len = lens && lens[i] ? lens[i] : strlen(texts[i]);
    char *t = strndup(texts[i], len);
    if (strstr(t, "#pragma OPENCL FP_CONTRACT OFF")) p->contract = 0;
    if (strstr(t, "pa_vecbody")) { p->text = t; p->len = len; t = NULL; }   /* (V7c) a body's text: compiled at the build */
    free(t);
  }
  if (err) *err = CL_SUCCESS;
  return p;
}
cl_int clBuildProgram(void *pr, cl_uint n, void *const *ds, const char *opts, void *notify, void *data) {
  (void)n; (void)ds; (void)notify; (void)data; read_env();
  program *p = pr;
  p->approx_div = !(opts && strstr(opts, "-cl-fp32-correctly-rounded-divide-sqrt"));
  if (build_fail) return CL_BUILD_PROGRAM_FAILURE;
  if (p->text) {   /* (V7c) a body's text: compiled as C (rt/c/pa68vec_oclc.h), every element access and every read of the record held to the launch's buffers; as NVIDIA's
                      OpenCL was measured, a text without the pragma has its products and sums fused, and one built without the option
                      divides binary32 by a reciprocal; slow_build:MS makes the build take so long more */
    LOCK; int behind = stuck_any; UNLOCK; if (behind) for (;;) pause();   /* (V7d) */
    if (slow_build_ms > 0) { struct timespec ts = { slow_build_ms / 1000, (slow_build_ms % 1000) * 1000000L }; nanosleep(&ts, NULL); }
    if (body_build_fail) { snprintf(p->why, sizeof p->why, "the fake driver refuses a body's text (PA68_FAKE_DRIVER=body_build_fail)"); return CL_BUILD_PROGRAM_FAILURE; }
    if (body_build_nomem) { snprintf(p->why, sizeof p->why, "the fake driver has no memory for a body's build (PA68_FAKE_DRIVER=body_build_nomem)"); return -6; }
    char dir[400]; const char *tmp = getenv("TMPDIR");   /* (a directory of its own a build, removed behind it: builds may run side by side) */
    snprintf(dir, sizeof dir, "%s/pa68fakeocl.XXXXXX", tmp && *tmp ? tmp : "/tmp"); if (!mkdtemp(dir)) dir[0] = 0;
    const char *flags[6]; int nf = 0;
    flags[nf++] = "-DPA_OCLC_CHECK";
    if (p->contract) { flags[nf++] = "-ffp-contract=fast"; flags[nf++] = "-mfma"; }
    if (p->approx_div) flags[nf++] = "-freciprocal-math";
    flags[nf] = NULL;
    p->run = dir[0] ? pa_oclc_build(dir, pa_oclc_key(p->text, p->len) ^ (unsigned long)(uintptr_t)p, p->text, p->len, flags, 120.0, p->why, sizeof p->why) : NULL;
    if (!dir[0]) snprintf(p->why, sizeof p->why, "no directory to compile in");
    if (dir[0]) rmdir(dir);   /* (empty again: the builder removes its files) */
    return p->run ? CL_SUCCESS : CL_BUILD_PROGRAM_FAILURE;
  }
  return CL_SUCCESS;
}
cl_int clGetProgramBuildInfo(void *p, void *d, cl_uint what, size_t cap, void *out, size_t *got) {
  (void)d; (void)what; const char *s = p && ((program *)p)->why[0] ? ((program *)p)->why : "the fake driver refuses to build (PA68_FAKE_DRIVER=build_fail)";
  return put(s, strlen(s) + 1, cap, out, got);
}
void *clCreateKernel(void *pr, const char *name, cl_int *err) {
  for (int k = 0; k < (int)(sizeof names / sizeof names[0]); k++)
    if (!strcmp(names[k], name)) { kernel *x = calloc(1, sizeof *x); x->refs = 1; x->which = k; x->prog = pr; if (err) *err = CL_SUCCESS; return x; }
  if (err) *err = CL_INVALID_KERNEL_NAME;
  return NULL;
}
cl_int clSetKernelArg(void *k, cl_uint i, size_t n, const void *v) {
  kernel *x = k;
  if (i >= 12 || (v && n > 16)) return CL_INVALID_ARG_INDEX;   /* (a local argument has a size and no value) */
  LOCK; x->sizes[i] = (int)n; memset(x->args[i], 0, 16); if (v) memcpy(x->args[i], v, n); UNLOCK;
  return CL_SUCCESS;
}

/* ---- memory ---- */
void *clCreateBuffer(void *c, cl_ulong flags, size_t bytes, void *host, cl_int *err) {
  (void)c;
  if ((flags & 8) || host) violation("clCreateBuffer over the host's memory", 0, host);   /* (CL_MEM_USE_HOST_PTR: a device on the host's pages) */
  LOCK; read_env(); long k = ++n_alloc; UNLOCK;
  if (hit(at_alloc, k) || bytes > ((size_t)256 << 20)) { if (err) *err = CL_MEM_OBJECT_ALLOCATION_FAILURE; return NULL; }
  mem *m = calloc(1, sizeof *m); m->refs = 1; m->bytes = bytes; m->p = calloc(1, bytes ? bytes : 1); m->pinned = (flags & 16) != 0;
  if (!m->p) { free(m); if (err) *err = CL_MEM_OBJECT_ALLOCATION_FAILURE; return NULL; }
  if (err) *err = CL_SUCCESS;
  LOCK; reg(m); UNLOCK;
  return m;
}
cl_int clReleaseMemObject(void *x) {
  mem *m = x; LOCK; if (!is_live(m)) violation("clReleaseMemObject", 0, m);
  if (m->refs == 1 && (stuck_any || fnow() < busy_until))   /* (the 4090's last release waits for every kernel the context runs) */
    strict("clReleaseMemObject of a buffer while a command of the context has not been seen ended: NVIDIA's release waits for it");
  int gone = --m->refs == 0; if (gone) unreg(m); UNLOCK;
  if (gone) { free(m->p); free(m); }   /* (every command of this double is done at its enqueue: nothing uses a buffer later) */
  return CL_SUCCESS;
}
cl_int clEnqueueWriteBuffer(void *qu, void *b, cl_uint blocking, size_t off, size_t n, const void *src, cl_uint nw, void *const *wl, void **ev) {
  (void)blocking; (void)nw; (void)wl; queue *q = qu; mem *m = b;
  LOCK; if (!is_live(m)) violation("clEnqueueWriteBuffer", 1, m);
  if (q->stuck) { UNLOCK; for (;;) pause(); }   /* (pageable: within the call, behind the queue: a kernel that never ends holds it) */
  if (off + n > m->bytes) violation("clEnqueueWriteBuffer beyond its buffer", 3, m);
  if (lazy && fnow() < q->kernel_until) behind_kernel("clEnqueueWriteBuffer");
  memcpy(m->p + off, src, n); if (!blocking) queued(); UNLOCK;
  give_event(ev, 0); return CL_SUCCESS;
}
cl_int clEnqueueReadBuffer(void *qu, void *b, cl_uint blocking, size_t off, size_t n, void *dst, cl_uint nw, void *const *wl, void **ev) {
  (void)nw; (void)wl; (void)blocking; queue *q = qu; mem *m = b;
  LOCK; if (!is_live(m)) violation("clEnqueueReadBuffer", 1, m);
  if (q->stuck && !pinned_host(dst, n)) { UNLOCK; for (;;) pause(); }   /* (pageable: within the call, behind the queue, blocking or not) */
  if (q->stuck) { UNLOCK; if (blocking) for (;;) pause(); give_event(ev, 3); return CL_SUCCESS; }   /* (pinned: queued behind the kernel that never ends) */
  if (off + n > m->bytes) violation("clEnqueueReadBuffer beyond its buffer", 3, m);
  if (lazy && fnow() < q->kernel_until && !pinned_host(dst, n)) behind_kernel("clEnqueueReadBuffer");
  memcpy(dst, m->p + off, n); if (!blocking) queued(); UNLOCK;
  give_event(ev, 0); return CL_SUCCESS;
}
cl_int clEnqueueFillBuffer(void *qu, void *b, const void *pat, size_t plen, size_t off, size_t n, cl_uint nw, void *const *wl, void **ev) {
  (void)nw; (void)wl; queue *q = qu; mem *m = b;
  LOCK; if (!is_live(m)) violation("clEnqueueFillBuffer", 1, m);
  if (!q->stuck) for (size_t i = 0; i < n; i += plen) memcpy(m->p + off + i, pat, plen); cl_int st = q->stuck ? 3 : 0; queued(); UNLOCK;
  give_event(ev, st); return CL_SUCCESS;
}
cl_int clEnqueueMarkerWithWaitList(void *qu, cl_uint nw, void *const *wl, void **ev) {
  (void)nw; (void)wl; queue *q = qu; LOCK; cl_int st = q->stuck ? 3 : 0; queued(); UNLOCK; give_event(ev, st); return CL_SUCCESS;
}

/* ---- the kernels, as the host computes them ---- */
static double tree_r(const double *x, int64_t n) { if (n == 1) return x[0]; int64_t l = (n + 1) / 2; return tree_r(x, l) + tree_r(x + l, n - l); }
static int64_t tree_i(const int64_t *x, int64_t n, int *ov) {
  if (n == 1) return x[0];
  int64_t l = (n + 1) / 2, a = tree_i(x, l, ov), b = tree_i(x + l, n - l, ov), z;
  if (__builtin_add_overflow(a, b, &z)) *ov = 1;
  return z;
}
#define ARG(T, i) (*(T *)x->args[i])
#define MEMP(T, i) ((T *)(ARG(mem *, i) ? ARG(mem *, i)->p : NULL))
static int real_bad(double z, int checks) { return isnan(z) || ((checks & 4) && isinf(z)); }
static void execute(kernel *x) {
  switch (x->which) {
    case 8: {   /* (V7c) pa_vecbody: the body's text, every work-item of the grid one after the other */
      mem *rec = ARG(mem *, 0), *rows = ARG(mem *, 1), *res = ARG(mem *, 2); int32_t *flag = MEMP(int32_t, 3);
      mem *marks = ARG(mem *, 4); int64_t first = ARG(int64_t, 5), last = ARG(int64_t, 6), c0 = ARG(int64_t, 7), by = ARG(int64_t, 8);
      uint32_t *head = (uint32_t *)marks->p;   /* (V8a: rt/c/pa68vec.h) */
      if (marks->bytes < 16 || head[0] != 0 || head[1] != 0xffffffffu || head[2] < 1 || 16 + 8 * (size_t)head[2] > marks->bytes)
        violation("a body's launch whose marks hold those of another (their head is not a launch's beginning),", 4, marks);
      if (x->prog && x->prog->run)
        x->prog->run(rec->p, rows ? rows->p : NULL, res->p, flag, head, (long)first, (long)last, (long)c0, (long)by, (unsigned long)x->global,
                     (unsigned long)(rows ? rows->bytes : 0), (unsigned long)res->bytes, (unsigned long)rec->bytes, (unsigned long)marks->bytes);
      break;
    }
    case 0: {   /* pa_real_op */
      int op = ARG(int, 0), checks = ARG(int, 7); double *a = MEMP(double, 1), *b = MEMP(double, 2), *r = MEMP(double, 4), s = ARG(double, 3);
      int64_t from = ARG(int64_t, 5), to = ARG(int64_t, 6); int32_t *flag = MEMP(int32_t, 8);
      for (int64_t i = from; i < to; i++) {
        double v = a[i], z;
        switch (op) {
          case 1: z = v + b[i]; break; case 2: z = v - b[i]; break; case 3: z = v * b[i]; break;
          case 4: z = v / b[i]; if (arith && (i & 7) == 3 && isfinite(z) && z != 0) z = nextafter(z, INFINITY); break;
          case 5: z = v + s; break; case 6: z = v - s; break; case 7: z = s - v; break; case 8: z = v * s; break; case 9: z = v / s; break;
          case 11: z = -v; break; case 12: z = fabs(v); break; default: z = v; *flag = 1;
        }
        if (real_bad(z, checks)) *flag = 1;
        r[i] = z;
      }
      break;
    }
    case 1: {   /* pa_int_op */
      int op = ARG(int, 0), checks = ARG(int, 7); int64_t *a = MEMP(int64_t, 1), *b = MEMP(int64_t, 2), *r = MEMP(int64_t, 4), s = ARG(int64_t, 3);
      int64_t from = ARG(int64_t, 5), to = ARG(int64_t, 6); int32_t *flag = MEMP(int32_t, 8);
      for (int64_t i = from; i < to; i++) {
        int64_t v = a[i], y = op >= 1 && op <= 3 ? b[i] : s, z = 0; int ov = 0;
        switch (op) {
          case 1: case 5: ov = __builtin_add_overflow(v, y, &z); break;
          case 2: case 6: ov = __builtin_sub_overflow(v, y, &z); break;
          case 7: ov = __builtin_sub_overflow(y, v, &z); break;
          case 3: case 8: ov = __builtin_mul_overflow(v, y, &z); break;
          case 11: ov = __builtin_sub_overflow((int64_t)0, v, &z); break;
          case 12: ov = v == INT64_MIN; z = v < 0 ? (int64_t)(0 - (uint64_t)v) : v; break;
          default: *flag = 1;
        }
        if (ov && (checks & 2)) *flag = 1;
        r[i] = z;
      }
      break;
    }
    case 2: {   /* pa_widen */
      int64_t *a = MEMP(int64_t, 0); double *r = MEMP(double, 1); int64_t from = ARG(int64_t, 2), to = ARG(int64_t, 3);
      for (int64_t i = from; i < to; i++) r[i] = (double)a[i];
      break;
    }
    case 3: {   /* pa_entier */
      int op = ARG(int, 0); double *a = MEMP(double, 1); int64_t *r = MEMP(int64_t, 2), from = ARG(int64_t, 3), to = ARG(int64_t, 4); int32_t *flag = MEMP(int32_t, 5);
      for (int64_t i = from; i < to; i++) {
        double v = a[i], f;
        if (op == 1) f = floor(v); else { double t = trunc(v); f = t + (fabs(v - t) >= 0.5 ? copysign(1.0, v) : 0.0); }
        if (!(f >= -0x1p63 && f < 0x1p63)) { *flag = 1; r[i] = 0; } else r[i] = (int64_t)f;
      }
      break;
    }
    case 4: case 5: {   /* pa_tree_real, pa_tree_int: the nodes of depth L, each by the library's tree */
      int integral = x->which == 5;
      int64_t off = ARG(int64_t, 1), n = ARG(int64_t, 2); int L = ARG(int, 3), final = ARG(int, 5), checks = ARG(int, 6);
      int32_t *flag = MEMP(int32_t, 7); unsigned char *xs = ARG(mem *, 0)->p, *roots = ARG(mem *, 4)->p;
      for (int64_t g = 0; g < ((int64_t)1 << L); g++) {
        int64_t lo = off, m = n;
        for (int b = L - 1; b >= 0; b--) { int64_t left = (m + 1) / 2; if ((g >> b) & 1) { lo += left; m -= left; } else m = left; }
        if (integral) {
          int ov = 0; int64_t v = tree_i((int64_t *)xs + lo, m, &ov);
          if (wrong_int && final) v += 1;
          ((int64_t *)roots)[g] = v; if (ov && (checks & 2)) *flag = 1;
        } else {
          double v = tree_r((double *)xs + lo, m); ((double *)roots)[g] = v;
          if (final && real_bad(v, checks)) *flag = 1;
        }
      }
      break;
    }
    case 6: {   /* pa_v32: binary32, as NVIDIA's OpenCL does it without the option and the pragma (P4b) */
      int op = ARG(int, 0); float *a = MEMP(float, 1), *b = MEMP(float, 2), *r = MEMP(float, 3); int64_t n = ARG(int64_t, 4);
      for (int64_t i = 0; i < n; i++) {
        if (op == 1) r[i] = x->prog->approx_div ? a[i] * (1.0f / b[i]) : a[i] / b[i];
        else if (op == 2) r[i] = a[i] * b[i];
        else if (x->prog->contract) r[i] = fmaf(a[i], b[i], b[n - 1 - i]);
        else { volatile float p = a[i] * b[i]; r[i] = p + b[n - 1 - i]; }
      }
      break;
    }
    case 7: {   /* pa_rounds: the rates of the double are what they are */
      double *r = MEMP(double, 1); int64_t n = ARG(int64_t, 2);
      for (int64_t i = 0; i < n; i++) r[i] = (double)i;
      break;
    }
  }
}
/* the buffer arguments of each kernel (by its number in names[]); a NULL buffer only where the kernel takes none */
static void check_buffers(kernel *x) {
  static const signed char bufs[9][5] = { { 1, 2, 4, 8, -1 }, { 1, 2, 4, 8, -1 }, { 0, 1, -1 }, { 1, 2, 5, -1 }, { 0, 4, 7, -1 }, { 0, 4, 7, -1 }, { 1, 2, 3, -1 }, { 1, -1 },
                                          { 0, 1, 2, 3, 4 } };
  for (int j = 0; j < 5 && bufs[x->which][j] >= 0; j++) {
    int i = bufs[x->which][j]; void *m = *(void **)x->args[i];
    if (m == NULL && (x->which == 0 || x->which == 1) && i == 2) continue;   /* (b of a map that has none) */
    if (m == NULL && x->which == 8 && i == 1) continue;   /* (V7c: a body that captures no row has no rows) */
    if (!is_live(m)) violation(names[x->which], i, m);
  }
}
cl_int clEnqueueNDRangeKernel(void *qu, void *k, cl_uint dims, const size_t *off, const size_t *g, const size_t *l, cl_uint nw, void *const *wl, void **ev) {
  (void)dims; (void)off; (void)g; (void)l; (void)nw; (void)wl; queue *q = qu;
  LOCK; read_env(); check_buffers(k); ((kernel *)k)->global = g ? g[0] : 1;
  if (((kernel *)k)->which == 8 && most_items > 0 && ((kernel *)k)->global > (size_t)most_items) ((kernel *)k)->global = (size_t)most_items;   /* (V8a) */
  long c = ++n_kernel;
  if (hit(at_first_kernel, c)) { UNLOCK; return CL_MEM_OBJECT_ALLOCATION_FAILURE; }
  cl_int st = 0;
  if (q->stuck || hit(at_late, c)) { q->stuck = 1; stuck_any = 1; st = 3; }   /* (queued, for ever) */
  else if (hit(at_broken, c)) st = -9999;
  else execute(k);
  queued(); if (lazy) q->kernel_until = fnow() + 0.002;
  UNLOCK;
  give_event(ev, st);
  return CL_SUCCESS;
}

/* ---- events and the rest ---- */
cl_int clGetEventInfo(void *ev, cl_uint what, size_t cap, void *out, size_t *got) {
  (void)what; event *e = ev; LOCK; cl_int s = e->status; if (lazy && s == 0 && fnow() - e->born < 0.002) s = 2; UNLOCK;   /* (CL_SUBMITTED) */
  return put(&s, sizeof s, cap, out, got);
}
cl_int clFlush(void *q) { (void)q; return CL_SUCCESS; }
cl_int clRetainEvent(void *ev) { event *e = ev; LOCK; e->refs++; UNLOCK; return CL_SUCCESS; }
void *clEnqueueMapBuffer(void *qu, void *b, cl_uint blocking, cl_ulong flags, size_t off, size_t n, cl_uint nw, void *const *wl, void **ev, cl_int *err) {
  (void)qu; (void)blocking; (void)flags; (void)nw; (void)wl; mem *m = b;
  LOCK; if (!is_live(m)) violation("clEnqueueMapBuffer", 1, m); UNLOCK;
  if (off + n > m->bytes) { if (err) *err = CL_INVALID_VALUE; return NULL; }
  give_event(ev, 0); if (err) *err = CL_SUCCESS; return m->p + off;
}
cl_int clReleaseEvent(void *ev) { event *e = ev; if (!e) return CL_SUCCESS; LOCK; int gone = --e->refs == 0; UNLOCK; if (gone) free(e); return CL_SUCCESS; }
cl_int clReleaseKernel(void *k) { free(k); return CL_SUCCESS; }
cl_int clReleaseProgram(void *p) { free(p); return CL_SUCCESS; }
cl_int clReleaseCommandQueue(void *qu) {   /* (a queue with a kernel that never ends: its release never ends either, as a driver's may not) */
  queue *q = qu; LOCK; int stuck = q->stuck; UNLOCK;
  if (stuck) for (;;) pause();
  free(q); return CL_SUCCESS;
}
cl_int clReleaseContext(void *c) { free(c); return CL_SUCCESS; }
