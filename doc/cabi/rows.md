# Rows: bounds and sizes

Which rows can be made, and what every part of the runtime that walks a row must keep to.

## The rules

| Rule | Where it is broken |
|---|---|
| The bounds of a row are any two integers. An upper bound below the lower one: no elements, however far apart the two lie. | |
| A dimension with elements has a number of them that is an integer. | `F-implementation`, status 70 |
| The elements of a row take less than 2^47 bytes, the addresses a process has; [in a browser](../web.md#the-size-of-a-row) less than 2^31. | `F-resource-exhaustion`, status 71 |

Whoever makes a row asks before any storage is taken, and the failure stands where the row is made. In a task it has the
task's path. A session goes on.

```algol68 program
BEGIN
  [1 000 000 000 : - 1 000 000 000] INT none;
  print ((whole (ELEMS none, 0), newline))
END
```
```output
0
```

### Each dimension by itself

A length is formed for every dimension: in `ELEMS`, in the strides, in a trim. So `[1 : 0, 0 : max_int] INT` is refused
although it has no elements.

```algol68 fails F-implementation
BEGIN
  [1 : 0, 0 : max_int] INT a;
  print ((whole (1 UPB a, 0), newline))
END
```

### Trims

The bounds of a trim are `d` and `d + (u - l)`, with `d` the revised lower bound (RR 5.3.2.2.a). They are worked out
exactly: the difference may lie beyond the integers while the bound does not.

A trim whose upper bound is no integer is `F-implementation`, also a trim without elements. A dimension that a slice
leaves as it is keeps its bounds.

### Too large all the same

A row that passes the rules and does not fit is refused by the allocator: "the data stack is exhausted", or "out of
memory". That failure has no position and ends the program, also a session.

## Who asks

| Maker | Routine |
|---|---|
| a generator, dimension by dimension | `pa_row_dim`, then `pa_row_ordinary` or `pa_row_elems_exact` |
| a trim | `pa_trim_up`, or `pa_trim_one` where no revised lower bound is given; both go on to `pa_trim_far` where a step leaves the integers |
| the result of a `DPAR FOR` | `pa_loop_count`, exact for every step and range |
| a text `n` times | `pa_string_times`, `pa_n_times_room`, before the runtime core is asked |
| a number laid out in a width | `pa_width_room`; the least integer is a width too |

A row made from rows that exist needs no question: copies, fields of a row of structures, displays.

### The ordinary row

Most rows are small. For them a few comparisons are enough, because their product cannot wrap. Such a row has

- fewer than 2^15 elements in each dimension, and fewer than 2^23 in all (`pa_row_dim`, which also multiplies);
- elements of fewer than 2^23 bytes each (`pa_row_ordinary`).

Every other row goes the exact way (`pa_row_elems_exact`), which is the rule. A maker of rows in new code asks these
routines.

### A net below

The allocators refuse what would wrap in them, for instance any block of 2^47 bytes or more. That is a net and not the
rule.

## Never form a length without comparing

`u - l + 1` may wrap, because the difference of two bounds need not be an integer. So compare first:

| Text | How |
|---|---|
| the C texts and the runtime | `pa_elems` |
| the runtime core, the prelude, the library | `ELEMS a` |
| the reference interpreter | `extent` |
| the native text | the flags of the subtraction |

`tests/tools/lengths-check.py` reads the texts of the runtime core, the prelude and the library. It refuses a new
`UPB x - LWB x` there, and a trim of a whole row without a comparison before it.

- A text without elements is not trimmed, since its trim from 1 may have no upper bound.
- A program's own `UPB a - LWB a + 1` wraps like any other sum, or fails where
  [overflow is checked](../options.md#the-checks). `ELEMS a` is the number.

## Walk a row by counting

An index that runs up to the upper bound never gets past `max_int`. So elements are walked by their number: from 0 on,
below the length of the dimension (`pa_row_offset`).

The prelude does not keep to this yet: a text with characters that ends at `max_int` fails there with `F-bounds` or
`F-integral-overflow` when it is written, read or associated.

## Without the bounds check

With `--check=no-bounds` a trim outside its row is the program's affair, as its elements are.

## The interpreter

It has the same rules in its own integers (`row_room`, `trim_up`, `loop_room`, `text_times`, `text_width`). In the
bootstrap stage its bounds and counts are those of the host, 32 bits, and what these do not hold is `F-implementation`.

It makes every row cell by cell.

## How this is checked

- `tests/native/rows_test.c` holds the rules against a model in wider integers.
- `tests/rows` with `tests/tools/rows-check.py`: tables of makers, trims, rows without elements and rows that end at
  `max_int`, on every engine. The trims come from a generator with an exact model (`trims-gen.py`).
- `tests/lib/flat_rows.a68` gives rows without elements to every routine of the library, `tests/ffi/flat.a68` and
  `ends.a68` to C functions.
- `tests/run/fail_row_*`, `fail_bounds_apart` and `fail_trim_*` are the failures.
