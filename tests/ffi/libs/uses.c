/* (X256) a library that asks for names another library of the program defines (own.c), most of which some other part of the
   process has as well: in functions, through a pointer the loader fills in, in its constructor, an object, a word a thread
   has of its own.  And the environment as a library sees it: what setenv puts into it stands in environ, once */
#include <stdint.h>
#include <string.h>
int setenv(const char *, const char *, int);
extern char **environ;
int64_t ffiuses_environ(void) {
  int64_t n = 0;
  setenv("FFIUSES_SET", "17", 1);
  for (char **e = environ; e && *e; e++) n += strcmp(*e, "FFIUSES_SET=17") == 0;
  return n;
}
long labs(long);
double cbrt(double);
extern int optind;
int64_t pa68_whole_byte(int64_t), pa_r17(int64_t), r17(int64_t);
extern int64_t main(int64_t);
extern __thread int64_t ffiown_word;
long (*ffiuses_through)(long) = labs;
static int64_t first;
__attribute__((constructor)) static void start(void) { first = labs(-3); }
int64_t ffiuses_named(int64_t k) {
  switch (k) {
    case 1: return labs(-3);
    case 2: return (int64_t)cbrt(8.0);
    case 3: return optind;
    case 4: return pa68_whole_byte(0);
    case 5: return pa_r17(0);
    case 6: return r17(0);
    case 7: return main(0);
    case 8: return ffiuses_through(-3);
    case 9: return first;
    case 10: return ffiown_word;
  }
  return -1;
}
