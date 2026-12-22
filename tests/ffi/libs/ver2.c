/* (X235, the second review's F4) a function in two versions, ffivfun@V1 (1) and the default ffivfun@@V2 (2): the linker
   binds a hole onto the default one, and so does every engine (the loader would give the old one to a reference that
   names no version) */
#include <stdint.h>
int64_t ffivfun_v1(int64_t v) { (void)v; return 1; }
int64_t ffivfun_v2(int64_t v) { (void)v; return 2; }
__asm__(".symver ffivfun_v1, ffivfun@V1");
__asm__(".symver ffivfun_v2, ffivfun@@V2");
