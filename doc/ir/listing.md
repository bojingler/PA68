# The listing

The listing is the IR of a compilation with the source between.

## How to get one

| Command | Where it goes |
|---|---|
| `pa68c --ir-listing=FILE` | FILE, beside the text of `-o`; the wrappers hand the switch on |
| `pa68ir --source FILE.a68` | the standard output |

With `--opt` it is the IR behind the optimiser, otherwise the IR as the lowering made it. Nothing else of a compilation
changes.

## An example

The beginning of `tests/ir/listing/inline.a68` after the optimiser:

```text
routine 1940 program at 4:1: 0 parameters, 8 slots, parent 1
tests/ir/listing/inline.a68:4  | BEGIN
tests/ir/listing/inline.a68:5  |   PROC square = (INT v) INT:
  34781: enter
tests/ir/listing/inline.a68:6  |     v * v;
tests/ir/listing/inline.a68:7  |   INT sum := 0;
  34782: const INT 0
  34783: st [0:6] %34782
tests/ir/listing/inline.a68:8  |   FOR k TO 4 DO
  34784: const INT 4
  34785: const INT 1
  ...
tests/ir/listing/inline.a68:9  |     sum +:= square (k)
  34792: ld INT [0:3]
tests/ir/listing/inline.a68:6  again from routine 1941 |     v * v;
  34793: hole INT int times (%34792 %34792)
tests/ir/listing/inline.a68:9  again |     sum +:= square (k)
  34794: ld INT [0:6]
  34795: hole INT int plus (%34794 %34793)
```

The numbers of routines and instructions change with the standard prelude.

## What it holds

It is the dump of `pa68ir`, line for line: the routines of the last unit, and the copies that the optimiser made of
others. `--all` shows every routine. Modes are written in full.

Between the instructions stand three kinds of line:

- a line of the source, `FILE:LINE | TEXT`;
- a comment, which begins with `#`;
- an empty line.

## Which source lines stand where

### Before the instructions made from them

The place of an instruction is that of its node, by the rule of the native line table.

### The lines between

Where the place moves forward, the code lines passed over are shown too. Where it moves back, the line alone is shown:
the head of a loop, a jump back, a routine put in place.

### The head of a routine

The lines from it to the first instruction are shown.

### Lines that are not shown

The prose of a Markdown source is not shown. An instruction without a place stands under the line before it.

## The marks

| Mark | Meaning |
|---|---|
| `again` | the line was shown before, anywhere in the listing |
| `from routine N` | a line of routine N that the optimiser put into the routine shown |

- The lines of a copy are not marked.
- A line gets no mark where the lowering made instructions of its node in several routines, as for the bounds of a mode.

## The end

A comment line stands there for every other routine that the compilation needs: its number, kind, name, place and
length. Routines that another object holds have their line too.

## How this is checked

| Check | What it holds |
|---|---|
| `tests/ir/listing` | listings as the lowering made the IR (`.lst`) and after the optimiser (`.opt.lst`) |
| `tests/tools/listing-check.py` | the rule read a second time, over the run tests and sources of the compiler |
| `tests/tools/listcost-check.py` | that a listing costs a compilation little |
