# Vector storage and devices (`VEC`)

`VEC` is PA/68's third generator, beside `LOC` and `HEAP`: it yields a name with the scope of a heap name and means
what `HEAP` means. It says that the rows of the value may profitably be computed on a graphics processor or another
device. A device changes the time a program takes and nothing else: its values (bit for bit, the sign of a zero and
the bits of a NaN included), its failures and its output are those of the same program with every `VEC` written
`HEAP`. The normative text is `spec/vec.md`; `doc/vec.md` is how to use devices, `doc/vec/report.md` the words of a program's
report about them, and `doc/options.md` has the switches.

## Writing it

- A vector generator takes any actual declarer, as a heap generator does: `VEC [1 : n] REAL a, b` declares two row
  variables, `REF [] REAL r = VEC [1 : n] REAL` a name of a fresh row. Write it where long rows of plain values
  are made that loops (`DPAR FOR`) or the library's whole-row operations will work on.
- No text names a device: which devices are used is chosen when the program is compiled or run (below).
- Without a device attached, which is the default and always the case on the reference interpreter, `VEC` is `HEAP`,
  at its cost. A program attaches devices only where it writes `VEC`, or is compiled with `--vec` and has a loop that a
  device can run; any other attaches nothing, whatever the environment says.
- Only parts of a value that hold no name, routine, format, file, channel, semaphore or row descriptor are ever placed
  where a device computes. Where a mode has no such part, the compiler warns with `W-vec`, and the generator is a heap
  generator in effect.
- `VEC` is a reserved word, and bold words fold: a mode named `Vec` is `VEC` and is refused (`E-SYN-53`). A program
  written for the Report that uses the word as a mode or an operator is compiled with `--report`.

```algol68 program vec_rows.a68
ACCESS ROWS, PARALLEL
BEGIN
  INT n = 1000;
  VEC [1 : n] REAL a, b;
  FOR i TO n DO a[i] := i; b[i] := 0.5 OD;
  [] REAL c = a * 2.0 + b;   { offered to a device where one is ready }
  print ((fixed (sum_real (c), 0, 1), newline))
END
```

```output
1001500.0
```

```algol68 warns W-vec
BEGIN
  VEC [1 : 3] REF INT cells;
  FOR i TO 3 DO cells[i] := HEAP INT := i * i OD;
  print ((whole (cells[3], 0), newline))
END
```

```output
9
```

## What a device computes

- The whole-row operations of `ROWS` (the elementwise arithmetic on `[] REAL` and `[] INT`, a scalar with a row,
  monadic `-` and `ABS`, `WIDEN`, `ENTIER`, `ROUND`) and the sums `sum_real` and `sum_int` of `PARALLEL`. Each such
  operation offers the computation to the layer of devices first and does it itself where the offer is declined.
- The body of a `DPAR FOR`, where the program is compiled natively with `--vec` and every operation in the body gives the
  same bits on a device. `pa68ir --vec-bodies FILE` says of each whether it qualifies, and why not. The devices of
  `opencl` and of `cuda` run such bodies.
- `LONG REAL` rows and ordinary loops stay on the processor.
- An operation of the library goes to a device only where an operand lies in `VEC` storage. A loop may also read rows of
  the heap: the device gets copies of them.
- For both, the device does the work exactly (as its verification found), the rows fit the memory the program may take
  there (an operation of the library on longer rows is computed in pieces that fit, a loop is not), and the cost model
  says that moving the rows and computing there is faster than the processor: short rows stay on the processor.
- A loop learns from its turns: it goes where they took least, tries the other side again now and then, and has its
  text built for a device once its turns have lost as much without it. A loop that runs a few times may stay on the
  processor.
- No operation of the library is offered while a C function marked `BLOCKING` runs beside the program.
- Whatever goes wrong on a device (memory refused, a launch that fails or does not end, a device that fails its
  verification) is done again on the processor, and the program sees nothing of it. An element that fails (an
  overflow under `--check=overflow`, a real that is not finite under the real check) fails where and as it fails
  without devices. The one exception: a device lost while it held the only copy of values the program still holds
  ends the program with `F-resource-exhaustion` (status 71), and so does, at the program's end, a lost device in whose
  shared memory it has worked: what the program printed may be wrong then. `cuda:copies` holds no value there alone.

## Loops that a device runs

`pa68ir --vec-bodies` names every `DPAR FOR` body, by the line and the column of its first unit, with the verdict:

```algol68 program bodies.a68
BEGIN
  INT n = 500;
  VEC [1 : n] REAL a;
  FOR i TO n DO a[i] := i * 0.25 OD;
  [] REAL r = DPAR FOR i TO n DO
    REAL x = a[i];
    (x > 100.0 | sqrt (x) | x * x + 1.0)
  OD;
  [] REAL p = DPAR FOR i TO n DO
    SHORTEN (LENG a[i] * LENG a[i])
  OD;
  print ((fixed (r[500], 0, 4), " ", fixed (p[4], 0, 2), newline))
END
```

```output
11.1803 1.00
```

```sh run
"$PA68"/pa68ir --vec-bodies bodies.a68 | sed -n 's/^body routine [0-9]* at \([^(]*[a-z]\).*/\1/p'
```

```output
6:5: eligible
10:5: not eligible: a value of a mode no device holds
```

What a body may contain:

- Constants and variables of plain modes: `INT`, `REAL`, `BITS`, `BOOL`, `CHAR`, integers and bits of any size, and
  `SHORT REAL`. `LONG REAL` and the shorter reals are no such modes.
- Arithmetic, comparisons, `ABS`, `SIGN`, `ENTIER`, `ROUND`, `LENG`, `SHORTEN`, `BIN`, `REPR`, `AND`, `OR`, `NOT`, `SHL`,
  `SHR`, `ELEM` of bits, `sqrt`, `**` with an integral exponent, choice clauses, inner loops, assignations to the body's own
  variables.
- Rows of plain values from outside, by subscripts (`a[i]`, `m[i, j]`).
- Calls of `PURE PROC`s that take and yield plain values: declared around the loop, or handed to the routine that has it.
  Such a routine contains what a body may, reads constants and rows around it, and may call others (four deep, eight
  calls in all).

So a map of the library runs on a device for a routine of yours. A standard routine by its name (`map_real (a, sqrt)`)
has no text for a device, unless `--opt` puts it into the loop: write a text that calls it.

```algol68 program handed.a68
ACCESS PARALLEL
BEGIN
  INT n = 500; REAL scale = 0.5;
  VEC [1 : n] REAL a;
  FOR i TO n DO a[i] := i * 0.25 OD;
  [] REAL r = map_real (a, (REAL x) REAL: sqrt (x) * scale);   { may go to a device }
  [] REAL s = map_real (a, (REAL x) REAL: sin (x) * scale);    { the processor: no device has an exact sin }
  print ((fixed (r[400], 0, 4), " ", fixed (s[4], 0, 4), newline))
END
```

```output
5.0000 .4207
```

What keeps it on the processor:

- `f OF s[i]` for a row `s` of structures from outside. Take the row of the field outside the loop, `REF [] REAL x =
  f OF s`, and write `x[i]`.
- `**` with a real exponent, `exp`, `ln` and the other functions, strings, complex numbers,
  structures and unions as values, a row or a generator inside the body, a C function, another `DPAR FOR`.
- A variable that some path reads before it is written, without `--opt`: give each its value where it is declared. What is assigned
  through a choice of two names (`(b | s | t) := 1`) counts as not written.
- A `SKIP` as a statement, also in `(b | SKIP)`. With `--opt` one that stands between two units is no hindrance.
- A call of a routine that is not pure, that takes or yields a row, a name or a routine, or that calls itself; and one of a
  routine taken from a row or a structure inside the body: take it outside, `PURE PROC (REAL) REAL f = fs[k]`.
- More than 64 values and rows from outside.

Where the device shares the program's memory (`cuda`), it works in place on rows that lie in `VEC` storage and that the
body reads in place. Rows of the heap reach it by copies, which cost time. A row variable is copied to the heap where the
loop stands in an `ASYNC` clause or a unit of a `DPAR`, and where the body asks `LWB`, `UPB` or `ELEMS` of it: take the
bounds outside. A local row, declared without `VEC` or `HEAP`, is out of a device's reach.

With several devices in the list each loop goes to the one that will have it done first, and a long one is divided among
those that have it done sooner together. Two loops of two tasks may run on two devices. `VEC` storage lies with one of
them, the fastest that computes reals exactly; the others get copies of the rows.

What a device does not give, and the processor then computes: an iteration that fails, one that makes a value that is no
number, and under the real check one whose real is not finite. The failure is the one without a device. The other
iterations stay the device's; only where a loop has thousands of such iterations does the processor compute it from the
first of them on. The report's line `bodies N:` counts the loops by what became of them (`done on a device`, `done but
for marked iterations`, `given back by the flag`, `a row no device reaches`), and a line for each routine that kept a loop
on the processor, with the reason (sixteen lines at most, and how many reasons more there were).

## Keeping a row in `VEC` storage

A row reaches the library as it lies, and so may go to a device, where it is given by its name or by an identity:
a `VEC` variable, an identity of a vector generator, a row value made from one, the result of an operation a device
did, or a parameter of a `PURE PROC` that only reads it in place and hands it on. A copy lies on the heap, and an
operation on it runs on the processor:

```algol68 fragment
VEC [1 : n] REAL a, b;
[] REAL c = a + b;                          { may go to a device }
REAL s = sum_real (a);                      { may go to a device }
PURE PROC total = ([] REAL x) REAL: sum_real (x);
REAL t = total (a);                         { may go to a device: x is read in place }
PROC added = ([] REAL x, y) [] REAL: x + y;
[] REAL d = added (a, b);                   { the processor: x and y are copies }
[] REAL e = a[1 : n] + b[1 : n]             { the processor: a trim is a copy }
```

`VEC` storage lies in memory a device shares with the program only in a program compiled natively (`pa68nc`); through
C (`pa68cc`) a device reaches the rows only by copies, and the reference interpreter attaches no device.

## Attaching devices

- A list of devices is `none` or items separated by commas: `cuda`, `opencl`, `sim:FILE` (simulated devices of a
  record file, for tests), each with selectors behind colons: an ordinal, `gpu`, `cpu`, `accelerator`, a prefix of the
  device's UUID, or its name (`cuda:0`, `opencl:gpu`); `copies` keeps a device from sharing memory (`cuda:copies`).
- With the word `verify` beside a device (`PA68_VEC=cuda,verify`) the processor does again what the device has done and
  compares every bit. The program takes the processor's result where they differ, and says at its end how many
  computations were compared and how many differed. `PA68_VEC=verify` alone attaches no device, and compares nothing.
- `pa68c --vec=LIST` (and the wrappers `pa68nc`, `pa68cc`, which hand it on) records the list in the executable;
  `PA68_VEC=LIST` overrides it when the program runs, `PA68_VEC=none` attaches nothing. The session takes `--vec` on
  its own command line (`pa68i --native --vec=cuda`).
- `--vec-memory=AMOUNT` and `PA68_VEC_MEMORY` bound the memory of a device that a program's `VEC` storage may hold:
  a size (`512M`, `2G`), a share of what was free (`75%`), or `default`.
- A device is verified before the layer leans on what it announces: the first program that meets it starts
  `pa68devices` to measure it and keeps the facts in `$XDG_CACHE_HOME/pa68/devices`. `pa68devices` lists the devices
  of a list with their facts; `pa68devices --verify cuda` compares them with the processor on large operands.
- `PA68_VEC_VERBOSE=1` writes a report to the standard error when the program ends: what was attached, why a device
  was not used, and what became of every offer (done on a device, or why not: no operand in `VEC` storage, the model
  chose the processor, beyond the budget, ...).

```sh fragment
pa68nc --vec=cuda prog.a68 -o prog            # CUDA's devices by default
PA68_VEC_VERBOSE=1 ./prog                       # the report on the standard error
PA68_VEC=none ./prog                            # the same program on the processor alone
```

## Testing a program that uses `VEC`

- Run it with `PA68_VEC=none` and with the devices: the outputs must agree byte for byte. A difference is a defect of
  PA/68, never a property of the device.
- When a result is doubtful, run it once with `PA68_VEC=cuda,verify`: the last line on the standard error is
  `pa68 vec: verify: N computations compared, K different`. N must be above 0, and a line that begins with `INCOMPLETE`
  has not checked everything.
- Whether a device did the work shows only in the time and in the report (`offers N: K done on a device`, `bodies N: K
  done on a device`). A test that something runs on a device reads the report, and does not leave the choice to the
  model: `PA68_VEC_TUNE=attach=wait,offload=always` has the devices attached before the program starts, and gives them
  whatever they can compute.
- With nothing attached an operation of `ROWS` pays a load and a branch for the offer; time a program with and
  without `VEC` on the processor alone before believing a difference.
