/* pa68jit.c - the host side of the JIT (engine E4, plan/x6_design.md X6b): a session's inputs, emitted by the native
   backend in its PIC mode, are built into shared objects, loaded into the running process and entered.  The runtime
   state is the process's: declarations of earlier inputs live in the frames of their objects, which are never
   unloaded.  Linked from libpa68rt.a; pa68i reaches these through the JIT module (src/sysio/jit.a68, jit_pa68.a68). */
#define _GNU_SOURCE
#include "pa68rt.h"
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
extern void pa68rt_init(void);
extern int64_t pa_native_checks;
extern int64_t (*pa_checks_hook)(int64_t);   /* (X183) the checks of the code by its node (rt/c/pa68native.c) */
extern int64_t pa_x_checks_at(int64_t node);
extern void pa_x_session_begin(void);
extern uint8_t pa_native_collects;   /* (V7b: rt/c/pa68par.c) */
extern void pa_x_session_reset(void *frame_top, int path_len);
static char jit_dir[300]; static int jit_ready = 0; static int64_t jit_last = -1;
static pid_t jit_pid = 0;   /* (X292) whose directory it is: a C function of an input may fork, and the child has its parent's still */
static int jit_own_dir(void) {   /* a directory of this process's own; 0, or -1 where none can be made */
  if (jit_pid == getpid()) return 0;
  const char *tmp = getenv("TMPDIR"); if (!tmp || !*tmp) tmp = "/tmp";
  snprintf(jit_dir, sizeof jit_dir, "%s/pa68i.XXXXXX", tmp);
  if (!mkdtemp(jit_dir)) return -1;
  jit_pid = getpid(); return 0;
}
/* the session's data stack: the LOC storage of the loaded modules lives for the session, above every mark the host's own
   routines keep (a PA/68-compiled host restores its marks when its routines return: the session's storage must not lie
   between them).  It is the thread's data stack while an input runs; the host's is saved and scanned meanwhile */
static char *sess_base = NULL, *sess_top, *sess_limit;
static char *host_base, *host_top, *host_limit; static int session_active = 0;
int pa_x_jit_roots(int k, char **base, char **top) {   /* the data stack that is not the thread's at a collection (0 beyond) */
  if (k != 0 || sess_base == NULL) return 0;
  if (session_active) { *base = host_base; *top = host_top; } else { *base = sess_base; *top = sess_top; }
  return 1;
}
/* at exit the objects go (they stay mapped until the process ends, so the files may vanish); PA68I_KEEP keeps them for a debugger */
static void jit_cleanup(void) {
  if (!jit_ready || jit_pid != getpid() || getenv("PA68I_KEEP")) return;
  char path[360];
  static const char *const made[] = { "s", "o", "so", "r", "n", "h.s", "dl" };   /* (all but the third where a build has failed) */
  for (int64_t k = 0; k <= jit_last; k++)
    for (size_t j = 0; j < sizeof made / sizeof made[0]; j++) { snprintf(path, sizeof path, "%s/a%lld.%s", jit_dir, (long long)k, made[j]); unlink(path); }
  rmdir(jit_dir);
}

/* (X158) The host that the bootstrap compiler built (pa68i at stage 0: pa68host.o defines pa_jit_host_apart)
   compiles an input in code of its own, on a heap of its own (the bootstrap compiler's library), holding nothing of
   the PA/68 heap and touching no frame, data stack or record of the pool: from the end of a line read to its next
   entry into the runtime that touches the pool (the runtime's start in the first jit_init; jit_load before it loads
   the object it has built) it stays out of the pool's count, as during the read: over the front end, the emission
   and the build. In the count, it held every collection asked for meanwhile for the time of a compilation, every
   worker stopped with it, and futures nothing reached ran on for tens of seconds. A host that PA/68 compiled (pa68i
   at stage 1) compiles in PA/68 code on the PA/68 heap, which polls: it comes back after the read (the weak default
   here) */
__attribute__((weak)) int pa_jit_host_apart = 0;
static int host_out = 0;   /* the host is out of the count since its last line */
static void host_back(void) { if (host_out) { host_out = 0; pa_x_block_end(); } }
static void host_away(void) { if (pa_jit_host_apart && !host_out) { pa_x_block_begin(); host_out = 1; } }
/* the runtime started once (a stage-1 pa68i is itself a PA/68 program whose main did it), the session's check set, the
   directory of the objects; 0, or -1 when the directory cannot be made */
int64_t pa_x_jit_init(int64_t checks) {
  if (!jit_ready) {
    host_back();   /* (the runtime's start, once: in the count; out again behind it) */
    if (pa_ds_base == NULL) { pa_init(); pa_pos_hook = pa_x_pos; pa68rt_init(); }
    if (jit_own_dir() != 0) return -1;
    size_t ds = (size_t)1 << 30;   /* lazily mapped zero pages, as the thread's own (pa_init) */
    sess_base = (char *)pa68_sys_alloc_zeroed(ds); sess_top = sess_base; sess_limit = sess_base + ds;
    { extern void pa_x_c_primal_stack(char *, char *); pa_x_c_primal_stack(sess_base, sess_limit); }   /* (X100) the inputs' storage has the primal scope */
    pa_x_session_begin(); jit_ready = 1; atexit(jit_cleanup);
    pa_native_collects = 1;   /* (V7b, the review's F7) the compiled session's code collects: the layer of devices may */
    host_away();
  }
  pa_checks_hook = pa_x_checks_at;   /* (X183) every input's code keeps its checks: the objects registered from now on note them */
  pa_native_checks = checks;
  return 0;
}
static void put_chars(FILE *f, const uint32_t *s, size_t len, size_t stride) {   /* UCS-4 characters as UTF-8 */
  for (size_t k = 0; k < len; k++) { uint8_t b[4]; size_t n = 0; pa_utf8_put(b, &n, *(const uint32_t *)((const char *)s + k * stride)); fwrite(b, 1, n, f); }
}
static void cstr_of(char *dst, size_t cap, const uint32_t *s, size_t len, size_t stride) {
  size_t k = 0; for (; k < len && k + 1 < cap; k++) dst[k] = (char)*(const uint32_t *)((const char *)s + k * stride); dst[k] = 0;
}
/* the entry of a loaded object run as one input: a failure of the main thread unwinds here (raise_failure in the session,
   rt/c/pa68par.c), the fibers it left end, the frame chain, data stack and task path are restored; the status is the input's */
/* (X210) an input's entry with its landing: run by pa_x_user_task on the session's main stack where one is in force (the
   landing, a stop and a failure stay on that stack), in place otherwise, as before */
static void (*input_entry)(void); static void *input_frame_top; static int input_path_len;
static int input_units;   /* (X237) the units registered before the input: its attempt's come behind them (rt/c/pa68native.c) */
extern int pa_x_units_count(void); extern void pa_x_units_cut(int from);
static int input_errno = 0;   /* (X267, D140) C's errno as the last input left it: the next one may read it (c_errno of CTEXTS), whatever the session did between */
static void input_body(void) {
  extern void pa_x_input_exhausted(void);
  int how = setjmp(pa_stop_jb);
  if (how == 0) { errno = input_errno; input_entry(); input_errno = errno; } else { input_errno = errno; if (how == 3) pa_x_input_exhausted(); pa_x_session_reset(input_frame_top, input_path_len); pa_x_units_cut(input_units); }
}
static int64_t run_entry(void (*entry)(void), int last) {
  jmp_buf saved; memcpy(&saved, &pa_stop_jb, sizeof(jmp_buf));   /* a PA/68-compiled host has its own */
  int saved_status = pa_status; pa_status = 0;
  void *frame_top = pa_gc_frame_top; int path_len = pa_task_path_len;
  host_base = pa_ds_base; host_top = pa_ds_top; host_limit = pa_ds_limit; session_active = 1;
  pa_ds_base = sess_base; pa_ds_top = sess_top; pa_ds_limit = sess_limit;
  { extern void pa_x_input_running(int);   /* (X203b) an input whose stack ended fails as by any failure (rt/c/pa68par.c) */
    pa_x_input_running(1);
    input_entry = entry; input_frame_top = frame_top; input_path_len = path_len; input_units = pa_x_units_count();
    if (!pa_x_user_task(input_body)) input_body();
    pa_x_input_running(0); }
  if (pa_ds_top > sess_top) sess_top = pa_ds_top;   /* the modules' storage stays; a failed input's activations leak into it */
  pa_ds_base = host_base; pa_ds_top = host_top; pa_ds_limit = host_limit; session_active = 0;
  if (!last) { pa68_sys_flush(1); pa68_sys_flush(2); }
  pa_x_watch_reset();   /* (X123) the frames of the input are gone */
  int64_t status = last ? pa_x_end_output(pa_status) : pa_status;   /* (X121) the end of a program pa68jrun runs: a refused write is its failure */ pa_status = saved_status; memcpy(&pa_stop_jb, &saved, sizeof(jmp_buf));
  return status;
}
/* the assembly text written as a<serial>.s, assembled and linked into a<serial>.so (-Bsymbolic: the object's own symbols
   bind locally), loaded for the later objects to resolve against (RTLD_GLOBAL), and entered: the input's status, -1 when the
   build fails (the assembler's or linker's diagnostics went to standard error), -2 when the object cannot be loaded */
extern void pa_x_session_last(void);
/* the object of attempt serial built from its assembly text (written as a<serial>.s, assembled and linked into
   a<serial>.so): 0, or -1 when the build fails.  It is out of the pool's count (X158), for every host: it holds nothing
   of the heap but the text, whose block the caller's frame keeps and a collection does not move */
/* (X235, the second review's F4) the calls of the holes' C functions in the object at base (its relocations as readelf
   reads them, R_X86_64_PLT32) go through stubs of its own, hidden, each a
   jump to the address the table of the program's objects holds (pa_x_ffi_hole_at, rt/c/pa68ffi.c: the definition the
   linker bound the name to, looked up as a linked program looks it up).  The loader's scope would give another: none
   for a hidden function of an archive's member, the oldest version of a versioned one, the engine's own function of
   that name.  A stub's name has a dot, which no C identifier has (pa68.hole.NAME: the third review's F9), and the
   object's calls are renamed to it (objcopy --redefine-syms): no stub can meet a definition of any library (the front
   end refuses a hole named as the object's own symbols, E-FFI-17, so none of them is renamed).  A C object of a hole,
   whose address the object reads from its global offset table (R_X86_64_GOTPCREL and its relaxable forms), is renamed
   so too and given the table's address as an absolute symbol, which the object leaves to the loader (base.dl, a dynamic
   list: the loader adds no load bias to an absolute symbol, the linker binding it locally would): so the object of a
   hole is the table's, as the linked program's is (a hidden or versioned object, an alias of a datum the engine
   copies, _environ: round four, the third review's F8).  Writes base.h.s, base.n and base.dl: 2 where a C object is
   among them, 1 where calls alone, 0 where nothing needs a stub, -1 where it cannot be made */
extern void *pa_x_ffi_hole_at(const char *name);
extern int pa_x_ffi_for_loader(char *to, size_t cap, const char *path);
extern size_t pa_x_ffi_hole_count(void);
/* (X256) a program started and waited for: 0 where it ended with 0.  No shell stands between: the names of the
   session's files begin with what TMPDIR names, which may have any character, and each goes to the program as an
   argument of its own.  OUT, where it is not NULL, takes the standard output.  The signals as system() has them: SIGCHLD
   at its default meanwhile (a program may have set it to be ignored, and then no child can be waited for: X235, the
   second review's F10), an interrupt of the terminal left to the program started, which has this process's own
   dispositions of the two.  (The environment through the loader, as rt/c/pa68ffi.c has it.) */
static int jit_run(const char *out, char *const argv[]) {
  struct sigaction dfl, ign, chld, intr, quit;
  memset(&dfl, 0, sizeof dfl); dfl.sa_handler = SIG_DFL; sigemptyset(&dfl.sa_mask);
  ign = dfl; ign.sa_handler = SIG_IGN;
  posix_spawn_file_actions_t fa; posix_spawnattr_t at;
  if (posix_spawn_file_actions_init(&fa) != 0) return -1;
  if (posix_spawnattr_init(&at) != 0) { posix_spawn_file_actions_destroy(&fa); return -1; }
  sigaction(SIGCHLD, &dfl, &chld); sigaction(SIGINT, &ign, &intr); sigaction(SIGQUIT, &ign, &quit);
  sigset_t back; sigemptyset(&back);
  if (intr.sa_handler != SIG_IGN) sigaddset(&back, SIGINT);
  if (quit.sa_handler != SIG_IGN) sigaddset(&back, SIGQUIT);
  char ***env = dlsym(RTLD_DEFAULT, "environ");
  pid_t pid; int st = 0, r = -1;
  int e = posix_spawnattr_setsigdefault(&at, &back);
  if (e == 0) e = posix_spawnattr_setflags(&at, POSIX_SPAWN_SETSIGDEF);
  if (e == 0 && out) e = posix_spawn_file_actions_addopen(&fa, 1, out, O_WRONLY | O_CREAT | O_TRUNC, 0600);
  if (e == 0) e = posix_spawnp(&pid, argv[0], &fa, &at, argv, env ? *env : NULL);
  if (e == ENOEXEC) {   /* (a script without a line that names its shell, which any shell starts: the names stay arguments) */
    size_t n = 0; while (argv[n]) n++;
    char *by_shell[n + 4]; by_shell[0] = "sh"; by_shell[1] = "-c"; by_shell[2] = "\"$0\" \"$@\""; memcpy(by_shell + 3, argv, (n + 1) * sizeof *argv);
    e = posix_spawn(&pid, "/bin/sh", &fa, &at, by_shell, env ? *env : NULL);
  }
  if (e == 0) {
    pid_t ended;
    while ((ended = waitpid(pid, &st, 0)) < 0 && errno == EINTR) {}
    if (ended == pid && WIFEXITED(st)) r = WEXITSTATUS(st);
  } else {
    pa_write_cstr(2, "pa68i: "); pa_write_cstr(2, argv[0]); pa_write_cstr(2, ", which the object of an input is built with, cannot be started: ");
    pa_write_cstr(2, strerror(e)); pa_write_cstr(2, "\n");
  }
  sigaction(SIGCHLD, &chld, NULL); sigaction(SIGINT, &intr, NULL); sigaction(SIGQUIT, &quit, NULL);
  posix_spawn_file_actions_destroy(&fa); posix_spawnattr_destroy(&at);
  return r;
}
static int jit_stubs(const char *base) {
  if (pa_x_ffi_hole_count() == 0) return 0;
  char path[400], object[400], line[8192];
  snprintf(object, sizeof object, "%s.o", base); snprintf(path, sizeof path, "%s.r", base);
  if (jit_run(path, (char *[]){ "readelf", "-rW", object, NULL }) != 0) return -1;
  FILE *r = fopen(path, "r");
  if (!r) return -1;
  snprintf(path, sizeof path, "%s.h.s", base);
  FILE *f = fopen(path, "w");
  snprintf(path, sizeof path, "%s.n", base);
  FILE *ren = fopen(path, "w");
  snprintf(path, sizeof path, "%s.dl", base);
  FILE *dl = fopen(path, "w");
  if (!f || !ren || !dl) { if (f) fclose(f); if (ren) fclose(ren); if (dl) fclose(dl); fclose(r); return -1; }
  size_t cap = 64, n = 0, data = 0; char **taken = calloc(cap, sizeof *taken);
  fprintf(dl, "{\n");
  for (int pass = 0; pass < 2; pass++) {   /* the calls, then the C objects whose address is read from the GOT */
  rewind(r);
  while (taken && fgets(line, sizeof line, r)) {
    if (!strstr(line, pass == 0 ? " R_X86_64_PLT32 " : "GOTPCREL")) continue;
    char name[4400] = ""; unsigned long long o, i; char type[64], value[64];
    if (sscanf(line, "%llx %llx %63s %63s %4399s", &o, &i, type, value, name) != 5) continue;
    void *at = pa_x_ffi_hole_at(name);
    if (!at) continue;
    int twice = 0;
    for (size_t k = 0; k < n && !twice; k++) twice = strcmp(taken[k], name) == 0;
    if (twice) continue;
    if (n == cap) { char **more = realloc(taken, 2 * cap * sizeof *more); if (!more) break; taken = more; cap *= 2; }
    taken[n] = strdup(name); if (!taken[n]) break;
    if (pass == 1) {   /* a C object: its address, absolute */
      fprintf(f, "        .globl pa68.hole.%s\n        .set pa68.hole.%s, %llu\n", name, name, (unsigned long long)(uintptr_t)at);
      fprintf(dl, "  pa68.hole.%s;\n", name);
      fprintf(ren, "%s pa68.hole.%s\n", name, name);
      n++; data++;
      continue;
    }
    fprintf(f, "        .text\n        .p2align 4\n        .globl pa68.hole.%s\n        .hidden pa68.hole.%s\n        .type pa68.hole.%s, @function\npa68.hole.%s:\n        jmpq *.Lpa68_at%zu(%%rip)\n"
               "        .section .rodata\n        .p2align 3\n.Lpa68_at%zu:\n        .quad %llu\n", name, name, name, name, n, n, (unsigned long long)(uintptr_t)at);
    fprintf(ren, "%s pa68.hole.%s\n", name, name);
    n++;
  }
  }
  fprintf(dl, "};\n");
  fprintf(f, "        .section .note.GNU-stack,\"\",@progbits\n");
  for (size_t k = 0; k < n; k++) free(taken[k]);
  free(taken); fclose(r);
  int bad = fclose(f) != 0; bad |= fclose(ren) != 0; bad |= fclose(dl) != 0;
  if (bad) return -1;
  if (!getenv("PA68I_KEEP")) { snprintf(path, sizeof path, "%s.r", base); unlink(path); }
  if (n > 0) {
    char names[440]; snprintf(names, sizeof names, "--redefine-syms=%s.n", base);
    if (jit_run(NULL, (char *[]){ "objcopy", names, object, NULL }) != 0) return -1;
  }
  return n == 0 ? 0 : data > 0 ? 2 : 1;
}
static int64_t jit_build(const uint32_t *s, size_t len, size_t stride, int64_t serial, char *base, size_t bcap) {
  char path[360];
  if (jit_own_dir() != 0) return -1;   /* (the child of a fork that reads on) */
  snprintf(base, bcap, "%s/a%lld", jit_dir, (long long)serial); if (serial > jit_last) jit_last = serial;
  snprintf(path, sizeof path, "%s.s", base);
  FILE *f = fopen(path, "w"); if (!f) return -1;
  put_chars(f, s, len, stride); if (fclose(f) != 0) return -1;
  char object[360], stub[360], shared[360], list[400];
  snprintf(object, sizeof object, "%s.o", base); snprintf(stub, sizeof stub, "%s.h.s", base); snprintf(shared, sizeof shared, "%s.so", base);
  pa68_sys_flush(1); pa68_sys_flush(2);
  if (jit_run(NULL, (char *[]){ "cc", "-c", path, "-o", object, NULL }) != 0) return -1;
  int stubs = jit_stubs(base);
  if (stubs < 0) return -1;
  snprintf(list, sizeof list, "--dynamic-list=%s.dl", base);   /* (the listed objects the loader's, every other symbol bound in the object, as -Bsymbolic binds it) */
  if (jit_run(NULL, (char *[]){ "cc", "-shared", "-Xlinker", stubs == 2 ? list : "-Bsymbolic", "-o", shared, object, stubs ? stub : NULL, NULL }) != 0) return -1;
  if (!getenv("PA68I_KEEP")) {
    snprintf(path, sizeof path, "%s.s", base); unlink(path); snprintf(path, sizeof path, "%s.o", base); unlink(path);
    snprintf(path, sizeof path, "%s.h.s", base); unlink(path); snprintf(path, sizeof path, "%s.n", base); unlink(path);
    snprintf(path, sizeof path, "%s.dl", base); unlink(path);
  }
  return 0;
}
int64_t pa_x_jit_load_chars(const uint32_t *s, size_t len, size_t stride, int64_t serial, const uint32_t *e, size_t elen, size_t estride) {
  int last = serial >= 1000000;
  if (last) serial -= 1000000;
  char base[340], path[360], entry[256];
  if (!jit_ready) { host_back(); return -2; }
  cstr_of(entry, sizeof entry, e, elen, estride);
  int here = !host_out; if (here) pa_x_block_begin();   /* (the bootstrap compiler's host is out already) */
  int64_t built = jit_build(s, len, stride, serial, base, sizeof base);
  if (here) pa_x_block_end(); else host_back();   /* (in the count again before the object is loaded: its units register themselves with the runtime) */
  if (built != 0) return built;
  if (last) pa_x_session_last();   /* (F6b-2) the process's last entry: its failure or stop is the process's end (rt/c/pa68par.c) */
  snprintf(path, sizeof path, "%s.so", base);
  char named[400]; int up = pa_x_ffi_for_loader(named, sizeof named, path);
  void *h = dlopen(named, RTLD_NOW | RTLD_GLOBAL);
  if (up >= 0) close(up);
  if (!h) { pa_write_cstr(2, "pa68i: "); pa_write_cstr(2, dlerror()); pa_write_cstr(2, "\n"); return -2; }
  void (*fn)(void) = (void (*)(void))dlsym(h, entry);
  if (!fn) { pa_write_cstr(2, "pa68i: no entry "); pa_write_cstr(2, entry); pa_write_cstr(2, "\n"); return -2; }
  return run_entry(fn, last);
}

/* (X115) The session's own lines (pa68i --native, jit_line of the module JIT), read as the programs it hosts read the
   standard input: through the system layer, whose reader of descriptor 0 takes a block ahead from a file or a pipe, so
   that what a program's read has taken ahead is the session's next line; decoded as a program's string is
   (pa_utf8_decode).  pa_x_jit_line reads a line, its newline included, and answers the number of its characters, or
   -1 at the end of the input with nothing read (also where there is no storage for the line); pa_x_jit_line_char gives
   them one by one.  Nothing is made on the heap: a future of an earlier input may be running.  The wait for the
   line is a wait of the pool's (pa_x_block_begin, pa_x_block_end: the main thread is no active worker meanwhile), so
   that a collection that such a future needs (X158: the pool asks for one while idle workers run futures) does not
   wait for the next input: it stopped every worker until the user typed. */
static pa_char *jit_chars = NULL; static int64_t jit_chars_n = 0;
int64_t pa_x_jit_line(int64_t unused) {
  uint8_t first[256], *buf = first, c; int64_t cap = 256, len = 0, count = 0;
  (void)unused;
  if (!host_out) pa_x_block_begin();
  while (pa68_sys_read(0, &c, 1) == 1) {
    if (len == cap) {
      uint8_t *more = (uint8_t *)malloc((size_t)cap * 2);
      if (more == NULL) break;
      memcpy(more, buf, (size_t)len); if (buf != first) free(buf); buf = more; cap *= 2;
    }
    buf[len++] = c;
    if (c == 10) break;
  }
  if (len > 0 && pa_jit_host_apart) host_out = 1;   /* (out over the compilation that follows; back at the end of the input) */
  else { host_out = 0; pa_x_block_end(); }
  free(jit_chars); jit_chars = NULL; jit_chars_n = 0;
  if (len > 0) {
    count = pa_utf8_count(buf, len);   /* (X151: an ill-formed sequence is one character, its maximal subpart) */
    jit_chars = (pa_char *)calloc((size_t)(count > 0 ? count : 1), sizeof(pa_char));
    if (jit_chars != NULL) { pa_utf8_decode(buf, len, jit_chars); jit_chars_n = count; }
  }
  if (buf != first) free(buf);
  return jit_chars != NULL ? jit_chars_n : -1;
}
int64_t pa_x_jit_line_char(int64_t i) { return i >= 0 && i < jit_chars_n ? (int64_t)jit_chars[i] : 0; }

/* (X184) whether a module of an attempt has begun its elaboration: the first word of its frame, the static link its
   prologue stores, is set (frames are zero storage of the object until then).  The frame's symbol is given a character
   at a time (pa_x_jit_name_char: a negative code starts it anew), so that the text crosses alike from the bootstrap
   compiler's host and from PA/68's; pa_x_jit_frame_linked answers 1 or 0, 0 also where no loaded object defines it */
static char jit_name[256]; static size_t jit_name_n = 0;
int64_t pa_x_jit_name_char(int64_t c) {
  if (c < 0) jit_name_n = 0; else if (jit_name_n + 1 < sizeof jit_name) jit_name[jit_name_n++] = (char)c;
  jit_name[jit_name_n] = 0;
  return 0;
}
int64_t pa_x_jit_frame_linked(int64_t unused) {
  (void)unused;
  const int64_t *frame = (const int64_t *)dlsym(RTLD_DEFAULT, jit_name);
  return frame != NULL && frame[0] != 0;
}
/* (X255) the end of a session (jit_end of the module JIT): what the descriptors hold is written out, and a refusal of the
   system is told, as at the end of a program's run; answers the status.  The host of the first stage ends through the
   C library's exit, where the lines go out without a word (pa68_sys_flush_all) */
int64_t pa_x_jit_end(int64_t status) { return pa_x_end_output((int)status); }
/* the arguments the loaded program sees through argc and argv (rt/sys/src/lib.rs): the strings of one text separated by
   the null character, the first the program's name; an empty text restores the process's own */
extern void pa68_sys_set_args(int64_t n, const uint8_t *const *ptrs, const size_t *lens);
int64_t pa_x_jit_args_chars(const uint32_t *s, size_t len, size_t stride) {   /* (the system layer only: also while the host is out) */
  if (len == 0) { pa68_sys_set_args(-1, NULL, NULL); return 0; }
  uint8_t *bytes = (uint8_t *)malloc(4 * len + 1); size_t nb = 0; int64_t n = 1;
  for (size_t k = 0; k < len; k++) { uint32_t c = *(const uint32_t *)((const char *)s + k * stride); if (c == 0) { bytes[nb++] = 0; n++; } else pa_utf8_put(bytes, &nb, c); }
  const uint8_t **ptrs = (const uint8_t **)malloc((size_t)n * sizeof *ptrs); size_t *lens = (size_t *)malloc((size_t)n * sizeof *lens);
  size_t start = 0; int64_t j = 0;
  for (size_t k = 0; k <= nb; k++) if (k == nb || bytes[k] == 0) { ptrs[j] = bytes + start; lens[j] = k - start; j++; start = k + 1; }
  pa68_sys_set_args(j, ptrs, lens);
  free(ptrs); free(lens); free(bytes);   /* the system layer copied them */
  return 0;
}
