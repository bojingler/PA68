/* pa68platform.c - the platform record (X24, X96): what the machine a program runs on reports about its memory system.

   The standard prelude declares the record as a value (rt/prelude/platform.a68: pa68_platform, the size of a cache
   line, the data caches of three levels and how many processors share one, the processors on line) and asks for
   its eight numbers through the hole `platform item`.  This is what answers, for every engine: the compiled ones
   through pa_h_platform_item of the ABI text, the reference interpreter through FOREIGNCALLS.  The numbers are read
   from the system at the first question, once a process, and stay as they were read: a run sees one record.

   Until X96 the prelude read the files itself, in PA/68, when it was elaborated: seventeen small files, each
   through a read buffer of 64 KiB from the heap (a quarter of a millisecond of every start).  The reading here
   takes no storage: a file is opened, its first line passed over byte by byte, and closed.

   Linux reports the caches of a processor in /sys/devices/system/cpu/cpu0/cache/indexK (level, type, size,
   shared_cpu_list, coherency_line_size), numbered from 0 without a gap, and the processors in
   /sys/devices/system/cpu/online.  Where a system reports nothing the values of the generic processor stand
   (TARGETS: a line of 64 bytes, 32 KiB of first and 512 KiB of second level cache for one processor each, no third
   level, one processor).  What is taken of a file is its first line; a number is the digits it begins with, in
   units of 1024 or 1048576 when a K or an M follows; a list of numbers and ranges (0-7,64-71) names so many
   numbers.  The arithmetic is that of the prelude's text it replaces (the platform's word, wrapping), so that the
   record is the same for whatever a system may report; a level that is none of 1 to 3 is passed over.

   Behind it the processor's vector level (pa_x_isa_level, X170; the decision is rt/c/pa68isa.h, which the start check
   rt/c/pa68start.c takes in too), which the runtime's vector kernels and the programs compiled for a level ask. */
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <unistd.h>

/* the first line of a file, byte by byte */
typedef struct { int fd; int at, n; unsigned char b[256]; } pa_line;
static void pa_line_open(pa_line *l, const char *root, int index, const char *name) {
  char path[512]; size_t k = 0;
  for (const char *p = root; *p && k < sizeof path - 64; p++) path[k++] = *p;
  if (index >= 0) { for (const char *p = "cpu0/cache/index"; *p; p++) path[k++] = *p; path[k++] = (char)('0' + index); path[k++] = '/'; }
  for (const char *p = name; *p && k < sizeof path - 1; p++) path[k++] = *p;
  path[k] = 0;
  l->fd = open(path, O_RDONLY | O_CLOEXEC); l->at = l->n = 0;
}
static int pa_line_char(pa_line *l) {   /* the next byte of the line; -1 at its end, at the end of the file and for a file that cannot be read */
  if (l->fd < 0) return -1;
  if (l->at == l->n) {
    ssize_t k; do k = read(l->fd, l->b, sizeof l->b); while (k < 0 && errno == EINTR);
    if (k <= 0) { close(l->fd); l->fd = -1; return -1; }
    l->at = 0; l->n = (int)k;
  }
  int c = l->b[l->at++];
  if (c == '\n') { close(l->fd); l->fd = -1; return -1; }
  return c;
}
static void pa_line_close(pa_line *l) { if (l->fd >= 0) { close(l->fd); l->fd = -1; } }
/* the number a line begins with, in units of 1024 or 1048576 when a K or an M follows; 0 when it begins with none */
static int64_t pa_line_number(const char *root, int index, const char *name) {
  pa_line l; pa_line_open(&l, root, index, name);
  uint64_t v = 0; int c = pa_line_char(&l);
  while (c >= '0' && c <= '9') { v = v * 10 + (uint64_t)(c - '0'); c = pa_line_char(&l); }
  pa_line_close(&l);
  return (int64_t)(c == 'K' ? v * 1024 : c == 'M' ? v * 1048576 : v);
}
/* how many numbers a line of numbers and ranges names: 0-7,64-71 names sixteen */
static int64_t pa_line_count(const char *root, int index, const char *name) {
  pa_line l; pa_line_open(&l, root, index, name);
  uint64_t n = 0, from = 0, v = 0; int range = 0, any = 0, more = 1;
  while (more) {
    int c = pa_line_char(&l); if (c < 0) { c = ','; more = 0; }
    if (c >= '0' && c <= '9') { v = v * 10 + (uint64_t)(c - '0'); any = 1; }
    else if (c == '-') { from = v; v = 0; range = 1; }
    else { if (any) n += range ? v - from + 1 : 1; v = 0; range = any = 0; }
  }
  return (int64_t)n;
}
/* whether the line is that text */
static int pa_line_is(const char *root, int index, const char *name, const char *text) {
  pa_line l; pa_line_open(&l, root, index, name);
  int same = l.fd >= 0, c;
  while ((c = pa_line_char(&l)) >= 0) { if (same && *text && c == (unsigned char)*text) text++; else same = 0; }
  return same && *text == 0;
}
/* the record as its eight numbers: the line, the sizes of the three levels, their sharers, the processors */
static void pa_platform_read(const char *root, int64_t rec[8]) {
  int64_t line = 0; int found = 0;
  for (int k = 0; k < 8; k++) rec[k] = 0;
  for (int k = 0; k <= 9; k++) {
    int64_t level = pa_line_number(root, k, "level");
    if (level == 0) break;
    if (level >= 1 && level <= 3 && !pa_line_is(root, k, "type", "Instruction")) {
      rec[level] = pa_line_number(root, k, "size");
      rec[3 + level] = pa_line_count(root, k, "shared_cpu_list");
      if (line == 0) line = pa_line_number(root, k, "coherency_line_size");
      found = 1;
    }
  }
  if (!found) { rec[1] = 32768; rec[2] = 524288; rec[4] = rec[5] = 1; }
  int64_t on_line = pa_line_count(root, -1, "online");
  rec[0] = line == 0 ? 64 : line; rec[7] = on_line == 0 ? 1 : on_line;
}

static const char *pa_platform_root = "/sys/devices/system/cpu/";   /* (a variable for the unit test, which asks twice with two roots) */
static int64_t pa_platform_record[8];
static pthread_once_t pa_platform_once = PTHREAD_ONCE_INIT;
static void pa_platform_fill(void) { pa_platform_read(pa_platform_root, pa_platform_record); }
/* item k of the record, 1 to 8 in the order above; 0 for another k */
int64_t pa68_platform_item(int64_t k) {
  if (k < 1 || k > 8) return 0;
  pthread_once(&pa_platform_once, pa_platform_fill);
  return pa_platform_record[k - 1];
}

/* (X170) the processor's vector level (rt/c/pa68isa.h has the decision), read once a process: the runtime's vector
   kernels choose their form by it, and a program compiled for a level asks it at its start */
#include "pa68isa.h"
static int pa_isa_level_found;
static pthread_once_t pa_isa_once = PTHREAD_ONCE_INIT;
static void pa_isa_fill(void) {
  pa_isa_facts f; pa_isa_read(&f);
  int level = pa_isa_decide(&f), asked = pa_isa_asked(getenv("PA68_ISA"));
  pa_isa_level_found = asked >= 0 && asked < level ? asked : level;
}
int pa_x_isa_level(void) {
  pthread_once(&pa_isa_once, pa_isa_fill);
  return pa_isa_level_found;
}
