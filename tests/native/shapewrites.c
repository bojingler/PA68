/* shapewrites - what the system answers to a write and to a request for storage, made to order (X99).  Loaded
   before the C library (LD_PRELOAD) by tests/tools/cannotwrite-check.py and tests/tools/heldtext-check.py, for
   the answers that no file and no device give on demand:

     PA68_SHAPE_FILE=text    the writes that are shaped: those to a descriptor whose file's name ends with this text
     PA68_SHAPE_PIECE=n      such a write takes n bytes at the most
     PA68_SHAPE_INTERRUPT=1  of such writes the first, the third and so on are interrupted (EINTR) and take nothing
     PA68_SHAPE_FULL=n       after n bytes in all such a write fails, the device is full (ENOSPC); the write that
                             crosses n takes what is left before it
     PA68_SHAPE_ONCE=k       the k-th of such writes fails so and takes nothing; the writes behind it are taken
     PA68_SHAPE_STORAGE=n    a request to make a block n bytes large (realloc) is refused: no storage (ENOMEM)
     PA68_SHAPE_COUNT=file   when the process ends, a line goes to the end of this file: the program's name, the
                             shaped writes, the bytes they took, the requests for storage refused

   A tool of the bootstrap stage writes a text file from a block that doubles (src/sysio/wholefile.c): 65536
   bytes, then twice that, and so on, by realloc.  A write that the system takes in pieces or interrupts is gone
   on with until the text is whole; a full device and a block that cannot grow are said ("cannot write FILE"),
   and so is a write that fails once, whatever is taken behind it: the text has a gap then.  A compiler that
   PA/68 built writes through its runtime, in blocks of the lines it holds: the same answers are tried on it. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/syscall.h>
extern void *__libc_realloc(void *, size_t);
static long shaped, taken, refused, turn;
static long number(const char *name) { const char *v = getenv(name); return v ? atol(v) : -1; }
static int ours(int fd) {
  const char *want = getenv("PA68_SHAPE_FILE");
  char link[64], name[4096];
  if (!want) return 0;
  snprintf(link, sizeof link, "/proc/self/fd/%d", fd);
  ssize_t n = readlink(link, name, sizeof name - 1);
  if (n < 0) return 0;
  name[n] = 0;
  size_t w = strlen(want);
  return (size_t) n >= w && strcmp(name + n - w, want) == 0;
}
ssize_t write(int fd, const void *p, size_t n) {
  if (!ours(fd)) return syscall(SYS_write, fd, p, n);
  long piece = number("PA68_SHAPE_PIECE"), full = number("PA68_SHAPE_FULL");
  __atomic_add_fetch(&shaped, 1, __ATOMIC_RELAXED);
  if (number("PA68_SHAPE_INTERRUPT") > 0 && (turn++ & 1) == 0) { errno = EINTR; return -1; }
  if (number("PA68_SHAPE_ONCE") == shaped) { errno = ENOSPC; return -1; }
  if (full >= 0) {
    if (taken >= full) { errno = ENOSPC; return -1; }
    if ((long) n > full - taken) n = (size_t) (full - taken);
  }
  if (piece > 0 && (long) n > piece) n = (size_t) piece;
  ssize_t put = syscall(SYS_write, fd, p, n);
  if (put > 0) taken += put;
  return put;
}
void *realloc(void *p, size_t n) {
  long none = number("PA68_SHAPE_STORAGE");
  if (none > 0 && n == (size_t) none) { __atomic_add_fetch(&refused, 1, __ATOMIC_RELAXED); errno = ENOMEM; return NULL; }
  return __libc_realloc(p, n);
}
static void report(void) {
  const char *name = getenv("PA68_SHAPE_COUNT");
  if (!name) return;
  int fd = (int) syscall(SYS_open, name, O_WRONLY | O_CREAT | O_APPEND, 0644);
  if (fd < 0) return;
  char text[256]; int n = snprintf(text, sizeof text, "%s %ld %ld %ld\n", program_invocation_short_name, shaped, taken, refused);
  syscall(SYS_write, fd, text, n); syscall(SYS_close, fd);
}
/* (a tool of the bootstrap stage ends through the C library's exit or through _exit: both report, once) */
static int told;
__attribute__((destructor)) static void at_the_end(void) { if (!told) { told = 1; report(); } }
void _exit(int status) { if (!told) { told = 1; report(); } syscall(SYS_exit_group, status); for (;;) continue; }
