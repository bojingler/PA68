/* wholefile_test - the block that a tool of the bootstrap stage writes a text from, asked directly (X99;
   src/sysio/wholefile.c: pa68_whole_give, pa68_whole_write).  What no tool can show, because no tool holds such a
   value or looks at such a state:

   - a value that is no character has no place in the block: the surrogates, a number below nothing, a number
     beyond the last character; the answer is the error number EILSEQ, and the characters at the ends of the
     four lengths of UTF-8 beside them are taken (26 bytes for the ten of them);
   - a block that was given into and not written (the module gives it back through a descriptor below 0) leaves
     nothing for the text behind it;
   - a file that may not grow: the write answers the system's error number (EFBIG), the signal that the system
     sends with it is not taken and is not left pending, and the signals are held back afterwards as they were
     before; where the caller held that signal back itself, it still does afterwards, and the signal that came is
     its own to take;
   - a device that takes nothing answers ENOSPC, a descriptor that is not open EBADF;
   - (X114) the block of a file read with a size of 0, as far as there are bytes: files of 0 bytes, of one, and
     on both sides of the block's first doubling (64 KiB) and beyond it, the bytes as they are in the file and the
     descriptor's position where it was; (X219) a text beyond ASCII decoded, U+FFFD for every maximal subpart, a
     sequence cut short at the end too; a pipe read to its end and decoded so; a size given still bounds the block;
   - (X219) a little at a time (pa68_whole_gets: n characters or a line; pa68_whole_getc: one): the byte that broke a
     sequence is the next character's, put back by a file that moves back and by a pipe that keeps it, and a close
     forgets what a pipe kept (pa68_whole_forget);
   - (X114) whether a descriptor is a directory: a directory, a file, a pipe, a descriptor that is not open.

   Linked with the object alone; a line for every finding, the count at the end, status 1 where there is one. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/resource.h>
#include <sys/stat.h>
extern long pa68_whole_give(long code);
extern long pa68_whole_write(long fd);
extern long pa68_whole_take(long fd, long size);
extern long pa68_whole_code(long i);
extern long pa68_whole_gets(long fd, long n);
extern long pa68_whole_getc(long fd);
extern long pa68_whole_forget(long fd);
extern long pa68_whole_drop(long unused);
extern long pa68_whole_directory(long fd);
static int findings, asked;
static void expect(int holds, const char *what, long got) {
  asked++;
  if (!holds) { findings++; printf("WHOLEFILE FAIL %s (%ld)\n", what, got); }
}
static long size_of(const char *name) { struct stat st; return stat(name, &st) == 0 ? (long) st.st_size : -1; }
static int held_back(void) { sigset_t now; sigprocmask(SIG_BLOCK, NULL, &now); return sigismember(&now, SIGXFSZ); }
static int pending(void) { sigset_t p; sigpending(&p); return sigismember(&p, SIGXFSZ); }
int main(int argc, char **argv) {
  const char *dir = argc > 1 ? argv[1] : ".";
  char name[4096]; long r; int fd;
  /* values that are no character, and the characters beside them */
  static const long none[] = { -1, -3, -2147483648L, 0xd800, 0xd801, 0xdbff, 0xdc00, 0xdfff, 0x110000, 0x110001, 0x7fffffffL, 0x100000000L };
  static const long ends[] = { 0, 0x7f, 0x80, 0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff };
  for (size_t i = 0; i < sizeof none / sizeof none[0]; i++) { r = pa68_whole_give(none[i]); expect(r == EILSEQ, "a value that is no character is not refused with EILSEQ", none[i]); }
  r = pa68_whole_write(-1); expect(r == 0, "a block given back without a descriptor answers another number than 0", r);
  snprintf(name, sizeof name, "%s/ends", dir);
  fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644);
  for (size_t i = 0; i < sizeof ends / sizeof ends[0]; i++) { r = pa68_whole_give(ends[i]); expect(r == 0, "a character at the end of a length of UTF-8 is refused", ends[i]); }
  r = pa68_whole_write(fd); close(fd);
  expect(r == 0, "the ten characters are not written", r); expect(size_of(name) == 26, "the ten characters at the ends of the lengths are other than 26 bytes", size_of(name));
  /* given into, given back, and a text behind it */
  for (int i = 0; i < 1000; i++) pa68_whole_give('x');
  pa68_whole_write(-1);
  snprintf(name, sizeof name, "%s/behind", dir);
  fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644);
  pa68_whole_give('y'); r = pa68_whole_write(fd); close(fd);
  expect(r == 0 && size_of(name) == 1, "a text behind a block that was given back is other than its one byte", size_of(name));
  /* a device that takes nothing, a descriptor that is not open */
  fd = open("/dev/full", O_WRONLY);
  if (fd >= 0) { pa68_whole_give('z'); r = pa68_whole_write(fd); close(fd); expect(r == ENOSPC, "a device that takes nothing answers another number than ENOSPC", r); }
  pa68_whole_give('z'); r = pa68_whole_write(fd); expect(r == EBADF, "a descriptor that is not open answers another number than EBADF", r);
  /* a file that may not grow beyond sixteen bytes, and one that may not grow at all */
  static const long limits[] = { 16, 0 };
  struct rlimit as_it_was; getrlimit(RLIMIT_FSIZE, &as_it_was);
  for (int k = 0; k < 2; k++) {
    struct rlimit lim = { (rlim_t) limits[k], as_it_was.rlim_max }; setrlimit(RLIMIT_FSIZE, &lim);   /* (the soft limit: what this program says at its end may be written to a file) */
    for (int held = 0; held < 2; held++) {   /* the caller does not hold the signal back; the caller does */
      sigset_t one, before; sigemptyset(&one); sigaddset(&one, SIGXFSZ);
      if (held) sigprocmask(SIG_BLOCK, &one, &before);
      snprintf(name, sizeof name, "%s/limited%d%d", dir, k, held);
      fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644);
      for (int i = 0; i < 100; i++) pa68_whole_give('a' + i % 26);
      r = pa68_whole_write(fd); close(fd);   /* (without the care for the signal this program ends here, by the signal) */
      expect(r == EFBIG, "a file that may not grow answers another number than EFBIG", r);
      expect(size_of(name) == limits[k], "the file has other bytes than the limit lets through", size_of(name));
      expect(held_back() == held, held ? "the caller's hold on the signal is gone behind the write" : "the signal is held back behind the write, and was not before", held_back());
      expect(pending() == held, held ? "the signal that came while the caller held it back is not left to the caller" : "the signal is left pending behind the write", pending());
      if (held) { struct timespec at_once = { 0, 0 }; sigtimedwait(&one, NULL, &at_once); sigprocmask(SIG_SETMASK, &before, NULL); }
    }
  }
  setrlimit(RLIMIT_FSIZE, &as_it_was);
  /* (X114) a size of 0: as many bytes as there are */
  static const long lengths[] = { 0, 1, 65535, 65536, 65537, 200000 };
  for (size_t k = 0; k < sizeof lengths / sizeof lengths[0]; k++) {
    long len = lengths[k], wrong = -1;
    snprintf(name, sizeof name, "%s/sized%ld", dir, len);
    fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    for (long i = 0; i < len; i++) { char c = (char) ('a' + (i * 7 + i / 26) % 26); if (write(fd, &c, 1) != 1) break; }
    close(fd); fd = open(name, O_RDONLY);
    r = pa68_whole_take(fd, 0);
    expect(r == len, "a file read with the size 0 gives another number of bytes than it has", r);
    if (r == len) {
      for (long i = 0; i < len && wrong < 0; i++) if (pa68_whole_code(i) != 'a' + (i * 7 + i / 26) % 26) wrong = i;
      expect(wrong < 0, "a byte of a file read with the size 0 is another than in the file", wrong);
      pa68_whole_drop(0);
    }
    expect(lseek(fd, 0, SEEK_CUR) == 0, "the position of a descriptor read with the size 0 has moved", (long) lseek(fd, 0, SEEK_CUR));
    r = pa68_whole_take(fd, 10);
    expect(r == (len < 10 ? len : 10), "a size given does not bound the block any more", r);
    if (r >= 0) pa68_whole_drop(0);
    close(fd);
  }
  /* (X219) a text beyond ASCII decoded: a character of two bytes, C3 broken by an A, a sequence cut short at the end */
  snprintf(name, sizeof name, "%s/beyond", dir);
  fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644);
  if (write(fd, "a\xc3\xa9" "b\xc3" "A\xe2\x82", 8) != 8) expect(0, "the file of a byte beyond ASCII is not written", 0);
  close(fd); fd = open(name, O_RDONLY);
  r = pa68_whole_take(fd, 0); close(fd);
  {
    static const long want[] = { 'a', 0xe9, 'b', 0xfffd, 'A', 0xfffd };
    long wrong = -1;
    for (long i = 0; i < r && i < 6 && wrong < 0; i++) if (pa68_whole_code(i) != want[i]) wrong = i;
    expect(r == 6 && wrong < 0, "a text beyond ASCII is not decoded by maximal subparts (its length, else the first wrong place)", r == 6 ? wrong : r);
    if (r >= 0) pa68_whole_drop(0);
  }
  int p[2];
  if (pipe(p) == 0) {
    if (write(p[1], "ab\xe2\x82", 4) != 4) expect(0, "the pipe takes nothing", 0);
    close(p[1]);
    r = pa68_whole_take(p[0], 0);
    expect(r == 3 && pa68_whole_code(0) == 'a' && pa68_whole_code(2) == 0xfffd, "a pipe read with the size 0 is not read to its end and decoded", r);
    if (r >= 0) pa68_whole_drop(0);
    expect(pa68_whole_directory(p[0]) == 0, "a pipe is taken for a directory", 1);
    close(p[0]);
  }
  /* (X219) a little at a time, from a file (which moves back) and from a pipe (which keeps the byte) */
  for (int way = 0; way < 2; way++) {
    int q[2];
    if (way == 0) {
      snprintf(name, sizeof name, "%s/little", dir);
      fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0644);
      if (write(fd, "\xc3" "A\xe2\x82\nB\xf0", 7) != 7) expect(0, "the file read a little at a time is not written", 0);
      close(fd); fd = open(name, O_RDONLY);
    } else {
      if (pipe(q) != 0) break;
      if (write(q[1], "\xc3" "A\xe2\x82\nB\xf0", 7) != 7) expect(0, "the pipe read a little at a time takes nothing", 0);
      close(q[1]); fd = q[0];
    }
    const char *from = way == 0 ? "a file" : "a pipe";
    char m[200];
    long c1 = pa68_whole_getc(fd), c2 = pa68_whole_getc(fd);
    snprintf(m, sizeof m, "%s: C3 and the A that broke it are not U+FFFD and A", from);
    expect(c1 == 0xfffd && c2 == 'A', m, c1 * 1000000 + c2);
    r = pa68_whole_gets(fd, 0);
    snprintf(m, sizeof m, "%s: the line E2 82 newline is not U+FFFD and the newline", from);
    expect(r == 2 && pa68_whole_code(0) == 0xfffd && pa68_whole_code(1) == '\n', m, r);
    if (r >= 0) pa68_whole_drop(0);
    r = pa68_whole_gets(fd, 5);
    snprintf(m, sizeof m, "%s: five characters asked for at the end are not B and U+FFFD", from);
    expect(r == 2 && pa68_whole_code(0) == 'B' && pa68_whole_code(1) == 0xfffd, m, r);
    if (r >= 0) pa68_whole_drop(0);
    long c3 = pa68_whole_getc(fd), last = pa68_whole_gets(fd, 0);
    pa68_whole_drop(0);
    snprintf(m, sizeof m, "%s: at the end something more is read", from);
    expect(c3 == -1 && last == 0, m, c3);
    close(fd);
  }
  if (pipe(p) == 0) {
    if (write(p[1], "\xc3" "A", 2) != 2) expect(0, "the pipe of the kept byte takes nothing", 0);
    close(p[1]);
    r = pa68_whole_getc(p[0]);
    pa68_whole_forget(p[0]);
    long after = pa68_whole_getc(p[0]);
    expect(r == 0xfffd && after == -1, "a byte kept by a pipe is not forgotten at its close", after);
    close(p[0]);
  }
  /* (X114) whether a descriptor is a directory */
  fd = open(dir, O_RDONLY);
  expect(pa68_whole_directory(fd) == 1, "a directory is not taken for one", pa68_whole_directory(fd));
  close(fd);
  snprintf(name, sizeof name, "%s/sized1", dir); fd = open(name, O_RDONLY);
  expect(pa68_whole_directory(fd) == 0, "a file is taken for a directory", 1);
  close(fd);
  expect(pa68_whole_directory(fd) == 0, "a descriptor that is not open is taken for a directory", 1);
  printf("wholefile: %d questions to the block that a text is written from, %d findings\n", asked, findings);
  return findings ? 1 : 0;
}
