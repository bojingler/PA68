/* (X235) a library whose functions begin as the runtime's names do: they are this library's (the runtime exports
   neither), and every engine calls them through the linker */
#include <stdint.h>
int64_t pa_user_twice(int64_t v) { return 2 * v; }
int64_t pa68_user_thrice(int64_t v) { return 3 * v; }
/* and a function that does nothing, by its address: what the C library's atexit is given in tests/ffi/libs/nonshared.a68 */
static void ffiprefixed_noop(void) { }
void *ffiprefixed_noop_address(void) { return (void *)ffiprefixed_noop; }
