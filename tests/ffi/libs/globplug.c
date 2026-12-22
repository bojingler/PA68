/* (X235, round four) the plug-in global.c loads: it calls a function of libpa68ffiobj.so without being linked with it */
#include <stdint.h>
int64_t ffiobj_bump(void);
int64_t ffiglobplug_call(void) { return ffiobj_bump() > 0; }
