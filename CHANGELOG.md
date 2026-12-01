# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-12-01

- **X172b**: the allocation of vector generators and the table of sites (change V4 of 0.4.0; `doc/native.md`, "Vector
  generators and the table of sites"). Every unit with vector generators has a table of their sites (format 1: position,
  element bytes, dimensions, constant bounds, loop depth), natively and through C; a vector generator allocates with its
  site (`pa_x_vec_d`, `pa_n_init_storage`'s `where`, `pa_x_vec_c`), and with nothing attached its storage is the heap's.
  A program that writes no `VEC` has the texts it had and links nothing of the layer (`tests/tools/veclink-check.py`).
- **X172a**: the collector's domains (change V4 of 0.4.0, its first item; `doc/native.md`, "The collector's domains"). A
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
  library's tree, the element-wise operations and conversions of `ROWS`, the pieces of `find_char`,
  `find_last_char` and `count_char`, each in SSE2, AVX2 and AVX-512 forms by the processor's level, through
  thirteen holes the prelude names `pa68_vec_...`; a kernel yields the library's bits or declines where the
  library's loop would fail, and the reference interpreter declines every call. At one worker a sum of a million reals takes a ninth of the time, `x + y` of two rows of a million reals a fifth, `count_char` of a million characters a sixtieth, one element of `ROWS` 30 ns for 220.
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

- **0.3.0** `559bf27`: release `0.3.0` (`pa68_version` in `src/sysio/sysio.a68`): separate compilation with interface files
  (M3a to M3c below), the Report profile, POINT stropping and `VEC` as `HEAP` (X155, X163, X156 on 2026-11-28), and the
  corrections since `0.2.0` below. Made from a commit that passed the whole matrix (`make nightly`); this commit
  changes the number and the documents only. Tagged `v0.3.0`; the release on GitHub is prepared as a draft.
- **M3c** `5b30060`: separate compilation with interface files (change B of 0.3.0; `spec/modules.md` section 10). `pa68c --module`
  (`pa68nc -c`, `pa68cc -c`) compiles a prelude packet into an object and `base.pa68i`: a header, the declarations
  packet (the publicized declarations and what their carried texts apply; the texts of the routines the optimiser may
  put in place or copy; holes `NEST PA68 "@pK"` for the rest, K the place of the declaration in the object) and the
  source. A program compiled against interfaces runs as fast as compiled whole: the carried texts are put in place and
  copied across objects, a module's slot is one instruction through its alias; an object holds the descriptors its text
  names. The finder takes an interface before a source wherever on the search path each lies; the reference
  interpreter and the sessions run the source it holds. The wrappers link each object once and tell what does not
  belong together in one line. New codes `E-MOD-20`, `E-MOD-21`;
  `E-MOD-9` and `E-MOD-2` at the link. Hand tests `tests/sep` on six engines (`make check-sep`), the comparison against
  sources (`tests/tools/interface-check.py`), the timing judge (`make check-septime`, a step of the nightly matrix).
- **M3b** `52e121f`: frames of the program and of modules addressed by name. A load, a store, a closure, a jump and an age of a
  frame so many static links up walked the chain a load a link (87 165 loads in the compiler's own text, walks 35
  deep), nearly always into a module's frame; a frame that is no activation is static storage elaborated at most once
  in a run, and the native text now takes it by its symbol, the C text by `&gN`, the reference interpreter by the
  frame it made for that routine. The static link of a static frame is read by nothing (a poisoned build shows it),
  which separately compiled modules need.
- **M3a** `81d8fdc`: the constituents of a union in an order of their structure. A united value carries the place of its
  constituent in the canonical union's list, and that list stood in the order of the text of whichever spelling
  of the union came first: the compiled session read a `REAL` it had kept as an `INT` (and a `P` as an `R`, a
  `K` as none, an `INT` as a `LONG INT`) where a later input declared the union the other way round. The mode
  pass now orders every union's constituents by their unfoldings, compared exactly to increasing depth, the
  same in every compilation (`doc/cabi.md`); of two constituents that are one value the first in that order is
  kept. No program's output changes otherwise; tags and the order of descriptors and C union members do.
- **X168** `1e0f3a3`: a size beyond those PA/68 provides (more `LONG`s than `LONG LONG`, more `SHORT`s than `SHORT SHORT
  SHORT`, for `BYTES` than `SHORT SHORT`) is refused at the declarer and at the denotation, in every position
  (`E-SYN-54`, naming the sizes and the switch); the switch `--fold-sizes` of every tool reads it as the longest or
  the shortest, one mode with it, as Algol 68 Genie does (decision D103). The sizes are the target's record. Before,
  `LONG LONG LONG INT` was a mode with no operator and no coercion, and `SHORT SHORT SHORT BYTES` was folded silently.
  `make check-operators` makes its checks at the sizes beyond too, with the switch and without.
- **X169** `bb5da45`: D80 behind a jump that passes over a declaration, through texts: the series behind the label is elaborated
  in the clause's environ (RR 5.4.4.2), so a routine or a module declared before the jump that applies the declaration
  and is called or invoked behind the label applies it undefined. The rule for jumps counted only applications standing
  behind the declaration: `PROC p = INT: k + 1` called behind a label that a jump over `INT k = 5` reaches printed 1 on
  every engine, and a module invoked there invoked one not yet made (mod-gen seed 2827, program 115). Such an
  application is tested now and fails, and the jump warns. Beside it, older: a jump made inside a routine called
  before the declaration was never seen by the rule (the walk's mark for "no place" lay inside the nodes' numbering),
  so `k` applied directly behind the label printed a value it did not have.
- **X165** `da4791b`: an identifier or a mode indication that is not declared and that a module of the library publicizes is
  told with the module and its access clause (`identifier islower is not declared; the library module CHARS
  publicizes it (ACCESS CHARS)`; the owner's request): by an index beside the modules, `rt/lib/modules.index`, written
  from the compiler's own identification (`make libindex`), compared by `make check-generated` and installed with the
  library; a library of one's own gets hints by an index of the same kind. Nothing resolves through a hint, and a
  compilation without such an error reads no index.
- **X167** `8479d0a`: D80 at the calls of modules as Lindsey and Boom take them (LB 3.6.2.b, d): an access clause applies the
  declaration of a module of a range only where it invokes the module through that call, also through the head of a
  module it invokes. A call of a module the clause found invoked in its nest was tested and failed where the clause
  invoked another module beside it (V13's finding: generated programs of seeds 2815, 2817 and 2819), and a module
  invoked through a head before its definition ran unseen; such a program now fails at the call in the head, before
  anything is invoked. The models of both generators of module programs follow.
- **X166** `07123f0`: the operators of the Report's standard prelude that PA/68 lacked: `UP` as the power of integers, reals
  and complex numbers (RR 10.2.3.3.p, 10.2.3.5.g, 10.2.3.7.t), `&` of bits and truth values with its priority 3
  (10.2.3.8.d, 10.2.3.2.b, 10.2.3.0.a), `LENG` and `SHORTEN` of complex numbers (10.2.3.7.n, o), and `^`, PA/68's
  spelling of the up symbol, for complex numbers and as the shift of bits (10.2.3.8.g), at every length. Found by a
  sweep of every operator of RR 10.2.3 and 10.2.4 in every representation at every length, which is now `make
  check-operators` (operand modes, yield and priority through the front end). Operators of mixed lengths stay
  refused, `LONG` with `LONG LONG` too (D102).
- **X164** `62c5ff4`: the session takes inputs of comments alone (the owner found that `pa68i` refused a line that held
  nothing but `# ... #`): such an input is passed over as a blank one, an input of pragmats alone is read with a `SKIP`
  behind them (so `PR check no-overflow PR` alone takes effect), and a comment, a pragmat or a format text left open at
  the end of a line goes on on the next line, as an open bracket does, on both session engines. The last input is run
  also where the standard input ends without a newline (it was dropped without a word), and one that the end of the
  input leaves unfinished is told in one line.
- **X159** `46eaa18`: the chunks of a loop are split again: a chunk of a loop that was cut runs in parts and gives the upper
  half of its rest away where a worker is hungry and the rest is worth two chunks by what its iterations cost there.
  A loop of 4096 iterations whose last 64 hold half its work: 0.64 s, now 0.11 s at sixteen workers; loops of even
  iterations as before.
- **X158** `439aed4`: futures that nothing can reach (Foundation 8.6 b) are dropped from their queues, or stopped at their
  next cancellation point with what they made: the collection takes what the pool holds apart by the computation
  each part belongs to and keeps a future only as far as something else reaches it. While idle workers run
  futures, the pool asks for a collection every millisecond at the least (`PA68_REACH_NS`) and fifty times as long
  as the last one took; natively and in the session (C programs never collect). The fifth review's `sideloop`: 2.1
  s, now 0.9 s at four workers, 1.5 s, now 0.4 s at sixteen; 400 futures left behind holding a megabyte each: 411
  MB, now 20 MB.
- **X160** `cd31c63`: two leftovers of the pool's reworks. A task that is cancelled while it runs, in place, a future created
  outside the cancelled part gives that run of the future up: what the run made is cancelled with it, the future
  unwinds at its next cancellation point and is put back, pending, for whoever awaits it next (the task ended only
  when the future did, never where the future does not end). Under the collector's stress mode a collection is due
  after an allocation, not at every poll while a cancellation is outstanding (a program of the pool's fifth review:
  four minutes, now under a second at four workers).

## 2026-11-28

- **X157** `b4b0eaf`: what the catalogue of the diagnostic codes found, settled before the codes are frozen. `E-MODE-113` has
  one meaning (a balance in a meek or firm position), `E-MODE-146` the other (a declaration without a declarer whose
  mode depends on itself, which a program reaches); `E-MODE-1` and `E-EFF-8` are told at the declarer; `E-SYN-27`
  says when the word is an operator; `E-MODE-119` and `E-IR-3` are no longer said behind an error of the front end.
  The statuses follow spec/observability.md O-3.4: a fault of the IR verifier is `E-IR-1` and 70, the dumping tools
  and the neutralizer end with 3 for a refused text and 2 for a file they cannot read or write. Every code that a
  program can reach has a test (twenty programs, two lines of the Makefile); eight guards no program reaches are
  marked so in the catalogue. Manifest 7 says that a real or complex division by zero is `division by zero` (D95).
- **X162** `6c90402`: an unknown pragmat is told (decision D96, manifest 4.4). The tools read four pragmats (`check`, `link`,
  `real exceptions`, `stop: revoke`); any other was passed over without a word, and is now passed over with the
  warning `W-pragmat`, so that a program written for another implementation still compiles (the MC Test Set's
  `PR page PR` among them); for `PR profile ... PR` the warning names `--report`.
- **X161** `4abe7dc`: the primary of a call before its actual parameters (decision D94, manifest 6 S4). Every engine elaborated the
  parameters first; now the lowering puts the primary first, so a routine variable that a parameter assigns, a call or
  a clause as the primary, a deprocedured identifier and a slice's subscript come before the parameters' effects, and
  an identifier applied before its declaration fails before them, with and without the optimiser. A call of a
  declared routine, whose place cannot be told, keeps its text; a call loop costs the same.
- **X156** `41805f3`: `VEC` as `HEAP` (decisions D87 to D90, `spec/vec.md`). `VEC` is a reserved word of the extended profile and
  a generator wherever `HEAP` is one, with the heap's scope and meaning on every engine; the compiler numbers a unit's
  vector generators as their sites (`pa68ir` shows `vec site k`) for the layer of devices to come. `W-vec` says where
  no part of the value could lie with a device. A reserved word of the extensions declared as a mode, an operator or
  a priority is `E-SYN-53`, a word of the module facility `E-MOD-1` (it was `E-SYN-14` with a cascade), both naming
  `--report`. The neutralizer writes `HEAP` for GNU Algol 68. Tests that named a mode `Vec` name it `Arr`.
- **X163** `075b06b`: POINT stropping for every tool (decision D97). `--point` reads the program with its bold words behind a
  point (`.BEGIN`) and its tags in either case, beside `--report`, on every tool (the lexer's dump alone took it);
  `pa68neutralize --point` writes such a text in upper stropping for GNU Algol 68. `--point` with `--supper` is
  refused, a session refuses `--point` as it refuses `--report`.
- **X155** `892d6d9`: the Report profile. Every tool takes `--report` and reads the program in the Report profile (Foundation
  §0.3, decision D88): no bold word is reserved beyond the Report's, so the words of the extensions and of the module
  facility may be declared as mode indications and operators (the units of the standard environment and the modules
  given or found are read as before). The compiler records the profile at the head of its text; a session refuses the
  switch (its inputs are modules of the session); the MC Test Set and GCC's `structure-display-5.a68` are read in
  the profile. The version is `0.3.0-dev`.
- **Public** `5c84061`: the repository is public (the owner, 2026-11-28). `CONTRIBUTING.md` says how to report a problem and
  propose a change, and what a change brings with it: tests, the house style, the documents beside the code, and only
  work that may be published under the MIT licence. `main` is protected on GitHub: a pull request with an approving
  review, a linear history, no force push, no deletion.
- **0.2.0** `8d2b8c8`: release `0.2.0` (`pa68_version` in `src/sysio/sysio.a68`): the changes V12, M2e, X151, X152, X154 and
  X153 below, which close the limits that `0.1.0` named and write the language's scope down (`spec/conformance.md`).
  Made from a commit that passed the whole matrix (`make nightly`); this commit changes the number and the documents
  only. Tagged `v0.2.0`; the release on GitHub is prepared as a draft.
- **X153** `3a92bce`: the foreign interface's lowering, and a failure that names the identifier.  A C function marked `BLOCKING`
  that writes into a row value it was given faulted natively where the value was a denotation: the hole `blocking
  begin` now makes the copies of the call's row values before its own call, and `blocking end` gives them back behind
  its call, so only the call stands in the bracket (through C the copy had been made inside it).  Which call lends
  the whole row behind the name of an element is one decision: the lowering's mark `lend-row`, written for every
  element mode and naming its argument, which the reference engine reads, so `pa68run --opt` lends one element
  behind an identity the optimiser put in place, as the plain engine does.  `F-undefined-value` of an application
  before its declaration names the identifier or the operator, on every engine.  An assignation to an object of
  C's whose destination is written as the object's identifier or a selection from it leaves zeros in the object's
  bytes that are no value (D72 as the owner decided it): the instruction `c-clean`, decided at compile time; a name
  of the object that travels is an ordinary store.  What a C function writes into a row value is lost on every engine
  also where the value is the program's own (an identity of a variable's value, a parameter, a variable's value the
  optimiser keeps in a slot: D83 made true); a copy is handed unless the value is fresh for the call (made for it, taken by nothing else, no label
  between: a value made once before a loop is copied at every turn).  Behind a call
  that was lent a whole row, every truth value of the row is 0 or 1 again (the named element alone was).  An
  identifier declared as a hole onto C and called before its declaration is elaborated fails (it went through).
  The IR verifier asks the name of the hole between a mark and its call.  D80 as the owner extended it: a module
  declared in a range and a mode whose bound is a routine of its own, applied before the declaration is elaborated,
  are warned where the compiler sees it and fail where they are applied, named, on every engine (the module
  generators' models know it; a test of M2d that accessed modules before their definitions accesses them behind).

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
