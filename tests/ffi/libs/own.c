/* (X256) a library that defines names other parts of the process have as well, and calls them itself: the C library's (labs,
   optind), libm's (cbrt), one of the tools that the bootstrap compiler builds (pa68_whole_byte), names a compiled program has
   for its routines (pa_r17 natively, r17 through C) and its start (main), two of PA/68's runtime (pa_x_mem_copy, pa_status).
   Every one yields V, so what a caller gets says whose function it called.  Compiled with V = 77 (libpa68ffiown.so), with
   another value (libpa68ffiowntwo.so), bound to itself by the linker (libpa68ffiownsym.so), and with cbrt and
   pa68_whole_byte alone, to be preloaded (libpa68ffiownpre.so) */
#include <stdint.h>
#ifndef V
#define V 77
#endif
double cbrt(double x) { (void)x; return V; }
int64_t pa68_whole_byte(int64_t i) { (void)i; return V; }
#ifndef FEW
long labs(long i) { (void)i; return V; }
int optind = V;
int64_t pa_r17(int64_t i) { (void)i; return V; }
int64_t r17(int64_t i) { (void)i; return V; }
int64_t main(int64_t i) { (void)i; return V; }
int64_t pa_x_mem_copy(int64_t i) { (void)i; return V; }
int64_t pa_status = V;
__thread int64_t ffiown_word = V;
#ifndef NAMED
#define NAMED ffiown_named
#endif
int64_t NAMED(int64_t k) {
  switch (k) {
    case 1: return labs(-3);
    case 2: return (int64_t)cbrt(8.0);
    case 3: return optind;
    case 4: return pa68_whole_byte(0);
    case 5: return pa_r17(0);
    case 6: return r17(0);
    case 7: return main(0);
    case 8: return pa_x_mem_copy(0);
    case 9: return pa_status;
  }
  return -1;
}
#endif
