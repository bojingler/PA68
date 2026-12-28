# Routines of your own for long rows: `KERNELS` and the platform record

`KERNELS` does for a row of any mode what the library does for numbers and texts. The other modules are in
[the overview](../libraries.md).

- It searches or counts over a long range of indices with as many workers as there are.
- Over a short range it works where it stands.
- It serves other modules of the library, so nothing is promised of its names: a later release may change them.

## A kernel and its piece routine

### What each of them does

A kernel knows nothing of your row. You give it a *piece routine*, which answers for one piece of the index range with a
plain loop. The kernel cuts the range and puts the answers together.

### The four kernels

| Routine | The piece routine yields, for the indices `l` to `h` | The kernel yields, for `lo` to `hi` |
|---|---|---|
| `first_where (lo, hi, leaf, first_in)` | the least index at which your condition holds; an index above `h` for none | the least such index; `hi + 1` for none |
| `last_where (lo, hi, leaf, last_in)` | the greatest such index; an index below `l` for none | the greatest such index; `lo - 1` for none |
| `count_where (lo, hi, leaf, count_in)` | for how many indices the condition holds | the sum of these numbers |
| `places_where (lo, hi, leaf, places_in)` | a row of the indices at which it holds, ascending | all of them in one row, ascending, from one on |

The piece routine has the mode `PURE PROC (INT, INT) INT`, that of `places_where` the mode
`PURE PROC (INT, INT) [] INT`.

### The length of a piece

`leaf` is the number of indices that one piece holds. `leaf_of (n)` yields a good one for elements of `n` bytes, from
the size of the processor's first cache.

### An example

This finds the first point of a long row that lies outside the unit circle:

```algol68 program
ACCESS KERNELS
BEGIN
  MODE Point = STRUCT (REAL x, y);
  PURE PROC first_outside = ([] Point p) INT:
    first_where (LWB p, UPB p, leaf_of (16),
                 (INT l, h) INT:
                   BEGIN
                     INT at := h + 1;
                     FOR i FROM l TO h WHILE at > h DO
                       IF x OF p[i] ** 2 + y OF p[i] ** 2 > 1.0 THEN at := i FI
                     OD;
                     at
                   END);
  [1 : 5000] Point points;
  FOR i TO UPB points DO points[i] := (i / 4000.0, 0.0) OD;
  print ((whole (first_outside (points), 0), newline))
END
```
```output
4001
```

## Writing a piece routine

### What it may assume

- Every piece lies inside the range.
- Pieces come in no particular order, and perhaps several at once.
- `count_where` and `places_where` look at every index once.
- A range holds fewer than `max_int` indices.

### How far a search looks

A search does not look at the whole range when the answer is near its start. It takes one piece first, and then each
time as many indices as it has looked at so far.

With the answer at place p, fewer than 2p + `leaf` indices are looked at. `last_where` does the same from the end.

### What the result must not depend on

How the range is cut depends on the machine, because `leaf_of` does. An index and a count do not depend on the cut.

A sum of reals would. Use `sum_real` or `reduce_real` of `PARALLEL` for that.

### Write the loop into it

A routine called for every element costs more than the search itself.

## The platform record

A routine that decides by the size of its argument how to work needs a few facts about the machine.

### The value

The standard prelude holds the facts as `pa68_platform`, which every program sees without an access clause:

```algol68 fragment
MODE Pa68Platform = STRUCT (INT cache_line, [1 : 3] INT cache_size, [1 : 3] INT cache_sharers, INT processors)
```

### The fields

| Field | What it says | Where the system says nothing |
|---|---|---|
| `cache_line` | the bytes of a cache line | 64 |
| `cache_size` | the bytes of the data cache of level 1, 2 and 3; 0 for none | 32768, 524288, 0 |
| `cache_sharers` | how many processors share one cache of that level; 0 for none | 1, 1, 0 |
| `processors` | the processors on line | 1 |

```algol68 program
BEGIN
  print ((cache_line OF pa68_platform > 0, (cache_size OF pa68_platform)[1] > 0, processors OF pa68_platform > 0, newline))
END
```
```output
TTT
```

### What to know about it

- It is read from the system once, when the program starts. Every engine reads it in the same way.
- A pure routine and a deterministic body may read it.
- Its names are PA/68's own and no part of the Report's environment.
- It has nothing to do with the file that `pa68tune` writes. That one is for the compiler.
- No result of a program should depend on it, only the time it takes.

## How this is checked

| Check | What it does |
|---|---|
| `tests/lib/kernels.a68` | compares the kernels with plain loops, and gives them piece routines that fail when they are asked beyond the bound above |
| `tests/run/platform.a68` | checks what the record must say on every machine |
| `tests/tools/platform-check.py`, in `make check-start` | gives the runtime's reader made-up systems and compares what it reads with a model |
