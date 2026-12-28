/* pa68par_look.h (V8h): the first iterations of a loop that a device may take, which the loop's creator runs and measures.  The clock is the
   caller's, so that tests/native/learn_test.c can play them.

   Any loop is measured until PA68_MEASURE_NS have gone by and enough is left.  Here that is not enough: a fresh page of the result or a processor
   taken away falls into five microseconds easily, and an iteration of 5 nanoseconds then looks like one of ten microseconds, for which a
   device is worth its launch.  So the creator goes on until the time WITHOUT THE DEAREST BATCH is half of what is measured for, and the average is
   taken without that batch.

   It ends whatever the body does.  The batches beyond the moment at which any other loop would stop take less than half of what is measured for
   together, but for the last of them: a batch dearer than all before leaves those as the others, which took enough, and any other batch is among the
   others itself.  And there are PA_LOOK_MORE of them at most, should the clock stand.  The first has one iteration and each has at most twice as many as
   the one before.  So where every iteration is dearer than all before it, one iteration more is run and no other.  Nothing more is run where fewer than
   32 iterations a worker are left, nor where a nanosecond is all that is measured for (the tests' way to an offer at once): the average of all stands
   there, and wherever a bound was met */
#ifndef PA68PAR_LOOK_H
#define PA68PAR_LOOK_H
#include <stdint.h>
#define PA_LOOK_MORE 16
#define PA_LOOK_LEFT 32
typedef struct { int64_t ns, done, dear, dear_n, more; } pa_look;   /* what all batches took and their iterations, the dearest batch's; the batches beyond the end of the common measure */
/* behind a batch of n iterations at `ns` from the beginning, rest left: the next batch, 0 the measure has ended.  over: any other loop would stop here */
static inline int64_t pa_look_next(pa_look *x, int64_t ns, int64_t n, int64_t rest, int over, int64_t measure, int workers) {
  int64_t took = ns - x->ns; x->ns = ns; x->done += n;
  if (took > x->dear) { x->dear = took; x->dear_n = n; }
  int64_t others = x->ns - x->dear, of = x->done - x->dear_n;
  if (!over && !x->more) { int64_t b = ns > 0 ? x->done * (measure / 4) / ns : 2 * x->done; return b < 1 ? 1 : b > 4096 ? 4096 : b; }
  if (of > 0 && 2 * others >= measure) return 0;
  if (++x->more > PA_LOOK_MORE) return 0;
  if (measure < 2 || rest < PA_LOOK_LEFT * (int64_t)workers) return 0;
  int64_t b = (int64_t)1 << (x->more - 1), most = of > 0 && others > 0 ? of * (measure / 4) / others + 1 : b;
  return b < most ? b : most;
}
/* nanoseconds an iteration */
static inline double pa_look_each(const pa_look *x, int64_t measure) {
  int64_t others = x->ns - x->dear, of = x->done - x->dear_n;
  return of > 0 && 2 * others >= measure ? (double)others / (double)of : x->done > 0 ? (double)x->ns / (double)x->done : 0;
}
#endif
