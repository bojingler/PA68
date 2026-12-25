/* unit test of the descriptor routines: [] INT, STRUCT (INT, [] REAL), UNION (INT, REAL), REF INT, [] STRUCT */
#define PA_PROGRAM 1
#include "pa68rt.h"
#include "pa68desc.h"
#include <stdio.h>
static const char *pa_pos(int64_t node) { (void)node; return "desc_test"; }
static const pa_desc d_int = { PA_K_INT, 8, 8, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "INT" };
static const pa_desc d_real = { PA_K_REAL, 8, 8, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "REAL" };
static const pa_desc d_char = { PA_K_CHAR, 4, 4, 0, PA_F_FLAT, 0, NULL, NULL, NULL, NULL, "CHAR" };
static const pa_desc d_rowint = { PA_K_ROW, 40, 8, 1, 0, 0, &d_int, NULL, NULL, NULL, "[] INT" };
static const pa_desc d_rowreal = { PA_K_ROW, 40, 8, 1, 0, 0, &d_real, NULL, NULL, NULL, "[] REAL" };
static const pa_desc *const s_fields[] = { &d_int, &d_rowreal }; static const int32_t s_offsets[] = { 0, 8 };
static const pa_desc d_struct = { PA_K_STRUCT, 48, 8, 2, 0, 0, NULL, NULL, s_fields, s_offsets, "STRUCT (INT i, [] REAL r)" };
static const pa_desc d_refint = { PA_K_REF, 16, 8, 0, PA_F_FLAT | PA_F_SCOPE, 0, &d_int, NULL, NULL, NULL, "REF INT" };
static const pa_desc *const u_fields[] = { &d_int, &d_real, &d_char };
static const pa_desc d_union = { PA_K_UNION, 16, 8, 3, PA_F_FLAT, 8, NULL, NULL, u_fields, NULL, "UNION (INT, REAL, CHAR)" };
static const pa_desc d_rowstruct = { PA_K_ROW, 40, 8, 1, 0, 0, &d_struct, NULL, NULL, NULL, "[] STRUCT" };
static const pa_desc d_refrowint = { PA_K_REF, 16, 8, 0, PA_F_FLAT | PA_F_SCOPE, 0, &d_rowint, NULL, (const pa_desc *const[]){ &d_refint }, NULL, "REF [] INT" };
static const pa_desc *const un_fields[] = { &d_refint, &d_real }; static const pa_desc d_unames = { PA_K_UNION, 24, 8, 2, PA_F_FLAT, 8, NULL, NULL, un_fields, NULL, "UNION (REF INT, REAL)" };
static int fails = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)
int main(void) {
  pa_init();
  /* init */
  pa_row1 r; memset(&r, 0xAB, sizeof r); pa_init_d(&d_rowint, &r); CHECK(r.data == NULL && r.lw[0] == 1 && r.up[0] == 0);
  pa_char c = 0; pa_init_d(&d_char, &c); CHECK(c == 32);
  /* a row 1..4 with stride 16 (every second word of a buffer), copied to contiguous storage */
  int64_t buf[8] = { 10, 0, 20, 0, 30, 0, 40, 0 };
  pa_row1 v = { (char *)buf, 0, { 1 }, { 4 }, { 16 } };
  CHECK(pa_elements_d(&d_rowint, &v) == 4);
  pa_row1 cp; pa_copy_d(&d_rowint, &v, &cp);
  CHECK(cp.st[0] == 8 && cp.off == 0 && ((int64_t *)cp.data)[0] == 10 && ((int64_t *)cp.data)[3] == 40 && cp.data != (char *)buf);
  /* assignation into a name with equal bounds, element by element */
  int64_t dstbuf[4] = { 0, 0, 0, 0 }; pa_row1 name = { (char *)dstbuf, 0, { 1 }, { 4 }, { 8 } };
  pa_assign_d(&d_rowint, &name, &v, 0); CHECK(dstbuf[2] == 30 && name.data == (char *)dstbuf);
  /* a structure with a row: copy makes the row's storage fresh */
  struct { pa_int i; pa_row1 r; } sv = { 7, { (char *)buf, 0, { 1 }, { 4 }, { 16 } } }, sc;
  pa_copy_d(&d_struct, &sv, &sc); CHECK(sc.i == 7 && sc.r.data != (char *)buf && ((int64_t *)sc.r.data)[1] == 20);
  /* scope: the newest environ inside a row of names */
  pa_ref names[3] = { { buf, 3 }, { buf, 9 }, { buf, 5 } };
  static const pa_desc d_rowref = { PA_K_ROW, 40, 8, 1, PA_F_SCOPE, 0, &d_refint, NULL, NULL, NULL, "[] REF INT" };
  pa_row1 rn = { (char *)names, 0, { 1 }, { 3 }, { 16 } }; CHECK(pa_scope_d(&d_rowref, &rn) == 9);
  CHECK(pa_scope_d(&d_rowint, &v) == 0);
  /* union copy keeps the tag and the payload */
  struct { int32_t tag; int32_t pad; union { pa_int a1; pa_real a2; pa_char a3; } u; } uv = { 2, 0, { .a2 = 2.5 } }, uc;
  pa_copy_d(&d_union, &uv, &uc); CHECK(uc.tag == 2 && uc.u.a2 == 2.5);
  /* straightening a [] INT into UNION (INT, REAL, CHAR): four leaves, each united with tag 1 */
  CHECK(pa_straighten_count_d(&d_rowint, &d_union, &v, 0, 0) == 4);
  char out[4 * 16]; int64_t k = 0; pa_straighten_fill_d(&d_rowint, &d_union, &v, 0, out, &k);
  CHECK(k == 4 && *(int32_t *)(out + 16) == 1 && *(pa_int *)(out + 16 + 8) == 20);
  /* a structure: INT leaf plus the elements of its [] REAL */
  pa_real reals[2] = { 1.5, 2.5 }; struct { pa_int i; pa_row1 r; } sv2 = { 3, { (char *)reals, 0, { 1 }, { 2 }, { 8 } } };
  CHECK(pa_straighten_count_d(&d_struct, &d_union, &sv2, 0, 0) == 3);
  k = 0; pa_straighten_fill_d(&d_struct, &d_union, &sv2, 0, out, &k); CHECK(k == 3 && *(int32_t *)(out + 32) == 2 && *(pa_real *)(out + 40) == 2.5);
  /* straightening a name of a row into UNION (REF INT, REAL): one REF INT per element */
  int64_t ibuf[3] = { 1, 2, 3 }; pa_row1 irow = { (char *)ibuf, 0, { 1 }, { 3 }, { 8 } }; pa_ref rr = { &irow, 4 };
  CHECK(pa_straighten_count_d(&d_refrowint, &d_unames, &rr, 1, 0) == 3);
  char out2[3 * 24]; k = 0; pa_straighten_fill_d(&d_refrowint, &d_unames, &rr, 1, out2, &k);
  CHECK(k == 3 && *(int32_t *)(out2 + 24) == 1 && ((pa_ref *)(out2 + 24 + 8))->p == &ibuf[1] && ((pa_ref *)(out2 + 24 + 8))->env == 4);
  /* a row value of names of rows: the names it holds are taken apart as one given is, REF INT for each of their elements */
  static const pa_desc d_rowrefrow = { PA_K_ROW, 40, 8, 1, PA_F_SCOPE, 0, &d_refrowint, NULL, NULL, NULL, "[] REF [] INT" };
  pa_ref held[2] = { { &irow, 4 }, { &irow, 6 } }; pa_row1 rh = { (char *)held, 0, { 1 }, { 2 }, { 16 } };
  CHECK(pa_straighten_count_d(&d_rowrefrow, &d_unames, &rh, 0, 0) == 6);
  char out3[6 * 24]; k = 0; pa_straighten_fill_d(&d_rowrefrow, &d_unames, &rh, 0, out3, &k);
  CHECK(k == 6 && ((pa_ref *)(out3 + 4 * 24 + 8))->p == &ibuf[1] && ((pa_ref *)(out3 + 4 * 24 + 8))->env == 6);
  printf(fails ? "desc: %d failures\n" : "desc: all checks pass\n", fails);
  return fails ? 1 : 0;
}
