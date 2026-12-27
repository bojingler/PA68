/* fakeocl_test.c - (V9a) OpenCL's driver double (tests/native/fakeocl.c) against the specification's rules of its queues, by the driver's own entries.  Run with the
   double's libOpenCL.so.1 first on the library path.  What it holds the double to:
   - a command that nobody has flushed does not run, however long one waits, and its event says that it stands there;
   - a flush runs all that stood in the queue, in the order in which it was queued, on a thread that is not the caller's;
   - a transfer between a buffer and the program's memory flushes its queue and waits for what stood before it; one into pinned memory is queued;
   - a flush that is refused runs nothing, and the next one that is taken runs all of it (flush:1);
   - a write that does not block stands in its queue and reads the program's memory when it runs, and a read likewise; a launch that waits for a write may name its buffer, another
     not (late_transfers);
   - the program is ended (STRICT) where a second launch names a buffer that a command of the first, not ended, names, and where a buffer is released
     while a command of the context has not ended. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>
#include <dlfcn.h>
typedef int32_t I;
static void *(*context)(const intptr_t *, uint32_t, void *const *, void *, void *, I *), *(*command_queue)(void *, void *, uint64_t, I *), *(*buffer)(void *, uint64_t, size_t, void *, I *);
static void *(*map)(void *, void *, uint32_t, uint64_t, size_t, size_t, uint32_t, void *const *, void **, I *);
static I (*fill)(void *, void *, const void *, size_t, size_t, size_t, uint32_t, void *const *, void **), (*reads)(void *, void *, uint32_t, size_t, size_t, void *, uint32_t, void *const *, void **);
static I (*writes)(void *, void *, uint32_t, size_t, size_t, const void *, uint32_t, void *const *, void **), (*flush)(void *), (*info)(void *, uint32_t, size_t, void *, size_t *), (*release)(void *);
static int checks, failed;
static void is(const char *what, int right) { checks++; if (!right) { printf("FAIL: %s\n", what); failed++; } }
static I status(void *ev) { I s = -99; info(ev, 0x11D3, sizeof s, &s, NULL); return s; }
static I ended(void *ev) { for (int i = 0; i < 5000 && status(ev) > 0; i++) usleep(1000); return status(ev); }
static void *c, *q, *x;
static void ends_by_abort(const char *what, void (*f)(void)) {
  pid_t child = fork();
  if (child == 0) { alarm(10); unsetenv("STRICT_LOG"); int nul = open("/dev/null", O_WRONLY); dup2(nul, 2); dup2(nul, 1); f(); _exit(0); }
  int st = 0; waitpid(child, &st, 0); is(what, WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT);
}
static void one_buffer_two_launches(void) { void *m = buffer(c, 1, 64, NULL, NULL); int v = 1; fill(q, m, &v, 4, 0, 4, 0, NULL, NULL); fill(q, m, &v, 4, 0, 4, 0, NULL, NULL); }
static void transfer_into_a_named_buffer(void) { void *m = buffer(c, 1, 64, NULL, NULL); int v = 1; fill(q, m, &v, 4, 0, 4, 0, NULL, NULL); writes(x, m, 0, 0, 4, &v, 0, NULL, NULL); }
static void released_too_soon(void) { void *m = buffer(c, 1, 64, NULL, NULL), *n = buffer(c, 1, 64, NULL, NULL); int v = 1; fill(q, m, &v, 4, 0, 4, 0, NULL, NULL); release(n); }
static void written_and_named(void) { void *m = buffer(c, 1, 64, NULL, NULL); int v = 1; writes(x, m, 0, 0, 4, &v, 0, NULL, NULL); fill(q, m, &v, 4, 0, 4, 0, NULL, NULL); }
int main(void) {
  void *h = dlopen("libOpenCL.so.1", RTLD_NOW); if (!h) { printf("fakeocl_test: no library\n"); return 1; }
#define S(f, n) if (!(*(void **)&f = dlsym(h, n))) { printf("fakeocl_test: no %s\n", n); return 1; }
  S(context, "clCreateContext") S(command_queue, "clCreateCommandQueue") S(buffer, "clCreateBuffer") S(map, "clEnqueueMapBuffer") S(fill, "clEnqueueFillBuffer") S(reads, "clEnqueueReadBuffer")
  S(writes, "clEnqueueWriteBuffer") S(flush, "clFlush") S(info, "clGetEventInfo") S(release, "clReleaseMemObject")
  char name[80] = ""; I (*plat)(void *, uint32_t, size_t, void *, size_t *); S(plat, "clGetPlatformInfo") plat(NULL, 0x0902, sizeof name, name, NULL);
  if (strcmp(name, "Fake OpenCL")) { printf("fakeocl_test: not the double\n"); return 1; }
  c = context(NULL, 0, NULL, NULL, NULL, NULL); q = command_queue(c, NULL, 0, NULL); x = command_queue(c, NULL, 0, NULL);
  int v = 5, w = 6, got = 0; void *e1 = NULL, *e2 = NULL, *e3 = NULL; char wide[16]; memset(wide, 9, sizeof wide);
  void *m = buffer(c, 1, 64, NULL, NULL), *pin = buffer(c, 17, 64, NULL, NULL); int *host = map(x, pin, 1, 3, 0, 64, 0, NULL, NULL, NULL); host[0] = -1;
  const char *inj = getenv("PA68_FAKE_DRIVER");
  if (inj && !strcmp(inj, "flush:1")) {
    fill(q, m, &v, 4, 0, 4, 0, NULL, &e1); is("the first flush is refused", flush(q) != 0); usleep(20000); is("and ran nothing", status(e1) == 3);
    is("the second is taken", flush(q) == 0); is("and runs what stood there", ended(e1) == 0);
    printf("fakeocl_test (flush:1): %d checks, %d failed\n", checks, failed); return failed != 0;
  }
  if (inj && !strcmp(inj, "late_transfers")) {
    writes(x, m, 0, 4, 4, &v, 0, NULL, &e1); fill(q, m, &w, 4, 0, 4, 1, &e1, &e2); is("a launch that waits for a write may name its buffer", 1);
    flush(q); usleep(20000); is("a write that does not block stands in its queue", status(e1) == 3 && status(e2) > 0);
    v = 8; is("a flush runs it", flush(x) == 0 && ended(e2) == 0 && status(e1) == 0); reads(q, m, 1, 4, 4, &got, 0, NULL, NULL); is("over what the program's memory holds then", got == 8);
    reads(q, m, 0, 4, 4, &got, 0, NULL, &e3); got = 0; usleep(20000); is("a read that does not block stands there too", status(e3) == 3 && got == 0 && flush(q) == 0 && ended(e3) == 0 && got == 8);
    v = 9; writes(x, m, 1, 4, 4, &v, 0, NULL, NULL); reads(q, m, 1, 4, 4, &got, 0, NULL, NULL); is("one that blocks is done within its call", got == 9);
    ends_by_abort("a launch that waits for no write ends the program where it names its buffer", written_and_named);
    printf("fakeocl_test (late_transfers): %d checks, %d failed\n", checks, failed); return failed != 0;
  }
  fill(q, m, &v, 4, 0, 4, 0, NULL, &e1); fill(q, m, wide, 16, 16, 16, 0, NULL, &e2); is("a read into pinned memory is queued", reads(q, m, 0, 0, 4, host, 0, NULL, &e3) == 0);
  usleep(30000); is("nothing runs that nobody has flushed", status(e1) == 3 && status(e2) == 3 && status(e3) == 3 && host[0] == -1);
  is("a flush runs it all", flush(q) == 0 && ended(e3) == 0); is("in the order queued", status(e1) == 0 && status(e2) == 0 && host[0] == 5);
  fill(q, m, &w, 4, 0, 4, 0, NULL, &e1); reads(q, m, 0, 0, 4, &got, 0, NULL, NULL); is("a read into the program's memory waits for what stands before it", got == 6 && status(e1) == 0);
  fill(q, m, &v, 4, 0, 4, 0, NULL, &e1); void *n = buffer(c, 1, 64, NULL, NULL); fill(x, n, &w, 4, 0, 4, 1, &e1, &e2); flush(x); usleep(20000);
  is("a command waits for the event of another queue", status(e2) > 0); flush(q); is("which has to be flushed", ended(e2) == 0 && status(e1) == 0);
  ends_by_abort("one buffer named by two launches ends the program", one_buffer_two_launches);
  ends_by_abort("a transfer into a buffer that a command names ends the program", transfer_into_a_named_buffer);
  ends_by_abort("a release while a command has not ended ends the program", released_too_soon);
  printf("fakeocl_test: %d checks, %d failed\n", checks, failed); return failed != 0;
}
