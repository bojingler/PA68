/* (X235) a library linked with the test library (libpa68ffitest.so, found beside it at run time): a program that names
   this one alone does not have the test library's functions, on any engine (the linker refuses a symbol that only a
   library's own dependency defines, and the engines that load look into the named library's file) */
#include <stdint.h>
int64_t ffitest_register(int64_t r);
int64_t ffiwrap_six(int64_t v) { return 6 * ffitest_register(v); }
