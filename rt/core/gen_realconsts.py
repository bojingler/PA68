#!/usr/bin/env python3
"""Writes the constants of REALMATH's slow path into rt/core/realmath.a68 (X96).

The module decides the hard cases of the mathematical routines in fixed-point arithmetic of 400 bits and reduces
the arguments of the trigonometric ones with pi to 1400 bits.  It needs three numbers for that, each the sum of a
series over the naturals in numbers of any size:

  pi_big       (16 arctan (1 / 5) - 4 arctan (1 / 239)) 2^1400     Machin's formula
  artanh3_big  artanh (1 / 3) 2^408                                ln 2 = 2 artanh (1 / 3)
  artanh9_big  artanh (1 / 9) 2^408                                ln 10 = 3 ln 2 + 2 artanh (1 / 9)

Until X96 the module summed the series when it was elaborated: at the start of every program, a millisecond of
big arithmetic for numbers that never change (half of what a start cost).  They are written out now, as the rows
of their 15-bit limbs (BIGNUM's, least significant first), between two marks in the module's text.

The values are those the module's own series gave, to the last bit, so that no result of the slow path moves:
eight guard bits, every term a quotient rounded down (first by q twice, then by 2k + 1), the positive and the
negative terms of the alternating series summed apart, the guard bits dropped at the end.  This script is that
series in Python's integers; a change of the series here changes results of the mathematical routines.  That the
numbers are pi and the logarithms is asked by tests/tools/realconsts-check.py with other formulas.

Usage: gen_realconsts.py MODULE            rewrites the text between the marks (make realconsts)
       gen_realconsts.py --check MODULE    fails when the text between the marks is not what this script writes
                                           (make check-generated)"""
import sys

LIMB = 15; PI_BITS = 1400; FX_BITS = 400
BEGIN = "  # ---- the constants of the slow path: sums of series over the naturals, written out by rt/core/gen_realconsts.py ---- #\n"
END = "  # ---- the end of the constants that rt/core/gen_realconsts.py writes ---- #\n"

def atan_recip(q, bits):
    """arctan (1 / q) 2^bits for q > 1: the alternating series, positive and negative parts apart"""
    t = (1 << (bits + 8)) // q; pos, negs, k = t, 0, 1
    while True:
        t = t // q // q
        if t == 0: break
        term = t // (2 * k + 1)
        if k % 2: negs += term
        else: pos += term
        k += 1
    return (pos - negs) >> 8

def artanh_recip(q, bits):
    """artanh (1 / q) 2^bits: the sum of 2^bits / ((2k + 1) q^(2k + 1))"""
    t = (1 << (bits + 8)) // q; total, k = t, 1
    while True:
        t = t // q // q
        if t == 0: break
        total += t // (2 * k + 1); k += 1
    return total >> 8

def limbs(v):
    out = []
    while v: out.append(v & ((1 << LIMB) - 1)); v >>= LIMB
    return out or [0]

def row(name, v, what):
    ls = limbs(v); lines = []
    for i in range(0, len(ls), 16): lines.append("     " + ", ".join("%5d" % l for l in ls[i:i + 16]))
    return "  Big %s = big_of_limbs ((   # %s: %d limbs #\n%s));\n" % (name, what, len(ls), ",\n".join(lines))

def section():
    pi = (atan_recip(5, PI_BITS) << 4) - (atan_recip(239, PI_BITS) << 2)
    return (BEGIN +
            "  # (each number is what the series of this module gave until X96, to the last bit: do not edit, run make realconsts) #\n"
            "  INT pi_bits = %d;\n" % PI_BITS +
            "  PROC big_of_limbs = ([] INT l) Big: (ELEMS l, HEAP [1 : ELEMS l] INT := l);   # the limbs least significant first #\n" +
            row("pi_big", pi, "(16 arctan (1 / 5) - 4 arctan (1 / 239)) 2^pi_bits, Machin's formula") +
            row("artanh3_big", artanh_recip(3, FX_BITS + 8), "artanh (1 / 3) 2^(fx_bits + 8)") +
            row("artanh9_big", artanh_recip(9, FX_BITS + 8), "artanh (1 / 9) 2^(fx_bits + 8)") +
            END)

def main():
    args = sys.argv[1:]; check = args[:1] == ["--check"]
    if check: args = args[1:]
    if len(args) != 1: sys.exit(__doc__.split("Usage:")[1].strip())
    text = open(args[0]).read()
    if text.count(BEGIN) != 1 or text.count(END) != 1: sys.exit("gen_realconsts: %s has not the two marks, once each" % args[0])
    i = text.index(BEGIN); j = text.index(END) + len(END)
    if check:
        if text[i:j] != section(): sys.exit("gen_realconsts: the constants in %s are not what this script writes, run make realconsts" % args[0])
        print("gen_realconsts: the constants in %s are current" % args[0]); return
    open(args[0], "w").write(text[:i] + section() + text[j:])
    print("gen_realconsts: %s written" % args[0])

if __name__ == "__main__":
    main()
