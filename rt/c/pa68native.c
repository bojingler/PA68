/* pa68native.c - helpers only the native backend (E3) calls: forms the C backend writes inline (plan/e3_design.md,
   doc/native.md).  Linked from libpa68rt.a; the prefix pa_n_ marks them, pa_x_ being the generated entry points. */
#include <stdint.h>
extern int64_t pa_native_checks;   /* the native program's check set: bit 1 bounds, bit 2 overflow (rt/c/pa68entry.c) */
#define PA_CHECK_BOUNDS ((pa_native_checks & 1) != 0)
#define PA_CHECK_OVERFLOW ((pa_native_checks & 2) != 0)
#define PA_CHECK_REAL ((pa_native_checks & 4) != 0)
#include "pa68rt.h"
#include <stdlib.h>
static const char *pa_pos(int64_t node) { return pa_pos_hook ? pa_pos_hook(node) : "?"; }   /* the program's positions */

/* a character as a one-element string, into *out */
void pa_n_char_row(pa_char c, pa_row1 *out) { *out = pa_char_string(c); }
/* a fresh row [1 : n] of elements of es bytes, into *out (displays, complex parts) */
void pa_n_row1_into(pa_row1 *out, int64_t n, int64_t es) { *out = pa_new_row1(n, (size_t)es); }
/* a text n times: refused at node where it cannot be had, before the runtime core is asked (pa_times_room in rt/c/pa68rt.h, X86) */
void pa_n_times_room(const pa_row1 *s, int64_t n, int64_t node) { pa_times_room(pa_elems(s->lw[0], s->up[0]), n, node); }
/* the row of booleans of a word of width bits, the most significant first (RR 10.2.3.8.i widening) */
void pa_n_bits_row(uint64_t word, int64_t width, pa_row1 *out) {
  *out = pa_new_row1(width, sizeof(pa_bool));
  for (int64_t i = 0; i < width; i++) ((pa_bool *)out->data)[i] = (pa_bool)((word >> (width - 1 - i)) & 1);
}
/* a row of booleans packed into a word of wd bits (RR 10.2.3.8.l), the row by its place.  One that is longer than the width goes
   through the entries of the runtime, which ask the checks of the text the node stands in */
extern pa_bits pa_x_bits_pack(pa_row1 s, int wd, int64_t node);
extern pa_uwide pa_x_wbits_pack(pa_row1 s, int64_t node);
pa_bits pa_n_bits_pack(const pa_row1 *s, int64_t wd, int64_t node) {
  return pa_elems(s->lw[0], s->up[0]) > wd ? pa_x_bits_pack(*s, (int)wd, node) : pa_bits_pack(*s, (int)wd, node);
}
pa_uwide pa_n_wbits_pack(const pa_row1 *s, int64_t node) {
  return pa_elems(s->lw[0], s->up[0]) > 128 ? pa_x_wbits_pack(*s, node) : pa_wbits_pack(*s, node);
}
/* a binary64 complex number to an integral power, the parts into out[0], out[1]; checked: the real check is on at node (the caller's
   check set: a compiled session's inputs differ, X183) */
void pa_n_cpow(pa_real cr, pa_real ci, pa_int e, pa_real *out, int64_t node, int64_t checked) {
  pa_real xr = 1.0, xi = 0.0;   /* (X212) every step a real operation by the rule (spec/manifest.md 9), as the other engines take them,
                                   under every check set (pa_r_OP is the instruction); (X221) the caller checks the parts under the check */
  for (pa_int k = 0; k < (e < 0 ? -e : e); k++) { pa_real nr = pa_r_sub(pa_r_mul(xr, cr), pa_r_mul(xi, ci)); xi = pa_r_add(pa_r_mul(xr, ci), pa_r_mul(xi, cr)); xr = nr; }
  if (e < 0) {   /* (X221) the Report divides 1 by the power (RR 10.2.3.7.t): its zero norm is a division by zero under the check (D95) */
    pa_real d = pa_r_add(pa_r_mul(xr, xr), pa_r_mul(xi, xi));
    if (checked && d == 0.0) pa_fail("division by zero", node, "complex division by zero");
    xr = pa_r_div(xr, d); xi = pa_r_div(-xi, d);
  }
  out[0] = xr; out[1] = xi;
}

/* ---- generators: the storage of a LOC or HEAP name initialised from the actual bounds ----
   bounds holds the bound slots of the generator in the lowering's layout (two per row dimension, then the
   element's, a structure's fields in order; an absent lower bound is 1, an absent upper bound 0), as the C
   backend's emit_init_storage reads them; every element of a row takes the same slots. */
#include "pa68desc.h"
void pa_n_row_d_into(pa_row1 *out, int64_t n, const pa_desc *elem) { *out = pa_new_row_d(n, elem, (size_t)elem->size); }   /* storage the collector scans by the element */
static int pa_n_needs_init(const pa_desc *d) {
  if (d->flags & PA_F_ZEROS) return 0;   /* (X264) said by the emitter: a mode that names another twice, and so on n times, was walked 2^n times */
  if (d->kind == PA_K_ROW || d->kind == PA_K_CHAR) return 1;
  if (d->kind == PA_K_STRUCT) for (int i = 0; i < d->n; i++) if (pa_n_needs_init(d->fields[i])) return 1;
  return 0;
}
static int64_t pa_n_slots_of(const pa_desc *d) {   /* the bound slots a mode's generator consumes */
  if (d->flags & PA_F_UNBOUND) return 0;   /* (likewise; with rows inside there are as many as the generator was given) */
  if (d->kind == PA_K_ROW) return 2 * d->n + (pa_n_needs_init(d->elem) ? pa_n_slots_of(d->elem) : 0);
  if (d->kind == PA_K_STRUCT) { int64_t s = 0; for (int i = 0; i < d->n; i++) if (pa_n_needs_init(d->fields[i])) s += pa_n_slots_of(d->fields[i]); return s; }
  return 0;
}
static __thread int64_t pa_n_node;   /* the node of the generator at work: a row that cannot be had is refused there (X86; kept here,
                                         not handed down: as a seventh parameter beside the six it cost the routine 2 ns a row) */
/* where: 0 the data stack, 1 the heap, otherwise the record of a vector generator's site (X172b; rt/c/pa68vec.h): while a
   device is attached a block of plain elements goes to the layer with it, any other block to the heap (with nothing
   attached a vector generator's rows cost what a heap generator's do: the test of pa_vec_on is the whole difference) */
extern uint8_t pa_vec_on;   /* (X172b) a device is attached and ready (pa68par.c); the layer's entry is named weakly, so that
                               a program that writes no VEC links no object of the layer: pa68vec.o comes in with a table of
                               sites, whose header names pa_vec_layer, and only the layer raises the flag */
extern void *pa_x_vec_d(const void *desc, size_t count, size_t elem_size, const void *site) __attribute__((weak));
static void pa_n_init_at(const pa_desc *d, char *p, const int64_t *b, int64_t nb, int64_t *pos, intptr_t where) {
  if (d->kind == PA_K_ROW) {
    int nd = d->n; int64_t es = d->elem->size; int64_t *lw = pa_rd_lw(p, nd), *up = pa_rd_up(p, nd), *st = pa_rd_st(p, nd);
    /* the bounds from their slots and, on the way, the number of elements of an ordinary row (pa_row_dim in rt/c/pa68rt.h); any
       other row is asked the exact way and refused where it cannot be had, before any storage is taken (X86) */
    int64_t at = *pos; uint64_t count = 1; int ordinary = 1;
    for (int j = 0; j < nd; j++) {
      int64_t l = at < nb ? b[at++] : 1, u = at < nb ? b[at++] : 0;
      lw[j] = l; up[j] = u; ordinary &= pa_row_dim(&count, l, u);
    }
    *pos = at;
    int64_t n = ordinary && pa_row_ordinary((size_t)es) ? (int64_t)count : pa_row_elems_exact(nd, lw, up, (size_t)es, pa_n_node);
    st[nd - 1] = es; for (int j = nd - 1; j >= 1; j--) st[j - 1] = st[j] * pa_elems(lw[j], up[j]);
    /* a flexible row without elements whose elements would have bounds: the place of its ghost, which gets them (RR 2.1.3.4.c; pa68desc.c) */
    int64_t places = (n == 0 && (d->flags & PA_F_FLEX) && (d->elem->flags & PA_F_BOUNDED)) ? 1 : n;
    /* a local row of elements that hold no pointer lies at the far end of the data stack, which no collection reads (X81) */
    *pa_rd_off(p) = 0; *pa_rd_data(p) = (char *)(where == 1 ? pa_heap_d(d->elem, (size_t)places, (size_t)es)
                                              : where != 0 ? (pa_vec_on && pa68_gc_plain(d->elem) ? pa_x_vec_d(d->elem, (size_t)places, (size_t)es, (const void *)where)
                                                                                    : pa_heap_d(d->elem, (size_t)places, (size_t)es))
                                              : places > 0 && pa68_gc_plain(d->elem) ? pa_ds_alloc_plain((size_t)places * (size_t)es + 1, p)
                                              : pa_ds_alloc((size_t)places * (size_t)es + 1));
    if (pa_n_needs_init(d->elem)) {
      int64_t save = *pos;
      if (places > 1 && pa_n_slots_of(d->elem) == 0) {
        /* (X170d) an element without rows inside takes no bounds, and its generator only blanks its characters into
           storage that came as zeros (every source above clears: the data stack's two allocators, the heap, and the VEC
           layer's blocks, which the collector's domains clear, in shared memory by the library's fill): every element is
           the first one.  So the first is made here as before and the rest copied from it in doubling runs (no page is
           touched that the loop did not touch); one call an element made a row of characters 6.2 times slower to make
           than to clear (the cost hunt of 2026-11-29) */
        char *e = *pa_rd_data(p); pa_n_init_at(d->elem, e, b, nb, pos, where);
        for (int64_t done = 1; done < places; done *= 2) memcpy(e + done * es, e, (size_t)((places - done < done ? places - done : done) * es));
      } else
        for (int64_t k = 0; k < places; k++) { *pos = save; pa_n_init_at(d->elem, *pa_rd_data(p) + k * es, b, nb, pos, where); }
      *pos = save + pa_n_slots_of(d->elem);
    }
  } else if (d->kind == PA_K_STRUCT) {
    for (int i = 0; i < d->n; i++) if (pa_n_needs_init(d->fields[i])) pa_n_init_at(d->fields[i], p + d->offsets[i], b, nb, pos, where);
  } else if (d->kind == PA_K_CHAR) *(pa_char *)p = 32;
}
void pa_n_init_storage(const pa_desc *d, void *p, const int64_t *bounds, int64_t nb, intptr_t where, int64_t node) {
  int64_t pos = 0; pa_n_node = node; pa_n_init_at(d, (char *)p, bounds, nb, &pos, where);
}

/* ---- futures, 128-bit words and the fields of a row of structures ---- */
pa_fut *pa_n_new_fut(void (*run)(pa_fut *), pa_frame *env, void *args, int64_t scope, int64_t node) { return pa_new_fut(run, env, args, scope, node); }
pa_real pa_n_real_of_wide(pa_wide w) { return (pa_real)w; }
pa_lreal pa_n_lreal_of_wide(pa_wide w) { return (pa_lreal)w; }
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
  /* the odometer counts from 0 to the length of each dimension: an index that ran from lw[j] up to up[j] wrapped where
     the dimension ends at the largest integer, never carried, and took the fields of other elements (X86) */
  int64_t idx[64], len[64]; for (int j = 0; j < nd; j++) { idx[j] = 0; len[j] = pa_elems(lw[j], up[j]); }
  const char *src = *pa_rd_data((void *)row) + *pa_rd_off((void *)row);
  for (int64_t k = 0; k < n; k++) {
    int64_t o = 0; for (int j = 0; j < nd; j++) o += idx[j] * st[j];
    memcpy(data + k * fs, src + o + foff, (size_t)fs);
    for (int j = nd - 1; j >= 0; j--) { if (++idx[j] < len[j]) break; idx[j] = 0; }
  }
}
/* a complex number of the x87 format to an integral power, the parts into out[0], out[1]; checked as pa_n_cpow's */
void pa_n_lcpow(pa_lreal cr, pa_lreal ci, pa_int e, pa_lreal *out, int64_t node, int64_t checked) {
  pa_lreal xr = 1.0L, xi = 0.0L;
  for (pa_int k = 0; k < (e < 0 ? -e : e); k++) { pa_lreal nr = xr * cr - xi * ci; xi = xr * ci + xi * cr; xr = nr; }
  if (e < 0) {
    pa_lreal d = xr * xr + xi * xi;
    if (checked && d == 0.0L) pa_fail("division by zero", node, "complex division by zero");   /* (X221) as pa_n_cpow */
    xr = xr / d; xi = -xi / d;
  }
  out[0] = xr; out[1] = xi;
}

/* ---- the unit registry (X6b, plan/x6_design.md): every loaded object's globals table (frame, map pairs), position
        table and unit names.  An AOT program registers its one table from main (rt/c/pa68main.c); the JIT host
        registers one per attempt and never unregisters (an attempt that failed keeps the closures stored into
        earlier frames valid).  pa_x_pos searches the newest table first; pa_x_collect scans every table ---- */
typedef struct { const void *const *globals; int64_t nglobals; const int32_t (*npos)[4]; int64_t npos_count; const char *const *unit_name; } pa_unit_rec;
/* (X183) the checks of a compiled session's code, by node.  Every attempt's object registers its unit at its entry, after
   the host has set pa_native_checks to the checks the attempt was compiled under; an attempt's own units follow the units
   the session keeps, so a node takes the checks of the newest attempt whose first node is not above it (an attempt that
   failed and the next one begin at the same node: the next one's).  A byte a node; the table is made anew where it must
   grow and the old one is never freed (a worker may be reading it).  A node beyond it has the checks the host set last,
   which are the newest attempt's.  Written by the main thread alone (the loads of the session).  For a session only,
   whose nodes are numbered from 1: in a linked program the nodes of a module compiled apart begin at key * 2^21, and
   pa_x_checks_apart, which a program's helpers ask, does not read the table */
typedef struct { int64_t cap; uint8_t b[]; } pa_checks_table;
static pa_checks_table *pa_checks_now = NULL;
extern int64_t (*pa_checks_hook)(int64_t);
static void pa_note_checks(int64_t lo, int64_t hi, int64_t bits) {
  pa_checks_table *t = __atomic_load_n(&pa_checks_now, __ATOMIC_ACQUIRE);
  if (lo < 1) lo = 1;
  if (t == NULL || hi >= t->cap) {
    int64_t cap = t ? t->cap : 0, ncap = cap ? cap : 65536; while (ncap <= hi) ncap *= 2;
    pa_checks_table *n = (pa_checks_table *)malloc(sizeof *n + (size_t)ncap);
    if (n == NULL) return;   /* (no storage: the nodes keep the checks noted before, those beyond the table the newest) */
    n->cap = ncap;
    if (t) memcpy(n->b, t->b, (size_t)cap);
    memset(n->b + cap, (int)(uint8_t)bits, (size_t)(ncap - cap));
    __atomic_store_n(&pa_checks_now, n, __ATOMIC_RELEASE);
    t = n;
  }
  if (lo < t->cap) memset(t->b + lo, (int)(uint8_t)bits, (size_t)(t->cap - lo));
}
/* (X222) the checks of code compiled apart (M3, spec/modules.md 10): an operation takes the checks of the compilation of
   its text, also where a helper asks them.  A module's object registers its checks by its key (its nodes carry it, node +
   key * 2^21), an object that holds code of a unit compiled under other checks than its own (a routine of a module
   compiled for itself that the optimiser put in place, a bound of a mode such a module declares) the ranges of that
   unit's nodes with their checks (lo < node <= hi); both from the object's entry or register function, before the
   program runs.  The hook is set only where some code has other checks than the program's (pa_native_checks): a program
   of one compilation asks the word alone, as before */
int64_t pa_x_checks_at(int64_t node);
static uint8_t pa_apart_key[1024];   /* the checks of a key + 8; 0: none registered */
typedef struct { const int64_t *t; int64_t n; } pa_apart_ranges;
static pa_apart_ranges *pa_apart = NULL; static int64_t pa_napart = 0;
int64_t pa_x_checks_apart(int64_t node) {   /* (the review's F3) an object's ranges are in the order of its nodes: by halving */
  for (int64_t k = 0; k < pa_napart; k++) {
    const int64_t *t = pa_apart[k].t; int64_t lo = 0, hi = pa_apart[k].n - 1;
    while (lo <= hi) {
      int64_t mid = lo + (hi - lo) / 2;
      if (node <= t[3 * mid]) hi = mid - 1; else if (node > t[3 * mid + 1]) lo = mid + 1; else return t[3 * mid + 2];
    }
  }
  int64_t key = node >> 21;
  if (key > 0 && key < 1024 && pa_apart_key[key] != 0) return pa_apart_key[key] - 8;
  return pa_native_checks;
}
/* (the hook is set by the ranges: a module's object whose checks are other than the program's is a unit of the program's
   compilation with those checks, whose ranges the program registers; the key's checks are only read behind it) */
void pa_x_register_checks(int64_t key, int64_t bits) {
  if (key > 0 && key < 1024) pa_apart_key[key] = (uint8_t)(bits + 8);
}
/* (X222) a session's attempt that holds a unit read from the interface of a module compiled for itself: that unit's nodes
   (lo < node <= hi) have its own checks, the attempt's nodes behind it the attempt's (pa_native_checks, which the host has
   set); only where the session notes the checks by node */
void pa_x_note_unit_checks(int64_t lo, int64_t hi, int64_t bits) {
  if (pa_checks_hook != pa_x_checks_at) return;
  pa_note_checks(lo + 1, hi, bits); pa_note_checks(hi + 1, hi + 1, pa_native_checks);
}
void pa_x_note_apart_checks(const int64_t *t, int64_t n) {
  if (n <= 0) return;
  pa_apart_ranges *more = (pa_apart_ranges *)realloc(pa_apart, (size_t)(pa_napart + 1) * sizeof *more);
  if (more == NULL) return;   /* (no storage: the program's checks, as before) */
  pa_apart = more; pa_apart[pa_napart].t = t; pa_apart[pa_napart].n = n; pa_napart++;
  if (pa_checks_hook == NULL) pa_checks_hook = pa_x_checks_apart;
}
int64_t pa_x_checks_at(int64_t node) {   /* the hook a compiled session's host sets (rt/c/pa68jit.c) */
  if (node == INT64_MIN) return 7;   /* a helper given no node (rt/c/gen_entry.py): every check */
  pa_checks_table *t = __atomic_load_n(&pa_checks_now, __ATOMIC_ACQUIRE);
  return node <= 0 || t == NULL || node >= t->cap ? pa_native_checks : t->b[node];
}
static pa_unit_rec *pa_units = NULL; static int pa_nunits = 0, pa_units_cap = 0;
void pa_x_register_unit(const void *const *globals, int64_t nglobals, const int32_t (*npos)[4], int64_t npos_count, const char *const *unit_name) {
  pa_x_pool_collects();   /* (X158) native code collects: the pool may ask for collections */
  if (pa_nunits == pa_units_cap) { pa_units_cap = pa_units_cap ? 2 * pa_units_cap : 16; pa_units = (pa_unit_rec *)realloc(pa_units, (size_t)pa_units_cap * sizeof *pa_units); }
  pa_unit_rec r = { globals, nglobals, npos, npos_count, unit_name }; pa_units[pa_nunits++] = r;
  if (pa_checks_hook == pa_x_checks_at && npos_count > 0) pa_note_checks(npos[0][0], npos[npos_count - 1][0], pa_native_checks);   /* (X183: a session's) */
}
/* (X237) a compiled session's input that failed or stopped (rt/c/pa68jit.c): the brackets of the frames its attempt
   registered (its module's, and those of the modules found for it: static storage) end with it, as an input's brackets end
   where it completes.  A prelude that a failure cut left its frame at the depth of the brackets it was in, and the witness
   of an event routine or a format's routine over a block or a clause of labels there (D74, D76) took them as alive,
   where the interpreting session finds no activation of the frame */
int pa_x_units_count(void) { return pa_nunits; }
void pa_x_units_cut(int from) {
  for (int u = from; u < pa_nunits; u++)
    for (int64_t k = 0; k < pa_units[u].nglobals; k++) *(int32_t *)((char *)pa_units[u].globals[2 * k] + 16) = 0;
}
const char *pa_x_pos(int64_t node) {   /* "unit:line:column" of a source node, "?" for none */
  static __thread char b[600];   /* per worker: tasks format their paths */
  for (int u = pa_nunits - 1; u >= 0; u--) {
    const pa_unit_rec *r = &pa_units[u]; int64_t lo = 0, hi = r->npos_count - 1;
    while (lo <= hi) {
      int64_t mid = (lo + hi) / 2; int32_t n = r->npos[mid][0];
      if (n == node) {
        b[0] = 0; pa_append_cstr(b, sizeof b, r->unit_name[r->npos[mid][1]]); pa_append_cstr(b, sizeof b, ":");
        pa_append_int(b, sizeof b, r->npos[mid][2]); pa_append_cstr(b, sizeof b, ":"); pa_append_int(b, sizeof b, r->npos[mid][3]);
        return b;
      }
      if (n < node) lo = mid + 1; else hi = mid - 1;
    }
  }
  return "?";
}
/* the collector's roots (plan/g_design.md, D34; R0.3): the module and program frames by the registered tables, the
   suspended constituents of parallel clauses, a session's inactive data stack, the registered ranges the collector scans
   itself; then the pool's (rt/c/pa68par.c, pa_x_pool_collect): every worker's native frames by its dynamic chain (caller
   at 24, frame map at 32) and its data stack as words, the task records and the queues, taken apart by the computation
   each part belongs to, so that a future nothing else can reach is found (X158).  What is no future's computation is
   marked first.  The world is stopped around the scan (pa_x_stop_world) */
extern int pa_x_jit_roots(int k, char **base, char **top);
typedef struct { int32_t off, words; const void *desc; } pa_map_entry;
typedef struct { int64_t n; pa_map_entry e[]; } pa_map;
static void pa_scan_frame(const char *fp, const pa_map *map) {
  pa68_gc_mark_words(fp, 8);   /* the static link: the frozen environment of a pure routine is a block of the heap (X35), and the routine value it was called through may be gone */
  for (int64_t k = 0; k < map->n; k++) {
    const pa_map_entry *e = &map->e[k];
    if (e->desc) pa68_gc_mark_value(fp + e->off, e->desc); else pa68_gc_mark_words(fp + e->off, (size_t)e->words * 8);
  }
}
static void pa_scan_chain(const char *from, const char *to) {   /* the frames of a dynamic chain from a frame down to another, which is not scanned */
  for (const char *fp = from; fp && fp != to; fp = *(const char *const *)(fp + 24)) pa_scan_frame(fp, *(const pa_map *const *)(fp + 32));
}
extern void pa_x_vec_after_collection(void) __attribute__((weak));   /* (X172c) the layer takes the blocks freed in shared memory */
static void collect_with(int (*stop)(void));
extern int pa_x_errno_here(void); extern void pa_x_errno_back(int kept);   /* (X267: rt/c/pa68par.c, KEEP_ERRNO) */
void pa_x_collect(void) {
  extern void pa_x_poll_room(void);
  int kept = pa_x_errno_here();   /* C's errno is the program's: a poll may stand between a call and the read of it */
  pa_x_poll_room(); collect_with(pa_x_stop_world);
  pa_x_errno_back(kept);
}   /* (X203b) the room on the stack first: rt/c/pa68par.c */
extern int pa_x_stop_world_own(void);
void pa_x_collect_own(void) {   /* (X299) a poll in the text of the standard environment: it takes no callback of another thread up */
  extern void pa_x_poll_room(void);
  int kept = pa_x_errno_here(); pa_x_poll_room(); collect_with(pa_x_stop_world_own); pa_x_errno_back(kept);
}
extern int pa_x_stop_world_quiet(void);   /* (X177f, F5: rt/c/pa68par.c) */
void pa_x_collect_quiet(void) { collect_with(pa_x_stop_world_quiet); }   /* the layer's: no cancellation point */
extern __thread int pa_device_thread;   /* (V7b: rt/c/pa68par.c) */
static void collect_with(int (*stop)(void)) {
  if (pa_device_thread) return;   /* (V7b) a body run as a device runs it (the sim's host form) polls and does nothing: no collection waits for its thread */
  if (!stop()) return;   /* another worker collected while this one stopped, or the request is over */
  pa68_gc_begin();
  void *ft; char *db, *dt;
  for (int k = 0; pa_x_fiber_roots(k, &ft, &db, &dt); k++) {   /* the suspended constituents of parallel clauses (R1): the user task's */
    pa_scan_chain((const char *)ft, NULL);
    if (db) pa68_gc_mark_stack(db, (size_t)(dt - db));
  }
  for (int k = 0; pa_x_jit_roots(k, &db, &dt); k++) if (db) pa68_gc_mark_stack(db, (size_t)(dt - db));   /* the inactive data stack of a JIT session (rt/c/pa68jit.c) */
  for (int u = 0; u < pa_nunits; u++)
    for (int64_t k = 0; k < pa_units[u].nglobals; k++) pa_scan_frame((const char *)pa_units[u].globals[2 * k], (const pa_map *)pa_units[u].globals[2 * k + 1]);
  pa_x_pool_collect(pa_scan_chain);
  pa68_gc_end();
  if (pa_x_vec_after_collection) pa_x_vec_after_collection();   /* (with the world stopped: the list of each shared domain, to its backend's discard) */
  pa_x_resume_world();
}
