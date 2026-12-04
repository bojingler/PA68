/* pa68vec_kernels.c - the kernels of the layer's real devices (plan/x176_design.md 3; plan/vec/concept.md 6.2, 6.5), as
   text the driver compiles at run time: OpenCL C 1.2 for the OpenCL backend (pa68vec_opencl.c).

   What a kernel computes is what the runtime's host kernels compute (rt/c/pa68simd.c, held to the library's loops by
   check-simd), bit for bit, and pa68devices verifies it on every device before the layer leans on it
   (pa68vecverify.c).  The rules that make a device give the engines' bits, each where a planted defect would break it:
   - every text has `#pragma OPENCL FP_CONTRACT OFF` (without it a product followed by a sum may be fused: P4b found
     5339 of 262 144 binary32 results and 1281 binary64 results differing on NVIDIA's OpenCL);
   - every program is built with -cl-fp32-correctly-rounded-divide-sqrt (without it NVIDIA's binary32 quotients differed
     in 55 130 of 262 144: the verification's binary32 kernel finds it and the record says `binary32.div = approximate`);
     no other option (never -cl-fast-relaxed-math, -cl-mad-enable, -cl-denorms-are-zero, -cl-unsafe-math-optimizations,
     -cl-no-signed-zeros, -cl-finite-math-only);
   - integers wrap in unsigned forms (D27; signed overflow is undefined in OpenCL C as in C), and their overflow is told by
     the same tests the host kernel makes;
   - a sum is the library's tree (a node of m elements has its first (m + 1) / 2 on its left), and no other association
     is ever formed (P5).
   (`half` is a type name of OpenCL C: no identifier of a text is spelled so.)

   The flag word.  An element the device would not give stores 1 into the launch's flag (a NaN always: its bits are the
   device's, Q2; a result that is not finite under the real check; an integer that leaves the integers under the check of
   overflow; an ENTIER or ROUND beyond the integers): the layer then has the library's text do the computation whole, and
   that text fails, or not, where it fails without devices.  The stores race only with stores of the same value.

   The kernels' parameters are the backend's business: the driver doubles of tests/native (fakeocl.c) know them too. */
#include "pa68vec.h"

const char pa_vec_opencl_text[] =
  "#pragma OPENCL EXTENSION cl_khr_fp64 : enable\n"
  "#pragma OPENCL FP_CONTRACT OFF\n"
  /* a real result the device does not give */
  "#define REAL_BAD(z, checks) (isnan(z) || (((checks) & 4) && isinf(z)))\n"
  /* ROWS's operations on REAL rows (rt/lib/rows.a68; the codes of pa68simd.c): 1 a + b, 2 a - b, 3 a * b, 4 a / b,
     5 a + s, 6 a - s, 7 s - a, 8 a * s, 9 a / s, 11 - a, 12 ABS a */
  "__kernel void pa_real_op(int op, __global const double *a, __global const double *b, double s, __global double *r,\n"
  "                         long from, long to, int checks, __global int *flag) {\n"
  "  int bad = 0;\n"
  "  for (long i = from + (long)get_global_id(0); i < to; i += (long)get_global_size(0)) {\n"
  "    double x = a[i], z;\n"
  "    switch (op) {\n"
  "      case 1: z = x + b[i]; break; case 2: z = x - b[i]; break; case 3: z = x * b[i]; break; case 4: z = x / b[i]; break;\n"
  "      case 5: z = x + s; break; case 6: z = x - s; break; case 7: z = s - x; break; case 8: z = x * s; break;\n"
  "      case 9: z = x / s; break; case 11: z = -x; break; case 12: z = fabs(x); break;\n"
  "      default: z = x; bad = 1;\n"
  "    }\n"
  "    if (REAL_BAD(z, checks)) bad = 1;\n"
  "    r[i] = z;\n"
  "  }\n"
  "  if (bad) *flag = 1;\n"
  "}\n"
  /* on INT rows: 1 a + b, 2 a - b, 3 a * b, 5 a + s, 6 a - s, 7 s - a, 8 a * s, 11 - a, 12 ABS a; the overflow of the
     host kernel's tests (the sign of (x ^ z) & (y ^ z), the product's high half against the low half's sign) */
  "__kernel void pa_int_op(int op, __global const long *a, __global const long *b, long s, __global long *r,\n"
  "                        long from, long to, int checks, __global int *flag) {\n"
  "  int bad = 0;\n"
  "  for (long i = from + (long)get_global_id(0); i < to; i += (long)get_global_size(0)) {\n"
  "    ulong x = (ulong)a[i], y = (op >= 1 && op <= 3) ? (ulong)b[i] : (ulong)s, z; int ov = 0;\n"
  "    switch (op) {\n"
  "      case 1: case 5: z = x + y; ov = (long)((x ^ z) & (y ^ z)) < 0; break;\n"
  "      case 2: case 6: z = x - y; ov = (long)((x ^ y) & (x ^ z)) < 0; break;\n"
  "      case 7: z = y - x; ov = (long)((y ^ x) & (y ^ z)) < 0; break;\n"
  "      case 3: case 8: z = x * y; ov = mul_hi((long)x, (long)y) != ((long)z >> 63); break;\n"
  "      case 11: z = (ulong)0 - x; ov = (long)(x & z) < 0; break;\n"
  "      case 12: { ulong m = (ulong)((long)x >> 63); z = (x ^ m) - m; ov = (long)z < 0; break; }\n"
  "      default: z = x; bad = 1;\n"
  "    }\n"
  "    if (ov && (checks & 2)) bad = 1;\n"
  "    r[i] = (long)z;\n"
  "  }\n"
  "  if (bad) *flag = 1;\n"
  "}\n"
  /* WIDEN: an integer to the real next to it (round to nearest even, as the host's conversion) */
  "__kernel void pa_widen(__global const long *a, __global double *r, long from, long to) {\n"
  "  for (long i = from + (long)get_global_id(0); i < to; i += (long)get_global_size(0)) r[i] = convert_double_rte(a[i]);\n"
  "}\n"
  /* ENTIER (op 1) and ROUND (op 2, halfway cases away from zero: the part behind the point is exact), refused beyond
     the integers (a NaN included), as pa68simd.c's CONVERT */
  "__kernel void pa_entier(int op, __global const double *a, __global long *r, long from, long to, __global int *flag) {\n"
  "  int bad = 0;\n"
  "  for (long i = from + (long)get_global_id(0); i < to; i += (long)get_global_size(0)) {\n"
  "    double x = a[i], f;\n"
  "    if (op == 1) f = floor(x); else { double t = trunc(x); f = t + (fabs(x - t) >= 0.5 ? copysign(1.0, x) : 0.0); }\n"
  "    if (!(f >= -0x1p63 && f < 0x1p63)) { bad = 1; r[i] = 0; } else r[i] = convert_long_rtz(f);\n"
  "  }\n"
  "  if (bad) *flag = 1;\n"
  "}\n"
  /* The library's tree (P5).  Work-group g sums the node g of the depth L of the tree over x[0 .. n - 1] (L the least
     depth whose nodes hold at most 512 elements: every node above it has two children): its range by walking L levels
     down from the root (from the element off on); inside it the nodes of the depth where they hold one or two elements are formed by one work-item
     each, and the levels above are added pairwise in local memory, every value read before a barrier and written behind
     it.  The roots of depth L form a complete tree, which the same kernel sums again over them until one is left
     (final: the root goes to r[0], and its flag is told).  A non-finite node makes every node above it non-finite, so
     the root alone says whether a real sum is given; an integral sum checks every addition where the check is on. */
  "__kernel void pa_tree_real(__global const double *x, long off, long n, int L, __global double *roots, int final, int checks,\n"
  "                           __global int *flag, __local double *v) {\n"
  "  int g = (int)get_group_id(0), t = (int)get_local_id(0);\n"
  "  long lo = off, m = n;\n"
  "  for (int b = L - 1; b >= 0; b--) { long left = (m + 1) / 2; if ((g >> b) & 1) { lo += left; m -= left; } else m = left; }\n"
  "  double root;\n"
  "  if (m == 1) root = x[lo];\n"
  "  else {\n"
  "    int D = 0; while ((1L << D) < m) D++;\n"
  "    int w = 1 << (D - 1);\n"
  "    if (t < w) {\n"
  "      long l2 = lo, m2 = m;\n"
  "      for (int b = D - 2; b >= 0; b--) { long left = (m2 + 1) / 2; if ((t >> b) & 1) { l2 += left; m2 -= left; } else m2 = left; }\n"
  "      v[t] = m2 == 2 ? x[l2] + x[l2 + 1] : x[l2];\n"
  "    }\n"
  "    barrier(CLK_LOCAL_MEM_FENCE);\n"
  "    for (int k = w >> 1; k >= 1; k >>= 1) {\n"
  "      double p = 0, q = 0;\n"
  "      if (t < k) { p = v[2 * t]; q = v[2 * t + 1]; }\n"
  "      barrier(CLK_LOCAL_MEM_FENCE);\n"
  "      if (t < k) v[t] = p + q;\n"
  "      barrier(CLK_LOCAL_MEM_FENCE);\n"
  "    }\n"
  "    root = v[0];\n"
  "  }\n"
  "  if (t == 0) { roots[g] = root; if (final && REAL_BAD(root, checks)) *flag = 1; }\n"
  "}\n"
  "#define ADD_OV(p, q, z) (z = (long)((ulong)(p) + (ulong)(q)), ((p) ^ (z)) & ((q) ^ (z))) < 0\n"
  "__kernel void pa_tree_int(__global const long *x, long off, long n, int L, __global long *roots, int final, int checks,\n"
  "                          __global int *flag, __local long *v) {\n"
  "  int g = (int)get_group_id(0), t = (int)get_local_id(0), ov = 0;\n"
  "  long lo = off, m = n;\n"
  "  for (int b = L - 1; b >= 0; b--) { long left = (m + 1) / 2; if ((g >> b) & 1) { lo += left; m -= left; } else m = left; }\n"
  "  long root;\n"
  "  if (m == 1) root = x[lo];\n"
  "  else {\n"
  "    int D = 0; while ((1L << D) < m) D++;\n"
  "    int w = 1 << (D - 1);\n"
  "    if (t < w) {\n"
  "      long l2 = lo, m2 = m, z;\n"
  "      for (int b = D - 2; b >= 0; b--) { long left = (m2 + 1) / 2; if ((t >> b) & 1) { l2 += left; m2 -= left; } else m2 = left; }\n"
  "      if (m2 == 2) { ov |= ADD_OV(x[l2], x[l2 + 1], z); v[t] = z; } else v[t] = x[l2];\n"
  "    }\n"
  "    barrier(CLK_LOCAL_MEM_FENCE);\n"
  "    for (int k = w >> 1; k >= 1; k >>= 1) {\n"
  "      long p = 0, q = 0, z = 0;\n"
  "      if (t < k) { p = v[2 * t]; q = v[2 * t + 1]; }\n"
  "      barrier(CLK_LOCAL_MEM_FENCE);\n"
  "      if (t < k) { ov |= ADD_OV(p, q, z); v[t] = z; }\n"
  "      barrier(CLK_LOCAL_MEM_FENCE);\n"
  "    }\n"
  "    root = v[0];\n"
  "  }\n"
  "  if (t == 0) roots[g] = root;\n"
  "  if (ov && (checks & 2)) *flag = 1;\n"
  "}\n"
  /* the verification's binary32 (pa68vecverify.c; no element function of the library is binary32 yet): 1 a / b, 2 a * b,
     3 a * b + c, c being b read from its end (FP_CONTRACT OFF: two roundings) */
  "__kernel void pa_v32(int op, __global const float *a, __global const float *b, __global float *r, long n) {\n"
  "  for (long i = (long)get_global_id(0); i < n; i += (long)get_global_size(0))\n"
  "    r[i] = op == 1 ? a[i] / b[i] : op == 2 ? a[i] * b[i] : a[i] * b[i] + b[n - 1 - i];\n"
  "}\n"
  /* the rates (pa68devices only): k rounds an element of a chain the compiler cannot shorten, in two chains, by class:
     1 binary64 (a product and a sum), 2 int64 (the same), 3 conversions (to an integer and back), 4 binary32 */
  "__kernel void pa_rounds(int op, __global double *r, long n, int k) {\n"
  "  for (long i = (long)get_global_id(0); i < n; i += (long)get_global_size(0)) {\n"
  "    double x = (double)i, y = x + 0.5, z;\n"
  "    if (op == 1) { for (int j = 0; j < k; j++) { x = x * 1.0000000000000002 + 1e-300; y = y * 1.0000000000000002 + 1e-300; } z = x + y; }\n"
  "    else if (op == 2) { ulong p = (ulong)i, q = p + 7; for (int j = 0; j < k; j++) { p = p * 6364136223846793005UL + 1442695040888963407UL;\n"
  "                        q = q * 6364136223846793005UL + 1442695040888963407UL; } z = (double)(p ^ q); }\n"
  "    else if (op == 3) { for (int j = 0; j < k; j++) { x = (double)((long)x + 1); y = (double)((long)y + 1); } z = x + y; }\n"
  "    else { float fx = (float)x, fy = (float)y; for (int j = 0; j < k; j++) { fx = fx * 1.0000001f + 1e-30f; fy = fy * 1.0000001f + 1e-30f; } z = (double)(fx + fy); }\n"
  "    r[i] = z;\n"
  "  }\n"
  "}\n";
const char pa_vec_opencl_options[] = "-cl-fp32-correctly-rounded-divide-sqrt";
