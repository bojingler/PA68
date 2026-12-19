# Floating point in PA/68: the policy and its implementation

Foundation §5.12.3 and manifest §9 fix the floating-point policy; this document records how the three
engines implement it (decision D37) and what remains provisional.

## Formats and rounding

`REAL` is IEEE 754 binary64, `SHORT REAL` binary32, `LONG REAL` and `LONG LONG REAL` the x87 extended
format, `SHORT SHORT REAL` FP8 E4M3 and `SHORT SHORT SHORT REAL` FP4 E2M1 (manifest §2.3, D29). Every
operation rounds to nearest, ties to even; the runtime never changes the rounding mode. The two small
formats are computed in binary64 and rounded exactly to their format at every constant and store
(`pa_round_fmt`, `pa_x_round_fmt`, the reference engine's `round_fmt`); binary32 results are converted
from binary64 (`pa_fit_f`), which is exact rounding for the arithmetic operations.

The parts of a `SHORT SHORT COMPL` and a `SHORT SHORT SHORT COMPL` are values of FP8 and FP4 (RR 10.2.2.f; X228): a
complex operation computes its formula in binary64 and rounds each part once where the value is made, as a `SHORT
COMPL`'s parts are rounded to binary32 (X212), the real part first: `pa_round_pair` in the C text, its entry
`pa_x_round_pair` natively, `compl_sized` in the reference engine; under the real check a part beyond the format
after its rounding fails "real overflow in a short real", one that is not finite as a real result does. An integer
widened to a real, and each integer of `I` and `+*`, is the real of the size nearest to it: FP8 and FP4 rounded on every
engine (an integer beyond the format is a real overflow; the optimiser keeps such a widening where its value is
unused, since it may fail), binary32 and binary64 rounded in the reference engine too, whose second stage holds an
`INT` beyond 2^53 exactly in its host's `LONG REAL`. The operators that widen an integral operand (the quotient of two
integers; `+`, `-`, `*`, `/` and the comparisons of a real or a complex number with an integer, `z + 17`, `x * 17`,
`z = 17`; their assigning forms) follow Foundation §9.1 (Amendment 5, D125; manifest §2.3, §6 S10, §7, §9): at `SHORT`,
the plain size, `LONG` and `LONG LONG`, where widening is total, the integer is rounded to the real format of its size
first, as the Report writes it, and enters the operation with no more precision (`1.0 + 9007199254740993` is
9007199254740992); at FP8 and FP4, where it is not, the integer is taken at its exact value into the binary64
computation and the result rounded once (`SHORT SHORT 0.5 + SHORT SHORT 17` is 18, `(448 I 0) = SHORT SHORT 463` is
false). Every engine keeps the rule at every size: at the plain size and `LONG` since X230b and X230d, at `SHORT` since
X232, where a `SHORT INT` is rounded to binary32 before it is taken into binary64 (`binary32_int` in the reference
engine's `hole`, in integers; `cvtsi2ssq` and `cvtss2sd` in the native emitter's `load_real`; a cast to `float` in the
C text, `real_as` and `compl_re`; `convert_float_rte` in a device's text), and the binary64 operation on two binary32
values rounded once to binary32 is binary32's own (53 >= 2 * 24 + 2), so `SHORT 1.0 + SHORT 16777217` is 16777216 and
`SHORT 16777216.0 = SHORT 16777217` is true. The tests of Foundation §10.3 for the rule, every value worked out by an
exact model apart from the engines: `tests/run/short_mixed_real.a68`, `short_mixed_compl.a68` (`SHORT`),
`mixed_real_int.a68` (the plain size), `tests/fp/mixed_long_ints.a68` (`LONG`, `LONG LONG`), each form against the same
formula with the integer widened by a cast; `tests/run/mixed_fp8_fp4.a68` and the failure tests
`fail_widen_integral_cast.a68`, `fail_widen_cast_fp4.a68`, `fail_mixed_fp8_beyond.a68`, `fail_mixed_fp4_beyond.a68`
(FP8, FP4: the exact rule against the cast form, integers beyond the format); `widen_integral_example.a68`
(Foundation §9.1's example block); `tests/vec/bodies/body_short_mixed.a68` (a device's text).

## No value-changing rewrites

The C backend's output and the runtime are compiled with `-ffp-contract=off` (no fused multiply-add)
and without builtin folding of the elementary functions (`-fno-builtin-exp` and the others, with their
`l` and `f` forms), so a call of `exp` in a constant expression yields the same bits as at run time. The
native backend emits scalar SSE2 and x87 instructions in source order. Neither reassociates.

## Elementary functions

One implementation per function and format, in PA/68: the module `REALMATH` (`rt/core/realmath.a68`, WP L2, D51)
computes `exp`, `ln`, `log`, `sin`, `cos`, `tan`, `arcsin`, `arccos`, `arctan`, the argument of a complex number and
the real power correctly rounded in binary64 and binary32, by Ziv's strategy: a fast path in double-double arithmetic
(two binary64 words, Dekker's exact products, no fused multiply-add; relative error below 2^-96 after the argument
reduction), the rounding test against the target format's rounding boundaries, and, when the test cannot decide, a
slow path in 400-bit fixed-point arithmetic over the naturals of `BIGNUM` (exact reduction with a 1400-bit pi, Taylor
and artanh series) that is correct for every argument. The three numbers the slow path stands on (pi to 1400 bits,
artanh 1/3 and artanh 1/9 to 408) are written out in the module, as rows of limbs, by `rt/core/gen_realconsts.py`:
limb for limb what the module's own series gave until X96, when it summed them whenever it was elaborated (a
millisecond of every program's start). The module is compiled into the runtime core for the C and the
native backend (`pa68rt_real...`, reached through `pa_rm_...` of `rt/c/pa68rt.h`) and interpreted by the reference
engine, so the three engines run one text; the module never makes an infinity or a NaN itself but reports what IEEE 754
would have signalled, and each engine's result check applies the program's real exception policy (D37). The FP8 and
FP4 formats take the binary64 result rounded to their format. The x87 format (`LONG REAL`) has its own module
`REALMATHL` (`rt/core/realmathl.a68`, L2f, D52) on the same strategy: the argument is split exactly into two binary64
words, the double-double fast path of `REALMATH` serves the high word and the function's derivative corrects for the
low one, the rounding test is taken against the x87 format's 64-bit boundaries (a result below 2^-960 always takes the
slow path, since the low word cannot carry its bits), and the 400-bit slow path is rounded to 64 bits over the format's
exponent range. It is compiled into the runtime core (`pa68rt_lreal...`, `pa_rml_...`) and reached by the compiled
engines and by the stage-1 reference engine through the standard prelude's `long` functions. One documented limit: the
slow path reduces trigonometric arguments with the 1400-bit pi, enough for every binary64 argument but not for x87
arguments beyond about 2^1300, where `long sin`, `long cos` and `long tan` are deterministic but not guaranteed
correctly rounded. The stage-0 engine compiled by ga68 computes the `LONG` formats in its host's binary64 and is not
the reference for them (manifest §12). Signed zeros follow IEEE 754 throughout: `sin`, `tan`, `arcsin` and `arctan`
yield `-0` for `-0`, `(-0) ** 3` is `-0` and `(-0) ** -3` the negative division by zero, `ARG` distinguishes
`-0 I -1` (minus pi) from `0 I -1` (pi), since the engines' former shortcut for a zero complex number is gone, and
binary transput writes the sign of a zero. `sqrt` and `sqrtl` are the hardware's, correctly rounded as IEEE 754
requires; besides them the runtime imports only `round`, `ldexp` and `frexp` from the C library, operations that are
exact by definition, so `-lm` brings no rounding choice into a program. The modules are validated against MPFR
(`tests/math/oracle.c`, `tests/tools/math-check.py`, `make check-math`: random, special and boundary arguments, the
signed zeros, the fast and the slow path, the three formats, on the interpreter and both compiled engines, the module
directly and through the prelude's functions) and their tables were computed with MPFR at 300 bits
(`tests/math/tables.c`).

## Conversions

Widening, `ENTIER`, `ROUND` (half away from zero, D26), denotations and `whole`, `fixed`, `float` are
correctly rounded. An integer that meets a real of the size of `REAL`, `LONG` or `LONG LONG` (`I`, `+*`, a
comparison, an assigning form, the mixed complex forms; RR 10.2.3.5) is widened so, once: through C a `LONG`
integer went through binary64 there until X230b, where the result was no `LONG REAL`; until X230d the reference
interpreters summed a `LONG` integer's sixteen-bit limbs with a rounding at each (now once, from the top, with a sticky
bit: `real_of_wide`), and the second stage compared a `REAL` with an `INT` beyond 2^53 held exactly in its host's format.
`ENTIER` and `ROUND` are exact at every size and on every engine. `ENTIER` is the floor
(`vroundsd` natively from x86-64-v3 on, the C compiler's builtin through C; at the baseline natively the integer
toward zero, less one where it lies above the real), `ROUND` the real plus the real below a half with the real's
sign, converted toward zero: a halfway case reaches the next integer, a value below one does not (for the x87
format the integer toward zero and the integer toward zero of twice the part behind the point, -1, 0 or 1).
Beyond the integers of the result's size, and for an infinity or a NaN, the result is the low bits of the
integer, 0 for the infinities and a NaN, and under the `overflow` check the failure "the result does not fit
its size" (`spec/manifest.md` section 7, X187). The processor's conversion toward zero yields the least integer
for every real it cannot convert, and one comparison of the result leads out of line, natively to the routine's
cold part and through C to a routine of the runtime that is never put in line: there the failure is raised or
the low bits are worked out from the exponent and the significand. No C cast of a real beyond the integers is
left: the C text converts through an `asm` statement, which the C compiler neither folds nor moves. What the
forms cost is in `doc/native.md` ("`ENTIER` and `ROUND` in place, and a routine's cold part").
The text conversions are the `NUMTEXT` module, shared by the engines, over the exact
natural numbers of `BIGNUM` (`rt/core/bignum.a68`, 15-bit limbs so that the module compiles with a 32-bit
`INT` at stage 0). The Report's `fixed` and `float` round on the digits of the exact decimal expansion
of a real, half away from zero on the first digit they drop, and those digits are made as far as that
digit and no further (`decimal_of`): the number is laid out in limbs around its binary point, the part
before the point is divided by 10000 for four digits at a time from the right, the part behind it is
multiplied by 10000 for four digits at a time from the left. The text is written once, into a row of
its length: how the digits round (a unit at the last kept place, the nines it passes, a new digit
before them) is found without a copy of them (`rounding`, `put_fixed`). A denotation becomes the correctly
rounded value of its format (`real_of_text_fmt` with the format's significand bits and smallest normal
exponent): its digits are an integer, which is the value where the exponent is not negative and is
divided by a power of five otherwise, one binary place at a time, as many places as the format has and
three more, with what is left over as the last word; ties to even, subnormals with fewer bits, the
host's LONG REAL for the `LONG` sizes. A text whose exponent alone puts it beyond every value, or below
half the smallest one, is answered before its number is made. A denotation whose correctly rounded value is
no finite value of its size is refused (`E-MODE-139`), by the same places and rounding (`real_text_beyond`,
X221): `1.79769313486231580793728971405303415079935e308` is refused, FP8's `464` is 448. Both conversions work on rows of limbs
that are their local storage (`limbs_times` and the routines beside it in `BIGNUM`): no number is made
anew at a step. What they cost is in `doc/transput.md`, "What a conversion costs". The reference engine
converts every real denotation this way; the C backend hands the decimal text to the C compiler, which
rounds correctly; the native backend emits the bit pattern it computes itself, since the assembler's
conversion of a decimal text is not always correctly rounded: it takes a tie of the x87 format to the neighbour
towards zero (`LONG 18446744073709551615.5` was 2^64 - 1 natively until X221) and refuses a text of some thousand
digits. A binary64 or binary32 pattern goes through the host's `LONG REAL` (`real_bits_text`), the x87 format's is
worked out in integers from the places (`real_pattern_of_text`), because the first stage's host has binary64 for
its `LONG REAL`. Infinities and NaNs print
as the Report's stars, and binary transput writes and reads their IEEE images. The stage-0 reference
engine, hosted in binary64, still converts `LONG` denotations in binary64 (manifest §12).

## The reference engine's arithmetic

The stage-1 reference engine is compiled by PA/68, whose `LONG REAL` is the x87 format: computing a
`REAL` operation in the host's widest real and rounding the result to binary64 would round twice, and
64 significand bits are too few for that to be innocuous. The engine therefore computes every operation
and function of the non-`LONG` sizes in binary64 (`TREAL` of the platform module: `r_add`, `r_fun`, …
in `interp.a68`) and only the `LONG` sizes in the host's LONG REAL; the platform module supplies the
functions of each format (`treal_exp`, `long_pow`, `long_arctan2`, …), the C library's through ga68's C
interface at stage 0 and PA/68's own standard functions from stage 1. The compiled engines compute each
format directly, so the three agree bit for bit (`make check-fp`).

## Exceptions

The check `real` of the check set (observability O-4.1) selects the manifest's `trap`: a result that is
infinite or NaN, a real division by zero, `sqrt` of a negative number, a logarithm of a nonpositive
number and the overflow of a short format are failures of class `real exception` (division by zero keeps
its own class, also for a negative power whose power is zero, which the Report divides 1 by: RR
10.2.3.5.g, X221; the power's own steps are not checked, so `1e200 ** -2` is 0; and for zero to a negative
real power, `0.0 ** -1.0`, where IEEE 754's pow signals division by zero). A complex result is checked
as a real one is, the real part first, and a divisor's or a negative power's zero norm is a division by zero;
the formula's steps are not (X221: `(1 I 0) / (1e200 I 1e200)` is (0, -0)); without the check a complex
division by zero yields the formula's NaNs and infinities. The check is on by default in every engine; `--check=no-real` or the pragmat
`PR real exceptions ieee PR` in the program (provisional spelling, applies to the whole program) selects
`ieee`: infinities and NaNs propagate with IEEE comparison semantics, short-format overflows yield
infinities. Implementation: the reference engine tests every real result of a hole (`finite_real`), the
C backend wraps every real result in `pa_rchk`/`pa_lrchk` and binary32 stores in `pa_fit_f`, the native
backend tests a binary64 result in place (an exponent of all ones: infinite or NaN) and calls `pa_x_rchk`
only to fail, and calls `pa_x_lrchk`/`pa_x_fit_f` for the other formats when it stores a real result (the
call for every binary64 operation cost 1.8 ns of the 2.4 an operation took; in place the check costs
nothing measurable); with the check off
these are identities. Integral overflow is the separate `overflow` check (D27).

## NaNs

Without the real check a NaN propagates, and manifest §9 fixes which one (X212, the owner's decision of 2026-12-13): of
binary64 and binary32 the left NaN operand quieted, else the right one; the default NaN of an invalid operation with the
sign set; in the operations of the x87 format the processor's rule (the larger significand, then the positive one, a
quiet NaN before a signalling one); the sign alone for monadic `-`, `ABS` and `+`; the payload's leading bits through
`LENG` and `SHORTEN`, and nothing changed between `LONG REAL` and `LONG LONG REAL` (one format); a function of a NaN
that NaN quieted, of two the left one at every size; one NaN of each sign in FP8 and FP4; the complex operations by
one formula, whose parts follow the rule without the check (under it a part that is no number fails, X221); `I` and
`+*` of two reals are the display `(a, b)` (RR 10.2.3.4.s), no operation, so a signalling NaN given to them stays one, as
in a display or an assignation (X230c). A program sees a NaN's
bits only through foreign code (`print` writes a NaN as asterisks, `SIGN` of a NaN is 0 by RR 10.2.3.4.q, `=` is
false). How each engine keeps the rule:

- The native backend emits the SSE instruction with the left operand as its first source (`addsd %xmm1, %xmm0`,
  the left operand in `xmm0`), which is the processor's own rule, and the x87 instructions, whose rule is the
  format's; the imaginary part of a complex product adds the products in the formula's order. Monadic `-` and `ABS`
  of a `SHORT REAL` work on the float's sign bit without the real check (the way through a double quiets a
  signalling NaN); `SIGN` of a non-`LONG` real compares in place with zero, so that a NaN, unordered, is 0. A
  comparison asks the parity flag beside the zero flag, the real one and, since X230a, each part of a complex one: an
  unordered comparison sets both, and a NaN part made `z = z` TRUE. A `SHORT COMPL`'s parts go through doubles for
  the formulas, but `I` of two `SHORT REAL`s moves the floats, and without the check the monadic `-` and `CONJ` of a
  `SHORT COMPL` flip the floats' sign bits (X230c: all three quieted a signalling NaN).
- The C backend writes the operations of a program compiled without the real check, those of a complex result
  included (under the check they are C's operators, whose finite values are the same; X212 had the rule's steps for
  the complex parts under every check set while no engine checked them), as calls of `pa_r_add`, `pa_r_sub`, `pa_r_mul`, `pa_r_div` and the `pa_l_` forms
  (`rt/c/pa68rt.h`). The C compiler commutes `+` and `*`, folds `a - (-b)` into `a + b` and `1.0 * s` into `s`, any of
  which changes which NaN comes out. The binary64 forms are the SSE2 instruction itself with the left operand as its
  first source, in an `asm` statement that the C compiler neither commutes nor folds, and a division by a constant
  power of two is the product with its exact reciprocal, as the C compiler makes it of its own operator. They cost
  what C's operators cost but where the C compiler would have vectorised a loop (a test of C's value for a NaN behind
  every operation took a loop of complex products 3.2 times its time, the intrinsic on the low lane of a vector 2.2
  times: it clears the upper lane at every step). The `pa_l_` forms take the value C computes and, where it is a NaN,
  the processor's own `fadd` of the two operands (`pa_lnan_of`); a compiler for another processor than x86-64 gets the
  same for binary64 (`pa_nan_of`). Under the check a NaN result fails whatever its bits: the operations are C's own,
  and a real to an integral power is a product by product with C's operators (`pa_rpow`, `pa_lrpow`; without the check
  `pa_rpow_rule`, `pa_lrpow_rule`, and natively `pa_x_rpow` against `pa_x_rpow_rule`: `tests/tools/nanrule-check.py`
  holds the choice, which no output shows); the runtime core keeps C's operators (REALMATH makes its NaNs by its own
  text). A complex operation's parts are read in the type the operation computes in: `pa_real` for `COMPL` and
  the three `SHORT` sizes, `pa_lreal` for `LONG COMPL`. The C compiler takes `(float) (double) x` for `x` (from
  `-O1` on, with `-fsignaling-nans` too), so `SHORTEN LENG` of a signalling NaN kept it: a `LENG` from binary32 to
  binary64 and from binary64 to the x87 format hands its value through an empty `asm` statement, which it cannot see
  through (X230c). The same folding keeps a signalling NaN where the C text goes through a double and back with no
  operation between: a `SHORT REAL`'s monadic `-` and `ABS` (`pa_fit_f` takes a double), a `SHORT COMPL`'s `I`, `-`,
  `CONJ`, `RE` and `IM`; the build compiles its C at `-O2` (`optlevel-check.py`), and at `-O0` these quiet it.
- The reference engine decides the NaN of a binary64 sum and product itself (`r_add`, `r_mul` in `interp.a68`: ga68's
  C compiler commutes `+` and `*` in the first stage's engine; `-` and `/` keep the left NaN by the processor's rule),
  and holds a NaN of binary32, FP8 or FP4 as the format does through the generic caller (`pa_x_ffi_nan_as`), since it
  sees no bits of a real in its own text. It holds every real in its widest format and so quiets a signalling NaN it
  takes from C (manifest §12).
- REALMATH reports status 2 for a NaN argument with that argument as the value, and the outcome (`realmath_outcome`,
  its C mirror `pa_rm_outcome`, and `pa_rml_outcome` for the x87 format) quiets it; status 2 with any other value is
  the default NaN. The C mirror gave C's `NAN`, the positive one, where the reference engine gave the negative one.

`tests/run/nan_rule.a68`, `compl_rule.a68`, `compl_short.a68`, `compl_nan_ieee.a68`, `compl_ieee.a68` (the four engines
and the stage-1 reference engine),
`tests/fp/long_nan.a68` (the compiled engines and the stage-1 reference engine), `nan_signalling.a68` and
`compl_signalling.a68` (the compiled engines) read the bits through C's `memcpy`, and `tests/run/compl_nan_equal.a68`
compares complex numbers with NaN parts on every engine; their expected outputs are worked out by a model of the rule
apart from every engine.

## Validation

`tests/run/realexc.a68` (the failure), `realieee.a68` (`--check=no-real`) and `realpragmat.a68` (the
pragmat) run on all engines. The bitwise determinism suite of Foundation §10.9 is `make check-fp`:
`tests/fp/binary64.a68`, `binary32.a68`, `extended.a68` and `conversions.a68` apply arithmetic, the
elementary functions, powers, widening, `ENTIER`, `ROUND`, `LENG`, `SHORTEN`, denotations and the text
conversions to pseudo-random and adversarial operands and fold the bits of every result (obtained
through binary transput into `BITS`) into a hash per group; the goldens come from the C backend and
the native backend and the reference engine must reproduce them, the stage-0 reference engine without
the extended format. `tests/fp/slowconsts.a68` prints the four fixed-point constants of the slow path
limb by limb, on every engine, and `slowpath.a68` results that are taken through the slow path whatever
their arguments (the logarithm to the base ten, whose constant nothing else uses; trigonometric functions
of arguments that need pi to all its bits), on the compiled engines (the stage-1 reference engine
reproduces it too, in four minutes: tried once); their goldens are what the build before X96 printed,
when the constants were still summed.
`tests/tools/realconsts-check.py` (in `make check-start`) asks with other formulas whether the constants
are the numbers meant. `make check-math` had not run since 2026-11-13 (its program did not access the
module it applies) and runs again.
