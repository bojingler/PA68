/* (X235) an archive's member: a library that exists only as an archive is linked into what links it, on every engine
   (the linker's reading of a library's name) */
#include <stdint.h>
int64_t ffiarch_seven(int64_t v) { return v + 7; }
