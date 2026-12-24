/* (X256) a library that asks whether names are there which only the engines' own executables have: by weak references and by
   dlsym in the scope of the process.  0 of each: a program has none of them, whichever engine runs it */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stddef.h>
#define WEAK __attribute__((weak))
WEAK int64_t pa68_whole_byte(int64_t), pa_r17(int64_t), r17(int64_t), rust_eh_personality(void), COERCE_analyse(int64_t), LEXER_lex(int64_t), __ga68_malloc(int64_t);
int64_t ffiasks_weak(void) { return (pa68_whole_byte != 0) + (pa_r17 != 0) + (r17 != 0) + (rust_eh_personality != 0) + (COERCE_analyse != 0) + (LEXER_lex != 0) + (__ga68_malloc != 0); }
int64_t ffiasks_named(void) {
  static const char *const name[] = { "pa68_whole_byte", "pa_r17", "r17", "rust_eh_personality", "COERCE_analyse", "COERCE_csderef", "LEXER_lex", "_libga68_malloc", "pa_program" };
  int64_t n = 0;
  for (size_t k = 0; k < sizeof name / sizeof name[0]; k++) n += dlsym(RTLD_DEFAULT, name[k]) != NULL;
  return n;
}
