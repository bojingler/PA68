/* fakecuda_test.c - (X176e) the CUDA driver double (tests/native/fakecuda.c) against what the RTX 4090 was measured to do
   with managed memory (doc/vec/backends.md, "The CUDA backend"; the probes are plan/scratch/x176e/probes): which
   granules of 64 KiB its device holds (pa68fake_cuda_truth) and which pages the host's page table maps
   (/proc/self/pagemap), after each step.  The CUDA backend (rt/c/pa68vec_cuda.c) makes the arena, the prefetches and
   the kernels; the advice is given through the driver's own entry (the backend gives none).  Run with the double's
   libcuda.so.1 first on the library path. What it holds the double to:
   - fresh memory lies nowhere; a page the host writes is mapped and the device holds nothing;
   - a prefetch to the device takes exactly its range, which leaves the host's page table (M1, E1);
   - a host's read or write of one page of a granule on the device brings the granule home (M7);
   - a kernel without advice takes its operands and its result (E1);
   - read-mostly advice: a prefetch to the device makes read copies and the host keeps its pages (E9); a prefetch home keeps
     the copies (R2); the withdrawal drops them, the host keeping its own (E3); a kernel's read makes copies; a kernel's
     write leaves the device alone with the granule (on the 4090 only the page written: the review's F3, which the double
     does not model);
   - advice given while the device holds a granule alone, then a host's read: the device keeps its copy (M8);
   - a withdrawal where the device holds granules alone leaves them there (M3);
   - every advice must lie in a managed block (STRICT: the double ends the process);
   - with PA68_FAKE_DRIVER=advise:2 only the second advice is refused (run so by the Makefile, the other cases not);
   - (V9a) with PA68_FAKE_DRIVER=ecc:1 the first kernel loses the device: what lay there alone is gone, what the host had
     touched since it went there, or had never given away, is not (not measured: no card has been lost). */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
#include "pa68vec.h"

static const pa_vec_backend *be = &pa_vec_cuda_backend;
static pa_vec_device *d; static int (*truth)(const void *, size_t, unsigned char *);
static int checks, failed;
#define G ((size_t)64 << 10)
#define MB ((size_t)1 << 20)
typedef struct { int type, id; } loc_t;
static int (*adv)(uint64_t, size_t, int, loc_t); static int (*push)(void *); static int (*pop)(void **); static void *ctx;
static void say(const char *what) { printf("FAIL: %s\n", what); failed++; }
static int advise(char *p, size_t n, int set) {   /* read-mostly set (1) or withdrawn (2), through the driver's entry */
  loc_t dev = { 1, 0 }; void *x; push(ctx); int e = adv((uint64_t)(uintptr_t)p, n, set ? 1 : 2, dev); pop(&x); return e;
}
/* the truth over [p, p + n): every granule held (1) or none (0) */
static void held(const char *step, char *p, size_t n, int want) {
  unsigned char t[1024]; char b[300];
  if (truth(p, n, t) != 0) { snprintf(b, sizeof b, "%s: the double has no truth there", step); say(b); return; }
  for (size_t k = 0; k < n / G; k++) { checks++; if (t[k] != want) { snprintf(b, sizeof b, "%s: granule %zu: the device %s it", step, k, t[k] ? "holds" : "does not hold"); say(b); } }
}
static int mapped_pages(char *p, size_t n) {   /* pages of [p, p + n) the host's page table maps */
  static int fd = -2; if (fd == -2) fd = open("/proc/self/pagemap", O_RDONLY);
  static uint64_t e[16384]; size_t np = n / 4096; int c = 0;
  if (fd < 0 || np > 16384 || pread(fd, e, np * 8, (off_t)(((uintptr_t)p >> 12) * 8)) != (ssize_t)(np * 8)) return -1;
  for (size_t i = 0; i < np; i++) c += (int)(e[i] >> 63);
  return c;
}
static void maps(const char *step, char *p, size_t n, int want) {   /* the host maps every page (1) or none (0) */
  char b[300]; int m = mapped_pages(p, n); checks++;
  if (m != (want ? (int)(n / 4096) : 0)) { snprintf(b, sizeof b, "%s: the host maps %d of %zu pages", step, m, n / 4096); say(b); }
}
static void touch(char *p, size_t n, int write) { for (size_t i = 0; i < n; i += 4096) { if (write) p[i] = (char)i; else { volatile char c = p[i]; (void)c; } } }
static void prefetch(char *p, size_t n, int to_device) { if (be->prefetch(d, p, n, to_device) != PA_VEC_OK || be->wait(d, 10, NULL) != PA_VEC_OK) say("a prefetch"); }
static void run(char *a, char *r, size_t n) {   /* r = -a over n bytes of reals */
  pa_vec_launch l; memset(&l, 0, sizeof l);
  l.skeleton = PA_VEC_MAP1; l.kind = PA_VEC_REAL; l.op = 11; l.a = a; l.r = r; l.from = 0; l.to = (int64_t)(n / 8); l.failed = -1;
  if (be->launch(d, &l) != PA_VEC_OK || be->wait(d, 30, &l) != PA_VEC_OK) say("a launch did not end well");
}
int main(void) {
  pa_vec_device devs[4]; int found = 0;
  if (be->attach("", devs, 4, &found) != PA_VEC_OK || found < 1 || devs[0].set_aside) { printf("fakecuda_test: the double attaches no device\n"); return 1; }
  d = &devs[0];
  void *h = dlopen("libcuda.so.1", RTLD_NOW | RTLD_NOLOAD);
  int (*retain)(void **, int) = h ? (int (*)(void **, int))dlsym(h, "cuDevicePrimaryCtxRetain") : NULL;
  if (!h || !(*(void **)&truth = dlsym(h, "pa68fake_cuda_truth")) || !retain || !(*(void **)&adv = dlsym(h, "cuMemAdvise_v2"))
      || !(*(void **)&push = dlsym(h, "cuCtxPushCurrent_v2")) || !(*(void **)&pop = dlsym(h, "cuCtxPopCurrent_v2")) || retain(&ctx, 0)) {
    printf("fakecuda_test: not the double (no truth, no entries)\n"); return 1;
  }
  size_t bytes = (size_t)16 << 20; char *A = be->shared_map(d, bytes);
  if (!A) { printf("fakecuda_test: no managed arena\n"); return 1; }
  const char *inj = getenv("PA68_FAKE_DRIVER");
  if (inj && !strcmp(inj, "advise:2")) {   /* only the second advice refused */
    int e1 = advise(A, G, 1), e2 = advise(A, G, 1), e3 = advise(A, G, 2); checks += 3;
    if (e1 || e2 != 801 || e3) { char b[200]; snprintf(b, sizeof b, "advise:2: the three advices answered %d, %d, %d (0, 801, 0 wanted)", e1, e2, e3); say(b); }
    printf("fakecuda_test (advise:2): %d checks, %d failed\n", checks, failed);
    return failed != 0;
  }
  if (inj && !strcmp(inj, "ecc:1")) {
    for (size_t i = 0; i < 8 * G; i++) A[i] = 7;
    prefetch(A, 4 * G, 1); touch(A + G, G, 0);   /* granules 0, 2, 3 there alone; 1 there and home again; 4 to 7 never there */
    pa_vec_launch l; memset(&l, 0, sizeof l); l.skeleton = PA_VEC_MAP1; l.kind = PA_VEC_REAL; l.op = 11; l.a = A + 8 * G; l.r = A + 9 * G; l.from = 0; l.to = 8; l.failed = -1;
    if (be->launch(d, &l) != PA_VEC_OK || be->wait(d, 30, &l) != PA_VEC_LOST) say("ecc:1: the first launch did not lose the device");
    for (int g = 0; g < 8; g++) {
      int gone = g == 0 || g == 2 || g == 3, kept = 0; for (size_t i = 0; i < G; i += 512) kept += A[g * G + i] == 7; checks++;
      if (kept != (gone ? 0 : (int)(G / 512))) { char b[200]; snprintf(b, sizeof b, "ecc:1: granule %d %s the loss: %d of %d values as written", g, gone ? "outlives" : "does not outlive", kept, (int)(G / 512)); say(b); }
    }
    printf("fakecuda_test (ecc:1): %d checks, %d failed\n", checks, failed); return failed != 0;
  }
  held("fresh", A, bytes, 0); maps("fresh", A, bytes, 0);
  touch(A, bytes, 1); held("the host wrote all", A, bytes, 0); maps("the host wrote all", A, bytes, 1);
  /* M1, E1: a prefetch takes exactly its range */
  prefetch(A, 4 * MB, 1);
  held("prefetched to the device", A, 4 * MB, 1); maps("prefetched to the device", A, 4 * MB, 0);
  held("beside the prefetch", A + 4 * MB, G, 0); maps("beside the prefetch", A + 4 * MB, G, 1);
  /* M7: a host's touch of one page brings the granule home */
  touch(A + 5 * G + 3 * 4096, 8, 0);
  held("the host read a page of granule 5", A + 5 * G, G, 0); held("granule 4 beside it", A + 4 * G, G, 1); held("granule 6 beside it", A + 6 * G, G, 1);
  /* and a host's write of one page (M7 measured both; a read fault of the double's shared mapping maps the whole 64 KiB by
     the kernel's fault-around, a write fault the page alone: the truth must take a granule of which one page is mapped) */
  A[7 * G + 2 * 4096] = 1;
  held("the host wrote a page of granule 7", A + 7 * G, G, 0); held("granule 8 beside it", A + 8 * G, G, 1);
  /* E1: a kernel without advice takes its operand and its result */
  run(A + 8 * MB, A + 9 * MB, MB);
  held("a kernel's operand", A + 8 * MB, MB, 1); maps("a kernel's operand", A + 8 * MB, MB, 0);
  held("a kernel's result", A + 9 * MB, MB, 1); maps("a kernel's result", A + 9 * MB, MB, 0);
  /* E9, R2, E3: read copies by a prefetch, kept by a prefetch home, dropped by the withdrawal */
  char *B = A + 10 * MB;
  if (advise(B, 2 * MB, 1)) say("read-mostly advice refused");
  prefetch(B, 2 * MB, 1); held("read copies by a prefetch", B, 2 * MB, 1); maps("read copies by a prefetch", B, 2 * MB, 1);
  prefetch(B, 2 * MB, 0); held("a prefetch home keeps the read copies (R2)", B, 2 * MB, 1); maps("a prefetch home", B, 2 * MB, 1);
  if (advise(B, 2 * MB, 0)) say("the withdrawal refused");
  held("the withdrawal drops the copies", B, 2 * MB, 0); maps("the withdrawal", B, 2 * MB, 1);
  /* a kernel under the advice: its read makes copies, its write leaves the device alone with the granule (F3: on the 4090
     only the page written) */
  if (advise(B, 2 * MB, 1)) say("read-mostly advice refused (again)");
  run(B, B + MB, MB);
  held("a kernel's read under the advice", B, MB, 1); maps("a kernel's read under the advice", B, MB, 1);
  held("a kernel's write under the advice", B + MB, MB, 1); maps("a kernel's write under the advice", B + MB, MB, 0);
  if (advise(B, 2 * MB, 0)) say("the withdrawal refused (again)");
  held("the withdrawal: the read's copies dropped", B, MB, 0);
  held("the withdrawal: the written granules stay on the device (M3)", B + MB, MB, 1);
  /* M8: advice given while the device holds a granule alone, then a host's read: the device keeps its copy */
  char *C = A + 12 * MB;
  prefetch(C, 2 * G, 1); maps("prefetched (M8)", C, 2 * G, 0);
  if (advise(C, 2 * G, 1)) say("advice on granules the device holds refused");
  touch(C, 2 * G, 0);
  held("advised on the device, read by the host (M8)", C, 2 * G, 1); maps("advised on the device, read by the host (M8)", C, 2 * G, 1);
  if (advise(C, 2 * G, 0)) say("the withdrawal refused (M8)");
  held("advised on the device, read by the host, withdrawn", C, 2 * G, 0);
  /* M3: advised on the device alone, never read by the host, withdrawn: still on the device */
  char *E = A + 13 * MB;
  prefetch(E, 2 * G, 1);
  if (advise(E, 2 * G, 1) || advise(E, 2 * G, 0)) say("advice and its withdrawal refused (M3)");
  held("withdrawn where the device holds granules alone (M3)", E, 2 * G, 1); maps("withdrawn where the device holds granules alone (M3)", E, 2 * G, 0);
  /* STRICT: advice on memory the driver did not hand out ends the process */
  pid_t child = fork(); checks++;
  if (child == 0) { alarm(10); unsetenv("STRICT_LOG"); int nul = open("/dev/null", O_WRONLY); dup2(nul, 2); dup2(nul, 1); char *m = malloc(4 * G); advise(m, G, 1); _exit(0); }
  int st = 0; waitpid(child, &st, 0);
  if (!(WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT)) say("advice on memory of malloc was taken (STRICT wanted)");
  printf("fakecuda_test: %d checks, %d failed\n", checks, failed);
  return failed != 0;
}
