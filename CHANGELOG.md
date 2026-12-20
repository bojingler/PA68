# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-12-20

- **X243**: `doc/glossary.md`: the terms of the project's documents, diagnostics, commit messages and roadmap (the
  language and its documents, the engines and tools, the checks, the project's names), each with the place that defines
  it; the README lists it (the owner asked for a glossary).
- **X239**: a label or a completer (`EXIT`) standing directly in an enquiry clause is refused (`E-SYN-63`): the enquiry
  of a choice clause (behind `IF`, `ELIF`, `CASE`, `OUSE`, the opening parenthesis of a brief clause and `|:`, also in a
  format's unit) and the `WHILE` part of a loop are series without labels (RR 3.4.1.c, 3.5.1.g). The parser took them,
  and a jump from a part of the clause went back into its enquiry on every engine; Algol 68 Genie and GNU Algol 68
  refuse both. A clause enclosed in the enquiry keeps its labels; an enquiry is judged where it ended at its own closer
  (a forgotten `THEN` or `DO` is told as such) and also behind `E-SYN-35`. None of our own texts, the corpora, the MC
  Test Set or the generators' programs had one. `tests/syntax/enquiry_labels.a68`, `tests/run/fail_enquiry_label.a68`,
  `tests/run/enquiry_enclosed_labels.a68`, `tests/repl/enquiry_label.in`, `tests/run/fail_enquiry_no_then.a68`,
  `fail_enquiry_no_do.a68`, `fail_enquiry_label_declaration.a68`.
  Beside it, a unit or a declaration behind `EXIT` without a label is refused (`E-SYN-41` at the `EXIT`, as for a
  completer at the end of a series: RR 3.2.1.b); it was taken, and every engine passed over what stood behind it. So is
  a declaration in front of `EXIT` (`BEGIN INT x = 1 EXIT there: 2 END` was taken and yielded 0 on every engine).
  `tests/run/fail_exit_unlabelled.a68`, `fail_exit_declaration.a68`, `tests/run/completers.a68`.
  And a semicolon or a comma where an element of a series begins, behind `EXIT`, a label or a separator, is told at what
  stands before it (`E-SYN-41`), where `E-SYN-28`, `E-SYN-19` and `E-SYN-20` were said at the separator: an input of a
  session that ends in one of them had them told at the text pa68i puts around it. A program written without `BEGIN` and
  `END` is judged at its end: `EXIT`, a label or a comma there is `E-SYN-41`, a semicolon behind the last unit
  `W-separator`; one that ends in a declaration is taken as before. `tests/run/fail_separator_behind.a68`,
  `fail_program_end_*.a68`, `program_end_*.a68`, `tests/repl/input_ends.in`.

- **X238**: the test lists of Foundation 1.3.1 (section 10.3's lists for Amendments 2 to 5, Amendment 1's rule of
  section 4.3, section 10.4's category 4) held item by item against the tests: `doc/testlists.md`, a row an item with the
  list's own words, the tests, the targets of the whole check that run them and the configurations of section 10.7,
  held to the tree by `make check-testlists` (`tests/tools/testlists-check.py`, which reads the Makefile's recipes as
  make expands them; proven on texts with one defect each). The items no test held got tests, each worked out before
  its first run: an event routine called many times after changes that leave its condition
  (`tests/transput/event_turns.a68`), deadlock with and without durable callbacks (`tests/ffi/deadlock_durable_waits.a68`,
  `fail_deadlock_released.a68`, `fail_deadlock_released_waiting.a68`, `tests/run/fail_deadlock_none.a68`), the
  declarers of `PURE PROC` with bounds beside `PROC`'s (`fail_pure_proc_declarers.a68`), every operator that widens an
  integral operand at every size, in programs and in `DPAR FOR` bodies, against X232's model (`mixed_forms.a68`,
  `tests/fp/mixed_forms_long.a68`, and 40 programs `fail_beyond_fp8_*` and `fail_beyond_fp4_*` for each result beyond
  the format, and 12 programs `fail_cast_*` for each kind of cast form beyond it), failures of several constituents of
  parallel clauses (`fail_par_*.a68`); and the runs at more workers than one that the lists ask for. A target counts as
  running a test only where a recipe line runs it on an engine, and every part of the five lists must be quoted by a
  row (the review's findings). Seven findings for the owner (where the Foundation's words and what PA/68 does or has
  part) and two old defects (a deadlock that a callback's release brings about is reported by the compiled engines
  without its position; `event not mended` is positioned in the prelude, not at the transput's call) stand in the
  document and the roadmap.
- **X236**: under a format a character where its line has ended, and the line-end routine (the default, or the
  program's) has not mended it, is the Report's undefined `put char` (RR 10.3.3.1.b; `check pos` makes no newline of
  its own, 10.3.3.2.c, 10.3.1.6.dd) and fails with `F-transput` ("writing beyond the end of the line") on every
  engine, as reading there did ("reading beyond the end of the line"); a routine that makes a newline mends the
  line, whatever it yields. Until X236 the character was written behind the end of the line: a stream or a named
  book that `establish` gave lines of `c` characters got longer lines, and a book of fixed size refused it in other
  words. The standard output and strings as books have no bound on their lines. In `tests/transput`:
  `fail_format_line_ended*.a68`, `format_line_end.a68`, `fail_format_read_line_ended*.a68`; `line_room.a68`,
  `named_book_bounds.a68` and `pictures.a68` no longer write behind the end of a line. The review found the literal a
  choice pattern chooses written in read mood behind its replicators (which may read the file: the logical-file-end
  routine was called from a write, and the first form failed where the line had room); it is written in write mood
  as put insertion has it, read in read mood on input, and the record is looked up behind the picture's own
  insertion (`format_choice_*.a68`, `tests/repl/format_choice_mood.in`).
- **X237** `7e2c4ed`: an event routine or a routine of a format that a file keeps, over a clause of labels (a serial clause that
  declares nothing, RR 3.2.2.b) that has ended, went back into the ended clause on every engine when its jump to the
  clause's label came: the clause had no bracket, and the witness of D74 and D76 took it as alive.  Now such a clause,
  where a routine text or a unit of a format inside it reaches one of its labels, enters two entries of its frame's
  brackets that hold no storage (`enter age`, `enter copy`): the witness sees the clause end, also where a jump or a
  completer ends it or the clause is entered again (another environ), and the program fails with F-scope where the file
  calls the routine (D74, D76), on every engine.  The current environ inside the clause stays the one around (its local
  generators belong there, RR 5.2.3.2.b), a label gives the data stack back past the entries, and the compiled session
  ends the brackets of an input that failed (old: a routine over a block of a cut input ran there and failed in the
  interpreting session).  A routine over a loop or a conformity alternative inside such a clause is judged by the
  clause (D74's letter; elsewhere as X123 read it).  Tests `tests/run/fail_labels_*`, `labels_kept`, `labels_release`,
  `labels_block_storage`, `tests/ir/labels_kept`, `tests/opt/labels_elision`, `tests/repl/labels_kept`; three
  transcripts of X184 and X222 fail at the call now.
- **X234** `9da12cf`: the compiled session (`pa68i --native`, both stages) loads the libraries that the link pragmats of its
  start name (the units of the standard environment, the modules given with `--prelude` and those found for them)
  before it loads their object: a module given that called a C function of its own `PR link` library stopped the
  session before the first prompt ("undefined symbol", status 2), and one whose library is nowhere started it all the
  same, where the interpreting session ran the first and refused the second (X233's review, O1). The interpreting
  session elaborates its start before the first prompt also where a unit of the standard environment names a
  library, so that both load it there and stop there where it is missing. Beside it, old: an input whose library is
  not found kept the count of the modules the run before had begun, so that behind an input a stop ended (all four
  session engines) or one that ran (the interpreting ones) a module found for it was taken for one that had begun,
  and the session ended on a bound fault. Transcripts `tests/ffi/sessions/link_*.in`, at one worker and four.

## 2026-12-19

- **X233** `bc062fa`: a durable C callback (`NEST PA68 "callback"`) that an input of the interpreting session (`pa68i`, both
  stages) made and C called during a later input was given its arguments, and gave its result, in another mode where
  an input between had declared a `MODE` (the argument came as 0, a name C gives as NIL, a structure as none, and its
  pending value went unwritten): the reference interpreter's table of trampolines is the process's and kept the mode
  as a number of the run that made it, and a later input's mode declarations come before the earlier inputs'
  declarer modes in a later run's table. The entry names its run now, and a later run reads the mode as the mode of
  its own table that is that mode, as for a united value (X128). The compiled sessions were right.
  `tests/ffi/sessions/durable_*.in`, `tests/repl/durable_qsort.in`; the C objects' table, the process's too, holds no
  mode (`tests/ffi/sessions/objects_modes_later.in`, the control).
- **X232** `ee6c7a1`: a formula of a `SHORT REAL` or `SHORT COMPL` with a `SHORT INT`, its assigning form and `/` of two `SHORT
  INT`s widen the integer to binary32 first, as the Report writes it and Foundation §9.1 (Amendment 5, D125) asks where
  widening is total: `SHORT 1.0 + SHORT 16777217` is 16777216 and `SHORT 16777216.0 = SHORT 16777217` is TRUE on every
  engine, the device's text included (the integer went into binary64 exactly, 16777218 and FALSE). FP8 and FP4 keep the
  integer at its exact value. The tests of Foundation §10.3 at every size, Foundation §9.1's example block among them,
  against an exact model: `tests/run/short_mixed_real.a68` and seven more.
- **X230d** `b967a3b`: the reference interpreters take an integer into a real once, as the other engines do: a 128-bit
  integer's limbs were summed from the low end with a rounding at each (the second stage widened 2^127 - 2^62 - 1 to
  2^127, the first stage 0x7ffffffffffffdffffffffffffffffff to 2^127 in binary64) and are now rounded once from the
  top with a sticky bit; `/` of two `LONG INT`s failed "real division by zero" where the divisor's low 64 bits were
  zero; and the second stage compared a `REAL` or `COMPL` with an `INT` beyond 2^53 held exactly (RR 10.2.3.5.c, d
  widen it first). Foundation Amendment 5 is taken in (D125: §9.1, operators that widen an integral operand; the
  manifest's entries in §2.3, §6, §7, §9 and §12): the Report's widening at `SHORT`, the plain size and `LONG`, the
  exact integer at FP8 and FP4; at `SHORT` the engines still take the integer exactly (X232). The review of X230: F1,
  O1, O2. `tests/run/long_int_widen.a68`, `long_int_divide.a68`, `real_int_compare.a68` on every engine.
- **X230c** `d5cec64`: a signalling NaN stays one where no operation touches it and is quieted where a conversion does, on
  every compiled engine (spec/manifest.md 9): natively `I` and `+*` of two `SHORT REAL`s and the monadic `-` and
  `CONJ` of a `SHORT COMPL` quieted it (a way through a double; they move the floats and flip their sign bits now),
  and through C `SHORTEN LENG` of a real kept it (the C compiler took the two conversions for none; a `LENG` between
  two formats hands its value through an empty `asm` statement). `I` is the display `(a, b)` (RR 10.2.3.4.s): its
  parts are its operands (the review of X228, O3). `tests/fp/compl_signalling.a68` (expected bits from the rule) on
  the compiled engines; `tests/run/fail_compl_short_neg_nan.a68` and `fail_compl_short_conj_nan.a68` hold the real
  check's failures.
- **X230b** `008afaa`: through C an integer of a `LONG` size is taken into the x87 format wherever it meets a `LONG` real or
  complex number: in `I` and `+*` of two `LONG INT`s or `LONG LONG INT`s, the comparisons of a `LONG REAL` with a
  `LONG INT` and the assigning forms with one it went through binary64 (2^64 + 2048 became 2^64, `x = k` compared
  with the rounded integer), where every other engine widens it (RR 10.2.3.5; the review of X228, O2, and what stood
  beside it). `tests/fp/compl_long_ints.a68` (expected values in exact arithmetic) on the compiled engines and the
  stage-1 interpreter.
- **X230a** `0c8d3e8`: natively two complex numbers with a NaN part are unequal, at every size (`z = z` is FALSE and `z /= z`
  TRUE for `z = nan I 1`; RR 10.2.3.7.f, g): the native emitter read the comparison of a part by its zero flag alone,
  which an unordered comparison sets too, and asks the parity flag now as the real comparison does; the reference
  interpreters and the C path were right (the review of X228, O1). `tests/run/compl_nan_equal.a68`: every size, a NaN
  in either part, values, variables, row elements, a choice and the mixed forms, on every engine.
- **X229** `11562d2`: a thread's cache of the collector goes back where the thread ends (`rt/sys/src/gc.rs`): the destructor of a
  key of the threads' library takes the allocator's lock, waits behind a collection that runs, takes the cache off the
  registry and gives back what it holds as a sweep does (a list to the class's free list, the rest of a range to its
  span, the charge off the account), so no collection reads or writes the storage of a thread that has ended. Only a
  thread that takes part in the collections allocates, the program's main thread and the pool's workers
  (`pa68_gc_thread_known`); any other is refused with `F-implementation`, status 70, where it takes a cache or a large
  block or a block of another domain. A C library's thread reaches the collector by no interface (its callbacks run on
  the main thread); foreign code that names the collector's entries in the interactive engine, which exports them,
  allocated there and is refused now where workers exist (where none has started it is not detected: the roadmap). The
  child of a fork keeps the forking thread's cache alone. The allocation paths are what they were (measured at 1 to
  128 threads: `doc/native.md`, "The threads of the collector").
- **X231** `a3ecf7c`: a session keeps an input that it ran shown through `print` as that text, also where the input is
  accepted (since X184 only a dropped one was): kept as it stands, its later compilations numbered the instructions
  of its routines and the nodes behind it otherwise than its run had. So the interpreting session (`pa68i`, both
  stages) failed itself (an index out of range in `set_reg`), printed a wrong value or failed falsely where a later
  input awaited a future such an input left pending in a variable (of a module given or found, or of an earlier
  input), and the compiled session placed a failure at such an input's last node in the input behind it (`input
  5:0:1`). `tests/repl/shown_future*.in`, `shown_between.in`, `shown_position.in`.
- **X227** `0f32b15`: `AWAIT` of a future that nobody gave a computation (`SKIP` in a `FUT` position, a `FUT` variable, field
  or element never assigned, a `FUT` declared in a body) is `F-undefined-value`, "awaiting an undefined future", on
  every engine, at once and without a wait: Foundation §2.13.6 completes such a future with an undefined value, and
  PA/68 detects it as it detects the call of a routine nobody assigned. Since X154 it yielded the zero pattern of the
  mode (0, an empty row): a meaning that changes, before Beta 1. Holding, assigning, handing on and capturing such a
  future fail nowhere, as before.
- **X226** `72b8fb7`: `sched-check`'s rare disagreements with the scheduler, narrowed: none was the scheduler's rules. At a loss
  (lostmany at 8 and 128 workers: about a run in a thousand) the judge went on expecting the rules of the units behind
  a move that met the lost device, where the scheduler rightly stops: the judge stops there now (the rules behind a
  computation, the host's work, a division's host part). At a loss too (a run in 12 000), the layer read its placing
  device again after another thread had set it aside, and placed a vector generator's block in a domain of no device
  while telling the scheduler it lay on the device: it reads it once (`PA68_VEC_TUNE=place_wait`, a test aid, widens
  that window for vec-check's sweep of losses). At a stop (`settled k=...: the rules unpin unit ... first`) a worker
  that jumped to `stop`, before X198 made that `E-CAP-3`, ran the program's end on the main thread's stack and wrote
  over an offer's working set there: the line behind a computation names its working set now, and the judge holds it
  and the plan line's to the plan's, naming a change as the caller's defect. The log named a working set by its first
  eleven ranges, so a body that reads twelve rows or more disagreed: it names every range. And, found by the review, an
  old one: the judge could not read the host's work of a body that reads no row and lies beyond the budget (`host k=K
  w=`). `tests/native/sched_lostmove_test.c` makes the cases without a program.
- **X228b** `1315d6c`: through C a real sum of `PARALLEL` that leaves the reals fails where every other engine fails, at the
  library's `+` in its tree: the C text judged by its mode the real the runtime's kernel yields where it declined,
  which is no value, and placed the failure at the kernel's call (the review of X222, P3). `tests/lib/sum_real_leaf`
  and `sum_real_leaves` are compared with their places across the engines at 1, 4 and 128 workers in `check-lib`;
  `tests/sep/kernels_apart` names a place in the library by its text.
- **X228a** `14462b3`: the parts of a `SHORT SHORT COMPL` and a `SHORT SHORT SHORT COMPL` are FP8 and FP4 values on every engine
  (RR 10.2.2.f): a complex operation computes its formula in binary64 and rounds each part once, as a `SHORT COMPL`'s
  are rounded to binary32; `z * z` of 1.125 parts is (0, 2.5), where every engine kept 2.53125, and `w + w` of 448
  parts two infinities, under the real check "real overflow in a short real" (the real part judged first, as
  rounded). An integer widened to a real, and each integer of `I` and `+*`, is the nearest real of the size: FP8 and
  FP4 on every engine (17 is 16, 1000 an overflow), binary32 and binary64 in the reference interpreter too, which kept
  a `SHORT INT` 16777217 and, at the second stage, an `INT` 2^53 + 1; the optimiser keeps such a widening where its
  value is unused. Tests: `compl_fp8`, `compl_fp4`, `compl_mini_ieee`, `widen_reals` (expected from an exact model)
  and seven `fail_` tests.

## 2026-12-18

- **X220f** `78a8733`: no label or completer directly in a module's prelude or postlude
- **X225c** `0de5735`: FLEX in a formal declarer is E-MODE-137
- **X225b** `1c03335`: the declarer after FUT is formal: E-SYN-55
- **X225a** `da70d74`: a formal declarer specifies a deflexed mode in the mode table
- **X224b** `fd587ca`: Foundation 1.3.1 Amendment 4 is the specification
- **X224a** `7dbe132`: our E-SYN-54 and E-SYN-55 renumbered
- **X221c** `4345e00`: complex results and the real check
- **X221b** `a4f24aa`: zero to a negative power is a division by zero (D95)
- **X221a** `4253455`: a LONG REAL denotation natively by its bits
- **X219** `99da1f6` to `0e028fd`: the front end's refusals for Beta 1 (X219a to X219f): `E-SYN-57`,
  `E-SYN-60`, `E-ID-7` on related unions, `E-EFF-2` at its edges, `E-MODE-136` in mode declarations (D121),
  `E-LEX-100` wherever a malformed sequence stands (D122)
- **X220e** `2b5d747`: the token scans of the link and the skeleton pass over pragmats
- **X220d** `0b9a455`: the range of an ELIF, OUSE or |: enquiry for the tokens
- **X220c** `89a7f09`: which module a call names, by the tokens as by the nodes
- **X220b** `bcc8bbd`: D80 at an access clause in Lindsey and Boom's order
- **X220a** `03db997`: E-MOD-6 for a module's postlude, and E-MOD-11
- **X222c** `dee4929`: a module compiled for itself keeps its checks wherever it runs
- **X222b** `9a77ac5`: one rule for found modules; a session's end and kept texts
- **X222a** `793592b`: posix_exit in an input ends the session with its status
- **X223** `b46384e`: the nightly's diff-check.py honours --no-gnu

## 2026-12-14

- **X218** `2cd6b2c`: the clash texts of mod-gen's second kind keep their clash
- **X215** `f3f24a4` to `730018f`: routines given to C functions (X215a, X215b), durable callbacks (X215c) and
  callbacks from other threads (X215d; D119, D120)
- **X212** `d67c261`: SIGN, the NaN rule, COMPL by one formula, a dimension message
- **X214b** `1a4036b`: a named book keeps its bounds when it is opened again
- **X214** `6d5a532`: the transput's differences from the Report's routines (D119)
- **X213** `1ec54c7`: an event routine that yields TRUE and changes nothing fails (D118)
- **R3** `817e9c6`: the roadmap's rewrite towards Beta 1
- **X217** `73a43b2`: the work behind 0.5.0 is 0.6.0-dev
- **X211** `8923d0c`: the source of a declaration without a declarer is a routine
- **X216** `791bea0`: check-septime through C counts the program's entry pa_program

## 2026-12-13

- **X210** `c8b2746`: the stacks a program asks for (D117 and its two addenda)
- **X206** `605d47f`: the pool's walks over a chain of task records
- **V7c** `a618382`: DPAR FOR bodies by their OpenCL C text, on OpenCL and the sim

## 2026-12-12

- **X209** `f106329`: X205's judgments asked once a node, direct calls by their yields
- **X208** `a40d602`: a module invoked through a head where an access clause stands
- **V7b** `2a2ca3a`: the bodies of DPAR FOR loops run on a device that takes them
- **X207** `f88ce34`: the GNU prelude's string to real as GNU Algol 68 has it

## 2026-12-11

- **X205** `377fb5c`: a pure routine calls no routine it receives (D116)
- **X203b** `1061683`: an exhausted stack in a task is the task's failure (D115)
- **X202** `47df5b6`: D80 across a module's boundary
- **X204** `bee9bf5`: standard environment routines as values in deterministic bodies
- **X200** `887fde7`: one rule for what applying a mode brings, at any depth
- **X203a** `28bf8cc`: where a stack ends; frames above the margin taken page by page
- **X201** `52c1593`: a DPAR FOR at a module's outermost level, apart and on the stack
- **V7a** `26237e6`: which bodies of DPAR FOR loops a device can run
- **X198** `8bb4a65`: a jump to stop or fin inside a deterministic body is E-CAP-3
- **X199** `6348cf0`: the CUDA Toolkit as a judge

## 2026-12-07

- **X196** `0600a23`: the scheduler's log is whole

## 2026-12-06

- **X197** `1534ea4`: vecsites-check removes its scratch directory
- **X194** `d7c4dc1`: the library recognised by the files its units were read from
- **X195** `5598557`: the verbose VEC report reads its two counts at one moment
- **X193** `4077538`: pa68crun removes the program's object as well
- **X192** `dcce9f6`: the README gives an overview of the documentation
- **0.5.0** `e5add36`: 0.5.0: release 0.5.0
- **X177g** `9549565`: the scheduler and co-execution judged on the CUDA device
- **X191** `0e074da`: septime-check's grid through C moves a function by its step
- **X190** `23c6099`: the roadmap's release and VEC items say what is open
- **X177f** `90090d8`: one computation divided between a device and the host
- **X150** `2dce535`: the sizes establish gives bound the book; the Report's check pos
- **X188g** `94e6942`: the reference interpreter's calls have a depth
- **X188f** `191368a`: a bound that applies its own mode again is a routine of its own
- **X188e** `ce60d71`: the bounds of a declarer are collected however deep its modes go
- **X188d** `fb3cdde`: a mode is spelled in 2000 characters at most
- **X188c** `0bfef90`: the lowering lowers nothing behind an error of the front end
- **X188b** `1e6a6c3`: a specified unit in a conformity clause's out part is E-SYN-56
- **X188a** `ec46178`: the skeleton stays in the tokens, a refused definition told once

## 2026-12-05

- **X189** `4e8155d`: the README points to the documents; the skill learns VEC
- **X187** `3467cba`: ROUND and ENTIER of a real at the ends, the same on every engine
- **X186c** `632e522`: D80 follows a declaration applied through the declarer of a mode
- **X186b** `7a31b12`: the in part of a case clause is two units or more
- **X186a** `fd4c453`: a definition written with := ends the skeleton no more
- **X177d** `6140a80`: computations beyond the budget cut into pieces, a part kept
- **X185** `ff59a30`: the timing checks judged by the ratio of one round
- **X184c** `faa90f6`: the end of a session revokes the modules it elaborated
- **X184b** `1b3f017`: an access clause input is shown; inputs read as compiled
- **X184a** `02ec8a3`: an input that does not run to its end stays as a dropped unit
- **X176e** `ce04207`: CUDA gives the scheduler no where and no advise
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
