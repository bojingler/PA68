/* (X235, the second review's F1) an archive's member compiled as cc compiles by default (-fPIE), with a variable of its
   own: the engines' object binds the member's own definitions in it, as an executable does, so every engine takes it */
#include <stdint.h>
int ffipie_count = 0;
int64_t ffipie_bump(int64_t by) { ffipie_count += (int)by; return ffipie_count; }
