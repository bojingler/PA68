/* pa68vec.h - the layer of devices (plan/x172_design.md; spec/vec.md): what its C texts share.  Not part of pa68rt.h,
   which the C backend writes into every program: a program's C text declares the record of a site itself, and only
   where it has vector generators (X172b). */
#ifndef PA68VEC_H
#define PA68VEC_H
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>
#include <pthread.h>
#include <time.h>
#include <sys/prctl.h>
/* the record of a vector generator in its unit's table of sites (format 1; plan/x172_design.md 5.1).  A table is
   pa_vecsites_U of its object: record 0 is the header (site 0, the number of sites in `node`), record k the site k.  A
   field that is not known is PA_VEC_UNKNOWN (a bound PA_VEC_UNKNOWN_BOUND).  Both emitters write it: natively in the
   read-only data, through C as a static const array (src/backend/amdsysv.a68, cgen.a68; the layout is asserted in
   pa68vec.c).  (X177a) Format 2: the pass VECSITES (src/ir/vecsites.a68) fills consumers (the number of consumer records,
   pa_vecuse, at `consumer`), host_writes and host_reads (0 none, 1 only before the first consumer, 2 after a consumer,
   -1 unknown) and escapes (bits: 1 stored, 2 an unknown routine, 4 C, 8 yielded, 16 a use the pass does not know,
   32 a slot that code compiled apart may read: a later input of a session, another object); format 1 has them unknown, any other format is read as no data.
   (V7a) Format 3, written where a consumer of a unit's sites is the body of a DPAR FOR (or a unit of a DPAR), is format 2
   and more: such a consumer's `what` is what the compiler's predicate (src/ir/devsubset.a68) says of the body
   (PA_VECBODY_...: 0 where it is not eligible, or where one place holds several bodies), its `op` the body's profile,
   1 up, among the header's (0: none); the header's `consumers` is the number of profiles and its `consumer` points at
   them (pa_vecprofile).  The runtime reads format 3 as format 2 and more: a consumer that is an eligible body counts as
   an offer where the device that places runs bodies (pa_sched_bodies, V7b) */
#define PA_VECSITE_FORMAT 3
#define PA_VECBODY_ELIGIBLE 1   /* a device can run the body (plan/vec/v7_design.md 2) */
#define PA_VECBODY_BINARY64 2   /* it needs binary64 */
#define PA_VECBODY_BINARY32 4   /* it needs binary32 */
#define PA_VECBODY_PTX 8        /* the executable holds its PTX text (V7d) */
#define PA_VECBODY_OPENCLC 16   /* and its OpenCL C text (V7c) */
typedef struct pa_vecprofile {   /* (V7a) one pass through a body's routine: a mix of operations, not a cost */
  int32_t read_bytes, written_bytes;            /* the elements of captured rows read, the result's element written */
  int32_t binary64, binary32, integer;          /* operations by class */
  int32_t conversions, branches, flags;         /* widenings and conversions; comparisons and branches; 1: a loop of its own, and doubled (V8b)
                                                   the operations of integers that a device does beyond the host's: PA_VECPROF_EMULATED */
} pa_vecprofile;
#define PA_VECPROF_EMULATED(p) ((p)->flags >> 1)
/* (V7b) the entry of an eligible body (plan/vec/v7_design.md 3.4): written by the native emitter beside the loop where the
   program is compiled with --vec (a list but none), in .data.rel.ro; pa_x_dpar_for_dev and pa_x_vec_new_row_d get it.
   The capture table says, for every value the body captures, where it lies in the argument record of a chunk (the
   record args_record of src/backend/amdsysv.a68 lays out: an int32, then each value at its alignment), its kind (1 an
   integer, 2 bits, 3 a truth value, 4 a character, 5 binary64, 6 binary32; 0 a value no device holds, which the body
   never loads), the bytes of a scalar or of a row's element, and a row's dimensions (0 for a scalar) */
typedef struct pa_vecfield { int32_t offset, kind, width, dims; } pa_vecfield;
typedef struct pa_vecbody {
  int32_t format, nfields;             /* 2 (V8a: the texts' kernels take the marks; 1 before); the captures */
  int64_t node;                        /* the loop's position */
  const char *ptx, *openclc;           /* the texts: NULL where not written (V7c, V7d) */
  int64_t ptx_bytes, openclc_bytes;
  int32_t needs, result_kind;          /* PA_VECNEED_...; the kind of the result's elements */
  int32_t result_bytes, record_bytes;  /* the bytes of an element of the result; of the argument record */
  const pa_vecfield *field;            /* the capture table */
  const pa_vecprofile *profile;        /* one pass through the body (5.1) */
  const char *layer;                   /* pa_vec_layer: the entry brings the layer into the link */
} pa_vecbody;
#define PA_VECBODY_FORMAT 2
/* what a body needs of a device (pa_vecbody, pa_vecroutine: needs; written from src/ir/devsubset.a68), each a capability that is verified:
   a format, and its correctly rounded square root, which no operation of the library tries */
#define PA_VECNEED_BINARY64 1
#define PA_VECNEED_BINARY32 2   /* its denormals, its quotients, what is rounded to it from binary64 and from integers, and a product and a sum rounded apart */
#define PA_VECNEED_SQRT64 4
#define PA_VECNEED_SQRT32 8
/* (V8g; rt/c/pa68vec_hand.c) a body whose texts have marks (format 3): it calls routines that its loop is handed, or reads values of
   frames further out.  call: for each call the place of the routine value (in the record; -1 - n: n bytes into the text's own part of the
   longer record), the number of operands, a pair
   (kind, width) for each and one for the value.  A value read of a frame: `up` static links from the text's own frame, `at` bytes
   in that frame, or at base + at where the frame is static; offset: in the text's part of the longer record */
#define PA_VECBODY_PARTS 3
/* the entry that comes of it.  Only its texts can run: the loop's own machine code reaches what its routines read through a frame, and a launch
   that was given up may outlive that frame, so no device runs such a loop by the program's code (the sim's host form) */
#define PA_VECBODY_TOGETHER 4
typedef struct pa_vecread { const char *base; int32_t up, at, offset, kind, width, dims; } pa_vecread;
typedef struct pa_vecbody3 { pa_vecbody b; int32_t ncalls, nouter; int64_t outer_bytes; const int32_t *call; const pa_vecread *outer; } pa_vecbody3;
/* a pure routine that the program uses as a value, by the address of its code.  reason 0: it has texts, in parts; else why it has none,
   in words.  sig: a pair for each parameter and one for the value; checks are written into its text */
#define PA_VECROUTINE_FORMAT 1
typedef struct pa_vecroutine {
  const void *fn; int64_t node; const char *name, *why;
  int32_t format, reason, needs, nparams;
  const int32_t *sig; const pa_vecread *read; int64_t nreads, outer_bytes, ncalls; const int32_t *call;
  const char *ptx, *openclc; const pa_vecprofile *profile;
} pa_vecroutine;
void pa_x_vec_routines(const pa_vecroutine *r, int64_t n);
const pa_vecbody *pa_x_vec_hand(void *a, const pa_vecbody *dev, char *room, size_t bytes);   /* (a: pa_dpar_for_args) */
const pa_vecbody *pa_vec_hand(void *a, const pa_vecbody *dev, char *room, size_t bytes, int counted);
void pa_vec_hand_report(void (*say)(const char *line));
const void *pa_vec_hand_body(const pa_vecbody *e);   /* (V8h) the loop of an entry that was put together: the same for every list of routines */
#define PA_VEC_HAND_ROOM 8192   /* the longer record at most */
#define PA_VECBODY_FIELDS 64           /* the captures a launch takes (more: the host runs the body) */
/* (V8a) the marks of a body's launch: where the device tells which iterations it would not give.  A block of the device's
   memory: a head of four words of 32 bits (how many iterations were marked; the least of them, counted from the launch's first
   and divided by (n >> 32) + 1; the room for them; nothing), and behind it as many marked iterations as there is room for,
   64 bits each, in the order in which they were met.  An iteration that finds no room ends its work-item: what it leaves lies
   behind the least mark, where the host then computes everything.  The text's flag word says whether anything was marked */
#define PA_VECBODY_MARKS 8190
#define PA_VECBODY_MARK_HEAD 16        /* bytes */
#define PA_VECBODY_MARK_BYTES (PA_VECBODY_MARK_HEAD + 8 * PA_VECBODY_MARKS)
#define PA_VECBODY_FRESH { 0u, 0xffffffffu, PA_VECBODY_MARKS, 0u }   /* the head before a launch */
/* (V7b) what a launch of a body carries (skeleton PA_VEC_BODY): the chunk routine and its static link, the argument
   record, the iterations first..last with the control of the first and the step, the result's elements, the entry, and
   for each capture the element range of a row the device reads (0 bytes for a scalar or a row without elements) */
typedef struct pa_vec_body_run {
  void (*run)(void *task); void *env; const char *args;
  int64_t first, last, control, by; char *results; int64_t es;
  const pa_vecbody *dev;
  const char *lo[PA_VECBODY_FIELDS]; int64_t bytes[PA_VECBODY_FIELDS];
  int32_t copied;                 /* (V7c) memory of the device's own: the rows, the record and the result's part are the launch's
                                     buffers l->a, l->b, l->r (the rows packed, the record's data fields their offsets); (V7d) for a
                                     device that takes PTX in shared memory l->a is the least of the rows' elements (the data fields
                                     offsets from it), l->b the record's buffer, l->r the result's part where it lies */
  int64_t rows_bytes;             /* (V7c) the bytes of the packed rows */
} pa_vec_body_run;
/* (V7b) the pool's runner of a body on a thread that is no worker (the sim's host form): the iterations first..last of
   the chunk routine, with polls that do nothing (no collection waits for this thread, and it takes part in none), a data
   stack of data_stack bytes (0: a worker's, 1 GiB) and every failure caught: an iteration's, the end of the data stack,
   the end of the thread's machine stack (the review of V7b, F1: nothing on the device thread ends the program); 0 done,
   1 an iteration failed or a stack ended (*failed_at: the iteration it was at), -1 not run (no data stack) */
int pa_x_device_run(void (*run)(void *task), void *env, const char *args, int64_t first, int64_t last, int64_t control, int64_t by,
                    char *results, int64_t es, int64_t *failed_at, int64_t data_stack);
#define PA_DEVICE_STACK ((size_t)256 << 20)   /* (V7b) the machine stack of a thread that runs bodies: a worker's */
typedef struct pa_vecuse {
  int32_t kind, what, op, access;   /* 1 an offer of the library's whole-row work, 2 the body of a DPAR FOR; the offer's hole (1 real, 2 int,
                                       3 widen, 4 entier); its operation's code (-1 not a constant there); 1 read */
  int32_t shared, depth;            /* the loops of the generator's routine that hold the consumer and the generator, and the
                                       consumer's loop depth (-1 unknown: no position) */
  int64_t node;                     /* its position (pa_x_pos), 0 none */
} pa_vecuse;
#define PA_VEC_UNKNOWN (-1)
#define PA_VEC_UNKNOWN_BOUND INT64_MIN
typedef struct pa_vecsite {
  int32_t format, site;     /* PA_VECSITE_FORMAT; k */
  int64_t node;             /* the generator's position (pa_x_pos); the header: the number of sites */
  const void *desc;         /* the generated mode's descriptor natively; NULL through C, which writes none */
  int64_t elem_bytes;       /* the bytes of an element of the outermost row, or of the referent, where they may be placed; 0: none */
  int32_t dims, loop_depth; /* the dimensions of the outermost row (0: no row); the backward branches around it in its routine */
  int64_t bounds[8];        /* lower and upper bound of dimensions 1 to 4 where constant */
  int32_t consumers, host_writes, escapes, host_reads;
  const pa_vecuse *consumer;
} pa_vecsite;
extern uint8_t pa_vec_on;   /* a device is attached and ready (X172c); 0: VEC is HEAP.  Defined in pa68par.c, which every
                               program links on both paths (the layer's object comes in only with a table of sites) */
/* (X172d) the granules of shared memory that lie on a device now, counted by the backends; 0: everything is at home.  Native
   code asks it before a C function is called (src/backend/amdsysv.a68, op_foreign; pa_x_block_begin for a call that may
   wait), and where it is not 0 calls pa_x_vec_home, which brings every granule home through the layer's hook: a system call
   given a page that lies on a device fails (EFAULT) where a real device's driver would move the page.  Through C nothing is
   ever away: such a program has no shared memory (it does not collect) */
extern _Atomic int32_t pa_vec_away;
extern void (*pa_vec_home_hook)(void);
void pa_x_vec_home(void);
extern const char pa_vec_layer[];   /* what the header of a table of sites names: it brings this object into the link */
void *pa_x_vec_d(const void *desc, size_t count, size_t elem_size, const pa_vecsite *site);   /* the native backend's */
void *pa_x_vec_c(size_t n, const pa_vecsite *site);                                         /* the C backend's, behind pa_vec_on */

/* ---- (X172c) the collector's domains, as the layer sees them (rt/sys/src/gc.rs; plan/x172_design.md 4.10) ---- */
typedef struct { void *(*map)(void *ctx, size_t bytes); int (*unmap)(void *ctx, void *p, size_t bytes); void (*fill)(void *ctx, void *p, int byte, size_t n); } pa_gc_domain_ops;
extern int32_t pa68_gc_domain_new(const pa_gc_domain_ops *ops, void *ctx, size_t first_arena, int32_t fresh_zero, size_t budget);
extern void pa68_gc_domain_budget(int32_t d, size_t bytes);
extern void *pa68_gc_alloc_in(int32_t d, size_t size, uintptr_t layout, size_t count);
extern void *pa68_gc_alloc_lying(int32_t d, size_t size, uintptr_t layout, size_t count, int32_t lying, int32_t *used);   /* (V9e) as it lies: not cleared */
extern const void *pa68_gc_next_lying(int32_t d, size_t size, int32_t *used);                                             /* (V9e) where the next block would lie */
/* (V9e) how a block of a shared domain was handed out: in memory nobody has used, cleared by the host (its pages are at home for that), or as it
   lies for a computation that writes every element of it: used before, or in memory nobody has used */
enum { PA_BLOCK_NEW = 0, PA_BLOCK_CLEARED = 1, PA_BLOCK_LIES = 2, PA_BLOCK_FRESH = 3 };
extern int32_t pa68_gc_domain_of(const void *p);
extern size_t pa68_gc_take_freed(int32_t d, uintptr_t *out, size_t max);
extern int32_t pa68_gc_block_storage(uintptr_t p, uintptr_t *out);   /* (X177c) the storage a block owns, out[0] and out[1]: 0 where p is no block's */
extern int32_t pa68_gc_freed_overflowed(int32_t d);
extern void pa68_gc_want(void);
extern void pa68_gc_domain_stats(int32_t d, int64_t *out);

/* ---- (X172c) what an entry of a backend yields (plan/x172_design.md 2.1): no entry raises a failure of the program;
   the layer decides what each means ---- */
#define PA_VEC_OK 0
#define PA_VEC_REFUSED 1   /* memory refused: a fallback, the device stays */
#define PA_VEC_BROKEN 2    /* the device is set aside for the run */
#define PA_VEC_LOST 3      /* the device is gone, with what it held */
#define PA_VEC_LATE 4      /* what was queued has not ended within the limit */
#define PA_VEC_NOT_TAKEN 5 /* (V7c) body_prepare: the driver does not take the body's text (the device stays) */

/* (X172d) a launch (plan/x172_design.md 2.3): a skeleton over the elements [from, to) with an element function of the
   catalogue, the library's operation, over operands where the device reads them (program addresses of its shared memory,
   or its own buffers), the check set, and what the device says back: the first element whose result it would not give
   (an integer that leaves the integers under the check, a real that is not finite under the check, a NaN: the host's
   text then does the computation whole and fails, or not, where it does) */
#define PA_VEC_MAP1 1         /* r[i] = f (a[i]) */
#define PA_VEC_MAP2 2         /* r[i] = f (a[i], b[i]) */
#define PA_VEC_MAP_SCALAR 3   /* r[i] = f (a[i], s), f (s, a[i]) */
#define PA_VEC_TREE_SUM 4     /* r[0] = the sum of a by PARALLEL's tree */
#define PA_VEC_BODY 5         /* (V7b) the body of a DPAR FOR loop over the iterations [from, to]: l->body */
#define PA_VEC_REAL 1         /* the kinds of element functions: REAL to REAL */
#define PA_VEC_INT 2          /* INT to INT */
#define PA_VEC_WIDEN 3        /* INT to REAL */
#define PA_VEC_ENTIER 4       /* REAL to INT (op 1 ENTIER, 2 ROUND) */
#define PA_VEC_SUM 21         /* the op of a sum (ROWS's codes are 1 to 12: rt/lib/rows.a68) */
#define PA_VEC_VERIFY32 30    /* (X176a; pa68vecverify.c only, never the layer) binary32 over [0, to): op 1 a / b, 2 a * b, 3 a * b + c, c being b read from its end;
                                 4 the square root of a, 5 that of a over binary64, 6 a REAL a and 7 an integer a
                                 rounded to binary32 (b is not read) */
#define PA_VEC_ROUNDS 31      /* (X176a; pa68vecverify.c only) si rounds an element of a chain over [0, to) into r: op 1 binary64, 2 int64, 3 conversions, 4 binary32 */
typedef struct pa_vec_launch {
  int skeleton, kind, op, checks;   /* checks: those at the place of the operation (bit 2 overflow, bit 4 the real check) */
  const void *a, *b; void *r;
  double s; int64_t si;
  int64_t from, to;
  void *out; const void *out_src; size_t out_n;   /* (memory of its own) where the result goes behind the work, and from where */
  int64_t failed;                   /* (the device's) the first element it would not give, -1 none */
  int64_t *marks, nmarks;           /* (V8a; a body's launch, where failed is not -1) the iterations it would not give, counted
                                       from the launch's first, rising (malloc's: the layer's from the wait on); nmarks -1:
                                       more than there was room for, and everything from `failed` on is the host's */
  int state;                        /* (the device's) 0 queued, 1 running, 2 ended: read with __atomic_load_n */
  long number;                      /* the layer's: the launches asked of the device are numbered (seen_to_end) */
  int left;                         /* (V9a) the backend's: the call was refused behind a kernel of the launch that the driver had taken,
                                       which may run still (the layer keeps everything as behind a late launch).  OpenCL's need not say it: a copy
                                       is queued before each of its launches, a loop's record at least */
  void *be;                         /* (X176a) the backend's own: a real device's events, flag word and buffers of the launch,
                                       from the launch to the wait that sees it end (or the device's detach); the sim's none */
  const pa_vec_body_run *body;      /* (V7b) a body's launch: what it runs (in the same block as the record) */
  double since;                     /* (X281) when the wait for it began (pa_vec_turn); 0 before the first look (a record is one launch's) */
  double modelled;                  /* (V8h) the simulated device's: the seconds that the launch and its iterations take by its record */
} pa_vec_launch;
/* (X315) the square root of binary32 by the processor's instruction.  A call of sqrtf asks for the newest C library of the system that a build is made on (tests/tools/glibc-check.py), and so does
   binary64's root rounded to binary32: the compiler makes that call of it */
#ifdef __SSE__
#include <xmmintrin.h>
static inline float pa_vec_root32(float x) { return _mm_cvtss_f32(_mm_sqrt_ss(_mm_set_ss(x))); }
#else
static inline float pa_vec_root32(float x) { return __builtin_sqrtf(x); }
#endif
/* (X281) How whoever waits for a launch looks for its end: again and again at first, for a short launch ends within some microseconds, then with naps
   between the looks.  A nap is a 32nd of what has been waited so far, so the end is seen a sixty-fourth of the launch late on the average, however long the launch
   is; five microseconds at least, a millisecond at most.  Every place that waits has the rule from here: what a launch is seen to take is what the model
   learns of the device. */
#define PA_VEC_LOOK 50e-6
static inline double pa_vec_nap(double waited) {   /* seconds; 0: look again at once */
  double n = waited / 32;
  return waited < PA_VEC_LOOK ? 0 : n < 5e-6 ? 5e-6 : n > 1e-3 ? 1e-3 : n;
}
/* what comes behind a look at `now` that has seen no end: the nap, or -1 where this call, begun at t0, has waited its limit.  *since: when the waiting for it began, kept
   over calls (the layer waits in slices of 50 ms, and a slice does not begin anew), 0 at first */
static inline double pa_vec_turn(double *since, double t0, double now, double limit) {
  if (!(*since > 0)) *since = t0;
  double left = limit - (now - t0), n = pa_vec_nap(now - *since);
  return left <= 0 ? -1 : n < left ? n : left;
}
/* the nap itself.  Linux ends a sleep up to the thread's timer slack later, 50 microseconds unless it was set: more than most of these naps are long.  So the slack is a
   microsecond while the thread sleeps, and what it was before anything else runs on it: the thread may be the program's own, and a thread that it starts has its slack */
static inline void pa_vec_doze(double nap) {
  struct timespec ts = { 0, (long)(nap * 1e9) }; int was = prctl(PR_GET_TIMERSLACK, 0, 0, 0, 0);
  if (was > 1000) prctl(PR_SET_TIMERSLACK, 1000UL, 0, 0, 0);
  nanosleep(&ts, NULL);
  if (was > 1000) prctl(PR_SET_TIMERSLACK, (unsigned long)was, 0, 0, 0);
}
/* (review of X172d, F1, F2) a launch's record and every block it reads or writes live until the device has ended it: the
   layer makes the record on the heap and, where it gives up waiting (a late launch, a copy refused behind a queued one),
   keeps the record, the device's buffers and the program's blocks (in a root) until the device's queue has run out or the
   device is detached */

/* the state of a field of a device's record (2.2): a field that is absent is never leaned on */
#define PA_VF_ABSENT 0
#define PA_VF_ASKED 1      /* announced by the backend at attach */
#define PA_VF_VERIFIED 2   /* found so by a verification (pa68devices) */
#define PA_VF_MEASURED 3
#define PA_VF_GIVEN 4      /* by the user (pa68devices --set) */

/* the memory kinds (bits of memory.kinds): M0 memory of its own with copies around a computation, M1 mapped host
   memory, M2 memory the program and the device share, moved by granules, M3 the host's own pages reached by the device */
#define PA_VEC_M0 1
#define PA_VEC_M2 4

/* the keys of a record (pa68vecrec.c: their names and order, which is the canonical order of `pa68devices --show`) */
#define PA_VK_TEXT 0
#define PA_VK_ENUM 1
#define PA_VK_BOOL 2
#define PA_VK_SIZE 3
#define PA_VK_NUMBER 4
#define PA_VK_UUID 5
#define PA_VK_KINDS 6
typedef struct { const char *name; int kind; const char *values; } pa_vec_key;
#define PA_VEC_KEYS 106
#define PA_VEC_VALUE 48
#define PA_VEC_LIES 8
#define PA_VEC_GIVEN 24   /* the keys whose given value only takes away (held_keys in pa68vecrec.c) are fewer */
extern const pa_vec_key pa_vec_keys[];
extern const int pa_vec_nkeys;
extern const char *const pa_vec_states[5];
/* a record: every key's value as canonical text, with its state; the sim's lies (sim.lie.KEY = VALUE) beside.  A capability, and
   a size of the device's memory, is what the device was found to have; what a person gives for such a key stands beside it (given_key,
   given_value) and only takes away: the smaller of the two counts (pa_vec_least).  Every other key holds the value given */
typedef struct pa_vec_record {
  char value[PA_VEC_KEYS][PA_VEC_VALUE];
  uint8_t state[PA_VEC_KEYS];
  int nlies; int16_t lie_key[PA_VEC_LIES]; char lie_value[PA_VEC_LIES][PA_VEC_VALUE];
  int ngiven; int16_t given_key[PA_VEC_GIVEN]; char given_value[PA_VEC_GIVEN][PA_VEC_VALUE];
  char refused[240];   /* (X301) beside code.ptx or code.opencl_c = none: the text that the driver did not take, and what it said (a line `refused = ...' of its own, longer than a value) */
} pa_vec_record;
int pa_vec_key_index(const char *key);
int64_t pa_vec_size_of(const char *v);
int pa_vec_canonical(int k, const char *v, char *out, size_t cap);
int pa_vec_set(pa_vec_record *r, int k, const char *v, int state);
int pa_vec_give(pa_vec_record *r, int k, const char *v);
const char *pa_vec_given(const pa_vec_record *r, int k);
int pa_vec_giveable(int k);   /* whether a person may give a value for key k: not where it says which device, driver or version it is, what a verification found, nor where nothing asks for it */
/* the values that a person gave in a facts' file, of whatever version and however damaged: those that take away (a capability, a size of the device's memory) go into r as
   given.  say, where it is not null, has a line for each that is passed over.  1; 0 the file is no whole record: what else was given there is not known; -1 it cannot be read */
int pa_vec_read_given(const char *path, const char *uuid, pa_vec_record *r, void (*say)(const char *line));
int pa_vec_least(const pa_vec_record *r, int k, char *out);
const char *pa_vec_found_text(const pa_vec_record *r, int k, char *out, size_t cap);
int pa_vec_read_records(const char *path, pa_vec_record *out, int max, pa_vec_record *host, int in_sim, int *unknown);
void pa_vec_write_record(FILE *f, const pa_vec_record *r, const char *section);
int pa_vec_has(const pa_vec_record *r, int k);
int64_t pa_vec_get_size(const pa_vec_record *r, const char *key, int64_t otherwise);
double pa_vec_get_number(const pa_vec_record *r, const char *key, double otherwise);
int pa_vec_get_bool(const pa_vec_record *r, const char *key, int otherwise);
const char *pa_vec_get_text(const pa_vec_record *r, const char *key, const char *otherwise);
int pa_vec_get_state(const pa_vec_record *r, const char *key);
int pa_vec_kinds_of(const char *v);

/* a device as the layer holds it (2.2): its record (what was asked, and where verified or measured, the facts), and
   what the layer derived from it at attach */
typedef struct pa_vec_device {
  char library[16];                 /* the library word: "sim" */
  int32_t ordinal;                  /* within its library (for the sim: within its record file), from 0 */
  char item[16 + 256];              /* the item of LIST it was attached by: a word, a colon and the name of a file, whole */
  pa_vec_record rec;
  int32_t kinds;                    /* the memory kinds that may be used: verified, and not taken away by hand */
  int32_t kinds_announced;          /* the memory kinds the backend announced at attach (the report; and no fact exceeds them) */
  int32_t unified_announced;        /* (X176a) memory.unified as the backend announced it at attach */
  int32_t shared_zero;              /* fresh shared memory is zero: verified */
  int32_t unified, copies;          /* the device works on the host's memory; the item asked for copies (no shared memory) */
  int64_t memory_total, memory_free, granule, min_shared;
  /* (V9a) every byte of the device's own memory that a backend asks its driver for: 1 where the budget leaves it (counted from here on), 0 where not
     (nothing counted); negative: given back to the driver.  NULL: no budget (pa68devices) */
  int (*own)(struct pa_vec_device *d, int64_t bytes);
  double launch_most;               /* (V9a) the longest launch by the model, seconds; 0: no bound */
  int64_t budget;                   /* bytes the program's VEC storage may hold on it (6.4); 0 until the adoption */
  int32_t set_aside;                /* not used for the run */
  int32_t aside_in_run;             /* (X172d) set aside by what happened to a computation (the report still shows its counts) */
  int32_t alone;                    /* (X301) the verification makes its texts ready: nothing is queued on the device and nobody else queues, so a build need not keep the queue */
  char why[160];                    /* why it was set aside, or why it has no shared memory, for the report */
  char facts[800];                  /* where its facts came from, for the report */
  uint32_t carried;                 /* which of its given values are from a facts' file that was refused, a bit each */
  void *backend_device;             /* the backend's own: its first word names this record (the layer moves records) */
} pa_vec_device;

/* a backend: a table of entries (2.1).  The sim (pa68vec_sim.c) is the first; V5 and V6 add theirs */
/* attach: at most `max` devices into out, from the first; *found is how many there are, which may be more */
typedef struct pa_vec_backend {
  const char *word;                                                        /* "sim" */
  int (*attach)(const char *selector, pa_vec_device *out, int max, int *found);   /* fills the asked part of each record: max of them, from the first; found: how many there are */
  int (*verify)(pa_vec_device *d, pa_vec_record *found, double limit);     /* pa68devices only: what was found, with states */
  void *(*shared_map)(pa_vec_device *d, size_t bytes);                     /* an arena of shared memory, NULL refused */
  int (*shared_unmap)(pa_vec_device *d, void *p, size_t bytes);
  void (*fill)(pa_vec_device *d, void *p, int byte, size_t n);             /* bytes written by the host: the pages come home for it (V9e) */
  void (*discard)(pa_vec_device *d, void *p, size_t n);                    /* the contents of a freed block are not needed; its pages stay where they lie (V9e) */
  void *(*dev_alloc)(pa_vec_device *d, size_t bytes);                      /* memory of its own (M0), NULL refused */
  void (*dev_free)(pa_vec_device *d, void *p);
  int (*copy)(pa_vec_device *d, void *dst, const void *src, size_t n, int to_device);
  int (*prefetch)(pa_vec_device *d, void *p, size_t n, int to_device);     /* a move of shared memory, queued */
  int (*wait)(pa_vec_device *d, double limit, pa_vec_launch *l);          /* waits for the launch l to end (NULL: for everything queued), at most limit seconds */
  int (*fault)(void *address);                                             /* the runtime's fault handler asks: 1 if handled, 2 a granule of a lost device */
  void (*detach)(pa_vec_device *d);
  void (*report)(pa_vec_device *d, void (*say)(const char *line));        /* the counts and clocks, for PA68_VEC_VERBOSE */
  void (*home)(pa_vec_device *d);                                          /* (X172d) every granule that lies on the device, home now */
  int (*launch)(pa_vec_device *d, pa_vec_launch *l);                       /* (X172d) queued; the result and l->failed are there behind a wait that yields OK */
  int64_t (*resident)(pa_vec_device *d, const void *p, size_t n);          /* (X172d) the bytes of [p, p + n) that lie on the device (the cost model's belief) */
  int (*lost)(pa_vec_device *d, int (*live)(const void *p, size_t n));     /* (X172d; -1 since X177c: it cannot tell, the scheduler's belief decides) behind a collection after a loss: what the lost device held and no
                                                                              block in use overlaps is the host's again (a pattern); 1 where a block in use lost its values */
  const char *(*why_none)(void);                                           /* (X176b) optional: why the library gave no device (the report) */
  /* (X177b; plan/x177_design.md 7) optional, null or PA_VEC_REFUSED where the backend has none: the scheduler keeps its
     belief, or moves instead of advising */
  int (*where)(pa_vec_device *d, const void *p, size_t n, unsigned char *map);   /* a byte a granule of [p, p + n): 1 where it lies on the device (a read copy too) */
  int (*advise)(pa_vec_device *d, void *p, size_t n, int advice);               /* PA_VEC_ADV_..., with PA_VEC_ADV_UNSET or'ed to withdraw it */
  /* (V7c) optional: a body's text made ready on the device (its program built) before the body's first launch there, which the
     model chose; the layer calls it with the creator parked (a build may take a second; a collection runs beside it), and a
     second caller for the same entry waits inside it, parked as well.  OK; NOT_TAKEN where the driver does not take the text;
     REFUSED where memory was refused, the table of programs or the driver's (in both the host runs the body, the device stays,
     and a later launch tries again after REFUSED); BROKEN; (V7d) LOST.  (V7d) A driver loads a program behind what its context runs, for
     ever behind a kernel that never ends: the backend waits first until its device has nothing to do, at most limit seconds and not
     beyond the device's setting aside, and yields LATE where that did not come (a later launch looks once).  A caller whose text
     another is making ready waits limit seconds at most from the other's beginning, and yields LATE too: the other goes on */
  int (*body_prepare)(pa_vec_device *d, const pa_vecbody *e, double limit);
  /* (V9e) optional, and used only where the device's record says shared.renew = yes: [p, p + n), whole granules, goes to the device WITHOUT its
     contents, queued as a prefetch is: for what a launch behind it writes whole.  Until the device has passed it, nothing may be written there and
     the block may not change hands: what is written before is gone.  Where it could not be done nor undone, the next launch says BROKEN */
  int (*renew)(pa_vec_device *d, void *p, size_t n);
  /* (V9a) optional: memory of the device's own that is kept for later launches goes back to the driver, where nothing runs on the device; the bytes.  Called
     under the scheduler's lock (nothing of the layer is asked) */
  int64_t (*own_trim)(pa_vec_device *d);
  int stays;   /* (V9a) detach is for a device that is not selected, or reached twice, and at the program's end: not then where this is set.  A task that nobody
                  awaits may offer still, and the process's end takes what the driver has given */
  int64_t (*launch_own)(int skeleton, int64_t n);   /* (V9a) the bytes of its own memory that a launch takes beside the buffers the layer asks for, each as the pool
                                                       rounds it: the marks of a body, the scratch of a sum over n elements, a flag word; NULL none */
  /* (V9b) optional: the memory of its own that the launch l takes beside the layer's buffers (launch_own), before anything of it is queued (take: OK, or REFUSED and nothing
     is held); l->be holds it until `launch` takes it over.  take 0: given back, where the launch was never made */
  int (*room)(pa_vec_device *d, pa_vec_launch *l, int take);
  /* (V7c) optional: n bytes of the program's at src into memory of the device's own, buf, from its byte at on */
  int (*copy_at)(pa_vec_device *d, void *buf, size_t at, const void *src, size_t n);
  /* (V8a) optional, the two together: a move of shared memory home behind a launch of the caller's that has ended, and the wait for
     it: beside what else the device has to do, not behind it (a prefetch and a wait for everything made a loop with one marked
     iteration wait for every launch that other tasks queued meanwhile).  *mark, NULL at the caller's first, names all its moves
     so far; `moved` waits for them at most limit seconds and ends the mark, but where it yields LATE: the mark stands then, and limit 0 ends it without a wait.  PA_VEC_ALL_MOVES where the
     backend could make no mark: the caller waits for the device.  A backend that has `where` runs such a move before any launch
     queued behind it: the scheduler takes it to have run when that launch has ended (`settled`), and believes the answers then.  Such moves run in
     the order in which they were asked for */
  int (*move_home)(pa_vec_device *d, void *p, size_t n, void **mark);
  int (*moved)(pa_vec_device *d, double limit, void *mark);
  /* (V11) optional: n bytes of shared memory as they are now, copied to dst in the host's memory from where they lie: no page moves, and it waits for nothing that
     is queued.  OK; REFUSED, or none: the caller reads them where they lie, and the host's faults bring them home; LOST */
  int (*look)(pa_vec_device *d, void *dst, const void *src, size_t n);
  /* optional: 1 where the device is lost, 2 where a kernel ended its context and nothing of the shared memory is lost: by what its library has told, at whatever call of
     the backend's, and where ask is 1 by what it answers now, without waiting for anything the device does.  For a library that tells of a loss only where it is called: the layer looks where a computation ends (ended_as) and where the program
     does (pa_x_vec_lost_at_end) */
  int (*gone)(pa_vec_device *d, int ask);
  /* a number that rises with whatever the device has come past that a launch may stand behind: the beginning and the end of a launch, a copy to it, a move.  homes: in the queue of the
     moves home (move_home) alone.  It asks the library, and is for whoever has waited a while.  None: only the waiters' own launches are seen */
  long (*steps)(pa_vec_device *d, int homes);
  /* optional: what the driver said of a body's text that it did not take (body_prepare: NOT_TAKEN), the first line; for the verification */
  const char *(*body_why)(pa_vec_device *d, const pa_vecbody *e);
} pa_vec_backend;
#define PA_VEC_ALL_MOVES ((void *)(intptr_t)-1)
/* (V7d) a wait that ends at a time: a condition on the monotonic clock, which nobody sets, and a wait on it until `at`, seconds of
   that clock; 0 where the time has come */
static inline void pa_vec_cond_init(pthread_cond_t *cv) {
  pthread_condattr_t a; pthread_condattr_init(&a); pthread_condattr_setclock(&a, CLOCK_MONOTONIC); pthread_cond_init(cv, &a); pthread_condattr_destroy(&a);
}
static inline int pa_vec_cond_until(pthread_cond_t *cv, pthread_mutex_t *mu, double at) {
  if (!(at < 1e12)) at = 1e12;   /* (a limit without an end) */
  struct timespec until = { (time_t)at, (long)((at - (double)(time_t)at) * 1e9) };
  return pthread_cond_timedwait(cv, mu, &until) != ETIMEDOUT;
}
/* (X177b) advice on shared memory: read-mostly (the device reads a read copy; nobody writes the block), mapped (the device
   reads the granules where they lie, without moving them), the device preferred (not given before device code writes
   names, V7) */
#define PA_VEC_ADV_READ_MOSTLY 1
#define PA_VEC_ADV_MAPPED 2
#define PA_VEC_ADV_PREFER_DEVICE 4
#define PA_VEC_ADV_UNSET 0x100

extern const pa_vec_backend pa_vec_sim_backend;
/* (X177b) the sim's own lines (its answers to `where`, what a loss took) where the scheduler logs (PA68_VEC_VERBOSE=2): a
   line each, "pa68 sim: ..."; null where nothing logs */
extern void (*pa_vec_sim_say)(const char *line);
extern const pa_vec_backend pa_vec_opencl_backend;   /* (X176a) pa68vec_opencl.c */
extern const pa_vec_backend pa_vec_cuda_backend;     /* (X176b) pa68vec_cuda.c */
/* (X176a) the verification and the measurement of a real device through the backend's own entries (pa68vecverify.c):
   found gets the verified and measured keys; `detail` (or NULL) the comparison op by op, `big` a larger operand set and
   the tree three times over (pa68devices --verify); PA_VEC_OK where it passed */
void pa_vec_chain(int cls);   /* (V9a: rt/c/pa68vecverify.c) */
int pa_vec_verify_device(const pa_vec_backend *be, pa_vec_device *d, pa_vec_record *found, double limit, FILE *detail, int big);

/* (X172c) the layer's entries beside the allocation */
#include "pa68veclist.h"            /* (V11) the items of a list and their rule */
#define PA_VEC_AMOUNT_BYTES 255     /* (review of X172c, F5) the most an amount may have, in bytes */
int pa_vec_parse_list(const char *list, pa_vec_item *items, int max);   /* the items of a LIST; -1: a word that is none of these */
int pa_vec_parse_amounts(const char *text, pa_vec_item *items, int max); /* the items of AMOUNT; -1: not an AMOUNT */
int pa_vec_selects(const pa_vec_item *it, const pa_vec_device *d);       /* the item's selectors hold for the device */
int64_t pa_vec_amount_bytes(const char *a, int64_t free_bytes, int64_t total);   /* an AMOUNT's bytes for a device; -1: none */
/* (V11) the word `verify` (rt/c/pa68vec_told.h, in the pool's object): the list has it; what is counted (PA_VEC_TOLD_...); a difference, told at the end */
extern uint8_t pa_vec_verify;
void pa_x_vec_told_count(int what);
void pa_x_vec_told_line(const char *line);
int pa_x_vec_fault(void *address);                                     /* asked by the runtime's fault handler first (pa68par.c) */
/* (X172d) the offer (plan/x172_design.md 7): the library's routines (rt/lib/rows.a68, parallel.a68) through the holes `vec
   offer ...` (pa68rt.h's helpers): kind and op as in a launch, the program's check set, the operands' first elements (8 bytes apart), b where the
   operation has it, the scalar, the number of elements; 1 where the work was done, with *out the result's elements (n of
   them, one for a sum) in VEC storage the layer made; 0 where it was not (the library's text does it) */
int64_t pa_x_vec_offer(int kind, int op, int checks, const char *a, const char *b, double s, int64_t si, int64_t n, char **out);
/* (V7b) the body of a DPAR FOR loop offered (pa68par.c, pa_x_dpar_for_dev): the loop's arguments (rt/c/pa68rt.h,
   pa_dpar_for_args), its entry, the iterations the host has run (the first chunk) and what one cost it (nanoseconds), the
   descriptor of the result row the program holds (row: a pa_row1 in the creator's frame) and its elements' descriptor; 1
   where the device has computed the rest (the results are in the row), 0 where the host is to compute what is left into
   args->results, -1 where the host is to compute the whole loop again into args->results (a device was lost); (V8a) with 0,
   *count is how many iterations the row holds: done, or more where a device did some before the first it would not give; 2
   where the device has computed the rest but for the iterations it marked, which the host computes alone: *marks has their
   numbers in the loop, rising (malloc's, the caller's from here), *count how many.  Where the device may still write into the
   row (a launch given up, or lost), the layer gives the program a row of the host's: args->results and row->data name it (the
   review of V7b, F2, F3) */
int pa_x_vec_body(void *args, const pa_vecbody *dev, int64_t done, double ns_each, void *row, const void *desc, int64_t **marks, int64_t *count, void *turn, void **given);   /* (V11) given: with the word `verify` the note of what devices have given of the loop, NULL at first, in the frame of the loop */
/* (V8g) the time of n iterations on a device that takes `each` for one where many run at a time (seconds): never less than `alone`, what one took
   the host's thread, for no thread of a device is faster than a processor's.  That decides for loops of few and long iterations only: where
   n is at most the margin times the workers */
static inline double pa_vec_iterations_time(int64_t n, double each, double alone) { return (double)n * each > alone ? (double)n * each : alone; }
/* (V8b) what a launch took of the device: from when it was queued, or from the end of the one before it, to its own end (nanoseconds) */
static inline int64_t pa_vec_took(int64_t queued, int64_t before, int64_t end) { return end - (queued > before ? queued : before); }
/* (V8h) behind the join of a loop that was offered, whoever had it: ns nanoseconds since the offer, or since the layer said that the rest is the host's (the
   creator's clock, which stands during a collection); ok 0: the loop failed or was cancelled, and its time says nothing.  turn: what the layer wrote there */
#define PA_VEC_TURN_ROOM 160
void pa_x_vec_turn(void *turn, int64_t from, int64_t to, int64_t stood, int ok);   /* by the clock of clock_ns: from the offer of the rest to the end of the join; for how long a collection stood in between, or behind the layer's answer where the host has the rest: its turn began with the choice */
void pa_x_vec_left(void);   /* (V8h) the main thread, at the landing of a session's input that failed or stopped: the loops it had begun and does not join are no more counted on the host */
/* (V8a) what a backend read of a launch's marks (head, list) put into the launch: l->failed, l->marks (rising), l->nmarks.
   Nothing is believed that contradicts itself: a head or a mark that no launch of n iterations writes, a mark that is there
   twice, a least mark that is not the head's: everything from the first iteration on is the host's then.  A list that is
   wrong and agrees with its head (a count one too low, its mark left out) cannot be told */
static inline int pa_vec_rising(const void *x, const void *y) { int64_t a = *(const int64_t *)x, b = *(const int64_t *)y; return (a > b) - (a < b); }
static inline void pa_vec_marked(pa_vec_launch *l, const uint32_t head[4], int64_t *list, int64_t nlist) {
  int64_t n = l->to - l->from + 1, unit = (int64_t)((uint64_t)n >> 32) + 1; int sound = head[0] > 0 && (int64_t)head[1] <= (n - 1) / unit;
  l->marks = NULL; l->nmarks = -1; l->failed = l->from + (sound ? (int64_t)head[1] * unit : 0);
  if (sound && list && head[0] > PA_VECBODY_MARKS && nlist == PA_VECBODY_MARKS) {   /* (V9a's review) more than there was room for: the host does everything from the least on, unless
                                                                                        a mark that stands in the list is none of the launch's or lies before it */
    int right = 1; for (int64_t k = 0; k < nlist && right; k++) right = list[k] >= 0 && list[k] < n && list[k] / unit >= (int64_t)head[1];
    if (!right) l->failed = l->from;
  }
  if (!sound || !list || head[0] > PA_VECBODY_MARKS || nlist != (int64_t)head[0]) { free(list); return; }
  qsort(list, (size_t)nlist, sizeof *list, pa_vec_rising);
  int right = list[0] >= 0 && list[nlist - 1] < n && list[0] / unit == (int64_t)head[1];
  for (int64_t k = 1; k < nlist && right; k++) right = list[k] > list[k - 1];
  if (!right) { l->failed = l->from; free(list); return; }
  l->marks = list; l->nmarks = nlist;
}
/* (X172d) a wait for a device as a computation (pa68par.c): the thread leaves the active workers, so that another worker's
   collection does not wait for the device */
void pa_x_wait_begin(void);
void pa_x_wait_end(void);
/* (X177f) the pool's helped computation (rt/c/pa68par.c): claim it (the idle workers now, -1 where another is under way or
   the pool has one worker), run it (slabs by the caller and up to `helpers` idle workers called singly; 1 + the helpers
   that came; *refused where a slab's work refused; unclaimed: the caller alone), or drop a claim not run */
int pa_x_help_claim(void);
int pa_x_help_idle(void);   /* (the review of X177f, F4) what a claim would yield now, without claiming */
int pa_x_help_run(int (*work)(void *ctx, int64_t slab), void *ctx, int64_t nslabs, int helpers, int *refused, int claimed);
void pa_x_help_drop(void);
extern int32_t pa68_gc_live_within(const void *p, size_t n);   /* (X172d) a block in use overlaps [p, p + n) (rt/sys/src/gc.rs) */
/* ---- (X177c) the scheduler of shared memory (rt/c/pa68vec_sched.c; plan/x177_design.md 4): the layer's calls ---- */
typedef struct { const void *p; size_t n; int writes; int renewed; } pa_sched_range;   /* a range of a computation's working set; (V9e) renewed: set by the plan, `renew` was asked for in it */
#define PA_SCHED_GO 0        /* the moves are queued and the units pinned: launch */
#define PA_SCHED_COLLECT 1   /* a collection first (once a computation): plan again behind it */
#define PA_SCHED_BEYOND 2    /* the working set does not fit beside what is pinned */
#define PA_SCHED_LOST 3      /* a move met a lost device */
void pa_sched_adopt(int ndevice, pa_vec_device *d, const pa_vec_backend *const *be, const int32_t *domain, int placing_device,
                    int sites_how, int offload, double margin, const pa_vec_record *host_rates, int have_host, int verbose, int64_t ret,
                    int64_t piece);   /* (X177d: piece, PA68_VEC_TUNE=piece=, 0 where not given: for the log) */
void pa_sched_arena(const pa_vec_device *d, void *p, size_t bytes, int mapped);
int pa_sched_place(const pa_vecsite *site, size_t bytes);
void pa_sched_block(void *p, size_t bytes, const pa_vecsite *site, const pa_vec_device *d, int kind, int how);   /* (V9e) how: PA_BLOCK_NEW and its kin */
double pa_sched_result(const pa_vec_device *d, const void *p, size_t n, int used, long tag, double *home);        /* (V9e) what a result's granules cost the device */
void pa_sched_freed(void *p, size_t bytes, void *start, size_t storage);
void pa_sched_after_collection(void);
double pa_sched_moves(const pa_vec_device *d, const pa_sched_range *w, int nw, double *home);
int pa_sched_plan(const pa_vec_device *d, pa_sched_range *w, int nw, int collected, long *comp);
int pa_sched_done(const pa_vec_device *d, const pa_sched_range *w, int nw, long comp, int ok);
/* (V9a) a launch by copies on a device with shared memory: `bytes` of its budget for the launch's buffers (answers as pa_sched_plan), and their end */
int pa_sched_buffers(const pa_vec_device *d, int64_t bytes, int collected, long *comp);
void pa_sched_buffers_done(const pa_vec_device *d, int64_t bytes, long comp, int ok);
int pa_sched_plan_own(const pa_vec_device *d, pa_sched_range *w, int nw, int64_t bytes, int collected, long *comp);   /* a launch in place that takes memory of the device's own beside it */
int pa_sched_plan_own_done(const pa_vec_device *d, const pa_sched_range *w, int nw, int64_t bytes, long comp, int ok, void **own);
void pa_sched_own_done(const pa_vec_device *d, int64_t bytes, long comp);   /* the end of such a promise alone */
int pa_sched_own(const pa_vec_device *d, int64_t bytes);     /* (V9a) `own` of the device's record, on a device the scheduler plans */
void pa_sched_lost_home(const pa_vec_device *d);             /* (V9a) behind a loss that took no value: what is left lies at home */
void pa_sched_placing(const pa_vec_device *d, int runner);   /* (V9a) the device that takes VEC storage from here on, and what it takes of a body */
#define PA_SCHED_RANGES 3072   /* (V9a) the text of the largest working set, for a line of the log */
void pa_sched_ranges(char *b, size_t cap, const pa_sched_range *w, int nw);
/* (X177d) the end of a piece of a computation cut into pieces: 1 its granules stay (the kept part), 2 they go home behind it
   (streamed), 4 the piece across the kept part's bound: of the granules it adds, range by range, the first `keep` stay, and
   where `shared` (a piece before it) the granule each range shares with that piece, the rest go home (the review of X177d,
   C3); 3 the end of the whole computation (comp 0: a number of its own): the rules behind it, once, where ok (every
   computation cut into pieces has one: S1); cut names the computation (its first piece's number) and piece the piece's
   bytes, for the log (sched-check judges the kept part by them) */
int pa_sched_done_mode(const pa_vec_device *d, const pa_sched_range *w, int nw, long comp, int ok, int mode, long cut, int64_t piece,
                       int64_t keep, int shared);
int pa_sched_home(const pa_sched_range *w, int nw, long *comp);
/* (V8a) pa_sched_done and pa_sched_home_part whose moves home are the caller's own: move_home's, *own their mark (NULL as given: none was queued) */
int pa_sched_done_own(const pa_vec_device *d, const pa_sched_range *w, int nw, long comp, int ok, void **own);
int pa_sched_home_own(const pa_sched_range *w, int nw, long *comp, void **own);
/* (V8e) likewise pa_sched_home, and the end of a computation cut into pieces (pa_sched_done_mode's 3).  What the host is to read goes home from
   the device it lies on, which need not be the one a computation is asked of: a line for each such device in way (PA_SCHED_WAYS of
   them), with the mark of the moves that were queued there, or lost where it was lost before it took one; the number of lines */
#define PA_SCHED_WAYS 8
typedef struct { const pa_vec_device *d; void *mark; int lost; } pa_sched_way;
int pa_sched_home_ways(const pa_sched_range *w, int nw, long *comp, pa_sched_way *way);
int pa_sched_finish_own(const pa_vec_device *d, const pa_sched_range *w, int nw, int ok, long cut, int64_t piece, void **own);
int pa_sched_home_part(const pa_sched_range *w, int nw, long *comp);   /* (X177f) of each range only its own granules (a division's host part) */
void pa_sched_offered_on_host(const void *p);
/* (V11) for `verify`: what of these ranges lies on a device alone, noted before the host reads them; and that back again behind the comparison: the devices whose moves the caller waits
   for, a bit each by the layer's numbers, *lost those that were lost.  The note is given back there, or by free where nothing is to go back */
typedef struct pa_sched_lay pa_sched_lay;
pa_sched_lay *pa_sched_lies(const pa_sched_range *w, int nw);
unsigned pa_sched_again(pa_sched_lay *l, unsigned *lost);
const pa_vecsite *pa_sched_site_at(const void *p);   /* (V11) the generator of the block that p lies in, NULL not known */
void pa_sched_forked(void);   /* (X289) in the child of a fork: no log */
int pa_sched_lost(const pa_vec_device *d, int (*live)(const void *p, size_t n));
void pa_sched_moves_home(const pa_vec_device *d);   /* (V9a) the moves home that this thread asked for as its computation's own have run: it saw them end */
/* (the review of X177d, O2) the answer of a backend that tells what a lost device held (dead: a block in use lay there alone,
   and the program ends with status 71), written into the log */
void pa_sched_lost_answered(const pa_vec_device *d, int dead);
void pa_sched_report(void (*out)(const char *line));   /* (the counts of its work: PA68_VEC_VERBOSE=1) */
void pa_sched_bodies(int runner);   /* (V7b) the placing device runs bodies: a consumer of format 3 that is an eligible body counts as a device's (5.3) */
void pa_sched_note(const char *fmt, ...) __attribute__((format(printf, 1, 2)));   /* (X177f) a line of the layer's in the scheduler's log */
void pa_sched_log_end(const char *why);   /* (X196) an end of the run (why: exit, lost, abort): the log's last line, nothing behind it */
double pa_sched_moves_tagged(const pa_vec_device *d, const pa_sched_range *w, int nw, double *home, long tag);   /* (X177f) pa_sched_moves, and its line */
double pa_sched_moves_loop(const pa_vec_device *d, const pa_sched_range *w, int nw, double *home, double *back, long tag);   /* (V8h2b) the same for a loop, and in *back the way home of the rows
                                                                            that would move in now and that the program's own code reads, by the compiler's record of the generator */
void pa_x_vec_after_collection(void);                                  /* the end of every collection (pa68main.c) */
#endif
