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

- Where two libraries define one symbol, the one named first gives it.
- A preloaded library (`LD_PRELOAD`) comes before the program's libraries.
- A symbol with versions is bound to its default version.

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
| of a thread-local object, such as `errno` | refused, because it has no single address |

A library that needs a name of PA/68's runtime is refused too: those names are not for foreign code.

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

## Functions that are taken for pure

A hole marked `PURE` (`NEST PURE C "name"`) is the programmer's word that the C function is pure. No compiler can check
it. PA/68 writes down wherever it took that word.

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

- Parentheses, a cast and another name of the same mode change nothing in a mark.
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
