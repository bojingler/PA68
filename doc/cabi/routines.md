# Frames and routines

What the C backend writes for a routine, how a routine reaches the frames around it, and what becomes of jumps, holes
and checks.

## The text of a routine

A routine `r` of the IR becomes `static RET rN(pa_frame *link, params...)`, with a frame `struct fN`: the
[head](storage.md#the-head-of-a-frame), the brackets, a jump buffer where one is needed, and the slots.

| Whose frame | Where it lies |
|---|---|
| a routine text, a deterministic body, a constituent of a parallel clause | on the stack |
| the program, a module that is elaborated once | in static storage |
| a frozen environment | on the heap |

Arguments and results go by value in their representation, rows as descriptors.

### Reaching a frame

`ld depth slot` is a chain of static links with a cast to the frame of the routine so many levels up. A frame in static
storage is named directly. Its own link is not read.

### Calls

A routine value holds the code, the frame and the age. A call casts the code to the function type of its mode, and
passes the frame as the link.

### A frozen environment

`capture` makes a frame of its capture routine with `pa_heap`: the link to the program or module, the scope as its age,
and the captured values as slots. The capture routine has a frame and no code.

## The parts of the text

1. A head: types, frames, prototypes, denotations, thunks.
2. Helpers for straightening, made where they are asked for.
3. The routines.
4. A tail: `main`, or `pa68rt_init` and the exports of a runtime core.

### Routines are written side by side

Each routine is written into a chunk of its own by a pure routine in a `DPAR FOR`. The chunks are joined in their order,
and each helper is taken once.

So the table of modes is closed before the loop, with every mode that the texts will ask for.

## Jumps

A jump out of a routine goes to the target frame's buffer (`longjmp`). A routine with such labels begins with `setjmp`,
and goes on at the label that is asked for.

### Values in hand

What a routine had in hand before such a label and uses behind it is `volatile`: the name that an assignation waits
with, an operand, a parameter. Any other variable would be undetermined behind a `longjmp`.

Every other value of the routine is an ordinary variable. `tests/tools/held-check.py` works the rule out again from the
text and compares both ways.

### `stop`

It is a jump to the end in `main`.

## Holes

The standard prelude names routines of the implementation as holes, `NEST PA68 "name"`.

| Way | For |
|---|---|
| written in place | arithmetic, comparisons, bits, complex numbers, `sqrt`, enquiries, semaphores, the names of POSIX (`pa_h_*`) |
| a call of the runtime core, `pa68rt_NAME` | `whole`, `fixed`, `float`, the value of a text that is read as a real, operations on strings, the elementary functions (`sin`, `exp`, `ln`, powers of reals) |

A hole with neither is `F-implementation` where it is elaborated.

The core exports the routines of its module under these names, with signatures from their modes. So such a routine must
be declared with the modes of the hole.

## Checks

The text begins with the checks it was compiled with. [The checks](../options.md#the-checks) says how to choose them.

| Setting | At first | Where it is off |
|---|---|---|
| `PA_CHECK_BOUNDS` | on | subscripts, trims and the bounds in assignations are not compared |
| `PA_CHECK_OVERFLOW` | off | the result has the low bits of the exact one |
| `PA_CHECK_REAL` | on | infinities and NaNs go on |

### Places in bits

`pa_elem` and `pa_welem` count from the first bit of the width. A place outside it is `F-bounds` with the bounds check,
and `FALSE` without.

`pa_bits_pack` and `pa_wbits_pack` make the value of a row of truth values. A row longer than the width is `F-bounds` with
the bounds check; without it the last ones count.

`pa_bit` and `pa_wbit` make the bit that `SET`, `CLEAR` and `TEST` name. They count from 0 at the last bit, and outside
the width there is none.

### Integers beyond their size

- `pa_add`, `pa_sub`, `pa_mul`, `pa_neg_i`, `pa_abs_i` and `pa_over` wrap.
- `pa_fit_i` and `pa_wfit_i` narrow to a shorter size and keep the low bits.
- `pa_entier`, `pa_round` and their wide forms give the low bits of the integer; 0 for an infinity and a NaN.

With the check each of them fails with `F-integral-overflow`.

### Reals

`pa_rchk`, `pa_lrchk` and `pa_fit_f` stand around every result, and fail with `F-real-exception` where it is infinite or
no number. `pa_div` and the checked functions look at their arguments.

`pa_round` takes a half away from zero.

The runtime core is compiled with the checks as they are at first.

## How this is checked

- `make check-c` runs the tests through C.
- `tests/run/jump_in_hand.a68` has the values in hand.
