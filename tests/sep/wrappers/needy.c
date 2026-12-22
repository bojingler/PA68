/* (X235) a library that needs what no library has, beside the plug-in (plugin.c): both are told */
#include <stdint.h>
int64_t ffi_nowhere_needy(void);
int64_t needy_val(int64_t v) { return ffi_nowhere_needy() + v; }
