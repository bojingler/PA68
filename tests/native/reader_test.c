/* reader_test.c - the reader of the system layer against the system layer alone (rt/sys/src/lib.rs pa68_sys_get, X151;
   doc/transput/streams.md, "When a file is read").  What a program sees of the reader is tried by
   tests/run/files_anew.a68, files_flags.a68 and tests/tools/pipes-check.py; what the reader answers its one caller
   (rt/c/pa68rt.h pa_fd_take) is tried here, case by case, where a program cannot steer it:

   1. a line, the next line, the end; a line longer than the caller's room: its length and nothing taken, then the line
      with room for it (the reader does not read again for it); characters counted in UTF-8, four sizes of them;
   2. a pipe: where the reader would have to read and the caller has not said that it may wait, -2 and nothing taken;
      a line whose end comes later; a character whose bytes come in two writes (the reader waits for the rest);
   3. a file made anew through another descriptor (an open that truncates), and one written over through another
      descriptor without truncation: the reader gives up what it read ahead and reads the file as it is at its place;
   4. one descriptor read and written: a write lands where the reading had got to (not where the reader had read
      ahead), and a read after it follows what was written; a seek starts from the program's place;
   5. the modes of the GNU layer's fopen: 3 reads and writes, 4 writes from the start without truncating, 5 is what
      the permissions allow (a file that may only be read: reading; one that may only be written: writing; the error
      number of the way not taken stays), 6 neither reads nor writes, 8 more truncates, also with 0; no mode makes a
      file; a write to a descriptor not open for writing fails at once (9);
   6. a named pipe read and written through one descriptor: what its reader holds is never given up (the bytes have
      been taken from the pipe), not for a write and not for a seek, which the system refuses;
   7. a descriptor closed behind the layer's back (the C library's close) and a file opened under its number: the
      new descriptor has nothing of the old one's reader;
   8. an answer belongs to the call that asked for it: a line longer than the room, then a call for one character with
      a small room receives one character (not the line: the reader once handed the next caller what it had found for
      the last, beyond its room and its count, which smashed the stack of fgetc), from a pipe and from a file;
   9. bytes that are no UTF-8: each maximal subpart of an ill-formed sequence is one character, and it never takes the
      well-formed bytes behind it (a byte of Latin-1 before a letter, a sequence cut short, a byte that begins nothing,
      a continuation byte alone, a surrogate, a sequence the end of the file cuts);
  10. two descriptors of one named pipe: what one has read ahead is there for the other (one window for the pipe);
  11. a write through another descriptor gives up what a reader holds ahead only where it touches it: bytes changed
      behind the layer's back inside the window stay as they were read where the write lies before the window;
  12. a seek before the start is refused (22) and the place stays; so is a whence of none of the three;
  13. a seek gives up what the reader holds ahead, and the window read behind it is where the file is: a write through
      another descriptor into it gives it up (the reader asks its place again where its window is empty).
   Run as a user that the permissions bind (as root the cases of 5 with permissions are not tried, and it says so). */
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

extern int64_t pa68_sys_get(int32_t fd, int64_t n, uint8_t *buf, size_t cap, int32_t may_wait);
extern int32_t pa68_sys_open(const uint8_t *path, size_t len, int32_t mode);
extern int32_t pa68_sys_close(int32_t fd);
extern int64_t pa68_sys_write(int32_t fd, const uint8_t *p, size_t n);
extern int64_t pa68_sys_seek(int32_t fd, int64_t off, int32_t whence);
extern int32_t pa68_sys_errno(void);
extern void pa68_sys_flush_all(void);

static int bad = 0;
static void expect(int ok, const char *what) { if (!ok) { fprintf(stderr, "reader_test FAIL: %s\n", what); bad++; } }
static char dir[4096];
static const char *path_of(const char *name) { static char p[4200]; snprintf(p, sizeof p, "%s/%s", dir, name); return p; }
static void put_file(const char *name, const char *text) { FILE *f = fopen(path_of(name), "w"); fputs(text, f); fclose(f); }
static char *file_text(const char *name) { static char t[4096]; FILE *f = fopen(path_of(name), "r"); size_t n = fread(t, 1, sizeof t - 1, f); t[n] = 0; fclose(f); return t; }
static int32_t open_mode(const char *name, int32_t mode) { const char *p = path_of(name); return pa68_sys_open((const uint8_t *)p, strlen(p), mode); }
/* the next piece as a C string, -1, -2 or the length that did not fit: into got */
static int64_t take(int32_t fd, int64_t n, size_t cap, int may_wait, char *got) {
  uint8_t b[4096]; int64_t k = pa68_sys_get(fd, n, b, cap, may_wait);
  if (k >= 0 && (size_t)k <= cap) { memcpy(got, b, (size_t)k); got[k] = 0; } else got[0] = 0;
  return k;
}
static int64_t say(int32_t fd, const char *s) { return pa68_sys_write(fd, (const uint8_t *)s, strlen(s)); }

struct later { int fd; const char *text; int ms; };
static void *write_later(void *p) { struct later *l = p; usleep(l->ms * 1000); if (write(l->fd, l->text, strlen(l->text)) < 0) perror("write"); close(l->fd); return NULL; }

int main(void) {
  char got[4096];
  const char *t = getenv("TMPDIR"); snprintf(dir, sizeof dir, "%s/reader_test.XXXXXX", t && *t ? t : "/tmp");
  if (!mkdtemp(dir)) { perror("mkdtemp"); return 1; }

  /* 1 */
  put_file("a.txt", "abc\ndef\n");
  int32_t fd = open_mode("a.txt", 0);
  expect(take(fd, 0, 64, 0, got) == 4 && strcmp(got, "abc\n") == 0, "1: the first line");
  expect(take(fd, 0, 64, 0, got) == 4 && strcmp(got, "def\n") == 0, "1: the second line");
  expect(take(fd, 0, 64, 0, got) == 0, "1: the end");
  pa68_sys_close(fd);
  char longline[200]; memset(longline, 'x', 100); longline[100] = '\n'; strcpy(longline + 101, "short\n");
  put_file("b.txt", longline);
  fd = open_mode("b.txt", 0);
  expect(take(fd, 0, 10, 0, got) == 101, "1: a line longer than the room: its length");
  expect(take(fd, 0, 200, 0, got) == 101 && got[0] == 'x' && got[100] == '\n', "1: then the line itself");
  expect(take(fd, 0, 64, 0, got) == 6 && strcmp(got, "short\n") == 0, "1: and the next");
  pa68_sys_close(fd);
  put_file("c.txt", "a\xc3\xa9\xe2\x82\xac\xf0\x9f\x98\x80" "b\n");
  fd = open_mode("c.txt", 0);
  expect(take(fd, 3, 64, 0, got) == 6 && strcmp(got, "a\xc3\xa9\xe2\x82\xac") == 0, "1: three characters of one, two and three bytes");
  expect(take(fd, 2, 64, 0, got) == 5 && strcmp(got, "\xf0\x9f\x98\x80" "b") == 0, "1: two characters of four and one bytes");
  pa68_sys_close(fd);

  /* 2 */
  int p[2]; if (pipe(p) != 0) { perror("pipe"); return 1; }
  if (write(p[1], "ab", 2) != 2) perror("write");
  expect(take(p[0], 0, 64, 0, got) == -2, "2: a pipe that has no line yet: -2 where the caller may not wait");
  struct later l1 = { p[1], "c\nrest", 50 }; pthread_t th; pthread_create(&th, NULL, write_later, &l1);
  expect(take(p[0], 0, 64, 1, got) == 4 && strcmp(got, "abc\n") == 0, "2: the line when its end has come");
  expect(take(p[0], 0, 64, 0, got) == -2, "2: what the window holds has no end of a line: -2 (only a read can tell the end)");
  pthread_join(th, NULL);
  expect(take(p[0], 0, 64, 1, got) == 4 && strcmp(got, "rest") == 0, "2: what the window holds, at the end of the pipe");
  expect(take(p[0], 0, 64, 1, got) == 0, "2: the end of the pipe");
  close(p[0]);
  if (pipe(p) != 0) { perror("pipe"); return 1; }
  if (write(p[1], "\xe2\x82", 2) != 2) perror("write");
  struct later l2 = { p[1], "\xac\n", 50 }; pthread_create(&th, NULL, write_later, &l2);
  expect(take(p[0], 1, 64, 1, got) == 3 && strcmp(got, "\xe2\x82\xac") == 0, "2: a character whose bytes come in two writes");
  pthread_join(th, NULL); close(p[0]);

  /* 3 */
  put_file("d.txt", "old1\nold2\nold3\n");
  fd = open_mode("d.txt", 0);
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "old1\n") == 0, "3: the first line (the rest read ahead)");
  int32_t w = open_mode("d.txt", 1);
  say(w, "NEW1\nNEW2\nNEW3\n"); pa68_sys_close(w);
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "NEW2\n") == 0, "3: the file made anew, as it is at the place");
  w = open_mode("d.txt", 4);
  say(w, "AAAA\nBBBB\nCCCC");
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "CCCC\n") == 0, "3: written over without truncation through another descriptor (its unfinished line written out first; the old last byte stays)");
  pa68_sys_close(w); pa68_sys_close(fd);

  /* 4 */
  put_file("e.txt", "line1\nline2\nline3\n");
  int32_t rw = open_mode("e.txt", 3);
  expect(take(rw, 0, 64, 0, got) == 6 && strcmp(got, "line1\n") == 0, "4: read and written: the first line");
  expect(pa68_sys_seek(rw, 0, 1) == 6, "4: the place is the program's, not the reader's");
  say(rw, "XY");
  expect(take(rw, 0, 64, 0, got) == 4 && strcmp(got, "ne2\n") == 0, "4: after a write, what follows it");
  expect(pa68_sys_seek(rw, -4, 1) == 8 && take(rw, 0, 64, 0, got) == 4 && strcmp(got, "ne2\n") == 0, "4: a seek from the program's place");
  pa68_sys_close(rw);
  expect(strcmp(file_text("e.txt"), "line1\nXYne2\nline3\n") == 0, "4: the write landed where the reading had got to");

  /* 5 */
  put_file("f.txt", "abcdef\n");
  w = open_mode("f.txt", 4); say(w, "XY"); pa68_sys_close(w);
  expect(strcmp(file_text("f.txt"), "XYcdef\n") == 0, "5: mode 4 writes from the start, the file not made empty");
  w = open_mode("f.txt", 8); expect(w >= 0, "5: mode 0 and 8 opens"); pa68_sys_close(w);
  expect(strcmp(file_text("f.txt"), "") == 0, "5: mode 0 and 8 makes the file empty");
  put_file("f.txt", "abcdef\n");
  w = open_mode("f.txt", 4 + 8); say(w, "T"); pa68_sys_close(w);
  expect(strcmp(file_text("f.txt"), "T") == 0, "5: mode 4 and 8");
  expect(open_mode("missing.txt", 3) < 0 && pa68_sys_errno() == 2, "5: mode 3 makes no file");
  expect(open_mode("missing.txt", 5) < 0 && pa68_sys_errno() == 2, "5: mode 5 makes no file");
  expect(open_mode("missing.txt", 6) < 0 && pa68_sys_errno() == 2, "5: mode 6 makes no file");
  int32_t nr = open_mode("f.txt", 6);
  expect(nr >= 0 && take(nr, 0, 64, 0, got) == -1 && pa68_sys_errno() == 9 && say(nr, "N") == -1 && pa68_sys_errno() == 9,
         "5: mode 6 opens a descriptor that neither reads nor writes");
  pa68_sys_close(nr);
  int32_t r = open_mode("f.txt", 0);
  expect(say(r, "W") == -1 && pa68_sys_errno() == 9, "5: a write to a descriptor not open for writing fails at once");
  pa68_sys_close(r);
  if (geteuid() == 0) fprintf(stderr, "reader_test: run as root, the permissions do not bind: mode 5 with permissions is not tried\n");
  else {
    put_file("g.txt", "only read\n"); chmod(path_of("g.txt"), 0444);
    r = open_mode("g.txt", 5);
    expect(r >= 0 && pa68_sys_errno() == 13, "5: mode 5 on a file that may only be read: the refusal of both stays as the error number");
    expect(r >= 0 && take(r, 0, 64, 0, got) == 10 && say(r, "x") == -1, "5: mode 5 on a file that may only be read: reading");
    pa68_sys_close(r);
    put_file("h.txt", "only write\n"); chmod(path_of("h.txt"), 0222);
    w = open_mode("h.txt", 5);
    expect(w >= 0 && take(w, 0, 64, 0, got) == -1 && say(w, "Z") == 1, "5: mode 5 on a file that may only be written: writing");
    pa68_sys_close(w); chmod(path_of("h.txt"), 0644);
    expect(strcmp(file_text("h.txt"), "Znly write\n") == 0, "5: and it is written from its start");
    chmod(path_of("g.txt"), 0644);
  }
  put_file("i.txt", "kept\n");
  w = open_mode("i.txt", 5); say(w, "K"); pa68_sys_close(w);
  expect(strcmp(file_text("i.txt"), "Kept\n") == 0, "5: mode 5 where the permissions allow both: reading and writing");

  /* 6 */
  if (mkfifo(path_of("fifo"), 0644) != 0) { perror("mkfifo"); return 1; }
  int32_t ff = open_mode("fifo", 3);   /* (read and written: the open does not wait for another end) */
  say(ff, "a\nb\n");
  expect(take(ff, 0, 64, 1, got) == 2 && strcmp(got, "a\n") == 0, "6: a named pipe read and written through one descriptor: what it was written");
  expect(pa68_sys_seek(ff, 0, 1) == -1 && pa68_sys_errno() == 29, "6: a seek of a pipe is refused by the system");
  say(ff, "c\n");
  expect(take(ff, 0, 64, 1, got) == 2 && strcmp(got, "b\n") == 0, "6: the bytes a pipe's reader holds are not given up for a write or a seek");
  expect(take(ff, 0, 64, 1, got) == 2 && strcmp(got, "c\n") == 0, "6: and what was written later follows them");
  pa68_sys_close(ff);

  /* 7 */
  put_file("j.txt", "first\nsecond\n"); put_file("k.txt", "other\n");
  int32_t a = open_mode("j.txt", 0);
  expect(take(a, 0, 64, 0, got) == 6 && strcmp(got, "first\n") == 0, "7: a line (the rest read ahead)");
  close(a);   /* the C library's: the layer is not told */
  int32_t b = open_mode("k.txt", 0);
  expect(b == a && take(b, 0, 64, 0, got) == 6 && strcmp(got, "other\n") == 0, "7: a file opened under the number of one closed behind the layer: nothing of the old reader");
  pa68_sys_close(b);

  /* 8 */
  if (pipe(p) != 0) { perror("pipe"); return 1; }
  if (write(p[1], longline, 101) != 101 || write(p[1], "yz\n", 3) != 3) perror("write");
  expect(take(p[0], 0, 16, 1, got) == 101, "8: a pipe: a line longer than the room: its length");
  expect(take(p[0], 1, 8, 1, got) == 1 && strcmp(got, "x") == 0, "8: a pipe: then one character with a small room: one character");
  expect(take(p[0], 0, 4096, 1, got) == 100 && got[98] == 'x' && got[99] == '\n', "8: a pipe: then the rest of the line");
  expect(take(p[0], 0, 4096, 1, got) == 3 && strcmp(got, "yz\n") == 0, "8: a pipe: then the next line");
  close(p[0]); close(p[1]);
  fd = open_mode("b.txt", 0);
  expect(take(fd, 0, 10, 0, got) == 101, "8: a file: a line longer than the room: its length");
  expect(take(fd, 2, 8, 0, got) == 2 && strcmp(got, "xx") == 0, "8: a file: then two characters: two characters");
  expect(take(fd, 0, 10, 0, got) == 99, "8: a file: the rest of the line, longer than the room: its length");
  expect(take(fd, 0, 10, 0, got) == 99, "8: a file: asked the same, its length again");
  expect(take(fd, 0, 200, 0, got) == 99 && got[97] == 'x' && got[98] == '\n', "8: a file: then with room for it, the line");
  pa68_sys_close(fd);

  /* 9 */
  put_file("l.txt", "\xe9t\n\xe2\x82" "A\xc0\xaf\xed\xa0\x80\x80" "B\xf0\x9f\x98");
  fd = open_mode("l.txt", 0);
  expect(take(fd, 1, 64, 0, got) == 1 && strcmp(got, "\xe9") == 0, "9: a byte of Latin-1 before a letter is one character");
  expect(take(fd, 2, 64, 0, got) == 2 && strcmp(got, "t\n") == 0, "9: and the letter behind it is its own");
  expect(take(fd, 1, 64, 0, got) == 2 && strcmp(got, "\xe2\x82") == 0, "9: a sequence cut short is one character");
  expect(take(fd, 1, 64, 0, got) == 1 && strcmp(got, "A") == 0, "9: and the byte that cut it is the next");
  expect(take(fd, 2, 64, 0, got) == 2 && strcmp(got, "\xc0\xaf") == 0, "9: a byte that begins nothing and a continuation byte: two characters");
  expect(take(fd, 3, 64, 0, got) == 3 && strcmp(got, "\xed\xa0\x80") == 0, "9: a surrogate: three characters");
  expect(take(fd, 2, 64, 0, got) == 2 && strcmp(got, "\x80" "B") == 0, "9: a continuation byte alone, then a letter");
  expect(take(fd, 2, 64, 0, got) == 3 && strcmp(got, "\xf0\x9f\x98") == 0, "9: a sequence the end cuts is one character, and the end");
  pa68_sys_close(fd);

  /* 10 */
  if (mkfifo(path_of("fifo2"), 0644) != 0) { perror("mkfifo"); return 1; }
  int32_t f1 = open_mode("fifo2", 3), f2 = open_mode("fifo2", 0);
  say(f1, "one\ntwo\n");
  expect(take(f1, 0, 64, 1, got) == 4 && strcmp(got, "one\n") == 0, "10: one descriptor of a named pipe: a line (the next read ahead)");
  expect(take(f2, 0, 64, 0, got) == 4 && strcmp(got, "two\n") == 0, "10: the other descriptor: the line the first read ahead, without a read");
  pa68_sys_close(f2); pa68_sys_close(f1);

  /* 11 */
  put_file("m.txt", "head\nkeep\nrest\n");
  fd = open_mode("m.txt", 0);
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "head\n") == 0, "11: a line (the rest read ahead)");
  int32_t sly = open(path_of("m.txt"), O_WRONLY); if (pwrite(sly, "KEEP", 4, 5) != 4) perror("pwrite"); close(sly);   /* behind the layer's back */
  w = open_mode("m.txt", 4); say(w, "HE"); pa68_sys_flush_all();   /* through the layer, before the window */
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "keep\n") == 0, "11: a write before the window leaves it as it was read");
  say(w, "AD\nKEEP\nREST"); pa68_sys_flush_all();   /* through the layer, into the window */
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "REST\n") == 0, "11: a write into the window gives it up");
  pa68_sys_close(w); pa68_sys_close(fd);

  /* 12 */
  fd = open_mode("m.txt", 0);
  expect(take(fd, 0, 64, 0, got) == 5, "12: a line");
  expect(pa68_sys_seek(fd, -3, 0) == -1 && pa68_sys_errno() == 22, "12: a seek before the start is refused");
  expect(pa68_sys_seek(fd, 0, 7) == -1 && pa68_sys_errno() == 22, "12: so is a whence of none of the three");
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "KEEP\n") == 0, "12: and the place stays");
  pa68_sys_close(fd);

  /* 13 */
  put_file("n.txt", "head\nkeep\nrest\n");
  fd = open_mode("n.txt", 0);
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "head\n") == 0, "13: a line");
  expect(pa68_sys_seek(fd, 0, 0) == 0 && take(fd, 0, 64, 0, got) == 5 && strcmp(got, "head\n") == 0, "13: a seek to the start, the line again");
  w = open_mode("n.txt", 4); expect(pa68_sys_seek(w, 5, 0) == 5, "13: the writer at the second line");
  say(w, "KEEP"); pa68_sys_flush_all();
  expect(take(fd, 0, 64, 0, got) == 5 && strcmp(got, "KEEP\n") == 0, "13: a write into the window read behind the seek gives it up");
  pa68_sys_close(w); pa68_sys_close(fd);

  pa68_sys_flush_all();
  const char *names[] = { "a.txt", "b.txt", "c.txt", "d.txt", "e.txt", "f.txt", "g.txt", "h.txt", "i.txt", "fifo", "j.txt", "k.txt", "l.txt", "fifo2", "m.txt", "n.txt" };
  for (size_t i = 0; i < sizeof names / sizeof names[0]; i++) unlink(path_of(names[i]));
  rmdir(dir);
  if (bad) { fprintf(stderr, "reader_test: %d cases failed\n", bad); return 1; }
  printf("reader_test: the reader of the system layer: all cases hold\n");
  return 0;
}
