/* waited.c (tests/tools/coexec-check.py): how long the threads of this process have stood ready without a processor, in
   ns, by the system's account of each (/proc/self/task/T/schedstat, the second number).  A program that times something
   asks before and behind it: what grew between the two is time that belongs to the machine and not to the program. */
#include <dirent.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

long pa68_waited(void) {
  DIR *d = opendir("/proc/self/task"); long sum = 0; struct dirent *e;
  if (!d) return -1;
  while ((e = readdir(d))) {
    char name[300], text[100]; if (e->d_name[0] == '.') continue;
    snprintf(name, sizeof name, "/proc/self/task/%s/schedstat", e->d_name);
    int fd = open(name, O_RDONLY | O_CLOEXEC); if (fd < 0) continue;   /* (a thread that has ended) */
    ssize_t n = read(fd, text, sizeof text - 1); close(fd); if (n <= 0) continue;
    char *at; text[n] = 0; strtol(text, &at, 10); sum += strtol(at, NULL, 10);
  }
  closedir(d); return sum;
}
