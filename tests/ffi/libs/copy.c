/* (X235) the data a library shares with the engine through the engine's copy of it (a copy relocation: environ, stdout,
   stderr): a hole onto it gives the copy the library itself uses, on every engine */
#include <stdint.h>
#include <stdio.h>
extern char **environ;
int64_t fficopy_env(char **e) { return e == environ; }
int64_t fficopy_out(FILE *f) { return f == stdout; }
int64_t fficopy_err(FILE *f) { return f == stderr; }
