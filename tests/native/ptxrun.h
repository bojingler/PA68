/* ptxrun.h - an interpreter of the PTX texts the compiler writes for the bodies of DPAR FOR loops (src/backend/nvptx.a68), for
   the driver double of CUDA (tests/native/fakecuda.c) and for nothing else: a body is computed from its text on a machine
   without a GPU, thread by thread, and every rule of the text's form and of its accesses is held while it runs.

   It knows the instruction forms of the emitter's texts and no other: a form that is not in its table (a real operation
   without .rn, a .ftz, a load from another space) is a text it refuses, with the line.  The types of an instruction's
   operands are the types of its registers, exactly (a driver's compiler takes any register of the size).

   (V8b) In front of the kernel may stand functions, each of parameters of 64 bits (words or, V8c, reals) and a result of so many such, as
   the emitter writes them for 128-bit values.  One is called by the five kinds of lines of a block of its own: the array of
   the result, the call, a load of each word.  A function touches no memory; every word of its result is written before it
   returns.  px_function runs one of a text by itself (tests/tools/devwide-check.py).

   While it runs, every access must lie in what the launch gave the body:
   - a load in the record (inside the driver's block it was given in), or in the elements of a captured row as the record's
     descriptor gives them (the text's comments "// row: ..." say where the descriptors lie), at a multiple of its size;
   - a store in the elements first..last of the result, the flag word, or the launch's marks (V8a: rt/c/pa68vec.h), whose head
     is read too; an atomic operation in the marks' head alone;
   - a register is read only where it was written in the same iteration, or before the loop over the iterations; what is
     written before the loop is not written in it (but %j): nothing of an iteration reaches the next one of its thread;
   - an integral division by 0, the least integer by -1, and a real beyond the integers converted to one do not occur: the
     device's answer is not the interface's to say.
   A broken rule is answered with a text (why), and the double ends the process as for a pointer into no block. */
#ifndef PA68_PTXRUN_H
#define PA68_PTXRUN_H
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* the square roots as the double's device computes them: 1 of binary64, 2 of binary32 a unit in the last place off; 4: what it rounds to binary32
   is cut off (PA68_FAKE_DRIVER=roots:K) */
static int px_roots;
static double px_root_d(double x) { double z = sqrt(x); return (px_roots & 1) && isfinite(z) && z != 0 ? nextafter(z, INFINITY) : z; }
static float px_root_f(float x) { float z = sqrtf(x); return (px_roots & 2) && isfinite(z) && z != 0 ? nextafterf(z, INFINITY) : z; }
static float px_narrow(double x) { float z = (float)x; return (px_roots & 4) && fabs((double)z) > fabs(x) ? nextafterf(z, 0.0f) : z; }
static float px_narrow_l(int64_t x) { float z = (float)x; return (px_roots & 4) && fabsl((long double)z) > fabsl((long double)x) ? nextafterf(z, 0.0f) : z; }

enum { PX_L = 1, PX_W, PX_D, PX_F, PX_P };   /* the types of registers: .b64, .b32, .f64, .f32, .pred */
#define PX_ALU(X) \
  X(MOV_L, "mov.b64", "ll") X(MOV_W, "mov.b32", "ww") X(MOV_D, "mov.f64", "dd") X(MOV_F, "mov.f32", "ff") \
  X(ADD_S, "add.s64", "lll") X(ADD_U, "add.u64", "lll") X(SUB_S, "sub.s64", "lll") X(MUL_LO, "mul.lo.s64", "lll") X(MUL_HI, "mul.hi.s64", "lll") X(MUL_HU, "mul.hi.u64", "lll") X(REM_U, "rem.u64", "lll") X(MIN_U, "min.u64", "lll") X(CLZ, "clz.b64", "wl") \
  X(MUL_WIDE, "mul.wide.u32", "lww") X(DIV_S, "div.s64", "lll") X(REM_S, "rem.s64", "lll") X(NEG_S, "neg.s64", "ll") \
  X(AND_L, "and.b64", "lll") X(OR_L, "or.b64", "lll") X(XOR_L, "xor.b64", "lll") X(NOT_L, "not.b64", "ll") X(SHL_L, "shl.b64", "lli") X(SHR_S, "shr.s64", "lli") X(SHR_U, "shr.u64", "lli") X(DIV_U, "div.u64", "lll") \
  X(AND_W, "and.b32", "www") X(OR_W, "or.b32", "www") X(XOR_W, "xor.b32", "www") \
  X(AND_P, "and.pred", "ppp") X(OR_P, "or.pred", "ppp") X(NOT_P, "not.pred", "pp") X(SELP_L, "selp.b64", "lllp") X(SELP_W, "selp.b32", "wwwp") \
  X(EQ_S, "setp.eq.s64", "pll") X(NE_S, "setp.ne.s64", "pll") X(LT_S, "setp.lt.s64", "pll") X(LE_S, "setp.le.s64", "pll") X(GT_S, "setp.gt.s64", "pll") X(GE_S, "setp.ge.s64", "pll") \
  X(EQ_U, "setp.eq.u64", "pll") X(NE_U, "setp.ne.u64", "pll") X(LT_U, "setp.lt.u64", "pll") X(LE_U, "setp.le.u64", "pll") X(GT_U, "setp.gt.u64", "pll") X(GE_U, "setp.ge.u64", "pll") \
  X(EQ_W, "setp.eq.u32", "pww") X(NE_W, "setp.ne.u32", "pww") X(LT_W, "setp.lt.u32", "pww") X(LE_W, "setp.le.u32", "pww") X(GT_W, "setp.gt.u32", "pww") X(GE_W, "setp.ge.u32", "pww") \
  X(EQ_D, "setp.eq.f64", "pdd") X(NE_D, "setp.neu.f64", "pdd") X(LT_D, "setp.lt.f64", "pdd") X(LE_D, "setp.le.f64", "pdd") X(GT_D, "setp.gt.f64", "pdd") X(GE_D, "setp.ge.f64", "pdd") \
  X(EQ_F, "setp.eq.f32", "pff") X(NE_F, "setp.neu.f32", "pff") X(LT_F, "setp.lt.f32", "pff") X(LE_F, "setp.le.f32", "pff") X(GT_F, "setp.gt.f32", "pff") X(GE_F, "setp.ge.f32", "pff") \
  X(S32, "cvt.s64.s32", "ll") X(S16, "cvt.s64.s16", "ll") X(S8, "cvt.s64.s8", "ll") X(U32, "cvt.u64.u32", "l?") X(U16, "cvt.u64.u16", "ll") X(U8, "cvt.u64.u8", "ll") X(W_L, "cvt.u32.u64", "wl") \
  X(D_L, "cvt.rn.f64.s64", "dl") X(F_L, "cvt.rn.f32.s64", "fl") X(D_F, "cvt.f64.f32", "df") X(F_D, "cvt.rn.f32.f64", "fd") \
  X(FLOOR_D, "cvt.rmi.f64.f64", "dd") X(FLOOR_F, "cvt.rmi.f32.f32", "ff") X(TRUNC_D, "cvt.rzi.f64.f64", "dd") X(TRUNC_F, "cvt.rzi.f32.f32", "ff") \
  X(L_D, "cvt.rzi.s64.f64", "ld") X(L_F, "cvt.rzi.s64.f32", "lf") \
  X(ADD_D, "add.rn.f64", "ddd") X(SUB_D, "sub.rn.f64", "ddd") X(MUL_D, "mul.rn.f64", "ddd") X(DIV_D, "div.rn.f64", "ddd") X(SQRT_D, "sqrt.rn.f64", "dd") \
  X(ADD_F, "add.rn.f32", "fff") X(SUB_F, "sub.rn.f32", "fff") X(MUL_F, "mul.rn.f32", "fff") X(DIV_F, "div.rn.f32", "fff") X(SQRT_F, "sqrt.rn.f32", "ff") \
  X(NEG_D, "neg.f64", "dd") X(ABS_D, "abs.f64", "dd") X(NEG_F, "neg.f32", "ff") X(ABS_F, "abs.f32", "ff") \
  X(SIGN_D, "copysign.f64", "ddd") X(SIGN_F, "copysign.f32", "fff") \
  X(FIN_D, "testp.finite.f64", "pd") X(FIN_F, "testp.finite.f32", "pf") X(NAN_D, "testp.notanumber.f64", "pd") X(NAN_F, "testp.notanumber.f32", "pf")
enum {
  PX_NONE,
#define X(n, s, t) PX_##n,
  PX_ALU(X)
#undef X
  PX_SPECIAL, PX_PARAM, PX_LOAD, PX_STORE, PX_ATOM, PX_RED, PX_BRA, PX_RET,   /* (V8a: atom.global.add.u32, red.global.min.u32) */
  PX_CALL, PX_GOT, PX_ARG, PX_YIELD };   /* (V8b) a call, a word of its result; in a function a parameter, a word of the result */
static const struct { const char *name, *sig; } px_forms[] = {
  { "", "" },
#define X(n, s, t) { s, t },
  PX_ALU(X)
#undef X
};
enum { PXM_U8 = 1, PXM_S8, PXM_U16, PXM_S16, PXM_U32, PXM_S32, PXM_U64, PXM_S64, PXM_F32, PXM_F64 };
static const struct { const char *name; int size; const char *regs; } px_mem[] = {   /* the types of an access: the bytes, the registers that hold one */
  { "", 0, "" }, { "u8", 1, "lw" }, { "s8", 1, "l" }, { "u16", 2, "l" }, { "s16", 2, "l" }, { "u32", 4, "lw" }, { "s32", 4, "l" }, { "u64", 8, "l" }, { "s64", 8, "l" }, { "f32", 4, "f" }, { "f64", 8, "d" } };
typedef struct { short op, mem, special; int guard, guard_not; int r[5]; int64_t offset; int target; int line; unsigned long ran, passed; } px_ins;   /* ran, passed: under PX_COUNT, how often it was run, and passed over by its guard */
#ifdef PX_COUNT
#define PX_COUNTED(x) (x)++
#else
#define PX_COUNTED(x) (void)0
#endif
typedef struct { char name[24]; int type; } px_reg;
typedef struct { int at, dims, width; } px_row;
#define PX_WORDS 8   /* the words of a function's result, at most */
typedef struct px_text {
  struct px_text *fn; int nfn; char name[24]; int given, got; uint8_t arg[4], res[PX_WORDS];   /* (V8b) the functions before the kernel; of a function its name, parameters and words of result, and (V8c) their types: PX_L, PX_D */
  px_ins *ins; int nins; px_reg *reg; int nreg, nnamed; uint64_t *fixed;   /* registers, behind them the immediate operands */
  px_row *row; int nrows; int result_bytes; int loop;                       /* loop: the instruction at PA_NEXT */
  uint8_t *head;                                                            /* a register written before the loop */
  char why[200];
} px_text;
/* a range an access may lie in: program addresses, and how far the device's view of it lies from them */
typedef struct { uintptr_t p; size_t n; intptr_t view; } px_range;

static int px_type_of(char c) { return c == 'l' ? PX_L : c == 'w' ? PX_W : c == 'd' ? PX_D : c == 'f' ? PX_F : c == 'p' ? PX_P : 0; }
static int px_find(px_text *t, const char *n, size_t len) {
  for (int i = 1; i < t->nnamed; i++) if (strlen(t->reg[i].name) == len && !memcmp(t->reg[i].name, n, len)) return i;
  return 0;
}
static int px_new(px_text *t, const char *n, size_t len, int type, uint64_t value) {
  if (len >= sizeof t->reg[0].name) return 0;
  if (t->nreg % 256 == 0) {
    t->reg = realloc(t->reg, (size_t)(t->nreg + 256) * sizeof *t->reg); t->fixed = realloc(t->fixed, (size_t)(t->nreg + 256) * sizeof *t->fixed);
    if (!t->reg || !t->fixed) abort();
  }
  px_reg *r = &t->reg[t->nreg]; memset(r, 0, sizeof *r); memcpy(r->name, n, len); r->type = type; t->fixed[t->nreg] = value;
  return t->nreg++;
}
/* an operand: a register of the type, or an immediate written for it (a decimal or hexadecimal integer, U behind it or not; 0d
   and sixteen digits, 0f and eight), kept as a register that is never written; 0 where it is neither */
static int px_operand(px_text *t, const char *s, size_t n, int type) {
  if (n && s[0] == '%') { int r = px_find(t, s, n); return r && t->reg[r].type == type ? r : 0; }
  char b[40]; if (n == 0 || n >= sizeof b) return 0;
  memcpy(b, s, n); b[n] = 0; char *e = b; uint64_t v;
  if (type == PX_D) { if (n != 18 || b[0] != '0' || b[1] != 'd') return 0; v = strtoull(b + 2, &e, 16); if (*e) return 0; }
  else if (type == PX_F) { if (n != 10 || b[0] != '0' || b[1] != 'f') return 0; v = strtoull(b + 2, &e, 16); if (*e) return 0; }
  else if (type == PX_L || type == PX_W) {
    if (b[0] == '-') v = (uint64_t)strtoll(b, &e, 10); else v = strtoull(b, &e, b[1] == 'x' ? 16 : 10);
    if (e == b || (*e && strcmp(e, "U"))) return 0;
    if (type == PX_W) { if (v >> 32) return 0; }
    else if (!*e && b[1] != 'x' && b[0] != '-' && v > INT64_MAX) return 0;   /* (a decimal literal beyond the signed integers needs its U) */
  } else return 0;
  return px_new(t, "", 0, type, v);
}
static int px_bad(px_text *t, int line, const char *what, const char *s, size_t n) {
  snprintf(t->why, sizeof t->why, "line %d: %s: %.*s", line, what, (int)(n > 100 ? 100 : n), s); return 0;
}
typedef struct { const char *p; size_t n; } px_word;
/* the operands of an instruction: the pieces between commas, without the blanks around them */
static int px_split(const char *s, size_t n, px_word *w, int max) {
  int k = 0; const char *e = s + n;
  while (s < e) {
    const char *c = memchr(s, ',', (size_t)(e - s)); const char *f = c ? c : e;
    while (s < f && *s == ' ') s++;
    const char *g = f; while (g > s && g[-1] == ' ') g--;
    if (k == max) return -1;
    w[k].p = s; w[k].n = (size_t)(g - s); k++;
    s = c ? c + 1 : e;
  }
  return k;
}
static const char *const px_entry = ".visible .entry pa_vecbody(.param .u64 p_rec, .param .u64 p_rows, .param .u64 p_res, .param .u64 p_flag, .param .u64 p_marks, .param .u64 p_first, .param .u64 p_last, .param .u64 p_c0, .param .u64 p_by)";
#define PX_PARAMS 9
static const char *const px_params[PX_PARAMS] = { "[p_rec]", "[p_rows]", "[p_res]", "[p_flag]", "[p_marks]", "[p_first]", "[p_last]", "[p_c0]", "[p_by]" };
static const char *const px_specials[4] = { "%ctaid.x", "%ntid.x", "%tid.x", "%nctaid.x" };
/* (V8b) the lines of a call: a block that holds the array of the result, the call, and loads of its words.  1 the line is one of them
   (taken), 0 it is none, -1 it breaks the form.  in: the instruction it makes, op 0 none; *state: 0 outside, 1 behind the
   brace, 2 behind the array, 3 behind the call of the first function, 4 of the second and so on */
static int px_call_line(px_text *t, const px_text *all, const char *p, size_t n, px_ins *in, int *state, int *words) {
  char b[160]; int k = 0;
  if (n >= sizeof b) return 0;
  memcpy(b, p, n); b[n] = 0;
  if (!strcmp(b, "  {")) { if (*state) return -1; *state = 1; return 1; }
  if (!strcmp(b, "  }")) { if (*state < 3) return -1; *state = 0; return 1; }
  if (!*state) return 0;
  if (*state == 1) { if (sscanf(b, "    .param .align 8 .b8 pa_r[%d];%n", words, &k) != 1 && sscanf(b, "    .param .align 8 .b8 q[%d];%n", words, &k) != 1) return -1;
                     *state = 2; return k == (int)n && *words % 8 == 0 ? 1 : -1; }
  if (*state == 2) {
    char f[24], a[5][24]; int na = 0; const char *s = strchr(b, ','); size_t fl;
    if ((strncmp(b, "    call (pa_r), ", 17) && strncmp(b, "    call (q), ", 14)) || !s) return -1;
    s += 2; fl = strcspn(s, ","); if (fl >= sizeof f) return -1;
    memcpy(f, s, fl); f[fl] = 0; s += fl; if (strncmp(s, ", (", 3)) return -1;
    for (s += 3; na < 5; ) { size_t l = strcspn(s, ",)"); if (l >= sizeof a[0]) return -1; memcpy(a[na], s, l); a[na++][l] = 0; s += l; if (*s == ')') break; if (strncmp(s, ", ", 2)) return -1; s += 2; }
    if (strcmp(s, ");")) return -1;
    in->special = -1; for (int i = 0; i < all->nfn; i++) if (!strcmp(all->fn[i].name, f)) in->special = (short)i;
    if (in->special < 0 || all->fn[in->special].given != na || 8 * all->fn[in->special].got != *words || na > 4) return -1;
    for (int i = 0; i < na; i++) if (!(in->r[i + 1] = px_operand(t, a[i], strlen(a[i]), all->fn[in->special].arg[i]))) return -1;
    in->op = PX_CALL; *state = 3 + in->special; return 1;
  }
  char to[24], from[8], ty; int at;
  if (sscanf(b, "    ld.param.%c64 %23[^,], [%7[a-z_]+%d];%n", &ty, to, from, &at, &k) != 4 || k != (int)n || at < 0 || at % 8 || at >= *words) return -1;
  int is = ty == 'b' ? PX_L : ty == 'f' ? PX_D : -1, was = all->fn[*state - 3].res[at / 8]; if (is < 0 || (was && was != is)) return -1;   /* (a word that no store writes has no type: the run tells it) */
  in->op = PX_GOT; in->offset = at / 8; in->r[0] = *to == '%' ? px_operand(t, to, strlen(to), ty == 'f' ? PX_D : PX_L) : 0;
  return in->r[0] ? 1 : -1;
}
/* the text read: 1, or 0 with the reason; all: the text whose function t is (t itself where it is the whole text) */
static int px_read_part(px_text *t, px_text *all, const char *text, int line);
static int px_read(px_text *t, const char *text) { memset(t, 0, sizeof *t); return px_read_part(t, t, text, 0); }
static int px_read_part(px_text *t, px_text *all, const char *text, int line) {
  int function = t != all, block = 0, words = 0;
  (void)px_new(t, "", 0, 0, 0);   /* (register 0: none) */
  typedef struct { char name[24]; int at; } label; label *lab = NULL; int nlab = 0;
  typedef struct { char name[24]; int ins; } wants; wants *want = NULL; int nwant = 0;
  int stage = function ? 1 : 0, ok = 1; int cap = 0; int version = 0, target = 0, address = 0;
  for (const char *s = text; ok && *s; ) {
    size_t n = strcspn(s, "\n"); const char *l = s; s += n; if (*s) s++; line++;
    if (n == 0) continue;
    if (!strncmp(l, "//", 2)) {
      px_row r; int b;
      if (sscanf(l, "// row: descriptor at %d of the record, %d dimensions, %d bytes an element", &r.at, &r.dims, &r.width) == 3) {
        if (r.at < 0 || r.dims < 1 || r.width < 1) { ok = px_bad(t, line, "a row's comment", l, n); break; }
        t->row = realloc(t->row, (size_t)(t->nrows + 1) * sizeof *t->row); if (!t->row) abort();
        t->row[t->nrows++] = r;
      } else if (sscanf(l, "// result: %d bytes an element", &b) == 1) t->result_bytes = b;
      continue;
    }
    if (stage == 0) {
      if (n == 12 && !memcmp(l, ".version 6.0", n)) version++;
      else if (n == 13 && !memcmp(l, ".target sm_60", n)) target++;
      else if (n == 16 && !memcmp(l, ".address_size 64", n)) address++;
      else if (n == strlen(px_entry) && !memcmp(l, px_entry, n)) stage = 1;
      else if (n > 6 && !memcmp(l, ".func ", 6)) {   /* (V8b) a function: read as a text of its own, to its closing brace */
        px_text f; memset(&f, 0, sizeof f); int bytes = 0, k = 0; const char *e = strstr(l, "\n}\n"), *q;
        if (!e || sscanf(l, ".func (.param .align 8 .b8 r[%d]) %23[a-z_0-9](%n", &bytes, f.name, &k) != 2 || !k || bytes % 8 || bytes < 8 || bytes > 8 * PX_WORDS) { ok = px_bad(t, line, "a function's head", l, n); break; }
        for (q = l + k; f.given < 4; f.given++) {
          int real = 0, wn = 0; char want[40];
          for (; real < 2; real++) { wn = snprintf(want, sizeof want, "%s.param .%s p%d", f.given ? ", " : "", real ? "f64" : "b64", f.given + 1); if (!strncmp(q, want, (size_t)wn)) break; }
          if (real == 2) break;
          f.arg[f.given] = real ? PX_D : PX_L; q += wn;
        }
        if (*q != ')' || q + 1 != l + n || f.given < 1) { ok = px_bad(t, line, "a function's parameters", l, n); break; }
        for (int i = 0; i < t->nfn; i++) if (!strcmp(t->fn[i].name, f.name)) ok = px_bad(t, line, "a function twice", l, n);
        size_t len = (size_t)(e + 3 - s); char *part = malloc(len + 1); if (!part) abort();
        memcpy(part, s, len); part[len] = 0; f.got = bytes / 8;
        if (ok && !px_read_part(&f, t, part, line)) { snprintf(t->why, sizeof t->why, "%s", f.why); ok = 0; }
        for (const char *c = part; *c; c++) line += *c == '\n';
        free(part); s = e + 3;
        t->fn = realloc(t->fn, (size_t)(t->nfn + 1) * sizeof *t->fn); if (!t->fn) abort();
        t->fn[t->nfn++] = f;
      }
      else ok = px_bad(t, line, "a line before the kernel that is no directive of its head", l, n);
      continue;
    }
    if (stage == 1) { if (n == 1 && *l == '{') stage = 2; else ok = px_bad(t, line, "the kernel does not open", l, n); continue; }
    if (stage == 3) { ok = px_bad(t, line, "a line behind the kernel", l, n); continue; }
    if (n == 1 && *l == '}') { stage = 3; t->nnamed = t->nnamed ? t->nnamed : t->nreg; continue; }
    if (l[0] != ' ' && l[n - 1] == ':') {
      if (n - 1 >= sizeof lab[0].name) { ok = px_bad(t, line, "a label", l, n); break; }
      for (int i = 0; i < nlab; i++) if (strlen(lab[i].name) == n - 1 && !memcmp(lab[i].name, l, n - 1)) ok = px_bad(t, line, "a label twice", l, n);
      lab = realloc(lab, (size_t)(nlab + 1) * sizeof *lab); if (!lab) abort();
      memset(&lab[nlab], 0, sizeof lab[0]); memcpy(lab[nlab].name, l, n - 1); lab[nlab++].at = t->nins; continue;
    }
    if (t->nnamed || (n == 3 && !memcmp(l, "  {", 3))) {   /* (V8b) a call's block */
      px_ins c; memset(&c, 0, sizeof c); c.line = line; if (!t->nnamed) t->nnamed = t->nreg;
      int k = px_call_line(t, all, l, n, &c, &block, &words);
      if (k < 0) { ok = px_bad(t, line, "a call", l, n); break; }
      if (k) {
        if (c.op) { if (t->nins == cap) { cap = cap ? 2 * cap : 256; t->ins = realloc(t->ins, (size_t)cap * sizeof *t->ins); if (!t->ins) abort(); } t->ins[t->nins++] = c; }
        continue;
      }
    }
    if (n < 4 || l[0] != ' ' || l[1] != ' ' || l[n - 1] != ';') { ok = px_bad(t, line, "no line of a kernel", l, n); break; }
    const char *p = l + 2; size_t left = n - 3;
    if (left > 5 && !strncmp(p, ".reg ", 5)) {   /* registers: a type, names or a family <n> (its members 0 to n - 1) */
      if (t->nnamed) { ok = px_bad(t, line, "a register declared behind an instruction", l, n); break; }
      p += 5; left -= 5; int ty = 0; size_t tn = strcspn(p, " ");
      if (tn == 4 && !memcmp(p, ".b64", 4)) ty = PX_L; else if (tn == 4 && !memcmp(p, ".b32", 4)) ty = PX_W; else if (tn == 4 && !memcmp(p, ".f64", 4)) ty = PX_D;
      else if (tn == 4 && !memcmp(p, ".f32", 4)) ty = PX_F; else if (tn == 5 && !memcmp(p, ".pred", 5)) ty = PX_P;
      if (!ty) { ok = px_bad(t, line, "a register's type", l, n); break; }
      px_word w[32]; int k = px_split(p + tn, left - tn, w, 32);
      for (int i = 0; i < k && ok; i++) {
        const char *a = memchr(w[i].p, '<', w[i].n); int members = a ? atoi(a + 1) : 0; size_t len = a ? (size_t)(a - w[i].p) : w[i].n; char b[40];
        if (len == 0 || len > 14 || *w[i].p != '%' || (a && members < 1)) { ok = px_bad(t, line, "a register's name", w[i].p, w[i].n); break; }
        for (int m = 0; m < (a ? members : 1) && ok; m++) {
          int bn = a ? snprintf(b, sizeof b, "%.*s%d", (int)len, w[i].p, m) : snprintf(b, sizeof b, "%.*s", (int)len, w[i].p);
          for (int q = 1; q < t->nreg; q++) if (!strcmp(t->reg[q].name, b)) ok = px_bad(t, line, "a register declared twice", b, (size_t)bn);
          if (ok && !px_new(t, b, (size_t)bn, ty, 0)) ok = px_bad(t, line, "a register's name", b, (size_t)bn);
        }
      }
      if (k <= 0) ok = px_bad(t, line, "no register", l, n);
      continue;
    }
    if (!t->nnamed) t->nnamed = t->nreg;   /* (the first instruction: the registers are declared) */
    px_ins in; memset(&in, 0, sizeof in); in.line = line;
    if (*p == '@') {
      p++; left--; if (*p == '!') { in.guard_not = 1; p++; left--; }
      size_t g = strcspn(p, " "); in.guard = px_find(t, p, g);
      if (!in.guard || t->reg[in.guard].type != PX_P || g >= left) { ok = px_bad(t, line, "a guard", l, n); break; }
      p += g + 1; left -= g + 1;
    }
    size_t on = strcspn(p, " ;"); if (on > left) on = left;
    const char *rest = p + on; size_t rn = left - on; px_word w[5]; int k = px_split(rest, rn, w, 5);
    if (on == 3 && !memcmp(p, "ret", 3)) { in.op = PX_RET; if (k != 0) ok = px_bad(t, line, "an operand of ret", l, n); }
    else if (on == 3 && !memcmp(p, "bra", 3)) {
      in.op = PX_BRA; if (k != 1 || w[0].n >= sizeof want[0].name) { ok = px_bad(t, line, "a branch", l, n); break; }
      want = realloc(want, (size_t)(nwant + 1) * sizeof *want); if (!want) abort();
      memset(&want[nwant], 0, sizeof want[0]); memcpy(want[nwant].name, w[0].p, w[0].n); want[nwant++].ins = t->nins;
    } else if (function && on == 12 && (!memcmp(p, "ld.param.b64", 12) || !memcmp(p, "ld.param.f64", 12))) {   /* (V8b) [pN] */
      in.op = PX_ARG; in.special = k == 2 && w[1].n == 4 && w[1].p[0] == '[' && w[1].p[1] == 'p' && w[1].p[3] == ']' ? (short)(w[1].p[2] - '1') : -1;
      int ty = p[9] == 'f' ? PX_D : PX_L;
      in.r[0] = k == 2 && *w[0].p == '%' ? px_operand(t, w[0].p, w[0].n, ty) : 0; if (!in.r[0] || in.special < 0 || in.special >= t->given || t->arg[in.special] != ty) ok = px_bad(t, line, "a parameter's load", l, n);
    } else if (function && on == 12 && (!memcmp(p, "st.param.b64", 12) || !memcmp(p, "st.param.f64", 12))) {   /* [r+N] */
      int at = -1, e = 0, ty = p[9] == 'f' ? PX_D : PX_L; char b[24] = ""; if (k == 2 && w[0].n < sizeof b) memcpy(b, w[0].p, w[0].n);
      if (sscanf(b, "[r+%d]%n", &at, &e) != 1 || e != (int)w[0].n || at < 0 || at % 8 || at / 8 >= t->got) { ok = px_bad(t, line, "a word of the result", l, n); break; }
      in.op = PX_YIELD; in.offset = at / 8; in.r[1] = px_operand(t, w[1].p, w[1].n, ty); if (!in.r[1] || (t->res[at / 8] && t->res[at / 8] != ty)) ok = px_bad(t, line, "a word of the result", l, n); t->res[at / 8] = (uint8_t)ty;
    } else if (function && (on == 7 && !memcmp(p, "mov.u32", 7))) { ok = px_bad(t, line, "a special register in a function", l, n);
    } else if (function && (strstr(p, ".global.") && strstr(p, ".global.") < p + on)) { ok = px_bad(t, line, "an access of memory in a function", l, n);
    } else if (on == 7 && !memcmp(p, "mov.u32", 7)) {
      in.op = PX_SPECIAL; in.special = -1; for (int i = 0; i < 4 && k == 2; i++) if (w[1].n == strlen(px_specials[i]) && !memcmp(w[1].p, px_specials[i], w[1].n)) in.special = (short)i;
      in.r[0] = k == 2 && w[0].n && *w[0].p == '%' ? px_operand(t, w[0].p, w[0].n, PX_W) : 0; if (!in.r[0] || in.special < 0) ok = px_bad(t, line, "a special register", l, n);
    } else if (on == 12 && !memcmp(p, "ld.param.u64", 12)) {
      in.op = PX_PARAM; in.special = -1; for (int i = 0; i < PX_PARAMS && k == 2; i++) if (w[1].n == strlen(px_params[i]) && !memcmp(w[1].p, px_params[i], w[1].n)) in.special = (short)i;
      in.r[0] = k == 2 && *w[0].p == '%' ? px_operand(t, w[0].p, w[0].n, PX_L) : 0; if (!in.r[0] || in.special < 0) ok = px_bad(t, line, "a parameter's load", l, n);
    } else if (on > 10 && (!memcmp(p, "ld.global.", 10) || !memcmp(p, "st.global.", 10))) {
      in.op = *p == 'l' ? PX_LOAD : PX_STORE; const px_word *v = &w[in.op == PX_LOAD ? 0 : 1], *a = &w[in.op == PX_LOAD ? 1 : 0];
      for (int i = 1; i < (int)(sizeof px_mem / sizeof *px_mem); i++) if (strlen(px_mem[i].name) == on - 10 && !memcmp(px_mem[i].name, p + 10, on - 10)) in.mem = (short)i;
      if (k != 2 || !in.mem || a->n < 4 || a->p[0] != '[' || a->p[a->n - 1] != ']') { ok = px_bad(t, line, "an access", l, n); break; }
      const char *plus = memchr(a->p, '+', a->n); size_t bn = plus ? (size_t)(plus - a->p) - 1 : a->n - 2;
      in.r[1] = a->p[1] == '%' ? px_operand(t, a->p + 1, bn, PX_L) : 0; if (plus) in.offset = strtoll(plus + 1, NULL, 10);
      if (v->n && *v->p == '%') for (const char *c = px_mem[in.mem].regs; *c && !in.r[0]; c++) in.r[0] = px_operand(t, v->p, v->n, px_type_of(*c));
      if (!in.r[0] || !in.r[1]) ok = px_bad(t, line, "an access", l, n);
    } else if (on == 19 && !memcmp(p, "atom.global.add.u32", 19)) {
      in.op = PX_ATOM; if (k != 3 || w[1].n < 4 || w[1].p[0] != '[' || w[1].p[w[1].n - 1] != ']') { ok = px_bad(t, line, "an access", l, n); break; }
      in.r[0] = *w[0].p == '%' ? px_operand(t, w[0].p, w[0].n, PX_W) : 0; in.r[1] = px_operand(t, w[1].p + 1, w[1].n - 2, PX_L); in.r[2] = px_operand(t, w[2].p, w[2].n, PX_W);
      if (!in.r[0] || !in.r[1] || !in.r[2]) ok = px_bad(t, line, "an access", l, n);
    } else if (on == 18 && !memcmp(p, "red.global.min.u32", 18)) {
      in.op = PX_RED; if (k != 2 || w[0].n < 6 || w[0].p[0] != '[' || w[0].p[w[0].n - 1] != ']') { ok = px_bad(t, line, "an access", l, n); break; }
      const char *plus = memchr(w[0].p, '+', w[0].n); if (plus) in.offset = strtoll(plus + 1, NULL, 10);
      in.r[1] = px_operand(t, w[0].p + 1, plus ? (size_t)(plus - w[0].p) - 1 : w[0].n - 2, PX_L); in.r[2] = px_operand(t, w[1].p, w[1].n, PX_W);
      if (!in.r[1] || !in.r[2]) ok = px_bad(t, line, "an access", l, n);
    } else {
      for (int i = 1; i < (int)(sizeof px_forms / sizeof *px_forms) && !in.op; i++) if (strlen(px_forms[i].name) == on && !memcmp(px_forms[i].name, p, on)) in.op = (short)i;
      if (!in.op) { ok = px_bad(t, line, "an instruction the interpreter does not know", l, n); break; }
      const char *sig = px_forms[in.op].sig;
      if (k != (int)strlen(sig)) { ok = px_bad(t, line, "the number of its operands", l, n); break; }
      for (int i = 0; i < k && ok; i++) {
        if (i == 0 && *w[0].p != '%') { ok = px_bad(t, line, "its result is no register", l, n); break; }
        if (sig[i] == 'i' && *w[i].p == '%') { in.r[i] = px_operand(t, w[i].p, w[i].n, PX_W); if (!in.r[i]) ok = px_bad(t, line, "a shift's distance", l, n); continue; }   /* (V8b) */
        if (sig[i] == 'i') { in.offset = atoi(w[i].p); if (in.offset < 1 || in.offset > 63) ok = px_bad(t, line, "a shift's distance", l, n); continue; }
        in.r[i] = sig[i] == '?' ? px_operand(t, w[i].p, w[i].n, PX_W) : px_operand(t, w[i].p, w[i].n, px_type_of(sig[i]));
        if (!in.r[i] && sig[i] == '?') in.r[i] = px_operand(t, w[i].p, w[i].n, PX_L);
        if (!in.r[i]) ok = px_bad(t, line, "an operand that is not of its type", l, n);
      }
    }
    if (!ok) break;
    if (t->nins == cap) { cap = cap ? 2 * cap : 256; t->ins = realloc(t->ins, (size_t)cap * sizeof *t->ins); if (!t->ins) abort(); }
    t->ins[t->nins++] = in;
  }
  if (ok && block) ok = px_bad(t, line, "a call", "its block is open", 17);
  if (ok && function) {
    if (stage != 3 || t->nins == 0) ok = px_bad(t, line, "the function", "missing", 7);
  } else if (ok && (stage != 3 || version != 1 || target != 1 || address != 1 || t->result_bytes < 1 || t->nins == 0)) ok = px_bad(t, line, "the kernel, its head or the bytes of its result", "missing", 7);
  t->loop = -1;
  for (int i = 0; i < nlab; i++) if (!strcmp(lab[i].name, "PA_NEXT")) t->loop = lab[i].at;
  if (ok && t->loop < 0 && !function) ok = px_bad(t, line, "the label PA_NEXT", "missing", 7);
  for (int i = 0; i < nwant && ok; i++) {
    int at = -1; for (int q = 0; q < nlab; q++) if (!strcmp(lab[q].name, want[i].name)) at = lab[q].at;
    if (at < 0 || at >= t->nins) ok = px_bad(t, t->ins[want[i].ins].line, "a branch to no label", want[i].name, strlen(want[i].name));
    t->ins[want[i].ins].target = at;
  }
  if (ok && t->ins[t->nins - 1].op != PX_RET) ok = px_bad(t, line, "the end of the kernel", "no ret", 6);
  t->head = calloc((size_t)t->nreg + 1, 1); if (!t->head) abort();
  if (ok && !function) {   /* what is written before the loop: not written in it, but %j */
    int j = px_find(t, "%j", 2);
    for (int i = 0; i < t->loop; i++) {
      const px_ins *x = &t->ins[i]; if (x->op == PX_BRA || x->op == PX_RET || x->op == PX_STORE || x->op == PX_ATOM || x->op == PX_RED || x->op == PX_CALL || x->guard) { ok = px_bad(t, x->line, "before the loop", "a branch, a store or a guard", 27); break; }
      t->head[x->r[0]] = 1;
    }
    for (int i = t->loop; i < t->nins && ok; i++) {
      const px_ins *x = &t->ins[i];
      if (x->op != PX_BRA && x->op != PX_RET && x->op != PX_STORE && x->op != PX_RED && x->op != PX_CALL && t->head[x->r[0]] && x->r[0] != j) ok = px_bad(t, x->line, "written in the loop and before it", t->reg[x->r[0]].name, strlen(t->reg[x->r[0]].name));
    }
    for (int i = t->nnamed; i < t->nreg; i++) t->head[i] = 1;   /* (the immediate operands) */
  }
  free(lab); free(want);
  return ok;
}

static inline double px_d(uint64_t v) { double x; memcpy(&x, &v, 8); return x; }
static inline float px_f(uint64_t v) { uint32_t w = (uint32_t)v; float x; memcpy(&x, &w, 4); return x; }
static inline uint64_t px_ud(double x) { uint64_t v; memcpy(&v, &x, 8); return v; }
static inline uint64_t px_uf(float x) { uint32_t w; memcpy(&w, &x, 4); return w; }
/* A device that does one thing wrongly in the texts of loops (PA68_FAKE_DRIVER=form:FORM[/HOW], fakecuda.c; tests/tools/wrongdev-check.py):
     FORM         the form of an instruction, a load or a store among them: another result once in eight times (the last bit, a truth value inverted)
     FORM/tiny    its real operands below the normal range count as zeros of their signs
     FORM/real    a quotient or a remainder of integers goes by way of binary64 where the first operand lies beyond 2 ** 53
     FORM/modulo  the distance of a shift counts modulo 64
     fused.f64, fused.f32   a product and the sum or difference it goes into are rounded once */
enum { PX_ODD = 1, PX_TINY, PX_REAL, PX_MODULO, PX_FUSED };
static int px_wrong, px_wrong_mem, px_wrong_how;   /* the form (0: none), the kind of a load or a store, what is wrong with it */
static int px_wrong_word(const char *w) {   /* 1, or 0 where there is no such form */
  char b[64]; snprintf(b, sizeof b, "%s", w); char *s = strchr(b, '/'); if (s) *s++ = 0;
  px_wrong = 0; px_wrong_how = !s ? PX_ODD : !strcmp(s, "tiny") ? PX_TINY : !strcmp(s, "real") ? PX_REAL : !strcmp(s, "modulo") ? PX_MODULO : 0;
  if (!strcmp(b, "fused.f64")) { px_wrong = PX_MUL_D; px_wrong_how = PX_FUSED; } else if (!strcmp(b, "fused.f32")) { px_wrong = PX_MUL_F; px_wrong_how = PX_FUSED; }
  else if (!strcmp(b, "atom.global.add.u32")) px_wrong = PX_ATOM; else if (!strcmp(b, "red.global.min.u32")) px_wrong = PX_RED;
  else if (!strncmp(b, "ld.global.", 10) || !strncmp(b, "st.global.", 10)) {
    for (int i = 1; i < (int)(sizeof px_mem / sizeof *px_mem); i++) if (!strcmp(px_mem[i].name, b + 10)) { px_wrong = b[0] == 'l' ? PX_LOAD : PX_STORE; px_wrong_mem = i; }
  } else for (int i = 1; i < (int)(sizeof px_forms / sizeof *px_forms); i++) if (px_forms[i].name[0] && !strcmp(px_forms[i].name, b)) px_wrong = i;
  return px_wrong != 0 && px_wrong_how != 0;
}
static uint64_t px_other(uint64_t v, int type) {   /* the result, once in eight times another (by chance and not by the operands: those of a selection are often two constants) */
  static uint64_t h = 0x9e3779b97f4a7c15ull; h ^= h << 13; h ^= h >> 7; h ^= h << 17;
  if (h >> 61) return v;
  return type == PX_P ? !v : (type == PX_D && !isfinite(px_d(v))) || (type == PX_F && !isfinite(px_f(v))) ? v : v ^ 1;
}
static uint64_t px_tiny(uint64_t v, int type) {
  return type == PX_F && !(v & 0x7f800000u) ? v & 0x80000000u : type == PX_D && !(v & 0x7ff0000000000000ull) ? v & 1ull << 63 : v;
}
/* what a launch gives every thread, and where the thread stands in the grid */
typedef struct { const uint64_t *args; unsigned blocks, threads, block, thread; const px_range *read; int nread; const px_range *written; int nwritten; px_range head; uint64_t *yield; } px_env;
/* one thread through the kernel, or (V8b) one call of a function: r, def, was the registers, whether each is written, and what was
   written before the loop; 1, or 0 with the reason in all->why */
static int px_frame(px_text *t, px_text *all, uint64_t *r, uint8_t *def, uint8_t *was, const px_env *v_) {
  const uint64_t *args = v_->args; unsigned blocks = v_->blocks, threads = v_->threads, block = v_->block, thread = v_->thread;
  const px_range *read = v_->read, *written = v_->written; int nread = v_->nread, nwritten = v_->nwritten, ok = 1; px_range head = v_->head;
  uint64_t got[PX_WORDS] = { 0 }; int ngot = 0; unsigned yielded = 0;
  int j = px_find(t, "%j", 2);
  double *factors = px_wrong_how == PX_FUSED ? calloc((size_t)t->nreg * 2 + 1, sizeof *factors) : NULL; uint8_t *product = factors ? calloc((size_t)t->nreg + 1, 1) : NULL;   /* (fused: which registers hold a product, and of what) */
#define BREAKS(...) do { int k_ = snprintf(all->why, sizeof all->why, "line %d: ", x->line); snprintf(all->why + k_, sizeof all->why - (size_t)k_, __VA_ARGS__); ok = 0; goto out; } while (0)
#define A r[x->r[1]]
#define B r[x->r[2]]
#define SA ((int64_t)A)
#define SB ((int64_t)B)
#define DA px_d(A)
#define DB px_d(B)
#define FA px_f(A)
#define FB px_f(B)
#define TO r[x->r[0]]
  {
    memset(def, 0, (size_t)t->nreg); for (int i = t->nnamed; i < t->nreg; i++) def[i] = 1;
    int entered = 0;
    for (int at = 0;; at++) {
      if (at == t->loop) {   /* an iteration begins: only what was written before the loop, and %j, is there */
        if (!entered) { entered = 1; memcpy(was, def, (size_t)t->nreg); } else { memcpy(def, was, (size_t)t->nreg); def[j] = 1; }
      }
      px_ins *x = &t->ins[at];
      if (x->guard) { if (!def[x->guard]) BREAKS("%s read before it is written", t->reg[x->guard].name); if ((r[x->guard] != 0) == x->guard_not) { PX_COUNTED(x->passed); continue; } }
      PX_COUNTED(x->ran);
      if (x->op == PX_BRA) { at = x->target - 1; continue; }
      if (x->op == PX_RET) { if (yielded != (1u << t->got) - 1) BREAKS("%s returns before every word of its result is written", t->name); break; }
      for (int i = x->op == PX_STORE ? 0 : 1; i < 5; i++) if (x->r[i] && !def[x->r[i]]) BREAKS("%s read before it is written", t->reg[x->r[i]].name);
      const int odd = px_wrong && x->op == px_wrong && (!px_wrong_mem || x->mem == px_wrong_mem) ? px_wrong_how : 0;
      const uint64_t a0 = x->r[1] ? A : 0, b0 = x->r[2] ? B : 0;
      if (odd == PX_TINY) { if (x->r[1]) A = px_tiny(A, t->reg[x->r[1]].type); if (x->r[2]) B = px_tiny(B, t->reg[x->r[2]].type); }
      switch (x->op) {
        case PX_SPECIAL: TO = x->special == 0 ? block : x->special == 1 ? threads : x->special == 2 ? thread : blocks; break;
        case PX_PARAM: case PX_ARG: TO = args[x->special]; break;
        case PX_YIELD: v_->yield[x->offset] = A; yielded |= 1u << x->offset; continue;
        case PX_CALL: {   /* (V8b) */
          px_text *f = &all->fn[x->special]; uint64_t given[4]; px_env e = *v_;
          for (int i = 0; i < f->given; i++) given[i] = r[x->r[i + 1]];
          uint64_t *r2 = malloc((size_t)f->nreg * (sizeof *r2 + 1)); if (!r2) abort();
          memcpy(r2, f->fixed, (size_t)f->nreg * sizeof *r2); e.args = given; e.yield = got; ngot = f->got;
          ok = px_frame(f, all, r2, (uint8_t *)(r2 + f->nreg), NULL, &e); free(r2);
          if (!ok) goto out;
          continue;
        }
        case PX_GOT: if (x->offset >= ngot) BREAKS("a word that the call has not yielded"); TO = got[x->offset]; break;
        case PX_LOAD: case PX_STORE: {
          uintptr_t p = (uintptr_t)(A + (uint64_t)x->offset); size_t n = (size_t)px_mem[x->mem].size; char *q = NULL;
          const px_range *g = x->op == PX_LOAD ? read : written; int ng = x->op == PX_LOAD ? nread : nwritten;
          if (p % n) BREAKS("%s of %zu bytes at %#lx, which is no multiple of its size", x->op == PX_LOAD ? "a load" : "a store", n, (unsigned long)p);
          for (int i = 0; i < ng && !q; i++) if (p >= g[i].p && g[i].n >= n && p - g[i].p <= g[i].n - n) q = (char *)(p + (uintptr_t)g[i].view);
          if (!q) BREAKS("%s of %zu bytes at %#lx, outside %s", x->op == PX_LOAD ? "a load" : "a store", n, (unsigned long)p, x->op == PX_LOAD ? "the record and the rows it describes" : "the launch's part of the result, the flag and the marks");
          if (x->op == PX_LOAD) switch (x->mem) {
            case PXM_U8: { uint8_t v; memcpy(&v, q, 1); TO = v; break; } case PXM_S8: { int8_t v; memcpy(&v, q, 1); TO = (uint64_t)(int64_t)v; break; }
            case PXM_U16: { uint16_t v; memcpy(&v, q, 2); TO = v; break; } case PXM_S16: { int16_t v; memcpy(&v, q, 2); TO = (uint64_t)(int64_t)v; break; }
            case PXM_U32: case PXM_F32: { uint32_t v; memcpy(&v, q, 4); TO = v; break; } case PXM_S32: { int32_t v; memcpy(&v, q, 4); TO = (uint64_t)(int64_t)v; break; }
            default: { uint64_t v; memcpy(&v, q, 8); TO = v; }
          } else { uint64_t v = r[x->r[0]]; if (odd == PX_ODD) v = px_other(v, t->reg[x->r[0]].type); memcpy(q, &v, n); continue; }   /* (the low bytes) */
          break;
        }
        case PX_ATOM: case PX_RED: {
          uintptr_t p = (uintptr_t)(A + (uint64_t)x->offset); uint32_t v, y = (uint32_t)B;
          if (p % 4 || p < head.p || p - head.p > head.n - 4) BREAKS("an atomic operation at %#lx, outside the head of the marks", (unsigned long)p);
          char *q = (char *)(p + (uintptr_t)head.view); memcpy(&v, q, 4);
          uint32_t z = x->op == PX_ATOM ? v + y : y < v ? y : v; if (odd == PX_ODD && x->op == PX_RED) z = (uint32_t)px_other(z, PX_W); memcpy(q, &z, 4);
          if (x->op == PX_RED) continue;
          TO = v; break;
        }
        case PX_MOV_L: case PX_MOV_W: case PX_MOV_D: case PX_MOV_F: TO = A; break;
        case PX_ADD_S: case PX_ADD_U: TO = A + B; break;
        case PX_SUB_S: TO = A - B; break;
        case PX_MUL_LO: TO = A * B; break;
        case PX_MUL_HI: TO = (uint64_t)(int64_t)(((__int128)SA * SB) >> 64); break;
        case PX_MUL_HU: TO = (uint64_t)(((unsigned __int128)A * B) >> 64); break;
        case PX_MIN_U: TO = A < B ? A : B; break;
        case PX_CLZ: TO = A ? (uint64_t)__builtin_clzll(A) : 64; break;
        case PX_MUL_WIDE: TO = (uint64_t)(uint32_t)A * (uint32_t)B; break;
        case PX_DIV_S: case PX_REM_S:
          if (SB == 0 || (SA == INT64_MIN && SB == -1)) BREAKS("an integral division of %lld by %lld", (long long)SA, (long long)SB);
          TO = (uint64_t)(x->op == PX_DIV_S ? SA / SB : SA % SB); break;
        case PX_NEG_S: TO = 0 - A; break;
        case PX_AND_L: case PX_AND_W: case PX_AND_P: TO = A & B; break;
        case PX_OR_L: case PX_OR_W: case PX_OR_P: TO = A | B; break;
        case PX_XOR_L: case PX_XOR_W: TO = A ^ B; break;
        case PX_NOT_L: TO = ~A; break;
        case PX_NOT_P: TO = !A; break;
        /* (V8b) a distance in a register: 32 bits without a sign, clamped to the width (the PTX ISA: shl, shr) */
        case PX_SHL_L: case PX_SHR_U: case PX_SHR_S: {
          uint64_t d = x->r[2] ? (uint32_t)B : (uint64_t)x->offset; if (d > 64) d = 64;
          TO = x->op == PX_SHL_L ? (d == 64 ? 0 : A << d) : x->op == PX_SHR_U ? (d == 64 ? 0 : A >> d) : (uint64_t)(SA >> (d == 64 ? 63 : d)); break;
        }
        case PX_DIV_U: if (B == 0) BREAKS("an integral division of %llu by 0", (unsigned long long)A); TO = A / B; break;
        case PX_REM_U: if (B == 0) BREAKS("an integral division of %llu by 0", (unsigned long long)A); TO = A % B; break;
        case PX_SELP_L: case PX_SELP_W: TO = r[x->r[3]] ? A : B; break;
        case PX_EQ_S: case PX_EQ_U: case PX_EQ_W: TO = A == B; break;
        case PX_NE_S: case PX_NE_U: case PX_NE_W: TO = A != B; break;
        case PX_LT_S: TO = SA < SB; break; case PX_LE_S: TO = SA <= SB; break; case PX_GT_S: TO = SA > SB; break; case PX_GE_S: TO = SA >= SB; break;
        case PX_LT_U: case PX_LT_W: TO = A < B; break; case PX_LE_U: case PX_LE_W: TO = A <= B; break;
        case PX_GT_U: case PX_GT_W: TO = A > B; break; case PX_GE_U: case PX_GE_W: TO = A >= B; break;
        case PX_EQ_D: TO = DA == DB; break; case PX_NE_D: TO = DA != DB; break; case PX_LT_D: TO = DA < DB; break;
        case PX_LE_D: TO = DA <= DB; break; case PX_GT_D: TO = DA > DB; break; case PX_GE_D: TO = DA >= DB; break;
        case PX_EQ_F: TO = FA == FB; break; case PX_NE_F: TO = FA != FB; break; case PX_LT_F: TO = FA < FB; break;
        case PX_LE_F: TO = FA <= FB; break; case PX_GT_F: TO = FA > FB; break; case PX_GE_F: TO = FA >= FB; break;
        case PX_S32: TO = (uint64_t)(int64_t)(int32_t)A; break; case PX_S16: TO = (uint64_t)(int64_t)(int16_t)A; break; case PX_S8: TO = (uint64_t)(int64_t)(int8_t)A; break;
        case PX_U32: case PX_W_L: TO = (uint32_t)A; break; case PX_U16: TO = (uint16_t)A; break; case PX_U8: TO = (uint8_t)A; break;
        case PX_D_L: TO = px_ud((double)SA); break; case PX_F_L: TO = px_uf(px_narrow_l(SA)); break;
        case PX_D_F: TO = px_ud((double)FA); break; case PX_F_D: TO = px_uf(px_narrow(DA)); break;
        case PX_FLOOR_D: TO = px_ud(floor(DA)); break; case PX_FLOOR_F: TO = px_uf(floorf(FA)); break;
        case PX_TRUNC_D: TO = px_ud(trunc(DA)); break; case PX_TRUNC_F: TO = px_uf(truncf(FA)); break;
        case PX_L_D: case PX_L_F: {
          double v = x->op == PX_L_D ? DA : (double)FA;
          if (!(v >= -0x1p63 && v < 0x1p63)) BREAKS("a real beyond the integers converted to one: %g", v);
          TO = (uint64_t)(int64_t)v; break;
        }
        case PX_ADD_D: TO = px_ud(DA + DB); break; case PX_SUB_D: TO = px_ud(DA - DB); break; case PX_MUL_D: TO = px_ud(DA * DB); break;
        case PX_DIV_D: TO = px_ud(DA / DB); break; case PX_SQRT_D: TO = px_ud(px_root_d(DA)); break;
        case PX_ADD_F: TO = px_uf(FA + FB); break; case PX_SUB_F: TO = px_uf(FA - FB); break; case PX_MUL_F: TO = px_uf(FA * FB); break;
        case PX_DIV_F: TO = px_uf(FA / FB); break; case PX_SQRT_F: TO = px_uf(px_root_f(FA)); break;
        case PX_NEG_D: TO = A ^ (1ull << 63); break; case PX_ABS_D: TO = A & ~(1ull << 63); break;
        case PX_NEG_F: TO = A ^ (1ull << 31); break; case PX_ABS_F: TO = A & ~(1ull << 31); break;
        case PX_SIGN_D: TO = (B & ~(1ull << 63)) | (A & (1ull << 63)); break;   /* (the sign of the first operand, the value of the second) */
        case PX_SIGN_F: TO = (B & ~(1ull << 31)) | (A & (1ull << 31)); break;
        case PX_FIN_D: TO = isfinite(DA) != 0; break; case PX_FIN_F: TO = isfinite(FA) != 0; break;
        case PX_NAN_D: TO = isnan(DA) != 0; break; case PX_NAN_F: TO = isnan(FA) != 0; break;
        default: BREAKS("an instruction the interpreter does not run");
      }
      if (odd) {
        if (odd == PX_ODD) TO = px_other(TO, t->reg[x->r[0]].type);
        if (odd == PX_TINY) { if (x->r[1] && x->r[1] != x->r[0]) A = a0; if (x->r[2] && x->r[2] != x->r[0]) B = b0; }
        if (odd == PX_REAL && ((int64_t)a0 > 1ll << 53 || (int64_t)a0 < -(1ll << 53)) && (int64_t)b0 != -1) {
          int64_t q = (int64_t)((double)(int64_t)a0 / (double)(int64_t)b0); TO = (uint64_t)(x->op == PX_DIV_S || x->op == PX_DIV_U ? q : (int64_t)(a0 - (uint64_t)q * b0));
        }
        if (odd == PX_MODULO) { int d = (int)((x->r[2] ? b0 : (uint64_t)x->offset) & 63); TO = x->op == PX_SHL_L ? a0 << d : x->op == PX_SHR_U ? a0 >> d : (uint64_t)((int64_t)a0 >> d); }
      }
      if (factors) {
        const int one = px_wrong == PX_MUL_F, sum = x->op == (one ? PX_ADD_F : PX_ADD_D), less = x->op == (one ? PX_SUB_F : PX_SUB_D), f1 = x->r[1], f2 = x->r[2];
#define FUSED(p, q, s) (one ? px_uf(fmaf((float)(p), (float)(q), (float)(s))) : px_ud(fma((p), (q), (s))))
#define REAL(v) (one ? (double)px_f(v) : px_d(v))
        if ((sum || less) && product[f1]) TO = FUSED(factors[2 * f1], factors[2 * f1 + 1], less ? -REAL(b0) : REAL(b0));
        else if ((sum || less) && product[f2]) TO = FUSED(less ? -factors[2 * f2] : factors[2 * f2], factors[2 * f2 + 1], REAL(a0));
        product[x->r[0]] = 0; if (x->op == px_wrong) { product[x->r[0]] = 1; factors[2 * x->r[0]] = REAL(a0); factors[2 * x->r[0] + 1] = REAL(b0); }
#undef FUSED
#undef REAL
      }
      def[x->r[0]] = 1;
    }
  }
out:
  free(factors); free(product);
#undef BREAKS
#undef A
#undef B
#undef SA
#undef SB
#undef DA
#undef DB
#undef FA
#undef FB
#undef TO
  return ok;
}
/* the kernel over a grid of blocks of threads, one thread after the other: 1, or 0 with the reason (a rule broken).  read[] are
   the ranges a load may lie in (the record first, then the rows), written[] those a store may (the result, the flag word); head:
   that of the marks' head (V8a), also one of read[] */
static int px_run(px_text *t, const uint64_t args[PX_PARAMS], unsigned blocks, unsigned threads, const px_range *read, int nread, const px_range *written, int nwritten, px_range head) {
  uint64_t *r = malloc((size_t)t->nreg * sizeof *r); uint8_t *def = malloc((size_t)t->nreg), *was = malloc((size_t)t->nreg); int ok = 1;
  if (!r || !def || !was) abort();
  memcpy(r, t->fixed, (size_t)t->nreg * sizeof *r);
  px_env e = { args, blocks, threads, 0, 0, read, nread, written, nwritten, head, NULL };
  for (unsigned block = 0; block < blocks && ok; block++) for (unsigned thread = 0; thread < threads && ok; thread++) { e.block = block; e.thread = thread; ok = px_frame(t, t, r, def, was, &e); }
  free(r); free(def); free(was);
  return ok;
}
/* (V8b) a function of the text by itself: its parameters, the words of its result; 0 where the text has none of that name or it breaks a rule */
static inline int px_function(px_text *t, const char *name, const uint64_t *given, uint64_t *got) {
  static const px_range none[1]; px_env e = { given, 1, 1, 0, 0, none, 0, none, 0, none[0], got };
  for (int i = 0; i < t->nfn; i++) {
    px_text *f = &t->fn[i]; if (strcmp(f->name, name)) continue;
    uint64_t *r = malloc((size_t)f->nreg * (sizeof *r + 1)); if (!r) abort();
    memcpy(r, f->fixed, (size_t)f->nreg * sizeof *r);
    int ok = px_frame(f, t, r, (uint8_t *)(r + f->nreg), NULL, &e); free(r); return ok;
  }
  snprintf(t->why, sizeof t->why, "no function %s", name); return 0;
}
#endif
