/* pa68vec_steps.h - how far a device has come with what was queued on it (rt/c/pa68vec_cuda.c, rt/c/pa68vec_opencl.c; the entry `steps').
   Whoever waits for a launch that has not begun bounds what stands before it, and a limit over all of that would be passed where many short things add up.  So a
   backend counts what its queues have passed: the beginning and the end of every launch, every copy to the device and every move.  It counts them itself, for the task that made a launch
   may be at work elsewhere when that ends (the host's part of a divided computation).
   Two counts, for what goes on in the one queue says nothing of the other.  0 is what a launch may stand behind: other launches, the moves to the device in their queue, and the copies
   that they wait for.  1 is the queue of the moves home that a computation waits for by themselves (move_home), and of the copies.  No launch stands behind a move home there: a
   copy of a row of the program's returns only when what stood before it has ended (measured).  Where every launch is refused behind a kernel that never ends, the host does all the
   work, and its rows go on coming home beside that kernel
   An event is asked only where somebody has waited for a while already, so a launch pays for two places in a table.  Where the table is full a step is not noted:
   those that are tell enough */
#ifndef PA68VEC_STEPS_H
#define PA68VEC_STEPS_H
#define PA_STEPS 256   /* the events of launches, two each */
#define PA_STEPS_OWN 128   /* the events of copies and moves, which are the table's own */
enum { OF_LAUNCHES = 1, OF_HOMES = 2 };   /* whose count a step is (pa_step.q) */
typedef struct { void *ev; int8_t state, q; } pa_step;   /* state: 0 free; 1 noted; 2 (a launch's) counted, and the launch's still */
typedef int (*pa_step_over)(void *dev, void *ev);   /* whether an event has come, or failed */
typedef struct { pthread_mutex_t mu; pa_step lent[PA_STEPS], own[PA_STEPS_OWN]; int at; long passed[2]; pa_step_over over; void (*drop)(void *dev, void *ev); } pa_steps;   /* drop: an own event is
                                     given back when it has come; NULL: it stays with its place, to be recorded again */
static void steps_init(pa_steps *p, pa_step_over over, void (*drop)(void *dev, void *ev)) { memset(p, 0, sizeof *p); pthread_mutex_init(&p->mu, NULL); p->over = over; p->drop = drop; }
/* a launch's event, which stays the launch's: its place + 1, or 0.  steps_out before the event goes */
static int steps_note(pa_steps *p, void *ev) {
  int got = 0; if (!ev) return 0;
  pthread_mutex_lock(&p->mu);
  for (int n = 0; n < PA_STEPS && !got; n++) { int k = (p->at + n) % PA_STEPS; if (!p->lent[k].state) { p->lent[k] = (pa_step){ ev, 1, OF_LAUNCHES }; p->at = (k + 1) % PA_STEPS; got = k + 1; } }
  pthread_mutex_unlock(&p->mu); return got;
}
static void steps_out(pa_steps *p, int *place) {   /* (its launch has ended) */
  if (*place <= 0) return;
  pthread_mutex_lock(&p->mu); pa_step *s = &p->lent[*place - 1]; if (s->state == 1) p->passed[0]++; *s = (pa_step){ NULL, 0, 0 }; pthread_mutex_unlock(&p->mu); *place = 0;
}
static void steps_look(pa_steps *p, void *dev) {   /* (mu held) */
  for (int k = 0; k < PA_STEPS; k++) if (p->lent[k].state == 1 && p->over(dev, p->lent[k].ev)) { p->lent[k].state = 2; p->passed[0]++; }
  for (int k = 0; k < PA_STEPS_OWN; k++) {
    pa_step *s = &p->own[k]; if (s->state != 1 || !p->over(dev, s->ev)) continue;
    s->state = 0; if (s->q & OF_LAUNCHES) p->passed[0]++; if (s->q & OF_HOMES) p->passed[1]++; if (p->drop) { p->drop(dev, s->ev); s->ev = NULL; }
  }
}
static pa_step *steps_own(pa_steps *p, void *dev) {   /* (mu held) a place for an event of the table's own, or NULL; its state is the caller's to set */
  for (int turn = 0; turn < 2; turn++) { if (turn) steps_look(p, dev); for (int k = 0; k < PA_STEPS_OWN; k++) if (!p->own[k].state) return &p->own[k]; }
  return NULL;
}
static long steps_passed(pa_steps *p, void *dev, int q) { pthread_mutex_lock(&p->mu); steps_look(p, dev); const long n = p->passed[q]; pthread_mutex_unlock(&p->mu); return n; }
#endif
