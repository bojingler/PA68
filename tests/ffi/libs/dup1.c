/* (X235) two libraries that define one function: a program that names both calls the first one's on every engine, as the
   system binds a linked program's symbol to the first library named that defines it */
#include <stdint.h>
int64_t ffidup_value(void) { return 1; }
