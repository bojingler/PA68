/* pa68vec_cuda.c - the CUDA backend of the layer of devices (V6; plan/x176_design.md 2, 6; the interface is pa68vec.h's,
   the model the simulated device, pa68vec_sim.c).

   Loading: `libcuda.so.1` (the driver's own library, part of NVIDIA's driver; nothing of the CUDA Toolkit is used) through
   the system layer's pa68_sys_load_library, only where the list names `cuda`; the entries it calls are declared here,
   from the driver API's documented interface.  Attaching: every device with its asked record (name, UUID, PCI address,
   `sm`, the managed memory it announces, the memory free when it is attached, limits), its primary context, a stream
   of its own (in order: what the layer queues runs in that order), the module of PTX (pa68vec_kernels.c, pa_vec_ptx_text)
   loaded by the driver, and a pool of flag words in pinned host memory.  No kernel runs at attach: the kernels run first
   in pa68devices, in a child of the program with a time limit (pa68vecverify.c, and the managed memory's verification
   below).  `pageable_memory_access` (HMM) is read and never used (Q5; P2 deadlocked the driver's fault handler).

   Memory: M2, managed memory, where pa68devices verifies it (a managed row the host writes and a kernel reads and writes,
   the host writing another while a kernel runs, fresh managed memory zero on both sides, write(2) and read(2) on managed
   pages that lie on the device): the collector's domain for the device takes its arenas from cuMemAllocManaged (each at
   a multiple of 256 KiB, as cuMemAllocManaged gives them; asserted), and VEC storage lies there by D89's default.  The
   driver moves its pages under host faults and system calls itself: nothing is protected, nothing is counted away
   (pa_vec_away), no `home`.  `fill` is the host's memset, for a generator's block (a freed block's pages lie where their last user left them,
   which for such a block is the host: measured, 1.6 ms a 32 MiB on the host, 7.2 where they lie on the device and
   come home by faults; the device's own memset 4.4 there and 0.026 where they lie on it).  (V9e) A result's block is not
   cleared at all: it would come home for that and go back.  `discard` does nothing at a
   free: a discarded page is faulted in again at its next first touch on either side, 2.6 times slower on the host and
   hundreds of times on the device (measured), and a freed granule is handed out again first; a scheduler that evicts
   may want it (V11).  `resident` answers 0: where the pages lie is the scheduler's belief to keep.  (X176e) The entries
   `where` and `advise` are not given: the driver tells no residency, and an answer read from the host's page table is
   wrong under read-mostly advice (the device keeps copies through a move home, a granule is split between the sides) and
   while moves are queued, and costs more than it gains on the shapes measured (doc/vec/backends.md, "The CUDA
   backend").  M0 (buffers of the device's own with copies) for `cuda:copies` and for a program compiled through C.

   A launch: an event before (its beginning), the kernels, an event behind (its end), queued on the device's stream; the
   flag word is a slot of pinned memory the kernels write; the launch's own state hangs at l->be.  The wait polls the end's
   event as the OpenCL backend's does (spinning 300 microseconds, then sleeps doubling from 20 microseconds to a
   millisecond, never beyond the limit), then reads the flag and copies a result of memory of its own home (a copy into
   pageable memory waits for everything queued before it on the stream: queued at the launch, it would hold the launch's
   call as long as a kernel that never ends).  What the driver says: success is OK; CUDA_ERROR_OUT_OF_MEMORY is REFUSED;
   what the hardware or the driver did is LOST (the device's memory may be gone: D89); any other error is BROKEN, a context
   that a kernel ended included (e_class).  A device that was late or broke
   releases nothing at the end (its context may never end).

   Every entry runs between cuCtxPushCurrent and cuCtxPopCurrent, so that a program's own use of CUDA through NEST C on the
   same thread finds its current context as it left it.

   Nothing waits for the device where the layer must not wait (the review of X176b, findings 2, 3, 6; measured on the 4090:
   cuMemFree of device or managed memory waits for every kernel that runs, 6.99 s behind a kernel of 7 s; a copy into the
   device from pageable memory on the stream waits for the kernels queued there, 6.9 s, and on another stream does not,
   5 ms for 64 MiB): memory of its own, the tree's scratch, managed arenas the collector gives back and flag slots behind
   queued kernels are given back only when the device's stream has been seen idle, at the next launch or allocation, under
   the queue's lock (so that nothing is queued between the look and the free); the copies to the device go on a stream of
   their own, which the launch's stream waits for by an event; the copy home is on the legacy stream, behind the launch's
   end, and does not wait for other kernels (measured).  A detach releases the context and what was made for it only
   where the device never ran nor mapped anything: at the program's end what the process holds goes with it (spec 8.9).
   The driver's entries are taken where they are (the _v2 forms of CUDA 11.4 and 12.2 have older forms, taken where the
   newer are missing); a driver without an entry this release calls is no device, with the reason.

   (V7d) The bodies of DPAR FOR loops (skeleton PA_VEC_BODY): the PTX text the compiler wrote for the body (NVPTX, in the
   executable) is loaded as a module of its own at its first launch on the device (cu_body_prepare), its kernel pa_vecbody
   launched over the iterations with the record in a buffer of the device's, the rows and the result where the layer says. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include "pa68vec.h"
#include "pa68vec_pool.h"
#include "pa68vec_steps.h"

extern void *pa68_sys_load_library(const uint8_t *name, size_t len);
extern void *pa68_sys_library_symbol(void *handle, const uint8_t *name, size_t len);
extern const char pa_vec_ptx_text[];

/* ---- the entries of the driver API it calls, and the numbers of the interface ---- */
typedef int CUresult; typedef uint64_t CUdeviceptr; typedef int CUdevice;
typedef struct { int type, id; } CUmemLocation;
static CUresult (*cuInit)(unsigned), (*cuDriverGetVersion)(int *), (*cuDeviceGetCount)(int *), (*cuDeviceGet)(CUdevice *, int);
static CUresult (*cuDeviceGetName)(char *, int, CUdevice), (*cuDeviceTotalMem)(size_t *, CUdevice), (*cuDeviceGetUuid)(unsigned char *, CUdevice);
static CUresult (*cuDeviceGetAttribute)(int *, int, CUdevice), (*cuDeviceGetPCIBusId)(char *, int, CUdevice);
static CUresult (*cuDevicePrimaryCtxRetain)(void **, CUdevice), (*cuDevicePrimaryCtxRelease)(CUdevice);
static CUresult (*cuCtxPushCurrent)(void *), (*cuCtxPopCurrent)(void **), (*cuStreamWaitEvent)(void *, void *, unsigned);
static CUresult (*cuModuleLoadDataEx)(void **, const void *, unsigned, int *, void **), (*cuModuleGetFunction)(void **, void *, const char *), (*cuModuleUnload)(void *);
static CUresult (*cuLinkCreate)(unsigned, int *, void **, void **), (*cuLinkAddData)(void *, int, void *, size_t, const char *, unsigned, int *, void **);
static CUresult (*cuLinkComplete)(void *, void **, size_t *), (*cuLinkDestroy)(void *);
static CUresult (*cuLaunchKernel)(void *, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, void *, void **, void **);
static CUresult (*cuStreamCreate)(void **, unsigned), (*cuStreamQuery)(void *), (*cuStreamDestroy)(void *), (*cuStreamSynchronize)(void *);
static CUresult (*cuEventCreate)(void **, unsigned), (*cuEventRecord)(void *, void *), (*cuEventQuery)(void *), (*cuEventDestroy)(void *);
static CUresult (*cuMemAlloc)(CUdeviceptr *, size_t), (*cuMemFree)(CUdeviceptr), (*cuMemAllocManaged)(CUdeviceptr *, size_t, unsigned);
static CUresult (*cuMemAllocHost)(void **, size_t), (*cuMemFreeHost)(void *), (*cuMemGetInfo)(size_t *, size_t *);
static CUresult (*cuMemcpyHtoDAsync)(CUdeviceptr, const void *, size_t, void *), (*cuMemcpyDtoH)(void *, CUdeviceptr, size_t);
static CUresult (*cuMemPrefetchAsync)(CUdeviceptr, size_t, CUmemLocation, unsigned, void *);
static CUresult (*cuMemDiscardAndPrefetchBatchAsync)(CUdeviceptr *, size_t *, size_t, CUmemLocation *, size_t *, size_t, unsigned long long, void *);   /* (V9e) */
enum { CUDA_SUCCESS = 0, CUDA_ERROR_OUT_OF_MEMORY = 2, CUDA_ERROR_DEVICE_UNAVAILABLE = 46, CUDA_ERROR_ECC_UNCORRECTABLE = 214,
       CUDA_ERROR_NOT_READY = 600, CUDA_ERROR_NOT_SUPPORTED = 801,
       CUDA_ERROR_ILLEGAL_ADDRESS = 700, CUDA_ERROR_LAUNCH_TIMEOUT = 702, CUDA_ERROR_HARDWARE_STACK_ERROR = 714,
       CUDA_ERROR_ILLEGAL_INSTRUCTION = 715, CUDA_ERROR_MISALIGNED_ADDRESS = 716, CUDA_ERROR_INVALID_ADDRESS_SPACE = 717,
       CUDA_ERROR_INVALID_PC = 718, CUDA_ERROR_LAUNCH_FAILED = 719, CUDA_ERROR_TENSOR_MEMORY_LEAK = 721,
       CUDA_ERROR_NVLINK_UNCORRECTABLE = 220, CUDA_ERROR_CONTAINED = 226, CUDA_ERROR_CONTEXT_IS_DESTROYED = 709,
       CUDA_ERROR_ASSERT = 710, CUDA_ERROR_MPS_CLIENT_TERMINATED = 810, CUDA_ERROR_EXTERNAL_DEVICE = 911,
       CUDA_ERROR_INVALID_IMAGE = 200, CUDA_ERROR_NO_BINARY_FOR_GPU = 209, CUDA_ERROR_INVALID_PTX = 218, CUDA_ERROR_JIT_COMPILER_NOT_FOUND = 221,
       CUDA_ERROR_UNSUPPORTED_PTX_VERSION = 222, CUDA_ERROR_JIT_COMPILATION_DISABLED = 223, CUDA_ERROR_NOT_FOUND = 500,
       A_MAX_THREADS = 1, A_WARP = 10, A_MULTIPROCESSORS = 16, A_KERNEL_TIMEOUT = 17, A_INTEGRATED = 18, A_CC_MAJOR = 75, A_CC_MINOR = 76,
       A_MANAGED = 83, A_CONCURRENT_MANAGED = 89, A_PAGEABLE = 88, A_FROM_HOST = 101,
       CU_MEM_ATTACH_GLOBAL = 1, CU_STREAM_NON_BLOCKING = 1, CU_EVENT_DISABLE_TIMING = 2, LOC_DEVICE = 1, LOC_HOST = 2,
       CU_JIT_ERROR_LOG_BUFFER = 5, CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES = 6, CU_JIT_INPUT_PTX = 1 };   /* (held against cuda.h by tests/tools/cudah-check.py) */
#define WG 256           /* the threads of a block; the tree's nodes hold at most 2 WG elements */
#define NODE (2 * WG)
#define GRID_MAX 65536u
#define FLAGS 4096       /* flag words in pinned memory a device (a launch holds one until its wait has seen it end) */

static void *lib; static pthread_mutex_t lib_mu = PTHREAD_MUTEX_INITIALIZER; static int lib_state;
static char lib_why[200];   /* why there is no device: the library, an entry it lacks, cuInit's answer (the report) */
static void *sym(const char *n) { return pa68_sys_library_symbol(lib, (const uint8_t *)n, strlen(n)); }
/* the entries this release calls: each by its newest name this backend knows, else by the older name with the same
   parameters (cuDeviceGetUuid_v2 of CUDA 11.4, cuDevicePrimaryCtxRelease_v2 of 11.0); cuMemPrefetchAsync_v2 (12.2) is
   asked for only by the measurement of managed memory's moves, which a driver without it does not make */
static int load(void) {
  pthread_mutex_lock(&lib_mu);
  if (lib_state == 0) {
    lib = pa68_sys_load_library((const uint8_t *)"libcuda.so.1", 12);
    lib_state = -1;
    if (!lib) snprintf(lib_why, sizeof lib_why, "libcuda.so.1 does not load");
    else {
#define S(v, n) if (!(*(void **)&v = sym(n))) { snprintf(lib_why, sizeof lib_why, "the driver has no %s (CUDA 9.2 or later is needed)", n); goto missing; }
#define S2(v, n, older) if (!(*(void **)&v = sym(n)) && !(*(void **)&v = sym(older))) { snprintf(lib_why, sizeof lib_why, "the driver has neither %s nor %s (CUDA 9.2 or later is needed)", n, older); goto missing; }
      S(cuInit, "cuInit") S(cuDriverGetVersion, "cuDriverGetVersion") S(cuDeviceGetCount, "cuDeviceGetCount") S(cuDeviceGet, "cuDeviceGet")
      S(cuDeviceGetName, "cuDeviceGetName") S(cuDeviceTotalMem, "cuDeviceTotalMem_v2") S2(cuDeviceGetUuid, "cuDeviceGetUuid_v2", "cuDeviceGetUuid")
      S(cuDeviceGetAttribute, "cuDeviceGetAttribute") S(cuDeviceGetPCIBusId, "cuDeviceGetPCIBusId")
      S(cuDevicePrimaryCtxRetain, "cuDevicePrimaryCtxRetain") S2(cuDevicePrimaryCtxRelease, "cuDevicePrimaryCtxRelease_v2", "cuDevicePrimaryCtxRelease")
      S(cuCtxPushCurrent, "cuCtxPushCurrent_v2") S(cuCtxPopCurrent, "cuCtxPopCurrent_v2")
      S(cuModuleLoadDataEx, "cuModuleLoadDataEx") S(cuModuleGetFunction, "cuModuleGetFunction") S(cuModuleUnload, "cuModuleUnload")
      S(cuLinkCreate, "cuLinkCreate_v2") S(cuLinkAddData, "cuLinkAddData_v2") S(cuLinkComplete, "cuLinkComplete") S(cuLinkDestroy, "cuLinkDestroy")
      S(cuLaunchKernel, "cuLaunchKernel") S(cuStreamCreate, "cuStreamCreate") S(cuStreamQuery, "cuStreamQuery")
      S(cuStreamDestroy, "cuStreamDestroy_v2") S(cuStreamSynchronize, "cuStreamSynchronize") S(cuStreamWaitEvent, "cuStreamWaitEvent")
      S(cuEventCreate, "cuEventCreate") S(cuEventRecord, "cuEventRecord") S(cuEventQuery, "cuEventQuery") S(cuEventDestroy, "cuEventDestroy_v2")
      S(cuMemAlloc, "cuMemAlloc_v2") S(cuMemFree, "cuMemFree_v2") S(cuMemAllocManaged, "cuMemAllocManaged")
      S(cuMemAllocHost, "cuMemAllocHost_v2") S(cuMemFreeHost, "cuMemFreeHost") S(cuMemGetInfo, "cuMemGetInfo_v2")
      S(cuMemcpyHtoDAsync, "cuMemcpyHtoDAsync_v2") S(cuMemcpyDtoH, "cuMemcpyDtoH_v2")
#undef S
#undef S2
      *(void **)&cuMemPrefetchAsync = sym("cuMemPrefetchAsync_v2");   /* (optional) */
      *(void **)&cuMemDiscardAndPrefetchBatchAsync = sym("cuMemDiscardAndPrefetchBatchAsync");   /* (V9e: optional) */
      CUresult e = cuInit(0);
      lib_state = e == CUDA_SUCCESS ? 1 : -1;
      if (e != CUDA_SUCCESS) snprintf(lib_why, sizeof lib_why, "cuInit answers %d%s", e, e == 100 ? " (no device)" : "");
    }
  }
missing:
  pthread_mutex_unlock(&lib_mu);
  return lib_state == 1;
}
static const char *cu_why_none(void) { return lib_why[0] ? lib_why : NULL; }

/* ---- a device ---- */
enum { R_OPS = 13 };
typedef struct { void *p; size_t bytes; } cu_arena;
#define CU_ARENAS 256
typedef struct {
  pa_vec_device *rec;            /* (the first word: the layer moves records and says so here) */
  _Atomic int used;
  CUdevice dev; void *ctx, *stream, *xstream, *copied, *module;   /* xstream: the copies to the device; copied: the event of the last */
  int unrecorded;                  /* (V9a; qmu) copies stand behind that event: it was refused (copies_event) */
  void *real[R_OPS], *intk[R_OPS], *widen, *entier[3], *tree_real, *tree_int, *v32[8], *rounds[5];
  int32_t *flags; uint8_t flag_used[FLAGS]; pthread_mutex_t mu;
  pthread_mutex_t qmu;           /* held while something is queued and while idle memory is given back: nothing comes between */
  CUdeviceptr *later; int nlater, caplater; int *later_flags; int nlater_flags, caplater_flags;   /* given back when idle (under mu) */
  cu_arena arenas[CU_ARENAS]; int narenas;
  _Atomic int troubled, lost;    /* a launch was late or the device broke: nothing is released at its detach */
  _Atomic int ended;             /* a kernel ended the context */
  double loaded_ms;
  /* (V7d) the bodies' texts, a module an entry, made at its first launch: 0 none yet, 1 one is being made, 2 there, 3 its text not
     taken; image: what the driver's compiler made of the text, kept from a launch that found the device busy until it is loaded */
  pthread_mutex_t bmu; pthread_cond_t bcv;
  struct cu_body { const pa_vecbody *e; int state; double since; void *image, *module, *kernel; char why[160]; } *body; int nbody, capbody;   /* (grows by doubling; since: when its making began) */
  double body_ms; _Atomic long body_launches, body_nomem, body_busy;
  pa_pool pool;                  /* (V9a) memory of the device's own: the layer's buffers, the scratch of the sums, the marks of the bodies' launches */
  pa_steps steps;                /* how far the two streams have come */
  _Atomic long launches, flagged, copies, refused, broken, late_seen, maps, unmaps;
  int coherent;                        /* (V9a) the host maps this device's memory in place */
  _Atomic int renew_broke;             /* (V9e) a renewing was refused by the driver: what its pages hold is not known, and the next launch says so */
} cu_dev;
#define CU_DEVICES 16
static cu_dev devs[CU_DEVICES];
static cu_dev *dev_of(pa_vec_device *d) { return (cu_dev *)d->backend_device; }
static int step_over(void *dev, void *ev);
typedef struct { void *begin, *end; int slot, queued, unmarked, fresh, step[2]; CUdeviceptr scratch, marks; } cu_launch;   /* a launch's own state, at l->be (V8a: unmarked: it ended well, and wrote no mark) */

static double now_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
/* What an error means for the rows that lie in managed memory, by who did it.  The texts are NVIDIA's: CUDA Driver API Reference Manual 13.5, "Data types used by CUDA
   driver", enum CUresult (docs.nvidia.com/cuda/cuda-driver-api/group__CUDA__TYPES.html; the same stand in cuda.h).
     What a kernel did: "This leaves the process in an inconsistent state and any further CUDA work will return the same error."  The context is gone, at whatever call that
       is told, and the device is set aside.  Managed memory outlives the context: a card's was measured (a trap, 719: the host read and wrote every word), and NVIDIA
       promises nothing of it.  So the host goes on from the rows.  Where a driver is found that takes them along, BY_A_KERNEL is PA_VEC_LOST, and nothing else changes.
     What the hardware or the driver did: an uncorrectable error of the memory or of NVLink, an error contained (226) or of a device beside (911), both with the sentence
       above; the context destroyed; a device-side assert ("All existing device memory allocations from this context are invalid"); the client ended by MPS's server ("the
       process must be terminated and relaunched"); the device unavailable.  Nobody can trust what such a device held: a loss.
     Any other is a failure of the call, for NVIDIA says of none that the context or the process cannot go on: 999, "an unknown internal error", 201, a context that is no
       valid handle, 304, 806 and 807 among them.  4, "in the process of shutting down", is what a call behind the program's end is told */
#define BY_A_KERNEL PA_VEC_BROKEN
static int e_class(CUresult e) {
  switch (e) {
    case CUDA_ERROR_ILLEGAL_ADDRESS: case CUDA_ERROR_LAUNCH_TIMEOUT: case CUDA_ERROR_HARDWARE_STACK_ERROR:
    case CUDA_ERROR_ILLEGAL_INSTRUCTION: case CUDA_ERROR_MISALIGNED_ADDRESS: case CUDA_ERROR_INVALID_ADDRESS_SPACE:
    case CUDA_ERROR_INVALID_PC: case CUDA_ERROR_LAUNCH_FAILED: case CUDA_ERROR_TENSOR_MEMORY_LEAK:
      return BY_A_KERNEL;
    case CUDA_ERROR_DEVICE_UNAVAILABLE: case CUDA_ERROR_ECC_UNCORRECTABLE: case CUDA_ERROR_NVLINK_UNCORRECTABLE:
    case CUDA_ERROR_CONTAINED: case CUDA_ERROR_CONTEXT_IS_DESTROYED: case CUDA_ERROR_ASSERT:
    case CUDA_ERROR_MPS_CLIENT_TERMINATED: case CUDA_ERROR_EXTERNAL_DEVICE:
      return PA_VEC_LOST;
    default: return 0;
  }
}
static int answer(CUresult e) {   /* what the driver's error tells the layer */
  if (e == CUDA_SUCCESS) return PA_VEC_OK;
  if (e == CUDA_ERROR_OUT_OF_MEMORY || e == CUDA_ERROR_NOT_SUPPORTED) return PA_VEC_REFUSED;
  return e_class(e) == 0 ? PA_VEC_BROKEN : e_class(e);
}
/* ---- every answer of the driver is heard ----
   A driver tells of a lost device at the call that comes next, and that may be one whose caller wanted memory, an event or a release, and makes a NULL or a refusal
   of the answer.  The host would then compute from rows that lay with the device alone.  So from here on the names of the driver's calls are these: each hands its
   answer to `heard', which notes a loss, and a context that a kernel ended, whatever the caller makes of it, and names the device it is for, c.  The layer looks at what was noted where a computation
   ends (gone).  tests/tools/heard-check.py holds that no call is made otherwise */
static CUresult heard(cu_dev *c, CUresult e) {
  const int k = e_class(e); if (k == PA_VEC_LOST) atomic_store(&c->lost, 1); else if (k) atomic_store(&c->ended, 1);
  if (k) atomic_store(&c->troubled, 1);
  return e;
}
#define cuDeviceGet(...) heard(c, (cuDeviceGet)(__VA_ARGS__))
#define cuDeviceGetName(...) heard(c, (cuDeviceGetName)(__VA_ARGS__))
#define cuDeviceTotalMem(...) heard(c, (cuDeviceTotalMem)(__VA_ARGS__))
#define cuDeviceGetUuid(...) heard(c, (cuDeviceGetUuid)(__VA_ARGS__))
#define cuDeviceGetAttribute(...) heard(c, (cuDeviceGetAttribute)(__VA_ARGS__))
#define cuDeviceGetPCIBusId(...) heard(c, (cuDeviceGetPCIBusId)(__VA_ARGS__))
#define cuDevicePrimaryCtxRetain(...) heard(c, (cuDevicePrimaryCtxRetain)(__VA_ARGS__))
#define cuDevicePrimaryCtxRelease(...) heard(c, (cuDevicePrimaryCtxRelease)(__VA_ARGS__))
#define cuCtxPushCurrent(...) heard(c, (cuCtxPushCurrent)(__VA_ARGS__))
#define cuCtxPopCurrent(...) heard(c, (cuCtxPopCurrent)(__VA_ARGS__))
#define cuStreamWaitEvent(...) heard(c, (cuStreamWaitEvent)(__VA_ARGS__))
#define cuModuleLoadDataEx(...) heard(c, (cuModuleLoadDataEx)(__VA_ARGS__))
#define cuModuleGetFunction(...) heard(c, (cuModuleGetFunction)(__VA_ARGS__))
#define cuModuleUnload(...) heard(c, (cuModuleUnload)(__VA_ARGS__))
#define cuLinkCreate(...) heard(c, (cuLinkCreate)(__VA_ARGS__))
#define cuLinkAddData(...) heard(c, (cuLinkAddData)(__VA_ARGS__))
#define cuLinkComplete(...) heard(c, (cuLinkComplete)(__VA_ARGS__))
#define cuLinkDestroy(...) heard(c, (cuLinkDestroy)(__VA_ARGS__))
#define cuLaunchKernel(...) heard(c, (cuLaunchKernel)(__VA_ARGS__))
#define cuStreamCreate(...) heard(c, (cuStreamCreate)(__VA_ARGS__))
#define cuStreamQuery(...) heard(c, (cuStreamQuery)(__VA_ARGS__))
#define cuStreamDestroy(...) heard(c, (cuStreamDestroy)(__VA_ARGS__))
#define cuStreamSynchronize(...) heard(c, (cuStreamSynchronize)(__VA_ARGS__))
#define cuEventCreate(...) heard(c, (cuEventCreate)(__VA_ARGS__))
#define cuEventRecord(...) heard(c, (cuEventRecord)(__VA_ARGS__))
#define cuEventQuery(...) heard(c, (cuEventQuery)(__VA_ARGS__))
#define cuEventDestroy(...) heard(c, (cuEventDestroy)(__VA_ARGS__))
#define cuMemAlloc(...) heard(c, (cuMemAlloc)(__VA_ARGS__))
#define cuMemFree(...) heard(c, (cuMemFree)(__VA_ARGS__))
#define cuMemAllocManaged(...) heard(c, (cuMemAllocManaged)(__VA_ARGS__))
#define cuMemAllocHost(...) heard(c, (cuMemAllocHost)(__VA_ARGS__))
#define cuMemFreeHost(...) heard(c, (cuMemFreeHost)(__VA_ARGS__))
#define cuMemGetInfo(...) heard(c, (cuMemGetInfo)(__VA_ARGS__))
#define cuMemcpyHtoDAsync(...) heard(c, (cuMemcpyHtoDAsync)(__VA_ARGS__))
#define cuMemcpyDtoH(...) heard(c, (cuMemcpyDtoH)(__VA_ARGS__))
#define cuMemPrefetchAsync(...) heard(c, (cuMemPrefetchAsync)(__VA_ARGS__))
#define cuMemDiscardAndPrefetchBatchAsync(...) heard(c, (cuMemDiscardAndPrefetchBatchAsync)(__VA_ARGS__))
static void push(cu_dev *c) { cuCtxPushCurrent(c->ctx); }
static void pop(cu_dev *c) { void *x; cuCtxPopCurrent(&x); }
static uint64_t fnv(const char *s, uint64_t h) { for (; *s; s++) { h ^= (unsigned char)*s; h *= 1099511628211ull; } return h; }
static void set(pa_vec_record *r, const char *key, const char *v) { char c[PA_VEC_VALUE]; snprintf(c, sizeof c, "%s", v); pa_vec_set(r, pa_vec_key_index(key), c, PA_VF_ASKED); }
static void set_num(pa_vec_record *r, const char *key, double v) { char b[40]; snprintf(b, sizeof b, "%.9g", v); set(r, key, b); }
static void set_size(pa_vec_record *r, const char *key, uint64_t v) { char b[40]; snprintf(b, sizeof b, "%llu", (unsigned long long)v); set(r, key, b); }
static int attr(cu_dev *c, int a) { int v = 0; return cuDeviceGetAttribute(&v, a, c->dev) == CUDA_SUCCESS ? v : 0; }
/* the backend's version: its own number and a hash of its PTX and of the verification with its loops, so that facts verified with other kernels, or by other
   texts of the compiler's, are never taken */
#ifndef PA_VEC_LOOPS
#error "PA_VEC_LOOPS: the hash of the loops that a verification runs ($(RT)/vecloops.sum), which the Makefile gives"
#endif
static const char *backend_version(void) {
  static char v[40];
  if (!v[0]) snprintf(v, sizeof v, "cuda 2 %016llx", (unsigned long long)fnv(PA_VEC_LOOPS, fnv(pa_vec_ptx_text, 1469598103934665603ull)));
  return v;
}
/* the driver's version: the API's number and the release its library's file names (libcuda.so.595.91.07), so that
   facts of another driver are not taken.  (V9a) Under WSL the file is libcuda.so.1.1 whatever driver Windows has: there the management library that lies
   beside it is asked for the release (that one alone, by its path); where it has no answer the file's size and time stand for it */
static int release_name(const char *s) { int n = 0; while (s[n] >= '0' && s[n] <= '9') n++; return n >= 3 && s[n] == '.'; }
static const char *asked_release(char *path) {   /* (path: libcuda's, its name is overwritten) */
  static char v[81]; char *b = strrchr(path, '/'); int (*init)(void), (*off)(void), (*get)(char *, unsigned);
  if (!b || (size_t)(b - path) + 24 > PATH_MAX) return NULL;
  strcpy(b + 1, "libnvidia-ml.so.1"); struct stat st; if (stat(path, &st) != 0) return NULL;
  void *h = pa68_sys_load_library((const uint8_t *)path, strlen(path)); if (!h) return NULL;
  *(void **)&init = pa68_sys_library_symbol(h, (const uint8_t *)"nvmlInit_v2", 11); *(void **)&off = pa68_sys_library_symbol(h, (const uint8_t *)"nvmlShutdown", 12);
  *(void **)&get = pa68_sys_library_symbol(h, (const uint8_t *)"nvmlSystemGetDriverVersion", 26);
  if (!init || !off || !get || init() != 0) return NULL;
  int e = get(v, 80); v[80] = 0; off(); return e == 0 && release_name(v) ? v : NULL;
}
static void driver_version(char *out, size_t cap) {
  int api = 0; cuDriverGetVersion(&api);
  Dl_info info; char real[PATH_MAX] = "";
  const char *rel = "";
  if (dladdr((void *)cuInit, &info) && info.dli_fname && realpath(info.dli_fname, real)) {
    const char *b = strrchr(real, '/'); b = b ? b + 1 : real;
    if (!strncmp(b, "libcuda.so.", 11)) rel = b + 11;
    if (!release_name(rel)) {
      static char v[80]; struct stat st; const char *a; int known = stat(real, &st) == 0; char at[PATH_MAX]; snprintf(at, sizeof at, "%s", real);
      if ((a = asked_release(at)) != NULL) rel = a;
      else if (known) { snprintf(v, sizeof v, "%s (a file of %lld bytes, %lld)", rel, (long long)st.st_size, (long long)st.st_mtime); rel = v; }
    }
  }
  snprintf(out, cap, "%s%sapi %d", rel, rel[0] ? " " : "", api);
}
static void ask(cu_dev *c, pa_vec_device *d) {
  pa_vec_record *r = &d->rec; char b[256]; unsigned char u[16]; size_t total = 0, fr = 0, tot = 0;
  cuDeviceGetName(b, sizeof b, c->dev); set(r, "name", b[0] ? b : "a CUDA device");
  set(r, "vendor", "NVIDIA Corporation"); set(r, "kind", "gpu");
  set(r, "integrated", attr(c, A_INTEGRATED) ? "yes" : "no");
  if (cuDeviceGetUuid(u, c->dev) == CUDA_SUCCESS) { char hex[40]; for (int i = 0; i < 16; i++) snprintf(hex + 2 * i, 3, "%02x", u[i]); set(r, "uuid", hex); }
  if (cuDeviceGetPCIBusId(b, sizeof b, c->dev) == CUDA_SUCCESS) { for (char *p = b; *p; p++) if (*p >= 'A' && *p <= 'F') *p += 'a' - 'A'; set(r, "pci", b); }
  driver_version(b, sizeof b); set(r, "driver.version", b);
  c->coherent = attr(c, A_FROM_HOST) != 0;   /* (V9a) */
  set(r, "backend.version", backend_version());
  set(r, "code.ptx", "6.0");
  snprintf(b, sizeof b, "sm_%d%d", attr(c, A_CC_MAJOR), attr(c, A_CC_MINOR)); set(r, "code.sm", b);
  set(r, "binary32.denormals", "yes"); set(r, "binary32.round", "nearest"); set(r, "binary32.div", "correct"); set(r, "binary32.sqrt", "correct");
  set(r, "binary32.contract", "no"); set(r, "binary64", "native"); set(r, "int128", "none"); set(r, "fp8", "no"); set(r, "fp4", "no");
  cuDeviceTotalMem(&total, c->dev); set_size(r, "memory.total", total); set_size(r, "memory.largest", total);
  if (cuMemGetInfo(&fr, &tot) == CUDA_SUCCESS) set_size(r, "memory.free", fr);   /* (the context is current: attach pushes it) */
  int managed = attr(c, A_MANAGED) && attr(c, A_CONCURRENT_MANAGED);
  set(r, "memory.kinds", managed ? "M0,M2" : "M0");
  set(r, "memory.unified", "no");
  set(r, "shared.zero", "yes"); set_size(r, "shared.granule", (uint64_t)64 << 10);   /* (a fault moves 64 KiB on this driver: P7) */
  set_size(r, "memory.align", 256);
  set_num(r, "limits.compute_units", attr(c, A_MULTIPROCESSORS)); set_num(r, "limits.work_group", attr(c, A_MAX_THREADS));
  set_num(r, "limits.sub_group", attr(c, A_WARP));
  if (attr(c, A_KERNEL_TIMEOUT)) set_num(r, "limits.launch_time", 1);   /* (V9a) the system ends a kernel that runs too long (two seconds on Windows), and the context with it */
}
/* managed memory and flag slots given back only when the stream has been seen idle (cuMemFree waits for every running kernel) */
static void later_free(cu_dev *c, CUdeviceptr p) {
  if (!p) return;
  pthread_mutex_lock(&c->mu);
  if (c->nlater == c->caplater) { int cap = c->caplater ? 2 * c->caplater : 64; CUdeviceptr *t = realloc(c->later, (size_t)cap * sizeof *t); if (t) { c->later = t; c->caplater = cap; } }
  if (c->nlater < c->caplater) c->later[c->nlater++] = p;   /* (no room: kept for the run) */
  pthread_mutex_unlock(&c->mu);
}
static void later_flag(cu_dev *c, int k) {
  pthread_mutex_lock(&c->mu);
  if (c->nlater_flags == c->caplater_flags) { int cap = c->caplater_flags ? 2 * c->caplater_flags : 64; int *t = realloc(c->later_flags, (size_t)cap * sizeof *t); if (t) { c->later_flags = t; c->caplater_flags = cap; } }
  if (c->nlater_flags < c->caplater_flags) c->later_flags[c->nlater_flags++] = k;
  pthread_mutex_unlock(&c->mu);
}
/* (the context current, qmu held) where both streams are idle: what waited is given back; cuMemFree then waits for nothing */
static void give_back_idle(cu_dev *c) {
  if (!c->nlater && !c->nlater_flags) return;
  if (cuStreamQuery(c->stream) != CUDA_SUCCESS || cuStreamQuery(c->xstream) != CUDA_SUCCESS) return;
  pthread_mutex_lock(&c->mu);
  CUdeviceptr *l = c->later; int n = c->nlater; c->later = NULL; c->nlater = c->caplater = 0;
  for (int i = 0; i < c->nlater_flags; i++) c->flag_used[c->later_flags[i]] = 0;
  c->nlater_flags = 0;
  pthread_mutex_unlock(&c->mu);
  for (int i = 0; i < n; i++) cuMemFree(l[i]);
  free(l);
}
/* (V9a) the pool's two calls of the driver: a block of the device's own, and blocks back where neither stream has anything to do (the queue's lock is held
   from the look to the last release: nothing is queued between) */
static void *own_get(void *dev, size_t bytes) {
  cu_dev *c = dev; CUdeviceptr p = 0; push(c); CUresult e = cuMemAlloc(&p, bytes); pop(c);
  return e == CUDA_SUCCESS ? (void *)(uintptr_t)p : NULL;
}
static int own_release(void *dev, void **h, int n) {
  cu_dev *c = dev; push(c); pthread_mutex_lock(&c->qmu);
  int idle = cuStreamQuery(c->stream) == CUDA_SUCCESS && cuStreamQuery(c->xstream) == CUDA_SUCCESS;
  for (int i = 0; idle && i < n; i++) cuMemFree((CUdeviceptr)(uintptr_t)h[i]);
  pthread_mutex_unlock(&c->qmu); pop(c); return idle;
}
static const pa_pool_ops own_ops = { own_get, own_release };
static CUdeviceptr own_take(cu_dev *c, size_t bytes, int *fresh) { return (CUdeviceptr)(uintptr_t)pool_take(&c->pool, &own_ops, c->rec, c, bytes, fresh); }
static int64_t cu_own_trim(pa_vec_device *d) { cu_dev *c = dev_of(d); return pool_trim(&c->pool, &own_ops, c, 0); }
static cu_dev *slot_take(void) {
  for (int k = 0; k < CU_DEVICES; k++) { int z = 0; if (atomic_compare_exchange_strong(&devs[k].used, &z, 2)) return &devs[k]; }
  return NULL;
}
/* the stream, the module and its kernels, the flag words; a reason where one of them could not be had (the context current) */
static const char *make(cu_dev *c) {
  static char why[200];
  if (cuStreamCreate(&c->stream, CU_STREAM_NON_BLOCKING) != CUDA_SUCCESS || cuStreamCreate(&c->xstream, CU_STREAM_NON_BLOCKING) != CUDA_SUCCESS
      || cuEventCreate(&c->copied, CU_EVENT_DISABLE_TIMING) != CUDA_SUCCESS) return "no stream could be made";
  char log[4096] = ""; int opt[2] = { CU_JIT_ERROR_LOG_BUFFER, CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES }; void *val[2] = { log, (void *)(uintptr_t)sizeof log };
  double t0 = now_s();
  CUresult e = cuModuleLoadDataEx(&c->module, pa_vec_ptx_text, 2, opt, val);
  c->loaded_ms = (now_s() - t0) * 1e3;
  if (e != CUDA_SUCCESS) { for (char *p = log; *p; p++) if (*p == '\n') *p = ' '; snprintf(why, sizeof why, "its PTX was not taken (%d): %.120s", e, log); return why; }
  char n[32];
  for (int op = 1; op < R_OPS; op++) {
    if (op == 10) continue;
    snprintf(n, sizeof n, "pa_real_%d", op); if (cuModuleGetFunction(&c->real[op], c->module, n)) return "a kernel of its PTX is missing";
    if (op == 4 || op == 9) continue;
    snprintf(n, sizeof n, "pa_int_%d", op); if (cuModuleGetFunction(&c->intk[op], c->module, n)) return "a kernel of its PTX is missing";
  }
  if (cuModuleGetFunction(&c->widen, c->module, "pa_widen") || cuModuleGetFunction(&c->entier[1], c->module, "pa_entier_1")
      || cuModuleGetFunction(&c->entier[2], c->module, "pa_entier_2") || cuModuleGetFunction(&c->tree_real, c->module, "pa_tree_real")
      || cuModuleGetFunction(&c->tree_int, c->module, "pa_tree_int")) return "a kernel of its PTX is missing";
  for (int op = 1; op <= 7; op++) { snprintf(n, sizeof n, "pa_v32_%d", op); if (cuModuleGetFunction(&c->v32[op], c->module, n)) return "a kernel of its PTX is missing"; }
  for (int op = 1; op <= 4; op++) { snprintf(n, sizeof n, "pa_rounds_%d", op); if (cuModuleGetFunction(&c->rounds[op], c->module, n)) return "a kernel of its PTX is missing"; }
  void *f = NULL;
  if (cuMemAllocHost(&f, FLAGS * sizeof(int32_t)) != CUDA_SUCCESS) return "no pinned memory for its flag words";
  c->flags = f;
  return NULL;
}
static void unmake(cu_dev *c) {   /* (only where nothing ran: cu_detach) */
  for (int j = 0; j < c->nbody; j++) { if (c->body[j].module) cuModuleUnload(c->body[j].module); free(c->body[j].image); }
  free(c->body); c->body = NULL; c->nbody = c->capbody = 0;
  for (int j = 0; j < c->pool.n; j++) cuMemFree((CUdeviceptr)(uintptr_t)c->pool.b[j].h);
  free(c->pool.b); c->pool.b = NULL; c->pool.n = c->pool.cap = 0;
  if (c->flags) cuMemFreeHost(c->flags);
  if (c->module) cuModuleUnload(c->module);
  if (c->copied) cuEventDestroy(c->copied);
  if (c->stream) cuStreamDestroy(c->stream);
  if (c->xstream) cuStreamDestroy(c->xstream);
  c->flags = NULL; c->module = c->stream = c->xstream = c->copied = NULL;
}
static int cu_attach(const char *selector, pa_vec_device *out, int max, int *found) {
  (void)selector; *found = 0;
  if (!load()) return PA_VEC_BROKEN;   /* (C0b: the library does not load, or the driver finds no device) */
  int n = 0; if (cuDeviceGetCount(&n) != CUDA_SUCCESS || n == 0) return PA_VEC_BROKEN;
  for (int i = 0; i < n && *found < max; i++) {
    cu_dev *c = slot_take(); if (!c) break;
    memset((char *)c + offsetof(cu_dev, dev), 0, sizeof *c - offsetof(cu_dev, dev));
    pthread_mutex_init(&c->mu, NULL); pthread_mutex_init(&c->qmu, NULL); pthread_mutex_init(&c->bmu, NULL); pa_vec_cond_init(&c->bcv); pool_init(&c->pool); steps_init(&c->steps, step_over, NULL);
    pa_vec_device *d = &out[*found]; memset(d, 0, sizeof *d);
    strcpy(d->library, "cuda"); d->ordinal = i; d->backend_device = c; c->rec = d;
    atomic_store(&c->used, 1); (*found)++;
    if (cuDeviceGet(&c->dev, i) != CUDA_SUCCESS || cuDevicePrimaryCtxRetain(&c->ctx, c->dev) != CUDA_SUCCESS) {
      set(&d->rec, "name", "a CUDA device"); d->set_aside = 1; snprintf(d->why, sizeof d->why, "its context could not be had"); c->ctx = NULL; continue;
    }
    push(c);
    ask(c, d);
    const char *why = make(c);
    if (why) { d->set_aside = 1; snprintf(d->why, sizeof d->why, "%s", why); unmake(c); }
    pop(c);
  }
  if (n > max && *found == max) *found = n;   /* (the caller says that the others are passed over) */
  return *found > 0 ? PA_VEC_OK : PA_VEC_BROKEN;
}

/* ---- managed memory: the collector's arenas (entries 3 to 6) ---- */
static void *cu_shared_map(pa_vec_device *d, size_t bytes) {
  cu_dev *c = dev_of(d); CUdeviceptr p = 0;
  push(c); CUresult e = cuMemAllocManaged(&p, bytes, CU_MEM_ATTACH_GLOBAL); pop(c);
  if (e != CUDA_SUCCESS || !p) return NULL;
  if (p % ((uintptr_t)256 << 10) != 0) { later_free(c, p); return NULL; }   /* (the collector's granule: cuMemAllocManaged gives at least it) */
  pthread_mutex_lock(&c->mu);
  int k = 0; while (k < c->narenas && c->arenas[k].p) k++;
  if (k == CU_ARENAS) { pthread_mutex_unlock(&c->mu); later_free(c, p); return NULL; }
  c->arenas[k].p = (void *)(uintptr_t)p; c->arenas[k].bytes = bytes; if (k == c->narenas) c->narenas++;
  pthread_mutex_unlock(&c->mu);
  atomic_fetch_add(&c->maps, 1);
  return (void *)(uintptr_t)p;
}
static int cu_shared_unmap(pa_vec_device *d, void *p, size_t bytes) {
  cu_dev *c = dev_of(d);
  pthread_mutex_lock(&c->mu);
  int k = 0; while (k < c->narenas && !(c->arenas[k].p == p && c->arenas[k].bytes == bytes)) k++;
  if (k == c->narenas) { pthread_mutex_unlock(&c->mu); return PA_VEC_REFUSED; }
  c->arenas[k].p = NULL;
  pthread_mutex_unlock(&c->mu);
  later_free(c, (CUdeviceptr)(uintptr_t)p);   /* (the collector gives arenas back with the world stopped: nothing waits here) */
  atomic_fetch_add(&c->unmaps, 1);
  return PA_VEC_OK;
}
static void cu_fill(pa_vec_device *d, void *p, int byte, size_t n) { (void)d; memset(p, byte, n); }   /* (the host writes: the pages come home by its faults) */
static void cu_discard(pa_vec_device *d, void *p, size_t n) { (void)d; (void)p; (void)n; }       /* (the driver is not told: a discard without a move loses what is written next, measured) */
static void step_behind(cu_dev *c, void *stream, int q) {   /* (qmu held, the context current) a copy or a move was queued: an event of the table's own behind it.  Refused, or no place: it is not counted */
  pthread_mutex_lock(&c->steps.mu); pa_step *s = steps_own(&c->steps, c);
  if (s && !s->ev && cuEventCreate(&s->ev, CU_EVENT_DISABLE_TIMING) != CUDA_SUCCESS) s->ev = NULL;
  if (s && s->ev && cuEventRecord(s->ev, stream) == CUDA_SUCCESS) { s->state = 1; s->q = (int8_t)q; }
  pthread_mutex_unlock(&c->steps.mu);
}
static void step_given(cu_dev *c, void **ev) {   /* an event that is recorded, for one of the table's own, which its giver ends */
  pthread_mutex_lock(&c->steps.mu); pa_step *s = steps_own(&c->steps, c);
  if (s) { void *own = s->ev; *s = (pa_step){ *ev, 1, OF_LAUNCHES }; *ev = own; }
  pthread_mutex_unlock(&c->steps.mu);
}
static int cu_prefetch(pa_vec_device *d, void *p, size_t n, int to_device) {
  cu_dev *c = dev_of(d); CUmemLocation loc = { to_device ? LOC_DEVICE : LOC_HOST, to_device ? c->dev : 0 };
  if (!cuMemPrefetchAsync) return PA_VEC_REFUSED;   /* (a driver before CUDA 12.2) */
  push(c); pthread_mutex_lock(&c->qmu); CUresult e = cuMemPrefetchAsync((CUdeviceptr)(uintptr_t)p, n, loc, 0, c->stream); if (e == CUDA_SUCCESS) step_behind(c, c->stream, OF_LAUNCHES); pthread_mutex_unlock(&c->qmu); pop(c);
  return answer(e);
}
/* (V9e) pages to the device without their contents, for a kernel behind it that writes them whole.  The driver's two calls for that (a discard, then a prefetch)
   lose writes: the discard may take effect after the stream has passed it (measured by values and by the library's requests).  The one call that does both has
   lost none; what lets the layer use it is the proof of pa68devices, for this device and this driver (verify_renew) */
static int cu_renew(pa_vec_device *d, void *p, size_t n) {
  cu_dev *c = dev_of(d); if (!cuMemDiscardAndPrefetchBatchAsync) return cu_prefetch(d, p, n, 1);
  CUmemLocation loc = { LOC_DEVICE, c->dev }; CUdeviceptr q = (CUdeviceptr)(uintptr_t)p; size_t m = n, zero = 0;
  push(c); pthread_mutex_lock(&c->qmu); CUresult e = cuMemDiscardAndPrefetchBatchAsync(&q, &m, 1, &loc, &zero, 1, 0, c->stream); if (e == CUDA_SUCCESS) step_behind(c, c->stream, OF_LAUNCHES); pthread_mutex_unlock(&c->qmu); pop(c);
  if (e != CUDA_SUCCESS) atomic_store(&c->renew_broke, 1);
  return answer(e);
}
/* (V8a) a move home behind a launch of the caller's that has ended goes to the copies' stream: no kernel stands there, so another
   task's launch, one that never ends among them, does not hold it up.  The mark is an event recorded behind the caller's last
   (recorded again behind each: it stands for all of them, the stream keeps their order) */
static int cu_move_home(pa_vec_device *d, void *p, size_t n, void **mark) {
  cu_dev *c = dev_of(d); CUmemLocation loc = { LOC_HOST, 0 };
  if (!cuMemPrefetchAsync) return PA_VEC_REFUSED;
  push(c); pthread_mutex_lock(&c->qmu);
  CUresult e = cuMemPrefetchAsync((CUdeviceptr)(uintptr_t)p, n, loc, 0, c->xstream);
  if (e == CUDA_SUCCESS && *mark != PA_VEC_ALL_MOVES) {
    CUresult m = *mark ? CUDA_SUCCESS : cuEventCreate(mark, CU_EVENT_DISABLE_TIMING);
    if (m != CUDA_SUCCESS) *mark = PA_VEC_ALL_MOVES;
    else if (cuEventRecord(*mark, c->xstream) != CUDA_SUCCESS) { cuEventDestroy(*mark); *mark = PA_VEC_ALL_MOVES; }
  }
  if (e == CUDA_SUCCESS) step_behind(c, c->xstream, OF_HOMES);
  pthread_mutex_unlock(&c->qmu); pop(c);
  return answer(e);
}
static CUresult poll_until(CUresult (*query)(cu_dev *c, void *), cu_dev *c, void *what, void *begin_ev, pa_vec_launch *l, double limit);
static CUresult event_asked(cu_dev *c, void *ev) { return cuEventQuery(ev); }
static int cu_moved(pa_vec_device *d, double limit, void *mark) {
  cu_dev *c = dev_of(d); push(c);
  if (limit <= 0) { cuEventDestroy(mark); pop(c); return PA_VEC_LATE; }   /* (one still under way: the driver gives it back behind it) */
  CUresult s = poll_until(event_asked, c, mark, NULL, NULL, limit);
  if (s != (CUresult)-2) cuEventDestroy(mark);
  pop(c);
  if (s == (CUresult)-2) { atomic_fetch_add(&c->late_seen, 1); atomic_store(&c->troubled, 1); return PA_VEC_LATE; }
  int r = answer(s); if (r == PA_VEC_BROKEN) atomic_store(&c->troubled, 1);
  return r;
}
/* (V11) managed memory copied to the host's by the driver, as from the device's own: it waits for no stream (measured for a kernel's marks).  That no page moves is measured by
   the script for the card (doc/vec, the word `verify`): where the driver brought them home all the same, the values would be the same and the next launch would take them again */
static int cu_look(pa_vec_device *d, void *dst, const void *src, size_t n) {
  cu_dev *c = dev_of(d);
  push(c); CUresult e = cuMemcpyDtoH(dst, (CUdeviceptr)(uintptr_t)src, n); pop(c);
  int r = answer(e); return r == PA_VEC_OK || r == PA_VEC_LOST ? r : PA_VEC_REFUSED;
}
static int64_t cu_resident(pa_vec_device *d, const void *p, size_t n) { (void)d; (void)p; (void)n; return 0; }

/* ---- how far the device has come (pa68vec_steps.h) ---- */
static int step_over(void *dev, void *ev) { cu_dev *c = dev; return cuEventQuery(ev) != CUDA_ERROR_NOT_READY; }
static long cu_steps(pa_vec_device *d, int homes) { cu_dev *c = dev_of(d); push(c); const long n = steps_passed(&c->steps, c, homes); pop(c); return n; }

/* ---- memory of its own (entries 7 to 9) ---- */
static void *cu_dev_alloc(pa_vec_device *d, size_t bytes) {
  cu_dev *c = dev_of(d); CUdeviceptr p = own_take(c, bytes, NULL);
  if (!p) atomic_fetch_add(&c->refused, 1);
  return (void *)(uintptr_t)p;
}
static void cu_dev_free(pa_vec_device *d, void *p) { pool_give(&dev_of(d)->pool, p, POOL_FREE, 0); }   /* (the layer gives back what the device has ended with; behind collections too) */
/* (V9a, the second look; qmu held, the context current) the copies queued so far have their event, which a launch's stream waits for.  Where the driver
   refuses it, the copy stands in its stream all the same: it is no refused copy (its buffer went to another launch's result as a free one, and the copy
   ran over that), and the next launch asks for the event again, and is refused itself where there is none */
static CUresult copies_event(cu_dev *c) { CUresult e = cuEventRecord(c->copied, c->xstream); c->unrecorded = e != CUDA_SUCCESS; return e; }
static int cu_copy(pa_vec_device *d, void *dst, const void *src, size_t n, int to_device) {
  cu_dev *c = dev_of(d); CUresult e;
  push(c);
  if (to_device) {   /* (from pageable memory, staged by the driver, on the copy stream: measured, it waits for no kernel there) */
    pthread_mutex_lock(&c->qmu);
    e = cuMemcpyHtoDAsync((CUdeviceptr)(uintptr_t)dst, src, n, c->xstream);
    if (e == CUDA_SUCCESS) { copies_event(c); step_behind(c, c->xstream, OF_LAUNCHES | OF_HOMES); }   /* (the next launch's stream waits for it) */
    pthread_mutex_unlock(&c->qmu);
  } else {   /* (the layer copies home only through a launch; pa68vecverify.c here, alone on the device) */
    e = cuStreamSynchronize(c->stream);
    if (e == CUDA_SUCCESS) e = cuMemcpyDtoH(dst, (CUdeviceptr)(uintptr_t)src, n);
  }
  pop(c);
  int r = answer(e);
  if (r == PA_VEC_OK) atomic_fetch_add(&c->copies, 1); else if (r == PA_VEC_REFUSED) atomic_fetch_add(&c->refused, 1); else atomic_store(&c->troubled, 1);
  return r;
}

/* ---- a launch (entry 16) ---- */
static unsigned blocks_for(int64_t n) { int64_t b = (n + WG - 1) / WG; return b < 1 ? 1 : b > GRID_MAX ? GRID_MAX : (unsigned)b; }
static CUresult run(cu_dev *c, cu_launch *st, void *fn, int64_t items, void **args) {
  CUresult e = cuLaunchKernel(fn, blocks_for(items), 1, 1, WG, 1, 1, 0, c->stream, args, NULL);
  if (e == CUDA_SUCCESS) st->queued++;
  return e;
}
static int depth_of(int64_t n) { int L = 0; while (((n - 1) >> L) + 1 > NODE) L++; return L; }
static size_t scratch_of(int L1) { return L1 > 0 ? (size_t)16 << L1 : 0; }   /* a sum's roots, two passes in turns */
static int64_t cu_launch_own(int skeleton, int64_t n) {   /* (V9a) */
  size_t b = skeleton == PA_VEC_BODY ? PA_VECBODY_MARK_BYTES : skeleton == PA_VEC_TREE_SUM ? scratch_of(depth_of(n)) : 0; return (int64_t)((b + 255) & ~(size_t)255);
}
/* the passes of the tree: over x (from off on, n elements) into the roots of depth L in scratch, then over the roots,
   until the final pass's root goes to r */
static CUresult tree(cu_dev *c, cu_launch *st, int integral, CUdeviceptr x, int64_t off, int64_t n, CUdeviceptr r, int checks, CUdeviceptr flag) {
  void *fn = integral ? c->tree_int : c->tree_real;
  int L1 = depth_of(n);
  if (L1 > 0 && !st->scratch) return CUDA_ERROR_OUT_OF_MEMORY;   /* scratch: the roots of every pass but the last, side by side (2^L1 + 2^L2 + ... < 2^(L1 + 1)) */
  CUdeviceptr in = x, at_roots = st->scratch; int64_t at = off;
  for (;;) {
    int L = depth_of(n); unsigned L32 = (unsigned)L, final = L == 0, ch = (unsigned)checks;
    CUdeviceptr roots = final ? r : at_roots;
    void *args[] = { &in, &at, &n, &L32, &roots, &final, &ch, &flag };
    CUresult e = cuLaunchKernel(fn, 1u << L, 1, 1, WG, 1, 1, 0, c->stream, args, NULL);
    if (e == CUDA_SUCCESS) st->queued++;
    if (e != CUDA_SUCCESS || final) return e;
    in = roots; at = 0; n = (int64_t)1 << L; at_roots = roots + ((CUdeviceptr)8 << L);
  }
}
/* (V8a) the head of a launch's marks as a launch finds it, copied on the copy stream, which the launch waits for as for its operands' copies (the
   context current, qmu held).  Device memory, and not the pinned words of the flags: an atomic operation on the host's memory is one for
   the device alone, by the driver's grace */
static CUresult marks_head(cu_dev *c, CUdeviceptr p) {
  static const uint32_t head[4] = PA_VECBODY_FRESH;
  CUresult e = cuMemcpyHtoDAsync(p, head, sizeof head, c->xstream);
  if (e == CUDA_SUCCESS) copies_event(c);
  return e;
}
/* the marks of a launch that has ended, copied home (the context current; the copy waits behind nothing but what has ended) */
static CUresult marks_read(cu_dev *c, pa_vec_launch *l, CUdeviceptr p) {
  uint32_t head[4] = { 0, 0, 0, 0 }; int64_t *list = NULL; size_t k = 0;
  CUresult e = cuMemcpyDtoH(head, p, sizeof head);
  if (e == CUDA_SUCCESS && head[0] > 0 && (list = malloc((k = head[0] < PA_VECBODY_MARKS ? head[0] : PA_VECBODY_MARKS) * sizeof *list)) != NULL) {
    e = cuMemcpyDtoH(list, p + PA_VECBODY_MARK_HEAD, k * sizeof *list);
  }
  if (e != CUDA_SUCCESS) { free(list); return e; }
  pa_vec_marked(l, head, list, (int64_t)k); return e;
}
/* (V7d) a body's launch: its module's kernel over the iterations, every pointer one of the launch's: the record's buffer, the
   base of the rows' elements (0 where the body reads none), the result's part, the flag word, the marks */
static CUresult body_run(cu_dev *c, cu_launch *st, pa_vec_launch *l, CUdeviceptr flag) {
  const pa_vec_body_run *b = l->body; void *k = NULL;
  pthread_mutex_lock(&c->bmu);
  for (int j = 0; j < c->nbody && !k; j++) if (c->body[j].e == b->dev && c->body[j].state == 2) k = c->body[j].kernel;
  pthread_mutex_unlock(&c->bmu);
  if (!k || !l->b || !l->r) return -1;   /* (the layer made it ready before) */
  CUdeviceptr rec = (CUdeviceptr)(uintptr_t)l->b, rows = (CUdeviceptr)(uintptr_t)l->a, res = (CUdeviceptr)(uintptr_t)l->r, marks = st->marks;
  int64_t first = b->first, last = b->last, control = b->control, by = b->by;
  void *args[] = { &rec, &rows, &res, &flag, &marks, &first, &last, &control, &by };
  CUresult e = run(c, st, k, last - first + 1, args);
  if (e == CUDA_SUCCESS) atomic_fetch_add(&c->body_launches, 1);
  return e;
}
static CUresult kernels(cu_dev *c, cu_launch *st, pa_vec_launch *l, CUdeviceptr flag) {
  if (l->skeleton == PA_VEC_BODY) return body_run(c, st, l, flag);
  CUdeviceptr a = (CUdeviceptr)(uintptr_t)l->a, b = (CUdeviceptr)(uintptr_t)l->b, r = (CUdeviceptr)(uintptr_t)l->r;
  int64_t from = l->from, to = l->to; unsigned checks = (unsigned)l->checks; double s = l->s; int64_t si = l->si;
  switch (l->kind) {
    case PA_VEC_REAL: case PA_VEC_INT: {
      if (l->skeleton == PA_VEC_TREE_SUM) return tree(c, st, l->kind == PA_VEC_INT, a, from, to - from, r, l->checks, flag);
      if (l->op < 1 || l->op >= R_OPS) return -1;
      void *fn = l->kind == PA_VEC_REAL ? c->real[l->op] : c->intk[l->op];
      if (!fn) return -1;   /* (an operation this backend has no kernel for: broken, never silently not done) */
      if (l->skeleton != PA_VEC_MAP2) b = 0;
      void *args[] = { &a, &b, l->kind == PA_VEC_REAL ? (void *)&s : (void *)&si, &r, &from, &to, &checks, &flag };
      return run(c, st, fn, to - from, args);
    }
    case PA_VEC_WIDEN: { void *args[] = { &a, &r, &from, &to }; return run(c, st, c->widen, to - from, args); }
    case PA_VEC_ENTIER: {
      if (l->op != 1 && l->op != 2) return -1;
      void *args[] = { &a, &r, &from, &to, &flag }; return run(c, st, c->entier[l->op], to - from, args);
    }
    case PA_VEC_VERIFY32: {   /* (pa68devices only) binary32, and the root of binary64, over n = to elements */
      if (l->op < 1 || l->op > 7) return -1;
      void *args[] = { &a, &b, &r, &to }; return run(c, st, c->v32[l->op], to, args);
    }
    case PA_VEC_ROUNDS: {   /* (pa68devices only) si rounds an element over n = to elements */
      if (l->op < 1 || l->op > 4) return -1;
      unsigned k = (unsigned)l->si; void *args[] = { &r, &to, &k }; return run(c, st, c->rounds[l->op], to, args);
    }
    default: return -1;
  }
}
static int take_flag(cu_dev *c) {
  pthread_mutex_lock(&c->mu);
  int k = 0; while (k < FLAGS && c->flag_used[k]) k++;
  if (k < FLAGS) c->flag_used[k] = 1;
  pthread_mutex_unlock(&c->mu);
  return k < FLAGS ? k : -1;
}
static void give_flag(cu_dev *c, int k) { pthread_mutex_lock(&c->mu); c->flag_used[k] = 0; pthread_mutex_unlock(&c->mu); }
static void forget(cu_dev *c, cu_launch *st) {   /* (the context current; the launch's end seen: its kernels wrote what they write) */
  steps_out(&c->steps, &st->step[0]); steps_out(&c->steps, &st->step[1]);
  if (st->begin) cuEventDestroy(st->begin);
  if (st->end) cuEventDestroy(st->end);
  pool_give(&c->pool, (void *)(uintptr_t)st->scratch, POOL_FREE, 0); pool_give(&c->pool, (void *)(uintptr_t)st->marks, POOL_FREE, st->unmarked);
  if (st->slot >= 0) give_flag(c, st->slot);
  free(st);
}
/* (V9a) a launch's memory of the device's own, while nothing of the queue is held: the budget is asked for it.  (V9b) Asked for by itself where copies go before the launch */
static int cu_room(pa_vec_device *d, pa_vec_launch *l, int take) {
  cu_dev *c = dev_of(d); cu_launch *st = take ? calloc(1, sizeof *st) : l->be; int body = l->skeleton == PA_VEC_BODY, L1 = l->skeleton == PA_VEC_TREE_SUM ? depth_of(l->to - l->from) : 0;
  l->be = NULL;
  if (!st) return take ? PA_VEC_REFUSED : PA_VEC_OK;
  if (take) {
    if (body) st->marks = own_take(c, PA_VECBODY_MARK_BYTES, &st->fresh); else if (L1 > 0) st->scratch = own_take(c, scratch_of(L1), NULL);
    st->slot = (body && !st->marks) || (L1 > 0 && !st->scratch) ? -1 : take_flag(c);
    if (st->slot >= 0) { c->flags[st->slot] = 0; l->be = st; return PA_VEC_OK; }
    atomic_fetch_add(&c->refused, 1);
  } else give_flag(c, st->slot);
  pool_give(&c->pool, (void *)(uintptr_t)st->scratch, POOL_FREE, 0); pool_give(&c->pool, (void *)(uintptr_t)st->marks, POOL_FREE, st->fresh);
  free(st); return take ? PA_VEC_REFUSED : PA_VEC_OK;
}
static int cu_launch_(pa_vec_device *d, pa_vec_launch *l) {
  cu_dev *c = dev_of(d); int body = l->skeleton == PA_VEC_BODY;
  if (atomic_exchange(&c->renew_broke, 0)) { atomic_fetch_add(&c->broken, 1); return PA_VEC_BROKEN; }   /* (V9e) */
  if (!l->be && cu_room(d, l, 1) != PA_VEC_OK) return PA_VEC_REFUSED;
  cu_launch *st = l->be; l->be = NULL;
  CUdeviceptr flag = (CUdeviceptr)(uintptr_t)&c->flags[st->slot];   /* (pinned host memory: its address is the device's too) */
  push(c);
  pthread_mutex_lock(&c->qmu);
  give_back_idle(c);
  CUresult e = cuEventCreate(&st->begin, CU_EVENT_DISABLE_TIMING);
  if (!e) e = cuEventCreate(&st->end, CU_EVENT_DISABLE_TIMING);
  if (!e && body && !st->fresh) e = marks_head(c, st->marks);   /* (V8a) */
  if (!e && c->unrecorded) e = copies_event(c);
  if (!e) e = cuStreamWaitEvent(c->stream, c->copied, 0);   /* (the copies of its operands, queued before it on the copy stream) */
  if (!e) e = cuEventRecord(st->begin, c->stream);
  if (!e) e = kernels(c, st, l, flag);
  if (!e) e = cuEventRecord(st->end, c->stream);
  pthread_mutex_unlock(&c->qmu);
  if (e) {
    /* what was queued writes only into the flag word, the scratch and the result (kept by the layer until the queue has
       run): the slot and the scratch go back when the stream is idle where a kernel was queued, at once where none was */
    int r = e == (CUresult)-1 ? PA_VEC_BROKEN : answer(e);
    if (st->end) { cuEventDestroy(st->end); st->end = NULL; }
    if (st->queued) step_given(c, &st->begin);   /* (its kernels run: they are a step like any other) */
    if (st->begin) { cuEventDestroy(st->begin); st->begin = NULL; }
    if (st->queued) { later_flag(c, st->slot); l->left = 1; } else give_flag(c, st->slot);
    st->slot = -1;
    pool_give(&c->pool, (void *)(uintptr_t)st->scratch, POOL_LATER, 0); pool_give(&c->pool, (void *)(uintptr_t)st->marks, POOL_LATER, 0); st->scratch = st->marks = 0;
    pop(c); free(st);
    if (r == PA_VEC_REFUSED) atomic_fetch_add(&c->refused, 1); else { atomic_fetch_add(&c->broken, 1); atomic_store(&c->troubled, 1); }
    return r;
  }
  pop(c);
  st->step[0] = steps_note(&c->steps, st->begin); st->step[1] = steps_note(&c->steps, st->end);
  l->be = st; __atomic_store_n(&l->state, 0, __ATOMIC_RELEASE);
  atomic_fetch_add(&c->launches, 1);
  return PA_VEC_OK;
}

/* ---- the wait (entry 12) ---- */
/* polls until query yields something but CUDA_ERROR_NOT_READY (yields it) or the limit has passed (yields -2) */
static CUresult poll_until(CUresult (*query)(cu_dev *c, void *), cu_dev *c, void *what, void *begin_ev, pa_vec_launch *l, double limit) {
  double t0 = now_s(), own = 0, *since = l ? &l->since : &own;
  for (;;) {
    CUresult s = query(c, what);
    if (s != CUDA_ERROR_NOT_READY) return s;
    if (l && begin_ev && __atomic_load_n(&l->state, __ATOMIC_ACQUIRE) == 0 && cuEventQuery(begin_ev) == CUDA_SUCCESS) __atomic_store_n(&l->state, 1, __ATOMIC_RELEASE);
    double nap = pa_vec_turn(since, t0, now_s(), limit);   /* (X281) */
    if (nap < 0) return -2;
    if (nap > 0) pa_vec_doze(nap);
  }
}
static CUresult both_streams(cu_dev *c, void *none) {   /* (the queue as a whole: the launches' stream and the copies') */
  (void)none; CUresult s = cuStreamQuery(c->stream);
  return s == CUDA_SUCCESS ? cuStreamQuery(c->xstream) : s;
}
static int cu_wait(pa_vec_device *d, double limit, pa_vec_launch *l) {
  cu_dev *c = dev_of(d);
  int poll = limit > 0 && limit < 1e-6;   /* (the layer's reap looks without waiting: not late, only not yet) */
  if (limit <= 0) limit = 1e9;
  push(c);
  if (!l) {
    CUresult s = poll_until(both_streams, c, NULL, NULL, NULL, limit);
    pop(c);
    if (s == -2) { if (!poll) { atomic_fetch_add(&c->late_seen, 1); atomic_store(&c->troubled, 1); } return PA_VEC_LATE; }
    int r = answer(s); if (r == PA_VEC_BROKEN) atomic_store(&c->troubled, 1);
    return r;
  }
  cu_launch *st = l->be;
  if (!st) { pop(c); return PA_VEC_OK; }   /* (seen ended before: its state went with it) */
  CUresult s = poll_until(event_asked, c, st->end, st->begin, l, limit);
  if (s == -2) { pop(c); if (!poll) { atomic_fetch_add(&c->late_seen, 1); atomic_store(&c->troubled, 1); } return PA_VEC_LATE; }
  /* the kernels have ended: the flag word, and a result of memory of its own home by a copy that waits (behind nothing
     but what has ended) */
  if (s == CUDA_SUCCESS && l->out) s = cuMemcpyDtoH(l->out, (CUdeviceptr)(uintptr_t)l->out_src, l->out_n);
  int flagged = c->flags[st->slot] != 0, marked = flagged && st->marks;
  if (s == CUDA_SUCCESS && marked) s = marks_read(c, l, st->marks);   /* (V8a) */
  int r = answer(s); st->unmarked = r == PA_VEC_OK && !flagged;
  if (r == PA_VEC_OK) { if (!marked) l->failed = flagged ? l->from : -1; if (flagged) atomic_fetch_add(&c->flagged, 1); }
  else if (r == PA_VEC_REFUSED) atomic_fetch_add(&c->refused, 1);
  else { atomic_fetch_add(&c->broken, 1); atomic_store(&c->troubled, 1); }
  forget(c, st); l->be = NULL;
  pop(c);
  __atomic_store_n(&l->state, 2, __ATOMIC_RELEASE);
  return r;
}

/* ---- (V7d) the bodies' texts ---- */
/* what the driver's compiler makes of a body's text, in memory of ours (*image); the compiler waits for nothing the device runs
   (measured), which cuModuleLoadDataEx of a text does */
static CUresult compile_body(cu_dev *c, const pa_vecbody *e, void **image, char *log, size_t cap) {
  int opt[2] = { CU_JIT_ERROR_LOG_BUFFER, CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES }; void *val[2] = { log, (void *)(uintptr_t)cap };
  void *link = NULL, *made = NULL; size_t n = 0;
  CUresult r = cuLinkCreate(2, opt, val, &link);
  if (r != CUDA_SUCCESS) return r;
  r = cuLinkAddData(link, CU_JIT_INPUT_PTX, (void *)(uintptr_t)e->ptx, strlen(e->ptx) + 1, "pa_vecbody", 0, NULL, NULL);
  if (r == CUDA_SUCCESS) r = cuLinkComplete(link, &made, &n);
  if (r == CUDA_SUCCESS) { *image = malloc(n); if (*image) memcpy(*image, made, n); else r = CUDA_ERROR_OUT_OF_MEMORY; }
  cuLinkDestroy(link);   /* (it owns what it made, and names the log until here) */
  return r;
}
/* the module of an image, loaded while the context has nothing to do: cuModuleLoadDataEx waits for every kernel of the context,
   and cuMemAlloc of the other threads with it (measured), for ever behind a kernel that never ends.  The look and the load are
   made with the queue held, so nothing comes between; between two looks it is free.  CUDA_ERROR_NOT_READY: the device was not idle
   within limit seconds, or was set aside meanwhile */
static CUresult load_body(cu_dev *c, pa_vec_device *d, const void *image, void **module, void **kernel, double limit) {
  double t0 = now_s(), sleep_s = 20e-6;
  for (;;) {
    pthread_mutex_lock(&c->qmu);
    CUresult s = both_streams(c, NULL);
    if (s == CUDA_SUCCESS) {
      give_back_idle(c); s = cuModuleLoadDataEx(module, image, 0, NULL, NULL);
      if (s == CUDA_SUCCESS) { s = cuModuleGetFunction(kernel, *module, "pa_vecbody"); if (s != CUDA_SUCCESS) cuModuleUnload(*module); }   /* (an unload waits as a load does) */
    }
    pthread_mutex_unlock(&c->qmu);
    if (s != CUDA_ERROR_NOT_READY || now_s() - t0 >= limit || __atomic_load_n(&d->set_aside, __ATOMIC_ACQUIRE)) return s;
    struct timespec ts = { 0, (long)(sleep_s * 1e9) }; nanosleep(&ts, NULL);
    if (sleep_s < 2e-4) sleep_s *= 2;
  }
}
/* the module of a body's text, made once a device at the entry's first launch (the layer has parked the caller); a second caller
   waits for the first's, until its own limit from the first's beginning on: beyond it the host has the loop, however long the
   first's compile and its own patience last (so a series of short loops waits once, not at every launch), and the first goes on.
   A text the driver does not take is the state 3 with the first line of its compiler's log; memory refused
   leaves the entry as it was, and a later launch tries again; so does a device that was not idle in time, and a later launch, which
   finds the image made, looks once */
static int cu_body_prepare(pa_vec_device *d, const pa_vecbody *e, double limit) {
  cu_dev *c = dev_of(d);
  if (!e || !e->ptx || e->ptx_bytes <= 0) return PA_VEC_NOT_TAKEN;
  pthread_mutex_lock(&c->bmu);
  int j = 0; while (j < c->nbody && c->body[j].e != e) j++;
  if (j == c->nbody) {
    if (j == c->capbody) {
      int cap = c->capbody > 0 ? 2 * c->capbody : 16; struct cu_body *t = realloc(c->body, (size_t)cap * sizeof *t);
      if (!t) { atomic_fetch_add(&c->body_nomem, 1); pthread_mutex_unlock(&c->bmu); return PA_VEC_REFUSED; }
      c->body = t; c->capbody = cap;
    }
    c->body[j] = (struct cu_body){ e, 0, 0, NULL, NULL, NULL, "" }; c->nbody++;
  }
  double at = c->body[j].since + limit;
  while (c->body[j].state == 1)
    if (!pa_vec_cond_until(&c->bcv, &c->bmu, at) && c->body[j].state == 1) { pthread_mutex_unlock(&c->bmu); atomic_fetch_add(&c->body_busy, 1); return PA_VEC_LATE; }
  if (c->body[j].state >= 2) { int r = c->body[j].state == 2 ? PA_VEC_OK : PA_VEC_NOT_TAKEN; pthread_mutex_unlock(&c->bmu); return r; }
  void *image = c->body[j].image, *module = NULL, *kernel = NULL; char log[2048] = "", why[160] = "";
  double t0 = now_s(), ms = 0; c->body[j].state = 1; c->body[j].since = t0; pthread_mutex_unlock(&c->bmu);
  CUresult r = CUDA_SUCCESS;
  push(c);
  if (image) limit = 0; else { r = compile_body(c, e, &image, log, sizeof log); ms = (now_s() - t0) * 1e3; }
  if (r == CUDA_SUCCESS) r = load_body(c, d, image, &module, &kernel, limit);
  pop(c);
  int text = r == CUDA_ERROR_INVALID_IMAGE || r == CUDA_ERROR_NO_BINARY_FOR_GPU || r == CUDA_ERROR_INVALID_PTX || r == CUDA_ERROR_JIT_COMPILER_NOT_FOUND
             || r == CUDA_ERROR_UNSUPPORTED_PTX_VERSION || r == CUDA_ERROR_JIT_COMPILATION_DISABLED || r == CUDA_ERROR_NOT_FOUND;
  int said = r == CUDA_SUCCESS ? PA_VEC_OK : text ? PA_VEC_NOT_TAKEN : r == CUDA_ERROR_NOT_READY ? PA_VEC_LATE : answer(r);
  if (text) { log[sizeof log - 1] = 0; log[strcspn(log, "\n")] = 0; snprintf(why, sizeof why, "the driver answered %d%s%.120s", r, log[0] ? ": " : "", log); }
  if (said == PA_VEC_OK || text) { free(image); image = NULL; }   /* (the module is the driver's own copy) */
  pthread_mutex_lock(&c->bmu);
  c->body[j].image = image; c->body[j].module = said == PA_VEC_OK ? module : NULL; c->body[j].kernel = said == PA_VEC_OK ? kernel : NULL;
  c->body[j].state = said == PA_VEC_OK ? 2 : text ? 3 : 0; snprintf(c->body[j].why, sizeof c->body[j].why, "%s", why);
  c->body_ms += ms;
  pthread_cond_broadcast(&c->bcv); pthread_mutex_unlock(&c->bmu);
  if (said == PA_VEC_REFUSED) atomic_fetch_add(&c->body_nomem, 1);
  else if (said == PA_VEC_LATE) atomic_fetch_add(&c->body_busy, 1);
  else if (said == PA_VEC_BROKEN) atomic_store(&c->troubled, 1);
  return said;
}
static const char *cu_body_why(pa_vec_device *d, const pa_vecbody *e) {
  cu_dev *c = dev_of(d); const char *why = ""; pthread_mutex_lock(&c->bmu);
  for (int j = 0; j < c->nbody; j++) if (c->body[j].e == e && c->body[j].state == 3) why = c->body[j].why;
  pthread_mutex_unlock(&c->bmu); return why;
}
static int cu_copy_at(pa_vec_device *d, void *buf, size_t at, const void *src, size_t n) { return cu_copy(d, (char *)buf + at, src, n, 1); }

/* ---- a lost device (D89): (V9a) a page of its managed memory that the host has not mapped may have been on the device alone: the driver takes the host's mapping
   away when it moves a page to the device, whoever asked for the move (a prefetch, a kernel's fault, its own taking of neighbours), and
   gives read copies only where it was advised to, which this backend never does.  A block in use there counts as one whose values were lost.  The
   host's page table is the source; where it cannot be read, and where the host maps the device's memory itself (coherent: a mapped page may lie on
   the device), every page counts as not mapped.  A page that is mapped is no proof: the program may have read it since the loss, and nobody knows what
   the driver gives it then.  So this says 1, or 0 where no block there is in use, or else that it cannot tell: the scheduler's belief, which
   knows what the runtime moved there, decides (held_only_there) ---- */
static int cu_lost(pa_vec_device *d, int (*live)(const void *p, size_t n)) {
  cu_dev *c = dev_of(d); int dead = 0, used = 0, n = 0; cu_arena a[CU_ARENAS]; size_t page = (size_t)sysconf(_SC_PAGESIZE);
  pthread_mutex_lock(&c->mu);
  for (int k = 0; k < c->narenas; k++) if (c->arenas[k].p) a[n++] = c->arenas[k];
  pthread_mutex_unlock(&c->mu);
  for (int k = 0; k < n && !used; k++) used = live(a[k].p, a[k].bytes);
  if (!used) return 0;
  int fd = c->coherent ? -1 : open("/proc/self/pagemap", O_RDONLY | O_CLOEXEC);
  for (int k = 0; k < n && !dead; k++)   /* (the collector's lock is never taken under c->mu) */
    for (size_t at = 0; at < a[k].bytes && !dead; ) {
      uint64_t e[512]; size_t m = (a[k].bytes - at + page - 1) / page; if (m > 512) m = 512;
      const char *p = (const char *)a[k].p + at;
      if (fd < 0 || pread(fd, e, m * 8, (off_t)((uintptr_t)p / page * 8)) != (ssize_t)(m * 8)) memset(e, 0, m * 8);
      for (size_t i = 0; i < m && !dead; ) {   /* (bit 63: the page is mapped) */
        size_t j = i; while (j < m && !(e[j] >> 63)) j++;
        if (j > i && live(p + i * page, (j - i) * page)) dead = 1;
        i = j + 1;
      }
      at += m * page;
    }
  if (fd >= 0) close(fd);
  return dead ? 1 : -1;
}
static int cu_gone(pa_vec_device *d, int ask) {
  cu_dev *c = dev_of(d); if (atomic_load(&c->lost)) return 1;
  if (!ask || !c->ctx || !c->stream) return atomic_load(&c->ended) ? 2 : 0;
  push(c); (void)cuStreamQuery(c->stream); pop(c);   /* (heard; a kernel that still runs is an answer too, and none of a loss) */
  return atomic_load(&c->lost) ? 1 : atomic_load(&c->ended) ? 2 : 0;
}
static void cu_detach(pa_vec_device *d) {
  cu_dev *c = dev_of(d);
  /* (findings 2, 3) only a device that never ran nor mapped anything is released (a device not selected, or reached
     twice): anything else may still run, and every release can wait for it.  At the program's end this is not called (`stays'): the process's end
     takes it all */
  int untouched = !atomic_load(&c->launches) && !atomic_load(&c->maps) && !atomic_load(&c->copies) && !atomic_load(&c->troubled);
  if (c->ctx && untouched) { push(c); unmake(c); pop(c); cuDevicePrimaryCtxRelease(c->dev); }
  atomic_store(&c->used, 0);
}
static void cu_report(pa_vec_device *d, void (*say)(const char *line)) {
  cu_dev *c = dev_of(d); char b[400];
  snprintf(b, sizeof b, "pa68 vec:   cuda: PTX loaded in %.1f ms; launches %ld (%ld with an element it would not give), copies %ld, refused %ld, failed %ld, late %ld; managed arenas %ld, given back %ld%s",
           c->loaded_ms, atomic_load(&c->launches), atomic_load(&c->flagged), atomic_load(&c->copies), atomic_load(&c->refused),
           atomic_load(&c->broken), atomic_load(&c->late_seen), atomic_load(&c->maps), atomic_load(&c->unmaps), atomic_load(&c->lost) ? "; lost" : "");
  say(b);
  pthread_mutex_lock(&c->bmu);
  if (c->nbody > 0) {   /* (V7d) the bodies' modules, as the OpenCL backend's programs */
    int built = 0, refused = 0; const char *why = NULL;
    for (int j = 0; j < c->nbody; j++) { if (c->body[j].state == 2) built++; else if (c->body[j].state == 3) { refused++; if (!why) why = c->body[j].why; } }
    snprintf(b, sizeof b, "pa68 vec:   cuda: bodies' programs built %d in %.1f ms, refused %d%s%s, refused for want of memory %ld, not loaded on a busy device %ld; body launches %ld",
             built, c->body_ms, refused, why ? ": " : "", why ? why : "", atomic_load(&c->body_nomem), atomic_load(&c->body_busy), atomic_load(&c->body_launches));
    say(b);
  }
  pthread_mutex_unlock(&c->bmu);
}

/* ---- the verification (pa68devices only): the kernels through pa68vecverify.c, then managed memory, verified and measured ---- */
static void put(pa_vec_record *r, const char *key, double x, int state) {
  if (!(x > 0)) return; char b[40]; snprintf(b, sizeof b, "%.6g", x); pa_vec_set(r, pa_vec_key_index(key), b, state);
}
static int managed_launch(pa_vec_device *d, int kind, int op, void *a, void *b, void *r, int64_t n, double limit) {
  pa_vec_launch l = { .skeleton = op <= 4 ? PA_VEC_MAP2 : PA_VEC_MAP1, .kind = kind, .op = op, .a = a, .b = b, .r = r, .from = 0, .to = n, .failed = -1 };
  if (kind == PA_VEC_ROUNDS) { l.si = 256; l.skeleton = PA_VEC_MAP1; }
  int c = cu_launch_(d, &l);
  return c == PA_VEC_OK ? cu_wait(d, limit, &l) : c;
}
static int verify_managed(pa_vec_device *d, pa_vec_record *found, double limit) {
  cu_dev *c = dev_of(d); size_t n = (size_t)1 << 19, bytes = n * 8; CUdeviceptr x = 0, y = 0, z = 0; int ok = 0;
  push(c);
  int got = cuMemAllocManaged(&x, bytes, CU_MEM_ATTACH_GLOBAL) == CUDA_SUCCESS && cuMemAllocManaged(&y, bytes, CU_MEM_ATTACH_GLOBAL) == CUDA_SUCCESS
            && cuMemAllocManaged(&z, bytes, CU_MEM_ATTACH_GLOBAL) == CUDA_SUCCESS;
  pop(c);
  double *X = (double *)(uintptr_t)x, *Y = (double *)(uintptr_t)y, *Z = (double *)(uintptr_t)z;
  if (!got) goto out;
  /* fresh managed memory zero where the host touches it first, and where the device does (- of every element: -0) */
  for (size_t i = 0; i < n; i += 509) if (X[i] != 0.0 || signbit(X[i])) goto out;
  if (managed_launch(d, PA_VEC_REAL, 11, Y, NULL, Z, (int64_t)n, limit) != PA_VEC_OK) goto out;
  for (size_t i = 0; i < n; i++) { uint64_t w; memcpy(&w, &Z[i], 8); if (w != 0x8000000000000000ull) goto out; }
  pa_vec_set(found, pa_vec_key_index("shared.zero"), "yes", PA_VF_VERIFIED);
  /* the host writes a row, a kernel reads it and writes another, the host reads that */
  for (size_t i = 0; i < n; i++) X[i] = (double)i * 0.75 - 3.0;
  if (managed_launch(d, PA_VEC_REAL, 1, X, X, Y, (int64_t)n, limit) != PA_VEC_OK) goto out;
  for (size_t i = 0; i < n; i++) if (Y[i] != X[i] + X[i]) goto out;
  /* the host writes and reads one row while a kernel works on another (concurrent access) */
  {
    pa_vec_launch l = { .skeleton = PA_VEC_MAP1, .kind = PA_VEC_ROUNDS, .op = 1, .r = Z, .si = 4096, .from = 0, .to = (int64_t)n, .failed = -1 };
    if (cu_launch_(d, &l) != PA_VEC_OK) goto out;
    for (size_t i = 0; i < n; i++) X[i] = (double)(n - i);
    double sum = 0; for (size_t i = 0; i < n; i++) sum += Y[i];
    if (cu_wait(d, limit, &l) != PA_VEC_OK || !(sum == sum)) goto out;
  }
  /* system calls on managed pages that lie on the device: write(2) of a row a kernel wrote, read(2) into one that lies there */
  {
    if (managed_launch(d, PA_VEC_REAL, 11, X, NULL, Y, (int64_t)n, limit) != PA_VEC_OK) goto out;
    const char *td = getenv("TMPDIR"); char path[512]; snprintf(path, sizeof path, "%s/pa68cudaXXXXXX", td && *td ? td : "/tmp");
    int fd = mkstemp(path); if (fd < 0) goto out;
    unlink(path);
    int good = write(fd, Y, bytes) == (ssize_t)bytes;
    if (good) good = managed_launch(d, PA_VEC_REAL, 12, X, NULL, Z, (int64_t)n, limit) == PA_VEC_OK;   /* (Z on the device again) */
    if (good) good = lseek(fd, 0, SEEK_SET) == 0 && read(fd, Z, bytes) == (ssize_t)bytes;
    close(fd);
    if (!good) goto out;
    for (size_t i = 0; i < n; i++) if (Z[i] != -X[i]) goto out;
  }
  ok = 1;
out:
  push(c); if (x) cuMemFree(x); if (y) cuMemFree(y); if (z) cuMemFree(z); pop(c);
  return ok;
}
/* (V9e) whether the one call that takes pages to the device without their contents loses nothing that is written behind it: results at places and of lengths of all
   kinds, each written by a kernel queued right behind the call, one alone or several in a burst, over a block that the host has filled.  Every element of
   the block is looked at: the kernel's in the range, the host's around it.  About a second; one wrong element and the call is never used */
static int verify_renew(pa_vec_device *d, double limit) {
  enum { BLOCKS = 4, G = 8192, GRANS = 80 }; cu_dev *c = dev_of(d); size_t n = (size_t)G * GRANS; CUdeviceptr x = 0, z[BLOCKS] = { 0 }; int ok = 0;
  if (!cuMemDiscardAndPrefetchBatchAsync || !cuMemPrefetchAsync) return 0;
  push(c); int got = cuMemAllocManaged(&x, n * 8, CU_MEM_ATTACH_GLOBAL) == CUDA_SUCCESS;
  for (int b = 0; b < BLOCKS; b++) got = got && cuMemAllocManaged(&z[b], n * 8, CU_MEM_ATTACH_GLOBAL) == CUDA_SUCCESS;
  pop(c); if (!got) goto out;
  double *X = (double *)(uintptr_t)x, t0 = now_s(); uint64_t r = 0x9e3779b97f4a7c15ull; for (size_t i = 0; i < n; i++) X[i] = (double)i + 0.5;
  for (int round = 0; round < 400 && (round < 40 || now_s() - t0 < 1.0); round++) {
    int burst = round % 3 == 2 ? BLOCKS : 1; size_t from[BLOCKS], to[BLOCKS]; pa_vec_launch l[BLOCKS]; int queued = 0, good = 1;
    for (int b = 0; b < burst; b++) {
      double *Z = (double *)(uintptr_t)z[b]; for (size_t i = 0; i < n; i++) Z[i] = -7.0 - round;
      r ^= r << 13; r ^= r >> 7; r ^= r << 17; size_t g0 = r % (GRANS - 1), g1 = g0 + 1 + (r >> 20) % (round % 2 ? 4 : GRANS - g0); if (g1 > GRANS) g1 = GRANS;
      from[b] = g0 * G; to[b] = g1 * G; size_t lo = g0 > 0 && round % 4 > 1 ? from[b] - 100 : from[b], hi = g1 < GRANS && round % 4 > 1 ? to[b] + 77 : to[b];
      if (cu_renew(d, Z + from[b], (to[b] - from[b]) * 8) != PA_VEC_OK) { good = 0; break; }
      from[b] = lo; to[b] = hi;
      l[b] = (pa_vec_launch){ .skeleton = PA_VEC_MAP1, .kind = PA_VEC_REAL, .op = 11, .a = X + lo, .r = Z + lo, .from = 0, .to = (int64_t)(hi - lo), .failed = -1 };
      if (cu_launch_(d, &l[b]) != PA_VEC_OK) { good = 0; break; }
      queued++;
    }
    for (int b = 0; b < queued; b++) if (cu_wait(d, limit, &l[b]) != PA_VEC_OK) good = 0;
    if (!good) goto out;
    for (int b = 0; b < burst; b++) { const double *Z = (const double *)(uintptr_t)z[b]; for (size_t i = 0; i < n; i++) if (Z[i] != (i >= from[b] && i < to[b] ? -X[i] : -7.0 - round)) goto out; }
  }
  ok = 1;
out:
  atomic_store(&c->renew_broke, 0);   /* (the blocks go: nobody asks what they hold) */
  push(c); if (x) cuMemFree(x); for (int b = 0; b < BLOCKS; b++) if (z[b]) cuMemFree(z[b]); pop(c);
  return ok;
}
/* the terms of shared memory (P7 scaled down to rows of 64 MiB): moves by prefetch and their fixed part, moves by faults
   and the first fault's, the device's bandwidth over resident rows */
static void measure_managed(pa_vec_device *d, pa_vec_record *found, double limit) {
  cu_dev *c = dev_of(d); size_t bytes = (size_t)64 << 20, n = bytes / 8; CUdeviceptr x = 0, y = 0;
  push(c);
  int got = cuMemAllocManaged(&x, bytes, CU_MEM_ATTACH_GLOBAL) == CUDA_SUCCESS && cuMemAllocManaged(&y, bytes, CU_MEM_ATTACH_GLOBAL) == CUDA_SUCCESS;
  pop(c);
  if (!got) goto out;
  double *X = (double *)(uintptr_t)x, *Y = (double *)(uintptr_t)y, t0, t1;
  memset(X, 1, bytes); memset(Y, 2, bytes);
  /* by prefetch, each way, and a prefetch of 64 KiB (its fixed part); a driver without cuMemPrefetchAsync_v2 skips them */
  double in_bw = 0, out_bw = 0, lat = 1e9, fresh_bw = 0, renew_lat = 1e9, renew_bw = 0; int renews = 0;
  if (!cuMemPrefetchAsync) goto faults;
  t0 = now_s(); if (cu_prefetch(d, X, bytes, 1) != PA_VEC_OK || cu_wait(d, limit, NULL) != PA_VEC_OK) goto out; t1 = now_s();
  in_bw = (double)bytes / (t1 - t0);
  t0 = now_s(); if (cu_prefetch(d, X, bytes, 0) != PA_VEC_OK || cu_wait(d, limit, NULL) != PA_VEC_OK) goto out; t1 = now_s();
  out_bw = (double)bytes / (t1 - t0);
  for (int k = 0; k < 5; k++) {
    size_t at = (size_t)k << 20; X[at / 8] = 1.0;
    t0 = now_s(); if (cu_prefetch(d, (char *)X + at, 65536, 1) != PA_VEC_OK || cu_wait(d, limit, NULL) != PA_VEC_OK) goto out; t1 = now_s();
    double f = (t1 - t0) - 65536.0 / in_bw; if (f < lat) lat = f;
  }
  /* (V9e) by prefetch, pages that nobody has touched: no contents move, the driver finds the device's pages and clears them */
  for (int k = 0; k < 3; k++) {
    CUdeviceptr z = 0; push(c); int have = cuMemAllocManaged(&z, bytes, CU_MEM_ATTACH_GLOBAL) == CUDA_SUCCESS; pop(c); if (!have) break;
    t0 = now_s(); int good = cu_prefetch(d, (void *)(uintptr_t)z, bytes, 1) == PA_VEC_OK && cu_wait(d, limit, NULL) == PA_VEC_OK; t1 = now_s();
    push(c); cuMemFree(z); pop(c); if (!good) goto out;
    if ((double)bytes / (t1 - t0) > fresh_bw) fresh_bw = (double)bytes / (t1 - t0);
  }
  /* (V9e) by the one call, over pages at home: its fixed part, and its rate */
  renews = !strcmp(pa_vec_get_text(found, "shared.renew", "no"), "yes");
  for (int k = 0; k < 3 && renews; k++) {
    if (cu_prefetch(d, X, bytes, 0) != PA_VEC_OK || cu_wait(d, limit, NULL) != PA_VEC_OK) goto out;
    t0 = now_s(); if (cu_renew(d, X, 65536) != PA_VEC_OK || cu_wait(d, limit, NULL) != PA_VEC_OK) goto out; t1 = now_s(); if (t1 - t0 < renew_lat) renew_lat = t1 - t0;
    t0 = now_s(); if (cu_renew(d, (char *)X + 65536, bytes - 65536) != PA_VEC_OK || cu_wait(d, limit, NULL) != PA_VEC_OK) goto out; t1 = now_s();
    double left = (t1 - t0) - renew_lat, bw = (double)bytes / (left > 1e-9 ? left : 1e-9); if (bw > renew_bw) renew_bw = bw;
  }
  if (renews) for (size_t i = 0; i < n; i++) X[i] = 1.0;   /* (its contents are gone) */
  /* by faults: a kernel over a row that lies on the host (x home, y on the device after a first pass), again resident */
  if (cu_prefetch(d, X, bytes, 0) != PA_VEC_OK || cu_prefetch(d, Y, bytes, 1) != PA_VEC_OK || cu_wait(d, limit, NULL) != PA_VEC_OK) goto out;
faults:
  if (!cuMemPrefetchAsync) {   /* (x written last by the host lies there; y is put on the device by a kernel that writes it) */
    if (managed_launch(d, PA_VEC_REAL, 11, Y, NULL, Y, (int64_t)n, limit) != PA_VEC_OK) goto out;
  }
  t0 = now_s(); if (managed_launch(d, PA_VEC_REAL, 11, X, NULL, Y, (int64_t)n, limit) != PA_VEC_OK) goto out; t1 = now_s();
  double faulted = t1 - t0;
  t0 = now_s(); if (managed_launch(d, PA_VEC_REAL, 11, X, NULL, Y, (int64_t)n, limit) != PA_VEC_OK) goto out; t1 = now_s();
  double resident = t1 - t0, fault_in = faulted > resident ? (double)bytes / (faulted - resident) : 0;
  /* the host's faults: it reads y, which lies on the device */
  volatile double s = 0; t0 = now_s(); for (size_t i = 0; i < n; i += 8) s += Y[i]; t1 = now_s(); (void)s;
  double fault_out = (double)bytes / (t1 - t0);
  /* a first fault: a kernel over 64 KiB that lie on the host */
  double flat = 1e9;
  for (int k = 0; k < 5; k++) {
    char *p = (char *)X + ((size_t)(10 + k) << 20); memset(p, 3, 65536);
    t0 = now_s(); if (managed_launch(d, PA_VEC_REAL, 11, p, NULL, (char *)Y + ((size_t)(10 + k) << 20), 8192, limit) != PA_VEC_OK) goto out; t1 = now_s();
    double f = (t1 - t0) - pa_vec_get_number(found, "rate.launch_lat", 0); if (f < flat) flat = f;
  }
  put(found, "shared.fresh_bw", fresh_bw, PA_VF_MEASURED);
  if (renews) { put(found, "shared.renew_lat", renew_lat, PA_VF_MEASURED); put(found, "shared.renew_bw", renew_bw, PA_VF_MEASURED); }
  put(found, "shared.move_in_bw", in_bw, PA_VF_MEASURED); put(found, "shared.move_out_bw", out_bw, PA_VF_MEASURED);
  if (lat < 1e9) put(found, "shared.move_lat", lat, PA_VF_MEASURED); put(found, "shared.fault_in_bw", fault_in, PA_VF_MEASURED);
  put(found, "shared.fault_out_bw", fault_out, PA_VF_MEASURED); put(found, "shared.fault_lat", flat, PA_VF_MEASURED);
  /* (finding 12) where the fault's fixed cost equals the bytes it moves: the terms the cost model charges shared operands */
  if (flat > 0 && fault_in > 0) { char b[40]; snprintf(b, sizeof b, "%lld", (long long)(flat * fault_in)); pa_vec_set(found, pa_vec_key_index("shared.min_shared"), b, PA_VF_MEASURED); }
out:
  push(c); if (x) cuMemFree(x); if (y) cuMemFree(y); pop(c);
}
static int cu_verify(pa_vec_device *d, pa_vec_record *found, double limit) {
  int st = pa_vec_verify_device(&pa_vec_cuda_backend, d, found, limit, NULL, 0);
  if (st != PA_VEC_OK) return st;
  double lim = limit > 0 ? limit : 60;
  int announced = pa_vec_kinds_of(pa_vec_get_text(&d->rec, "memory.kinds", "")) & PA_VEC_M2;
  if (announced && verify_managed(d, found, lim)) {
    pa_vec_set(found, pa_vec_key_index("memory.kinds"), "M0,M2", PA_VF_VERIFIED);
    pa_vec_set(found, pa_vec_key_index("shared.renew"), verify_renew(d, lim) ? "yes" : "no", PA_VF_VERIFIED);   /* (V9e) */
    measure_managed(d, found, lim);
  } else pa_vec_set(found, pa_vec_key_index("shared.zero"), "no", PA_VF_VERIFIED);
  return PA_VEC_OK;
}

const pa_vec_backend pa_vec_cuda_backend = {
  "cuda", cu_attach, cu_verify, cu_shared_map, cu_shared_unmap, cu_fill, cu_discard, cu_dev_alloc, cu_dev_free,
  cu_copy, cu_prefetch, cu_wait, NULL, cu_detach, cu_report, NULL, cu_launch_, cu_resident, cu_lost,
  .why_none = cu_why_none, .body_prepare = cu_body_prepare, .stays = 1, .own_trim = cu_own_trim, .launch_own = cu_launch_own, .room = cu_room, .copy_at = cu_copy_at,
  .move_home = cu_move_home, .renew = cu_renew, .moved = cu_moved, .look = cu_look, .gone = cu_gone, .body_why = cu_body_why, .steps = cu_steps,
};
