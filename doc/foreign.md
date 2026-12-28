# C libraries: how a program's C symbols are found

A program calls C through formal holes (`NEST C "name"`) and names the libraries it needs in link pragmats
(`PR link "name" PR`). `spec/foreign_interface.md` specifies both.

This document says how the engines find the libraries and the symbols, what they refuse, and what to do then.

## One linker for every engine

### The system's linker decides

- `pa68nc` and `pa68cc` link the program with its libraries.
- The reference interpreter and the interactive engine have the linker make a small shared object of the program's C
  symbols with the same libraries, and load that.

So a program that one engine accepts runs on the others, and a refusal has the same words everywhere.

### Before the program runs

Every C symbol of the program is resolved first, also the symbol of a hole that nothing calls.

Where a symbol or a library is missing, nothing is loaded and no constructor of a library runs.

### The C compiler it needs

The link needs a C compiler for a program that has holes or link pragmats, also under the interpreters. `PA68_LINK_CC`
names another compiler than the one the build was made with.

## Which library and which symbol

### Where libraries are searched

- The directories of `-L` come first, in their order, then the system's own.
- A library's own dependencies are found in the `-L` directories too.
- `libNAME.so` may be a script for the linker. An archive (`libNAME.a`) is read as the linker reads it.

### Which definition is taken

The system's loader looks a name up in one list, for the whole program:

1. the preloaded libraries (`LD_PRELOAD`);
2. the program's libraries, in the order their link pragmats name them, a module's before those of what accesses it;
3. the C library and its companions, such as libm;
4. what the libraries themselves depend on.

The first definition in the list is taken. A symbol with versions is bound to its default version.

### What the libraries call themselves

The same list serves the libraries, on every engine. A library that calls `strlen` gets the `strlen` of another library of
the program, where one defines it. That holds for objects too, and for the constructors of a library.

It even holds for a library's own functions. Where a library calls a function that it defines, and an earlier one
defines it too, the earlier one's is called. The linker's `-Bsymbolic` binds a library to itself.

### What the libraries cannot see

No library finds the program's own routines, its `main` or PA/68's runtime under their names. A library may use any of
these names for its own functions, and calls its own then.

An interpreter keeps its own functions from the libraries in the same way.

### Where the engines differ

An interpreter has begun with the C library before it loads the program's libraries. So a few things differ:

| The library | In a linked program | Under an interpreter |
|---|---|---|
| defines `malloc` and its family | the whole program uses it, PA/68's runtime too | [the holes reach it, the libraries use the C library's](#a-library-with-an-allocator) |
| defines a C function that PA/68's runtime calls, such as `write` | the runtime calls it too | the program and its libraries call it, the runtime does not |
| loads another library itself (`dlopen`) | that one uses the list | that one finds the C library first |
| asks the whole program for a name (`dlopen (NULL, ...)`) | the list is used | the C library comes first |
| was preloaded, and calls a function of one of the program's libraries | it finds it | it finds the C library's, or none |
| is an archive, and a preloaded library defines one of its names too | the archive's is taken | the preloaded one's is taken |
| asks for a name of PA/68's runtime by a weak reference or by `dlsym` | the name is not there | the interactive engine and `pa68jrun` have it |
| was linked with `-Bsymbolic` and asks `dlsym (RTLD_DEFAULT, ...)` for a name that an earlier library defines too | it finds its own | it finds the earlier library's |
| has a name of its own spelled `_start`, `_end`, `_edata`, `__bss_start`, `data_start` or `_IO_stdin_used` | it finds the start and the ends of the program instead, as in C | it finds its own |
| has destructors and functions given to `atexit` | they run library by library | all functions given to `atexit` run before all destructors |

### A library with an allocator

An interpreter and its C library have storage before the program's libraries are there. So the libraries get the C library's
`malloc` and `free` there. What such a library has in place of `strdup` and the like is not used.

A hole reaches the library's own functions. Blocks of two allocators can meet then, and the program ends: a hole `free`
gives the library what `strdup` made, or another library frees what the library made.

A preloaded library serves everything, the interpreter and the C library too:

```sh fragment
LD_PRELOAD=./libmine.so pa68run -L . program.a68
```

It must have enough for the interpreter then, which takes far more than a program, and what it counts has the interpreter's
blocks in it.

### Beside a sanitizer

The runtime of a sanitizer refuses the way in which the interpreters load the libraries. Where one is there, only the holes
are bound by the list. What the libraries call is looked for in the interpreter first.

So a library that defines a name of the C library is tested with a sanitizer in a linked program.

### Libraries that are named and libraries that come along

- Every library named is part of the program, whether or not the program calls a function of it.
- A symbol that only a dependency of a named library defines is no symbol of the program. Name that library in a link
  pragmat.

## Static libraries and objects

### Archives need `-fPIC`

The interpreters load the members of an archive into their own process. So the members must be position-independent:
compile them with `-fPIC`.

A member compiled without it is accepted where the linker can place it in a shared object. Where the linker cannot, for
instance because the member reads another library's data, every engine refuses it.

### Objects given to the wrapper

A C object given to `pa68nc` or `pa68cc` is linked with the program and serves the libraries' needs.

A hole onto a symbol that only such an object defines is refused, because the interpreters cannot see the object. Put it
into a library.

## Names a hole cannot have

| Name | What happens |
|---|---|
| of the form the compilers give a program's own routines and tables, such as `pa_r1` or `r1` | `E-FFI-17`; [the forms](diagnostics/modules.md#e-ffi-17) |
| `main` | `E-FFI-17`: a compiled program has a `main` of its own, which the hole would call |
| of a thread-local object, such as `errno` | refused, because it has no single address; [`c_errno`](#when-a-c-function-reports-an-error) reads that one |

A library may have a function called `main` and call it. To reach it from a program, give it another name in C.

A library that needs a name of PA/68's runtime is refused too: those names are not for foreign code.

A name of your own library that begins with `pa68` or `pa_` works today. Those prefixes are PA/68's, and a later release
may refuse the name.

## Sessions

- An input that adds a hole or a library is linked with what the inputs before it brought. An input that adds neither
  needs no link.
- A member of an archive that an earlier input linked is not linked again, so its constructors run once.
- An input that is refused leaves nothing behind.

## When a link is refused

The program is refused with status 3, and nothing of it runs.

### The libraries

| The line says | What to do |
|---|---|
| the library ... of a link pragmat is not found | give its directory with `-L`, or correct the name |
| the library ... needs C symbols that no library of the program has | name the library it depends on |
| the member ... is no position-independent code | compile the member with `-fPIC` |
| ... needs ..., a name of PA/68's runtime | the library cannot be used |

### The symbols

| The line says | What to do |
|---|---|
| the C symbol ... of a formal hole is in no library of the program | name the library that has it in a link pragmat |
| the C symbol ... is only in a library that a library of the program needs | name that library in a link pragmat |
| the C symbol ... is defined by the object ... given to the link | put the object into a library and name it |
| the C object ... is a thread-local object | reach it through a C function that yields its value |

### The machine

| The line says | What to do |
|---|---|
| the C compiler ... is not there | install one, or name one with `PA68_LINK_CC` |
| the linker ran out of file descriptors | raise the limit of open files (`ulimit -n`) |
| no directory can be made for the link | let `TMPDIR` name a directory that can be written |
| the link failed; the linker says: | the linker's own words follow |

## When a C function reports an error

A C function that cannot do its work yields a value that says so, and leaves the reason in `errno`. The routine `c_errno` of
the library module [`CTEXTS`](libraries/texts.md#the-error-number-behind-a-call) reads it:

```algol68 fragment
IF c_chdir (c_string (name)[1]) < SHORT 0 THEN
  INT error = c_errno;
  print ((name, ": ", c_error_text (error), newline))
FI
```

### How long the number holds

`c_errno` yields what the program's last call of a C function left. Between the two the program may compute, make rows and
names, and call its own routines.

Nothing that PA/68 does by itself meanwhile changes the number: no collection, no work of a device, no callback that it
serves for another thread.

It holds for a call marked `BLOCKING` too, and in each constituent of a parallel clause for that constituent's own call.

### What ends it

- the next call of a C function, also one in a library module, such as `c_string`'s neighbours `c_text_at` and `c_bytes_at`;
- transput;
- a wait: `AWAIT`, `DOWN`, a parallel clause, a `DPAR` clause or loop.

So take the number into an identity at once, as above. A function that succeeds need not set it: ask only where the
result says that there is an error.

### Before a call

Some functions, such as `strtol`, tell an error by `errno` alone. `clear_c_errno` sets it to 0 before the call.

### Not in a body

A function that reports by `errno` is not pure, and `c_errno` is not either. So neither is called in a deterministic body.

## When a C function fails

A C function that reads or writes where it must not, divides an integer by zero or calls `abort` ends the program. PA/68
writes out what the program has printed and says which call it was:

```text
prog.a68:12:7: error E-RT-2: a segmentation fault (SIGSEGV) while the C function strcpy ran in task main
```

The position is that of the call, whatever the function has done to the stack. For a hole that is called through a routine
variable or a parameter it is the hole's.

### How the program ends

The signal ends it, as it ends a C program. So a shell shows 139 for a segmentation fault and 134 for an abort. A
debugger and a core file show the instruction in the C function.

Like every end of a program it waits until the reader of a full pipe takes the output. Where two threads have failed it
does not wait for good, and may end without the line.

It is no failure of the program's: no postlude runs, and nothing of a book is written. A session ends with it.

### What C still holds

What the C function has given to `printf` and the like is lost where it still lies in C's own buffer. A C function that
prints calls `fflush`.

### What the line cannot know

It names the call that is in progress. Usually that function has failed. It has not where

- a signal handler of a library, for a timer perhaps, has interrupted it and has failed itself;
- C has left a callback by `longjmp`. Then the line may name a call that has ended, or none comes.

Where a library's own thread has failed, the line says `in a thread that a C library began`, without a position.

### When there is no line

A fault of the program's own code or of the runtime is not told as C's, even where a C function has caused it by what it
has written.

Neither is a signal that another process has sent, or that the program has sent itself by `kill`.

A library that handles these signals itself keeps its handler, and nothing is told where it does.

A fault in a function that holds the signals back ends the program at once. The line does not come, and output that was
still held is lost.

## Functions that are taken for pure

A hole marked `PURE` (`NEST PURE C "name"`) is the programmer's word that the C function is pure. No compiler can check
it. PA/68 writes down wherever it took that word.

### A pure operator over a C function

The source of a `PURE OP` is a routine text, never the hole itself (`E-MODE-152`). The text calls the function:

```algol68 fragment
PURE PROC (REAL) REAL c_floor = NEST PURE C "floor";
PURE OP (REAL) REAL FLOOR = (REAL x) REAL: c_floor (x)
```

An operator that is not `PURE` takes the hole: `OP (REAL) REAL FLOOR = NEST C "floor"`.

### In the interface of a module

The interface of a module compiled by itself has a line for every pure routine and operator that it describes. Every
value that holds or yields a pure routine has one too.

```sh fragment
pa68nc -c rounding.a68 -o rounding.o && grep '^pure' rounding.pa68i
```

| The line says | Meaning |
|---|---|
| `verified` | the compiler checked the text of the routine, and the texts of all it applies |
| `verified-over-trusted` | it checked the text of the routine, and something that text applies or yields is trusted |
| `trusted` | a declaration is taken at its word |

A routine marked `verified` is pure by the compiler's check alone, whatever it applies.

### What is trusted

- the hole, another name for it, and a value made with it;
- what a variable of a module holds, or a name that a module keeps;
- what a routine yields out of a name that is handed to it, or out of a routine that is handed to it and yields or
  takes a pure one.

By the time a routine reads such a name, another routine may stand there. So the mark does not ask what stood there
first.

A mark may be worse than the text deserves, never better: what the compiler does not follow is `trusted`.

### What is not

- The standard environment is the language's own and counts as checked ([Purity](purity.md)). A unit that you give with
  `--standard` is asked for its holes as any other.
- A pure routine that a caller hands over as a value is the caller's affair. The caller's own mark speaks of it.
- A pure routine that only applies what it is handed keeps `verified`.

### Clauses and names

- Parentheses, an access clause, a cast and another name of the same mode change nothing in a mark.
- A conditional or case clause has the worst mark of its alternatives.
- A conformity clause hands its enquiry's value to the alternatives. It is `trusted` where the enquiry rests on
  something trusted.
- A routine that puts a pure routine into a name it is given, and yields none, has no line. What another module makes
  with it is `trusted`.

A module that applies a trusted routine of another module says so in its own interface. So the marks go on from module
to module.

### In an object and in a program

An object names the C functions that its text takes for pure. A program linked of several objects has the names of all
of them. Nothing of this is loaded when the program runs.

```sh fragment
readelf -p .pa68 rounding.o
```

Each function has a line such as `pa68 trusts floor`.

### What a mark changes

It changes nothing of what is accepted: a trusted routine may stand wherever a verified one may. The mark tells whom to
ask when a result depends on the order of tasks. No switch refuses trusted routines.

## How this is checked

`make check-ffi` runs programs with libraries of every kind above on all engines. `tests/tools/libs-check.py` compares
what the engines accept and what they say.

`make check-sep` holds what interfaces, objects and programs say of pure routines (`tests/sep/trust` and the
directories beside it whose names begin so).
