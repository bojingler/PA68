# The reference interpreter in a browser

PA/68's reference interpreter (E1, `pa68run`) is also built for WebAssembly. A page runs programs on it in a browser,
with nothing installed.

A program runs there as on the command line, and its outcome is E1's. What this configuration does not have is said
below: `LONG REAL`, C functions, files of the machine, and memory that is given back.

## Building and running it

```
contrib/download_prerequisites --only wasm   # wasi-sdk 35.0 and Rust 1.100.1 with wasm32-wasip1, into ../tmp/wasm
make web                                     # into ../build/web (O=...)
make check-web                               # the run, transput, library, module tests and corpora on it, under Node
make check-webpage                           # the page, as its package holds it
```

### What `make web` writes

Into `$(O)/web`, beside the page:

| File | What it is |
|---|---|
| `pa68run.wasm` | the interpreter |
| `pa68run.map` | what the linker took into it |
| `pa68.js` | the glue (`web/pa68.js`), for a page's worker and for Node |
| `node-run.js`, `pa68wrun` | the interpreter under Node with the command line of `pa68run` (`web/node-run.js`, `tools/pa68wrun.in`): the engine of `check-web` |

### The toolchain

It lies under the prerequisites' cache (`WASM_DIR`, `WASI_SDK`, `WASM_CARGO` and `NODE` in the Makefile). Node is the
one that the editor package's tests use.

`make all` and every check but `check-web` and `check-webpage` need none of it. Where it is not there:

- `make check-web` and `make check-webpage` say "not tried: no WebAssembly toolchain" and end with 0;
- `make web` stops with 2.

## The page

`web/` holds the page that runs programs on this interpreter: a menu of examples, a box for the program, a box for its
input, Run and Stop.

It can be used by keyboard alone, in a narrow window, and in the light or dark colours of the browser.

### Opening it on your own machine

`make web` makes the page beside the interpreter, in `$(O)/web`. Serve that directory:

```
python3 -m http.server --bind 127.0.0.1 --directory ../build/web 8000     # then open http://127.0.0.1:8000
```

A server is needed: a browser loads the interpreter from no file. Opened as a file, the page says so.

### Its settings

| Setting | Switches of the interpreter |
|---|---|
| Read as PA/68 | none |
| Read as the Revised Report alone | `--report` |
| Read as PA/68 with GNU Algol 68's additions | `--gnu` |
| Check integral overflow, off | `--check=no-overflow` |

An example that is chosen sets them back.

### What a run shows

- The line beside the buttons says how the run ended, with its exit status.
- The standard output and the diagnostics stand apart. The page shows the first million characters of each, and says
  when there is more.
- A run that ends with status 71 gets a sentence that points to the limits of the page.

### Positions in the diagnostics

A position in a diagnostic (`program.a68:3:7`) is a button that marks its place in the program. The first hundred of a
run are buttons, and the page says when there are more.

A position belongs to the program that was run. Where its line has been changed since, or an example has been chosen,
the button marks nothing and says so.

### Stop

Stop ends the worker in the middle of whatever it does. The next one is made from what the page has loaded already, so a
Stop asks the server for nothing.

A key held down on Run starts one run, and one held down on Stop ends one.

### A program you have written

- An example takes the place of a changed program or input only when you agree. The browser's Undo then brings yours
  back.
- The browser asks before it leaves or reloads a page whose program or input has been changed.
- Nothing is stored: a page that is closed takes the program with it.

### What it loads and sends

Everything comes from the page's own directory, and nothing is sent. The content security policy of the page holds the
browser to that, for the worker too.

Every address has the release in it, the version with a sum of the page's files. A browser that has kept the files of
another release loads the new ones.

A server may forbid, by a policy of its own, the worker that the page makes from what it has loaded. The page then
starts `worker.js` by its address, also at a Stop.

### When it does not load

| What is wrong | What the page does |
|---|---|
| it was opened as a file | it says so, and how to serve it |
| one of its scripts is missing | it names the script |
| the interpreter, or a file of the standard environment or the library, does not come | it names the file and offers another try, which keeps the program in the box |

### Its files

| File | What it is |
|---|---|
| `index.html`, `page.css`, `page.js` | the page: its text, its look, and what its buttons do |
| `runner.js` | the runs: it loads the interpreter, the standard environment and the library once, starts the worker, and ends it for Stop |
| `worker.js` | the worker: it runs every program in a fresh instance |
| `selftest.html`, `selftest.js` | the self-test page |
| `examples.js`, `files.js`, `expected.js` | written by `web/gen_page.py`: the menu, the files to load, what every example must come to |

`web/gen_page.py` also writes the release into the two pages.

### The self-test page

`selftest.html` runs every example in the visitor's browser, and a program for each thing the page says of itself. It
compares what they write, and how they end, with what they must come to.

It also asks for the least numbers of `REAL`. A library that shares the browser's process can set the processor to take
them for 0. The page then says that this browser does not compute as PA/68 does.

### The examples

Every example is a program of its own in `web/examples`:

| File | What it holds |
|---|---|
| `NAME.a68` | the program |
| `NAME.in` | its input, if it reads any |
| `NAME.out` | its output |
| `NAME.diag`, `NAME.status` | the diagnostics and the exit status of the one that fails |
| `menu.txt` | every name once, in the menu's order, with its title |

No example makes a `LONG REAL`, a `LONG LONG REAL` or a `LONG COMPL`, directly or through a routine that yields one: the
interpreter refuses them here (below).

`make check-examples` runs the examples on the engines of the command line, with the optimiser and without it. It needs
no WebAssembly toolchain.

### The package

`make web-package` writes `$(O)/web-package/pa68-VERSION-web.tar.gz` and its `.sha256`: one directory that any web
server can serve. Packing the same build again gives the same bytes.

It holds the page, the interpreter, the standard environment, the library, the licence and the notices.

`web/pack_page.py` holds `THIRD-PARTY-NOTICES` to the module before it packs. The section on the web package must name:

- every library the linker took something from, by its map;
- every Rust crate among them;
- the versions of Rust and of wasi-libc.

It also refuses a file that names the home directory or the repository's.

### Its publication

The workflow `.github/workflows/pages.yml` publishes the page of a release on GitHub Pages. It is started by hand and
needs:

- the web package and its `.sha256`, attached to that release;
- Pages enabled for the repository, with GitHub Actions as the source.

It checks the package against its sum before it publishes it.

### Its check

`make check-webpage` unpacks the package and tries it as it would be served.

#### What it asks


- the package holds nothing but the page, and the menu exactly the programs of `web/examples`;
- no file names another host but in a link, and every address loaded from names the release;
- the cases of the self-test page hold, Stop in an endless loop and memory that runs out among them;
- a page that lacks a file says so, and another try loads what lacked;
- a Stop works without the server;
- the workflow's step of shell commands takes the package of a release, and stops where the release has none or its sum
  is wrong.

#### Under Node, and in a browser

The runs go through the page's own `runner.js` and `worker.js` under Node, where worker threads stand in for a browser's
workers. A browser is used where one is named:

| Variable | What it does |
|---|---|
| `WEB_BROWSER=PROGRAM` | a Chromium, in which the page and the self-test page are worked by keys and clicks, without a window |
| `WEB_BROWSER_SWITCHES` | the switches the browser needs on a machine |
| `WEB_SHOTS=DIR` | keeps pictures of the page |

Without a browser the check says that this part was not tried.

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

## What a program has there

| Construct | In a browser |
|---|---|
| `DPAR`, `PAR`, `ASYNC` | one thread: the interpreter's own tasks and constituents run in creation order, as on E1 |
| a call of a C function (`NEST C`), a C object | fails at its position with `F-implementation`, "the C function ... is not among the symbols of the reference engine" |
| a library named in a link pragmat | the program is refused before it runs (status 3): there is no linker and no C library |
| `LONG REAL` | refused where the program uses it ("LONG REAL", below) |

### The tests it refuses

`tests/web/refused.txt` lists every test that this configuration refuses, with its kind. `make check-web` runs
everything else, and asks every refused test to fail as its kind says.

## Files

The files are those of the file system in memory. No file or device of the machine is there: not `/dev/null`,
`/dev/full` or the files of `/proc`.

### Names and access

The glue walks a name as Linux walks it, and answers with Linux's error numbers:

| What is asked | Answer |
|---|---|
| a name through a file | `ENOTDIR` (20) |
| a name through a directory that is not there, also where `..` would lead back | `ENOENT` (2) |
| the empty name | `ENOENT` (2) |
| a file opened neither to read nor to write | it opens; a read is refused with `EBADF` (9) |

### Contents

- A file made empty keeps none of its old bytes.
- A gap that a write leaves behind the end reads as zeros.
- A file holds at most 2^31 - 1 bytes. A place beyond is refused with `EINVAL` (22), a write beyond with `EFBIG` (27).

### Descriptors

One difference from Linux stays: the descriptors a program opens begin at 4, where they begin at 3 on Linux.

WASI's C library finds the root directory the glue gives it by asking from 3 upwards, so 3 is that directory's.

## Memory and depth

Every run that reaches a limit of this section ends with `F-resource-exhaustion`, status 71.

### Memory

The interpreter's C text never collects (`doc/cabi.md`, "The heap and the collector"). Everything a run allocates stays
until the run ends, within the 4 GiB that `wasm32` can address.

Beyond, the run ends with `pa68: error F-resource-exhaustion: out of memory`.

### What uses memory up

- A turn of a loop and a subscript allocate nothing, and a call of a routine little.
- Transput is dear. It is the prelude's routines interpreted, and every call of them leaves the interpreter's rows of
  registers behind.

A program that prints or reads many lines therefore meets the limit long before one that computes.

### The size of a row

A row of 2^28 elements or more is refused at the program's generator, "a row beyond the address space".

The interpreter keeps a row as a row of references to cells, eight bytes each. Such a row would reach the host's bound
of 2^31 bytes.

### The depth of a program's text

The front end recurses on the stack of the WebAssembly engine, the browser's own or Node's. A page cannot set it, and it
differs from engine to engine.

It limits how deep a program nests, below the 1024 brackets of `E-SYN-1` on the command line, and how many operands of
one priority a formula has.

Deeper, the run ends with this line:

```
pa68: error F-resource-exhaustion: the stack is exhausted (the browser's stack is smaller than the command line's)
```

The C text's own stack, in the linear memory, is never the limit.

### The depth of calls

A recursion of the program goes as deep as on the command line (`PA68_CALL_DEPTH`, `doc/options.md`). Its activations
lie on neither stack.

### Memory that the browser refuses

A RangeError of the engine for anything but its stack means that the glue was refused memory. The run then ends with
`pa68: error F-resource-exhaustion: the browser refused memory: ...`.

## LONG REAL

A program that uses `LONG REAL` is refused here, with `F-implementation` (status 70).

### Why

The interpreter keeps every real in its host's `LONG REAL`. It computes the `LONG` sizes there, and the shorter ones in
their own formats.

Every other engine has the x87 format there (spec/manifest.md section 2.3). WebAssembly's `long double` is binary128: a
`LONG REAL` computed in it would be no value of theirs.

### Where the run stops

The rule holds wherever the host's `long double` is wider than the x87 format (NUMTEXT's `host_real_bits` above 64).

The run fails at the first instruction of the program's own text that makes, holds or takes a `LONG` or `LONG LONG` real
or complex number:

```
program.a68:7:17: error F-implementation: LONG REAL is not available here: the long double of this host is not
the x87 format of the other engines (pa68run of an installation on x86-64 runs the program) in task main
```

### What counts

An instruction counts when both hold:

- It lies in a unit outside the standard environment: the program, its modules, the library.
- Its mode is a `LONG` real or complex, or a name, a row or a structure of one.

Among them are a denotation, `LENG` of a real, a variable or a row, a constant of the prelude such as `long pi`, an
operation that yields one, and a value read into a name of one.

### The rule goes by the mode

These are refused too, although no `LONG REAL` value is made:

- a `NIL` of a `REF LONG REAL`;
- a structure with such a field;
- a row of `LONG REAL` without elements.

The rule is simple, and it is safe.

### What does not count

- A union: `print (1)` unites an `INT`.
- A routine: its arguments and its yield are made by instructions that count themselves.
- A mode that is named, where no value of it is made (`tests/web/long_real_untaken.a68`).
- `LONG INT` and `LONG BITS`: their 128 bits compute as on every other engine.
- What the standard environment computes in `LONG REAL` for the shorter sizes. A `REAL` read through `LENG` and
  `SHORTEN` is exact in any wider format, and so are its own constants (`tests/run/real_shorter.a68`).

### The interpreter on other hosts

The stage-0 interpreter's host has binary64 there (spec/manifest.md section 12), and the stage-1 interpreter the x87
format. Neither is concerned.

The refusal is a wrapper on the interpreter's dispatch row, installed only on a host such as this one
(`src/engine/interp.a68`).

### The random generators

The generators of pseudo-random numbers work in whole numbers and give every engine's values here too
(`tests/run/random_sizes.a68`).

`long random`, `long next random` and those of `LONG LONG` yield a `LONG REAL`: the program's call of one is refused.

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

The optimiser also deletes a value that nothing uses, and forwards others:

- The first refused instruction may stand elsewhere with `--opt`.
- A program whose only `LONG REAL` value is never used runs to its end.

### How the refusal is checked

`tests/tools/weblong-check.py` applies every routine, operator and constant of the prelude whose modes hold a `LONG`
real or complex, with the optimiser and without it. Each must be refused at the program's line.

## How it is made

The interpreter is the stage-1 `pa68run`: PA/68's own text, compiled by PA/68's C backend (`doc/cabi.md`). The clang of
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

A function declared with other types than it is defined with stops `make web`: such a call would trap, and the linker
only warns.

### Its tests

`tests/web` holds the refusals, where they stop, and the glue's files. `tests/run/real_shorter.a68` and
`tests/run/read_directory.a68` run on every engine.

## What the web package carries

`pa68run.wasm` holds, beside PA/68's own text:

- wasi-libc and its `libsetjmp`, with parts from musl, cloudlibc and dlmalloc;
- Rust's standard library for `wasm32-wasip1`, with the crates it is built from. Among them is `compiler_builtins`, the
  arithmetic of `long double` and of 128-bit integers in software.

The package carries the page, the preludes and the library besides, with the Unicode data of `rt/lib/chartables.a68`.

`THIRD-PARTY-NOTICES`, section 4, names them and their notices.
