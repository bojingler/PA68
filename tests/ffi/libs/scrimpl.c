/* (X235, the second review's F6) a shared object whose file name has no .so, which a script for the linker names
   (libpa68ffiscr2.so): it needs a symbol no library has, and its line names it by its path */
#include <stdint.h>
int64_t ffi_nowhere_script(void);
int64_t ffiscr2(int64_t v) { return ffi_nowhere_script() + v; }
