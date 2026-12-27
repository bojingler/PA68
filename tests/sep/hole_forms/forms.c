/* the C functions of the modules here */
#include <stdint.h>
int64_t forms_abs(int64_t x) { return x < 0 ? -x : x; }
int64_t forms_one(void) { return 1; }
int64_t forms_second(const int64_t *p, int64_t n) { return n > 1 ? p[1] : p[0]; }
int64_t forms_word = 20;
