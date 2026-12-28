# Reals: what a program can expect

- Every operation on reals gives the same bits on every engine and every machine.
- `+`, `-`, `*` and `/` of two reals round once, to the nearest value of the size. So does nearly every function.
- Nothing is rearranged, also not with `--opt`.

How the engines keep this is in [Reals inside](floating/inside.md); its section
[Conversions](floating/inside.md#conversions) is about reals and their texts.

## The sizes of reals

| Mode | Format |
|---|---|
| `SHORT SHORT SHORT REAL` | FP4 (E2M1), 4 bits |
| `SHORT SHORT REAL` | FP8 (E4M3), 8 bits |
| `SHORT REAL` | IEEE 754 binary32 |
| `REAL` | IEEE 754 binary64 |
| `LONG REAL`, `LONG LONG REAL` | the extended format of the x87, 64 bits of significand |

A `COMPL` of a size has two reals of that size.

## Rounding

### One rule

An operation on two reals rounds to the nearest value, and a tie goes to the even one. Nothing changes this rounding
mode.

### Expressions stay as they are written

- No multiplication is fused with an addition.
- Operands are not regrouped.
- A call of `exp` with a constant gives the same bits as one with a variable.

### Complex numbers

An operation is computed by its formula:

- at the `SHORT` sizes in the format of `REAL`, and then each part is rounded once;
- at the plain size and the `LONG` ones step by step, and every step is rounded. So a part need not be the nearest
  value.

### A real to an integral power

`x ** n` with an integer `n` multiplies by `x` again and again, and every product is rounded. For a negative `n` the
result divides 1.

Where you want the nearest value, write the exponent as a real: `x ** 7.0`.

## Integers among reals

### Widening an integer

An integer that is widened becomes the nearest real of its size.

Only the two smallest sizes have integers beyond the format. Such a one is `F-real-exception` under the check `real`,
and an infinity without it.

### An operator with a real and an integer

At `SHORT`, the plain size, `LONG` and `LONG LONG` the integer is widened first, and then the operation is done. So the
integer has no more precision than the real:

```algol68 program
BEGIN
  REAL sum = 1.0 + 9007199254740993;
  print ((fixed (sum, 0, 0), newline))
END
```
```output
9007199254740992
```

This holds for `+`, `-`, `*`, `/`, the comparisons, `I`, the mixed complex forms and the assigning forms. It holds for
the quotient of two integers too: `9007199254740993 / 1` is the same value.

### The two smallest sizes

There the integer takes part with its exact value, and the result is rounded once:

```algol68 program
BEGIN
  SHORT SHORT REAL direct = SHORT SHORT 0.5 + SHORT SHORT 17;
  SHORT SHORT REAL widened = SHORT SHORT 0.5 + SHORT SHORT REAL (SHORT SHORT 17);
  print ((fixed (direct, 0, 0), " ", fixed (widened, 0, 0), newline))
END
```
```output
18 16
```

## Functions

### Which are correctly rounded

| Functions | Result |
|---|---|
| `sqrt` | correctly rounded at every size |
| `exp`, `ln`, `log`, `sin`, `cos`, `tan`, `arcsin`, `arccos`, `arctan`, `ARG`, `**` with a real exponent | correctly rounded for `REAL`, `SHORT REAL` and `LONG REAL` |
| the same at the two smallest sizes | the result for `REAL`, rounded to the size |
| `**` with an integral exponent | not always the nearest value: every multiplication rounds |

### The one limit

`long sin`, `long cos` and `long tan` of arguments beyond about 2^1300 give the same bits everywhere, but these are not
guaranteed to be the nearest ones.

## From reals to integers

### `ENTIER` and `ROUND`

`ENTIER` is the greatest integer that is not above the real. `ROUND` is the nearest integer, and halves go away from
zero. Both are exact at every size.

```algol68 program
BEGIN
  print ((whole (ENTIER -2.5, 0), " ", whole (ROUND -2.5, 0), " ", whole (ROUND 0.49999999999999994, 0), newline))
END
```
```output
-3 -3 0
```

### Results that no integer holds

- Under the check `overflow` this is `F-integral-overflow`.
- Without the check the result is the low bits of the integer; it is 0 for an infinity and for a value that is no
  number.

## Reals and their texts

### Denotations and reading

A denotation, and a text that is read, become the nearest value of the size.

A denotation whose nearest value is beyond the size is refused:

```algol68 refused E-MODE-139
BEGIN REAL x = 1.79769313486231580793728971405303415079935e308; print (x > 0.0) END
```

### Writing

`whole`, `fixed` and `float` work on the exact decimal digits of the value. They round at the first digit that is left
out, and halves go away from zero.

Infinities and values that are no numbers are written as asterisks. Binary transput writes and reads the bits.

## Real exceptions

### The check `real`

It is on unless you switch it off.

| What happens | Failure |
|---|---|
| a result is an infinity or no number | `F-real-exception` |
| a result of a short size is beyond its format | `F-real-exception` |
| `sqrt` of a negative number, a logarithm of a number that is not positive | `F-real-exception` |
| a division by zero, also by a power that is zero, and zero to a negative power | `F-division-by-zero` |

### What the check looks at

It looks at the result, not at the steps on the way:

- `1e200 ** -2` is 0;
- `(1 I 0) / (1e200 I 1e200)` is a zero.

Of a complex result the real part is checked first. A divisor whose norm is zero is a division by zero.

### Without the check

`--check=no-real`, or the pragmat `PR real exceptions ieee PR` in the program, switches it off. Then infinities and
values that are no numbers go on through the program, as IEEE 754 has them:

- a result beyond its size is an infinity, at the two smallest sizes too;
- a complex division by zero yields what its formula gives.

```algol68 program
PR real exceptions ieee PR
BEGIN
  REAL zero = 0.0;
  REAL inf = 1.0 / zero, nan = zero / zero;
  print ((inf > max_real, " ", nan = nan, " ", whole (SIGN nan, 0), newline))
END
```
```output
T F 0
```

The spelling of the pragmat is provisional. It holds for the whole program.

## Signed zeros

They follow IEEE 754:

- `sin`, `tan`, `arcsin` and `arctan` of `-0` are `-0`;
- an odd power of `-0` has its sign;
- `ARG` tells `-1` with an imaginary part of `-0` (minus pi) from one with 0 (pi).

## NaNs

A *NaN* is a value that is no number. Without the check `real` it goes through the program, and which one comes out is
fixed.

### What a program sees of it

- `=`, `<` and the other comparisons with it are false, and `/=` is true.
- `SIGN` of it is 0.
- `print` writes asterisks.
- Its bits are seen by foreign code and by binary transput only.

### Which NaN comes out

A *quiet* NaN is one whose first bit behind the exponent is set. The other ones are *signalling*.

| Operation | The result |
|---|---|
| of `REAL` or `SHORT REAL`, with a NaN operand | the left NaN operand, else the right one, made quiet |
| of `LONG REAL`, with NaN operands | the processor's rule: a quiet one before a signalling one, the larger significand, then the positive one |
| invalid, without a NaN operand | the default NaN, with the sign set |
| monadic `-`, `ABS`, `+` | only the sign changes |
| a function of a NaN | that NaN, made quiet; of two the left one |
| `1 ** x` and `x ** 0` | 1, also where `x` is a NaN, quiet or signalling |
| `LENG` and `SHORTEN` | the leading bits stay; nothing changes between `LONG REAL` and `LONG LONG REAL` |

FP8 and FP4 have one NaN of each sign.

### Complex numbers with NaNs

- An operation is computed by one formula, and its parts follow the table.
- `I` and `+*` of two reals put the parts together. That is no operation, so a signalling NaN stays one.

## How this is checked

- `make check-fp` folds the bits of many results of every kind into hashes, and compares them on all engines; the `LONG`
  sizes not on the interpreter of the bootstrap stage.
- `make check-fp` also makes powers and arctangents that lie in the middle between two values, or beside it.
- `make check-math` compares the functions with the library MPFR.
- `tests/run/mixed_real_int.a68`, `short_mixed_real.a68` and `mixed_fp8_fp4.a68` hold the rule for integers among reals.
- `tests/run/nan_rule.a68` and `compl_nan_ieee.a68` read the bits of NaNs.

[What each check holds](floating/inside.md#what-each-check-holds) says more.
