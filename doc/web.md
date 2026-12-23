# Programs in a web browser

PA/68's reference interpreter is also built for WebAssembly. A page runs programs on it in a browser, with nothing
installed.

A program runs there as `pa68run` runs it on the command line, and ends the same way. What it has not there is
`LONG REAL`, C functions, files of the machine, and memory that is given back.

## Where to look

| Your question | Where |
|---|---|
| How do I open the page? | [below](#opening-the-page) |
| What do its settings and buttons do? | [below](#using-the-page) |
| What does it load, and does it send anything? | [below](#what-it-loads-and-sends) |
| What does a program lack there? | [below](#what-a-program-has-there) |
| Which limits has it? | [below](#memory-and-depth) |
| Why is my program refused for a `LONG REAL`? | [below](#long-real) |
| How is the page built, tested and published? | [web/page.md](web/page.md) |
| How is the interpreter made for WebAssembly? | [web/inside.md](web/inside.md) |

## Opening the page

The page has a menu of examples, a box for the program, a box for its input, Run and Stop.

It can be used by keyboard alone, in a narrow window, and in the light or dark colours of the browser.

### On your own machine

```sh fragment
contrib/download_prerequisites --only wasm     # the WebAssembly toolchain, once
make web                                       # the page, in ../build/web
python3 -m http.server --bind 127.0.0.1 --directory ../build/web 8000
```

Then open `http://127.0.0.1:8000`.

A server is needed: a browser loads the interpreter from no file. Opened as a file, the page says so.

### When it does not load

| What is wrong | What the page does |
|---|---|
| it was opened as a file | it says so, and how to serve it |
| one of its scripts is missing | it names the script |
| the interpreter, or a file of the standard environment or the library, does not come | it names the file and offers another try, which keeps the program in the box |

## Using the page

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

## What it loads and sends

Everything comes from the page's own directory, and nothing is sent. The content security policy of the page holds the
browser to that, for the worker too.

Every address has the release in it, the version with a sum of the page's files. A browser that has kept the files of
another release loads the new ones.

A server may forbid, by a policy of its own, the worker that the page makes from what it has loaded. The page then
starts `worker.js` by its address, also at a Stop.

## What a program has there

| Construct | In a browser |
|---|---|
| `DPAR`, `PAR`, `ASYNC` | one thread: tasks and constituents run in the order of their creation, as under `pa68run` |
| a call of a C function (`NEST C`), a C object | fails at its position with `F-implementation`, "the C function ... is not among the symbols of the reference engine" |
| a library named in a link pragmat | the program is refused before it runs (status 3): there is no linker and no C library |
| `LONG REAL` | [refused where the program uses it](#long-real) |

## Files

A program's files lie in memory. No file or device of the machine is there: not `/dev/null`, `/dev/full` or the files of
`/proc`.

### Names and access

What the interpreter asks of the system is answered by the *glue*, the JavaScript around it. It walks a name as Linux
walks it, and answers with Linux's error numbers:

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

The interpreter never [collects](cabi/storage.md#the-heap-and-the-collector) there. Everything a run allocates stays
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

```text
pa68: error F-resource-exhaustion: the stack is exhausted (the browser's stack is smaller than the command line's)
```

### The depth of calls

A recursion of the program goes [as deep as on the command line](options/variables.md#the-depth-of-calls). Its
activations lie on no stack.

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

The run fails at the first instruction of the program's own text that makes, holds or takes a `LONG` or `LONG LONG` real
or complex number:

```text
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
- A mode that is named, where no value of it is made.
- `LONG INT` and `LONG BITS`: their 128 bits compute as on every other engine.
- What the standard environment computes in `LONG REAL` for the shorter sizes. A `REAL` read through `LENG` and
  `SHORTEN` is exact in any wider format, and so are its own constants. What is no number stays none.

### The random generators

The generators of pseudo-random numbers work in whole numbers and give every engine's values here too.

`long random`, `long next random` and those of `LONG LONG` yield a `LONG REAL`: the program's call of one is refused.

### With the optimiser

The page does not have it: it has no setting for `--opt`. The same interpreter under Node takes it,
[`pa68wrun`](web/page.md#what-make-web-writes).

The optimiser deletes a value that nothing uses, and forwards others. So there:

- the first refused instruction may stand elsewhere;
- a program whose only `LONG REAL` value is never used runs to its end.

## How this is checked

| Check | What it holds |
|---|---|
| `make check-web` | the interpreter on the project's tests and corpora, and what it refuses |
| `make check-webpage` | [the page](web/page.md#its-check), in a browser too where one is named |
| `make check-examples` | the examples, on the engines of the command line |
