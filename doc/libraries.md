# The library

PA/68 comes with a library of modules, written in PA/68 itself.

- A program names the modules it uses in an access clause, and the compiler finds them by their names.
- Nothing is linked unasked.
- No module adds an operator that changes what a program of the Report means.

```algol68 program
ACCESS PARALLEL, TEXTS
BEGIN
  [] REAL prices = (2.5, 4.0, 1.25);
  print ((fixed (sum_real (prices), 0, 2), newline));
  [] STRING parts = split ("red,green,blue", ",");
  print ((parts[2], newline))
END
```
```output
7.75
green
```

## The modules

| Module | What it is for | Described in |
|---|---|---|
| `ROWS` | elementwise arithmetic on rows of numbers | [Rows of numbers](libraries/rows.md) |
| `PARALLEL` | maps, reductions, scans and sorts | [Rows of numbers](libraries/rows.md) |
| `TEXTS` | searching, counting, cutting, joining and replacing | [Texts and characters](libraries/texts.md) |
| `CHARS` | classes of characters and their case, for all of Unicode | [Texts and characters](libraries/texts.md) |
| `ENCODINGS` | texts as UTF-8 bytes and back | [Texts and characters](libraries/texts.md) |
| `CTEXTS` | texts for C functions and from them | [Texts and characters](libraries/texts.md) |
| `RANDOM` | random numbers from a seed | [below](#random-random-numbers-from-a-seed) |
| `KERNELS` | searching and counting over a long range, for the other modules and for routines of your own; its names [may change](#what-stays) | [Kernels](libraries/kernels.md) |

`CHARTABLES` belongs to `CHARS` and has nothing for a program.

### Where to read on

- [How a module is found](modules.md#how-a-module-is-found), and how to give the compiler a library of your own
- [The platform record](libraries/kernels.md#the-platform-record): what a routine can know of the machine
- [How the library works](libraries/inside.md), for whoever changes it
- [The runtime's vector kernels](libraries/inside.md#the-runtimes-vector-kernels), for whoever changes those

## What holds for every routine

### Deterministic bodies may use the library

What a module publicizes is a `PURE PROC` or a `PURE OP`. So it may be used in a `DPAR`, a `DPAR FOR`, an `ASYNC` clause
and a pure routine.

The exceptions are the routines of `CTEXTS` but `c_text_in`: they call C or make storage for it.

### Results do not depend on engine or workers

A result is the same on every engine and with any number of workers, to the last bit.

A compiled program has one worker unless you give it more (`PA68_WORKERS=8 ./program`). Several workers share the work
on a long row. That changes the time alone.

### Bounds

- What `ROWS` and `PARALLEL` make of a row keeps that row's bounds.
- Every other row that a routine makes, and every text, starts at one.

### Rows without elements

A row without elements may have any bounds, also `[max_int : - max_int]`. Every routine takes such a row as empty.

Take the number of elements from `ELEMS a` in routines of your own. The difference `UPB a - LWB a` of such bounds may
lie beyond the integers.

### Rows and texts in variables

A row taken from a variable is a value from the call on.

- The routines of `ROWS` and `PARALLEL` read a row variable where it stands.
- Most routines on texts get a copy of a text that is in a variable, at every call.

To search one long text many times, hold it as a value and give that:

```algol68 program
ACCESS TEXTS
BEGIN
  STRING text := "";
  FOR i TO 1000 DO text +:= "abcdefghij" OD;
  [] CHAR held = text;
  INT found := 0;
  FOR c FROM ABS "a" TO ABS "j" DO (find_char (held, REPR c) > 0 | found +:= 1) OD;
  print ((whole (found, 0), newline))
END
```
```output
10
```

### Failures inside the library

- A failure has the class it would have in your own text.
- Its position is a line of the library, and its task path names the library's tasks. Both may differ from one release
  to the next.
- A failure in a routine you handed over is placed in your text.

## Your names and the library's

### What stays

A name that a module of the library publicizes keeps the mode and the meaning that these documents give it.

What `CHARS` says of a character, and where `words` divides a text, follows the version of Unicode that
`unicode_version` names.

`CHARTABLES` and `KERNELS` serve other modules of the library. Their names may change or go.

### What a later release may add

A later release may add names to a module. A program that accesses the module may then be refused, or one of its names
may mean the new declaration.

### Whose name it is

| Where your declaration stands | What the name means inside the access clause |
|---|---|
| inside the access clause | yours |
| outside it | the library's |
| in a module of yours, `ACCESS MINE ACCESS TEXTS (...)` | the library's |
| in a module of yours, `ACCESS TEXTS ACCESS MINE (...)` | yours |
| in a module of yours, `ACCESS MINE, TEXTS (...)` | the clause is refused (`E-MOD-3`), also where nobody uses the name |

A file of yours with the name of a library's module is found first, so its module takes the place of the library's.

The two cases that are the library's change a result without an error. The compiler warns of both:

```algol68 warns W-hidden
BEGIN
  MODULE Mine = DEF PUB PROC lines = ([] CHAR s) INT: 100; SKIP FED;
  PROC compare = ([] CHAR a, b) INT: 42;
  ACCESS TEXTS (print ((whole (compare ("a", "a"), 0), newline)));
  ACCESS Mine ACCESS TEXTS (print ((whole (UPB lines ("a"), 0), newline)))
END
```
```output
0
1
```

### What to write

Declare your own names inside the access clause, and access your own modules inside the library's. What a later release
adds then changes nothing:

```algol68 program
ACCESS TEXTS
BEGIN
  MODULE Mine = DEF PUB PROC lines = ([] CHAR s) INT: 100; SKIP FED;
  PROC compare = ([] CHAR a, b) INT: 42;
  print ((whole (compare ("a", "a"), 0), newline));
  ACCESS Mine (print ((whole (lines ("a"), 0), newline)))
END
```
```output
42
100
```

## `RANDOM`: random numbers from a seed

The Report's `random` changes a state that the whole program shares, so a deterministic body cannot use it.

The generator of `RANDOM` keeps its state in a value, the seed. Every draw yields the next seed beside the number.

### The names

| Name | Mode | Yields |
|---|---|---|
| `Seed`, `Draw` | `BITS`, `STRUCT (Seed next, REAL value)` | |
| `seed_of (n)` | `(INT) Seed` | a seed made of an integer |
| `draw (s)` | `(Seed) Draw` | the next seed and a number from 0 up to, not including, 1 |
| `next_seed (s)`, `random_value (s)` | `(Seed) Seed`, `(Seed) REAL` | the two halves of `draw` |
| `random_row (s, n)` | `(Seed, INT) [] REAL` | the first `n` numbers |
| `nth_seed (s, k)` | `(Seed, INT) Seed` | the seed after `k` draws |

```algol68 program
ACCESS RANDOM
BEGIN
  Seed state := seed_of (1998);
  BOOL inside := TRUE;
  TO 1000 DO
    Draw d = draw (state);
    state := next OF d;
    inside := inside AND value OF d >= 0.0 AND value OF d < 1.0
  OD;
  print ((inside, newline))
END
```
```output
T
```

### Choosing a seed

Any integer makes a good seed. The same seed gives the same numbers on every engine.

[Random numbers](libraries/random.md) describes the generator, and the Report's generators in the standard prelude.

## Names that belong to the implementation

Identifiers, selectors and mode indications that begin with `pa68` belong to the implementation. The library and the
standard prelude use them for what they do not offer.

No program may rely on such a name or declare one, but for what these documents offer, as
[the platform record](libraries/kernels.md#the-platform-record). What the others stand for can change without notice.

- Underscores do not count: `pa68_key` and `pa68key` are the same.
- A program can meet such a name all the same. Two structures with the same selectors and modes have one mode, whoever
  writes them.

## How this is checked

| Check | What it does |
|---|---|
| `make check-lib` | runs `tests/lib` on the reference interpreter, natively and through C against the same expected outputs, and compares `CHARS`, `ENCODINGS` and the generators of random numbers with other implementations |
| `make check-workers` | runs the tests with one worker and with many, and reads from the pool's report that long ranges were searched, cut and made by tasks |
| `make check-library` | holds the names of the modules and their modes to `tests/library.frozen` |
| `make check-docs` | runs the examples of these documents |

`tests/lib/flat_rows.a68` gives every routine rows without elements.
[How the library works](libraries/inside.md#what-each-check-holds) says what each check holds.
