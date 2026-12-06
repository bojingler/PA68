/* swaplink - a link made to name another file when a text read through it is closed (X194).  Loaded before the C
   library (LD_PRELOAD) by tests/tools/liblink-check.py:

     PA68_SWAP_SUFFIX  the file watched: a descriptor whose file the kernel names by a path that ends so
     PA68_SWAP_LINK    the link that is swapped
     PA68_SWAP_TO      what it names afterwards

   A descriptor of the file watched from which bytes are read is marked; when a marked descriptor is closed, the link
   is made to name PA68_SWAP_TO (a fresh link renamed over it), once.  A tool reads a unit's text and closes the file;
   whatever it decides of the unit after that must not depend on what the link names then.  A descriptor that is only
   opened and closed (a look whether the file is there) is not marked. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/syscall.h>
static char marked[65536];
static int done;
static int watched(int fd) {
  const char *want = getenv("PA68_SWAP_SUFFIX");
  char link[64], name[4096];
  ssize_t n;
  size_t w;
  if (!want || fd < 0 || fd >= (int) sizeof marked) return 0;
  snprintf(link, sizeof link, "/proc/self/fd/%d", fd);
  n = readlink(link, name, sizeof name - 1);
  if (n < 0) return 0;
  name[n] = 0;
  w = strlen(want);
  return (size_t) n >= w && strcmp(name + n - w, want) == 0;
}
static ssize_t note(int fd, ssize_t got) {
  if (got > 0 && fd >= 0 && fd < (int) sizeof marked && !marked[fd] && watched(fd)) marked[fd] = 1;
  return got;
}
ssize_t read(int fd, void *p, size_t n) { return note(fd, syscall(SYS_read, fd, p, n)); }
ssize_t pread(int fd, void *p, size_t n, off_t at) { return note(fd, syscall(SYS_pread64, fd, p, n, at)); }
ssize_t pread64(int fd, void *p, size_t n, off64_t at) { return note(fd, syscall(SYS_pread64, fd, p, n, at)); }
ssize_t __read_chk(int fd, void *p, size_t n, size_t room) { (void) room; return read(fd, p, n); }
ssize_t __pread_chk(int fd, void *p, size_t n, off_t at, size_t room) { (void) room; return pread(fd, p, n, at); }
ssize_t __pread64_chk(int fd, void *p, size_t n, off64_t at, size_t room) { (void) room; return pread64(fd, p, n, at); }
int close(int fd) {
  if (fd >= 0 && fd < (int) sizeof marked && marked[fd]) {
    marked[fd] = 0;
    if (!done) {
      const char *lnk = getenv("PA68_SWAP_LINK"), *to = getenv("PA68_SWAP_TO");
      done = 1;
      if (lnk && to) {
        char fresh[4200];
        snprintf(fresh, sizeof fresh, "%s.swap", lnk);
        unlink(fresh);
        if (symlink(to, fresh) == 0) rename(fresh, lnk);
      }
    }
  }
  return syscall(SYS_close, fd);
}
