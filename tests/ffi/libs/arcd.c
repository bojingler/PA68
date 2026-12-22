/* (X235, the second review's F5) an archive's member with a constructor, a destructor and a count of its own: a session
   links it once, whatever later inputs name (its lines once, its count one) */
#include <stdint.h>
#include <unistd.h>
static int64_t count = 0;
__attribute__((constructor)) static void ffiarcd_in(void) { static const char m[] = "[ffiarcd+]\n"; ssize_t w = write(2, m, sizeof m - 1); (void)w; }
__attribute__((destructor)) static void ffiarcd_out(void) { static const char m[] = "[ffiarcd-]\n"; ssize_t w = write(2, m, sizeof m - 1); (void)w; }
int64_t ffiarcd_bump(int64_t v) { count += v; return count; }
int64_t ffiarcd_read(int64_t v) { return count + 0 * v; }
