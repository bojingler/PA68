/* pa68ffi.c - the reference engine's way to a C function (spec/foreign_interface.md 2.2; plan WP F).

   A compiled program calls a C function directly: the compiler knows the modes of the call and writes the platform's
   calling sequence.  The reference interpreter has the function's name and the values only when it runs, so it hands
   them over one by one, and this file makes the call by the System V convention for x86-64: the integral arguments in
   six registers, the real ones in eight, whatever is left on the stack in the order of the arguments.

   The call goes through one function type that takes every register and a fixed number of stack words: an argument
   register the C function does not read costs nothing, and the caller removes the stack words.  So no code is made at
   run time and no library is needed.  What this cannot express (128-bit integers, long double, structures, variadic
   functions) is not offered by the interpreter either.

   No dependency on the runtime: the interpreter built by GNU Algol 68 links this object alone; from stage 1 on it is
   part of the runtime library, and the interpreter reaches it through NEST C holes of its own (src/sysio/foreigncalls.a68). */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <string.h>

#define NAME_MAX_CHARS 512
#define INT_REGS 6
#define REAL_REGS 8
#define STACK_WORDS 16

/* one call in the making, per thread: a worker hands a call over and makes it without a switch between */
static __thread struct {
  char name[NAME_MAX_CHARS];
  int name_chars;
  int64_t ints[INT_REGS];
  int n_ints;
  double reals[REAL_REGS];   /* bit patterns as the registers carry them: a float lies in the low half */
  int n_reals;
  int64_t stack[STACK_WORDS];
  int n_stack;
  int too_much;              /* a name or an argument list beyond what is offered */
} call;

/* a new call (or a new name): nothing handed over yet */
int64_t pa_x_ffi_begin(int64_t unused) {
  (void)unused;
  memset(&call, 0, sizeof call);
  return 0;
}

/* the next character of the function's name */
int64_t pa_x_ffi_name(int64_t c) {
  if (call.name_chars < NAME_MAX_CHARS - 1 && c > 0 && c < 128) call.name[call.name_chars++] = (char)c;
  else call.too_much = 1;
  return 0;
}

/* the address of the function of that name among the symbols of the process, 0 when there is none */
int64_t pa_x_ffi_lookup(int64_t unused) {
  (void)unused;
  if (call.too_much || call.name_chars == 0) return 0;
  call.name[call.name_chars] = 0;
  return (int64_t)(intptr_t)dlsym(RTLD_DEFAULT, call.name);
}

static void stack_word(int64_t w) {
  if (call.n_stack < STACK_WORDS) call.stack[call.n_stack++] = w;
  else call.too_much = 1;
}

/* an integral argument, extended to the word by the caller as its C type asks */
int64_t pa_x_ffi_int(int64_t v) {
  if (call.n_ints < INT_REGS) call.ints[call.n_ints++] = v;
  else stack_word(v);
  return 0;
}

static void real_pattern(double pattern) {
  if (call.n_reals < REAL_REGS) call.reals[call.n_reals++] = pattern;
  else {
    int64_t w;
    memcpy(&w, &pattern, sizeof w);
    stack_word(w);
  }
}

/* a double argument */
int64_t pa_x_ffi_real(double v) {
  real_pattern(v);
  return 0;
}

/* a float argument: the value is a float's already, its pattern travels in the low half */
int64_t pa_x_ffi_short_real(double v) {
  float f = (float)v;
  double pattern = 0;
  memcpy(&pattern, &f, sizeof f);
  real_pattern(pattern);
  return 0;
}

/* 1 when the call handed over fits what this file offers */
int64_t pa_x_ffi_fits(int64_t unused) {
  (void)unused;
  return !call.too_much;
}

#define PARAMETERS                                                                                                   \
  int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, double, double, double, double, double, double, double, double, \
      int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t,      \
      int64_t, int64_t, int64_t, int64_t
#define ARGUMENTS                                                                                                    \
  call.ints[0], call.ints[1], call.ints[2], call.ints[3], call.ints[4], call.ints[5], call.reals[0], call.reals[1],   \
      call.reals[2], call.reals[3], call.reals[4], call.reals[5], call.reals[6], call.reals[7], call.stack[0],        \
      call.stack[1], call.stack[2], call.stack[3], call.stack[4], call.stack[5], call.stack[6], call.stack[7],        \
      call.stack[8], call.stack[9], call.stack[10], call.stack[11], call.stack[12], call.stack[13], call.stack[14],   \
      call.stack[15]

/* the call of a function with an integral result or none; kind names the C type of the result: 0 none, 1 to 4 the
   signed integers of 8, 16, 32 and 64 bits, 5 to 8 the unsigned ones, 9 bool. The register holds the result in its
   low bits only: it is extended here as its type says */
int64_t pa_x_ffi_call_int(int64_t function, int64_t kind) {
  int64_t r = ((int64_t (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
  switch (kind) {
    case 1: return (int8_t)r;
    case 2: return (int16_t)r;
    case 3: return (int32_t)r;
    case 4: return r;
    case 5: return (uint8_t)r;
    case 6: return (uint16_t)r;
    case 7: return (uint32_t)r;
    case 8: return r;   /* the pattern of an unsigned word */
    case 9: return (r & 0xff) != 0;
    default: return 0;
  }
}

/* the call of a function with a double (kind 0) or a float (kind 1) as its result */
double pa_x_ffi_call_real(int64_t function, int64_t kind) {
  if (kind == 1) return ((float (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
  return ((double (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
}
