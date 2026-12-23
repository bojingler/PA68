# The interpreter for WebAssembly

How the interpreter of [the page](../web.md) is made, and where its text differs from that of the other engines.

## Where to look

| Your question | Section |
|---|---|
| What does the JavaScript around the interpreter do? | [The glue](#the-glue) |
| What is compiled, and with what? | [How it is made](#how-it-is-made) |
| How does it refuse `LONG REAL`? | [Refusing a long real](#refusing-a-long-real) |
| Which tests does it refuse? | [below](#the-tests-it-refuses) |

## The glue

`PA68.run (module, options)` runs the interpreter once, in a fresh instance. It yields the status, the standard output
and error, and the files the run left. One run's storage is never the next one's.

`web/pa68.js` describes the options, and answers WASI preview 1 from a file system in memory.

### The files it is given

The file system holds what the page gives: the standard prelude, the GNU prelude, the library and the program. `ACCESS`
finds the library (`rt/lib`) beside the prelude's directory.

The working directory is the root. A program at `/program.a68` is named `program.a68` on the command line and in its
diagnostics.

The glue answers `/proc/self/exe` and `/proc/self/fd/N`, by which the interpreter finds its prelude and the library.

### The standard streams

- The standard output and error are terminals to the interpreter: a line goes out as it ends.
- The standard input is a pipe that ends where the text given ends.

## How it is made

The interpreter is the stage-1 `pa68run`: PA/68's own text, compiled by [PA/68's C backend](../cabi.md). The clang of
wasi-sdk compiles that C text for WebAssembly with WASI preview 1 (`wasm32-wasip1`).

Nothing of this changes the other configurations. Their objects are compiled from the same preprocessed C text, and
their native texts are the same bytes.

### The C backend

`pa68c --target=wasm32-wasip1` writes the C text. The target has no native emitter (`src/backend/targets.a68`), and
`--native` is refused for it. The runtime core is written for the target too.

Where the C text says something of x86-64's, `src/backend/cgen.a68` says it for the target in one place:

| What | On x86-64 | Here |
|---|---|---|
| the barrier of a `LENG` | an empty asm statement on the register class of the format | through memory |
| the table of compiled code | assembler | none |
| the landing of a callback's adapter | `__builtin_setjmp` | none: no C function calls back here |
| the C type of a C function's integral parameter narrower than a register | 64 bits | the i32 |

### The runtime's header

`rt/c/pa68rt.h` sets two things by the width of a pointer: the bound of a row's storage (`PA_ROW_MAX`) and the size of
the data stack.

Two more places depend on the format of `long double`:

- the x87 asm of `pa_lnan_of` is for x86-64 alone;
- `pa_wide_of_whole`, the low bits of a real beyond the integers for `ENTIER` and `ROUND`, has a branch for binary128
  beside the x87 format.

On x86-64 the preprocessor takes the branches of x86-64.

### The runtime

`rt/c/pa68web.c` is the runtime of this configuration, in the place of `pa68par.c`, `pa68ffi.c` and `pa68platform.c`:

- The pool is the user task alone. A `DPAR FOR` of the interpreter's own text (the optimiser's map) runs its iterations
  in order.
- A failure of the interpreter's own text ends the run with its line.
- No C function is found.
- The platform record is the generic processor's.

### The system layer

`rt/sys` has `target_os = "wasi"` beside Unix. There is no limit of a file's size, no signal, no named pipe and no
library, and the access modes are WASI's.

The error numbers the system gives are WASI's. A program is told Linux's, as on every other engine.

### Memory from the system

Memory comes from `memory.grow`, and none goes back.

The collector leaves the end of the address space alone (`TOP` in `rt/sys/src/gc.rs`).

The sum of an address and a length there would not fit into 32 bits, and a run of memory that does not fit would be
taken for one that does.

`tests/tools/webfull-check.py` uses the memory up with strings of many lengths, and asks each run to end with status 71.

### Directories and links

`src/sysio/hosttext_pa68.a68` asks the system layer whether a descriptor is a directory, where a link leads and what a
real path is (`pa68_sys_fd_directory`, `pa68_sys_link_target`, `pa68_sys_real_path`).

C's `fdopendir`, `readlink` and `realpath` take `size_t` and pointers, which a declaration of 64-bit integers cannot
pass on a 32-bit host.

On Linux the layer asks the same system calls, through Rust's std.

### The link

`WASM_LDFLAGS` in the Makefile sets the stack of the C text's frames and the largest memory. The module exports its
stack pointer, by which the glue tells the end of that stack from another fault.

That stack, in the linear memory, is never what limits a program's nesting.

A function declared with other types than it is defined with stops `make web`: such a call would trap, and the linker
only warns.

## Refusing a long real

[What a program sees of it](../web.md#long-real) is the rule. Here is how it is kept.

### Where it is decided

The rule holds wherever the host's `long double` is wider than the x87 format (NUMTEXT's `host_real_bits` above 64).

The other hosts are not concerned: the stage-0 interpreter's has binary64 there (spec/manifest.md section 12), the
stage-1 interpreter's the x87 format.

The refusal is a wrapper on the interpreter's dispatch row, installed only on such a host (`src/engine/interp.a68`).

### The shorter sizes

The shorter sizes give every other engine's values. What computes them works in binary64 or converts exactly:

| What | How |
|---|---|
| the arithmetic, the elementary functions (`r_fun`), `arctan2` | in binary64 (`TREAL`) |
| the reading of a denotation (`real_of_text_fmt`) | exactly |
| the rounding to a shorter format (`round_fmt`, `scale2`) | by halvings, doublings and comparisons |
| the widening of a binary64 value (`long_of_treal`) | exactly |
| `pi` of the shorter sizes | binary64's pi, rounded |
| the prelude's `LENG` and `SHORTEN` of a `REAL` it reads | exactly |

### With the optimiser

With `--opt` no routine is put in place that has an instruction of a `LONG` real or complex mode, or of a name, a row or
a structure of one, where the interpreter refuses `LONG REAL`.

Copied into the program's routine, the instructions of a routine of the standard environment would keep its nodes, which
the refusal exempts. Such a routine stays a call, and the call is the program's instruction.

The rule is `keep_long` in `src/ir/opt.a68`, over the modes of `modes_with_long_reals` in `src/sema/modes.a68`.

[What a program sees of the optimiser](../web.md#with-the-optimiser) is another matter.

## How this is checked

### The refusal

`tests/tools/weblong-check.py` applies every routine, operator and constant of the prelude whose modes hold a `LONG`
real or complex, with the optimiser and without it. Each must be refused at the program's line.

### The tests it refuses

`tests/web/refused.txt` lists every test that this configuration refuses, with its kind. `make check-web` runs
everything else, and asks every refused test to fail as its kind says.

### The tests of its own

`tests/web` holds the refusals, where they stop, and the glue's files. `tests/run/real_shorter.a68` and
`tests/run/read_directory.a68` run on every engine.
