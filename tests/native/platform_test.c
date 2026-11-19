/* platform_test.c - the reader of the platform record (rt/c/pa68platform.c, X96) on trees of files that
   tests/tools/platform-check.py makes: the text of the reader is taken in here, so that its reading routine can be
   given another root than the system's.

   platform_test ROOT...   the eight numbers of the record read below each root, a line a root
   platform_test --once A B   the record as the hole gives it with the root A, and again after the root has become B:
                           two lines, which are the same when the record is read once a process
   platform_test           the record of this machine as the hole `platform item` gives it: the items 1 to 8, then
                           the items 0 and 9 (no items: 0), then "the same" when a second asking gave the same */
#include <stdio.h>
#include "../../rt/c/pa68platform.c"

int main(int argc, char **argv) {
  if (argc == 4 && argv[1][0] == '-' && argv[1][1] == '-' && argv[1][2] == 'o') {
    for (int turn = 2; turn <= 3; turn++) {
      pa_platform_root = argv[turn];
      for (int k = 1; k <= 8; k++) printf("%lld%c", (long long)pa68_platform_item(k), k < 8 ? ' ' : '\n');
    }
    return 0;
  }
  if (argc > 1) {
    for (int a = 1; a < argc; a++) {
      int64_t rec[8]; pa_platform_read(argv[a], rec);
      for (int k = 0; k < 8; k++) printf("%lld%c", (long long)rec[k], k < 7 ? ' ' : '\n');
    }
    return 0;
  }
  int64_t first[10]; int same = 1;
  for (int k = 0; k <= 9; k++) first[k] = pa68_platform_item(k);
  for (int k = 1; k <= 8; k++) printf("%lld ", (long long)first[k]);
  printf("%lld %lld", (long long)first[0], (long long)first[9]);
  for (int k = 0; k <= 9; k++) if (pa68_platform_item(k) != first[k]) same = 0;
  printf(" %s\n", same ? "the same" : "NOT THE SAME");
  return 0;
}
