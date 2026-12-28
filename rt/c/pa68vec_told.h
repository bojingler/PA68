/* pa68vec_told.h - what a program tells at its end of the word `verify` (V11; spec/vec.md 6.1.5).  Included by rt/c/pa68par.c alone: every
   program has that object, and the last line is owed by every program whose list has the word, also by one without the layer of devices (no VEC,
   no loop that a device may take).  A run without the line made no check.

   The layer counts the computations here (rt/c/pa68vec.c) and gives each difference as a finished line.  They are told once, by the process that
   began: at the C library's exit (the end of the program or of a session, a failure, stop, exit in a C function), behind the layer's report; and at
   the immediate ends (pa68_sys_end_now: a stack or storage that is exhausted, a lost device), behind their message; for a fault or an abort in a C
   function before it.

   At an immediate end the thread that tells may have been stopped anywhere, with any lock of the runtime or of the C library in its hands, on the
   small stack of a signal handler.  So nothing here takes a lock, asks for storage, uses stdio or asks a device: the counts are read as they are, a
   line's length is stored behind its characters, and what is put together is put together in a small buffer and written by write itself.  Where two
   threads end the program at once, the later one lets the other finish its lines, a fifth of a second at the most, for it takes the process with it; but not where
   the teller is the very thread that it has interrupted. */
#include "pa68veclist.h"
enum { TOLD_LINES = 64, TOLD_BYTES = 480 };   /* the differences whose lines are kept; further ones are counted */
uint8_t pa_vec_verify = 0;                    /* the list has the word: the layer compares */
static struct { _Atomic int n; char line[TOLD_BYTES]; } told[TOLD_LINES];   /* n: stored behind the characters; 0, the line is not there yet */
static _Atomic long told_lines, told_counts[PA_VEC_TOLD_N];
static _Atomic int told_done; static _Atomic(pthread_t) told_by; static pid_t told_pid;   /* told_done: 1 being told, 2 told */
extern const char pa_vec_default[] __attribute__((weak));   /* pa68c --vec=LIST: the executable's default */
extern const int pa_vec_told_none __attribute__((weak));    /* pa68devices has it: it answers for a device, often as the child of a program that has the word, and computes nothing of a program's */
extern void pa68_sys_at_now(void (*f)(void)) __attribute__((weak));   /* the system layer's (absent where a test links the pool alone) */

void pa_x_vec_told_count(int what) { atomic_fetch_add(&told_counts[what], 1); }
void pa_x_vec_told_line(const char *line) {
  long k = atomic_fetch_add(&told_lines, 1); if (k >= TOLD_LINES) return;
  int n = 0; while (line[n] && n < TOLD_BYTES - 1) { told[k].line[n] = line[n]; n++; }
  told[k].line[n++] = '\n'; atomic_store_explicit(&told[k].n, n, memory_order_release);
}
static void told_write(const char *b, int n) {
  while (n > 0) { ssize_t r = write(2, b, (size_t)n); if (r > 0) { b += r; n -= (int)r; } else if (r == 0 || errno != EINTR) return; }
}
static int told_text(char *b, int k, const char *s) { while (*s) b[k++] = *s++; return k; }
static int told_number(char *b, int k, long v, const char *one, const char *many) {   /* 1 difference, 2 differences */
  char d[24]; int n = 0; long x = v;
  do d[n++] = (char)('0' + x % 10); while ((x /= 10) > 0);
  while (n) b[k++] = d[--n];
  return told_text(b, k, v == 1 ? one : many);
}
static void told_say(void) {
  if (getpid() != told_pid || (&pa_stacks_hosted && pa_stacks_hosted && !session)) return;   /* (a tool, or a session that interprets: nothing of it runs on a device) */
  int none = 0;
  if (!atomic_compare_exchange_strong(&told_done, &none, 1)) {
    if (pthread_equal(atomic_load(&told_by), pthread_self())) return;
    for (int i = 0; i < 200 && atomic_load(&told_done) == 1; i++) { struct timespec ms = { 0, 1000000 }; nanosleep(&ms, NULL); }
    return;
  }
  atomic_store(&told_by, pthread_self());
  long lines = atomic_load(&told_lines), compared = atomic_load(&told_counts[PA_VEC_TOLD_COMPARED]), not = atomic_load(&told_counts[PA_VEC_TOLD_NOT]);
  char b[320]; int k;
  for (long i = 0; i < lines && i < TOLD_LINES; i++) told_write(told[i].line, atomic_load_explicit(&told[i].n, memory_order_acquire));
  if (lines > TOLD_LINES) { k = told_text(b, 0, "pa68 vec: verify: and "); k = told_number(b, k, lines - TOLD_LINES, " difference more\n", " differences more\n"); told_write(b, k); }
  k = told_text(b, 0, "pa68 vec: verify: ");
  if (not) { k = told_text(b, k, "INCOMPLETE: "); k = told_number(b, k, not, " computation was", " computations were"); k = told_text(b, k, " NOT compared (no memory), and nothing is known of "); k = told_text(b, k, not == 1 ? "it; " : "them; "); }
  k = told_number(b, k, compared, " computation compared, ", " computations compared, ");
  k = told_number(b, k, atomic_load(&told_counts[PA_VEC_TOLD_DIFFERENT]), " different\n", " different\n");
  told_write(b, k); atomic_store(&told_done, 2);
}
/* before the layer's constructor and behind the session's (rt/c/pa68vec.c; src/sysio/vecsession.c: 102): the exit runs the layer's end first */
__attribute__((constructor(103))) static void told_start(void) {
  const char *list = getenv("PA68_VEC"); if (!list && &pa_vec_default) list = pa_vec_default;
  if (!list || !strstr(list, "verify") || &pa_vec_told_none) return;
  pa_vec_item items[PA_VEC_ITEMS]; int n = strlen(list) > PA_VEC_LIST_BYTES ? -1 : pa_veclist_parse(list, items, PA_VEC_ITEMS);
  for (int i = 0; i < n; i++) if (!strcmp(items[i].word, "verify")) pa_vec_verify = 1;
  if (!pa_vec_verify) return;   /* (refused: nothing is attached; or the word is part of a file's name) */
  told_pid = getpid(); atexit(told_say);
  if (pa68_sys_at_now) pa68_sys_at_now(told_say);
}
