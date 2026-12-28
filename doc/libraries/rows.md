# Rows of numbers: `ROWS` and `PARALLEL`

Arithmetic on whole rows, maps, reductions, scans and sorts. The other modules are in [the overview](../libraries.md).

Everything here

- is pure, so it may be used in deterministic bodies;
- takes rows of any bounds, also rows without elements;
- gives the same result on every engine and with any number of workers.

## Elementwise arithmetic: `ROWS`

### The operators

| Operator | Operands | Yields |
|---|---|---|
| `+ - * /` | `[] REAL` and `[] REAL` | the row of the results, element by element |
| `+ - *` | `[] INT` and `[] INT` | the same for integers |
| `+ - *` | `[] REAL` and `REAL`, either way round | every element with the scalar |
| `/` | `[] REAL` and `REAL`, the row first | every element divided |
| `+ *` | `[] INT` and `INT`, either way round | every element with the scalar |
| `-` | `[] INT` and `INT`, the row first | every element less the scalar |
| `-`, `ABS` | one `[] REAL` or `[] INT` | every element negated, or its absolute value |
| `WIDEN` | one `[] INT` | the row of reals |
| `ENTIER`, `ROUND` | one `[] REAL` | the row of integers |

`ROUND` rounds halves away from zero.

```algol68 program
ACCESS ROWS
BEGIN
  [] REAL x = (1.0, 2.0, 3.0), y = (10.0, 20.0, 30.0);
  [] REAL z = 2.0 * x + y;
  FOR i FROM LWB z TO UPB z DO print (fixed (z[i], -6, 1)) OD;
  print (newline)
END
```
```output
  12.0  24.0  36.0
```

### Bounds

- The result has the bounds of the row operand, or of the left one where there are two.
- First elements go together, whatever the bounds.
- The right row needs at least as many elements as the left one. Further elements are not looked at.

### Failures

| Failure | When |
|---|---|
| `F-bounds` | the right row has too few elements |
| `F-real-exception` | an element's operation fails, and the check of reals is on |
| `F-integral-overflow` | an element's operation overflows, and the check of overflow is on |

Where it fails for several elements, the failure at the least index is reported.

### Rows in `VEC` storage

A graphics processor may do the operation. The result is the same.

It takes a row where the row still lies in `VEC` storage: a trim, and a parameter of a routine that is not pure, are copies on
the heap ([Keeping a row where a device reaches it](../vec.md#keeping-a-row-where-a-device-reaches-it)).

## Maps, reductions, scans and sorts: `PARALLEL`

### The routines

| Routine | Takes | Yields |
|---|---|---|
| `map_real (a, f)` | `[] REAL`, `PURE PROC (REAL) REAL` | the row of `f` of every element |
| `map_int (a, f)` | `[] INT`, `PURE PROC (INT) INT` | the same for integers |
| `map_real_int (a, f)` | `[] REAL`, `PURE PROC (REAL) INT` | from reals to integers |
| `reduce_real (a, f, unit)` | `[] REAL`, `PURE PROC (REAL, REAL) REAL`, `REAL` | the elements put together by `f` |
| `reduce_int (a, f, unit)` | `[] INT`, `PURE PROC (INT, INT) INT`, `INT` | the same for integers |
| `sum_real (a)`, `sum_int (a)` | a row | the sum |
| `scan_real (a, f)` | `[] REAL`, `PURE PROC (REAL, REAL) REAL` | at every place, the elements up to there put together |
| `prefix_sums_real (a)` | `[] REAL` | the same with `+` |
| `sort_real (a)`, `sort_int (a)` | a row | the elements in ascending order |

- Maps, scans and sorts keep the bounds of the row.
- `unit` is the result for a row without elements, and is used only there. A sum of no elements is 0.

### Routines to hand over

A standard function goes by its name: `map_real (a, sqrt)`. Anything else is a routine text or a `PURE PROC` of yours.

`real_plus`, `real_times`, `real_larger`, `real_smaller`, `int_plus`, `int_larger` and `int_smaller` are ready for reductions.

```algol68 program
ACCESS PARALLEL
BEGIN
  [] REAL a = (3.0, 1.0, 2.0);
  PURE PROC square = (REAL x) REAL: x * x;
  PROC show = ([] REAL r) VOID: (FOR i FROM LWB r TO UPB r DO print (fixed (r[i], -3, 0)) OD; print (newline));
  show (map_real (a, square));
  show (prefix_sums_real (a));
  show (sort_real (a));
  print ((fixed (reduce_real (a, real_larger, 0.0), 0, 0), newline))
END
```
```output
  9  1  4
  3  4  6
  1  2  3
3
```

## Maps

A map calls your routine once for every element, as a `DPAR FOR` over the row does. The calls come in no particular
order.

Where the routine fails for several elements, the failure at the least index is reported, whichever happened first in
time.

## The order of a reduction

### The split

A reduction does not go from left to right:

1. The row is split into two halves. Of `n` elements, the first `(n + 1) OVER 2` are the left half.
2. Each half is reduced in the same way.
3. Your routine puts the two results together.

The split depends on the number of elements alone, so the result is always the same.

### Sums of reals round differently than in a loop

Here a loop loses every 1, because each is too small beside the first element. The two halves keep two of the three:

```algol68 program
ACCESS PARALLEL
BEGIN
  REAL big = 2.0 ** 53;
  [] REAL a = (big, 1.0, 1.0, 1.0);
  REAL loop := 0.0;
  FOR i TO UPB a DO loop +:= a[i] OD;
  print ((fixed (loop - big, 0, 0), " ", fixed (sum_real (a) - big, 0, 0), newline))
END
```
```output
0 2
```

### A routine that is not associative

It shows the split. With `x - y`, four elements give `(a - b) - (c - d)`:

```algol68 program
ACCESS PARALLEL
BEGIN
  PURE PROC minus = (REAL x, y) REAL: x - y;
  [] REAL a = (10.0, 1.0, 2.0, 3.0);
  print ((fixed (reduce_real (a, minus, 0.0), 0, 0), newline))
END
```
```output
10
```

### Which failure is reported

The calls have a fixed order: the left half, the right half, then the two results.

Where your routine fails in several places, the first in that order is reported, whichever happened first in time.
`sum_real` and `sum_int` fail as `+` does, under the same checks.

### Values that are no numbers

A row can hold them where the check of reals is off. A sum then follows the rule of `doc/floating.md`, "NaNs", at every
step. The sum of one element is that element, unchanged.

## Scans

### What a scan yields

Each place holds the elements up to there, put together by `f`. For an associative routine these are the reductions of
the first element, the first two, the first three, and so on.

### How it is made

1. The row is split as for a reduction.
2. Both halves are scanned.
3. The last value of the left half is combined with every value of the right one.

```algol68 program
ACCESS PARALLEL
BEGIN
  PURE PROC minus = (REAL x, y) REAL: x - y;
  [] REAL s = scan_real ([] REAL (10.0, 1.0, 2.0, 3.0), minus);
  FOR i TO UPB s DO print (fixed (s[i], -3, 0)) OD;
  print (newline)
END
```
```output
 10  9  7 10
```

The left half (10, 1) gives 10 and 9, the right half (2, 3) gives 2 and -1. 9 less each of these gives 7 and 10.

### What to know about your routine

- It is called more than once an element, because every level of the split calls it again.
- The order of the calls is the left half, the right half, then the values of the right half from left to right.
- A failure reported is the first in this order.

## Sorts

### Equal elements

The sorts are stable: equal elements keep their order. Only zeros of different signs can show it.

### Values that are no numbers in a sort

Where the check of reals is off, a row may hold them. Every comparison with one is false.

The sort still yields the same row every time, but the numbers in it may stand out of order.

## Using them well

### What you can rely on

- A row variable is read where it stands. It is not copied at the call.
- A short row makes no tasks. Tasks are for rows long enough to gain by them.

### Short routines are put in place

With `--opt`, a short pure routine is written into the library's loop instead of being called for every element. For
that it must be declared with its text and given by its name.

`pa68c --explain-opt` says which routines were put in place and which were not.

### Which routines stay calls

- a routine variable, or a second name for a routine;
- a routine that applies values of the routine or the loop it is declared in, such as `x + y * k` with a parameter `k`;
  values of the program's outermost ranges are no hindrance;
- a routine that declares something or makes a row;
- a routine that chooses, such as the larger of two, in a reduction or a scan of a short row;
- a long routine;
- the later ones, where a program gives many different routines to `scan_real`.

### Recursion through a scan or a reduction

A routine that calls a scan or a reduction with itself needs stack at every level. A scan also keeps the row it is
making while it calls your routine. A deep recursion with long rows can end with `F-resource-exhaustion`.

### When tasks are made

A reduction with a routine, a scan and a sort make tasks from a certain length of the row on. The two sums make them for
longer rows only, because an addition is cheap.

No result depends on these lengths, and they may change.

## How this is checked

`make check-lib` runs the tests of `tests/lib`, and `make check-docs` the examples above.
[How the library works](inside.md#what-each-check-holds) says what each test shows.
