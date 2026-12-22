/* (X235) a library linked with the versioned one (ver.c), found beside it: a program that names this one alone does not
   have the versioned function, on any engine */
#include <stdint.h>
int64_t ffiver_value(void);
int64_t ffiverwrap_eight(void) { return ffiver_value() + 1; }
