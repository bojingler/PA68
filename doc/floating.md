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
and artanh series) that is correct for every argument. The module is compiled into the runtime core for the C and the
native backend (`pa68rt_real...`, reached through `pa_rm_...` of `rt/c/pa68rt.h`) and interpreted by the reference
engine, so the three engines run one text; the module never makes an infinity or a NaN itself but reports what IEEE 754
would have signalled, and each engine's result check applies the program's real exception policy (D37). The FP8 and
FP4 formats take the binary64 result rounded to their format; the x87 format (`LONG REAL`) still takes the C library's
`expl`, `sinl` and the others, and the stage-0 engine compiled by ga68 computes the `LONG` formats in its host's
binary64 and is not the reference for them (manifest §12). `sqrt` and `sqrtl` are the hardware's, correctly rounded as
IEEE 754 requires. The module is validated against MPFR (`tests/math/oracle.c`, `tests/tools/math-check.py`, `make
check-math`: random, special and boundary arguments, the fast and the slow path, both formats, on the interpreter and
the native engine) and its tables were computed with MPFR at 300 bits (`tests/math/tables.c`).

## Conversions

Widening, `ENTIER`, `ROUND` (half away from zero, D26), denotations and `whole`, `fixed`, `float` are
correctly rounded. The text conversions are the `NUMTEXT` module, shared by the engines, over the exact
natural numbers of `BIGNUM` (`rt/core/bignum.a68`, 15-bit limbs so that the module compiles with a 32-bit
`INT` at stage 0): a real becomes its exact decimal expansion (significand times a power of two or of
five) before the Report's `fixed` and `float` round it to the requested digits, half away from zero on
the exact digits; a denotation becomes the correctly rounded value of its format (`real_of_text_fmt`
with the format's significand bits and smallest normal exponent: a scaled integer quotient, ties to
even, subnormals with fewer bits), the host's LONG REAL for the `LONG` sizes. The reference engine
converts every real denotation this way; the C backend hands the decimal text to the C compiler, which
rounds correctly; the native backend emits the bit pattern it computes itself (`real_bits_text`), since
the assembler's conversion of a decimal text is not always correctly rounded. Infinities and NaNs print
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
its own class). The check is on by default in every engine; `--check=no-real` or the pragmat
`PR real exceptions ieee PR` in the program (provisional spelling, applies to the whole program) selects
`ieee`: infinities and NaNs propagate with IEEE comparison semantics, short-format overflows yield
infinities. Implementation: the reference engine tests every real result of a hole (`finite_real`), the
C backend wraps every real result in `pa_rchk`/`pa_lrchk` and binary32 stores in `pa_fit_f`, the native
backend calls `pa_x_rchk`/`pa_x_lrchk`/`pa_x_fit_f` when it stores a real result; with the check off
these are identities. Integral overflow is the separate `overflow` check (D27).

## Validation

`tests/run/realexc.a68` (the failure), `realieee.a68` (`--check=no-real`) and `realpragmat.a68` (the
pragmat) run on all engines. The bitwise determinism suite of Foundation §10.9 is `make check-fp`:
`tests/fp/binary64.a68`, `binary32.a68`, `extended.a68` and `conversions.a68` apply arithmetic, the
elementary functions, powers, widening, `ENTIER`, `ROUND`, `LENG`, `SHORTEN`, denotations and the text
conversions to pseudo-random and adversarial operands and fold the bits of every result (obtained
through binary transput into `BITS`) into a hash per group; the goldens come from the C backend and
the native backend and the reference engine must reproduce them, the stage-0 reference engine without
the extended format.
