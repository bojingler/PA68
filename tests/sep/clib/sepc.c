/* (M3) the C library of tests/sep/clib: a sum over a row lent by its elements, their number and their stride */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
int64_t sepc_sum(const int64_t *e, size_t n, ptrdiff_t stride) {
  int64_t s = 0;
  for (size_t i = 0; i < n; i++) s += e[i * stride];
  return s;
}
/* (X271) what the module publicizes: a function that writes the byte 2 into truth values; one that stains the seven bytes behind the first
   field of a structure and one that counts those that are not zero, each for n structures; an object; a word that is read once; a
   function that says what its routine yields at the second call */
struct sepc_padded { int8_t a; int64_t b; };
void sepc_twos(unsigned char *p, int64_t n) { memset(p, 2, (size_t)n); }
void sepc_stain(struct sepc_padded *p, int64_t n) { for (int64_t i = 0; i < n; i++) memset((char *)&p[i] + 1, 0xA5, 7); }
int64_t sepc_left(const struct sepc_padded *p, int64_t n) {
  int64_t k = 0; const unsigned char *q = (const unsigned char *)p;
  for (int64_t i = 0; i < n; i++) for (int j = 1; j < 8; j++) k += q[16 * i + j] != 0;
  return k;
}
struct sepc_padded sepc_pair;
int64_t sepc_pair_left(void) { return sepc_left(&sepc_pair, 1); }
int64_t sepc_word = 40;
int64_t sepc_second(int64_t (*f)(int64_t)) { f(1); char s[] = "second 0\n"; s[7] = (char)('0' + f(2)); if (write(1, s, 9) < 0) { } return 0; }
int64_t sepc_twice(int64_t x) { return 2 * x; }
