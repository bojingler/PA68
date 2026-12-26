/* pa68start.c - the start check (X170b, D105).  A build of PA/68 is made for one processor level (the Makefile's PA68_MARCH:
   x86-64-v4 by default and for every release package, x86-64-v3 or the x86-64 baseline on request), and everything it
   compiles may use the instructions of that level anywhere: the C objects of the runtime and of the tools, the Rust system layer,
   the tools of the bootstrap stage and the programs PA/68 compiles.  Started on an older processor such a program would
   fault on the first of them, at some place of its run, with no word of why.  So every program the build makes and
   every program PA/68 compiles links this object (the Makefile's PROGRAMS line, the stage-1 rules, the wrappers
   pa68nc and pa68cc), which is compiled for the baseline whatever the level and whose constructor runs before every
   other constructor of the program (priority 101, the first a program may take; what runs before it is the loader's
   and the C library's and Rust's standard library's argument capture, which are compiled for the baseline) and before
   main.  It asks the processor's level (rt/c/pa68isa.h: the decision of pa_x_isa_level under names of its own) and,
   below the level of the build (PA68_FLOOR: 3 for x86-64-v4, 2 for x86-64-v3; 0 for a baseline build, where it passes
   every processor), says so on the standard error and ends with the status 70, the status of the failures of class implementation: the
   program is right and this implementation cannot run it here (a usage error is 2, a refused program 3, a failure of
   the program 1).  It writes through write (2) and ends through _exit: before main nothing of the C library's buffered
   output is ready, and nothing of the program may run.  PA68_ISA below the build's level makes it fire on any
   processor, for its test (tests/tools/floor-check.py); tests/tools/baseline-check.py holds its functions (pa_start_...) to the baseline
   in every object and program that links it.
   (X268) The same constructor answers `PROGRAM --pa68-record`, the word being the first and only argument: the record of every unit the
   program is linked of, in the order of linking (spec/observability.md O-4.2; pa68c writes them into the section
   pa68_record, whose bounds the linker gives).  Here, because here nothing of the program or its runtime has begun, and
   because a program for another processor can say so too.  A start without the word costs one comparison; a tool of the
   bootstrap stage has no such section and gets the word itself. */
#include <errno.h>
#include <unistd.h>
#ifndef PA68_FLOOR
#define PA68_FLOOR 3              /* the level the build is made for: x86-64-v4 3, x86-64-v3 2, x86-64 0 */
#endif
#ifndef PA68_MARCH_NAME
#define PA68_MARCH_NAME "x86-64-v4"
#endif
#if PA68_FLOOR >= 3
#define PA68_FEATURES " (AVX-512 F, BW, CD, DQ and VL, and the system's state of their registers)"
#else
#define PA68_FEATURES " (AVX2, BMI2, FMA and the system's AVX state)"
#endif
#define PA_ISA_NAME(n) pa_start_##n
#include "pa68isa.h"

/* the level the build is made for, as text in every program that links the check: tools and scripts read it (the
   release packer asserts that what it packs was made for x86-64-v4) */
__attribute__((used)) static const char pa_start_level[] = "pa68 level " PA68_MARCH_NAME;

static const char *pa_start_named(int level) {
  return level == 0 ? "the x86-64 baseline" : level == 1 ? "x86-64-v2" : level == 2 ? "x86-64-v3" : "x86-64-v4";
}
static void pa_start_say(const char *s) {
  size_t n = strlen(s);
  while (n > 0) { ssize_t k = write(2, s, n); if (k <= 0) break; s += k; n -= (size_t)k; }
}
/* a refused write is a failure of the run, as the end of every program tells it (pa_x_end_output) */
static void pa_start_put(const char *s) {
  size_t n = strlen(s);
  while (n > 0) {
    ssize_t k = write(1, s, n);
    if (k >= 0) { s += k; n -= (size_t)k; continue; }
    if (errno == EINTR) continue;
    pa_start_say("pa68: error F-transput: the standard output cannot be written: "); pa_start_say(strerror(errno)); pa_start_say("\n");
    _exit(1);
  }
}
extern const char __start_pa68_record[] __attribute__((weak)), __stop_pa68_record[] __attribute__((weak));
static void pa_start_record(void) {   /* a line behind another, a zero byte behind each (an empty one: the byte C puts behind a text) */
  const char *checks = NULL; int differ = 0;
  for (const char *s = __start_pa68_record; s < __stop_pa68_record; s += strlen(s) + 1) {
    if (!*s) continue;
    pa_start_put(s); pa_start_put("\n");
    if (strncmp(s, "record checks ", 14)) continue;
    if (!checks) checks = s; else if (strcmp(s, checks)) differ = 1;
  }
  if (differ) pa_start_put("the units have different checks\n");   /* (pa68link --record says so too) */
  _exit(0);
}
__attribute__((constructor(101))) static void pa_start_check(int argc, char **argv) {   /* (the C library gives a constructor what it gives main) */
  if (argc == 2 && __start_pa68_record && !strcmp(argv[1], "--pa68-record")) pa_start_record();
  pa_isa_facts f; pa_start_read(&f);
  const char *v = getenv("PA68_ISA");
  int found = pa_start_decide(&f), asked = pa_start_asked(v), level = asked >= 0 && asked < found ? asked : found;
  if (level >= PA68_FLOOR) return;
  pa_start_say("pa68: error F-implementation: this PA/68 was built for " PA68_MARCH_NAME PA68_FEATURES "; this processor is at ");
  pa_start_say(pa_start_named(found));
  if (level < found) { pa_start_say(", taken for "); pa_start_say(pa_start_named(level)); pa_start_say(" by PA68_ISA="); pa_start_say(v); }
  pa_start_say("\n");
  _exit(70);
}
