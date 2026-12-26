# Values, storage and the runtime

How the compiled engines represent values, names, rows and routines, and what the runtime does. Both follow this
description: the C backend (`src/backend/cgen.a68`) and the native one. Where a value crosses between them, they agree
bit for bit.

## The parts

| Part | Where | What it is |
|---|---|---|
| the program's text | written by a backend | one C11 translation unit, or assembly |
| the runtime's header | `rt/c/pa68rt.h` | the representation; it stands at the head of every C text |
| the runtime in C | `rt/c` | tasks, long copies, calls of C, failures |
| the runtime core | `rt/core` | PA/68 text, compiled by the C backend: numbers as text and back, operations on strings, the elementary functions |
| the system layer | `rt/sys` | Rust: the heap, files, the process |

The C backend carries the header with it as `src/backend/cheader.a68`, which `rt/c/gen_cheader.py` writes.

## The chapters

| Your question | Where it is answered |
|---|---|
| Where does a value lie, and what does an assignation do? | [Storage](cabi/storage.md) |
| What is collected, and what must the runtime keep to? | [The heap and the collector](cabi/storage.md#the-heap-and-the-collector) |
| Which bounds may a row have? | [Rows: bounds and sizes](cabi/rows.md) |
| What does the C text of a routine look like? | [Frames and routines](cabi/routines.md) |
| How is a C function called, and what is it given? | [Calls of C functions](cabi/foreign.md) |
| How does C call a routine of the program? | [Callbacks](cabi/callbacks.md) |
| How does a failure leave a routine, a task, a stack? | [Failures](cabi/failures.md) |
| What do groups, loops and futures become? | [Tasks](cabi/tasks.md) |
| How do the constituents of a parallel clause run? | [Parallel clauses](cabi/tasks.md#parallel-clauses) |
| Which worker runs a task, and which one sleeps? | [The pool](cabi/pool.md) |

## Plain values

| ALGOL 68 | C | Notes |
|---|---|---|
| `INT` | `pa_int`: `int64_t` | the word of the platform |
| `LONG INT`, `LONG LONG INT` | `pa_wide`: `__int128` | results through `pa_wadd` to `pa_wmod`, which wrap |
| `SHORT INT` and the shorter ones | `int32_t`, `int16_t`, `int8_t` | computed in `pa_int`, narrowed by `pa_fit_i` |
| `REAL` | `pa_real`: `double` | |
| `LONG REAL`, `LONG LONG REAL` | `pa_lreal`: `long double` | the extended format of the x87 |
| `SHORT REAL` | `float` | computed in `pa_real`, rounded by `pa_fit_f` |
| the two smallest reals | `pa_real` | in the storage of a `double`, rounded by `pa_round_fmt` after every operation |
| `BOOL` | `pa_bool`: `uint8_t` | 0 or 1 |
| `CHAR` | `pa_char`: `uint32_t` | a code point |
| `BITS` | `pa_bits`: `uint64_t` | bit 1 is the most significant (RR 10.2.3.8) |
| `LONG BITS`, `LONG LONG BITS` | `pa_uwide` | the same, counted in 128 |
| `SHORT BITS` and the shorter ones | `uint32_t`, `uint16_t`, `uint8_t` | masked by `pa_fit_b` |
| `VOID` | nothing | in a union it is a tag alone |
| `FILE`, `CHANNEL` | `pa_int` | a handle, a number |

What happens to a result that its size does not hold is in [Checks](cabi/routines.md#checks) and in
[Reals](floating.md).

A denotation of a real stands in the C text with its digits, spelled as C wants it, and the C compiler converts it. One
of `SHORT REAL` is rounded by the backend, so that it is rounded once.

## Values that refer

| ALGOL 68 | C | Notes |
|---|---|---|
| `REF M` | `pa_ref`: `{ void *p; int64_t env; }` | the storage, and the [age](#environ-ages) of its environ; a null pointer is `NIL` |
| `PROC` | `pa_proc`: `{ code fn; pa_frame *env; int64_t scope; }` | the code and the frame of its necessary environ; a null `fn` is an undefined routine |
| `FUT M` | `pa_fut *` | a task's record; null for a future that nobody gave a computation, whose `AWAIT` is `F-undefined-value` |

### The frame of a routine value

It is the frame of the routine the text stands in, or of one further out where the text needs nothing nearer (RR
7.2.2.c).

So a routine that has left the one that made it never reaches through a frame that is gone.

A pure routine that is held as a value, and applies something that can end, has a frame of its own on the heap: its
[frozen environment](ir/captures.md#the-frozen-environment-of-a-pure-routine-text).

## Composed values

| ALGOL 68 | C | Notes |
|---|---|---|
| `[] M`, `[,] M` | `pa_rowN`: `{ char *data; int64_t off; int64_t lw[N], up[N], st[N]; }` | a descriptor: the elements, an offset, bounds and strides; offset and strides in bytes |
| `STRUCT (M1 f, M2 g)` | `struct sK { T1 f1; T2 f2; }` | the fields by position |
| `UNION (M1, M2)` | `struct sK { int32_t tag; union { T1 a1; T2 a2; } u; }` | the tag counts the constituents from 1; 0 is undefined |
| `FORMAT` | `struct s9 { pa_row1 f1, f2, f3; }` | [three hidden fields](transput/pictures.md#a-format) |

`K` is the number of the deflexed mode (RR 4.7.1), so a structure with a flexible row inside and the same without `FLEX`
are one type.

The names `sK` belong to one text. Texts compiled apart agree by the layout, and functions of the runtime are named by
structure.

### Flat and stowed

A mode is *flat* where a plain store copies the whole value: plain values, names, routines, futures, and structures and
unions of these. Every mode with a row in it is *stowed*.

- Dereferencing a name of a stowed mode copies, down to the last element (`copy_K`). So the value is what the name
  referred to at that moment.
- Values never change. Trims, selections and the rowing of a value share its storage.

### The order of a union's constituents

A tag is a place in a list, so every compilation must find the same order. The mode pass sorts the constituents by their
structure (`structural_order` in `src/sema/modes.a68`):

1. the head of the mode: its kind, size, `FLEX` or `PURE`, how many parts it has, selectors by their spelling;
2. then its parts in turn, a union's parts as a set in this same order.

Constituents of a union are never equivalent, so the order is total. Of two that are one value, with and without `FLEX`,
the first is kept.

Sessions, separate compilation and the runtime core lean on this: `tests/repl/union_order.in`.

## Environ ages

Environs are counted as they are entered (`pa_env_counter`). A larger age is newer, and 0 is primal: the heap and the
standard environment.

| Value | Its age |
|---|---|
| a name | that of the environ its storage belongs to |
| a routine | that of its necessary environ: a block, a routine, the control of a loop, a conformity alternative, a clause of labels, or none |
| a future | the newest among the values its body holds, fixed when it is made; 0 where these are plain |
| a stowed value | the newest among its parts (`scope_K`) |

Every scope check at run time compares ages, on every engine.

### Tasks

The counter is a worker's own. A task starts with its creator's count, so its environs are newer than all it captured.

Inside a deterministic body, a constituent of a parallel clause or a format, the body's frame is the limit of a
routine's necessary environ, because what the body captured lies there.

### Modules

The frame of a module takes a new age where an access clause invokes it.

Where the modules of a clause are elaborated once for the program, all of them have the first one's age. On the stack
each has its own.

What that means for a program is in [Between two modules](modules.md#between-two-modules).

## A long real inside a union

No union of a C text has a member of type `long double`, directly or inside a structure, and none may be written. The
one exception is `pa_lreal_shape` in `rt/c/pa68rt.h`, which takes a single long real apart.

### Why

Some C compilers keep a part of a local structure in a register of the type by which the routine reads it (GCC:
[bug 129780](https://gcc.gnu.org/bugzilla/show_bug.cgi?id=129780)). A `long double` has ten bytes of value in sixteen
bytes of storage.

The compiler may then copy the whole union through such a register. If the union holds something else at that moment,
the other six bytes are lost.

- What is lost: the upper bits of a `LONG INT`, the scope of a name, a part of a routine or of a row.
- When: that depends on the compiler, its options and the routine around. A program that runs shows nothing.

### The stored form

| Constituent | Its type inside the union | In | Out |
|---|---|---|---|
| `LONG REAL`, `LONG LONG REAL` | `pa_lreal_boxed`: two integers of 64 bits, the significand, then the sign with the exponent | `pa_lreal_box` | `pa_lreal_unbox` |
| a structure that holds one | `sK_boxed`: the same fields, the long reals among them as integers | `sK_box` | `sK_unbox` |
| any other | its own type | | |

The long reals of a row or behind a name lie elsewhere, so a row and a name need no second form. A union in a structure
needs none either: by this rule it holds no `long double`.

### What stays the same

- Size, alignment and the offsets of the fields are those of the type outside the union. The C compiler compares them
  when it compiles the text.
- The ten bytes go in and out unchanged: a NaN keeps its payload, and a signalling NaN stays one.
- The six bytes behind them are zeros. Where a `long double` has sixteen bytes of value (binary128), both integers are
  whole.

### How it is read, and its tests

On x86-64 `pa_lreal_unbox` loads the ten bytes with one instruction from where the two integers lie. Were the halves put
together in memory first, that load would wait for both stores.

- `tests/tools/unions-check.py` reads the C texts for a `long double` in a union.
- `tests/native/box_test.c` compares the two ways of reading bit for bit.

## State that is shared

| State | Where it is |
|---|---|
| the column of the output, `errno`, the table of descriptors (`PA_STATE`) | declared in the header, defined by the program's text (`PA_PROGRAM`) |
| ages, data stack, task path, the chain of frames, the C function that runs (`PA_TLS`) | thread-local, one for each worker; a native program reads them as `%fs:name@tpoff` |

`main` calls `pa68rt_init`, which elaborates the units of the runtime core that its exports need, before the program's
modules: [The units of a runtime core](native/frames.md#the-units-of-a-runtime-core).
