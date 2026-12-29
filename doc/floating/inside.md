# Reals inside: how the engines keep the policy

For whoever changes arithmetic, functions, conversions or the check of reals. What a program can expect is in
[Reals](../floating.md). `spec/manifest.md`, sections 2.3, 7 and 9, fixes the policy.

## Arithmetic

### Where an operation is computed

| Size | The compiled engines | The reference interpreter |
|---|---|---|
| FP4, FP8 | binary64, rounded at every constant and store | the same |
| `SHORT REAL` | binary64, then binary32 | the same |
| `REAL` | binary64 | binary64 (`TREAL` of the module `PLATFORM`) |
| `LONG REAL` | the x87 format | its host's `LONG REAL` |

Rounding a binary64 result to binary32 is exact rounding for the arithmetic operations, because binary64 has more than
twice the significand bits.

The formulas of `COMPL` and `LONG COMPL` are computed in the format itself, so every step rounds.

### Where the interpreter's functions come from

The module `PLATFORM` supplies the functions of each format (`treal_exp`, `long_pow` and their kin). At the first stage
they are the C library's, through GNU Algol 68's interface to C. From stage 1 on they are PA/68's own.

### Rounding to the small formats

| Engine | Routine |
|---|---|
| C text | `pa_round_fmt`, for binary32 `pa_fit_f` |
| native text | `pa_x_round_fmt`, `pa_x_fit_f` |
| reference interpreter | `round_fmt` |

### The parts of complex numbers

Each part of a short complex number is rounded once, where the value is made: `pa_round_pair` in the C text, its entry
`pa_x_round_pair` natively, `compl_sized` in the reference interpreter.

Under the check, a part that rounding takes beyond its format is a real overflow in a short real.

The C text reads the parts of an operand in the type the operation computes in: `pa_real` for `COMPL` and the `SHORT`
sizes, `pa_lreal` for `LONG COMPL`.

### Why the interpreter does not use its widest real

The interpreter that PA/68 builds has the x87 format as its `LONG REAL`. A `REAL` operation computed there and rounded
to binary64 would round twice, and the bits are too few for that to be harmless.

So `r_add`, `r_fun` and their kin compute every size below `LONG` in binary64.

### The interpreter of the bootstrap stage

GNU Algol 68 gives it binary64 for `LONG REAL`. It is no reference for the `LONG` sizes (`spec/manifest.md`, section
12). Installations ship the interpreter that PA/68 builds.

## Integers that meet reals

### The rule at the plain and longer sizes

An integer is rounded to the real format of its size before it enters the operation. So is one at `SHORT`: a `SHORT INT`
becomes binary32 before it is taken into binary64.

| Engine | At `SHORT` |
|---|---|
| reference interpreter | `binary32_int`, in integers |
| native text | `cvtsi2ssq` and `cvtss2sd` in `load_real` |
| C text | a cast to `float` in `real_as` and `compl_re` |
| a device's text | `convert_float_rte` |

### The rule at FP8 and FP4

Widening is not total there, so the integer enters the binary64 computation with its exact value, and the result is
rounded once.

The optimiser keeps a widening to these formats where its value is unused, because it may fail.

### Long integers

The reference interpreter widens a `LONG` integer once, from the top, with a sticky bit (`real_of_wide`). Adding its
limbs one by one would round at every step.

### The interpreter that PA/68 builds

Its host's `LONG REAL` holds every `INT` exactly, also those that no `REAL` holds. So it rounds an integer to binary64
before it computes or compares.

## No value-changing rewrites

### The C compiler's flags

The C text and the runtime are compiled with

- `-ffp-contract=off`: no fused multiply-add;
- `-fno-builtin-exp` and the same for the other functions: a call with a constant yields the bits of the run time.

### The native text

It has scalar SSE2 and x87 instructions in source order. It regroups nothing.

## The elementary functions

### One text for all engines

| Module | Formats |
|---|---|
| `REALMATH` (`rt/core/realmath.a68`) | binary64 and binary32; FP8 and FP4 take its binary64 result |
| `REALMATHL` (`rt/core/realmathl.a68`) | the x87 format |

The modules are compiled into the runtime core, and the reference interpreter interprets them. An engine routes to them
and never shortcuts what they decide.

### The entries

| Module | In the runtime core | In the C header |
|---|---|---|
| `REALMATH` | `pa68rt_real...` | `pa_rm_...` |
| `REALMATHL` | `pa68rt_lreal...` | `pa_rml_...` |

### Ziv's strategy

1. A fast path computes in double-double arithmetic: two binary64 words, Dekker's exact products, no fused multiply-add.
2. A test asks whether the error can reach a rounding boundary of the target format.
3. Where it can, a slow path computes in fixed-point arithmetic of 400 bits over the naturals of `BIGNUM`.

The slow path is correct for every argument: the reduction is exact, and the series are Taylor's and that of artanh.

### What the rounding test trusts

The test is as good as the bound it is given. Beside each fast path the module says how near its value lies to the true
one, and adds that up from its operations.

A claim that is false seldom shows in a result: only where a middle is near. So `tests/tools/mathbound-check.py` compares the
two words themselves, before they are rounded, with values of 200 digits, branch by branch.

It does the same with the slow path's 400 bits.

Two things are easily taken for exact and are not:

- `1 + x` and, for an `x` below 1/2, `1 - x`; they stand as two words;
- a value whose low word falls below the least real.

#### The tests and the shortcuts

The rounding test itself is tried on pairs of words made around the middles of each format, around its powers of two on
either side, and at the ends of its range.

Below a power of two the neighbours are half as far apart as above it, and the test has half the margin there.

A function has shortcuts at its head: `x` itself for a tiny `x`, 1, an overflow or a zero by the signs alone. Each is tried at
its very border, with the values on either side.

### What no approximation can round

A value in the middle between two neighbouring reals goes to the even one. An approximation, however close, falls to one
side of it by chance. So the slow path makes such values exactly first.

- **A power of two reals.** `fx_power` finds the exponent `k / 2^j` and takes `j` square roots of the base. Where they end, the
  power is a product of integers.
- **`ARG` with a tiny quotient.** The arctangent is less than the quotient by far less than 400 bits show. `fx_quotient`
  divides exactly and says on which side the value lies.

No other function can yield a middle. The comment at `fx_power` has the reason, and which powers can.

#### The limit

An exact power of more than 4096 bits is left to the approximation, which costs less there. It is no middle: that has at most
one bit more than its format.

### Short reals are rounded once

`exp`, `**`, `ARG` and the others of a `SHORT REAL` have routines of their own (`exp_32` and its kin), in every engine. A
result rounded to binary64 first can lie in a middle of binary32 that the true value misses.

The two smallest sizes take the binary64 result. For them that is the same, as trying every argument has shown.

### The x87 format

- The argument is split exactly into two binary64 words. How the low one comes in is each function's own: `exp` multiplies
  by its exponential, `sin`, `cos` and `tan` turn the reduced argument by it.
- The logarithms add `ln (1 + lo / hi)`. `arccos`, and `arcsin` beyond 1/2, take both words into `1 - x` and `1 + x`.
  `arctan`, and `arcsin` up to 1/2, correct by the derivative.
- The rounding test is taken against the format's own boundaries.
- A very small result always takes the slow path, because the low word cannot carry its bits.

### The constants

The slow path stands on pi, artanh 1/3 and artanh 1/9. `rt/core/gen_realconsts.py` writes them into the module as rows
of limbs (`make realconsts`), so that no start of a program computes them.

The tables of the fast path were computed with MPFR (`tests/math/tables.c`).

### The limit of the reduction

Pi has 1400 bits. That is enough for every binary64 argument, but not for x87 arguments beyond about 2^1100. There the
trigonometric functions are deterministic and not guaranteed to be correctly rounded.

### What a module reports

It never makes an infinity or a NaN. It yields a value and a status:

| Status | Meaning |
|---|---|
| 0 | a finite result, an exact zero too |
| 1 | overflow |
| 2 | an invalid operation; the value is the argument where that is a NaN |
| 3 | division by zero |
| 4 | the result rounds to zero |

Each engine applies the program's policy to it. The value always has the right sign, also of a zero.

### What comes from the C library

- `sqrt` and `sqrtl`, which IEEE 754 requires to be correctly rounded;
- `round`, `ldexp` and `frexp`, which are exact by definition.

So `-lm` brings no rounding choice into a program.

## Conversions

### `ENTIER` in the compiled engines

| Text | Form |
|---|---|
| native, from x86-64-v3 on | `vroundsd` |
| native, baseline | the integer toward zero, less one where it lies above the real |
| C | the C compiler's builtin |

### `ROUND` in the compiled engines

It adds to the real the greatest real below a half, with the real's sign, and converts toward zero. A halfway case then
reaches the next integer, and a value below one does not.

For the x87 format it adds the integer toward zero and the integer toward zero of twice the part behind the point.

### Results beyond the integers

The processor yields the least integer for every real it cannot convert. One comparison of the result leads out of line:
natively to the routine's cold part, through C to a routine that is never put in line.

There the failure is raised, or the low bits are worked out from the exponent and the significand.

### Why the C text has no cast

A C cast of a real beyond the integers is undefined. The C text converts through an `asm` statement, which the C
compiler neither folds nor moves.

### The digits of a real

`whole`, `fixed` and `float` take them from `decimal_of` in `NUMTEXT`, which all engines share, over the exact naturals
of `BIGNUM`.

1. The number is laid out in limbs around its binary point.
2. The part before the point is divided from the right, four digits at a time.
3. The part behind the point is multiplied from the left, as far as the first digit that is dropped.

How the digits round is found first (`rounding`), and the text is written once (`put_fixed`).

### The value of a text

`real_of_text_fmt` in `NUMTEXT` is given the format's significand bits and its smallest normal exponent.

- The digits are an integer. A negative exponent divides it by a power of five, one binary place at a time.
- It takes as many places as the format has and three more. What is left over is the last word; ties go to even.
- A text whose exponent alone decides is answered before its number is made.

A denotation beyond its size is refused by the same places and rounding (`real_text_beyond`).

### The limbs of `BIGNUM`

They have 15 bits, so that the product of two fits the 32-bit `INT` of the first stage's host.

### Work in place

Both conversions work on rows of limbs that are their local storage (`limbs_times` and the routines beside it in
`BIGNUM`). No number is made anew at a step.

### Denotations in the emitted texts

- The C text has the decimal text, which the C compiler rounds correctly. A `SHORT REAL` is a bit pattern there, so that
  it is rounded once.
- The native text has the bit pattern (`real_bits_text` for binary64 and binary32). The assembler does not always round
  a decimal text correctly: it takes a tie of the x87 format towards zero. It also refuses very long texts.
- The pattern of the x87 format is worked out in integers (`real_pattern_of_text`), because the first stage's host has
  only binary64.

## The check of reals

### Where it is tested

| Engine | How |
|---|---|
| reference interpreter | `finite_real` for every real result of a hole |
| C text | `pa_rchk` and `pa_lrchk` around every real result, `pa_fit_f` at binary32 stores |
| native text, binary64 | the exponent is tested in place; `pa_x_rchk` is called only to fail |
| native text, other formats | `pa_x_lrchk`, `pa_x_fit_f` where a result is stored |

With the check off these are identities.

### Complex results

- The parts are checked, the real part first. The steps of the formula are not.
- A divisor or a base of a negative power whose norm is zero is a division by zero.

## NaNs in each engine

The rule is in [Reals](../floating.md#nans).

### Native text: operations

- An SSE instruction has the left operand as its first source, which is the processor's rule. The x87 instructions have
  the rule of their format.
- The imaginary part of a complex product adds the products in the formula's order.

### Native text: what must not quiet a NaN

A way through a double quiets a signalling NaN. So without the check

- monadic `-` and `ABS` of a `SHORT REAL` work on the float's sign bit;
- `I` of two `SHORT REAL` values moves the floats;
- monadic `-` and `CONJ` of a `SHORT COMPL` flip the floats' sign bits.

### Native text: comparisons

An unordered comparison sets the zero flag and the parity flag. So a comparison asks both, for each part of a complex
number too. `SIGN` compares with zero in place, and an unordered result is 0.

### C text: why it does not use C's operators

The C compiler commutes `+` and `*`, folds `a - (-b)` into `a + b`, and `1.0 * s` into `s`. Each of these changes which
NaN comes out.

So in a program without the check the operations are calls of `pa_r_add`, `pa_r_sub`, `pa_r_mul`, `pa_r_div` and the
`pa_l_` forms (`rt/c/pa68rt.h`).

### C text: the two forms

- The binary64 forms are the SSE2 instruction in an `asm` statement, with the left operand first. A division by a
  constant power of two is the product with its exact reciprocal.
- The `pa_l_` forms take the value C computes. Where that is a NaN, they take the processor's own `fadd` of the operands
  (`pa_lnan_of`).

A C compiler for another processor gets the second way for binary64 too (`pa_nan_of`).

### C text: under the check

A NaN fails there whatever its bits, so the operations are C's own.

### A real to an integral power

It is a product by product on every engine, so that all of them yield the same bits. Without the check each product
keeps the rule for NaNs:

| | Under the check | Without it |
|---|---|---|
| C text | `pa_rpow`, `pa_lrpow` | `pa_rpow_rule`, `pa_lrpow_rule` |
| native text | `pa_x_rpow`, `pa_x_lrpow` | `pa_x_rpow_rule`, `pa_x_lrpow_rule` |

No output shows which one was taken, so `tests/tools/nanrule-check.py` reads the texts.

### C text: the runtime core

It keeps C's operators, because the modules make their NaNs by their own text.

### C text: conversions that C drops

The C compiler takes `(float) (double) x` for `x`. A `LENG` therefore hands its value through an empty `asm` statement,
so that a signalling NaN is quieted.

### Reference interpreter

- It decides the NaN of a binary64 sum and product itself (`r_add`, `r_mul`), because the C compiler behind its first
  stage commutes them.
- It sees no bits of a real, so it holds a NaN of a shorter format through the generic caller (`pa_x_ffi_nan_as`).
- It holds every real in its widest format, which quiets a signalling NaN taken from C.

### The functions

The outcome of a module (`realmath_outcome`, its C mirror `pa_rm_outcome`, and `pa_rml_outcome`) quiets a NaN argument.
Status 2 with any other value is the default NaN.

## What each check holds

### The bits of every operation

`make check-fp` applies arithmetic, functions, powers, conversions and denotations to pseudo-random and adversarial
operands. It folds the bits of the results into a hash for each group and compares the engines.

The programs are `tests/fp/binary64.a68`, `binary32.a68`, `extended.a68` and `conversions.a68`.

### The functions and their constants

| Check | What it holds |
|---|---|
| `make check-math` | the functions against MPFR (`tests/tools/math-check.py`, `tests/math/oracle.c`): random, special and boundary arguments, signed zeros, both paths, three formats |
| `tests/tools/mathbound-check.py`, in `make check-fp`, at length in `make check-math` | every path's value before it is rounded, against the bound the rounding test uses; the results with it; the rounding tests themselves; every shortcut at its border |
| `tests/fp/worst_real.a68`, `worst_long.a68`, in `make check-fp` | operands next to the functions' zeros, the ends of their ranges and branches, and multiples of pi / 2, with the bits of their right results |
| `tests/math/multiples.c`, in `make check-math` | `sin`, `cos` and `tan` next to every multiple of pi / 2 as far as the fast path goes |
| `tests/tools/middles-check.py`, in `make check-fp` | powers and arctangents made to lie in a middle or beside it, worked out in integers; every argument of a `SHORT REAL` that rounding twice would get wrong; what an exact power costs |
| `tests/math/powers.c`, in `make check-math` | which powers can be a middle: found by trying every power of small formats, and of `SHORT REAL` |
| `tests/fp/slowconsts.a68` | the constants of the slow path, limb by limb |
| `tests/fp/slowpath.a68` | results that take the slow path whatever their arguments |
| `tests/tools/realconsts-check.py`, in `make check-start` | with other formulas, that the constants are the numbers meant |

### Integers among reals

| Tests | Sizes |
|---|---|
| `tests/run/mixed_real_int.a68` | the plain size |
| `tests/run/short_mixed_real.a68`, `short_mixed_compl.a68` | `SHORT` |
| `tests/fp/mixed_long_ints.a68` | `LONG`, `LONG LONG` |
| `tests/run/mixed_fp8_fp4.a68` | FP8 and FP4 |
| `tests/run/fail_widen_integral_cast.a68`, `fail_mixed_fp8_beyond.a68` and their kin | integers beyond the format |
| `tests/vec/bodies/body_short_mixed.a68` | a device's text |

A model apart from the engines worked out every expected value.

### The check of reals and NaNs

| Tests | What they hold |
|---|---|
| `tests/run/realexc.a68`, `realieee.a68`, `realpragmat.a68` | the failure, the switch and the pragmat |
| `tests/run/nan_rule.a68`, `compl_rule.a68`, `compl_short.a68`, `compl_nan_ieee.a68`, `compl_ieee.a68` | which NaN comes out, read through C's `memcpy` |
| `tests/run/compl_nan_equal.a68` | comparisons of complex numbers with NaN parts |
| `tests/fp/long_nan.a68`, `nan_signalling.a68`, `compl_signalling.a68` | the x87 format, and signalling NaNs |
| `tests/tools/nanrule-check.py` | what no output shows: which form of a power the texts take |

### The level of optimisation

The C compiler folds `(float) (double) x` into `x` from `-O1` on. In the C text these forms lean on it to keep a
signalling NaN, and at `-O0` they quiet it:

- monadic `-` and `ABS` of a `SHORT REAL`;
- `I`, `-`, `CONJ`, `RE` and `IM` of a `SHORT COMPL`.

`tests/tools/optlevel-check.py` holds the build's C at the level these forms were written for.

### Which engine runs which test

| Tests | Not on |
|---|---|
| `tests/fp/extended.a68`, `long_nan.a68` | the interpreter of the bootstrap stage, whose `LONG REAL` is binary64 |
| `tests/fp/nan_signalling.a68`, `compl_signalling.a68` | any interpreter, because it quiets a signalling NaN taken from C |
| `tests/fp/slowpath.a68` | the interpreters, which are slow there |
