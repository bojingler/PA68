/* (X235, round four) a member of an archive that calls the function of dsob.c, which only a dependency of a named library
   (dsoa.c) has: the linker refuses it ("DSO missing from command line"), and so does every engine, naming the symbol */
#include <stdint.h>
int64_t ffidsob_f(int64_t);
int64_t ffidsom_f(int64_t v) { return 2 * ffidsob_f(v); }
