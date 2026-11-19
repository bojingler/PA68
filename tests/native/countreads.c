/* countreads - how a program asks the system for what it reads (X98).  Loaded before the C library (LD_PRELOAD) by
   tests/tools/reads-check.py: `read` and `pread` count their calls and hand every one on; when the process ends,
   a line goes to the end of the file that PA68_COUNT_READS names: the program's name, the calls of read that asked
   for one byte from a descriptor other than the standard input, the other calls of read, the calls of pread.
   (A tool of the bootstrap stage read every text a byte a call: its library does, and a definition of read that
   stands before the C library's is the one it calls.) */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/syscall.h>
static long ones, others, places;
ssize_t read(int fd, void *p, size_t n) {
  if (n == 1 && fd != 0) __atomic_add_fetch(&ones, 1, __ATOMIC_RELAXED); else __atomic_add_fetch(&others, 1, __ATOMIC_RELAXED);
  return syscall(SYS_read, fd, p, n);
}
ssize_t pread(int fd, void *p, size_t n, off_t at) {
  __atomic_add_fetch(&places, 1, __ATOMIC_RELAXED);
  return syscall(SYS_pread64, fd, p, n, at);
}
ssize_t pread64(int fd, void *p, size_t n, off64_t at) {
  __atomic_add_fetch(&places, 1, __ATOMIC_RELAXED);
  return syscall(SYS_pread64, fd, p, n, at);
}
/* (a C compiler that checks the sizes of buffers calls these in the place of read and pread: the same counts) */
ssize_t __read_chk(int fd, void *p, size_t n, size_t room) { (void) room; return read(fd, p, n); }
ssize_t __pread_chk(int fd, void *p, size_t n, off_t at, size_t room) { (void) room; return pread(fd, p, n, at); }
ssize_t __pread64_chk(int fd, void *p, size_t n, off64_t at, size_t room) { (void) room; return pread64(fd, p, n, at); }
__attribute__((destructor)) static void report(void) {
  const char *name = getenv("PA68_COUNT_READS");
  if (!name) return;
  int fd = open(name, O_WRONLY | O_CREAT | O_APPEND, 0644);
  if (fd < 0) return;
  char text[256]; int n = snprintf(text, sizeof text, "%s %ld %ld %ld\n", program_invocation_short_name, ones, others, places);
  syscall(SYS_write, fd, text, n); close(fd);
}
