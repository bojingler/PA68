/* (M3) the C library of tests/sep/clib: a sum over a row lent by its elements, their number and their stride */
#include <stddef.h>
#include <stdint.h>
int64_t sepc_sum(const int64_t *e, size_t n, ptrdiff_t stride) {
  int64_t s = 0;
  for (size_t i = 0; i < n; i++) s += e[i * stride];
  return s;
}
