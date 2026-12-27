/* pa68vec_pool.h - (V9a) the memory of its own that a device's driver has given a backend (rt/c/pa68vec_cuda.c,
   rt/c/pa68vec_opencl.c): the buffers of launches by copies, the marks, the flags and the scratch of the kernels.

   A driver's release of memory waits for every kernel of the context (measured on NVIDIA's, CUDA and OpenCL alike), so a
   backend releases only where nothing runs.  Between two tasks that keep a device busy that moment never comes, and every
   buffer of the run stayed allocated: 48 MB in use under a budget of 1 MB.  So a block that a launch is done with is used
   again, and what the driver has given in all, blocks in use, blocks kept for the next launch and blocks still waiting
   for their kernels, is never more than the budget leaves: every byte is asked for (`own` of the device's record: the layer
   counts it, the scheduler where it plans the device) before the driver is.

   A block is TAKEN by a launch; FREE when the layer or a wait has given it back, its last command seen to end; LATER where a
   launch failed behind a kernel it had queued: free once nothing runs.  A request takes the smallest free block that holds it
   and is not more than twice as long; else a new one, where the budget leaves room; else, where nothing runs, the free
   blocks go back to the driver first; else any free block that holds it; else it is refused, and the layer asks another
   device or the host.  Blocks that nobody has used for POOL_OLD requests go back when nothing runs.

   The pool's lock is taken inside the scheduler's (`own_trim`) and never holds while `own` or the driver's allocation is called;
   the backend's lock of its queue is taken inside it. */
#ifndef PA68VEC_POOL_H
#define PA68VEC_POOL_H
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#include "pa68vec.h"
enum { POOL_TAKEN, POOL_FREE, POOL_LATER, POOL_OLD = 64 };
typedef struct { void *h; size_t bytes; int state, fresh; unsigned used; } pa_pool_block;   /* fresh: a block of marks whose head is as a launch finds it */
typedef struct { pthread_mutex_t mu; pa_pool_block *b; int n, cap; unsigned turn; } pa_pool;
typedef struct {
  void *(*get)(void *dev, size_t bytes);              /* from the driver; NULL refused */
  int (*release)(void *dev, void **h, int n);         /* the n blocks back to the driver where nothing runs on the device: 1; else nothing: 0 */
} pa_pool_ops;
static void pool_init(pa_pool *p) { memset(p, 0, sizeof *p); pthread_mutex_init(&p->mu, NULL); }
/* the free blocks (old: only those nobody has used lately) back to the driver, where nothing runs; the bytes */
static int64_t pool_trim(pa_pool *p, const pa_pool_ops *ops, void *dev, int old) {
  int64_t back = 0; pthread_mutex_lock(&p->mu);
  int m = 0; void **h = p->n ? malloc((size_t)p->n * sizeof *h) : NULL;
  for (int i = 0; h && i < p->n; i++) if (p->b[i].state != POOL_TAKEN && (!old || p->turn - p->b[i].used > POOL_OLD)) h[m++] = p->b[i].h;
  if (m > 0 && ops->release(dev, h, m)) {   /* (nothing ran at its look: the blocks that waited for a kernel are free too) */
    int k = 0;
    for (int i = 0; i < p->n; i++) {
      if (p->b[i].state != POOL_TAKEN && (!old || p->turn - p->b[i].used > POOL_OLD)) { back += (int64_t)p->b[i].bytes; continue; }
      if (p->b[i].state == POOL_LATER) p->b[i].state = POOL_FREE;
      p->b[k++] = p->b[i];
    }
    p->n = k;
  }
  pthread_mutex_unlock(&p->mu); free(h);
  return back;
}
/* a block of at least `bytes`; marks: one of marks, *fresh whether its head stands as given */
static void *pool_take(pa_pool *p, const pa_pool_ops *ops, pa_vec_device *d, void *dev, size_t bytes, int *fresh) {
  if (bytes < 8) bytes = 8;
  bytes = (bytes + 255) & ~(size_t)255;
  pthread_mutex_lock(&p->mu); int tidy = ++p->turn % POOL_OLD == 0; pthread_mutex_unlock(&p->mu);
  if (tidy) { int64_t back = pool_trim(p, ops, dev, 1); if (back && d->own) d->own(d, -back); }
  for (int round = 0; ; round++) {
    int best = -1, any = -1; void *h = NULL;
    pthread_mutex_lock(&p->mu);
    for (int i = 0; i < p->n; i++) {
      const pa_pool_block *b = &p->b[i]; if (b->state != POOL_FREE || b->bytes < bytes) continue;
      if (any < 0 || b->bytes < p->b[any].bytes) any = i;
      if (b->bytes / 2 <= bytes && (best < 0 || b->bytes < p->b[best].bytes || (fresh && b->bytes == p->b[best].bytes && b->fresh > p->b[best].fresh))) best = i;
    }
    if (best < 0 && round == 2) best = any;
    if (best >= 0) { pa_pool_block *b = &p->b[best]; h = b->h; if (fresh) *fresh = b->fresh; b->state = POOL_TAKEN; b->fresh = 0; b->used = p->turn; }
    pthread_mutex_unlock(&p->mu);
    if (h || round == 2) return h;
    if (!d->own || d->own(d, (int64_t)bytes)) {
      if ((h = ops->get(dev, bytes)) != NULL) {
        pthread_mutex_lock(&p->mu);
        if (p->n == p->cap) { int cap = p->cap ? 2 * p->cap : 64; pa_pool_block *t = realloc(p->b, (size_t)cap * sizeof *t); if (t) { p->b = t; p->cap = cap; } }
        if (p->n < p->cap) p->b[p->n++] = (pa_pool_block){ h, bytes, POOL_TAKEN, 0, p->turn };   /* (no room in the table: the block stays in use for the run, and counted) */
        pthread_mutex_unlock(&p->mu);
        if (fresh) *fresh = 0;
        return h;
      }
      if (d->own) d->own(d, -(int64_t)bytes);
    }
    if (round == 0) { int64_t back = pool_trim(p, ops, dev, 0); if (back) { if (d->own) d->own(d, -back); } else round = 1; }   /* (nothing went back: no second asking of the driver) */
    else round = 1;
  }
}
/* given back: its last command was seen to end (POOL_FREE), or not (POOL_LATER) */
static void pool_give(pa_pool *p, void *h, int state, int fresh) {
  if (!h) return;
  pthread_mutex_lock(&p->mu);
  for (int i = 0; i < p->n; i++) if (p->b[i].h == h) { p->b[i].state = state; p->b[i].fresh = fresh; p->b[i].used = p->turn; break; }
  pthread_mutex_unlock(&p->mu);
}
#endif
