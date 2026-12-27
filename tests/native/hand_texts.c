/* hand_texts.c (V8g): the texts that the layer puts together for a loop and the routines it is handed (rt/c/pa68vec_hand.c, the file itself
   included below), made without a program and without a device: tests/tools/devtext-check.py gives the parts and judges the texts.

   Standard input: a body `B record outer needs result_kind result_bytes captures outers calls`, its captures `offset kind width dims bytes`, its
   outer values the same, its calls `place operands (kind width)...`, `T bytes bytes` and the two texts (OpenCL C, PTX); routines
   `F number outer needs operands outers calls` with a signature `(kind width)...`, outer values, calls and texts; and launches
   `L n (routine number)...`: the routines of the calls as they are met, a routine's own calls before the next.
   For each launch a record, frames and routine values are made as a program has them, every value of bytes of its own; pa_vec_hand is
   asked; and it prints `made fields record needs bytes bytes`, the fields and the two texts, or `kept REASON`.  What the longer record holds is
   compared here with what was captured, value by value, and the entry of a launch asked for again must be the same one */
#define HOMES 1   /* (all lists in one chain: the comparison of two lists decides, not their places) */
#include "../../rt/c/pa68vec_hand.c"
const char *(*pa_pos_hook)(int64_t) = NULL;   /* (the one thing it takes from the rest of the runtime) */

typedef struct { int offset, kind, width, dims, bytes; } val;
typedef struct { int outer, needs, nparams, nouter, ncalls; val *out; int32_t *sig, *call; char *cl, *ptx; } part;
static char code[1024];   /* (the routines' addresses) */
static pa_vecroutine table[1024]; static part routine[1024]; static int have = 0;
static unsigned seed = 1;
static unsigned char any(void) { seed = seed * 1103515245u + 12345u; return (unsigned char)(seed >> 16); }
static void die(const char *w) { fprintf(stderr, "hand_texts: %s\n", w); exit(2); }
static int num(void) { int v; if (scanf("%d", &v) != 1) die("a number is wanted"); return v; }
static void *mem(size_t n) { void *p = calloc(1, n ? n : 1); if (!p) die("no storage"); return p; }
static val *vals(int n) { val *v = mem((size_t)n * sizeof *v); for (int k = 0; k < n; k++) { v[k].offset = num(); v[k].kind = num(); v[k].width = num(); v[k].dims = num(); v[k].bytes = num(); } return v; }
static int32_t *calls(int n) {
  int32_t *c = mem((size_t)n * 64 * sizeof *c); int q = 0;
  for (int k = 0; k < n; k++) { c[q++] = num(); int m = num(); c[q++] = m; for (int j = 0; j < 2 * (m + 1); j++) c[q++] = num(); }
  return c;
}
static void texts(char **cl, char **ptx) {
  char t[4]; if (scanf(" %1s", t) != 1 || t[0] != 'T') die("texts are wanted");
  size_t a = (size_t)num(), b = (size_t)num(); getchar();
  *cl = mem(a + 1); *ptx = mem(b + 1); if (fread(*cl, 1, a, stdin) != a || fread(*ptx, 1, b, stdin) != b) die("a text is cut");
}
/* where the values of frames further out lie for one text: its routine's frame one link up, the one behind it, and a frame that never moves */
typedef struct { char one[8192], two[8192], still[8192]; } frames;
static int where(const val *v, int k) { return v[k].kind ? k % 3 : k % 2; }   /* (a routine value lies in no static frame here: two values of one routine have values of their own) */
static char *place(frames *f, frames *still, const val *v, int k) { int w = where(v, k); return (w == 0 ? f->one : w == 1 ? f->two : still->still) + 64 + v[k].offset; }
static pa_vecread *reads_of(const val *v, int n, frames *still) {
  pa_vecread *r = mem((size_t)n * sizeof *r);
  for (int k = 0; k < n; k++) r[k] = (pa_vecread){ where(v, k) == 2 ? still->still : NULL, where(v, k) == 2 ? 0 : 1 + where(v, k), 64 + v[k].offset, v[k].offset, v[k].kind, v[k].width ? v[k].width : v[k].bytes, v[k].dims };
  return r;
}
static void fill(char *p, int n) { for (int k = 0; k < n; k++) p[k] = (char)any(); }
static frames *frames_of(const val *v, int n, frames *still) {
  frames *f = mem(sizeof *f); ((pa_frame *)f->one)->link = (pa_frame *)f->two;
  for (int k = 0; k < n; k++) if (where(v, k) < 2 && v[k].kind) fill(place(f, still, v, k), v[k].bytes);
  return f;
}
static frames *still_new(void) { frames *f = mem(sizeof *f); fill(f->still, sizeof f->still); return f; }   /* (filled once: a static frame has one of each) */
static frames *still_of[1025];
static char *value_place(char *record, frames *f, frames *still, const val *out, int nout, int c) {   /* where the routine value of a call lies */
  if (c >= 0) return record + c;
  for (int k = 0; k < nout; k++) if (out[k].offset == -1 - c) return place(f, still, out, k);
  die("a call of no captured value"); return NULL;
}
static int list_n, list_at, listed[64]; static frames *node_frames[64]; static int node_of[64], nnodes;
static void bind(char *record, frames *f, frames *still, const val *out, int nout, const int32_t *c, int ncalls) {
  for (int j = 0; j < ncalls; j++, c += 2 + 2 * (c[1] + 1)) {
    if (list_at >= list_n) die("a launch names too few routines");
    int id = listed[list_at++]; part *r = &routine[id]; frames *g = frames_of(r->out, r->nouter, still_of[id]);
    node_of[nnodes] = id; node_frames[nnodes++] = g;
    pa_proc p = { (pa_code)(void *)&code[id], (pa_frame *)g->one, 0 }; char *at = value_place(record, f, still, out, nout, c[0]);
    pa_proc was; memcpy(&was, at, sizeof was);
    int there = 0; for (int q = 0; q < nnodes - 1; q++) there |= was.fn == p.fn && was.env == (pa_frame *)node_frames[q]->one;
    if (there) { nnodes--; g = (frames *)was.env; node_of[nnodes] = id; node_frames[nnodes++] = g; } else memcpy(at, &p, sizeof p);   /* (one value called twice) */
    bind(NULL, g, still_of[id], r->out, r->nouter, r->call, r->ncalls);
  }
}
static void same(const char *room, int at, const char *from, int n, const char *what) { if (memcmp(room + at, from, (size_t)n)) printf("WRONG %s at %d of the record\n", what, at); }

int main(void) {
  char w[4]; pa_vecbody3 *b = mem(sizeof *b); val *cap = NULL, *out = NULL; int ncap = 0; frames *bstill = NULL; pa_vecprofile none = { 0 };
  while (scanf(" %1s", w) == 1) {
    if (w[0] == 'B') {
      b = mem(sizeof *b);   /* (the layer knows a body by its entry's address) */
      b->b.format = PA_VECBODY_PARTS; b->b.record_bytes = num(); b->outer_bytes = num(); b->b.needs = num(); b->b.result_kind = num(); b->b.result_bytes = num();
      ncap = num(); b->nouter = num(); b->ncalls = num(); b->b.nfields = ncap; b->b.profile = &none;
      cap = vals(ncap); out = vals(b->nouter); b->call = calls(b->ncalls); char *cl, *px; texts(&cl, &px); b->b.openclc = cl; b->b.ptx = px;
      pa_vecfield *f = mem((size_t)ncap * sizeof *f); for (int k = 0; k < ncap; k++) f[k] = (pa_vecfield){ cap[k].offset, cap[k].kind, cap[k].width, cap[k].dims };
      b->b.field = f; bstill = still_new(); b->outer = reads_of(out, b->nouter, bstill);
    } else if (w[0] == 'F') {
      int id = num(); if (id < 0 || id >= 1024 || routine[id].cl) die("a routine's number");
      part *r = &routine[id]; r->outer = num(); r->needs = num(); r->nparams = num(); r->nouter = num(); r->ncalls = num();
      r->sig = mem((size_t)(2 * r->nparams + 2) * sizeof *r->sig); for (int k = 0; k < 2 * r->nparams + 2; k++) r->sig[k] = num();
      r->out = vals(r->nouter); r->call = calls(r->ncalls); texts(&r->cl, &r->ptx); still_of[id] = still_new();
      table[id] = (pa_vecroutine){ .format = PA_VECROUTINE_FORMAT, .fn = (const void *)&code[id], .name = "", .openclc = r->cl, .ptx = r->ptx, .needs = r->needs, .nparams = r->nparams, .profile = &none, .sig = r->sig,
                                   .read = reads_of(r->out, r->nouter, still_of[id]), .nreads = r->nouter, .outer_bytes = r->outer, .ncalls = r->ncalls, .call = r->call };
      pa_x_vec_routines(&table[id], 1); have++;
    } else if (w[0] == 'L') {
      list_n = num(); if (list_n > 64) die("a launch of too many routines");
      for (int k = 0; k < list_n; k++) listed[k] = num();
      _Alignas(16) char record[8192] = { 0 }, room[8192], again[8192]; list_at = nnodes = 0;
      for (int k = 0; k < ncap; k++) if (cap[k].kind) fill(record + cap[k].offset, cap[k].bytes);
      frames *f = frames_of(out, b->nouter, bstill); bind(record, f, bstill, out, b->nouter, b->call, b->ncalls);
      if (list_at != list_n) die("a launch names too many routines");
      pa_dpar_for_args a = { .env = (pa_frame *)f->one, .args = record }, a2 = a;
      atomic_store(&notes[0], NULL); atomic_store(&nnotes, 0); memset(room, 0x5c, sizeof room);
      const pa_vecbody *e = pa_vec_hand(&a, &b->b, room, sizeof room, 1);
      if (!e) { printf("kept %s\n", atomic_load(&nnotes) ? told[0]->why : "?"); continue; }
      if (a.args != room || pa_vec_hand(&a2, &b->b, again, sizeof again, 1) != e || memcmp(room, again, (size_t)e->record_bytes)) printf("WRONG a launch asked again has another entry or record\n");
      printf("made %d %d %d %lld %lld\n", e->nfields, e->record_bytes, e->needs, (long long)e->openclc_bytes, (long long)e->ptx_bytes);
      int k = 0;
      for (; k < ncap; k++) same(room, e->field[k].offset, record + cap[k].offset, cap[k].bytes, "a capture");
      for (int q = 0; q < b->nouter; q++, k++) same(room, e->field[k].offset, place(f, bstill, out, q), out[q].bytes, "a value around the body");
      for (int c = 0; c < nnodes; c++) { part *r = &routine[node_of[c]];
        for (int q = 0; q < r->nouter; q++, k++) same(room, e->field[k].offset, place(node_frames[c], still_of[node_of[c]], r->out, q), r->out[q].bytes, "a value around a routine"); }
      if (k != e->nfields) printf("WRONG %d fields for %d values\n", e->nfields, k);
      for (k = 0; k < e->nfields; k++) printf("%d %d %d %d\n", e->field[k].offset, e->field[k].kind, e->field[k].width, e->field[k].dims);
      if (e->openclc) fwrite(e->openclc, 1, (size_t)e->openclc_bytes, stdout);
      if (e->ptx) fwrite(e->ptx, 1, (size_t)e->ptx_bytes, stdout);
    } else die("no such line");
  }
  return 0;
}
