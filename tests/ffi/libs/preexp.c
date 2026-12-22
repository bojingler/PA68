/* (X235, the third review's F2) a preloaded library that defines the function export.c defines, which the stage-0 tools
   export themselves: the preloaded one comes first for the linked program, and every engine looks past its own
   executable to find it */
#include <stdint.h>
int64_t pa68_whole_byte(int64_t i) { return 77 + 0 * i; }
