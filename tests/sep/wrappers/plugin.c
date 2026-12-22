/* (X235, the second review's p22, the third review's F3) a library that calls a function of the runtime of PA/68 (a
   plug-in): refused by the wrappers as by every engine, naming the name it needs */
#include <stdint.h>
int64_t pa68_sys_flush_fd(int64_t fd);
int64_t plugin_flush(int64_t fd) { return pa68_sys_flush_fd(fd); }
