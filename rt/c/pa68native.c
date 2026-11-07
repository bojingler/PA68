/* pa68native.c - helpers only the native backend (E3) calls: forms the C backend writes inline (plan/e3_design.md,
   doc/native.md).  Linked from libpa68rt.a; the prefix pa_n_ marks them, pa_x_ being the generated entry points. */
#include <stdint.h>
extern int64_t pa_native_checks;   /* the native program's check set: bit 1 bounds, bit 2 overflow (rt/c/pa68entry.c) */
#define PA_CHECK_BOUNDS ((pa_native_checks & 1) != 0)
#define PA_CHECK_OVERFLOW ((pa_native_checks & 2) != 0)
#define PA_CHECK_REAL ((pa_native_checks & 4) != 0)
#include "pa68rt.h"
static const char *pa_pos(int64_t node) { return pa_pos_hook ? pa_pos_hook(node) : "?"; }   /* the program's positions */

/* a character as a one-element string, into *out */
void pa_n_char_row(pa_char c, pa_row1 *out) { *out = pa_char_string(c); }
/* a fresh row [1 : n] of elements of es bytes, into *out (displays, complex parts) */
void pa_n_row1_into(pa_row1 *out, int64_t n, int64_t es) { *out = pa_new_row1(n, (size_t)es); }
/* the row of booleans of a word of width bits, the most significant first (RR 10.2.3.8.i widening) */
void pa_n_bits_row(uint64_t word, int64_t width, pa_row1 *out) {
  *out = pa_new_row1(width, sizeof(pa_bool));
  for (int64_t i = 0; i < width; i++) ((pa_bool *)out->data)[i] = (pa_bool)((word >> (width - 1 - i)) & 1);
}
/* a row of booleans packed into a word, the first element the most significant (RR 10.2.3.8.l) */
pa_bits pa_n_bits_pack(pa_row1 s) {
  pa_bits b = 0; int64_t n = pa_elems(s.lw[0], s.up[0]);
  for (int64_t i = 0; i < n; i++) b = (b << 1) | (*(pa_bool *)(s.data + s.off + i * s.st[0]) ? 1u : 0u);
  return b;
}
/* a binary64 complex number to an integral power, the parts into out[0], out[1] */
void pa_n_cpow(pa_real cr, pa_real ci, pa_int e, pa_real *out) {
  pa_real xr = 1.0, xi = 0.0;
  for (pa_int k = 0; k < (e < 0 ? -e : e); k++) { pa_real nr = xr * cr - xi * ci; xi = xr * ci + xi * cr; xr = nr; }
  if (e < 0) { pa_real d = xr * xr + xi * xi; xr = xr / d; xi = -xi / d; }
  out[0] = xr; out[1] = xi;
}

/* ---- generators: the storage of a LOC or HEAP name initialised from the actual bounds ----
   bounds holds the bound slots of the generator in the lowering's layout (two per row dimension, then the
   element's, a structure's fields in order; an absent lower bound is 1, an absent upper bound 0), as the C
   backend's emit_init_storage reads them; every element of a row takes the same slots. */
#include "pa68desc.h"
void pa_n_row_d_into(pa_row1 *out, int64_t n, const pa_desc *elem) { *out = pa_new_row_d(n, elem, (size_t)elem->size); }   /* storage the collector scans by the element */
static int pa_n_needs_init(const pa_desc *d) {
  if (d->kind == PA_K_ROW || d->kind == PA_K_CHAR) return 1;
  if (d->kind == PA_K_STRUCT) for (int i = 0; i < d->n; i++) if (pa_n_needs_init(d->fields[i])) return 1;
  return 0;
}
static int64_t pa_n_slots_of(const pa_desc *d) {   /* the bound slots a mode's generator consumes */
  if (d->kind == PA_K_ROW) return 2 * d->n + (pa_n_needs_init(d->elem) ? pa_n_slots_of(d->elem) : 0);
  if (d->kind == PA_K_STRUCT) { int64_t s = 0; for (int i = 0; i < d->n; i++) if (pa_n_needs_init(d->fields[i])) s += pa_n_slots_of(d->fields[i]); return s; }
  return 0;
}
static void pa_n_init_at(const pa_desc *d, char *p, const int64_t *b, int64_t nb, int64_t *pos, int on_heap) {
  if (d->kind == PA_K_ROW) {
    int nd = d->n; int64_t es = d->elem->size; int64_t *lw = pa_rd_lw(p, nd), *up = pa_rd_up(p, nd), *st = pa_rd_st(p, nd);
    for (int j = 0; j < nd; j++) { lw[j] = *pos < nb ? b[(*pos)++] : 1; up[j] = *pos < nb ? b[(*pos)++] : 0; }
    int64_t n = 1; for (int j = 0; j < nd; j++) n *= pa_elems(lw[j], up[j]);
    st[nd - 1] = es; for (int j = nd - 1; j >= 1; j--) st[j - 1] = st[j] * pa_elems(lw[j], up[j]);
    *pa_rd_off(p) = 0; *pa_rd_data(p) = (char *)(on_heap ? pa_heap_d(d->elem, (size_t)n, (size_t)es) : pa_ds_alloc((size_t)n * (size_t)es + 1));
    if (pa_n_needs_init(d->elem)) {
      int64_t save = *pos;
      for (int64_t k = 0; k < n; k++) { *pos = save; pa_n_init_at(d->elem, *pa_rd_data(p) + k * es, b, nb, pos, on_heap); }
      *pos = save + pa_n_slots_of(d->elem);
    }
  } else if (d->kind == PA_K_STRUCT) {
    for (int i = 0; i < d->n; i++) if (pa_n_needs_init(d->fields[i])) pa_n_init_at(d->fields[i], p + d->offsets[i], b, nb, pos, on_heap);
  } else if (d->kind == PA_K_CHAR) *(pa_char *)p = 32;
}
void pa_n_init_storage(const pa_desc *d, void *p, const int64_t *bounds, int64_t nb, int on_heap) {
  int64_t pos = 0; pa_n_init_at(d, (char *)p, bounds, nb, &pos, on_heap);
}

/* ---- futures, 128-bit words and the fields of a row of structures ---- */
pa_fut *pa_n_new_fut(void (*run)(pa_fut *), pa_frame *env, void *args, int64_t scope, int64_t node) { return pa_new_fut(run, env, args, scope, node); }
pa_real pa_n_real_of_wide(pa_wide w) { return (pa_real)w; }
pa_lreal pa_n_lreal_of_wide(pa_wide w) { return (pa_lreal)w; }
pa_uwide pa_n_wbit(pa_int i) { return (i >= 1 && i <= 128) ? ((pa_uwide)1) << (128 - i) : 0; }
void pa_n_wbits_row(pa_uwide word, int64_t width, pa_row1 *out) {
  *out = pa_new_row1(width, sizeof(pa_bool));
  for (int64_t i = 0; i < width; i++) ((pa_bool *)out->data)[i] = (pa_bool)((word >> (width - 1 - i)) & 1);
}
/* the row of the values of field f (0-based) of a row of structures: fresh contiguous storage, the bounds kept */
void pa_n_select_row(const pa_desc *rd, const void *row, int32_t f, void *out) {
  int nd = rd->n; const pa_desc *ed = rd->elem; const pa_desc *fd = ed->fields[f]; int64_t foff = ed->offsets[f]; int64_t fs = fd->size;
  const int64_t *lw = pa_rd_lw((void *)row, nd), *up = pa_rd_up((void *)row, nd), *st = pa_rd_st((void *)row, nd);
  int64_t *olw = pa_rd_lw(out, nd), *oup = pa_rd_up(out, nd), *ost = pa_rd_st(out, nd);
  int64_t n = 1; for (int j = 0; j < nd; j++) { olw[j] = lw[j]; oup[j] = up[j]; n *= pa_elems(lw[j], up[j]); }
  ost[nd - 1] = fs; for (int j = nd - 1; j >= 1; j--) ost[j - 1] = ost[j] * pa_elems(lw[j], up[j]);
  char *data = (char *)pa_heap_d(fd, (size_t)n, (size_t)fs); *pa_rd_data(out) = data; *pa_rd_off(out) = 0;
  int64_t idx[64]; for (int j = 0; j < nd; j++) idx[j] = lw[j];
  const char *src = *pa_rd_data((void *)row) + *pa_rd_off((void *)row);
  for (int64_t k = 0; k < n; k++) {
    int64_t o = 0; for (int j = 0; j < nd; j++) o += (idx[j] - lw[j]) * st[j];
    memcpy(data + k * fs, src + o + foff, (size_t)fs);
    for (int j = nd - 1; j >= 0; j--) { if (++idx[j] <= up[j]) break; idx[j] = lw[j]; }
  }
}
/* a complex number of the x87 format to an integral power, the parts into out[0], out[1] */
void pa_n_lcpow(pa_lreal cr, pa_lreal ci, pa_int e, pa_lreal *out) {
  pa_lreal xr = 1.0L, xi = 0.0L;
  for (pa_int k = 0; k < (e < 0 ? -e : e); k++) { pa_lreal nr = xr * cr - xi * ci; xi = xr * ci + xi * cr; xr = nr; }
  if (e < 0) { pa_lreal d = xr * xr + xi * xi; xr = xr / d; xi = -xi / d; }
  out[0] = xr; out[1] = xi;
}
