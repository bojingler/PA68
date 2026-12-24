/* (X256) a library that only another library needs, with functions of its own under names of libm and of the compiler's
   runtime, and a function called environ; -DUSES: the one that needs it, which reads the environment of the process */
#include <stdint.h>
#include <string.h>
#ifdef USES
extern double exp2(double); extern int _Unwind_Backtrace(void *, void *);
static int stop(void *c, void *a) { (void)c; (void)a; return 5; }
int64_t ffiuser_power(int64_t k) { volatile double x = (double)k; return (int64_t)exp2(x) * 10 + (_Unwind_Backtrace(stop, 0) == 77); }
extern char **environ; int setenv(const char *, const char *, int);
int64_t ffiuser_environ(void) {
  int64_t n = 0;
  setenv("FFIUSER_SET", "19", 1);
  for (char **e = environ; e && *e; e++) n += strcmp(*e, "FFIUSER_SET=19") == 0;
  return n;
}
#else
int64_t environ(int64_t k) { return 40 + k; }
double exp2(double x) { return x + 4; }
int _Unwind_Backtrace(void *f, void *a) { (void)f; (void)a; return 77; }
#endif
