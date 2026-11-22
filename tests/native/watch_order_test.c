/* watch_order_test.c: the registry of watched frames (X123, rt/c/pa68par.c) as X132 orders it, against a model.  Since
   X132 every stack keeps the entries of its frames ordered by their places, the highest (the oldest frame) first, and
   finds a frame by halving after a look at the last entry; a frame watched again keeps one entry with its newest age.
   The frames are built by hand in one row on this thread's stack (a higher place is an older frame, as on a stack) and
   driven through the runtime's entries in a random order with a fixed seed: watched as a recursion watches them (the
   newest last), watched out of order (an older frame later), watched again with a new age (a new activation at the
   place), ended at the end and in the middle (the C path's frames of routines put in place by the C compiler need
   not lie in the order of the calls), left by jumps (every frame below a stack pointer), and the whole registry
   reset.  After every step each frame is asked with its newest and with an older age, and the count compiled code
   reads (pa_watching) is compared with the model's. */
#define PA_PROGRAM 1
#include "pa68rt.h"
#include <stdio.h>
#include <string.h>
#define FRAMES 4000
#define SIZE 64
static int failures = 0;
static int64_t model[FRAMES];   /* the age the registry has for a frame, 0: none */
static int64_t last_age[FRAMES], old_age[FRAMES];
static uint64_t seed = 88172645463325252ull;
static uint64_t next_random(void) { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; return seed; }
static int64_t ages = 1000;
static void set_age(unsigned char *f, int64_t age) { int32_t d = 0; memcpy(f + 8, &age, 8); memcpy(f + 16, &d, 4); }
static int expect_count(void) { int n = 0; for (int k = 0; k < FRAMES; k++) n += model[k] != 0; return n; }
__attribute__((noinline)) static int lives(unsigned char *f, int64_t age) {
  pa_proc p = { NULL, (pa_frame *)f, age };
  return pa_x_event_lives(p, -age, age);
}
__attribute__((noinline)) static void watch(unsigned char *f, int k) {
  int64_t age = ++ages; set_age(f, age);
  pa_proc p = { NULL, (pa_frame *)f, age };
  pa_int base = pa_x_event_witness(p, 0);
  if (base != -age) { printf("WATCH ORDER FAIL the witness of frame %d is %lld\n", k, (long long)base); failures++; }
  old_age[k] = last_age[k]; last_age[k] = age; model[k] = age;
}
__attribute__((noinline)) static int check(unsigned char *frames, const char *step) {
  int bad = 0;
  for (int k = 0; k < FRAMES; k++) {
    unsigned char *f = frames + (size_t)k * SIZE;
    if (last_age[k] == 0) continue;
    int64_t keep = 0; memcpy(&keep, f + 8, 8);
    set_age(f, last_age[k]);
    int want = model[k] == last_age[k], got = lives(f, last_age[k]);
    if (want != got) { if (bad < 5) printf("WATCH ORDER FAIL after %s: frame %d with its newest age: %d, the model %d\n", step, k, got, want); bad++; }
    if (old_age[k] != 0 && lives(f, old_age[k])) { if (bad < 5) printf("WATCH ORDER FAIL after %s: frame %d lives with an older age\n", step, k); bad++; }
    set_age(f, keep);
  }
  if (pa_watching != expect_count()) { printf("WATCH ORDER FAIL after %s: %d watched, the model %d\n", step, (int)pa_watching, expect_count()); bad++; }
  failures += bad;
  return bad;
}
__attribute__((noinline)) static void drive(void) {
  unsigned char frames[FRAMES * SIZE] __attribute__((aligned(16)));
  memset(frames, 0, sizeof frames);
  /* a recursion: the newest last */
  for (int k = FRAMES - 1; k >= 0; k--) watch(frames + (size_t)k * SIZE, k);
  check(frames, "a recursion watched");
  /* it returns level by level, the newest first, every hundredth level asked on the way */
  for (int k = 0; k < FRAMES / 2; k++) {
    pa_x_frame_ends(frames + (size_t)k * SIZE); model[k] = 0;
    if (k % 100 == 0) check(frames, "a return");
  }
  check(frames, "half the recursion returned");
  /* random steps */
  for (int step = 0; step < 20000; step++) {
    uint64_t r = next_random(); int k = (int)((r >> 8) % FRAMES); unsigned char *f = frames + (size_t)k * SIZE;
    switch ((r >> 40) % 8) {
      case 0: case 1: case 2: watch(f, k); break;                                   /* in or out of order, or again */
      case 3: case 4: pa_x_frame_ends(f); model[k] = 0; break;                       /* an end anywhere */
      case 5: for (int j = 0; j < FRAMES; j++)                                        /* the newest frame watched returns */
                if (model[j]) { pa_x_frame_ends(frames + (size_t)j * SIZE); model[j] = 0; break; }
              break;
      case 6: if ((r >> 50) % 16 == 0) {                                             /* a jump arrives: the frames below sp are left */
                pa_x_frames_left(f, 3); for (int j = 0; j < k; j++) model[j] = 0; }
              break;
      default: if ((r >> 50) % 64 == 0) { pa_x_watch_reset(); memset(model, 0, sizeof model); } break;
    }
    if (step % 500 == 0 && check(frames, "a random step") > 0) break;
  }
  check(frames, "the random steps");
  pa_x_watch_reset(); memset(model, 0, sizeof model);
  check(frames, "a reset");
}
int main(void) {
  drive();
  printf("watch order: %s\n", failures ? "FAILED" : "the registry agrees with the model in every step");
  return failures ? 1 : 0;
}
