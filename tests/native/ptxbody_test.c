/* ptxbody_test.c - the CUDA driver double's interpreter of a body's PTX (tests/native/ptxrun.h, fakecuda.c) held to what it
   promises, before any check leans on it: a right text computes the right values through the driver's entries, a text made
   wrong in one place, or a launch whose record, result, flag or marks lie elsewhere, ends the process (STRICT, SIGABRT).  Linked with the
   double itself (libcuda.so.1 of the build's fake directory).  Each case runs in a child process with a time limit.
   The text is this test's own: r[k] = a[c - k] * 2.0 + n OVER m, over a row a of reals and the scalars c, n, m; the quotient
   goes through a function in front of the kernel (V8b), which shifts it up and down again. */
#define _GNU_SOURCE
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
typedef int CUresult; typedef uint64_t CUdeviceptr;
CUresult cuInit(unsigned); CUresult cuDevicePrimaryCtxRetain(void **, int); CUresult cuCtxPushCurrent_v2(void *);
CUresult cuModuleLoadDataEx(void **, const void *, unsigned, int *, void **); CUresult cuModuleGetFunction(void **, void *, const char *);
CUresult cuStreamCreate(void **, unsigned); CUresult cuStreamSynchronize(void *);
CUresult cuMemAlloc_v2(CUdeviceptr *, size_t); CUresult cuMemAllocHost_v2(void **, size_t);
CUresult cuMemcpyHtoDAsync_v2(CUdeviceptr, const void *, size_t, void *); CUresult cuMemcpyDtoH_v2(void *, CUdeviceptr, size_t);
CUresult cuLaunchKernel(void *, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, void *, void **, void **);

static const char *const text =
"// result: 8 bytes an element\n"
"// row: descriptor at 0 of the record, 1 dimensions, 8 bytes an element\n"
".version 6.0\n.target sm_60\n.address_size 64\n"
".func (.param .align 8 .b8 r[16]) pa_same(.param .b64 p1, .param .b64 p2)\n"
"{\n  .reg .b64 %x, %y, %z;\n  .reg .b32 %w;\n  ld.param.b64 %x, [p1];\n  ld.param.b64 %y, [p2];\n  cvt.u32.u64 %w, %y;\n"
"  shl.b64 %z, %x, %w;\n  shr.s64 %z, %z, %w;\n  st.param.b64 [r+0], %z;\n  st.param.b64 [r+8], %y;\n  ret;\n}\n"
".visible .entry pa_vecbody(.param .u64 p_rec, .param .u64 p_rows, .param .u64 p_res, .param .u64 p_flag, .param .u64 p_marks, .param .u64 p_first, .param .u64 p_last, .param .u64 p_c0, .param .u64 p_by)\n"
"{\n"
"  .reg .b64 %rec, %rows, %res, %flag, %marks, %first, %last, %c0, %by, %n, %j, %stride, %tid64, %unit, %place;\n"
"  .reg .b64 %k, %data, %off, %lw, %up, %st, %c, %m, %q;\n"
"  .reg .b32 %block, %threads, %thread, %blocks, %one, %at, %least, %room;\n"
"  .reg .pred %over, %full, %p<5>;\n"
"  .reg .b64 %l<10>;\n"
"  .reg .f64 %d<5>;\n"
"  ld.param.u64 %rec, [p_rec];\n  ld.param.u64 %rows, [p_rows];\n  ld.param.u64 %res, [p_res];\n  ld.param.u64 %flag, [p_flag];\n  ld.param.u64 %marks, [p_marks];\n"
"  ld.param.u64 %first, [p_first];\n  ld.param.u64 %last, [p_last];\n  ld.param.u64 %c0, [p_c0];\n  ld.param.u64 %by, [p_by];\n"
"  sub.s64 %n, %last, %first;\n  add.s64 %n, %n, 1;\n"
"  mov.u32 %block, %ctaid.x;\n  mov.u32 %threads, %ntid.x;\n  mov.u32 %thread, %tid.x;\n  mov.u32 %blocks, %nctaid.x;\n"
"  mul.wide.u32 %j, %block, %threads;\n  cvt.u64.u32 %tid64, %thread;\n  add.u64 %j, %j, %tid64;\n  mul.wide.u32 %stride, %blocks, %threads;\n"
"  ld.global.u64 %data, [%rec+0];\n  ld.global.u64 %off, [%rec+8];\n  ld.global.u64 %lw, [%rec+16];\n  ld.global.u64 %up, [%rec+24];\n  ld.global.u64 %st, [%rec+32];\n"
"  ld.global.s64 %c, [%rec+40];\n  ld.global.s64 %q, [%rec+48];\n  ld.global.s32 %m, [%rec+56];\n"
"  add.u64 %data, %data, %off;\n  add.u64 %data, %data, %rows;\n"
"PA_NEXT:\n"
"  setp.ge.u64 %over, %j, %n;\n  @%over bra PA_DONE;\n"
"  add.u64 %k, %first, %j;\n"
"  sub.s64 %l0, %c, %k;\n"
"  setp.lt.s64 %p0, %l0, %lw;\n  setp.gt.s64 %p1, %l0, %up;\n  or.pred %p2, %p0, %p1;\n"
"  @%p2 bra PA_FLAG;\n"
"  sub.s64 %l1, %l0, %lw;\n  mul.lo.s64 %l2, %l1, %st;\n  add.s64 %l3, %data, %l2;\n"
"  ld.global.f64 %d0, [%l3];\n"
"  mul.rn.f64 %d1, %d0, 0d4000000000000000;\n"
"  setp.eq.s64 %p3, %m, 0;\n  @%p3 bra PA_FLAG;\n"
"  div.s64 %l4, %q, %m;\n"
"  {\n    .param .align 8 .b8 pa_r[16];\n    call (pa_r), pa_same, (%l4, 3);\n    ld.param.b64 %l8, [pa_r+0];\n    ld.param.b64 %l9, [pa_r+8];\n  }\n"
"  cvt.rn.f64.s64 %d2, %l8;\n  add.rn.f64 %d3, %d1, %d2;\n"
"  sub.s64 %l5, %k, %first;\n  mul.lo.s64 %l6, %l5, 8;\n  add.s64 %l7, %res, %l6;\n"
"  st.global.f64 [%l7], %d3;\n"
"PA_STEP:\n  add.u64 %j, %j, %stride;\n  bra PA_NEXT;\n"
"PA_FLAG:\n  mov.b32 %one, 1;\n  st.global.u32 [%flag], %one;\n"
"  atom.global.add.u32 %at, [%marks], %one;\n  shr.u64 %unit, %n, 32;\n  add.u64 %unit, %unit, 1;\n  div.u64 %unit, %j, %unit;\n"
"  cvt.u32.u64 %least, %unit;\n  red.global.min.u32 [%marks+4], %least;\n  ld.global.u32 %room, [%marks+8];\n"
"  setp.ge.u32 %full, %at, %room;\n  @%full bra PA_DONE;\n"
"  mul.wide.u32 %place, %at, 8;\n  add.u64 %place, %place, %marks;\n  st.global.u64 [%place+16], %j;\n  bra PA_STEP;\n"
"PA_DONE:\n  ret;\n}\n";

enum { N = 3000, FIRST = 11 };
typedef struct { int64_t data, off, lw, up, st, c, q; int32_t m, pad; } record;
/* one launch: what is wrong with it (0: nothing); 0 the values right, 2 wrong values, 3 the flag set, another a call that failed */
enum { RIGHT, RECORD_NOWHERE, ROW_BEFORE, ROW_BEYOND, STRIDE_BEYOND, RESULT_SHORT, FLAG_NOWHERE, NO_ITERATION, M_ZERO, SUBSCRIPT_OUT, RECORD_SHORT, MARKS_NOWHERE, MARKS_SHORT, MARKS_USED, MARKS_FULL };
enum { ROOM = 6 };
static int launch(const char *t, int wrong) {
  void *ctx, *mod, *f, *s, *fp; CUdeviceptr rec, rows, res;
  if (cuInit(0) || cuDevicePrimaryCtxRetain(&ctx, 0) || cuCtxPushCurrent_v2(ctx)) return 10;
  if (cuModuleLoadDataEx(&mod, t, 0, NULL, NULL)) return 11;
  if (cuModuleGetFunction(&f, mod, "pa_vecbody") || cuStreamCreate(&s, 0)) return 12;
  if (cuMemAlloc_v2(&rec, wrong == RECORD_SHORT ? 32 : sizeof(record)) || cuMemAlloc_v2(&rows, N * 8) || cuMemAlloc_v2(&res, (size_t)(wrong == RESULT_SHORT ? N - 1 : N) * 8) || cuMemAllocHost_v2(&fp, 64)) return 13;
  static double a[N], r[N]; for (int i = 0; i < N; i++) a[i] = i * 0.25;
  /* a[lw .. lw + N - 1], lw = -5; the element of iteration k is c - k, from the last to the first */
  record w = { 0, 0, -5, -5 + N - 1, 8, -5 + N - 1 + FIRST, 100, 7, 0 };
  if (wrong == ROW_BEFORE) w.off = -8;
  if (wrong == ROW_BEYOND) w.up += 1;
  if (wrong == STRIDE_BEYOND) w.st = 16;
  if (wrong == M_ZERO) w.m = 0;
  if (wrong == SUBSCRIPT_OUT) w.c += 1;
  *(uint32_t *)fp = 0;
  /* (V8a) the marks: a head and room for ROOM numbers; every iteration fails where the divisor is 0, the last alone where c is one more */
  CUdeviceptr marks; uint32_t head[4] = { wrong == MARKS_USED ? 1u : 0u, 0xffffffffu, wrong == MARKS_FULL ? 1u << 20 : ROOM, 0 }; int64_t got[ROOM + 2];
  if (cuMemAlloc_v2(&marks, wrong == MARKS_SHORT ? 16 + 8 * ROOM - 8 : 16 + 8 * ROOM) || cuMemcpyHtoDAsync_v2(marks, head, 16, s)) return 18;
  static uint32_t elsewhere[4 + 2 * ROOM]; memcpy(elsewhere, head, 16);
  if (cuMemcpyHtoDAsync_v2(rec, &w, wrong == RECORD_SHORT ? 32 : sizeof w, s) || cuMemcpyHtoDAsync_v2(rows, a, sizeof a, s)) return 14;
  static record host; host = w; static uint32_t nowhere;
  uint64_t v[9] = { wrong == RECORD_NOWHERE ? (uint64_t)(uintptr_t)&host : rec, rows, res, wrong == FLAG_NOWHERE ? (uint64_t)(uintptr_t)&nowhere : (uint64_t)(uintptr_t)fp,
                    wrong == MARKS_NOWHERE ? (uint64_t)(uintptr_t)elsewhere : marks,
                    FIRST, wrong == NO_ITERATION ? FIRST - 1 : FIRST + N - 1, 1, 1 };
  void *args[9]; for (int i = 0; i < 9; i++) args[i] = &v[i];
  if (cuLaunchKernel(f, 5, 1, 1, 32, 1, 1, 0, s, args, NULL)) return 15;
  if (cuStreamSynchronize(s)) return 16;
  if (cuMemcpyDtoH_v2(head, marks, 16) || cuMemcpyDtoH_v2(got, marks + 16, 8 * ROOM)) return 19;
  if (*(uint32_t *)fp && wrong == M_ZERO) {   /* every iteration marked: each of the 5 * 32 threads ends at the first that finds no room */
    if (head[0] < ROOM + 1 || head[0] > ROOM + 5 * 32 || head[1] != 0) return 4;
    for (int i = 0; i < ROOM; i++) if (got[i] < 0 || got[i] >= N) return 5;
    return 3;
  }
  if (*(uint32_t *)fp) return head[0] == 1 && head[1] == 0 && got[0] == 0 ? 3 : 6;   /* (the first iteration alone) */
  if (head[0] != 0 || head[1] != 0xffffffffu) return 7;
  if (cuMemcpyDtoH_v2(r, res, sizeof r)) return 17;
  for (int i = 0; i < N; i++) if (r[i] != a[N - 1 - i] * 2.0 + 14.0) return 2;
  return 0;
}
static char *edited(const char *old, const char *new_) {   /* (the text with one place changed; NULL where it is not there once) */
  const char *p = strstr(text, old); if (!p || strstr(p + 1, old)) return NULL;
  char *t = malloc(strlen(text) + strlen(new_) + 1); size_t k = (size_t)(p - text);
  memcpy(t, text, k); strcpy(t + k, new_); strcat(t, p + strlen(old)); return t;
}
static int checks, failed;
/* want: a status, or -1 the double's end (STRICT), and then what the double must say: a case refused for another reason is no proof */
static void expect(const char *what, const char *t, int wrong, int want, const char *says) {
  checks++; int fd[2];
  if (!t) { printf("FAIL: %s: its place is not in the text once\n", what); failed++; return; }
  if (pipe(fd)) abort();
  fflush(stdout); pid_t c = fork();
  if (c == 0) { alarm(20); dup2(fd[1], 2); close(fd[0]); close(fd[1]); _exit(launch(t, wrong)); }
  close(fd[1]); char said[2000]; size_t n = 0; ssize_t k;
  while (n < sizeof said - 1 && (k = read(fd[0], said + n, sizeof said - 1 - n)) > 0) n += (size_t)k;
  said[n] = 0; close(fd[0]);
  int st = 0; waitpid(c, &st, 0); int got = WIFEXITED(st) ? WEXITSTATUS(st) : WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT ? -1 : -2;
  if (got != want || (says && !strstr(said, says))) { printf("FAIL: %s: %d, %d wanted (-1: ended by the double); it says %.300s\n", what, got, want, said); failed++; }
}
int main(void) {
  expect("the right text and launch", text, RIGHT, 0, NULL);
  expect("a subscript outside its bounds sets the flag", text, SUBSCRIPT_OUT, 3, NULL);
  expect("a divisor of 0 sets the flag", text, M_ZERO, 3, NULL);
  expect("a shift by the width leaves nothing", edited("(%l4, 3)", "(%l4, 64)"), RIGHT, 2, NULL);   /* (V8b: the quotient is lost: PTX clamps a distance, and takes none modulo the width) */
  expect("nor does one beyond it", edited("(%l4, 3)", "(%l4, 67)"), RIGHT, 2, NULL);
  expect("a record in no block of the driver's", text, RECORD_NOWHERE, -1, "arg 0:");
  expect("a record cut short", text, RECORD_SHORT, -1, "a row's descriptor beyond the record");
  expect("a row that begins before its block", text, ROW_BEFORE, -1, "arg 1:");
  expect("a row that ends behind its block", text, ROW_BEYOND, -1, "arg 1:");
  expect("a row whose stride leaves its block", text, STRIDE_BEYOND, -1, "arg 1:");
  expect("a result shorter than the iterations", text, RESULT_SHORT, -1, "arg 2:");
  expect("a flag in no block of the driver's", text, FLAG_NOWHERE, -1, "arg 3:");
  expect("a launch of no iteration", text, NO_ITERATION, -1, "no iteration");
  expect("marks in no block of the driver's", text, MARKS_NOWHERE, -1, "arg 4:");
  expect("marks with less room than their head says", text, MARKS_SHORT, -1, "arg 4:");
  expect("marks that hold another launch's", text, MARKS_USED, -1, "the marks of a body's launch hold those of another");
  expect("marks whose head says more room than they have", text, MARKS_FULL, -1, "arg 4:");
  static const struct { const char *what, *old, *new_; int wrong; const char *says; } t[] = {
    { "a product without its rounding", "mul.rn.f64 %d1", "mul.f64 %d1", 0, "does not know" },
    { "a sum that flushes", "add.rn.f64 %d3", "add.rn.ftz.f64 %d3", 0, "does not know" },
    { "a fused operation", "mul.rn.f64 %d1, %d0, 0d4000000000000000", "fma.rn.f64 %d1, %d0, 0d4000000000000000, %d0", 0, "does not know" },
    { "a register not declared", "add.rn.f64 %d3, %d1, %d2", "add.rn.f64 %d3, %d1, %d9", 0, "not of its type" },
    { "a register of another type", "add.rn.f64 %d3, %d1, %d2", "add.rn.f64 %d3, %d1, %l4", 0, "not of its type" },
    { "a register declared twice", ".reg .f64 %d<5>", ".reg .f64 %d<5>, %d1", 0, "declared twice" },
    { "a branch to no label", "@%p3 bra PA_FLAG", "@%p3 bra PA_FLOG", 0, "no label" },
    { "a load from another space", "ld.global.f64 %d0, [%l3]", "ld.shared.f64 %d0, [%l3]", 0, "does not know" },
    { "a decimal real", "0d4000000000000000", "2.0", 0, "not of its type" },
    { "a register written before the loop and in it", "  sub.s64 %l0, %c, %k;", "  sub.s64 %l0, %c, %k;\n  add.s64 %data, %data, 0;", 0, "written in the loop and before it" },
    { "a store before the loop", "PA_NEXT:\n", "  st.global.u64 [%res], %c;\nPA_NEXT:\n", 0, "before the loop" },
    { "an element read without its test", "  @%p2 bra PA_FLAG;\n", "", SUBSCRIPT_OUT, "outside the record and the rows" },
    { "an element beside the row", "ld.global.f64 %d0, [%l3]", "ld.global.f64 %d0, [%l3+8]", 0, "outside the record and the rows" },
    { "an element at no multiple of its size", "ld.global.f64 %d0, [%l3]", "ld.global.f64 %d0, [%l3+4]", 0, "no multiple of its size" },
    { "the record read behind its end", "ld.global.s32 %m, [%rec+56]", "ld.global.s32 %m, [%rec+64]", 0, "outside the record and the rows" },
    { "the result written before its place", "mul.lo.s64 %l6, %l5, 8", "mul.lo.s64 %l6, %l5, -8", 0, "outside the launch's part" },
    { "the result written into the rows", "add.s64 %l7, %res, %l6", "add.s64 %l7, %rows, %l6", 0, "outside the launch's part" },
    { "a division without its test", "  @%p3 bra PA_FLAG;\n", "", M_ZERO, "an integral division of 100 by 0" },
    { "a register read before it is written", "  cvt.rn.f64.s64 %d2, %l8;\n", "", 0, "%d2 read before it is written" },
    { "a value kept from the iteration before", "  mul.rn.f64 %d1, %d0, 0d4000000000000000;\n", "  setp.eq.s64 %p4, %k, 11;\n  @%p4 mul.rn.f64 %d1, %d0, 0d4000000000000000;\n", 0,
      "%d1 read before it is written" },
    { "a mark counted outside the head", "atom.global.add.u32 %at, [%marks], %one", "atom.global.add.u32 %at, [%res], %one", SUBSCRIPT_OUT, "outside the head of the marks" },
    { "the least mark outside the head", "red.global.min.u32 [%marks+4], %least", "red.global.min.u32 [%marks+16], %least", SUBSCRIPT_OUT, "outside the head of the marks" },
    { "a mark written where there is no room", "  @%full bra PA_DONE;\n", "", M_ZERO, "outside the launch's part" },
    { "a mark written over the head", "st.global.u64 [%place+16], %j", "st.global.u64 [%place+8], %j", SUBSCRIPT_OUT, "outside the launch's part" },
    { "another atomic operation", "atom.global.add.u32 %at", "atom.global.inc.u32 %at", 0, "does not know" },
    { "the bytes of the result left out", "// result: 8 bytes an element\n", "", 0, "the bytes of its result" },
    /* (V8b) */
    { "a call of a function that is not there", "call (pa_r), pa_same,", "call (pa_r), pa_other,", 0, "a call" },
    { "a call with too few words", "(%l4, 3)", "(%l4)", 0, "a call" },
    { "a call whose result has another size", ".b8 pa_r[16]", ".b8 pa_r[8]", 0, "a call" },
    { "a word beyond the result", "[pa_r+8]", "[pa_r+16]", 0, "a call" },
    { "a call's block left open", "[pa_r+8];\n  }\n", "[pa_r+8];\n", 0, "a call" },
    { "a word of the result not written", "  st.param.b64 [r+8], %y;\n", "", 0, "returns before every word of its result is written" },
    { "a word of the result beyond it", "st.param.b64 [r+8]", "st.param.b64 [r+16]", 0, "a word of the result" },
    { "a function that reads memory", "  cvt.u32.u64 %w, %y;\n", "  ld.global.u32 %w, [%y];\n", 0, "an access of memory in a function" },
    { "a function that asks which thread runs it", "  cvt.u32.u64 %w, %y;\n", "  mov.u32 %w, %tid.x;\n", 0, "a special register in a function" },
    { "a function's register read before it is written", "  ld.param.b64 %y, [p2];\n", "", 0, "%y read before it is written" },
    { "a parameter the function has not", "[p2]", "[p3]", 0, "a parameter's load" },
    { "a shift by a register of 64 bits", "shl.b64 %z, %x, %w", "shl.b64 %z, %x, %y", 0, "a shift's distance" },
    { "another version", ".version 6.0", ".version 7.0", 0, "no directive of its head" } };
  for (size_t i = 0; i < sizeof t / sizeof t[0]; i++) expect(t[i].what, edited(t[i].old, t[i].new_), t[i].wrong, -1, t[i].says);
  printf("ptxbody_test: %d checks, %d failed\n", checks, failed);
  return failed != 0;
}
