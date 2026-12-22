/* (X235, round four) a C object of a link pragmat's library, read through its name on every engine (the interactive
   engine's objects reach it through the global offset table: the engines' object is loaded into the global scope); and
   the descriptors a child of the program has that name the engines' objects (none: they are kept close-on-exec, the
   third review's F10) */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
int64_t ffiobj_count = 41;
int64_t ffiobj_bump(void) { return ++ffiobj_count; }
int64_t ffiobj_child_fds(void) {
  FILE *p = popen("ls -l /proc/self/fd/ 2> /dev/null", "r");
  if (!p) return -1;
  char line[8192]; int64_t n = 0;
  while (fgets(line, sizeof line, p)) if (strstr(line, "pa68holes")) n++;
  return pclose(p) == -1 ? -1 : n;
}
