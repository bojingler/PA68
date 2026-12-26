/* tests/ffi/libs/errno.c - C functions that leave a number in errno, for the program tests/ffi/errno/errno.a68 and tests/tools/errno-check.py
   (spec/foreign_interface.md 5.5): at once, behind a wait, before a callback, in the row they are lent; and what errno
   holds where a function begins. */
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <unistd.h>
int64_t errno_fail(int64_t code) { errno = (int)code; return -1; }
int64_t errno_late(int64_t code, int64_t ms) { usleep((useconds_t)ms * 1000); errno = (int)code; return -1; }
int64_t errno_found(void) { return errno; }                                           /* what the function finds, left as it is */
int64_t errno_found_late(int64_t ms) { int was = errno; usleep((useconds_t)ms * 1000); errno = was + 1; return was; }
int64_t errno_before(int64_t (*f)(int64_t), int64_t code) { errno = (int)code; return f(code); }   /* and calls back: what the routine leaves stays */
int64_t errno_calls(int64_t (*f)(int64_t)) { return f(0); }                          /* calls back with errno as it finds it */
int64_t errno_before_late(int64_t (*f)(int64_t), int64_t code, int64_t ms) { usleep((useconds_t)ms * 1000); errno = (int)code; return f(code); }
int64_t errno_row(const int64_t *row, int64_t n, int64_t stride, int64_t code) {
  int64_t s = 0; for (int64_t k = 0; k < n; k++) s += row[k * stride];
  errno = (int)code; return s;
}
int64_t errno_row_found(const int64_t *row, int64_t n, int64_t stride) { return 100 * row[(n - 1) * stride] + errno; }
typedef struct { int64_t code; double half; } errno_pair;
errno_pair errno_both(int64_t code) { errno = (int)code; return (errno_pair){ code, (double)code / 2 }; }
/* a thread of the library's own that calls the routine once */
static int64_t (*asked)(int64_t); static pthread_t asker; static int64_t asker_kept;
static void *asks(void *arg) { (void)arg; usleep(2000); errno = 77; (void)asked(1); asker_kept = errno; return NULL; }
int64_t errno_ask(int64_t (*f)(int64_t)) { asked = f; asker_kept = -1; return pthread_create(&asker, NULL, asks, NULL); }
int64_t errno_asked(void) { pthread_join(asker, NULL); return asker_kept; }
