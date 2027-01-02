/* pa68vecloops.h - the loops that a device's verification runs (rt/c/vecloops.a68) as pa68devices holds them: the table that the build makes of the compiler's own
   texts (rt/c/vecloops.awk) and rt/c/pa68vecverify.c reads.  No program and no library holds it */
#ifndef PA68VECLOOPS_H
#define PA68VECLOOPS_H
#include "pa68vec.h"
/* the loop's OpenCL C text compiled as C (rt/c/pa68vec_oclc.h), over the iterations 0 to n - 1 of a launch: what a device has to give */
typedef void (*pa_vec_loop_host)(const unsigned char *rec, unsigned char *rows, unsigned char *res, int *flag, unsigned int *marks, long first, long last, long c0, long by, unsigned long n);
typedef struct pa_vec_loop_row { const char *name; char kind; int bytes; char part; } pa_vec_loop_row;   /* the class of a row or of a captured value: I8a is 'I', 8, 'a' */
typedef struct pa_vec_loop {
  const char *name; int checked;       /* 1: its text under the checks of overflow and of reals */
  int first;                           /* 1: tried at a device's first use, 0: by hand alone (--verify) */
  const pa_vec_loop_row *row;          /* each capture's, in the order of b.field */
  int nwhat; const char *const *what;  /* what an iteration computes, by its number modulo nwhat */
  pa_vecbody b;                        /* the entry, as a program has it: both texts, the captures, what it needs */
  pa_vec_loop_host host;
} pa_vec_loop;
extern const pa_vec_loop pa_vec_loops[];
extern const int pa_vec_nloops;
#endif
