/* (X235) a library whose constructor writes a line: a library a link pragmat names is part of the program on every
   engine whether or not the program calls a function of it (spec/foreign_interface.md 7), and the constructors of the
   libraries run before the program, in the reverse of the order the pragmats name them */
#include <stdint.h>
#include <unistd.h>
static int64_t runs = 0;
__attribute__((constructor)) static void loaded(void) { static const char m[] = "[pa68ffictor loaded]\n"; ssize_t w = write(2, m, sizeof m - 1); (void)w; runs++; }
int64_t ffictor_runs(void) { return runs; }
