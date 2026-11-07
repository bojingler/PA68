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

One implementation per function and format: `sqrt`/`sqrtl` of the C library (correctly rounded, as IEEE
754 requires) and the C library's `exp`, `log`, `log10`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`,
`atan2`, `pow` with their `l` forms for the x87 format. The reference engine (stage 1, compiled by PA/68)
calls the same functions through the runtime holes; the stage-0 engine compiled by ga68 computes the
`LONG` formats in its host's binary64 and is not the reference for them (manifest §12). Correctly rounded
implementations of our own belong to the decoupling work (WP L) and would replace the library's as "the
one implementation" in a documented version step.

## Conversions

Widening, `ENTIER`, `ROUND` (half away from zero, D26), denotations and `whole`, `fixed`, `float` are
correctly rounded; the text conversions are the `NUMTEXT` module, shared by the engines.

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
pragmat) run on all engines; the bitwise determinism suite of Foundation §10.9 is `make check-fp`
(slice D4 of `plan/d_design.md`).
