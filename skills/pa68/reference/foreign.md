# Calling C

A C function or object is reached through a formal hole, `NEST C "symbol"`, which stands where a value of a mode is
required and takes that mode. The specification is `spec/foreign_interface.md`: section 3 maps the modes, section 10
has the codes `E-FFI-n`, section 12 says what is built. It works on every engine: the compiled ones call the
function by the platform's convention, the reference interpreter finds it among the symbols of its process.

```algol68 program
BEGIN
  PROC (REAL, INT32) REAL c_ldexp = NEST C "ldexp";       { double ldexp (double, int) }
  PROC (REAL, REF INT32) REAL c_frexp = NEST C "frexp";   { double frexp (double, int *) }
  MODE Division = STRUCT (INT quot, rem);
  PROC (INT, INT) Division c_ldiv = NEST C "ldiv";        { ldiv_t ldiv (long, long) }
  INT32 e;
  REAL m = c_frexp (12.0, e);
  Division d = c_ldiv (17, 5);
  print ((fixed (m, 0, 3), " ", whole (e, 0), " ", fixed (c_ldexp (0.75, SHORT 4), 0, 1), " ",
          whole (quot OF d, 0), " ", whole (rem OF d, 0), newline))
END
```
```output
.750 4 12.0 3 2
```

## Holes

- Required as a routine (`PROC (P...) R c_f = NEST C "f"`), the hole yields a routine that calls the function. A
  call of an identifier declared so is the C call itself, in place.
- Required as a value (`INT32 n = NEST C "optind"`), it is the value of the C object when the hole is elaborated;
  `"&optind"` with a name mode (`REF INT32 p = NEST C "&optind"`) is the object's name, through which the program
  reads and writes the object itself. A hole as the body of a routine text (`PROC now = INT32: NEST C "optind"`)
  reads at every call. A thread's own object is no symbol and cannot be reached; `errno` has a routine, `c_errno` below.
- The denotation is a C identifier, with `&` before it for a name (`E-FFI-9` otherwise).
- The compiler checks that the modes map, not that they are the function's types: a mismatch is undefined, outside
  the language. Declare the C type in a comment beside the hole.
- A C function that reads where it must not, divides an integer by zero or aborts ends the program by the signal (139, 136,
  134 in a shell), behind the program's output, with the call's place: `prog.a68:12:7: error E-RT-2: a segmentation fault
  (SIGSEGV) while the C function strcpy ran in task main`.

## Modes that map

| PA/68 | C |
|---|---|
| `BOOL` | `bool` |
| `CHAR` | `uint32_t`, a code point: not a byte |
| `INT8`, `INT16`, `INT32`, `INT64`, `INT128` (`SHORT SHORT SHORT INT` ... `LONG INT`) | `int8_t` ... `__int128`; a C `int` is `INT32`, a `long` and a `size_t` are `INT64` (`INT`) |
| `BITS8` ... `BITS128` | `uint8_t` ... `unsigned __int128`; a byte is `BITS8` |
| `REAL32`, `REAL64`, `REAL80` (`SHORT REAL`, `REAL`, `LONG REAL`) | `float`, `double`, `long double` |
| `FOREIGN` | `void *`: an opaque handle; `null_foreign` is the null pointer, `address OF h` its bits |
| a structure of such fields (`COMPL` among them) | the `struct` with the platform's layout, by value both ways |
| `REF M`, `M` a scalar or a structure | `M *`, lent for the call; `NIL` is the null pointer |
| `[] M` or `REF [] M`, `M` a scalar, as a parameter | three parameters: `M *elements, size_t length, ptrdiff_t stride` (in elements); lent for the call, written through a `REF` only |

A value of another size is not coerced: an `INT32` parameter takes `SHORT 4`, `SHORTEN n`, or a value of that mode.
What never maps (`E-FFI-2`): unions, rows of more than one dimension, rows as results, `REF FLEX` (so not a
`STRING` variable: its descriptor may be replaced), `FILE`, `SEMA`, `FUT`, routine values. Variadic functions
(`printf`) have no mapping. A routine is a parameter of a C function as its callback (below).

```algol68 refused E-FFI-2
BEGIN
  PROC (REF STRING) VOID c_fill = NEST C "fill";
  SKIP
END
```

## What a call lends

- A name or a row given to a function is lent for the call: the function may read it, and write what a name refers
  to and the elements of a row behind a name. It may not keep the address beyond the call (nothing can check
  that).
- A function that takes a pointer to a first element and a count beside it (`memset`, `read`, `write`) is given the
  name of the first element written as a subscripted row, `bytes[1]`: then the whole row is lent. The name of an
  element given otherwise (`REF S e = row[i]; c (e)`) lends that element only.
- The name of an element of a flexible row is transient and cannot be lent (`E-MODE-145`): copy the elements into a
  fixed row, lend that, and copy back.
- A function that is to write is declared with a name parameter and given a name of the program's own storage.
- A C function sees zeros in the bytes of what it is given that hold no value (the padding of a structure, the six
  bytes of a `long double` behind its ten).
- What a program has written through its own transput comes before what a C function writes to the same descriptor
  itself; a line the program has not finished stays the program's until it ends it.

```algol68 program
ACCESS CTEXTS
BEGIN
  PROC (REF BITS8, INT32, INT) FOREIGN c_memset = NEST C "memset";   { void *memset (void *, int, size_t) }
  [1 : 6] BITS8 bytes;
  FOREIGN at = c_memset (bytes[1], SHORT 65, 3);
  c_memset (bytes[4], SHORT 66, 3);
  print ((c_text_in (bytes), newline))
END
```
```output
AAABBB
```

## Texts for C

A C function takes a text as bytes with a zero behind them and gives one back as a pointer into its own memory. The
library module `CTEXTS` has both ways: `c_string (s)` is a new row with the UTF-8 bytes of `s` and a zero, whose
first element `c_string (s)[1]` is the pointer for a `REF BITS8` parameter (`char *`); `c_text_at (p)` is the text at
a handle, `c_bytes_at (p, n)` so many bytes there, `c_text_in (row)` the text in a row a function was lent to fill (up
to its first zero).

```algol68 program
ACCESS CTEXTS
BEGIN
  PROC (REF BITS8, REF BITS8, INT32) INT32 c_setenv = NEST C "setenv";   { int setenv (const char *, const char *, int) }
  PROC (REF BITS8) FOREIGN c_getenv = NEST C "getenv";                   { char *getenv (const char *) }
  INT32 done = c_setenv (c_string ("GREETING")[1], c_string ("hello")[1], SHORT 1);
  print ((c_text_at (c_getenv (c_string ("GREETING")[1])), " ", whole (done, 0), newline));
  FOREIGN none = c_getenv (c_string ("PA68_NO_SUCH_VARIABLE")[1]);
  print ((address OF none = address OF null_foreign, newline))
END
```
```output
hello 0
T
```

A C function that fails leaves the reason in `errno`. `c_errno` of `CTEXTS` reads it: `INT error = c_errno` right behind the
call, before the next C function, transput or a wait. `c_error_text (error)` is the C library's text for it, and
`clear_c_errno` sets it to 0 before a function that tells an error by `errno` alone (`strtol`).

```algol68 program
ACCESS CTEXTS
BEGIN
  PROC (REF BITS8) INT32 c_chdir = NEST C "chdir";   { int chdir (const char *) }
  IF c_chdir (c_string ("/no/such/directory")[1]) < SHORT 0 THEN
    INT error = c_errno; print ((whole (error, 0), " ", c_error_text (error), newline))
  FI
END
```
```output
2 No such file or directory
```

## Pure and blocking functions

- A routine of an unmarked hole is an ordinary `PROC`: it cannot be called inside a deterministic body or a pure
  routine text (`E-EFF-4`, `E-CAP-1`).
- A hole marked `PURE` in a position that requires a `PURE PROC` is the programmer's word that the function reads
  its arguments and nothing else, writes only what they lend it, and gives equal results for equal arguments:
  `PURE PROC (REAL) REAL c_floor = NEST PURE C "floor"`. It may then be called in bodies and pure routines, on many
  threads at once. A function that keeps anything between calls (a buffer, a generator's state, `errno`) is not
  pure. The mark where no pure routine is required is `E-FFI-5`; an unmarked hole where one is required, `E-FFI-4`.
- What rests on that word is written down. The interface of a module compiled by itself marks every pure routine
  `verified`, `verified-over-trusted` or `trusted` (`grep '^pure' BASE.pa68i`), and `readelf -p .pa68 PROGRAM` names the
  C functions a program takes for pure (`pa68 trusts floor`).
- A hole marked `BLOCKING` says that the function may wait (`read` of a pipe, `sleep`): the collector does not wait
  for it, and the other constituents of a parallel clause go on while it waits. Only the program's own task calls
  it, never a body. When such a call comes home, relative to the others, is a matter of time: let nothing the
  program prints depend on it. A hole has one mark.

```algol68 program
BEGIN
  PURE PROC (REAL) REAL c_floor = NEST PURE C "floor";
  [] REAL floors = DPAR FOR i TO 3 DO c_floor (i * 1.5) OD;
  print ((fixed (floors[1], 0, 0), " ", fixed (floors[2], 0, 0), " ", fixed (floors[3], 0, 0), newline))
END
```
```output
1 3 4
```

```algol68 refused E-EFF-4
BEGIN
  PROC (REAL) REAL c_floor = NEST C "floor";
  [] REAL floors = DPAR FOR i TO 3 DO c_floor (i * 1.5) OD;
  SKIP
END
```

```algol68 refused E-FFI-4
BEGIN PURE PROC (REAL) REAL c_floor = NEST C "floor"; SKIP END
```

```algol68 refused E-FFI-5
BEGIN PROC (REAL) REAL c_floor = NEST PURE C "floor"; SKIP END
```

```algol68 program reader.a68
ACCESS CTEXTS
BEGIN
  PROC (INT32, REF [] BITS8) INT c_read = NEST BLOCKING C "read";   { ssize_t read (int, void *, size_t): the row is its buffer and its length }
  [1 : 64] BITS8 buffer;
  INT got = c_read (SHORT 0, buffer);
  print ((whole (got, 0), " [", c_text_in (buffer[1 : got]), "]", newline))
END
```
```output
0 []
```

```sh run
"$PA68"/pa68nc reader.a68 -o reader && printf 'abc' | ./reader
```
```output
3 [abc]
```

## Callbacks

A routine given where a routine parameter of a C function is required reaches C as a function pointer that is valid for
the call (a C function that keeps it and calls it later ends the process). Its parameters are values with a C type or
names of them (a pointer C gives: a name of the callback's own scope), its result `VOID` or a value with a C type; a
hole marked `PURE` takes pure routines only (`E-FFI-14`).

```algol68 program
BEGIN
  MODE Cmp = PROC (REF INT, REF INT) INT32;
  PROC (REF INT, INT, INT, Cmp) VOID c_qsort = NEST C "qsort";
  REF [] INT data = HEAP [1 : 5] INT := (4, 1, 5, 2, 3);
  c_qsort (data[1], UPB data, 8, (REF INT a, REF INT b) INT32: SHORTEN SIGN (a - b));
  FOR i TO UPB data DO print ((" ", whole (data[i], 0))) OD; print (newline)
END
```

```output
 1 2 3 4 5
```

A jump or a failure that would leave a callback through the C function's frames waits until the C function returns;
meanwhile every callback of that call, whichever thread asks for it, yields its pending value to C without running:
zeros, or what the hole's pending part says (`NEST C "for_each" PENDING SHORTEN 1` for a C loop that stops on nonzero;
`E-FFI-16` where it does not fit).

A callback that C keeps beyond the call (an event loop, a table of handlers) is a durable trampoline: the program
declares the intrinsics for the signature, `callback` yields a `FOREIGN` handle that a C parameter of that type takes,
and `release callback` ends it (a call after that, or after the routine's environ has ended, fails; so does a second
release of one handle). The intrinsics are routine texts of identity declarations, not of operators (`E-FFI-15`).
`NEST PA68` is written in PA/68's own dialect (a bold word with digits: not under `--gnu`).

```algol68 program
BEGIN
  MODE Cmp = PROC (REF INT, REF INT) INT32;
  PROC durable = (Cmp c) FOREIGN: NEST PA68 "callback";
  PROC undurable = (FOREIGN f) VOID: NEST PA68 "release callback";
  PROC (REF INT, INT, INT, FOREIGN) VOID c_qsort = NEST C "qsort";
  FOREIGN descending = durable ((REF INT a, REF INT b) INT32: SHORTEN SIGN (b - a));
  REF [] INT data = HEAP [1 : 5] INT := (4, 1, 5, 2, 3);
  c_qsort (data[1], UPB data, 8, descending);
  c_qsort (data[1], 3, 8, descending);
  undurable (descending);
  FOR i TO UPB data DO print ((" ", whole (data[i], 0))) OD; print (newline)
END
```

```output
 5 4 3 2 1
```

## Libraries

A library the program needs is named in a pragmat, `PR link "name" PR` (the name the linker's `-l` takes: `m` for
the mathematical library), in any unit of the program; `-L DIR` says where it lies. The compiling wrappers link it,
the run wrappers and the interpreters load it before the program runs, and a session (`pa68i`, `--native` too)
those of the units given with `--standard` and `--prelude` before its first prompt, those of an input before the
input runs. A library that is not found is a link error: nothing is run. So is a C function or object of a hole that no
library of the program has (the libraries of its link pragmats, the C library and its companions), also where the
hole stands in a routine that is never called, and a thread-local object (`errno`), which a hole cannot name (`c_errno`, above). The
system's linker decides on every engine (the interpreters ask it too, so they need the C compiler for such a
program): the libraries may be named in any order, a symbol two libraries define is the first one's, and each library
is part of the program whether or not the program calls a function of it.

```algol68 program cube.a68
PR link "m" PR
BEGIN
  PROC (REAL) REAL c_cbrt = NEST C "cbrt";   { double cbrt (double) }
  print ((fixed (c_cbrt (27.0), 0, 1), newline))
END
```
```output
3.0
```

```sh run
"$PA68"/pa68nc cube.a68 -o cube && ./cube
```
```output
3.0
```
