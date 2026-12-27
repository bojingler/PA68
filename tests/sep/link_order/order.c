/* three libraries that define the same names: whose definition a program gets is decided by the order in which the libraries stand */
#include <unistd.h>
#include <stdint.h>
void order_say(void) { if (write(1, WHO, 1) < 0) { } }
int64_t order_object = WHO[0];
