# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-12-01

- **X172d**: the offer of whole-row work to the layer's devices (change V4 of 0.4.0; `doc/vec.md`, "The offer of whole-row
  work"). `ROWS`'s operations and `PARALLEL`'s sums offer a device the whole computation first (the holes `vec ready`
  and `vec offer ...`); the layer gives it to a device where an operand lies in `VEC` storage, the device's verified
  formats make it exact, the working set fits its budget and `offload` (`model` by default, from the record's rates,
  `always`, `never`) says so, and every failure goes back to the host: an element the device would not give, memory
  refused, a launch that fails or does not end, a lost device (D89: `F-resource-exhaustion` where values in use were
  lost). The waiting thread leaves the active workers. A row variable is lent to an operator as to a routine (X83), so
  that a `VEC` row reaches `ROWS` as it lies; storage that lies on a device comes home before a C function is called.
  The simulated device computes as its record says, and its verification finds the formats.
- **X171c** `759769c`: `REAL` variables in vector registers in the native text (`%xmm16` to `%xmm31` at x86-64-v4, `%xmm8` to
  `%xmm14` below), stored before every call and taken again behind it, where they are read and written at least twice
  as often as the routine calls, also in every loop with a call that uses them; the real division in place (it was a
  call of the runtime for its zero test); the scalar SSE instructions in VEX forms where homes need them (from
  x86-64-v4 on, and at x86-64-v3 in a routine with homes). Loops over `REAL` with `--opt` take 1.16 to 1.40 times less
  (newton, whose steps divide, most). `tests/tools/homes-check.py` reads the rule from the native text.
- **X170d** `a4cb7cf`: the C that the build compiles (the runtime, the stage-0 tools' C objects, the programs of the C path) is
  optimised at `-O2` where it was `-O1`, the semantic flags as they were; the native backend makes the first element of
  a new row whose elements hold no rows and copies it over the rest, where it made every element by a call of its own (a
  row of 4096 characters took 51 times a row of integers, now 1.35). Natively a row of 4096 characters is made 33 times
  faster, 200 000 printed lines take 6 % less and through C 22 % less, the stage-1 compiler on itself 7 % less.
- **X172c** `7682f9f`: the layer of devices and the simulated device (change V4 of 0.4.0; `doc/vec.md`). A program with vector
  generators attaches the devices `PA68_VEC` or the executable's `--vec` names (in a thread of its own; `attach=wait`
  before the program), verifies them in a child running `pa68devices` (a new tool; a device that fails or does not end
  is set aside, the facts kept in a file per device), gives each its budget (`--vec-memory`, `PA68_VEC_MEMORY`) and
  places plain `VEC` blocks in a verified device's shared memory, a domain of the collector, or on the host;
  `PA68_VEC_VERBOSE=1` reports it all. The simulated device (records in `tests/vec/records`) has memory of its own,
  shared memory mapped twice whose granules the runtime's fault handler brings home, injected faults and lies. `pa68i`
  takes the switches for the session, `pa68run` takes and ignores them.
- **X172b** `fc35b57`: the allocation of vector generators and the table of sites (change V4 of 0.4.0; `doc/native.md`, "Vector
  generators and the table of sites"). Every unit with vector generators has a table of their sites (format 1: position,
  element bytes, dimensions, constant bounds, loop depth), natively and through C; a vector generator allocates with its
  site (`pa_x_vec_d`, `pa_n_init_storage`'s `where`, `pa_x_vec_c`), and with nothing attached its storage is the heap's.
  A program that writes no `VEC` has the texts it had and links nothing of the layer (`tests/tools/veclink-check.py`).
- **X172a** `1f007f4`: the collector's domains (change V4 of 0.4.0, its first item; `doc/native.md`, "The collector's domains"). A
  block's memory comes from the heap, from the heap's arenas as `VEC` storage on the host (domain 1), or from a
  library's shared memory (domains 2 and up), each with its own lists, account, allowance and report; a library domain
  holds plain blocks without headers, which the collector reads and writes only through the library's `fill`, and gives
  whole idle arenas back; a collection is due at any domain's allowance, at a library domain's reserve and at a request.
  Nothing uses the domains yet (X172b routes `VEC` storage to them); `tests/native/domain_test.c` drives them against
  libraries of its own. Its early review's ten findings are repaired (a listed block is put to no other use until the
  layer or the next collection takes its entry), and two costs of the cost hunt went with it: the polled flag and the
  lock on lines of their own, and no division at an allocation; the heap is 1 to 26 % faster than before.
- **X173a** `8d1e05b`: the parser's `role_of` and `prio_of` find the indicants of a bold word in a range by a chain per symbol and
  range, in the order of the table, where they scanned every indicant of the compilation for every range around it.
- **X173b** `8406f5f`: the coercer's carriers of a balance are chained per balance (`settle_carriers`, the sinking pass).
- **X173c** `2ca600f`: the mode pass looks up `re` and `im` once, keeps `standard_indicant`'s answer per symbol, chains the keys
  of a round of `refine` by a hash of their parts and marks `cycle_avoiding` by generation.
- **X173d** `f7893ed`: `find_or_add` and `intern_row` walk chains by the head and the fields' selectors (and, behind the mode
  pass, the children's canonical modes) where they scanned every mode.
- **X173e** `a6b86f4`: the identification's stack keeps a chain per symbol: `identify_formula`, `lookup` and the checks of
  `declare_new` walk it.
- **X173f** `017e5ee`: `find_declared` walks a chain of the mode declarations of its symbol and range.
- **X173g** `d4c92f0`: the skeleton compares an indicant with the earlier ones of its symbol and range only (`E-SYN-39`), where
  it compared every two indicants of the compilation. Together with X173a to f: every pass's dump is what it was, the
  compiler on itself at stage 1 34 to 36 % faster, a compilation of one line at stage 0 29 to 31 %;
  `tests/tools/lookupcost-check.py` (in `make check-limits`) bounds how the front end's time grows with a program.
- **X171a** `4570b1e`: maps packed by the native emitter (change V3 of 0.4.0). `OPT.map_classes` marks the `FOR` loops whose turns
  are independent; the new module `AMDMAPS` writes a fast path in front of each, in SSE2, AVX2 or AVX-512 by the
  level (`--cpu`: `x86-64`, `x86-64-v3`, `x86-64-v4`, `generic-v4`, `zen5`; `generic` is the build's level), with the
  scalar loop's values, failures and elements written. `y[i] := a * x[i] + b` takes 0.16 ns a turn at 1024 elements
  in AVX2 where it took 3.9, and 3.4 where it took 4.7 at one. A compilation above the build's level checks the
  processor at its start (status 70). An element stored and read again in a turn takes the stored value; a variable
  read once is tested against the stored elements at the entry (a name rowed, in any compilation); a poll lets a chunk
  run between two collections; no turns leave first; rows whose stride the mode decides are no maps. `make check-maps`.

## 2026-11-30

- **X170c** `dc7924d`: the runtime's vector kernels (`rt/c/pa68simd.c`): the leaves of `sum_real` and `sum_int` by the
  library's tree, the element-wise operations and conversions of `ROWS`, the pieces of `find_char`, `find_last_char` and
  `count_char`, each in SSE2, AVX2 and AVX-512 forms by the processor's level, through thirteen holes the prelude names
  `pa68_vec_...`; a kernel yields the library's bits or declines where the library's loop would fail, and the reference
  interpreter declines every call. At one worker a sum of a million reals takes a ninth of the time, `x + y` of two rows
  of a million reals a fifth, `count_char` of a million characters a sixtieth, one element of `ROWS` 30 ns for 220.
- **X170b** `1722638`: the processor level of a build (D105 and its addenda): `PA68_MARCH` (`x86-64-v4` by default and for
  every release package, `x86-64-v3` and `x86-64` for a bootstrap on an older processor) sets the level of every C
  object, of the programs of the C path, of `GA68FLAGS` and of Rust's `target-cpu`, and stands in `share/pa68/level`;
  every program the build makes or compiles links a start check compiled for the baseline, which ends a run on an
  older processor with status 70 and an `F-implementation` line; `make check-level` (X170a's `check-simd`) reads
  every object and program of the build and of an installation for instructions beyond its level, `make
  check-baseline` makes and reads the builds for the lower levels beside it, and the nightly matrix checks them whole.
- **X170a** `9834b8b`: the processor's vector level in the platform record (`pa_x_isa_level` in `rt/c/pa68platform.c`: the
  x86-64 baseline, v2, v3 or v4, a level only where `cpuid` announces it and XCR0 says the system saves its
  registers; `PA68_ISA` lowers it for tests), the interface between the runtime's vector kernels and the programs
  compiled for a level (`make check-level`).

## 2026-11-29

- **0.3.0** `559bf27`: 0.3.0: release 0.3.0
- **M3c** `5b30060`: a packet compiled for linking, its interface, and its accessors
- **M3b** `52e121f`: frames of the program and of modules by name
- **M3a** `81d8fdc`: the constituents of a union in an order of their structure
- **X168** `1e0f3a3`: sizes beyond the platform's refused, --fold-sizes folds them
- **X169** `bb5da45`: D80 behind a jump, through the texts applied behind its label
- **X165** `da4791b`: the library module that publicizes an undeclared name
- **X167** `8479d0a`: D80 at the calls of modules as Lindsey and Boom take them
- **X166** `07123f0`: the operators of the Report's standard prelude that PA/68 lacked
- **X164** `62c5ff4`: a session takes inputs of comments alone
- **X159** `46eaa18`: the chunks of a loop are split again
- **X158** `439aed4`: futures that nothing can reach are dropped or stopped
- **X160** `cd31c63`: runs given up, and the stress mode's collections

## 2026-11-28

- **X157** `b4b0eaf`: what the catalogue of the codes found; D95
- **X162** `6c90402`: an unknown pragmat is told (W-pragmat, D96)
- **X161** `4abe7dc`: the primary of a call before its parameters (D94)
- **X156** `41805f3`: VEC as HEAP (D87 to D90)
- **X163** `075b06b`: POINT stropping for every tool (--point, D97)
- **X155** `892d6d9`: the Report profile, --report for every tool
- **Public** `5c84061`: CONTRIBUTING.md, and the repository public
- **0.2.0** `8d2b8c8`: 0.2.0: release 0.2.0
- **X153** `3a92bce`: foreign lowering, D83 made true, D80 for modules and modes

## 2026-11-27

- **M2e** `b1a1daa`: modules on the stack and bodies in the lowering
- **X151** `969010a`: the files of the system layer: the reader, named pipes, fopen
- **X154** `4cfc5f1`: a future that SKIP or a generator gives is a completed one
- **V12** `ccdb82e`: the generators of the checks
- **X152** `9858e3f`: a conformance statement, true of main
- **X149** `0057949`: an input of a session that is an expression shows its warnings
- **X148** `24a589a`: integers read at the ends of every size
- **X147** `67e2891`: the work behind Alpha is 0.2.0-dev
- **X146** `decffd0`: a write beyond the size limit of a file is a refusal
- **X145** `a9371ef`: flush, a routine that writes out what a file holds (D77)
- **Alpha** `1183acb`: release 0.1.0
- **X140** `b18e7c3`: an application before its declaration fails at the application

## 2026-11-23

- **X144** `fb722d9`: a union written with one constituent is E-MODE-103
- **X143** `938deec`: the run wrappers hand the words behind the file to the program
- **X142** `d226fb3`: the checks set by a pragmat (O-4.1)
- **X141** `46f4ebe`: the names of --check that switch nothing go (D78)
- **V11** `16885c7`: the check's first half shortened
- **X139** `e0bafcc`: what a C function writes into a value is lost on every engine
- **X138** `d51d62c`: a jump into a module's prelude when it is done is F-scope
- **X137** `a99c0f3`: a clean nightly: the GNU profile without makers of routines
- **X136** `a4e310b`: bold words of other kinds hide a module; STANDARD is no module

## 2026-11-22

- **X135** `6f4c14a`: make install, and wrappers that find their files where they are
- **X134** `3653598`: the standard environment has a switch of its own (D79)
- **X132** `48ec11c`: a format kept by a file whose environ has ended fails at the call
- **X131** `4754110`: values read under pictures put together in a row
- **X127** `a783690`: a picture without a routine staticized once for its format
- **X130** `195c3d3`: a picture is taken before it is staticized (RR 10.3.5.b)
- **X133** `8b0460b`: a published skill for writing ALGOL 68 with PA/68, and its check
- **X128** `b4cf2e8`: rows inside rows deflexed all the way (RR 4.7.1)
- **X129** `8fc7137`: one place in a frame for values never needed at once
- **X126** `8ba0eae`: the formatted transput hands the record of its file on
- **X125** `d129e94`: get looks the record of its file up once and hands it on
- **X124** `18f9297`: a FILE value copies its terminator and its event routines
- **X123** `eb6f076`: an event routine whose environ has ended fails at its call

## 2026-11-21

- **X122** `1622dcb`: the record of a file is looked up once and handed on
- **X121** `fdcc4f2`: a program whose output cannot be written receives the error
- **X120** `d2b2fa0`: the digits of an integer by INT divisions within 2^31 - 1
- **X119** `95b9d09`: a variable in a foreign bound is told for the right body
- **X118** `b846f3f`: the generator of publicized modules writes misplaced PUB
- **X117** `fcc73eb`: a control character in the name of a file is escaped in C text
- **X116** `51901fb`: PUB where nothing is publicized is E-MOD-7
- **X115** `b9fe443`: the compiled session reads its lines through the runtime it hosts
- **X114** `a84c439`: a file that tells no size is read to its end, a directory refused
- **X112** `9f7b5dd`: the scope of a united value without a call where it holds names
- **X111** `3645a74`: a tool that cannot write its standard output says so
- **X109** `5765e8d`: SKIP of a structure with a character field is a blank there
- **X108** `68efd56`: three dump tools that died on programs of the tests
- **X107** `abaa860`: the C path computes the short reals in binary64
- **X106** `7e2638b`: what step and hole do rarely, in routines of their own
- **X105** `47f096d`: the interpreter's value holds a 128-bit word by its name
- **X104** `32cfee9`: the reference interpreter keeps denotations and canonical modes

## 2026-11-20

- **X103** `20da0fc`: pa68restyle writes a source whole or not at all
- **X95** `1aa39c2`: a native prologue clears cells of sixteen bytes: stores, a loop, words for cells that stand alone, a string store from four kilobytes
- **X100** `4a16811`: a C function sees zeros in the bytes of its arguments that are no value
- **X97** `fc36949`: the collector's memory is the system's zero pages, left alone
- **X101** `1c8bc2e`: an alternative of the interpreter's hole is a routine of its own
- **X99** `e1b6e75`: a compilation asks the system for half of what it asked

## 2026-11-19

- **X98** `41e62c3`: the tools of the bootstrap stage read a text in one block
- **X96** `9d6bb99`: a program's start costs a third; the core holds what it exports
- **X89** `0a13962`: a scan and a sort work in rows of their own below their tasks

## 2026-11-18

- **X86** `e67afbf`: rows that cannot be had are refused; empty rows have any bounds
- **X90** `759746f`: a routine put in place keeps what it was given; copies for calls
- **X94** `dbbc05d`: the wrappers read their own switches as the tools do
- **X93** `e3d6c74`: every tool refuses an unknown switch and answers --help
- **X92** `1f1eb7a`: an overview of the switches of the compiler and its tools
- **X91** `6c3b735`: a tool of the bootstrap stage gives itself the stack it needs
- **V10** `a8c2d3c`: the module generator leaves out a model deeper than Python goes
- **X84** `238c1ac`: a routine known where a deterministic body or a routine takes it
- **X85** `4c9b07f`: a reduction's tree is elaborated by a loop, a sum's tasks larger
- **X88** `917eff4`: the runtime's objects are made again when their flags change
- **X87** `cff3ca0`: the runtime clears the upper halves of the vector registers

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

## 2026-11-04 to 2026-11-13

- **The MC Test Set** (MC0 to MC27): a check of what each of its 190 programs must come to on every engine, and the
  Report's rules its programs found broken, with the owner's decisions on what it left open.
- **Modules** (M2a, M2b): Companion M, Draft 2: Lindsey and Boom's facility, modules seen through access clauses.
- **The foreign interface** (F1 to F5, X52, X53, V4): C functions through formal holes on every engine, libraries,
  names and rows lent, structures, `FOREIGN`, C objects; generated calls as a check.
- **The library** (SL1 to SL4): `KERNELS`, `TEXTS`, `CHARS` for all of Unicode, `ENCODINGS`, `CTEXTS`.
- **Formats** (X48 to X50): `FORMAT` variables, dynamic replicators, the scope of a format's routines.
- **Pure routine texts and bounds** (X35, X40, X42, X44): the frozen environment, closures that are never values,
  bounds that declare as routines of their own.
- **Limits and the checks** (V1 to V3, V5, X38, X39, X43): tools that recurse or take memory without end are stopped,
  the checks run side by side and write nothing into the tree, a stack or heap that runs out is a failure.
- **Scopes and environs by the Report** (X29 to X34, X36, X37), **modules by name and the platform record** (X22 to
  X24), **soundness of the deterministic extensions** (X26 to X28), **corrections** (X41, X45 to X47, X51).
- **What the parallel runtime costs** (X12 to X21): a queue per worker, cancellation, measured chunks, the long copy,
  bare frames.
- **Conformance and the style review** (C2, CW, `BYTES`, X11, ST0 to ST5): captured variables as values,
  `W-conformity`, `L BYTES`, the sources against the house style; the editor package `language-algol-68`.
- **Milestones** (2026-11-04 to 09): A (the reference interpreter), the self-hosting fixpoint, B (the Report's
  transput), C (the native backend with DWARF and the collector), D (diagnostics, floating point, purity), R (the
  parallel runtime), X (the optimiser, register homes, the JIT), L (the native ladder, elementary functions), V (the
  validation matrix). The entries as they stood before the change log was split from the roadmap are in `ROADMAP.md`
  at commit `708bb61`.
