# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-12-06

- **X197**: `vecsites-check.py` removes its scratch directory whatever the outcome; it left one in `TMPDIR` at every
  run (six a `check-vec`).
- **X194**: the library is recognised by the files its units were read from: a unit is of the library (the units that
  alone may apply the runtime's vector kernels, `E-FFI-13`) where the file its text was read from lies in the directory
  `lib` beside the directory of a file of the standard environment, both as the kernel names them through the
  descriptors they were read by (links resolved), compared as bytes (`wholefile.c` at the bootstrap stage, HOSTTEXT's
  PA/68 variant at stage 1). The library named through a link (`-c`, `-I`, `PA68_LIB`, a link to the installation or the
  build: the 0.5.0 package's check, built through `/tmp/pa68-0.5.0`, refused `parallel.a68` so) is the library now, and
  a file outside it is not, whatever names it; an input of a session never is. `tests/tools/liblink-check.py` and
  `tests/native/library_test.c` (check-install) hold both at both stages.
- **X195** `5598557`: the verbose report of the `VEC` layer reads its two counts at one moment: the sim's report lets what was
  queued run before it counts the granules on its device, so that a move home still in flight at the program's end no
  longer lands between that count and the word `pa_vec_away` the layer reads behind it (a repository validation saw 197
  by the word and 199 by the devices once). The counts themselves were right; `vec_sim_test` holds the report to the
  word with four slow moves home queued.
- **X193** `4077538`: `pa68crun` removes the program's object as well. Since M3c `pa68cc` keeps a program's object beside it
  (for a later link alone), and `pa68crun` removed only the program and its C text: every run left
  `pa68crun.XXXXXX.o`, about 2 MB, in `TMPDIR` or `/tmp` (in 0.3.0 to 0.5.0). `make check-options` runs every run
  wrapper with a `TMPDIR` of its own for a program that runs, one refused, one that fails and a refused command
  line, and asks that nothing be left there.
- **X192** `dcce9f6`: the README gives an overview of the documentation (a section "Documentation": every document of
  `spec/` and `doc/`, the skill and the project's files, each with a line on what it says, grouped by the
  language, using the tools, inside the implementation, the project); `spec/conformance.md`'s status line no
  longer names release 0.2.0. The tag `v0.5.0` stands on this commit.
- **0.5.0** `e5add36`: release `0.5.0` (`pa68_version` in `src/sysio/sysio.a68`): OpenCL's and CUDA's devices for `VEC` storage
  (X176a to X176e), the scheduler of shared memory for one device, computations beyond the budget in pieces and one
  computation divided with the host's workers (X177a to X177f, X177g the checks on the RTX 4090), the interpreter and
  the session PA/68 builds in an installation (X174, D108), the IR listing (X175a, D109), what the stage-1 interpreter
  costs (X179a to X179d), timing checks by rounds (X178a to X178c, X180, X182, X185, X191), `SHORTEN`, `ROUND` and
  `ENTIER` at the ends (X181, X187), the checks of an operation and a failed input in a session (X183, X184), a case
  clause's in part and D80 through modes (X186, D110), the front end's error paths and the reference interpreter's
  depth of calls (X188), the pages `establish` gives (X150, D111), and the documents (X189, X190;
  `THIRD-PARTY-NOTICES` names `pa68run` and `pa68i` as PA/68's own). The whole matrix (`make nightly`) passed on
  23c60993 but for `check-septime`'s grid, a defect of the tool that X191 repairs (the step's C lines pass with it);
  behind 23c60993 X191 and X177g change checks only. This commit changes the number and the documents only. Tagged
  `v0.5.0`; the release on GitHub is prepared as a draft.
- **X177g** `9549565`: the checks on the machine's CUDA device (`make check-vec-device`, `doc/vec.md`, "Tests"):
  `devcost-check.py` holds the scheduler against the driver alone by the wall clock (a row moved by one prefetch, the
  operands and results of a map moved before their launches, a host-only row as on the heap), `coexec-check.py --cuda`
  runs P9's table on the device (the model within 1.15 of the faster side with the rows home, every variant the whole's
  bits, a forced division among them), and `gc-check.py` bounds the collector's domain in managed memory by its budget.
  A working set beyond the device's memory and the table of sites stay on the sim, by the rules for the device.
- **X191** `0e074da`: `check-septime`'s grid through C moves a function exactly by its step: a function's own alignment
  (`.p2align 4`) is made one of 64 as a loop's of 32 is. The no-operations behind a loop's alignment changed the
  distances of jumps across them, the assembler encoded some of them longer, and the functions behind stood 4 to
  16 bytes further on than the step: the nightly of 23c60993 failed the step's C lines with "the grid does not
  move" (X187's `ENTIER` and `ROUND` through C met it). With the repaired tool the C lines pass, 8 of 8 as fast
  with `--opt` and without.
- **X190** `23c6099`: the roadmap's release item and its `VEC` item say what is open, not what was built.
- **X177f** `90090d8`: co-execution (`doc/vec.md`, "Co-execution"): where the model says it pays, one computation is divided
  between a device and the host's idle workers, by the concept's closed form with the cost of calling helpers and the
  division's own cost (`rate.help_at`, `rate.split_lat`, which `pa68devices --measure host` now measures), cut at a
  granule of a map and at a node of a sum's tree, the rates of a class corrected by its last division. The host's part
  is the pool's helped computation, the long copy's protocol generalised (`pa_x_help_claim`, `pa_x_help_run`): one at a
  time, the caller never parks while a helper works, a helper not yet come is revoked; workers looking for a task may be
  called. The bits and failures are the whole's; sched-check makes every division again from the model,
  `coexec-check.py` times it on the sim, `help_test.c` holds the pool to its contract, `claims-check.py` reads the
  claim's window and the layer's collections that are no cancellation points from the source.
- **X150** `2dce535`: the sizes `establish` gives bound the book, as the Report has it (D111): a stream on the stand out channel
  and a named book on the stand back channel have `p` pages of `l` lines (a named book's lines were not bounded
  either); writing behind page `p` calls `on physical file end`, `F-transput` without a routine; a size not above 0 is
  no bound (an extension). `check pos` is the Report's (RR 10.3.3.2.c): a good page with `newpage` by default, then
  the line-end routine while it yields true, so a format writes behind a page's last line on the next page and a string
  read behind it goes on there; a character under a format at the physical end is the failure. An event routine that
  yields true and mends nothing gives up once in a call of `check pos`, as before, and at the physical end it fails as
  no routine does.
- **X188g** `94e6942`: the reference interpreter's calls have a depth: a call that would make the chain of calls and creations
  deeper than 100 000 (a task starts at its creator's depth; `PA68_CALL_DEPTH` sets the limit) fails as the compiled
  engines fail at the end of their stack, with their line `pa68: error F-resource-exhaustion: the stack is exhausted`
  ("the stack of a parallel constituent is exhausted" where the task is a constituent of a `PAR` or was made inside
  one), status 71, at both stages; in a session the input fails. An endless recursion ran there until the machine's
  memory ended it, also through `DPAR`, `ASYNC`, `PAR` and `DPAR FOR`. The deepest chain of the tests, the corpora, the
  MC Test Set and the generators' programs is 4003 calls; every endless shape of the review ends at the default before 8
  GiB (4.2 at stage 0; a local row of a thousand integers costs 40 to 85 KB a call), and so does the MC Test Set's
  oper05, which the reference interpreter did not run before (its mark in the table is lifted). A task keeps its own
  segment of its path, and the end of a stack passes AWAIT as it is (both were copied at every level). `make
  check-limits` asks the failure of the reference interpreter for its recursions.
- **X188f** `191368a`: a bound whose generators lead back to its own mode declaration (through what generating elaborates: a row's
  bounds and element, a structure's fields, the modes of the same range and their plain bounds) is a routine of its own,
  so that its recursion is the run's (RR 4.6.2.c): `MODE M = [1 : UPB HEAP N] INT, N = [1 : UPB HEAP M] INT` printed 0
  on every engine where the Report recurses without end (the stack is exhausted now), and a bound whose recursion ends
  (`MODE Tower = [1 : (k > 3 | 0 | k +:= 1; UPB HEAP Tower + 1)] INT`) yielded 1 for 4: the lowering, which lowers a
  plain bound in place, cut the walk where it met the declaration again. A mode named in a formal position (`REF`,
  `PROC`, `UNION`) or declared in another range leads nowhere, and such a bound stays plain.
- **X188e** `ce60d71`: walks over modes have no fixed depth. Below 32 structures the lowering made no bounds for a row (`UPB` 0
  for 4, and the test of D80 there was lost), below 64 the reference interpreter's slots of a generator's bounds moved
  (`UPB` 10 for 4), and the compilers ended on an index where they spelt a mode deeper than 64 (on main too); the C
  emitter's walk to the truth values of a structure lent to C stopped at 64. Rows and structures make no cycle of a
  well-formed mode; the spelling, which follows references and procedures, keeps its path as the mark and lets it grow.
  The System V classification of a structure classified its fields twice over: a chain of structures of one field took
  the native compiler 2 ** n steps (24 levels 28 s; on main too).
- **X188d** `fb3cdde`: a mode is spelled in 2000 characters at most (its parts behind them as `...`): a mode built of a mode twice
  over, 28 times (`tests/run/fail_deflex_wide.a68`), has 2 ** 28 parts, and the dumps of `pa68coerce` and `pa68ir` and a
  diagnostic that names it took 4 GB a second until a limit ended the tool; the parts of a structure are spelled while
  there is room (600 fields took 6000 characters), a row's commas charged too. `make check-limits` bounds six such runs
  (`tests/tools/spellcost-check.py`; the build before fails all six).
- **X188c** `0bfef90`: the lowering lowers nothing behind an error of the front end. Behind `E-MODE-2` for a mode not well formed
  through a flexible row (`MODE Ma = STRUCT (Ma fa, FLEX [1 : 0] Ma fb); Ma x`) it collected the declarer's bounds for
  21 s and 8.7 GB until an index ended the tool, and behind a mistake beside a declarer of 2 ** 28 rows it made their
  bounds; the dump of a refused program's IR is empty now.
- **X188b** `1e6a6c3`: a specified unit in the out part of a choice clause is `E-SYN-56` (RR 3.4.1.l: the out part is a serial
  clause, RR 3.4.1.h, i: specified units stand in the in part of a conformity clause): `(u | (REAL r): ROUND r | (INT
  i): i)` passed the front end and ended in the lowering's `E-IR-3`; also behind `OUT`, `ELSE` and the out part of a
  brief integral or truth clause. The message names the two forms that are legal: behind a comma in the in part, or
  behind `|:` and an enquiry.
- **X188a** `ec46178`: behind an operation's plan the skeleton looked for the operator beyond the last token where nothing ended
  the definition (`OP (INT) DO INT p := SKIP` at the end of a file: every tool ended on an index). A mode, priority or
  operation declaration whose indication or operator is missing ends where nothing of a definition follows (`OP (INT)
  INT` before `END` drew three diagnostics), an operation without its operator is not added to its declaration (its unit
  drew `E-MODE-111`), and whatever stands where the indication belongs and is followed by `=` is passed over as an
  identifier is (`MODE IN = INT`, `MODE ; = CHAR`: `E-SYN-14` alone, where four diagnostics followed). `E-MODE-146` for
  a declaration without a symbol ended the coercer.

## 2026-12-05

- **X189** `4e8155d`: documents. The README says what PA/68 is, where it stands, how it is built, installed and run, and
  points to `doc/` and `spec/` for the rest (216 lines to 122). The skill for Claude sessions has a file on `VEC`
  (`reference/vec.md`) and says what users met that it lacked: strings without escapes, `E-SYN-42`, `E-MOD-18` and
  `E-MOD-19`, a module compiled by itself, the stack of a compiled program, a session's dropped inputs, programs
  written for Genie or GNU Algol 68. The roadmap's history and closed facts are taken out of its open items.
- **X187** `3467cba`: `ROUND` and `ENTIER` of a real give the same value or the same failure on every engine, at every size, with
  the overflow check and without it. Within the integers the result is exact everywhere (the stage-0 reference
  interpreter rounded `-0.49999999999999994` to -1, the stage-1 one `-(0.5 - 2^-65)` to -1 and `2^63 - 0.5` to
  `2^63 - 1`). Beyond the integers of the result's size, and for an infinity or a NaN, it is X181's rule for `SHORTEN`:
  the low bits of the integer, 0 for an infinity and a NaN, and under the overflow check `F-integral-overflow`, "the
  result does not fit its size", where the engines gave the least integer, the least but one, 0, 1 or (the C path's
  constants) the value modulo 2^64, and only the stage-1 interpreter failed. Natively `ENTIER` and `ROUND` of `REAL`
  and the shorter sizes are a few instructions in place and one comparison; a real beyond the integers, an infinity
  or a NaN jumps to the routine's cold part (`.text.unlikely`), through C to a routine out of line. Within the
  integers natively no slower than the call they replace, through C with `--opt` a tight loop 1.25 times; beyond
  them and on mixed data the price is in `doc/native.md`. The
  `LONG` sizes no longer call `floorl` or libgcc's conversion.
- **X186c** `632e522`: D80 follows a declaration applied through the declarer of a mode. A bound is elaborated where the mode
  is applied (RR 4.6.2.c), and the mode is there from the beginning of its range (RR 3.2.2.b): `PROC keep = INT: (Line
  l; UPB l)` called before `INT width = 4; MODE Line = [1 : width] CHAR` printed 0 on every engine and in both
  sessions, a routine or an operator in the bound met an empty routine, a variable a nil name. A mode declaration's
  declarer is a text of D80's walk now, mentioned by every actual declarer that applies the mode and by the declarer of
  another mode that does: such an application is `F-undefined-value` and `W-before` "through the mode", also behind a
  jump, and a mode whose bound is a routine of its own applied through another mode's declarer before its declaration
  (X153's other half) is tested too. A bound before its identifier's declaration is no longer warned where the mode is
  applied only behind it. And an application inside a routine text of the declaration's own source (`INT n = (PROC
  next = INT: n + 1; next)`, which printed 1) is one too. After its review: the bodies of parallel clauses and futures
  that hold an identifier only through a mode are tested where they are made behind a jump, a jump in a mode's bound is
  seen wherever the mode is declared, a jump warns only where the declaration is applied behind the clause's first
  label (it warned of an application between the declaration and the labels), and a mode of a module on the stack
  applied in the clause that accesses the module was `E-IR-4` and runs.
- **X186b** `7a31b12`: the in part of a case clause is units separated by commas, two at least (RR 3.4.1.g, 3.3.1.b): a series
  there (a semicolon, a declaration, a label, `EXIT`) and a single unit are `E-SYN-55`, also behind `OUSE`; under
  `--gnu` a program may have a single unit, as Algol 68 Genie and GNU Algol 68 take it (D110). `CASE k IN a; b ESAC`
  was taken as one alternative, the series elaborated whole for 1 and not at all otherwise (with a label the lowering
  said `E-IR-3`). A semicolon behind a specified unit of a conformity clause is `E-SYN-55` too, told once (five
  consequences followed `E-SYN-10`). The compiler's own dispatch on the target's emitter was a case clause of one unit.
- **X186a** `fd4c453`: an operation with a plan and an identifier where its operator belongs (`OP (INT) INT p := SKIP`) ended
  every tool in the skeleton, an index beyond the last token, at the end of a program, of a module's prelude or of an
  input of a session (the session ended); in the middle of a program the skeleton took the next declaration's mode
  indication for its operator (`E-SYN-39`). A mode, priority or operation defined with `:=` is `E-SYN-10` with the
  reason (RR 4.2.1.b, 4.3.1.b, 4.5.1.c), an identifier where the indication or operator belongs `E-SYN-14` or
  `E-SYN-15`; both are passed over, also behind the comma of a joined definition, and the declaration is read on as
  meant (four consequences followed before).
- **X177d** `6140a80`: computations beyond the budget in pieces, with a kept part (`doc/vec.md`, "Pieces and the kept part"). A
  map is cut into ranges and a sum into nodes of PARALLEL's tree, two pieces in flight; a sum's nodes are added in the
  tree's order with the library's checks, so the bits are the whole's. The leading granules of the working set up to
  the budget less two pieces stay on the device, so a working set that comes round again finds them there; the rest
  streams home. The default piece is an eighth of the budget, chosen by a table on the sim's clock (`piece=` tunes it).
  A piece that does not end sets its device aside at once, and one refused on memory of its own gives its storage back.
  The return rule sends home only what the host took in two passes in a row, and only where the device's facts say the
  moves cost less than the host's faults they spare; it probes, at most every eighth return, and so learns that the host
  stopped taking a row (the third look at X177b+c, C1).
- **X185** `ff59a30`: the checks that bound a time judge the ratio of the runs of one round, its median over the rounds, as
  `listcost` does since X182 (`doc/validation.md`): `constcost`, `blankcost`, `piccost`, `watchcost`, `vecsitescost`,
  `mapcost`, `startcost`, `rowpass` and `schedscale` compared least times taken at other moments, which a validation's
  lanes moved apart (`constcost` 1.43 under load against 1.25). Their programs, targets and bounds stay (`startcost`'s is
  3 times by the median where it was 3.5 by the least times); each still fails on the cost its docstring names, put back
  into a copy.
- **X184c** `faa90f6`: the end of a session's standard input is the session's normal end and revokes the modules it elaborated,
  newest first, as a particular program's end revokes what it invoked: the postludes of the modules given to it and of
  those found for its inputs never ran on either engine. `GOTO stop`, `GOTO fin` and a failure end only their input; a
  postlude that fails at the end is told as an input's failure is. And the interpreting session elaborates the modules
  given with `--prelude` before the first prompt, as the compiled one does (it elaborated them with the first input);
  where their elaboration does not complete, the session does not begin. A `GOTO fin` in a postlude at the end goes on
  with the postludes left, as a program's does. An input with a `POSTLUDE`, which would be the postlude of the module
  the session makes of it, is refused (`E-MOD-22`).
- **X184b** `1b3f017`: an input of a session that is an access clause is shown by what its enclosed clause yields, also where it
  applies a mode the module reveals (`ACCESS M (whole (UPB LOC R, 0))` was shown by no session engine) or an operator an
  earlier input declared; an access clause or a closed clause that yields a routine is shown by its mode, one whose last
  unit is an assignation not at all, as the assignation alone is not. The session read its inputs as the last unit of a
  program, under the dialect switches, where it compiles them as PA/68 text: under `--gnu` `MRow` was two words to its
  test of one unit, and `PRow` opened a pragmat to its reader, so that the input never ended. It reads them as it
  compiles them now.
- **X184a** `02ec8a3`: an input of a session that does not run to its end (it fails, or a stop or a fin ends it) after its own
  module began leaves what it did, on both session engines: a routine (an operator's, a format, an event routine, a
  routine of a module found for it) that it stored into an earlier declaration keeps working with its code, its frame
  and its checks, a jump to a label of its prelude is `F-scope`, and the modules found for it are not elaborated again;
  nothing sees what it declares, and the checks it switched end with it. The interpreting session called another routine
  (or ran away: 92 GB at stage 1) where a later input called such a routine, the compiled one ran it with the checks and
  positions of the next input, which took its node numbers, and a jump back into the prelude went into the frame of an
  attempt that had returned. Both keep the input as a dropped unit of the session (a unit kind of the link), where it
  stood. A jump to a label inside a clause of a module's prelude (an event routine's or a kept format's, which leave the
  clause) is `F-scope` too where the prelude is done or was cut, in programs as in sessions; the compiled engines went
  back into the prelude. An input that a stop ended was accepted, its declarations behind the stop seen; and a module
  found for an input that a stop cut was kept (the interpreting session elaborated the input with the next one): it is
  found and elaborated again now.
- **X176e** `ce04207`: CUDA's backend gives the scheduler no `where` and no `advise` (`doc/vec.md`, "The CUDA backend"). Measured on
  the RTX 4090: the driver tells no residency, the host's page table tells one side only, a prefetch home keeps a
  read-mostly copy where a withdrawal drops it, and under advice a granule is split between the sides; a `where` built on
  that was wrong under advice and while moves were queued, and cost up to 2.9 times the scheduler without it. The driver
  double keeps managed memory as the 4090 does (`tests/native/fakecuda_test.c` holds it to the measurements), and the
  scheduler's programs run on it with `sched-check.py` judging the log.
- **X177b, X177c**: the scheduler of shared memory for one device (V11; `doc/vec.md`, "The scheduler of shared memory").
  The sim models what it decides against (its own memory, the moves' costs, two engines, advice, where granules lie), and
  the backend interface gets `where` and `advise`. `rt/c/pa68vec_sched.c` places each block of a vector generator by its
  table of sites or its history, plans every computation a device is given (where the device is full, a collection
  first where the domain has taken since the last one at least what the plan lacks, else evictions by least recent use;
  prefetches, pins; the layer's trigger 2 asks for a collection by the same rule), and brings results and rows the host
  uses next home by prefetches (the return rule learns from the host's faults which granules it takes); a freed block
  gives back the granules of all the storage it owns (`pa68_gc_block_storage`). Its tables (units in a treap, per granule
  the belief, the pins, the live units, the last move and the advice in force, per device the lists of candidates by
  last use and the dead granules) keep a plan to what the computation names: its work, counted, grows with the logarithm
  of what it holds (`tests/tools/schedscale-check.py`). A read copy is believed only where read-mostly advice is in
  force, and every unit with a granule on the device is a candidate or in use. `PA68_VEC_VERBOSE=2` logs every
  decision with the sim's own answers, and `tests/tools/sched-check.py` makes each again by the rules; losses swept at
  every move and launch give the same outcome by the belief as by the exact sim (`tests/vec/plans`).

## 2026-12-04

- **X183d** `7aaf555`: the stage-1 interpreter wraps a product to 64 bits by the rule
- **X183c** `3a9bc4f`: an operation takes the checks of the input its text stands in
- **X183b** `9951da0`: a LONG REAL divided by zero is a division by zero natively
- **X183a** `3939399`: a failing assigning operator leaves its name as it was
- **X182** `ff64dec`: listcost-check's time by the median of a round's ratio
- **X181** `5743985`: SHORTEN of an integer beyond the shorter size on every engine
- **X180** `4e5f73b`: lookupcost-check in rounds, medians of differences
- **X179d** `19b05d4`: the lexer's reserved words by length and first letter
- **X179c** `81630ab`: a hole's facts in its word, arguments in local rows
- **X179b** `522531a`: the interpreter's registers by number, one subscript by itself
- **X179a** `09ecb55`: the mode table handed on by its name
- **X176c** `4bf422a`: the host's rates for the cost model (pa68devices --measure host)
- **X176b** `2962267`: the CUDA backend of the layer of devices (V6 of 0.5.0)
- **X176a** `8ea1006`: the OpenCL backend of the layer of devices (V5 of 0.5.0)
- **X177a** `6506ceb`: the table of sites in its full form (VECSITES)
- **X178c** `b9f8c05`: abandon_cancel's pool check made certain by its shape
- **X178b** `f1778fe`: simdcost and readycost where the tool runs, in rounds
- **X178a** `45422bd`: the timing judge of separate compilation moves all the code
- **X175a** `da101a2`: the IR listing, pa68c --ir-listing=FILE and pa68ir --source
- **X174** `00a20c0`: the interpreter and the session PA/68 builds ship

## 2026-12-01

- **0.4.0** `470c54f`: 0.4.0: release 0.4.0
- **X172d** `6061d73`: the offer of whole-row work to the layer's devices
- **X171c** `759769c`: REAL homes in vector registers, the real division in place
- **X170d** `a4cb7cf`: the C at -O2, and the blanks of a new row
- **X172c** `7682f9f`: the switches --vec and --vec-memory, the review's repairs
- **X172b** `fc35b57`: the allocation of vector generators and the table of sites
- **X172a** `1f007f4`: the collector's domains
- **X173a** `8d1e05b`: the parser's indicant lookups by a chain per symbol and range
- **X173b** `8406f5f`: the coercer's carriers by a chain per balance
- **X173c** `2ca600f`: the mode pass's lookups by index
- **X173d** `f7893ed`: the interning of modes by chains
- **X173e** `a6b86f4`: the identification's stack by a chain per symbol
- **X173f** `017e5ee`: the mode pass's find_declared by a chain per symbol and range
- **X173g** `d4c92f0`: the skeleton's E-SYN-39 check by a chain per symbol and range
- **X171a** `4570b1e`: maps packed by the native emitter (SSE2, AVX2, AVX-512)

## 2026-11-30

- **X170c** `dc7924d`: the runtime's vector kernels
- **X170b** `1722638`: the processor level of a build (D105)
- **X170a** `9834b8b`: the processor's vector level in the platform record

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
