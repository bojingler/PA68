#!/usr/bin/env python3
"""devwide-check.py --pa68ir "PA68IR [FLAGS]" [--keep DIR] [--self-test]: the functions of bits, of 128-bit values and (V8c) of powers that stand in
front of a body's texts for a device (V8b; src/backend/openclc.a68, src/backend/nvptx.a68), by themselves and without a device.

A program whose bodies apply every one of them is compiled to its texts, with the overflow and the bounds check and without.
The functions are taken out of the texts: OpenCL C's are compiled as C behind the head of the C reading (rt/c/pa68vec_oclc.h),
PTX's are run by the interpreter of the CUDA double (tests/native/ptxrun.h).  Both are held to the processor's 128-bit
integers, by the rules of the host's helpers (rt/c/pa68rt.h): every pair of 256 values made of the ends of words, dividends made
of a quotient, a divisor and a rest at either end, and operands of every length at random; shifts by every distance from
-200 to 200 and by the ends of the integers; powers of the same values with exponents from 0 to 140, below 0 and beyond, and of reals
with exponents from -70 to 70, against the host's own loops; the values, and whether the function gives the iteration up.  Every
instruction of the PTX functions must have been run, and every branch of them taken and passed over.

--self-test: a list of changes, each of one place of a function, must be told."""
import argparse, os, re, shutil, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited
threading.stack_size(1 << 20)
HERE = os.path.dirname(os.path.abspath(__file__)); TREE = os.path.dirname(os.path.dirname(HERE))

BODY = """a[i] * b[i] + a[i] OVER b[i] - a[i] MOD b[i] + ABS a[i] - (- b[i]) + (a[i] < b[i] | a[i] | b[i]) + LENG (SHORTEN a[i])
      + ABS ((BIN a[i] SHL i) XOR (BIN b[i] SHR i)) + (i ELEM BIN a[i] | LONG 1 | LONG 0)
      + LENG ABS ((BIN i SHL (i - 5)) XOR (BIN i SHR (i - 5))) + (i ELEM BIN i | LONG 1 | LONG 0)
      + (BIN i TEST i | LONG 1 | LONG 0) + ABS (BIN a[i] SET i) + ABS (BIN a[i] CLEAR i) + (BIN a[i] TEST i | LONG 1 | LONG 0)
      + a[i] ** (i + 1) + LENG (i ** (i + 1)) + LENG ENTIER ((i / 7) ** (i + 1))"""
PROGRAM = """PR check %s PR
BEGIN INT n = 8; [1 : n] LONG INT a, b; FOR i TO n DO a[i] := LENG i; b[i] := LENG i OD;
  [] LONG INT r = DPAR FOR i TO n DO %s OD;
  print (whole (r[1], 0))
END
"""
CL = r"""
#define W(x) ((pa_wide){ (ulong)(unsigned __int128)(x), (ulong)((unsigned __int128)(x) >> 64) })
#define N(x) ((__int128)(((unsigned __int128)(x).hi << 64) | (x).lo))
typedef __int128 i128;
void P(wide)(int op, i128 a, i128 b, i128 *r, int *bad) {
  pa_wide x = W(a), y = W(b); *bad = 0;
  switch (op) {
    case 0: *r = N(pa_wadd(x, y, bad)); break; case 1: *r = N(pa_wsub(x, y, bad)); break; case 2: *r = N(pa_wmul(x, y, bad)); break;
    case 3: *r = N(pa_wover(x, y, bad)); break; case 4: *r = N(pa_wmod(x, y, bad)); break; case 5: *r = N(pa_wneg(x, bad)); break;
    case 6: *r = N(pa_wabs(x, bad)); break; case 7: *r = pa_wless(x, y); break; case 8: *r = pa_wfit(x, bad); break; case 9: *r = N(pa_wof((long)a)); break;
  }
}
void P(distance)(int op, i128 a, long n, i128 *r, int *bad) {
  pa_wide x = W(a); *bad = 0;
  switch (op) {
    case 0: *r = N(pa_wshl(x, n)); break; case 1: *r = pa_welem(n, x, bad); break; case 2: *r = N(pa_wset(x, pa_wbit(n))); break; case 3: *r = N(pa_wclear(x, pa_wbit(n))); break;
    case 4: *r = pa_wtest(x, pa_wbit(n)); break;
    case 5: *r = (i128)(unsigned __int128)pa_shl((ulong)a, n); break; case 6: case 7: case 8: case 9: { int w = 8 << (op - 6); *r = pa_elem(n, (ulong)w, w == 64 ? (ulong)a : (ulong)a & ((1UL << w) - 1), bad); break; }
    case 10: case 11: case 12: case 13: *r = (i128)(unsigned __int128)pa_bit(n, 8 << (op - 10)); break;
    case 14: *r = N(pa_wpow(x, n, bad)); break; case 15: *r = pa_ipow((long)a, n, bad); break;
  }
}
double P(real)(double a, long n) { return pa_rpow(a, n); }
"""
MAIN = r"""
#define PX_COUNT
#include "ptxrun.h"
typedef __int128 i128; typedef unsigned __int128 u128;
#define LEAST ((i128)((u128)1 << 127))
void c_wide(int, i128, i128, i128 *, int *), u_wide(int, i128, i128, i128 *, int *), c_distance(int, i128, long, i128 *, int *), u_distance(int, i128, long, i128 *, int *);
static const char *const names[] = { "+", "-", "*", "OVER", "MOD", "monadic -", "ABS", "<", "SHORTEN", "LENG" };
static const char *const dists[] = { "SHL", "ELEM", "SET", "CLEAR", "TEST", "SHL of 64 bits", "ELEM of 8 bits", "ELEM of 16 bits", "ELEM of 32 bits", "ELEM of 64 bits", "bit of 8", "bit of 16", "bit of 32", "bit of 64" };
/* the host's rule: the wrapped value, whether the checked form fails, and whether it fails under every check set */
static void host(int op, i128 a, i128 b, i128 *r, int *leaves, int *always) {
  *leaves = *always = 0;
  switch (op) {
    case 0: *leaves = __builtin_add_overflow(a, b, r); break; case 1: *leaves = __builtin_sub_overflow(a, b, r); break; case 2: *leaves = __builtin_mul_overflow(a, b, r); break;
    case 3: if (b == 0) { *always = 1; *r = 0; } else if (a == LEAST && b == -1) { *leaves = 1; *r = a; } else *r = a / b; break;
    case 4: if (b == 0) { *always = 1; *r = 0; } else if (b == -1) *r = 0; else { i128 q = a % b; if (q < 0) q += b < 0 ? (i128)(0 - (u128)b) : b; *r = q; } break;
    case 5: *leaves = __builtin_sub_overflow((i128)0, a, r); break; case 6: if (a < 0) *leaves = __builtin_sub_overflow((i128)0, a, r); else *r = a; break;
    case 7: *r = a < b; break; case 8: *r = (int64_t)a; *leaves = *r != a; break; case 9: *r = (int64_t)a; break;
  }
}
static u128 shl128(u128 b, long n) { return n >= 128 || n <= -128 ? 0 : n >= 0 ? b << n : b >> -n; }
static px_text t; static long told, checks;
#define TELL(...) do { if (told++ < 10) { printf("FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
#define HI(x) (unsigned long)((u128)(x) >> 64), (unsigned long)(x)
static void pair(i128 a, i128 b) {
  for (int op = 0; op < 10; op++) {
    i128 want, got; int leaves, always, bad; host(op, a, b, &want, &leaves, &always);
    c_wide(op, a, b, &got, &bad); checks++;
    if (bad != (leaves || always) || (!always && got != want)) TELL("OpenCL C, checked: %016lx%016lx %s %016lx%016lx: %016lx%016lx, given up %d; %016lx%016lx, %d wanted", HI(a), names[op], HI(b), HI(got), bad, HI(want), leaves || always);
    u_wide(op, a, b, &got, &bad); checks++;
    if (bad != always || (!always && got != want)) TELL("OpenCL C, unchecked: %016lx%016lx %s %016lx%016lx: %016lx%016lx, given up %d; %016lx%016lx, %d wanted", HI(a), names[op], HI(b), HI(got), bad, HI(want), always);
    if (op < 2 || op > 4 || always) continue;
    uint64_t in[4] = { (uint64_t)a, (uint64_t)((u128)a >> 64), (uint64_t)b, (uint64_t)((u128)b >> 64) }, out[PX_WORDS]; checks++;
    if (!px_function(&t, op == 2 ? "pa_wmul" : op == 3 ? "pa_wover" : "pa_wmod", in, out)) { TELL("PTX: %016lx%016lx %s %016lx%016lx: %s", HI(a), names[op], HI(b), t.why); continue; }
    got = (i128)(((u128)out[1] << 64) | out[0]);
    if (got != want || (op == 2 && (out[2] != 0) != leaves)) TELL("PTX: %016lx%016lx %s %016lx%016lx: %016lx%016lx, leaves %d; %016lx%016lx, %d wanted", HI(a), names[op], HI(b), HI(got), op == 2 && out[2], HI(want), leaves);
  }
}
static void distance(i128 a, long n) {
  for (int op = 0; op < 14; op++) {
    int w = op == 0 || (op >= 1 && op <= 4) ? 128 : op == 5 ? 64 : 8 << ((op - 6) & 3);
    u128 bit = n >= 0 && n < w ? (u128)1 << n : 0, x = (u128)a, v = w == 128 ? x : x & (((u128)1 << w) - 1); int out_of = n < 1 || n > w;
    i128 want = (i128)(op == 0 ? shl128(x, n) : op == 5 ? (n >= 64 || n <= -64 ? 0 : (u128)(n >= 0 ? (uint64_t)x << n : (uint64_t)x >> -n)) : op == 1 || (op >= 6 && op <= 9) ? (out_of ? 0 : (v >> (w - n)) & 1)
                       : op == 2 ? x | bit : op == 3 ? x & ~bit : op == 4 ? (x & bit) != 0 : bit);
    int place = op == 1 || (op >= 6 && op <= 9), bad; i128 got;
    c_distance(op, a, n, &got, &bad); checks++;
    if (bad != (place && out_of) || (!bad && got != want)) TELL("OpenCL C, checked: %016lx%016lx %s %ld: %016lx%016lx, given up %d; %016lx%016lx wanted", HI(a), dists[op], n, HI(got), bad, HI(want));
    u_distance(op, a, n, &got, &bad); checks++;
    if (bad || got != want) TELL("OpenCL C, unchecked: %016lx%016lx %s %ld: %016lx%016lx, given up %d; %016lx%016lx wanted", HI(a), dists[op], n, HI(got), bad, HI(want));
    if (op) continue;
    uint64_t in[3] = { (uint64_t)a, (uint64_t)(x >> 64), (uint64_t)n }, out[PX_WORDS]; checks++;
    if (!px_function(&t, "pa_wshl", in, out)) TELL("PTX: SHL: %s", t.why);
    else if (((u128)out[1] << 64 | out[0]) != (u128)want) TELL("PTX: %016lx%016lx SHL %ld: %016lx%016lx; %016lx%016lx wanted", HI(a), n, out[1], out[0], HI(want));
  }
}
double c_real(double, long), u_real(double, long);
/* (V8c) a power as the host makes it (rt/c/pa68rt.h): product by product; left: it leaves the integers at one of them, which ends it where that is checked */
static void power(i128 a, long n) {
  for (int w = 128; w >= 64; w /= 2) {
    i128 x = w == 128 ? a : (int64_t)a, p = 1; int left = 0, bad; i128 got;
    for (long k = 0; k < n; k++) { if (w == 128) left |= __builtin_mul_overflow(p, x, &p); else { int64_t q; left |= __builtin_mul_overflow((int64_t)p, (int64_t)x, &q); p = q; } }
    c_distance(w == 128 ? 14 : 15, a, n, &got, &bad); checks++;
    if (bad != (left || n < 0) || (!bad && got != p)) TELL("OpenCL C, checked: %016lx%016lx ** %ld of %d bits: %016lx%016lx, given up %d; %016lx%016lx, %d wanted", HI(a), n, w, HI(got), bad, HI(p), left);
    u_distance(w == 128 ? 14 : 15, a, n, &got, &bad); checks++;
    if (bad != (n < 0) || (n >= 0 && got != p)) TELL("OpenCL C, unchecked: %016lx%016lx ** %ld of %d bits: %016lx%016lx; %016lx%016lx wanted", HI(a), n, w, HI(got), HI(p));
    if (n < 0) continue;
    for (int stop = 0; stop < 2; stop++) {
      uint64_t in[4] = { (uint64_t)a, w == 128 ? (uint64_t)((u128)a >> 64) : (uint64_t)n, w == 128 ? (uint64_t)n : (uint64_t)-stop, (uint64_t)-stop }, out[PX_WORDS]; checks++;
      if (!px_function(&t, w == 128 ? "pa_wpow" : "pa_wipow", in, out)) { TELL("PTX: a power: %s", t.why); continue; }
      got = w == 128 ? (i128)(((u128)out[1] << 64) | out[0]) : (i128)(int64_t)out[0];
      if ((out[w == 128 ? 2 : 1] != 0) != left || (!(left && stop) && got != p)) TELL("PTX: %016lx%016lx ** %ld of %d bits: %016lx%016lx, leaves %d; %016lx%016lx, %d wanted", HI(a), n, w, HI(got), out[w == 128 ? 2 : 1] != 0, HI(p), left);
    }
  }
}
static void real_power(double a, long n) {
  double q = 1.0; long m = n < 0 ? (long)(0 - (uint64_t)n) : n; for (long k = 0; k < m; k++) q *= a;
  if (n < 0) q = 1.0 / q;
  double got[3] = { c_real(a, n), u_real(a, n), 0 }; uint64_t in[2] = { px_ud(a), (uint64_t)n }, out[PX_WORDS]; checks += 3;
  if (!px_function(&t, "pa_wrpow", in, out)) TELL("PTX: a power of a real: %s", t.why); else got[2] = px_d(out[0]);
  for (int k = 0; k < 3; k++) if (px_ud(got[k]) != px_ud(q)) TELL("%s: %a ** %ld: %a; %a wanted", k == 2 ? "PTX" : "OpenCL C", a, n, got[k], q);
}
static uint64_t seed = 88172645463325252ull;
static uint64_t rnd(void) { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; return seed * 0x2545F4914F6CDD1Dull; }
static i128 any(void) { u128 v = ((u128)rnd() << 64) | rnd(); v >>= rnd() % 128; if (rnd() & 1) v = 0 - v; return (i128)v; }
int main(int argc, char **argv) {
  FILE *f = fopen(argv[1], "r"); static char text[1 << 20]; if (!f || argc < 3) return 2;
  text[fread(text, 1, sizeof text - 1, f)] = 0; fclose(f); long many = atol(argv[2]);
  if (!px_read(&t, text)) { printf("FAIL: PTX: %s\n", t.why); return 1; }
  static const uint64_t e[16] = { 0, 1, 2, 3, 0x7fffffffffffffff, 0x8000000000000000, 0x8000000000000001, 0xffffffffffffffff, 0xfffffffffffffffe, 0xffffffff, 0x100000000, 0x100000001,
                                  1000000007, 1000000000000000003, 0x5555555555555555, 0xb504f333f9de6484 };
  for (int p = 0; p < 256; p++) for (int q = 0; q < 256; q++) pair((i128)((u128)e[p / 16] << 64 | e[p % 16]), (i128)((u128)e[q / 16] << 64 | e[q % 16]));
  for (long k = 0; k < many; k++) {
    i128 a = any(), b = any(); pair(a, b);
    u128 d = (u128)(b < 0 ? 0 - (u128)b : (u128)b), q = (u128)(a < 0 ? 0 - (u128)a : (u128)a);   /* a quotient, a divisor, a rest of 0, 1 or the divisor less 1 */
    if (d && q <= (((u128)1 << 127) - 1) / d) { u128 rest = k % 3 == 0 ? 0 : k % 3 == 1 ? d - 1 : 1 % d, x = q * d; if (x <= ((u128)1 << 127) - 1 - rest) pair(k & 4 ? (i128)(0 - (x + rest)) : (i128)(x + rest), k & 8 ? (i128)(0 - d) : (i128)d); }
    if (d && d <= (u128)1 << 126) { i128 c = (i128)((((u128)1 << 127) - 1) / d); pair((i128)d, c); pair((i128)d, c + 1); pair((i128)d, -c); pair((i128)d, -c - 1); }   /* products at the end of the integers */
  }
  static const long far[] = { 127, 128, 129, -127, -128, -129, 4294967296, 4294967297, 4294967360, -4294967296, -4294967297, INT64_MAX, INT64_MIN, INT64_MIN + 1, 1L << 40, 128L - 4294967296 };
  for (int p = 0; p < 256; p++) {
    i128 a = (i128)((u128)e[p / 16] << 64 | e[p % 16]);
    for (long n = -200; n <= 200; n++) distance(a, n);
    for (size_t k = 0; k < sizeof far / sizeof *far; k++) distance(a, far[k]);
  }
  for (int p = 0; p < 256; p++) { i128 a = (i128)((u128)e[p / 16] << 64 | e[p % 16]); for (long n = -2; n <= 140; n += n < 12 ? 1 : 13) power(a, n); }
  for (int v = -12; v <= 12; v++) for (long n = 0; n <= 140; n++) power(v, n);
  power(3, INT64_MIN); power(1, 100000); power(-1, 99999);
  static const double r[] = { 0.0, -0.0, 1.0, -1.0, 0.5, -1.5, 3.0, 0.1, 1e155, -1e155, 1e-155, 5e-324, 1.7976931348623157e308, INFINITY, -INFINITY, 1.0000001 };
  for (size_t k = 0; k < sizeof r / sizeof *r; k++) { for (long n = -70; n <= 70; n++) real_power(r[k], n); real_power(r[k], 3000); real_power(r[k], -3000); real_power(r[k], INT64_MIN); }
  for (long k = 0; k < many; k++) { uint64_t v = rnd(); real_power(ldexp(1.0 + (double)(v >> 12) * 0x1p-52, (int)(rnd() % 61) - 30) * (v & 1 ? 1 : -1), (long)(rnd() % 81) - 40); }
  for (int k = 0; k < t.nfn; k++) for (int i = 0; i < t.fn[k].nins; i++) {
    const px_ins *x = &t.fn[k].ins[i]; checks++;
    if (!x->ran || (x->guard && !x->passed)) TELL("PTX: %s: line %d was %s", t.fn[k].name, x->line, x->ran ? "never passed over" : "never run");
  }
  if (t.nfn != 8) TELL("PTX: %d functions, 8 wanted", t.nfn);
  printf("devwide: %ld checks, %ld failed\n", checks, told); return told != 0;
}
"""
# (what, the text, a place of it, what stands there instead)
WRONG = [("the carry of a sum", "cl", "(lo < a.lo ? 1UL : 0UL)", "0UL"), ("the borrow of a difference", "cl", "a.lo < b.lo ? 1UL : 0UL);\n  if", "0UL ? 1UL : 0UL);\n  if"),
         ("a sum's check of the signs", "cl", "(a.hi ^ hi) & (b.hi ^ hi)", "(a.hi ^ hi) | (b.hi ^ hi)"), ("a product's cross terms", "cl", " + a.lo * b.hi + a.hi * b.lo", " + a.lo * b.hi"),
         ("a product of -2^127", "cl", "!(below && high == 0x8000000000000000UL && low == 0UL)", "1"), ("a product's carry", "cl", " || high < top", ""),
         ("the digits taken for a divisor of 33 bits", "cl", "b.lo <= 0xffffffffUL", "b.lo <= 0x1ffffffffUL"), ("the last step of the division", "cl", "for (; n >= 0; n--)", "for (; n > 0; n--)"),
         ("a step's comparison", "cl", "a.lo >= d.lo))", "a.lo > d.lo))"), ("the sign of a rest", "cl", "as_long(a.hi) < 0L && (r.hi | r.lo) != 0UL", "as_long(a.hi) < 0L"),
         ("a shift by 64", "cl", "if (n >= 64L) return pa_w(b.lo", "if (n > 64L) return pa_w(b.lo"), ("a place beyond the width", "cl", "if (at >= 128UL) { *bad = 1; ", "if (at >= 128UL) { "),
         ("a bit of the high word", "cl", "at >= 64UL ? b.hi", "at > 64UL ? b.hi"), ("a shift of 64 bits by 64", "cl", "n >= 64L || n <= -64L", "n > 64L || n <= -64L"),
         ("the carry of the magnitudes", "ptx", "  setp.lt.u64 %p, %high, %top;", "  setp.gt.u64 %p, %high, %top;"), ("the cross product beyond a word", "ptx", "  mul.hi.u64 %t, %c, %d;", "  mul.lo.s64 %t, %c, %d;"),
         ("the borrow of a step", "ptx", "  selp.b64 %t, 1, 0, %s;", "  mov.b64 %t, 0;"), ("the zeros of a divisor", "ptx", "  sub.s64 %n, %m, %k;", "  sub.s64 %n, %m, %k;\n  add.s64 %n, %n, 1;"),
         ("the least distance", "ptx", "  min.u64 %m, %m, 128;", "  min.u64 %m, %m, 64;"), ("the sign of the quotient", "ptx", "  xor.b64 %u, %ah, %bh;", "  or.b64 %u, %ah, %bh;"),
         ("the rest of a dividend below 0", "ptx", "  setp.lt.s64 %q, %ah, 0;", "  setp.gt.s64 %q, %ah, 0;"), ("the digits taken for every divisor of a word", "ptx", "%yl, 4294967295;\n  or.pred", "%yl, 8589934591;\n  or.pred"),
         # (V8c) the powers
         ("an exponent below 0 of an integer", "cl", "long p = 1L; if (b < 0L) *bad = 1;", "long p = 1L;"), ("the reciprocal of a real's power", "cl", "b < 0L ? 1.0 / q : q", "b < -1L ? 1.0 / q : q"),
         ("the first turn of a power", "ptx", "  setp.le.s64 %p, %n, 0;", "  setp.lt.s64 %p, %n, 0;"), ("a power's upper half", "ptx", "  xor.b64 %t, %t, %h;", "  and.b64 %t, %t, %h;"),
         ("a power that never stops for a failure", "ptx", "  and.b64 %t, %bad, %stop;", "  mov.b64 %t, 0;"), ("the last product alone judged", "ptx", "  or.b64 %bad, %bad, %t;", "  mov.b64 %bad, %t;"),
         ("a real's quotient", "ptx", "  @!%s bra DONE;", "  bra DONE;")]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pa68ir", required=True); ap.add_argument("--keep"); ap.add_argument("--self-test", action="store_true"); ap.add_argument("--many", type=int, default=30000)
    a = ap.parse_args(); d = a.keep or tempfile.mkdtemp(prefix="devwide-"); os.makedirs(d, exist_ok=True)
    try:
        sys.path.insert(0, HERE); texts = {}
        for name, checks in (("checked", "bounds, overflow, real"), ("unchecked", "no-bounds, no-overflow, real")):
            p = os.path.join(d, name + ".a68"); open(p, "w").write(PROGRAM % (checks, BODY))
            r = run_limited(a.pa68ir.split() + ["--vec-texts", p], 300)
            if r.returncode != 0: print("FAIL: pa68ir on %s: status %s: %s" % (p, r.returncode, r.stderr[:300])); return 1
            kind = None; got = {"openclc": "", "ptx": ""}
            for l in r.stdout.split("\n"):
                m = re.match(r"^  (openclc|ptx): (\d+) bytes$", l)
                if m: kind = m.group(1)
                elif kind and l.startswith("  | "): got[kind] += l[4:] + "\n"
            if not got["openclc"] or not got["ptx"]: print("FAIL: %s: no texts: %s" % (name, r.stdout[:600])); return 1
            texts[name] = got
        head = re.search(r"static const char pa_oclc_head\[\] =\n(.*?);\n/\* the runner", open(os.path.join(TREE, "rt/c/pa68vec_oclc.h")).read(), re.S).group(1)
        head = "".join(eval(m) for m in re.findall(r'^  ("(?:[^"\\]|\\.)*")', head, re.M))
        def functions(cl):   # from the first function to the body
            at = cl.index("static long pa_mul("); return cl[at:cl.index("\n", at) + 1] + cl[cl.index("static long pa_ipow("):cl.index("static int pa_body(")]
        def judged(where, checked, unchecked, ptx, many):
            os.makedirs(where, exist_ok=True)
            for n, cl, pre in (("c", checked, "c_"), ("u", unchecked, "u_")): open(os.path.join(where, n + ".c"), "w").write(head + functions(cl) + "#define P(n) " + pre + "##n\n" + CL)
            open(os.path.join(where, "main.c"), "w").write(MAIN); open(os.path.join(where, "text.ptx"), "w").write(ptx)
            c = run_limited([os.environ.get("CC", "cc"), "-O2", "-w", "-ffp-contract=off", "-I", os.path.join(TREE, "tests/native")] + [os.path.join(where, x) for x in ("main.c", "c.c", "u.c")]
                            + ["-lm", "-o", os.path.join(where, "t")], 300)
            if c.returncode != 0: return 3, c.stderr[:600]
            r = run_limited([os.path.join(where, "t"), os.path.join(where, "text.ptx"), str(many)], 600)
            return r.returncode, r.stdout
        st, said = judged(os.path.join(d, "right"), texts["checked"]["openclc"], texts["unchecked"]["openclc"], texts["checked"]["ptx"], a.many)
        print(said.rstrip())
        if st != 0: print("devwide-check: status %d" % st); return 1
        missed = 0
        for k, (what, which, old, new) in enumerate(WRONG if a.self_test else []):
            cl, ptx = texts["checked"]["openclc"], texts["checked"]["ptx"]
            if (cl if which == "cl" else ptx).count(old) < 1: print("FAIL: self-test: %s: its place is not in the text" % what); missed += 1; continue
            st, said = judged(os.path.join(d, "w%d" % k), cl.replace(old, new, 1) if which == "cl" else cl, texts["unchecked"]["openclc"], ptx.replace(old, new, 1) if which == "ptx" else ptx, 2000)
            if st != 1 or "FAIL" not in said: print("FAIL: self-test: %s: not told (status %s: %s)" % (what, st, said[:200])); missed += 1
            if not a.keep: shutil.rmtree(os.path.join(d, "w%d" % k), ignore_errors=True)
        if a.self_test: print("devwide self-test: %d wrong functions, %d not told" % (len(WRONG), missed))
        return missed != 0
    finally:
        if not a.keep: shutil.rmtree(d, ignore_errors=True)
sys.exit(main())
