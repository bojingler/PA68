# The extension libraries

Foundation §9.4 introduces extension libraries through the library prelude, separated from the Report
environment and never adding an overload that changes Report-profile operator identification. The first
three live in `rt/lib/` as modules. A library is never linked implicitly: a program names the modules it
uses in an `ACCESS` clause, and the compiler finds them by their names (below). Everything they export is
`PURE`, so it is usable inside deterministic bodies.

## How a module is found

A module that a unit accesses and that no unit given to the compiler defines is looked for
(`spec/modules.md` §6; every tool that reads a program does it, the interactive engine at every input).
The module `ROWS` is the file `rows.a68` or `rows.a68.md` (its base name: the indicant in lower case) that
defines it, the first one in these directories:

1. the working directory,
2. the directory of the program,
3. the directories of the options `-I DIR` and `-L DIR`, as they were given,
4. the directories of the environment variable `PA68_LIB`, separated by colons,
5. the library of the installation: the directory `lib` beside the directory of each prelude
   (`rt/lib` beside `rt/prelude/standard.a68`).

```
pa68nc --prelude rt/prelude/standard.a68 prog.a68 -o prog      # prog.a68: ACCESS ROWS, PARALLEL BEGIN … END
pa68run --prelude rt/prelude/standard.a68 -I ../mylib prog.a68
```

A file of that name which holds something else is passed over (a program `rows.a68` that accesses `ROWS`
finds the library's). A module found is PA/68 text, like a prelude; the modules it accesses are looked for
in turn. It is activated once, before the first unit that accesses it and after the modules it accesses
itself. A module that nobody defines is the error `E-MOD-2`, which lists the directories searched; modules
found that access each other in a cycle are `E-MOD-8`. A module may still be given as a prelude
(`--prelude rt/lib/rows.a68`): what is given is not looked for. Not there yet: visibility through the
`ACCESS` clause alone (a unit sees every publicised declaration of the units before it), the module map,
interface files and separate compilation.

## The platform record (in the standard prelude)

A routine that decides by the size of its argument how to work (serially, in parallel, past the caches) needs a few
facts about the machine it runs on, at run time: a library is compiled once and runs on more than one machine. The
standard prelude holds them as a value, `pa68_platform`, of the mode

```
MODE Pa68Platform = STRUCT (INT cache_line,              # bytes #
                            [1 : 3] INT cache_size,      # the data or unified cache of level 1, 2, 3 in bytes; 0: none #
                            [1 : 3] INT cache_sharers,   # the processors that share one cache of that level; 0: none #
                            INT processors);             # the processors on line #
```

read from the system when the prelude is elaborated (Linux: `/sys/devices/system/cpu`; about sixty microseconds of
a program's start), with the values of the generic processor where a system reports nothing (a line of 64 bytes,
32 KiB and 512 KiB for one processor, no third level, one processor). This is all the tune-in a program does: the
tune file of `pa68tune` is the compiler's, and what cannot be read is measured by the kernel that needs it (the long
copy measures in how many workers it gains from). The text that reads the record is PA/68 (`rt/prelude/platform.a68`),
one for every engine, so the engines agree on it. It is a value: a `PURE` routine and a deterministic body may read
it (`cache_line OF pa68_platform`). The names are the implementation's and no part of the Report's environment; no
result of a program may depend on these values, only its time.

## `ROWS` (`rt/lib/rows.a68`): elementwise operations and scalar broadcasting

| Export | Modes | Meaning |
|---|---|---|
| `+ - * /` | `([] REAL, [] REAL) [] REAL` | elementwise; the result keeps the left operand's bounds |
| `+ - *` | `([] INT, [] INT) [] INT` | elementwise |
| `+ - * /` | `([] REAL, REAL)`, `(REAL, [] REAL)` (no `REAL / [] REAL`) | scalar broadcasting |
| `+ - *` | `([] INT, INT)`, `(INT, [] INT)` (`-` only with the row first) | scalar broadcasting |
| monadic `-`, `ABS` | `[] REAL`, `[] INT` | elementwise |
| `WIDEN`, `ENTIER`, `ROUND` | `[] INT → [] REAL`, `[] REAL → [] INT` | elementwise conversions |

Effects: none beyond the element operations' own (integral overflow under the check, real exceptions).
Failure classes: `bounds` when the right operand is shorter than the left.

## `PARALLEL` (`rt/lib/parallel.a68`): deterministic parallel algorithms

| Export | Modes | Tree |
|---|---|---|
| `map_real`, `map_int`, `map_real_int` | `([] M, PURE PROC (M) N) [] N` | one child per element (`DPAR FOR`) |
| `reduce_real`, `reduce_int` | `([] M, PURE PROC (M, M) M f, M unit) M` | `f` over a balanced binary tree: the range split so that the first (n + 1) OVER 2 of its n elements are on the left, recursively; the unit for an empty row |
| `sum_real`, `sum_int`, and `real_plus`, `real_times`, `real_max`, `real_min`, `int_plus`, `int_max`, `int_min` | | the reductions of the standard operations |
| `scan_real`, `prefix_sums` | `([] REAL, PURE PROC (REAL, REAL) REAL) [] REAL` | inclusive prefixes with the same tree: the prefixes of each half, the right ones combined with the left half's total |
| `sort_real`, `sort_int` | `([] M) [] M` | merge sort, the halves as `DPAR` children, a serial stable merge |

**Tree parameters** (Foundation §5.12.3 item 7): the shape of every tree is a function of the number of
the operand's elements alone (a row with negative bounds reduces as the same values do at bounds from one;
until X19 the midpoint was `(lo + hi) OVER 2`, which rounds towards zero, and a reduction of a row with
negative bounds never ended). The trees of one to four elements are written out in the library and the
sums have trees of their own with `+` in place, so a reduction calls no routine for every element:
`sum_real` of 8 million elements takes 0.39 s with one worker (1.42 s before; the plain loop 0.19 s) and
0.12 s with 16. `parallel_leaf` (1024) is the size below which the halves are elaborated serially in the
same shape; it is a performance parameter and changes no result. Floating-point reductions therefore
yield the tree's association, not the left-to-right one, and are reproduced bit for bit by every engine
(`tests/lib/parallel.a68` compares `sum_real` with the tree evaluated by hand).

## `RANDOM` (`rt/lib/random.a68`): a seeded, value-returning generator

`Seed` is a `BITS` state, `Draw` a `STRUCT (Seed next, REAL value)`. `seed_of (INT)` makes a seed,
`next_seed` steps xorshift64* (BITS operations only: no integral overflow), `value_of` gives the state's
top 53 bits as a `REAL` in [0, 1), `draw` steps and yields both, `random_row (seed, n)` n values,
`nth_seed (seed, k)` the k-th successor. The Report's `random` and `last random` keep shared state and
are ineligible in deterministic bodies (`doc/purity.md`); this generator is usable there because its
state is a value.

## Tests

`make check-lib` runs `tests/lib/*.a68` under the three engines against shared goldens; the tests name no library
file, the modules are found by their names. `tests/mod` holds the tests of the search itself (modules beside a
program, in a directory of `-I` and of `PA68_LIB`, a Markdown module, a missing module, a cycle).
`tests/run/platform.a68` checks what the platform record must say on every machine and reads it in a pure routine
and a parallel loop; `tests/run/platform_values.a68` prints its values, on which the differentials compare the
engines.
