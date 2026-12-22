/* (X235, the third review's F5) a member of an archive compiled -fPIE with a thread-local variable of its own (the
   local-exec model, which only an executable has): refused on every engine, with the same line */
#include <stdint.h>
static __thread int64_t ffipiet_n;
int64_t ffipiet_tick(int64_t v) { ffipiet_n += v; return ffipiet_n; }
