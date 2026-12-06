/* library_test - the library as src/sysio/wholefile.c decides it for the tools of the bootstrap stage (X194):
   pa68_whole_library_beside (fd) notes the directory lib beside the directory of the file open on fd (a file of the
   standard environment), pa68_whole_in_library (fd) says whether the file open on fd lies in a directory noted.  A file
   is named by the path the kernel has for it while it is open; the names are compared as bytes.  The C library is
   asked to fill every block it hands out (M_PERTURB), so that a name without its null byte would be read on.

   library_test DIR: DIR is made by the caller, empty; the test makes in it installations of a standard prelude and a
   library (one under a name that is no UTF-8, one whose lib is a link, one with no lib), files outside them, links in
   and out, and a link that is swapped while a file read through it is open. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <malloc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>

long pa68_whole_library_beside (long fd);
long pa68_whole_in_library (long fd);

static const char *d;
static int cases = 0, wrong = 0;

static const char *at (const char *rel) { static char p[8][4096]; static int k; k = (k + 1) % 8; snprintf (p[k], sizeof p[k], "%s/%s", d, rel); return p[k]; }
static void dir (const char *rel) { mkdir (at (rel), 0755); }
static void file (const char *rel) { FILE *f = fopen (at (rel), "w"); if (f) { fputs ("SKIP\n", f); fclose (f); } else { printf ("LIBRARY FAIL cannot make %s\n", rel); wrong++; } }
static void link_to (const char *target, const char *rel) { if (symlink (target, at (rel)) != 0) { printf ("LIBRARY FAIL cannot link %s\n", rel); wrong++; } }
static void beside (const char *rel)
{
  int fd = open (at (rel), O_RDONLY);
  if (fd < 0) { printf ("LIBRARY FAIL cannot open %s\n", rel); wrong++; return; }
  if (pa68_whole_library_beside (fd) != 0) { printf ("LIBRARY FAIL %s: no library noted beside it\n", rel); wrong++; }
  close (fd);
}
static void expect (const char *rel, long want)
{
  int fd = open (at (rel), O_RDONLY);
  long got;
  cases++;
  if (fd < 0) { printf ("LIBRARY FAIL cannot open %s\n", rel); wrong++; return; }
  got = pa68_whole_in_library (fd);
  if (got != want) { printf ("LIBRARY FAIL %s: %s where it %s\n", rel, got ? "in the library" : "not in the library", want ? "lies in it" : "does not"); wrong++; }
  close (fd);
}

int main (int argc, char **argv)
{
  int pipes[2];
  if (argc < 2) { printf ("usage: library_test DIR\n"); return 2; }
  d = argv[1];
  mallopt (M_PERTURB, 0xa5);
  /* an installation, a directory beside its library whose name begins with lib, files outside, links */
  dir ("inst"); dir ("inst/share"); dir ("inst/share/pa68"); dir ("inst/share/pa68/prelude"); dir ("inst/share/pa68/lib");
  dir ("inst/share/pa68/lib/sub"); dir ("inst/share/pa68/lib2"); dir ("out");
  file ("inst/share/pa68/prelude/standard.a68"); file ("inst/share/pa68/lib/a.a68"); file ("inst/share/pa68/lib/sub/s.a68");
  file ("inst/share/pa68/lib2/b.a68"); file ("out/c.a68");
  link_to (at ("inst/share/pa68/lib"), "lnk");                          /* a link to the library */
  link_to (at ("inst/share/pa68/lib/a.a68"), "out/to_a.a68");           /* a link outside to a file of the library */
  link_to (at ("out/c.a68"), "inst/share/pa68/lib/to_c.a68");           /* a link in the library to a file outside */
  /* an installation under a name that is no UTF-8 (the byte 0xe9) */
  dir ("caf\xe9"); dir ("caf\xe9/share"); dir ("caf\xe9/share/pa68"); dir ("caf\xe9/share/pa68/prelude"); dir ("caf\xe9/share/pa68/lib");
  file ("caf\xe9/share/pa68/prelude/standard.a68"); file ("caf\xe9/share/pa68/lib/z.a68");
  /* an installation whose lib is a link to a directory elsewhere */
  dir ("sym"); dir ("sym/share"); dir ("sym/share/pa68"); dir ("sym/share/pa68/prelude"); dir ("reallib");
  file ("sym/share/pa68/prelude/standard.a68"); file ("reallib/r.a68"); link_to (at ("reallib"), "sym/share/pa68/lib");
  /* an installation with no lib */
  dir ("nolib"); dir ("nolib/share"); dir ("nolib/share/pa68"); dir ("nolib/share/pa68/prelude"); file ("nolib/share/pa68/prelude/standard.a68");
  dir ("nolib/share/pa68/libx"); file ("nolib/share/pa68/libx/x.a68");
  /* before any library is noted, nothing lies in one */
  expect ("inst/share/pa68/lib/a.a68", 0);
  beside ("inst/share/pa68/prelude/standard.a68"); beside ("caf\xe9/share/pa68/prelude/standard.a68");
  beside ("sym/share/pa68/prelude/standard.a68"); beside ("nolib/share/pa68/prelude/standard.a68");
  beside ("inst/share/pa68/prelude/standard.a68");   /* (noted twice: once) */
  expect ("inst/share/pa68/lib/a.a68", 1);
  expect ("inst/share/pa68/lib/sub/s.a68", 1);
  expect ("lnk/a.a68", 1);
  expect ("lnk/../lib/a.a68", 1);                   /* (.. behind the link: the target's parent) */
  expect ("out/to_a.a68", 1);                       /* the file opened lies in the library, whatever names it */
  expect ("inst/share/pa68/lib/to_c.a68", 0);       /* the file opened lies outside */
  expect ("inst/share/pa68/lib2/b.a68", 0);
  expect ("out/c.a68", 0);
  expect ("caf\xe9/share/pa68/lib/z.a68", 1);
  expect ("sym/share/pa68/lib/r.a68", 1);
  expect ("reallib/r.a68", 1);
  expect ("nolib/share/pa68/libx/x.a68", 0);
  /* a link swapped while a file read through it is open: the file is the one that was opened */
  {
    int fd; long got;
    link_to (at ("out"), "sw");
    fd = open (at ("sw/c.a68"), O_RDONLY);
    unlink (at ("sw")); link_to (at ("inst/share/pa68/lib"), "sw");
    file ("inst/share/pa68/lib/c.a68");
    cases++;
    got = fd < 0 ? -1 : pa68_whole_in_library (fd);
    if (got != 0) { printf ("LIBRARY FAIL a link swapped after the open: the file outside taken for the library's (%ld)\n", got); wrong++; }
    if (fd >= 0) close (fd);
  }
  /* a descriptor that the kernel names by no path */
  cases++;
  if (pipe (pipes) != 0 || pa68_whole_in_library (pipes[0]) != 0 || pa68_whole_library_beside (pipes[0]) != -1) {
    printf ("LIBRARY FAIL a pipe: in a library, or a library noted beside it\n"); wrong++;
  }
  printf ("library: %d cases, %d wrong\n", cases, wrong);
  return wrong ? 1 : 0;
}
