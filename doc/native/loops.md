# Loops and reals

How the native emitter packs the turns of a loop, and keeps real variables in registers.

## Packed loops

A *map* is a `FOR` loop whose turns do not depend on each other. The emitter writes a fast path before the loop, which
does several turns at once.

The values, the failures and the elements written are those of the loop.

The C backend and the reference interpreter have no such path.

### What a map is

`map_classes` in `src/ir/opt.a68` decides it, with and without `--opt`. The comment above it has the whole rule.

- The step is 1, or a value that the entry compares with 1.
- The body has no branch, call, generator, or store into a variable.
- It stores into at least one element.
- Every row in it is invariant, holds `INT` or `REAL`, and has the control as its last subscript.
- Its operations have packed forms with the same bits.

| Mode | Operations |
|---|---|
| `REAL` | `+`, `-`, `*`, `/`, `ABS`, and the assigning forms |
| `INT` | `+`, `-`, and the assigning forms |

### What is none

- A reduction, because what it adds to is a variable.
- A loop with a neighbour, such as `x[i - 1]`.
- A loop with a call, a choice or a `WHILE` part.
- A product of integers, or the control used as a real.
- A row whose elements are not adjacent: a field of a row of structures, or a column of a matrix.

### What the entry tests

- The step is 1, where the text does not say so.
- There is a turn, and the number of turns is an integer.
- Every row's elements are adjacent.
- The range and the other subscripts lie within the bounds.
- No name is NIL.
- A variable that is read once for all turns is not an element that the loop stores.

If a test fails, the loop runs as written, and fails where it fails.

The last test must be made at run time. `REF [] REAL r = k` makes a row of a variable, and it may stand in a module
compiled apart.

### Rows that overlap

Two rows whose elements lie closer than a chunk are taken one turn at a time.

An element that the turn has stored and reads again, under the same row and subscripts, is taken from the chunk. If
another slice may be the same element, the loop runs as written.

### A chunk

A chunk computes all its values, and tests them. It stores only if none fails. Otherwise the loop runs from the chunk's
first turn, so the failure and the elements before it are the loop's.

Turns that are left are done one at a time.

### The collector

Every step polls. A collection that is due stores the control, and the path is entered afresh behind it. A chunk runs
between two polls of the same turn, or a cancellation that is outstanding would stop all progress.

### What the path may write

Scratch registers, the control's place, and vector registers. It writes no place of the frame. Every way out of wide
code clears the upper halves.

### The same bits

No multiply-add is formed, and nothing is put in another order. Operands stand as in the scalar code, so a NaN carries
the same payload.

## The widths

| `--cpu` | Level | Packed loops |
|---|---|---|
| `generic` | the build's | AVX2 from x86-64-v3 on, else SSE2 |
| `x86-64` | x86-64 | SSE2 |
| `x86-64-v3` | x86-64-v3 | AVX2 |
| `x86-64-v4`, `generic-v4` | x86-64-v4 | AVX2 |
| `zen5` | x86-64-v4 | AVX-512 |

The width is a fact of the processor, not of the level. Some processors split wide operations.

### A level above the build's

A program compiled for such a level tests the processor before any compiled routine runs. On an older one it ends with
class `implementation`, exit status 70.

### Where it is written

`src/backend/amdmaps.a68` writes the path for every width from one text. `emit_map_loop` hands it the steps, and where
each value lies.

A map has at most eleven vector values and five rows, so that the registers suffice (`map_values_max`, `map_slices_max`
in `opt.a68`). Integral constants in its subscripts count among the values.

One with more is written as a loop, with a comment that says why.

## What maps do not have

- Other modes: `SHORT REAL`, `BITS`, `BOOL`, `CHAR`.
- A subscript that is the control plus a constant.
- The control as a real, and products of integers.
- Choices in the body.
- For a few turns, a narrower chunk with AVX-512.

## REAL homes

A `REAL` variable may live in a vector register for the whole text of its routine. This is its home.

It needs `--opt`, because without it a variable is a name. A parameter or an identity may have one in any case.

### Which registers

| Level | Registers |
|---|---|
| x86-64-v4 | `%xmm16` to `%xmm31` |
| below | `%xmm8` to `%xmm14` |

The others are the emitter's scratch, the arguments, and the zero of the prologue.

### Which variables

- No other routine reaches it: no routine inside, no body of a task, no later input of a session.
- Every reader of it can take a register. Lengthening to `LONG REAL` cannot.
- It is used clearly more often than the routine calls, each weighed by its loops.
- In every loop with a call, its uses at every turn outweigh the calls of that turn.

The last rule leaves out uses in a branch that is seldom taken. Without it, a loop would save homes for nothing at every
turn.

### Around a call

Every vector register may be changed by a call. So homes are stored before it, and loaded behind it. A call that never
returns has neither.

The emitter knows the calls that never return by their text (`never_returns`). Where one of these routines may return
after all, the line is written in two pieces, and is then taken for any other call.

A packed loop reads the variables from their places. Homes are stored before it.

### Division

A real division is in place, with a test of the divisor. So a loop that divides holds no call.

### The form of the instructions

A legacy SSE instruction waits for the whole register that it writes. Beside homes in high registers it would wait each
time.

So x86-64-v4 has the VEX forms everywhere. x86-64-v3 has them in routines with homes, and the baseline never.

### What gets no home

- Integers. A vector register would give them nothing over their place in the frame.
- Variables that another routine reaches.

## How it is checked

`make check-maps` runs all of these:

| Check | What it holds |
|---|---|
| `tests/tools/packs-check.py` | which loops are packed, and in which form |
| `tests/tools/levels-check.py` | the instructions of each level |
| the programs of `tests/simd` | values and failures, on every engine and level |
| `tests/mod/maps_rowed.a68`, `tests/sep/maps_rowed`, `tests/repl/maps_rowed.in` | a variable made a row in another module or input |
| `tests/ffi/homes.a68`, `fail_maps_stall.a68` | a C function that changes every register; a cancellation that is outstanding |
| `tests/tools/mapcost-check.py` | the price against the loop as written |
| `tests/tools/homes-check.py` | which variables have homes, from the native text |

The generated programs have maps behind their loops.
