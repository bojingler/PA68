/* (X235, round four) an archive's member whose object is hidden, and a function that reads it: a hole onto the object
   is the member's on every engine, the interactive ones too (their objects take a C object's address from the table) */
#include <stdint.h>
__attribute__((visibility("hidden"))) int64_t ffihidd_n = 5;
int64_t ffihidd_read(void) { return ffihidd_n; }
