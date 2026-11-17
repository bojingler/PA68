/* countwrites - how many times a program asks the system to write (X76).  Loaded before the C library (LD_PRELOAD) by
   tests/tools/writes-check.py: `write` counts the calls for every descriptor but the standard error and hands every
   call on; when the process ends the count goes into the file that PA68_COUNT_WRITES names. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/syscall.h>
static long calls;
ssize_t write(int fd, const void *p, size_t n) {
  if (fd != 2) __atomic_add_fetch(&calls, 1, __ATOMIC_RELAXED);
  return syscall(SYS_write, fd, p, n);
}
__attribute__((destructor)) static void report(void) {
  const char *name = getenv("PA68_COUNT_WRITES");
  if (!name) return;
  int fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644);
  if (fd < 0) return;
  char text[32]; int n = snprintf(text, sizeof text, "%ld\n", calls);
  syscall(SYS_write, fd, text, n); close(fd);
}
