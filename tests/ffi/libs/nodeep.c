/* (X256) preloaded in the place of a sanitizer's runtime: it has the entry by which an engine knows one, and refuses to load
   anything that binds deeply, as every one of them does (it ends the process) */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <unistd.h>
void __sanitizer_print_stack_trace(void) { }
void *dlopen(const char *name, int flags) {
  static const char why[] = "a deep binding beside a sanitizer\n";
  if (flags & RTLD_DEEPBIND) { if (write(2, why, sizeof why - 1) < 0) _exit(98); _exit(99); }
  return ((void *(*)(const char *, int))dlsym(RTLD_NEXT, "dlopen"))(name, flags);
}
