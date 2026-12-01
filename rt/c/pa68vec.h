/* pa68vec.h - the layer of devices (plan/x172_design.md; spec/vec.md): what its C texts share.  Not part of pa68rt.h,
   which the C backend writes into every program: a program's C text declares the record of a site itself, and only
   where it has vector generators (X172b). */
#ifndef PA68VEC_H
#define PA68VEC_H
#include <stdint.h>
#include <stddef.h>
/* the record of a vector generator in its unit's table of sites (format 1; plan/x172_design.md 5.1).  A table is
   pa_vecsites_U of its object: record 0 is the header (site 0, the number of sites in `node`), record k the site k.  A
   field that is not known is PA_VEC_UNKNOWN (a bound PA_VEC_UNKNOWN_BOUND); consumers, host_writes, escapes and consumer
   are V11's (VECSITES) and unknown until then.  Both emitters write it: natively in the read-only data, through C as
   a static const array (src/backend/amdsysv.a68, cgen.a68; the layout is asserted in pa68vec.c) */
#define PA_VECSITE_FORMAT 1
#define PA_VEC_UNKNOWN (-1)
#define PA_VEC_UNKNOWN_BOUND INT64_MIN
typedef struct pa_vecsite {
  int32_t format, site;     /* PA_VECSITE_FORMAT; k */
  int64_t node;             /* the generator's position (pa_x_pos); the header: the number of sites */
  const void *desc;         /* the generated mode's descriptor natively; NULL through C, which writes none */
  int64_t elem_bytes;       /* the bytes of an element of the outermost row, or of the referent, where they may be placed; 0: none */
  int32_t dims, loop_depth; /* the dimensions of the outermost row (0: no row); the backward branches around it in its routine */
  int64_t bounds[8];        /* lower and upper bound of dimensions 1 to 4 where constant */
  int32_t consumers, host_writes, escapes, spare;
  const void *consumer;
} pa_vecsite;
extern uint8_t pa_vec_on;   /* a device is attached and ready (X172c); 0: VEC is HEAP.  Defined in pa68par.c, which every
                               program links on both paths (the layer's object comes in only with a table of sites) */
extern const char pa_vec_layer[];   /* what the header of a table of sites names: it brings this object into the link */
void *pa_x_vec_d(const void *desc, size_t count, size_t elem_size, const pa_vecsite *site);   /* the native backend's */
void *pa_x_vec_c(size_t n, const pa_vecsite *site);                                         /* the C backend's, behind pa_vec_on */
#endif
