/* (X235, the second review's F2 and O3) a library that only another library of the program needs (libpa68ffidepb.so,
   which has no run path: it is found in the -L directory beside it, on every engine); ffiord_val is 1 here and 3 in
   libpa68ffidepc.so, which a program names: the named one is taken, as a linked program takes it */
#include <stdint.h>
int64_t ffidepa_base(void) { return 10; }
int64_t ffiord_val(void) { return 1; }
