#!/usr/bin/env python3
"""The values tests/gc/longrows.a68 prints, computed apart from any engine (the program is too long for the
reference interpreter): longrows.py > tests/gc/longrows.out"""
n, p, q = 4000000, 1000003, 1000000007
def check(v, lwb=1):   # the sum of v[i] * (i MOD 7 + 1) modulo q, i from lwb
    s = 0
    for k, x in enumerate(v): s = (s + x * ((lwb + k) % 7 + 1)) % q
    return s
a = [i * 7 % p for i in range(1, n + 1)]
c = list(a); print("assign", check(c))
b = list(a); a[0] = -5; print("copy", check(b)); print("changed", check(a))
c[0 : n // 2] = a[n // 2 : n]; print("halves", check(c))
c[1 : n] = c[0 : n - 1]; print("shifted", check(c))
f = c[n // 4 - 1 : 3 * n // 4]; print("flex", check(f) + len(f))      # the flexible name takes the bounds 1 : UPB
d = a[1 : 1500001]; print("shorter", check(d))
m = [[(i * 2001 + j) % p for j in range(1, 2001)] for i in range(1, 2001)]
k = [list(r) for r in m]; k[0 : 1000] = [list(r) for r in m[1000 : 2000]]
s = 0
for i in range(1, 2001): s = (s + k[i - 1][i - 1] * i + k[i - 1][2000 - i]) % q
print("matrix", s)
