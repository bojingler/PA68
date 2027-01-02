/* pa68vec_oclc.h - (V7c) the OpenCL C of a body's text read as C (plan/vec/v7_design.md 6.3 and section 13, point 7): the
   address spaces, OpenCL's type names, the work-item functions and the built-ins the texts of src/backend/openclc.a68 use,
   for the sim's openclc form (rt/c/pa68vec_sim.c) and the OpenCL driver double (tests/native/fakeocl.c), which compile a
   body's text with the system's C compiler and run its kernel.  On the x86-64 host C computes binary64 and binary32 in
   IEEE (SSE) and rounds every conversion to the nearest, so a value that differs from the reference engine's is the
   emitter's.  The text is compiled behind this header (pa_oclc_head) and before the runner (pa_oclc_tail), which calls the
   kernel for every work-item one after the other.  Under PA_OCLC_CHECK (the double's checking configuration) every element
   access of the text is held to the ranges of the launch's buffers (its marks among them), and every read of the argument
   record to the record (pa_oclc_write_text): an access outside them aborts.  The functions of the
   text (trunc, copysign, floor, sqrt, fabs) are those of <tgmath.h>, as OpenCL C's are overloaded: an argument of binary32
   takes the binary32 form (behind <math.h> C would take the binary64 one, and binary32 ROUND at a half, which adds
   copysign (0x1.fffffep-2f, x) before trunc, rounded towards zero: the review of V7c, F1). */
#ifndef PA68VEC_OCLC_H
#define PA68VEC_OCLC_H
static const char pa_oclc_head[] =
  "#include <tgmath.h>\n"
  "#include <limits.h>\n"
  "#include <string.h>\n"
  "#include <stdlib.h>\n"
  "typedef unsigned char uchar; typedef unsigned short ushort; typedef unsigned int uint; typedef unsigned long ulong;\n"
  "#define __kernel\n"
  "#define __global\n"
  "#define __constant const\n"
  "static ulong pa_oclc_gid, pa_oclc_gsize;\n"
  "#define get_global_id(d) pa_oclc_gid\n"
  "#define get_global_size(d) pa_oclc_gsize\n"
  "static long as_long(ulong u) { long l; memcpy(&l, &u, 8); return l; }\n"
  "static double as_double(ulong u) { double d; memcpy(&d, &u, 8); return d; }\n"
  "static float as_float(uint u) { float f; memcpy(&f, &u, 4); return f; }\n"
  "static long pa_oclc_mul_hi(long a, long b) { return (long)(((__int128)a * (__int128)b) >> 64); }\n"
  "static ulong pa_oclc_mul_hu(ulong a, ulong b) { return (ulong)(((unsigned __int128)a * (unsigned __int128)b) >> 64); }\n"
  "#define mul_hi(a, b) _Generic((a), long: pa_oclc_mul_hi, ulong: pa_oclc_mul_hu)((a), (b))\n"   /* (V8b: overloaded, as in OpenCL C) */
  "static ulong clz(ulong a) { return a ? (ulong)__builtin_clzl(a) : 64UL; }\n"
  "#define convert_double_rte(x) ((double)(x))\n"
  "#define convert_float_rte(x) ((float)(x))\n"
  "static uint atomic_inc(volatile uint *p) { uint v = *p; *p = v + 1u; return v; }\n"   /* (V8a: the work-items run one after the other) */
  "static uint atomic_min(volatile uint *p, uint x) { uint v = *p; if (x < v) *p = x; return v; }\n"
  "#ifdef PA_OCLC_ROOTS\n"   /* (a device whose square roots are a unit in the last place off: 1 of binary64, 2 of binary32, 3 both; 4: an integer rounded to binary32 is cut off) */
  "static double pa_oclc_root_d(double x) { double z = sqrt(x); return (PA_OCLC_ROOTS & 1) && isfinite(z) && z != 0 ? nextafter(z, 1e300) : z; }\n"
  "static float pa_oclc_root_f(float x) { float z = sqrt(x); return (PA_OCLC_ROOTS & 2) && isfinite(z) && z != 0 ? nextafterf(z, 1e30f) : z; }\n"
  "static float pa_oclc_cut_f(long double x) { float z = (float)x; return (PA_OCLC_ROOTS & 4) && fabsl(z) > fabsl(x) ? nextafterf(z, 0.0f) : z; }\n"
  "#undef convert_float_rte\n"
  "#define convert_float_rte(x) pa_oclc_cut_f((long double)(x))\n"
  "#undef sqrt\n"
  "#define sqrt(x) _Generic((x), float: pa_oclc_root_f, default: pa_oclc_root_d)(x)\n"
  "#endif\n"
  "#ifdef PA_OCLC_CHECK\n"
  "#include <unistd.h>\n"
  "static ulong pa_oclc_lim[3];\n"
  "static void *pa_oclc_in(const uchar *b, ulong o, ulong n, int w) {\n"
  "  if (o > pa_oclc_lim[w] || n > pa_oclc_lim[w] - o) { static const char m[] = \"STRICT: a body's text reached beyond the buffers of its launch\\n\"; (void)!write(2, m, sizeof m - 1); abort(); }\n"
  "  return (void *)(b + o); }\n"
  "static const uchar *pa_oclc_rec; static ulong pa_oclc_rec_n;\n"
  "static const void *pa_oclc_at(ulong n, const uchar *p) {\n"
  "  if (p < pa_oclc_rec || (ulong)(p - pa_oclc_rec) > pa_oclc_rec_n || n > pa_oclc_rec_n - (ulong)(p - pa_oclc_rec)) { static const char m[] = \"STRICT: a body's text read beyond the argument record of its launch\\n\"; (void)!write(2, m, sizeof m - 1); abort(); }\n"
  "  return p; }\n"
  "#define PA_LOAD(T, b, o) (*(const T *)pa_oclc_in((b), (ulong)(o), sizeof(T), 0))\n"
  "#define PA_STORE(T, b, o) (*(T *)pa_oclc_in((b), (ulong)(o), sizeof(T), 1))\n"
  "#define PA_NOTE(m, q) (*(ulong *)pa_oclc_in((const uchar *)(m), 16ul + 8ul * (ulong)(q), 8ul, 2))\n"
  "#endif\n";
/* the runner: the kernel for work-items 0 to n - 1 of a grid of n, one after the other */
static const char pa_oclc_tail[] =
  "void pa_oclc_run(const uchar *rec, uchar *rows, uchar *res, int *flag, uint *marks, long first, long last, long c0, long by, ulong n,\n"
  "                 ulong rows_bytes, ulong res_bytes, ulong rec_bytes, ulong marks_bytes) {\n"
  "#ifdef PA_OCLC_CHECK\n"
  "  pa_oclc_lim[0] = rows_bytes; pa_oclc_lim[1] = res_bytes; pa_oclc_lim[2] = marks_bytes; pa_oclc_rec = rec; pa_oclc_rec_n = rec_bytes;\n"
  "#endif\n"
  "  pa_oclc_gsize = n;\n"
  "  for (pa_oclc_gid = 0; pa_oclc_gid < n; pa_oclc_gid++) pa_vecbody(rec, rows, res, flag, marks, first, last, c0, by);\n"
  "}\n";
/* the options the C compiler is given, as the OpenCL driver is given -cl-fp32-correctly-rounded-divide-sqrt and the
   pragma FP_CONTRACT OFF: no contraction, no fast arithmetic, a library function's result as the C library gives it */
#define PA_OCLC_CFLAGS "-O2", "-fPIC", "-shared", "-ffp-contract=off", "-fno-fast-math", "-w"

/* (PA_OCLC_BUILDER) the build of a text: head, text and tail into a file of a directory of the caller's (dir), the C compiler
   started by posix_spawn (never fork: the process has threads) with the options above and those given (extra, NULL ended),
   with a time limit; the object loaded (dlopen, RTLD_LOCAL) and its files removed at once (the mapping stays).  The runner
   pa_oclc_run, or NULL with the first line of what went wrong in why.  The compiler is PA68_SIM_CC, else cc */
#ifdef PA_OCLC_BUILDER
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
extern char **environ;
typedef void (*pa_oclc_runner)(const unsigned char *rec, unsigned char *rows, unsigned char *res, int *flag, unsigned int *marks, long first,
                               long last, long c0, long by, unsigned long n, unsigned long rows_bytes, unsigned long res_bytes, unsigned long rec_bytes,
                               unsigned long marks_bytes);
static int pa_oclc_write_all(int fd, const char *p, size_t n) { while (n > 0) { ssize_t w = write(fd, p, n); if (w <= 0) return 0; p += w; n -= (size_t)w; } return 1; }
/* the text; in the checking build every read of the argument record, (__constant T *)(PLACE), as pa_oclc_at(sizeof(T), PLACE) */
static int pa_oclc_write_text(int fd, const char *t, size_t n, int check) {
  static const char word[] = "(__constant "; const size_t w = sizeof word - 1; size_t from = 0;
  for (size_t k = 0; check && k + w < n; k++) {
    if (t[k] != '(' || memcmp(t + k, word, w)) continue;
    size_t e = k + w; while (e < n && ((t[e] >= 'a' && t[e] <= 'z') || t[e] == '_')) e++;   /* (the type: one word) */
    if (e + 4 > n || memcmp(t + e, " *)(", 4)) continue;   /* (a parameter) */
    char b[160]; int m = snprintf(b, sizeof b, "(const %.*s *)pa_oclc_at(sizeof(%.*s), ", (int)(e - k - w), t + k + w, (int)(e - k - w), t + k + w);
    if (m <= 0 || m >= (int)sizeof b || !pa_oclc_write_all(fd, t + from, k - from) || !pa_oclc_write_all(fd, b, (size_t)m)) return 0;
    from = e + 4; k = from - 1;
  }
  return pa_oclc_write_all(fd, t + from, n - from);
}
static pa_oclc_runner pa_oclc_load(const char *obj, char *why, size_t whycap) {
  void *h = dlopen(obj, RTLD_NOW | RTLD_LOCAL);
  if (!h) { snprintf(why, whycap, "the object could not be loaded: %s", dlerror()); return NULL; }
  pa_oclc_runner r = (pa_oclc_runner)dlsym(h, "pa_oclc_run");
  if (!r) snprintf(why, whycap, "the object has no runner");
  return r;
}
/* keep: NULL, or the name under which the object stays (a rename: in the same file system as dir) */
static pa_oclc_runner pa_oclc_build(const char *dir, unsigned long key, const char *text, size_t len, const char *const *extra,
                                    double limit_s, char *why, size_t whycap, const char *keep) {
  char src[512], obj[512], err[512];
  snprintf(src, sizeof src, "%s/body%016lx.c", dir, key); snprintf(obj, sizeof obj, "%s/body%016lx.so", dir, key); snprintf(err, sizeof err, "%s/body%016lx.err", dir, key);
  why[0] = 0;
  int fd = open(src, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
  if (fd < 0) { snprintf(why, whycap, "cannot write %s", src); return NULL; }
  int check = 0; for (int i = 0; extra && extra[i]; i++) check |= !strcmp(extra[i], "-DPA_OCLC_CHECK");
  int ok = pa_oclc_write_all(fd, pa_oclc_head, strlen(pa_oclc_head)) && pa_oclc_write_text(fd, text, len, check) && pa_oclc_write_all(fd, "\n", 1)
           && pa_oclc_write_all(fd, pa_oclc_tail, strlen(pa_oclc_tail));
  close(fd);
  if (!ok) { unlink(src); snprintf(why, whycap, "cannot write %s", src); return NULL; }
  const char *cc = getenv("PA68_SIM_CC"); if (!cc || !*cc) cc = "cc";
  const char *base[] = { PA_OCLC_CFLAGS }; const char *argv[64]; int na = 0;
  argv[na++] = cc;
  for (size_t i = 0; i < sizeof base / sizeof base[0]; i++) argv[na++] = base[i];
  for (int i = 0; extra && extra[i] && na < 56; i++) argv[na++] = extra[i];
  argv[na++] = "-o"; argv[na++] = obj; argv[na++] = src; argv[na] = NULL;
  posix_spawn_file_actions_t fa; posix_spawn_file_actions_init(&fa);
  posix_spawn_file_actions_addopen(&fa, 1, "/dev/null", O_WRONLY, 0); posix_spawn_file_actions_addopen(&fa, 2, err, O_WRONLY | O_CREAT | O_TRUNC, 0600);
  posix_spawn_file_actions_addopen(&fa, 0, "/dev/null", O_RDONLY, 0);
  pid_t pid; int sp = posix_spawnp(&pid, cc, &fa, NULL, (char *const *)argv, environ);
  posix_spawn_file_actions_destroy(&fa);
  if (sp != 0) { unlink(src); unlink(err); snprintf(why, whycap, "the C compiler %s could not be started (%s)", cc, strerror(sp)); return NULL; }
  struct timespec t0; clock_gettime(CLOCK_MONOTONIC, &t0); int status = 0, done = 0;
  for (;;) {
    pid_t w = waitpid(pid, &status, WNOHANG);
    if (w == pid) { done = 1; break; }
    if (w < 0 && errno != EINTR) break;
    struct timespec t1; clock_gettime(CLOCK_MONOTONIC, &t1);
    if ((double)(t1.tv_sec - t0.tv_sec) + (double)(t1.tv_nsec - t0.tv_nsec) * 1e-9 > limit_s) { kill(pid, SIGKILL); waitpid(pid, &status, 0); break; }
    struct timespec nap = { 0, 2000000 }; nanosleep(&nap, NULL);
  }
  if (!done || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
    char line[200] = ""; int ef = open(err, O_RDONLY | O_CLOEXEC);
    if (ef >= 0) { ssize_t k = read(ef, line, sizeof line - 1); close(ef); if (k > 0) { line[k] = 0; char *nl = strchr(line, '\n'); if (nl) *nl = 0; } }
    snprintf(why, whycap, "%s: %s", done ? "the C compiler refused the text" : "the C compiler did not end in time", line);
    unlink(src); unlink(err); unlink(obj); return NULL;
  }
  if (keep && rename(obj, keep) == 0) snprintf(obj, sizeof obj, "%s", keep); else keep = NULL;
  pa_oclc_runner r = pa_oclc_load(obj, why, whycap);
  unlink(src); unlink(err); if (!keep) unlink(obj);
  return r;
}
static unsigned long pa_oclc_key(const char *text, size_t len) { unsigned long h = 1469598103934665603ul; for (size_t i = 0; i < len; i++) { h ^= (unsigned char)text[i]; h *= 1099511628211ul; } return h; }
#endif
#endif
