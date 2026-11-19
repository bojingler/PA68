# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-11-19

- **X98**: the tools of the bootstrap stage take the text of a file in one block. They read every text a byte
  a system call (the bootstrap compiler's library does), 276 383 calls for the standard prelude in every
  compilation: 0.03 s of one compilation, and of compilations side by side up to a third of their time, by how
  the file of the prelude happened to be written (32 at a time: 1.04 s with the file as git writes it, 1.41 s
  with the same text written in one piece, as `make prelude` writes it; 0.97 s with either now). So the whole
  check of a tree with a new prelude took a minute longer than its base's for no reason of the tree. `SYSIO`
  reads through a module with a text for each host (`HOSTTEXT`): one `pread` and the text made of the bytes
  where all are ASCII, the library's own reading for every other text, so no tool reads another text than it
  did (131 354 files compared with the tools before). `make check-limits` compares the module with the library
  and counts the reads of every tool (`tests/tools/reads-check.py`).
- **X96** `9d6bb99`: a program starts in 0.87 ms where it took 2.50 (a C program that does nothing: 0.21), with 861 page
  faults where it took 1756. Measured part by part, the start was not where the roadmap had looked for it (the
  prelude's routine values, the relocations): 2.1 ms were the runtime core's own start. Its module of the
  elementary functions summed series in numbers of 1400 bits at every start, for three constants: they are
  written out now (`rt/core/gen_realconsts.py`, `make realconsts`), limb for limb what the series gave on both
  hosts. The core elaborated a copy of the standard prelude of its own, of which its routines use nothing: the
  compiler now writes into the text of a runtime core, and has elaborated, what the routines the core exports
  need (a unit is needed when a needed routine is declared in it or loads from its frame; the text says which
  units, the build compares that with what the Makefile expects, and a helper of the runtime that calls a
  routine the core does not hold stops the build). The platform record is read by the runtime, once a process,
  behind a hole that every engine answers with the same routine (the prelude read seventeen files through read
  buffers of 64 KiB each); it is the value it was. `make check-start` bounds the page faults and the time of a
  start, natively and through C, and holds the other checks of the slice; `tests/fp` has goldens of the slow
  path and its constants, written by the build before; `make check-math` (MPFR), stale since 2026-11-13, runs
  again. Left: the collector's fresh memory, cleared by hand (most of what a start still costs).
- **X89** `0a13962`: the serial part of the scan and the sorts of the `PARALLEL` library works in rows of its own. Both
  were recursions that made rows: a scan one at every node of its tree and one for every element, a sort one
  at every merge and a descriptor for every element, 116 to 236 bytes of the heap an element, with a call for
  every node. A tree of at most 1024 elements is a block now: a scan makes its prefixes in one row (the nodes
  of two to four elements written out, a right half combined where it stands, by the reversed counter of X85),
  a sort merges between two rows and holds the two elements a merge compares. `prefix_sums` of a million reals
  takes 34.4 ns an element at one worker (165) and 18.1 at 16 (73.5), of a thousand 16.2 (174); a scan with a
  routine that the optimiser puts in place (X90) 35.7 (165) and 12.9 (60.2); `sort_real` 169 (291) and 31.0
  (56.2), of a thousand 48.8 (185); a row of one element 19.5 ns a call (86.2) and 14.7 (37.7), a scan of two
  to four elements a routine of its own. No bit of a result changes: the tree of a scan, the order of its
  calls and so the failure a routine raises, the tasks it is raised in, the comparisons of a sort (so also a
  row with values that are no numbers) are what they were, worked out apart by a model and compared with the
  library before on every engine. A row variable given to a scan or a sort is read where it stands.
  `make check-lib` counts the calls, the storage and the tasks and has two programs that fail on purpose, the
  one way a program sees the order of a scan's calls (`tests/tools/scancost-check.py`). The number from which
  tasks are made was measured on both of its sides and stays. The price: a routine that scans a row of a
  hundred elements or more with itself goes half as deep where the data stack is the limit (the block's
  prefixes stand there), and a sort of one or two elements given as a value takes 7 and 5 ns more through C
  (`doc/libraries.md`).

## 2026-11-18

- **X86** `e67afbf`: no row is made whose storage is smaller than its bounds say, and a row without elements is one
  everywhere, however far apart its bounds lie. The makers of a row multiplied the number of its elements by their
  size without asking whether the product fits: `[1 : m] INT` with m = 2^61 took 16 bytes and every subscript
  passed the bounds check; two dimensions of 2^32 elements had none; a `DPAR FOR` over 2^61 iterations ran and
  wrote where no row was; a heap row of 2^63 bytes ended the collector in a panic. And lengths and bounds were
  added and subtracted without asking: the trim of a row of four elements from `max int` to `min int` was a row
  `[1 : 2]` lying before it; `ELEMS` of `[max int : - max int]` was 3 natively, a loop to it ran three times, a C
  function was lent three elements; the text operators and the library failed on such a text or looked beside it
  (the review of the first half found the first of these; all of it was so before). Now the elements of a row
  take less than 2^47 bytes (`resource exhaustion` otherwise: generators, the row a `DPAR FOR` yields, whose
  count is exact, a text `n` times, a number laid out in a width, the least integer included); the bounds of a
  row are any integers, as the Report has them, a dimension with elements has an integral number of them, and
  the upper bound of a trim is worked out exactly (`implementation` where it is no integer; where the
  difference alone is none the trim is made: the last turn of the MC Test Set's stow08); and no engine and no
  text of the runtime core, the prelude or the library forms a number of elements as `u - l + 1` without comparing
  first (`ELEMS`; `tests/tools/lengths-check.py` refuses a new `UPB x - LWB x` there, and a whole row trimmed
  without a comparison). Each refusal is where the row would be made, before any storage is taken, by the same
  rules on every engine; the reference interpreter had wraps of its own and compares subscripts and trims in the
  language's integers. `tests/tools/trims-gen.py` generates trims with a model in exact integers. Whoever walks
  the elements of a row counts them: the C backend's text behind a call that lent a row of truth values by its
  name ran an index up to the upper bound and never ended for a row that ends at `max int`, and the native
  runtime's selection of a field of every element of such a row value took the fields of other elements (both
  found by the second look at the slice, both old). `bytes pack` and `associate` take a text without characters
  whatever its bounds.
- **X90** `759746f`: what a routine was given stays known where the routine is put in place, and a routine is copied for a
  routine parameter that it calls itself or gives on to a routine that is copied in turn. A short routine around a
  map (`PURE PROC doubled = ([] REAL r) [] REAL: map_real (r, f)`) calls the copy of the map where it brought the
  call of `map_real` as it stands (2.9 ns an element over eight million reals at one worker, 5.2 before), a short
  routine that calls the routine it is given has it in place (2.6 ns a call, 7.8), and a reduction of the library
  with a simple routine known at the call is a chain of copies: 2.7 ns an element at one worker (5.3), 0.30 at 16
  (0.45), 10 ns for two elements (14), 116 for seventeen (171), one element as it was. Such a copy is made for a
  routine without a range or a name of its own, and outside a loop only a light routine stands in place in it (no
  slot, values of plain modes): what stands in place is cleared at every call, reached or not, and the tree of a
  short row must not pay for that. A routine that weighs no more than the bound of the copies may have four copies
  whatever they add (the loop of the reductions weighs 481 instructions); in a copy the parameters of a simple
  routine put in place are the values of the arguments; in the native text the call of a copy no longer makes
  its routine take an environ of its own. A module's continuation and a C routine given to a short routine stand
  in place by the same rule; `check-opt` runs every module test with the optimiser. `pa68ir` shows the copies
  that the routines it shows reach.
- **X94** `dbbc05d`: the wrappers read their own switches as the tools do since X93 (found trying X93 by hand). `pa68nc`
  and `pa68cc` given `-o` or `-L` as the last argument ended with status 1 and not a word: it is "the switch
  -o needs a value" and status 2. `pa68nrun` and `pa68crun` passed an `-o` over, or compiled their own
  temporary file where it stood alone: they refuse it (the program is run and removed). A lone `--` ends the
  wrappers' own switches too, and a wrapper given nothing prints its own usage line, not the compiler's.
- **X93** `e3d6c74`: every tool refuses a switch it does not know and answers `--help` (asked for by the owner). An
  argument written as a switch that a tool does not take was taken for a file, so a misspelt switch was not
  reported (`pa68c --optimise` compiled without the optimiser and said nothing): it is one line on the standard
  error and status 2 now, as is a value switch without its value; a lone `--` ends the switches. `--help` prints
  the usage line and a line for every switch, made from the same table the tool reads its arguments by; the
  wrappers answer with their own usage and the compiler's switches. Beside it: `pa68c` refuses a second program
  (it took the last one silently), a dumping tool given no file prints its usage line, `pa68nrun` and `pa68crun`
  hand a usage error on as status 2. `make check-options` asks every tool and wrapper.
- **X92** `1f1eb7a`: an overview of the switches of the compiler and its tools, `doc/options.md` (asked for by the owner):
  which tool takes which switch, what is compiled and how the text is read, the checks of `--check` with their
  defaults on each engine, the optimiser, the processors and the tuning items, the engines and the wrappers,
  the statuses, the pragmats, the environment. Every statement was tried on a build first.
  `make check-options` compares its tables with the drivers' own, both ways, and runs its command lines as
  they stand. Writing it down found that a misspelt switch is taken for a file and not reported, and that
  five names of `--check` switch nothing (in the roadmap).
- **X91** `6c3b735`: a tool of the bootstrap stage gives itself the stack it needs. `pa68i --native`, the second line of the
  README's first program, ended with `F-resource-exhaustion: the stack is exhausted` before its first input when
  it was started from a shell (reported by the owner): the compiled session needs 64 MiB of stack for the
  standard prelude and `pa68c --native` alone 16, a shell gives 8, and every check runs under the 8 GiB of the
  recipes. Every program of the stage now sets its soft limit to `PA68_STACK_KB` (8 GiB unless set) or to the
  hard limit where that is lower, and executes itself once more where the limit grew (`src/sysio/ownstack.c`).
  `make check-limits` runs the tools as a user starts them and the README's lines as they stand
  (`tests/tools/byhand-check.py`); the README names the build where `make` puts it (`../build`) and writes the
  program its first line compiles.
- **V10** `a8c2d3c`: the generator of module programs takes a model that recurses deeper than the interpreter goes for a
  candidate beyond its budget, as the second generator has since V8. The repository's validation of X84 lost
  its lane of generated modules to the tool itself (Python's `RecursionError` on a candidate for program 32 of
  seed 2561; no engine had run); the lane was run again with the corrected tool on the validated engines.
  `mod-gen.py --model-only` makes a seed's programs and runs their model without an engine, and
  `make check-modgen` does so for that seed.
- **X84** `238c1ac`: a routine that is named outside a deterministic body and called inside it is known there to the
  optimiser (the body holds it as a value, so its call was the call of a routine value and nothing copied it
  in place), and a routine that hands a routine parameter on to a body, like the library's `map_real`, is
  copied for the routine a call gives it. A `DPAR FOR` that calls a routine of two operations takes 2.4 ns an
  element at one worker (4.6 ns) and 2.1 ms a round over eight million reals at 16 (3.3 ms),
  `map_real (a, f)` of the library 2.5 ns (4.7 ns) and 2.0 ms (3.3 ms): what the operations written in
  place take. The copies of one routine add no more than the growth bound of the copies in place (a thousand
  instructions, 29 copies of `map_real`; the order of the text decides, and a call beyond is the call it was),
  and a call that was copied in place before stays so. Left alone: a routine variable, a routine with a frozen
  environment, the body of a future, the library's reductions. `pa68ir --opt` shows the copies, `pa68c
  --explain-opt` names them and the calls that got none.
- **X85** `4c9b07f`: the tree of a reduction of the `PARALLEL` library is elaborated by a loop from seventeen elements on,
  not by a recursion: the nodes of at most sixteen elements from left to right, each as its two halves written
  out, the values put together over a small stack as a counter in binary carries; a shorter tree stays the
  recursion, in a routine of its own; and the halves of a sum are tasks from sixteen thousand elements on, not
  from a thousand (a reduction with a routine keeps the thousand: what the routine costs is not known). Not a
  bit of a result changes (the tree is the definition; a routine is called for the same pairs in the same
  order). `sum_real` over eight million reals takes 2.0 ns an element at one worker where the loop that sums
  takes 2.6 (7.6 before), and 1.5 ms a round at 16 workers (6.7); over rows of two thousand to a million
  elements at 1, 4 and 16 workers a sum takes 0.26 to 0.73 of the time before, a reduction with a cheap
  routine 0.45 to 0.80, with a costly one 1.00 to 1.03; a row of one to sixteen elements
  0.81 to 0.93. The cost is checked as counts and from the native text: the calls a row makes, the
  tasks queued (bounded from both sides for a sum and for a reduction with a routine), the frame of the routine
  that a short row enters, the depth a small stack holds (`tests/tools/treecost-check.py`).
- **X88** `917eff4`: the runtime's objects are made again when the C compiler or their flags change. A build directory that
  existed had kept the objects of before X87, since make compares a target with its sources only; the
  repository's own validation of X87 found it (the new check read the kept library).
- **X87** `cff3ca0`: the runtime's objects clear the upper halves of the vector registers. The system's C compiler wrote
  wide registers into them (its default is AVX) and left the upper halves in use, and the native text, which is
  legacy SSE, then waited at every real operation for its register's old value: behind the end of the first task a
  floating-point loop took up to four and a half times its time. The Makefile compiles the runtime with
  `-mvzeroupper` where the compiler has the option, and `tests/tools/upper-check.py` reads the objects. A `DPAR FOR`
  over eight million reals takes 2.6 ns an element at one worker (4.1) and 2.2 ms a round at 16
  workers (3.0).

## 2026-11-17

- **X83** `7f5ee76`: a row given to a known pure routine that reads it in place is lent
- **X82** `d9f63dc`: a row that a parallel loop only subscripts is lent to it
- **X81** `44f21b0`: local rows of plain elements lie where no collection reads
- **X80** `59e2121`: the collector passes over a block whose elements hold no pointer
- **V9** `7c804da`: the checks run side by side: transcripts, generators, two halves
- **X79** `0abb00b`: names in the emitted texts are quoted rightly, and written once
- **X78** `e6ae2a8`: the text of a program has bodies only for the routines it needs
- **X77** `759ad44`: formatless input reads in runs, and a stream holds one line
- **X76** `e2979db`: the finished lines of an output that is no terminal wait for a block
- **F6b-3** `7f7e809`: a compiled program's read of the standard input is a wait like a call that may wait
- **F6b-2** `fd24605`: a constituent inside a call that may wait does not hold the other constituents
- **V8** `8e22d55`: a recursion too deep for the model is a program beyond the budget
- **X75** `5e98bea`: the reference interpreter brings back to C only the objects the program has changed
- **X74** `c1c6a63`: a module of the standard environment is given to the tool, never found by its name
- **F6b-1** `2e0a90c`: the hole mark BLOCKING: a collection does not wait for the call
- **F6a** `06b0d36`: the hole mark PURE
- **X73** `a1de450`: a field of a field of an element of a row value is read where it lies
- **V7** `621f172`: the review's generator of publicized modules joins mod-gen.py
- **X72** `1b754ab`: for the bold words a loop is a range from its first symbol
- **X71** `c5d2005`: a module definition without an indication ends no tool

## 2026-11-16

- **M2d-2** `c205857`: a module publicizes modules
- **V6** `af6daf3`: generated programs with modules are a check, against a model
- **X70** `f067a9c`: a nonlocal jump gives back the data stack of the routines it leaves
- **X69** `09697dc`: a formal hole the parser found no name for ends no tool
- **M2d-1** `510085d`: a module is declared in any range
- **X68** `2b49481`: only what a routine has in hand across a jump is volatile
- **M2c-2** `4ab91ef`: an access clause invokes wherever it stands
- **X67** `d99f91f`: the C backend keeps what a routine has in hand across a jump into it
- **MC35** `3cfce13`: the ghost element of a flexible row
- **MC34** `3658ae3`: the environ of parameters, operands and bounds; a yield is judged as it is yielded

## 2026-11-15

- **MC33** `41befa5`: a name of a flexible row is rowed, and the name built is transient
- **MC32** `9c84492`: a transient name is not kept
- **X66** `99cc751`: a routine gives its file another format while one is being read
- **X65** `91e561d`: the text of a format is checked when the program is compiled
- **X64** `c58a993`: four formats that were read wrongly, or for ever
- **X63** `92d0661`: a value under a picture makes no storage of its own
- **X62** `9f56335`: characters are written in runs
- **X61** `c50f1fb`: the record of a file stays where it is
- **X60** `2b14fd7`: fixed and float write their text once
- **X59** `0be7775`: the conversions between reals and their texts work in place

## 2026-11-14

- **MC31** `75f51b3`: a real written under an exponent frame has the digits of its value
- **MC30** `2039fa8`: a real that is read is the correctly rounded value of its format
- **MC29** `998ac5b`: a file on the stand back channel is linked with a book
- **MC28** `25e1fc4`: the current line of an output stream: backspace and set char number
- **M2c-1** `bd61c21`: modules are invoked and revoked by access clauses
- **X56** `bd61c21`: the JIT engine runs a program given as a file as one attempt with its preludes
- **X57** `3f9f6dd`: a task that stops the program
- **X58** `0209f2b`: a jump without a label ended the front end
- **The MC Test Set** `0a1ddd3`: the documents refer to it through algol68.org
- **M2a2** `2eded54`: Companion M, Draft 3
- **X54** `dff5dd2`: a routine over what a body holds has the body's scope, in a module too
- **X55** `961d5ae`: the lines of a session's earlier inputs

## 2026-11-13

- **The MC Test Set as a check, and what its programs found** (MC0 `20a89fe`, MC1 `ffc1e87`, MC2 `546fd2d`, MC3 `f152844`
  `67e0654`, MC4 `bdd78d9`, MC5 `f64de6b`, MC6 `49724fa`, MC7 `9099e40` `934aeb7`, MC8 `a07ca18`, MC9 `5857616`, MC10
  `6565700` `5505acb`, MC11 `26cde40`, MC12 `6b1e6bd`, MC13 `2751498`, MC14 `1162035`, MC15 `6274c10`, MC16 `0afdf27`, MC17
  `8fc42bd`, MC18 `0d97b7e`, MC19 `90575c0`, MC20 `8b2d710`, MC21 `bc67b56`, MC22 `4cc4167`, MC23 `8ba9f09`, MC24
  `6d88968`, MC25 `460c25a`, MC26 `4342ba3`, MC27 `f66c946`): a table of what each of its 190 programs must come to, on
  every engine. Corrected on the way: the environ of a loop, and a jump where a value is required; parallel clauses in
  the reference interpreter; rows whose bounds lie far apart, flat rows, the bounds of row displays; unions (a set of
  constituents, `VOID`, well-formedness, united rows in transput); casts, the units of formats and bold words in format
  texts; `fixed`, the random numbers, files and `associate` as the Report has them; soft deproceduring; operators hidden
  by related ones, and the operand of `LWB` and `UPB` as a balance; an integral denotation with leading zeros through C;
  and the declarations, denotations and brief clauses that the Report does not produce are refused. The owner's
  decisions on what the set had left open.
- **Modules** (M2a `09a4055`, M2b `dd5213a`): Companion M, Draft 2: the module facility is Lindsey and Boom's; modules are
  seen through access clauses.
- **The checks** (V5 `220d41b`): every harness runs a tool once more when the tool itself has died, and says so.

## 2026-11-12

- **The foreign interface** (F1 `2ddecd2`, F2 `38a4cee`, F3 `baeeff3`, X52 `c6d9373`, V4 `a044996`, F4 `b5c3868`, X53 `be9b5c0`, F5 `80c7bf9`): a C function is called through a formal hole on every engine; libraries are named
  in a link pragmat and every scalar goes through a C hole; names and rows are lent for the call; structures by
  value, names of structures, `FOREIGN`; C objects as values and names. What the review found, generated calls of
  C functions as a check, and two defects of small structures as results in the native backend.
- **The library** (SL2 `8e58a98`, SL3 `4229fdb`, SL4 `48620da`): the texts made of texts (split, lines, words, join, replace, translate); the classes and
  the case of the characters for all of Unicode (CHARS); UTF-8 (ENCODINGS) and texts as C has them (CTEXTS).
- **Formats** (X48 `9fdbf49`, X49 `94e2477`, X50 `93da78b`): a format is assigned to a FORMAT variable, a dynamic replicator takes an enclosed clause, the
  routines of a format have the scope and the frame of its environ.
- **Pure routine texts and bounds** (X35 `7a0c15f`, X40 `fc1e4fe`, X42 `86eb41e`, X44 `6b0cc85`): the frozen environment of a pure routine text; one that is never a value
  stays a closure; a bound of a mode declaration that declares is a routine of its own; a mode declaration without
  an indication no longer ends the mode pass in a fault.
- **Limits** (V2 `ca09f27`, V3 `e79360c`, X43 `b1cf3e1`): a tool that recurses without an end fails by itself; a program that takes memory without an end
  is ended by the check that runs it; a stack or a heap that runs out is the failure resource exhaustion.
- **Corrections** (X41 `3fa18c9`, X45 `ed66d79`, X46 `8b3ca22`, X47 `fa46287`, X51 `f168191`): a DPAR FOR has a TO part and no WHILE part; a lone number given to a transput routine is
  printed as the number; the enclosed clause of an access clause stands in the position of the access clause; a
  real and an integral operand of I make a complex number; the session shows an input that begins with an earlier
  input's operator.

## 2026-11-09 to 2026-11-11

- **The editor package** (`57926a3`, `f95484f`): `language-algol-68`, a grammar for Atom, Pulsar and GitHub, written
  here and moved to a repository of its own.
- **Modules by name, the platform record** (X22 `f828281`, X23 `8d4b214`, X24 `78a26e4`): modules are found by their
  names on a search path (`spec/modules.md` §6); no routine of the emitter is called before its declaration, and the
  fixpoints compare the native text; the standard prelude holds the platform record.
- **The checks** (X38 `634b50b`, V1 `e405867`, X39 `0e5a39e`): a validation takes 9 minutes for 98: the IR dump no
  longer copies the symbol row for every instruction, the checks write nothing into the tree and run side by side;
  three old defects of sessions and held values.
- **Scopes and environs by the Report** (X29 `a32e53e`, X30 `782ce51`, X31 `d4ec26a`, X32 `fe20a5f`, X33 `bf32759`,
  X34 `d5a02b3`, X36 `e69af02`, X37 `470264c`): the environ of an enquiry encloses its choice clause; a routine has
  the scope and the frame of its necessary environ; the coercions of an enclosed clause are those of its yields; a
  routine variable in a void position is called; a future has the scope of what it holds; a declaration after a
  label is refused; NIL in a balance is the nil name of the clause's mode.
- **Soundness of the deterministic extensions** (X26 `53d072f`, X27 `59c6aae`, X28 `9b0d311`): the purity and capture
  rules hold for every unit but the standard environment, and for the bounds of modes elaborated inside a body; a
  routine that calls polls where it is entered.
- **The library begins** (SL1 `3dd4c36`): `KERNELS` and `TEXTS`, the searches of the C library's string functions on
  code points, over kernels that decide between one call in place and tasks.
- **What the parallel runtime costs** (X12 `9d10ca7`, X13 `0228192`, X14 `333f70a`, X15 `8193859`, X16 `09d6fac`
  `3bde4ab` `8237d5f`, X17 `0268dd4`, X18 `a49433b`, X19 `bf892ff`, X20 `57c1db0`, X21 `af6bf23`): a queue per worker,
  children run in index order, cancellation that reaches below a cancelled child (three defects of the pool closed
  over five reviews); the chunks of a `DPAR FOR` cut by measured cost and run as chunk routines; the long copy on
  several workers; large blocks mapped from the system; a row assigned from a name copied once; the leaves of the
  reduction written out; the real check in place; bare frames where no collection can come.
- **Conformance** (C2 `fae1c98`, CW `87946cc`, `BYTES` `44548eb`): a variable captured by a deterministic body is a
  value inside it; the warning `W-conformity`; `L BYTES` as the Report's structure in five lengths.
- **The style review** (X11 `b4c0007`, ST0 `6c97fe6`, ST1 `10c76fc`, ST2 `1ccc723`, ST3a `8013e1d`, ST3b `a5473a0`,
  ST4a `d9d59bd`, ST4b `2dbf18a`, ST4c `7e7608f`, ST5a `a3b36cf`, ST5d `0ae86c9`, ST5c `e1fa718`): eight bugs and
  eight recurring patterns of the sources against the house style: dispatch through rows, text emitted as pieces,
  the `DRIVER` module, the coercer's a priori mode as a union; every refactoring byte-identical in an A/B of two builds.

## Milestones, 2026-11-04 to 2026-11-09

| Milestone | Content | Reached |
|---|---|---|
| A | reference interpreter E1: both corpora, the parallel clauses with explored outcome sets | 2026-11 |
| First Outcome | the self-hosting fixpoint, corpora on E1 and E2, the Foundation documents in `spec/` | 2026-11 |
| B | the Report's transput: formats, files, channels, events, straightening, binary transput (`doc/transput.md`) | 2026-11-06 |
| C | the native x86-64 backend E3 with DWARF line tables and the precise collector (`doc/native.md`) | 2026-11-07 |
| D | the full diagnostics, floating-point conformance, the purity classification (`doc/purity.md`), the first libraries (`doc/libraries.md`) | 2026-11-07 |
| R | the parallel runtime: worker pool, tasks and futures with the specification's failure outcomes, the Report's parallel clauses as fibers (`doc/cabi.md`) | 2026-11-08 |
| X | the IR optimiser, register homes, the processor facts and `pa68tune`, the interactive engine E4 with the JIT (`doc/repl.md`) | 2026-11-08 to 09 |
| L | decoupling: the native ladder as the default, the Boehm collector closed, the elementary functions of every format as PA/68 text, correctly rounded (`doc/floating.md`) | 2026-11-09 |
| V | the validation matrix: engines × workers × seeds × optimiser, the fuzzing harness over the four oracles, `make nightly` with a report | 2026-11-09 |

The entries as they stood before the change log was split from the roadmap, with their measurements, are in
`ROADMAP.md` at commit `708bb61`.
