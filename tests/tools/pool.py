#!/usr/bin/env python3
"""The values tests/gc/pool.a68 prints, computed apart from any engine: pool.py > tests/gc/pool.out"""
q = 1000000007
def weigh(i):
    s = i
    for k in range(1, 501): s = (s * 31 + k) % q
    return s
def span(lo, hi):
    s = 0
    for i in range(lo, hi + 1): s = (s + weigh(i)) % q
    return s
print("tree", span(1, 40000))          # the pairs add modulo q: any association gives the sum
nested = 0
for i in range(1, 49):
    t = 0
    for j in range(1, 65): t = (t + weigh(i * 1000 + j)) % q
    nested = (nested * 7 + t) % q
print("nested", nested)
got = 0
for i in range(8, 0, -1): got = (got * 3 + span(i * 100, i * 100 + 400)) % q
print("futures", got)
print("await", (span(1, 6000) + span(7000, 9000)) % q)
print("twice", (2 * weigh(77)) % q)
