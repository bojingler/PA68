#!/usr/bin/env python3
"""The values tests/gc/loops.a68 prints, computed apart from any engine: loops.py > tests/gc/loops.out"""
q = 1000000007
def weigh(i, n):
    s = i
    for k in range(1, n + 1): s = (s * 31 + k) % q
    return s
def fold(r):
    s = 0
    for x in r: s = (s * 7 + x) % q
    return s
short = 0
for rnd in range(1, 2001): short = (short + fold([weigh(rnd + i, 4) for i in range(1, 41)])) % q
print("short", short)
long = 0
for rnd in range(1, 21): long = (long + fold([weigh(rnd + i, 300) for i in range(1, 3001)])) % q
print("long", long)
print("late", fold([weigh(i, 2 if i < 200 else 20000) for i in range(1, 601)]))
few = fold([weigh(i, 400000) for i in range(1, 4)]); one = fold([weigh(1, 100)])
print("few", (few + one + 0) % q)
outer = fold([fold([weigh(i * 100 + j, 300) for j in range(1, 51)]) for i in range(1, 65)])
by = fold([weigh(i, 200) for i in range(10, 1001, 3)])
down = fold([weigh(i, 200) for i in range(500, 0, -2)])
print("nested", (outer + by + down) % q)
