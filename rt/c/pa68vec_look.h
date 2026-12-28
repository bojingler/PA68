/* pa68vec_look.h - the second look at an operation of the library (V11; the word `verify`: spec/vec.md 6.1.4, 6.1.5).  A part of rt/c/pa68vec.c.

   Behind a computation that a device has done, and before its result is the program's, the host does it again and compares, bit for bit.  It is the host's ordinary computation:
   the kernels that the library itself calls and that are the host's part of a divided operation, with the idle workers as there.  Nothing is kept of it but a block of
   LOOK_SLAB elements at a time, on the stack of whoever computes it.  The device's result is copied out where it lies (the backend's `look`); the operands are read where they lie,
   so that their pages come home by the host's faults, and what lay on a device before goes back there behind the comparison (pa_sched_lies, rows_again).  The times that the model learns from were taken before.

   Where the results differ, the device is set aside, the difference is told (rt/c/pa68vec_told.h), and the layer says that the work was not done: the library's own text does it, with
   its failure, its position and its least index.  An element for which the host has no value, and the device gave one, is a difference too.  What a device did not give never comes
   here: no device gives a NaN (spec 7), nor a value that a check refuses. */
enum { LOOK_SLAB = 2048 };
typedef struct {
  host_job h; int dev, copies; const char *given;   /* the device's result, the first element; copies: it is copied out of shared memory */
  pthread_mutex_t mu; int64_t at; uint64_t device, host; int fails;   /* (under mu) the first element that differs, -1 none */
  _Atomic int lost;
} look_job;
static int host_one(const host_job *j, int64_t i, uint64_t *out) {   /* one element by the language's rule; 0 where the host has no value: it fails there, or gives a NaN.  (A kernel may
                                                                        decline a block for one element, and need not say which) */
  if (j->kind == PA_VEC_INT || j->kind == PA_VEC_WIDEN) {
    int64_t x, y = j->si, v = 0; int bad = 0; memcpy(&x, j->a + i * 8, 8); if (j->b) memcpy(&y, j->b + i * 8, 8);
    if (j->kind == PA_VEC_WIDEN) { double w = (double)x; memcpy(out, &w, 8); return 1; }
    switch (j->op) {
      case 1: case 5: bad = __builtin_add_overflow(x, y, &v); break;
      case 2: case 6: bad = __builtin_sub_overflow(x, y, &v); break;
      case 7: bad = __builtin_sub_overflow(y, x, &v); break;
      case 3: case 8: bad = __builtin_mul_overflow(x, y, &v); break;
      case 11: bad = __builtin_sub_overflow((int64_t)0, x, &v); break;
      case 12: if (x < 0) bad = __builtin_sub_overflow((int64_t)0, x, &v); else v = x; break;
      default: return 0;
    }
    memcpy(out, &v, 8); return !(bad && (j->checks & 2));
  }
  double x, y = j->s, v = 0; memcpy(&x, j->a + i * 8, 8); if (j->b) memcpy(&y, j->b + i * 8, 8);
  if (j->kind == PA_VEC_ENTIER) {
    v = j->op == 1 ? floor(x) : round(x);
    if (!(v >= -0x1p63 && v < 0x1p63)) return 0;
    int64_t w = (int64_t)v; memcpy(out, &w, 8); return 1;
  }
  switch (j->op) {
    case 1: case 5: v = x + y; break;
    case 2: case 6: v = x - y; break;
    case 7: v = y - x; break;
    case 3: case 8: v = x * y; break;
    case 4: case 9: v = x / y; break;
    case 11: v = -x; break;
    case 12: v = fabs(x); break;
    default: return 0;
  }
  memcpy(out, &v, 8); return !(isnan(v) || ((j->checks & 4) && !isfinite(v)));
}
static int look_slab(void *ctx, int64_t k) {
  look_job *x = ctx; const host_job *j = &x->h;
  int64_t f = k * LOOK_SLAB; size_t m = (size_t)(f + LOOK_SLAB < j->to ? LOOK_SLAB : j->to - f);
  uint64_t host[LOOK_SLAB], there[LOOK_SLAB]; const char *given = x->given + f * 8;
  if (x->copies) {
    int r = backend_of[x->dev]->look(&devices[x->dev], there, given, m * 8);
    if (r == PA_VEC_LOST) { atomic_store(&x->lost, 1); return 0; }
    if (r == PA_VEC_OK) given = (const char *)there;
  }
  if (host_range(j, f, m, (char *)host) && memcmp(host, given, m * 8) == 0) return 1;
  for (size_t i = 0; i < m; i++) {
    uint64_t v, h = 0; memcpy(&v, given + i * 8, 8); int ok = host_one(j, f + (int64_t)i, &h);
    if (ok && h == v) continue;
    pthread_mutex_lock(&x->mu);
    if (x->at < 0 || f + (int64_t)i < x->at) { x->at = f + (int64_t)i; x->device = v; x->host = h; x->fails = !ok; }
    pthread_mutex_unlock(&x->mu); break;
  }
  return 1;
}
static int helped(int (*work)(void *, int64_t), void *ctx, int64_t slabs) {   /* the slabs done by this thread and the idle workers; 0 where one was refused */
  int refused = 0, c = pa_x_help_claim(), want = c > 0 ? c : 0; if (want > slabs - 1) want = (int)(slabs - 1);
  (void)pa_x_help_run(work, ctx, slabs, want, &refused, c >= 0); return !refused;
}
static int sum_again(const host_job *h, int64_t from, int64_t len, uint64_t *out) {   /* the host's sum of a node of PARALLEL's tree; 0 where it has no value */
  int64_t e = sum_grain(len), at[130], ln[130], hv[130], k = 0; int64_t nn = tree_nodes(from, len, e, at, ln, 0);
  host_job j = *h; j.hat = at; j.hln = ln; j.hv = hv;
  if (!helped(host_slab, &j, nn)) return 0;
  if (h->kind == PA_VEC_INT) { int64_t v = 0; int ok = combine_int(len, e, hv, &k, h->checks, &v); memcpy(out, &v, 8); return ok; }
  double v = 0; int ok = combine_real(len, e, (const double *)hv, &k, h->checks, &v); memcpy(out, &v, 8); return ok;
}
/* a place in the program's text (FILE:line:column) for a line: of a long one the end, where the name, the line and the column are */
static const char *place_text(char *b, size_t cap, const char *at) {
  size_t n = strlen(at); if (n < cap) return at;
  const char *p = at + n - (cap - 4); while ((*p & 0xC0) == 0x80) p++;   /* (no character is cut) */
  snprintf(b, cap, "...%s", p); return b;
}
/* the operation in a line: what it is, how long, and where the program made its operands (its own place is in the library's text) */
static void operation_text(char *b, size_t cap, const host_job *h, int64_t n) {
  static const char *const form[13] = { "?", "a + b", "a - b", "a * b", "a / b", "a + s", "a - s", "s - a", "a * s", "a / s", "?", "- a", "ABS a" };
  const char *what = h->skeleton == PA_VEC_TREE_SUM ? "the sum of a" : h->kind == PA_VEC_WIDEN ? "a widened" : h->kind == PA_VEC_ENTIER ? (h->op == 1 ? "ENTIER a" : "ROUND a") : form[h->op >= 0 && h->op <= 12 ? h->op : 0];
  size_t k = (size_t)snprintf(b, cap, "%s, [] %s of %lld elements", what, h->kind == PA_VEC_REAL || h->kind == PA_VEC_ENTIER ? "REAL" : "INT", (long long)n);
  for (int q = 0; q < 2 && k < cap; q++) {
    const char *p = q ? h->b : h->a; if (!p) continue;
    const pa_vecsite *s = plan_driver ? NULL : pa_sched_site_at(p); const char *at = s && pa_pos_hook ? pa_pos_hook(s->node) : NULL; char part[72]; if (at) at = place_text(part, sizeof part, at);
    k += (size_t)snprintf(b + k, cap - k, at ? ", %s made at %s" : ", %s a result%s", q ? "b" : "a", at ? at : "");
  }
}
static void tell_difference(int i, const char *what, const char *which, const char *device, const char *host) {   /* host NULL: it has no value there */
  char b[480];
  snprintf(b, sizeof b, "pa68 vec: verify: DIFFERENT: %s, on %s %d \"%s\": %s: the device %s, the host %s", what, devices[i].library, devices[i].ordinal,
           pa_vec_get_text(&devices[i].rec, "name", "?"), which, device, host ? host : "has no value there");
  pa_x_vec_told_line(b);
}
/* what the host's reading has brought home from a device goes back, and has arrived before the program goes on; the devices lost on the way, a bit each.  (Under plan=driver
   nobody believes anything: the driver takes what the next launch touches) */
static unsigned rows_again(pa_sched_lay *l) {
  unsigned lost = 0, moved = pa_sched_again(l, &lost);
  for (int i = 0; i < ndevices; i++) if (moved >> i & 1) {
    pa_x_wait_begin(); int r = backend_of[i]->wait(&devices[i], launch_limit, NULL); pa_x_wait_end();
    if (r == PA_VEC_LOST) lost |= 1u << i;
  }
  return lost;
}
/* whether device i has the result at p in its shared memory, from where `look` copies it: anywhere else the driver knows nothing of the address */
static int in_shared(int i, const char *p) { return shared_domain[i] && pa68_gc_domain_of(p) == shared_domain[i] && backend_of[i]->look != NULL; }
/* a difference that a loss explains is no difference: what a lost device held is something else from the loss on */
static int is_lost(int i) { return backend_of[i]->wait(&devices[i], 1e-9, NULL) == PA_VEC_LOST; }
#define WRONG_WHY "the host's result of a computation was another (verify)"
/* the elements [0, k) of a map of n, or the values `given` of the nodes [at, at + ln) of a sum: device i's.  OK; WRONG (told, the device set aside, the operands home for the
   library's text); PA_VEC_LOST */
static int second_look(int i, int kind, int op, int skeleton, int checks, const char *a, const char *b, double s, int64_t si, int64_t n, int64_t k, const char *given,
                       int64_t nodes, const int64_t *at, const int64_t *ln) {
  look_job x = { .h = { kind, op, skeleton, checks, a, skeleton == PA_VEC_MAP2 ? b : NULL, s, si, NULL, 0, LOOK_SLAB, k, NULL, NULL, NULL }, .dev = i, .given = given, .mu = PTHREAD_MUTEX_INITIALIZER, .at = -1 };
  char which[120]; int differs = 0;
  pa_sched_range w[2] = { { a, (size_t)n * 8, 0 }, { x.h.b, x.h.b ? (size_t)n * 8 : 0, 0 } }; pa_sched_lay *lay = plan_driver ? NULL : pa_sched_lies(w, 2);
  if (skeleton == PA_VEC_TREE_SUM) {
    for (int64_t j = 0; j < nodes && !differs; j++) {
      memcpy(&x.device, given + j * 8, 8); x.fails = !sum_again(&x.h, at[j], ln[j], &x.host);
      if (!x.fails && x.host == x.device) continue;
      differs = 1;
      if (ln[j] == n) snprintf(which, sizeof which, "its value"); else snprintf(which, sizeof which, "the part of elements %lld to %lld", (long long)at[j] + 1, (long long)(at[j] + ln[j]));
    }
  } else {
    x.copies = in_shared(i, given);
    (void)helped(look_slab, &x, (k + LOOK_SLAB - 1) / LOOK_SLAB);
    if (atomic_load(&x.lost)) { free(lay); return PA_VEC_LOST; }
    differs = x.at >= 0;
    if (differs) snprintf(which, sizeof which, "element %lld of %lld", (long long)x.at + 1, (long long)n);
  }
  if (differs && is_lost(i)) { free(lay); return PA_VEC_LOST; }
  pa_x_vec_told_count(PA_VEC_TOLD_COMPARED); pa_sched_note("verify offer -> %s", differs ? "different" : "same");
  if (differs) {
    free(lay);
    char what[260], d[24], v[24]; operation_text(what, sizeof what, &x.h, n);
    snprintf(d, sizeof d, "16r%016llx", (unsigned long long)x.device); snprintf(v, sizeof v, "16r%016llx", (unsigned long long)x.host);
    tell_difference(i, what, which, d, x.fails ? NULL : v); pa_x_vec_told_count(PA_VEC_TOLD_DIFFERENT);
    set_aside(i, WRONG_WHY);
    if (!plan_driver) { long c = 0; met_losses(home_for_host(w, 2, &c), -1); }
    return WRONG;
  }
  unsigned lost = rows_again(lay);
  met_losses(lost & ~(1u << i), -1);
  return lost >> i & 1 ? PA_VEC_LOST : PA_VEC_OK;
}
