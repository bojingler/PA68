# Bootstrapping PA/68

PA/68 is written in PA/68. GNU Algol 68 (`ga68`) makes the first compiler.

`ga68` compiles the language of the Revised Report with a module facility and a C interface. It has

- none of PA/68's extensions, so a small tool, the *neutralizer*, first rewrites the sources without them;
- no Report transput, no formats and no `PAR`, so the compiler uses none of these.

## Stage ladder

### The stages

| Stage | Compiled by | From | Extensions |
|---|---|---|---|
| 0, the bootstrap stage | `ga68` | the neutralized sources | run one after the other |
| 1 | stage 0 | the full sources | run in parallel, checked |
| 2 | stage 1 | the full sources | the same |

### The fixpoint

What stage 1 makes of the compiler's sources is byte for byte what stage 0 makes of them. `make check-fixpoint` compares
the texts, and `make check-fixpoint-c` does it for the C path.

### Why the neutralized compiler is the same compiler

Running a deterministic extension on one worker, in the order of the text, is a conforming schedule (Foundation 5.5,
5.13). So leaving the extensions out does not change the meaning, and the fixpoint is a test of determinism too.

### What the build directory holds

`make` writes to the build directory, `../build` unless `O=` names another:

| Place | Content |
|---|---|
| `stage0/` | the tools of the bootstrap stage, from `pa68lex` to `pa68run` and `pa68c`, and the wrappers |
| `stage0/gen/` | the neutralized sources |
| `stage1/`, `stage1-c/` | the tools that PA/68 built, natively and through C |
| `rt/` | `libpa68sys.a`, the system layer that cargo builds from `rt/sys`; `libpa68rt.a`, the C runtime with the runtime core `rt/core/rtcore.a68`, which `pa68c --runtime` turns into C |

### How a stage-1 tool is made

`pa68nc`, or `pa68cc` for the C path, is given a driver and every module as a prelude, in the order of their
dependences. `make print-modules` lists the modules.

Such a tool links `src/sysio/ownstack.c`, as every tool of stage 0 does. Its parser recurses on the machine stack, and
deeply nested brackets need more of it than a shell gives.

### The processor level

`PA68_MARCH` sets the level of all that a build compiles, also of what `ga68` compiles (`GA68FLAGS`). Every tool links
the start check, which ends it with a message on an older processor.

The library of `ga68` that is linked in has the level it was built with.
[The processor level of a build](native/processor.md#the-processor-level-of-a-build) says more.

## What an installation ships

### Which tools are of stage 1

The reference interpreter `pa68run` and the interactive engine `pa68i` (`SHIPPED_S1` in the Makefile). The other tools
are those of stage 0.

### Why

A program that `ga68` compiled never gives storage back. A long interpreted program, or a long session, would fill the
machine. The tools of stage 1 have PA/68's collector.

They need more time for an instruction than the ones of stage 0.

### The interactive engine of stage 1

It is linked as a host of the JIT: the whole runtime, with its symbols exported to the objects it loads.

### Integers in the interpreter of stage 1

Its `LONG INT` has 128 bits, so a 64-bit sum does not wrap by itself there. The checked `+`, `-` and `*` wrap it, and
count it as the overflow it is on the other engines.

### How they are checked

`make check-shipped` runs the run tests, the corpora and the transcripts on them. `make check-install` asks that an
installation holds them.

### The C library that they ask for

A program is linked with the newest form of each function that the C library here has, and asks for that library's
version when it starts. So a build may shut itself out of older systems.

`make check-install` refuses what is newer than `PA68_GLIBC`, in the tools and in the runtime's archives, and names the
function. Where a build is for your own system alone, `make PA68_GLIBC=VERSION check-install` raises the bound.

## The neutralizer

`pa68neutralize input.a68 [-o output.a68]` is the module `NEUTRALIZE` (`src/boot/neutralize.a68`).

### What it rewrites

| PA/68 | What `ga68` is given |
|---|---|
| `DPAR (u1, ..., un)` | `(u1, ..., un)` |
| `DPAR FOR i ... DO body OD` under the declarer `[] M` | a closed clause that counts the turns, declares `[1 : n] M`, fills it in a serial loop and yields it |
| `ASYNC clause` | `clause` |
| `AWAIT e`, `SNAPSHOT e` | `e` |
| `FUT M` | `M` |
| `PURE PROC`, `PURE OP` | `PROC`, `OP` |
| `VEC` | `HEAP` |
| pragmats of PA/68 | comments |
| `Node`, `LexResult`, `**begin**` | `NODE`, `LEXRESULT`, `BEGIN`, with blanks to the same length |
| a Markdown document (`.a68.md`) | the code blocks where they stand; prose, fences and comments as blanks |
| `ACCESS SYSIO` | the `ga68` variant of the module |

### Lines and columns

They are kept, so a diagnostic of `ga68` points into the PA/68 source.

- A token that goes becomes blanks, and a pragmat a comment of the same length.
- A `DPAR FOR` keeps every newline of its header and body.
- `HEAP` is longer than `VEC`: it takes the blank behind the word. Where a word follows at once, the rest of the line
  moves by one column.

### Other forms of source

| Switch | The text it reads |
|---|---|
| `--report` | the Report profile: the words of the extensions and of modules are the program's own |
| `--point` | POINT stropping; it is written in upper stropping, with comments as blanks |

### Which sources go through it

All but the *bootstrap base*, which `ga68` compiles as it stands: `HOSTTEXT`, `SYSIO`, `PLATFORM`, `FOREIGNCALLS`,
`JIT`, `LEXER`, `NEUTRALIZE`, and the drivers `pa68lex`, `pa68neutralize` and `pa68restyle`. The Makefile's `BASE_UNITS`
is the list.

### What it refuses

A text it cannot write for `ga68` is `E-BOOT-1` (`doc/diagnostics.md`).

### How it is checked

`make check-boot` verifies that

- the base sources pass through it unchanged;
- the programs of `tests/boot/` compile with `ga68` and write their expected output.

## Bootstrap-safe dialect

Everything that `ga68` compiles keeps to these rules: the compiler, the neutralizer and the runtime core.

### The text

- UPPER stropping and ASCII characters.
- No underscore and no digit in a bold word.
- No `'` for a selection.
- No comment inside a tag. A string denotation ends on its line.
- Tags with underscores, and comments of the forms `{ }`, `CO` and `COMMENT`, are fine.
- The bootstrap base writes its indicants in capitals. Other sources may use capitalised type names and the Markdown
  form, which the neutralizer folds.

### The language

- The Report's language, the module facility (`MODULE`, `DEF`, `FED`, `PUB`, `ACCESS`), formal holes (`NEST C "symbol"`)
  and PA/68's extensions. Nothing else.
- No `PAR` and no `SEMA` in the compiler.
- Every future is awaited. Nothing relies on cancellation.
- A `DPAR FOR` stands directly under a declarer: in an identity or variable declaration, or in a cast. The neutralizer
  knows no modes and takes the element's from there.

### Transput

The compiler and the runtime core use the module `SYSIO`, never the Report's transput.

### Widths that differ between the hosts

`ga68` and PA/68 give the same width to different modes. The module `PLATFORM` names the widths:

| Name | Width | For `ga68` | For PA/68 |
|---|---|---|---|
| `TINT` | 64-bit integer | `LONG INT` | `INT` |
| `TREAL` | binary64 | `LONG REAL` | `REAL` |

It has a text for each host: `src/sysio/platform.a68` and `src/sysio/platform_pa68.a68`. The conversions of a `REAL` to
a text and back use `TREAL`, so that both hosts print one text.

A module whose C routines have only these modes is one text for both, for example `src/sysio/foreigncalls.a68`.

### What `ga68` copies

- It copies a row wherever the row is yielded, given as a value or ascribed. A trim copies the whole row behind it.
- It writes every element of a row that a generator makes.
- It never gives storage back.

### The rules that follow from it

- a long text or a large structure is made once and handed on by its name (`HELDTEXT` of `SYSIO`, `REF Program`);
- a routine takes the rows it reads, not the structure that holds them;
- a routine that only hands its parameters on is no routine of its own;
- facts that several passes need are found by one routine, whose parts read its parameters where they stand
  (`module_facts`);
- a buffer begins small and doubles, and is cut to its length once, before it is handed on (the lexer's tokens).

## The files of the tools

The module `HOSTTEXT` reads and writes them. It has a text for each host: `src/sysio/hosttext.a68` with the C routines
of `src/sysio/wholefile.c`, and `src/sysio/hosttext_pa68.a68`. `SYSIO` stands on it.

### Reading a file

- The `ga68` variant takes a file by one `pread`, which leaves the descriptor's position where it is. A pipe is read
  from where it stands.
- The PA/68 variant is `fgets`, which the runtime serves in blocks.
- A file that cannot be read, and one for which there is no storage, is left to the library of `ga68`.

The library of `ga68` would take a system call for every byte.

### Malformed UTF-8

Both variants put U+FFFD for each maximal subpart of a malformed sequence, as the Unicode Standard says. So the lexer,
which refuses U+FFFD, sees one text at both stages.

`tests/tools/reads-check.py` compares the decoding with Python's.

### Files that tell no size

A pipe of the shell, a named pipe and a file of `/proc` tell no size, or 0. They are read to their end, so
`cat prog.a68 | pa68run /dev/stdin` works.

### Directories

A directory has no text. `read_text_file` refuses it: `cannot read DIR: Is a directory`.

`file_readable` says no to it, so the search for modules passes over a directory with a module's file name.

The PA/68 variant asks the system layer whether a descriptor is a directory, where a link leads and what a real path is. C's own
routines for these cannot be declared for a 32-bit host, as [the browser's](web.md).

A program under the reference interpreter may open a directory, and a read yields nothing, as on the other engines.

### The standard input

A tool of the bootstrap stage reads it one byte a call, and it has to: what it does not take is left for whoever reads
the descriptor next. `chars_of_descriptor` and `code_of_descriptor` are the routines, called through `SYSIO`.

A byte that broke a sequence belongs to the next character. A file moves back by it. For a pipe it is kept for the next
read, and forgotten at a close.

### Descriptors of the reference interpreter

They are its host's, read as the program asks ([When a file is read](transput/streams.md#when-a-file-is-read)).

`HOSTTEXT` says which file a descriptor is, how it may be used and whether it is a terminal: `descriptor_key`,
`descriptor_access` and `descriptor_terminal`.

`wholefile.c` also serves this interpreter at the bootstrap stage with what the system layer does elsewhere: whether a
descriptor is a directory, where a link leads, and the real path of a file.

### Writing

Every text file of a tool goes through `write_text_file` or `write_held_text_file` of `SYSIO`, which call
`put_descriptor_text`.

- The caller holds the row by its name, so the text is not copied.
- What the system takes in part or interrupts is gone on with.
- What it does not take is told, with its error number. The signal for a file that may not grow is held back meanwhile.
- With the PA/68 variant the runtime tells it, at the write or at the close.

### Rewriting a source

`rewrite_text_file`, which `pa68restyle` uses, writes beside the file first, then over it, and then removes what is
beside it (`remove_file`). `doc/options.md` says what that means for a user.

## Where the tools' storage grows

### What every compilation pays

The prelude is compiled again in every compilation. The results of the passes are handed on, in part, as values that
`ga68` copies.

`tests/tools/toolcost-check.py` bounds what the tools ask of the system, over a list of programs.

### Texts that no check bounds

- A long chain of structures, each holding a name of the next, in a native compilation.
- Modes nested deep, in the mode pass.
- Very many operators of one symbol in one range: `E-ID-7` compares every two of them.
- A very long display as an input of the interpreting session.

## How this is checked

| Check | What it holds |
|---|---|
| `make check-boot` | the neutralizer |
| `make check-fixpoint`, `make check-fixpoint-c` | that stage 1 writes what stage 0 writes |
| `make check-self` | the compiler's own sources in the front end, and applications before a declaration |
| `make check-shipped`, `make check-install` | the tools of an installation |
| `tests/tools/glibc-check.py`, in `make check-install` | the oldest C library that an installation runs with |
| `tests/tools/reads-check.py` | reading: system calls and decoding |
| `tests/tools/heldtext-check.py` | writing: the bytes of every character |
| `tests/tools/unsized-check.py` | files that tell no size, and directories |
| `tests/tools/toolcost-check.py` | what the tools ask of the system |
