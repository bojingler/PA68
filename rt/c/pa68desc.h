/* pa68desc.h - mode descriptors for the native backend (E3) and the collector (plan/e3_design.md, D25).
   One descriptor per canonical mode, emitted into .rodata by the backend; the table-driven routines of
   pa68desc.c replace the per-mode C helpers that the C backend (E2) generates (doc/cabi.md): the value
   representations are those of the C ABI text, bit for bit, so E2 and E3 code share one runtime. */
#ifndef PA68DESC_H
#define PA68DESC_H
#include <stdint.h>
#include <stddef.h>

enum pa_kind { PA_K_VOID = 0, PA_K_INT, PA_K_REAL, PA_K_BOOL, PA_K_CHAR, PA_K_BITS, PA_K_REF, PA_K_PROC, PA_K_FUT,
               PA_K_ROW, PA_K_STRUCT, PA_K_UNION };
enum pa_desc_flags { PA_F_FLAT = 1,     /* a plain store copies a value completely (no row inside) */
                     PA_F_SCOPE = 2,    /* the value may carry an environ age (a name, routine or future inside) */
                     PA_F_FLEX = 4,     /* a flexible row: assignation replaces the descriptor */
                     PA_F_BOUNDED = 8,  /* an assignation to a name of the mode compares a descriptor somewhere inside (RR 5.2.1.2.b,
                                           Case B): a row that is not flexible, or a structure or a flexible row that holds
                                           such a value.  A row of such elements has a ghost where it has none (pa68desc.c) */
                     PA_F_PLAIN = 16,   /* (X264) said by the emitter, which asks every mode once; without them the runtime looks
                                           for itself, part by part: no value of the mode holds a pointer the collector follows; */
                     PA_F_ZEROS = 32,   /* storage of zeros is a generator's: no row and no character in it; */
                     PA_F_UNBOUND = 64 };/* a generator of the mode has no bounds: no row in it */

typedef struct pa_desc pa_desc;
struct pa_desc {
  int32_t kind;                   /* enum pa_kind */
  int32_t size;                   /* bytes of a value in its C representation */
  int32_t align;                  /* its alignment */
  int32_t n;                      /* row: dimensions; struct: fields; union: constituents; else 0 */
  int32_t flags;                  /* enum pa_desc_flags */
  int32_t payload;                /* union: byte offset of the payload after the tag */
  const pa_desc *elem;            /* row: the element; REF: the referent (NULL for REF of a routine mode's parameter...) */
  const pa_desc *deflexed;        /* the descriptor of the deflexed mode (RR 4.7.1: a flexible row, a row or a structure
                                     with one inside; X128), else NULL: pa_deflex_d gives the descriptor itself then */
  const pa_desc *const *fields;   /* struct, union: n descriptors; REF of a row or structure (straightening of names,
                                     RR 10.3.2.3): the REF descriptors of the element (one) or of each field */
  const int32_t *offsets;         /* struct: n byte offsets */
  const char *name;               /* the mode as the diagnostics spell it (may be NULL) */
};

/* ---- the row descriptor of n dimensions in the C ABI: data, off, lw[n], up[n], st[n] ---- */
static inline char **pa_rd_data(void *r) { return (char **)r; }
static inline int64_t *pa_rd_off(void *r) { return (int64_t *)((char *)r + 8); }
static inline int64_t *pa_rd_lw(void *r, int n) { (void)n; return (int64_t *)((char *)r + 16); }
static inline int64_t *pa_rd_up(void *r, int n) { return (int64_t *)((char *)r + 16 + 8 * (size_t)n); }
static inline int64_t *pa_rd_st(void *r, int n) { return (int64_t *)((char *)r + 16 + 16 * (size_t)n); }
static inline size_t pa_rd_size(int n) { return 16 + 24 * (size_t)n; }

/* ---- the table-driven routines (pa68desc.c) ---- */
void pa_init_d(const pa_desc *d, void *p);                               /* the zero pattern of the mode at p (D16) */
void pa_copy_d(const pa_desc *d, const void *v, void *out);              /* a copy of the value v into out: fresh element storage, recursively */
void pa_variant_d(const pa_desc *d, const void *v, void *out);           /* a variant (RR 4.4.2.c) of the value v, which a name refers to: its descriptors and ghosts */
void *pa_await_value(pa_fut *f, int64_t node);                         /* AWAIT: the place of the value; a null future fails (X227) */
int64_t pa_scope_d(const pa_desc *d, const void *v);                     /* the newest environ age among the names, routines and futures inside */
void pa_assign_d(const pa_desc *d, void *name, const void *v, int64_t node);   /* RR 5.2.1.2.b into the storage a name refers to */
int64_t pa_elements_d(const pa_desc *d, const void *row);                /* the number of elements of a row value */
const pa_desc *pa_deflex_d(const pa_desc *d);
/* straightening (RR 10.3.2.3): the number of leaves of the value (or of the name) for the transput union u,
   and filling out[] with united values of u (names: out holds pa_ref unions) */
int64_t pa_straighten_count_d(const pa_desc *d, const pa_desc *u, const void *v, int names, int64_t node);
void pa_straighten_fill_d(const pa_desc *d, const pa_desc *u, const void *v, int names, void *out, int64_t *k);
#endif
