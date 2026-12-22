# The command line: the switches of the compiler and its tools

What every program of the toolchain takes on its command line, in one place. The tables that say which tool
takes which switch, the names of the checks, the tuning items, the processors and the targets are compared with
the drivers' own tables by `make check-options` (`tests/tools/options-check.py`), and the command lines of the
last section are run there as they stand: when a driver gains a switch, this file gains its line.

## How a command line is read

    TOOL [switch]... FILE [the program's own arguments]

- A switch is a flag (`--opt`), takes the next argument as its value (`--prelude FILE`, `-o FILE`), or carries
  its value behind an equals sign in the same argument (`--check=LIST`). Switches may stand in any order, before
  or behind the file. The engines that interpret are the exception (`pa68run`, `pa68i` with a file, `pa68jrun`):
  there the first operand is the program, and everything behind it is the program's own.
- The standard environment is a unit of its own kind (D79): a tool takes the one of its installation, beside its
  own directory (`../share/pa68/prelude/standard.a68`; a build directory has that layout, linked to the tree's
  `rt/prelude`), and `--standard FILE` gives another. No command line has to name it.
- Every tool answers `--help` with its usage line and a line for each of its switches, and `--version` with its
  version: on the standard output, with status 0. The wrappers answer with their own usage and the switches of
  the tool behind them.
- An argument written as a switch (a dash and more) that the tool does not take is refused: one line on the
  standard error that names it, status 2 (`pa68c: unknown switch --optimise (pa68c --help lists the
  switches)`). So is a switch that needs a value and stands last, and one that carries its value behind an
  equals sign written without it (`pa68c --cpu`, `pa68c --ir-listing`: "the switch --cpu needs a value"; X175). A
  lone `--` ends the switches: what follows is a file, also where its name begins with a dash.
- Any other argument is an operand: the program for `pa68c` (one a compilation: a second one is refused), a
  file to dump for each of the dumping tools, the program and then its arguments for the engines. A tool that
  needs a file and is given none prints its usage line and ends with status 2.

## Which tool takes which switch

The compiler is `pa68c`; `pa68run` is the reference interpreter (engine E1), `pa68i` the interactive engine,
`pa68ir` to `pa68skel` dump what one pass of the front end made of a program (`doc/validation.md`).

| Switch | pa68c | pa68run | pa68i | pa68ir | pa68effects | pa68scope | pa68coerce | pa68ident | pa68modes | pa68parse | pa68skel |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `--standard FILE` | x | x | x | x | x | x | x | x | x | | |
| `--prelude FILE` | x | x | x | x | x | x | x | x | x | | |
| `-I DIR`, `-L DIR` | x | x | x | x | x | x | x | x | x | x | x |
| `--gnu` | x | x | x | x | x | x | x | x | x | x | |
| `--supper` | x | x | x | x | x | x | x | x | x | x | |
| `--report` | x | x | x | x | x | x | x | x | x | x | x |
| `--point` | x | x | x | x | x | x | x | x | x | x | x |
| `--fold-sizes` | x | x | x | x | x | x | x | x | x | x | x |
| `-o FILE` | x | | | | | | | | | | |
| `--native` | x | | x | | | | | | | | |
| `--target=TRIPLE` | x | | | | | | | | | | |
| `--runtime` | x | | | | | | | | | | |
| `--module` | x | | | x | | | | | | | |
| `--check=LIST` | x | x | x | x | | | | | | | |
| `--vec=LIST` | x | x | x | | | | | | | | |
| `--vec-memory=AMOUNT` | x | x | x | | | | | | | | |
| `--opt` | x | x | | x | | | | | | | |
| `--explain-opt` | x | | | | | | | | | | |
| `--cpu=NAME` | x | x | | x | | | | | | | |
| `--tune=ITEM,...` | x | x | | x | | | | | | | |
| `--trace` | | x | | | | | | | | | |
| `--prompt=TEXT` | | | x | | | | | | | | |
| `--more=TEXT` | | | x | | | | | | | | |
| `--count` | | | | x | x | x | x | x | | x | x |
| `--all` | | | | x | | | | | | | |
| `--vec-sites` | | | | x | | | | | | | |
| `--vec-bodies` | | | | x | | | | | | | |
| `--vec-texts` | | | | x | | | | | | | |
| `--ir-listing=FILE` | x | | | | | | | | | | |
| `--source` | | | | x | | | | | | | |
| `--version` | x | x | x | x | x | x | x | x | x | x | x |
| `--help` | x | x | x | x | x | x | x | x | x | x | x |

The three tools of the bootstrap base read their arguments themselves:

| Switch | pa68lex | pa68restyle | pa68neutralize |
|---|---|---|---|
| `--count` | x | | |
| `--roundtrip` | x | | |
| `--gnu` | x | | |
| `--supper` | x | | |
| `--point` | x | x | x |
| `--extended` | x | | |
| `--no-modules` | x | | |
| `--report` | x | x | x |
| `--check` | | x | |
| `--stdout` | | x | |
| `--modes FILE` | | x | |
| `-o FILE` | | | x |
| `--version` | x | x | x |
| `--help` | x | x | x |

## What is compiled

- `--standard FILE` gives a unit of the standard environment: the standard prelude (`rt/prelude/standard.a68`), the
  additions for programs written for GNU Algol 68 (`rt/prelude/ga68compat.a68`), the host of the interactive engine
  that the compiler's own sources use (`rt/prelude/jit_pa68.a68`). Where none is given, the tool takes the standard
  prelude of its installation, and with `--gnu` its GNU additions behind it; a tool that finds none there says so
  and ends with the status 2. A unit given so must define `STANDARD`, `GA68` or `JIT` (else `E-MOD-17`), and a unit
  that defines one of them is given so (else `E-MOD-16`, also for a program that is such a module): the standard
  environment is no longer whatever packet bears its name.
- `--prelude FILE` gives a module that the program uses, which is then not looked for. Both may be given any number
  of times; the units stand in the order given, the installation's standard environment first.
- `-I DIR` and `-L DIR` (also written `-IDIR`, `-LDIR`) add a directory in which a module is looked for that a
  unit accesses and no unit given defines. The module `ROWS` is the file `rows.a68` or `rows.a68.md`, the first one
  in: the working directory, the program's directory, the directories of `-I` and `-L` in their order, those of
  the environment variable `PA68_LIB` (separated by colons), and `lib` beside the directory of each prelude
  (`rt/lib`; `spec/modules.md` section 6, `doc/libraries.md`). `-L` is also given to the linker by the wrappers,
  for the libraries that a program names in a link pragmat.
- The file is a program, or a module to be checked or dumped for itself. A file named `.a68.md`, or one whose
  first line says so, is a Markdown document whose code blocks are the program.
- `--module` (the compiler; for `pa68ir`, below) compiles a prelude packet for linking (separate compilation, spec/modules.md
  section 10): the text named by `-o` is the packet's object, and its interface `base.pa68i` is written beside it
  (`base` the module's indication in small letters).  Whether the file is a module text is read as the compiler
  reads the source (the code blocks of a Markdown document too); a file that is no module text is compiled as a
  particular program.  It cannot be given with `--report`, `--point` or `--supper` (status 2): a module is read in
  the extended profile and in upper stropping by every compilation that accesses it.  A compilation that finds a
  module's interface on the search path reads it and not the module's source, wherever on the path each lies: an
  interface is taken before a source, so sources in `src/` and their objects and interfaces in `obj/` work with
  `-I obj`.  The wrappers take `-c` for it (below, "Modules compiled separately").
- `--runtime` (the compiler only) says that the file is a module of the runtime core, whose routines of the
  outermost range are exported under their names; the text holds, and elaborates when a program starts, what
  those routines need of the units given (`doc/native.md`, "What a start costs"). The Makefile uses it for
  `rt/core`; a program never needs it.

## How the text is read

- The default is upper stropping: reserved words and mode indications in capitals, PA/68's extensions and
  modules reserved.
- `--gnu` takes what texts written for GNU Algol 68 use beyond the Report as well, among them `NOTE ... ETON`
  comments, tags that end in an underscore and, in a program, a case clause with a single unit in its in part
  (D110); without `--standard` it also takes the installation's `ga68compat.a68`, for what that compiler's standard
  environment has and the Report's has not (with `--standard`, `--standard rt/prelude/ga68compat.a68` names it).
- `--supper` reads reserved words in small letters (`begin print (x) end`), as GNU Algol 68's supper stropping;
  it takes those conveniences too.
- `--report` reads the program in the Report profile (Foundation §0.3, `spec/manifest.md` section 5; X155): no bold
  word is reserved beyond the Report's, so the words of the extensions (`DPAR`, `ASYNC`, `AWAIT`, `SNAPSHOT`, `FUT`,
  `PURE`, `VEC`) and of the module facility (`MODULE`, `DEF`, `FED`, `PUB`, `ACCESS`, `NEST`, `POSTLUDE`) may be declared as
  mode indications and operators, as in any program of the Report, and the extensions and modules are not there to
  be used. Only the program is read so: the units given with `--standard` and `--prelude` and the modules found are
  PA/68 texts and are read as such. It combines with `--gnu` and `--supper`. The compiler records the profile at the
  head of its text (`/* pa68 profile: report */` or `# pa68 profile: report`, behind the lines of the link
  pragmats); a text without the line is of the extended profile. A session of `pa68i` reads its inputs as modules
  of the session and refuses the switch (status 2); with a FILE (`pa68jrun`) the file is read in the profile. The
  pragmat `PR profile ... PR` is passed over with a warning (`W-pragmat`): the command line chooses the profile
  (decision D88).
- `--point` reads the program in POINT stropping (`spec/manifest.md` 4.2; X163, decision D97): a bold word is written
  behind a point (`.BEGIN`, `.INT`, `.CO`), a tag in either case (`Count` is `count`). Only the program is read so,
  as with `--supper`; the two are stroppings of their own and are refused together (status 2). A session of `pa68i`
  refuses it, as it refuses `--report`; `pa68neutralize --point` writes the text in upper stropping for GNU Algol 68
  (a bold word without its point and a blank behind it, a tag in small letters, the comments as blanks).
- `--fold-sizes` reads a size beyond those PA/68 provides (more `LONG`s than `LONG LONG`, more `SHORT`s than `SHORT
  SHORT SHORT`, for `BYTES` than `SHORT SHORT`) as the longest or the shortest size, one mode with it, in the program
  and in every unit the tool reads, a session's inputs too (X168, decision D103; `spec/manifest.md` 2.6). Without
  it such a declarer or denotation is `E-SYN-61`, whose message names the sizes and the switch.
- `pa68lex` alone also has `--extended` and `--no-modules`, which set what the lexer reserves; the other tools
  reserve the extensions and the module words unless `--report` is given.

## What is written

- `-o FILE` names what the compiler writes. `pa68c` writes one text: C for the C backend, or assembly for the
  native one where `--native` is given or the file's name ends in `.s`.
- `--native` selects the native backend in `pa68c` (`doc/native.md`) and the compiled session in `pa68i`
  (`doc/repl.md`: every input is compiled, loaded into the process and entered; without the switch `pa68i`
  interprets).
- `--target=TRIPLE` names the target. Known: `x86_64-linux-gnu`, which is the default, and `wasm32-wasip1`
  (WebAssembly with WASI preview 1), for which `pa68c` writes C only (`--native` is refused): the C text of the
  reference interpreter of the browser, which `make web` builds (`doc/web.md`).
- The dumping tools write their dump to the standard output; `--count` writes one line of counts instead, and
  `--all` (`pa68ir`) dumps the routines of the preludes too, which are otherwise only counted; `--vec-sites`
  (`pa68ir`) prints in the place of the dump what the compiler finds of each vector generator for the table of sites
  (its consumers, host reads and writes, escapes: `doc/native.md`), and with `--module` the table of a packet compiled
  for linking (code compiled apart may read what its module keeps); `--vec-bodies` (`pa68ir`) prints in the place of
  the dump which bodies of `DPAR FOR` loops a device can run and the first reason where one cannot (`doc/ir.md`), with
  the checks of `--check=LIST` and the program's pragmats: nothing else `pa68ir` prints depends on the checks;
  `--vec-texts` (`pa68ir`) prints the same and, behind every body a device can run, its OpenCL C text as the native
  emitter puts it into the executable (`doc/vec.md`).
- `--ir-listing=FILE` (the compiler, and the wrappers `pa68nc` and `pa68cc`, which hand it on) writes the listing of
  the intermediate representation the compilation compiles into FILE, beside the text of `-o`: after the optimiser
  where `--opt` is given (with the tuning of `cpu.tune` where a wrapper reads one), as the lowering made it otherwise
  (decision D109; `doc/ir.md`, "The listing"). It is the dump of `pa68ir` with every source line before the
  instructions made from it, the routines of the units given before the program that the compilation needs a line
  each. No listing is written without the switch, nor where the compilation is refused; the switch needs a file,
  and one that is not the text of `-o`. `pa68ir --source FILE` prints the same listing on the standard output
  (`--all`: every routine whole; `--count` wins over it).

## The checks

`--check=LIST` sets the checks of a compilation: names separated by commas, each switching its check on, or off
with `no-` before it; `all` and `none` set every one. The list is read from left to right
(`--check=none,overflow`: that check alone).

| Check | A program that fails it ends with | Switched by |
|---|---|---|
| `bounds` | `F-bounds`: a subscript or a trim outside its row, rows of other bounds in an assignation | the compiled engines; the reference interpreter always checks |
| `overflow` | `F-integral-overflow`: without the check integral arithmetic and `SHORTEN` of an integer wrap, which is their meaning in PA/68 | every engine |
| `real` | `F-division-by-zero` and the other real exceptions; without it they propagate as IEEE 754 has them (`doc/floating.md`) | every engine |
| `all`, `none` | every check of this table on, or off | |

The defaults: the compiler (`pa68c` and its wrappers) checks everything but `overflow`; the reference
interpreter and the interactive engine (`pa68run`, `pa68i`, `pa68jrun`) check everything. So a program that
overflows runs on through `pa68nrun` and fails under `pa68run` unless both are given the same list. A check
switched off does not make an undefined program defined: with `--check=no-bounds` a compiled program writes
where its subscript points. The pragmat `PR real exceptions ieee PR` in a program has the effect of `no-real`
for that program, and `PR check LIST PR` that of `--check=LIST`, read after the command line (below). An unknown
name ends the tool with status 2. What the other checks of the specification's
check set find (a dereference of `NIL`, a scope that has ended, an undefined value, the isolation of a body, an
assertion) is checked always, and those are no names of the list: the tools took `nil`, `scope`, `undefined`,
`isolation` and `assert` and switched nothing by them until X141 (decision D78).

## The optimiser and the processor

- `--opt` runs the optimiser over the intermediate representation before any engine sees it (`doc/ir.md`,
  `doc/native.md`): in the compiler, in the reference interpreter (which then interprets the optimised form)
  and in the dump of `pa68ir`. Without it nothing is optimised; there are no levels.
- `--explain-opt` (the compiler) is `--opt` with the optimiser's account on the standard error: a line for
  every routine and thing done, with its place in the source (calls copied in place, routines copied for the
  routines they are given, values forwarded, stores deleted, brackets elided).
- `--cpu=NAME` names the processor whose facts tune the code, and the instruction set level the native text may use
  (X171, D105; `doc/native.md`, "Packed loops"). Known: `generic` (the default: the build's level, read from
  `share/pa68/level` beside the tools, `x86-64-v4` where the file is missing), `x86-64` (the baseline: maps
  packed in SSE2), `x86-64-v3` (AVX2), `x86-64-v4` and `generic-v4` (AVX-512 at 256 bits: AVX2's forms), and `zen5`
  (AVX-512 at 512 bits). A program compiled for a level above the build's checks the processor at its start and
  ends with status 70 where it lacks the level.
- `--tune=ITEM,...` changes single facts of that processor; it may be given several times, and later items win.

| Item | What it sets | Default |
|---|---|---|
| `inline-budget=N` | the longest routine, in instructions, that is copied in place of its call; 0 copies nothing | 40 |
| `inline-depth=N` | how many levels of calls inside a copied routine are copied too | 3 |
| `inline-growth=N` | the instructions the copies of one routine may add in all, in place or as copies for routines given; a routine that weighs no more than that may have four copies for routines given whatever they add | 1000 |
| `loop-align=N` | the alignment of loop heads in bytes; 0 for none | 16 |
| `prefetch` | prefetch hints for rows walked in order (`prefetcht0`) | none |
| `prefetch=HINT` | the same with the instruction named (`prefetcht0`, `prefetcht1`, `prefetcht2`, `prefetchnta`) | |
| `no-prefetch` | no hints | |
| `distance=N` | how many bytes ahead a hint points | 128 |
| `latency=N` | the cycles a hint has to hide | 300 |
| `pack-from=N` | from how many turns a map takes its packed forms: the lanes at the least (2, 4 or 8), four at 512 bits (the first chunk is of 256 bits); fewer turns go one a step | the lanes, 4 at 512 bits |

  An unknown processor or item, or an item whose number is none, ends the tool with status 2. `pa68tune`
  measures the items in on the machine it runs on and writes them to `cpu.tune` beside the tools; the wrappers
  `pa68nc` and `pa68cc` put that file's switches before their own, so a switch on the command line wins
  (`doc/native.md`; remove the file to return to the defaults).

## Running a program

- `pa68run [switches] FILE [argument]...` interprets the program; the arguments behind the file are the
  program's. `--trace` writes a line for every instruction it elaborates to the standard error (its number and
  operation: thousands of lines before a program's first statement, since the standard prelude is elaborated
  first).
- `pa68i [switches]` is a session: inputs from the standard input, each elaborated when its brackets are
  closed, the value of a unit shown. `--prompt=TEXT` and `--more=TEXT` set the two prompts (`> ` for an input,
  `. ` for its continuation). `pa68i [switches] FILE [argument]...` runs the file as one program and ends with
  its status.
- The engines that compile first take the compiler's switches and then the file: `pa68nrun` (natively) and
  `pa68crun` (through C) compile into a temporary file in `TMPDIR` (else `/tmp`), run it and remove it with
  everything the compilation made there (`make check-options` asks); `pa68jrun` is `pa68i --native`
  on a file. Behind the file, every word is the program's argument, as for `pa68run` and `pa68i`.
- Devices (`doc/vec.md`): `--vec=LIST` names the devices a program with vector generators attaches (and, since V7b,
  any list but `none` makes `pa68c` and `pa68i --native` write the entries of the bodies of `DPAR FOR` loops a device
  can run), and
  `--vec-memory=AMOUNT` how much of each device's memory its `VEC` storage may hold. `pa68c` records both in the
  program's text as its defaults (and only where they are given), which `PA68_VEC` and `PA68_VEC_MEMORY` override
  when it runs; `pa68i` takes them for the session; `pa68run` takes them and attaches nothing. A value that is no list
  or no amount ends the tool with status 2. The run wrappers give a program the `pa68devices` beside them
  (`PA68_DEVICES`), which verifies a device in a child of the program; `pa68devices [LIST]` lists devices and their
  records, `--measure`, `--show FILE`, `--verify ITEM` and `--set` are its other switches (`doc/vec.md`).

## The wrappers

`pa68c` writes a text; the wrappers make a program of it. They take the compiler's switches and hand them on;
their `--help` lists them. A wrapper finds the compiler beside its own file (links resolved) and the runtime from
there: `../rt` in a build directory, `../lib/pa68` in an installation (`make install`); it names no directory of its
own, so a build directory or an installation may be moved or copied.

| Wrapper | What it does | Its own part |
|---|---|---|
| `pa68nc [switches] FILE [OBJECT]... -o PROGRAM` | compiles natively, assembles, links with the runtime and the objects of modules compiled separately | reads `-o`, `--target=`, `-L`, `-lNAME`, `-c`, objects (`*.o`); leaves `PROGRAM.s` and `PROGRAM.o` beside the program |
| `pa68cc [switches] FILE [OBJECT]... -o PROGRAM` | compiles to C, compiles and links that with the system's C compiler | reads `-o`, `-L`, `-lNAME`, `-c`, objects (`*.o`); leaves `PROGRAM.c` and `PROGRAM.o` |
| `pa68nrun`, `pa68crun` `[switches] FILE [argument]...` | the same and run the program with the words behind its file as its arguments | the program's status is theirs; 3 where the program is refused, 2 where the command line is; `-lNAME` is refused, as by the other engines (a program names its libraries in link pragmats) |
| `pa68jrun [switches] FILE [argument]...` | `pa68i --native` on the file | |
| `pa68tune` | measures the tuning items in (`--cpu NAME`, `--repeat N`, `--workloads DIR`, `--program FILE`, `--dry`) | writes `cpu.tune` |

The wrappers read their own switches as the tools read theirs. `-o` or `-L` that stands last needs a value;
`pa68nrun` and `pa68crun` refuse `-o`, because they run the program and remove it again; a lone `--` ends
the wrapper's switches as it ends the compiler's; a wrapper that is given nothing prints its own usage line.
The run wrappers read switches before the program's file only: a switch that takes a value (`-o`, `-I`, `-L`,
`--standard`, `--prelude`) takes the word behind it, the word behind a lone `--` is the file, a lone dash is a
name, and `pa68nrun prog.a68 -o x --help` hands `-o x --help` to the program (until X143 they gave everything to
the compiler, which refused a second operand).
Each of these is one line on the standard error and status 2. `pa68jrun` hands everything on to `pa68i`
(given nothing, it is the session).

The libraries of a program's link pragmats are linked by the system's linker on every engine (`doc/foreign.md`).
`-L ""` is refused by every tool (an empty word names no
directory).

**Modules compiled separately (M3).** `pa68nc -c FILE -o BASE.o` (likewise `pa68cc`) compiles a module's packet for
linking: the object, and the module's interface beside it; `-o` names an object (`.o`), which the interface names. A
program is linked with the objects its interfaces name and the objects given, each once however often it is named
(`pa68nc prog.a68 -o prog`, `pa68nc prog.a68 rows.o -o prog`); its own object `PROGRAM.o` stays beside it, so that a
link alone takes new objects of its modules (`pa68nc prog.o rows.o -o prog`). Every object a wrapper makes carries its
facts in a section that is not loaded (`.pa68`: a program or a module, the engine, the libraries of its link pragmats
and of the interfaces it was compiled against), from which the link alone takes the libraries, with `-L DIR` and
`-lNAME` for the linker. Each told in one line: objects of modules without the object of a particular program, the
objects of two programs, an object of the other engine (`pa68cc`'s given to `pa68nc`), an object given that is not
there, `-c` with an output that is no object (status 2); an object that an interface names and that is not there, a
module's object that is not given (`E-MOD-2`), an object compiled against another interface of a module than the
module's object given, a module's object given to the link of a program that was not compiled against its interface
(`E-MOD-9`), all status 1. A tool given an object or an interface where it wants a program text (`pa68run rows.o`,
`pa68c`, `pa68i`) says so, status 2.

## The status a tool ends with

| Status | Meaning |
|---|---|
| 0 | done; a program that ran has ended |
| 1 | the program failed (a line `error F-...` on the standard error says where and why) |
| 2 | the command line: an unknown switch, a switch without its value, a file that cannot be opened, an unknown check, processor, item or target, a missing or a second program; and a text that cannot be written (`cannot write FILE`) |
| 3 | the text is refused: diagnostics `error E-...` |
| 70 | a fault of the implementation, or a limit of it that a program met (`F-implementation`); a fault of the IR verifier (`E-IR-1`) |
| 71 | the program ran out of stack or memory, or asked for a row beyond the address space (`F-resource-exhaustion`) |
| 72 | every task of the program is halted at a `DOWN`, with nothing pending that could wake one (`F-deadlock`) |

A warning (`warning W-...`) never changes a status. Every tool ends with 3 where the text it reads is refused, the
tools that dump a pass (`pa68ir` to `pa68skel`, `pa68lex`) and the neutralizer included, with 2 where a file cannot
be read, and with 70 where the IR verifier found a fault and nothing else was found (`E-IR-1`; X157: the dumps ended
with 1 for all of it, a fault of the verifier with 3). Every code a tool says, and the status of every failure, is
in `doc/diagnostics.md` (held to the sources by `make check-codes`).

A tool that cannot write the file of its text (the device is full, the file may not grow) says `cannot write FILE`
on the standard error: `pa68c`, `pa68restyle` and `pa68neutralize` end with 2 (the neutralizer ended with 1 until
X157). The compiler that PA/68 builds (stage 1) says and ends as the compiler of the bootstrap
stage does. The wrappers end with the compiler's status and its line: `pa68nc` and `pa68cc` with 2, and `pa68nrun`
and `pa68crun` with 2 as well, not with the 3 of a program that is refused; nothing is assembled, compiled or run.
Until X99 such a tool ended with 0 and said nothing, and a wrapper with what an assembler or a C compiler made of a
part of a text. Under the system's limit on the size of a file (`ulimit -f`) the tools of the bootstrap stage do not
take the limit's signal while they write, and say `cannot write FILE` there too; a compiler that PA/68 built ends
by that signal, as every program of PA/68 does today. A tool of the bootstrap stage whose standard output takes
nothing (a dump, the neutralizer without `-o`, `pa68restyle --stdout`, `--help`, `--version`, the prompts of a
session) says `cannot write the standard output` and ends with 2 (X111; it ended with 0 before); a tool that
PA/68 built ends there as every program of PA/68 does since X121 (decision D73): its runtime holds the lines of a
descriptor that is no terminal, and the end of the run, told that the system refused them, says `pa68: error
F-transput: the standard output cannot be written: No space left on device` and ends with 1
(`doc/transput.md`, "When the output cannot be written").

`pa68restyle` writes a source whole or not at all (X103). The styled text goes first into a file beside the
source, its name with `.pa68new` behind; only where that is whole is the source written, in place, so that it
keeps its permissions and its links (a symbolic link stays one); then the file beside it is removed. Where the
text cannot be written beside it, the source is as it was and nothing is left (`cannot write FILE`, 2). Where
it was whole beside it and the source itself cannot be written, the text is kept there and named (`cannot write
FILE: its text is in FILE.pa68new`, 2). A file of that name that is there already is not written over (`cannot
write FILE: FILE.pa68new is in the way`, 2). The directory of the source must take a new file.

## Switches in the program's text

Six pragmats are read; any other pragmat is passed over and told by the warning `W-pragmat` (X162, decision D96), so
that a program written for another implementation still compiles.

| Pragmat | Effect |
|---|---|
| `PR check LIST PR` | the checks, as `--check=LIST` sets them (names with commas, layout between them allowed: `PR check bounds, no-overflow PR`), for the whole compilation and after the command line, wherever the pragmat stands in its texts; a name that `--check` does not take is `E-SYN-52`. In a session it holds from its input on. An operation takes the checks in force where its text stands, the input or the given prelude whose text holds it, wherever its code is compiled or run: a routine, an operator or a module of an earlier input keeps that input's checks where a later input applies it; a plain bound of a mode declared by an earlier input (`MODE M = [1 : n + 1] INT`) keeps them where a later input applies the mode, although its code is made there; and a routine that the optimiser puts in place keeps the checks of its own text. A module compiled for itself keeps those of its own compilation wherever its code runs, its interface says them (X222, `spec/modules.md` 10), and its pragmats are not the program's. The preludes (the standard environment, the modules given and those found for them) are one compilation, as a program's units are: they take the command line's checks with their own pragmats applied, and the inputs begin with the checks that result (both session engines; `doc/repl.md`) |
| `PR link "name" PR` | the program needs the foreign library `name` (the name the linker knows it under); the wrappers link it, the interpreters load it (`spec/foreign_interface.md` section 7) |
| `PR real exceptions ieee PR`, `PR real exceptions trap PR` | real exceptions propagate, or fail (the default), in this program (`doc/floating.md`; the spelling is provisional) |
| `PR stop: revoke PR` | `stop` elaborates the postludes of the modules that are invoked, as `fin` does (`doc/libraries.md`) |
| `PR main stack SIZE PR` | the stack the user task (the main program) needs at least (X210, D117); SIZE is digits, a point and digits allowed, then `K`, `M`, `G` or `T` in either case (without them bytes), from 64K to 1T, else `E-SYN-58`. Every unit may state one, a module as much as the program, a packet compiled apart in its interface: the stack is the largest any unit asks for, and the program that asks for less than a module is told (`W-stack`). The user task then runs on a stack of its own of that size, in the main thread, whatever the shell's limit; `PA68_MAIN_STACK` overrides it. The reference interpreter raises its depth of calls to a call per 48 bytes of it where that is larger. In a session the stacks are fixed when it starts: an input's stack pragmat is passed over with `W-stack` |
| `PR task stack SIZE PR` | the stack a task needs at least: a worker's of the pool (units of `DPAR`, bodies of `DPAR FOR`, futures) and a constituent's of `PAR`, 256 MiB otherwise; the same rules; `PA68_TASK_STACK` overrides it |

## What the environment switches

For the tools:

| Variable | Effect |
|---|---|
| `PA68_LIB` | directories, separated by colons, in which modules are looked for behind those of `-I` and `-L` |
| `PA68_STACK_KB` | the stack a tool of the bootstrap stage asks for when it starts, and the wrappers before they start the compiler: 8 GiB of address space unless set (`doc/validation.md`); the stacks of the program a tool runs are `PA68_MAIN_STACK` and `PA68_TASK_STACK`, which no tool takes for itself |
| `PA68_CALL_DEPTH=N` | the reference interpreter (`pa68run`, the session `pa68i`): how deep calls may go, 100 000 unless set to a number above 0; raised, never lowered, to a call per 48 bytes of the main stack in force, where that is larger, for the whole run: `PA68_MAIN_STACK` where it is set (as on the compiled engines), else the largest the program's units ask for (`PR main stack SIZE PR`); a session's when it starts (X210, D117's second addendum). It counts calls along the chain of calls and creations: a task (a unit of `DPAR`, a body of `DPAR FOR`, an `ASYNC` clause, a constituent of `PAR`) starts at its creator's depth. A call beyond it fails as the compiled engines fail at the end of their stack (`F-resource-exhaustion`, status 71, no position): "the stack of a parallel constituent is exhausted" where the task is a constituent of a `PAR` or was made inside one, at any depth, as the native engine at one worker says (it runs every task on the stack of what created it; with more workers the compiled engines may name the other stack), else "the stack is exhausted". Activations are not all small: a recursion whose every call holds a local row of a thousand integers takes 40 KB a call at stage 0 and 85 KB at stage 1, 8 GiB at the default, where a plain one takes a few hundred bytes |
| `PA68_TOOL_WRAP` | a program through which the wrappers start the compiler (a memory checker, a backtrace handler) |
| `PA68_LINK_CC` | the C compiler `pa68link` links with (the wrappers' link and the engines' object of a program's C symbols), in the place of the one the build was made with; the checks name one that is not there |
| `PA68_LINK_MARK` | set: `pa68link` puts `[pa68link]` behind the tool's name in every line it writes (the checks show so that every engine's line came from it) |

For a compiled program when it runs (the interactive engine's compiled mode reads them too):

| Variable | Effect |
|---|---|
| `PA68_WORKERS=N` | the workers of the parallel runtime; 1 unless set (`doc/native.md`) |
| `PA68_MAIN_STACK=SIZE` | the user task's stack, over what the program's units ask for (`PR main stack SIZE PR`), exactly: a stack of its own of that size, in the main thread; SIZE as the pragmat's, else the program ends at its start with status 2 (X210). The reference interpreter takes it, over the pragmats too, to raise its depth of calls |
| `PA68_TASK_STACK=SIZE` | the stack of a worker and of a constituent of `PAR`, over what the units ask for (`PR task stack SIZE PR`), exactly; a worker that cannot be made with it ends the program (`F-resource-exhaustion`) |
| `PA68_GC=WORD,...` | the collector, words separated by commas: `verbose` reports at the end, `stress` collects at every opportunity, `off` never collects, `poison` fills what a collection frees and what it gives back to the system and checks its account of the free memory (a mode for tests), `growth=N` sets how many live heaps may be allocated between collections (2), `sites` reports what was allocated by layout, `resident` counts the pages of the collector's arenas that are resident and reports the most (a mode for tests: `doc/native.md`, "Where the heap's memory comes from") |
| `PA68_ISA=LEVEL` | the processor's vector level the runtime uses, lowered to `sse2`, `sse4`, `avx2` or `avx512` (never raised; another value leaves it as found): for tests (`doc/libraries.md`, the platform record). Every program and tool takes it at its start too: below the build's level (in a build for x86-64-v4: `sse2`, `sse4`, `avx2`) it ends there with status 70, as an older processor would (`doc/native.md`, "The processor level of a build") |
| `PA68_VEC_VERBOSE=1` | the runtime says at its end how many calls its vector kernels took and declined (`doc/libraries.md`, "The runtime's vector kernels") |
| `PA68_OUT_LINES=1` | every finished line of output is written at once, not held until a block is full or the program waits (`doc/transput.md`) |
| `PA68_VEC=LIST` | the devices a program with vector generators attaches, over the executable's `--vec` (`none`: nothing; `doc/vec.md`) |
| `PA68_VEC_MEMORY=AMOUNT` | the budgets of the devices, over the executable's `--vec-memory` |
| `PA68_VEC_TUNE=ITEM=VALUE,...` | `attach=wait` (attach before the program runs) or `async`, `min_shared=BYTES`, `probe_limit=SECONDS`, `offload=model` (the default), `always` or `never` (whether the library's whole-row work goes to a device), `margin=X` (1.5), `launch_limit=SECONDS` (10), `return=BYTES` (1M), `plan=model` or `driver` (the scheduler of shared memory, or the driver alone), `piece=BYTES` (a working set beyond the budget is cut into pieces of at most so many bytes; an eighth of the budget), `split=model` (the default), `never` or `SHARE` (0 < SHARE < 1: one computation divided between a device and the host where the model says it pays, never, or at that share), `place_wait=MICROSECONDS` (a test aid: the layer waits so long between its choice of the device that takes a vector generator's block and the block's allocation, the window in which a loss on another thread sets the device aside) |
| `PA68_VEC_VERBOSE=1` | the layer of devices reports at the end what it attached, the facts, budgets and placement; `2` also every decision of the scheduler of shared memory, as it happens |
| `PA68_VEC_LOG=FILE` | where `PA68_VEC_VERBOSE=2` writes the scheduler's lines (the standard error otherwise) |
| `PA68_VEC_SITES=off` | the table of sites says nothing (the scheduler places by the history alone; the report counts every block as one site's); `scramble` reads it through a fixed garbling (a test aid) |
| `PA68_VEC_CACHE=off` | no device's facts' file is read or written (`$XDG_CACHE_HOME/pa68/devices`) |
| `PA68_DEVICES=PATH` | the `pa68devices` that verifies devices (the run wrappers set it to the one beside them) |

The runtime reads further variables that report or force single mechanisms for its tests
(`PA68_POOL_VERBOSE`, `PA68_MEASURE_NS`, `PA68_CHUNK_NS`, `PA68_REACH_NS`, the `PA68_MEM_...` family):
`doc/native.md`, `doc/cabi.md` and `doc/validation.md` name them where they describe the mechanism. The
Makefile's own variables are described where they are used: `O` and `PREREQ` in `README.md`, `PA68_OPT` and
`PA68_TARGET` in `doc/native.md`, the limits of the checks in `doc/validation.md`.

## Examples

The lines of this block are run by `make check-options` as they stand, from the repository's directory with the
build beside it:

```
echo 'BEGIN print (("Hello, world", newline)) END' > hello.a68
../build/stage0/pa68c --version
../build/stage0/pa68c --help
../build/stage0/pa68nc --help
../build/stage0/pa68c hello.a68 -o hello.c
../build/stage0/pa68c --opt --cpu=zen5 --tune=inline-budget=60,loop-align=32 hello.a68 -o hello.s
../build/stage0/pa68nc --opt --check=all hello.a68 -o hello && ./hello
../build/stage0/pa68nc --explain-opt hello.a68 -o hello 2> account.txt
../build/stage0/pa68cc --check=no-bounds,overflow hello.a68 -o hello_c && ./hello_c
../build/stage0/pa68run --check=no-overflow hello.a68 first second
../build/stage0/pa68nrun --opt hello.a68
../build/stage0/pa68jrun hello.a68
../build/stage0/pa68ir --opt --count hello.a68
../build/stage0/pa68c --opt --ir-listing=hello.lst hello.a68 -o hello.s
../build/stage0/pa68nc --ir-listing=hello.lst hello.a68 -o hello && grep -c '^hello.a68:1 ' hello.lst
../build/stage0/pa68cc --ir-listing=hello_c.lst hello.a68 -o hello_c && cmp hello.lst hello_c.lst
../build/stage0/pa68ir --source --opt hello.a68
PA68_WORKERS=4 PA68_GC=verbose ./hello
```
