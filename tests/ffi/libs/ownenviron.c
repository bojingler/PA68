/* (X256) a function called environ, and one called stdout: names under which the C library has data that the engines keep a copy of */
#include <stdint.h>
#include <stdlib.h>
int64_t environ(int64_t k) { return 40 + k; }
int64_t stdout(int64_t k) { return 50 + k; }
int64_t ffienv_both(int64_t k) { return environ(k) * 100 + stdout(k); }
int64_t ffienv_there(void) { return getenv("PATH") != 0; }
