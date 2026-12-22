/* (X235, the third review's F5) a member of an archive compiled as cc compiles by default (-fPIE) that reads data of the
   C library (stderr, through the copy an executable would have): no engine that loads can load it, so every engine
   refuses it, with a line that says to compile it with -fPIC */
#include <stdint.h>
#include <stdio.h>
int64_t ffipied_err(int64_t v) { return (stderr != NULL) + v; }
