/* (X235, the third review's F3) a library that calls a function of PA/68's runtime (a plug-in): refused on every engine,
   with the name it needs (foreign code against the runtime's own names is not supported) */
#include <stdint.h>
int64_t pa68_sys_flush_fd(int64_t fd);
int64_t ffiplug_flush(int64_t fd) { return pa68_sys_flush_fd(fd) + 40; }
