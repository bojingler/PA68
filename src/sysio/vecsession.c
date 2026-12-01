/* vecsession.c - (X172c) the session's --vec=LIST and --vec-memory=AMOUNT (pa68i; plan/x172_design.md 6.4, 6.5).  The
   layer of devices (rt/c/pa68vec.c, linked whole into pa68i) reads its list when the process starts: PA68_VEC, or the
   executable's recorded default, the strings pa_vec_default and pa_vec_memory_default that a compiled program has where
   it was compiled with the switches.  The session's are its command line's: this constructor, which runs before the
   layer's (priority 102: behind the start check's 101, rt/c/pa68start.c, before the default one), copies the switches'
   values into those two strings.  The switches stand
   before the program's FILE, as parse_options reads them (a value switch takes the word behind it; a lone -- or the
   first operand ends them).  pa68i itself checks the values and refuses one that is none (status 2).  Linked into
   pa68i alone. */
#include <string.h>
char pa_vec_default[4096];
char pa_vec_memory_default[256];
static void take(char *to, size_t cap, const char *value) { size_t n = strlen(value); if (n < cap) memcpy(to, value, n + 1); }
__attribute__((constructor(102))) static void pa_vec_session_switches(int argc, char **argv, char **envp) {
  (void)envp;
  for (int i = 1; i < argc && argv[i]; i++) {
    const char *a = argv[i];
    if (strcmp(a, "--") == 0 || a[0] != '-' || a[1] == 0) break;   /* the end of the switches, or the program's FILE */
    if (!strcmp(a, "--standard") || !strcmp(a, "--prelude") || !strcmp(a, "-I") || !strcmp(a, "-L")) { i++; continue; }
    if (!strncmp(a, "--vec=", 6)) take(pa_vec_default, sizeof pa_vec_default, a + 6);
    else if (!strncmp(a, "--vec-memory=", 13)) take(pa_vec_memory_default, sizeof pa_vec_memory_default, a + 13);
  }
}
