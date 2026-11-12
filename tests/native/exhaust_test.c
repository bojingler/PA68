/* exhaust_test.c - memory the system refuses to the system layer's own allocations is the program failure `resource
   exhaustion` (manifest 10), status 71, not an abort of the layer's language runtime (status 134).  The collector's
   tables meet a refusal only by chance (the endless allocation of tests/limits under a data limit of 4 or 8 GiB,
   not of 5); here one allocation of the layer is refused for certain: the copy it takes of a file's name.  The
   name is 2 GiB of null characters, mapped for reading only, which a data limit does not count; the copy is
   writable memory, and the data limit is 512 MiB.  Run by `make check-limits`, which wants status 71. */
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/resource.h>
extern int32_t pa68_sys_open(const uint8_t *path, size_t len, int32_t mode);
int main(void) {
  size_t n = (size_t)2 << 30;
  uint8_t *name = (uint8_t *)mmap(NULL, n, PROT_READ, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if (name == MAP_FAILED) { fprintf(stderr, "exhaust_test: no mapping\n"); return 2; }
  struct rlimit r = { (rlim_t)512 << 20, (rlim_t)512 << 20 };
  if (setrlimit(RLIMIT_DATA, &r) != 0) { fprintf(stderr, "exhaust_test: no data limit\n"); return 2; }
  int32_t fd = pa68_sys_open(name, n, 0);
  fprintf(stderr, "exhaust_test: the copy of the name was not refused (the open yielded %d)\n", (int)fd);
  return 1;
}
