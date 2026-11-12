/* pa68ffi.c - the reference engine's way to a C function (spec/foreign_interface.md 2.2; plan WP F).

   A compiled program calls a C function directly: the compiler knows the modes of the call and writes the platform's
   calling sequence.  The reference interpreter has the function's name and the values only when it runs, so it hands
   them over one by one, and this file makes the call by the System V convention for x86-64: the integral arguments in
   six registers, the real ones in eight, whatever is left on the stack in the order of the arguments.

   The call goes through one function type that takes every register and a fixed number of stack words: an argument
   register the C function does not read costs nothing, and the caller removes the stack words.  So no code is made at
   run time and no library is needed.  A structure by value goes the same way: the interpreter lays it out as C has it
   and says how the convention classifies it, and the result of a function comes back through one of a few function
   types, by the registers a structure's eightbytes are in.  What this cannot express (variadic functions) is not
   offered by the interpreter either.

   The libraries a program names in link pragmats are loaded here too (spec 7): a compiled program is linked with
   them, the interpreter makes their symbols part of its process before the program runs.

   No dependency on the runtime: the interpreter built by GNU Algol 68 links this object alone; from stage 1 on it is
   part of the runtime library, and the interpreter reaches it through NEST C holes of its own (src/sysio/foreigncalls.a68). */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <link.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define NAME_MAX_CHARS 4096   /* a function's name, or the path of a library's file */
#define INT_REGS 6
#define REAL_REGS 8
#define STACK_WORDS 32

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
  int64_t high;              /* the high word of the last 128-bit result */
  long double long_result;   /* the last long double result, or the last one taken from lent storage */
} call;

/* the storage lent to a C function for a call (spec 4.1): the interpreter's names and rows are cells of its own, so
   what a name refers to and the elements of a row are laid out here as C has them, handed over by their address and,
   where the function may write, taken back after the call. It lasts until the next call begins */
struct lent {
  struct lent *next;
};
static __thread struct lent *lent_blocks;

/* a new call (or a new name): nothing handed over yet, the storage of the call before given back */
int64_t pa_x_ffi_begin(int64_t unused) {
  (void)unused;
  while (lent_blocks) {
    struct lent *b = lent_blocks;
    lent_blocks = b->next;
    free(b);
  }
  memset(&call, 0, sizeof call);
  return 0;
}

/* storage of so many bytes for the call, zeroed, aligned for every C type: its address, 0 when there is none to be had */
int64_t pa_x_ffi_storage(int64_t bytes) {
  if (bytes < 0 || bytes > INT64_MAX / 2) return 0;
  struct lent *b = calloc(1, 32 + (size_t)bytes + 16);   /* (the head keeps the alignment of sixteen) */
  if (!b) return 0;
  b->next = lent_blocks;
  lent_blocks = b;
  return (int64_t)(intptr_t)((char *)b + 32);
}

/* a value into lent storage as its C type, and out of it: an integral one by its width in bytes (1, 2, 4, 8; the kinds
   of pa_x_ffi_call_int out), a real one as a float (4) or a double (8), a long double the way an argument goes */
int64_t pa_x_ffi_put_int(int64_t address, int64_t width, int64_t v) {
  memcpy((void *)(intptr_t)address, &v, (size_t)width);   /* (the low bytes: this machine stores the low byte first) */
  return 0;
}
int64_t pa_x_ffi_put_real(int64_t address, int64_t width, double v) {
  if (width == 4) {
    float f = (float)v;
    memcpy((void *)(intptr_t)address, &f, sizeof f);
  } else memcpy((void *)(intptr_t)address, &v, sizeof v);
  return 0;
}
static void put_long_real(int64_t address, long double v) {
  memset((void *)(intptr_t)address, 0, 16);
  memcpy((void *)(intptr_t)address, &v, 10);
}
int64_t pa_x_ffi_put_long_real_double(int64_t address, double v) {
  put_long_real(address, (long double)v);
  return 0;
}
int64_t pa_x_ffi_put_long_real_parts(int64_t address, int64_t high, int64_t low, int64_t exponent, int64_t negative) {
  long double v = ldexpl((long double)(((uint64_t)high << 32) | (uint64_t)low), (int)exponent);
  put_long_real(address, negative ? -v : v);
  return 0;
}
int64_t pa_x_ffi_get_int(int64_t address, int64_t kind) {
  const void *p = (const void *)(intptr_t)address;
  int8_t i8; int16_t i16; int32_t i32; int64_t i64; uint8_t u8; uint16_t u16; uint32_t u32;
  switch (kind) {
    case 1: memcpy(&i8, p, 1); return i8;
    case 2: memcpy(&i16, p, 2); return i16;
    case 3: memcpy(&i32, p, 4); return i32;
    case 5: memcpy(&u8, p, 1); return u8;
    case 6: memcpy(&u16, p, 2); return u16;
    case 7: memcpy(&u32, p, 4); return u32;
    case 9: memcpy(&u8, p, 1); return u8 != 0;
    default: memcpy(&i64, p, 8); return i64;
  }
}
double pa_x_ffi_get_real(int64_t address, int64_t kind) {
  float f; double d;
  if (kind == 1) {
    memcpy(&f, (const void *)(intptr_t)address, sizeof f);
    return f;
  }
  memcpy(&d, (const void *)(intptr_t)address, sizeof d);
  return d;
}
/* a long double out of lent storage, as a result comes: 0 when a double holds it, 1 when it is taken in parts */
int64_t pa_x_ffi_get_long_real(int64_t address) {
  long double r = 0;
  memcpy(&r, (const void *)(intptr_t)address, 10);
  call.long_result = r;
  return !(r != r || (long double)(double)r == r);
}

/* the next character of the function's name */
int64_t pa_x_ffi_name(int64_t c) {
  if (call.name_chars < NAME_MAX_CHARS - 1 && c > 0 && c < 128) call.name[call.name_chars++] = (char)c;
  else call.too_much = 1;
  return 0;
}

/* the next character of a file's path, which may be any character: as UTF-8 */
int64_t pa_x_ffi_path(int64_t c) {
  unsigned char b[4];
  int n = 0;
  if (c > 0 && c < 0x80) b[n++] = (unsigned char)c;
  else if (c >= 0x80 && c < 0x800) {
    b[n++] = (unsigned char)(0xC0 | (c >> 6));
    b[n++] = (unsigned char)(0x80 | (c & 0x3F));
  } else if (c >= 0x800 && c < 0x10000) {
    b[n++] = (unsigned char)(0xE0 | (c >> 12));
    b[n++] = (unsigned char)(0x80 | ((c >> 6) & 0x3F));
    b[n++] = (unsigned char)(0x80 | (c & 0x3F));
  } else if (c >= 0x10000 && c < 0x110000) {
    b[n++] = (unsigned char)(0xF0 | (c >> 18));
    b[n++] = (unsigned char)(0x80 | ((c >> 12) & 0x3F));
    b[n++] = (unsigned char)(0x80 | ((c >> 6) & 0x3F));
    b[n++] = (unsigned char)(0x80 | (c & 0x3F));
  }
  if (n == 0 || call.name_chars + n > NAME_MAX_CHARS - 1) call.too_much = 1;
  else
    for (int k = 0; k < n; k++) call.name[call.name_chars++] = (char)b[k];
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

/* a 128-bit integral argument: two integer registers when two are free; else two words of the stack at an alignment of
   sixteen bytes, and a register that was free stays so for a later argument */
int64_t pa_x_ffi_wide(int64_t low, int64_t high) {
  if (call.n_ints + 2 <= INT_REGS) {
    call.ints[call.n_ints++] = low;
    call.ints[call.n_ints++] = high;
  } else {
    if (call.n_stack & 1) stack_word(0);
    stack_word(low);
    stack_word(high);
  }
  return 0;
}

/* a long double argument: always on the stack, sixteen bytes at an alignment of sixteen */
static void long_real(long double v) {
  int64_t w[2] = {0, 0};
  memcpy(w, &v, 10);
  if (call.n_stack & 1) stack_word(0);
  stack_word(w[0]);
  stack_word(w[1]);
}
/* The interpreter hands a long double over without a long double of its own in the declaration, so that one text serves
   a host whose widest real is a double: a value that a double holds exactly (the zeros, the infinities and what is no
   number among them) as that double, any other finite value as its sign, its significand of 64 bits in two halves
   and its binary exponent: (high * 2^32 + low) * 2^exponent */
int64_t pa_x_ffi_long_real_double(double v) {
  long_real((long double)v);
  return 0;
}
int64_t pa_x_ffi_long_real_parts(int64_t high, int64_t low, int64_t exponent, int64_t negative) {
  long double v = ldexpl((long double)(((uint64_t)high << 32) | (uint64_t)low), (int)exponent);
  long_real(negative ? -v : v);
  return 0;
}

/* a structure by value (spec 3.1), laid out by the interpreter as C has it: so many bytes at the address, aligned at so
   many, and the classes of its two eightbytes by the convention (1 an integer register, 2 a real register, 0 no second
   eightbyte; 3 the x87 stack and 4 memory for the whole). In registers when each eightbyte finds one of its class;
   else whole on the stack, at an alignment of sixteen when its own is that, and a register that was free stays free */
int64_t pa_x_ffi_aggregate(int64_t address, int64_t bytes, int64_t align, int64_t class1, int64_t class2) {
  const char *p = (const char *)(intptr_t)address;
  int need_ints = (class1 == 1) + (class2 == 1), need_reals = (class1 == 2) + (class2 == 2);
  if (bytes < 0) bytes = 0;
  if ((class1 == 1 || class1 == 2) && bytes <= 16 && call.n_ints + need_ints <= INT_REGS && call.n_reals + need_reals <= REAL_REGS) {
    int64_t w[2] = {0, 0};
    int64_t classes[2] = {class1, class2};
    memcpy(w, p, (size_t)bytes);
    for (int k = 0; k < 2; k++) {
      if (classes[k] == 1) call.ints[call.n_ints++] = w[k];
      else if (classes[k] == 2) memcpy(&call.reals[call.n_reals++], &w[k], sizeof w[k]);   /* (the pattern, as the register carries it) */
    }
  } else {
    if (align > 8 && (call.n_stack & 1)) stack_word(0);
    for (int64_t off = 0; off < bytes; off += 8) {
      int64_t w = 0;
      memcpy(&w, p + off, (size_t)(bytes - off < 8 ? bytes - off : 8));
      stack_word(w);
    }
  }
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
      int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t,      \
      int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t
#define ARGUMENTS                                                                                                    \
  call.ints[0], call.ints[1], call.ints[2], call.ints[3], call.ints[4], call.ints[5], call.reals[0], call.reals[1],   \
      call.reals[2], call.reals[3], call.reals[4], call.reals[5], call.reals[6], call.reals[7], call.stack[0],        \
      call.stack[1], call.stack[2], call.stack[3], call.stack[4], call.stack[5], call.stack[6], call.stack[7],        \
      call.stack[8], call.stack[9], call.stack[10], call.stack[11], call.stack[12], call.stack[13], call.stack[14],   \
      call.stack[15], call.stack[16], call.stack[17], call.stack[18], call.stack[19], call.stack[20], call.stack[21], \
      call.stack[22], call.stack[23], call.stack[24], call.stack[25], call.stack[26], call.stack[27], call.stack[28], \
      call.stack[29], call.stack[30], call.stack[31]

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

/* the call of a function with a 128-bit integral result: its low word; pa_x_ffi_high yields the high one */
int64_t pa_x_ffi_call_wide(int64_t function) {
  unsigned __int128 r = ((unsigned __int128 (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
  call.high = (int64_t)(r >> 64);
  return (int64_t)r;
}
int64_t pa_x_ffi_high(int64_t unused) {
  (void)unused;
  return call.high;
}

/* the call of a function whose result is a structure in registers: the classes of its eightbytes as above. The first
   integral eightbyte comes in rax and the second in rdx, the first real one in xmm0 and the second in xmm1, each class
   counting for itself; they go to the sixteen bytes at the address in the order of the structure */
int64_t pa_x_ffi_call_aggregate(int64_t function, int64_t address, int64_t class1, int64_t class2) {
  struct two_ints { int64_t a, b; };
  struct two_reals { double a, b; };
  struct int_real { int64_t a; double b; };
  struct real_int { double a; int64_t b; };
  int64_t w[2] = {0, 0};
  if (class1 == 1 && class2 != 2) {
    struct two_ints r = ((struct two_ints (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
    w[0] = r.a;
    w[1] = r.b;
  } else if (class1 == 2 && class2 != 1) {
    struct two_reals r = ((struct two_reals (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
    memcpy(&w[0], &r.a, sizeof w[0]);
    memcpy(&w[1], &r.b, sizeof w[1]);
  } else if (class1 == 1) {
    struct int_real r = ((struct int_real (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
    w[0] = r.a;
    memcpy(&w[1], &r.b, sizeof w[1]);
  } else {
    struct real_int r = ((struct real_int (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
    memcpy(&w[0], &r.a, sizeof w[0]);
    w[1] = r.b;
  }
  memcpy((void *)(intptr_t)address, w, sizeof w);
  return 0;
}

/* the call of a function with a long double result, which comes back the way an argument goes: 0 when a double holds
   the result exactly (pa_x_ffi_long_double yields it), 1 when it is to be taken in parts (pa_x_ffi_long_part: 0 whether
   it is negative, 1 and 2 the halves of the significand, 3 the exponent) */
int64_t pa_x_ffi_call_long_real(int64_t function) {
  long double r = ((long double (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
  call.long_result = r;
  return !(r != r || (long double)(double)r == r);
}
double pa_x_ffi_long_double(int64_t unused) {
  (void)unused;
  return (double)call.long_result;
}
int64_t pa_x_ffi_long_part(int64_t which) {
  int e;
  long double m = frexpl(fabsl(call.long_result), &e);   /* in [0.5, 1) */
  uint64_t significand = (uint64_t)ldexpl(m, 64);
  switch (which) {
    case 0: return call.long_result < 0;
    case 1: return (int64_t)(significand >> 32);
    case 2: return (int64_t)(significand & 0xFFFFFFFF);
    default: return e - 64;
  }
}

/* a library loaded into the process, its symbols for every later lookup: the name handed over by pa_x_ffi_name is the
   path of its file, or a bare file name for the system's search. 1 when it is loaded */
int64_t pa_x_ffi_open(int64_t unused) {
  (void)unused;
  if (call.too_much || call.name_chars == 0) return 0;
  call.name[call.name_chars] = 0;
  return dlopen(call.name, RTLD_NOW | RTLD_GLOBAL) != NULL;
}

/* 1 when a library of the name handed over (the name of a link pragmat, as for -l) is part of the process already: the
   C library and its companions are, and the file libNAME.so of such a library may be a script for the linker, which
   cannot be loaded */
static int names_library(struct dl_phdr_info *info, size_t size, void *wanted) {
  (void)size;
  const char *base = strrchr(info->dlpi_name, '/');
  base = base ? base + 1 : info->dlpi_name;
  const char *name = wanted;
  size_t n = strlen(name);
  if (strncmp(base, "lib", 3) != 0 || strncmp(base + 3, name, n) != 0) return 0;
  return strncmp(base + 3 + n, ".so", 3) == 0 || base[3 + n] == '-';
}
int64_t pa_x_ffi_loaded(int64_t unused) {
  (void)unused;
  if (call.too_much || call.name_chars == 0) return 0;
  call.name[call.name_chars] = 0;
  return dl_iterate_phdr(names_library, call.name) != 0;
}
