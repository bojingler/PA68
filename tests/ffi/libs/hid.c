/* (X235, the second review's F4) an archive's member whose function is hidden (as a static library built with
   -fvisibility=hidden has it): the linker binds a hole onto it, and so does every engine, the interactive ones too */
#include <stdint.h>
__attribute__((visibility("hidden"))) int64_t ffihid_twice(int64_t v) { return 2 * v; }
