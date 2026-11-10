/* pa68desc.c - the table-driven mode routines of the native backend (plan/e3_design.md, S1).  Every routine
   mirrors the per-mode C helper the C backend generates (src/backend/cgen.a68: init_K, copy_K, scope_K,
   assign_K, str_K_U), so that a value handled by either engine has the same representation and the same
   semantics: the Report's assignation into a non-flexible row name (RR 5.2.1.2.b, bounds compared under
   the bounds check), copies as fresh contiguous storage, environ ages as the newest inside (Foundation 2.10),
   straightening per RR 10.3.2.3. */
#include <stdint.h>
extern int64_t pa_native_checks;   /* the native program's check set: bit 1 bounds, bit 2 overflow (rt/c/pa68entry.c) */
#define PA_CHECK_BOUNDS ((pa_native_checks & 1) != 0)
#define PA_CHECK_OVERFLOW ((pa_native_checks & 2) != 0)
#define PA_CHECK_REAL ((pa_native_checks & 4) != 0)
#include "pa68rt.h"
#include "pa68desc.h"
static const char *pa_pos(int64_t node) { return pa_pos_hook ? pa_pos_hook(node) : "?"; }   /* the program's positions */

const pa_desc *pa_deflex_d(const pa_desc *d) { return d->deflexed ? d->deflexed : d; }

int64_t pa_elements_d(const pa_desc *d, const void *row) {
  int64_t n = 1; const int64_t *lw = pa_rd_lw((void *)row, d->n), *up = pa_rd_up((void *)row, d->n);
  for (int i = 0; i < d->n; i++) n *= pa_elems(lw[i], up[i]);
  return n;
}

/* ---- the zero pattern (D16): zero bytes, a blank CHAR, rows [1 : 0] ---- */
void pa_init_d(const pa_desc *d, void *p) {
  switch (d->kind) {
  case PA_K_CHAR: *(pa_char *)p = 32; break;
  case PA_K_ROW: {
    *pa_rd_data(p) = NULL; *pa_rd_off(p) = 0;
    int64_t *lw = pa_rd_lw(p, d->n), *up = pa_rd_up(p, d->n), *st = pa_rd_st(p, d->n);
    for (int i = 0; i < d->n; i++) { lw[i] = 1; up[i] = 0; st[i] = 0; }
    break; }
  case PA_K_STRUCT:
    for (int i = 0; i < d->n; i++) pa_init_d(d->fields[i], (char *)p + d->offsets[i]);
    break;
  default: break;   /* zero bytes already (storage comes zeroed) */
  }
}

/* ---- a copy: rows get fresh contiguous storage, recursively ---- */
void pa_copy_d(const pa_desc *d, const void *v, void *out) {
  if (d->flags & PA_F_FLAT) { if (out != v) memcpy(out, v, (size_t)d->size); return; }
  switch (d->kind) {
  case PA_K_ROW: {
    int nd = d->n; const pa_desc *e = d->elem; size_t es = (size_t)e->size;
    const int64_t *lw = pa_rd_lw((void *)v, nd), *up = pa_rd_up((void *)v, nd), *st = pa_rd_st((void *)v, nd);
    int64_t n = pa_elements_d(d, v);
    char *data = (char *)pa_heap_d(e, (size_t)n, es);
    pa_linearize(data, *pa_rd_data((void *)v), *pa_rd_off((void *)v), nd, lw, up, st, es);
    if (!(e->flags & PA_F_FLAT)) for (int64_t k = 0; k < n; k++) pa_copy_d(e, data + (size_t)k * es, data + (size_t)k * es);
    if (out != v) memcpy(out, v, pa_rd_size(nd));
    *pa_rd_data(out) = data; *pa_rd_off(out) = 0;
    int64_t *ost = pa_rd_st(out, nd); const int64_t *olw = pa_rd_lw(out, nd), *oup = pa_rd_up(out, nd);
    ost[nd - 1] = (int64_t)es;
    for (int i = nd - 2; i >= 0; i--) ost[i] = ost[i + 1] * pa_elems(olw[i + 1], oup[i + 1]);
    break; }
  case PA_K_STRUCT:
    if (out != v) memcpy(out, v, (size_t)d->size);
    for (int i = 0; i < d->n; i++) {
      const pa_desc *f = d->fields[i];
      if (!(f->flags & PA_F_FLAT)) pa_copy_d(f, (char *)out + d->offsets[i], (char *)out + d->offsets[i]);
    }
    break;
  case PA_K_UNION: {
    if (out != v) memcpy(out, v, (size_t)d->size);
    int32_t tag = *(const int32_t *)v;
    if (tag >= 1 && tag <= d->n) {
      const pa_desc *f = d->fields[tag - 1];
      if (!(f->flags & PA_F_FLAT)) pa_copy_d(f, (char *)out + d->payload, (char *)out + d->payload);
    }
    break; }
  default: if (out != v) memcpy(out, v, (size_t)d->size); break;
  }
}

/* ---- the newest environ age inside a value ---- */
int64_t pa_scope_d(const pa_desc *d, const void *v) {
  if (!(d->flags & PA_F_SCOPE)) return 0;
  switch (d->kind) {
  case PA_K_REF: return ((const pa_ref *)v)->env;
  case PA_K_PROC: return ((const pa_proc *)v)->scope;
  case PA_K_FUT: { const pa_fut *f = *(pa_fut *const *)v; return f ? f->scope : 0; }
  case PA_K_ROW: {
    int nd = d->n; const pa_desc *e = d->elem; int64_t s = 0;
    const int64_t *lw = pa_rd_lw((void *)v, nd), *up = pa_rd_up((void *)v, nd), *st = pa_rd_st((void *)v, nd);
    int64_t n = pa_elements_d(d, v); const char *data = *pa_rd_data((void *)v) + *pa_rd_off((void *)v);
    for (int64_t k = 0; k < n; k++) { int64_t x = pa_scope_d(e, data + pa_row_offset(k, nd, lw, up, st)); if (x > s) s = x; }
    return s; }
  case PA_K_STRUCT: {
    int64_t s = 0;
    for (int i = 0; i < d->n; i++) { int64_t x = pa_scope_d(d->fields[i], (const char *)v + d->offsets[i]); if (x > s) s = x; }
    return s; }
  case PA_K_UNION: {
    int32_t tag = *(const int32_t *)v;
    return (tag >= 1 && tag <= d->n) ? pa_scope_d(d->fields[tag - 1], (const char *)v + d->payload) : 0; }
  default: return 0;
  }
}

/* ---- assignation (RR 5.2.1.2.b) into the storage of a name ---- */
void pa_assign_d(const pa_desc *d, void *name, const void *v, int64_t node) {
  switch (d->kind) {
  case PA_K_ROW:
    if (d->flags & PA_F_FLEX) { pa_copy_d(d, v, name); return; }
    if (*pa_rd_data(name) == NULL) { pa_copy_d(d, v, name); return; }
    else {
      int nd = d->n; const pa_desc *e = d->elem; size_t es = (size_t)e->size;
      int64_t *dlw = pa_rd_lw(name, nd), *dup = pa_rd_up(name, nd), *dst = pa_rd_st(name, nd);
      const int64_t *lw = pa_rd_lw((void *)v, nd), *up = pa_rd_up((void *)v, nd), *st = pa_rd_st((void *)v, nd);
      if (PA_CHECK_BOUNDS) for (int i = 0; i < nd; i++) if (dlw[i] != lw[i] || dup[i] != up[i]) pa_fail("bounds", node, "the bounds of the assigned row differ from those of the name");
      int64_t n = pa_elements_d(d, v);
      if ((e->flags & PA_F_FLAT) && pa_assign_flat(*pa_rd_data(name) + *pa_rd_off(name), dlw, dup, dst, *pa_rd_data((void *)v) + *pa_rd_off((void *)v), lw, up, st, nd, es, n)) return;
      char *mark = pa_ds_top; char *tmp = (char *)pa_ds_alloc((size_t)n * es);
      pa_linearize(tmp, *pa_rd_data((void *)v), *pa_rd_off((void *)v), nd, lw, up, st, es);
      char *base = *pa_rd_data(name) + *pa_rd_off(name);
      for (int64_t k = 0; k < n; k++) {
        char *dstp = base + pa_row_offset(k, nd, dlw, dup, dst);
        if (e->flags & PA_F_FLAT) memcpy(dstp, tmp + (size_t)k * es, es);
        else pa_assign_d(e, dstp, tmp + (size_t)k * es, node);
      }
      pa_ds_top = mark;
    }
    return;
  case PA_K_STRUCT:
    for (int i = 0; i < d->n; i++) {
      const pa_desc *f = d->fields[i];
      if (f->kind == PA_K_ROW || ((f->kind == PA_K_STRUCT || f->kind == PA_K_UNION) && !(f->flags & PA_F_FLAT)))
        pa_assign_d(f, (char *)name + d->offsets[i], (const char *)v + d->offsets[i], node);
      else memcpy((char *)name + d->offsets[i], (const char *)v + d->offsets[i], (size_t)f->size);
    }
    return;
  case PA_K_UNION:   /* a union name receives a copy of the value (its constituent may change) */
    pa_copy_d(d, v, name); return;
  default: memcpy(name, v, (size_t)d->size); return;
  }
}

/* ---- straightening (RR 10.3.2.3) ---- */
static int pa_leaf_of(const pa_desc *u, const pa_desc *d) {   /* the 1-based constituent of u that d is, or 0 */
  const pa_desc *dd = pa_deflex_d(d);
  for (int i = 0; i < u->n; i++) if (pa_deflex_d(u->fields[i]) == dd) return i + 1;
  return 0;
}
static void pa_unite_into(const pa_desc *u, int tag, const void *v, size_t vsize, void *out) {
  memset(out, 0, (size_t)u->size); *(int32_t *)out = tag; memcpy((char *)out + u->payload, v, vsize);
}
int64_t pa_straighten_count_d(const pa_desc *d, const pa_desc *u, const void *v, int names) {
  const pa_desc *vd = d;                 /* names: d is the mode of the name, its referent is straightened */
  const void *val = v;
  pa_ref ref;
  if (names) {
    ref = *(const pa_ref *)v; if (ref.p == NULL) return 0;
    vd = d->elem;   /* a REF descriptor keeps its referent in elem */
    val = ref.p;
  }
  if (pa_leaf_of(u, names ? d : vd)) return 1;
  switch (vd->kind) {
  case PA_K_ROW: {
    int64_t n = pa_elements_d(vd, val); const pa_desc *e = vd->elem;
    if (names) {
      /* the names of the elements: leaves when REF element is a constituent */
      const pa_desc *re = d->fields ? d->fields[0] : NULL;   /* the REF-of-element descriptor, if the backend supplied it */
      if (re && pa_leaf_of(u, re)) return n;
      int64_t total = 0; const int64_t *lw = pa_rd_lw((void *)val, vd->n), *up = pa_rd_up((void *)val, vd->n), *st = pa_rd_st((void *)val, vd->n);
      const char *data = *pa_rd_data((void *)val) + *pa_rd_off((void *)val);
      for (int64_t k = 0; k < n; k++) { pa_ref x = { (void *)(data + pa_row_offset(k, vd->n, lw, up, st)), ref.env }; total += pa_straighten_count_d(re, u, &x, 1); }
      return total;
    } else {
      if (pa_leaf_of(u, e)) return n;
      int64_t total = 0; const int64_t *lw = pa_rd_lw((void *)val, vd->n), *up = pa_rd_up((void *)val, vd->n), *st = pa_rd_st((void *)val, vd->n);
      const char *data = *pa_rd_data((void *)val) + *pa_rd_off((void *)val);
      for (int64_t k = 0; k < n; k++) total += pa_straighten_count_d(e, u, data + pa_row_offset(k, vd->n, lw, up, st), 0);
      return total;
    } }
  case PA_K_STRUCT: {
    int64_t total = 0;
    for (int i = 0; i < vd->n; i++) {
      if (names) { const pa_desc *rf = d->fields ? d->fields[i] : NULL; pa_ref x = { (char *)val + vd->offsets[i], ref.env }; total += pa_straighten_count_d(rf, u, &x, 1); }
      else total += pa_straighten_count_d(vd->fields[i], u, (const char *)val + vd->offsets[i], 0);
    }
    return total; }
  default: return 0;
  }
}
void pa_straighten_fill_d(const pa_desc *d, const pa_desc *u, const void *v, int names, void *out, int64_t *k) {
  const pa_desc *vd = d; const void *val = v; pa_ref ref;
  if (names) { ref = *(const pa_ref *)v; if (ref.p == NULL) return; vd = d->elem; val = ref.p; }
  int tag = pa_leaf_of(u, names ? d : vd);
  if (tag) { pa_unite_into(u, tag, v, names ? sizeof(pa_ref) : (size_t)vd->size, (char *)out + (size_t)(*k)++ * (size_t)u->size); return; }
  switch (vd->kind) {
  case PA_K_ROW: {
    int64_t n = pa_elements_d(vd, val); const pa_desc *e = vd->elem;
    const int64_t *lw = pa_rd_lw((void *)val, vd->n), *up = pa_rd_up((void *)val, vd->n), *st = pa_rd_st((void *)val, vd->n);
    const char *data = *pa_rd_data((void *)val) + *pa_rd_off((void *)val);
    for (int64_t q = 0; q < n; q++) {
      const char *x = data + pa_row_offset(q, vd->n, lw, up, st);
      if (names) { const pa_desc *re = d->fields ? d->fields[0] : NULL; pa_ref r = { (void *)x, ref.env }; pa_straighten_fill_d(re, u, &r, 1, out, k); }
      else pa_straighten_fill_d(e, u, x, 0, out, k);
    }
    break; }
  case PA_K_STRUCT:
    for (int i = 0; i < vd->n; i++) {
      if (names) { const pa_desc *rf = d->fields ? d->fields[i] : NULL; pa_ref r = { (char *)val + vd->offsets[i], ref.env }; pa_straighten_fill_d(rf, u, &r, 1, out, k); }
      else pa_straighten_fill_d(vd->fields[i], u, (const char *)val + vd->offsets[i], 0, out, k);
    }
    break;
  default: break;
  }
}
