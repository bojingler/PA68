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
     form:FORM[/HOW]  the device does one form of an instruction wrongly in the texts of loops (tests/native/ptxrun.h, px_wrong_word)
     no_device        cuInit finds no device (CUDA_ERROR_NO_DEVICE)
     two_devices      (V9a) two equal devices of the driver, each with a context of its own: its errors, its streams and what waits for
                      them.  A stream, a kernel, an event or device memory of one used under the other's context is STRICT
     windows          (V9a) the device as the driver answers for it on Windows and under WSL: managed memory without concurrent access, no
                      access to pageable memory, and a system that ends long kernels: one that `slow' makes take 3 s ends after 2 with
                      CUDA_ERROR_LAUNCH_TIMEOUT, and every later call of its context too
     no_managed       the device announces no managed memory; cuMemAllocManaged answers CUDA_ERROR_NOT_SUPPORTED
     ptx_fail         the module is not taken (CUDA_ERROR_INVALID_PTX)
     body_build_fail  (V7d) the compiler does not take a body's text (CUDA_ERROR_INVALID_PTX, with a line in the error log)
     body_build_fail64  so for a text that has a form of binary64
     body_build_nomem (V7d) the compiler answers a body's text with CUDA_ERROR_OUT_OF_MEMORY
     body_load_nomem  (V7d) the load of what the compiler made of a body's text answers CUDA_ERROR_OUT_OF_MEMORY
     body_build_lost  (V7d) that load answers CUDA_ERROR_ECC_UNCORRECTABLE, and every later call of the context too
     slow_build:MS    (V7d) the compiler takes MS milliseconds more for a body's text
     slow:K           (V7d) the K-th kernel takes 3 s more
     alloc:K          cuMemAlloc and cuMemAllocManaged refuse (CUDA_ERROR_OUT_OF_MEMORY)
     made:K           (V9a) cuMemAlloc has given memory more than K times: STRICT
     queries:K        (X281) cuEventQuery was asked more than K times: STRICT
     alloc_from:K     (V9a) the K-th such call and every one behind it refuse
     coherent         (V9a) the device says that the host maps its memory in place (as on machines that join the two): its page table does not tell what lies at home
     slow_alloc:MS    (V9a) cuMemAlloc takes MS milliseconds; the release of a context while such a call of it is under way is STRICT
     held:K           (V9a) the device memory (cuMemAlloc) handed out and not given back, on one device, is more than K bytes: STRICT
     alloc_first:K    the first K calls of cuMemAlloc refuse (the device's memory full; managed memory is not affected)
     launch:K         cuLaunchKernel refuses: CUDA_ERROR_LAUNCH_OUT_OF_RESOURCES (701), as a launch without resources does
     launch_nomem:K   (V9e) cuLaunchKernel refuses with CUDA_ERROR_OUT_OF_MEMORY
     launch_first:K   the first K launches refuse with CUDA_ERROR_OUT_OF_MEMORY
     end:K            (V9a) the K-th event recorded in a stream right behind a kernel is refused (CUDA_ERROR_OUT_OF_MEMORY); the kernel stays queued
     renew_wide       (V9e) that call loses what stands in the granule before the range, and in the one behind it, too
     renew_late       (V9e) the call that takes pages to the device without their contents (cuMemDiscardAndPrefetchBatchAsync) takes effect behind the kernel
                      queued next: a page of what it writes is gone, as behind the two calls on the 4090
     renew:K          (V9e) the K-th such call is refused (CUDA_ERROR_UNKNOWN)
     sticky:K         the K-th kernel fails (CUDA_ERROR_LAUNCH_FAILED) and every later call of the context too
     ecc:K            the same with CUDA_ERROR_ECC_UNCORRECTABLE (the device's memory is wrong: lost)
     slow_ecc:K       the K-th kernel runs 1.5 s and fails with CUDA_ERROR_ECC_UNCORRECTABLE
     untold_ecc:K     (V9a) the same, but what lay on the device alone is gone from the kernel's beginning on, 1.5 s before the kernel's end tells of it;
                      a move meanwhile finds the device lost
     ended_ecc:K      (V9a) the K-th kernel ends well and the driver says so; what lay on the device alone is gone by then, and every later call tells of it
     taking_ecc:K     (V9a) as slow_ecc, and the kernel, which runs still, has taken what it reads and writes to the device again before the loss
     record:K         (V9a) the K-th cuEventRecord is refused (CUDA_ERROR_OUT_OF_MEMORY); what was queued before it stays queued
     slow_copy:US     (V9a) every copy to the device takes US microseconds more
     managed:K        the K-th cuMemAllocManaged is the call that says that a kernel has ended the context, and every later call says so too
     move_takes:MS    every move of shared memory to the device (a prefetch, a renewing) takes MS milliseconds more
     copied:K         the K-th event recorded in a stream right behind a copy to the device is refused (CUDA_ERROR_OUT_OF_MEMORY); the copy stays queued
     home_takes:MS    every move of it home, the same; home_first: on one device alone, the first that makes such a move
   (V9a) A kernel that names a block into which another stream still has a copy to make is "STRICT: ..." too: its stream did not wait for that copy.
   (V9a, the second look) A lost device (ecc, slow_ecc, untold_ecc, ended_ecc, taking_ecc, home, move_lost, slow_move_lost, body_build_lost) takes with it what it held alone: a granule that it took,
   of which it made no read copy and which the host has not mapped since, holds a pattern from then on, in both views.  What a card does with such
   pages is not known (it may as well end the program that touches them); a value read there is wrong here, so that a program that goes on shows it.
     grid:K           (V8a) a body's kernel runs over at most K blocks (the layer asks for a thread an iteration where it can):
                      every thread has many iterations then, as in a loop longer than the largest grid
     marks:K          (V8a) what cuMemcpyDtoH answers about the marks of a body's launch contradicts itself, in the K-th way: 1 a mark
                      twice, 2 the least one gone and another there twice, 3 a mark moved by one, 4 the list 0, 1, 2, ..., 5 marks of
                      0 alone, 6 one below 0, 7 all of them the first, 8 the head's least 0, 9 its least one more, 10 its count 0,
                      11 its count three more, 12 its count beyond 2^31
     move_lost:K      (V8a) the K-th prefetch home is taken, and the device is lost when it runs: its stream and every event behind it say so
     slow_move_lost:K (V9a) the same, but what lay on the device alone is gone 1.5 s before the move ends and anybody is told
     home:K           (V8a) the K-th copy home (cuMemcpyDtoH) answers CUDA_ERROR_ECC_UNCORRECTABLE, and every later call too
     lost_after:N     behind the program's N-th call of the driver, which has returned and whose work has run, the device is lost, and every later call says so.  So N
                      from 1 on is every moment between two calls.  A question that finds something still running is not counted: how often one is
                      asked differs from run to run.  PA68_FAKE_CALLS=FILE: a byte written there a call, so its size is their
                      number: a point, or a mark (!) for one that told of the loss
     failed_after:N   the same, but a kernel has ended the context there: every later call says so, and nothing that lies in managed memory is lost
     lost_word:K      a loss is told by the CUresult K, not by 214 (CUDA_ERROR_ECC_UNCORRECTABLE)
     failed_word:K    a kernel that has ended its context by K, not by 719 (CUDA_ERROR_LAUNCH_FAILED).  A kernel named pa_trap, of any module, is such a one
     lost_device:K    the device K (0, 1) of two is that one, else the one of the call's context
     late:K           the K-th kernel never ends (what is queued behind it neither; whatever waits for its stream never returns)
     arith            a binary64 quotient is one unit in the last place off for every eighth element
     wrong:K          (V11) the K-th kernel gives another value for the middle one of its results: its last bit
     home_ended:K     (V11) the K-th copy home ends well, and behind it the device is lost: every later call tells of it, and what lay on the device alone is gone
     roots:K          square roots are a unit in the last place off, in the verification's kernels and in bodies' texts: K 1 of binary64, 2 of binary32, 3 of both;
                      4 more: what is rounded to binary32 is cut off; 8 more: the
                      verification's product and sum of binary32 are rounded once
     devices:K        the driver tells of K devices, and gives no handle of those beyond the ones it has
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
       LAUNCH_OUT_OF_RESOURCES = 701, LAUNCH_TIMEOUT = 702, NOT_SUPPORTED = 801, UNKNOWN = 999 };
static CUresult ECC = 214, LAUNCH_FAILED = 719;   /* (the words of a loss, and of a kernel that has ended its context: lost_word:K, failed_word:K) */
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t idle_cv = PTHREAD_COND_INITIALIZER;   /* broadcast whenever a stream has run something */
static pid_t owner;   /* (X289) the process whose driver this is: the child of a fork has none, and may call nothing of it */
static void own_process(const char *name) {
  if (!owner) owner = getpid();
  if (owner == getpid()) return;
  char b[200]; snprintf(b, sizeof b, "STRICT: %s is called in the child of a fork (pid %d)\n", name, (int)getpid()); if (write(2, b, strlen(b)) < 0) {}
  const char *lg = getenv("STRICT_LOG"); if (lg) { FILE *f = fopen(lg, "a"); if (f) { fputs(b, f); fclose(f); } }
  abort();
}
#define LOCK (own_process(__func__), pthread_mutex_lock(&mu))
#define UNLOCK pthread_mutex_unlock(&mu)

static int ready; static long at_alloc = -1, alloc_from = -1, at_launch = -1, at_sticky = -1, at_ecc = -1, at_late = -1, at_slow = -1, alloc_first = -1, launch_first = -1, at_advise = -1;
static long at_wrong = -1, at_home_ended = -1;   /* (V11) */
static long told_devices, lost_after = -1, failed_after = -1, lost_device = -1, n_calls;
static int no_device, no_managed, ptx_fail, arith, two_devices, windows, coherent;
static long most_queries = -1, n_queries;   /* (X281) */
static int body_build_fail, body_build_fail64, body_build_nomem, body_load_nomem, body_build_lost; static long slow_build_ms, at_slow_run = -1;   /* (V7d) */
static long at_home = -1, n_home, at_move_lost = -1, n_moves_home, most_blocks, lie;   /* (V8a) */
static uintptr_t marks_at[64]; static unsigned n_marks_at;   /* (V8a) the marks' blocks of the last launches of bodies: marks:K */
static long most_made = -1, n_made, most_held = -1, held_of[2], at_end = -1, n_end, at_record = -1, n_record, at_untold = -1, at_taking = -1, at_ended = -1, slow_copy_us, slow_alloc_ms, move_takes, home_takes, at_managed = -1, n_managed, at_copied = -1, n_copied; static int home_first, home_dev = -1, slow_move, allocating;   /* (V9a) */
static long at_renew = -1, n_renew, at_launch_nomem = -1; static int renew_late, renew_wide;   /* (V9e) */
static long n_alloc, n_alloc_dev, n_launch, n_kernel, n_advise;
static __thread int here;        /* (V9a) the device whose context this thread works in (a stream's thread: the stream's) */
static CUresult sticky_of[2];    /* an error of the context: every call answers it from then on */
static CUresult pending_of[2];   /* an error of a kernel that has failed: the next event run behind it says it, then everything */
#define sticky sticky_of[here]
#define pending pending_of[here]
static void read_env(void) {
  if (ready) return;
  ready = 1;
  const char *e = getenv("PA68_FAKE_DRIVER"); char w[64];
  while (e && *e) {
    size_t n = strcspn(e, ","); if (n >= sizeof w) n = sizeof w - 1;
    memcpy(w, e, n); w[n] = 0; e += n; if (*e == ',') e++;
    char *c = strchr(w, ':'); long k = 0; if (c) { *c = 0; k = atol(c + 1); }
    if (!strcmp(w, "form")) { if (!px_wrong_word(c + 1)) { fprintf(stderr, "the fake driver knows no form `%s'\n", c + 1); abort(); } }
    else if (!strcmp(w, "no_device")) no_device = 1; else if (!strcmp(w, "two_devices")) two_devices = 1; else if (!strcmp(w, "windows")) windows = 1; else if (!strcmp(w, "no_managed")) no_managed = 1; else if (!strcmp(w, "ptx_fail")) ptx_fail = 1;
    else if (!strcmp(w, "arith")) arith = 1; else if (!strcmp(w, "wrong")) at_wrong = k; else if (!strcmp(w, "home_ended")) at_home_ended = k;
    else if (!strcmp(w, "roots")) px_roots = (int)k; else if (!strcmp(w, "devices")) told_devices = k;
    else if (!strcmp(w, "failed_after")) failed_after = k; else if (!strcmp(w, "lost_word")) ECC = (CUresult)k; else if (!strcmp(w, "failed_word")) LAUNCH_FAILED = (CUresult)k;
    else if (!strcmp(w, "lost_after")) lost_after = k; else if (!strcmp(w, "lost_device")) lost_device = k;
    else if (!strcmp(w, "body_build_fail")) body_build_fail = 1; else if (!strcmp(w, "body_build_fail64")) body_build_fail64 = 1; else if (!strcmp(w, "body_build_nomem")) body_build_nomem = 1;
    else if (!strcmp(w, "body_load_nomem")) body_load_nomem = 1; else if (!strcmp(w, "slow")) at_slow_run = k;
    else if (!strcmp(w, "body_build_lost")) body_build_lost = 1; else if (!strcmp(w, "slow_build")) slow_build_ms = k;
    else if (!strcmp(w, "alloc")) at_alloc = k; else if (!strcmp(w, "alloc_from")) alloc_from = k; else if (!strcmp(w, "launch")) at_launch = k; else if (!strcmp(w, "sticky")) at_sticky = k;
    else if (!strcmp(w, "ecc")) at_ecc = k; else if (!strcmp(w, "late")) at_late = k; else if (!strcmp(w, "slow_ecc")) at_slow = k; else if (!strcmp(w, "untold_ecc")) at_untold = k; else if (!strcmp(w, "taking_ecc")) at_taking = k; else if (!strcmp(w, "ended_ecc")) at_ended = k;
    else if (!strcmp(w, "alloc_first")) alloc_first = k; else if (!strcmp(w, "launch_first")) launch_first = k;
    else if (!strcmp(w, "advise")) at_advise = k; else if (!strcmp(w, "home")) at_home = k; else if (!strcmp(w, "move_lost")) at_move_lost = k; else if (!strcmp(w, "slow_move_lost")) { at_move_lost = k; slow_move = 1; }
    else if (!strcmp(w, "grid")) most_blocks = k;
    else if (!strcmp(w, "marks")) lie = k; else if (!strcmp(w, "held")) most_held = k; else if (!strcmp(w, "made")) most_made = k; else if (!strcmp(w, "queries")) most_queries = k; else if (!strcmp(w, "end")) at_end = k; else if (!strcmp(w, "record")) at_record = k; else if (!strcmp(w, "slow_copy")) slow_copy_us = k; else if (!strcmp(w, "slow_alloc")) slow_alloc_ms = k; else if (!strcmp(w, "managed")) at_managed = k; else if (!strcmp(w, "copied")) at_copied = k; else if (!strcmp(w, "move_takes")) move_takes = k; else if (!strcmp(w, "home_takes")) home_takes = k; else if (!strcmp(w, "home_first")) home_first = 1; else if (!strcmp(w, "renew_late")) renew_late = 1; else if (!strcmp(w, "renew_wide")) renew_wide = 1; else if (!strcmp(w, "renew")) at_renew = k; else if (!strcmp(w, "launch_nomem")) at_launch_nomem = k; else if (!strcmp(w, "coherent")) coherent = 1;
  }
}
static int hit(long at, long count) { return at == 0 || (at > 0 && at == count); }

/* ---- the registry of blocks (strict memory) ---- */
enum { K_DEV = 1, K_MANAGED = 2, K_HOST = 4 };
typedef struct { uintptr_t p; size_t n; int kind, dev; } blk;
static blk *blks; static size_t nblks, capblks;
static void reg(void *p, size_t n, int kind) {   /* (under LOCK) */
  if (nblks == capblks) { capblks = capblks ? 2 * capblks : 256; blks = realloc(blks, capblks * sizeof *blks); if (!blks) abort(); }
  blks[nblks++] = (blk){ (uintptr_t)p, n, kind, here };
}
static int unreg(void *p, int kinds) { for (size_t i = 0; i < nblks; i++) if (blks[i].p == (uintptr_t)p && (blks[i].kind & kinds)) { if (blks[i].kind == K_DEV) held_of[blks[i].dev] -= (long)blks[i].n; blks[i] = blks[--nblks]; return 1; } return 0; }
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
  for (size_t i = 0; i < nblks; i++) if ((blks[i].kind & kinds) && p >= blks[i].p && p + n <= blks[i].p + blks[i].n && (blks[i].kind != K_DEV || blks[i].dev == here)) return 1;   /* (no peer access) */
  return 0;
}
static void inside(const char *what, const char *name, int arg, uintptr_t p, size_t n, int kinds) { if (n && !lies_in(p, n, kinds)) violation(what, name, arg, p, n); }

/* ---- (X176e) managed memory: two views of a shared memory object, a byte a granule of its state ---- */
#define GRAN ((uintptr_t)64 << 10)
typedef struct { uintptr_t prog; char *dev; size_t n; int fd, owner; uint8_t *rm, *dup, *took; } mblk;   /* took: the device took it once */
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
  if (madvise(prog, n, MADV_DONTFORK) || madvise(dev, n, MADV_DONTFORK)) abort();   /* (X289) managed memory is not there in the child of a fork */
  mblk *m = calloc(1, sizeof *m); size_t ng = (n + GRAN - 1) / GRAN;
  if (prog == MAP_FAILED || dev == MAP_FAILED || !m || !(m->rm = calloc(ng, 1)) || !(m->dup = calloc(ng, 1)) || !(m->took = calloc(ng, 1))) abort();
  m->prog = (uintptr_t)prog; m->dev = dev; m->n = n; m->fd = fd; m->owner = here;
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
static size_t glen(const mblk *m, uintptr_t g) { return m->n - g * GRAN < GRAN ? m->n - g * GRAN : GRAN; }
/* (V9a; under LOCK) the device of this context is lost: what it held alone is gone */
static void lose(void) {
  for (size_t i = 0; i < nmblks && !sticky; i++) if (mblks[i]->owner == here) for (uintptr_t g = 0; g * GRAN < mblks[i]->n; g++)
    if (mblks[i]->took[g] && !mblks[i]->dup[g] && !any_mapped(mblks[i]->prog + g * GRAN, glen(mblks[i], g))) memset(mblks[i]->dev + g * GRAN, 0xAB, glen(mblks[i], g));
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
static int ctx_obj[2]; static __thread void *cur[16]; static __thread int ncur;
static int current(void) { return ncur > 0; }
static void settle(void) { here = ncur > 0 && cur[ncur - 1] == &ctx_obj[1]; }
static void mine(int dev, const char *what) { if (dev != here) strict_text(what); }   /* (V9a) */
#define NEEDS_CONTEXT if (own_process(__func__), !current()) return INVALID_CONTEXT

/* ---- streams, run by threads of their own ---- */
typedef struct event { long gen, done_gen; CUresult err; int dev, tells, gone; } event;   /* gone: given back; tells: (V9a) who hears of its end is told of the loss at the next call */
enum { OP_KERNEL, OP_RECORD, OP_COPY, OP_WAIT, OP_PREFETCH };
typedef struct function function;
typedef struct op {
  struct op *next; int kind;
  function *f; uint64_t vals[PX_PARAMS]; int fate;             /* a kernel: its arguments' values, what becomes of it */
  unsigned blocks, threads; int wrong;                 /* (V7d) and its grid; (V11) */
  event *e; long gen;                                  /* an event recorded, or waited for (its generation) */
  void *dst; void *src; size_t n;                      /* a copy (src owned by the op where staged) */
} op;
typedef struct stream { op *head, *tail, *now; int busy, stuck, gone, dev, kernel, copy;   /* kernel, copy: the last command queued was one */
                        pthread_cond_t cv; pthread_t th; } stream;
enum { FATE_RUN, FATE_STUCK, FATE_STICKY, FATE_ECC, FATE_SLOW_ECC, FATE_SLOW, FATE_UNTOLD_ECC, FATE_TAKING_ECC, FATE_ENDED_ECC };
static int tell_of[2];   /* (V9a) the next event recorded is the one behind which the loss is told */
static int gone_of[2];   /* (V9a) what the device held is gone, and nobody has been told yet */
static stream *streams[64]; static int nstreams;
static int any_busy(void) { for (int i = 0; i < nstreams; i++) if (streams[i] && streams[i]->dev == here && (streams[i]->head || streams[i]->busy)) return 1; return 0; }
static int stream_busy(stream *s) { return s->head || s->busy; }
static void wait_all_idle(void) { while (any_busy()) pthread_cond_wait(&idle_cv, &mu); }   /* (under LOCK) */
static void execute(function *f, void **args);
static int operands(const char *n, const uint64_t *v, uintptr_t *p, size_t *len, int *writes);
static int pointer_args(const char *n, int *idx);
static const char *fname(const function *f);
static px_text *body_of(const function *f);
static void run_body(op *o);
static int one_block(uintptr_t p, uintptr_t q) {   /* p and q in one block of the device's own */
  for (size_t i = 0; i < nblks; i++) if (blks[i].kind == K_DEV && p >= blks[i].p && p < blks[i].p + blks[i].n) return q >= blks[i].p && q < blks[i].p + blks[i].n;
  return 0;
}
/* (V9a) a kernel begins: no copy still to be made in another stream goes into a block that it names (its stream had to wait for an event behind that copy) */
static void over_a_copy(const stream *s, const op *k) {
  for (int i = 0; i < nstreams; i++) if (streams[i] && streams[i] != s && streams[i]->dev == s->dev)
    for (const op *o = streams[i]->busy ? streams[i]->now : streams[i]->head; o; o = o == streams[i]->now && streams[i]->busy ? streams[i]->head : o->next)
      for (int v = 0; o->kind == OP_COPY && v < 8; v++) if (one_block((uintptr_t)o->dst, (uintptr_t)k->vals[v])) strict_text("a kernel names a block into which a copy is still to be made in another stream");
}
static struct { uintptr_t p; size_t n; } late_renew[2];   /* (V9e) */
static void *run_stream(void *x) {
  stream *s = x; here = s->dev;
  LOCK;
  for (;;) {
    while (!s->head && !s->gone) pthread_cond_wait(&s->cv, &mu);
    if (!s->head && s->gone) break;
    op *o = s->head; s->head = o->next; if (!s->head) s->tail = NULL;
    s->busy = 1; s->now = o;
    if (o->kind == OP_KERNEL) {
      over_a_copy(s, o);
      if (o->fate == FATE_STUCK) { s->stuck = 1; for (;;) pthread_cond_wait(&s->cv, &mu); }   /* (it never ends, nor what is behind it) */
      if (o->fate == FATE_SLOW) { UNLOCK; usleep(windows ? 2000000 : 3000000); LOCK; if (windows) pending = LAUNCH_TIMEOUT; }   /* (V7d; then as any) */
      if (o->fate == FATE_STICKY) pending = LAUNCH_FAILED;
      else if (o->fate == FATE_ECC) { lose(); pending = ECC; }
      else if (o->fate == FATE_SLOW_ECC) { UNLOCK; usleep(1500000); LOCK; lose(); pending = ECC; }
      else if (o->fate == FATE_TAKING_ECC) {
        UNLOCK; usleep(1500000); LOCK; uintptr_t op_p[4]; size_t op_n[4]; int op_w[4], no = body_of(o->f) ? 0 : operands(fname(o->f), o->vals, op_p, op_n, op_w);
        for (int i = 0; i < no; i++) device_takes(op_p[i], op_n[i], op_w[i]);
        lose(); pending = ECC;
      }
      else if (o->fate == FATE_UNTOLD_ECC) { lose(); gone_of[here] = 1; UNLOCK; usleep(1500000); LOCK; pending = ECC; }
      else if (!sticky && !pending && body_of(o->f)) run_body(o);   /* (V7d; it lets the lock go while the text runs) */
      else if (!sticky && !pending) {
        /* (X176e) the kernel works in the device's view; behind it the device holds its operands as the driver keeps them */
        uint64_t dv[8]; void *args[8]; int pi[8], np = pointer_args(fname(o->f), pi);
        memcpy(dv, o->vals, sizeof dv); for (int i = 0; i < np; i++) dv[pi[i]] = device_view(dv[pi[i]]);
        for (int i = 0; i < 8; i++) args[i] = &dv[i];
        UNLOCK; execute(o->f, args); LOCK;
        uintptr_t op_p[4]; size_t op_n[4]; int op_w[4], no = operands(fname(o->f), o->vals, op_p, op_n, op_w);
        if (o->wrong && no > 0) ((char *)device_view(op_p[no - 1]))[op_n[no - 1] / 16 * 8] ^= 1;   /* (V11: the last is what it writes) */
        for (int i = 0; i < no; i++) device_takes(op_p[i], op_n[i], op_w[i]);
        if (late_renew[s->dev].n) { memset((void *)(device_view(late_renew[s->dev].p) + late_renew[s->dev].n / 2 / 4096 * 4096), 0xd7, 4096); late_renew[s->dev].n = 0; }   /* (V9e) */
      }
      if (o->fate == FATE_ENDED_ECC) { lose(); tell_of[here] = 1; }
    } else if (o->kind == OP_RECORD) {
      if (pending) { o->e->err = pending; sticky = pending; pending = 0; }
      if (o->gen > o->e->done_gen) o->e->done_gen = o->gen;
      if (tell_of[here]) { tell_of[here] = 0; o->e->tells = 1; }
    } else if (o->kind == OP_COPY) {
      if (!sticky) { UNLOCK; if (slow_copy_us > 0) usleep((useconds_t)slow_copy_us); memcpy(o->dst, o->src, o->n); LOCK; }
      free(o->src);
    } else if (o->kind == OP_PREFETCH) {   /* (X176e) */
      const long takes = o->fate == 1 || o->fate == 3 ? move_takes : home_first && s->dev != (home_dev < 0 ? (home_dev = s->dev) : home_dev) ? 0 : home_takes;
      if (takes > 0) { UNLOCK; struct timespec ts = { takes / 1000, takes % 1000 * 1000000L }; nanosleep(&ts, NULL); LOCK; }
      if (o->fate == 2) { lose(); if (slow_move) { UNLOCK; usleep(1500000); LOCK; } sticky = ECC; }
      if (gone_of[here]) sticky = ECC;
      if (!sticky && o->fate == 3) {   /* (V9e) whole granules, without their contents */
        mblk *m = renew_wide ? mblk_of((uintptr_t)o->dst) : NULL;
        if (m) { uintptr_t lo = (uintptr_t)o->dst, hi = lo + o->n; if (lo > m->prog) lo -= GRAN; if (hi + GRAN <= m->prog + m->n) hi += GRAN; o->dst = (void *)lo; o->n = hi - lo; }
        device_takes((uintptr_t)o->dst, o->n, 0); if (renew_late) { late_renew[s->dev].p = (uintptr_t)o->dst; late_renew[s->dev].n = o->n; } else memset((void *)device_view((uintptr_t)o->dst), 0xd7, o->n);
      } else if (!sticky) { if (o->fate) device_takes((uintptr_t)o->dst, o->n, 0); else { UNLOCK; host_takes((uintptr_t)o->dst, o->n); LOCK; } }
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
  o->next = NULL; if (s->tail) s->tail->next = o; else s->head = o; s->tail = o; s->copy = o->kind == OP_COPY;
  pthread_cond_signal(&s->cv);
}

/* a call of the driver is over (lost_after:N): counted, and where it is the one, its device lost when what is queued there has run (a kernel that never ends is not waited for) */
static int calls_fd = -2; static __thread int told;   /* told: this thread's call answers with the loss, or with the context's end */
static void call_over(const int *counted) {
  if (!*counted) return;
  LOCK; read_env(); n_calls++;
  if (calls_fd == -2) { const char *f = getenv("PA68_FAKE_CALLS"); calls_fd = f && *f ? open(f, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0644) : -1; }
  if (calls_fd >= 0 && write(calls_fd, told ? "!" : ".", 1) < 0) {}
  told = 0;
  if (n_calls == lost_after || n_calls == failed_after) {
    const int lost = n_calls == lost_after;   /* (other threads call on while this one waits) */
    int was = here; if (lost_device >= 0) here = (int)lost_device;
    struct timespec t; clock_gettime(CLOCK_REALTIME, &t); t.tv_sec += 2; int late = 0;
    while (any_busy() && !late) late = pthread_cond_timedwait(&idle_cv, &mu, &t) != 0;
    if (lost) lose();
    sticky = lost ? ECC : LAUNCH_FAILED; here = was;
  }
  UNLOCK;
}
#define CALL int call_ __attribute__((cleanup(call_over), unused)) = 1;
static CUresult said(CUresult r) { if (r == ECC || r == LAUNCH_FAILED) told = 1; return r; }
CUresult cuInit(unsigned f) { CALL (void)f; LOCK; read_env(); UNLOCK; return said(no_device ? NO_DEVICE : OK); }
CUresult cuDriverGetVersion(int *v) { CALL *v = 13020; return said(OK); }
CUresult cuDeviceGetCount(int *n) { CALL *n = no_device ? 0 : told_devices > 0 ? (int)told_devices : 1 + two_devices; return said(OK); }
CUresult cuDeviceGet(CUdevice *d, int i) { CALL if (i < 0 || i > two_devices) return said(INVALID_VALUE); *d = i; return said(OK); }
CUresult cuDeviceGetName(char *b, int n, CUdevice d) { CALL (void)d; snprintf(b, (size_t)n, "a fake CUDA device"); return said(OK); }
CUresult cuDeviceTotalMem_v2(size_t *m, CUdevice d) { CALL (void)d; *m = (size_t)8 << 30; return said(OK); }
static CUresult uuid(unsigned char *u, CUdevice d) { for (int i = 0; i < 16; i++) u[i] = (unsigned char)((d ? 0xda : 0xfa) + i); return OK; }
#if !defined(PA68_FAKE_OLD) && !defined(PA68_FAKE_ANCIENT)
CUresult cuDeviceGetUuid_v2(unsigned char *u, CUdevice d) { CALL return said(uuid(u, d)); }
#endif
#if !defined(PA68_FAKE_ANCIENT)
CUresult cuDeviceGetUuid(unsigned char *u, CUdevice d) { CALL return said(uuid(u, d)); }
#endif
CUresult cuDeviceGetPCIBusId(char *b, int n, CUdevice d) { CALL snprintf(b, (size_t)n, "0000:0%d:00.0", d); return said(OK); }
CUresult cuDeviceGetAttribute(int *v, int a, CUdevice d) { CALL
  (void)d; read_env();
  switch (a) {
    case 1: *v = 1024; break; case 10: *v = 32; break; case 16: *v = 4; break; case 18: *v = 0; break;
    case 75: *v = 8; break; case 76: *v = 9; break;
    case 83: *v = !no_managed; break; case 89: *v = !no_managed && !windows; break; case 17: *v = windows; break;
    case 101: *v = coherent; break;
    case 88: *v = !windows; break;   /* (pageable memory access announced, as the 4090 does: the backend must not use it) */
    default: *v = 0;
  }
  return said(OK);
}
CUresult cuDevicePrimaryCtxRetain(void **c, CUdevice d) { CALL *c = &ctx_obj[d]; return said(OK); }
static CUresult release(CUdevice d) {
  int was = here; here = d; LOCK; int calls = allocating; UNLOCK; if (calls) strict_text("cuDevicePrimaryCtxRelease while another thread's cuMemAlloc is under way");
  LOCK; wait_all_idle(); UNLOCK; here = was; return OK;
}   /* (waits for every stream: for ever behind a kernel that never ends) */
#if !defined(PA68_FAKE_OLD)
CUresult cuDevicePrimaryCtxRelease_v2(CUdevice d) { CALL return said(release(d)); }
#endif
CUresult cuDevicePrimaryCtxRelease(CUdevice d) { CALL return said(release(d)); }
CUresult cuCtxPushCurrent_v2(void *c) { CALL   /* (an entry pushes once and pops what it pushed: a deeper stack is one left behind) */
  if (c != &ctx_obj[0] && c != &ctx_obj[1]) return said(INVALID_CONTEXT);
  if (ncur == 8) strict_text("cuCtxPushCurrent: a context stack of 8 on one thread: an entry pushed the context and did not pop it");
  cur[ncur++] = c; settle(); return said(OK);
}
CUresult cuCtxPopCurrent_v2(void **c) { CALL if (ncur == 0) return said(INVALID_CONTEXT); void *x = cur[--ncur]; settle(); if (c) *c = x; return said(OK); }
CUresult cuMemGetInfo_v2(size_t *fr, size_t *tot) { CALL NEEDS_CONTEXT; *fr = (size_t)7 << 30; *tot = (size_t)8 << 30; return said(sticky); }

typedef struct { char *text; int contract, approx_div, dev; px_text *body; } module;   /* (V7d) body: the text of a body, read */
struct function { module *m; char name[64]; };
/* (V7d) the driver's compiler apart from the load: a state that owns what it made until it is destroyed */
#define CUBIN "\177pa68fakecubin\n"
typedef struct { char *text, *made, *log; size_t made_n, cap; } linker;
CUresult cuLinkCreate_v2(unsigned n, int *opts, void **vals, void **st) { CALL
  read_env(); NEEDS_CONTEXT;
  linker *k = calloc(1, sizeof *k);
  for (unsigned i = 0; i < n; i++) if (opts[i] == 5) k->log = vals[i]; else if (opts[i] == 6) k->cap = (size_t)(uintptr_t)vals[i];   /* (the error log: 5 the buffer, 6 its size) */
  *st = k; return said(OK);
}
CUresult cuLinkAddData_v2(void *st, int type, void *data, size_t size, const char *name, unsigned n, int *opts, void **vals) { CALL
  (void)name; (void)n; (void)opts; (void)vals; linker *k = st; const char *t = data;
  if (type != 1 || !size || t[size - 1] != 0 || strlen(t) + 1 != size) strict_text("cuLinkAddData: a PTX text (type 1) with its size, the null character included");
  if (slow_build_ms > 0) { struct timespec ts = { slow_build_ms / 1000, (slow_build_ms % 1000) * 1000000L }; nanosleep(&ts, NULL); }
  if (body_build_fail || (body_build_fail64 && strstr(t, ".rn.f64"))) {
    if (k->log && k->cap) snprintf(k->log, k->cap, "the fake driver refuses a body's text\n(PA68_FAKE_DRIVER=body_build_fail)");
    return said(INVALID_PTX);
  }
  k->text = strdup(t); return said(OK);
}
CUresult cuLinkComplete(void *st, void **cubin, size_t *size) { CALL
  linker *k = st; if (!k->text) return said(INVALID_VALUE);
  if (body_build_nomem) return said(OOM);
  size_t h = strlen(CUBIN); k->made_n = h + strlen(k->text) + 1; k->made = malloc(k->made_n);
  memcpy(k->made, CUBIN, h); strcpy(k->made + h, k->text); *cubin = k->made; *size = k->made_n; return said(OK);
}
CUresult cuLinkDestroy(void *st) { CALL   /* (what it made is no image any more: overwritten, and kept, so that a load of it is seen) */
  linker *k = st; if (k->made) memset(k->made, 0xdb, k->made_n);
  if (k->log && k->cap) k->log[k->cap - 1] = 0;
  free(k->text); free(k); return said(OK);
}
CUresult cuModuleLoadDataEx(void **mp, const void *img, unsigned n, int *opts, void **vals) { CALL
  (void)n; (void)opts; (void)vals; read_env(); NEEDS_CONTEXT;
  if (ptx_fail) return said(INVALID_PTX);
  const char *t = img; size_t h = strlen(CUBIN);
  if ((unsigned char)t[0] == 0xdb) strict_text("the image of a module is one its link state took with it (cuLinkDestroy)");
  if (!strncmp(t, CUBIN, h)) t += h;
  module *m = calloc(1, sizeof *m); m->text = strdup(t); m->dev = here;
  if (strstr(m->text, ".entry pa_vecbody(")) {   /* (V7d) a body's */
    LOCK; CUresult s = sticky; int busy = any_busy(); UNLOCK;
    if (s) return said(s);
    if (busy) strict_text("a body's module is loaded while the context has something to do (the load waits for all of it, for ever behind a kernel that never ends)");
    if (body_load_nomem) return said(OOM);
    if (body_build_lost) { LOCK; lose(); sticky = ECC; UNLOCK; return said(ECC); }
    m->body = calloc(1, sizeof *m->body);
    if (!px_read(m->body, m->text)) { char b[300]; snprintf(b, sizeof b, "the PTX of a body: %s", m->body->why); strict_text(b); }
    *mp = m; return said(OK);
  }
  static const char *const plain[] = { "mul.f32 ", "add.f32 ", "mul.f64 ", "add.f64 ", "sub.f32 ", "sub.f64 " };
  for (size_t i = 0; i < sizeof plain / sizeof plain[0]; i++) if (strstr(m->text, plain[i])) m->contract = 1;
  m->approx_div = strstr(m->text, "div.approx") || strstr(m->text, "div.full");
  *mp = m; return said(OK);
}
CUresult cuModuleGetFunction(void **fp, void *mp, const char *name) { CALL
  module *m = mp; char pat[96]; snprintf(pat, sizeof pat, ".entry %s(", name);
  if (!strstr(m->text, pat)) return said(NOT_FOUND);
  function *f = calloc(1, sizeof *f); f->m = m; snprintf(f->name, sizeof f->name, "%s", name); *fp = f; return said(OK);
}
CUresult cuModuleUnload(void *m) { CALL (void)m; return said(OK); }
CUresult cuStreamCreate(void **sp, unsigned f) { CALL
  (void)f; NEEDS_CONTEXT;
  stream *s = calloc(1, sizeof *s); pthread_cond_init(&s->cv, NULL); s->dev = here;
  LOCK;
  int k = 0; while (k < nstreams && streams[k]) k++;
  if (k == 64) { UNLOCK; free(s); return said(OOM); }
  streams[k] = s; if (k == nstreams) nstreams++;
  pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED);
  int bad = pthread_create(&s->th, &a, run_stream, s);
  if (bad) { streams[k] = NULL; UNLOCK; free(s); return said(OOM); }
  CUresult r = sticky; UNLOCK;
  *sp = s; return said(r);
}
CUresult cuStreamQuery(void *sp) { CALL stream *s = sp; LOCK; CUresult r = sticky_of[s->dev] ? sticky_of[s->dev] : stream_busy(s) ? NOT_READY : OK; UNLOCK; call_ = r != NOT_READY; return said(r); }
CUresult cuStreamSynchronize(void *sp) { CALL stream *s = sp; LOCK; while (stream_busy(s)) pthread_cond_wait(&idle_cv, &mu); if (pending_of[s->dev]) { sticky_of[s->dev] = pending_of[s->dev]; pending_of[s->dev] = 0; } CUresult r = sticky_of[s->dev]; UNLOCK; return said(r); }
CUresult cuStreamDestroy_v2(void *sp) { CALL stream *s = sp; LOCK; s->gone = 1; pthread_cond_signal(&s->cv); UNLOCK; return said(OK); }   /* (at once: it goes when it has run) */
static void there(const event *e) { if (e->gone) strict_text("an event is used that was given back"); }
CUresult cuStreamWaitEvent(void *sp, void *ep, unsigned f) { CALL
  (void)f; stream *s = sp; event *e = ep; there(e); LOCK;
  if (e->done_gen < e->gen) { op *o = calloc(1, sizeof *o); o->kind = OP_WAIT; o->e = e; o->gen = e->gen; enqueue(s, o); }
  CUresult r = sticky; UNLOCK; return said(r);
}
CUresult cuEventCreate(void **e, unsigned f) { CALL (void)f; NEEDS_CONTEXT; *e = calloc(1, sizeof(event)); ((event *)*e)->dev = here; return said(sticky); }
CUresult cuEventRecord(void *ep, void *sp) { CALL
  event *e = ep; stream *s = sp; there(e); if (e->dev != s->dev) strict_text("cuEventRecord: an event of one context recorded in a stream of the other"); LOCK;
  if (s->copy && hit(at_copied, ++n_copied)) { s->copy = 0; UNLOCK; return said(OOM); }
  int behind = s->kernel; s->kernel = 0; if ((behind && hit(at_end, ++n_end)) || hit(at_record, ++n_record)) { UNLOCK; return said(OOM); }
  op *o = calloc(1, sizeof *o); o->kind = OP_RECORD; o->e = e; o->gen = ++e->gen; enqueue(s, o);
  CUresult r = sticky; UNLOCK; return said(r);
}
CUresult cuEventQuery(void *ep) { CALL
  event *e = ep; there(e); LOCK; if (++n_queries > most_queries && most_queries >= 0) strict_text("cuEventQuery was asked more often than `queries' allows");
  if (e->tells && e->done_gen >= e->gen) { e->tells = 0; sticky_of[e->dev] = ECC; UNLOCK; return said(OK); }
  CUresult r = e->err ? e->err : sticky_of[e->dev] ? sticky_of[e->dev] : e->done_gen >= e->gen ? OK : NOT_READY; UNLOCK; call_ = r != NOT_READY; return said(r); }
CUresult cuEventDestroy_v2(void *e) { CALL there(e); ((event *)e)->gone = 1; return said(OK); }   /* (a stream may still record it: it is kept) */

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
  if (o->wrong) ((char *)device_view(res))[n / 2 * t->result_bytes] ^= 1;   /* (V11) */
  for (int k = 1; k < nrd - 1; k++) device_takes(rd[k].p, rd[k].n, 0);
  device_takes(wr[0].p, wr[0].n, 1);
  free(rd);
}

static CUresult take(CUdeviceptr *p, size_t bytes, size_t align, int kind) {
  NEEDS_CONTEXT;
  LOCK; read_env(); long k = ++n_alloc; long kd = kind == K_DEV ? ++n_alloc_dev : 0; CUresult s = sticky; UNLOCK;
  if (s) return s;
  if (kind == K_MANAGED && no_managed) return NOT_SUPPORTED;
  if (hit(at_alloc, k) || (alloc_from > 0 && k >= alloc_from) || bytes > ((size_t)4 << 30) || (alloc_first > 0 && kind == K_DEV && kd <= alloc_first)) return OOM;
  void *q = NULL;
  if (kind == K_MANAGED) { if (!(q = managed_new(bytes ? bytes : 8))) return OOM; }   /* (X176e: fresh, nothing mapped) */
  else { if (posix_memalign(&q, align, bytes ? bytes : 8) != 0) return OOM; memset(q, 0, bytes); }
  *p = (CUdeviceptr)(uintptr_t)q;
  LOCK; reg(q, bytes ? bytes : 8, kind); if (kind == K_DEV) held_of[here] += (long)(bytes ? bytes : 8);
  if (kind == K_DEV && ++n_made > most_made && most_made >= 0) strict_text("the driver was asked for memory more often than `made' allows");
  if (most_held >= 0 && held_of[here] > most_held) strict_text("more device memory handed out than `held' allows"); UNLOCK;
  return OK;
}
CUresult cuMemAlloc_v2(CUdeviceptr *p, size_t bytes) { CALL
  LOCK; read_env(); allocating++; UNLOCK;
  if (slow_alloc_ms > 0) { struct timespec ts = { slow_alloc_ms / 1000, (slow_alloc_ms % 1000) * 1000000L }; nanosleep(&ts, NULL); }
  CUresult r = take(p, bytes, 256, K_DEV); LOCK; allocating--; UNLOCK; return said(r);
}
CUresult cuMemAllocManaged(CUdeviceptr *p, size_t bytes, unsigned f) { CALL (void)f;
  LOCK; read_env(); if (hit(at_managed, ++n_managed)) sticky = LAUNCH_FAILED;
  CUresult r = sticky; UNLOCK; if (r) return said(r);
  return said(take(p, bytes, (size_t)2 << 20, K_MANAGED)); }
static CUresult give(void *p, int kinds) {   /* (measured: a free waits until no stream runs anything) */
  NEEDS_CONTEXT;
  LOCK; wait_all_idle(); int known = unreg(p, kinds), shared = known && managed_free(p); UNLOCK;
  if (!known) return INVALID_VALUE;
  if (!shared) free(p);
  return sticky;
}
CUresult cuMemFree_v2(CUdeviceptr p) { CALL return said(give((void *)(uintptr_t)p, K_DEV | K_MANAGED)); }
CUresult cuMemAllocHost_v2(void **p, size_t bytes) { CALL NEEDS_CONTEXT; *p = calloc(1, bytes); if (!*p) return said(OOM); LOCK; reg(*p, bytes, K_HOST); UNLOCK; return said(OK); }
CUresult cuMemFreeHost(void *p) { CALL return said(give(p, K_HOST)); }
CUresult cuMemcpyHtoDAsync_v2(CUdeviceptr d, const void *src, size_t n, void *sp) { CALL
  NEEDS_CONTEXT;
  stream *s = sp; mine(s->dev, "cuMemcpyHtoDAsync: a stream of the other device's context"); LOCK; inside("copy to the device", "HtoD", 0, (uintptr_t)d, n, K_DEV | K_MANAGED);
  int pinned = lies_in((uintptr_t)src, n, K_HOST);
  if (!pinned) while (stream_busy(s)) pthread_cond_wait(&idle_cv, &mu);   /* (pageable: staged, behind what the stream runs: measured) */
  CUresult r = sticky;
  if (!r) { op *o = calloc(1, sizeof *o); o->kind = OP_COPY; o->dst = (void *)(uintptr_t)d; o->src = malloc(n ? n : 1); o->n = n; memcpy(o->src, src, n); enqueue(s, o); }
  UNLOCK; return said(r);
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
CUresult cuMemcpyDtoH_v2(void *d, CUdeviceptr s, size_t n) { CALL   /* (the legacy stream: it waits for no other stream: measured) */
  NEEDS_CONTEXT;
  LOCK; read_env(); inside("copy home", "DtoH", 1, (uintptr_t)s, n, K_DEV | K_MANAGED); const long nth = ++n_home; if (hit(at_home, nth)) { lose(); sticky = ECC; } CUresult r = sticky; UNLOCK;
  if (!r) memcpy(d, (void *)(uintptr_t)s, n);
  if (!r && hit(at_home_ended, nth)) { LOCK; lose(); sticky = ECC; UNLOCK; }   /* (V11) */
  if (!r && lie > 0) for (int i = 0; i < 64; i++) if (marks_at[i] && (s == marks_at[i] || s == marks_at[i] + 16)) { lie_of_marks(d, n, s == marks_at[i]); break; }
  return said(r);
}
#if !defined(PA68_FAKE_OLD)
CUresult cuMemPrefetchAsync_v2(CUdeviceptr p, size_t n, CUmemLocation l, unsigned f, void *s) { CALL
  (void)f; NEEDS_CONTEXT; mine(((stream *)s)->dev, "cuMemPrefetchAsync: a stream of the other device's context");
  LOCK; inside("prefetch", "prefetch", 0, (uintptr_t)p, n, K_MANAGED); CUresult r = sticky;
  if (!r) { op *o = calloc(1, sizeof *o); o->kind = OP_PREFETCH; o->dst = (void *)(uintptr_t)p; o->n = n; o->fate = l.type == 1 ? 1 : hit(at_move_lost, ++n_moves_home) ? 2 : 0; enqueue(s, o); }   /* (X176e) */
  UNLOCK; return said(r);
}
/* (V9e) the one call for a discard and a prefetch: the runtime gives it one range of whole granules of 64 KiB (anything else is STRICT: a page's neighbours would
   lose theirs) */
CUresult cuMemDiscardAndPrefetchBatchAsync(CUdeviceptr *p, size_t *n, size_t count, CUmemLocation *loc, size_t *at, size_t nloc, unsigned long long flags, void *sp) { CALL
  NEEDS_CONTEXT; mine(((stream *)sp)->dev, "cuMemDiscardAndPrefetchBatchAsync: a stream of the other device's context");
  if (count != 1 || nloc != 1 || at[0] != 0 || flags || loc[0].type != 1) return said(INVALID_VALUE);
  if (p[0] % 65536 || n[0] % 65536) strict_text("cuMemDiscardAndPrefetchBatchAsync: a range that is no run of whole granules");
  LOCK; read_env(); inside("renew", "renew", 0, (uintptr_t)p[0], n[0], K_MANAGED); CUresult r = sticky; if (!r && hit(at_renew, ++n_renew)) r = UNKNOWN;
  if (!r) { op *o = calloc(1, sizeof *o); o->kind = OP_PREFETCH; o->dst = (void *)(uintptr_t)p[0]; o->n = n[0]; o->fate = 3; enqueue(sp, o); }
  UNLOCK; return said(r);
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
CUresult cuMemAdvise(CUdeviceptr p, size_t n, int advice, CUdevice d) { CALL (void)d; return said(advise(p, n, advice)); }
#if !defined(PA68_FAKE_OLD) && !defined(PA68_FAKE_ANCIENT)
CUresult cuMemAdvise_v2(CUdeviceptr p, size_t n, int advice, CUmemLocation l) { CALL (void)l; return said(advise(p, n, advice)); }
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
      else if (op == 4) r[i] = px_root_f(a[i]);
      else if (op == 5) ((double *)r)[i] = px_root_d(((double *)a)[i]);
      else if (op == 6) r[i] = px_narrow(((double *)a)[i]);
      else if (op == 7) r[i] = px_narrow_l(((int64_t *)a)[i]);
      else if (f->m->contract || (px_roots & 8)) r[i] = fmaf(a[i], b[i], b[m - 1 - i]);
      else { volatile float p = a[i] * b[i]; r[i] = p + b[m - 1 - i]; }
    }
  } else if (sscanf(n, "pa_rounds_%d", &op) == 1) {
    double *r = PTR(double, 0); int64_t m = P(int64_t, 1);
    for (int64_t i = 0; i < m; i++) r[i] = (double)i;
  }
}
CUresult cuLaunchKernel(void *fp, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz, unsigned sh, void *sp, void **args, void **extra) { CALL
  (void)gy; (void)gz; (void)by; (void)bz; (void)sh; (void)extra;
  NEEDS_CONTEXT;
  function *f = fp; stream *s = sp; mine(s->dev, "cuLaunchKernel: a stream of the other device's context"); mine(f->m->dev, "cuLaunchKernel: a kernel of the other device's context");
  int z[PX_PARAMS]; int na = arg_sizes(f->name, z);
  const int trap = !strcmp(f->name, "pa_trap"); if (na == 0 && !trap) return said(INVALID_VALUE);
  LOCK; read_env();
  if (sticky) { UNLOCK; return said(sticky); }
  long c = ++n_launch;
  if (hit(at_launch, c)) { UNLOCK; return said(LAUNCH_OUT_OF_RESOURCES); }
  if ((launch_first > 0 && c <= launch_first) || hit(at_launch_nomem, c)) { UNLOCK; return said(OOM); }
  check_args(f, args);
  op *o = calloc(1, sizeof *o); o->kind = OP_KERNEL; o->f = f; o->blocks = f->m->body && most_blocks > 0 && most_blocks < (long)gx ? (unsigned)most_blocks : gx; o->threads = bx;
  for (int i = 0; i < na; i++) memcpy(&o->vals[i], args[i], (size_t)z[i]);
  /* (V9a) a block of marks that was given back and is something else to this kernel holds no marks any more: marks:K falsified a result there */
  for (int i = 0; i < na; i++) if (z[i] == 8 && !(f->m->body && i == 4)) for (int j = 0; j < 64; j++) if (marks_at[j]) { CUdeviceptr v; memcpy(&v, args[i], 8); if (v == marks_at[j]) marks_at[j] = 0; }
  long k = ++n_kernel;
  o->fate = hit(at_late, k) ? FATE_STUCK : trap || hit(at_sticky, k) ? FATE_STICKY : hit(at_ecc, k) ? FATE_ECC : hit(at_slow, k) ? FATE_SLOW_ECC : hit(at_untold, k) ? FATE_UNTOLD_ECC : hit(at_taking, k) ? FATE_TAKING_ECC : hit(at_ended, k) ? FATE_ENDED_ECC : hit(at_slow_run, k) ? FATE_SLOW : FATE_RUN;
  o->wrong = hit(at_wrong, k); enqueue(s, o); s->kernel = 1;
  UNLOCK;
  return said(OK);
}
