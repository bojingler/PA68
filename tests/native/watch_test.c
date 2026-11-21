/* watch_test.c: the registry of the frames that event routines were set over (X123, D74; rt/c/pa68par.c), driven directly.
   The programs that use it cannot show what it decides: where a routine has returned, the calls behind it may or may not
   write over the old frame's age, as the C compiler lays them out; here the frames are built by hand, on this thread's
   stack and in static storage, and the registry alone decides.
     1. a frame on the stack: its witness is the negated age and the bracket's age; it lives until pa_x_frame_ends;
     2. a jump that arrives in a shallower routine (its stack pointer above the frame) drops it, one that arrives in a
        deeper routine does not;
     3. the registry decides, not the bytes: a frame whose age still stands in it lives no longer after its end;
     4. a frame in static storage is not registered: its own environ lives (witness 0), its bracket lives while the
        depth holds it;
     5. a routine of primal scope has the witness 0 and lives;
     6. pa_x_watch_reset empties the registry and clears the flag compiled code reads. */
#define PA_PROGRAM 1
#include "pa68rt.h"
#include <stdio.h>
#include <string.h>
static int failures = 0;
#define CHECK(c, what) do { if (!(c)) { printf("WATCH FAIL %s\n", what); failures++; } } while (0)
static void make(unsigned char *f, int64_t age, int32_t d, int64_t b1, int64_t b2) {
  memset(f, 0, 128); memcpy(f + 8, &age, 8); memcpy(f + 16, &d, 4); memcpy(f + 48, &b1, 8); memcpy(f + 56, &b2, 8);
}
static unsigned char static_frame[128] __attribute__((aligned(16)));
__attribute__((noinline)) static void on_the_stack(void) {
  unsigned char f[128] __attribute__((aligned(16)));
  make(f, 1000, 2, 1003, 1007);
  pa_proc p = { NULL, (pa_frame *)f, 1004 };                       /* over the first bracket: its storage is 1003 */
  pa_int base = pa_x_event_witness(p, 0), storage = pa_x_event_witness(p, 1);
  CHECK(base == -1000 && storage == 1003, "the witness of a frame on the stack");
  CHECK(pa_watching > 0, "the frame is watched");
  CHECK(pa_x_event_lives(p, base, storage), "it lives while it is watched and the bracket stands");
  int32_t d1 = 0; memcpy(f + 16, &d1, 4);
  CHECK(!pa_x_event_lives(p, base, storage), "its bracket has been left");
  memcpy(f + 16, &(int32_t){2}, 4);
  pa_x_frame_ends(f);
  CHECK(!pa_x_event_lives(p, base, storage), "its routine has returned: the age that still stands in it does not count");
  CHECK(pa_watching == 0, "the registry is empty again");
  (void)pa_x_event_witness(p, 0);
  CHECK(pa_x_frames_left(f - 256, 7) == 7, "a jump keeps its label");
  CHECK(pa_x_event_lives(p, base, storage), "a jump that arrived in a deeper routine (a lower stack pointer) keeps the frame");
  CHECK(pa_x_frames_left(f + 256, 7) == 7 && !pa_x_event_lives(p, base, storage), "a jump that arrived in a shallower routine has left the frame");
  (void)pa_x_event_witness(p, 0);
  pa_x_watch_reset();
  CHECK(pa_watching == 0 && !pa_x_event_lives(p, base, storage), "the end of an input empties the registry");
  pa_proc q = { NULL, (pa_frame *)f, 0 };
  CHECK(pa_x_event_witness(q, 0) == 0 && pa_x_event_witness(q, 1) == 0 && pa_x_event_lives(q, 0, 0), "a routine of primal scope lives");
}
int main(void) {
  on_the_stack();
  make(static_frame, 500, 1, 503, 0);
  pa_proc own = { NULL, (pa_frame *)static_frame, 500 }, bracket = { NULL, (pa_frame *)static_frame, 503 };
  CHECK(pa_x_event_witness(own, 0) == 0 && pa_x_event_witness(own, 1) == 0, "the own environ of a static frame lives");
  pa_int b = pa_x_event_witness(bracket, 0), s = pa_x_event_witness(bracket, 1);
  CHECK(b == 500 && s == 503 && pa_watching == 0, "a static frame is asked for its bracket, and not registered");
  CHECK(pa_x_event_lives(bracket, b, s), "its bracket lives");
  memcpy(static_frame + 16, &(int32_t){0}, 4);
  CHECK(!pa_x_event_lives(bracket, b, s), "its bracket has been left");
  printf("watch: %s\n", failures ? "FAILED" : "the registry decides where frames end, the brackets by their depth");
  return failures ? 1 : 0;
}
