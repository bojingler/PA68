/* (X235) a library that needs libpa68ffidepa.so, linked without a run path of its own (depa.c says why) */
#include <stdint.h>
int64_t ffidepa_base(void);
int64_t ffidepb_val(void) { return ffidepa_base() + 1; }
