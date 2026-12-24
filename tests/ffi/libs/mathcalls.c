/* (X256) a library that calls a function of libm and one of the compiler's runtime, and asks whose ldexp it has, which libm
   and the C library both define */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <math.h>
#include <stdint.h>
#include <string.h>
#include <unwind.h>
static _Unwind_Reason_Code one(struct _Unwind_Context *c, void *n) { (void)c; ++*(int *)n; return _URC_NO_REASON; }
int64_t fficalls_power(int64_t k) { volatile double x = (double)k; return (int64_t)exp2(x); }
int64_t fficalls_frames(void) {
  int n = 0; Dl_info i;
  _Unwind_Backtrace(one, &n);
  return (n > 1) + 2 * (dladdr((void *)ldexp, &i) != 0 && strstr(i.dli_fname, "libm.so") != NULL);
}
