/* pa68veclist.h - the rule of a LIST of devices (spec/vec.md 6.1.2 to 6.1.6), once in C (V11): the layer and pa68devices have it through
   rt/c/pa68vecrec.c, and what a program tells at its end of the word `verify` through rt/c/pa68par.c, which a program without the layer has too.
   The drivers' rule is src/driver/driver.a68's; tests/tools/devices-check.py asks one table of lists of all of them.

   LIST is none, or items separated by commas: sim:FILE, cuda, opencl, each with selectors behind colons, and the word verify, which has none.  A
   selector: digits an ordinal; gpu, cpu, accelerator a kind; copies the memory; eight hex digits or more (dashes not counted) a prefix of the
   UUID; anything else a name, but for hmm, which is reserved: an item that has it is none (6.1.6).  A sim's FILE ends at the first colon behind
   `sim:` (a file name with a colon cannot be given).

   What the layer can hold is the rule too: a list of at most PA_VEC_LIST_BYTES bytes and PA_VEC_ITEMS items; lengths in bytes.  A value beyond
   them is refused, never cut.  The bytes need no test of their own: items of at most 511 bytes and the commas between them stay below. */
#ifndef PA68VECLIST_H
#define PA68VECLIST_H
#include <string.h>
#define PA_VEC_ITEMS 8
#define PA_VEC_SELS 6
#define PA_VEC_LIST_BYTES 4095
typedef struct { char word[16]; char file[256]; int nsels; char sel[PA_VEC_SELS][64]; char amount[32]; } pa_vec_item;
_Static_assert(PA_VEC_ITEMS * 511 + PA_VEC_ITEMS - 1 <= PA_VEC_LIST_BYTES, "the items of a list cannot pass its limit");
/* in_list: an item of LIST; else the library word and the selectors before an amount's `=`, where a sim has no FILE and verify names nothing */
static inline int pa_veclist_item(const char *text, size_t len, pa_vec_item *it, int in_list) {
  char w[512]; if (len == 0 || len >= sizeof w) return 0;
  memcpy(w, text, len); w[len] = 0;
  memset(it, 0, sizeof *it);
  char *p = w, *c = strchr(p, ':');
  if (c) *c = 0;
  if (strlen(p) >= sizeof it->word) return 0;
  strcpy(it->word, p);
  if (!strcmp(p, "verify")) return in_list && !c;
  if (strcmp(p, "sim") && strcmp(p, "cuda") && strcmp(p, "opencl")) return 0;
  p = c ? c + 1 : NULL;
  if (!strcmp(it->word, "sim") && in_list) {
    if (!p || !*p) return 0;
    c = strchr(p, ':'); if (c) *c = 0;
    if (strlen(p) >= sizeof it->file) return 0;
    strcpy(it->file, p); p = c ? c + 1 : NULL;
  }
  while (p) {
    c = strchr(p, ':'); if (c) *c = 0;
    if (!*p || strlen(p) >= sizeof it->sel[0] || it->nsels == PA_VEC_SELS || !strcmp(p, "hmm")) return 0;
    strcpy(it->sel[it->nsels++], p); p = c ? c + 1 : NULL;
  }
  return 1;
}
/* the items of a list, or -1 */
static inline int pa_veclist_parse(const char *list, pa_vec_item *items, int max) {
  int n = 0; const char *p = list;
  if (!list || !*list || strcmp(list, "none") == 0) return 0;
  for (;;) {
    const char *e = strchr(p, ','); size_t len = e ? (size_t)(e - p) : strlen(p);
    pa_vec_item it;
    if (!pa_veclist_item(p, len, &it, 1)) return -1;
    if (n == max || n == PA_VEC_ITEMS) return -1;
    items[n++] = it;
    if (!e) break;
    p = e + 1;
  }
  return n;
}
/* what is counted for the last line of the word (rt/c/pa68vec_told.h) */
enum { PA_VEC_TOLD_COMPARED, PA_VEC_TOLD_DIFFERENT, PA_VEC_TOLD_NOT, PA_VEC_TOLD_N };
#endif
