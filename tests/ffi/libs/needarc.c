/* (X235, the second review's F6) an archive's member that needs a symbol no library has: its line names the member */
#include <stdint.h>
int64_t ffi_nowhere_member(void);
int64_t ffineedarc(int64_t v) { return ffi_nowhere_member() + v; }
