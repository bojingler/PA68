/* pa68vec_hand.c (V8g; doc/vec/bodies.md, "A loop that is handed a routine"): the body of a loop whose text calls routines that
   only the launch knows, or that reads values of frames further out.

   The compiler writes for such a loop an entry of format 3 (pa_vecbody3) whose texts have marks, and for every pure routine that
   a program uses as a value an entry of its own (pa_vecroutine): its text as a block, and what it reads around itself.  An object
   registers its routines when it is loaded (pa_x_vec_routines).  Before a loop runs, pa_x_vec_hand looks at the routine values
   in the loop's argument record, finds their entries by the address of their code, and puts body and blocks together:
   one pa_vecbody like any other (its format says that only its texts can run), whose record is the loop's with a part for each text behind it.  The backends keep a
   built program, and the model its times, under the address of that entry; so nothing else in the layer knows of this.

   What is remembered is the body and the routines' entries, never what a closure captured: that is read at every launch, by
   the loop's creator, before anything is planned, into the longer record.  No frame is read afterwards.  Entries lie in
   their objects' read-only data, which are never unloaded (a session's neither: pa_x_jit_load_chars); what is made here is never freed */
#include <pthread.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pa68rt.h"
#include "pa68vec.h"

#define HANDED_CALLS 8          /* the calls of a body, and of the routines it calls, in all */
#define HANDED_DEPTH 4          /* a routine that calls another that calls another ... */
#ifndef HANDED_LISTS   /* (tests/native/hand_lists_test.c has smaller ones) */
#define HANDED_LISTS 64         /* the lists of two and more routines that one loop has a text for */
#define HANDED_ALL 256          /* and of all loops */
#endif
#define HANDED_NOTES 16         /* the loops and routines the report names */

/* ---- the routines, by the address of their code ---- */
typedef struct { size_t cap; _Atomic(const pa_vecroutine *) at[]; } rtable;   /* open addressing, a power of two, at most half full */
static _Atomic(rtable *) rtab = NULL;
static size_t nroutines = 0;
static pthread_mutex_t hand_mu = PTHREAD_MUTEX_INITIALIZER;
static size_t home(const void *p) { uint64_t x = (uint64_t)(uintptr_t)p; x ^= x >> 33; x *= 0xff51afd7ed558ccdull; x ^= x >> 33; return (size_t)x; }
static void put_routine(rtable *t, const pa_vecroutine *r) {
  size_t k = home(r->fn) & (t->cap - 1);
  for (const pa_vecroutine *o; (o = atomic_load(&t->at[k])) && o->fn != r->fn; ) k = (k + 1) & (t->cap - 1);
  atomic_store(&t->at[k], r);   /* (an address comes again only where a library was unloaded: the newest has the place) */
}
void pa_x_vec_routines(const pa_vecroutine *r, int64_t n) {
  pthread_mutex_lock(&hand_mu);
  rtable *t = atomic_load(&rtab); size_t cap = t ? t->cap : 64;
  while (cap < 2 * (nroutines + (size_t)n + 1)) cap *= 2;
  if (!t || cap != t->cap) {   /* (a table that readers may hold is left as it is) */
    rtable *b = calloc(1, sizeof *b + cap * sizeof b->at[0]);
    if (!b) { pthread_mutex_unlock(&hand_mu); return; }   /* (the loops are the host's) */
    b->cap = cap;
    for (size_t k = 0; t && k < t->cap; k++) { const pa_vecroutine *o = atomic_load(&t->at[k]); if (o) put_routine(b, o); }
    t = b;
  }
  for (int64_t k = 0; k < n; k++) if (r[k].format == PA_VECROUTINE_FORMAT) { put_routine(t, &r[k]); nroutines++; }
  atomic_store(&rtab, t);
  pthread_mutex_unlock(&hand_mu);
}
static const pa_vecroutine *routine_at(const void *fn) {
  rtable *t = atomic_load(&rtab);
  if (!t || !fn) return NULL;
  for (size_t k = home(fn) & (t->cap - 1);; k = (k + 1) & (t->cap - 1)) {
    const pa_vecroutine *o = atomic_load(&t->at[k]);
    if (!o || o->fn == fn) return o;
  }
}

#ifndef HOMES
#define HOMES 1024   /* (tests/native/hand_texts.c has one, so that every list meets every other) */
#endif
/* ---- why a loop is the host's, for the report ---- (what is made here and below is linked in under hand_mu, never changed but for
   its counts and never freed: it is looked for without the lock) */
typedef struct note { struct note *next; const pa_vecbody *body; const pa_vecroutine *r; const char *why; _Atomic long times; } note;
static _Atomic(note *) notes[HOMES];
static note *told[HANDED_NOTES];   /* the first ones, by number: nnotes says how many there are in all */
static _Atomic int nnotes = 0;
static _Atomic long made_texts = 0;
static note *noted(size_t h, const pa_vecbody *body, const pa_vecroutine *r, const char *why) {
  note *x = atomic_load(&notes[h]); while (x && !(x->body == body && x->r == r && x->why == why)) x = x->next;
  return x;
}
static const pa_vecbody *refused(int counted, const pa_vecbody *body, const pa_vecroutine *r, const char *why) {
  if (!counted) return NULL;
  size_t h = (home(body) * 31 + home(r) * 7 + home(why)) % HOMES; note *x = noted(h, body, r, why);
  if (!x) {
    pthread_mutex_lock(&hand_mu);
    if (!(x = noted(h, body, r, why)) && (x = calloc(1, sizeof *x))) {
      x->next = atomic_load(&notes[h]); x->body = body; x->r = r; x->why = why; atomic_store(&notes[h], x);
      int n = atomic_load(&nnotes); if (n < HANDED_NOTES) told[n] = x;
      atomic_store(&nnotes, n + 1);
    }
    pthread_mutex_unlock(&hand_mu);
  }
  if (x) atomic_fetch_add(&x->times, 1);
  return NULL;
}

/* ---- a text put together ---- */
typedef struct { char *s; size_t n, cap; int bad; } buffer;
static void add(buffer *b, const char *s, size_t n) {
  if (b->bad) return;
  if (b->n + n + 1 > b->cap) {
    size_t cap = b->cap ? 2 * b->cap : 8192; while (cap < b->n + n + 1) cap *= 2;
    char *t = realloc(b->s, cap); if (!t) { b->bad = 1; return; }
    b->s = t; b->cap = cap;
  }
  memcpy(b->s + b->n, s, n); b->n += n; b->s[b->n] = 0;
}
static void number(buffer *b, long v) { char t[24]; int n = snprintf(t, sizeof t, "%ld", v); add(b, t, (size_t)n); }
typedef struct { const char *heads, *registers, *once, *block, *end; } sections;   /* of a routine's text: its functions, up to the line `D`; its registers, up to `P`; its loads, up to `K`; the block (OpenCL C has neither registers nor loads) */
static int split(const char *t, sections *s) {
  s->heads = t; s->end = t + strlen(t); s->registers = strstr(t, "`D`\n"); s->once = strstr(t, "`P`\n"); s->block = strstr(t, "`K`\n");
  if (!s->block) return 0;
  if (!s->once) s->once = s->block;
  if (!s->registers) s->registers = s->once;
  return s->registers <= s->once && s->once <= s->block;
}
/* the calls of a launch, numbered as they are met: the body's first, what it calls before its second.  Number 0 is the body.  f: the
   routine of a call, at: its part of the record, child: the numbers of its own calls */
typedef struct { int n; const pa_vecroutine *f[HANDED_CALLS + 1]; long at[HANDED_CALLS + 1]; unsigned char child[HANDED_CALLS + 1][HANDED_CALLS + 1]; sections s[HANDED_CALLS + 1]; } list;
/* the functions the blocks apply, each group once: a group begins with a line `G key` */
static void heads(buffer *b, const list *l) {
  for (int k = 1; k <= l->n; k++)
    for (const char *g = l->s[k].heads; g < l->s[k].registers; ) {
      const char *line = memchr(g, '\n', (size_t)(l->s[k].registers - g)); if (!line) break;
      const char *next = strstr(line, "\n`"); next = next && next < l->s[k].registers ? next + 1 : l->s[k].registers;
      int there = 0;
      for (int j = 1; j < k && !there; j++) {
        const char *q = l->s[j].heads; size_t n = (size_t)(line - g + 1);
        while (!there && q && q < l->s[j].registers) { there = strncmp(q, g, n) == 0; q = strstr(q, "\n`"); if (q) q++; }
      }
      if (!there) add(b, line + 1, (size_t)(next - line - 1));
      g = next;
    }
}
static void expand(buffer *b, const char *t, const char *end, int call, const list *l) {   /* the text of the call of that number */
  while (t < end) {
    const char *m = memchr(t, '`', (size_t)(end - t));
    if (!m) { add(b, t, (size_t)(end - t)); return; }
    add(b, t, (size_t)(m - t));
    const char *z = memchr(m + 1, '`', (size_t)(end - m - 1));
    if (!z) { b->bad = 1; return; }
    int whole = z + 1 < end && z[1] == '\n';   /* (a mark that is a line of its own goes with its line) */
    switch (m[1]) {
      case 'E': number(b, l->at[call] + (m[2] == '+' ? atol(m + 3) : 0)); whole = 0; break;
      case 'N': number(b, call); whole = 0; break;
      case 'H': heads(b, l); break;
      case 'C': { int j = atoi(m + 2); if (j < 1 || j > HANDED_CALLS || !l->child[call][j]) b->bad = 1; else number(b, l->child[call][j]); whole = 0; break; }
      case 'D': for (int k = 1; k <= l->n; k++) if (l->s[k].registers < l->s[k].once) expand(b, l->s[k].registers + 4, l->s[k].once, k, l); break;
      case 'P': for (int k = 1; k <= l->n; k++) if (l->s[k].once < l->s[k].block) expand(b, l->s[k].once + 4, l->s[k].block, k, l); break;
      case 'B': { int j = atoi(m + 2), k = j < 1 || j > HANDED_CALLS ? 0 : l->child[call][j]; if (!k) b->bad = 1; else expand(b, l->s[k].block + 4, l->s[k].end, k, l); break; }
      default: b->bad = 1;
    }
    if (b->bad) return;
    t = z + 1 + whole;
  }
}
static int text_of(buffer *b, const char *body, list *l, int ptx) {
  if (!body) return 0;
  for (int k = 1; k <= l->n; k++) { const char *t = ptx ? l->f[k]->ptx : l->f[k]->openclc; if (!t || !split(t, &l->s[k])) return 0; }
  expand(b, body, body + strlen(body), 0, l);
  if (b->bad) { free(b->s); b->s = NULL; b->n = 0; return 0; }
  return 1;
}

/* ---- the entries put together ---- */
typedef struct handed { struct handed *next; const pa_vecbody3 *body; list l; pa_vecbody e; pa_vecprofile profile; pa_vecfield field[]; } handed;
const void *pa_vec_hand_body(const pa_vecbody *e) { return e->format == PA_VECBODY_TOGETHER ? (const void *)((const handed *)(const void *)((const char *)e - offsetof(handed, e)))->body : (const void *)e; }
static _Atomic(handed *) lists[HOMES];
/* how many lists of two and more routines a loop has, and all of them (HANDED_LISTS, HANDED_ALL) */
typedef struct tally { struct tally *next; const pa_vecbody3 *body; _Atomic int lists; } tally;
static _Atomic(tally *) tallies[HOMES]; static _Atomic int made_lists = 0;
static tally *tally_of(const pa_vecbody3 *b) { tally *t = atomic_load(&tallies[home(b) % HOMES]); while (t && t->body != b) t = t->next; return t; }
static int bound_met(const pa_vecbody3 *b) { const tally *t = tally_of(b); return (t && atomic_load(&t->lists) >= HANDED_LISTS) || atomic_load(&made_lists) >= HANDED_ALL; }
static tally *tally_for(const pa_vecbody3 *b) {   /* (under hand_mu) */
  tally *t = tally_of(b); size_t h = home(b) % HOMES;
  if (!t && (t = calloc(1, sizeof *t))) { t->body = b; t->next = atomic_load(&tallies[h]); atomic_store(&tallies[h], t); }
  return t;
}
static size_t list_home(const pa_vecbody3 *b, const list *l) { size_t h = home(b); for (int k = 1; k <= l->n; k++) h = h * 31 + home(l->f[k]); return (h ^ h >> 17) % HOMES; }
static handed *find(const pa_vecbody3 *b, const list *l, size_t h) {
  for (handed *x = atomic_load(&lists[h]); x; x = x->next) if (x->body == b && x->l.n == l->n && memcmp(x->l.f + 1, l->f + 1, (size_t)l->n * sizeof l->f[0]) == 0) return x;
  return NULL;
}
static long round16(long n) { return (n + 15) / 16 * 16; }
static void reads(pa_vecfield *f, const pa_vecread *r, int n, long part) { for (int k = 0; k < n; k++) f[k] = (pa_vecfield){ (int32_t)(part + r[k].offset), r[k].kind, r[k].width, r[k].dims }; }
static void mix(pa_vecprofile *p, const pa_vecprofile *q) {
  p->read_bytes += q->read_bytes; p->written_bytes += q->written_bytes; p->binary64 += q->binary64; p->binary32 += q->binary32; p->integer += q->integer;
  p->conversions += q->conversions; p->branches += q->branches; p->flags = ((p->flags >> 1) + (q->flags >> 1)) << 1 | ((p->flags | q->flags) & 1);
}
static handed *make(const pa_vecbody3 *b, list *l, size_t h) {   /* (under hand_mu) */
  int nf = b->b.nfields + b->nouter; for (int k = 1; k <= l->n; k++) nf += (int)l->f[k]->nreads;
  handed *x = calloc(1, sizeof *x + (size_t)nf * sizeof x->field[0]); if (!x) return NULL;
  buffer cl = { 0 }, px = { 0 };
  int c = text_of(&cl, b->b.openclc, l, 0), p = text_of(&px, b->b.ptx, l, 1);
  if (!c && !p) { free(x); return NULL; }
  x->body = b; x->l = *l; x->e = b->b; x->profile = *b->b.profile;
  x->e.format = PA_VECBODY_TOGETHER; x->e.nfields = nf; x->e.field = x->field; x->e.profile = &x->profile;
  x->e.openclc = cl.s; x->e.openclc_bytes = (int64_t)cl.n; x->e.ptx = px.s; x->e.ptx_bytes = (int64_t)px.n;
  memcpy(x->field, b->b.field, (size_t)b->b.nfields * sizeof x->field[0]);
  int at = b->b.nfields; reads(x->field + at, b->outer, b->nouter, l->at[0]); at += b->nouter;
  long end = round16(l->at[0] + b->outer_bytes);
  for (int k = 1; k <= l->n; k++) {
    reads(x->field + at, l->f[k]->read, (int)l->f[k]->nreads, l->at[k]); at += (int)l->f[k]->nreads; end = round16(l->at[k] + l->f[k]->outer_bytes);
    x->e.needs |= l->f[k]->needs; mix(&x->profile, l->f[k]->profile);
  }
  x->e.record_bytes = (int32_t)end;
  x->next = atomic_load(&lists[h]); atomic_store(&lists[h], x); atomic_fetch_add(&made_texts, 1);
  return x;
}

/* the values a text reads of frames further out, into its part of the record: a static frame's by its address, others through the
   static links from env (the frame one link up) */
static int take(char *part, const pa_vecread *r, int n, const pa_frame *env) {
  for (int k = 0; k < n; k++) {
    const char *from = r[k].base;
    if (!from) { const pa_frame *f = env; for (int u = 1; f && u < r[k].up; u++) f = f->link; if (!f) return 0; from = (const char *)f; }
    memcpy(part + r[k].offset, from + r[k].at, r[k].dims > 0 ? 16 + 24 * (size_t)r[k].dims : (size_t)r[k].width);
  }
  return 1;
}

/* what a launch's calls are, met from the body on: each routine by its value, which lies in the loop's record or in the part of the record
   that the calling text has just been given; what the routine reads is taken into the next part */
typedef struct { list l; char *room; long bytes, end; int fields; const char *why; const pa_vecroutine *where; } gathering;
static const char too_large[] = "what the loop and its routines capture is too large";
static int part_of(gathering *g, int k, const pa_vecread *r, int64_t n, int64_t bytes, const pa_frame *env) {
  long next = round16(g->end + bytes);
  if (next > g->bytes) { g->why = too_large; return 0; }
  memset(g->room + g->end, 0, (size_t)(next - g->end)); g->l.at[k] = g->end; g->end = next;
  if (take(g->room + g->l.at[k], r, (int)n, env)) return 1;
  g->why = "a frame around it is not there"; return 0;
}
static int gather(gathering *g, int from, const int32_t *c, int64_t many, int depth) {
  static const pa_vecroutine *const none = NULL;
  for (int j = 1; j <= many; j++, c += 2 + 2 * (c[1] + 1)) {   /* a call: where the routine's value lies, how many operands, their kinds and widths and the value's */
    const pa_proc *p = (const pa_proc *)(const void *)(g->room + (c[0] >= 0 ? c[0] : g->l.at[from] - 1 - c[0]));
    const pa_vecroutine *f = routine_at((const void *)p->fn);
    g->where = f ? f : none;
    if (!f) { g->where = from ? g->l.f[from] : none; g->why = !p->fn ? "a routine that has no value yet is called" : "a routine that was compiled without --vec, or that is not pure, is called"; return 0; }
    if (f->reason) { g->why = f->why; return 0; }
    if (f->nparams != c[1] || memcmp(f->sig, c + 2, 8 * ((size_t)c[1] + 1)) != 0) { g->why = "it takes or yields other values than the call"; return 0; }
    for (int q = from; q; q = g->l.child[q][0]) if (g->l.f[q] == f) { g->why = "it calls itself"; return 0; }
    if (depth >= HANDED_DEPTH) { g->why = "it is called by routines that call each other, more than 4 deep"; return 0; }
    if (g->l.n >= HANDED_CALLS || j > HANDED_CALLS) { g->where = none; g->why = "it and the routines it was handed make more than 8 calls"; return 0; }
    int k = ++g->l.n; const pa_frame *env = p->env;
    g->l.f[k] = f; g->l.child[from][j] = (unsigned char)k; g->l.child[k][0] = (unsigned char)from;   /* (the place 0: the caller) */
    g->fields += (int)f->nreads;
    if (!part_of(g, k, f->read, f->nreads, f->outer_bytes, env) || !gather(g, k, f->call, f->ncalls, depth + 1)) return 0;
  }
  return 1;
}

/* the entry a loop is offered with: dev itself where its text is whole; else the one put together for the routines in its record,
   with *a a copy of the loop's arguments whose record is the longer one, in room; NULL: the loop is the host's.  It is asked twice for a
   loop, before its result's row is made and when it runs (counted: this time, for the report) */
const pa_vecbody *pa_vec_hand(void *arguments, const pa_vecbody *dev, char *room, size_t bytes, int counted) {
  pa_dpar_for_args *a = arguments;
  if (!dev || dev->format != PA_VECBODY_PARTS) return dev;
  const pa_vecbody3 *b = (const pa_vecbody3 *)dev; gathering g; memset(&g.l, 0, sizeof g.l);
  g.room = room; g.bytes = (long)bytes; g.why = NULL; g.where = NULL; g.fields = b->b.nfields + b->nouter; g.end = round16(b->b.record_bytes);
  if (g.end > g.bytes) return refused(counted, dev, NULL, too_large);
  memcpy(room, a->args, (size_t)b->b.record_bytes); memset(room + b->b.record_bytes, 0, (size_t)g.end - (size_t)b->b.record_bytes);
  if (!part_of(&g, 0, b->outer, b->nouter, b->outer_bytes, (const pa_frame *)a->env) || !gather(&g, 0, b->call, b->ncalls, 0)) return refused(counted, dev, g.where, g.why);
  if (g.fields > PA_VECBODY_FIELDS) return refused(counted, dev, NULL, "the loop and its routines capture more than 64 values");
  list l = g.l;
  size_t h = list_home(b, &l); handed *x = find(b, &l, h);
  if (!x) {   /* (with one routine there are no more lists than routines: no bound; a loop that has met its
                bound knows it without the lock) */
    int full = l.n >= 2 && bound_met(b);
    if (full) x = find(b, &l, h);   /* (a list is linked in before it is counted: one that was made meanwhile is there now) */
    else {
      pthread_mutex_lock(&hand_mu);
      if (!(x = find(b, &l, h)) && !(full = l.n >= 2 && bound_met(b))) {
        tally *t = l.n >= 2 ? tally_for(b) : NULL;
        if ((t || l.n < 2) && (x = make(b, &l, h)) && t) { atomic_fetch_add(&t->lists, 1); atomic_fetch_add(&made_lists, 1); }
      }
      pthread_mutex_unlock(&hand_mu);
    }
    if (!x) return refused(counted, dev, NULL, full ? "it has been handed more lists of routines than it may have texts for" : "no text could be put together");
  }
  a->args = room;
  return &x->e;
}

const pa_vecbody *pa_x_vec_hand(void *a, const pa_vecbody *dev, char *room, size_t bytes) { return pa_vec_hand(a, dev, room, bytes, 1); }

/* the report: what was put together, and the loops that stayed for what they were handed, by the places in the program's text */
void pa_vec_hand_report(void (*say)(const char *line)) {
  char b[600], at[200];
  int n = atomic_load(&nnotes); long kept = 0;
  for (int h = 0; h < HOMES; h++) for (note *x = atomic_load(&notes[h]); x; x = x->next) kept += atomic_load(&x->times);
  if (atomic_load(&made_texts) == 0 && kept == 0) return;
  snprintf(b, sizeof b, "pa68 vec: loops with routines: texts put together %ld; loops the host kept for what they were handed %ld", atomic_load(&made_texts), kept); say(b);
  for (int k = 0; k < n && k < HANDED_NOTES; k++) {
    const char *w = pa_pos_hook ? pa_pos_hook(told[k]->body->node) : NULL; snprintf(at, sizeof at, "%s", w ? w : "?");
    if (told[k]->r) { w = pa_pos_hook ? pa_pos_hook(told[k]->r->node) : NULL;
                      snprintf(b, sizeof b, "pa68 vec:   the loop at %s calls the routine %s%sat %s: %s (%ld)", at, told[k]->r->name ? told[k]->r->name : "", told[k]->r->name && told[k]->r->name[0] ? " " : "", w ? w : "?", told[k]->why ? told[k]->why : "", atomic_load(&told[k]->times)); }
    else snprintf(b, sizeof b, "pa68 vec:   the loop at %s: %s (%ld)", at, told[k]->why, atomic_load(&told[k]->times));
    say(b);
  }
  if (n > HANDED_NOTES) { snprintf(b, sizeof b, "pa68 vec:   and %d reasons more", n - HANDED_NOTES); say(b); }
}
