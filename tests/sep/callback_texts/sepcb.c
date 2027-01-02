#include <stdint.h>
int64_t sepcb_call(int64_t (*f)(int64_t), int64_t x) { return f(x); }
