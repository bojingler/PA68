/* pa68vec.c - the layer of devices (plan/x172_design.md; spec/vec.md).  X172b: the allocation of a vector generator.
   Until a device is attached (X172c), VEC is HEAP: every block a vector generator makes is the heap's, and the record
   of its site is handed in for the layer to read.  The site's facts are read by nothing yet. */
#include "pa68rt.h"
#include "pa68vec.h"
_Static_assert(sizeof(pa_vecsite) == 128, "the record of a site is the 128 bytes the emitters write");
_Static_assert(offsetof(pa_vecsite, bounds) == 40 && offsetof(pa_vecsite, consumer) == 120, "the record's fields stand where the emitters write them");
/* the layer's name: the header of every table of sites points at it (its desc), so that a program with vector generators
   links this object and a program without links none of it */
const char pa_vec_layer[] = "the layer of devices";
/* a block of a vector generator, natively: count values of the descriptor's mode, which may be placed */
void *pa_x_vec_d(const void *desc, size_t count, size_t elem_size, const pa_vecsite *site) {
  (void)site;
  if (!pa_vec_on) return pa_heap_d(desc, count, elem_size);   /* nothing attached: VEC is HEAP */
  return pa_heap_d(desc, count, elem_size);                   /* (X172c places the block) */
}
/* the same through C (the C path's blocks have no descriptor: words, as pa_heap) */
void *pa_x_vec_c(size_t n, const pa_vecsite *site) {
  (void)site;
  return pa_heap(n);
}
