/* isa_test.c - the processor's vector level of the platform record (rt/c/pa68platform.c, X170): the decision from
   cpuid's words and XCR0, the level of this machine against an independent reading, and PA68_ISA, which lowers the
   level and never raises it.  The text of the reader is taken in here, so that the decision can be given any words.

   isa_test           every case of the decision, then this machine's level against /proc/cpuinfo's flags (the
                      kernel lists a feature there only where it has enabled its state), then the level under every
                      value of PA68_ISA (the test runs itself again with each): one line a finding, "isa: N failures" */
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>
#include "../../rt/c/pa68platform.c"

static int failures;
static void expect(const char *what, int got, int want) {
  if (got != want) { printf("ISA FAIL %s: %d, not %d\n", what, got, want); failures++; }
}
/* the words of a processor that has every feature of a level, with the state enabled */
static pa_isa_facts full(int level) {
  pa_isa_facts f; memset(&f, 0, sizeof f);
  f.hasex = 1; f.has7 = 1; f.xsave_ok = 1;
  f.l1c = bit_SSE3 | bit_SSSE3 | bit_SSE4_1 | bit_SSE4_2 | bit_POPCNT | bit_CMPXCHG16B; f.ex1c = bit_LAHF_LM;
  if (level >= 2) {
    f.l1c |= bit_OSXSAVE | bit_AVX | bit_FMA | bit_F16C | bit_MOVBE | bit_XSAVE; f.xcr0 = 0x7;
    f.l7b = bit_AVX2 | bit_BMI | bit_BMI2; f.ex1c |= bit_LZCNT;
  }
  if (level >= 3) { f.l7b |= bit_AVX512F | bit_AVX512BW | bit_AVX512CD | bit_AVX512DQ | bit_AVX512VL; f.xcr0 = 0xe7; }
  return f;
}
static void decisions(void) {
  pa_isa_facts f;
  pa_isa_facts none; memset(&none, 0, sizeof none);
  expect("no feature", pa_isa_decide(&none), 0);
  for (int level = 1; level <= 3; level++) { f = full(level); char w[64]; snprintf(w, sizeof w, "every feature of level %d", level); expect(w, pa_isa_decide(&f), level); }
  /* each feature of level 2 taken out of a level-3 processor gives level 1; each of level 3 gives level 2 */
  unsigned l1c3[] = { bit_OSXSAVE, bit_AVX, bit_FMA, bit_F16C, bit_MOVBE, bit_XSAVE };
  for (unsigned k = 0; k < sizeof l1c3 / sizeof l1c3[0]; k++) { f = full(3); f.l1c &= ~l1c3[k]; expect("a level-2 feature of leaf 1 missing", pa_isa_decide(&f), 1); }
  unsigned l7b3[] = { bit_AVX2, bit_BMI, bit_BMI2 };
  for (unsigned k = 0; k < sizeof l7b3 / sizeof l7b3[0]; k++) { f = full(3); f.l7b &= ~l7b3[k]; expect("a level-2 feature of leaf 7 missing", pa_isa_decide(&f), 1); }
  f = full(3); f.ex1c &= ~bit_LZCNT; expect("no LZCNT", pa_isa_decide(&f), 1);
  f = full(3); f.has7 = 0; f.l7b = 0; expect("no leaf 7", pa_isa_decide(&f), 1);
  unsigned l7b4[] = { bit_AVX512F, bit_AVX512BW, bit_AVX512CD, bit_AVX512DQ, bit_AVX512VL };
  for (unsigned k = 0; k < sizeof l7b4 / sizeof l7b4[0]; k++) { f = full(3); f.l7b &= ~l7b4[k]; expect("an AVX-512 feature missing", pa_isa_decide(&f), 2); }
  /* the state: announced by cpuid and not enabled by the system */
  f = full(3); f.xcr0 = 0x7; expect("AVX-512 announced, its state not enabled", pa_isa_decide(&f), 2);
  f = full(3); f.xcr0 = 0x67; expect("the opmask state not enabled", pa_isa_decide(&f), 2);
  f = full(3); f.xcr0 = 0xa7; expect("the upper ZMM0-15 state not enabled", pa_isa_decide(&f), 2);
  f = full(3); f.xcr0 = 0xc7; expect("the ZMM16-31 state not enabled", pa_isa_decide(&f), 2);
  f = full(3); f.xcr0 = 0x3; expect("AVX announced, its state not enabled", pa_isa_decide(&f), 1);
  f = full(3); f.xcr0 = 0x5; expect("the SSE state not enabled", pa_isa_decide(&f), 1);
  f = full(3); f.xsave_ok = 0; f.xcr0 = 0; expect("XCR0 not read", pa_isa_decide(&f), 1);
  unsigned l1c2[] = { bit_SSE3, bit_SSSE3, bit_SSE4_1, bit_SSE4_2, bit_POPCNT, bit_CMPXCHG16B };
  for (unsigned k = 0; k < sizeof l1c2 / sizeof l1c2[0]; k++) { f = full(3); f.l1c &= ~l1c2[k]; expect("a level-1 feature missing", pa_isa_decide(&f), 0); }
  f = full(3); f.ex1c &= ~bit_LAHF_LM; expect("no LAHF in long mode", pa_isa_decide(&f), 0);
  f = full(3); f.hasex = 0; f.ex1c = 0; expect("no extended leaf", pa_isa_decide(&f), 0);
}
/* the level this machine has by /proc/cpuinfo's flags, which the kernel shows only where it has enabled their state */
static int cpuinfo_level(void) {
  FILE *in = fopen("/proc/cpuinfo", "r"); if (!in) return -1;
  static char line[1 << 16]; int level = -1;
  while (fgets(line, sizeof line, in)) {
    if (strncmp(line, "flags", 5) != 0) continue;
    char *p = line;
    #define HAS(name) (strstr(p, " " name " ") != 0 || strstr(p, " " name "\n") != 0)
    int v2 = HAS("pni") && HAS("ssse3") && HAS("sse4_1") && HAS("sse4_2") && HAS("popcnt") && HAS("cx16") && HAS("lahf_lm");
    int v3 = v2 && HAS("avx") && HAS("avx2") && HAS("bmi1") && HAS("bmi2") && HAS("fma") && HAS("f16c") && HAS("abm") && HAS("movbe") && HAS("xsave");
    int v4 = v3 && HAS("avx512f") && HAS("avx512bw") && HAS("avx512cd") && HAS("avx512dq") && HAS("avx512vl");
    level = v4 ? 3 : v3 ? 2 : v2 ? 1 : 0;
    break;
  }
  fclose(in); return level;
}
/* the level a fresh process reports under PA68_ISA=value (NULL: unset) */
static int level_under(const char *self, const char *value) {
  int fd[2]; if (pipe(fd)) return -9;
  pid_t pid = fork();
  if (pid == 0) {
    dup2(fd[1], 1); close(fd[0]);
    if (value) setenv("PA68_ISA", value, 1); else unsetenv("PA68_ISA");
    execl(self, self, "--level", (char *)0); _exit(127);
  }
  close(fd[1]); char buf[16] = {0}; ssize_t k = read(fd[0], buf, sizeof buf - 1); close(fd[0]);
  int st; waitpid(pid, &st, 0);
  return k > 0 ? atoi(buf) : -9;
}
int main(int argc, char **argv) {
  if (argc == 2 && strcmp(argv[1], "--level") == 0) { printf("%d\n", pa_x_isa_level()); return 0; }
  decisions();
  int live = level_under(argv[0], 0), listed = cpuinfo_level();
  printf("isa: this processor's level %d (/proc/cpuinfo: %d)\n", live, listed);
  if (listed >= 0) expect("this processor against /proc/cpuinfo", live, listed);
  pa_isa_facts f; pa_isa_read(&f);
  expect("the level found against the decision on the words read", live, pa_isa_decide(&f));
  struct { const char *value; int level; } asked[] = { { "sse2", 0 }, { "sse4", 1 }, { "avx2", 2 }, { "avx512", 3 }, { "avx1024", 9 }, { "", 9 }, { "AVX2", 9 } };
  for (unsigned k = 0; k < sizeof asked / sizeof asked[0]; k++) {
    int want = asked[k].level == 9 ? live : asked[k].level < live ? asked[k].level : live;
    char w[64]; snprintf(w, sizeof w, "PA68_ISA=%s", asked[k].value);
    expect(w, level_under(argv[0], asked[k].value), want);
  }
  printf("isa: %d failures\n", failures);
  return failures != 0;
}
