#!/usr/bin/env python3
"""maps.py: the expected output of tests/simd/maps.a68, worked out apart from every engine (X171).  Python's float is
binary64 with the processor's rounding, and every value of the test is a sum of small dyadic numbers, so the order of the
operations as the program writes them gives the program's bits; fixed (v, 0, 4) is the shortest text with four digits
behind the point (RR 10.3.2.1: no zero before the point, a sign only below zero)."""
def fixed4(v):
    s = "%.4f" % abs(v)
    if s.startswith("0."): s = s[1:]
    return ("-" if v < 0 else "") + s
def total(r, lwb=1):
    s = 0.0
    for k, v in enumerate(r): s = s + (lwb + k) * v
    return s
def itotal(r):
    s = 0
    for k, v in enumerate(r): s = s + (1 + k) * v
    return s
out = []
def show(n, what, v): out.append("%d %s %s" % (n, what, fixed4(v)))
a, b, k = 1.5, 0.25, 3
for n in range(20):
    x = [float(i) for i in range(1, n + 1)]
    y = [a * xi + b for xi in x]
    show(n, "axb", total(y))
    hx = list(x); hy = [h / 4.0 - a for h in hx]
    show(n, "heap", total(hy))
    y = [yi + xi for yi, xi in zip(y, x)]; y = [yi - 0.5 for yi in y]; y = [yi * 2.0 for yi in y]; y = [yi / 4.0 for yi in y]
    show(n, "update", total(y))
    y = [abs(xi - 5.0) + -xi for xi in x]
    show(n, "abs", total(y))
    y = [xi * float(k) + (float(k) - xi) for xi in x]
    show(n, "mixed", total(y))
    for j in range(1, n): x[j] = -x[j] * 0.5                       # off = x[2 : n]
    show(n, "trim", total(x))
    x = [float(i) for i in range(1, n + 1)]
    for i in range(n - 1): x[i + 1] = x[i] * 2.0                   # ahead[i] := x[i] * 2.0, in the order of the turns
    show(n, "cascade", total(x))
    for i in range(n - 1): x[i] = x[i + 1] * 2.0                   # x[i] := ahead[i] * 2.0
    show(n, "behind", total(x))
    x = [float(i) for i in range(1, n + 1)]
    for i in range(n): x[i] = x[i] + 1.0; y[i] = x[i] * 2.0
    show(n, "two", total(x) + total(y))
    y = [yi + 1.0 for yi in y]; x = [xi * 2.0 for xi in x]
    show(n, "names", total(x) + total(y))
    y = [yi + 0.5 * xi for yi, xi in zip(y, x)]
    y = [yi + 0.5 for yi in y]
    for i in range(0, n, 2): y[i] = y[i] + 0.5
    show(n, "routines", total(y))
    m = [[float(i - j) for j in range(1, n + 1)] for i in range(1, 4)]
    for j in range(n): m[1][j] = m[0][j] + m[2][j] * 0.5
    if n > 0:
        for i in range(3): m[i][n - 1] = 0.25
    show(n, "matrix", total(m[1]) + (total([m[i][n - 1] for i in range(3)]) if n > 0 else 0.0))
    acc = 0.0
    for i in range(n): y[i] = x[i] * 2.0; acc = acc + y[i]
    for i in range(0, n, 2): y[i] = y[i] + 1.0
    if n >= 3:
        for i in range(3): m[i][i] = 1.0
    show(n, "more", total(y) + acc + (total([m[i][0] for i in range(3)]) if n >= 3 else 0.0))
    c = [0.0 for i in range(-5, n - 5)]; c = [ci - 2.0 for ci in c]
    show(n, "below", total(c, -5))
    p = list(range(1, n + 1)); q = [pi + pi - i for pi, i in zip(p, range(1, n + 1))]; q = [-qi for qi in q]; q = [qi + 100 for qi in q]; q = [qi - pi for qi, pi in zip(q, p)]
    out.append("%d ints %d" % (n, itotal(q)))
    q = [pi * k for pi in p]
    for i in range(n): y[i] = p[i] * 0.5
    for i in range(1, n): y[i] = y[i - 1]
    y = [xi ** 0.5 for xi in x]
    y = [(xi if xi > 3.0 else 0.0) for xi in x]
    i = 0
    while i < n and x[i] > 2.0: y[i] = 1.0; i += 1
    if n > 0:
        first = y[0]; x = [first + 1.0 for _ in x]
    show(n, "none", total(x) + total(y) + float(itotal(q)))
    fx = [float(i) for i in range(1, n + 1)]; fy = [0.0] * n
    for i in range(n): fy[i] = fx[i] * 0.5; fx[i] = fy[i] * 0.25 + 1.0
    fp = list(range(1, n + 1)); fq = [0] * n
    for i in range(n): fq[i] = fp[i] + 1; fp[i] = fq[i] - 1
    fv = [float(i) for i in range(1, n + 1)]; gv = [0.5] * n
    for i in range(n): fv[i] = gv[i] * 0.5 + fv[i]
    if n > 0:
        for i in range(3): m[i][0] = m[i][0] + 0.5
    for j in range(n): m[1][j] = m[2][j] + 1.0; fy[j] = m[0][j] + fy[j]
    for i in range(n): fv[i] = fv[i] + 0.5 * gv[i]                  # axpy (0.5, gv, fv)
    for i in range(n): fx[i] = fy[i] * 2.0; fy[i] = fx[i] + 0.5     # fz = fx
    v = total(fx) + total(fy) + total(fv) + total(gv) + (total([m[i][0] for i in range(3)]) if n > 0 else 0.0) + total(m[1])
    out.append("%d forward %s %d" % (n, fixed4(v), itotal(fp) + itotal(fq)))
print("\n".join(out))
