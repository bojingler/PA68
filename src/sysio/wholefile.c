/* wholefile.c - the bytes of a file in one block, for the tools of the bootstrap stage (X98).

   The library of the bootstrap compiler reads a file a byte a system call.  The module HOSTTEXT
   (src/sysio/hosttext.a68) reads here: pa68_whole_take reads the file of a descriptor from its beginning, at most
   `size` bytes, by pread, which leaves the position of the descriptor where it is, decodes the bytes as UTF-8 and
   says how many characters there are; the module takes them one by one (pa68_whole_code) and gives the block back
   (pa68_whole_drop).  A text whose bytes are all ASCII is its bytes (no second block: the characters as codes of four
   bytes cost the interpreting session a tenth more page faults).  (X219, D122) The decoding is the Unicode Standard's substitution of maximal subparts: a
   sequence that is not well formed becomes one U+FFFD for its longest start that could begin a well-formed one, a
   byte that begins none (80 to C1, F5 to FF) one U+FFFD of its own, and the byte that broke a sequence begins the
   next; what Python's decoder makes with errors="replace" (tests/tools/reads-check.py holds the module to it) and the
   runtime of PA/68 for the tools of stage 1.  Until X219 a text with a byte from 128 on was left to the library,
   which takes up to three bytes behind a malformed one into it (a quote, the end of a comment, a newline) and makes
   nothing of a sequence cut short at the end of a text: the lexer, which refuses U+FFFD wherever it stands, did not
   see such a sequence.  The answer is -1 where a descriptor cannot be read (a directory), on an error of the system
   and with no storage; nothing is decoded then, and the module leaves the file to the library.

   A file that ends before `size` bytes (the system's files of sizes say 4096 for a line) is taken as far as it
   goes, as the library takes it: the block ends where a read yields nothing.  With a size of 0 (X114: a file that
   tells no size, as the files of /proc, or tells 0) the block is read as far as there are bytes, doubling from 64
   KiB.  A descriptor that cannot be read at a place (a pipe, a named pipe: pread says ESPIPE before anything is
   read) is read by read from where it stands, to its end or `size` bytes, and decoded the same way (until X219 the
   library read it, a byte a call).  pa68_whole_gets (X219) reads characters from where a descriptor stands, n of
   them or (n <= 0) as far as the next newline, which it keeps, as the library's fgets counts, and pa68_whole_getc
   one: a byte a call (what is not taken stays for whoever reads next: the standard input of a session, a program's
   files under the reference interpreter), decoded so.  The byte that broke a sequence belongs to the next character
   and is put back: a file that can be read at a place moves back by one, another keeps it for the descriptor's next
   read, which pa68_whole_forget forgets at a close.  pa68_whole_directory says whether a descriptor is a directory,
   which has no text (the module refuses it).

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

static __thread unsigned char *whole;   /* the bytes of the running program's file, held between self and drop */
static __thread unsigned int *codes;    /* (X219) the characters of a text taken or a line read, held until drop */
static __thread unsigned char *plain;   /* (X219) or the bytes of a text taken that are all ASCII: its characters */

/* (X219) the lead byte x of a sequence: how many continuation bytes it needs (-1: it begins none), its bits in *cp
   and the range of the first continuation byte (80 to BF behind it) */
static int lead (unsigned int x, unsigned int *cp, unsigned int *lo, unsigned int *hi)
{
  *lo = 0x80; *hi = 0xbf;
  if (x >= 0xc2 && x <= 0xdf) { *cp = x & 0x1f; return 1; }
  if (x == 0xe0) { *cp = x & 0x0f; *lo = 0xa0; return 2; }   /* (no form longer than needed) */
  if (x == 0xed) { *cp = x & 0x0f; *hi = 0x9f; return 2; }   /* (no surrogate) */
  if (x >= 0xe1 && x <= 0xef) { *cp = x & 0x0f; return 2; }
  if (x == 0xf0) { *cp = x & 0x07; *lo = 0x90; return 3; }
  if (x == 0xf4) { *cp = x & 0x07; *hi = 0x8f; return 3; }   /* (nothing beyond 10FFFF) */
  if (x >= 0xf1 && x <= 0xf3) { *cp = x & 0x07; return 3; }
  return -1;   /* 80 to C1, F5 to FF */
}

/* (X219) the n bytes at b decoded as UTF-8 into codes, U+FFFD for every maximal subpart (above); how many characters,
   -1 with no storage */
static long decode (const unsigned char *b, size_t n)
{
  size_t i = 0, k = 0;
  unsigned int *c = malloc ((n > 0 ? n : 1) * sizeof *c);
  if (c == NULL) return -1;
  while (i < n) {
    unsigned int x = b[i++], cp, lo, hi;
    int need;
    if (x < 0x80) { c[k++] = x; continue; }
    need = lead (x, &cp, &lo, &hi);
    if (need < 0) { c[k++] = 0xfffd; continue; }   /* a byte that begins no sequence */
    while (need > 0 && i < n && b[i] >= lo && b[i] <= hi) {
      cp = (cp << 6) | (b[i++] & 0x3f); need--; lo = 0x80; hi = 0xbf;
    }
    c[k++] = need == 0 ? cp : 0xfffd;   /* cut short: one U+FFFD, and the byte that broke it begins the next */
  }
  codes = c;
  return (long) k;
}

long pa68_whole_take (long fd, long size)
{
  size_t cap = size > 0 ? (size_t) size : 65536, n = 0;   /* (X114) size 0: as many bytes as there are */
  int at_place = 1;
  long k;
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
    got = at_place ? pread ((int) fd, block + n, cap - n, (off_t) n) : read ((int) fd, block + n, cap - n);
    if (got < 0 && errno == EINTR) continue;
    if (got < 0 && errno == ESPIPE && at_place && n == 0) { at_place = 0; continue; }   /* (X219) from where it stands */
    if (got < 0) { free (block); return -1; }
    if (got == 0) break;
    n += (size_t) got;
  }
  for (k = 0; (size_t) k < n && block[k] < 0x80; k++) ;
  if ((size_t) k == n) { plain = block; return k; }   /* (ASCII: the bytes are the characters, no second block) */
  k = decode (block, n);
  free (block);
  return k;
}

/* (X219) a character of the text taken or of the line read, from 0 on */
long pa68_whole_code (long i)
{
  return plain != NULL ? (long) plain[i] : (long) codes[i];
}

/* (X219) a byte that broke a sequence, kept for the next read of a descriptor that cannot move back (the byte + 1, 0:
   none); the reference interpreter of the bootstrap stage, the only reader of descriptors that runs here, has one thread */
#define PA68_KEPT 4096
static int kept_byte[PA68_KEPT];

static int next_byte (int fd)   /* a byte, -1 at the end or on an error */
{
  unsigned char one;
  ssize_t got;
  if (fd >= 0 && fd < PA68_KEPT && kept_byte[fd] != 0) { int b = kept_byte[fd] - 1; kept_byte[fd] = 0; return b; }
  do got = read (fd, &one, 1); while (got < 0 && errno == EINTR);
  return got == 1 ? one : -1;
}

static void put_back (int fd, int b)
{
  if (lseek (fd, -1, SEEK_CUR) >= 0) return;
  if (fd >= 0 && fd < PA68_KEPT) kept_byte[fd] = b + 1;
}

/* the next character of a descriptor, decoded as above: its code, -1 at the end (nothing read) */
static long next_char (int fd)
{
  unsigned int cp, lo, hi;
  int x = next_byte (fd), need;
  if (x < 0) return -1;
  if (x < 0x80) return x;
  need = lead ((unsigned int) x, &cp, &lo, &hi);
  if (need < 0) return 0xfffd;
  while (need > 0) {
    int y = next_byte (fd);
    if (y < 0) break;
    if ((unsigned int) y < lo || (unsigned int) y > hi) { put_back (fd, y); break; }
    cp = (cp << 6) | ((unsigned int) y & 0x3f); need--; lo = 0x80; hi = 0xbf;
  }
  return need == 0 ? (long) cp : 0xfffd;
}

/* (X219) characters from where the descriptor stands into codes: n of them, or (n <= 0) as far as the next newline,
   which is kept; fewer at the end.  How many, -1 with no storage (nothing read then) */
long pa68_whole_gets (long fd, long n)
{
  size_t cap = n > 0 ? (size_t) n : 256, k = 0;
  unsigned int *c = malloc (cap * sizeof *c);
  if (c == NULL) return -1;
  for (;;) {
    long ch;
    if (n > 0 && k == (size_t) n) break;
    if (k == cap) {
      unsigned int *wider = realloc (c, 2 * cap * sizeof *c);
      if (wider == NULL) break;   /* (as far as it came: the rest is read next time) */
      c = wider; cap *= 2;
    }
    ch = next_char ((int) fd);
    if (ch < 0) break;
    c[k++] = (unsigned int) ch;
    if (n <= 0 && ch == '\n') break;
  }
  codes = c;
  return (long) k;
}

/* (X219) the next character of the descriptor: its code, -1 at the end */
long pa68_whole_getc (long fd)
{
  return next_char ((int) fd);
}

/* (X219) the descriptor is closed: a byte kept for it is forgotten */
long pa68_whole_forget (long fd)
{
  if (fd >= 0 && fd < PA68_KEPT) kept_byte[fd] = 0;
  return 0;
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
  free (codes); codes = NULL;
  free (plain); plain = NULL;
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

#include <stdint.h>
/* (W1) the entries of the system layer that the PA/68 variant of HOSTTEXT asks (src/sysio/hosttext_pa68.a68; every program
   PA/68 compiles has them from rt/sys/src/lib.rs): here for the bootstrap stage's reference engine, which runs that text
   in check-self and finds a C function among the symbols of its own program.  The same answers: 1 for a directory, 0 for
   another file, -1 where the descriptor tells nothing; the length of a link's target or of a real path, copied where it
   fits, -1 where there is none.  Weak: the compiled session of the bootstrap stage (pa68i) links the layer itself */
__attribute__ ((weak)) int64_t pa68_sys_fd_directory (int64_t fd)
{
  struct stat st;
  if (fstat ((int) fd, &st) != 0) return -1;
  return S_ISDIR (st.st_mode) ? 1 : 0;
}
static char *named_copy (const char *path, int64_t len)
{
  char *s = malloc ((size_t) (len < 0 ? 0 : len) + 1);
  if (s == NULL) return NULL;
  if (len > 0) memcpy (s, path, (size_t) len);
  s[len < 0 ? 0 : len] = 0;
  return s;
}
__attribute__ ((weak)) int64_t pa68_sys_link_target (const char *path, int64_t len, char *buf, int64_t cap)
{
  char *s = named_copy (path, len), t[4096];
  if (s == NULL) return -1;
  ssize_t n = readlink (s, t, sizeof t);
  free (s);
  if (n < 0) return -1;
  if (n <= cap) memcpy (buf, t, (size_t) n);
  return (int64_t) n;
}
__attribute__ ((weak)) int64_t pa68_sys_real_path (const char *path, int64_t len, char *buf, int64_t cap)
{
  char *s = named_copy (path, len);
  if (s == NULL) return -1;
  char *r = realpath (s, NULL);
  free (s);
  if (r == NULL) return -1;
  int64_t n = (int64_t) strlen (r);
  if (n <= cap) memcpy (buf, r, (size_t) n);
  free (r);
  return n;
}
