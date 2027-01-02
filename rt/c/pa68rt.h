/* pa68rt.h - the C representation and runtime ABI of PA/68 programs emitted by the C backend (E2).
   The backend copies this text into every C file it emits (through src/backend/cheader.a68, generated
   by rt/c/gen_cheader.py), so an emitted file is self-contained apart from the system layer
   (rt/sys, Rust) and the runtime core (rt/core, PA/68 compiled by this same backend).
   Representation (doc/cabi.md): plain values are machine words, a name is a pointer plus the age of
   its environ, a routine value is code plus its frame, a multiple value is a descriptor over
   separately allocated element storage with byte strides, a structure is a C structure, a united
   value a tag and a payload. Tasks run on the worker threads of rt/c/pa68par.c (R0). */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <math.h>
#include <float.h>
#include <setjmp.h>

typedef int64_t pa_int;
typedef double pa_real;
typedef long double pa_lreal;   /* LONG REAL and LONG LONG REAL: the x87 extended format FP80 (manifest 2, decision D29) */
typedef uint8_t pa_bool;
typedef uint32_t pa_char;
typedef uint64_t pa_bits;
typedef __int128 pa_wide;            /* LONG INT and LONG LONG INT (manifest 2, decision D29) */
typedef unsigned __int128 pa_uwide;  /* LONG BITS and LONG LONG BITS */
#define PA_WIDE_MAX ((pa_wide)(((pa_uwide)1 << 127) - 1))
#define PA_WIDE_MIN ((pa_wide)((pa_uwide)1 << 127))
#define pa_wide_lit(hi, lo) ((pa_wide)(((pa_uwide)(uint64_t)(hi) << 64) | (pa_uwide)(uint64_t)(lo)))
#define pa_uwide_lit(hi, lo) ((pa_uwide)(((pa_uwide)(uint64_t)(hi) << 64) | (pa_uwide)(uint64_t)(lo)))
typedef struct { void *p; int64_t env; } pa_ref;                  /* a name; p == NULL is NIL */
typedef struct pa_frame { struct pa_frame *link; int64_t env; } pa_frame;   /* the head of every frame */
typedef void (*pa_code)(void);
typedef struct { pa_code fn; pa_frame *env; int64_t scope; } pa_proc;   /* a routine value; fn == NULL: undefined */
#define PA_ROWTYPE(N) typedef struct { char *data; int64_t off; int64_t lw[N], up[N], st[N]; } pa_row##N;
PA_ROWTYPE(1) PA_ROWTYPE(2) PA_ROWTYPE(3) PA_ROWTYPE(4) PA_ROWTYPE(5) PA_ROWTYPE(6)
/* a task (rt/c/pa68par.c, R0): a future, a DPAR unit or a chunk of DPAR FOR iterations; the first 56 bytes are the future record the
   emitted thunks read (state, scope, run, env, args, value, node) */
typedef struct pa_failure { int status; char *text; } pa_failure;   /* a failure outcome (spec 5.11.1): exit status, the diagnostic lines */
typedef struct pa_task {
  int32_t state; int32_t kind; int64_t scope; void (*run)(struct pa_task *); pa_frame *env; void *args; void *value; int64_t node;   /* kind: 0 future, 1 DPAR unit, 2 DPAR FOR chunk */
  int64_t control;              /* 56: the control value of the DPAR FOR body being run */
  int64_t index, last, at;      /* 64, 72, 80: the child indices this task covers and the one being run (0: a future) */
  struct pa_group *group;       /* 88: the join of a DPAR or DPAR FOR child, NULL for a future */
  struct pa_task *parent;       /* 96: the creating task, NULL for the user task */
  struct pa_task *below;        /* 104: the task this worker suspended to run this one (the dynamic chain), hidden from the collector (X158: rt/c/pa68par.c, below_of) */
  char *path;                   /* 112: a future's logical task path (8.8); a child's is its group's path and [index] */
  int64_t env_seed;             /* 120: the creator's environ counter: the task's environs are newer */
  pa_failure *failure;          /* 128: the recorded failure outcome, NULL unless failed */
  int32_t sleeper;              /* 136: w + 1 while worker w sleeps at this task's join or await, its negative once it has been woken, 0 otherwise */
  int32_t depth;                /* 140: (X206) the parents above it, 0 for the user task (rt/c/pa68tasks.h) */
  union { int64_t by; uintptr_t ipnext; };   /* 144: a DPAR FOR chunk: the step; (X206) a future run in place: the next run in place below it in its worker's chain, hidden from the collector */
  union { int64_t es; int64_t ipd; };        /* 152: a chunk: the element size; (X206) a run in place: the depth of the deepest awaiter of the runs in place from it down (-1 none) */
  char *results;                /* 160: a chunk: the result elements */
  int32_t tasknum, worker;      /* 168, 172: the index in the group's task table; the worker running it (-1: none) */
  uintptr_t jump;               /* 176: (X206) an ancestor further up (skew-binary jump pointers: pa68tasks.h), hidden from the collector.  (The record
                                   keeps its 240 bytes, 256 with the collector's header: a size class of its own; another word went to the class of 384) */
  int64_t doomed;               /* 184: cancelled with its group (5.11.2 step 3): it and whatever lies below it end at their next poll */
  int64_t seq;                  /* 192: when its worker queued it, by that worker's count (an idle worker takes the older of a child and a future) */
  int32_t runs, given_up;       /* 200, 204: (X160) a future: how often its body was started; the runs up to given_up are given up (their awaiter ran them in place and stopped) */
  int32_t of_run, flags;        /* 208, 212: (X160) the run of its creator it was made in (a future's runs are told apart); PA_TASK_INPLACE */
  void *frame_base; char *ds_mark;   /* 216, 224: (X158) the worker's frame chain and data stack top when it started there: what lies above is its own while it runs */
  uintptr_t owner;              /* 232: (X158) the future whose computation it is part of (the nearest one it was made below), 0 for the user task's; hidden from the collector */
} pa_task;
enum { PA_TASK_INPLACE = 1, PA_TASK_INCB = 2, PA_TASK_INCALL = 4 };   /* (X160) a future run by its awaiter in place; (X215) made inside a callback of its creator; inside a callback of its own call now */
typedef pa_task pa_fut;
typedef struct pa_group pa_group;
enum { PA_FUT_PENDING = 0, PA_FUT_RUNNING = 1, PA_FUT_VALUE = 2, PA_FUT_FAILED = 3 };

/* the system layer (rt/sys) */
extern uint8_t *pa68_sys_alloc_zeroed(size_t n);
extern int64_t pa68_sys_write(int32_t fd, const uint8_t *p, size_t n);
extern void pa68_sys_flush(int32_t fd);
extern void pa68_sys_flush_all(void);
extern int32_t pa68_sys_flush_end(int32_t *code);   /* (X121) everything written out: the descriptor of the first refused write and its error, or -1 */
extern int pa_x_user_task(void (*body)(void));       /* (X210, D117) body run on the user task's own stack where a main stack is in force (1); 0: the caller runs it */
extern int pa_x_end_output(int status);            /* (X121, D73) the end of a run: a refused write is its failure F-transput; the status it ends with */
extern int32_t pa68_out_held;            /* (X76) descriptors that hold finished lines back: written out before a call of a C function */
extern _Atomic int pa_writers;           /* (X82, X293) functions that run beside the program on helper threads, and durable callbacks that live (rt/c/pa68par.c): no row is lent meanwhile */
extern void pa68_sys_flush_done(void);
extern int32_t pa68_sys_flush_fd(int32_t fd);   /* (X145) flush: the held lines and fd's unfinished line written out; 0, or -1 and the error */
extern int64_t pa68_sys_back(int32_t fd, int64_t n);
extern int64_t pa68_sys_forward(int32_t fd, int64_t n);
extern void pa68_sys_before_read(int32_t fd);
extern int32_t pa68_sys_open(const uint8_t *path, size_t len, int32_t mode);
extern int32_t pa68_sys_close(int32_t fd);
extern int64_t pa68_sys_read(int32_t fd, uint8_t *buf, size_t n);
extern int64_t pa68_sys_get(int32_t fd, int64_t n, uint8_t *buf, size_t cap, int32_t may_wait);   /* (X151) the reader of a descriptor: the bytes of n characters or of a line */
extern int32_t pa68_sys_open_waits(const uint8_t *path, size_t len);   /* (X151) whether an open of the path may wait: a named pipe */
extern int64_t pa68_sys_size(int32_t fd);
extern int64_t pa68_sys_seek(int32_t fd, int64_t off, int32_t whence);
extern int32_t pa68_sys_errno(void);
extern int64_t pa68_sys_error_text(int32_t code, uint8_t *buf, size_t cap);
extern void pa68_sys_exit(int32_t code);
extern int32_t pa68_sys_argc(void);
extern int64_t pa68_sys_arg(int32_t i, uint8_t *buf, size_t cap);
extern int64_t pa68_sys_getenv(const uint8_t *name, size_t len, uint8_t *buf, size_t cap);
extern int64_t pa68_sys_clock_ns(void);

/* emitted by the backend after this text */
static const char *pa_pos(int64_t node);          /* "unit:line:column" of a source node */

/* ---- state shared by every translation unit of a program: defined by the program's unit (PA_PROGRAM),
        declared for the runtime core ---- */
#ifdef PA_PROGRAM
#define PA_STATE(decl, init) decl init;
#define PA_TLS(decl, init) __attribute__((tls_model("local-exec"))) __thread decl init;
#else
#define PA_STATE(decl, init) extern decl;
#define PA_TLS(decl, init) extern __attribute__((tls_model("local-exec"))) __thread decl;
#endif
/* PA_TLS: the state of one worker thread (R0); a native program addresses it as %fs:name@tpoff, every unit is linked into the program */
PA_TLS(int64_t pa_env_counter, = 0)               /* environ ages: larger is newer, 0 is primal; per worker, seeded from the creator at a task's start */
PA_TLS(char *pa_ds_base, ) PA_TLS(char *pa_ds_top, ) PA_TLS(char *pa_ds_limit, )   /* the worker's data stack: storage of LOC generators */
PA_STATE(jmp_buf pa_stop_jb, )
/* (X210, the review's F1) every jump of the runtime and of the programs' texts may leave one stack for another (a
   constituent's, the user task's own, a worker's), which lie anywhere: the fortified sources' longjmp is glibc's checked
   __longjmp_chk, which refuses a jump to a lower stack unless on the signal stack and ends the program (status 134).
   pa_longjmp is the unchecked jump, the symbol longjmp itself */
extern void pa_longjmp(jmp_buf env, int val) __asm__("longjmp") __attribute__((noreturn));
PA_STATE(int pa_status, = 0)
PA_STATE(const char *(*pa_pos_hook)(int64_t), = NULL)   /* the program's pa_pos, for the failures the runtime library (E3) raises */
PA_TLS(void *pa_gc_frame_top, = NULL)              /* the collector's dynamic chain of the worker's native frames (D35) */
PA_STATE(int64_t pa_column, = 0)                  /* of standard output, for formatless transput */
PA_TLS(char pa_task_path[4096], = "main")           /* the logical path of the task the worker runs (spec 8.8) */
PA_TLS(int pa_task_path_len, = 4)
PA_TLS(int pa_task_index_base, = 0)               /* > 0 while the worker runs the iterations of a DPAR FOR chunk: where the index belongs in the path */
PA_TLS(int64_t pa_task_index, = 0)                /* the index of the iteration under way; written into the path by pa_task_path_sync */
PA_TLS(int64_t pa_transput_origin, = 0)          /* (X241c) the node of the transput call the fiber is inside (Foundation 3.8), 0 for none; saved with a fiber's context */
PA_STATE(int32_t pa_posix_errno, = 0)
PA_STATE(pa_int pa_file_stdin, = 0) PA_STATE(pa_int pa_file_stdout, = 1) PA_STATE(pa_int pa_file_stderr, = 2)   /* REF FILE values point at these */
PA_STATE(int32_t *pa_open_fds, = NULL) PA_STATE(int pa_nopen_fds, = 0) PA_STATE(int pa_open_fds_cap, = 0)   /* descriptors opened by the program: a close of any other is EBADF */
#define PA_CURENV (fp->d ? fp->envs[fp->d] : fp->hdr.env)

/* ---- memory ---- */
/* the collector (rt/sys/src/gc.rs, D34): blocks carry a layout for the marking: raw bytes, conservative words,
   or count values of a mode descriptor (rt/c/pa68desc.h); pa_heap stays the untyped form the C backend emits */
extern void *pa68_gc_alloc(size_t size, uintptr_t layout, size_t count); extern void pa68_gc_init(void);
extern void pa68_gc_root_range(const void *p, size_t n);
extern void pa68_gc_begin(void); extern void pa68_gc_mark_words(const void *p, size_t n);
extern void pa68_gc_mark_value(const void *p, const void *desc); extern void pa68_gc_end(void);
extern void pa68_gc_mark_stack(const void *p, size_t n);   /* pa68_gc_mark_words for a data stack: the words are counted for the report */
extern int32_t pa68_gc_plain(const void *desc);            /* whether no value of the descriptor's mode holds a pointer the collector follows */
extern int32_t pa68_gc_in_use(const void *p); extern void pa68_gc_stats(int64_t *out); extern void pa68_gc_report(void);
extern volatile uint8_t pa_gc_pending;
extern size_t pa68_gc_capacity(const void *p);   /* the usable bytes of the block starting at p, 0 for any other address */   /* a collection is due, or a cancellation is outstanding (R0.4): polls call pa_x_collect */
static inline void *pa_heap(size_t n) { return pa68_gc_alloc(n, 2, 0); }
static inline void *pa_heap_raw(size_t n) { return pa68_gc_alloc(n, 1, 0); }
static inline void *pa_heap_d(const void *desc, size_t count, size_t elem_size) {
  size_t n; if (__builtin_mul_overflow(count, elem_size, &n)) n = ~(size_t)0;   /* (a product that wraps is a size the collector refuses, never a small block: X86) */
  return pa68_gc_alloc(n, (uintptr_t)desc, count);
}
/* The data stack has two ends (X81).  The near end grows upward from pa_ds_base: pa_ds_top is its top, the marks of the
   ranges are tops, and a collection reads it word by word.  The far end grows downward from pa_ds_limit and holds the
   elements of rows that hold no pointer (pa_ds_alloc_plain): no collection reads it.  It has no marks and nobody
   releases it.  A far block begins with two words: its owner, the place at the near end that names it (the row's
   descriptor), and the far block before it (0: none).  It lives as long as its owner's place is taken.  Whoever
   takes from either end first gives up the far blocks whose owners lie at or above the near top (pa_ds_settle):
   the near end was released below them, and it cannot have grown past them again without taking, which would have
   given them up.  The far blocks are a list, newest first, and their owners rise (a descriptor is taken before
   its elements, the fields of a structure and the elements of a row of rows in their order), so the newest
   decides.  The word below pa_ds_limit names the newest far block, 0 while there is none: a region starts as
   zero pages. */
static inline char *pa_ds_settle(void) {   /* the far end's top, after the far blocks whose owners are released are given up */
  char **newest = (char **)(pa_ds_limit - 8); char *b = *newest;
  if (b && ((char **)b)[0] >= pa_ds_top) { do b = ((char **)b)[1]; while (b && ((char **)b)[0] >= pa_ds_top); *newest = b; }
  return b ? b : pa_ds_limit - 16;
}
extern void pa_ds_on_device(void) __attribute__((weak));   /* (V7b) rt/c/pa68par.c: on a thread that runs a DPAR FOR body as a device would, its runner's flag (it does not come back there) */
static inline void pa_ds_exhausted(void) {
  if (pa_ds_on_device) pa_ds_on_device();
  static const char m[] = "pa68: error F-resource-exhaustion: the data stack is exhausted\n"; pa68_sys_write(2, (const uint8_t *)m, sizeof m - 1); pa68_sys_exit(71);
}
static inline void *pa_ds_alloc(size_t n) {
  size_t r = (n + 15) & ~(size_t)15;   /* (r < n: a size at the end of the integers, whose rounding wrapped to a small one: X86) */
  if (r < n || r > (size_t)(pa_ds_settle() - pa_ds_top)) pa_ds_exhausted();
  void *p = pa_ds_top; pa_ds_top += r; memset(p, 0, r); return p;
}
/* n bytes of zeros for values that hold no pointer, named by owner: at the far end where the owner is a place taken
   at the near end of this data stack, at the near end otherwise (there is nothing then to tell how long they live) */
static inline void *pa_ds_alloc_plain(size_t n, const void *owner) {
  if ((const char *)owner < pa_ds_base || (const char *)owner >= pa_ds_top) return pa_ds_alloc(n);
  size_t r = (n + 15) & ~(size_t)15;
  char *far = pa_ds_settle(); size_t room = (size_t)(far - pa_ds_top);
  if (r < n || room < 16 || r > room - 16) pa_ds_exhausted();
  char **b = (char **)(far - r - 16); char **newest = (char **)(pa_ds_limit - 8);
  b[0] = (char *)owner; b[1] = *newest; *newest = (char *)b;
  memset(b + 2, 0, r); return b + 2;
}
static inline int64_t pa_elems(int64_t lw, int64_t up) { return up >= lw ? up - lw + 1 : 0; }
/* ---- rows that cannot be had (X86) ----
   Two rules.  Whoever makes a row from bounds or from a count that the program gave asks one of the routines below
   before it takes storage; a row that cannot be had is a failure at the maker's node, in every engine by the same
   rules (the reference engine: row_room and trim_up in src/engine/interp.a68).

   The bounds.  The bounds of a row are any two integers, and a dimension whose upper bound is less than its lower
   one has no elements, however far apart they lie ([max int : - max int] T is a row without elements: RR
   2.1.3.4.b, c).  A dimension with u >= l has u - l + 1 elements, and that number is an integer: u - l is max
   int - 1 at most, whatever the other dimensions are (the length of a dimension is formed by itself: pa_elems,
   the strides, a trim of it).  A maker that works a bound out yields it exactly: the bounds of a trim are d and
   d + (u - l) (RR 5.3.2.2.a), of a trim without elements too, and the difference may be beyond the integers while
   the bound is not (max int + (- max int - max int) = - max int).  A generator with a dimension of more elements,
   and a trim whose upper bound is no integer, are the failure `implementation`, "a bound, or the number of
   elements of a dimension, beyond the integers" (pa_row_dim, pa_row_elems_exact; pa_trim_one, pa_trim_up: a trim
   of [1 : 4] from max int to min int was a row [1 : 2] lying sixteen bytes before it, by sums that wrapped).
   So the difference of the bounds of a row need not be an integer: nothing forms a number of elements as
   u - l + 1 without comparing first (pa_elems).

   The storage.  The elements of a row lie side by side: as many as the product of the lengths of its dimensions
   (none where a dimension is empty), each of the size of its mode.  PA_ROW_MAX is the user address space of the
   target in bytes (x86-64 Linux: 2^47): no row has elements of that many bytes or more.  Such a row is the failure
   `resource exhaustion`, "a row beyond the address space".  So no row is made whose storage is smaller than its
   bounds say: the products used to wrap ([1 : 2^61] INT took 16 bytes and every subscript passed).

   The dimensions are asked first, each that has elements, then the storage.  What is made from rows that exist (copies,
   fields, displays) cannot wrap: they are in the address space and their dimensions obey the rule.  The allocators
   refuse what wraps in them too (pa_heap_d, pa_ds_alloc, pa68_gc_alloc): a net below the rules, not the rules. */
#if UINTPTR_MAX > 0xffffffffu
#define PA_ROW_MAX ((uint64_t)1 << 47)
#else
#define PA_ROW_MAX ((uint64_t)1 << 31)   /* (W1) a 32-bit address space (WebAssembly): half of it, so that a size and its header stay below 2^32 */
#endif
#define PA_ROW_SHORT ((uint64_t)1 << 23)   /* (the ordinary row has fewer elements, of fewer bytes each: pa_row_dim, pa_row_ordinary) */
#define PA_DIM_SHORT ((uint64_t)1 << 15)   /* (... and fewer in each dimension: pa_row_dim) */
static void pa_fail(const char *cls, int64_t node, const char *msg);
static void pa_row_refused(int64_t node) { pa_fail("resource exhaustion", node, "a row beyond the address space"); }
static void pa_bounds_refused(int64_t node) { pa_fail("implementation", node, "a bound, or the number of elements of a dimension, beyond the integers"); }
/* n elements of es bytes: n, refused where they cannot be had */
static inline int64_t pa_row_count(int64_t n, size_t es, int64_t node) {
  uint64_t bytes;
  if (n > 0 && (__builtin_mul_overflow((uint64_t)n, (uint64_t)es, &bytes) || bytes >= PA_ROW_MAX)) pa_row_refused(node);
  return n;
}
/* the number of elements of a row with these bounds whose elements have es bytes: any row */
static __attribute__((noinline)) int64_t pa_row_elems_exact(int dims, const int64_t *lw, const int64_t *up, size_t es, int64_t node) {
  for (int d = 0; d < dims; d++) {   /* the number of elements of every dimension that has any, also where another has none */
    int64_t more; if (up[d] >= lw[d] && (__builtin_sub_overflow(up[d], lw[d], &more) || more == INT64_MAX)) pa_bounds_refused(node);
  }
  uint64_t n = 1; int flat = 0, far = 0;
  for (int d = 0; d < dims; d++) {
    if (up[d] < lw[d]) { flat = 1; continue; }
    if (far || __builtin_mul_overflow(n, (uint64_t)(up[d] - lw[d]) + 1, &n) || n >= PA_ROW_MAX) far = 1;
  }
  if (flat) return 0;
  if (far) pa_row_refused(node);
  return pa_row_count((int64_t)n, es, node);
}
/* the ordinary row, which the question is to cost next to nothing: fewer than 2^15 elements in each dimension,
   fewer than 2^23 elements in all, of fewer than 2^23 bytes each: less than 2^46 bytes.  Its makers ask it a
   dimension at a time, on the bounds they have in hand (the text the C backend writes; pa_n_init_at in
   rt/c/pa68native.c):
     uint64_t n = 1; int ordinary = 1;
     ordinary &= pa_row_dim(&n, lw, up);                     for every dimension
     elements = ordinary && pa_row_ordinary(es) ? n : pa_row_elems_exact(...);
   pa_row_dim: the length of a dimension into the product n; 0 where the dimension is not seen to be an ordinary
   one (2^15 elements or more) or the product with it is no ordinary number (2^23 or more).  So the product cannot
   wrap unseen, in any number of dimensions: while every answer was 1 it is below 2^23, and a dimension of fewer
   than 2^15 elements takes it below 2^38; an answer of 0 stays with the maker, whatever the product does behind
   it.  (The short cut was for four dimensions at most at first, whose product cannot wrap either: a local row
   of five dimensions went the exact way and cost 7 ns more.)  A dimension without elements is ordinary whatever
   its bounds: compared first, no difference formed.  pa_row_ordinary: the size of an element, which is all that
   is left to ask where every dimension answered 1.  The exact way decides for every row that is not seen to be
   ordinary: it is the rule, this is its short cut */
static inline int pa_row_dim(uint64_t *n, int64_t lw, int64_t up) {
  if (up < lw) { *n = 0; return 1; }
  uint64_t more = (uint64_t)up - (uint64_t)lw;
  *n *= more + 1; return (more < PA_DIM_SHORT - 1) & (*n < PA_ROW_SHORT);
}
static inline int pa_row_ordinary(size_t es) { return (uint64_t)es < PA_ROW_SHORT; }
/* the bounds of a trim are d and d + (u - l) (RR 5.3.2.2.a): the upper one is worked out exactly and refused where
   it is no integer.  A trim with elements lies inside its row (pa_check_trim), whose dimensions obey the rule: its
   difference is max int - 1 at most, and only the sum with a revised lower bound can be beyond the integers.  A
   trim without elements may be asked for with any two integers: their difference may be beyond the integers
   while the bound is not (pa_trim_far: in integers of 128 bits; the trim from max int to - max int at max int
   has the bounds max int and - max int).  (With the bounds check off a trim outside its row is the program's
   affair, as its elements are.) */
static __attribute__((noinline)) int64_t pa_trim_far(int64_t at, int64_t lo, int64_t hi, int64_t node) {
  __int128 up = (__int128)at + ((__int128)hi - (__int128)lo);
  if (up < (__int128)INT64_MIN || up > (__int128)INT64_MAX) pa_bounds_refused(node);
  return (int64_t)up;
}
/* the upper bound of a trim from lo to hi with the revised lower bound at: at + (hi - lo); the exact way wherever a
   step leaves the integers.  (The comparison is the one the bounds check has made: a trim with elements costs a
   subtraction and an addition with one test, as it did.) */
static inline int64_t pa_trim_up(int64_t at, int64_t lo, int64_t hi, int64_t node) {
  int64_t more, up;
  if (lo <= hi) { if (!__builtin_add_overflow(at, hi - lo, &up)) return up; }
  else if (!__builtin_sub_overflow(hi, lo, &more) && !__builtin_add_overflow(at, more, &up)) return up;
  return pa_trim_far(at, lo, hi, node);
}
/* the upper bound of a trim from lo to hi whose lower bound is 1 (no revised lower bound is given): 1 + (hi - lo), the
   number of its elements where it has any */
static inline int64_t pa_trim_one(int64_t lo, int64_t hi, int64_t node) { return lo <= hi ? hi - lo + 1 : pa_trim_up(1, lo, hi, node); }
/* the iterations of a DPAR FOR (by is not 0) whose values are a row of elements of es bytes: exact, whatever the
   control values (the difference of two integers need not be one: FROM -2^62 TO 2^62 ran no body) */
static inline int64_t pa_loop_count(int64_t from, int64_t by, int64_t to, size_t es, int64_t node) {
  if (by > 0 ? to < from : to > from) return 0;
  uint64_t steps = by > 0 ? ((uint64_t)to - (uint64_t)from) / (uint64_t)by : ((uint64_t)from - (uint64_t)to) / (0 - (uint64_t)by);
  if (steps >= PA_ROW_MAX) pa_row_refused(node);
  return pa_row_count((int64_t)steps + 1, es, node);
}
/* the byte offset of the k-th element (row-major, from 0) of a row with these bounds and strides */
static inline int64_t pa_row_offset(int64_t k, int dims, const int64_t *lw, const int64_t *up, const int64_t *st) {
  int64_t off = 0;
  for (int d = dims - 1; d >= 0; d--) { int64_t ext = pa_elems(lw[d], up[d]); if (ext <= 0) return off; int64_t i = k % ext; k /= ext; off += i * st[d]; }
  return off;
}
/* a copy of n bytes between ranges that do not overlap: a long one runs on several workers (pa_x_long_copy in rt/c/pa68par.c, X13) */
extern void pa_x_long_copy(void *dst, const void *src, size_t n);
static inline void pa_mem_copy(void *dst, const void *src, size_t n) { if (n < 65536) memcpy(dst, src, n); else pa_x_long_copy(dst, src, n); }
/* the elements of a row lie in row-major order without gaps: its strides are those of fresh storage */
static inline int pa_contiguous(int dims, const int64_t *lw, const int64_t *up, const int64_t *st, size_t es) {
  int c = st[dims - 1] == (int64_t)es;
  for (int d = dims - 2; d >= 0 && c; d--) c = st[d] == st[d + 1] * pa_elems(lw[d + 1], up[d + 1]);
  return c;
}
/* copies the elements of a row in row-major order into contiguous storage */
static void pa_linearize(char *dst, const char *src, int64_t off, int dims, const int64_t *lw, const int64_t *up, const int64_t *st, size_t es) {
  int64_t n = 1; for (int d = 0; d < dims; d++) n *= pa_elems(lw[d], up[d]);
  if (n <= 0) return;
  if (pa_contiguous(dims, lw, up, st, es)) { pa_mem_copy(dst, src + off, (size_t)n * es); return; }
  for (int64_t k = 0; k < n; k++) memcpy(dst + (size_t)k * es, src + off + pa_row_offset(k, dims, lw, up, st), es);
}
/* the assignation (RR 5.2.1.2.b) of a row of n elements that are copied as bytes to the storage of a name, where both lie
   without gaps and hold as many elements: the elements are moved at once (as if through a copy in between: the ranges may
   overlap); 0 where the rows have to be taken element by element */
static inline int pa_assign_flat(char *dst, const int64_t *dlw, const int64_t *dup, const int64_t *dst_st, const char *src, const int64_t *lw, const int64_t *up, const int64_t *st, int dims, size_t es, int64_t n) {
  int64_t dn = 1; for (int d = 0; d < dims; d++) dn *= pa_elems(dlw[d], dup[d]);
  if (dn != n || n <= 0 || !pa_contiguous(dims, dlw, dup, dst_st, es) || !pa_contiguous(dims, lw, up, st, es)) return 0;
  size_t bytes = (size_t)n * es;
  if (dst + bytes <= src || src + bytes <= dst) pa_mem_copy(dst, src, bytes); else memmove(dst, src, bytes);
  return 1;
}
/* a fresh one-dimensional row [1 : n] of elements of es bytes */
static pa_row1 pa_new_row1(int64_t n, size_t es) {
  pa_row_count(n, es, 0);   /* (whoever takes n from the program has asked with its node: X86) */
  pa_row1 r; r.data = (char *)(es < 8 ? pa_heap_raw : pa_heap)((size_t)(n > 0 ? n : 0) * es + 1); r.off = 0; r.lw[0] = 1; r.up[0] = n; r.st[0] = (int64_t)es; return r;
}
/* a fresh row [1 : n] whose storage the collector scans by the element's descriptor */
static inline pa_row1 pa_new_row_d(int64_t n, const void *desc, size_t es) {
  pa_row_count(n, es, 0);
  pa_row1 r; r.data = (char *)pa_heap_d(desc, (size_t)(n > 0 ? n : 0), es); r.off = 0; r.lw[0] = 1; r.up[0] = n; r.st[0] = (int64_t)es; return r;
}

/* ---- text ---- */
static void pa_utf8_put(uint8_t *out, size_t *n, pa_char c) {
  if (c < 0x80) out[(*n)++] = (uint8_t)c;
  else if (c < 0x800) { out[(*n)++] = 0xC0 | (c >> 6); out[(*n)++] = 0x80 | (c & 0x3F); }
  else if (c < 0x10000) { out[(*n)++] = 0xE0 | (c >> 12); out[(*n)++] = 0x80 | ((c >> 6) & 0x3F); out[(*n)++] = 0x80 | (c & 0x3F); }
  else { out[(*n)++] = 0xF0 | (c >> 18); out[(*n)++] = 0x80 | ((c >> 12) & 0x3F); out[(*n)++] = 0x80 | ((c >> 6) & 0x3F); out[(*n)++] = 0x80 | (c & 0x3F); }
}
/* writes a character row to a descriptor; yields the number of bytes */
/* standard output is buffered by the system layer, standard error is not: a write to the latter flushes the former first,
   so that a program's (or the interactive engine's) output and diagnostics keep their order on a shared terminal or pipe */
static void pa_before_stderr(int32_t fd) { if (fd == 2) pa68_sys_flush(1); }
static int64_t pa_write_string(int32_t fd, pa_row1 s) {
  pa_before_stderr(fd);
  int64_t n = pa_elems(s.lw[0], s.up[0]); uint8_t buf[4096]; size_t k = 0; int64_t total = 0;
  for (int64_t i = 0; i < n; i++) {
    pa_char c = *(pa_char *)(s.data + s.off + i * s.st[0]);
    pa_utf8_put(buf, &k, c);
    if (k > sizeof buf - 8) { if (pa68_sys_write(fd, buf, k) < 0) return -1; total += (int64_t)k; k = 0; }
  }
  if (k > 0) { if (pa68_sys_write(fd, buf, k) < 0) return -1; total += (int64_t)k; }
  return total;
}
static void pa_write_cstr(int32_t fd, const char *s) { pa_before_stderr(fd); pa68_sys_write(fd, (const uint8_t *)s, strlen(s)); }
/* a character row over fresh heap storage */
static pa_row1 pa_new_string(int64_t n) { return pa_new_row1(n, sizeof(pa_char)); }
static pa_row1 pa_char_string(pa_char c) { pa_row1 r = pa_new_string(1); *(pa_char *)r.data = c; return r; }
/* a text n times (RR 10.2.3.10.l): the runtime core makes it (rt/core/rtcore.a68), in a local row whose length is a
   product it does not test; a text of len characters n times that cannot be had is refused here, at the node of
   the formula, before the core is asked (X86).  pa_string_times is the C backend's spelling; the native backend
   asks pa_n_times_room (rt/c/pa68native.c) and calls the core itself */
static inline void pa_times_room(int64_t len, int64_t n, int64_t node) {
  uint64_t chars;
  if (len > 0 && n > 0 && (__builtin_mul_overflow((uint64_t)len, (uint64_t)n, &chars) || chars >= PA_ROW_MAX / sizeof(pa_char))) pa_row_refused(node);
}
extern pa_row1 pa68rt_stringtimes(pa_row1 a, pa_int n);
static pa_row1 pa_string_times(pa_row1 s, pa_int n, int64_t node) { pa_times_room(pa_elems(s.lw[0], s.up[0]), n, node); return pa68rt_stringtimes(s, n); }
/* a number laid out in a width (whole, fixed, float; RR 10.3.2.1: the absolute value of the width is the length of the
   text, whatever the number): a width whose text cannot be had is refused at the node of the call, before the runtime
   core is asked.  The least integer is such a width: it has no absolute value among the integers, and the core,
   whose ABS wraps (D27), gave no text at all for it */
static inline void pa_width_room(int64_t width, int64_t node) {
  int64_t most = (int64_t)(PA_ROW_MAX / sizeof(pa_char));
  if (width >= most || width <= -most) pa_row_refused(node);
}
/* a character row decoded from UTF-8 bytes */
/* (X151) The character of UTF-8 that begins the n bytes at b (n > 0), into *cp; yields its bytes.  A well-formed sequence
   of the Unicode Standard is its character; an ill-formed one is taken as its maximal subpart (a first byte with the
   continuation bytes that may follow it, as far as they do; a byte that begins no sequence alone), which is one
   character, U+FFFD, the replacement character: the Standard's substitution of maximal subparts, which
   rt/lib/encodings.a68 follows and tests/tools/utf8-check.py holds against Python's decoder.  So an ill-formed sequence
   never takes the well-formed bytes behind it, and no character is made of nothing.  The system layer counts the
   characters of what it reads the same way (rt/sys/src/lib.rs unit_at).  (Until X151 a byte that began no sequence
   took the three bytes behind it, and a continuation byte alone left a null character behind.) */
static int pa_utf8_unit(const uint8_t *b, int64_t n, pa_char *cp) {
  uint8_t c = b[0], lo = 0x80, hi = 0xBF; int len; pa_char v;
  if (c < 0x80) { *cp = c; return 1; }
  if (c >= 0xC2 && c <= 0xDF) { len = 2; v = c & 0x1F; }
  else if (c >= 0xE0 && c <= 0xEF) { len = 3; v = c & 0x0F; if (c == 0xE0) lo = 0xA0; else if (c == 0xED) hi = 0x9F; }
  else if (c >= 0xF0 && c <= 0xF4) { len = 4; v = c & 0x07; if (c == 0xF0) lo = 0x90; else if (c == 0xF4) hi = 0x8F; }
  else { *cp = 0xFFFD; return 1; }
  for (int j = 1; j < len; j++) {
    if (j >= n || b[j] < lo || b[j] > hi) { *cp = 0xFFFD; return j; }
    v = (v << 6) | (b[j] & 0x3F); lo = 0x80; hi = 0xBF;
  }
  *cp = v; return len;
}
/* the number of characters of n bytes of UTF-8 (X115: also the compiled session's own lines, rt/c/pa68jit.c) */
static int64_t pa_utf8_count(const uint8_t *b, int64_t n) {
  int64_t k = 0; pa_char c;
  for (int64_t i = 0; i < n; k++) i += b[i] < 0x80 ? 1 : pa_utf8_unit(b + i, n - i, &c);   /* (ASCII by the byte) */
  return k;
}
/* the characters of n bytes of UTF-8 into d, which has a place for each of them (pa_utf8_count) */
static void pa_utf8_decode(const uint8_t *b, int64_t n, pa_char *d) {
  int64_t k = 0;
  for (int64_t i = 0; i < n;) { if (b[i] < 0x80) d[k++] = b[i++]; else i += pa_utf8_unit(b + i, n - i, &d[k++]); }
}
static pa_row1 pa_string_from_bytes(const uint8_t *b, int64_t n) {
  pa_row1 r = pa_new_string(pa_utf8_count(b, n)); pa_utf8_decode(b, n, (pa_char *)r.data);
  return r;
}
static pa_row1 pa_string_from_cstr(const char *s) { return pa_string_from_bytes((const uint8_t *)s, (int64_t)strlen(s)); }
/* the UTF-8 bytes of a character row (heap, NUL terminated); length through n */
static uint8_t *pa_bytes_of_string(pa_row1 s, size_t *n) {
  int64_t len = pa_elems(s.lw[0], s.up[0]); uint8_t *b = (uint8_t *)pa_heap_raw((size_t)len * 4 + 1); size_t k = 0;
  for (int64_t i = 0; i < len; i++) pa_utf8_put(b, &k, *(pa_char *)(s.data + s.off + i * s.st[0]));
  b[k] = 0; *n = k; return b;
}
static void pa_append_cstr(char *buf, size_t cap, const char *s) { size_t l = strlen(buf); size_t k = strlen(s); if (l + k < cap) memcpy(buf + l, s, k + 1); }
static void pa_append_int(char *buf, size_t cap, int64_t v) {
  char d[24]; int n = 0; uint64_t u = v < 0 ? (uint64_t)(-(v + 1)) + 1 : (uint64_t)v;
  do { d[n++] = (char)('0' + u % 10); u /= 10; } while (u);
  if (v < 0) d[n++] = '-';
  size_t l = strlen(buf); if (l + (size_t)n < cap) { for (int i = n - 1; i >= 0; i--) buf[l++] = d[i]; buf[l] = 0; }
}

/* ---- the parallel runtime (rt/c/pa68par.c, WP R0, plan/r0_design.md): worker threads (PA68_WORKERS), the task queue, the
        joins of DPAR and DPAR FOR with failure selection by index (spec 5.11.2), futures, the logical task paths (8.8) ---- */
extern void pa_x_raise_text(int status, const char *text);   /* a failure outcome: recorded in the running task and unwound, or reported and the program ended */
extern pa_group *pa_x_group_begin(const char *kind, int64_t node, int64_t n);   /* the join of n children of a DPAR */
extern void pa_x_spawn(pa_group *g, void (*run)(pa_task *), pa_frame *env, void *args, int64_t index, void *result, int64_t node);   /* child index of g at node: run (task) stores its value at result */
extern void pa_x_group_join(pa_group *g);                    /* all children done, or the outcome fixed by the least failing index: then its failure */
typedef struct { void (*run)(pa_task *); pa_frame *env; void *args; int64_t from, by, count; char *results; int64_t es, node; } pa_dpar_for_args;
extern void pa_x_dpar_for(const pa_dpar_for_args *a);        /* the count bodies with controls from, from + by, ...; element k at results + (k - 1) * es */
extern pa_fut *pa_x_async(void (*run)(pa_fut *), pa_frame *env, void *args, int64_t scope, int64_t node);   /* a pending future, offered to idle workers */
extern void pa_x_await(pa_fut *f, int64_t node);              /* runs a pending future here, waits for a running one, propagates a failure (5.11.3) */
extern int pa_x_stop_world(void);                             /* a collection is due: 1 to the one worker that collects once the others are parked or stopped, else 0 (R0.3) */
extern void pa_x_resume_world(void);                          /* the collection is over: the stopped workers continue */
extern void pa_x_pool_collect(void (*scan)(const char *from, const char *to));   /* (X158) the collector's roots in the pool: every worker's frames (scan: from a frame down to another, not included),
                                                                  data stack and task records, the queues; the futures nothing can reach are dropped or stopped */
extern void pa_x_pool_collects(void);                          /* (X158) the program collects (native code, the session, the pool's test): the pool may ask for collections */
extern void pa_x_cancel_poll_own(void);                       /* (X299) the same in the standard environment's own texts: no callback is taken up */
extern void pa_x_cancel_poll(void);                           /* a cancelled child (its group's outcome fixed before its index) stops here (R0.4) */
extern void pa_x_pool_init(void);                             /* reads PA68_WORKERS; the main thread is worker 0 */

/* ---- failures (observability O-3.1, exit status O-3.4) ---- */
static int pa_status_of_class(const char *cls) {
  if (!strcmp(cls, "deadlock")) return 72;
  if (!strcmp(cls, "resource exhaustion")) return 71;
  if (!strcmp(cls, "implementation")) return 70;
  return 1;
}
static void pa_fail(const char *cls, int64_t node, const char *msg);
static uint8_t *pa_bytes_of_string(pa_row1 s, size_t *n);
extern void pa_x_kept_ended(int64_t node, const char *what);
static void pa_fail_string(const char *cls, int64_t node, pa_row1 msg) {   /* a failure the prelude raises */
  size_t n; uint8_t *b = pa_bytes_of_string(msg, &n);
  if (!strcmp(cls, "scope")) pa_x_kept_ended(node, (const char *)b);   /* (X269a) the hole `scope error`: a routine that a file keeps */
  pa_fail(cls, node, (const char *)b);
}
/* (X241c, Foundation 3.8) the origin of the transput: the lowering brackets every call of the transput with here and back */
static inline pa_int pa_h_origin_here(int64_t node) { pa_int o = pa_transput_origin; pa_transput_origin = node; return o; }
static inline pa_int pa_h_origin_now(void) { return pa_transput_origin; }
static inline void pa_h_origin_back(pa_int o) { pa_transput_origin = (int64_t)o; }
static inline int64_t pa_origin_or(int64_t node) { return pa_transput_origin ? pa_transput_origin : node; }   /* event not mended */
/* (X203b) a task path is written whole up to PA_PATH_CUT characters and a longer one as its first PA_PATH_CUT characters
   and "..." on every engine (the reference interpreter's task_path in src/engine/interp.a68 cuts the same way); the
   worker's path is kept as far as one character beyond the cut, so that it knows a longer one */
#define PA_PATH_CUT 2000
static inline void pa_path_add(const char *s) {   /* s behind the worker's path, as far as one character beyond the cut */
  size_t have = (size_t)pa_task_path_len, k = strlen(s);
  if (have > PA_PATH_CUT) return;
  if (k > PA_PATH_CUT + 1 - have) k = PA_PATH_CUT + 1 - have;
  memcpy(pa_task_path + have, s, k); pa_task_path[have + k] = 0; pa_task_path_len = (int)(have + k);
}
static void pa_append_path(char *buf, size_t cap, const char *path) {   /* a path as it is written, behind the text in buf */
  size_t l = strlen(buf), k = strlen(path); int cut = k > PA_PATH_CUT;
  if (cut) k = PA_PATH_CUT;
  if (l + k + 3 < cap) { memcpy(buf + l, path, k); l += k; if (cut) { memcpy(buf + l, "...", 3); l += 3; } buf[l] = 0; }
}
/* the path's text is completed when it is read: a chunk of a DPAR FOR does not format an index at every iteration */
static inline void pa_task_path_sync(void) {
  if (pa_task_index_base > 0) {
    char d[32]; d[0] = 0; pa_append_int(d, sizeof d, pa_task_index); pa_append_cstr(d, sizeof d, "]");
    pa_task_path_len = pa_task_index_base; pa_task_path[pa_task_index_base] = 0; pa_path_add(d);
  }
}
static void pa_fail(const char *cls, int64_t node, const char *msg) {
  char line[4096]; line[0] = 0;
  pa_task_path_sync();
  pa_append_cstr(line, sizeof line, pa_pos(node)); pa_append_cstr(line, sizeof line, ": error F-");
  size_t l = strlen(line); for (const char *c = cls; *c && l < sizeof line - 2; c++) line[l++] = *c == ' ' ? '-' : *c; line[l] = 0;
  pa_append_cstr(line, sizeof line, ": "); pa_append_cstr(line, sizeof line, msg);
  pa_append_cstr(line, sizeof line, " in task "); pa_append_path(line, sizeof line, pa_task_path); pa_append_cstr(line, sizeof line, "\n");
  pa_x_raise_text(pa_status_of_class(cls), line);   /* records the outcome in the current task, or ends the program (rt/c/pa68par.c) */
}
static inline void pa_check_nil(pa_ref r, int64_t node, const char *what) { if (r.p == NULL) pa_fail("nil dereference", node, what); }
/* REPR: a character is a Unicode scalar value (manifest 3.1); no other integer has one (RR 10.2.1.o) */
static inline pa_char pa_repr(pa_int a, int64_t node) {
  if ((uint64_t)a > 1114111u || (a >= 55296 && a <= 57343)) pa_fail("undefined value", node, "REPR of an integer that is no character");
  return (pa_char)a;
}
/* ---- the check set of the unit (observability O-4.1): the emitting backend defines these before the text ---- */
#ifndef PA_CHECK_BOUNDS
#define PA_CHECK_BOUNDS 1
#endif
#ifndef PA_CHECK_REAL
#define PA_CHECK_REAL 1   /* real exceptions trap (manifest 9, D37); 0 propagates infinities and NaNs */
#endif
#ifndef PA_CHECK_OVERFLOW
#define PA_CHECK_OVERFLOW 0
#endif
/* a failure of the class bounds that the prelude raises, under the bounds check of the text that calls it */
static void pa_bounds_error(int64_t node, pa_row1 msg) { if (PA_CHECK_BOUNDS) pa_fail_string("bounds", node, msg); }
static inline void pa_check_index(int64_t i, int64_t lw, int64_t up, int64_t node) { if ((i < lw || i > up) && PA_CHECK_BOUNDS) pa_fail("bounds", node, "index outside the bounds of the row"); }
static inline void pa_check_trim(int64_t lo, int64_t hi, int64_t lw, int64_t up, int64_t node) { if ((lo <= hi && (lo < lw || hi > up)) && PA_CHECK_BOUNDS) pa_fail("bounds", node, "index outside the bounds of the row"); }
/* (X212) LWB, UPB, ELEMS of a dimension d that a row of n dimensions does not have: the message of every engine */
static void pa_fail_dimension(int64_t node, pa_int d, pa_int n) {
  char m[96]; m[0] = 0;
  pa_append_cstr(m, sizeof m, "dimension "); pa_append_int(m, sizeof m, d); pa_append_cstr(m, sizeof m, " of a row of "); pa_append_int(m, sizeof m, n);
  pa_fail("bounds", node, m);
}
/* RR 3.3.2.b Case C: the rows of a row display of rows have one descriptor (each is copied by its own size into a place of the first one's) */
static inline void pa_check_display(const int64_t *lw, const int64_t *up, const int64_t *flw, const int64_t *fup, int64_t n, int64_t node) {
  for (int64_t d = 0; d < n; d++) if ((lw[d] != flw[d] || up[d] != fup[d]) && PA_CHECK_BOUNDS) pa_fail("bounds", node, "the rows of a row display differ in their bounds");
}
static inline void pa_check_scope(int64_t vs, int64_t ns, int64_t node) { if (vs > ns) pa_fail("scope", node, "a value is assigned to a name of an older scope"); }
static inline void pa_check_yield(int64_t vs, int64_t env, int64_t node) { if (vs > env) pa_fail("scope", node, "a yield is newer than the environ it leaves"); }
static inline void pa_check_result(int64_t vs, int64_t fs, int64_t node) { if (vs > fs) pa_fail("scope", node, "the result of a future is newer than the scope of the future"); }   /* Foundation 2.13.8 */
static void pa_task_push(const char *kind, int64_t node, int64_t index) {
  char seg[256]; seg[0] = 0; pa_append_cstr(seg, sizeof seg, "/"); pa_append_cstr(seg, sizeof seg, kind); pa_append_cstr(seg, sizeof seg, "@"); pa_append_cstr(seg, sizeof seg, pa_pos(node));
  pa_task_path_sync();
  if (index > 0) { pa_append_cstr(seg, sizeof seg, "["); pa_append_int(seg, sizeof seg, index); pa_append_cstr(seg, sizeof seg, "]"); }
  pa_path_add(seg);   /* (X203b) as far as the cut */
}
static void pa_task_pop(int saved_len) { pa_task_path_len = saved_len; pa_task_path[saved_len] = 0; }

/* ---- integral arithmetic: two's complement wrap-around (D27); the overflow check turns a wrap into a failure ---- */
static inline pa_int pa_add(pa_int a, pa_int b, int64_t node) { pa_int r; if (__builtin_add_overflow(a, b, &r) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in +"); return r; }
static inline pa_int pa_sub(pa_int a, pa_int b, int64_t node) { pa_int r; if (__builtin_sub_overflow(a, b, &r) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in -"); return r; }
static inline pa_int pa_mul(pa_int a, pa_int b, int64_t node) { pa_int r; if (__builtin_mul_overflow(a, b, &r) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in *"); return r; }
static inline pa_int pa_neg_i(pa_int a, int64_t node) { pa_int r; if (__builtin_sub_overflow((pa_int)0, a, &r) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in monadic -"); return r; }
static inline pa_int pa_abs_i(pa_int a, int64_t node) { return a < 0 ? pa_neg_i(a, node) : a; }
static inline pa_int pa_over(pa_int a, pa_int b, int64_t node) { if (b == 0) pa_fail("division by zero", node, "integral division by zero"); if (a == INT64_MIN && b == -1) { if (PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in OVER"); return a; } return a / b; }
static inline pa_int pa_mod(pa_int a, pa_int b, int64_t node) { if (b == 0) pa_fail("division by zero", node, "modulo by zero"); if (b == -1) return 0; pa_int r = a % b; if (r < 0) r += b < 0 ? -b : b; return r; }
static inline pa_real pa_div(pa_real a, pa_real b, int64_t node) { if (b == 0.0 && PA_CHECK_REAL) pa_fail("division by zero", node, "real division by zero"); return a / b; }
/* the trap of the floating-point policy (manifest 9): a result that is not finite is a real exception */
static inline pa_real pa_rchk(pa_real x, int64_t node) { if (!(x - x == 0.0) && PA_CHECK_REAL) pa_fail("real exception", node, x != x ? "invalid real operation" : "real overflow"); return x; }
/* (X212) the NaN of a real operation (spec/manifest.md 9): of a binary64 or binary32 operation the left NaN operand, quieted
   (its sign and payload kept, the quiet bit set), else the right one; where neither operand is a NaN the default NaN of an
   invalid operation (the sign set, quiet, no payload: the processor's).  A binary32 operation is a binary64 one on the
   widened operands, rounded: the conversions keep the payload's leading bits.  The C compiler commutes + and * and folds a
   negation into an operation (a - (-b) is a + b to it, 1.0 * s is s), which changes which NaN comes out; so where a NaN
   can be seen (a program compiled without the real check; the parts of a complex result under any check) the C text asks
   pa_r_OP, which is the processor's instruction itself with the left operand as its first source, in an asm statement
   that the C compiler neither commutes nor folds: SSE2's rule is the one above.  It costs what C's operator costs but in
   loops the C compiler would have vectorised (C's value with a test for a NaN behind it cost a loop of complex products
   3.2 times its time, the intrinsic on the low lane of a vector 2.2 times: it clears the upper lane at every step;
   plan/scratch/x212/forms.py).  A compiler for another processor takes C's value
   and, where that is a NaN, the rule's NaN from the operands' own bits.  (Under the real check a NaN result fails
   whatever its bits, and the operators are C's own.) */
static inline uint64_t pa_real_bits(pa_real x) { uint64_t u; __builtin_memcpy(&u, &x, 8); return u; }
static inline pa_real pa_real_of_bits(uint64_t u) { pa_real x; __builtin_memcpy(&x, &u, 8); return x; }
static inline pa_real pa_nan_of(pa_real a, pa_real b) {
  if (a != a) return pa_real_of_bits(pa_real_bits(a) | 0x0008000000000000ull);
  if (b != b) return pa_real_of_bits(pa_real_bits(b) | 0x0008000000000000ull);
  return pa_real_of_bits(0xfff8000000000000ull);
}
#if defined(__x86_64__) && defined(__AVX__)
#define PA_R_RULE(o, op) pa_real r; __asm__ ("v" o "sd %2, %1, %0" : "=x"(r) : "x"(a), "xm"(b)); return r
#elif defined(__x86_64__)
#define PA_R_RULE(o, op) __asm__ (o "sd %1, %0" : "+x"(a) : "xm"(b)); return a
#else
#define PA_R_RULE(o, op) pa_real r = a op b; if (__builtin_expect(r != r, 0)) r = pa_nan_of(a, b); return r
#endif
static inline pa_real pa_r_add(pa_real a, pa_real b) { PA_R_RULE("add", +); }
static inline pa_real pa_r_sub(pa_real a, pa_real b) { PA_R_RULE("sub", -); }
static inline pa_real pa_r_mul(pa_real a, pa_real b) { PA_R_RULE("mul", *); }
/* a division by a constant power of two (a normal one, whose reciprocal is normal) is the product with its reciprocal, which is
   exact: the same value and the same NaN as the quotient, and what the C compiler makes of C's operator (the asm hides the constant
   from it: a division of 13 cycles in a loop that the build before ran with a product) */
static inline pa_real pa_r_div(pa_real a, pa_real b) {
  if (__builtin_constant_p(b) && (pa_real_bits(b) & 0x000fffffffffffffull) == 0 && ((pa_real_bits(b) >> 52) & 0x7ff) >= 1 && ((pa_real_bits(b) >> 52) & 0x7ff) <= 2045) return pa_r_mul(a, 1.0 / b);
  PA_R_RULE("div", /);
}
/* (X212) under the real check a binary32 result that is no number or infinite fails as on the other engines (one that was so
   before it was narrowed passed here: SHORT REAL arithmetic on a NaN from C ran on through C only) */
static inline float pa_fit_f(pa_real x, int64_t node) { float f = (float)x; if (!(f - f == 0.0f) && PA_CHECK_REAL) pa_fail("real exception", node, x != x ? "invalid real operation" : x - x == 0.0 ? "real overflow in a short real" : "real overflow"); return f; }
/* (X221) a complex result under the real check (spec/manifest.md 7, 9): a part that is not finite fails as a real result does, the
   real part first; a SHORT COMPL part as rounded to binary32, with pa_fit_f's words.  The steps of the formula are not checked; a
   zero norm of a divisor or of a negative power is the operation's own test (a division by zero) */
static inline void pa_cchk(pa_real re, pa_real im, int64_t node) { (void)pa_rchk(re, node); (void)pa_rchk(im, node); }
static inline void pa_cchk_f(pa_real re, pa_real im, int64_t node) { (void)pa_fit_f(re, node); (void)pa_fit_f(im, node); }
static inline pa_int pa_ipow(pa_int a, pa_int b, int64_t node) { if (b < 0) pa_fail("undefined value", node, "an integer raised to a negative power"); pa_int p = 1; for (pa_int i = 0; i < b; i++) p = pa_mul(p, a, node); return p; }
/* (X212) a real to an integral power, product by product: pa_rpow with C's operators, where the real check fails a NaN result
   whatever its bits (the C text under the check, the native engine's pa_x_rpow under it: the review of X212 found the rule's steps
   cost programs with the default checks up to 1.5 times); pa_rpow_rule by the rule's steps, where a NaN can be seen.  (X221) Under
   the check a negative power whose power is zero (the base zero, or the product underflowed) is a division by zero: the Report
   divides 1 by the power (RR 10.2.3.5.g; D95) */
static inline pa_real pa_rpow(pa_real a, pa_int b, int64_t node) {
  pa_real q = 1.0; pa_int n = b < 0 ? -b : b; for (pa_int i = 0; i < n; i++) q *= a;
  if (b < 0 && q == 0.0 && PA_CHECK_REAL) pa_fail("division by zero", node, "real division by zero");
  return b < 0 ? 1.0 / q : q;
}
static inline pa_real pa_rpow_rule(pa_real a, pa_int b) { pa_real q = 1.0; pa_int n = b < 0 ? -b : b; for (pa_int i = 0; i < n; i++) q = pa_r_mul(q, a); return b < 0 ? pa_r_div(1.0, q) : q; }
/* (X187) ENTIER and ROUND of a real (RR 10.2.3.4.p, r): the greatest integer not above x, and the integer next to x with
   halfway cases away from zero (D26), worked out exactly: floor (the builtin, which the C compiler expands in line from
   x86-64-v2 on), and for ROUND x plus the real below a half with x's sign, converted toward zero (exact: a sum that
   reaches the next integer is a halfway case or beyond it; for the FP80 sizes the integer toward zero t and the integer
   toward zero of twice x - t, -1, 0 or 1, both steps exact: the library's roundl and floorl are calls).  Where the
   integer lies beyond the result's size, or x is an infinity or a NaN, it is the failure X181 gives a SHORTEN under the
   overflow check, and without the check the low bits of the integer in two's complement, 0 for an infinity and a NaN
   (spec/manifest.md, beside D26), taken from the exponent and the significand.  No real is converted to an integer
   that cannot hold it: C leaves that undefined (the processor gave the least integer, the C compiler's folding of a
   constant the value modulo 2^64).  One comparison of the conversion leads out of line where it has no value (pa_low_of,
   pa_beyond_ints: cold, never in line).  The forms that branch on nothing (the low bits worked out beside the conversion
   and taken by a mask) took twice the build before's in range, a loop over reals of random signs beyond the integers
   pays a mispredicted branch and a call here instead (X187's repair round; doc/native.md has the figures) */
static __attribute__((noinline, cold, unused)) pa_int pa_low_of(pa_real f) {   /* f an integer not below 2^63 in magnitude, an infinity or a NaN: its low 64 bits */
  uint64_t b; memcpy(&b, &f, sizeof b);
  int64_t e = (int64_t)((b >> 52) & 0x7ff) - 1075;   /* |f| = m 2^e, m the significand with its leading one: e >= 11 here, 972 for an infinity and a NaN */
  uint64_t m = (b & 0xfffffffffffffULL) | 0x10000000000000ULL;
  uint64_t u = (m << (e & 63)) & (0 - (uint64_t)((uint64_t)e < 64));   /* (e from 64 on: the low 64 bits are 0) */
  uint64_t s = 0 - (b >> 63);
  return (pa_int)((u ^ s) - s);
}
/* the processor's conversion toward zero, which yields the least integer for every real it cannot convert (the integer
   indefinite): one comparison of the result tells an integral real in range from the rest (-2^63 among them), as the
   native expansion does.  On x86-64 an asm statement (defined for every real, where C's cast is not; the C compiler
   neither folds it nor moves the operand through a vector of two: X187's review); elsewhere the cast behind a test */
static inline pa_int pa_cvt_or_least(pa_real f) {
#if defined(__x86_64__) && !defined(PA_PORTABLE_CVT)
  pa_int i;
#ifdef __AVX__
  __asm__ ("vcvttsd2si %1, %0" : "=r"(i) : "x"(f));
#else
  __asm__ ("cvttsd2si %1, %0" : "=r"(i) : "x"(f));
#endif
  return i;
#else
  return (f >= -0x1p63 && f < 0x1p63) ? (pa_int)f : INT64_MIN;
#endif
}
static __attribute__((noinline, cold, unused)) void pa_beyond_ints(pa_real f, int64_t node) {   /* f integral: -2^63 is in range */
  if (f != -0x1p63) pa_fail("integral overflow", node, "the result does not fit its size");
}
static inline pa_int pa_entier(pa_real x, int64_t node) {
  pa_real f = __builtin_floor(x); pa_int i = pa_cvt_or_least(f);
  if (__builtin_expect(i == INT64_MIN, 0)) { if (PA_CHECK_OVERFLOW) { pa_beyond_ints(f, node); return i; } return pa_low_of(f); }   /* (X222, F3) the checks asked where they decide */
  return i;
}
static inline pa_int pa_round(pa_real x, int64_t node) {
  /* x + (the real below a half, with x's sign), converted toward zero: a halfway case reaches the next integer, a value
     below it does not (the sum's rounding cannot carry one below a half over an integer); beyond the integers x is one */
  pa_int i = pa_cvt_or_least(x + __builtin_copysign(0x1.fffffffffffffp-2, x));
  if (__builtin_expect(i == INT64_MIN, 0)) { if (PA_CHECK_OVERFLOW) { pa_beyond_ints(x, node); return i; } return pa_low_of(x); }
  return i;
}
/* ---- the shorter sizes of the numeric ladder (manifest 2, decision D29): a result wraps to its width (D27) ---- */
static inline pa_int pa_fit_i(pa_int v, int bits, int64_t node) {
  uint64_t m = ((uint64_t)1 << bits) - 1, top = (uint64_t)1 << (bits - 1);
  uint64_t u = (uint64_t)v & m; pa_int r = (u & top) ? (pa_int)(u | ~m) : (pa_int)u;
  if (r != v && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "the result does not fit its size");
  return r;
}
static inline pa_bits pa_fit_b(pa_bits b, int bits) { return bits >= 64 ? b : (b & ((((pa_bits)1) << bits) - 1)); }
/* (X181) SHORTEN of a 128-bit integer into the platform word: the low 64 bits (D27), and under the check the proof that they hold the value */
static inline pa_int pa_wfit_i(pa_wide v, int64_t node) { pa_int r = (pa_int)v; if ((pa_wide)r != v && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "the result does not fit its size"); return r; }
/* ---- the 128-bit sizes: the same operations on pa_wide (wrap-around; the check reports a signed overflow) ---- */
static inline pa_wide pa_wadd(pa_wide a, pa_wide b, int64_t node) { pa_wide r; if (__builtin_add_overflow(a, b, &r) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in +"); return r; }
static inline pa_wide pa_wsub(pa_wide a, pa_wide b, int64_t node) { pa_wide r; if (__builtin_sub_overflow(a, b, &r) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in -"); return r; }
static inline pa_wide pa_wmul(pa_wide a, pa_wide b, int64_t node) { pa_wide r; if (__builtin_mul_overflow(a, b, &r) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in *"); return r; }
static inline pa_wide pa_wneg_i(pa_wide a, int64_t node) { pa_wide r; if (__builtin_sub_overflow((pa_wide)0, a, &r) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in monadic -"); return r; }
static inline pa_wide pa_wabs_i(pa_wide a, int64_t node) { return a < 0 ? pa_wneg_i(a, node) : a; }
static inline pa_wide pa_wover(pa_wide a, pa_wide b, int64_t node) { if (b == 0) pa_fail("division by zero", node, "integral division by zero"); if (a == PA_WIDE_MIN && b == -1) { if (PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "integral overflow in OVER"); return a; } return a / b; }
static inline pa_wide pa_wmod(pa_wide a, pa_wide b, int64_t node) { if (b == 0) pa_fail("division by zero", node, "modulo by zero"); if (b == -1) return 0; pa_wide r = a % b; if (r < 0) r += b < 0 ? -b : b; return r; }
static inline pa_wide pa_wipow(pa_wide a, pa_int b, int64_t node) { if (b < 0) pa_fail("undefined value", node, "an integer raised to a negative power"); pa_wide p = 1; for (pa_int i = 0; i < b; i++) p = pa_wmul(p, a, node); return p; }
static inline pa_int pa_wsign_i(pa_wide a) { return a > 0 ? 1 : a < 0 ? -1 : 0; }
static inline pa_uwide pa_wshl(pa_uwide b, pa_int n) { return n >= 128 ? 0 : n <= -128 ? 0 : n >= 0 ? b << n : b >> (-n); }
static inline pa_uwide pa_wshr(pa_uwide b, pa_int n) { return pa_wshl(b, -n); }
/* ELEM (RR 10.2.3.8.k: a subscript of the row of truth values): the truth value at place i of wd bits, counted from 1 at the
   most significant.  Outside 1 to wd a failure under the bounds check, else false; one unsigned comparison finds both ends */
static inline pa_bool pa_welem(pa_int i, pa_uwide b, int64_t node) {
  uint64_t at = (uint64_t)128 - (uint64_t)i;
  if (__builtin_expect(at >= 128, 0)) { if (PA_CHECK_BOUNDS) pa_fail("bounds", node, "index outside the width of the bits"); return 0; }
  return (pa_bool)((b >> at) & 1);
}
/* (X187) the same for the FP80 sizes into 128 bits: below 2^63 in magnitude through the 64-bit conversion toward zero; an
   FP80 at or beyond 2^63 in magnitude is an integer already (its significand has 64 bits, the leading one among them),
   whose low 128 bits are its significand shifted by its exponent: the value itself within the 128-bit integers */
static inline pa_wide pa_wide_of_whole(pa_lreal f) {   /* f an integer not below 2^63 in magnitude, an infinity or a NaN */
#if LDBL_MANT_DIG == 64
  struct { uint64_t m; uint16_t se; } b; memcpy(&b, &f, 10);
  int e = (int)(b.se & 0x7fff) - 16446;              /* |f| = m 2^e: e >= 0 here, 16321 for an infinity and a NaN */
  pa_uwide u = e >= 128 ? 0 : (pa_uwide)b.m << e;
  return (pa_wide)((b.se & 0x8000) ? 0 - u : u);
#elif LDBL_MANT_DIG == 113
  /* (W1) a long double of binary128 (WebAssembly): |f| = m 2^e with a significand m of 113 bits, the leading one implicit;
     m 2^e is an integer, so where e is negative the shift takes off zeros only */
  struct { uint64_t lo, hi; } b; memcpy(&b, &f, 16);
  pa_uwide m = ((pa_uwide)((b.hi & 0xffffffffffffull) | 0x1000000000000ull) << 64) | b.lo;
  int e = (int)((b.hi >> 48) & 0x7fff) - 16383 - 112;   /* 16272 for an infinity and a NaN */
  pa_uwide u = e >= 128 ? 0 : e >= 0 ? m << e : m >> -e;
  return (pa_wide)((b.hi >> 63) ? 0 - u : u);
#else
#error "pa_wide_of_whole: a long double of neither the x87 format nor binary128"
#endif
}
static inline pa_wide pa_wentier(pa_lreal x, int64_t node) {
  if (__builtin_expect(x > -0x1p63L && x < 0x1p63L, 1)) { int64_t t = (int64_t)x; return (pa_wide)t - ((pa_lreal)t > x); }
  if (!(x >= -0x1p127L && x < 0x1p127L) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "the result does not fit its size");
  return pa_wide_of_whole(x);
}
static inline pa_wide pa_wround(pa_lreal x, int64_t node) {
  if (__builtin_expect(x > -0x1p63L && x < 0x1p63L, 1)) { int64_t t = (int64_t)x; return (pa_wide)t + (int64_t)(2.0L * (x - (pa_lreal)t)); }
  if (!(x >= -0x1p127L && x < 0x1p127L) && PA_CHECK_OVERFLOW) pa_fail("integral overflow", node, "the result does not fit its size");
  return pa_wide_of_whole(x);
}
/* (X244) a LONG REAL inside a union: its bytes as integers, never a member of type long double.  A C compiler may copy a
   part of a structure through the type of the member that is read by name, and a long double carries ten of its sixteen
   bytes: what else the union holds at that moment would lose the rest.  The box has the size and the alignment of the
   long double, and zeros in the bytes that one leaves.  A read is the processor's own load of the box where it lies: the
   parts put together in memory first are met by a load wider than each of them, which waits for both */
#if LDBL_MANT_DIG == 64
typedef uint16_t pa_lreal_high;   /* the sign and the exponent of the x87 format */
#else
typedef uint64_t pa_lreal_high;   /* the upper half of a long double of sixteen bytes */
#endif
typedef struct { _Alignas(16) uint64_t low; uint64_t high; } pa_lreal_boxed;
_Static_assert(sizeof(pa_lreal_boxed) == sizeof(pa_lreal) && _Alignof(pa_lreal_boxed) == _Alignof(pa_lreal), "the layout of a long real inside a union");
typedef union { pa_lreal x; struct { uint64_t low; pa_lreal_high high; } parts; } pa_lreal_shape;   /* (as the C library's own functions take one apart) */
static inline pa_lreal_boxed pa_lreal_box(pa_lreal x) { pa_lreal_shape s; s.x = x; pa_lreal_boxed r; r.low = s.parts.low; r.high = s.parts.high; return r; }
static inline pa_lreal pa_lreal_unbox(pa_lreal_boxed r) {
#if defined(__x86_64__) && LDBL_MANT_DIG == 64 && !defined(PA_PORTABLE_BOX)
  pa_lreal x; __asm__ ("fldt %1" : "=t"(x) : "m"(r)); return x;
#else
  pa_lreal_shape s; s.parts.low = r.low; s.parts.high = (pa_lreal_high)r.high; return s.x;
#endif
}
/* ---- LONG REAL: the same helpers on the x87 format ---- */
/* the x87 forms of the elementary functions: REALMATHL through the runtime core (L2f); the status becomes the format's value here */
extern pa_lreal pa68rt_lrealexp(pa_lreal x, pa_ref status), pa68rt_lrealln(pa_lreal x, pa_ref status), pa68rt_lreallog(pa_lreal x, pa_ref status),
                pa68rt_lrealsin(pa_lreal x, pa_ref status), pa68rt_lrealcos(pa_lreal x, pa_ref status), pa68rt_lrealtan(pa_lreal x, pa_ref status),
                pa68rt_lrealarcsin(pa_lreal x, pa_ref status), pa68rt_lrealarccos(pa_lreal x, pa_ref status), pa68rt_lrealarctan(pa_lreal x, pa_ref status),
                pa68rt_lrealarctan2(pa_lreal y, pa_lreal x, pa_ref status), pa68rt_lrealpow(pa_lreal x, pa_lreal y, pa_ref status);
/* (X212) the NaN of an operation of the x87 format: the processor's own rule (of two NaNs the one with the larger significand, of
   two equal significands the positive one, a quiet one before a signalling one; spec/manifest.md 9), asked of the processor with
   the operands' own values; where neither is a NaN the x87 default NaN (sign set, 0xc000000000000000) */
static inline pa_lreal pa_lnan_of(pa_lreal a, pa_lreal b) {
#if defined(__x86_64__)
  if (a != a || b != b) { __asm__ ("fadd %%st(1), %%st" : "+t"(a) : "u"(b)); return a; }
  pa_lreal d = 0.0L; uint64_t m = 0xc000000000000000ull; uint16_t se = 0xffff;
  __builtin_memcpy(&d, &m, 8); __builtin_memcpy((char *)&d + 8, &se, 2); return d;
#else
  /* (W1) no x87 format: the reference interpreter refuses LONG REAL there (doc/web.md), and the prelude computes the shorter sizes in it;
     (X250) the default NaN is that of the host's long double: the x87 bytes are a finite number in another format */
  return a != a || b != b ? a + b : -__builtin_nanl("");
#endif
}
static inline pa_lreal pa_l_add(pa_lreal a, pa_lreal b) { pa_lreal r = a + b; if (__builtin_expect(r != r, 0)) r = pa_lnan_of(a, b); return r; }
static inline pa_lreal pa_l_sub(pa_lreal a, pa_lreal b) { pa_lreal r = a - b; if (__builtin_expect(r != r, 0)) r = pa_lnan_of(a, b); return r; }
static inline pa_lreal pa_l_mul(pa_lreal a, pa_lreal b) { pa_lreal r = a * b; if (__builtin_expect(r != r, 0)) r = pa_lnan_of(a, b); return r; }
static inline pa_lreal pa_l_div(pa_lreal a, pa_lreal b) { pa_lreal r = a / b; if (__builtin_expect(r != r, 0)) r = pa_lnan_of(a, b); return r; }
/* (X212) status 2 (invalid): of a NaN argument the argument quieted, otherwise the default NaN, as REALMATH's realmath_outcome */
static inline pa_lreal pa_rml_outcome(pa_lreal v, pa_int st) { return st == 0 || st == 4 ? v : st == 2 ? pa_lnan_of(v, v) : v < 0.0L ? -(pa_lreal)INFINITY : (pa_lreal)INFINITY; }
static inline pa_lreal pa_rml_exp(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealexp(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_ln(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealln(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_log10(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lreallog(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_sin(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealsin(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_cos(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealcos(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_tan(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealtan(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_asin(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealarcsin(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_acos(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealarccos(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_atan(pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealarctan(x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_arctan2(pa_lreal y, pa_lreal x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealarctan2(y, x, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_rml_pow(pa_lreal x, pa_lreal y) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_lreal v = pa68rt_lrealpow(x, y, r); return pa_rml_outcome(v, st); }
static inline pa_lreal pa_ldiv(pa_lreal a, pa_lreal b, int64_t node) { if (b == 0.0L && PA_CHECK_REAL) pa_fail("division by zero", node, "real division by zero"); return a / b; }
static inline pa_lreal pa_lrchk(pa_lreal x, int64_t node) { if (!(x - x == 0.0L) && PA_CHECK_REAL) pa_fail("real exception", node, x != x ? "invalid real operation" : "real overflow"); return x; }
static inline void pa_lcchk(pa_lreal re, pa_lreal im, int64_t node) { (void)pa_lrchk(re, node); (void)pa_lrchk(im, node); }   /* (X221) as pa_cchk */
/* (X221, the review) the native engine's failing paths of the complex checks (its cold part): the parts tested and given back as
   they were, in xmm0 and xmm1 as a structure of two doubles is returned, or read where they lie; where the checks the helper
   asks by its node are off it returns, and the code behind the call goes on with what it gives */
typedef struct { pa_real re, im; } pa_cpair;
static inline pa_cpair pa_cchk_pair(pa_real re, pa_real im, int64_t node) { pa_cchk(re, im, node); pa_cpair r; r.re = re; r.im = im; return r; }
static inline pa_cpair pa_cchk_f_pair(pa_real re, pa_real im, int64_t node) { pa_cchk_f(re, im, node); pa_cpair r; r.re = re; r.im = im; return r; }
static inline void pa_lcchk_at(const pa_lreal *p, int64_t node) { pa_lcchk(p[0], p[1], node); }
static inline void pa_lrchk_at(const pa_lreal *p, int64_t node) { (void)pa_lrchk(p[0], node); }
static inline pa_lreal pa_lrpow(pa_lreal a, pa_int b, int64_t node) {   /* (X221) as pa_rpow */
  pa_lreal q = 1.0L; pa_int n = b < 0 ? -b : b; for (pa_int i = 0; i < n; i++) q *= a;
  if (b < 0 && q == 0.0L && PA_CHECK_REAL) pa_fail("division by zero", node, "real division by zero");
  return b < 0 ? 1.0L / q : q;
}
static inline pa_lreal pa_lrpow_rule(pa_lreal a, pa_int b) { pa_lreal q = 1.0L; pa_int n = b < 0 ? -b : b; for (pa_int i = 0; i < n; i++) q = pa_l_mul(q, a); return b < 0 ? pa_l_div(1.0L, q) : q; }   /* (X212) as pa_rpow_rule */
static inline pa_int pa_lsign_r(pa_lreal a) { return a > 0.0L ? 1 : a < 0.0L ? -1 : 0; }
static inline pa_lreal pa_lsqrt(pa_lreal x, int64_t node) { if (x < 0.0L && PA_CHECK_REAL) pa_fail("real exception", node, "sqrt of a negative number"); return x < 0.0L ? -(pa_lreal)__builtin_nan("") : sqrtl(x); }   /* (X267) the value sqrtl has there, without its errno: C's is the program's behind a call */
static inline pa_lreal pa_lln(pa_lreal x, int64_t node) { if (x <= 0.0L && PA_CHECK_REAL) pa_fail("real exception", node, "logarithm of a nonpositive number"); return pa_rml_ln(x); }
static inline pa_lreal pa_llog10(pa_lreal x, int64_t node) { if (x <= 0.0L && PA_CHECK_REAL) pa_fail("real exception", node, "logarithm of a nonpositive number"); return pa_rml_log10(x); }
static inline pa_lreal pa_larctan2(pa_lreal y, pa_lreal x) { return pa_rml_arctan2(y, x); }
/* round a binary64 value to a format of sig significand bits (the implicit bit counted), smallest normal
   exponent emin and largest finite value max: ties to even; beyond max it is a real exception */
static inline pa_real pa_round_fmt(pa_real x, int sig, int emin, pa_real max, int64_t node) {
  if (x == 0.0) return x;
  if (!(x - x == 0.0)) {   /* (X212) a NaN or an infinity: under the real check the failure the other engines give (one passed here
                              through C), and FP8 and FP4 hold one NaN of each sign */
    if (PA_CHECK_REAL) pa_fail("real exception", node, x != x ? "invalid real operation" : "real overflow");
    return x != x ? pa_real_of_bits((pa_real_bits(x) & 0x8000000000000000ull) | 0x7ff8000000000000ull) : x;
  }
  int e; (void)frexp(x, &e); int lead = e - 1;
  int shift = (lead < emin ? emin : lead) - (sig - 1);
  pa_real y = ldexp(nearbyint(ldexp(x, -shift)), shift);
  if (y > max || y < -max) { if (PA_CHECK_REAL) pa_fail("real exception", node, "real overflow in a short real"); return x < 0.0 ? -INFINITY : INFINITY; }
  return y;
}
/* (X228) the parts of a SHORT SHORT COMPL or a SHORT SHORT SHORT COMPL rounded to FP8 or FP4 once, where the value is made,
   the real part first: under the real check (by the node) a part that is not finite, or one beyond the format, fails as a
   real result of that size does, so that the parts are judged as they are rounded (spec/manifest.md 9) */
static inline pa_cpair pa_round_pair(pa_real re, pa_real im, int sig, int emin, pa_real max, int64_t node) { pa_cpair r; r.re = pa_round_fmt(re, sig, emin, max, node); r.im = pa_round_fmt(im, sig, emin, max, node); return r; }
static inline pa_int pa_sign_i(pa_int a) { return a > 0 ? 1 : a < 0 ? -1 : 0; }
static inline pa_int pa_sign_r(pa_real a) { return a > 0.0 ? 1 : a < 0.0 ? -1 : 0; }
static inline pa_bits pa_shl(pa_bits b, pa_int n) { return n >= 64 ? 0 : n <= -64 ? 0 : n >= 0 ? b << n : b >> (-n); }
static inline pa_bits pa_shr(pa_bits b, pa_int n) { return pa_shl(b, -n); }
static inline pa_bool pa_elem(pa_int i, int wd, pa_bits b, int64_t node) {   /* (pa_welem's remark) */
  uint64_t at = (uint64_t)wd - (uint64_t)i;
  if (__builtin_expect(at >= (uint64_t)wd, 0)) { if (PA_CHECK_BOUNDS) pa_fail("bounds", node, "index outside the width of the bits"); return 0; }
  return (pa_bool)((b >> at) & 1);
}
/* L bits pack (RR 10.2.3.8.l): the last truth value of the row is the least significant bit.  The Report defines no more of them
   than the width: one more is a failure under the bounds check, else the last wd count, and no other is read.  They are counted
   from 0 on: a row may end at the largest integer */
static inline int64_t pa_pack_from(pa_row1 s, int wd, int64_t node) {
  int64_t n = pa_elems(s.lw[0], s.up[0]); if (__builtin_expect(n <= wd, 1)) return 0;
  if (PA_CHECK_BOUNDS) pa_fail("bounds", node, "more truth values than the width in bits pack");
  return n - wd;
}
static inline pa_bits pa_bits_pack(pa_row1 s, int wd, int64_t node) {
  pa_bits b = 0; int64_t n = pa_elems(s.lw[0], s.up[0]);
  for (int64_t i = pa_pack_from(s, wd, node); i < n; i++) b = (b << 1) | (*(pa_bool *)(s.data + s.off + i * s.st[0]) ? 1u : 0u);
  return b;
}
static inline pa_uwide pa_wbits_pack(pa_row1 s, int64_t node) {
  pa_uwide b = 0; int64_t n = pa_elems(s.lw[0], s.up[0]);
  for (int64_t i = pa_pack_from(s, 128, node); i < n; i++) b = (b << 1) | (*(pa_bool *)(s.data + s.off + i * s.st[0]) ? 1u : 0u);
  return b;
}
/* the bit that SET, CLEAR and TEST of the GNU prelude name, as a word: n is counted from 0 at the least significant; outside
   [0, wd) there is none, so that SET and CLEAR yield their operand and TEST false */
static inline pa_bits pa_bit(pa_int n, int wd) { return n >= 0 && n < wd ? (pa_bits)1 << n : 0; }
static inline pa_uwide pa_wbit(pa_int n) { return n >= 0 && n < 128 ? (pa_uwide)1 << n : 0; }
/* the elementary functions: the runtime core's REALMATH (WP L2, correctly rounded, one implementation for every engine); a
   status tells what IEEE 754 would have signalled and becomes the infinity, NaN or zero of the format here; the engines' result
   checks apply the program's real exception policy (D37).  The f forms take and yield the binary32 value as a double */
extern pa_real pa68rt_realexp(pa_real x, pa_ref status), pa68rt_realexp32(pa_real x, pa_ref status), pa68rt_realln(pa_real x, pa_ref status), pa68rt_realln32(pa_real x, pa_ref status),
               pa68rt_reallog(pa_real x, pa_ref status), pa68rt_reallog32(pa_real x, pa_ref status), pa68rt_realsin(pa_real x, pa_ref status), pa68rt_realsin32(pa_real x, pa_ref status),
               pa68rt_realcos(pa_real x, pa_ref status), pa68rt_realcos32(pa_real x, pa_ref status), pa68rt_realtan(pa_real x, pa_ref status), pa68rt_realtan32(pa_real x, pa_ref status),
               pa68rt_realarcsin(pa_real x, pa_ref status), pa68rt_realarcsin32(pa_real x, pa_ref status), pa68rt_realarccos(pa_real x, pa_ref status), pa68rt_realarccos32(pa_real x, pa_ref status),
               pa68rt_realarctan(pa_real x, pa_ref status), pa68rt_realarctan32(pa_real x, pa_ref status),
               pa68rt_realarctan2(pa_real y, pa_real x, pa_ref status), pa68rt_realarctan232(pa_real y, pa_real x, pa_ref status),
               pa68rt_realpow(pa_real x, pa_real y, pa_ref status), pa68rt_realpow32(pa_real x, pa_real y, pa_ref status);
/* (X212) status 2 (invalid): of a NaN argument the argument quieted, otherwise the default NaN (REALMATH's realmath_outcome; C's NAN
   is the positive one, where the interpreter's and the processor's is negative) */
static inline pa_real pa_rm_outcome(pa_real v, pa_int st) { return st == 0 || st == 4 ? v : st == 2 ? pa_nan_of(v, v) : v < 0.0 ? -(pa_real)INFINITY : (pa_real)INFINITY; }
/* (written out one by one: rt/c/gen_entry.py reads these definitions to make the pa_x_ entry points of the native backend) */
static inline pa_real pa_rm_exp(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realexp(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_expf(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realexp32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_ln(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realln(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_lnf(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realln32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_log10(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_reallog(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_log10f(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_reallog32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_sin(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realsin(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_sinf(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realsin32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_cos(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realcos(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_cosf(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realcos32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_tan(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realtan(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_tanf(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realtan32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_asin(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realarcsin(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_asinf(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realarcsin32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_acos(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realarccos(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_acosf(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realarccos32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_atan(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realarctan(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_atanf(pa_real x) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realarctan32(x, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_arctan2(pa_real x, pa_real y) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realarctan2(x, y, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_arctan2f(pa_real x, pa_real y) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realarctan232(x, y, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_pow(pa_real x, pa_real y) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realpow(x, y, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
static inline pa_real pa_rm_powf(pa_real x, pa_real y) { pa_int st = 0; pa_ref r; r.p = &st; r.env = 0; pa_real v = pa68rt_realpow32(x, y, r); return pa_rm_outcome(v, st); }   /* the call before the status is read: C orders arguments as it likes */
/* (X221, the review) a real to a real power under the real check: zero (of either sign) to a negative power is a division by
   zero, as for an integral power (D95; IEEE 754's pow signals division by zero there); else REALMATH's value, which the result
   check then judges */
static inline pa_real pa_rpowr(pa_real x, pa_real y, int64_t node) { if (x == 0.0 && y < 0.0 && PA_CHECK_REAL) pa_fail("division by zero", node, "real division by zero"); return pa_rm_pow(x, y); }
static inline pa_real pa_rpowrf(pa_real x, pa_real y, int64_t node) { if (x == 0.0 && y < 0.0 && PA_CHECK_REAL) pa_fail("division by zero", node, "real division by zero"); return pa_rm_powf(x, y); }
static inline pa_lreal pa_lrpowr(pa_lreal x, pa_lreal y, int64_t node) { if (x == 0.0L && y < 0.0L && PA_CHECK_REAL) pa_fail("division by zero", node, "real division by zero"); return pa_rml_pow(x, y); }
static inline pa_real pa_sqrt(pa_real x, int64_t node) { if (x < 0.0 && PA_CHECK_REAL) pa_fail("real exception", node, "sqrt of a negative number"); return x < 0.0 ? -(pa_real)__builtin_nan("") : sqrt(x); }   /* (X267: as pa_lsqrt) */
static inline pa_real pa_ln(pa_real x, int64_t node) { if (x <= 0.0 && PA_CHECK_REAL) pa_fail("real exception", node, "logarithm of a nonpositive number"); return pa_rm_ln(x); }
static inline pa_real pa_log10(pa_real x, int64_t node) { if (x <= 0.0 && PA_CHECK_REAL) pa_fail("real exception", node, "logarithm of a nonpositive number"); return pa_rm_log10(x); }
static inline pa_real pa_lnf(pa_real x, int64_t node) { if (x <= 0.0 && PA_CHECK_REAL) pa_fail("real exception", node, "logarithm of a nonpositive number"); return pa_rm_lnf(x); }
static inline pa_real pa_log10f(pa_real x, int64_t node) { if (x <= 0.0 && PA_CHECK_REAL) pa_fail("real exception", node, "logarithm of a nonpositive number"); return pa_rm_log10f(x); }
static inline pa_real pa_arctan2(pa_real y, pa_real x) { return pa_rm_arctan2(y, x); }

/* ---- the GNU POSIX names (ga68's prelude) over the system layer ---- */
static int pa_fd_is_open(int32_t fd) { for (int i = 0; i < pa_nopen_fds; i++) if (pa_open_fds[i] == fd) return 1; return 0; }
static void pa_fd_opened(int32_t fd) {
  if (fd < 0) return;
  if (pa_nopen_fds == pa_open_fds_cap) {
    int cap = pa_open_fds_cap == 0 ? 64 : 2 * pa_open_fds_cap; int32_t *nt = (int32_t *)pa_heap_raw((size_t)cap * sizeof(int32_t));
    if (pa_nopen_fds > 0) memcpy(nt, pa_open_fds, (size_t)pa_nopen_fds * sizeof(int32_t));
    pa_open_fds = nt; pa_open_fds_cap = cap;
  }
  pa_open_fds[pa_nopen_fds++] = fd;
}
static void pa_fd_closed(int32_t fd) { for (int i = 0; i < pa_nopen_fds; i++) if (pa_open_fds[i] == fd) { pa_open_fds[i] = pa_open_fds[--pa_nopen_fds]; return; } }
/* (X151) the GNU layer's fopen flags, which have GNU Algol 68's values (rt/prelude/ga68compat.a68), as a mode of
   pa68_sys_open, opening as GNU Algol 68's executables do (what they ask the system, read with strace): file o default
   (16r99999999) is what the permissions allow (5: reading and writing, else reading, else writing, whatever the
   refusal); any other flags ask the access their two lowest bits name (0 reading: 0, 1 writing: 4, 2 both: 3, 3 neither:
   6) and with trunc (8) a file made empty (8 more).  So rdonly, which is 0, says nothing beside the others, and
   default with trunc is default */
static int32_t pa_fopen_mode(pa_bits flags) {
  static const int32_t access[4] = {0, 4, 3, 6};
  if (flags == (pa_bits)0x99999999u) return 5;
  return access[flags & 3] + ((flags & 8) != 0 ? 8 : 0);
}
/* an open by name; one of a named pipe waits for the other end, and is a wait as the read of the standard input is (the
   name is C storage then: nothing of the heap is held in a C local alone while the thread waits) */
extern void pa_x_block_begin(void); extern void pa_x_block_end(void);
extern void *malloc(size_t); extern void free(void *);   /* (the C library's own, declared here: this header takes none of its headers for them) */
static int32_t pa_open_by_name(pa_row1 path, int32_t mode) {
  size_t n; uint8_t *b = pa_bytes_of_string(path, &n);
  if (!pa68_sys_open_waits(b, n)) return pa68_sys_open(b, n, mode);
  uint8_t *c = (uint8_t *)malloc(n + 1); if (!c) return pa68_sys_open(b, n, mode);
  memcpy(c, b, n + 1);
  pa_x_block_begin(); int32_t fd = pa68_sys_open(c, n, mode); pa_x_block_end();
  free(c); return fd;
}
/* (the error number of a way the default could not take stays, as GNU Algol 68's executables leave it) */
static pa_int pa_h_fopen(pa_row1 path, pa_bits flags) { int32_t fd = pa_open_by_name(path, pa_fopen_mode(flags)); int32_t e = pa68_sys_errno(); if (fd < 0 || e != 0) pa_posix_errno = e; if (fd >= 0) pa_fd_opened(fd); return fd; }
static pa_int pa_h_fcreate(pa_row1 path, pa_bits mode) { (void)mode; int32_t fd = pa_open_by_name(path, 1); if (fd < 0) pa_posix_errno = pa68_sys_errno(); else pa_fd_opened(fd); return fd; }
static pa_int pa_h_fclose(pa_int fd) { if (fd < 3 || !pa_fd_is_open((int32_t)fd)) { pa_posix_errno = 9; return -1; } pa_fd_closed((int32_t)fd); int32_t r = pa68_sys_close((int32_t)fd); if (r < 0) pa_posix_errno = pa68_sys_errno(); return r; }
static pa_int pa_h_fflush(pa_int fd) { int32_t r = pa68_sys_flush_fd((int32_t)fd); if (r < 0) pa_posix_errno = pa68_sys_errno(); return r; }
static pa_int pa_h_fsize(pa_int fd) { if (fd >= 3 && !pa_fd_is_open((int32_t)fd)) { pa_posix_errno = 9; return -1; } int64_t r = pa68_sys_size((int32_t)fd); if (r < 0) pa_posix_errno = fd < 0 ? 9 : pa68_sys_errno(); return r; }
/* (X151) the place of a descriptor that is read is the program's (the system layer's reader gives up what it holds ahead) */
static pa_int pa_h_lseek(pa_int fd, pa_int off, pa_int whence) {
  if (fd < 0) { pa_posix_errno = 9; return -1; }
  int64_t r = pa68_sys_seek((int32_t)fd, off, (int32_t)whence); if (r < 0) pa_posix_errno = pa68_sys_errno(); return r;
}
static pa_int pa_h_fputs(pa_int fd, pa_row1 s) { if (fd < 0) { pa_posix_errno = 9; return 0; } int64_t n = pa_write_string((int32_t)fd, s); if (n < 0) { pa_posix_errno = pa68_sys_errno(); return 0; } if (fd == 1) { int64_t len = pa_elems(s.lw[0], s.up[0]); for (int64_t i = 0; i < len; i++) { pa_char c = *(pa_char *)(s.data + s.off + i * s.st[0]); if (c == 10) pa_column = 0; else pa_column++; } } return n; }
static pa_char pa_h_fputc(pa_int fd, pa_char c) { uint8_t b[4]; size_t k = 0; pa_utf8_put(b, &k, c); pa_before_stderr((int32_t)fd); if (fd < 0 || pa68_sys_write((int32_t)fd, b, k) < 0) { pa_posix_errno = fd < 0 ? 9 : pa68_sys_errno(); return 0xFFFF; } if (fd == 1) { if (c == 10) pa_column = 0; else pa_column++; } return c; }
/* digits, a point and an exponent to the correctly rounded value of a format (the runtime core's exact conversion) */
extern pa_lreal pa68rt_texttoreal(pa_row1 s, pa_int bits, pa_int emin);
static pa_lreal pa_h_text_to_real(pa_row1 s, pa_int bits, pa_int emin) { return pa68rt_texttoreal(s, bits, emin); }
/* the write position of a descriptor steps back in its current line (the system layer holds the line until it is
   ended): the number of steps taken, fewer than asked where the line begins or has been written out */
static pa_int pa_h_fback(pa_int fd, pa_int n) { if (fd < 0 || fd == 2 || n <= 0) return 0; int64_t k = pa68_sys_back((int32_t)fd, n); if (fd == 1) pa_column -= k; return k; }
static pa_int pa_h_fforward(pa_int fd, pa_int n) { if (fd < 0 || fd == 2 || n <= 0) return 0; int64_t k = pa68_sys_forward((int32_t)fd, n); if (fd == 1) pa_column += k; return k; }   /* (X241) space before a stream's logical end */
/* (X151) n characters (n > 0) or a line through its newline (n <= 0) of a descriptor that is read, the standard input
   included, by the system layer's reader (rt/sys/src/lib.rs pa68_sys_get), which takes what the descriptor has when it
   is asked.  A read of a descriptor that cannot be positioned (a pipe, a named pipe, a terminal, the standard input)
   may wait, and is made a wait of the runtime's own as a call of a C function that may wait is (F6b-3; pa_x_block_begin,
   pa_x_block_end; rt/c/pa68par.c): a collection that another worker needs does not wait for the input, and the other
   constituents of a parallel clause go on (a helper thread runs what stands between the two, on the constituent's
   stack).  The reader answers -2 where it would have to read, and every call from there on is made between the two
   brackets; nothing between them touches the heap or the state of a thread: the bytes come into C storage (an array of
   the caller, storage of the C library for a longer answer), and the row is made behind the wait.  (A constituent that
   a jump ends while it waits here leaves such storage behind: bytes of a long line.)  The answer that a call receives
   is the answer to that call: never more than n characters, never more than the room it gives (a longer answer is
   asked again with room for it, and the reader keeps it for that call only).  The bytes; their number in *len, -1
   where the system refused the read (errno kept) */
static uint8_t *pa_fd_take(int32_t fd, pa_int n, uint8_t *first, int64_t firstcap, int64_t *len, int64_t node) {
  uint8_t *buf = first; int64_t cap = firstcap, k; int waits = 0, refused = 0;
  for (;;) {
    k = pa68_sys_get(fd, n, buf, (size_t)cap, waits);
    if (k == -2) { pa_x_block_begin(); waits = 1; continue; }   /* (only where waits is 0: from here on in the bracket) */
    if (k <= cap) break;
    uint8_t *nb = (uint8_t *)malloc((size_t)k);   /* longer than the storage: room for them, and asked again */
    if (!nb) { refused = 1; break; }
    if (buf != first) free(buf);
    buf = nb; cap = k;
  }
  if (waits) pa_x_block_end();
  if (refused) { if (buf != first) free(buf); pa_fail("resource exhaustion", node, "out of memory"); }
  *len = k; return buf;
}
/* the standard input: a line (through the newline) or n characters */
static pa_row1 pa_stdin_get(pa_int n) {
  uint8_t first[256]; int64_t k; uint8_t *b = pa_fd_take(0, n, first, sizeof first, &k, 0);
  pa_row1 s = pa_string_from_bytes(b, k > 0 ? k : 0);
  if (b != first) free(b);
  return s;
}
static pa_ref pa_h_fgets(pa_int fd, pa_int n, int64_t node) {
  pa_row1 s;
  if (fd < 0 || fd == 1 || fd == 2) s = pa_new_string(0);
  else {
    uint8_t first[1024]; int64_t k; uint8_t *b = pa_fd_take((int32_t)fd, n, first, sizeof first, &k, node);
    if (k < 0) pa_posix_errno = pa68_sys_errno();
    s = pa_string_from_bytes(b, k > 0 ? k : 0);
    if (b != first) free(b);
  }
  pa_row1 *cell = (pa_row1 *)pa_heap(sizeof(pa_row1)); *cell = s;   /* (the cell behind the read: nothing of the heap is held in C alone while the thread waits) */
  pa_ref r; r.p = cell; r.env = 0; return r;
}
static pa_char pa_h_fgetc(pa_int fd, int64_t node) {
  if (fd < 0 || fd == 1 || fd == 2) return 0xFFFF;
  uint8_t first[8]; int64_t k; uint8_t *b = pa_fd_take((int32_t)fd, 1, first, sizeof first, &k, node);   /* (one character: four bytes at the most) */
  if (k < 0) pa_posix_errno = pa68_sys_errno();
  pa_char c = 0xFFFF;
  if (k > 0) pa_utf8_unit(b, k, &c);
  if (b != first) free(b);
  return c;
}
static pa_row1 pa_h_strerror(pa_int code) { uint8_t buf[256]; int64_t n = pa68_sys_error_text((int32_t)code, buf, sizeof buf); if (n > (int64_t)sizeof buf) n = sizeof buf; return pa_string_from_bytes(buf, n); }
static void pa_h_perror(pa_row1 s) { pa_write_string(2, s); pa_write_cstr(2, ": "); pa_write_string(2, pa_h_strerror(pa_posix_errno)); pa_write_cstr(2, "\n"); }
static pa_int pa_h_argc(void) { return pa68_sys_argc(); }
static pa_row1 pa_h_argv(pa_int i) { if (i < 1) return pa_new_string(0); int64_t n = pa68_sys_arg((int32_t)(i - 1), NULL, 0); if (n < 0) return pa_new_string(0); uint8_t *b = (uint8_t *)pa_heap((size_t)n + 1); pa68_sys_arg((int32_t)(i - 1), b, (size_t)n + 1); return pa_string_from_bytes(b, n); }
static pa_row1 pa_h_getenv(pa_row1 name) { size_t k; uint8_t *nb = pa_bytes_of_string(name, &k); int64_t n = pa68_sys_getenv(nb, k, NULL, 0); if (n < 0) return pa_new_string(0); uint8_t *b = (uint8_t *)pa_heap((size_t)n + 1); pa68_sys_getenv(nb, k, b, (size_t)n + 1); return pa_string_from_bytes(b, n); }
static void pa_h_puts(pa_row1 s) { pa_h_fputs(1, s); }
static pa_char pa_h_putchar(pa_char c) { return pa_h_fputc(1, c); }
/* (X123, D74) the witness of an event routine's environ, and whether it lives (rt/c/pa68par.c) */
extern pa_int pa_x_event_witness(pa_proc p, int32_t storage);
extern pa_bool pa_x_event_lives(pa_proc p, pa_int base, pa_int storage);
extern volatile int32_t pa_watching;                          /* (X123) frames are watched: their ends are told */
extern void pa_x_frame_ends(void *fp); extern int32_t pa_x_frames_left(void *sp, int32_t label); extern void pa_x_watch_reset(void);
static pa_int pa_h_event_base(pa_proc p) { return pa_x_event_witness(p, 0); }
extern void pa_x_cb_settle(pa_proc action);   /* (X215, the first review's F9) rt/c/pa68par.c */
static void pa_h_callback_settle(pa_proc p) { pa_x_cb_settle(p); }
extern void pa_x_revoking(pa_proc p, pa_int k); extern void pa_x_revoked(pa_int k);   /* (X242) the revocation by fin (rt/c/pa68par.c) */
static void pa_h_revoking(pa_proc p, pa_int k) { pa_x_revoking(p, k); }
static void pa_h_revoked(pa_int k) { pa_x_revoked(k); }
extern void pa_x_kept_call(pa_int setter); extern void pa_x_kept_done(void);   /* (X242, D127) */
static void pa_h_kept_call(pa_int setter) { pa_x_kept_call(setter); }
static void pa_h_kept_done(void) { pa_x_kept_done(); }
static pa_int pa_h_event_storage(pa_proc p) { return pa_x_event_witness(p, 1); }
static pa_bool pa_h_event_alive(pa_proc p, pa_int base, pa_int storage) { return pa_x_event_lives(p, base, storage); }
static pa_bool pa_h_same_routine(pa_proc p, pa_proc q) { return p.fn == q.fn && p.env == q.env; }   /* (the review of X213) the same text over the same frame */
static void pa_h_posix_exit(pa_int code) { pa68_sys_exit((int32_t)pa_x_end_output((int)(code & 255))); }   /* (X222) n modulo 256 */
extern void pa_x_before_stop(void);   /* (F6b-2, rt/c/pa68par.c) no function that may wait is left writing into frames that go */
static void pa_stop(void) { pa_x_before_stop(); pa_longjmp(pa_stop_jb, 1); }   /* (X210: the unchecked jump) */
/* the unit registry (X6b, rt/c/pa68native.c): the tables of every loaded object; positions through pa_x_pos (pa_pos_hook) */
extern void pa_x_register_unit(const void *const *globals, int64_t nglobals, const int32_t (*npos)[4], int64_t npos_count, const char *const *unit_name);
extern const char *pa_x_pos(int64_t node);
/* the JIT host (rt/c/pa68jit.c): the holes jit init and jit load of the JIT module (src/sysio/jit_pa68.a68) */
extern int64_t pa_x_jit_init(int64_t checks);
extern int64_t pa_x_jit_load_chars(const uint32_t *s, size_t len, size_t stride, int64_t serial, const uint32_t *e, size_t elen, size_t estride);
extern int64_t pa_x_jit_args_chars(const uint32_t *s, size_t len, size_t stride);
static pa_int pa_h_jit_init(pa_int checks) { return pa_x_jit_init(checks); }
static pa_int pa_h_jit_args(pa_row1 text) { return pa_x_jit_args_chars((const uint32_t *)(text.data + text.off), (size_t)pa_elems(text.lw[0], text.up[0]), (size_t)text.st[0]); }
static pa_int pa_h_jit_load(pa_row1 text, pa_int serial, pa_row1 entry) {
  return pa_x_jit_load_chars((const uint32_t *)(text.data + text.off), (size_t)pa_elems(text.lw[0], text.up[0]), (size_t)text.st[0], serial,
                             (const uint32_t *)(entry.data + entry.off), (size_t)pa_elems(entry.lw[0], entry.up[0]), (size_t)entry.st[0]);
}

/* ---- semaphores (RR 10.2.4) and parallel clauses (spec 4.2, 4.3): the constituents of a PAR clause are fibers of the
        main thread (rt/c/pa68par.c, R1), switched at a DOWN that would halt; a DOWN nothing can raise is the deadlock failure ---- */
extern void pa_x_sema_wait(pa_int *cell, int64_t node);   /* DOWN: halts the running fiber while the level is 0, then decrements */
extern void pa_x_sema_signal(pa_int *cell);                /* UP: increments and wakes the fibers halted on the semaphore */
extern void pa_x_block_begin(void);                        /* before a call of a C function that may wait (NEST BLOCKING C): the thread is no active worker for the call */
extern void pa_x_block_end(void);                          /* behind it: a collection that runs is waited out */
static void pa_h_blocking_begin(void) { pa_x_block_begin(); }
static void pa_h_blocking_end(void) { pa_x_block_end(); }
/* ---- (X215) callbacks: a routine handed to a C function is a C function pointer through a trampoline (spec/foreign_interface.md
        4.4, D120; rt/c/pa68par.c).  A stub of the runtime's pages (rt/c/pa68ffi.c) leads to the adapter the compiler writes for
        the routine's signature, with the record in r10 (native) or, through pa_cb_bridge, in pa_cb_current (the C path).  The
        adapter opens a boundary around the routine's call: a jump or a failure that would leave through the C frames lands
        there and waits for the call's return (pa_cb_pend is then nonzero: every call of a C function tests it behind
        its return and resumes the outcome).  Offsets are read by the native adapter: keep them ---- */
typedef struct pa_cb_record {
  pa_proc routine;           /* 0: the routine value (fn, env, scope) */
  void *adapter;             /* 24: the adapter of its signature */
  unsigned char pending[16]; /* 32: what C gets while an outcome waits for the call's return, as C has it (D120) */
  int32_t state, owner_worker;   /* 48: 0 free, 1 for a call, 2 durable; a call's: the worker that made it (-1 the main thread) */
  void *stub;                /* 56: its C function pointer */
  struct pa_cb_record *next; /* 64: on its thread's free list */
  void *owner_fiber, *owner_task;   /* 72, 80: a call's: the fiber and the task that made it, which alone may call it (spec 4.4) */
  int64_t wbase, wstore;     /* 88, 96: (durable) the witness of the routine's environ (D74's rule: pa_x_event_witness) */
  int64_t node;              /* 104: (durable) where the trampoline was made, for a failure at a call of it */
  int32_t pure, holds;       /* 112: (durable) whether the routine is pure: a task may call it back; 116: requests of threads the
                                runtime does not know that wait or run with it (the second review's F3: it is not given out again) */
} pa_cb_record;
typedef struct pa_cb_bound {
  struct pa_cb_bound *prev;  /* 0 */
  void *sp, *bp, *landing;   /* 8, 16, 24: where a native adapter goes on when an outcome lands at it */
  int64_t age;               /* 32: a fresh environ: the scope of the names C gives the callback */
  int32_t kind, pushed;      /* 40, 44: 0 a native adapter, 1 one through C (jb); whether the boundary is open */
  void *jb[5];               /* 48: the C path's __builtin_setjmp */
  char *ds_top; void *frame_top; void *group; void *task; void *fiber;   /* 88: the state a landing restores, whose boundary it is */
  int32_t unparked, doom;    /* 128, 132: (doom) the callback fails at once: 1 its environ has ended, 2 an impure routine in a task */
  struct pa_cb_record *rec;  /* 136: the trampoline's record */
  void *helper;              /* 144: (X215d) the helper thread the callback came home from (a constituent's call marked BLOCKING), NULL
                                none: the fiber goes back to it behind the callback.  The native adapter keeps 160 bytes for a boundary */
  int32_t c_call, held;      /* 152: (X267) the call of the C function that called back: none runs while the routine does */
} pa_cb_bound;
PA_TLS(int32_t pa_c_call, = 0)                  /* (X267) the C function that runs in the thread, by the node of its call, 0 none: stored before
                                                   every call of a C function and cleared behind it, read by the handler of a fault alone */
PA_TLS(pa_cb_record *pa_cb_current, = NULL)     /* the record of the stub the C path's bridge came through */
PA_TLS(int32_t pa_cb_pend, = 0)                 /* an outcome waits for the return of a call of a C function */
extern void pa_cb_bridge(void);
extern void *pa_x_cb_for_call(const pa_proc *routine, void *adapter, int32_t bridged, const void *pending, int64_t size);
extern void pa_x_cb_end(void *stub);
extern int32_t pa_x_cb_enter(pa_cb_record *rec, pa_cb_bound *b);   /* 0: call the routine; 1: yield the pending value */
extern void pa_x_cb_leave(pa_cb_bound *b);
extern void pa_x_cb_resume(void);                 /* behind a call of a C function, where pa_cb_pend is set */
extern void *pa_x_cb_durable(const pa_proc *routine, void *adapter, int32_t flags, const void *pending, int64_t size, int64_t node);   /* (X215c) flags: 1 bridged, 4 pure */
extern void pa_x_cb_release(uint64_t stub, int64_t node);
extern void pa_x_cb_doom(pa_cb_bound *b) __attribute__((noreturn));   /* the failure b->doom names, at the callback's boundary */
extern int32_t pa_x_cb_request(void (*run)(void *), void *arg);   /* (X215d) a thread the runtime does not know: the main thread runs it (rt/c/pa68ffi.c); 0 where it was answered without running */
extern int32_t pa_x_cb_ask(pa_cb_record *rec, void (*run)(void *), void *arg);   /* the same, the record held meanwhile (the second review's F3) */
extern void pa_x_cb_texts(const void *const *told, int64_t n);   /* (X297) whose text a routine that C may be given stands in: three words each (rt/c/pa68par.c, "whose text C calls") */
extern int64_t pa_x_cb_served(pa_cb_record *rec);   /* (X215d) on the main thread, for such a request: the names' scope, a fresh age */
/* an item of the platform record (X96): read from the system once a process, rt/c/pa68platform.c */
extern int64_t pa68_platform_item(int64_t k);
static pa_int pa_h_platform_item(pa_int k) { return pa68_platform_item(k); }
/* (X170c) the runtime's vector kernels (rt/c/pa68simd.c), for the library's whole-row work (rt/lib: PARALLEL's sums, ROWS's
   element-wise operations, TEXTS's searches and counts of one character).  Each helper yields what the library's own
   loop yields, or declines: a sum or a search through its name (0), an element-wise operation with a row without
   elements; the library then runs its loop, which fails or not as the check set says, at its element.  A kernel
   takes the elements as they lie (a sum or a search any stride, an element-wise operation unit strides only). */
extern int pa_x_vec_real_op(int level, int op, const double *a, const double *b, double s, double *r, size_t n);
extern int pa_x_vec_int_op(int level, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
extern int pa_x_vec_convert(int level, int op, const void *a, void *r, size_t n);
extern double pa_x_vec_sum_real(int level, const double *x, int64_t st, size_t n, int *ok);
extern int64_t pa_x_vec_sum_int(int level, const int64_t *x, int64_t st, size_t n, int *ok);
extern int64_t pa_x_vec_find_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
extern int64_t pa_x_vec_find_last_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
extern int64_t pa_x_vec_count_char(int level, const uint32_t *s, int64_t st, size_t n, uint32_t c);
extern int pa_x_vec_real_op_c(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n);
extern int pa_x_vec_int_op_c(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
extern double pa_x_vec_sum_real_c(int level, int checks, const double *x, int64_t st, size_t n, int *ok);
extern int64_t pa_x_vec_sum_int_c(int level, int checks, const int64_t *x, int64_t st, size_t n, int *ok);
extern int pa_x_pool_workers(void);
/* the program's check set as the kernels take it (rt/c/pa68simd.c: what the library's loop would fail on; where a check
   is off, a wrapped integer or an infinity is the loop's own result, and the call is taken; the review of X170, F7) */
/* (X222) the helpers that take the checks are given the node of their hole (with the key of an object compiled for linking):
   the checks of the code whose hole it is, a module's compiled for itself in its own object */
#define PA_VEC_CHECKS ((PA_CHECK_OVERFLOW ? 2 : 0) | (PA_CHECK_REAL ? 4 : 0))
/* an element-wise operation of a long row at many workers goes to the parallel loop of ROWS (the helper declines it):
   its workers make the result's fresh pages and their elements at once, where one kernel alone was as fast at a
   million elements at eight workers, 1.2 times slower at sixteen, 1.6 and 2.6 times at four million (at 524 288
   elements it was 1.5 times faster at both; doc/libraries/inside.md, "The runtime's vector kernels") */
/* whether an element-wise operation of ROWS goes to a kernel alone rather than to the library's parallel loop: a row of
   at most 2^15 elements always, of at most 2^19 at two to four workers, any row at one worker (measured: at five
   workers and more a longer row through C, at four a row of a million elements, is done faster by the loop's tasks,
   which take fresh storage side by side; plan/scratch/x170/bench/table_pol.py; tests/tools/simd-check.py's program
   "policy" holds the same rule) */
enum { PA_VEC_ALONE_ANY = 1 << 15, PA_VEC_ALONE_FEW = 1 << 19, PA_VEC_FEW_WORKERS = 4 };
static int pa_vec_alone(int64_t n) {
  if (n <= PA_VEC_ALONE_ANY) return 1;
  int w = pa_x_pool_workers(); return w <= 1 || (w <= PA_VEC_FEW_WORKERS && n <= PA_VEC_ALONE_FEW);
}
extern void pa_x_vec_declined(void);
/* the row without elements of a declined call: _empty where the kernel declined (it counted itself), _none where the
   helper declined before a kernel saw the row (counted here: PA68_VEC_VERBOSE) */
static pa_row1 pa_vec_empty(size_t es) { pa_row1 r; r.data = (char *)pa_heap_raw(1); r.off = 0; r.lw[0] = 1; r.up[0] = 0; r.st[0] = (int64_t)es; return r; }
static pa_row1 pa_vec_none(size_t es) { pa_x_vec_declined(); pa_row1 r; r.data = (char *)pa_heap_raw(1); r.off = 0; r.lw[0] = 1; r.up[0] = 0; r.st[0] = (int64_t)es; return r; }
static pa_row1 pa_vec_made(char *data, pa_row1 a, size_t es) { pa_row1 r; r.data = data; r.off = 0; r.lw[0] = a.lw[0]; r.up[0] = a.up[0]; r.st[0] = (int64_t)es; return r; }
/* the sums take the elements lo to hi of the row as it is (an index range, not a trim: X83 lends a caller's row
   variable to PARALLEL's sum where nothing but subscripts and the kernels read it; the review of X170, F2); a range that
   is no part of the row's bounds is declined, and no number is formed beside the bounds (lo - lw and hi - lo are taken
   inside them) */
static int pa_vec_range(pa_row1 a, pa_int lo, pa_int hi, int64_t *n, const char **at) {
  if (hi < lo || lo < a.lw[0] || hi > a.up[0]) return 0;
  *n = pa_elems(lo, hi); *at = a.data + a.off + (lo - a.lw[0]) * a.st[0]; return 1;
}
static pa_real pa_h_vec_sum_real(pa_row1 a, pa_int lo, pa_int hi, pa_ref ok, int64_t node) {
  int64_t n = 0; const char *at = 0; int good = 0; double s = 0.0;
  if (pa_vec_range(a, lo, hi, &n, &at) && n > 0 && a.st[0] % 8 == 0) s = pa_x_vec_sum_real_c(-1, PA_VEC_CHECKS, (const double *)at, a.st[0] / 8, (size_t)n, &good);
  *(pa_int *)ok.p = good; return s;
}
static pa_int pa_h_vec_sum_int(pa_row1 a, pa_int lo, pa_int hi, pa_ref ok, int64_t node) {
  int64_t n = 0; const char *at = 0; int good = 0; int64_t s = 0;
  if (pa_vec_range(a, lo, hi, &n, &at) && n > 0 && a.st[0] % 8 == 0) s = pa_x_vec_sum_int_c(-1, PA_VEC_CHECKS, (const int64_t *)at, a.st[0] / 8, (size_t)n, &good);
  *(pa_int *)ok.p = good; return s;
}
/* (the review of X170, F7) an element-wise operation yields the result row with how many of its first elements the kernel
   has done (done, through its name): all where it is taken, 0 where the helper or the kernel declined at once, else the
   first element of the chunk the library's loop must do; the loop takes those and does the rest (rt/lib/rows.a68) */
extern int64_t pa_x_vec_real_op_d(int level, int checks, int op, const double *a, const double *b, double s, double *r, size_t n);
extern int64_t pa_x_vec_int_op_d(int level, int checks, int op, const int64_t *a, const int64_t *b, int64_t s, int64_t *r, size_t n);
extern int64_t pa_x_vec_convert_d(int level, int op, const double *a, int64_t *r, size_t n);
static pa_row1 pa_vec_part(char *out, pa_row1 a, int64_t done, pa_ref d) {
  *(pa_int *)d.p = done; if (done == 0) return pa_vec_empty(8); return pa_vec_made(out, a, 8);
}
static pa_row1 pa_h_vec_real_rows(pa_int op, pa_row1 a, pa_row1 b, pa_ref d, int64_t node) {
  int64_t n = pa_elems(a.lw[0], a.up[0]); *(pa_int *)d.p = 0;
  if (n <= 0 || pa_elems(b.lw[0], b.up[0]) < n || a.st[0] != 8 || b.st[0] != 8 || !pa_vec_alone(n)) return pa_vec_none(8);
  char *out = (char *)pa_heap_raw((size_t)n * 8);
  return pa_vec_part(out, a, pa_x_vec_real_op_d(-1, PA_VEC_CHECKS, (int)op, (const double *)(a.data + a.off), (const double *)(b.data + b.off), 0.0, (double *)out, (size_t)n), d);
}
static pa_row1 pa_h_vec_real_scalar(pa_int op, pa_row1 a, pa_real s, pa_ref d, int64_t node) {
  int64_t n = pa_elems(a.lw[0], a.up[0]); *(pa_int *)d.p = 0;
  if (n <= 0 || a.st[0] != 8 || !pa_vec_alone(n)) return pa_vec_none(8);
  char *out = (char *)pa_heap_raw((size_t)n * 8);
  return pa_vec_part(out, a, pa_x_vec_real_op_d(-1, PA_VEC_CHECKS, (int)op, (const double *)(a.data + a.off), (const double *)0, s, (double *)out, (size_t)n), d);
}
static pa_row1 pa_h_vec_real_monadic(pa_int op, pa_row1 a, pa_ref d, int64_t node) { return pa_h_vec_real_scalar(op, a, 0.0, d, node); }
static pa_row1 pa_h_vec_int_rows(pa_int op, pa_row1 a, pa_row1 b, pa_ref d, int64_t node) {
  int64_t n = pa_elems(a.lw[0], a.up[0]); *(pa_int *)d.p = 0;
  if (n <= 0 || pa_elems(b.lw[0], b.up[0]) < n || a.st[0] != 8 || b.st[0] != 8 || !pa_vec_alone(n)) return pa_vec_none(8);
  char *out = (char *)pa_heap_raw((size_t)n * 8);
  return pa_vec_part(out, a, pa_x_vec_int_op_d(-1, PA_VEC_CHECKS, (int)op, (const int64_t *)(a.data + a.off), (const int64_t *)(b.data + b.off), 0, (int64_t *)out, (size_t)n), d);
}
static pa_row1 pa_h_vec_int_scalar(pa_int op, pa_row1 a, pa_int s, pa_ref d, int64_t node) {
  int64_t n = pa_elems(a.lw[0], a.up[0]); *(pa_int *)d.p = 0;
  if (n <= 0 || a.st[0] != 8 || !pa_vec_alone(n)) return pa_vec_none(8);
  char *out = (char *)pa_heap_raw((size_t)n * 8);
  return pa_vec_part(out, a, pa_x_vec_int_op_d(-1, PA_VEC_CHECKS, (int)op, (const int64_t *)(a.data + a.off), (const int64_t *)0, s, (int64_t *)out, (size_t)n), d);
}
static pa_row1 pa_h_vec_int_monadic(pa_int op, pa_row1 a, pa_ref d, int64_t node) { return pa_h_vec_int_scalar(op, a, 0, d, node); }
static pa_row1 pa_h_vec_widen(pa_row1 a) {
  int64_t n = pa_elems(a.lw[0], a.up[0]);
  if (n <= 0 || a.st[0] != 8 || !pa_vec_alone(n)) return pa_vec_none(8);
  char *out = (char *)pa_heap_raw((size_t)n * 8); pa_x_vec_convert(-1, 1, a.data + a.off, out, (size_t)n);
  return pa_vec_made(out, a, 8);
}
static pa_row1 pa_h_vec_real_to_int(pa_int op, pa_row1 a, pa_ref d) {
  int64_t n = pa_elems(a.lw[0], a.up[0]); *(pa_int *)d.p = 0;
  if (n <= 0 || a.st[0] != 8 || !pa_vec_alone(n)) return pa_vec_none(8);
  char *out = (char *)pa_heap_raw((size_t)n * 8);
  return pa_vec_part(out, a, pa_x_vec_convert_d(-1, (int)op + 1, (const double *)(a.data + a.off), (int64_t *)out, (size_t)n), d);
}
static pa_int pa_h_vec_find_char(pa_row1 s, pa_char c, pa_ref ok) {
  int64_t n = pa_elems(s.lw[0], s.up[0]);
  if (n <= 0 || s.st[0] % 4 != 0) { *(pa_int *)ok.p = 0; return 0; }
  *(pa_int *)ok.p = 1; return s.lw[0] + pa_x_vec_find_char(-1, (const uint32_t *)(s.data + s.off), s.st[0] / 4, (size_t)n, c);
}
static pa_int pa_h_vec_find_last_char(pa_row1 s, pa_char c, pa_ref ok) {
  int64_t n = pa_elems(s.lw[0], s.up[0]);
  if (n <= 0 || s.st[0] % 4 != 0) { *(pa_int *)ok.p = 0; return 0; }
  *(pa_int *)ok.p = 1; return s.lw[0] + pa_x_vec_find_last_char(-1, (const uint32_t *)(s.data + s.off), s.st[0] / 4, (size_t)n, c);
}
static pa_int pa_h_vec_count_char(pa_row1 s, pa_char c, pa_ref ok) {
  int64_t n = pa_elems(s.lw[0], s.up[0]);
  if (n <= 0 || s.st[0] % 4 != 0) { *(pa_int *)ok.p = 0; return 0; }
  *(pa_int *)ok.p = 1; return pa_x_vec_count_char(-1, (const uint32_t *)(s.data + s.off), s.st[0] / 4, (size_t)n, c);
}
/* (X172d) the offer to a device (rt/c/pa68vec.c, pa_x_vec_offer; plan/x172_design.md 7): the library's whole-row work given to
   the layer of devices where one is ready, a row without elements where none did it (the library's text does it).  The
   layer is named weakly: it is in a program only with a table of sites, and only it raises pa_vec_on (vec ready: a device
   is ready and the row has elements, an expression of the emitters).  kind 1 REAL, 2 INT, 3 WIDEN, 4 ENTIER and ROUND;
   op ROWS's code, 21 a sum (a row of one element) */
extern int64_t pa_x_vec_offer(int kind, int op, int checks, const char *a, const char *b, double s, int64_t si, int64_t n, char **out) __attribute__((weak));
extern uint8_t pa_vec_on;
static pa_row1 pa_vec_offered(int kind, int op, pa_row1 a, pa_row1 b, double s, int64_t si, int64_t node) {
  int64_t n = pa_elems(a.lw[0], a.up[0]); char *out = 0;
  int two = (kind == 1 || kind == 2) && op >= 1 && op <= 4;
  if (!pa_vec_on || !pa_x_vec_offer || n <= 0 || a.st[0] != 8 || (two && (pa_elems(b.lw[0], b.up[0]) < n || b.st[0] != 8))) return pa_vec_empty(8);
  if (!pa_x_vec_offer(kind, op, PA_VEC_CHECKS, a.data + a.off, two ? b.data + b.off : 0, s, si, n, &out)) return pa_vec_empty(8);
  if (op == 21) { pa_row1 r; r.data = out; r.off = 0; r.lw[0] = 1; r.up[0] = 1; r.st[0] = 8; return r; }
  return pa_vec_made(out, a, 8);
}
static pa_row1 pa_h_vec_offer_real(pa_int op, pa_row1 a, pa_row1 b, pa_real s, int64_t node) { return pa_vec_offered(1, (int)op, a, b, s, 0, node); }
static pa_row1 pa_h_vec_offer_int(pa_int op, pa_row1 a, pa_row1 b, pa_int s, int64_t node) { return pa_vec_offered(2, (int)op, a, b, 0.0, s, node); }
static pa_row1 pa_h_vec_offer_widen(pa_row1 a, int64_t node) { return pa_vec_offered(3, 0, a, a, 0.0, 0, node); }
static pa_row1 pa_h_vec_offer_entier(pa_int op, pa_row1 a, int64_t node) { return pa_vec_offered(4, (int)op, a, a, 0.0, 0, node); }
extern void pa_x_par(int64_t n, void (*const *routines)(pa_frame *), pa_frame *link, int64_t node);   /* the clause: n constituents run as fibers, in index order at blocking points */
extern void pa_x_jump(void *jb, void *frame, int label);   /* a jump to a label of the routine owning frame: terminates the constituents it leaves (RR 5.4.4), then longjmp */
extern void pa_x_jump_at(void *jb, void *frame, int label, int64_t node, int64_t rnode);   /* (X242) the program's jumps: judged first (rt/c/pa68par.c), then pa_x_jump; rnode: the routine the jump stands in */
extern int pa_x_fiber_roots(int k, void **frame_top, char **ds_base, char **ds_top);   /* the kth suspended fiber's frame chain and data stack for the collector; 0 beyond */
static pa_ref pa_sema_level(pa_int n) { pa_int *cell = (pa_int *)pa_heap_raw(sizeof(pa_int)); *cell = n; pa_ref r; r.p = cell; r.env = 0; return r; }
static void pa_sema_up(pa_ref f, int64_t node) { pa_check_nil(f, node, "UP of NIL"); pa_x_sema_signal((pa_int *)f.p); }
static void pa_sema_down(pa_ref f, int64_t node) { pa_check_nil(f, node, "DOWN of NIL"); pa_x_sema_wait((pa_int *)f.p, node); }
static pa_int pa_sema_value(pa_ref f, int64_t node) { pa_check_nil(f, node, "LEVEL of NIL"); return *(pa_int *)f.p; }   /* (a semaphore nobody gave a level has no name of one) */

/* ---- strings (slice S, plan/s_design.md): s +:= t appends in place while the name's element storage has room.  A flexible
        name owns its storage (values are copied out of it and into it; the other descriptors over it are transient names, RR
        2.1.3.2), so growing it in place is unobservable; the capacity is the block's class size.  The result keeps the
        bounds s + t would have: in place only from lower bound 1, with contiguous storage at the block start ---- */
static pa_ref pa_string_append_chars(pa_ref name, const pa_char *src, int64_t m, int64_t node) {
  pa_check_nil(name, node, "assignation to NIL");
  pa_row1 *d = (pa_row1 *)name.p; int64_t n = pa_elems(d->lw[0], d->up[0]);
  size_t need = (size_t)(n + m) * sizeof(pa_char);
  if (m > 0 && d->off == 0 && d->lw[0] == 1 && d->st[0] == (int64_t)sizeof(pa_char) && d->data != NULL && pa68_gc_capacity(d->data) >= need) {
    memmove(d->data + (size_t)n * sizeof(pa_char), src, (size_t)m * sizeof(pa_char)); d->up[0] = n + m;
  } else {
    size_t cap = need * 2 < 64 ? 64 : need * 2;
    char *p = (char *)pa_heap_raw(cap);
    for (int64_t k = 0; k < n; k++) *(pa_char *)(p + (size_t)k * sizeof(pa_char)) = *(const pa_char *)(d->data + d->off + k * d->st[0]);
    if (m > 0) memmove(p + (size_t)n * sizeof(pa_char), src, (size_t)m * sizeof(pa_char));
    d->data = p; d->off = 0; d->lw[0] = 1; d->up[0] = n + m; d->st[0] = (int64_t)sizeof(pa_char);
  }
  return name;
}
static pa_ref pa_string_append(pa_ref name, pa_row1 t, int64_t node) {
  int64_t m = pa_elems(t.lw[0], t.up[0]);
  if (m <= 0 || t.st[0] == (int64_t)sizeof(pa_char)) return pa_string_append_chars(name, (const pa_char *)(t.data + t.off), m, node);
  char *mark = pa_ds_top; pa_char *tmp = (pa_char *)pa_ds_alloc((size_t)m * sizeof(pa_char));   /* a strided operand, made contiguous */
  for (int64_t k = 0; k < m; k++) tmp[k] = *(const pa_char *)(t.data + t.off + k * t.st[0]);
  pa_ref r = pa_string_append_chars(name, tmp, m, node); pa_ds_top = mark; return r;
}
static pa_ref pa_string_append_char(pa_ref name, pa_char c, int64_t node) { return pa_string_append_chars(name, &c, 1, node); }

/* ---- futures: the C backend's spellings (the native backend calls pa_n_new_fut and pa_x_await_run) ---- */
static pa_fut *pa_new_fut(void (*run)(pa_fut *), pa_frame *env, void *args, int64_t scope, int64_t node) { return pa_x_async(run, env, args, scope, node); }
static void pa_await_run(pa_fut *f, int64_t node) { pa_x_await(f, node); }

/* ---- program start ---- */
static void pa_init(void) {
#if UINTPTR_MAX > 0xffffffffu
  size_t ds = (size_t)1 << 30;   /* the data stack: 1 GB of lazily mapped zero pages */
#else
  size_t ds = (size_t)1 << 28;   /* (W1) a 32-bit address space (WebAssembly): 256 MiB of its 4 GiB */
#endif
  pa_ds_base = (char *)pa68_sys_alloc_zeroed(ds); pa_ds_top = pa_ds_base; pa_ds_limit = pa_ds_base + ds;
  pa68_gc_init(); pa68_gc_root_range(&pa_open_fds, sizeof pa_open_fds);   /* the collector's roots inside the runtime: the table of the descriptors */
  pa_x_pool_init();
}
