/* ptxkernels.c - (X199, D113) the kernels of the CUDA backend for the CUDA Toolkit's judges.  Linked with
   $(RT)/pa68vec_kernels.o (pa_vec_ptx_text, the text the backend gives the driver):

     ptxkernels dump                         the text on the standard output (tests/tools/ptx-check.py gives it to ptxas)
     ptxkernels bounds [--only P] [--small] [--range FROM,TO] [FILE]
                                             every kernel of the text (FILE's, else the runtime's own) launched on the
                                             device as the backend launches it (rt/c/pa68vec_cuda.c: kernels (), tree ())

   bounds gives every launch buffers of exactly the elements it may touch: an operand's and the result's elements
   [from, to) are an allocation of to - from elements, given to the kernel as its address less from elements, so that a
   read below from or at to lies outside every allocation; the tree's input [off, off + n) likewise, its scratch as the
   backend takes it (16 << L bytes for a first pass of depth L), its final root one element; the flag word one word of
   pinned memory, as the backend's.  The second operand is given to the kernels of two rows only (pa_real_1 to 4 and
   pa_int_1 to 4: the layer's PA_VEC_MAP2), the others get a null address, as the backend gives them.  Every kernel of
   the text must be one the shapes below know (a new one is refused until it is taught here, with its buffers).
   It is meant to run under compute-sanitizer (memcheck, racecheck, synccheck: tests/tools/sanitizer-check.py), which
   judges every access; alone it says only whether each launch ended.  A FILE (a planted defect of the check's own
   self-test, which reads beyond a buffer) is run only under the sanitizer (its injection's variables in the environment): the GPU
   rules let no launch on the device address beyond its own buffers unless the sanitizer is there to catch it, and the
   planted reads lie in the slack behind an allocation (its size no multiple of 256 bytes).  --only P: the kernel named P,
   or those whose name begins with P where P ends in an underscore (pa_tree_); --small: no shape beyond 64 Ki elements (racecheck and synccheck); --range FROM,TO: the maps
   and the unary kernels over that one range alone (a planted read beyond one: [0, 1000), whose 8000 bytes leave 192 of
   slack before the next multiple of 256).
   The driver is loaded as the backend loads it (libcuda.so.1, the entries by name); no header of the toolkit is read.
   Exit status: 0 every launch ended, 1 a launch or a step failed (said on the standard error), 2 no driver or no device,
   3 a usage error or a FILE outside the sanitizer. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

extern const char pa_vec_ptx_text[];

typedef int CUresult; typedef uint64_t CUdeviceptr; typedef int CUdevice;
enum { CU_JIT_ERROR_LOG_BUFFER = 5, CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES = 6 };   /* (held against cuda.h with the backend's: cudah-check.py) */
static CUresult (*cuInit)(unsigned), (*cuDeviceGetCount)(int *), (*cuDeviceGet)(CUdevice *, int);
static CUresult (*cuDevicePrimaryCtxRetain)(void **, CUdevice), (*cuCtxPushCurrent)(void *), (*cuCtxSynchronize)(void);
static CUresult (*cuModuleLoadDataEx)(void **, const void *, unsigned, int *, void **), (*cuModuleGetFunction)(void **, void *, const char *);
static CUresult (*cuLaunchKernel)(void *, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, void *, void **, void **);
static CUresult (*cuMemAlloc)(CUdeviceptr *, size_t), (*cuMemFree)(CUdeviceptr), (*cuMemsetD8)(CUdeviceptr, unsigned char, size_t);
static CUresult (*cuMemAllocHost)(void **, size_t), (*cuMemFreeHost)(void *);

#define WG 256           /* as rt/c/pa68vec_cuda.c: the threads of a block, a tree's node holds at most 2 WG elements */
#define NODE (2 * WG)
#define GRID_MAX 65536u

static void *module; static int32_t *flag; static int small, one_range; static int64_t one_from, one_to; static const char *only = "";
static int launches, failed;

static int load(void) {
  void *lib = dlopen("libcuda.so.1", RTLD_NOW | RTLD_LOCAL);
  if (!lib) { fprintf(stderr, "ptxkernels: no CUDA driver (libcuda.so.1)\n"); return 0; }
#define S(f, n) if (!(*(void **)&f = dlsym(lib, n))) { fprintf(stderr, "ptxkernels: the driver has no %s\n", n); return 0; }
  S(cuInit, "cuInit") S(cuDeviceGetCount, "cuDeviceGetCount") S(cuDeviceGet, "cuDeviceGet")
  S(cuDevicePrimaryCtxRetain, "cuDevicePrimaryCtxRetain") S(cuCtxPushCurrent, "cuCtxPushCurrent_v2") S(cuCtxSynchronize, "cuCtxSynchronize")
  S(cuModuleLoadDataEx, "cuModuleLoadDataEx") S(cuModuleGetFunction, "cuModuleGetFunction") S(cuLaunchKernel, "cuLaunchKernel")
  S(cuMemAlloc, "cuMemAlloc_v2") S(cuMemFree, "cuMemFree_v2") S(cuMemsetD8, "cuMemsetD8_v2")
  S(cuMemAllocHost, "cuMemAllocHost_v2") S(cuMemFreeHost, "cuMemFreeHost")
#undef S
  return 1;
}

/* an allocation of exactly n elements of `size` bytes for the elements [lo, lo + n): the address the kernel is given
   (the allocation's less lo elements), the allocation's own in *own; filled with a pattern (no input is undefined) */
static CUdeviceptr exact(int64_t lo, int64_t n, int size, CUdeviceptr *own, unsigned char fill) {
  size_t bytes = (size_t)(n > 0 ? n : 1) * (size_t)size;
  if (cuMemAlloc(own, bytes) != 0) { fprintf(stderr, "ptxkernels: no device memory for %zu bytes\n", bytes); exit(1); }
  if (cuMemsetD8(*own, fill, bytes) != 0) { fprintf(stderr, "ptxkernels: the fill failed\n"); exit(1); }
  return *own - (CUdeviceptr)(lo * size);
}
static unsigned blocks_for(int64_t n) { int64_t b = (n + WG - 1) / WG; return b < 1 ? 1 : b > GRID_MAX ? GRID_MAX : (unsigned)b; }
static int launch(const char *name, void *fn, unsigned blocks, void **args, const char *shape) {
  launches++;
  CUresult e = cuLaunchKernel(fn, blocks, 1, 1, WG, 1, 1, 0, NULL, args, NULL);
  if (e == 0) e = cuCtxSynchronize();
  if (e != 0) {   /* (a launch that failed leaves the context unusable: nothing more is launched) */
    fprintf(stderr, "ptxkernels: %s over %s: the driver answers %d\n", name, shape, e);
    printf("ptxkernels: %d launches, %d failed\n", launches, failed + 1);
    exit(1);
  }
  return 1;
}
static int depth_of(int64_t n) { int L = 0; while (((n - 1) >> L) + 1 > NODE) L++; return L; }

/* the maps over [from, to), as kernels () launches them: a, b (two rows only), the scalar, r, from, to, checks, flag */
static void map(const char *name, void *fn, int two, int64_t from, int64_t to) {
  char shape[64]; snprintf(shape, sizeof shape, "[%lld, %lld)", (long long)from, (long long)to);
  CUdeviceptr ao, bo = 0, ro, a = exact(from, to - from, 8, &ao, 0x40), b = 0, r = exact(from, to - from, 8, &ro, 0);
  if (two) b = exact(from, to - from, 8, &bo, 0x3f);
  double s = 1.5; int64_t si = 3; unsigned checks = 7; CUdeviceptr f = (CUdeviceptr)(uintptr_t)flag;
  int real = strncmp(name, "pa_real_", 8) == 0;
  void *args[] = { &a, &b, real ? (void *)&s : (void *)&si, &r, &from, &to, &checks, &f };
  launch(name, fn, blocks_for(to - from), args, shape);
  cuMemFree(ao); if (bo) cuMemFree(bo); cuMemFree(ro);
}
/* widen (a, r, from, to) and entier (a, r, from, to, flag) */
static void unary(const char *name, void *fn, int with_flag, int64_t from, int64_t to) {
  char shape[64]; snprintf(shape, sizeof shape, "[%lld, %lld)", (long long)from, (long long)to);
  CUdeviceptr ao, ro, a = exact(from, to - from, 8, &ao, 0x40), r = exact(from, to - from, 8, &ro, 0), f = (CUdeviceptr)(uintptr_t)flag;
  void *args[] = { &a, &r, &from, &to, &f };
  (void)with_flag;
  launch(name, fn, blocks_for(to - from), args, shape);
  cuMemFree(ao); cuMemFree(ro);
}
/* the tree over x [off, off + n), as tree () launches it: its scratch 16 << L1 bytes, the roots of each pass side by side,
   the final root into r (one element) */
static void tree(const char *name, void *fn, int64_t off, int64_t n) {
  char shape[64]; snprintf(shape, sizeof shape, "[%lld, %lld)", (long long)off, (long long)(off + n));
  CUdeviceptr xo, ro, so = 0, x = exact(off, n, 8, &xo, 0x40), r = exact(0, 1, 8, &ro, 0), f = (CUdeviceptr)(uintptr_t)flag;
  int L1 = depth_of(n);
  if (L1 > 0 && cuMemAlloc(&so, (size_t)16 << L1) != 0) { fprintf(stderr, "ptxkernels: no scratch\n"); exit(1); }
  CUdeviceptr in = x, at_roots = so; int64_t at = off;
  for (;;) {
    int L = depth_of(n); unsigned L32 = (unsigned)L, final = L == 0, ch = 7;
    CUdeviceptr roots = final ? r : at_roots;
    void *args[] = { &in, &at, &n, &L32, &roots, &final, &ch, &f };
    if (!launch(name, fn, 1u << L, args, shape) || final) break;
    in = roots; at = 0; n = (int64_t)1 << L; at_roots = roots + ((CUdeviceptr)8 << L);
  }
  cuMemFree(xo); cuMemFree(ro); if (so) cuMemFree(so);
}
/* pa68devices' kernels: v32 (a, b, r, n) over binary32, rounds (r, n, k) */
static void v32(const char *name, void *fn, int64_t n) {   /* (5: the root of binary64, elements of eight bytes; 6 and 7: from such to four) */
  char shape[64]; snprintf(shape, sizeof shape, "[0, %lld)", (long long)n); int op = name[7] - '0', w = op == 5 ? 8 : 4;
  CUdeviceptr ao, bo, ro, a = exact(0, n, op >= 5 ? 8 : 4, &ao, 0x40), b = exact(0, n, w, &bo, 0x3f), r = exact(0, n, w, &ro, 0);
  void *args[] = { &a, &b, &r, &n };
  launch(name, fn, blocks_for(n), args, shape);
  cuMemFree(ao); cuMemFree(bo); cuMemFree(ro);
}
static void rounds(const char *name, void *fn, int64_t n) {
  char shape[64]; snprintf(shape, sizeof shape, "[0, %lld)", (long long)n);
  CUdeviceptr ro, r = exact(0, n, 8, &ro, 0); unsigned k = 3;
  void *args[] = { &r, &n, &k };
  launch(name, fn, blocks_for(n), args, shape);
  cuMemFree(ro);
}

static const int64_t ranges[][2] = { {0, 1}, {0, 7}, {0, 255}, {0, 256}, {0, 257}, {5, 1000}, {1000, 1001}, {3, 70003} };
static const int64_t trees[][2] = { {0, 1}, {0, 2}, {3, 3}, {0, 511}, {0, 512}, {0, 513}, {7, 1025}, {0, 70001}, {1, 262145} };
static int known(const char *name) {
  int k;
  return (sscanf(name, "pa_real_%d", &k) == 1 || sscanf(name, "pa_int_%d", &k) == 1 || !strcmp(name, "pa_widen")
          || !strcmp(name, "pa_entier_1") || !strcmp(name, "pa_entier_2") || !strcmp(name, "pa_tree_real") || !strcmp(name, "pa_tree_int")
          || sscanf(name, "pa_v32_%d", &k) == 1 || sscanf(name, "pa_rounds_%d", &k) == 1);
}
static void kernel(const char *name) {
  void *fn;
  if (cuModuleGetFunction(&fn, module, name) != 0) { fprintf(stderr, "ptxkernels: the module has no %s\n", name); failed++; return; }
  int k = 0, nr = sizeof ranges / sizeof ranges[0], nt = sizeof trees / sizeof trees[0];
  int64_t big = (int64_t)GRID_MAX * WG + 3;   /* (beyond one grid: the kernels' loop over the grid's stride) */
  if (one_range) {   /* (--range: that range alone, for the maps and the unary kernels) */
    if (sscanf(name, "pa_real_%d", &k) == 1 || sscanf(name, "pa_int_%d", &k) == 1) map(name, fn, k >= 1 && k <= 4, one_from, one_to);
    else if (!strcmp(name, "pa_widen") || !strncmp(name, "pa_entier_", 10)) unary(name, fn, name[3] == 'e', one_from, one_to);
  } else if (sscanf(name, "pa_real_%d", &k) == 1 || sscanf(name, "pa_int_%d", &k) == 1) {
    for (int i = 0; i < nr; i++) if (!small || ranges[i][1] - ranges[i][0] <= 65536) map(name, fn, k >= 1 && k <= 4, ranges[i][0], ranges[i][1]);
    if (!small && k == 1) map(name, fn, 1, 0, big);
  } else if (!strcmp(name, "pa_widen") || !strncmp(name, "pa_entier_", 10)) {
    for (int i = 0; i < nr; i++) if (!small || ranges[i][1] - ranges[i][0] <= 65536) unary(name, fn, name[3] == 'e', ranges[i][0], ranges[i][1]);
  } else if (!strncmp(name, "pa_tree_", 8)) {
    for (int i = 0; i < nt; i++) if (!small || trees[i][1] <= 65536) tree(name, fn, trees[i][0], trees[i][1]);
  } else if (!strncmp(name, "pa_v32_", 7)) {
    for (int i = 0; i < nr; i++) if (ranges[i][0] == 0 && (!small || ranges[i][1] <= 65536)) v32(name, fn, ranges[i][1]);
  } else {
    for (int i = 0; i < nr; i++) if (ranges[i][0] == 0 && (!small || ranges[i][1] <= 65536)) rounds(name, fn, ranges[i][1]);
  }
}

static char *slurp(const char *path) {
  FILE *f = fopen(path, "rb"); if (!f) return NULL;
  fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
  char *b = malloc((size_t)n + 1); if (!b) { fclose(f); return NULL; }
  size_t got = fread(b, 1, (size_t)n, f); fclose(f); b[got] = 0;
  return b;
}
int main(int argc, char **argv) {
  if (argc == 2 && !strcmp(argv[1], "dump")) { fputs(pa_vec_ptx_text, stdout); return 0; }
  if (argc < 2 || strcmp(argv[1], "bounds")) { fprintf(stderr, "usage: ptxkernels dump | ptxkernels bounds [--only PREFIX] [--small] [--range FROM,TO] [FILE]\n"); return 3; }
  const char *file = NULL;
  for (int i = 2; i < argc; i++) {
    if (!strcmp(argv[i], "--only") && i + 1 < argc) only = argv[++i];
    else if (!strcmp(argv[i], "--small")) small = 1;
    else if (!strcmp(argv[i], "--range") && i + 1 < argc) {
      long long a, b;
      if (sscanf(argv[++i], "%lld,%lld", &a, &b) != 2 || a < 0 || b <= a) { fprintf(stderr, "ptxkernels: --range FROM,TO with 0 <= FROM < TO\n"); return 3; }
      one_range = 1; one_from = a; one_to = b;
    }
    else if (argv[i][0] != '-' && !file) file = argv[i];
    else { fprintf(stderr, "ptxkernels: %s: no such switch\n", argv[i]); return 3; }
  }
  const char *text = pa_vec_ptx_text;
  if (file) {
    if (!getenv("NV_SANITIZER_INJECTION_PORT_BASE")) {   /* (what compute-sanitizer gives the processes it injects into) */ fprintf(stderr, "ptxkernels: a text of a file runs only under compute-sanitizer (the GPU rules)\n"); return 3; }
    if (!(text = slurp(file))) { fprintf(stderr, "ptxkernels: %s cannot be read\n", file); return 3; }
  }
  printf("ptxkernels: process %d\n", (int)getpid()); fflush(stdout);   /* (the kernel's log names a trapped kernel's process so) */
  if (!load()) return 2;
  int n = 0; CUdevice dev; void *ctx;
  if (cuInit(0) != 0 || cuDeviceGetCount(&n) != 0 || n == 0) { fprintf(stderr, "ptxkernels: no CUDA device\n"); return 2; }
  if (cuDeviceGet(&dev, 0) || cuDevicePrimaryCtxRetain(&ctx, dev) || cuCtxPushCurrent(ctx)) { fprintf(stderr, "ptxkernels: no context\n"); return 1; }
  char log[8192] = ""; int opt[2] = { CU_JIT_ERROR_LOG_BUFFER, CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES }; void *val[2] = { log, (void *)(uintptr_t)sizeof log };
  CUresult e = cuModuleLoadDataEx(&module, text, 2, opt, val);
  if (e != 0) { fprintf(stderr, "ptxkernels: the driver refuses the PTX (%d): %s\n", e, log); return 1; }
  if (cuMemAllocHost((void **)&flag, sizeof *flag) != 0) { fprintf(stderr, "ptxkernels: no pinned memory for the flag word\n"); return 1; }
  *flag = 0;
  for (const char *p = strstr(text, ".entry "); p; p = strstr(p + 1, ".entry ")) {
    char name[64]; int k = 0; const char *q = p + 7;
    while (*q == ' ') q++;
    while ((q[k] == '_' || (q[k] >= 'a' && q[k] <= 'z') || (q[k] >= '0' && q[k] <= '9')) && k < 63) { name[k] = q[k]; k++; }
    name[k] = 0;
    size_t lo = strlen(only);
    if (lo && (lo && only[lo - 1] == '_' ? strncmp(name, only, lo) != 0 : strcmp(name, only) != 0)) continue;
    if (!known(name)) { fprintf(stderr, "ptxkernels: %s is a kernel the shapes do not know: teach them its buffers\n", name); failed++; continue; }
    kernel(name);
  }
  cuMemFreeHost(flag);
  printf("ptxkernels: %d launches, %d failed\n", launches, failed);
  return failed ? 1 : 0;
}
