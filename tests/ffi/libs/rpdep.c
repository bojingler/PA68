/* (X235, round four, the third review's F7) a dependency of a library with a run path of its own: FN yields VAL (one
   source, built into several directories with several values by the Makefile's $(RT)/ffirp.made) */
#include <stdint.h>
int64_t FN(void) { return VAL; }
#ifdef LABS
/* (one of them defines a function of the C library too: the linked program takes the C library's, which its order puts
   before a library's dependency, and so does every engine) */
long labs(long x) { return 9999 + 0 * x; }
#endif
