/* ptxrun.h - an interpreter of the PTX texts the compiler writes for the bodies of DPAR FOR loops (src/backend/nvptx.a68), for
   the driver double of CUDA (tests/native/fakecuda.c) and for nothing else: a body is computed from its text on a machine
   without a GPU, thread by thread, and every rule of the text's form and of its accesses is held while it runs.

   It knows the instruction forms of the emitter's texts and no other: a form that is not in its table (a real operation
   without .rn, a .ftz, a call, a load from another space) is a text it refuses, with the line.  The types of an instruction's
   operands are the types of its registers, exactly (a driver's compiler takes any register of the size).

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

enum { PX_L = 1, PX_W, PX_D, PX_F, PX_P };   /* the types of registers: .b64, .b32, .f64, .f32, .pred */
#define PX_ALU(X) \
  X(MOV_L, "mov.b64", "ll") X(MOV_W, "mov.b32", "ww") X(MOV_D, "mov.f64", "dd") X(MOV_F, "mov.f32", "ff") \
  X(ADD_S, "add.s64", "lll") X(ADD_U, "add.u64", "lll") X(SUB_S, "sub.s64", "lll") X(MUL_LO, "mul.lo.s64", "lll") X(MUL_HI, "mul.hi.s64", "lll") \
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
  PX_SPECIAL, PX_PARAM, PX_LOAD, PX_STORE, PX_ATOM, PX_RED, PX_BRA, PX_RET };   /* (V8a: atom.global.add.u32, red.global.min.u32) */
static const struct { const char *name, *sig; } px_forms[] = {
  { "", "" },
#define X(n, s, t) { s, t },
  PX_ALU(X)
#undef X
};
enum { PXM_U8 = 1, PXM_S8, PXM_U16, PXM_S16, PXM_U32, PXM_S32, PXM_U64, PXM_S64, PXM_F32, PXM_F64 };
static const struct { const char *name; int size; const char *regs; } px_mem[] = {   /* the types of an access: the bytes, the registers that hold one */
  { "", 0, "" }, { "u8", 1, "lw" }, { "s8", 1, "l" }, { "u16", 2, "l" }, { "s16", 2, "l" }, { "u32", 4, "lw" }, { "s32", 4, "l" }, { "u64", 8, "l" }, { "s64", 8, "l" }, { "f32", 4, "f" }, { "f64", 8, "d" } };
typedef struct { short op, mem, special; int guard, guard_not; int r[4]; int64_t offset; int target; int line; } px_ins;
typedef struct { char name[24]; int type; } px_reg;
typedef struct { int at, dims, width; } px_row;
typedef struct {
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
/* the text read: 1, or 0 with the reason */
static int px_read(px_text *t, const char *text) {
  memset(t, 0, sizeof *t);
  (void)px_new(t, "", 0, 0, 0);   /* (register 0: none) */
  typedef struct { char name[24]; int at; } label; label *lab = NULL; int nlab = 0;
  typedef struct { char name[24]; int ins; } wants; wants *want = NULL; int nwant = 0;
  int stage = 0, line = 0, ok = 1; int cap = 0; int version = 0, target = 0, address = 0;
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
  if (ok && (stage != 3 || version != 1 || target != 1 || address != 1 || t->result_bytes < 1 || t->nins == 0)) ok = px_bad(t, line, "the kernel, its head or the bytes of its result", "missing", 7);
  t->loop = -1;
  for (int i = 0; i < nlab; i++) if (!strcmp(lab[i].name, "PA_NEXT")) t->loop = lab[i].at;
  if (ok && t->loop < 0) ok = px_bad(t, line, "the label PA_NEXT", "missing", 7);
  for (int i = 0; i < nwant && ok; i++) {
    int at = -1; for (int q = 0; q < nlab; q++) if (!strcmp(lab[q].name, want[i].name)) at = lab[q].at;
    if (at < 0 || at >= t->nins) ok = px_bad(t, t->ins[want[i].ins].line, "a branch to no label", want[i].name, strlen(want[i].name));
    t->ins[want[i].ins].target = at;
  }
  if (ok && t->ins[t->nins - 1].op != PX_RET) ok = px_bad(t, line, "the end of the kernel", "no ret", 6);
  if (ok) {   /* what is written before the loop: not written in it, but %j */
    t->head = calloc((size_t)t->nreg, 1); if (!t->head) abort();
    int j = px_find(t, "%j", 2);
    for (int i = 0; i < t->loop; i++) {
      const px_ins *x = &t->ins[i]; if (x->op == PX_BRA || x->op == PX_RET || x->op == PX_STORE || x->op == PX_ATOM || x->op == PX_RED || x->guard) { ok = px_bad(t, x->line, "before the loop", "a branch, a store or a guard", 27); break; }
      t->head[x->r[0]] = 1;
    }
    for (int i = t->loop; i < t->nins && ok; i++) {
      const px_ins *x = &t->ins[i];
      if (x->op != PX_BRA && x->op != PX_RET && x->op != PX_STORE && x->op != PX_RED && t->head[x->r[0]] && x->r[0] != j) ok = px_bad(t, x->line, "written in the loop and before it", t->reg[x->r[0]].name, strlen(t->reg[x->r[0]].name));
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
/* the kernel over a grid of blocks of threads, one thread after the other: 1, or 0 with the reason (a rule broken).  read[] are
   the ranges a load may lie in (the record first, then the rows), written[] those a store may (the result, the flag word); head:
   that of the marks' head (V8a), also one of read[] */
static int px_run(px_text *t, const uint64_t args[PX_PARAMS], unsigned blocks, unsigned threads, const px_range *read, int nread, const px_range *written, int nwritten, px_range head) {
  uint64_t *r = malloc((size_t)t->nreg * sizeof *r); uint8_t *def = malloc((size_t)t->nreg), *was = malloc((size_t)t->nreg); int ok = 1;
  if (!r || !def || !was) abort();
  memcpy(r, t->fixed, (size_t)t->nreg * sizeof *r);
  int j = px_find(t, "%j", 2);
#define BREAKS(...) do { int k_ = snprintf(t->why, sizeof t->why, "line %d: ", x->line); snprintf(t->why + k_, sizeof t->why - (size_t)k_, __VA_ARGS__); ok = 0; goto out; } while (0)
#define A r[x->r[1]]
#define B r[x->r[2]]
#define SA ((int64_t)A)
#define SB ((int64_t)B)
#define DA px_d(A)
#define DB px_d(B)
#define FA px_f(A)
#define FB px_f(B)
#define TO r[x->r[0]]
  for (unsigned block = 0; block < blocks; block++) for (unsigned thread = 0; thread < threads; thread++) {
    memset(def, 0, (size_t)t->nreg); for (int i = t->nnamed; i < t->nreg; i++) def[i] = 1;
    int entered = 0;
    for (int at = 0;; at++) {
      if (at == t->loop) {   /* an iteration begins: only what was written before the loop, and %j, is there */
        if (!entered) { entered = 1; memcpy(was, def, (size_t)t->nreg); } else { memcpy(def, was, (size_t)t->nreg); def[j] = 1; }
      }
      const px_ins *x = &t->ins[at];
      if (x->guard) { if (!def[x->guard]) BREAKS("%s read before it is written", t->reg[x->guard].name); if ((r[x->guard] != 0) == x->guard_not) continue; }
      if (x->op == PX_BRA) { at = x->target - 1; continue; }
      if (x->op == PX_RET) break;
      for (int i = x->op == PX_STORE ? 0 : 1; i < 4; i++) if (x->r[i] && !def[x->r[i]]) BREAKS("%s read before it is written", t->reg[x->r[i]].name);
      switch (x->op) {
        case PX_SPECIAL: TO = x->special == 0 ? block : x->special == 1 ? threads : x->special == 2 ? thread : blocks; break;
        case PX_PARAM: TO = args[x->special]; break;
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
          } else { uint64_t v = r[x->r[0]]; memcpy(q, &v, n); continue; }   /* (the low bytes) */
          break;
        }
        case PX_ATOM: case PX_RED: {
          uintptr_t p = (uintptr_t)(A + (uint64_t)x->offset); uint32_t v, y = (uint32_t)B;
          if (p % 4 || p < head.p || p - head.p > head.n - 4) BREAKS("an atomic operation at %#lx, outside the head of the marks", (unsigned long)p);
          char *q = (char *)(p + (uintptr_t)head.view); memcpy(&v, q, 4);
          uint32_t z = x->op == PX_ATOM ? v + y : y < v ? y : v; memcpy(q, &z, 4);
          if (x->op == PX_RED) continue;
          TO = v; break;
        }
        case PX_MOV_L: case PX_MOV_W: case PX_MOV_D: case PX_MOV_F: TO = A; break;
        case PX_ADD_S: case PX_ADD_U: TO = A + B; break;
        case PX_SUB_S: TO = A - B; break;
        case PX_MUL_LO: TO = A * B; break;
        case PX_MUL_HI: TO = (uint64_t)(int64_t)(((__int128)SA * SB) >> 64); break;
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
        case PX_SHL_L: TO = A << x->offset; break;
        case PX_SHR_S: TO = (uint64_t)(SA >> x->offset); break;
        case PX_SHR_U: TO = A >> x->offset; break;
        case PX_DIV_U: if (B == 0) BREAKS("an integral division of %llu by 0", (unsigned long long)A); TO = A / B; break;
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
        case PX_D_L: TO = px_ud((double)SA); break; case PX_F_L: TO = px_uf((float)SA); break;
        case PX_D_F: TO = px_ud((double)FA); break; case PX_F_D: TO = px_uf((float)DA); break;
        case PX_FLOOR_D: TO = px_ud(floor(DA)); break; case PX_FLOOR_F: TO = px_uf(floorf(FA)); break;
        case PX_TRUNC_D: TO = px_ud(trunc(DA)); break; case PX_TRUNC_F: TO = px_uf(truncf(FA)); break;
        case PX_L_D: case PX_L_F: {
          double v = x->op == PX_L_D ? DA : (double)FA;
          if (!(v >= -0x1p63 && v < 0x1p63)) BREAKS("a real beyond the integers converted to one: %g", v);
          TO = (uint64_t)(int64_t)v; break;
        }
        case PX_ADD_D: TO = px_ud(DA + DB); break; case PX_SUB_D: TO = px_ud(DA - DB); break; case PX_MUL_D: TO = px_ud(DA * DB); break;
        case PX_DIV_D: TO = px_ud(DA / DB); break; case PX_SQRT_D: TO = px_ud(sqrt(DA)); break;
        case PX_ADD_F: TO = px_uf(FA + FB); break; case PX_SUB_F: TO = px_uf(FA - FB); break; case PX_MUL_F: TO = px_uf(FA * FB); break;
        case PX_DIV_F: TO = px_uf(FA / FB); break; case PX_SQRT_F: TO = px_uf(sqrtf(FA)); break;
        case PX_NEG_D: TO = A ^ (1ull << 63); break; case PX_ABS_D: TO = A & ~(1ull << 63); break;
        case PX_NEG_F: TO = A ^ (1ull << 31); break; case PX_ABS_F: TO = A & ~(1ull << 31); break;
        case PX_SIGN_D: TO = (B & ~(1ull << 63)) | (A & (1ull << 63)); break;   /* (the sign of the first operand, the value of the second) */
        case PX_SIGN_F: TO = (B & ~(1ull << 31)) | (A & (1ull << 31)); break;
        case PX_FIN_D: TO = isfinite(DA) != 0; break; case PX_FIN_F: TO = isfinite(FA) != 0; break;
        case PX_NAN_D: TO = isnan(DA) != 0; break; case PX_NAN_F: TO = isnan(FA) != 0; break;
        default: BREAKS("an instruction the interpreter does not run");
      }
      def[x->r[0]] = 1;
    }
  }
out:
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
  free(r); free(def); free(was);
  return ok;
}
#endif
