/* wholefile.c - the bytes of a file in one block, for the tools of the bootstrap stage (X98).

   The library of the bootstrap compiler reads a file a byte a system call.  The module HOSTTEXT
   (src/sysio/hosttext.a68) asks here first: pa68_whole_take reads the file of a descriptor from its beginning,
   at most `size` bytes, by pread, which leaves the position of the descriptor where it is, and says how many
   bytes there are when every one is a character of ASCII (below 128); the module then takes them one by one
   (pa68_whole_byte) and gives the block back (pa68_whole_drop).  In every other case the answer is -1 and
   nothing has happened to the descriptor: the library reads the file its own way from the position it finds,
   decodes what is no ASCII and decides what a text is that is not well formed.  The other cases: a byte from
   128 on, a descriptor that cannot be read at a place (a directory), an error of the system, no storage.

   A file that ends before `size` bytes (the system's files of sizes say 4096 for a line) is taken as far as it
   goes, as the library takes it: the block ends where a read yields nothing.  With a size of 0 (X114: a file that
   tells no size, as the files of /proc, or tells 0) the block is read as far as there are bytes, doubling from 64
   KiB; a descriptor that cannot be read at a place (a pipe, a named pipe) answers -1 there too, with nothing read
   from it, and the module reads it from where it stands.  pa68_whole_directory says whether a descriptor is a
   directory, which has no text (the module refuses it).

   The other way (X99): a text that is written.  The module gives its characters one a call
   (pa68_whole_give), which puts each as UTF-8 into a block that doubles: the bytes the library writes for a
   character (tests/tools/heldtext-check.py compares the two for every character there is).  A value that is no
   character (a surrogate, a number below 0 or beyond 0x10ffff) is refused, as is a character for which there
   is no storage: the answer is the error number (EILSEQ, ENOMEM), and the module then writes nothing and says
   so.  pa68_whole_write writes the block to a descriptor, in one piece where the system takes it so and going
   on where it takes a part or is interrupted, gives the block back, and answers 0 where every byte was taken
   and else the system's error number of the write that failed; with a descriptor below 0 it only gives the
   block back.  The signal of a file that may not grow (SIGXFSZ) is not taken while the block is written: the
   write itself says that the file is too large, and the tool can say which file it could not write.

   And (X103) a file removed: its name is given as the characters of a text are, and pa68_whole_remove removes
   the file of that name and gives the block back (with 0 it only gives the block back); it answers 0 where the
   file is gone, else the system's error number.

   And (X134) the file of the running program, as the system names it (/proc/self/exe: links resolved):
   pa68_whole_self puts its bytes into the block that pa68_whole_byte reads and pa68_whole_drop gives back, and
   says how many there are; -1 where the system does not say (no block is held then).  A tool finds the
   installation's standard prelude from there.

   And (X194) the library: pa68_whole_library_beside notes the directory lib beside the directory of the file open on
   a descriptor (a unit of the standard environment), and pa68_whole_in_library says whether the file open on a
   descriptor lies in a directory noted.  A file is named by the path the kernel has for it while it is open
   (/proc/self/fd/N: links resolved, whatever name it was opened by), the directory lib as realpath names it where it
   can (lib may be a link) and else by that path with lib behind it (a directory above that may not be searched);
   the names are compared as bytes.  A descriptor whose file the kernel names by no path (a pipe), or by none it can
   give (beyond PATH_MAX), notes nothing and lies in no library.  COMPILATION decides by it which units may apply the
   runtime's vector kernels.

   This object is linked into every program of the bootstrap stage (the Makefile's PROGRAMS), beside ownstack.o.
   A program that PA/68 compiles needs none: its runtime reads in blocks.  The integers are the C long, which is
   what the bootstrap compiler's LONG INT is. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/stat.h>

static __thread unsigned char *whole;   /* the block that is held between take and drop */

long pa68_whole_take (long fd, long size)
{
  size_t cap = size > 0 ? (size_t) size : 65536, n = 0, i;   /* (X114) size 0: as many bytes as there are */
  unsigned char *block = malloc (cap);
  if (block == NULL) return -1;
  for (;;) {
    ssize_t got;
    if (n == cap) {
      unsigned char *wider;
      if (size > 0) break;   /* at most size bytes */
      wider = realloc (block, 2 * cap);
      if (wider == NULL) { free (block); return -1; }
      block = wider; cap *= 2;
    }
    got = pread ((int) fd, block + n, cap - n, (off_t) n);
    if (got < 0 && errno == EINTR) continue;
    if (got < 0) { free (block); return -1; }
    if (got == 0) break;
    n += (size_t) got;
  }
  for (i = 0; i < n; i++)
    if (block[i] >= 128) { free (block); return -1; }
  whole = block;
  return (long) n;
}

/* (X114) whether the open descriptor is a directory: 1, else 0 (also where the system cannot say) */
long pa68_whole_directory (long fd)
{
  struct stat st;
  return fstat ((int) fd, &st) == 0 && S_ISDIR (st.st_mode) ? 1 : 0;
}

/* (X151) which file the open descriptor is and how it may be used, for the reference interpreter: which 1 its device, 2
   its inode, 3 its access (0 reading, 1 writing, 2 both, 3 neither), 4 whether it is a terminal (1, else 0); -1 where the
   system does not say (the PA/68 variant
   asks the runtime, rt/sys/src/lib.rs pa68_sys_fd_identity) */
long pa68_whole_identity (long fd, long which)
{
  struct stat st;
  if (which == 3) { int how = fcntl ((int) fd, F_GETFL); return how < 0 ? -1 : (long) (how & O_ACCMODE); }
  if (which == 4) return isatty ((int) fd) ? 1 : 0;
  if (fstat ((int) fd, &st) != 0) return -1;
  return which == 1 ? (long) st.st_dev : (long) st.st_ino;
}

long pa68_whole_byte (long i)
{
  return (long) whole[i];
}

long pa68_whole_self (long unused)
{
  size_t cap = 256;
  (void) unused;
  for (;;) {
    unsigned char *block = malloc (cap);
    ssize_t n;
    if (block == NULL) return -1;
    n = readlink ("/proc/self/exe", (char *) block, cap);
    if (n < 0) { free (block); return -1; }
    if ((size_t) n < cap) { whole = block; return (long) n; }
    free (block);   /* (the name may be longer: as long as a path may be) */
    if (cap >= ((size_t) 1 << 20)) return -1;
    cap *= 2;
  }
}

long pa68_whole_drop (long unused)
{
  (void) unused;
  free (whole); whole = NULL;
  return 0;
}

static __thread unsigned char *given;   /* the block that a text is given into, and how far, and its size */
static __thread size_t given_n, given_cap;

long pa68_whole_give (long code)
{
  if (code < 0 || code > 0x10ffff || (code >= 0xd800 && code <= 0xdfff)) return EILSEQ;
  if (given_n + 4 > given_cap) {
    size_t cap = given_cap == 0 ? 65536 : 2 * given_cap;
    unsigned char *more = realloc (given, cap);
    if (more == NULL) return ENOMEM;
    given = more; given_cap = cap;
  }
  if (code < 0x80) given[given_n++] = (unsigned char) code;
  else if (code < 0x800) {
    given[given_n++] = (unsigned char) (0xc0 | code >> 6);
    given[given_n++] = (unsigned char) (0x80 | (code & 0x3f));
  } else if (code < 0x10000) {
    given[given_n++] = (unsigned char) (0xe0 | code >> 12);
    given[given_n++] = (unsigned char) (0x80 | (code >> 6 & 0x3f));
    given[given_n++] = (unsigned char) (0x80 | (code & 0x3f));
  } else {
    given[given_n++] = (unsigned char) (0xf0 | code >> 18);
    given[given_n++] = (unsigned char) (0x80 | (code >> 12 & 0x3f));
    given[given_n++] = (unsigned char) (0x80 | (code >> 6 & 0x3f));
    given[given_n++] = (unsigned char) (0x80 | (code & 0x3f));
  }
  return 0;
}

long pa68_whole_remove (long remove)
{
  long result = 0;
  if (remove && pa68_whole_give (0) != 0) result = ENOMEM;   /* the name ends with a null character */
  else if (remove && unlink ((const char *) given) != 0) result = errno;
  free (given); given = NULL; given_n = given_cap = 0;
  return result;
}

static char **libraries;   /* (X194) the directories noted, as bytes with a null byte behind */
static size_t nlibraries;

/* the path the kernel has for the file open on fd, with a null byte behind it, in storage of its own; NULL where it
   names the file by no path */
static char *path_of (long fd)
{
  char link[64];
  size_t cap = 256;
  snprintf (link, sizeof link, "/proc/self/fd/%ld", fd);
  for (;;) {
    char *p = malloc (cap);
    ssize_t n;
    if (p == NULL) return NULL;
    n = readlink (link, p, cap);
    if (n < 0) { free (p); return NULL; }
    if ((size_t) n < cap) {
      p[n] = 0;
      if (p[0] == '/') return p;
      free (p); return NULL;   /* (a pipe, a socket: "pipe:[N]") */
    }
    free (p);
    if (cap >= ((size_t) 1 << 20)) return NULL;
    cap *= 2;
  }
}

long pa68_whole_library_beside (long fd)
{
  char *p = path_of (fd), *slash, *lib, *found;
  size_t k, i;
  if (p == NULL) return -1;
  slash = strrchr (p, '/');                  /* behind it the file's name */
  if (slash == p) { free (p); return -1; }
  *slash = 0;
  slash = strrchr (p, '/');                  /* behind it the name of the file's directory */
  k = (size_t) (slash - p);                  /* the directory above: p[0..k), empty below the root */
  lib = malloc (k + 5);
  if (lib == NULL) { free (p); return -1; }
  memcpy (lib, p, k); memcpy (lib + k, "/lib", 5);
  free (p);
  found = realpath (lib, NULL);
  if (found != NULL) { free (lib); lib = found; }
  for (i = 0; i < nlibraries; i++) if (strcmp (libraries[i], lib) == 0) { free (lib); return 0; }
  {
    char **more = realloc (libraries, (nlibraries + 1) * sizeof *more);
    if (more == NULL) { free (lib); return -1; }
    libraries = more; libraries[nlibraries++] = lib;
  }
  return 0;
}

long pa68_whole_in_library (long fd)
{
  char *p = path_of (fd);
  long yes = 0;
  size_t i;
  if (p == NULL) return 0;
  for (i = 0; i < nlibraries && !yes; i++) {
    size_t k = strlen (libraries[i]);
    if (strncmp (p, libraries[i], k) == 0 && p[k] == '/') yes = 1;
  }
  free (p);
  return yes;
}

long pa68_whole_write (long fd)
{
  size_t done = 0;
  long result = 0;
  sigset_t grown, before;
  struct timespec at_once = { 0, 0 };
  sigemptyset (&grown); sigaddset (&grown, SIGXFSZ);
  sigprocmask (SIG_BLOCK, &grown, &before);
  while (fd >= 0 && done < given_n) {
    ssize_t put = write ((int) fd, given + done, given_n - done);
    if (put < 0 && errno == EINTR) continue;
    if (put < 0) { result = errno; break; }
    done += (size_t) put;
  }
  /* the signal that came with the error of a file too large has been answered by that error; a caller that held
     the signal back itself keeps what is pending */
  if (!sigismember (&before, SIGXFSZ)) while (sigtimedwait (&grown, NULL, &at_once) > 0) continue;
  sigprocmask (SIG_SETMASK, &before, NULL);
  free (given); given = NULL; given_n = given_cap = 0;
  return result;
}
