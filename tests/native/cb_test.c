/* cb_test.c - the stubs of callbacks and the reference engine's generic entry against what they promise (X215;
   spec/foreign_interface.md 4.4; rt/c/pa68ffi.c), from C: what no program shows.
   1. A stub leads to its entry with its slot in r10, the record in the slot's first word.
   2. Ended stubs come back in the order they ended, and only when 1024 others wait behind them (the quarantine): of 1500
      ended, the oldest 476 come back first in their order, then only fresh stubs while 1024 wait.
   3. A call through an ended stub ends the process with status 70 and the diagnostic (a child process).
   4. The generic entry lays the arguments out as C gave them, for signatures beyond the registers of both kinds, with
      structures in registers and in memory, a long double, a 128-bit integer; and gives the result back by its class
      (in registers, on the x87 stack, through the hidden pointer).  The entry here plays the interpreter: it reads the
      block at the places pa_x_ffi_cb_offset names and writes the result there. */
#define _GNU_SOURCE
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
extern void *pa_x_stub_take(void *record, void *entry);
extern void pa_x_stub_end(void *stub);
extern int32_t pa_x_stub_owned(const void *p);
extern int32_t pa_x_cb_request(void (*run)(void *), void *arg);
extern void pa_x_stub_retire(void *stub);
extern void *pa_x_cb_request_take(void);
extern void pa_x_cb_request_run(void *req);
extern void pa_x_cb_request_answer(void *req);
extern void pa_x_cb_request_hook(void (*wake)(void));
extern _Atomic int64_t pa_cb_requests;
/* (X215d) the queue of requests from threads the runtime does not know, against a model: eight threads, each posting a
   hundred requests whose routine writes the thread's own number and the request's into its argument; the main thread
   takes them at a wait (it sleeps on a condition the wake routine signals) and at polls (it looks at the count); every
   answer comes back to the thread that asked, with its own values, each thread's requests in the order it made them, and
   no request runs on a thread other than the main one */
enum { REQ_THREADS = 8, REQ_EACH = 100 };
static pthread_t req_main;
static _Atomic int req_wrong = 0, req_ran = 0;
static pthread_mutex_t wake_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t wake_cv = PTHREAD_COND_INITIALIZER; static int woken = 0;
static void wake_main(void) { pthread_mutex_lock(&wake_mu); woken = 1; pthread_cond_signal(&wake_cv); pthread_mutex_unlock(&wake_mu); }
typedef struct { int thread, k, got_thread, got_k; } req_arg;
static void req_run(void *a) {
  req_arg *r = (req_arg *)a;
  if (!pthread_equal(pthread_self(), req_main)) req_wrong++;
  r->got_thread = r->thread; r->got_k = r->k; req_ran++;
}
static void *req_poster(void *arg) {
  int me = (int)(intptr_t)arg;
  for (int k = 0; k < REQ_EACH; k++) {
    req_arg r = { me, k, -1, -1 };
    pa_x_cb_request(req_run, &r);
    if (r.got_thread != me || r.got_k != k) req_wrong++;
  }
  return NULL;
}
extern void *pa_x_stub_record(void *stub);
extern int64_t pa_x_ffi_cb_new(int64_t id, int64_t n, int64_t rc1, int64_t rc2, int64_t rsize, int64_t ralign);
extern int64_t pa_x_ffi_cb_param(int64_t handle, int64_t k, int64_t c1, int64_t c2, int64_t size, int64_t align);
extern int64_t pa_x_ffi_cb_offset(int64_t handle, int64_t k);
extern int64_t pa_x_ffi_cb_stub(int64_t handle);
extern int64_t pa_x_ffi_cb_end(int64_t handle);
extern int64_t pa_x_ffi_call_int_e(int64_t function, int64_t kind, int64_t entry);
static int failures = 0;
static void expect(int ok, const char *what) { if (!ok) { printf("FAIL %s\n", what); failures++; } }

/* an entry that yields what r10 holds */
__asm__(".text\n\t.globl cb_test_r10\n\t.type cb_test_r10, @function\ncb_test_r10:\n\tmovq %r10, %rax\n\tret\n");
extern void *cb_test_r10(void);

/* ---- 4: the generic entry ---- */
enum { NONE = 0, INTEGER = 1, SSE = 2, X87 = 3, MEMORY = 4 };
static int64_t handle_of[8];
struct mix { int32_t i; double d; };
struct big { int64_t a, b, c; };
struct three { char c[3]; };
typedef int64_t (*many_fn)(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, double, double, double, double, double,
                           double, double, double, double, struct mix, __int128, int8_t, struct three);
typedef long double (*ld_fn)(long double, double);
typedef struct big (*big_fn)(struct mix, int64_t);
static void *stub_of[8];
static int64_t at(int f, int k) { return pa_x_ffi_cb_offset(handle_of[f], k); }
static int64_t entry(int64_t id, int64_t block) {
  char *b = (char *)(intptr_t)block;
  if (id == 1) {   /* many: a weighted sum of everything */
    int64_t s = 0; double r = 0;
    for (int k = 1; k <= 7; k++) { int64_t v; memcpy(&v, b + at(1, k), 8); s += v * k; }
    for (int k = 8; k <= 16; k++) { double v; memcpy(&v, b + at(1, k), 8); r += v * (k - 7); }
    struct mix m; memcpy(&m, b + at(1, 17), sizeof m);
    __int128 w; memcpy(&w, b + at(1, 18), 16);
    int8_t c8; memcpy(&c8, b + at(1, 19), 1);
    struct three t; memcpy(&t, b + at(1, 20), 3);
    int64_t res = s + (int64_t)(r * 10) + m.i * 1000 + (int64_t)(m.d * 100) + (int64_t)(w >> 64) + c8 + t.c[0] + t.c[1] * 2 + t.c[2] * 3;
    memcpy(b + at(1, 0), &res, 8);
  } else if (id == 2) {   /* ld: x * 2 + y */
    long double x; double y; memcpy(&x, b + at(2, 1), 10); memcpy(&y, b + at(2, 2), 8);
    long double res = x * 2 + y; memset(b + at(2, 0), 0, 16); memcpy(b + at(2, 0), &res, 10);
  } else if (id == 3) {   /* big: in memory */
    struct mix m; int64_t k; memcpy(&m, b + at(3, 1), sizeof m); memcpy(&k, b + at(3, 2), 8);
    struct big res = { m.i, (int64_t)(m.d * 4), k }; memcpy(b + at(3, 0), &res, sizeof res);
  }
  return 0;
}
static int64_t caller(void) {   /* the C function that calls the three stubs */
  struct mix m = { 3, 2.5 }; struct three t = { { 1, 2, 3 } };
  int64_t a = ((many_fn)stub_of[1])(1, 2, 3, 4, 5, 6, 7, 0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, m, (__int128)9 << 64, -4, t);
  long double l = ((ld_fn)stub_of[2])(1.25L, 0.5);
  struct big g = ((big_fn)stub_of[3])(m, 11);
  return a * 1000000 + (int64_t)(l * 100) * 1000 + g.a * 100 + g.b * 10 + g.c;
}

int main(void) {
  /* 1 */
  static int records[3000];
  void *stubs[3000];
  for (int k = 0; k < 3000; k++) {
    stubs[k] = pa_x_stub_take(&records[k], (void *)cb_test_r10);
    expect(stubs[k] != NULL, "a stub is taken");
    expect(pa_x_stub_record(stubs[k]) == &records[k], "the slot holds the record");
  }
  for (int k = 0; k < 3000; k += 499) expect(((void *(*)(void))stubs[k])() == (char *)stubs[k] + 4096, "the stub leads to its entry with its slot in r10");
  /* 2 */
  for (int k = 0; k < 1500; k++) pa_x_stub_end(stubs[k]);
  int fresh_ok = 1;
  void *again[1600];
  for (int k = 0; k < 1600; k++) {
    again[k] = pa_x_stub_take(&records[k], (void *)cb_test_r10);
    int was_ended = 0; for (int q = 0; q < 1500; q++) if (again[k] == stubs[q]) { was_ended = q + 1; break; }
    if (k < 476 && was_ended != k + 1) fresh_ok = 0;   /* 1500 ended: the oldest 476, in the order they ended, each with 1024 behind it */
    if (k >= 476 && was_ended) fresh_ok = 0;            /* then 1024 wait: every take is a fresh stub */
  }
  expect(fresh_ok, "ended stubs come back in the order they ended, behind 1024 others");
  /* 2b (the second review of X215c and X215d, F1) an ended stub that is not given out again names its record still: a call
     on its way, which has taken the entry and reads the record behind it, reads it, never NULL */
  int named = 1; for (int k = 476; k < 1500; k++) if (pa_x_stub_record(stubs[k]) != &records[k]) named = 0;
  expect(named, "an ended stub's slot names its record until the stub is given out again");
  /* 2c (F11) a durable trampoline's stub ends for good: 2000 ends and takes later it has come back to nobody */
  static int durable_record; void *durable = pa_x_stub_take(&durable_record, (void *)cb_test_r10);
  pa_x_stub_retire(durable);
  int never = 1; void *more[2000];
  for (int k = 0; k < 2000; k++) { more[k] = pa_x_stub_take(&records[k], (void *)cb_test_r10); pa_x_stub_end(more[k]); }
  for (int k = 0; k < 2000; k++) { void *t = pa_x_stub_take(&records[k], (void *)cb_test_r10); if (t == durable) never = 0; }
  expect(never, "the stub of a durable trampoline is given to no later one");
  /* 3 */
  void *gone = pa_x_stub_take(&records[0], (void *)cb_test_r10); pa_x_stub_end(gone);
  int fd[2]; if (pipe(fd) != 0) return 2;
  pid_t pid = fork();
  if (pid == 0) { dup2(fd[1], 2); close(fd[0]); ((void (*)(void))gone)(); _exit(0); }
  close(fd[1]); char msg[400] = {0}; ssize_t got = read(fd[0], msg, sizeof msg - 1); (void)got;
  int st = 0; waitpid(pid, &st, 0);
  expect(WIFEXITED(st) && WEXITSTATUS(st) == 70, "an ended stub ends the process with status 70");
  expect(strstr(msg, "after the call it was given to had returned") != NULL, "an ended stub says so");
  /* (X215c) release callback asks whether bits a program gives it are a stub of these pages: every stub taken is, a byte
     beside one, its slot, the page of the slots, an address of the program's data, a function and null are not */
  int owned_ok = 1;
  for (int k = 0; k < 3000; k++) owned_ok &= pa_x_stub_owned(stubs[k]) == 1;
  for (int k = 0; k < 1600; k++) owned_ok &= pa_x_stub_owned(again[k]) == 1;
  owned_ok &= pa_x_stub_owned((char *)stubs[7] + 1) == 0 && pa_x_stub_owned((char *)stubs[7] + 4096) == 0;
  owned_ok &= pa_x_stub_owned(&records[0]) == 0 && pa_x_stub_owned(NULL) == 0 && pa_x_stub_owned((void *)main) == 0;
  uintptr_t page = (uintptr_t)stubs[0] & ~(uintptr_t)4095; owned_ok &= pa_x_stub_owned((void *)(page + 4096)) == 0;   /* (the page of its slots) */
  expect(owned_ok, "the stubs of these pages are told from any other address");
  /* (X215d) the queue of requests */
  req_main = pthread_self(); pa_x_cb_request_hook(wake_main);
  pthread_t posters[REQ_THREADS];
  for (int k = 0; k < REQ_THREADS; k++) pthread_create(&posters[k], NULL, req_poster, (void *)(intptr_t)k);
  int served = 0, at_waits = 0, at_polls = 0;
  while (served < REQ_THREADS * REQ_EACH) {
    void *req = pa_x_cb_request_take();
    if (req) { pa_x_cb_request_run(req); pa_x_cb_request_answer(req); served++; at_polls++; continue; }
    pthread_mutex_lock(&wake_mu);   /* a wait: the main thread sleeps until a request wakes it */
    while (!woken && atomic_load(&pa_cb_requests) == 0) pthread_cond_wait(&wake_cv, &wake_mu);
    woken = 0; pthread_mutex_unlock(&wake_mu); at_waits++;
  }
  for (int k = 0; k < REQ_THREADS; k++) pthread_join(posters[k], NULL);
  expect(req_wrong == 0 && req_ran == REQ_THREADS * REQ_EACH && atomic_load(&pa_cb_requests) == 0 && pa_x_cb_request_take() == NULL,
         "requests of other threads run on the main thread, each answered to its own thread");
  expect(at_waits > 0, "the main thread was woken for requests where it waited");
  pa_x_cb_request_hook(NULL);
  /* 4 */
  handle_of[1] = pa_x_ffi_cb_new(1, 20, INTEGER, NONE, 8, 8);
  for (int k = 1; k <= 7; k++) pa_x_ffi_cb_param(handle_of[1], k, INTEGER, NONE, 8, 8);
  for (int k = 8; k <= 16; k++) pa_x_ffi_cb_param(handle_of[1], k, SSE, NONE, 8, 8);
  pa_x_ffi_cb_param(handle_of[1], 17, INTEGER, SSE, 16, 8);
  pa_x_ffi_cb_param(handle_of[1], 18, INTEGER, INTEGER, 16, 16);
  pa_x_ffi_cb_param(handle_of[1], 19, INTEGER, NONE, 1, 1);
  pa_x_ffi_cb_param(handle_of[1], 20, INTEGER, NONE, 3, 1);
  handle_of[2] = pa_x_ffi_cb_new(2, 2, X87, NONE, 16, 16);
  pa_x_ffi_cb_param(handle_of[2], 1, X87, NONE, 16, 16); pa_x_ffi_cb_param(handle_of[2], 2, SSE, NONE, 8, 8);
  handle_of[3] = pa_x_ffi_cb_new(3, 2, MEMORY, NONE, 24, 8);
  pa_x_ffi_cb_param(handle_of[3], 1, INTEGER, SSE, 16, 8); pa_x_ffi_cb_param(handle_of[3], 2, INTEGER, NONE, 8, 8);
  for (int f = 1; f <= 3; f++) stub_of[f] = (void *)(intptr_t)pa_x_ffi_cb_stub(handle_of[f]);
  int64_t r = pa_x_ffi_call_int_e((int64_t)(intptr_t)caller, 4, (int64_t)(intptr_t)entry);
  /* many: s = 1+4+9+16+25+36+49 = 140; r = 0.5*1+1.5*2+...+8.5*9 = 262.5 -> 2625; m: 3000 + 250; w >> 64 = 9; -4; 1 + 4 + 9 */
  int64_t many = 140 + 2625 + 3000 + 250 + 9 - 4 + 1 + 4 + 9;
  int64_t expected = many * 1000000 + 300 * 1000 + 3 * 100 + 10 * 10 + 11;
  expect(r == expected, "the generic entry: every class of argument and result");
  if (r != expected) printf("  got %lld, expected %lld\n", (long long)r, (long long)expected);
  for (int f = 1; f <= 3; f++) pa_x_ffi_cb_end(handle_of[f]);
  printf("%s\n", failures ? "cb_test: FAIL" : "cb_test: ok");
  return failures ? 1 : 0;
}
