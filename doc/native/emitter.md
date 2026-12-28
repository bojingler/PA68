# The emitter

How the IR becomes assembler text, for whoever changes `src/backend/amdsysv.a68`. [The native backend](../native.md)
leads to the other subjects.

## What it shares with the C backend

Values, frames, environ ages and the runtime are those of `doc/cabi.md`. So both engines link with the same runtime, and
their runs can be compared program by program.

## The runtime without a C compiler

### Entry points

The C backend puts the helpers of `rt/c/pa68rt.h` in place. The native backend calls them by symbol: `rt/c/pa68entry.c`
exports every one as `pa_x_NAME`. `rt/c/gen_entry.py` generates that file.

### Positions

Every unit of C has a node table of its own. The library prints the program's positions through `pa_pos_hook`, which the
program's `main` sets.

### Mode descriptors

There is one `pa_desc` for each canonical mode (`rt/c/pa68desc.h`). It has

- the kind, size, alignment and number of components;
- flags: a plain store copies the value (`PA_F_FLAT`), it may carry an age (`PA_F_SCOPE`), it is flexible (`PA_F_FLEX`),
  an assignation compares bounds (`PA_F_BOUNDED`);
- flags for the runtime's own questions: no pointer in a value (`PA_F_PLAIN`), zeros are a new value (`PA_F_ZEROS`), a
  generator has no bounds (`PA_F_UNBOUND`);
- the place of a union's value, and the offsets of a structure's fields;
- the descriptors of the element, the components, and the deflexed mode;
- the spelling of the mode.

They are also the layout maps of the collector. `tests/native/desc_test.c` holds them and the routines below.

### Routines driven by descriptors

These in `rt/c/pa68desc.c` are the general forms of what the C backend writes for each mode:

| Routine | What it does |
|---|---|
| `pa_init_d` | writes the zero pattern of the mode |
| `pa_copy_d` | copies a value, with fresh storage for its elements |
| `pa_scope_d` | finds the newest age among the names, routines and futures inside |
| `pa_assign_d` | assigns as RR 5.2.1.2.b says, with the comparison of bounds |
| `pa_straighten_count_d`, `pa_straighten_fill_d` | straighten a value or a name into a transput list |

### Helpers for the native backend alone

`rt/c/pa68native.c`, with the prefix `pa_n_`: forms that the C backend writes in place, such as rows of characters,
storage for generators, and packing.

### The program unit

`rt/c/pa68main.c` is linked into every native program. It holds the shared state and `main`, which calls the emitted
`pa_native_entry`.

## The text

### Its form

GNU assembler for x86-64 System V. A comment stands before each routine (`# routine N: kind at unit:line:column`) and
before each instruction (`# %i op a b c`).

### Names in it

Names of files and modes come from the program, so they may have any character.

- Between quotes, a quote, a backslash and a newline are escaped (`quoted`; in the C text `q`).
- In the C text, every other control character is written in octal.
- In a comment, a newline becomes a blank. In a comment of the C text, the mark that ends one is broken up.

A new place that writes a name goes through one of these routines. `tests/tools/names-check.py` runs a program whose
file name has all of them.

### Writing it

A line is a display of its pieces (`line ((...))`), never a sum of strings: every `+` would make a new string. A mode is
spelled through a name of the table, not through a copy.

An `xor` that makes a zero writes the flags. So it must not stand between a comparison and what reads it.

`tests/tools/needs-check.py` bounds what the compiler holds for the native text by what it holds for the C text.

## Values and frames

### The frame

Every value of the IR has a place in the frame of its routine, laid out by the C rules (`src/backend/cabi.a68`). In
order:

1. the head: static link, age, depth, the collector's link, the frame map, marks and ages of the brackets;
2. where a jump comes to the routine, a jump buffer and the top of the routine's own data stack;
3. the places of declarations;
4. scratch areas;
5. the places of values: first those that may point, then the plain ones.

### How large it can be

A size, an offset and the extent of a frame are signed numbers of 32 bits in the text. `c_size_most` in
`src/backend/cabi.a68` is the first size that has none, 2^31 - 16.

A size of that much and more is `c_size_most`, and `size_sum` adds sizes so that no sum passes it. A number that stands
for more than itself gets into no text.

The emitter refuses such a mode, such a frame and such an argument area before it writes a body (`E-MODE-148`). What
that means for a program is in [the manifest](../../spec/manifest.md#values-of-two-gibibytes).

### Registers

| Register | Use |
|---|---|
| `%r12` | the frame |
| `%rbx` | the pointer to a hidden result, and in a thunk the task |
| `%r13`, `%r14` | bases of indirect values |
| the others | scratch, except for [values with a register of their own](loops.md#real-homes) |

### Indirect values

A dereferenced structure whose fields alone are used need not be copied: each field is read through the name where it is
wanted. The base of the read is in `%r13` or `%r14`.

Nothing between the dereferencing and the last use may write: no assignation, no call, no loop, and no poll. At a poll the
routine of a durable callback may run ([Calls from other threads](../cabi/callbacks.md#calls-from-other-threads)).

### Static frames

The frame of the program, and of a module that is elaborated once, is a symbol in `.bss`.

### Tables

Descriptors and tables of pointers lie in `.data.rel.ro`. A position-independent executable has no relocations in its
text.

## Calls

### Arguments

They follow the System V rules. `classify` in the module `CABI` has them, and the reference interpreter uses the same
for its calls of C.

- Eightbytes of integers and of reals go into registers.
- A `LONG REAL` and structures larger than two eightbytes go onto the stack, aligned as their type is.
- The static link is the first integer argument, behind a hidden pointer.

### Results

- One of two eightbytes has each in the next register of its own class.
- A structure that is one long real comes on the x87 stack.
- One that fits no register goes through the hidden pointer.
- One of 3, 5 to 7 or 9 to 15 bytes is stored through scratch, so that no byte beside it is written. In a thunk that
  scratch is the thunk's own.

### Extension

Small integers are sign extended in their registers. Bits, truth values and characters are zero extended.

## Operations

### Rows

- A generator calls `pa_n_init_storage` with its bounds. A row that cannot be had is refused before storage is taken
  ([Rows: bounds and sizes](../cabi/rows.md)).
- A dimension has no elements where the upper bound is less than the lower one. The flags of the comparison decide that,
  never the sign of a difference, which may have wrapped.
- The upper bound of a trim is worked out in place. Where a step leaves the integers, `pa_x_trim_up` does it exactly.
- `pa_x_check_index` and `pa_x_check_trim` test subscripts and trims.

A count or a length that no row can have is refused by a routine of the runtime:

| Routine | Whose |
|---|---|
| `pa_x_loop_count` | the turns of a `DPAR FOR` |
| `pa_n_times_room` | a text taken n times |
| `pa_x_width_room` | a number laid out in a width |

### Names that are NIL

A name is tested where its referent is used, and `NIL` there is `F-nil-dereference`. No test is written for a name that
cannot be `NIL`:

- what a generator yields;
- a subname, the name of an element or a field. The name it was taken from has been tested;
- the name of a variable whose bounds are asked, as at the head of most loops.

An element or a field of a row or structure *value* is no subname. It is a value of the program's and may be `NIL`.

`tests/rows/nil.a68` has the uses of a name by where the name comes from. `tests/tools/cold-check.py` reads from the native
text that a variable's bounds are not tested.

### Deterministic constructs

Each unit of a `DPAR`, body of a `DPAR FOR` and clause of an `ASYNC` has a record of its captures on the heap, and a
thunk `pa_thI`.

The thunk copies the record into its frame, calls the body, and stores the value.

| Construct | Runtime |
|---|---|
| `DPAR` | `pa_x_spawn` for each unit, then a join |
| `DPAR FOR` | `pa_x_dpar_for` |
| `ASYNC` | `pa_n_new_fut` |
| `AWAIT` | `pa_await_value` |

The constituents of a `PAR` are no tasks of the pool. `pa_x_par` runs them as fibers of the main thread.

### State of a thread

It is addressed as `%fs:NAME@tpoff`: the top of the data stack, the counter of ages, the chain of frames, the path of
the task.

### Holes

| Operation | How |
|---|---|
| integers | in place, or through entries that see an overflow; 128 bits through `pa_x_w...` |
| reals | in SSE registers; FP8 and FP4 are rounded behind every operation |
| `LONG REAL` | on the x87 stack |
| strings | the runtime core (`pa68rt_...`) |
| the system layer | `pa_x_h_...`, whose integers are `pa_int` |

A 128-bit operand of a `pa_x_h_...` passes its low limb, and a 128-bit result is sign extended.

A hole without a native form fails when it is elaborated.

## The checks

### In a program

`--check` reaches the runtime through the word `pa_native_checks`. The emitter's own tests in place are written or left
out.

### In a session

An operation takes the checks of the unit that its text stands in. The emitter decides by the node of the operation, and
a helper asks `pa_checks_of` for its node's.

Every helper that asks is given the node of its operation, the vector kernels too. So a library module that is compiled
for itself works under its own checks.

A helper that is given none is answered every check in a session, and the program's elsewhere.

## Debugging

- Every unit is a `.file`, and every instruction with a source position has a `.loc`. So `gdb` stops at source lines, of
  the prelude too.
- Every routine, thunk and entry has call frame information. Backtraces go through native frames and those of the
  runtime.
- A routine's symbol has its identifier (`pa_r1668_work`), and a module's its name.
- Internal labels are local to the assembler (`.L...`). Otherwise a debugger would name frames after them.

`tests/tools/dwarf-check.py` holds this with `gdb`.

With `-g` the text describes variables and modes too: [Debugging a native program](debugging.md). Without it nothing of
that is written.

## Targets

### What a target is

`src/backend/targets.a68` describes one: its GNU triple, the emitter that serves it, and constants such as the size of a
pointer and of the jump buffer. `--target=T` selects it, and the host is the default.

One has a native emitter, `x86_64-linux-gnu`. For `wasm32-wasip1` the compiler writes C only ([the browser's engine](../web.md)), and
`--native` is refused.

### What a port adds

1. a `Target`;
2. an emitter, named by instruction set and calling convention, as `AMDSYSV`;
3. an alternative in the module `NATIVE`, which chooses the emitter;
4. a case in `tools/pa68nc.in` for the assembler and the linker;
5. branches in the system layer `rt/sys`;
6. the width of an address for the collector (`ADDRESS_BITS` in `gc.rs`).
