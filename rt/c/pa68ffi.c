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
   them, the interpreter makes their symbols part of its process before the program runs, (X235) through a small
   shared object that the system's linker makes with them (pa_x_ffi_link_run), so that the linker decides for it as
   for a compiled program.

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

/* ---- (X267, D140) a fault inside a C function that a program calls (spec/foreign_interface.md 5.5) ----
   What the compiled runtime (foreign_fault, rt/c/pa68par.c) and the reference interpreter share: which signals are a
   fault's, whether one was sent by somebody, and the end: the line, behind what the program has written, and then
   the signal's own effect.  So the status is the signal's, a core file shows the instruction, and whoever waits for the
   process sees what it would see of a C program: foreign code has no failure outcomes, and no status of ours stands
   for one.  All of it runs in a signal's handler: no lock of ours, no storage taken, the system's own calls alone. */
#include <errno.h>
#include <signal.h>
#include <stdatomic.h>
#include <time.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <sys/uio.h>
/* the kernel's own call: the C library's sigaction takes a lock where the signal is SIGABRT and holds every signal back
   meanwhile, which neither a handler nor a program that counts its own steps (tests/native/steps.c) can bear */
struct kernel_action { void *handler; unsigned long flags; void *restorer; uint64_t mask; };
static int fault_action(int sig, const struct kernel_action *to, struct kernel_action *was) { return (int)syscall(SYS_rt_sigaction, sig, to, was, sizeof to->mask); }
static pid_t fault_process;   /* the process that watches: the child of a fork is another one */
void pa_x_fault_watch(void (*handler)(int, siginfo_t *, void *)) {   /* where nobody has set a handler: a library keeps its own */
  static const int faults[] = { SIGSEGV, SIGBUS, SIGILL, SIGFPE };
  struct sigaction sa, old; memset(&sa, 0, sizeof sa);
  sa.sa_sigaction = handler; sa.sa_flags = SA_SIGINFO | SA_ONSTACK; sigemptyset(&sa.sa_mask);
  fault_process = getpid();
  for (size_t k = 0; k < sizeof faults / sizeof faults[0]; k++)
    if (sigaction(faults[k], &sa, &old) == 0 && ((old.sa_flags & SA_SIGINFO) || old.sa_handler != SIG_DFL)) sigaction(faults[k], &old, NULL);
  struct kernel_action ours, was;   /* for SIGABRT the action as the C library writes it for another signal: the way back from a handler is its own */
  if (fault_action(SIGABRT, NULL, &was) != 0 || was.handler != (void *)SIG_DFL) return;
  sigaction(SIGSYS, &sa, &old);
  if (fault_action(SIGSYS, NULL, &ours) == 0) fault_action(SIGABRT, &ours, NULL);
  sigaction(SIGSYS, &old, NULL);
}
/* 1 where the signal is no fault of this process's own code: another process sent it, or the program itself by kill; or
   where the process is a child the program has forked, whose output is its parent's.  A signal that a function raises for
   its thread (abort, raise) is its own */
int pa_x_fault_sent(const siginfo_t *si) {
  if (getpid() != fault_process) return 1;
  return si->si_code <= 0 && !(si->si_code == SI_TKILL && si->si_pid == fault_process);
}
/* the signal has its own effect as soon as the handler returns: sent again as it was, to this thread */
void pa_x_fault_leave(int sig, siginfo_t *si) {
  struct kernel_action none; memset(&none, 0, sizeof none);   /* (SIG_DFL is 0) */
  fault_action(sig, &none, NULL);
  if (syscall(SYS_rt_tgsigqueueinfo, getpid(), (pid_t)syscall(SYS_gettid), sig, si) != 0) raise(sig);
}
static const char *fault_words(int sig, const siginfo_t *si) {
  switch (sig) {
    case SIGSEGV: return "a segmentation fault (SIGSEGV) ";
    case SIGBUS: return "a bus error (SIGBUS) ";
    case SIGILL: return "an illegal instruction (SIGILL) ";
    case SIGFPE: return si->si_code == FPE_INTDIV ? "an integral division by zero (SIGFPE) " : "an arithmetic fault (SIGFPE) ";
    default: return "an abort (SIGABRT) ";
  }
}
extern void pa68_sys_end_now(const uint8_t *message, size_t length) __attribute__((weak));   /* the runtime's: what it holds is written first */
static int held_stands(void); static void held_out(void);   /* below: what the reference interpreter holds */
static int ffi_session;                                      /* below: it runs an input of a session */
static void piece(struct iovec *v, int *n, const char *t, size_t most) {
  size_t k = 0; while (k < most && t[k]) k++;
  v[*n].iov_base = (void *)(uintptr_t)t; v[*n].iov_len = k; ++*n;
}
static void put_pieces(struct iovec *v, int n) {   /* on the standard error, in one write where the system takes them so */
  while (n > 0) {
    ssize_t w = writev(2, v, n);
    if (w < 0) { if (errno == EINTR) continue; return; }
    for (; n > 0 && (size_t)w >= v->iov_len; v++, n--) w -= (ssize_t)v->iov_len;
    if (n > 0) { v->iov_base = (char *)v->iov_base + w; v->iov_len -= (size_t)w; }
  }
}
/* What the process still says when it ends in a signal's handler.  One thread says it: another that fails meanwhile writes
   nothing and gives it the time (ten seconds, so that it does not wait for good), and a fault inside the end itself ends it.  The signal stack in use may be
   a small one of a library's: nothing here needs a large place on it.  A pipe that nobody reads any more is no end of its own */
#define END_WAITS 1000   /* of ten milliseconds */
static int end_begins(void) {   /* 1: this thread says it */
  static _Atomic pid_t ender = 0;
  pid_t none = 0, self = (pid_t)syscall(SYS_gettid);
  if (!atomic_compare_exchange_strong(&ender, &none, self)) {
    if (none != self) for (int k = 0; k < END_WAITS; k++) { struct timespec t = { 0, 10000000 }; nanosleep(&t, NULL); }
    return 0;
  }
  sigset_t s; sigemptyset(&s); sigaddset(&s, SIGPIPE); sigaddset(&s, SIGXFSZ); pthread_sigmask(SIG_BLOCK, &s, NULL);
  static const uint8_t nothing = 0;
  int held = held_stands();   /* (first: what the interpreter gives out until then the layer below still takes) */
  if (pa68_sys_end_now) pa68_sys_end_now(&nothing, 0);
  if (held) held_out();
  return 1;
}
/* the line: place the position of the call, name the function, path the task's; no name: a thread that a C library began.  in_session:
   a compiled session's input runs; of the interpreting one this file knows itself, whichever handler has come here */
void pa_x_fault_end(int sig, siginfo_t *si, const char *place, const char *name, const char *path, int in_session) {
  if (end_begins()) {
    struct iovec v[16]; int n = 0; const size_t all = SIZE_MAX;
    piece(v, &n, place && strcmp(place, "?") != 0 ? place : "pa68", all); piece(v, &n, ": error ", all); piece(v, &n, "E-RT-2", all); piece(v, &n, ": ", all);
    piece(v, &n, fault_words(sig, si), all);
    if (name) { piece(v, &n, "while the C function ", all); piece(v, &n, name, all); piece(v, &n, " ran", all); }
    else piece(v, &n, "in a thread that a C library began", all);
    if (path) { piece(v, &n, " in task ", all); piece(v, &n, path, 2000); if (path[v[n - 1].iov_len]) piece(v, &n, "...", all); }   /* (as every path is written: PA_PATH_CUT) */
    piece(v, &n, "\n", all);
    if (in_session || ffi_session) piece(v, &n, "pa68i: the session ends: a C function has failed in its process\n", all);
    put_pieces(v, n);
  }
  pa_x_fault_leave(sig, si);
}

/* The reference interpreter knows where it is when it makes a call: it names the call that follows (pa_x_ffi_place: the
   place's node, answered with 0 where the texts of that node are not here yet: pa_x_ffi_place_at and _name take them), and
   while the function runs ffi_at says so, in the thread that runs it (a callback sets it aside), as the word of the compiled
   engines does (pa_c_call, rt/c/pa68par.c).  It hands over besides the path of the task that calls, where it is another than
   the last. */
struct place { int64_t node; char *at, *name; };
static struct place **places = NULL; static size_t places_cap = 0, places_n = 0;   /* by node: open addressing, grown at three quarters */
static __thread const struct place *ffi_next = NULL;              /* the call in the making */
static __thread const struct place *volatile ffi_at = NULL;       /* the function that runs in this thread */
static __thread const char *volatile ffi_path = NULL;             /* of the task whose call it is; NULL: ffi_task */
static char ffi_task[2100] = "main";
static int ffi_session = 0;                                       /* the interpreter runs an input of a session */
/* The text that the interpreter holds of each descriptor (the unfinished line, and finished ones that wait), as it stands at
   every moment from the first call of a C function on: the interpreter hands over what it writes, takes back what it
   steps back over, and what it writes out itself it takes away before it does.  Meanwhile the gate is its own (1), so
   that a thread that fails then writes neither twice nor nothing; a thread that ends the process keeps the gate (2), and
   the interpreter comes no further */
struct held_text { struct held_text *next; int fd; uint32_t *text; size_t cap, from, to; };   /* the characters [from, to) */
static struct held_text *held_texts = NULL, *held_now = NULL;
static _Atomic int held_gate = 0;
static void gate_in(void) {
  for (int was = 0; !atomic_compare_exchange_weak(&held_gate, &was, 1); was = 0) if (was == 2) for (;;) pause();
}
static void gate_out(void) { atomic_store(&held_gate, 0); }
static int held_stands(void) {   /* the end takes the gate: 1, or 0 where the interpreter does not leave it (a pipe that is full) */
  int was = 0;
  for (int k = 0; !atomic_compare_exchange_strong(&held_gate, &was, 2); k++, was = 0) {
    if (was == 2 || k == END_WAITS) return 0;
    struct timespec t = { 0, 10000000 }; nanosleep(&t, NULL);
  }
  return 1;
}
static void held_out(void) {
  for (const struct held_text *h = held_texts; h; h = h->next) {
    unsigned char b[256]; size_t k = 0;
    for (size_t i = h->from; i <= h->to; i++) {
      if (i == h->to || k > sizeof b - 4) { for (size_t at = 0; at < k; ) { ssize_t w = write(h->fd, b + at, k - at); if (w > 0) at += (size_t)w; else if (w == 0 || errno != EINTR) break; } k = 0; }
      if (i == h->to) break;
      uint32_t c = h->text[i];
      if (c < 0x80) b[k++] = (unsigned char)c;
      else if (c < 0x800) { b[k++] = (unsigned char)(0xC0 | (c >> 6)); b[k++] = (unsigned char)(0x80 | (c & 0x3F)); }
      else if (c < 0x10000) { b[k++] = (unsigned char)(0xE0 | (c >> 12)); b[k++] = (unsigned char)(0x80 | ((c >> 6) & 0x3F)); b[k++] = (unsigned char)(0x80 | (c & 0x3F)); }
      else { b[k++] = (unsigned char)(0xF0 | (c >> 18)); b[k++] = (unsigned char)(0x80 | ((c >> 12) & 0x3F)); b[k++] = (unsigned char)(0x80 | ((c >> 6) & 0x3F)); b[k++] = (unsigned char)(0x80 | (c & 0x3F)); }
    }
  }
}
static struct held_text *held_of(int64_t fd) {   /* under the gate; NULL where there is no storage */
  struct held_text *h = held_texts; while (h && h->fd != (int)fd) h = h->next;
  if (!h && (h = calloc(1, sizeof *h)) != NULL) { h->fd = (int)fd; h->next = held_texts; held_texts = h; }
  return h;
}
/* the interpreter hands over the text of descriptor fd behind its first `keep` characters: pa_x_ffi_held_char each of them, pa_x_ffi_held_done */
int64_t pa_x_ffi_held(int64_t fd, int64_t keep) {
  gate_in(); held_now = held_of(fd);
  if (held_now && (size_t)keep < held_now->to - held_now->from) held_now->to = held_now->from + (size_t)keep;
  return 0;
}
int64_t pa_x_ffi_held_char(int64_t c) {
  struct held_text *h = held_now;
  if (!h) return 0;
  if (h->to == h->cap) {   /* what has gone out makes room; else twice the place */
    size_t n = h->to - h->from; uint32_t *t = h->text;
    if (2 * n >= h->cap) { h->cap = h->cap ? 2 * h->cap : 256; t = malloc(h->cap * sizeof *t); if (!t) { h->cap = h->from = h->to = 0; h->text = NULL; held_now = NULL; return 0; } }
    if (n) memmove(t, h->text + h->from, n * sizeof *t);
    if (t != h->text) { free(h->text); h->text = t; }
    h->from = 0; h->to = n;
  }
  h->text[h->to++] = (uint32_t)c; return 0;
}
int64_t pa_x_ffi_held_done(int64_t unused) { (void)unused; held_now = NULL; gate_out(); return 0; }
/* the first n characters of descriptor fd go to the host now: the interpreter writes them and says pa_x_ffi_held_done */
int64_t pa_x_ffi_held_goes(int64_t fd, int64_t n) {
  gate_in(); struct held_text *h = held_of(fd);
  if (h) { size_t m = h->to - h->from; h->from += (size_t)n < m ? (size_t)n : m; if (h->from == h->to) h->from = h->to = 0; }
  return 0;
}
/* a run begins (in_session: an input of a session): the nodes are its own */
int64_t pa_x_ffi_places_begin(int64_t in_session) {
  if (places_n) memset(places, 0, places_cap * sizeof *places);   /* (their texts stay: a call that an input has left may still be out) */
  places_n = 0; ffi_next = NULL; ffi_session = in_session != 0; memcpy(ffi_task, "main", 5);
  return 0;
}
static struct place **place_of(int64_t node) {   /* where node stands or would stand */
  size_t j = ((uint64_t)node * 0x9E3779B97F4A7C15ull >> 20) & (places_cap - 1);
  while (places[j] && places[j]->node != node) j = (j + 1) & (places_cap - 1);
  return &places[j];
}
int64_t pa_x_ffi_place(int64_t node) {
  ffi_next = places_n ? *place_of(node) : NULL;
  return ffi_next != NULL;
}

/* one call in the making, per thread: a worker hands a call over and makes it without a switch between */
static __thread struct call_state {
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
/* (X212) a NaN as a format holds it (spec/manifest.md 9), for the reference interpreter, which sees no bits of a real in its own
   text: form 1 binary32 (its sign and the leading bits of its payload, quiet: the conversion to float and back, as the compiled
   engines store a SHORT REAL), form 2 FP8 E4M3 and FP4 E2M1, which every engine holds as doubles (one NaN of each sign).  A value
   that is no NaN comes back as it is */
double pa_x_ffi_nan_as(double v, int64_t form) {
  if (v == v) return v;
  if (form == 1) return (double)(float)v;
  uint64_t u; memcpy(&u, &v, 8); u = (u & 0x8000000000000000ull) | 0x7ff8000000000000ull; memcpy(&v, &u, 8);
  return v;
}
/* (W1) the width of the host's addresses, for the bound of the interpreter's own rows (FOREIGNCALLS) */
int64_t pa_x_ffi_address_bits(int64_t unused) { (void)unused; return (int64_t)(sizeof(void *) * 8); }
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

/* the address of the function of that name: (X235) the one the program's objects hold (pa_x_ffi_link_run, below:
   what the linker bound the name to, looked up in a linked program's order); a name the runtime exports only in the
   engine's own executable (a library's definition of such a name is never taken: the second review's O2), 0 where
   the engine has none; any other name among the symbols of the process (what a test of this file looks up); 0 when
   there is none */
static void *map_get(const char *name);
extern int pa_x_runtime_name(const char *s);
static int in_executable(const void *at);
int64_t pa_x_ffi_lookup(int64_t unused) {
  (void)unused;
  if (call.too_much || call.name_chars == 0) return 0;
  call.name[call.name_chars] = 0;
  void *at = map_get(call.name);
  if (at) return (int64_t)(intptr_t)at;
  at = dlsym(RTLD_DEFAULT, call.name);
  if (at && pa_x_runtime_name(call.name) && !in_executable(at)) at = NULL;
  return (int64_t)(intptr_t)at;
}

/* (X267) the texts of a node that pa_x_ffi_place did not know, each handed over as a path is: its position, then the name of
   the function, with which the call that follows is named */
static char *text_taken(void) { call.name[call.name_chars] = 0; return call.too_much ? NULL : strdup(call.name); }
static char *place_text = NULL;
int64_t pa_x_ffi_place_at(int64_t unused) { (void)unused; free(place_text); place_text = text_taken(); return 0; }
int64_t pa_x_ffi_place_name(int64_t node) {
  struct place *p = calloc(1, sizeof *p); char *name = text_taken();
  if (!p || !name || !place_text) { free(p); free(name); return 0; }
  if (4 * (places_n + 1) > 3 * places_cap) {
    size_t cap = places_cap ? 2 * places_cap : 64, old = places_cap; struct place **more = calloc(cap, sizeof *more), **were = places;
    if (!more) { free(p); free(name); return 0; }
    places = more; places_cap = cap;
    for (size_t k = 0; k < old; k++) if (were[k]) *place_of(were[k]->node) = were[k];
    free(were);
  }
  p->node = node; p->at = place_text; p->name = name; place_text = NULL;
  *place_of(node) = p; places_n++; ffi_next = p;
  return 0;
}
int64_t pa_x_ffi_task(int64_t unused) {   /* the path of the task that makes the calls that follow */
  (void)unused;
  size_t n = (size_t)call.name_chars; if (n > sizeof ffi_task - 1) n = sizeof ffi_task - 1;
  memcpy(ffi_task, call.name, n); ffi_task[n] = 0;
  return 0;
}
/* the handler's question: a function that the interpreter has called failed in this thread; 1 where that was the end */
int pa_x_ffi_fault(int sig, siginfo_t *si) {
  const struct place *p = ffi_at;
  if (!p || pa_x_runtime_name(p->name)) return 0;   /* (a function of the runtime's own is no foreign code) */
  ffi_at = NULL;
  pa_x_fault_end(sig, si, p->at, p->name, ffi_path ? ffi_path : ffi_task, 0);
  return 1;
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

/* (X215) the interpreter's entry for the calls of its trampolines (spec/foreign_interface.md 4.4): every call it makes gives it
   (pa_x_ffi_call_..._e), so that a C function that calls back on this thread comes into the interpreter through it, nested
   as deep as the calls are.  At stage 0 the entry is a routine of GNU Algol 68's; from stage 1 on a trampoline of the
   compiled interpreter's for that call, which is why it is given with each call */
typedef int64_t (*ffi_entry_fn)(int64_t, int64_t);
static __thread ffi_entry_fn ffi_entry = NULL;

/* (F6b-2) the result of a call that was started on a thread of its own and has been taken (pa_x_ffi_take, below): the next
   pa_x_ffi_call_... of this thread yields it and calls nothing */
static __thread struct { int active; int64_t ints; double reals; } taken;

/* (X267) a call of the C function: while it runs, ffi_at names it */
static void watch_faults(void);
/* (X267, D140) and with C's errno as the program's last call left it: the interpreter works on this thread between two calls,
   and its own calls of the system are not the program's.  A call that is out has the value with it (struct started) */
static __thread int ffi_errno = 0;
#define ENTER_C (watch_faults(), ffi_at = ffi_next, errno = ffi_errno)
#define LEAVE_C (ffi_errno = errno, ffi_at = NULL)

/* the call of a function with an integral result or none; kind names the C type of the result: 0 none, 1 to 4 the
   signed integers of 8, 16, 32 and 64 bits, 5 to 8 the unsigned ones, 9 bool. The register holds the result in its
   low bits only: it is extended here as its type says */
int64_t pa_x_ffi_call_int(int64_t function, int64_t kind) {
  if (taken.active) { taken.active = 0; return taken.ints; }
  ENTER_C; int64_t r = ((int64_t (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS); LEAVE_C;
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
int64_t pa_x_ffi_call_int_e(int64_t function, int64_t kind, int64_t entry) {   /* (X215) with the interpreter's entry for the call */
  ffi_entry_fn saved = ffi_entry; ffi_entry = (ffi_entry_fn)(intptr_t)entry;
  int64_t r = pa_x_ffi_call_int(function, kind);
  ffi_entry = saved; return r;
}

/* the call of a function with a double (kind 0) or a float (kind 1) as its result */
double pa_x_ffi_call_real(int64_t function, int64_t kind) {
  if (taken.active) { taken.active = 0; return taken.reals; }
  double r;
  ENTER_C;
  if (kind == 1) r = ((float (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
  else r = ((double (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS);
  LEAVE_C; return r;
}
double pa_x_ffi_call_real_e(int64_t function, int64_t kind, int64_t entry) {   /* (X215) with the interpreter's entry for the call */
  ffi_entry_fn saved = ffi_entry; ffi_entry = (ffi_entry_fn)(intptr_t)entry;
  double r = pa_x_ffi_call_real(function, kind);
  ffi_entry = saved; return r;
}

/* the call of a function with a 128-bit integral result: its low word; pa_x_ffi_high yields the high one */
int64_t pa_x_ffi_call_wide(int64_t function) {
  if (taken.active) { taken.active = 0; return taken.ints; }   /* (call.high is the taken call's) */
  ENTER_C; unsigned __int128 r = ((unsigned __int128 (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS); LEAVE_C;
  call.high = (int64_t)(r >> 64);
  return (int64_t)r;
}
int64_t pa_x_ffi_call_wide_e(int64_t function, int64_t entry) {   /* (X215) with the interpreter's entry for the call */
  ffi_entry_fn saved = ffi_entry; ffi_entry = (ffi_entry_fn)(intptr_t)entry;
  int64_t r = pa_x_ffi_call_wide(function);
  ffi_entry = saved; return r;
}
int64_t pa_x_ffi_high(int64_t unused) {
  (void)unused;
  return call.high;
}

/* the call of a function whose result is a structure in registers: the classes of its eightbytes as above. The first
   integral eightbyte comes in rax and the second in rdx, the first real one in xmm0 and the second in xmm1, each class
   counting for itself; they go to the sixteen bytes at the address in the order of the structure */
int64_t pa_x_ffi_call_aggregate(int64_t function, int64_t address, int64_t class1, int64_t class2) {
  if (taken.active) { taken.active = 0; return taken.ints; }   /* (the eightbytes lie at the address already) */
  struct two_ints { int64_t a, b; };
  struct two_reals { double a, b; };
  struct int_real { int64_t a; double b; };
  struct real_int { double a; int64_t b; };
  int64_t w[2] = {0, 0};
  ENTER_C;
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
  LEAVE_C;
  memcpy((void *)(intptr_t)address, w, sizeof w);
  return 0;
}
int64_t pa_x_ffi_call_aggregate_e(int64_t function, int64_t address, int64_t class1, int64_t class2, int64_t entry) {   /* (X215) with the interpreter's entry for the call */
  ffi_entry_fn saved = ffi_entry; ffi_entry = (ffi_entry_fn)(intptr_t)entry;
  int64_t r = pa_x_ffi_call_aggregate(function, address, class1, class2);
  ffi_entry = saved; return r;
}

/* the call of a function with a long double result, which comes back the way an argument goes: 0 when a double holds
   the result exactly (pa_x_ffi_long_double yields it), 1 when it is to be taken in parts (pa_x_ffi_long_part: 0 whether
   it is negative, 1 and 2 the halves of the significand, 3 the exponent) */
int64_t pa_x_ffi_call_long_real(int64_t function) {
  if (taken.active) { taken.active = 0; return taken.ints; }   /* (call.long_result is the taken call's) */
  ENTER_C; long double r = ((long double (*)(PARAMETERS))(intptr_t)function)(ARGUMENTS); LEAVE_C;
  call.long_result = r;
  return !(r != r || (long double)(double)r == r);
}
int64_t pa_x_ffi_call_long_real_e(int64_t function, int64_t entry) {   /* (X215) with the interpreter's entry for the call */
  ffi_entry_fn saved = ffi_entry; ffi_entry = (ffi_entry_fn)(intptr_t)entry;
  int64_t r = pa_x_ffi_call_long_real(function);
  ffi_entry = saved; return r;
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

/* (F6b-2) A call started on a thread of its own.  The reference interpreter runs the constituents of a parallel clause as
   tasks of its one thread; a constituent inside a call of a function that may wait (NEST BLOCKING C) must not hold the
   others (spec/foreign_interface.md 5.3).  pa_x_ffi_start takes the call in the making (the registers, the stack
   words) and the storage lent for it, and makes the call on a new thread by the routines above (form: 1 an
   integral result of that kind or none, 2 a real one, 3 a 128-bit one, 4 a structure out of registers to the
   address, 5 a long double); its yield names the call, 0 when no thread is to be had (the caller then calls in
   place).  pa_x_ffi_done: whether the function has returned.  pa_x_ffi_wait: until some started call that nobody
   has taken or dropped has returned, at once when none is out; with a call's name: until that one has returned.  pa_x_ffi_take: the returned call's results are
   what the next pa_x_ffi_call_... of this thread yields, and its storage is this thread's again (given back at the
   next begin, after the caller has read it).  pa_x_ffi_drop: nobody will take the call (0: any call that is out);
   its storage lasts until the function has returned.  pa_x_ffi_pass (X271): the storage of a call that is over (or,
   where that is taken or was made in place, this thread's) is another's from now on, which was lent a part of it. */
#include <pthread.h>
#include <stdatomic.h>
#define STARTED_STACK ((size_t)256 << 20)   /* a constituent's stack on the compiled engines where the program asks for no other
                                               (X210: PR task stack SIZE PR, PA68_TASK_STACK; this thread keeps 256 MiB) */
#define STARTED_GUARD ((size_t)1 << 20)
struct started {
  struct started *next;
  int64_t id, function, form, kind, address, class1, class2;
  struct call_state image;
  struct lent *blocks;
  const struct place *place; char *path;   /* (X267) the call's, for a fault in it */
  int64_t ints, high; double reals; long double long_result;
  int done, dropped, err;                  /* (err: errno before the call, and behind it) */
  int gone;                                /* (X297) this is the child of a fork: the thread that makes the call is the parent's */
};
static pthread_mutex_t started_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t started_cv = PTHREAD_COND_INITIALIZER;
static struct started *started_calls;   /* under started_mu */
static int64_t started_ids;
static int main_gone = 0;                /* (X297) the child of a fork that another thread than the interpreter's made */
static void fork_watch(void);            /* (X297) below, with the requests: what a child of a fork has not */
/* (X297) as the compiled runtime ends such a child (left_alone in rt/c/pa68par.c) */
extern void pa68_sys_exit_now(int32_t code, const uint8_t *message, size_t length) __attribute__((weak, noreturn));
static __attribute__((noreturn)) void needs_the_parent(void) {
  static const char text[] = "pa68: error F-implementation: the child of a fork needs a thread of the process that made it\n";
  if (pa68_sys_exit_now) pa68_sys_exit_now(70, (const uint8_t *)text, sizeof text - 1);
  if (write(2, text, sizeof text - 1) < 0) { }
  _exit(70);
}
static void forget_started(struct started *s) {   /* under started_mu: out of the list, its storage and itself given back */
  struct started **q = &started_calls;
  while (*q && *q != s) q = &(*q)->next;
  if (*q) *q = s->next;
  while (s->blocks) { struct lent *b = s->blocks; s->blocks = b->next; free(b); }
  free(s->path); free(s);
}
/* the end of a started thread's stack is the failure of a constituent's stack on the compiled engines, not a fault without
   a word: the handler is installed where the process has none (from stage 1 on the runtime has its own, which asks
   the same of every thread), and every started thread has a stack of its own for it to run on */
static __thread int ffi_calls = 0;       /* (X267) this thread makes the interpreter's calls */
static __thread uintptr_t started_low;   /* the lowest address of this thread's stack; 0 in every other thread */
void pa_x_ffi_stack_end(int sig, const siginfo_t *si) {
  uintptr_t at = (uintptr_t)si->si_addr;
  if (sig == SIGSEGV && started_low && at + 2 * STARTED_GUARD >= started_low && at < started_low + STARTED_GUARD) {
    static const char text[] = "pa68: error F-resource-exhaustion: the stack of a parallel constituent is exhausted\n";
    if (end_begins() && write(2, text, sizeof text - 1) < 0) { }
    _exit(71);
  }
}
static void started_fault(int sig, siginfo_t *si, void *context) {
  (void)context; pa_x_ffi_stack_end(sig, si);
  if (!pa_x_fault_sent(si)) {   /* (X267) the function's fault, told with its place; or that of a thread which is not the interpreter's */
    if (pa_x_ffi_fault(sig, si)) return;
    if (!ffi_calls) { pa_x_fault_end(sig, si, NULL, NULL, NULL, 0); return; }
  }
  pa_x_fault_leave(sig, si);   /* neither: the system ends the program */
}
static void watch_faults(void) {   /* before the first call: the handlers of the runtime, where the process has it, and those a library has set stay */
  static _Atomic int asked;
  ffi_calls = 1;
  if (atomic_load(&asked)) return;
  if (!atomic_exchange(&asked, 1)) pa_x_fault_watch(started_fault);
}
extern _Atomic int64_t pa_ffi_requests;   /* (X215d) below, with the requests of callbacks */
static _Atomic int ffi_serving = 0;       /* (X215d) the interpreter serves requests of callbacks (pa_x_ffi_serve) */
extern void pa_x_thread_known(void) __attribute__((weak));   /* (X267) the runtime's, where the process has it: the thread is none of a library's */
static __thread int64_t ffi_in_started = 0;   /* (X215d) this thread runs a call that is out (one that may wait): its id */
static void *started_main(void *arg) {
  struct started *s = (struct started *)arg;
  if (pa_x_thread_known) pa_x_thread_known();
  ffi_in_started = s->id; ffi_next = s->place; ffi_path = s->path; ffi_errno = s->err;
  stack_t ss; ss.ss_sp = malloc(64 << 10); ss.ss_size = 64 << 10; ss.ss_flags = 0;
  if (ss.ss_sp) sigaltstack(&ss, NULL);
  pthread_attr_t self; void *low = NULL; size_t size = 0;
  if (pthread_getattr_np(pthread_self(), &self) == 0) { pthread_attr_getstack(&self, &low, &size); pthread_attr_destroy(&self); }
  started_low = (uintptr_t)low;
  call = s->image;
  switch (s->form) {
    case 1: s->ints = pa_x_ffi_call_int(s->function, s->kind); break;
    case 2: s->reals = pa_x_ffi_call_real(s->function, s->kind); break;
    case 3: s->ints = pa_x_ffi_call_wide(s->function); break;
    case 4: s->ints = pa_x_ffi_call_aggregate(s->function, s->address, s->class1, s->class2); break;
    default: s->ints = pa_x_ffi_call_long_real(s->function); break;
  }
  s->high = call.high; s->long_result = call.long_result; s->err = ffi_errno;
  if (main_gone) needs_the_parent();
  pthread_mutex_lock(&started_mu);
  s->done = 1;
  if (s->dropped) forget_started(s);
  pthread_cond_broadcast(&started_cv);
  pthread_mutex_unlock(&started_mu);
  return NULL;
}
int64_t pa_x_ffi_start(int64_t function, int64_t form, int64_t kind, int64_t address, int64_t class1, int64_t class2) {
  struct started *s = calloc(1, sizeof *s);
  if (!s) return 0;
  fork_watch();
  s->function = function; s->form = form; s->kind = kind; s->address = address; s->class1 = class1; s->class2 = class2;
  s->image = call; s->err = ffi_errno; s->place = ffi_next; s->path = strdup(ffi_task);
  pthread_attr_t attr; pthread_attr_init(&attr); pthread_attr_setstacksize(&attr, STARTED_STACK); pthread_attr_setguardsize(&attr, STARTED_GUARD);
  pthread_mutex_lock(&started_mu);
  s->id = ++started_ids; s->next = started_calls; started_calls = s;
  pthread_t th; int rc = pthread_create(&th, &attr, started_main, s);
  if (rc != 0) { s->blocks = NULL; forget_started(s); pthread_mutex_unlock(&started_mu); pthread_attr_destroy(&attr); return 0; }
  pthread_detach(th);
  s->blocks = lent_blocks; lent_blocks = NULL;   /* the storage lent is the call's from now on (the thread reads it by the addresses in the registers only) */
  int64_t id = s->id;
  pthread_mutex_unlock(&started_mu); pthread_attr_destroy(&attr);
  return id;
}
static struct started *started_of(int64_t id) { struct started *s = started_calls; while (s && s->id != id) s = s->next; return s; }
int64_t pa_x_ffi_done(int64_t id) {
  pthread_mutex_lock(&started_mu);
  struct started *s = started_of(id); int done = s ? s->done : 1;
  pthread_mutex_unlock(&started_mu);
  return done;
}
int64_t pa_x_ffi_wait(int64_t id) {
  pthread_mutex_lock(&started_mu);
  for (;;) {
    int out = 0, back = 0, gone = 0;
    for (struct started *s = started_calls; s; s = s->next) if (!s->dropped && (id == 0 || s->id == id)) { out++; if (s->done) back++; else gone += s->gone; }
    if (out == 0 || back > 0 || atomic_load(&pa_ffi_requests) > 0) break;   /* (X215d: a request of a callback wakes it too) */
    if (gone == out) { pthread_mutex_unlock(&started_mu); needs_the_parent(); }
    pthread_cond_wait(&started_cv, &started_mu);
  }
  pthread_mutex_unlock(&started_mu);
  return 0;
}
int64_t pa_x_ffi_take(int64_t id) {
  pthread_mutex_lock(&started_mu);
  struct started *s = started_of(id);
  if (!s || !s->done) { pthread_mutex_unlock(&started_mu); return 0; }
  taken.active = 1; taken.ints = s->ints; taken.reals = s->reals; call.high = s->high; call.long_result = s->long_result; ffi_errno = s->err;
  struct lent **end = &lent_blocks; while (*end) end = &(*end)->next;
  *end = s->blocks; s->blocks = NULL;
  forget_started(s);
  pthread_mutex_unlock(&started_mu);
  return 1;
}
int64_t pa_x_ffi_drop(int64_t id) {
  pthread_mutex_lock(&started_mu);
  for (struct started *s = started_calls, *nx; s; s = nx) {
    nx = s->next;
    if (id != 0 && s->id != id) continue;
    if (s->done) forget_started(s); else s->dropped = 1;
  }
  pthread_mutex_unlock(&started_mu);
  return 0;
}
/* (the call `of` still runs, dropped, or `to` is no call out on a thread of its own: nobody can say when the storage is free, and it stays) */
int64_t pa_x_ffi_pass(int64_t of, int64_t to) {
  pthread_mutex_lock(&started_mu);
  struct started *s = started_of(of), *t = started_of(to);
  struct lent **blocks = s ? &s->blocks : &lent_blocks;
  if (t && !(s && !s->done)) { struct lent **end = &t->blocks; while (*end) end = &(*end)->next; *end = *blocks; }
  *blocks = NULL;
  pthread_mutex_unlock(&started_mu);
  return 0;
}

/* a library loaded into the process, its symbols for every later lookup: the name handed over by pa_x_ffi_name is the
   path of its file, or a bare file name for the system's search. 1 when it is loaded; (X235) where it is not, the
   system's text of why stays for pa_x_ffi_open_error until the next load is tried */
static __thread char open_error[NAME_MAX_CHARS];
int64_t pa_x_ffi_open(int64_t unused) {
  (void)unused;
  open_error[0] = 0;
  if (call.too_much || call.name_chars == 0) return 0;
  call.name[call.name_chars] = 0;
  if (dlopen(call.name, RTLD_NOW | RTLD_GLOBAL) != NULL) return 1;
  const char *e = dlerror();
  size_t n = e ? strlen(e) : 0;
  if (n >= sizeof open_error) n = sizeof open_error - 1;
  memcpy(open_error, e ? e : "", n);
  open_error[n] = 0;
  return 0;
}
/* (X235) the byte k (from 0) of that text, -1 behind its end */
int64_t pa_x_ffi_open_error(int64_t k) {
  size_t n = strlen(open_error);
  return k >= 0 && (uint64_t)k < n ? (int64_t)(unsigned char)open_error[k] : -1;
}
/* (X235) The libraries of a program's link pragmats and the C symbols of its holes, decided by the system's linker for the
   reference interpreter and the interactive engine as for a compiled program (spec/foreign_interface.md 7 and 12).  The
   caller hands over, a text at a time (pa_x_ffi_path, then pa_x_ffi_link_item with its kind): the helper that links
   (tools/pa68link.in, beside the tool), the tool's name, the -L directories, the libraries in the order named, the
   symbols.  A small shared object is made whose table names every symbol that is not the runtime's own (the names
   pa68ffinames.h lists: the reference interpreter has no runtime, and the compiler's texts it runs name some) and that
   no object made before has taken; the helper links it with the libraries as the wrappers link a program, no symbol
   left undefined, its own definitions bound in it as an executable binds them (-Bsymbolic: a member of an archive
   compiled as cc compiles by default), and tells what the linker refuses in the wrappers' words.  The object is then
   loaded: its needed libraries come in the order named and are initialised as the system initialises a linked
   program's.

   Where a symbol lies: where the system's loader binds a linked program's reference to it.  A linked program looks a
   name up in itself, the preloaded objects, its libraries in the order named, the C library, the libraries' own
   dependencies; and so do its libraries, whose calls of one another, of the C library and of themselves go through
   the same list.  An engine that loads the libraries has come first in the process with its executable and its C
   library, and the loader would look there first.  So the libraries are loaded deeply bound (RTLD_DEEPBIND: an object
   looks in the list of the object the load names before it looks in the process), under a root that puts the list
   into a linked program's order (root_write, below).  Two things may be defined first in that list, by the root: (1)
   data of the C library that the engine's executable has a copy of (a copy relocation: environ, stdout, stderr), which
   the C library uses there and a library bound past it would read in a place that nobody writes; under every name the
   C library has for them (_environ of __environ: the third review of X235, F8) that no library of the program defines
   itself; (2) the functions of an allocator, where a library of the program defines them: the process's, from which the
   C library's own strdup or getline has its storage (root_storage, below).  A hole onto such a function is the library's.
   The runtime of a sanitizer refuses a deep binding (it ends the process): where one is in the process, the object
   is loaded without the root, the libraries bind their own calls in the process's scope, and the holes alone are
   bound as a linked program binds them (as_linked).

   A later object of a session is linked with the objects made before it (through /proc/self/fd: the files are removed
   once loaded, a descriptor of each is kept, closed in every other program the engine starts: F10; the loader takes
   such a dependency for the object it has loaded already, by its file), so a member of an archive that an earlier
   object linked is not linked again (its constructors run once: the second review's F5) and a later object finds the
   earlier definitions.  The files are removed once the object is loaded.

   pa_x_ffi_link_run yields 0 (done, or nothing to do), 1 the helper refused (it has said why), 2 the helper could not be
   run, 3 the object was made and cannot be loaded (pa_x_ffi_open_error says why), 4 no directory for the object could
   be made (pa_x_ffi_open_error says why) */
#include <spawn.h>
#include <fcntl.h>
#include <link.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <sys/mman.h>
#include <stdio.h>
#include "pa68ffinames.h"
extern void pa68_sys_flush_all(void) __attribute__((weak));   /* (the system layer of a PA/68-built tool: its held lines go first) */
enum { LINK_HELPER = 1, LINK_TOOL = 2, LINK_DIR = 3, LINK_LIB = 4, LINK_HOLE = 5 };
static struct link_item { int kind; char *text; } *link_items = NULL;
static size_t link_n = 0, link_cap = 0;
static char *link_last = NULL;   /* the directories and libraries of the last object loaded: an input that adds nothing makes none */
int64_t pa_x_ffi_link_begin(int64_t unused) {
  (void)unused;
  for (size_t k = 0; k < link_n; k++) free(link_items[k].text);
  link_n = 0;
  return 0;
}
int64_t pa_x_ffi_link_item(int64_t kind) {
  if (call.too_much) return -1;
  call.name[call.name_chars] = 0;
  if (link_n == link_cap) {
    size_t cap = link_cap ? 2 * link_cap : 64;
    struct link_item *more = realloc(link_items, cap * sizeof *more);
    if (!more) return -1;
    link_items = more; link_cap = cap;
  }
  char *t = strdup(call.name);
  if (!t) return -1;
  link_items[link_n].kind = (int)kind; link_items[link_n].text = t; link_n++;
  return 0;
}
/* a name the runtime exports (pa68ffinames.h, sorted as strcmp sorts) */
static int by_name(const void *a, const void *b) { return strcmp(*(const char *const *)a, *(const char *const *)b); }
int pa_x_runtime_name(const char *s) {
  return bsearch(&s, pa_ffi_runtime_names, sizeof pa_ffi_runtime_names / sizeof pa_ffi_runtime_names[0], sizeof pa_ffi_runtime_names[0], by_name) != NULL;
}
int64_t pa_x_ffi_runtime_name(int64_t unused) {
  (void)unused;
  if (call.too_much || call.name_chars == 0) return 0;
  call.name[call.name_chars] = 0;
  return pa_x_runtime_name(call.name);
}
/* an address in the engine's executable (where this file lies in every engine) */
static int in_executable(const void *at) {
  static void *base = NULL;
  Dl_info i;
  if (!base && dladdr((void *)&in_executable, &i)) base = i.dli_fbase;
  return base && dladdr(at, &i) && i.dli_fbase == base;
}
/* the addresses of the holes' symbols, by name: open addressing, grown at three quarters; written before a run, read
   during it */
static struct link_entry { char *name; void *at; } *link_map = NULL;
static size_t link_map_cap = 0, link_map_n = 0;
static uint64_t name_hash(const char *s) { uint64_t h = 1469598103934665603ull; while (*s) { h ^= (unsigned char)*s++; h *= 1099511628211ull; } return h; }
static int map_put(const char *name, void *at) {
  if (4 * (link_map_n + 1) > 3 * link_map_cap) {
    size_t cap = link_map_cap ? 2 * link_map_cap : 1024;
    struct link_entry *m = calloc(cap, sizeof *m);
    if (!m) return -1;
    for (size_t k = 0; k < link_map_cap; k++)
      if (link_map[k].name) { size_t j = name_hash(link_map[k].name) & (cap - 1); while (m[j].name) j = (j + 1) & (cap - 1); m[j] = link_map[k]; }
    free(link_map); link_map = m; link_map_cap = cap;
  }
  size_t j = name_hash(name) & (link_map_cap - 1);
  while (link_map[j].name && strcmp(link_map[j].name, name) != 0) j = (j + 1) & (link_map_cap - 1);
  if (!link_map[j].name) { char *t = strdup(name); if (!t) return -1; link_map[j].name = t; link_map_n++; }
  link_map[j].at = at;
  return 0;
}
static void *map_get(const char *name) {
  if (link_map_cap == 0) return NULL;
  size_t j = name_hash(name) & (link_map_cap - 1);
  while (link_map[j].name) { if (strcmp(link_map[j].name, name) == 0) return link_map[j].at; j = (j + 1) & (link_map_cap - 1); }
  return NULL;
}
/* (the second review's F4) the address of a hole's symbol as the table holds it, for the interactive engine's objects,
   which call it through a stub of their own (rt/c/pa68jit.c): 0 where the table has none */
void *pa_x_ffi_hole_at(const char *name) { return map_get(name); }
size_t pa_x_ffi_hole_count(void) { return link_map_n; }
/* the objects made: a descriptor of each (its file is gone) */
static int *link_fds = NULL;
static size_t link_objs = 0, link_objs_cap = 0;
/* the objects of the process, read once (they do not change but for the objects loaded here): the spans of the engine's
   executable (the first object dl_iterate_phdr names) and of the preloaded objects (those that stand between it and
   the first of the executable's own dependencies in their order: the system's page of its own, linux-vdso.so.1, among
   them, which defines no name a hole may have but its own), the copy
   relocations of the executable: data of a library whose copy in the executable is the one the library uses, by the
   address of the copy and by the address of the library's own (where an alias of the name copied lies too: the third
   review's F8) */
struct span { uintptr_t lo, hi; const char *name; };
static struct span exe_span = { 0, 0, NULL }, *pre_spans = NULL;
static size_t pre_n = 0;
static struct copy_pair { uintptr_t copy, own; const char *name; } *exe_copies = NULL;
static size_t exe_copies_n = 0;
static int process_read = 0;
static const char **exe_needed = NULL;
static size_t exe_needed_n = 0, exe_needed_next = 0;
static int ended_preloads = 0;
/* (a dynamic section's addresses: the loader has made them addresses where an object has a load bias; one at its own
   address has them so already) */
static uintptr_t dyn_address(const struct dl_phdr_info *info, ElfW(Addr) a) { return a && a < info->dlpi_addr ? a + info->dlpi_addr : a; }
static const ElfW(Dyn) *dynamic_of(const struct dl_phdr_info *info) {
  for (int k = 0; k < info->dlpi_phnum; k++) if (info->dlpi_phdr[k].p_type == PT_DYNAMIC) return (const ElfW(Dyn) *)(info->dlpi_addr + info->dlpi_phdr[k].p_vaddr);
  return NULL;
}
static void span_of(const struct dl_phdr_info *info, struct span *s) {
  s->lo = UINTPTR_MAX; s->hi = 0; s->name = info->dlpi_name;   /* (the loader's own text, kept as long as the object is loaded) */
  for (int k = 0; k < info->dlpi_phnum; k++)
    if (info->dlpi_phdr[k].p_type == PT_LOAD) {
      uintptr_t lo = info->dlpi_addr + info->dlpi_phdr[k].p_vaddr, hi = lo + info->dlpi_phdr[k].p_memsz;
      if (lo < s->lo) s->lo = lo;
      if (hi > s->hi) s->hi = hi;
    }
}
static const char *soname_of(const struct dl_phdr_info *info) {
  const ElfW(Dyn) *dyn = dynamic_of(info);
  ElfW(Addr) str = 0; size_t so = (size_t)-1;
  for (; dyn && dyn->d_tag != DT_NULL; dyn++) {
    if (dyn->d_tag == DT_STRTAB) str = dyn->d_un.d_ptr;
    else if (dyn->d_tag == DT_SONAME) so = dyn->d_un.d_val;
  }
  if (str && so != (size_t)-1) return (const char *)dyn_address(info, str) + so;
  const char *n = info->dlpi_name, *b = n ? strrchr(n, '/') : NULL;
  return b ? b + 1 : n;
}
static int read_process(struct dl_phdr_info *info, size_t size, void *data) {
  (void)size;
  int *index = data;
  if ((*index)++ == 0) {   /* the executable: its span, its dependencies, its copies */
    span_of(info, &exe_span);
    const ElfW(Dyn) *dyn = dynamic_of(info);
    ElfW(Addr) rela = 0, sym = 0, str = 0; size_t relasz = 0, n = 0;
    for (const ElfW(Dyn) *d = dyn; d && d->d_tag != DT_NULL; d++) {
      if (d->d_tag == DT_RELA) rela = d->d_un.d_ptr;
      else if (d->d_tag == DT_RELASZ) relasz = d->d_un.d_val;
      else if (d->d_tag == DT_SYMTAB) sym = d->d_un.d_ptr;
      else if (d->d_tag == DT_STRTAB) str = d->d_un.d_ptr;
      else if (d->d_tag == DT_NEEDED) n++;
    }
    rela = dyn_address(info, rela); sym = dyn_address(info, sym); str = dyn_address(info, str);
    exe_needed = calloc(n + 1, sizeof *exe_needed);
    for (const ElfW(Dyn) *d = dyn; exe_needed && str && d && d->d_tag != DT_NULL; d++)
      if (d->d_tag == DT_NEEDED) exe_needed[exe_needed_n++] = (const char *)str + d->d_un.d_val;
    const ElfW(Rela) *r = (const ElfW(Rela) *)rela;
    for (size_t k = 0; r && sym && str && k < relasz / sizeof *r; k++)
      if (ELF64_R_TYPE(r[k].r_info) == R_X86_64_COPY) {
        const ElfW(Sym) *s = (const ElfW(Sym) *)sym + ELF64_R_SYM(r[k].r_info);
        struct copy_pair *more = realloc(exe_copies, (exe_copies_n + 1) * sizeof *more);
        if (!more) break;
        exe_copies = more;
        exe_copies[exe_copies_n].copy = info->dlpi_addr + r[k].r_offset; exe_copies[exe_copies_n].own = 0;
        exe_copies[exe_copies_n].name = (const char *)str + s->st_name;
        exe_copies_n++;
      }
    return 0;
  }
  if (ended_preloads) return 1;
  const char *so = soname_of(info);
  /* the first dependency of the executable that is not loaded yet begins the executable's own (a preload that is that
     very dependency is taken for it); a preload that is a later one is no longer looked for */
  while (exe_needed_next < exe_needed_n && exe_needed[exe_needed_next] == NULL) exe_needed_next++;
  if (exe_needed_next < exe_needed_n && so && strcmp(so, exe_needed[exe_needed_next]) == 0) { ended_preloads = 1; return 1; }
  for (size_t k = 0; k < exe_needed_n; k++) if (exe_needed[k] && so && strcmp(exe_needed[k], so) == 0) exe_needed[k] = NULL;
  struct span *more = realloc(pre_spans, (pre_n + 1) * sizeof *more);
  if (!more) return 1;
  pre_spans = more; span_of(info, &pre_spans[pre_n++]);
  return 0;
}
static void process_once(void) {
  if (process_read) return;
  process_read = 1;
  int index = 0;
  dl_iterate_phdr(read_process, &index);
  free(exe_needed); exe_needed = NULL;
  /* the library's own datum of each copy: the definition past the executable (asked here, not while the loader's list
     is being walked) */
  for (size_t k = 0; k < exe_copies_n; k++) exe_copies[k].own = (uintptr_t)dlsym(RTLD_NEXT, exe_copies[k].name);
}
static int in_exe_span(const void *at) { return (uintptr_t)at >= exe_span.lo && (uintptr_t)at < exe_span.hi; }
static int preloaded(const void *at) {
  for (size_t k = 0; k < pre_n; k++) if ((uintptr_t)at >= pre_spans[k].lo && (uintptr_t)at < pre_spans[k].hi) return 1;
  return 0;
}
static void *copy_of(void *at) {
  for (size_t k = 0; k < exe_copies_n; k++) if (exe_copies[k].copy == (uintptr_t)at || (exe_copies[k].own && exe_copies[k].own == (uintptr_t)at)) return (void *)exe_copies[k].copy;
  return NULL;
}
/* the span of the loaded object that holds an address */
struct span_query { uintptr_t at; struct span s; int found; };
static int span_holding(struct dl_phdr_info *info, size_t size, void *data) {
  (void)size;
  struct span_query *q = data;
  for (int k = 0; k < info->dlpi_phnum; k++)
    if (info->dlpi_phdr[k].p_type == PT_LOAD) {
      uintptr_t lo = info->dlpi_addr + info->dlpi_phdr[k].p_vaddr;
      if (q->at >= lo && q->at < lo + info->dlpi_phdr[k].p_memsz) { span_of(info, &q->s); q->found = 1; return 1; }
    }
  return 0;
}
static void link_clean(const char *dir) {
  char p[4400];
  snprintf(p, sizeof p, "%s/holes.s", dir); unlink(p);
  snprintf(p, sizeof p, "%s/holes.so", dir); unlink(p);
  snprintf(p, sizeof p, "%s/root.so", dir); unlink(p);
  snprintf(p, sizeof p, "%s/holes.so.libs", dir); unlink(p);
  rmdir(dir);
}
/* (the third review's F6) the names of the object's own table have a dot, which no C identifier has: no library's
   function is taken for them, and none of them for a library's */
#define TABLE_COUNT "pa68.holes.count"
#define TABLE_NAMES "pa68.holes.names"
#define TABLE_AT "pa68.holes.at"
/* a text that grows by doubling: the signature of an object (linear in its length: the second review's F9) */
struct link_text { char *s; size_t n, cap; };
static int text_add(struct link_text *t, int kind, const char *s) {
  size_t m = strlen(s);
  if (t->n + m + 4 > t->cap) {
    size_t cap = t->cap ? t->cap : 256;
    while (t->n + m + 4 > cap) cap *= 2;
    char *more = realloc(t->s, cap);
    if (!more) return -1;
    t->s = more; t->cap = cap;
  }
  t->s[t->n++] = (char)('0' + kind); t->s[t->n++] = ' ';
  memcpy(t->s + t->n, s, m); t->n += m; t->s[t->n++] = '\n'; t->s[t->n] = 0;
  return 0;
}
/* ---- the root of a load ----
   A shared object of names alone, without a segment of code or data of its own, written here (no linker: it would take as
   long again as the link of the holes' object).  The loader makes the list in which every object of the load looks a
   name up from the root's dependencies, breadth first: the preloaded objects (loaded already, found by their names),
   the holes' object, then what the holes' object needs in its order (its own dependencies come behind them by
   themselves, as a linked program's libraries' do), with the companions of the C library that the link of a program
   names behind its libraries, whatever the holes need of them.  Its own symbols are absolute (SHN_ABS: the loader adds no
   distance to them): the places in the process of what stays the process's. */
struct root_symbol { char *name; uintptr_t at; int kind; };
struct root { struct root_symbol *sym; size_t nsym; const char **needed; size_t nneeded; const char *path; int64_t path_tag; int failed; };
static void root_add(struct root *r, const char *name, uintptr_t at, int kind) {
  for (size_t k = 0; k < r->nsym; k++) if (strcmp(r->sym[k].name, name) == 0) return;
  struct root_symbol *more = realloc(r->sym, (r->nsym + 1) * sizeof *more);
  char *n = strdup(name);
  if (more) r->sym = more;
  if (!more || !n) { free(n); r->failed = 1; return; }
  r->sym[r->nsym].name = n; r->sym[r->nsym].at = at; r->sym[r->nsym].kind = kind; r->nsym++;
}
static void root_need(struct root *r, const char *name) {
  const char **more = realloc(r->needed, (r->nneeded + 1) * sizeof *more);
  if (!more) { r->failed = 1; return; }
  r->needed = more; r->needed[r->nneeded++] = name;
}
/* the C library and its companions in the order of a linked program's needed entries (tools/pa68link.in links with -lm,
   the runtime needs the second), which end the libraries named: what the libraries need comes behind them by itself, or
   because the helper has named it behind them.  Where the program names the C library itself, before others, it stays
   there (of a name that stands twice the loader takes the first) */
static void root_c_library(struct root *r) {
  static const char *const names[] = { "libm.so.6", "libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2" };
  size_t n = r->nneeded;
  while (n > 0 && (strcmp(r->needed[n - 1], names[2]) == 0 || strcmp(r->needed[n - 1], names[3]) == 0)) n--;
  r->nneeded = n;
  for (size_t k = 0; k < sizeof names / sizeof names[0]; k++) root_need(r, names[k]);
}
/* the file of the holes' object, for its needed entries and its run path */
static char *file_bytes(const char *path, size_t *size) {
  int fd = open(path, O_RDONLY | O_CLOEXEC);
  struct stat st;
  char *b = NULL;
  if (fd >= 0 && fstat(fd, &st) == 0 && (b = malloc((size_t)st.st_size + 1)) != NULL) {
    size_t n = 0; ssize_t got;
    while (n < (size_t)st.st_size && ((got = read(fd, b + n, (size_t)st.st_size - n)) > 0 || (got < 0 && errno == EINTR))) if (got > 0) n += (size_t)got;
    *size = n; b[n] = 0;
  }
  if (fd >= 0) close(fd);
  return b;
}
/* ---- the names the libraries define, read from their files before any is loaded (the root is loaded before them) ---- */
struct elf_file { char *b; size_t size; const ElfW(Dyn) *dyn; size_t ndyn; const ElfW(Sym) *sym; size_t nsym; const char *str; size_t strsz; };
/* the place in the file of an address of the object, with n bytes behind it: NULL where the file has none */
static const void *elf_at(const struct elf_file *f, uintptr_t at, size_t n) {
  const ElfW(Ehdr) *e = (const ElfW(Ehdr) *)f->b;
  const ElfW(Phdr) *p = (const ElfW(Phdr) *)(f->b + e->e_phoff);
  for (int k = 0; k < e->e_phnum; k++)
    if (p[k].p_type == PT_LOAD && at >= p[k].p_vaddr && at - p[k].p_vaddr < p[k].p_filesz) {
      size_t o = at - p[k].p_vaddr + p[k].p_offset;
      return o <= f->size && n <= f->size - o ? f->b + o : NULL;
    }
  return NULL;
}
static uintptr_t elf_dyn(const struct elf_file *f, int64_t tag) { for (size_t k = 0; k < f->ndyn && f->dyn[k].d_tag != DT_NULL; k++) if (f->dyn[k].d_tag == tag) return f->dyn[k].d_un.d_val; return 0; }
static void elf_close(struct elf_file *f) { if (f->b) munmap(f->b, f->size); f->b = NULL; }
/* 0 where the file is a shared object whose names can be read */
static int elf_open(struct elf_file *f, const char *path) {
  memset(f, 0, sizeof *f);
  int fd = open(path, O_RDONLY | O_CLOEXEC);
  struct stat st;
  if (fd < 0) return -1;
  if (fstat(fd, &st) == 0 && (size_t)st.st_size > sizeof(ElfW(Ehdr))) {
    void *b = mmap(NULL, (size_t)st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
    if (b != MAP_FAILED) { f->b = b; f->size = (size_t)st.st_size; }
  }
  close(fd);
  if (!f->b) return -1;
  const ElfW(Ehdr) *e = (const ElfW(Ehdr) *)f->b;
  if (memcmp(e->e_ident, ELFMAG, SELFMAG) != 0 || e->e_ident[EI_CLASS] != ELFCLASS64 || e->e_phoff > f->size || e->e_phnum * sizeof(ElfW(Phdr)) > f->size - e->e_phoff) { elf_close(f); return -1; }
  const ElfW(Phdr) *p = (const ElfW(Phdr) *)(f->b + e->e_phoff);
  for (int k = 0; k < e->e_phnum; k++)
    if (p[k].p_type == PT_DYNAMIC && p[k].p_offset <= f->size && p[k].p_filesz <= f->size - p[k].p_offset) { f->dyn = (const ElfW(Dyn) *)(f->b + p[k].p_offset); f->ndyn = p[k].p_filesz / sizeof *f->dyn; }
  f->strsz = elf_dyn(f, DT_STRSZ); f->str = elf_at(f, elf_dyn(f, DT_STRTAB), f->strsz);
  const uint32_t *h = elf_dyn(f, DT_HASH) ? elf_at(f, elf_dyn(f, DT_HASH), 8) : NULL, *g = elf_dyn(f, DT_GNU_HASH) ? elf_at(f, elf_dyn(f, DT_GNU_HASH), 16) : NULL;
  if (h) f->nsym = h[1];
  else if (g) {   /* (the last symbol ends the chain of the bucket that begins last) */
    const uintptr_t buckets = elf_dyn(f, DT_GNU_HASH) + 16 + 8 * (uintptr_t)g[2], chains = buckets + 4 * (uintptr_t)g[0];
    const uint32_t *bucket = elf_at(f, buckets, 4 * (size_t)g[0]), *w;
    uint32_t last = 0;
    for (uint32_t k = 0; bucket && k < g[0]; k++) if (bucket[k] > last) last = bucket[k];
    f->nsym = g[1];
    if (last >= g[1]) {
      while ((w = elf_at(f, chains + 4 * (uintptr_t)(last - g[1]), 4)) != NULL && !(*w & 1)) last++;
      f->nsym = (size_t)last + 1;
    }
  }
  f->sym = elf_at(f, elf_dyn(f, DT_SYMTAB), f->nsym * sizeof *f->sym);
  if (!f->str || !f->sym || f->strsz == 0 || f->str[f->strsz - 1] != 0) { elf_close(f); return -1; }
  return 0;
}
static const char *elf_name(const struct elf_file *f, size_t k) { return f->sym[k].st_name < f->strsz ? f->str + f->sym[k].st_name : ""; }
static int elf_defines(const struct elf_file *f, const char *name) {
  for (size_t k = 1; k < f->nsym; k++) if (f->sym[k].st_shndx != SHN_UNDEF && strcmp(elf_name(f, k), name) == 0) return 1;
  return 0;
}
/* the files of a load, from the helper's listing (a line for each: the name it is needed by, a tab, its path): the holes'
   object first, then what a linked program looks in before the C library */
struct library_list { struct elf_file *file; size_t n; };
static void list_free(struct library_list *l) { for (size_t k = 0; k < l->n; k++) elf_close(&l->file[k]); free(l->file); }
static void list_read(struct library_list *l, const char *obj, const char *listing, const struct root *r) {
  size_t size = 0;
  char *text = file_bytes(listing, &size), *save = NULL;
  l->n = 0; l->file = calloc(r->nneeded + 1, sizeof *l->file);
  if (l->file && elf_open(&l->file[0], obj) == 0) l->n = 1;
  for (char *line = text && l->n ? strtok_r(text, "\n", &save) : NULL; line; line = strtok_r(NULL, "\n", &save)) {
    char *path = strchr(line, '\t');
    int early = 0;
    if (!path) continue;
    *path++ = 0;
    for (size_t k = 0; k < r->nneeded && strcmp(r->needed[k], "libc.so.6") != 0; k++) early |= strcmp(r->needed[k], line) == 0;
    if (early && l->n <= r->nneeded && elf_open(&l->file[l->n], path) == 0) l->n++;
  }
  free(text);
}
static int list_defines(const struct library_list *l, const char *name) { for (size_t k = 0; k < l->n; k++) if (elf_defines(&l->file[k], name)) return 1; return 0; }
/* The allocator's family, as the C library's manual has the functions that an allocator of a program's own replaces.  The C
   library has allocated in the process before a program's library is there, and always will: what its strdup or getline
   hands out is of the process's allocator.  So where a library defines one of these names, the libraries' calls go to the
   process's; and where it has a malloc, its other functions of the C library's names (a strdup, which may take its
   storage from that malloc by an inner name) are not called in the place of the C library's.  The holes alone reach them */
static void root_storage(struct root *r, const struct library_list *l) {
  static const char *const family[] = { "malloc", "free", "calloc", "realloc", "reallocarray", "memalign", "aligned_alloc", "posix_memalign",
                                        "valloc", "pvalloc", "malloc_usable_size", "free_sized", "free_aligned_sized" };
  for (size_t j = 0; j < l->n; j++) {
    const struct elf_file *f = &l->file[j];
    const int all = elf_defines(f, family[0]);
    for (size_t k = 1; k < f->nsym; k++) {
      int one = all && ELF64_ST_TYPE(f->sym[k].st_info) == STT_FUNC;
      for (size_t i = 0; !one && i < sizeof family / sizeof family[0]; i++) one = strcmp(elf_name(f, k), family[i]) == 0;
      void *at = one && f->sym[k].st_shndx != SHN_UNDEF ? dlsym(RTLD_DEFAULT, elf_name(f, k)) : NULL;
      if (at && in_exe_span(at)) at = dlsym(RTLD_NEXT, elf_name(f, k));   /* (an engine's own name, its entry for a function of the C library, its copy of a datum) */
      Dl_info i;
      const ElfW(Sym) *s = NULL;
      if (at && dladdr1(at, &i, (void **)&s, RTLD_DL_SYMENT) && s && ELF64_ST_TYPE(s->st_info) == STT_OBJECT) at = NULL;   /* (environ) */
      if (at) root_add(r, elf_name(f, k), (uintptr_t)at, STT_FUNC);
    }
  }
}
/* every name the object that holds the datum `own` has for it, bound to `copy`, where no library of the program has the name */
static void root_copies(struct root *r, const struct library_list *l, uintptr_t own, uintptr_t copy) {
  Dl_info i;
  struct link_map *m = NULL;
  if (!dladdr1((void *)own, &i, (void **)&m, RTLD_DL_LINKMAP) || !m) return;
  const ElfW(Sym) *sym = NULL; const char *str = NULL; const uint32_t *gh = NULL;
  for (const ElfW(Dyn) *d = m->l_ld; d->d_tag != DT_NULL; d++) {
    uintptr_t at = d->d_un.d_ptr < m->l_addr ? d->d_un.d_ptr + m->l_addr : d->d_un.d_ptr;
    if (d->d_tag == DT_SYMTAB) sym = (const ElfW(Sym) *)at;
    else if (d->d_tag == DT_STRTAB) str = (const char *)at;
    else if (d->d_tag == DT_GNU_HASH) gh = (const uint32_t *)at;
  }
  if (!sym || !str || !gh) return;
  /* (the hash table holds every symbol the object defines: a chain from the first of a bucket to one whose word is odd) */
  const uint32_t *bucket = gh + 4 + 2 * (size_t)gh[2], *chain = bucket + gh[0];
  for (uint32_t b = 0; b < gh[0]; b++)
    for (uint32_t k = bucket[b]; k >= gh[1]; k++) {
      if (sym[k].st_shndx != SHN_UNDEF && sym[k].st_shndx != SHN_ABS && m->l_addr + sym[k].st_value == own && !list_defines(l, str + sym[k].st_name)) root_add(r, str + sym[k].st_name, copy, STT_OBJECT);
      if (chain[k - gh[1]] & 1) break;
    }
}
static void root_needs_of(struct root *r, const char *b, size_t size) {
  const ElfW(Ehdr) *e = (const ElfW(Ehdr) *)b;
  if (size < sizeof *e || e->e_phoff + (size_t)e->e_phnum * sizeof(ElfW(Phdr)) > size) { r->failed = 1; return; }
  const ElfW(Phdr) *p = (const ElfW(Phdr) *)(b + e->e_phoff);
  const ElfW(Dyn) *dyn = NULL;
  size_t ndyn = 0, str = 0;
  for (int k = 0; k < e->e_phnum; k++) if (p[k].p_type == PT_DYNAMIC && p[k].p_offset + p[k].p_filesz <= size) { dyn = (const ElfW(Dyn) *)(b + p[k].p_offset); ndyn = p[k].p_filesz / sizeof *dyn; }
  for (size_t k = 0; k < ndyn && dyn[k].d_tag != DT_NULL; k++)
    if (dyn[k].d_tag == DT_STRTAB)
      for (int j = 0; j < e->e_phnum; j++)
        if (p[j].p_type == PT_LOAD && dyn[k].d_un.d_ptr >= p[j].p_vaddr && dyn[k].d_un.d_ptr < p[j].p_vaddr + p[j].p_filesz) str = dyn[k].d_un.d_ptr - p[j].p_vaddr + p[j].p_offset;
  if (str == 0) { r->failed = 1; return; }
  for (size_t k = 0; k < ndyn && dyn[k].d_tag != DT_NULL; k++) {
    if ((dyn[k].d_tag != DT_NEEDED && dyn[k].d_tag != DT_RPATH && dyn[k].d_tag != DT_RUNPATH) || str + dyn[k].d_un.d_val >= size) continue;
    if (dyn[k].d_tag == DT_NEEDED) root_need(r, b + str + dyn[k].d_un.d_val); else { r->path = b + str + dyn[k].d_un.d_val; r->path_tag = dyn[k].d_tag; }
  }
  root_c_library(r);
}
static uint32_t elf_hash(const char *s) { uint32_t h = 0; while (*s) { h = (h << 4) + (unsigned char)*s++; uint32_t g = h & 0xf0000000u; h ^= g >> 24; h &= ~g; } return h; }
/* the root's file: the ELF header, three program headers (all of it one segment, the dynamic section, a stack that is not
   executable), the dynamic section, the hash table, the symbols, their names.  0 where it is written */
static int root_file(const char *path, const struct root *r) {
  enum { BUCKETS = 32 };
  struct { ElfW(Ehdr) e; ElfW(Phdr) p[3]; } head;
  size_t ndyn = r->nneeded + 7, nsym = r->nsym + 1, strsz = 1;
  for (size_t k = 0; k < r->nneeded; k++) strsz += strlen(r->needed[k]) + 1;
  for (size_t k = 0; k < r->nsym; k++) strsz += strlen(r->sym[k].name) + 1;
  if (r->path) strsz += strlen(r->path) + 1;
  size_t dyn_at = sizeof head, sym_at = dyn_at + ndyn * sizeof(ElfW(Dyn)), hash_at = sym_at + nsym * sizeof(ElfW(Sym)),
         str_at = hash_at + (2 + BUCKETS + nsym) * sizeof(uint32_t), size = str_at + strsz;
  char *b = calloc(1, size);
  if (!b) return -1;
  ElfW(Dyn) *d = (ElfW(Dyn) *)(b + dyn_at);
  ElfW(Sym) *sym = (ElfW(Sym) *)(b + sym_at);
  uint32_t *hash = (uint32_t *)(b + hash_at), *bucket = hash + 2, *chain = bucket + BUCKETS;
  char *str = b + str_at;
  size_t s = 1, nd = 0;
#define ROOT_TEXT(t) (strcpy(str + s, t), s += strlen(t) + 1, s - strlen(t) - 1)
#define ROOT_DYN(tag, v) (d[nd].d_tag = (tag), d[nd].d_un.d_val = (v), nd++)
  for (size_t k = 0; k < r->nneeded; k++) ROOT_DYN(DT_NEEDED, ROOT_TEXT(r->needed[k]));
  if (r->path) ROOT_DYN(r->path_tag, ROOT_TEXT(r->path));
  ROOT_DYN(DT_HASH, hash_at); ROOT_DYN(DT_STRTAB, str_at); ROOT_DYN(DT_SYMTAB, sym_at); ROOT_DYN(DT_STRSZ, strsz); ROOT_DYN(DT_SYMENT, sizeof(ElfW(Sym)));
  hash[0] = BUCKETS; hash[1] = (uint32_t)nsym;
  for (size_t k = 1; k < nsym; k++) {
    const struct root_symbol *q = &r->sym[k - 1];
    sym[k].st_name = (uint32_t)ROOT_TEXT(q->name);
    sym[k].st_info = ELF64_ST_INFO(STB_GLOBAL, q->kind); sym[k].st_shndx = SHN_ABS; sym[k].st_value = q->at;
    uint32_t h = elf_hash(q->name) % BUCKETS;
    chain[k] = bucket[h]; bucket[h] = (uint32_t)k;
  }
#undef ROOT_TEXT
#undef ROOT_DYN
  memset(&head, 0, sizeof head);
  memcpy(head.e.e_ident, ELFMAG, SELFMAG);
  head.e.e_ident[EI_CLASS] = ELFCLASS64; head.e.e_ident[EI_DATA] = ELFDATA2LSB; head.e.e_ident[EI_VERSION] = EV_CURRENT;
  head.e.e_type = ET_DYN; head.e.e_machine = EM_X86_64; head.e.e_version = EV_CURRENT; head.e.e_phoff = sizeof head.e;
  head.e.e_ehsize = sizeof head.e; head.e.e_phentsize = sizeof head.p[0]; head.e.e_phnum = 3;
  head.p[0].p_type = PT_LOAD; head.p[0].p_flags = PF_R | PF_W; head.p[0].p_filesz = head.p[0].p_memsz = size; head.p[0].p_align = 4096;
  head.p[1].p_type = PT_DYNAMIC; head.p[1].p_flags = PF_R | PF_W; head.p[1].p_offset = head.p[1].p_vaddr = head.p[1].p_paddr = dyn_at;
  head.p[1].p_filesz = head.p[1].p_memsz = ndyn * sizeof(ElfW(Dyn)); head.p[1].p_align = 8;
  head.p[2].p_type = PT_GNU_STACK; head.p[2].p_flags = PF_R | PF_W; head.p[2].p_align = 16;
  memcpy(b, &head, sizeof head);
  FILE *f = fopen(path, "w");
  int ok = f != NULL && fwrite(b, 1, size, f) == size;
  if (f && fclose(f) != 0) ok = 0;
  free(b);
  return ok ? 0 : -1;
}
/* the name by which the loader is given an object made in a directory of its own below TMPDIR (path): it reads $ORIGIN,
   $LIB and $PLATFORM in a path, so where the name has a dollar sign the directory's parent is named by a descriptor,
   which is the result, to be closed behind the load; else -1.  The directory's own name stays: the loader takes two
   objects of one name for one */
int pa_x_ffi_for_loader(char *to, size_t cap, const char *path) {
  const char *own = strrchr(path, '/');
  while (own && own > path && own[-1] != '/') own--;
  int up = -1;
  if (own && own > path && strchr(path, '$')) {
    char dir[4400];
    snprintf(dir, sizeof dir, "%.*s", (int)(own - path), path);
    up = open(dir, O_PATH | O_DIRECTORY | O_CLOEXEC);
  }
  if (up >= 0) snprintf(to, cap, "/proc/self/fd/%d/%s", up, own); else snprintf(to, cap, "%s", path);
  return up;
}
/* the root of the holes' object obj, written to path, with the libraries the helper has listed: 0 where it is.  Of the holes'
   names those the root defines as functions become NULL: such a hole is not where the loader binds it (as_linked).  dir: the
   descriptor of pa_x_ffi_for_loader for obj */
static int root_write(const char *path, const char *obj, const char *listing, char **holes, size_t nholes, int *dir) {
  struct root r = { NULL, 0, NULL, 0, NULL, 0, 0 };
  struct library_list l;
  size_t size = 0;
  char *b = file_bytes(obj, &size);
  for (size_t k = 0; k < pre_n; k++) if (pre_spans[k].name && strchr(pre_spans[k].name, '/')) root_need(&r, pre_spans[k].name);   /* (the system's page has no path) */
  char named[4400]; const int up = pa_x_ffi_for_loader(named, sizeof named, obj);
  root_need(&r, named); *dir = up;
  if (b) root_needs_of(&r, b, size); else r.failed = 1;
  list_read(&l, obj, listing, &r);
  root_storage(&r, &l);
  for (size_t k = 0; k < r.nsym; k++) for (size_t j = 0; j < nholes; j++) if (holes[j] && strcmp(holes[j], r.sym[k].name) == 0) holes[j] = NULL;
  for (size_t k = 0; k < exe_copies_n; k++) if (exe_copies[k].own) root_copies(&r, &l, exe_copies[k].own, exe_copies[k].copy);
  int st = r.failed ? -1 : root_file(path, &r);
  for (size_t k = 0; k < r.nsym; k++) free(r.sym[k].name);
  free(r.sym); free(r.needed); free(b); list_free(&l);
  return st;
}
/* a sanitizer's runtime is in the process: every one of them has this entry */
static int sanitized(void) { return dlsym(RTLD_DEFAULT, "__sanitizer_print_stack_trace") != NULL; }
/* where the object was loaded without a root: the place a linked program finds the name at.  The loader's word `a` lies in
   the object itself: its own definition; else in a preloaded object, where the first definition past the engine's
   executable lies in one; else at the first definition in the object's own dependency order; a datum the executable
   has a copy of is the copy */
static void *as_linked(const char *name, void *a, const struct span_query *self, void *h) {
  if (!(self->found && (uintptr_t)a >= self->s.lo && (uintptr_t)a < self->s.hi)) {
    void *p = in_exe_span(a) ? dlsym(RTLD_NEXT, name) : a;
    if (p && pre_n > 0 && preloaded(p)) a = p;
    else { void *d = dlsym(h, name); if (d) a = d; }
  }
  void *c = copy_of(a);
  return c ? c : a;
}
/* the helper, run and waited for: its status, -1 where it could not be run.  SIGCHLD is the default meanwhile (a
   program may have set it to be ignored, and then no child can be waited for: the second review's F10) */
static int run_helper(const char *helper, char **argv) {
  struct sigaction dfl, old;
  memset(&dfl, 0, sizeof dfl); dfl.sa_handler = SIG_DFL; sigemptyset(&dfl.sa_mask);
  /* (the third review's F10) the descriptors of the objects made before are closed in every program the engine starts
     but this helper, which hands them to the linker (a descriptor put onto itself loses its close-on-exec) */
  posix_spawn_file_actions_t fa;
  if (posix_spawn_file_actions_init(&fa) != 0) return -1;
  for (size_t k = 0; k < link_objs; k++) if (posix_spawn_file_actions_adddup2(&fa, link_fds[k], link_fds[k]) != 0) { posix_spawn_file_actions_destroy(&fa); return -1; }
  sigaction(SIGCHLD, &dfl, &old);
  pid_t pid;
  int st = 0, r = -1;
  /* (the environment through the loader: a reference to environ in this file would give every engine a copy of it, and
     the C library's other names for it would read storage no one writes: the third review's F8) */
  char ***env = dlsym(RTLD_DEFAULT, "environ");
  if (posix_spawn(&pid, helper, &fa, NULL, argv, env ? *env : NULL) == 0) {
    while (waitpid(pid, &st, 0) < 0 && errno == EINTR) {}
    if (WIFEXITED(st)) r = WEXITSTATUS(st);
  }
  sigaction(SIGCHLD, &old, NULL);
  posix_spawn_file_actions_destroy(&fa);
  return r;
}
int64_t pa_x_ffi_link_run(int64_t unused) {
  (void)unused;
  const char *helper = NULL, *tool = "pa68";
  size_t holes = 0, libs = 0;
  struct link_text sig = { NULL, 0, 0 };
  /* the holes no object has taken, each once (a name the map has is decided), and the signature of what is linked */
  char **fresh = calloc(link_n + 1, sizeof *fresh);
  size_t scap = 16; while (scap < 2 * link_n + 2) scap *= 2;
  char **seen = calloc(scap, sizeof *seen);   /* (the names taken, by their hash: each once, in linear time) */
  if (!fresh || !seen) { free(fresh); free(seen); return 2; }
  for (size_t k = 0; k < link_n; k++) {
    struct link_item *it = &link_items[k];
    if (it->kind == LINK_HELPER) helper = it->text;
    else if (it->kind == LINK_TOOL) tool = it->text;
    else if (it->kind == LINK_DIR || it->kind == LINK_LIB) { if (it->kind == LINK_LIB) libs++; if (text_add(&sig, it->kind, it->text) != 0) { free(fresh); free(seen); free(sig.s); return 2; } }
    else if (it->kind == LINK_HOLE && !pa_x_runtime_name(it->text) && !map_get(it->text)) {
      size_t j = name_hash(it->text) & (scap - 1);
      while (seen[j] && strcmp(seen[j], it->text) != 0) j = (j + 1) & (scap - 1);
      if (!seen[j]) { seen[j] = it->text; fresh[holes++] = it->text; }
    }
  }
  free(seen);
  /* nothing to decide: no library and no hole, or the libraries of the last object and no hole it has not taken */
  if ((holes == 0 && libs == 0) || (holes == 0 && link_last && sig.s && strcmp(link_last, sig.s) == 0)) { free(fresh); free(sig.s); return 0; }
  if (!helper) { free(fresh); free(sig.s); return 2; }
  char dir[4200];
  const char *tmp = getenv("TMPDIR");
  snprintf(dir, sizeof dir, "%s/pa68holes.XXXXXX", tmp && *tmp ? tmp : "/tmp");
  char template[4200]; memcpy(template, dir, sizeof template);   /* (mkdtemp may leave letters of its own in dir) */
  if (!mkdtemp(dir)) {
    snprintf(open_error, sizeof open_error, "%s: %s", template, strerror(errno));
    free(fresh); free(sig.s); return 4;
  }
  char src[4400], obj[4400], root[4400], listing[4400];
  snprintf(src, sizeof src, "%s/holes.s", dir); snprintf(obj, sizeof obj, "%s/holes.so", dir); snprintf(root, sizeof root, "%s/root.so", dir); snprintf(listing, sizeof listing, "%s/holes.so.libs", dir);
  FILE *f = fopen(src, "w");
  if (!f) { link_clean(dir); free(fresh); free(sig.s); return 2; }
  fprintf(f, "        .section .note.GNU-stack,\"\",@progbits\n        .section .rodata\n");
  for (size_t k = 0; k < holes; k++) fprintf(f, ".Lpa68_name%zu:\n        .asciz \"%s\"\n", k, fresh[k]);
  fprintf(f, "        .section .data.rel.ro,\"aw\",@progbits\n        .p2align 3\n        .globl %s\n%s:\n        .quad %zu\n"
             "        .globl %s\n%s:\n", TABLE_COUNT, TABLE_COUNT, holes, TABLE_NAMES, TABLE_NAMES);
  for (size_t k = 0; k < holes; k++) fprintf(f, "        .quad .Lpa68_name%zu\n", k);
  fprintf(f, "        .globl %s\n%s:\n", TABLE_AT, TABLE_AT);
  for (size_t k = 0; k < holes; k++) fprintf(f, "        .quad %s\n", fresh[k]);
  if (fclose(f) != 0) { link_clean(dir); free(fresh); free(sig.s); return 2; }
  /* the helper: helper --tool T --shared -o OBJ -L D... -l L... -- SRC EARLIER-OBJECT... */
  size_t na = 0, cap = 12 + 2 * link_n + link_objs;
  char **argv = calloc(cap, sizeof *argv);
  char (*fdpath)[40] = calloc(link_objs + 1, sizeof *fdpath);
  if (!argv || !fdpath) { free(argv); free(fdpath); link_clean(dir); free(fresh); free(sig.s); return 2; }
  argv[na++] = (char *)helper; argv[na++] = "--tool"; argv[na++] = (char *)tool; argv[na++] = "--shared"; argv[na++] = "-o"; argv[na++] = obj;
  for (size_t k = 0; k < link_n; k++) {
    if (link_items[k].kind == LINK_DIR) { argv[na++] = "-L"; argv[na++] = link_items[k].text; }
    else if (link_items[k].kind == LINK_LIB) { argv[na++] = "-l"; argv[na++] = link_items[k].text; }
  }
  argv[na++] = "--"; argv[na++] = src;
  for (size_t k = 0; k < link_objs; k++) { snprintf(fdpath[k], sizeof fdpath[k], "/proc/self/fd/%d", link_fds[k]); argv[na++] = fdpath[k]; }
  argv[na] = NULL;
  if (pa68_sys_flush_all) pa68_sys_flush_all();
  int st = run_helper(helper, argv);
  free(argv); free(fdpath);
  if (st != 0 && st != 1) { link_clean(dir); free(fresh); free(sig.s); return 2; }
  if (st == 1) { link_clean(dir); free(fresh); free(sig.s); return 1; }
  open_error[0] = 0;
  process_once();
  const int deep = !sanitized();
  int dir_of_obj = -1;
  if (deep && root_write(root, obj, listing, fresh, holes, &dir_of_obj) != 0) {
    snprintf(open_error, sizeof open_error, "%s: %s", root, strerror(errno));
    if (dir_of_obj >= 0) close(dir_of_obj);
    link_clean(dir); free(fresh); free(sig.s); return 3;
  }
  char named[4400]; const int up = pa_x_ffi_for_loader(named, sizeof named, deep ? root : obj);
  void *h = dlopen(named, RTLD_NOW | RTLD_GLOBAL | (deep ? RTLD_DEEPBIND : 0));
  if (up >= 0) close(up);
  if (dir_of_obj >= 0) close(dir_of_obj);
  if (!h) {
    const char *e = dlerror(); size_t n = e ? strlen(e) : 0;
    if (n >= sizeof open_error) n = sizeof open_error - 1;
    memcpy(open_error, e ? e : "", n); open_error[n] = 0;
    link_clean(dir); free(fresh); free(sig.s); return 3;
  }
  /* the object is kept by a descriptor for the later objects (the limit of descriptors raised once to the hard one) */
  if (link_objs == 0) { struct rlimit rl; if (getrlimit(RLIMIT_NOFILE, &rl) == 0 && rl.rlim_cur < rl.rlim_max) { rl.rlim_cur = rl.rlim_max; setrlimit(RLIMIT_NOFILE, &rl); } }
  int fd = open(obj, O_RDONLY | O_CLOEXEC);
  const uint64_t *count = dlsym(h, TABLE_COUNT);
  const char *const *names = dlsym(h, TABLE_NAMES);
  void *const *at = dlsym(h, TABLE_AT);
  if (fd >= 0) {
    if (link_objs == link_objs_cap) {
      size_t c = link_objs_cap ? 2 * link_objs_cap : 16;
      int *fds = realloc(link_fds, c * sizeof *fds);
      if (fds) { link_fds = fds; link_objs_cap = c; }
    }
    if (link_objs < link_objs_cap) link_fds[link_objs++] = fd; else close(fd);
  }
  /* where each symbol lies (above): where the loader has bound the table's word, under the root; a function that the root
     has defined over a library's is that library's for a hole: it is looked up in the holes' object's own list */
  struct span_query self = { (uintptr_t)count, { 0, 0, NULL }, 0 };
  if (count) dl_iterate_phdr(span_holding, &self);
  Dl_info i;
  if (deep && count && dladdr(count, &i)) h = dlopen(i.dli_fname, RTLD_NOW | RTLD_NOLOAD);
  if (count && names && at)
    for (uint64_t k = 0; k < *count; k++) map_put(names[k], deep && fresh[k] ? at[k] : as_linked(names[k], at[k], &self, h));
  link_clean(dir);
  free(fresh);
  free(link_last); link_last = sig.s;
  return 0;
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

/* (X215) The stubs of callbacks (spec/foreign_interface.md 4.4).  C takes a routine as a function pointer and nothing beside it,
   so every routine handed over needs an address of its own.  A stub is the same eleven bytes everywhere, sixteen apart in a
   page of code: lea slot(%rip), %r10; jmp *8(%r10), the slot lying at the same distance in the page behind it and holding
   the record and the entry of whoever took the stub (the compiled runtime's adapters, rt/c/pa68par.c; the reference
   interpreter's generic entry).  A page of code is written while it is not executable, then made executable and never
   written again; the page of slots is never executable (W^X).  A stub that is ended leads to a diagnostic: C called a
   callback whose call had returned, or one released.  Ended stubs are taken again in the order they ended, by the thread
   that ended them, and only when STUB_QUARANTINE others wait behind them: so such a call is caught unless that many
   trampolines came and went since.  Pages are added as they are wanted, under a lock; a thread takes and ends its stubs
   without one.  No dependency on the runtime: the interpreter built by GNU Algol 68 links this object alone. */
#include <sys/mman.h>
#define STUB_PAGE 4096
#define STUB_SIZE 16
#define STUBS_A_PAGE (STUB_PAGE / STUB_SIZE)
#define STUB_QUARANTINE 1024
typedef struct { void *record; void *entry; } stub_slot;
static pthread_mutex_t stub_mu = PTHREAD_MUTEX_INITIALIZER;
static unsigned char *stub_fresh = NULL; static int stub_fresh_left = 0;   /* the stubs of the newest page not taken yet (under stub_mu) */
/* the ended stubs of this thread, the oldest at stub_head, in two rings (the first review's F6): ring 0 the compiled runtime's
   trampolines, ring 1 the reference interpreter's.  A reference interpreter that PA/68 compiled makes a trampoline of the
   compiled runtime's at every C call it makes (its own entry, handed with the call); in one ring with the program's they
   moved the program's quarantine */
static __thread unsigned char **stub_ring[2] = { NULL, NULL };
static __thread int64_t stub_cap[2] = { 0, 0 }, stub_head[2] = { 0, 0 }, stub_count[2] = { 0, 0 };
extern void pa68_sys_exit_now(int32_t code, const uint8_t *message, size_t length) __attribute__((weak, noreturn));
void pa_x_stub_expired(void) {   /* C called an ended stub: the process ends with the diagnostic, as at a trap in foreign code (5.5) */
  static const char text[] = "pa68: error F-implementation: a C function called a callback after the call it was given to had returned, "
                             "or after release callback ended it (spec/foreign_interface.md 4.4)\n";
  if (pa68_sys_exit_now) pa68_sys_exit_now(70, (const uint8_t *)text, sizeof text - 1);
  if (write(2, text, sizeof text - 1) < 0) { }
  _exit(70);
}
/* (the first review's F4) a routine given to a C call called on another thread, fiber or task than the call's: the process ends,
   as at a call after the call's return (the compiled runtime asks in pa_x_cb_enter, the reference engine in callback_in) */
int64_t pa_x_ffi_wrong_task(int64_t unused) {
  static const char text[] = "pa68: error F-implementation: a C function called a routine it was given on another thread or task than the call's "
                             "(spec/foreign_interface.md 4.4)\n";
  (void)unused;
  if (pa68_sys_exit_now) pa68_sys_exit_now(70, (const uint8_t *)text, sizeof text - 1);
  if (write(2, text, sizeof text - 1) < 0) { }
  _exit(70);
}
static unsigned char **stub_pages = NULL; static int64_t stub_npages = 0, stub_pages_cap = 0;   /* every page of stubs (under stub_mu) */
static unsigned char *stub_new(void) {   /* under stub_mu */
  if (stub_fresh_left == 0) {
    if (stub_npages == stub_pages_cap) {
      int64_t cap = stub_pages_cap ? 2 * stub_pages_cap : 64;
      unsigned char **pages = realloc(stub_pages, (size_t)cap * sizeof *pages);
      if (!pages) return NULL;
      stub_pages = pages; stub_pages_cap = cap;
    }
    unsigned char *m = mmap(NULL, 2 * STUB_PAGE, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (m == MAP_FAILED) return NULL;
    for (int k = 0; k < STUBS_A_PAGE; k++) {
      unsigned char *st = m + k * STUB_SIZE;
      int32_t disp = STUB_PAGE - 7;   /* rip behind the lea is st + 7; the slot is st + STUB_PAGE */
      st[0] = 0x4c; st[1] = 0x8d; st[2] = 0x15; memcpy(st + 3, &disp, 4);   /* lea disp(%rip), %r10 */
      st[7] = 0x41; st[8] = 0xff; st[9] = 0x62; st[10] = 0x08;             /* jmp *8(%r10) */
      for (int q = 11; q < STUB_SIZE; q++) st[q] = 0xcc;
    }
    if (mprotect(m, STUB_PAGE, PROT_READ | PROT_EXEC) != 0) { munmap(m, 2 * STUB_PAGE); return NULL; }
    stub_fresh = m; stub_fresh_left = STUBS_A_PAGE; stub_pages[stub_npages++] = m;
  }
  unsigned char *st = stub_fresh + (STUBS_A_PAGE - stub_fresh_left) * STUB_SIZE;
  stub_fresh_left--;
  return st;
}
/* (X267) what is rare stands apart, here and below: errno is the program's (a call of a C function follows, or has just returned) and is
   kept there, and the way of an ordinary callback has no part in it */
static __attribute__((noinline)) unsigned char *stub_made(void) {
  int kept = errno;
  pthread_mutex_lock(&stub_mu); unsigned char *st = stub_new(); pthread_mutex_unlock(&stub_mu);
  errno = kept; return st;
}
/* a stub of this thread's for the record and the entry; NULL when the system gives no executable page */
void *pa_x_stub_take_in(void *record, void *entry, int ring) {
  unsigned char *st;
  if (stub_count[ring] > STUB_QUARANTINE) { st = stub_ring[ring][stub_head[ring]]; stub_head[ring] = (stub_head[ring] + 1) % stub_cap[ring]; stub_count[ring]--; }
  else { st = stub_made(); if (!st) return NULL; }
  stub_slot *slot = (stub_slot *)(st + STUB_PAGE);
  slot->record = record; __atomic_store_n(&slot->entry, entry, __ATOMIC_RELEASE);
  return st;
}
void *pa_x_stub_take(void *record, void *entry) { return pa_x_stub_take_in(record, entry, 0); }
void *pa_x_stub_record(void *stub) { return ((stub_slot *)((unsigned char *)stub + STUB_PAGE))->record; }
/* (X215c) whether p is a stub of these pages (release callback is given any bits a program has) */
int32_t pa_x_stub_owned(const void *p) {
  uintptr_t a = (uintptr_t)p; int32_t found = 0;
  if (a % STUB_SIZE != 0) return 0;
  pthread_mutex_lock(&stub_mu);
  for (int64_t k = 0; k < stub_npages && !found; k++) found = a >= (uintptr_t)stub_pages[k] && a < (uintptr_t)stub_pages[k] + STUB_PAGE;
  pthread_mutex_unlock(&stub_mu);
  return found;
}
static __attribute__((noinline)) int stub_ring_grown(int r) {   /* (X267: errno kept, apart) */
  int kept = errno;
  int64_t cap = stub_cap[r] ? 2 * stub_cap[r] : 2 * STUB_QUARANTINE;
  unsigned char **ring = malloc((size_t)cap * sizeof *ring);
  if (!ring) return 0;
  for (int64_t k = 0; k < stub_count[r]; k++) ring[k] = stub_ring[r][(stub_head[r] + k) % stub_cap[r]];
  free(stub_ring[r]); stub_ring[r] = ring; stub_cap[r] = cap; stub_head[r] = 0;
  errno = kept; return 1;
}
/* the stub ends: a call through it is the diagnostic; it waits behind the stubs this thread ended before */
void pa_x_stub_end_in(void *stub, int r) {
  stub_slot *slot = (stub_slot *)((unsigned char *)stub + STUB_PAGE);
  __atomic_store_n(&slot->entry, (void *)pa_x_stub_expired, __ATOMIC_RELEASE);
  /* (the second review's F1) the slot keeps naming the record until the stub is given out again: a call on its way, which has
     taken the entry from the slot and reads the record behind it, reads the record that ended (kept: pa_x_cb_end,
     pa_x_ffi_cb_end), never NULL */
  if (stub_count[r] == stub_cap[r] && !stub_ring_grown(r)) return;   /* (the stub is lost, not taken again: never a wrong reuse) */
  stub_ring[r][(stub_head[r] + stub_count[r]) % stub_cap[r]] = stub; stub_count[r]++;
}
void pa_x_stub_end(void *stub) { pa_x_stub_end_in(stub, 0); }
/* (the second review's F11) the stub of a durable trampoline ends for good: no later trampoline has it.  A FOREIGN value is
   the address alone (spec 4.3: the pointer C calls), with no bits free for a generation that C would not see, so a value
   the program still holds after its release names this stub and nothing later: a call through it is the diagnostic, a
   release of it F-implementation.  Sixteen bytes of a page of stubs a durable trampoline, for the life of the process */
void pa_x_stub_retire(void *stub) {
  stub_slot *slot = (stub_slot *)((unsigned char *)stub + STUB_PAGE);
  __atomic_store_n(&slot->entry, (void *)pa_x_stub_expired, __ATOMIC_RELEASE);
}

/* (X215d) Requests of callbacks that threads the runtime does not know make (spec/foreign_interface.md 4.5, D120): such a
   thread runs no PA/68 code.  It puts a request into this queue (what the program's main thread is to run: the adapter's
   inner part with the adapter's frame, or the interpreter's entry with its block) and waits until the request is
   answered; the main thread takes the requests in the order they came, where it waits and at its polls, runs each, and
   answers it.  pa_cb_requests is the number queued, which a poll reads; the runtime gives a routine that wakes the main
   thread where it sleeps.  No dependency on the runtime: the interpreter built by GNU Algol 68 links this object alone. */
#include <stdatomic.h>
#include <time.h>
typedef struct pa_cb_request {
  void (*run)(void *arg); void *arg;
  int done, unrun, err; pthread_mutex_t mu; pthread_cond_t cv;   /* (unrun: answered without running, the second review's F4; (X267) err: the asking thread's errno, which the routine finds, and what it leaves) */
  struct pa_cb_request *next;
} pa_cb_request;
/* two queues: the compiled runtime's (its adapters' inner parts) and the reference interpreter's (its generic entry), which
   a stage-1 interpreter has both of: the runtime's polls serve the first, the interpreter the second */
typedef struct { pthread_mutex_t mu; pa_cb_request *head, *tail; _Atomic int64_t *count; void (*wake)(void); } req_queue;
_Atomic int64_t pa_cb_requests = 0, pa_ffi_requests = 0;
static req_queue rq_compiled = { PTHREAD_MUTEX_INITIALIZER, NULL, NULL, &pa_cb_requests, NULL };
static req_queue rq_interp = { PTHREAD_MUTEX_INITIALIZER, NULL, NULL, &pa_ffi_requests, NULL };
void pa_x_cb_request_hook(void (*wake)(void)) { rq_compiled.wake = wake; }
/* (X297) the child of a fork has the thread alone that made it.  The threads whose requests wait are the parent's, and those that make
   the reference engine's calls that are out: the queues are empty, such a call never returns (pa_x_ffi_wait), and the locks,
   which one of them may have held, are free */
static void fork_child(void) {
  req_queue *qs[] = { &rq_compiled, &rq_interp };
  for (int k = 0; k < 2; k++) { pthread_mutex_init(&qs[k]->mu, NULL); qs[k]->head = qs[k]->tail = NULL; atomic_store(qs[k]->count, 0); }
  pthread_mutex_init(&started_mu, NULL); pthread_cond_init(&started_cv, NULL);
  for (struct started *s = started_calls; s; s = s->next) if (!s->done) s->gone = 1;
  main_gone = !ffi_calls || ffi_in_started != 0;
}
static pthread_once_t fork_once = PTHREAD_ONCE_INIT;
static void fork_watched(void) { pthread_atfork(NULL, NULL, fork_child); }
static void fork_watch(void) { pthread_once(&fork_once, fork_watched); }
static int64_t req_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }
/* on the calling thread: the request goes to the main thread, and comes back when it has run (a little spinning first: a
   main thread that is at a poll answers within microseconds, and a condition variable costs a few) */
static int req_post(req_queue *q, void (*run)(void *), void *arg) {
  fork_watch(); if (q == &rq_interp && main_gone) needs_the_parent();
  pa_cb_request r; r.run = run; r.arg = arg; r.done = 0; r.unrun = 0; r.err = errno; r.next = NULL;
  pthread_mutex_init(&r.mu, NULL); pthread_cond_init(&r.cv, NULL);
  pthread_mutex_lock(&q->mu);
  if (q->tail) q->tail->next = &r; else q->head = &r;
  q->tail = &r; atomic_fetch_add(q->count, 1);
  pthread_mutex_unlock(&q->mu);
  if (q->wake) q->wake();
  int64_t until = req_now() + 20000;
  while (!__atomic_load_n(&r.done, __ATOMIC_ACQUIRE) && req_now() < until) { }
  pthread_mutex_lock(&r.mu);
  while (!r.done) pthread_cond_wait(&r.cv, &r.mu);
  pthread_mutex_unlock(&r.mu);
  pthread_cond_destroy(&r.cv); pthread_mutex_destroy(&r.mu);
  errno = r.err;
  return !r.unrun;
}
static void *req_take(req_queue *q) {   /* on the main thread: the oldest request, NULL where none waits */
  if (atomic_load(q->count) == 0) return NULL;
  pthread_mutex_lock(&q->mu);
  pa_cb_request *r = q->head;
  if (r) { q->head = r->next; if (!q->head) q->tail = NULL; atomic_fetch_sub(q->count, 1); }
  pthread_mutex_unlock(&q->mu);
  return r;
}
int32_t pa_x_cb_request(void (*run)(void *), void *arg) { return req_post(&rq_compiled, run, arg); }
void *pa_x_cb_request_take(void) { return req_take(&rq_compiled); }
void *pa_x_cb_request_arg(void *req, void (*run)(void *)) { const pa_cb_request *r = (const pa_cb_request *)req; return r->run == run ? r->arg : NULL; }   /* (X297) what it hands to run */
void pa_x_cb_request_run(void *req) { pa_cb_request *r = (pa_cb_request *)req; errno = r->err; r->run(r->arg); r->err = errno; }
void pa_x_cb_request_answer(void *req) {   /* the request has run: its thread goes on (its request lives on that thread's stack) */
  pa_cb_request *r = (pa_cb_request *)req;
  pthread_mutex_lock(&r->mu); __atomic_store_n(&r->done, 1, __ATOMIC_RELEASE); pthread_cond_signal(&r->cv); pthread_mutex_unlock(&r->mu);
}
void pa_x_cb_request_unrun(void *req) {   /* (the second review's F4) answered without running: the thread takes the pending value */
  ((pa_cb_request *)req)->unrun = 1; pa_x_cb_request_answer(req);
}
/* (X215d) the interpreter's service: it runs the requests that wait with its entry for them (a callback as a fresh task) */
static void ffi_wake(void) { pthread_mutex_lock(&started_mu); pthread_cond_broadcast(&started_cv); pthread_mutex_unlock(&started_mu); }
/* (the second review's F7) the interpreter serves from now on: a thread's call is queued (no longer the diagnostic of a
   trampoline nobody serves), and waits for the interpreter's next poll or wait; the start of a run answers nothing */
int64_t pa_x_ffi_serving_on(void) {
  if (!atomic_load(&ffi_serving)) { rq_interp.wake = ffi_wake; atomic_store(&ffi_serving, 1); }
  return 0;
}
int64_t pa_x_ffi_stub_expired(int64_t unused) { (void)unused; pa_x_stub_expired(); return 0; }   /* (the second review's F3: the interpreter's) */
struct ffi_serving_now { struct ffi_serving_now *outer; pa_cb_request *req; void *r, *cb; char *block; int64_t hidden; int gone; };   /* (the requests under way: pa_x_ffi_leave_served) */
static struct ffi_serving_now *ffi_now = NULL;
/* (X297) as many as wait now: threads that call without a pause would keep it here.  Inside a callback that is served, one: each
   would serve the rest of them inside itself */
int64_t pa_x_ffi_serve(int64_t entry) {
  static int inside = 0;
  (void)pa_x_ffi_serving_on();
  int64_t n = 0, most = inside ? 1 : atomic_load(&pa_ffi_requests); void *req; ffi_entry_fn saved = ffi_entry;
  inside++;
  while (n < most && (req = req_take(&rq_interp))) {
    struct ffi_serving_now me = { ffi_now, req, NULL, NULL, NULL, 0, 0 }; ffi_now = &me;
    ffi_entry = (ffi_entry_fn)(intptr_t)entry; pa_cb_request *q = req; errno = q->err; q->run(q->arg);
    ffi_now = me.outer; n++;
    if (!me.gone) { q->err = errno; pa_x_cb_request_answer(req); }   /* (else it has been answered, and lies on the stack of a thread that has gone on) */
  }
  inside--; ffi_entry = saved;
  return n;
}
int64_t pa_x_ffi_requests(void) { return atomic_load(&pa_ffi_requests); }
int64_t pa_x_ffi_wait_request(void) {   /* until a request comes: the program's tasks are halted while a durable trampoline lives */
  pthread_mutex_lock(&started_mu);
  while (atomic_load(&pa_ffi_requests) == 0) pthread_cond_wait(&started_cv, &started_mu);
  pthread_mutex_unlock(&started_mu);
  return 0;
}

/* (X215) The reference interpreter's trampolines (spec/foreign_interface.md 4.4; op_callback in src/engine/interp.a68).  The
   interpreter describes a routine's signature as the convention classifies it (CABI): for every parameter the classes of its
   two eightbytes, its size and alignment (a name is a pointer: an integer of eight bytes), and the result's.  A stub of
   the pages above leads to one generic entry for every signature: it puts every argument register and the address of the
   stack's arguments into a block, and the dispatcher lays the parameters out as C gave them, each at its alignment one
   behind the other (pa_x_ffi_cb_offset names the place of each, 0 the result's), in a block on its own stack, and comes
   into the interpreter through the entry of the call that is out on this thread (ffi_entry): the interpreter runs the
   routine and writes its result, or the pending value (D120), into the block.  The storage lent for the calls that are out
   is the calls', not this one's: the interpreter's own calls inside the callback begin anew without giving it back
   (lent_blocks is put aside while it runs).  A trampoline that nobody gave an entry (a call started on a thread of its own,
   a thread the interpreter does not know) is X215d's: such a call ends the process with a diagnostic. */
#define CB_PARAMS 128
typedef struct ffi_cb {
  int64_t id; int n; int64_t block;   /* the interpreter's number, the parameters, the bytes of the block */
  int8_t c1[CB_PARAMS + 1], c2[CB_PARAMS + 1]; int32_t size[CB_PARAMS + 1], align[CB_PARAMS + 1], at[CB_PARAMS + 1];   /* [0]: the result */
  void *stub;
  _Atomic int32_t holds;   /* (the second review's F3) requests that wait or run with it: it is not freed meanwhile */
} ffi_cb;
int64_t pa_x_ffi_cb_new(int64_t id, int64_t n, int64_t rc1, int64_t rc2, int64_t rsize, int64_t ralign) {
  if (n < 0 || n > CB_PARAMS) return 0;
  ffi_cb *cb = calloc(1, sizeof *cb);
  if (!cb) return 0;
  cb->id = id; cb->n = (int)n; cb->c1[0] = (int8_t)rc1; cb->c2[0] = (int8_t)rc2; cb->size[0] = (int32_t)rsize; cb->align[0] = (int32_t)(ralign < 1 ? 1 : ralign);
  return (int64_t)(intptr_t)cb;
}
int64_t pa_x_ffi_cb_param(int64_t handle, int64_t k, int64_t c1, int64_t c2, int64_t size, int64_t align) {
  ffi_cb *cb = (ffi_cb *)(intptr_t)handle;
  if (k < 1 || k > cb->n) return 0;
  cb->c1[k] = (int8_t)c1; cb->c2[k] = (int8_t)c2; cb->size[k] = (int32_t)size; cb->align[k] = (int32_t)(align < 1 ? 1 : align);
  return 0;
}
int64_t pa_x_ffi_cb_offset(int64_t handle, int64_t k) { return ((ffi_cb *)(intptr_t)handle)->at[k]; }
extern void pa_x_ffi_cb_entry(void);
/* the layout of the block, and a stub that leads to the generic entry: its address, 0 when there is no executable page */
int64_t pa_x_ffi_cb_stub(int64_t handle) {
  ffi_cb *cb = (ffi_cb *)(intptr_t)handle; int64_t off = 0;
  for (int k = 0; k <= cb->n; k++) {
    int64_t a = cb->align[k] > 16 ? 16 : cb->align[k], sz = cb->size[k] < 16 ? 16 : cb->size[k];
    off = (off + a - 1) / a * a; cb->at[k] = (int32_t)off; off += sz;
  }
  cb->block = (off + 15) / 16 * 16;
  cb->stub = pa_x_stub_take_in(cb, (void *)pa_x_ffi_cb_entry, 1);   /* (the interpreter's own ring: the first review's F6) */
  return (int64_t)(intptr_t)cb->stub;
}
/* the trampoline ends: a later call of the stub is the diagnostic.  (X215d) The record is kept until CB_RETIRED others have
   ended after it: a call on its way (the stub's slot names it: the second review's F1) reads it.  (F3) A record that a
   request holds (one queued or being served: pa_x_ffi_cb_dispatch) is not freed: it goes behind the others again and waits
   for a later end.  The answer is the interpreter's number of the record freed now (0: none), whose entry the
   interpreter gives up with it (cb_end in interp.a68): the two follow one ring */
#define CB_RETIRED 1024
static ffi_cb **cb_retired = NULL; static int64_t cb_retired_head = 0, cb_retired_count = 0, cb_retired_cap = 0;
static int cb_retired_push(ffi_cb *cb) {
  if (cb_retired_count == cb_retired_cap) {
    int64_t cap = cb_retired_cap ? 2 * cb_retired_cap : CB_RETIRED + 1;
    ffi_cb **ring = malloc((size_t)cap * sizeof *ring);
    if (!ring) return 0;   /* (kept for good: never a wrong reuse) */
    for (int64_t k = 0; k < cb_retired_count; k++) ring[k] = cb_retired[(cb_retired_head + k) % cb_retired_cap];
    free(cb_retired); cb_retired = ring; cb_retired_cap = cap; cb_retired_head = 0;
  }
  cb_retired[(cb_retired_head + cb_retired_count) % cb_retired_cap] = cb; cb_retired_count++;
  return 1;
}
static int64_t cb_retired_after(ffi_cb *cb) {
  if (!cb_retired_push(cb) || cb_retired_count <= CB_RETIRED) return 0;
  ffi_cb *o = cb_retired[cb_retired_head]; cb_retired_head = (cb_retired_head + 1) % cb_retired_cap; cb_retired_count--;
  if (atomic_load(&o->holds) > 0) { (void)cb_retired_push(o); return 0; }   /* (a request holds it: behind the others again) */
  int64_t id = o->id; free(o);
  return id;
}
int64_t pa_x_ffi_cb_end(int64_t handle) {
  ffi_cb *cb = (ffi_cb *)(intptr_t)handle;
  if (cb->stub) pa_x_stub_end_in(cb->stub, 1);   /* (the interpreter's own ring: the first review's F6) */
  return cb_retired_after(cb);
}
int64_t pa_x_ffi_cb_end_durable(int64_t handle) {   /* (the second review's F11) a durable one's stub ends for good */
  ffi_cb *cb = (ffi_cb *)(intptr_t)handle;
  if (cb->stub) pa_x_stub_retire(cb->stub);
  return cb_retired_after(cb);
}
typedef struct { int64_t ints[6]; double reals[8]; const char *stack; int64_t rax, rdx; double x0, x1; int64_t form; unsigned char x87[16]; } ffi_regs;
_Static_assert(sizeof(ffi_regs) == 176, "the generic entry's block");
struct ffi_served_arg { ffi_regs *r; ffi_cb *cb; int64_t call; };
int64_t pa_x_ffi_cb_dispatch(ffi_regs *r, ffi_cb *cb);
static int64_t ffi_result(ffi_regs *r, const ffi_cb *cb, char *block, int64_t hidden) {   /* what the interpreter has left in the block goes where C takes the result */
  char *res = block + cb->at[0]; int64_t rs = cb->size[0]; int c1 = cb->c1[0], c2 = cb->c2[0];
  r->form = 0;
  if (c1 == 4) { memcpy((void *)(intptr_t)hidden, res, (size_t)rs); r->rax = hidden; }
  else if (c1 == 3) { memcpy(r->x87, res, 16); r->form = 3; }
  else if (c1 != 0) {
    int64_t w[2] = {0, 0}; memcpy(w, res, (size_t)(rs < 16 ? rs : 16));
    int ri = 0, rr = 0; int cls[2] = {c1, c2};
    for (int e = 0; e < 2; e++) {
      if (cls[e] == 1) { if (ri++ == 0) r->rax = w[e]; else r->rdx = w[e]; }
      else if (cls[e] == 2) { if (rr++ == 0) memcpy(&r->x0, &w[e], 8); else memcpy(&r->x1, &w[e], 8); }
    }
  }
  return r->form;
}
/* (X297) the requests that the interpreter serves now, the innermost first.  A jump to fin in one leaves them all: their threads
   get the pending values, which the interpreter has written into the blocks, and go on; when it comes back later, nothing
   of theirs is touched any more (gone) */
int64_t pa_x_ffi_leave_served(int64_t unused) {
  (void)unused;
  for (struct ffi_serving_now *q = ffi_now; q; q = q->outer) if (!q->gone) { if (q->block) (void)ffi_result(q->r, q->cb, q->block, q->hidden); q->gone = 1; pa_x_cb_request_answer(q->req); }
  return 0;
}
static int64_t ffi_served_call = 0;   /* the call that is out whose thread asked for the callback being served (0: a thread nobody knows) */
static void ffi_served(void *p) {
  struct ffi_served_arg *a = (struct ffi_served_arg *)p;
  ffi_now->r = a->r; ffi_now->cb = a->cb;
  int64_t was = ffi_served_call; ffi_served_call = a->call;
  int kept = ffi_errno;   /* (X267) the program's own stays as it is (errno here is the asking thread's: the request has it) */
  (void)pa_x_ffi_cb_dispatch(a->r, a->cb);
  ffi_errno = kept;
  ffi_served_call = was;
}
int64_t pa_x_ffi_served_call(void) { return ffi_served_call; }
int64_t pa_x_ffi_cb_dispatch(ffi_regs *r, ffi_cb *cb) {
  static const char lost[] = "pa68: error F-implementation: a C function called a trampoline of the reference engine before the interpreter serves callbacks\n";
  if (!ffi_entry && atomic_load(&ffi_serving)) {   /* (X215d) a thread the program does not know, or a call's that is out: the interpreter runs it */
    struct ffi_served_arg a = { r, cb, ffi_in_started };
    atomic_fetch_add(&cb->holds, 1);   /* (the second review's F3) the record is not freed while the request waits or runs */
    req_post(&rq_interp, ffi_served, &a);
    atomic_fetch_sub(&cb->holds, 1);
    return 0;
  }
  if (!ffi_entry) {
    if (pa68_sys_exit_now) pa68_sys_exit_now(70, (const uint8_t *)lost, sizeof lost - 1);
    if (write(2, lost, sizeof lost - 1) < 0) { }
    _exit(70);
  }
  ffi_errno = errno;   /* (X267) as in C: the routine finds the function's errno, and the function what the routine's calls leave */
  char *block = alloca((size_t)cb->block);
  memset(block, 0, (size_t)cb->block);
  int ni = 0, ns = 0; const char *stk = r->stack; int64_t hidden = 0;
  if (cb->c1[0] == 4) hidden = r->ints[ni++];   /* a result in memory: its place is the first integral argument */
  for (int k = 1; k <= cb->n; k++) {
    char *at = block + cb->at[k]; int c1 = cb->c1[k], c2 = cb->c2[k]; int64_t sz = cb->size[k];
    int need_i = (c1 == 1) + (c2 == 1), need_s = (c1 == 2) + (c2 == 2);
    if ((c1 == 1 || c1 == 2) && sz <= 16 && ni + need_i <= 6 && ns + need_s <= 8) {
      int64_t w[2] = {0, 0}; int cls[2] = {c1, c2};
      for (int e = 0; e < 2; e++) {
        if (cls[e] == 1) w[e] = r->ints[ni++];
        else if (cls[e] == 2) memcpy(&w[e], &r->reals[ns++], 8);
      }
      memcpy(at, w, (size_t)(sz < 16 ? sz : 16));
    } else {   /* on the stack: memory, a long double, or what found no register; at sixteen where its alignment is that */
      if (cb->align[k] > 8) stk = (const char *)(((uintptr_t)stk + 15) & ~(uintptr_t)15);
      memcpy(at, stk, (size_t)sz);
      stk += (sz + 7) / 8 * 8;
    }
  }
  struct ffi_serving_now *me = ffi_now && ffi_now->r == (void *)r ? ffi_now : NULL;
  if (me) { me->block = block; me->hidden = hidden; }
  ffi_entry_fn entry = ffi_entry;
  struct lent *outer = lent_blocks; lent_blocks = NULL;   /* (the storage of the calls that are out stays theirs) */
  struct call_state saved = call;
  const struct place *at = ffi_at, *next = ffi_next; ffi_at = NULL;   /* (X267) the interpreter runs, not the function */
  (void)entry((int64_t)cb->id, (int64_t)(intptr_t)block);
  ffi_next = next; ffi_at = at;
  while (lent_blocks) { struct lent *b = lent_blocks; lent_blocks = b->next; free(b); }
  lent_blocks = outer; call = saved; errno = ffi_errno;
  return me && me->gone ? 0 : ffi_result(r, cb, block, hidden);
}
/* the generic entry: the stub's slot is in r10, its first word the ffi_cb */
__asm__(".text\n\t.globl pa_x_ffi_cb_entry\n\t.type pa_x_ffi_cb_entry, @function\npa_x_ffi_cb_entry:\n\t"
        ".cfi_startproc\n\tpushq %rbp\n\t.cfi_def_cfa_offset 16\n\t.cfi_offset %rbp, -16\n\tmovq %rsp, %rbp\n\t.cfi_def_cfa_register %rbp\n\t"
        "subq $176, %rsp\n\t"
        "movq %rdi, 0(%rsp)\n\tmovq %rsi, 8(%rsp)\n\tmovq %rdx, 16(%rsp)\n\tmovq %rcx, 24(%rsp)\n\tmovq %r8, 32(%rsp)\n\tmovq %r9, 40(%rsp)\n\t"
        "movsd %xmm0, 48(%rsp)\n\tmovsd %xmm1, 56(%rsp)\n\tmovsd %xmm2, 64(%rsp)\n\tmovsd %xmm3, 72(%rsp)\n\t"
        "movsd %xmm4, 80(%rsp)\n\tmovsd %xmm5, 88(%rsp)\n\tmovsd %xmm6, 96(%rsp)\n\tmovsd %xmm7, 104(%rsp)\n\t"
        "leaq 16(%rbp), %rax\n\tmovq %rax, 112(%rsp)\n\t"
        "movq %rsp, %rdi\n\tmovq (%r10), %rsi\n\tcall pa_x_ffi_cb_dispatch\n\t"
        "movq 120(%rsp), %rax\n\tmovq 128(%rsp), %rdx\n\tmovsd 136(%rsp), %xmm0\n\tmovsd 144(%rsp), %xmm1\n\t"
        "cmpq $3, 152(%rsp)\n\tjne 1f\n\tfldt 160(%rsp)\n1:\n\t"
        "leave\n\t.cfi_def_cfa %rsp, 8\n\tret\n\t.cfi_endproc\n\t.size pa_x_ffi_cb_entry, .-pa_x_ffi_cb_entry\n");
