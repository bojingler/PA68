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
   goes, as the library takes it: the block ends where a read yields nothing.

   This object is linked into every program of the bootstrap stage (the Makefile's PROGRAMS), beside ownstack.o.
   A program that PA/68 compiles needs none: its runtime reads in blocks.  The integers are the C long, which is
   what the bootstrap compiler's LONG INT is. */
#define _GNU_SOURCE
#include <errno.h>
#include <stdlib.h>
#include <unistd.h>

static __thread unsigned char *whole;   /* the block that is held between take and drop */

long pa68_whole_take (long fd, long size)
{
  unsigned char *block = malloc ((size_t) size);
  long n = 0, i;
  if (block == NULL) return -1;
  while (n < size) {
    ssize_t got = pread ((int) fd, block + n, (size_t) (size - n), (off_t) n);
    if (got < 0 && errno == EINTR) continue;
    if (got < 0) { free (block); return -1; }
    if (got == 0) break;
    n += got;
  }
  for (i = 0; i < n; i++)
    if (block[i] >= 128) { free (block); return -1; }
  whole = block;
  return n;
}

long pa68_whole_byte (long i)
{
  return (long) whole[i];
}

long pa68_whole_drop (long unused)
{
  (void) unused;
  free (whole); whole = NULL;
  return 0;
}
