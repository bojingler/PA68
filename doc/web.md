# The reference interpreter in a browser

PA/68's reference interpreter (E1, `pa68run`) is also built for WebAssembly, as the engine of a page that runs programs
in a browser with nothing installed. It is the stage-1 `pa68run`, PA/68's own text compiled by PA/68's C backend
(`doc/cabi.md`), compiled for WebAssembly with WASI preview 1 (`wasm32-wasip1`) by the clang of wasi-sdk. The runtime
has a configuration of its own for a browser. A program runs there as on the command line, and its outcome is E1's,
except for what this configuration does not have (below).

## Building and running it

```
contrib/download_prerequisites --only wasm   # wasi-sdk 35.0 and Rust 1.100.1 with wasm32-wasip1, into ../tmp/wasm
make web                                     # into ../build/web (O=...)
make check-web                               # the run, transput, library, module tests and corpora on it, under Node
```

`make web` writes into `$(O)/web`:

| File | What it is |
|---|---|
| `pa68run.wasm` | the interpreter |
| `pa68.js` | the glue (`web/pa68.js`): WASI preview 1 answered from a file system in memory, for a page's worker and for Node |
| `node-run.js`, `pa68wrun` | the interpreter under Node with the command line of `pa68run` (`web/node-run.js`, `tools/pa68wrun.in`): the engine of `check-web` |

The toolchain lies under the prerequisites' cache (`WASM_DIR`, `WASI_SDK`, `WASM_CARGO`, `NODE` in the Makefile; Node
is the one the editor package's tests use). `make all` and every other check need none of it. Where it is not there,
`make check-web` says "not tried: no WebAssembly toolchain" and ends with 0; `make web` stops with 2.

## The glue

`PA68.run (module, options)` runs the interpreter once, in a fresh instance, and yields its status, its standard
output and error and the files it left; `web/pa68.js` describes the options. One run's storage is never the next
one's.

The file system holds what the page gives: the standard prelude, the GNU prelude, the library (`rt/lib`, which
`ACCESS` finds beside the prelude's directory) and the program. The working directory is its root, so a program at
`/program.a68` is named `program.a68` on the command line and in its diagnostics. The glue answers `/proc/self/exe` and
`/proc/self/fd/N`, which the interpreter reads to find its prelude and the library.

The standard output and error are terminals to the interpreter (a line goes out as it ends). The standard input is a
pipe that ends where the text given ends.

## What a program has there

- One thread. A program's `DPAR`, `PAR` and `ASYNC` are the interpreter's own tasks and constituents, run in creation
  order, so such a program runs as on E1.
- No C function. A call of one (`NEST C`) fails at its position with `F-implementation`, "the C function ... is not
  among the symbols of the reference engine"; a C object likewise. There is no linker and no C library: a program that
  names a library in a link pragmat is refused before it runs (status 3).
- No `LONG REAL` and no short random generator (below).

## Files

The files are those of the file system in memory; no file or device of the machine is there (`/dev/null`, `/dev/full`
and the files of `/proc` are not). The glue keeps to Linux's rules:

- A name is walked as Linux walks it. A name through a file is `ENOTDIR` (20); a name through a directory that is not
  there is `ENOENT` (2), also where `..` would lead back; the empty name is `ENOENT`.
- The access that asks neither to read nor to write opens the file, and a read is refused with `EBADF` (9).
- A file made empty keeps none of its old bytes, and a gap that a write leaves behind the end reads as zeros.
- A file holds at most 2^31 - 1 bytes: a place beyond is refused with `EINVAL` (22), a write beyond with `EFBIG` (27).

One difference stays: the descriptors a program opens begin at 4, where they begin at 3 on Linux. WASI's C library
finds the root directory the glue gives it by asking from 3 upwards, so 3 is that directory's.

## Memory and depth

- The interpreter's C text never collects (`doc/cabi.md`, "The heap and the collector"): everything a run allocates
  stays until the run ends, within the 4 GiB of `wasm32`. Beyond, the run ends with `pa68: error
  F-resource-exhaustion: out of memory` (status 71).
- A turn of a loop and a subscript allocate nothing, a call of a routine little. Transput is dear: it is the
  prelude's routines interpreted, and every call of them leaves the interpreter's rows of registers behind. A program
  that prints or reads many lines meets the 4 GiB long before one that computes.
- A row of 2^28 elements or more is refused at the program's generator with `F-resource-exhaustion`, "a row beyond the
  address space" (71). The interpreter keeps a row as a row of references to cells, eight bytes each, and such a row
  would reach the host's bound of 2^31 bytes.
- The front end recurses on the stack of the WebAssembly engine, which a page cannot set. That stack, the browser's
  own (or Node's), limits how deep a program nests and how many operands of one priority a formula has, below the 1024
  brackets of `E-SYN-1` on the command line; it differs from engine to engine. Deeper, the run ends with `pa68: error
  F-resource-exhaustion: the stack is exhausted (the browser's stack is smaller than the command line's)` (71). The C
  text's own stack (64 MiB in the linear memory) is never the limit.
- A recursion of the program goes as deep as on the command line (the interpreter's depth of calls, 100 000 by
  default): its activations lie on neither stack.
- A RangeError of the engine for anything but its stack (the glue was refused memory) ends the run with `pa68: error
  F-resource-exhaustion: the browser refused memory: ...` (71).

The tests that this configuration refuses are listed with their kind in `tests/web/refused.txt`. `make check-web`
runs everything else and asks every refused test to fail as its kind says.

## LONG REAL

The interpreter keeps every real in its host's `LONG REAL`. It computes the `LONG` sizes there and the shorter ones in
their own formats. Every other engine has the x87 format there (spec/manifest.md section 2.3); WebAssembly's `long
double` is binary128, in which a `LONG REAL` the interpreter computed would be no value of theirs.

So wherever the host's `long double` is wider than the x87 format (NUMTEXT's `host_real_bits` above 64), the run
fails with `F-implementation` (status 70) at the first instruction of the program's own text that makes, holds or
takes a `LONG` or `LONG LONG` real or complex number:

    program.a68:7:17: error F-implementation: LONG REAL is not available here: the long double of this host is not
    the x87 format of the other engines (pa68run of an installation on x86-64 runs the program) in task main

What counts:

- The instruction lies in a unit outside the standard environment: the program, its modules, the library.
- Its mode is a `LONG` real or complex, or a name, a row or a structure of one: a denotation, `LENG` of a real, a
  variable or a row of them, a constant of the prelude such as `long pi`, an operation that yields one, a value read
  into a name of one.
- The rule goes by the mode, so a `NIL` of a `REF LONG REAL`, a structure with such a field and a row of `LONG REAL`
  without elements are refused too, although no `LONG REAL` value is made. The rule is simple, and it is safe.
- Not through a union (`print (1)` unites an `INT`) nor a routine (its arguments and its yield are made by such
  instructions). A program that names the mode and makes no value of it runs (`tests/web/long_real_untaken.a68`).

What does not count:

- What the standard environment computes in `LONG REAL` for the shorter sizes (a `REAL` read through `LENG` and
  `SHORTEN`, its own constants) is exact in any wider format and is not refused (`tests/run/real_shorter.a68`).
- `LONG INT` and `LONG BITS`: their 128 bits compute as on every other engine.
- The stage-0 interpreter's host has binary64 there (spec/manifest.md section 12) and the stage-1 interpreter the x87
  format: neither is concerned. The refusal is a wrapper on the interpreter's dispatch row, installed only on such a
  host (`src/engine/interp.a68`).

### The short random generators

Beyond `LONG REAL` itself, the interpreter computes one value a program can see in its host's `LONG REAL`: the sequence
of the short random generators (`short_random`, `short_short_random`, `short_short_short_random`). Their state is a
`LONG REAL` (`next_random` in `src/engine/interp.a68`), and the x87 format and binary128 part after its first step.
They are refused at the call in the same way, with a line of their own ("the short random generators are not available
here: ..."; `tests/web/fail_short_random.a68`). `random` of `REAL` is the prelude's own generator of integers and runs.

Everything else of the shorter sizes is computed in binary64 (`TREAL`: the arithmetic, `r_fun` for the elementary
functions, `arctan2`) or converted exactly: the reading of a denotation (`real_of_text_fmt`), the rounding to a
shorter format (`round_fmt`, `scale2`: halvings, doublings and comparisons), the widening of a binary64 value
(`long_of_treal`), `pi` of the shorter sizes (binary64's pi, rounded), and the prelude's `LENG` and `SHORTEN` of a
`REAL` it reads.

### With the optimiser

- With `--opt` the optimiser puts no routine in place that has an instruction of a `LONG` real or complex mode (or of
  a name, a row or a structure of one) where the interpreter refuses `LONG REAL` (`keep_long` in `src/ir/opt.a68`; the
  modes are those of `modes_with_long_reals` in `src/sema/modes.a68`). Copied into the program's routine, the
  instructions of a routine of the standard environment would keep its nodes, which the refusal exempts. Such a
  routine stays a call, and the call is the program's instruction.
- `tests/tools/weblong-check.py` applies every routine, operator and constant of the prelude whose modes hold a `LONG`
  real or complex, with the optimiser and without it, and asks that each be refused at the program's line.
- The optimiser deletes a value that nothing uses and forwards others, so the first refused instruction may stand
  elsewhere with `--opt`, and a program whose only `LONG REAL` value is never used runs to its end.

## How it is made

- `pa68c --target=wasm32-wasip1` writes C for WebAssembly (`src/backend/targets.a68`: a target without a native
  emitter; `--native` is refused for it). Where the C text says something of x86-64's, `src/backend/cgen.a68` says it
  for the target in one place:
  - the barrier of a `LENG`: an empty asm statement on the register class of the format, through memory elsewhere;
  - the table of compiled code: assembler of x86-64, none here;
  - the landing of a callback's adapter: `__builtin_setjmp`, and no C function calls back here;
  - the C type of a C function's integral parameter narrower than a register: 64 bits on x86-64, the i32 here.

  The runtime core is written for the target too.
- `rt/c/pa68rt.h` sets two things by the width of a pointer: the bound of a row's storage (`PA_ROW_MAX`, 2^31 in a
  32-bit address space) and the data stack's size (256 MiB there). The x87 asm of `pa_lnan_of` is for x86-64 alone,
  and `pa_wide_of_whole` (the low bits of a real at or beyond 2^63, for `ENTIER` and `ROUND`) has a branch for binary128
  beside the x87 format. On x86-64 the preprocessor takes the branches it takes there.
- `rt/c/pa68web.c` is the runtime of this configuration, in the place of `pa68par.c`, `pa68ffi.c` and `pa68platform.c`.
  The pool is the user task alone: a `DPAR FOR` of the interpreter's own text (the optimiser's map) runs its iterations
  in order. A failure of the interpreter's own text ends the run with its line. No C function is found, and the
  platform record is the generic processor's.
- The system layer (`rt/sys`) has `target_os = "wasi"` beside Unix: no limit of a file's size and no signal, WASI's
  access modes, no named pipe, no library. The error numbers the system gives are WASI's, and a program is told
  Linux's, as on every other engine. Memory comes from `memory.grow`, and none goes back.
- `src/sysio/hosttext_pa68.a68` asks the system layer whether a descriptor is a directory, where a link leads and what
  a real path is (`pa68_sys_fd_directory`, `pa68_sys_link_target`, `pa68_sys_real_path`). C's `fdopendir`, `readlink`
  and `realpath` take `size_t` and pointers, which a declaration of 64-bit integers cannot pass on a 32-bit host. On
  Linux the layer asks the same system calls, through Rust's std.
- The module is linked with a stack of 64 MiB for the C text's frames and a memory of at most 4 GiB, and it exports
  its stack pointer, by which the glue tells the end of that stack from another fault. A function declared with other
  types than it is defined with stops `make web` (wasm-ld's warning: such a call would trap).

Nothing of this changes the other configurations: their objects are compiled from the same preprocessed C text, and
their native texts are the same bytes.

The tests are `tests/web` (the refusals and where they stop, the glue's files) and `tests/run/real_shorter.a68` and
`read_directory.a68`, which every engine runs.

## What the web package carries

`pa68run.wasm` holds, beside PA/68's own text:

- wasi-libc and its `libsetjmp`, with parts from musl, cloudlibc and dlmalloc;
- Rust's standard library for `wasm32-wasip1`, with the crates it is built from; among them `compiler_builtins`, the
  arithmetic of `long double` and of 128-bit integers in software.

The package carries the preludes and the library besides, with the Unicode data of `rt/lib/chartables.a68`.
`THIRD-PARTY-NOTICES`, section 4, names them and their notices.
