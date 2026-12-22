/* (X235, round four) a library linked with dsob.c, whose function it calls */
#include <stdint.h>
int64_t ffidsob_f(int64_t);
int64_t ffidsoa_f(int64_t v) { return ffidsob_f(v) + 1; }
