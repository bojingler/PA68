/* (X235, round four) a library that loads a plug-in of its own (dlopen, as a library that finds its plug-ins does),
   whose function calls a function of another library of the program that the plug-in is not linked with: the plug-in
   finds it in the process's scope, where every library of a linked program is and where the engines load theirs
   (RTLD_GLOBAL), so every engine runs it */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
int64_t ffiglobal_seen(void) {
  Dl_info i;
  if (!dladdr((void *)&ffiglobal_seen, &i) || !i.dli_fname) return -1;
  char p[4200];
  snprintf(p, sizeof p, "%s", i.dli_fname);
  char *slash = strrchr(p, '/');
  if (!slash) return -2;
  snprintf(slash + 1, sizeof p - (size_t)(slash + 1 - p), "libpa68ffiglobplug.so");
  void *h = dlopen(p, RTLD_NOW | RTLD_LOCAL);
  if (!h) return 0;
  int64_t (*f)(void) = (int64_t (*)(void))dlsym(h, "ffiglobplug_call");
  return f ? f() : -3;
}
