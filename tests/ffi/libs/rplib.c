/* (X235, round four, the third review's F7) a library a link pragmat names, linked with a dependency (DEP) and a run path
   of its own (the Makefile's $(RT)/ffirp.made says which); FN yields what DEP yields */
#include <stdint.h>
int64_t DEP(void);
int64_t FN(void) { return DEP(); }
