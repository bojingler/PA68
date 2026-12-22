# Bootstrapping PA/68

PA/68 is written in PA/68. The first compiler is obtained through GNU Algol 68 (`ga68`),
which implements the Revised Report language plus a module facility and a C interface, but
not the PA/68 extensions, Report transput, formats or `PAR`.

## Stage ladder

```
ga68 + neutralized sources ─────────────▶ pa68-stage0  (extensions run sequentially)
pa68-stage0 + full sources + C backend ─▶ pa68-stage1  (extensions run in parallel, checked)
pa68-stage1 + full sources ─────────────▶ pa68-stage2  ; dump(stage1) must equal dump(stage2)
```

Concretely (`make`, artefacts in `../build`): `stage0/` holds the ga68-built tools (`pa68lex` …
`pa68run`, `pa68c`); `rt/libpa68sys.a` is the system layer built by cargo from `rt/sys`;
`rt/rtcore.c` and `rt/libpa68rt.a` are the runtime core `rt/core/rtcore.a68` compiled by
`stage0/pa68c --runtime` and gcc. `stage0/pa68cc [--prelude F]... file -o exe` compiles a
program to C and links it (`doc/cabi.md`), `stage0/pa68crun` compiles, runs and removes (the
C backend as an engine for `tests/tools/run-check.py`; `make check-c`). A stage-1 tool is
`pa68cc` applied to a driver with every module as a prelude, in dependency order:
`standard ga68compat hosttext sysio lexer neutralize skeleton parser compilation modes ident coerce
scope effects ir lower platform numtext widenum values interp cheader cgen` (`tests/tools/self-check.py` keeps
the list).

The tools of the bootstrap stage are compiled by ga68 for the build's processor level (`PA68_MARCH`, appended to
`GA68FLAGS`: `-march=x86-64-v4 -mtune=generic` by default, `-march=x86-64-v3` or `-march=x86-64` for a bootstrap on
an older processor; ga68 takes all three, as GCC does) and link the start check, which ends them on an older
processor with a message (`doc/native.md`, "The processor level of a build"). The run-time library of ga68 that
they link statically is the one ga68 was built with, for the baseline here. Before X170b they were baseline code:
what the level changes for them is in the table there.

What an installation ships (decision D108, X174): the reference interpreter `pa68run` and the interactive engine
`pa68i` of stage 1, which PA/68 builds of these sources (`make` builds both: `SHIPPED_S1` in the Makefile), and the
other tools of the bootstrap stage. A tool that ga68 builds keeps everything it allocates (its library never frees:
a quarter of a kilobyte a call of an interpreted routine, and before X179 a kilobyte a turn of an interpreted loop with a
subscript, so a benchmark run on the interpreter of the 0.4.0 package took the machine's memory); the tools of stage 1
collect. Over the run tests and the corpora (1092 programs) the interpreter of stage 1 takes 1.16 times the time of
stage 0's (the median of the programs, most of it the front end on the prelude; 1.06 to 1.29 for four fifths of them;
1.53 before X179) and five times on a long interpreted loop, and holds 80 MB where stage 0's holds 307 (the median;
201 MB at most, where stage 0's took 11.8 GB). What it pays for an instruction is the native code's in general
(`doc/native.md`, "What the interpreter an installation ships pays"). The interactive engine of stage 1 is
linked as a host of the JIT, the runtime whole and its symbols exported to the objects it loads, as stage 0's is. Every
program of stage 1 links `src/sysio/ownstack.c` too: its local rows lie on the runtime's data stack, but its parser
recurses on the machine stack, and brackets nested a thousand deep took it past the 8 MiB of a shell. The interpreter's
`LONG INT` has 128 bits at stage 1, where a 64-bit sum does not wrap by itself: its checked `+`, `-` and `*` wrap such a
result to 64 bits and count it as the overflow it is on the other engines. `make check-shipped` runs the run tests, the
corpora and the transcripts on the two tools; `make check-install` asks that an installation holds them.

A one-worker inline elaboration is a conforming schedule for every deterministic extension
(Foundation §5.5, §5.13), so neutralizing the extensions does not change the meaning of the
compiler, and the stage-1/stage-2 fixpoint is at the same time a determinism test.

What the tools of the bootstrap stage pay where a text grows. A native compilation of a program of one line holds
0.52 GB (`tests/tools/toolcost-check.py` bounds it), most of it the program and the passes' results handed on as
values, which the bootstrap compiler copies, and the prelude compiled again in every compilation (a prelude kept in
compiled form would be a design of its own). Bounded by no check: a chain of structure modes, each holding a name of
the next, costs a native compilation about 12 MB a mode (2.5 GB for 200, 12 GB for 1000); the mode pass holds about
4 MB a level of a mode nested deep (a name of a name of ... an integer 200 deep: 0.96 GB for `pa68modes`); the
identification compares every two operators of one symbol in a range (`E-ID-7`), so one operator declared for 12 000
operand modes takes the front end 3.5 s, for 3 000 0.4 s; and the interpreting session runs past 24 GiB on an input
with a display of 30 000 elements.

## Bootstrap-safe dialect (BS)

Everything that ga68 compiles (the compiler, the neutralizer, the runtime core) stays within:

* UPPER stropping, ASCII source text, one statement per line where practical.
* Only the Report language, the module facility (`MODULE … DEF … FED`, `PUB`, `ACCESS`),
  formal holes (`NEST C "symbol"`) and the PA/68 extensions. No other dialect features:
  no underscores in bold words, no `'` selection, no digits in bold words, no comments inside
  tags, no string denotation spanning lines. Underscores in tags and `{ }`, `CO`, `COMMENT`
  comments are fine (ga68 reads them). The bootstrap base (`HOSTTEXT`, `SYSIO`, `LEXER`, `NEUTRALIZE`,
  `pa68lex`, `pa68neutralize`) reaches ga68 without neutralization and therefore writes its
  indicants in capitals; every other source may use the capitalised type names and Markdown
  form of D24/D25, which the neutralizer folds.
* No Report transput in the compiler or runtime core; they use the `SYSIO` module, which
  exists in a ga68 variant (POSIX prelude) and a PA/68 variant (foreign interface).
* Where the two hosts give the manifest's widths to different modes, the code names the width
  through the `PLATFORM` module, which has one text per host: `src/sysio/platform.a68` for ga68
  (`TREAL`, binary64, is `LONG REAL` there, since ga68's `REAL` is binary32; `TINT`, the 64-bit
  integer, is `LONG INT`) and `src/sysio/platform_pa68.a68` for PA/68 (`TREAL` is `REAL`, `TINT`
  is `INT`). A module whose C holes have only these modes in their signatures is one text for both
  hosts, whose mappings of C types differ (`src/sysio/foreigncalls.a68`). The Report's conversions of
  `REAL` values run on `TREAL`, so both engines print a `REAL` alike.
* The text of a file is taken through the `HOSTTEXT` module, which has one text per host as well:
  `src/sysio/hosttext.a68` for ga68 and `src/sysio/hosttext_pa68.a68` for PA/68. The library of ga68 reads a
  file a byte a system call, 276 383 calls of `read` for the standard prelude in every compilation,
  which costs one compilation 0.03 s and compilations side by side up to a third of their time, by how the
  file of the prelude happened to be written (`doc/validation.md`). The ga68 variant takes the bytes of the
  file in one block from a routine in C (`src/sysio/wholefile.c`: one `pread`, which leaves the position of
  the descriptor where it is) and decodes them there (X219): UTF-8 by the Unicode Standard's substitution of maximal
  subparts, U+FFFD for each, as the runtime of PA/68 decodes for the tools of stage 1 (`tests/tools/reads-check.py`
  holds it to Python's decoder). Until X219 a text with a byte beyond ASCII was read by the library, which makes
  nothing of a sequence cut short at the end of a text and takes up to three bytes behind a malformed one into it
  (a quote, the end of a comment, a newline): the lexer, which refuses U+FFFD wherever it stands (manifest 3.3,
  D122), saw other texts at the two stages. Only a file that cannot be read (a directory), an error of the system
  or no storage is left to the library. The object is linked into every program of the bootstrap stage by the line of the Makefile
  that gives them `ownstack.o`. The PA/68 variant is `fgets`: the runtime of PA/68 reads in blocks (five reads
  for the prelude). The standard input is read a byte a call on the bootstrap stage still, a session's lines
  and a program's own input under the reference interpreter, and has to be: what is not taken stays for
  whoever reads the descriptor next. Since X219 that reading is the C routine's too (`chars_of_descriptor`,
  `code_of_descriptor`, through `SYSIO`), decoded so: the byte that broke a sequence is the next character's, put
  back by a file that moves back and kept by a pipe for the descriptor's next read (forgotten at a close). The
  reference interpreter reads a program's files so as well.
  A file that tells no size, or the size 0, is read to its end (X114): a pipe of the shell given by its name
  (`cat prog.a68 | pa68run /dev/stdin`, a process substitution), a named pipe, a file of `/proc`. The ga68
  variant reads the block as far as there are bytes where the file can be read at a place (a file of `/proc`,
  an empty file: the block doubles from 64 KiB), and where it cannot (a pipe) from where the descriptor stands,
  in C as well since X219 (the library read it, a byte a system call); the PA/68 variant reads in pieces until a
  piece is empty. A directory has no text: `read_text_file` of `SYSIO` refuses it
  (`cannot read DIR: Is a directory`, the status the tool has for a file it cannot open), and `file_readable`
  says no to it, so that the finder of modules passes over a directory of a module's file name as it did
  before (its text was empty and defined nothing). Whether a descriptor is a directory is the one question
  of the host: `fstat` in `wholefile.c`, the system layer's `pa68_sys_fd_directory` in the PA/68 variant (C's
  `fdopendir` yields a pointer, which a 32-bit host cannot take as an integer of 64 bits; the link targets and real
  paths of the library's test come from the layer too, and `wholefile.c` has the three entries for the bootstrap
  stage's reference engine, which runs that text in `check-self`). The
  reference interpreter's `fopen` read through the same routine until X151 (it held a file whole as a book from
  the open on); since X151 its descriptors are its host's, read as the program asks (`doc/transput.md`, "When a
  file is read"), and the module says which file a descriptor is, how it may be used and whether it is a terminal
  (`descriptor_key`, `descriptor_access`, `descriptor_terminal`: `fstat`, `fcntl` and `isatty` in `wholefile.c`,
  the system layer of the runtime in the PA/68 variant). A program run there reads a file of `/proc` as the
  compiled engines do, and a directory is opened and yields nothing to a read, as `open` and `read` do there. `tests/tools/unsized-check.py` (in
  `check-limits`, and in `check-fp-stage1` for the tools that PA/68 built) runs every tool on such files.
  The module writes as well (X99): `put_descriptor_text` writes a head and the first characters of a row that
  its caller holds by its name, and every text file of a tool is written through it (`write_text_file`,
  `write_held_text_file` of `SYSIO`). The text of a compilation is megabytes, and the library is given a
  string, which a program of ga68 copies when it is given, makes the bytes in a second row, and tells nothing
  of a write that fails. The ga68 variant gives the characters one by one to a block in C (`wholefile.c`
  again), which holds them as UTF-8, the bytes the library writes for a character (compared for every
  character there is by `tests/tools/heldtext-check.py`), and is written to the file: in one piece where the
  system takes it so, going on where it takes a part or is interrupted, and with the system's error number
  for an answer where it does not take it (the signal of a file that may not grow is not taken meanwhile: the
  tool is to say which file it could not write). The PA/68 variant writes the string and asks the runtime,
  which says at the write or at the close of the file what the system did not take; `SYSIO` asks both.
  And it removes a file (X103, `remove_file`): the ga68 variant gives the name to the block and the routine in
  C removes the file of it (the library of ga68 has no such routine), the PA/68 variant hands the name's bytes
  in UTF-8 to the C library's `unlink`. `rewrite_text_file` of `SYSIO`, by which the restyle tool writes a
  source, is built of the two: the text beside the file first, then over it, then what is beside it removed
  (`doc/options.md`).
* A program of ga68 copies a row wherever it is yielded, given as a value or ascribed (a structure with all its
  rows; a trim, the whole row behind it), writes every element of a row that a generator makes, and gives
  nothing back. What a tool asks of the system is therefore what it costs (`doc/validation.md`, "What a
  compilation asks of the system"): a long text or a large structure is made once and handed on by its name
  (`HELDTEXT` of `SYSIO` for the text of a compilation, `REF Program` from the linker to the tool), a routine
  takes the rows it reads and not the structure that holds them, a routine that only hands its parameters on
  is no routine of its own, facts that several passes need are found by one routine whose parts read its
  parameters where they stand (routines inside a routine: `module_facts`), and a buffer begins small.
* No `PAR` or `SEMA` inside the compiler itself.
* Every future created is awaited; nothing relies on cancellation.
* `DPAR FOR` appears only directly under an explicit declarer (identity or variable
  declaration, or cast), so a mode-blind rewriter can find the element mode.
* Target-width arithmetic goes through platform modes (`TINT`, `TBITS`) because ga68's
  `INT` is 32 bits and PA/68's is 64.

## Neutralizer rewrites (token level, line preserving)

| PA/68 construct | Report-profile text handed to ga68 |
|---|---|
| `DPAR (u1, …, un)` | `(u1, …, un)` |
| `DPAR FOR i … DO body OD` under declarer `[] M` | closed clause: compute the iteration count, declare `[1 : n] M`, fill it with a serial loop, yield it |
| `ASYNC clause` | `clause` |
| `AWAIT e`, `SNAPSHOT e` | `e` |
| `FUT M` | `M` |
| `PURE PROC`, `PURE OP` | `PROC`, `OP` |
| `VEC` | `HEAP`; a blank behind the word takes the fourth letter where no word follows it, else the line moves by one column (X156) |
| PA/68 pragmats | comments |
| `Node`, `LexResult`, `**begin**` (bold words with lower-case letters, underscores or Markdown stars) | `NODE`, `LEXRESULT`, `BEGIN` padded with blanks to the same length |
| a Markdown document (`.a68.md`, D25) | prose, fences and comments become blanks (newlines kept), the code blocks stay in place |
| `ACCESS SYSIO` | the ga68 variant of the module |

The neutralizer is `pa68neutralize input.a68 [-o output.a68]` (module `NEUTRALIZE`,
`src/boot/neutralize.a68`); with `--report` it reads a text of the Report profile, whose words of the extensions
and of the modules are bold tags, folded and kept (X155), and with `--point` a text in POINT stropping, which it
writes in upper stropping: a bold word without its point and a blank behind it, a tag in small letters, the
comments as blanks (X163). It is column preserving: deleted tokens become blanks of the same
length, pragmats become comments of the same length, and a `DPAR FOR` expansion keeps every
newline of the original header and body, so ga68 diagnostics point into the PA/68 source.
The Makefile compiles the bootstrap base (`HOSTTEXT`, `SYSIO`, `LEXER`, `NEUTRALIZE`, the drivers
`pa68lex`, `pa68neutralize` and `pa68restyle`) directly and lowers every other source into
`$(O)/stage0/gen/` first. `make check-boot`
verifies that the base sources pass through the neutralizer unchanged and that the programs
in `tests/boot/` lower, compile with ga68 and produce their expected output.

Once the front end computes modes, the same lowering becomes `pa68 --lower=report`, which
turns an extended-profile program into Report ALGOL 68 runnable on any conforming
implementation and doubles as a differential oracle for the extensions.
