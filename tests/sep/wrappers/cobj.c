/* (X235, the second review's F3) a C object given to pa68nc or pa68cc beside a program: a hole onto its function is
   refused (the engines that load cannot see an object), and what it gives a library of the program still counts; it is
   compiled as cc compiles by default and reads the C library's data, which the question takes no relocation of (the
   third review's F4) */
#include <stdio.h>
long cobj_val(long v) { return v + 1000; }
long cobj_base(void) { return stderr != NULL ? 41 : 0; }
