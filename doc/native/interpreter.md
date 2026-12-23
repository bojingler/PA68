# The interpreter as a native program

The reference interpreter is a PA/68 program, and an installation has the one that PA/68 has compiled. It pays for its
frames, as every program does.

This is what its text keeps to.

## What a frame costs

A routine that is entered often should have a small frame. Every place in it that may hold a pointer is cleared at each
entry.

### One routine for each operation

`hole` is entered for every operator of the interpreted program. Each group of intrinsics has a routine of its own,
named after the first of the group: `hole_NAME`. A row, `hole_op`, holds them, as `exec_op` does for the instructions.

A new intrinsic is a routine and a line of that row. It is never an alternative of a clause in `hole`.

### Rare paths apart

What `step` and `hole` do seldom stands in routines of their own: messages, refusals, the path for 128-bit values. Then
`step` is small enough to be put in place where the loop runs it.

A small routine for a rare path is put in place too, with its places. So call it where the caller is entered seldom.

## What an instruction asks

### Denotations

A denotation is converted once. Its value is kept for the next time, for no value is changed where it lies. A string is
not kept, because it costs no conversion.

### Modes

A handler asks `canonical_of`, which reads a row made once in a run. For a mode made later it asks the table.

### Facts of an operator

What the symbol and the mode of an intrinsic decide is worked out at its first execution. It is packed into the
instruction's word of `const_at`.

### Arguments

The arguments of an operator and of a call are local rows, so passing them takes nothing from the heap. An operator
takes storage only for what it makes, such as a string, a row or a 128-bit word.

## What a value is

`Value` in `src/engine/values.a68` is a union. A united value is as large as its largest constituent, wherever it is
copied.

So a 128-bit word is a name, made by `boxed_wide`, and is not changed afterwards. A new constituent is a small plain
value or a name.

## The table of modes

`ModeTable` is a name of a record. Every pass hands it on, and a structure would be copied at each call.

## Registers

The registers of an activation are indexed by the instructions of its routine. A subscript of a row with one dimension
is taken by itself. An activation has a row for environs only once it needs one.

## What is left

The rest is the emitter's price, for every program:

- a structure given as a value is copied twice;
- a field of an element of a row value copies the element first;
- reading a row of an enclosing routine copies its descriptor;
- a small routine called from many places is put in place only within the growth bound.

## How it is checked

| Check | What it holds |
|---|---|
| `tests/tools/interpframes-check.py` | the frames of `step`, `hole` and the handlers, and the size of a value |
| `tests/tools/interpalloc-check.py` | what an operator, a call and an instruction allocate |
| `tests/tools/constcost-check.py` | a denotation against an identity |
| `make check-dispatch` | a handler for every group |
| `tests/run/holes_reached.a68`, `holes_assert.a68` | intrinsics that no other test enters |
| `tests/run/denotations_kept.a68`, `wide_words.a68` | values that are kept, and 128-bit words handed on in every way |
