# C libraries: how a program's C symbols are found

A program calls C through formal holes (`NEST C "name"`) and names the libraries it needs in link pragmats
(`PR link "name" PR`). The specification of both is `spec/foreign_interface.md`. This document says how the engines find
the libraries and the symbols, what they refuse, and what to do then.

## One linker for every engine

The system's linker decides, on every engine. `pa68nc` and `pa68cc` link the program with its libraries. The reference
interpreter and the interactive engine have the linker make a small shared object of the program's C symbols with the
same libraries, and load that. So a program that one engine accepts runs on the others, and a refusal has the same words
everywhere.

Every C symbol of the program is resolved before anything of the program runs, also the symbol of a hole that nothing
calls. Where one is missing, or a library is, nothing is loaded and no constructor of a library runs.

The link needs a C compiler, also under the interpreters, for a program that has holes or link pragmats.
`PA68_LINK_CC` names another compiler than the one the build was made with.

## Which library and which symbol

- The directories of `-L` are searched in their order, before the system's own.
- Two libraries that define one symbol: the one named first gives it.
- Every library named is part of the program, whether or not the program calls a function of it.
- A library's own dependencies are found in the `-L` directories too. A symbol that only such a dependency defines is no
  symbol of the program: name that library in a link pragmat.
- `libNAME.so` may be a script for the linker, and an archive (`libNAME.a`) is read as the linker reads it.
- A preloaded library (`LD_PRELOAD`) comes before the program's libraries.
- A symbol with versions is bound to its default version.

## Static libraries and objects

The members of an archive must be position-independent, because the interpreters load them into their own process:
compile them with `-fPIC`. A member compiled without it is accepted where the linker can place it in a shared object,
and refused on every engine where it cannot, for instance because it reads another library's data.

A C object given to `pa68nc` or `pa68cc` is linked with the program and serves the libraries' needs. A hole onto a symbol
that only such an object defines is refused, because the interpreters cannot see the object: put it into a library.

## Names a hole cannot have

- A name of the form the compilers give a program's own routines and tables, such as `pa_r1` or `r1`, is refused with
  `E-FFI-17`. `doc/diagnostics.md` lists the forms.
- A thread-local object, such as `errno`, has no single address and is refused.
- A library that needs a name of PA/68's runtime is refused: those names are not for foreign code.

## Sessions

An input of a session that adds a hole or a library is linked with what the inputs before it brought. A member of an
archive that an earlier input linked is not linked again, so its constructors run once. An input that is refused leaves
nothing behind. An input that adds neither costs no link.

## When a link is refused

The program is refused with status 3, and nothing of it runs.

| The line says | What to do |
|---|---|
| the library ... of a link pragmat is not found | give its directory with `-L`, or correct the name |
| the C symbol ... of a formal hole is in no library of the program | name the library that has it in a link pragmat |
| the library ... needs C symbols that no library of the program has | name the library it depends on |
| the C symbol ... is only in a library that a library of the program needs | name that library in a link pragmat |
| the member ... is no position-independent code | compile the member with `-fPIC` |
| the C symbol ... is defined by the object ... given to the link | put the object into a library and name it |
| ... needs ..., a name of PA/68's runtime | the library cannot be used |
| the C object ... is a thread-local object | reach it through a C function that yields its value |
| the C compiler ... is not there | install one, or name one with `PA68_LINK_CC` |
| the linker ran out of file descriptors | raise the limit of open files (`ulimit -n`) |
| no directory can be made for the link | let `TMPDIR` name a directory that can be written |
| the link failed; the linker says: | the linker's own words follow |
