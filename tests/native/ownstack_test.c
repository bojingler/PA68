/* ownstack_test.c - what a tool of the bootstrap stage makes of its stack limit (src/sysio/ownstack.c, X91): a
   program linked with that object as the tools are.  Without an argument it prints the soft limit it runs with, in
   kilobytes ("none" for no limit), and its arguments' count, so that the check sees that the program which
   executed itself again has kept them.  `deep N` uses N MiB of stack first (a page a step, every page written): a
   limit that was only raised in place, without the second exec, ends that at 128 MiB where the address space is
   not randomised (tests/tools/byhand-check.py runs the cases, and runs them so). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>

static long deep (long pages)
{
  volatile char page[4096];
  page[0] = (char) pages;
  if (pages <= 1) return page[0];
  return deep (pages - 1) + page[0];
}

int main (int argc, char **argv)
{
  struct rlimit now;
  if (argc >= 3 && strcmp (argv[1], "deep") == 0) {
    long mib = atol (argv[2]);
    volatile long sum = deep (mib * 256);
    (void) sum;
    printf ("deep %ld MiB: done\n", mib);
  }
  if (getrlimit (RLIMIT_STACK, &now) != 0) return 2;
  if (now.rlim_cur == RLIM_INFINITY) printf ("stack none, %d arguments\n", argc - 1);
  else printf ("stack %llu KB, %d arguments\n", (unsigned long long) now.rlim_cur / 1024, argc - 1);
  return 0;
}
