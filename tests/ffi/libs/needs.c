/* (X235) a library that needs a function of another library and is not linked with it: ffitest_register of the test
   library (tests/ffi/ffitest.c).  A program names both in link pragmats, in either order; one that names this one alone
   is refused on every engine (spec/foreign_interface.md 7).  Its constructor writes a line, so that its load shows */
#include <stdint.h>
#include <unistd.h>
int64_t ffitest_register(int64_t r);
__attribute__((constructor)) static void loaded(void) { static const char m[] = "[pa68ffineeds loaded]\n"; ssize_t w = write(2, m, sizeof m - 1); (void)w; }
int64_t ffineeds_four(int64_t v) { return 4 * ffitest_register(v); }
