/* unit test of what the runtime writes behind a call where a truth value is another byte than 0 or 1 (rt/c/pa68par.c: pa_x_c_truth,
   pa_x_c_truths_row, pa_x_c_truths_around; X271).  What no program can show is asked here: such a byte becomes 1 in every
   kind of storage that can be written, the program's or not, and stays in every kind that cannot (a constant, a table that the
   loader has closed, a page taken back), where the passes go through; C's errno is as it was; a byte that is 0 or 1 is
   not written; a thread that writes the byte meanwhile keeps what it wrote (the byte it made 0 is never made 1 behind
   it).  And where a filter refuses the question to the system, the program's own storage, known by its place, is made
   1 all the same, the rest is left, and nothing ends the process. */
#define PA_PROGRAM 1
#define _GNU_SOURCE
#include "pa68rt.h"
#include <errno.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/futex.h>
#include <linux/seccomp.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
static const char *pa_pos(int64_t node) { (void)node; return "truth_test"; }
extern void pa_x_c_truth(unsigned char *b);
extern void pa_x_c_truths_row(const pa_row1 *d);
extern void pa_x_c_truths_around(const void *desc, int64_t dims, const int32_t *offs);
static int failures = 0;
#define CHECK(c) do { if (!(c)) { if (failures < 20) printf("truth_test: FAIL %s (line %d)\n", #c, __LINE__); failures++; } } while (0)

static const volatile unsigned char constant[16] = { 2, 0x80, 1, 0, 255, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2 };
static unsigned char data[64] = { 2 }, bss[64];
static int made_one(unsigned char *b, unsigned char was) { *b = was; errno = 77; pa_x_c_truth(b); return *b == 1 && errno == 77; }
static pa_row1 row_of(void *p, int64_t n, int64_t st) { pa_row1 d; memset(&d, 0, sizeof d); d.data = p; d.off = 0; d.lw[0] = 1; d.up[0] = n; d.st[0] = st; return d; }

static void places(int asked) {   /* asked: the system answers */
  unsigned char here = 0, *block = pa_heap(4096), *big = pa_heap((int64_t)8 << 20), *mine = pa_ds_alloc(64), *theirs = malloc(64);
  unsigned char *page = mmap(NULL, 3 * 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  unsigned char bytes[] = { 2, 3, 0x80, 0xFF };
  for (int k = 0; k < 4; k++) {
    CHECK(made_one(&here, bytes[k])); CHECK(made_one(block + 5, bytes[k])); CHECK(made_one(big + 7000001, bytes[k])); CHECK(made_one(mine + 3, bytes[k]));
    CHECK(made_one(data + 9, bytes[k])); CHECK(made_one(bss + 63, bytes[k]));
    if (asked) { CHECK(made_one(theirs + 3, bytes[k])); CHECK(made_one(page + 4095, bytes[k])); CHECK(made_one(page + 4096, bytes[k])); }
    else { theirs[3] = bytes[k]; pa_x_c_truth(theirs + 3); CHECK(theirs[3] == bytes[k]); }
  }
  errno = 77; pa_x_c_truth((unsigned char *)constant); pa_x_c_truth((unsigned char *)constant + 4); CHECK(constant[0] == 2 && constant[4] == 255 && errno == 77);
  /* a row over three pages, the middle one closed: the bytes of the others are made 1, one that is 0 stays */
  memset(page, 2, 3 * 4096); page[17] = 0; page[4097] = 1; mprotect(page + 4096, 4096, PROT_READ);
  pa_row1 d = row_of(page, 3 * 4096, 1); pa_x_c_truths_row(&d); int64_t ones = 0, twos = 0; for (int k = 0; k < 3 * 4096; k++) { ones += page[k] == 1; twos += page[k] == 2; }
  if (asked) CHECK(ones == 2 * 4096 && twos == 4095 && page[17] == 0); else CHECK(ones == 1 && twos == 3 * 4096 - 2);
  /* elements of eight bytes with truths at 1 and 6: the bytes between them stay, and so do those beyond the row */
  memset(block, 2, 4096); static const int32_t offs[] = { 2, 1, 6 }; d = row_of(block, 100, 8); pa_x_c_truths_around(&d, 1, offs);
  int right = 1; for (int k = 0; k < 4096; k++) right &= block[k] == (k < 800 && (k % 8 == 1 || k % 8 == 6) ? 1 : 2); CHECK(right);
  pa_x_c_truths_row(NULL); pa_x_c_truths_around(NULL, 1, offs);
  munmap(page, 3 * 4096); free(theirs);
}
/* a thread writes 2 and then 0 and looks whether the 0 stays, while this one makes truth values of what it finds */
static unsigned char *shared; static atomic_int over; static long lost, seen;
static void *writer(void *a) {
  (void)a;
  for (long k = 0; k < 3000000 || (seen == 0 && k < 300000000); k++) {   /* (on one busy processor the two may miss each other for a while) */
    __atomic_store_n(shared, 2, __ATOMIC_SEQ_CST); for (volatile int w = 0; w < (int)(k & 15); w++) { }
    if (__atomic_exchange_n(shared, 0, __ATOMIC_SEQ_CST) == 1) seen++;
    for (volatile int w = 0; w < 12; w++) { }
    if (__atomic_load_n(shared, __ATOMIC_SEQ_CST) != 0) lost++;
  }
  atomic_store(&over, 1); return NULL;
}
static void beside(void) {
  shared = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); pthread_t t; pthread_create(&t, NULL, writer, NULL);
  while (!atomic_load(&over)) if (__atomic_load_n(shared, __ATOMIC_RELAXED) > 1) pa_x_c_truth(shared);
  pthread_join(t, NULL); CHECK(lost == 0); CHECK(seen > 0); if (lost) printf("truth_test: %ld of the thread's zeros were made 1 behind it\n", lost);
}
static int refuse(void) {   /* futex with the operation the runtime asks by: EPERM; every other call goes through */
  struct sock_filter f[] = {
    BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)), BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_futex, 0, 3),
    BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[1])), BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, FUTEX_WAKE_OP | FUTEX_PRIVATE_FLAG, 0, 1),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EPERM), BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW) };
  struct sock_fprog p = { sizeof f / sizeof f[0], f };
  return prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == 0 && prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &p) == 0;
}
int main(void) {
  pa_init(); places(1); beside();
  fflush(stdout); pid_t child = fork(); int st = 0;
  if (child == 0) { if (!refuse()) { printf("truth_test: no filter here: not tried\n"); fflush(stdout); _exit(0); } failures = 0; places(0); fflush(stdout); _exit(failures ? 1 : 0); }
  waitpid(child, &st, 0); CHECK(st == 0);
  if (failures) { printf("truth_test: %d failures\n", failures); return 1; }
  printf("truth_test ok\n"); return 0;
}
