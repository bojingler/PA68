/* pa68vec_opencl.c - the OpenCL backend of the layer of devices (V5; plan/x176_design.md 2 and 4; the interface is
   pa68vec.h's, the model the simulated device, pa68vec_sim.c).

   Loading: `libOpenCL.so.1` (the ICD loader, which finds every vendor's library by its .icd file) through the system
   layer's pa68_sys_load_library, only where the list names `opencl`; the entries it calls are declared here, from the
   OpenCL specification (no header of Khronos's or of a vendor's).  Attaching: every device of every platform with its
   asked record (identity, the UUID of cl_khr_device_uuid or one made of its name, the PCI address by NVIDIA's query,
   the OpenCL C version, the formats as the configuration bits announce them, memory, limits), a context and an
   in-order queue of its own, and the program (pa68vec_kernels.c's text, its options) built: no kernel runs at attach.
   The kernels run first in pa68devices, in a child of the program with a time limit (pa68vecverify.c).

   Memory: M0 only (buffers with copies around each computation; NVIDIA's OpenCL offers coarse buffers alone, which are
   copies kept by the library, P8).  A buffer is a handle of this file (`ocl_buf`): the layer passes it back as an
   operand and never reads it.  The budget is the scheduler's (OpenCL tells no free memory; NVIDIA refuses beyond the
   device's memory rather than evicting, P8): an allocation refused at clCreateBuffer, at the first kernel that uses it
   or at a copy is REFUSED, and the layer has the work done on the host.

   A launch: the flag word filled with 0 (its event is the launch's beginning) and the kernels of the skeleton (the last
   one's event is the launch's end), queued in order and flushed; the launch's own state (`ocl_launch`: its flag word,
   its events, the flag as read) hangs at l->be until the wait that sees it end.  That wait reads the flag word and
   copies a result of memory of its own home (out), by reads that wait: NVIDIA's OpenCL does a read into pageable memory
   within its call, behind everything queued before it, so a read queued at the launch would hold the launch's call for
   as long as a kernel that never ends (measured: the launch's call took the kernel's whole time).  The wait polls the end's event: spinning for the first 300 microseconds (a launch
   of a few commands ends within tens of microseconds, and a sleep costs fifty, the timer's slack), then sleeping, the
   sleeps doubling from 20 microseconds to a millisecond, never beyond the limit the layer gives (no call of the
   driver blocks without a limit).  What the driver says: CL_SUCCESS is OK; -4, -5, -6 and -61 (memory) are REFUSED; any
   other error is BROKEN (the device is set aside for the run, M0 loses nothing: the host holds every value); a launch
   not ended at the limit is LATE, and a device that has had one releases nothing at the end (its queue may never end).

   clSetKernelArg is not safe between threads on one kernel object: a device's mutex holds the arguments and the enqueue
   of a launch together.

   (The review of X176a, F1 to F5.)  The copies go on a second in-order queue of the device's own, the transfer queue, never
   behind another offer's kernels (NVIDIA's OpenCL does a transfer of pageable memory within its call, behind what its
   queue holds): a copy to the device there, the launch's first command waiting for the last such copy by its event; the
   flag word and a result of memory of its own are read with the launch, behind its kernels on its queue, into pinned
   staging buffers of the device's own (a read into pinned memory is queued; one into the program's memory would hold the
   launch's call), whose last event the wait polls within the layer's limit; where no staging can be had, they are read on
   the transfer queue once the launch's end has been seen, by reads that do not block (nothing waits under the device's
   mutex, nothing waits behind a kernel of another offer).  NVIDIA's clReleaseMemObject waits for every kernel the context runs, from whatever queue (a launch's
   flag word released at its wait took all of another offer's 0.84 s kernel on the 4090): the buffers the backend no
   longer needs wait in a list and are released when the last kernel, copy and read queued have been seen ended.  Every command of a launch keeps its event, and the wait reads the status of each: an error of a pass
   that is not the last is the launch's error (OpenCL leaves what follows a failed command to the implementation).  A
   look of the layer at the whole queue (a wait with a vanishing limit) asks the events of the last commands queued, never
   a new marker (NVIDIA's markers are not seen ended for a long while), and is not counted late.  A detach releases what
   was made only where the device never ran nor copied anything: at the program's end what the process holds goes with
   it (a release waits for the queue: spec 8.9). */
#define _GNU_SOURCE
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "pa68vec.h"
#include "pa68vec_pool.h"
#include "pa68vec_steps.h"

extern void *pa68_sys_load_library(const uint8_t *name, size_t len);
extern void *pa68_sys_library_symbol(void *handle, const uint8_t *name, size_t len);
extern const char pa_vec_opencl_text[], pa_vec_opencl_options[], pa_vec_opencl_body_options[];

/* ---- the entries of OpenCL 1.2 it calls, and the numbers of the specification ---- */
typedef int32_t cl_int; typedef uint32_t cl_uint; typedef uint64_t cl_ulong;
static cl_int (*clGetPlatformIDs)(cl_uint, void **, cl_uint *);
static cl_int (*clGetPlatformInfo)(void *, cl_uint, size_t, void *, size_t *);
static cl_int (*clGetDeviceIDs)(void *, cl_ulong, cl_uint, void **, cl_uint *);
static cl_int (*clGetDeviceInfo)(void *, cl_uint, size_t, void *, size_t *);
static void *(*clCreateContext)(const intptr_t *, cl_uint, void *const *, void *, void *, cl_int *);
static void *(*clCreateCommandQueue)(void *, void *, cl_ulong, cl_int *);
static void *(*clCreateProgramWithSource)(void *, cl_uint, const char **, const size_t *, cl_int *);
static cl_int (*clBuildProgram)(void *, cl_uint, void *const *, const char *, void *, void *);
static cl_int (*clGetProgramBuildInfo)(void *, void *, cl_uint, size_t, void *, size_t *);
static void *(*clCreateKernel)(void *, const char *, cl_int *);
static cl_int (*clSetKernelArg)(void *, cl_uint, size_t, const void *);
static cl_int (*clEnqueueNDRangeKernel)(void *, void *, cl_uint, const size_t *, const size_t *, const size_t *, cl_uint, void *const *, void **);
static void *(*clCreateBuffer)(void *, cl_ulong, size_t, void *, cl_int *);
static cl_int (*clEnqueueWriteBuffer)(void *, void *, cl_uint, size_t, size_t, const void *, cl_uint, void *const *, void **);
static cl_int (*clEnqueueReadBuffer)(void *, void *, cl_uint, size_t, size_t, void *, cl_uint, void *const *, void **);
static cl_int (*clEnqueueFillBuffer)(void *, void *, const void *, size_t, size_t, size_t, cl_uint, void *const *, void **);
static cl_int (*clEnqueueMarkerWithWaitList)(void *, cl_uint, void *const *, void **);
static cl_int (*clGetEventInfo)(void *, cl_uint, size_t, void *, size_t *);
static cl_int (*clFlush)(void *);
static cl_int (*clReleaseEvent)(void *), (*clReleaseMemObject)(void *), (*clReleaseKernel)(void *);
static cl_int (*clReleaseProgram)(void *), (*clReleaseCommandQueue)(void *), (*clReleaseContext)(void *), (*clRetainEvent)(void *);
static void *(*clEnqueueMapBuffer)(void *, void *, cl_uint, cl_ulong, size_t, size_t, cl_uint, void *const *, void **, cl_int *);
enum {
  CL_DEVICE_TYPE_CPU = 2, CL_DEVICE_TYPE_GPU = 4,
  CL_DEVICE_TYPE_ = 0x1000, CL_DEVICE_MAX_COMPUTE_UNITS = 0x1002, CL_DEVICE_MAX_WORK_GROUP_SIZE = 0x1004,
  CL_DEVICE_MAX_MEM_ALLOC_SIZE = 0x1010, CL_DEVICE_MEM_BASE_ADDR_ALIGN = 0x1019, CL_DEVICE_SINGLE_FP_CONFIG = 0x101B,
  CL_DEVICE_GLOBAL_MEM_SIZE = 0x101F, CL_DEVICE_LOCAL_MEM_SIZE = 0x1023, CL_DEVICE_NAME = 0x102B, CL_DEVICE_VENDOR = 0x102C,
  CL_DRIVER_VERSION = 0x102D, CL_DEVICE_EXTENSIONS = 0x1030, CL_DEVICE_DOUBLE_FP_CONFIG = 0x1032,
  CL_DEVICE_HOST_UNIFIED_MEMORY = 0x1035, CL_DEVICE_OPENCL_C_VERSION = 0x103D, CL_DEVICE_UUID_KHR = 0x106A,
  CL_DEVICE_WARP_SIZE_NV = 0x4003, CL_DEVICE_KERNEL_EXEC_TIMEOUT_NV = 0x4005, CL_DEVICE_PCI_BUS_ID_NV = 0x4008, CL_DEVICE_PCI_SLOT_ID_NV = 0x4009, CL_DEVICE_PCI_DOMAIN_ID_NV = 0x400A,
  CL_PLATFORM_NAME = 0x0902, CL_CONTEXT_PLATFORM = 0x1084, CL_MEM_READ_WRITE = 1, CL_MEM_ALLOC_HOST_PTR = 16, CL_MAP_READ = 1, CL_MAP_WRITE = 2, CL_PROGRAM_BUILD_LOG = 0x1183,
  CL_EVENT_COMMAND_EXECUTION_STATUS = 0x11D3, CL_COMPLETE = 0, CL_RUNNING = 1,
  CL_FP_DENORM = 1, CL_FP_ROUND_TO_NEAREST = 4, CL_FP_CORRECTLY_ROUNDED_DIVIDE_SQRT = 128,
  CL_DEVICE_NOT_AVAILABLE = -2, CL_CONTEXT_TERMINATED_KHR = -1121, CL_MEM_OBJECT_ALLOCATION_FAILURE = -4, CL_OUT_OF_RESOURCES = -5, CL_OUT_OF_HOST_MEMORY = -6,
  CL_INVALID_BUFFER_SIZE = -61, CL_SUCCESS_ = 0,
};
#define WG 256           /* the work-group of every kernel; the tree's nodes hold at most 2 WG elements */
#define NODE (2 * WG)
#define GRID_MAX ((size_t)WG << 16)

static void *lib;        /* the ICD loader, once loaded (never unloaded: a driver's threads may outlive a detach) */
static pthread_mutex_t lib_mu = PTHREAD_MUTEX_INITIALIZER;
static int lib_state;    /* 0 not tried, 1 loaded, -1 not loadable */
static void *sym(const char *n) { return pa68_sys_library_symbol(lib, (const uint8_t *)n, strlen(n)); }
static int load(void) {
  pthread_mutex_lock(&lib_mu);
  if (lib_state == 0) {
    lib = pa68_sys_load_library((const uint8_t *)"libOpenCL.so.1", 14);
    lib_state = -1;
    if (lib) {
#define S(n) if (!(*(void **)&n = sym(#n))) goto missing;
      S(clGetPlatformIDs) S(clGetPlatformInfo) S(clGetDeviceIDs) S(clGetDeviceInfo) S(clCreateContext) S(clCreateCommandQueue)
      S(clCreateProgramWithSource) S(clBuildProgram) S(clGetProgramBuildInfo) S(clCreateKernel) S(clSetKernelArg)
      S(clEnqueueNDRangeKernel) S(clCreateBuffer) S(clEnqueueWriteBuffer) S(clEnqueueReadBuffer) S(clEnqueueFillBuffer)
      S(clEnqueueMarkerWithWaitList) S(clGetEventInfo) S(clFlush) S(clReleaseEvent) S(clReleaseMemObject) S(clReleaseKernel)
      S(clReleaseProgram) S(clReleaseCommandQueue) S(clReleaseContext) S(clRetainEvent) S(clEnqueueMapBuffer)
#undef S
      lib_state = 1;
    }
  }
missing:
  pthread_mutex_unlock(&lib_mu);
  return lib_state == 1;
}

/* ---- a device ---- */
enum { K_REAL, K_INT, K_WIDEN, K_ENTIER, K_TREE_REAL, K_TREE_INT, K_V32, K_ROUNDS, K_N };
static const char *const kernel_names[K_N] = { "pa_real_op", "pa_int_op", "pa_widen", "pa_entier", "pa_tree_real", "pa_tree_int", "pa_v32", "pa_rounds" };
typedef struct {
  pa_vec_device *rec;            /* (the first word: the layer moves records and says so here) */
  _Atomic int used;
  void *platform, *device, *context, *queue, *xqueue, *program, *kernel[K_N];   /* xqueue: the transfers */
  pthread_mutex_t mu;            /* a launch's arguments and its enqueue */
  pthread_mutex_t emu;           /* the events of the last commands queued (each retained here) */
  void *last_kernel, *last_write, *last_read;
  pthread_mutex_t lmu; void **later; int nlater, caplater;   /* buffers released when the queues are idle (below) */
  pthread_mutex_t smu; struct ocl_stage *stage; int nstage;   /* pinned staging of the launches' reads (below) */
  _Atomic int troubled, lost;    /* a launch was late or the device broke: nothing is released at its detach */
  _Atomic int unflushed;         /* (V9a) a flush was refused: what stands in the queues runs only when one is taken (flush_again) */
  double built_ms;
  _Atomic long launches, flagged, copies, refused, broken, late_seen;
  /* (V7c) the programs of the bodies' texts: one an entry, built at its first launch (state 1 while one is built: its other
     callers wait on bcv, parked by the layer; 2 built, 3 refused); bmu is held only to read or change a state, never over a
     build, and never with mu */
  pthread_mutex_t bmu; pthread_cond_t bcv;
  struct ocl_body { const pa_vecbody *e; int state, waited; double since; void *program, *kernel; char why[160], said[160]; } *body; int nbody, capbody;   /* (grows by doubling) */
  double body_ms; _Atomic long body_launches, body_nomem, body_busy;
  pa_pool pool;                  /* (V9a) memory of the device's own: the layer's buffers, the sums' scratch, the flags and the bodies' marks */
  pa_steps steps;                /* how far the launches' queue has come */
  _Atomic int making;            /* a body's text is built, with mu held: who only wants to give something back does not wait for that */
} ocl_dev;
#define OCL_DEVICES 16
static ocl_dev devs[OCL_DEVICES];
static ocl_dev *dev_of(pa_vec_device *d) { return (ocl_dev *)d->backend_device; }
static int step_over(void *dev, void *ev);
static void step_drop(void *dev, void *ev);
typedef struct { void *mem; size_t bytes; } ocl_buf;   /* memory of a device's own (M0), as the layer holds it */
#define OCL_PASSES 8
/* pinned host memory (a buffer of CL_MEM_ALLOC_HOST_PTR, mapped once): NVIDIA's OpenCL does a read into the program's
   (pageable) memory within its call, behind what its queue holds, and one into pinned memory is the copy engine's and is
   queued; so a launch's flag word and result are read into staging with the launch, behind its kernels on its queue */
typedef struct ocl_stage { void *mem; unsigned char *ptr; size_t size; int taken; } ocl_stage;   /* taken by a launch */
#define OCL_STAGES 64
typedef struct { void *begin, *head, *end, *flag_read, *flag_mem, *reads, *marks; void *pass[OCL_PASSES]; int npass, step[2]; void *scratch[2]; int fresh; int32_t flag; ocl_stage *stg; size_t flag_at; } ocl_launch;   /* a launch's own state, at l->be */

static double now_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
/* of the codes in the OpenCL specification's Appendix F, "Error Codes" (registry.khronos.org/OpenCL/specs/3.0-unified/html/OpenCL_API.html#error_codes), two say that nothing
   more can be done there: the device is not available, the context has been terminated (cl_khr_terminate_context).  Nothing of the program's lies with the device: it is set aside */
static int answer(cl_int e) {   /* what the driver's error tells the layer */
  if (e == CL_SUCCESS_) return PA_VEC_OK;
  if (e == CL_DEVICE_NOT_AVAILABLE || e == CL_CONTEXT_TERMINATED_KHR) return PA_VEC_LOST;
  if (e == CL_MEM_OBJECT_ALLOCATION_FAILURE || e == CL_OUT_OF_RESOURCES || e == CL_OUT_OF_HOST_MEMORY || e == CL_INVALID_BUFFER_SIZE) return PA_VEC_REFUSED;
  return PA_VEC_BROKEN;
}

/* ---- every answer of the driver is heard ----
   A driver tells of a lost device at the call that comes next, and that may be one whose caller wanted memory, an event or a release, and makes a NULL or a refusal
   of the answer.  The host would then compute from rows that lay with the device alone.  So from here on the names of the driver's calls are these: each hands its
   answer to `heard', which notes a loss, whatever the caller makes of it, and names the device it is for, o.  The layer looks at what was noted where a computation
   ends (gone).  tests/tools/heard-check.py holds that no call is made otherwise */
static cl_int heard(ocl_dev *o, cl_int e) {
  if (answer(e) == PA_VEC_LOST) { atomic_store(&o->lost, 1); atomic_store(&o->troubled, 1); }
  return e;
}
static void *heard_at(ocl_dev *o, void *made, const cl_int *e) { heard(o, *e); return made; }   /* (a call that yields what it made answers through its last argument) */
#define clBuildProgram(...) heard(o, (clBuildProgram)(__VA_ARGS__))
#define clGetProgramBuildInfo(...) heard(o, (clGetProgramBuildInfo)(__VA_ARGS__))
#define clEnqueueNDRangeKernel(...) heard(o, (clEnqueueNDRangeKernel)(__VA_ARGS__))
#define clEnqueueWriteBuffer(...) heard(o, (clEnqueueWriteBuffer)(__VA_ARGS__))
#define clEnqueueReadBuffer(...) heard(o, (clEnqueueReadBuffer)(__VA_ARGS__))
#define clEnqueueFillBuffer(...) heard(o, (clEnqueueFillBuffer)(__VA_ARGS__))
#define clEnqueueMarkerWithWaitList(...) heard(o, (clEnqueueMarkerWithWaitList)(__VA_ARGS__))
#define clGetEventInfo(...) heard(o, (clGetEventInfo)(__VA_ARGS__))
#define clFlush(...) heard(o, (clFlush)(__VA_ARGS__))
#define clReleaseEvent(...) heard(o, (clReleaseEvent)(__VA_ARGS__))
#define clReleaseMemObject(...) heard(o, (clReleaseMemObject)(__VA_ARGS__))
#define clReleaseKernel(...) heard(o, (clReleaseKernel)(__VA_ARGS__))
#define clReleaseProgram(...) heard(o, (clReleaseProgram)(__VA_ARGS__))
#define clReleaseCommandQueue(...) heard(o, (clReleaseCommandQueue)(__VA_ARGS__))
#define clReleaseContext(...) heard(o, (clReleaseContext)(__VA_ARGS__))
#define clRetainEvent(...) heard(o, (clRetainEvent)(__VA_ARGS__))
#define clCreateContext(p, n, d, f, u, e) heard_at(o, (clCreateContext)(p, n, d, f, u, e), e)
#define clCreateCommandQueue(c, d, p, e) heard_at(o, (clCreateCommandQueue)(c, d, p, e), e)
#define clCreateProgramWithSource(c, n, t, l, e) heard_at(o, (clCreateProgramWithSource)(c, n, t, l, e), e)
#define clCreateKernel(p, n, e) heard_at(o, (clCreateKernel)(p, n, e), e)
#define clCreateBuffer(c, f, n, h, e) heard_at(o, (clCreateBuffer)(c, f, n, h, e), e)
#define clEnqueueMapBuffer(q, m, w, f, a, n, k, l, v, e) heard_at(o, (clEnqueueMapBuffer)(q, m, w, f, a, n, k, l, v, e), e)

/* ---- attaching (entry 1): every device of every platform, each with a context, a queue and the program ---- */
static uint64_t fnv(const char *s, uint64_t h) { for (; *s; s++) { h ^= (unsigned char)*s; h *= 1099511628211ull; } return h; }
static void info_text(void *dev, cl_uint what, char *out, size_t cap) {
  out[0] = 0; size_t n = 0;
  if (clGetDeviceInfo(dev, what, cap - 1, out, &n) != 0) out[0] = 0; else out[n < cap ? n : cap - 1] = 0;
  size_t l = strlen(out); while (l > 0 && (out[l - 1] == ' ' || out[l - 1] == '\n')) out[--l] = 0;
}
static cl_ulong info_ulong(void *dev, cl_uint what) { cl_ulong v = 0; return clGetDeviceInfo(dev, what, sizeof v, &v, NULL) == 0 ? v : 0; }
static cl_uint info_uint(void *dev, cl_uint what) { cl_uint v = 0; return clGetDeviceInfo(dev, what, sizeof v, &v, NULL) == 0 ? v : 0; }
static void set(pa_vec_record *r, const char *key, const char *v) {   /* asked; a text longer than a value holds is cut */
  char c[PA_VEC_VALUE]; snprintf(c, sizeof c, "%s", v); pa_vec_set(r, pa_vec_key_index(key), c, PA_VF_ASKED);
}
static void set_num(pa_vec_record *r, const char *key, double v) { char b[40]; snprintf(b, sizeof b, "%.9g", v); set(r, key, b); }
static void set_size(pa_vec_record *r, const char *key, uint64_t v) { char b[40]; snprintf(b, sizeof b, "%llu", (unsigned long long)v); set(r, key, b); }
/* the backend's version: its own number and a hash of its program (text and options) and of the verification with its loops, so that facts verified with other
   kernels, or by other texts of the compiler's, are never taken (pa68vec.c, same_versions) */
#ifndef PA_VEC_LOOPS
#error "PA_VEC_LOOPS: the hash of the loops that a verification runs ($(RT)/vecloops.sum), which the Makefile gives"
#endif
static const char *backend_version(void) {
  static char v[40];
  if (!v[0]) snprintf(v, sizeof v, "opencl 1 %016llx", (unsigned long long)fnv(PA_VEC_LOOPS, fnv(pa_vec_opencl_options, fnv(pa_vec_opencl_text, 1469598103934665603ull))));
  return v;
}
static void ask(ocl_dev *o, pa_vec_device *d, int ordinal, const char *platform_name) {
  pa_vec_record *r = &d->rec; char b[1024];
  info_text(o->device, CL_DEVICE_NAME, b, sizeof b); set(r, "name", b[0] ? b : "an OpenCL device");
  info_text(o->device, CL_DEVICE_VENDOR, b, sizeof b); if (b[0]) set(r, "vendor", b);
  cl_ulong type = info_ulong(o->device, CL_DEVICE_TYPE_);
  set(r, "kind", type & CL_DEVICE_TYPE_GPU ? "gpu" : type & CL_DEVICE_TYPE_CPU ? "cpu" : "accelerator");
  int unified = info_uint(o->device, CL_DEVICE_HOST_UNIFIED_MEMORY) != 0;
  set(r, "integrated", unified ? "yes" : "no");
  char ext[8192]; info_text(o->device, CL_DEVICE_EXTENSIONS, ext, sizeof ext);
  unsigned char u[16]; char hex[40];
  if (strstr(ext, "cl_khr_device_uuid") && clGetDeviceInfo(o->device, CL_DEVICE_UUID_KHR, 16, u, NULL) == 0) {
    for (int i = 0; i < 16; i++) snprintf(hex + 2 * i, 3, "%02x", u[i]);
  } else {   /* (no UUID announced: one made of what the device says of itself and its place) */
    char name[256], drv[256]; info_text(o->device, CL_DEVICE_NAME, name, sizeof name); info_text(o->device, CL_DRIVER_VERSION, drv, sizeof drv);
    uint64_t h = fnv(drv, fnv(name, fnv(platform_name, 1469598103934665603ull)));
    snprintf(hex, sizeof hex, "%016llx%016llx", (unsigned long long)h, (unsigned long long)(0x4f434c00ull + (uint64_t)ordinal));
  }
  set(r, "uuid", hex);
  if (strstr(ext, "cl_nv_device_attribute_query")) {
    cl_uint bus = info_uint(o->device, CL_DEVICE_PCI_BUS_ID_NV), slot = info_uint(o->device, CL_DEVICE_PCI_SLOT_ID_NV), dom = info_uint(o->device, CL_DEVICE_PCI_DOMAIN_ID_NV);
    snprintf(b, sizeof b, "%04x:%02x:%02x.%x", dom, bus, slot >> 3, slot & 7); set(r, "pci", b);
    cl_uint warp = info_uint(o->device, CL_DEVICE_WARP_SIZE_NV); if (warp) set_num(r, "limits.sub_group", warp);
    if (info_uint(o->device, CL_DEVICE_KERNEL_EXEC_TIMEOUT_NV)) set_num(r, "limits.launch_time", 1);   /* (V9a) as rt/c/pa68vec_cuda.c */
  }
  info_text(o->device, CL_DRIVER_VERSION, b, sizeof b); set(r, "driver.version", b);
  set(r, "backend.version", backend_version());
  info_text(o->device, CL_DEVICE_OPENCL_C_VERSION, b, sizeof b);
  const char *cv = strstr(b, "OpenCL C "); set(r, "code.opencl_c", cv ? cv + 9 : b);
  set(r, "code.spirv", strstr(ext, "cl_khr_il_program") ? "yes" : "no");
  cl_ulong sf = info_ulong(o->device, CL_DEVICE_SINGLE_FP_CONFIG), df = info_ulong(o->device, CL_DEVICE_DOUBLE_FP_CONFIG);
  set(r, "binary32.denormals", sf & CL_FP_DENORM ? "yes" : "no");
  set(r, "binary32.round", sf & CL_FP_ROUND_TO_NEAREST ? "nearest" : "other");
  set(r, "binary32.div", sf & CL_FP_CORRECTLY_ROUNDED_DIVIDE_SQRT ? "correct" : "approximate");
  set(r, "binary32.sqrt", sf & CL_FP_CORRECTLY_ROUNDED_DIVIDE_SQRT ? "correct" : "approximate");
  set(r, "binary32.contract", "no");   /* (FP_CONTRACT OFF in every text: the verification finds whether it holds) */
  set(r, "binary64", strstr(ext, "cl_khr_fp64") && df ? "native" : "none");
  set(r, "int128", "none"); set(r, "fp8", "no"); set(r, "fp4", "no");
  cl_ulong total = info_ulong(o->device, CL_DEVICE_GLOBAL_MEM_SIZE);
  set_size(r, "memory.total", total); set_size(r, "memory.free", total);   /* (OpenCL tells no free memory) */
  set_size(r, "memory.largest", info_ulong(o->device, CL_DEVICE_MAX_MEM_ALLOC_SIZE));
  set(r, "memory.kinds", "M0");
  set(r, "memory.unified", "no");   /* (the layer copies for every OpenCL device, also one that shares the host's memory: M0 alone is built) */
  set_size(r, "memory.align", info_uint(o->device, CL_DEVICE_MEM_BASE_ADDR_ALIGN) / 8);
  set_num(r, "limits.compute_units", info_uint(o->device, CL_DEVICE_MAX_COMPUTE_UNITS));
  set_num(r, "limits.work_group", (double)(cl_ulong)info_ulong(o->device, CL_DEVICE_MAX_WORK_GROUP_SIZE));
  (void)ordinal;
}
static ocl_dev *slot_take(void) {
  for (int k = 0; k < OCL_DEVICES; k++) { int z = 0; if (atomic_compare_exchange_strong(&devs[k].used, &z, 2)) return &devs[k]; }
  return NULL;
}
/* the context, the queue, the program and its kernels; a reason where one of them could not be had */
static const char *make(ocl_dev *o) {
  cl_int e = 0;
  free(o->body); o->body = NULL; o->nbody = o->capbody = 0; o->body_ms = 0; atomic_store(&o->body_nomem, 0); atomic_store(&o->body_busy, 0);   /* (V7c: a slot used before keeps no body's program) */
  intptr_t props[] = { CL_CONTEXT_PLATFORM, (intptr_t)o->platform, 0 };
  o->context = clCreateContext(props, 1, &o->device, NULL, NULL, &e);
  if (!o->context || e) return "no context could be made";
  o->queue = clCreateCommandQueue(o->context, o->device, 0, &e);
  if (!o->queue || e) return "no queue could be made";
  o->xqueue = clCreateCommandQueue(o->context, o->device, 0, &e);
  if (!o->xqueue || e) return "no queue could be made";
  const char *text = pa_vec_opencl_text; size_t len = strlen(text);
  double t0 = now_s();
  o->program = clCreateProgramWithSource(o->context, 1, &text, &len, &e);
  if (!o->program || e) return "its program could not be made";
  e = clBuildProgram(o->program, 1, &o->device, pa_vec_opencl_options, NULL, NULL);
  o->built_ms = (now_s() - t0) * 1e3;
  if (e) {
    static char why[160]; char log[2048] = ""; size_t n = 0;
    clGetProgramBuildInfo(o->program, o->device, CL_PROGRAM_BUILD_LOG, sizeof log - 1, log, &n); log[n < sizeof log ? n : sizeof log - 1] = 0;
    for (char *c = log; *c; c++) if (*c == '\n') *c = ' ';
    snprintf(why, sizeof why, "its program did not build (%d): %.100s", e, log);
    return why;
  }
  for (int k = 0; k < K_N; k++) { o->kernel[k] = clCreateKernel(o->program, kernel_names[k], &e); if (!o->kernel[k] || e) return "a kernel of its program is missing"; }
  return NULL;
}
static void unmake(ocl_dev *o) {   /* releases what was made (the buffers, the kernels, the program, the queues, the context) */
  for (int i = 0; i < o->nlater; i++) clReleaseMemObject(o->later[i]);   /* (nothing ran on this device: nothing waits) */
  free(o->later); o->later = NULL; o->nlater = o->caplater = 0;
  for (int i = 0; o->stage && i < o->nstage; i++) clReleaseMemObject(o->stage[i].mem);
  free(o->stage); o->stage = NULL; o->nstage = 0;
  for (int i = 0; i < o->pool.n; i++) clReleaseMemObject(o->pool.b[i].h);
  free(o->pool.b); o->pool.b = NULL; o->pool.n = o->pool.cap = 0;
  for (int k = 0; k < K_N; k++) if (o->kernel[k]) clReleaseKernel(o->kernel[k]);
  if (o->program) clReleaseProgram(o->program);
  if (o->queue) clReleaseCommandQueue(o->queue);
  if (o->xqueue) clReleaseCommandQueue(o->xqueue);
  if (o->context) clReleaseContext(o->context);
  memset(o->kernel, 0, sizeof o->kernel); o->program = o->queue = o->xqueue = o->context = NULL;
}
static int ocl_attach(const char *selector, pa_vec_device *out, int max, int *found) {
  (void)selector; *found = 0; int beyond = 0;
  if (!load()) return PA_VEC_BROKEN;   /* (C0b: the library does not load) */
  void *ps[16]; cl_uint np = 0;
  if (clGetPlatformIDs(16, ps, &np) != 0 || np == 0) return PA_VEC_BROKEN;
  int ordinal = 0;
  for (cl_uint p = 0; p < np && p < 16; p++) {
    char pname[256] = ""; size_t n = 0;
    if (clGetPlatformInfo(ps[p], CL_PLATFORM_NAME, sizeof pname - 1, pname, &n) == 0) pname[n < sizeof pname ? n : sizeof pname - 1] = 0;
    void *ds[16]; cl_uint nd = 0;
    if (clGetDeviceIDs(ps[p], (cl_ulong)0xFFFFFFFFu, 16, ds, &nd) != 0) continue;
    for (cl_uint k = 0; k < nd; k++, ordinal++) {
      if (*found == max || k >= 16) { beyond++; continue; }
      ocl_dev *o = slot_take(); if (!o) return *found > 0 ? PA_VEC_OK : PA_VEC_BROKEN;
      memset((char *)o + offsetof(ocl_dev, platform), 0, sizeof *o - offsetof(ocl_dev, platform));
      pthread_mutex_init(&o->mu, NULL); pthread_mutex_init(&o->emu, NULL);
      pthread_mutex_init(&o->lmu, NULL); o->later = NULL; o->nlater = o->caplater = 0; pool_init(&o->pool); steps_init(&o->steps, step_over, step_drop);
      pthread_mutex_init(&o->bmu, NULL); pa_vec_cond_init(&o->bcv);
      pthread_mutex_init(&o->smu, NULL); o->stage = NULL; o->nstage = 0;
      o->platform = ps[p]; o->device = ds[k];
      pa_vec_device *d = &out[*found]; memset(d, 0, sizeof *d);
      strcpy(d->library, "opencl"); d->ordinal = ordinal; d->backend_device = o; o->rec = d;
      ask(o, d, ordinal, pname);
      atomic_store(&o->used, 1);
      (*found)++;
      if (strcmp(pa_vec_get_text(&d->rec, "binary64", "none"), "native") != 0) { d->set_aside = 1; snprintf(d->why, sizeof d->why, "it has no binary64 (cl_khr_fp64)"); continue; }
      const char *why = make(o);
      if (why) { d->set_aside = 1; snprintf(d->why, sizeof d->why, "%s", why); unmake(o); }
    }
  }
  if (*found == max) *found += beyond;   /* (the caller says that these are passed over) */
  return *found > 0 ? PA_VEC_OK : PA_VEC_BROKEN;
}

/* (V9a, the second look) A command only stands in its queue until the queue is flushed, and a flush may be refused as anything else.  So: whatever is
   put into a queue is flushed at once, also where the command behind it was refused; the event of the last of it is kept (last_kernel, last_write,
   last_read), whatever became of the launch it belongs to; and a flush that was refused is made again by whoever asks whether anything runs.  A launch
   refused at its kernel left the fills before it unflushed and unknown: nothing ran, by the events, its blocks served the next launch, and that one's
   flush let the old fill run over the row copied there */
static cl_int flush_queue(ocl_dev *o, void *queue) { cl_int e = clFlush(queue); if (e) atomic_store(&o->unflushed, 1); return e; }
static int flush_again(ocl_dev *o) {   /* whether everything queued is flushed */
  if (atomic_load(&o->unflushed) && atomic_exchange(&o->unflushed, 0)) { cl_int a = clFlush(o->queue), b = clFlush(o->xqueue); if (a || b) atomic_store(&o->unflushed, 1); }
  return !atomic_load(&o->unflushed);
}
/* the event of the last command of a kind (retained here; the one before released) */
static cl_int status_of(ocl_dev *o, void *ev) { cl_int s = -1; cl_int e = clGetEventInfo(ev, CL_EVENT_COMMAND_EXECUTION_STATUS, sizeof s, &s, NULL); return e ? e : heard(o, s); }
/* ---- how far the device has come (pa68vec_steps.h) ---- */
static int step_over(void *dev, void *ev) { ocl_dev *o = dev; return status_of(o, ev) <= CL_COMPLETE; }
static void step_drop(void *dev, void *ev) { ocl_dev *o = dev; clReleaseEvent(ev); }
static long ocl_steps(pa_vec_device *d, int homes) { ocl_dev *o = dev_of(d); return steps_passed(&o->steps, o, homes); }
static void step_behind(ocl_dev *o, void *ev) {   /* a copy was queued: its event, retained.  No place: it is not counted */
  pthread_mutex_lock(&o->steps.mu); pa_step *s = ev ? steps_own(&o->steps, o) : NULL;
  if (s) { clRetainEvent(ev); *s = (pa_step){ ev, 1, OF_LAUNCHES }; }
  pthread_mutex_unlock(&o->steps.mu);
}
static void keep_last(ocl_dev *o, void **slot, void *ev) {
  if (!ev) return;
  clRetainEvent(ev);
  pthread_mutex_lock(&o->emu); void *old = *slot; *slot = ev; pthread_mutex_unlock(&o->emu);
  if (old) clReleaseEvent(old);
}
static void *take_last(ocl_dev *o, void **slot) {   /* retained for the caller, or NULL */
  pthread_mutex_lock(&o->emu); void *ev = *slot; if (ev) clRetainEvent(ev); pthread_mutex_unlock(&o->emu);
  return ev;
}
/* buffers released only when both queues have been seen idle: NVIDIA's clReleaseMemObject waits for every kernel the
   context runs (measured on the 4090: the release of a launch's flag word took 0.84 s behind another offer's kernel), as
   cuMemFree does; OpenCL lets a release come at any time, so the backend keeps them until nothing runs */
static void later_release(ocl_dev *o, void *m) {
  if (!m) return;
  pthread_mutex_lock(&o->lmu);
  if (o->nlater == o->caplater) { int cap = o->caplater ? 2 * o->caplater : 64; void **t = realloc(o->later, (size_t)cap * sizeof *t); if (t) { o->later = t; o->caplater = cap; } }
  if (o->nlater < o->caplater) o->later[o->nlater++] = m;   /* (no room: kept for the run) */
  pthread_mutex_unlock(&o->lmu);
}
static int ended(ocl_dev *o, void *ev) { return !ev || status_of(o, ev) <= 0; }   /* (complete, or ended by an error) */
/* (mu held: nothing is queued meanwhile) where the last kernel, copy and read queued have ended, both queues are idle and
   the buffers that waited are released: the release then waits for nothing */
static int nothing_runs(ocl_dev *o) {   /* (where a flush was refused something runs, until a launch or a wait for everything has made it again) */
  void *ev[3] = { take_last(o, &o->last_kernel), take_last(o, &o->last_write), take_last(o, &o->last_read) };
  int idle = ended(o, ev[0]) && ended(o, ev[1]) && ended(o, ev[2]);
  for (int i = 0; i < 3; i++) if (ev[i]) clReleaseEvent(ev[i]);
  return idle;
}
static void give_back_idle(ocl_dev *o) {
  pthread_mutex_lock(&o->lmu); int n = o->nlater; pthread_mutex_unlock(&o->lmu);
  if (!n || !nothing_runs(o)) return;
  pthread_mutex_lock(&o->lmu); void **l = o->later; n = o->nlater; o->later = NULL; o->nlater = o->caplater = 0; pthread_mutex_unlock(&o->lmu);
  for (int i = 0; i < n; i++) clReleaseMemObject(l[i]);
  free(l);
}

/* (V9a) the pool's two calls of the driver: a buffer, and buffers back where nothing runs (mu held from the look to the last release) */
static void *own_get(void *dev, size_t bytes) {
  ocl_dev *o = dev; cl_int e = 0; void *m = clCreateBuffer(o->context, CL_MEM_READ_WRITE, bytes, NULL, &e);
  return m && !e ? m : NULL;
}
static int own_release(void *dev, void **h, int n) {
  ocl_dev *o = dev; if (atomic_load(&o->making)) return 0;
  pthread_mutex_lock(&o->mu); int idle = nothing_runs(o);
  for (int i = 0; idle && i < n; i++) clReleaseMemObject(h[i]);
  pthread_mutex_unlock(&o->mu); return idle;
}
static const pa_pool_ops own_ops = { own_get, own_release };
static void *own_take(ocl_dev *o, size_t bytes, int *fresh) { return pool_take(&o->pool, &own_ops, o->rec, o, bytes, fresh); }
static int64_t ocl_own_trim(pa_vec_device *d) { ocl_dev *o = dev_of(d); return pool_trim(&o->pool, &own_ops, o, 0); }

/* (mu held) a staging buffer of at least n bytes not in use, else a new one, else NULL (the reads are then made on the
   transfer queue behind the launch's end, into the program's memory); a buffer is in use from its launch to the wait that
   has seen the launch's reads end.  (V9a) Where the launch was refused behind a read it is free at once: every read into it stands in the launches'
   queue, in order, and is over before the next launch's */
static ocl_stage *stage_take(ocl_dev *o, size_t n) {
  pthread_mutex_lock(&o->smu);
  if (!o->stage) o->stage = calloc(OCL_STAGES, sizeof *o->stage);
  ocl_stage *best = NULL;
  for (int i = 0; o->stage && i < o->nstage; i++) {
    ocl_stage *g = &o->stage[i];
    if (g->taken) continue;
    if (g->size >= n && (!best || g->size < best->size)) best = g;
  }
  if (!best && o->stage && o->nstage < OCL_STAGES) {
    size_t sz = 4096; while (sz < n) sz *= 2;
    cl_int e = 0; void *m = clCreateBuffer(o->context, CL_MEM_READ_WRITE | CL_MEM_ALLOC_HOST_PTR, sz, NULL, &e);
    if (m && !e) {
      void *ptr = clEnqueueMapBuffer(o->xqueue, m, 1, CL_MAP_READ | CL_MAP_WRITE, 0, sz, 0, NULL, NULL, &e);
      if (ptr && !e) { best = &o->stage[o->nstage++]; *best = (ocl_stage){ m, ptr, sz, 0 }; }
      else later_release(o, m);
    } else if (m) later_release(o, m);
  }
  if (best) best->taken = 1;
  pthread_mutex_unlock(&o->smu);
  return best;
}
static void stage_give(ocl_dev *o, ocl_stage *g) {   /* (its reads have ended and what they read is taken) */
  if (!g) return;
  pthread_mutex_lock(&o->smu); g->taken = 0; pthread_mutex_unlock(&o->smu);
}

/* ---- memory of its own (entries 7 to 9) ---- */
static void *ocl_dev_alloc(pa_vec_device *d, size_t bytes) {
  ocl_dev *o = dev_of(d);
  ocl_buf *b = malloc(sizeof *b); if (!b) return NULL;
  b->mem = own_take(o, bytes, NULL); b->bytes = bytes;
  if (!b->mem) { free(b); atomic_fetch_add(&o->refused, 1); return NULL; }
  return b;
}
static void ocl_dev_free(pa_vec_device *d, void *p) {   /* (the layer gives back what the device has ended with; behind collections too) */
  if (!p) return;
  ocl_buf *b = p; pool_give(&dev_of(d)->pool, b->mem, POOL_FREE, 0); free(b);
}
static int copied(ocl_dev *o, cl_int e, void *ev) {   /* what a copy's call answers, counted */
  if (ev) clReleaseEvent(ev);
  int r = answer(e);
  if (r == PA_VEC_OK) atomic_fetch_add(&o->copies, 1); else if (r == PA_VEC_REFUSED) atomic_fetch_add(&o->refused, 1); else atomic_store(&o->troubled, 1);
  return r;
}
/* to the device, from the buffer's byte at on: on the transfer queue, behind no kernel; the launch waits for it by its event */
static int ocl_copy_at(pa_vec_device *d, void *buf, size_t at, const void *src, size_t n) {
  ocl_dev *o = dev_of(d); void *ev = NULL;
  pthread_mutex_lock(&o->mu);   /* (a release of give_back_idle waits for nothing queued behind its look) */
  cl_int e = clEnqueueWriteBuffer(o->xqueue, ((ocl_buf *)buf)->mem, 0, at, n, src, 0, NULL, &ev);
  if (!e) { keep_last(o, &o->last_write, ev); step_behind(o, ev); flush_queue(o, o->xqueue); }   /* (a flush refused is the launch's affair, which makes it again) */
  pthread_mutex_unlock(&o->mu);
  return copied(o, e, ev);
}
static int ocl_copy(pa_vec_device *d, void *dst, const void *src, size_t n, int to_device) {
  if (to_device) return ocl_copy_at(d, dst, 0, src, n);
  ocl_dev *o = dev_of(d); void *ev = NULL, *k = take_last(o, &o->last_kernel);   /* (the layer copies home only through a launch; pa68vecverify.c here, alone on the device, behind its kernels) */
  cl_int e = clEnqueueReadBuffer(o->xqueue, ((const ocl_buf *)src)->mem, 1, 0, n, dst, k ? 1 : 0, k ? &k : NULL, &ev);
  if (k) clReleaseEvent(k);
  return copied(o, e, ev);
}

/* ---- a launch (entry 16) ---- */
static cl_int arg(void *k, cl_uint i, size_t n, const void *v) { return clSetKernelArg(k, i, n, v); }
static cl_int argmem(void *k, cl_uint i, const void *handle) { void *m = handle ? ((const ocl_buf *)handle)->mem : NULL; return clSetKernelArg(k, i, sizeof m, &m); }
static cl_int run(ocl_dev *o, void *k, size_t items, void **ev) {
  size_t g = (items + WG - 1) / WG * WG, l = WG;
  if (g > GRID_MAX) g = GRID_MAX;
  if (g == 0) g = WG;
  return clEnqueueNDRangeKernel(o->queue, k, 1, NULL, &g, &l, 0, NULL, ev);
}
/* the depth of the tree over n elements whose nodes hold at most NODE elements: the largest node of depth L holds
   ceil (n / 2^L) */
static int depth_of(int64_t n) { int L = 0; while (((n - 1) >> L) + 1 > NODE) L++; return L; }
static int64_t ocl_launch_own(int skeleton, int64_t n) {   /* (V9a) the flag word, the marks, a sum's roots of its two first passes */
  int L1 = skeleton == PA_VEC_TREE_SUM ? depth_of(n) : 0, L2 = L1 > 0 ? depth_of((int64_t)1 << L1) : 0; size_t up = 255;
  return (int64_t)(256 + (skeleton == PA_VEC_BODY ? (PA_VECBODY_MARK_BYTES + up) & ~up : 0) + (L1 > 0 ? (((size_t)8 << L1) + up) & ~up : 0) + (L2 > 0 ? (((size_t)8 << L2) + up) & ~up : 0));
}
/* the passes of the tree: over x (from off on, n elements) into the roots of depth L, then over the roots, until the
   final pass's root goes to r; the final kernel's event in *ev */
static cl_int tree(ocl_dev *o, ocl_launch *st, int integral, void *x, int64_t off, int64_t n, void *r, int checks, void *flag, void **ev) {
  void *k = o->kernel[integral ? K_TREE_INT : K_TREE_REAL];
  void *in = x; int64_t at = off; cl_int e = 0; int which = 0;
  for (;;) {
    int L = depth_of(n), final = L == 0;
    void *roots = r;
    if (!final && !(roots = st->scratch[which])) { e = CL_OUT_OF_RESOURCES; break; }   /* (V9a: taken before the launch) */
    cl_int L32 = L;
    e = clSetKernelArg(k, 0, sizeof in, &in);
    if (!e) e = arg(k, 1, 8, &at);
    if (!e) e = arg(k, 2, 8, &n);
    if (!e) e = arg(k, 3, 4, &L32);
    if (!e) e = clSetKernelArg(k, 4, sizeof roots, &roots);
    if (!e) e = arg(k, 5, 4, &final);
    if (!e) e = arg(k, 6, 4, &checks);
    if (!e) e = clSetKernelArg(k, 7, sizeof flag, &flag);
    if (!e) e = arg(k, 8, (size_t)NODE / 2 * 8, NULL);   /* (the local row of a node's bottom: at most WG entries) */
    size_t g = ((size_t)1 << L) * WG, l = WG;
    void *pe = NULL;
    if (!e) e = clEnqueueNDRangeKernel(o->queue, k, 1, NULL, &g, &l, 0, NULL, final ? ev : &pe);
    if (pe) { if (st->npass < OCL_PASSES) st->pass[st->npass++] = pe; else clReleaseEvent(pe); }   /* (F2: every pass's status is read) */
    if (e || final) break;
    /* the roots are the next pass's elements; the pass behind it writes into the buffer of the one before, which the queue's order has read by then */
    in = roots; at = 0; n = (int64_t)1 << L; which = 1 - which;
  }
  return e;
}
/* the kernels of a launch, queued (under the device's mutex); the last kernel's event in *ev */
/* (V8a) the head of a launch's marks as a launch finds it, written on the launches' queue, behind what stands there and before the kernel queued
   next (under the device's mutex) */
static cl_int marks_head(ocl_dev *o, void *mem, void **ev) {
  static const uint32_t head[4] = PA_VECBODY_FRESH;
  return clEnqueueFillBuffer(o->queue, mem, head, sizeof head, 0, sizeof head, 0, NULL, ev);
}
/* the marks of a launch that has ended, read behind it on the transfer queue */
static cl_int marks_read(ocl_dev *o, pa_vec_launch *l, void *mem) {
  uint32_t head[4] = { 0, 0, 0, 0 }; int64_t *list = NULL; size_t k = 0;
  cl_int e = clEnqueueReadBuffer(o->xqueue, mem, 1, 0, sizeof head, head, 0, NULL, NULL);
  if (!e && head[0] > 0 && (list = malloc((k = head[0] < PA_VECBODY_MARKS ? head[0] : PA_VECBODY_MARKS) * sizeof *list)) != NULL) {
    e = clEnqueueReadBuffer(o->xqueue, mem, 1, PA_VECBODY_MARK_HEAD, k * sizeof *list, list, 0, NULL, NULL);
  }
  if (e) { free(list); return e; }
  pa_vec_marked(l, head, list, (int64_t)k); return 0;
}
/* (V7c) a body's launch: its program's kernel and the nine arguments, all of them the launch's own buffers (the record, the
   packed rows or none, the result's part, the flag word, the marks) and its numbers */
static void *body_kernel(ocl_dev *o, const pa_vecbody *e) {
  void *k = NULL; pthread_mutex_lock(&o->bmu);
  for (int j = 0; j < o->nbody && !k; j++) if (o->body[j].e == e && o->body[j].state == 2) k = o->body[j].kernel;
  pthread_mutex_unlock(&o->bmu); return k;
}
static cl_int body_launch_(ocl_dev *o, ocl_launch *st, pa_vec_launch *l, void *flag, void **ev) {
  const pa_vec_body_run *b = l->body; void *k = body_kernel(o, b->dev);
  if (!k || !b->copied) return -9999;   /* (prepared before, and always copied here: never queued otherwise) */
  long first = (long)b->first, last = (long)b->last, c0 = (long)b->control, by = (long)b->by;
  cl_int e = st->fresh ? 0 : marks_head(o, st->marks, &st->head);
  if (!e) e = argmem(k, 0, l->b);
  if (!e) e = argmem(k, 1, l->a);
  if (!e) e = argmem(k, 2, l->r);
  if (!e) e = clSetKernelArg(k, 3, sizeof flag, &flag);
  if (!e) e = clSetKernelArg(k, 4, sizeof st->marks, &st->marks);
  if (!e) e = arg(k, 5, 8, &first);
  if (!e) e = arg(k, 6, 8, &last);
  if (!e) e = arg(k, 7, 8, &c0);
  if (!e) e = arg(k, 8, 8, &by);
  if (!e) atomic_fetch_add(&o->body_launches, 1);
  return e ? e : run(o, k, (size_t)(last - first + 1), ev);
}
static cl_int kernels(ocl_dev *o, ocl_launch *st, pa_vec_launch *l, void *flag, void **ev) {
  int64_t from = l->from, to = l->to; cl_int e = 0;
  if (l->skeleton == PA_VEC_BODY) return body_launch_(o, st, l, flag, ev);
  switch (l->kind) {
    case PA_VEC_REAL: case PA_VEC_INT: {
      if (l->skeleton == PA_VEC_TREE_SUM) return tree(o, st, l->kind == PA_VEC_INT, ((const ocl_buf *)l->a)->mem, from, to - from, ((ocl_buf *)l->r)->mem, l->checks, flag, ev);
      void *k = o->kernel[l->kind == PA_VEC_REAL ? K_REAL : K_INT];
      e = arg(k, 0, 4, &l->op);
      if (!e) e = argmem(k, 1, l->a);
      if (!e) e = argmem(k, 2, l->skeleton == PA_VEC_MAP2 ? l->b : NULL);
      if (!e) e = l->kind == PA_VEC_REAL ? arg(k, 3, 8, &l->s) : arg(k, 3, 8, &l->si);
      if (!e) e = argmem(k, 4, l->r);
      if (!e) e = arg(k, 5, 8, &from);
      if (!e) e = arg(k, 6, 8, &to);
      if (!e) e = arg(k, 7, 4, &l->checks);
      if (!e) e = clSetKernelArg(k, 8, sizeof flag, &flag);
      return e ? e : run(o, k, (size_t)(to - from), ev);
    }
    case PA_VEC_WIDEN: {
      void *k = o->kernel[K_WIDEN];
      e = argmem(k, 0, l->a);
      if (!e) e = argmem(k, 1, l->r);
      if (!e) e = arg(k, 2, 8, &from);
      if (!e) e = arg(k, 3, 8, &to);
      return e ? e : run(o, k, (size_t)(to - from), ev);
    }
    case PA_VEC_ENTIER: {
      void *k = o->kernel[K_ENTIER];
      e = arg(k, 0, 4, &l->op);
      if (!e) e = argmem(k, 1, l->a);
      if (!e) e = argmem(k, 2, l->r);
      if (!e) e = arg(k, 3, 8, &from);
      if (!e) e = arg(k, 4, 8, &to);
      if (!e) e = clSetKernelArg(k, 5, sizeof flag, &flag);
      return e ? e : run(o, k, (size_t)(to - from), ev);
    }
    case PA_VEC_VERIFY32: {   /* (pa68devices only) binary32 over n = to elements: c is b read from its end */
      void *k = o->kernel[K_V32]; int64_t n = to;
      e = arg(k, 0, 4, &l->op);
      if (!e) e = argmem(k, 1, l->a);
      if (!e) e = argmem(k, 2, l->b);
      if (!e) e = argmem(k, 3, l->r);
      if (!e) e = arg(k, 4, 8, &n);
      return e ? e : run(o, k, (size_t)n, ev);
    }
    case PA_VEC_ROUNDS: {   /* (pa68devices only) si rounds an element over n = to elements */
      void *k = o->kernel[K_ROUNDS]; int64_t n = to; cl_int rounds = (cl_int)l->si;
      e = arg(k, 0, 4, &l->op);
      if (!e) e = argmem(k, 1, l->r);
      if (!e) e = arg(k, 2, 8, &n);
      if (!e) e = arg(k, 3, 4, &rounds);
      return e ? e : run(o, k, (size_t)n, ev);
    }
    default: return -9999;   /* (a kind this backend does not know: broken, never silently not done) */
  }
}
static void own_back(ocl_dev *o, ocl_launch *st, int state, int fresh) {   /* a launch's own blocks to the pool */
  pool_give(&o->pool, st->flag_mem, state, 0); pool_give(&o->pool, st->marks, state, fresh);
  for (int i = 0; i < 2; i++) pool_give(&o->pool, st->scratch[i], state, 0);
}
static void events_back(ocl_dev *o, ocl_launch *st) {
  steps_out(&o->steps, &st->step[0]); steps_out(&o->steps, &st->step[1]);
  void *ev[5] = { st->begin, st->head, st->end, st->flag_read, st->reads };
  for (int i = 0; i < 5; i++) if (ev[i]) clReleaseEvent(ev[i]);
  for (int i = 0; i < st->npass; i++) clReleaseEvent(st->pass[i]);
}
/* (V9a) a launch's memory of the device's own, while nothing of the queue is held: the budget is asked for it.  (V9b) Asked for by itself where copies go before the launch */
static int ocl_room(pa_vec_device *d, pa_vec_launch *l, int take) {
  ocl_dev *o = dev_of(d); ocl_launch *st = take ? calloc(1, sizeof *st) : l->be;
  l->be = NULL;
  if (!st) return take ? PA_VEC_REFUSED : PA_VEC_OK;
  if (!take) { own_back(o, st, POOL_FREE, st->fresh); free(st); return PA_VEC_OK; }
  int body = l->skeleton == PA_VEC_BODY, L1 = l->skeleton == PA_VEC_TREE_SUM ? depth_of(l->to - l->from) : 0, L2 = L1 > 0 ? depth_of((int64_t)1 << L1) : 0;
  st->flag_mem = own_take(o, 4, NULL);
  if (body && st->flag_mem) st->marks = own_take(o, PA_VECBODY_MARK_BYTES, &st->fresh);
  if (L1 > 0 && st->flag_mem) st->scratch[0] = own_take(o, (size_t)8 << L1, NULL);
  if (L2 > 0 && st->scratch[0]) st->scratch[1] = own_take(o, (size_t)8 << L2, NULL);
  if (!st->flag_mem || (body && !st->marks) || (L1 > 0 && !st->scratch[0]) || (L2 > 0 && !st->scratch[1])) {
    own_back(o, st, POOL_FREE, st->fresh); free(st); atomic_fetch_add(&o->refused, 1); return PA_VEC_REFUSED;
  }
  l->be = st; return PA_VEC_OK;
}
static int ocl_launch_(pa_vec_device *d, pa_vec_launch *l) {
  ocl_dev *o = dev_of(d); cl_int e = 0;
  if (!l->be && ocl_room(d, l, 1) != PA_VEC_OK) return PA_VEC_REFUSED;
  ocl_launch *st = l->be; l->be = NULL;
  int32_t zero = 0;
  void *w = take_last(o, &o->last_write);   /* (the copies of its operands, queued before it on the transfer queue) */
  pthread_mutex_lock(&o->mu);
  give_back_idle(o);
  if (!flush_again(o)) e = CL_OUT_OF_RESOURCES;   /* (V9a: its fill would wait for a copy that nobody has flushed) */
  if (!e) e = clEnqueueFillBuffer(o->queue, st->flag_mem, &zero, 4, 0, 4, w ? 1 : 0, w ? &w : NULL, &st->begin);
  if (!e) e = kernels(o, st, l, st->flag_mem, &st->end);
  /* the flag word and a result of memory of its own read with the launch, in order behind its kernels, into pinned
     staging: the launch's call does not wait for them, and the wait polls the last read's event */
  if (!e && (st->stg = stage_take(o, (l->out ? l->out_n : 0) + 64)) != NULL) {
    st->flag_at = l->out ? (l->out_n + 63) / 64 * 64 : 0;
    e = clEnqueueReadBuffer(o->queue, st->flag_mem, 0, 0, 4, st->stg->ptr + st->flag_at, 0, NULL, l->out ? &st->flag_read : &st->reads);
    if (!e && l->out) e = clEnqueueReadBuffer(o->queue, ((const ocl_buf *)l->out_src)->mem, 0, 0, l->out_n, st->stg->ptr, 0, NULL, &st->reads);
  }
  /* (V9a) what was queued is flushed, and its last command kept, also where a later one was refused: whoever waits for the whole queue, or looks
     whether anything runs, asks for it */
  void *last = st->reads ? st->reads : st->flag_read ? st->flag_read : st->end ? st->end : st->npass ? st->pass[st->npass - 1] : st->head ? st->head : st->begin;
  if (last) { cl_int f = flush_queue(o, o->queue); if (!e) e = f; }
  keep_last(o, &o->last_kernel, last);
  pthread_mutex_unlock(&o->mu);
  if (w) clReleaseEvent(w);
  if (e) {   /* what was queued writes into nothing of st's: st goes, its blocks when nothing runs */
    step_behind(o, st->begin); if (last != st->begin) step_behind(o, last);   /* (it runs, and is a step like any other) */
    events_back(o, st); stage_give(o, st->stg);
    own_back(o, st, POOL_LATER, 0); free(st);
    int r = answer(e);
    if (r == PA_VEC_REFUSED) atomic_fetch_add(&o->refused, 1); else { atomic_fetch_add(&o->broken, 1); atomic_store(&o->troubled, 1); }
    return r;
  }
  st->step[0] = steps_note(&o->steps, st->begin); st->step[1] = steps_note(&o->steps, last);
  l->be = st; __atomic_store_n(&l->state, 0, __ATOMIC_RELEASE);
  atomic_fetch_add(&o->launches, 1);
  return PA_VEC_OK;
}

/* ---- the wait (entry 12) ---- */
/* polls ev until it has ended (yields its status, CL_COMPLETE or an error) or the limit has passed (yields 1); where l
   is given, the beginning's event says when it has begun */
static cl_int poll_event(ocl_dev *o, void *ev, void *begin_ev, pa_vec_launch *l, double limit) {
  double t0 = now_s(), own = 0, *since = l ? &l->since : &own;
  for (;;) {
    cl_int s = status_of(o, ev);
    if (s <= 0) return s;
    if (l && begin_ev && __atomic_load_n(&l->state, __ATOMIC_ACQUIRE) == 0 && status_of(o, begin_ev) <= CL_RUNNING) __atomic_store_n(&l->state, 1, __ATOMIC_RELEASE);
    double nap = pa_vec_turn(since, t0, now_s(), limit);   /* (X281) */
    if (nap < 0) return 1;
    if (nap > 0) pa_vec_doze(nap);
  }
}
static cl_int settled(ocl_dev *o, void *ev, double t0, double limit) { double left = limit - (now_s() - t0); return poll_event(o, ev, NULL, NULL, left > 0 ? left : 1e-9); }
static int ocl_wait(pa_vec_device *d, double limit, pa_vec_launch *l) {
  ocl_dev *o = dev_of(d);
  int poll = limit > 0 && limit < 1e-6;   /* (the layer's reap looks without waiting: not late, only not yet) */
  if (limit <= 0) limit = 1e9;
  double t0 = now_s();
  if (!l) {   /* everything queued: the last kernel, copy and read queued (F5: no new marker) */
    for (long us = 50; !flush_again(o) && !poll && now_s() - t0 < limit; us = us < 1000 ? 2 * us : us) { struct timespec ts = { 0, us * 1000 }; nanosleep(&ts, NULL); }   /* (V9a) */
    void *ev[3] = { take_last(o, &o->last_kernel), take_last(o, &o->last_write), take_last(o, &o->last_read) }; cl_int s = CL_COMPLETE;
    for (int i = 0; i < 3; i++) {
      if (ev[i] && s == CL_COMPLETE) { double left = limit - (now_s() - t0); s = poll_event(o, ev[i], NULL, NULL, left > 0 ? left : 1e-9); }
      if (ev[i]) clReleaseEvent(ev[i]);
    }
    if (s == 1) { if (!poll) { atomic_fetch_add(&o->late_seen, 1); atomic_store(&o->troubled, 1); } return PA_VEC_LATE; }
    if (s == CL_COMPLETE && !atomic_load(&o->making)) { pthread_mutex_lock(&o->mu); give_back_idle(o); pthread_mutex_unlock(&o->mu); }
    return s == CL_COMPLETE ? PA_VEC_OK : answer(s);
  }
  ocl_launch *st = l->be; int loose = 0;
  if (!st) return PA_VEC_OK;   /* (seen ended before: its state went with it) */
  cl_int s = poll_event(o, st->stg ? st->reads : st->end, st->begin, l, limit);   /* (the reads queued with it end last) */
  /* (F2) every command's status: the fill and each pass but the last.  Each stands before one that has ended, so it has ended too, well or not; NVIDIA's driver may say so a
     little later (measured: "submitted" still, in 3 runs of 100), and until it does there is nothing to take for a failure: it is waited for as the last one is */
  if (s == CL_COMPLETE) s = settled(o, st->begin, t0, limit);
  if (s == CL_COMPLETE && st->stg) s = settled(o, st->end, t0, limit);
  for (int i = 0; i < st->npass && s == CL_COMPLETE; i++) s = settled(o, st->pass[i], t0, limit);
  if (s == 1) { if (!poll) { atomic_fetch_add(&o->late_seen, 1); atomic_store(&o->troubled, 1); } return PA_VEC_LATE; }   /* (the next wait looks again) */
  /* (F1) the flag word and a result of memory of its own: from the staging they were read into with the launch; without
     staging, by reads on the transfer queue that do not block (behind no other offer's kernel), queued once, their last
     event polled within what is left of the limit */
  if (s == CL_COMPLETE && st->stg) {   /* (read with the launch: from the staging) */
    memcpy(&st->flag, st->stg->ptr + st->flag_at, 4);
    if (l->out) memcpy(l->out, st->stg->ptr, l->out_n);
  }
  if (s == CL_COMPLETE && !st->stg && !st->reads) {   /* (no staging: read behind the end on the transfer queue) */
    pthread_mutex_lock(&o->mu);
    s = clEnqueueReadBuffer(o->xqueue, st->flag_mem, 0, 0, 4, &st->flag, 1, &st->end, l->out ? &st->flag_read : &st->reads);
    if (!s && l->out) s = clEnqueueReadBuffer(o->xqueue, ((const ocl_buf *)l->out_src)->mem, 0, 0, l->out_n, l->out, 1, &st->end, &st->reads);
    void *last = st->reads ? st->reads : st->flag_read;
    if (last) { keep_last(o, &o->last_read, last); flush_queue(o, o->xqueue); }
    pthread_mutex_unlock(&o->mu);
    if (s && last) loose = poll_event(o, last, NULL, NULL, limit) == 1;   /* (V9a: it writes into st, which goes behind it, or stays for good) */
  }
  if (s == CL_COMPLETE && !st->stg && st->reads) {
    flush_again(o); double left = limit - (now_s() - t0);   /* (V9a: no launch need come that would do it; the layer waits in short steps) */
    s = poll_event(o, st->reads, NULL, NULL, left > 0 ? left : 1e-9);
    if (s == 1) { if (!poll) { atomic_fetch_add(&o->late_seen, 1); atomic_store(&o->troubled, 1); } return PA_VEC_LATE; }   /* (the next wait looks again) */
  }
  if (s == CL_COMPLETE && st->flag && st->marks) s = marks_read(o, l, st->marks);   /* (V8a) */
  int r = s == CL_COMPLETE ? PA_VEC_OK : answer(s);
  if (r == PA_VEC_OK) { if (!(st->flag && st->marks)) l->failed = st->flag ? l->from : -1; if (st->flag) atomic_fetch_add(&o->flagged, 1); }
  else if (r == PA_VEC_REFUSED) atomic_fetch_add(&o->refused, 1);
  else { atomic_fetch_add(&o->broken, 1); atomic_store(&o->troubled, 1); }
  events_back(o, st);
  stage_give(o, st->stg);   /* (its reads have ended, what they read is taken) */
  own_back(o, st, loose ? POOL_LATER : POOL_FREE, r == PA_VEC_OK && !st->flag); if (!loose) free(st);
  l->be = NULL;
  __atomic_store_n(&l->state, 2, __ATOMIC_RELEASE);
  return r;
}

/* ---- (V7c) the bodies' texts ---- */
/* (V7d) everything queued on the device has ended (or failed): looked at for limit seconds at most, and not beyond the device's
   setting aside.  NVIDIA's clBuildProgram waits for every kernel its context runs (measured), for ever behind one that never ends.
   So the look and the build are made with the queue held, as CUDA's load is: where this yields 1, mu is held, and nothing comes between.  The
   launches of other tasks stand behind the build; between two looks the queue is free */
static int idle_held(ocl_dev *o, const pa_vec_device *d, double limit) {
  double t0 = now_s(), sleep_s = 20e-6;
  for (;;) {
    flush_again(o); pthread_mutex_lock(&o->mu);
    if (nothing_runs(o)) return 1;
    pthread_mutex_unlock(&o->mu);
    if (now_s() - t0 >= limit || __atomic_load_n(&d->set_aside, __ATOMIC_ACQUIRE)) return 0;
    struct timespec ts = { 0, (long)(sleep_s * 1e9) }; nanosleep(&ts, NULL);
    if (sleep_s < 2e-4) sleep_s *= 2;
  }
}

/* the program of a body's text, built once a device at the entry's first launch (the layer has parked the caller); a second
   caller waits for the first's build.  Built with the kernels' options and -w: a warning of the driver's compiler would
   write its count ("N warnings generated.") on the process's error stream.  A text the driver refuses is the state 3 and the
   report's count; NVIDIA's driver itself writes "1 error generated." on the process's error stream then, which no option
   stops (it takes no option of clang's): a refused text is a defect of OPENCLC, which the judges hold the texts against */
static int ocl_body_prepare(pa_vec_device *d, const pa_vecbody *e, double limit) {
  ocl_dev *o = dev_of(d);
  if (!e || !e->openclc || e->openclc_bytes <= 0) return PA_VEC_NOT_TAKEN;
  pthread_mutex_lock(&o->bmu);
  int j = 0; while (j < o->nbody && o->body[j].e != e) j++;
  if (j == o->nbody) {   /* a new entry: the table grows by doubling, without a bound of its own (the review of V7c, F5) */
    if (j == o->capbody) {
      int cap = o->capbody > 0 ? 2 * o->capbody : 16; struct ocl_body *t = realloc(o->body, (size_t)cap * sizeof *t);
      if (!t) { atomic_fetch_add(&o->body_nomem, 1); pthread_mutex_unlock(&o->bmu); return PA_VEC_REFUSED; }
      o->body = t; o->capbody = cap;
    }
    o->body[j] = (struct ocl_body){ e, 0, 0, 0, NULL, NULL, "" }; o->nbody++;
  }
  double at = o->body[j].since + limit;   /* (V7d) another worker builds it (the layer has parked this one): waited for within this one's own limit */
  while (o->body[j].state == 1)
    if (!pa_vec_cond_until(&o->bcv, &o->bmu, at) && o->body[j].state == 1) { pthread_mutex_unlock(&o->bmu); atomic_fetch_add(&o->body_busy, 1); return PA_VEC_LATE; }
  if (o->body[j].state >= 2) { int r = o->body[j].state == 2 ? PA_VEC_OK : PA_VEC_NOT_TAKEN; pthread_mutex_unlock(&o->bmu); return r; }
  int waited = o->body[j].waited; o->body[j].state = 1; o->body[j].since = now_s(); pthread_mutex_unlock(&o->bmu);
  const int alone = d->alone;   /* (X301: the verification's texts, which are built side by side) */
  if (!alone && !idle_held(o, d, waited ? 0 : limit)) {   /* (V7d; a later launch looks once) */
    pthread_mutex_lock(&o->bmu); o->body[j].state = 0; o->body[j].waited = 1; pthread_cond_broadcast(&o->bcv); pthread_mutex_unlock(&o->bmu);
    atomic_fetch_add(&o->body_busy, 1); return PA_VEC_LATE;
  }
  if (!alone) atomic_store(&o->making, 1);
  double t0 = now_s(); cl_int err = 0; const char *src = e->openclc; size_t len = (size_t)e->openclc_bytes;
  void *program = clCreateProgramWithSource(o->context, 1, &src, &len, &err), *kernel = NULL; char why[160] = "", said[160] = "";
  if (program && !err) err = clBuildProgram(program, 1, &o->device, pa_vec_opencl_body_options, NULL, NULL);
  if (program && err) snprintf(why, sizeof why, "the driver did not build it (%d)", (int)err);   /* (its build log: for the verification alone,
                                                                                                ocl_body_why; nothing of it reaches the program's streams) */
  if (program && err) {
    char log[2048] = ""; size_t n = 0; clGetProgramBuildInfo(program, o->device, CL_PROGRAM_BUILD_LOG, sizeof log - 1, log, &n); log[n < sizeof log ? n : sizeof log - 1] = 0;
    const char *l = log + strspn(log, " \t\r\n"); snprintf(said, sizeof said, "%.60s%s%.*s", why, *l ? ": " : "", (int)strcspn(l, "\n"), l);
  }
  if (program && !err) { kernel = clCreateKernel(program, "pa_vecbody", &err); if (!kernel || err) snprintf(why, sizeof why, "no kernel pa_vecbody (%d)", (int)err); }
  if (!program && !why[0]) snprintf(why, sizeof why, "the driver took no program (%d)", (int)err);
  int ok = kernel && !err, nomem = !ok && (err == -5 || err == -6);   /* (CL_OUT_OF_RESOURCES, CL_OUT_OF_HOST_MEMORY: memory, not the text) */
  if (!ok && kernel) { clReleaseKernel(kernel); kernel = NULL; }
  if (!ok && program) { clReleaseProgram(program); program = NULL; }
  if (!alone) { atomic_store(&o->making, 0); pthread_mutex_unlock(&o->mu); }   /* (idle_held; bmu is never taken over a build) */
  pthread_mutex_lock(&o->bmu);   /* (memory refused: the entry is as before, a later launch builds again) */
  o->body[j].program = program; o->body[j].kernel = kernel; o->body[j].state = ok ? 2 : nomem ? 0 : 3; snprintf(o->body[j].why, sizeof o->body[j].why, "%s", why); snprintf(o->body[j].said, sizeof o->body[j].said, "%s", said[0] ? said : why);
  o->body_ms += (now_s() - t0) * 1e3;
  if (nomem) atomic_fetch_add(&o->body_nomem, 1);
  pthread_cond_broadcast(&o->bcv); pthread_mutex_unlock(&o->bmu);
  return ok ? PA_VEC_OK : nomem ? PA_VEC_REFUSED : PA_VEC_NOT_TAKEN;
}

/* ---- the rest of the entries ---- */
static const char *ocl_body_why(pa_vec_device *d, const pa_vecbody *e) {
  ocl_dev *o = dev_of(d); const char *said = ""; pthread_mutex_lock(&o->bmu);
  for (int j = 0; j < o->nbody; j++) if (o->body[j].e == e && o->body[j].state == 3) said = o->body[j].said;
  pthread_mutex_unlock(&o->bmu); return said;
}
static int ocl_verify(pa_vec_device *d, pa_vec_record *found, double limit) {
  return pa_vec_verify_device(&pa_vec_opencl_backend, d, found, limit, NULL, 0);
}
static void *ocl_shared_map(pa_vec_device *d, size_t bytes) { (void)d; (void)bytes; return NULL; }   /* (no shared memory: M0) */
static int ocl_shared_unmap(pa_vec_device *d, void *p, size_t bytes) { (void)d; (void)p; (void)bytes; return PA_VEC_REFUSED; }
static void ocl_fill(pa_vec_device *d, void *p, int byte, size_t n) { (void)d; (void)p; (void)byte; (void)n; }
static void ocl_discard(pa_vec_device *d, void *p, size_t n) { (void)d; (void)p; (void)n; }
static int ocl_prefetch(pa_vec_device *d, void *p, size_t n, int to_device) { (void)d; (void)p; (void)n; (void)to_device; return PA_VEC_REFUSED; }
static int64_t ocl_resident(pa_vec_device *d, const void *p, size_t n) { (void)d; (void)p; (void)n; return 0; }
static int ocl_gone(pa_vec_device *d, int ask) { (void)ask; return atomic_load(&dev_of(d)->lost); }   /* (nothing the program holds lies there alone: what was told is enough) */
static void ocl_detach(pa_vec_device *d) {
  ocl_dev *o = dev_of(d);
  /* (F3) only a device that never ran nor copied anything is released (a device not selected, or reached twice): a
     release waits for the queue.  At the program's end this is not called (`stays'): what the process holds goes with it */
  int untouched = !atomic_load(&o->launches) && !atomic_load(&o->copies) && !atomic_load(&o->troubled) && !atomic_load(&o->refused) && !atomic_load(&o->broken);
  if (untouched) unmake(o);
  atomic_store(&o->used, 0);
}
static void ocl_report(pa_vec_device *d, void (*say)(const char *line)) {
  ocl_dev *o = dev_of(d); char b[400];
  snprintf(b, sizeof b, "pa68 vec:   opencl: program built in %.1f ms; launches %ld (%ld with an element it would not give), copies %ld, refused %ld, failed %ld, late %ld",
           o->built_ms, atomic_load(&o->launches), atomic_load(&o->flagged), atomic_load(&o->copies), atomic_load(&o->refused),
           atomic_load(&o->broken), atomic_load(&o->late_seen));
  say(b);
  pthread_mutex_lock(&o->bmu);
  if (o->nbody > 0) {   /* (V7c) the bodies' programs */
    int built = 0, refused = 0; const char *why = NULL;
    for (int j = 0; j < o->nbody; j++) { if (o->body[j].state == 2) built++; else if (o->body[j].state == 3) { refused++; if (!why) why = o->body[j].why; } }
    snprintf(b, sizeof b, "pa68 vec:   opencl: bodies' programs built %d in %.1f ms, refused %d%s%s, refused for want of memory %ld, not loaded on a busy device %ld; body launches %ld",
             built, o->body_ms, refused, why ? ": " : "", why ? why : "", atomic_load(&o->body_nomem), atomic_load(&o->body_busy), atomic_load(&o->body_launches));
    say(b);
  }
  pthread_mutex_unlock(&o->bmu);
}

const pa_vec_backend pa_vec_opencl_backend = {
  "opencl", ocl_attach, ocl_verify, ocl_shared_map, ocl_shared_unmap, ocl_fill, ocl_discard, ocl_dev_alloc, ocl_dev_free,
  ocl_copy, ocl_prefetch, ocl_wait, NULL, ocl_detach, ocl_report, NULL, ocl_launch_, ocl_resident, NULL,
  .body_prepare = ocl_body_prepare, .body_why = ocl_body_why, .copy_at = ocl_copy_at, .room = ocl_room,
  .stays = 1, .own_trim = ocl_own_trim, .gone = ocl_gone, .steps = ocl_steps, .launch_own = ocl_launch_own,
};
